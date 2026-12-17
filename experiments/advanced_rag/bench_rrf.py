"""Isolated Advanced RAG experiment: Baseline BM25 vs RRF (Reciprocal Rank Fusion)."""
import sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/backend"))

from nutrivanta.library import RecipeLibrary
from nutrivanta.recipe_rag import RecipeSearchIndex, _tokens
from nutrivanta.rag_query import expand_query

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

lib = RecipeLibrary()
idx = RecipeSearchIndex(lib)

def eval_method(name: str, fn):
    t0 = time.perf_counter()
    r5 = r10 = mrr = 0.0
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
                break
    dt = (time.perf_counter() - t0) * 1000
    n = len(LABELLED)
    print(f"{name}: Recall@5={r5/n:.1%}, Recall@10={r10/n:.1%}, MRR={mrr/n:.3f}, Time={dt:.1f}ms")

def rrf_search(q: str):
    bm25_hits = idx.search(q, limit=20)
    q_toks = set(_tokens(expand_query(q)))
    title_hits = sorted(
        bm25_hits,
        key=lambda r: sum(1 for t in q_toks if t in r["recipe"]["title"].lower()),
        reverse=True,
    )
    scores = {}
    by_id = {}
    for rank, r in enumerate(bm25_hits, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    for rank, r in enumerate(title_hits, 1):
        rid = r["recipe"]["id"]
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    return [by_id[rid] for rid, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:10]]

eval_method("Baseline BM25+Rerank", lambda q: idx.search(q, limit=10))
eval_method("RRF (BM25 + Title)", rrf_search)
