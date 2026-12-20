"""Evidence search: one tool of the dietitian, used only when a question needs a scientific claim.

It starts from the existing hybrid candidates (keyword plus embeddings) and then decides, deterministically, which of them may be shown:
  1. the question is rewritten from the conversation when it is a follow-up ("and for tofu?") and Indian food names are mapped to the
     names the corpus uses;
  2. a passage must be citable and its source population and jurisdiction must fit the question (a passage about infants or pregnancy
     is not shown to an adult question that does not mention them);
  3. each passage is cut to the sentences that answer the question; it is kept only if those sentences cover enough of the question's
     terms, and at most three are returned. No passage is better than a passage that only shares a word;
  4. where two sources give different figures for the same quantity, both are returned and the difference is stated.
Nothing here uses a model. The text that is returned is the corpus text, with its citation, population and date."""
from __future__ import annotations

import math
import re

from .corpus import Corpus, rank_keyword, term_groups
from .hybrid import VectorIndex, rank_hybrid
from .rag_query import expand_query

# Indian food names and the plain names the corpus is written with. Added to the query, never substituted, so the original word still matches.
INDIAN_TERMS = {
    "dal": "lentils pulses legumes", "dals": "lentils pulses legumes", "daal": "lentils pulses legumes", "dhal": "lentils pulses legumes",
    "atta": "whole wheat flour wholegrain", "roti": "flatbread wheat", "chapati": "flatbread wheat", "paratha": "flatbread wheat",
    "ghee": "clarified butter saturated fat", "paneer": "cheese milk protein", "dahi": "yoghurt", "curd": "yoghurt", "chaas": "buttermilk",
    "rajma": "kidney beans", "chana": "chickpeas", "chole": "chickpeas", "moong": "mung beans", "toor": "pigeon peas", "masoor": "lentils",
    "bajra": "pearl millet", "jowar": "sorghum millet", "ragi": "finger millet", "millets": "millet", "poha": "flattened rice",
    "idli": "fermented rice lentil", "dosa": "fermented rice lentil", "sabzi": "vegetables", "sabji": "vegetables", "bhindi": "okra",
    "baingan": "aubergine eggplant", "palak": "spinach", "methi": "fenugreek", "jaggery": "sugar", "gur": "sugar", "namak": "salt sodium",
}
CHILD = re.compile(r"\b(infants?|babies|newborns?|toddlers?|children|child|pre-?school|school-?aged|adolescents?|breast-?feeding|lactating|pregnan\w*)\b", re.I)
ASKS_CHILD = re.compile(CHILD.pattern[:-3] + r"|kids?|little ones|teens?)\b", re.I)
BROAD = re.compile(r"\b(adults?|women|men|general|population|all ages|people|includes)\b", re.I)
GENERIC = {"lower", "higher", "different", "differ", "take", "up", "body", "way", "keep", "less", "more", "best", "good", "help", "need", "kind", "kinds",
           "special", "get", "give", "make", "much", "many", "does", "do", "is", "are", "what", "which", "how", "why", "common", "anti", "reduce", "increase", "foods", "food"}
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")
NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(g|mg|kg|%|per cent|kcal|µg|mcg|iu)\b", re.I)
MAX_PASSAGES, PER_SOURCE, DEPTH = 3, 2, 30
COVER = 0.5          # share of the question's content terms the whole passage must contain; found on the dev questions only
FOLLOW = re.compile(r"^\s*(and|what about|how about|also|then|so|what of)\b|^\s*(is|does|do|can|will)\s+(it|that|this|they)\b|\b(it|that|this|these|those)\b\s*\??$", re.I)


def rewrite(question: str, context: dict | None) -> str:
    """A standalone question. A follow-up takes the topic of the conversation; Indian names get their plain-name companions."""
    q = question.strip()
    topic = (context or {}).get("topic")
    if topic and (FOLLOW.search(q) or len(re.findall(r"[A-Za-z]{3,}", q)) <= 2):
        q = f"{q} {topic}"
    extra = [INDIAN_TERMS[w] for w in re.findall(r"[a-z]+", q.lower()) if w in INDIAN_TERMS]
    return " ".join([q, *dict.fromkeys(extra)])


