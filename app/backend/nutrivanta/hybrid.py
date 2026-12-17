"""Optional semantic retrieval: a local embedding model, a cached vector index, and rank fusion with the keyword ranking.

The embedding model (default nomic-embed-text, Apache-2.0, run by the same local Ollama) is used only to FIND passages. Everything
downstream is unchanged: only eligible, citable passages are indexed, and every answer sentence is still checked against its quote.
If the embedding model is missing the system falls back to keyword retrieval and says so in /api/about.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import httpx

from .corpus import Corpus, pick, rank_keyword

CACHE_DIR = Path(os.environ.get("NUTRIVANTA_CACHE_DIR", Path(__file__).resolve().parents[1] / "var"))
DOC_PREFIX, QUERY_PREFIX = "search_document: ", "search_query: "


class Embedder:
    def __init__(self, url: str | None = None, model: str | None = None, timeout: float = 120.0):
        self.url = (url or os.environ.get("NUTRIVANTA_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model = model or os.environ.get("NUTRIVANTA_EMBED_MODEL", "nomic-embed-text")
        self.timeout = timeout

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 16):
            reply = httpx.post(f"{self.url}/api/embed", json={"model": self.model, "input": texts[i:i + 16]}, timeout=self.timeout)
            reply.raise_for_status()
            out += reply.json()["embeddings"]
        return out


def _unit(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class VectorIndex:
    @classmethod
    def from_cache(cls, corpus: Corpus, embedder: Embedder | None = None, cache_dir: Path = CACHE_DIR) -> "VectorIndex | None":
        """The index only if every passage is already embedded (no slow build at start-up); otherwise None and keyword retrieval is used."""
        embedder = embedder or Embedder()
        path = cache_dir / f"embeddings-{embedder.model.replace(':', '_')}.json"
        if not path.is_file():
            return None
        try:
            cache = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        for cid, chunk in corpus.chunks.items():
            h = hashlib.sha256(cls._document(corpus, chunk).encode("utf-8")).hexdigest()[:16]
            if cid not in cache or cache[cid]["h"] != h:
                return None
        return cls(corpus, embedder, cache_dir)

    def __init__(self, corpus: Corpus, embedder: Embedder | None = None, cache_dir: Path = CACHE_DIR):
        self.embedder = embedder or Embedder()
        self.vectors: dict[str, list[float]] = {}
        texts = {cid: self._document(corpus, c) for cid, c in corpus.chunks.items()}
        path = cache_dir / f"embeddings-{self.embedder.model.replace(':', '_')}.json"
        cache: dict[str, dict] = {}
        if path.is_file():
            try:
                cache = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cache = {}
        todo = []
        for cid, text in texts.items():
            h = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
            if cid in cache and cache[cid]["h"] == h:
                self.vectors[cid] = cache[cid]["v"]
            else:
                todo.append((cid, h, text))
        if todo:
            for (cid, h, _), v in zip(todo, self.embedder.embed([t for _, _, t in todo])):
                v = [round(x, 5) for x in _unit(v)]
                self.vectors[cid] = v
                cache[cid] = {"h": h, "v": v}
            cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({c: cache[c] for c in texts}), encoding="utf-8")

    @staticmethod
    def _document(corpus: Corpus, chunk: dict) -> str:
        source = corpus.sources[chunk["source_id"]]
        return f"{DOC_PREFIX}{source['title']}. {chunk.get('section_heading') or ''}. {chunk['original_text'][:1800]}"

    def search(self, question: str, k: int = 20) -> list[tuple[str, float]]:
        q = _unit(self.embedder.embed([QUERY_PREFIX + question])[0])
        scored = [(cid, sum(a * b for a, b in zip(q, v))) for cid, v in self.vectors.items()]
        scored.sort(key=lambda x: -x[1])
        return scored[:k]


RRF_K = 60
MIN_SIMILARITY = 0.6    # fixed from the dev sets before the test split was looked at; see tests/eval


def rank_hybrid(corpus: Corpus, index: VectorIndex, question: str, depth: int = 20, min_similarity: float = MIN_SIMILARITY) -> list[str]:
    keyword = rank_keyword(corpus, question)[:depth]
    semantic = [(cid, s) for cid, s in index.search(question, depth) if s >= min_similarity]
    fused: dict[str, float] = {}
    for rank, cid in enumerate(keyword):
        fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    for rank, (cid, _) in enumerate(semantic):
        fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    return sorted(fused, key=lambda cid: (-fused[cid], cid))


def retrieve_hybrid(corpus: Corpus, index: VectorIndex, question: str, limit: int = 5, per_source: int = 2,
                    min_similarity: float = MIN_SIMILARITY) -> list[dict]:
    return pick(corpus, rank_hybrid(corpus, index, question, min_similarity=min_similarity), limit, per_source)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["build"]:
        import time
        started = time.time()
        index = VectorIndex(Corpus())
        print(f"Embedded {len(index.vectors)} passages with {index.embedder.model} in {time.time() - started:.0f}s.")
    else:
        print("usage: python -m nutrivanta.hybrid build")
