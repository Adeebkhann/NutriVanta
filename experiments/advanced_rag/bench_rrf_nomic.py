"""Isolated Step 1: Baseline BM25+Rerank vs RRF (BM25 + Nomic dense embeddings)."""
import json, math, os, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/backend"))

from nutrivanta.library import RecipeLibrary
from nutrivanta.recipe_rag import RecipeSearchIndex

LABELLED = [
    ("palak paneer kaise banaye", "palak"),
    ("tomato soup recipe", "tomato"),
    ("khara pongal recipe", "pongal"),
    ("tadka dhal recipe", "dhal"),
    ("scrambled eggs recipe", "scrambled"),
    ("vegan mayonnaise recipe", "mayonnaise"),
    ("aloo gobi ingredients", "aloo"),
    ("chicken curry recipe", "chicken"),
]

_EMBED_CACHE: dict[str, list[float]] = {}

def embed(text: str) -> list[float]:
    if text in _EMBED_CACHE:
        return _EMBED_CACHE[text]
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/embeddings",
        data=json.dumps({"model": "nomic-embed-text:latest", "prompt": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        vec = json.loads(resp.read().decode())["embedding"]
    _EMBED_CACHE[text] = vec
    return vec

def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)

lib = RecipeLibrary()
idx = RecipeSearchIndex(lib)

def eval_method(name: str, fn):
    t0 = time.perf_counter()
    r5 = r10 = mrr = ndcg = 0.0
    for q, kw in LABELLED:
        res = fn(q)
        titles = [r["recipe"]["title"].lower() for r in res]
        if any(kw in t for t in titles[:5]):
            r5 += 1
        if any(kw in t for t in titles[:10]):
            r10 += 1
        for rank, t in enumerate(titles[:10], 1):
            if kw in t:
                mrr += 1.0 / rank
                ndcg += 1.0 / math.log2(rank + 1)
                break
    dt = (time.perf_counter() - t0) * 1000
    n = len(LABELLED)
    print(f"{name}: Recall@5={r5/n:.1%}, Recall@10={r10/n:.1%}, MRR={mrr/n:.3f}, nDCG@10={ndcg/n:.3f}, Time={dt:.1f}ms")

def rrf_nomic(q: str):
    bm25_hits = idx.search(q, limit=25)
    try:
        qv = embed(q)
        dense_hits = sorted(
            bm25_hits,
            key=lambda r: cosine(qv, embed(r["recipe"]["title"])),
            reverse=True,
        )
    except Exception:
        dense_hits = bm25_hits
    scores, by_id = {}, {}
    for rank, r in enumerate(bm25_hits, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    for rank, r in enumerate(dense_hits, 1):
        rid = r["recipe"]["id"]
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    return [by_id[rid] for rid, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:10]]

eval_method("Baseline BM25+Rerank", lambda q: idx.search(q, limit=10))
eval_method("RRF (BM25 + Nomic, cold)", rrf_nomic)
eval_method("RRF (BM25 + Nomic, cached)", rrf_nomic)
print("EMBED_CACHE_SIZE:", len(_EMBED_CACHE))