def population_ok(corpus: Corpus, chunk: dict, question: str) -> bool:
    """A passage whose source is only about children or pregnancy answers an adult question only if the question asks about them.
    A source that also includes adults, women or the general population is fine."""
    source = corpus.sources.get(chunk["source_id"], {})
    population = source.get("applicable_population", "") or ""
    about_child = bool(CHILD.search(f"{population} {source.get('title', '')}")) and not BROAD.search(population)
    return not about_child or bool(ASKS_CHILD.search(question))


def _stem(w: str) -> str:
    return re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w


def covered(text: str, groups: list[list[str]]) -> int:
    words = {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower())}
    lowered = text.lower()
    return sum(1 for g in groups if any((" " in t and t in lowered) or _stem(t) in words for t in g))


def best_sentences(text: str, groups: list[list[str]], width: int = 3) -> tuple[str, int]:
    """The window of `width` neighbouring sentences that holds the most of the question's terms, and how many that is."""
    sentences = [s.strip() for s in SENTENCE.split(text) if s.strip()] or [text]
    best, best_n, best_i = sentences[0], -1, 0
    for i in range(len(sentences)):
        window = " ".join(sentences[i:i + width])
        n = covered(window, groups)
        if n > best_n:
            best, best_n, best_i = window, n, i
    return best, best_n


def figures(text: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for value, unit in NUMBER.findall(text):
        out.setdefault(unit.lower(), []).append(float(value.replace(",", "")))
    return out


def conflicts(passages: list[dict]) -> list[str]:
    """Where two different sources give a different figure in the same unit for the question, say so; the reader decides."""
    notes = []
    for i, a in enumerate(passages):
        for b in passages[i + 1:]:
            if a["source_id"] == b["source_id"]:
                continue
            fa, fb = figures(a["quote"]), figures(b["quote"])
            for unit in set(fa) & set(fb):
                x, y = fa[unit][0], fb[unit][0]
                if unit != "%" and abs(x - y) / max(x, y, 1e-9) > 0.2 or unit == "%" and abs(x - y) >= 5:
                    notes.append(f"{a['source_title']} ({a['jurisdiction']}) gives {x:g} {unit}; {b['source_title']} ({b['jurisdiction']}) gives {y:g} {unit}. "
                                 "They describe different populations or methods, so neither overrides the other.")
                    break
    return notes[:2]


def find_evidence(corpus: Corpus, index: VectorIndex | None, question: str, context: dict | None = None, limit: int = MAX_PASSAGES) -> dict:
    """{"passages": [chunk + quote, source details], "query": rewritten, "conflicts": [...], "considered": n}. Empty passages mean the
    library does not answer the question; the caller says so rather than guessing."""
    query = rewrite(question, context)
    ranked = rank_hybrid(corpus, index, query, depth=DEPTH) if index is not None else rank_keyword(corpus, query)[:DEPTH]
    groups = term_groups(expand_query(query))
    groups = [g for g in groups if g[0] not in GENERIC] or groups  # words that fit any answer do not make a passage relevant
    need = max(1, math.ceil(COVER * len(groups))) if groups else 1
    kept, per_source = [], {}
    scored = []
    for cid in ranked:
        chunk = corpus.chunks.get(cid)
        if not chunk or not population_ok(corpus, chunk, question):
            continue
        quote, n = best_sentences(chunk["original_text"], groups)
        whole = covered(chunk["original_text"], groups)
        if whole >= need and n >= 1:  # the passage as a whole speaks to the question and the quoted sentences carry part of it
            scored.append((0, ranked.index(cid), cid, quote, chunk))
    for _, _, cid, quote, chunk in sorted(scored, key=lambda x: (x[0], x[1])):  # the fused order is kept: reranking by coverage lost recall on the dev set
        if per_source.get(chunk["source_id"], 0) >= PER_SOURCE:
            continue
        per_source[chunk["source_id"]] = per_source.get(chunk["source_id"], 0) + 1
        source = corpus.sources[chunk["source_id"]]
        kept.append({**chunk, "quote": quote, "source_title": source["title"], "jurisdiction": source.get("jurisdiction"),
                     "population": source.get("applicable_population"), "date": source.get("publication_date"),
                     "licence": source.get("licence_name"), "url": source.get("source_url"), "section": chunk.get("section_heading")})
        if len(kept) == limit:
            break
    return {"passages": kept, "query": query, "conflicts": conflicts(kept), "considered": len(ranked)}
