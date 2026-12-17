"""Loads the collected RAG data, applies eligibility rules, and builds an in-memory keyword index.

The files under data/ are only read, never modified.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from pathlib import Path

DATA_DIR = Path(os.environ.get("NUTRIVANTA_DATA_DIR", Path(__file__).resolve().parents[3] / "data"))

ALLOWED_LICENCES = (
    "u.s. federal government work",
    "open government licence v3.0",
    "cc by 4.0",
    "cc0",
)
SOURCE_FIELDS = (
    "source_id", "title", "author", "publisher", "publication_date", "edition_or_version",
    "licence_name", "licence_url", "commercial_use_allowed", "attribution_requirements",
    "source_url", "retrieval_date", "jurisdiction", "applicable_population", "document_type",
    "verification_status", "currency_status",
)


def source_exclusion_reason(source: dict) -> str | None:
    """Why a source may not be used at all, or None when it is eligible."""
    if source.get("collection_status") != "approved_for_demonstration":
        return "Awaiting review"
    if source.get("commercial_use_allowed") is not True:
        return "Commercial reuse not established"
    licence = (source.get("licence_name") or "").lower()
    if not any(allowed in licence for allowed in ALLOWED_LICENCES) or "-nc" in licence or "-nd" in licence:
        return "Licence missing or not on the allowed list"
    if not str(source.get("verification_status") or "").startswith("verified"):
        return "Licence not verified by the collection run"
    if not source.get("source_url") or not source.get("licence_url"):
        return "Source or licence link missing"
    return None


def is_superseded(source: dict) -> bool:
    return str(source.get("currency_status") or "").upper().startswith("SUPERSEDED")


class Corpus:
    def __init__(self, data_dir: Path = DATA_DIR):
        registry = json.loads((data_dir / "rag/source_registry/sources.json").read_text(encoding="utf-8"))
        registry = registry if isinstance(registry, list) else registry["sources"]
        self.sources: dict[str, dict] = {}
        self.excluded: list[dict] = []
        self.chunks: dict[str, dict] = {}
        self.not_citable = 0
        self.held_superseded = 0

        for source in registry:
            sid = source["source_id"]
            reason = source_exclusion_reason(source)
            if reason:
                self.excluded.append({"source_id": sid, "title": source.get("title"), "reason": reason})
                continue
            self.sources[sid] = {key: source.get(key) for key in SOURCE_FIELDS}
            superseded = is_superseded(source)
            path = data_dir / f"rag/chunks/{sid}.jsonl"
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("citable") is not True:
                    self.not_citable += 1
                    continue
                if chunk.get("source_id") != sid or not chunk.get("original_text"):
                    raise ValueError(f"Chunk {chunk.get('chunk_id')} is detached from its source")
                if superseded:
                    self.held_superseded += 1
                    continue
                if chunk["chunk_id"] in self.chunks:
                    raise ValueError(f"Duplicate chunk id {chunk['chunk_id']}")
                self.chunks[chunk["chunk_id"]] = chunk

        self._lock = threading.Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute(
            "CREATE VIRTUAL TABLE idx USING fts5(chunk_id UNINDEXED, heading, title, body, tokenize='porter unicode61')"
        )
        self._db.executemany(
            "INSERT INTO idx VALUES (?,?,?,?)",
            [(c["chunk_id"], c.get("section_heading") or "", self.sources[c["source_id"]]["title"], c["original_text"])
             for c in self.chunks.values()],
        )

    def match(self, fts_query: str) -> dict[str, float]:
        """chunk_id -> relevance (higher is better)."""
        with self._lock:
            found = self._db.execute(
                "SELECT chunk_id, -bm25(idx, 0.0, 2.0, 0.7, 1.0) FROM idx WHERE idx MATCH ?", (fts_query,)
            ).fetchall()
        return dict(found)


STOPWORDS = set("""a about all also am an and any are as at be because been being best between both but by can could
day daily did do does each eat eating everyday explain food foods for from get give good had has have healthy how i if
in include included including into is it its kind kinds like make many may me mean means more most much my need of on
one or other our out part please should so some such tell than that the their them there these they this those to use
used very want was we what when where which who why will with would you your important matter useful help helps diet
dietary meal meals nutrition nutritious role source sources type types example examples""".split())

SYNONYMS = {
    "dal": ["pulse", "lentil"], "dals": ["pulse", "lentil"], "pulses": ["legume", "lentil"],
    "pulse": ["legume", "lentil"], "legumes": ["pulse"], "legume": ["pulse"],
    "fibre": ["fiber"], "fiber": ["fibre"], "wholegrain": ["whole grain"], "wholegrains": ["whole grain"],
    "curd": ["yoghurt", "yogurt"], "dahi": ["yoghurt", "yogurt"], "ragi": ["millet"], "atta": ["wheat flour"],
    "veg": ["vegetarian"], "heart": ["cardiovascular", "coronary"], "anaemia": ["anemia"], "anemia": ["anaemia"],
    "haemoglobin": ["hemoglobin"], "hemoglobin": ["haemoglobin"], "yoghurt": ["yogurt"], "curds": ["yoghurt", "yogurt"],
    "millets": ["millet"], "sodium": ["salt"], "greens": ["leafy vegetable"], "veggies": ["vegetable"], "labels": ["label"], "b12": ["cobalamin"],
}


def term_groups(question: str) -> list[list[str]]:
    """The content words of a question, each with its synonyms."""
    groups: list[list[str]] = []
    seen: set[str] = set()
    text = re.sub(r"\bwhole[\s-]+grains?\b", "wholegrain", question.lower())
    for word in re.findall(r"[a-z0-9]+", text):
        if word in seen or word in STOPWORDS or len(word) < 2:
            continue
        seen.add(word)
        groups.append([word, *SYNONYMS.get(word, [])])
    return groups


def definition_patterns(question: str, groups: list[list[str]]) -> tuple[re.Pattern, re.Pattern] | None:
    """For "what is/are X" questions: (strong, weak) patterns for text that defines X."""
    if not re.match(r"\s*what\s+(is|are)\b", question, re.I):
        return None
    subject = "(?:" + "|".join(
        "whole[ -]?grain" if term.startswith("wholegrain") else re.escape(term.rstrip("s"))
        for group in groups for term in group) + r")s?"
    strong = re.compile(rf"\b(?:referred to as|known as|defined as|classified as|is a term for|is a collective term for) (?:an? )?{subject}\b"
                        rf"|\b{subject}\s+(?:[a-z-]+\s+){{0,2}}(?:is defined as|are defined as|refers? to|means)\b", re.I)
    weak = re.compile(rf"(?:^|[.!?]\s)(?:[A-Za-z-]+\s){{0,3}}{subject}\s+(?:[a-z-]+\s+){{0,2}}(?:is|are)\b", re.I)
    return strong, weak


PHRASE_WEIGHT = 1.5      # consecutive question words found together (e.g. "starchy vegetables")
STRONG_DEFINITION, WEAK_DEFINITION, OPENING_SECTION = 6.0, 3.0, 2.0  # bonuses for "what is/are X" questions
OPENING = re.compile(r"^(abstract|popular|summary|introduction|1\. introduction|background|overview|how does it work)", re.I)


def pick(corpus: Corpus, ranked: list[str], limit: int, per_source: int) -> list[dict]:
    picked: list[dict] = []
    used: dict[str, int] = {}
    for chunk_id in ranked:
        chunk = corpus.chunks[chunk_id]
        if used.get(chunk["source_id"], 0) >= per_source:
            continue
        used[chunk["source_id"]] = used.get(chunk["source_id"], 0) + 1
        picked.append(chunk)
        if len(picked) == limit:
            break
    return picked


def retrieve(corpus: Corpus, question: str, limit: int = 5, per_source: int = 2) -> list[dict]:
    """Keyword retrieval. Returns [] when the library does not cover enough of the question."""
    return pick(corpus, rank_keyword(corpus, question), limit, per_source)


def rank_keyword(corpus: Corpus, question: str) -> list[str]:
    """Chunk ids in keyword-score order (before any per-source limit). Empty when the library does not cover the question."""
    from .rag_query import expand_query
    groups = term_groups(expand_query(question))
    if not groups:
        return []
    scores: dict[str, float] = {}
    coverage: dict[str, int] = {}
    for group in groups:
        hits = corpus.match(" OR ".join(f'"{term}"' for term in group))
        if not hits and len(groups) <= 2:
            return []  # a main subject of a short question is absent from the library
        for chunk_id, score in hits.items():
            scores[chunk_id] = scores.get(chunk_id, 0.0) + score
            coverage[chunk_id] = coverage.get(chunk_id, 0) + 1
    for left, right in zip(groups, groups[1:]):
        for chunk_id, score in corpus.match(f'"{left[0]} {right[0]}"').items():
            if chunk_id in scores:
                scores[chunk_id] += PHRASE_WEIGHT * score
    needed = len(groups) if len(groups) <= 2 else (len(groups) + 1) // 2  # a short question needs all its terms in one passage
    defines = definition_patterns(question, groups)

    def bonus(chunk: dict) -> float:
        if not defines:
            return 0.0
        text = chunk["original_text"]
        found = STRONG_DEFINITION if defines[0].search(text) else WEAK_DEFINITION if defines[1].search(text) else 0.0
        return found + (OPENING_SECTION if found and OPENING.match(chunk.get("section_heading") or "") else 0.0)

    final = {cid: scores[cid] + bonus(corpus.chunks[cid]) for cid in scores if coverage[cid] >= needed}
    return sorted(final, key=lambda cid: (-final[cid], cid))
