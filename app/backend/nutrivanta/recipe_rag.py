"""Complete 3,763-recipe knowledge index and hybrid keyword/BM25 retrieval."""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import urllib.request
from collections import Counter
from pathlib import Path

from .rag_query import STOPWORDS, expand_query

_VEC_DB = Path(os.environ.get(
    "NUTRIVANTA_RECIPE_VEC_DB",
    str(Path(__file__).resolve().parents[3] / "experiments/advanced_rag/recipe_vectors_prefixed.sqlite3"),
))
_DESCRIPTIVE_RE = re.compile(
    r"\b(without|dairy-free|egg-free|gluten-free|creamy|warm|spiced|roasted|pan-fried|porridge|stew|spread|high-protein|low-carb)\b",
    re.I,
)


def _tokens(text: str) -> list[str]:
    return [
        t for t in re.findall(r"[a-z0-9]+", text.lower())
        if len(t) > 1 and t not in STOPWORDS
    ]


class RecipeSearchIndex:
    """In-memory BM25-style index over all recipes in RecipeLibrary."""

    def __init__(self, library) -> None:
        self.library = library
        self.docs: list[dict] = []
        self.df: Counter[str] = Counter()
        self.avgdl = 1.0
        self._vecs: dict[str, tuple[str, list[float]]] | None = None
        total_len = 0

        for recipe_id, row in library.recipes.items():
            title = row.get("title", "")
            cuisines = " ".join(row.get("cuisines") or [])
            meal_types = " ".join(row.get("meal_types") or [])
            diet = " ".join(row.get("diet_tags") or [])
            raw_ings = row.get("ingredients") or []
            ingredients = " ".join(
                i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
                for i in raw_ings
            )
            instructions = " ".join(row.get("instructions") or [])
            text = f"{title} {title} {cuisines} {meal_types} {diet} {ingredients} {instructions}"
            toks = _tokens(text)
            tf = Counter(toks)
            total_len += len(toks)
            for term in tf:
                self.df[term] += 1
            self.docs.append({
                "id": recipe_id,
                "title_low": title.lower(),
                "tf": tf,
                "len": len(toks),
            })

        if self.docs:
            self.avgdl = total_len / len(self.docs)

    def _load_vecs(self) -> dict[str, tuple[str, list[float]]]:
        if self._vecs is not None:
            return self._vecs
        if not _VEC_DB.is_file():
            self._vecs = {}
            return self._vecs
        conn = sqlite3.connect(_VEC_DB)
        self._vecs = {rid: (t, json.loads(v)) for rid, t, v in conn.execute("SELECT id, title, vec FROM vecs")}
        conn.close()
        return self._vecs

    @staticmethod
    def _embed_query(query: str) -> list[float]:
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/embeddings",
            data=json.dumps({"model": "nomic-embed-text:latest", "prompt": f"search_query: {query}"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())["embedding"]

    @staticmethod
    def _extract_query_restrictions(query: str) -> set[str]:
        q = query.lower()
        found: set[str] = set()
        if re.search(r"\b(dairy[- ]free|without dairy|no dairy)\b", q):
            found.add("dairy-free")
        if re.search(r"\b(egg[- ]free|without egg|no egg)\b", q):
            found.add("egg-free")
        if re.search(r"\b(gluten[- ]free|without gluten|no gluten)\b", q):
            found.add("gluten-free")
        if re.search(r"\b(nut[- ]free|without nuts?|no nuts?)\b", q):
            found.add("nut-free")
        if re.search(r"\b(sugar[- ]free|no[- ]added[- ]sugar|without sugar|no sugar)\b", q):
            found.add("sugar-free")
        return found

    @staticmethod
    def _passes_profile(detail: dict, profile: dict | None, query_restrictions: set[str] | None = None) -> bool:
        raw_ings = detail.get("ingredients") or []
        ing_text = " ".join(
            i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
            for i in raw_ings
        ).lower()
        if query_restrictions:
            if not ing_text.strip():
                return False
            if "dairy-free" in query_restrictions and any(x in ing_text for x in ("milk", "cheese", "butter", "cream", "yogurt", "ghee", "paneer")):
                return False
            if "egg-free" in query_restrictions and "egg" in ing_text:
                return False
            if "gluten-free" in query_restrictions and any(x in ing_text for x in ("wheat", "flour", "barley", "rye", "bread", "pasta")):
                return False
            if "nut-free" in query_restrictions and any(x in ing_text for x in ("almond", "cashew", "walnut", "peanut", "pecan", "hazelnut", "pistachio")):
                return False
            if "sugar-free" in query_restrictions and any(x in ing_text for x in ("sugar", "honey", "syrup", "jaggery")):
                return False
        if not profile:
            return True
        tags = {t.lower() for t in (detail.get("diet_tags") or [])}
        diet = (profile.get("diet") or "").lower()
        if diet == "vegan" and "vegan" not in tags:
            if any(x in ing_text for x in ("milk", "cheese", "butter", "cream", "egg", "chicken", "meat")):
                return False
        if diet == "vegetarian" and any(x in ing_text for x in ("chicken", "beef", "pork", "fish", "meat")):
            return False
        allergens = {a.lower() for a in (profile.get("allergies") or [])}
        if allergens and any(a in ing_text for a in allergens):
            return False
        return True

    def search(self, query: str, limit: int = 5, profile: dict | None = None) -> list[dict]:
        """Selective hybrid retrieval: BM25+Rerank for exact/Hinglish/regional; BM25+Nomic Dense for descriptive/negation."""
        q_toks = _tokens(expand_query(query))
        if not q_toks or not self.docs:
            return []
        n_docs = len(self.docs)
        k1, b = 1.5, 0.75
        scored: list[tuple[float, str]] = []

        for doc in self.docs:
            score = 0.0
            dl = doc["len"] or 1
            tf = doc["tf"]
            for t in q_toks:
                f = tf.get(t, 0)
                if f == 0:
                    continue
                df = self.df.get(t, 0)
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                score += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * dl / self.avgdl))
            if score > 0:
                if all(t in doc["title_low"] for t in q_toks[:2]):
                    score *= 1.4
                scored.append((score, doc["id"]))

        scored.sort(key=lambda x: x[0], reverse=True)
        q_phrase = " ".join(q_toks)
        q_restr = self._extract_query_restrictions(query)
        reranked: list[tuple[float, str]] = []
        for score, rid in scored[:25]:
            detail = self.library.recipes.get(rid)
            if not detail or not self._passes_profile(detail, profile, q_restr):
                continue
            doc_title = detail.get("title", "").lower()
            title_hits = sum(1 for t in q_toks if t in doc_title)
            boost = 1.0 + 0.15 * title_hits + (0.35 if q_phrase in doc_title else 0.0)
            reranked.append((score * boost, rid))
        reranked.sort(key=lambda x: x[0], reverse=True)

        bm25_results = [{"score": round(s, 3), "recipe": self.library.recipes[rid]} for s, rid in reranked[:limit]]

        use_hybrid = os.environ.get("NUTRIVANTA_SELECTIVE_HYBRID", "0") != "0" and _DESCRIPTIVE_RE.search(query)
        if use_hybrid:
            vecs = self._load_vecs()
            if vecs:
                try:
                    qv = self._embed_query(query)
                    dense_scored: list[tuple[float, str]] = []
                    q_norm = math.sqrt(sum(x * x for x in qv)) or 1.0
                    for rid, (_, v) in vecs.items():
                        detail = self.library.recipes.get(rid)
                        if not detail or not self._passes_profile(detail, profile, q_restr):
                            continue
                        dot = sum(x * y for x, y in zip(qv, v))
                        v_norm = math.sqrt(sum(y * y for y in v)) or 1.0
                        dense_scored.append((dot / (q_norm * v_norm), rid))
                    dense_scored.sort(reverse=True)
                    rrf_scores: dict[str, float] = {}
                    for rank, (_, rid) in enumerate(reranked[:25], 1):
                        rrf_scores[rid] = rrf_scores.get(rid, 0.0) + 1.0 / (60 + rank)
                    for rank, (_, rid) in enumerate(dense_scored[:25], 1):
                        rrf_scores[rid] = rrf_scores.get(rid, 0.0) + 1.0 / (60 + rank)
                    top_ids = [rid for rid, _ in sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:limit]]
                    return [{"score": round(rrf_scores[rid], 4), "recipe": self.library.recipes[rid]} for rid in top_ids]
                except Exception:
                    pass

        return bm25_results
