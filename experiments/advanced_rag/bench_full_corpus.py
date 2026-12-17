"""Isolated Step 3: Persistent full-corpus Nomic index (3,763 recipes), RRF, and nugget precision/recall."""
import json, math, sqlite3, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/backend"))

from nutrivanta.library import RecipeLibrary
from nutrivanta.recipe_rag import RecipeSearchIndex

DB_PATH = Path(__file__).resolve().parent / "recipe_vectors.sqlite3"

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

def embed(text: str) -> list[float]:
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/embeddings",
        data=json.dumps({"model": "nomic-embed-text:latest", "prompt": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())["embedding"]

def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)

lib = RecipeLibrary()
idx = RecipeSearchIndex(lib)

# 1. Build or load persistent SQLite vector index for all 3,763 recipes
t0 = time.perf_counter()
conn = sqlite3.connect(DB_PATH)
conn.execute("CREATE TABLE IF NOT EXISTS vecs (id TEXT PRIMARY KEY, title TEXT, vec TEXT)")
existing = {row[0] for row in conn.execute("SELECT id FROM vecs")}
added = 0
for rid, r in lib.recipes.items():
    if rid in existing:
        continue
    txt = f"{r.get('title', '')} | {', '.join(r.get('cuisines') or [])} | {', '.join(r.get('diet_tags') or [])}"
    conn.execute("INSERT INTO vecs (id, title, vec) VALUES (?, ?, ?)", (rid, r.get("title", ""), json.dumps(embed(txt))))
    added += 1
    if added % 250 == 0:
        conn.commit()
conn.commit()
build_ms = (time.perf_counter() - t0) * 1000
disk_mb = DB_PATH.stat().st_size / (1024 * 1024)

# Reload from disk to verify persistence
t_load = time.perf_counter()
vecs = {rid: (title, json.loads(v)) for rid, title, v in conn.execute("SELECT id, title, vec FROM vecs")}
load_ms = (time.perf_counter() - t_load) * 1000
print(f"INDEX: count={len(vecs)}, newly_embedded={added}, build_or_open={build_ms:.0f}ms, reload={load_ms:.0f}ms, disk={disk_mb:.2f}MB")

def dense_search(q: str, limit: int = 10):
    qv = embed(q)
    scored = [(cosine(qv, v), rid, title) for rid, (title, v) in vecs.items()]
    scored.sort(reverse=True)
    return [{"recipe": {"id": rid, "title": title}} for _, rid, title in scored[:limit]]

def rrf_full(q: str, limit: int = 10):
    bm25_hits = idx.search(q, limit=25)
    dense_hits = dense_search(q, limit=25)
    scores, by_id = {}, {}
    for rank, r in enumerate(bm25_hits, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    for rank, r in enumerate(dense_hits, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    return [by_id[rid] for rid, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:limit]]

def eval_fn(name: str, fn):
    t1 = time.perf_counter()
    r5 = r10 = mrr = ndcg = 0.0
    for q, kw in LABELLED:
        titles = [r["recipe"]["title"].lower() for r in fn(q)]
        if any(kw in t for t in titles[:5]):
            r5 += 1
        if any(kw in t for t in titles[:10]):
            r10 += 1
        for rank, t in enumerate(titles[:10], 1):
            if kw in t:
                mrr += 1.0 / rank
                ndcg += 1.0 / math.log2(rank + 1)
                break
    n = len(LABELLED)
    print(f"{name}: Recall@5={r5/n:.1%}, Recall@10={r10/n:.1%}, MRR={mrr/n:.3f}, nDCG@10={ndcg/n:.3f}, Time={(time.perf_counter()-t1)*1000:.0f}ms")

eval_fn("BM25+Rerank", lambda q: idx.search(q, limit=10))
eval_fn("Full-Corpus Dense", dense_search)
eval_fn("Full-Corpus RRF", rrf_full)

# Semantic-only query test
sem_q = "creamy dairy-free sandwich spread"
print("SEMANTIC_ONLY_BM25:", [r["recipe"]["title"] for r in idx.search(sem_q, limit=3)])
print("SEMANTIC_ONLY_DENSE:", [r["recipe"]["title"] for r in dense_search(sem_q, limit=3)])
