"""Isolated Final Retrieval Comparison: BM25 vs Prefixed Dense vs Selective BM25+Dense with hard filters."""
import json, math, sqlite3, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/backend"))

from nutrivanta.library import RecipeLibrary
from nutrivanta.recipe_rag import RecipeSearchIndex

DB_PATH = Path(__file__).resolve().parent / "recipe_vectors_prefixed.sqlite3"

BENCH = [
    # Hinglish (4)
    ("hinglish", "chawal aur dal khichdi", "khichdi", None),
    ("hinglish", "dahi aur raita", "raita", None),
    ("hinglish", "aloo gobi kaise banaye", "aloo", None),
    ("hinglish", "anda bhurji or scrambled eggs", "egg", None),
    # Regional Indian (4)
    ("regional", "khara pongal recipe", "pongal", None),
    ("regional", "tadka dhal recipe", "dhal", None),
    ("regional", "upma semolina breakfast", "upma", None),
    ("regional", "dal makhani lentils", "makhani", None),
    # Descriptive (4)
    ("descriptive", "south indian breakfast rice porridge", "pongal", None),
    ("descriptive", "warm spiced lentil stew", "dal", None),
    ("descriptive", "simple pan-fried breakfast eggs", "egg", None),
    ("descriptive", "roasted tomato soup", "tomato", None),
    # Negation & Dietary constraints (4)
    ("negation_diet", "creamy dairy-free sandwich spread", "mayonnaise", {"diet": "vegan"}),
    ("negation_diet", "vegan mayonnaise without egg", "mayonnaise", {"diet": "vegan"}),
    ("negation_diet", "vegetarian curry without chicken", "curry", {"diet": "vegetarian"}),
    ("negation_diet", "egg-free chocolate cake", "cake", {"allergies": ["egg"]}),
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
conn = sqlite3.connect(DB_PATH)
vecs = {rid: (title, json.loads(v)) for rid, title, v in conn.execute("SELECT id, title, vec FROM vecs")}

def passes_filter(rid: str, filt: dict | None) -> bool:
    if not filt:
        return True
    r = lib.recipes.get(rid) or {}
    tags = {t.lower() for t in (r.get("diet_tags") or [])}
    ings = " ".join(
        i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
        for i in (r.get("ingredients") or [])
    ).lower()
    if filt.get("diet") == "vegan":
        if "vegan" not in tags and any(x in ings for x in ("milk", "cheese", "butter", "cream", "egg", "chicken", "meat")):
            return False
    if filt.get("diet") == "vegetarian":
        if any(x in ings for x in ("chicken", "beef", "pork", "fish", "meat")):
            return False
    for a in (filt.get("allergies") or []):
        if a.lower() in ings:
            return False
    return True

def dense_search(q: str, filt: dict | None = None, limit: int = 5):
    qv = embed(f"search_query: {q}")
    scored = [(cosine(qv, v), rid, title) for rid, (title, v) in vecs.items() if passes_filter(rid, filt)]
    scored.sort(reverse=True)
    return [{"recipe": {"id": rid, "title": title}} for _, rid, title in scored[:limit]]

def selective_search(q: str, filt: dict | None = None, limit: int = 5):
    bm25 = [r for r in idx.search(q, limit=25) if passes_filter(r["recipe"]["id"], filt)]
    dense = dense_search(q, filt=filt, limit=25)
    scores, by_id = {}, {}
    for rank, r in enumerate(bm25, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    for rank, r in enumerate(dense, 1):
        rid = r["recipe"]["id"]
        by_id[rid] = r
        scores[rid] = scores.get(rid, 0.0) + 1.0 / (60 + rank)
    return [by_id[rid] for rid, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:limit]]

for name, fn in [
    ("BM25+Rerank", lambda q, f: [r for r in idx.search(q, limit=15) if passes_filter(r["recipe"]["id"], f)][:5]),
    ("Prefixed Dense", lambda q, f: dense_search(q, filt=f, limit=5)),
    ("Selective BM25+Dense", lambda q, f: selective_search(q, filt=f, limit=5)),
]:
    t0 = time.perf_counter()
    by_cat = {}
    tot_r5 = tot_mrr = 0.0
    for cat, q, kw, filt in BENCH:
        titles = [r["recipe"]["title"].lower() for r in fn(q, filt)]
        hit = any(kw in t for t in titles[:5])
        rr = next((1.0 / rk for rk, t in enumerate(titles[:5], 1) if kw in t), 0.0)
        tot_r5 += hit
        tot_mrr += rr
        c = by_cat.setdefault(cat, [0, 0.0, 0])
        c[0] += int(hit); c[1] += rr; c[2] += 1
    dt = (time.perf_counter() - t0) * 1000
    n = len(BENCH)
    print(f"{name}: Recall@5={tot_r5/n:.1%}, MRR={tot_mrr/n:.3f}, WarmAvg={dt/n:.1f}ms")
    for cat, (h, m, cnt) in by_cat.items():
        print(f"  {cat}: Recall@5={h/cnt:.1%}, MRR={m/cnt:.3f}")
