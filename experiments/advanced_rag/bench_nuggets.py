"""Isolated Step 2: Qwen2.5:7b nugget decomposition and claim-level verification."""
import json, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app/backend"))

from nutrivanta.corpus import Corpus, retrieve

QUERIES = [
    ("nutrition", "Why is adequate protein important for older adults on plant-based diets?"),
    ("comparison", "Compare dal and paneer for protein and diabetes."),
    ("recipe", "How to make tomato soup and what is its source?"),
    ("multipart", "What is the role of dietary fibre in adults and how much is recommended?"),
]

corpus = Corpus()

def ollama_chat(prompt: str) -> tuple[str, int, int]:
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps({"model": "qwen2.5:7b", "prompt": prompt, "stream": False}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        d = json.loads(resp.read().decode())
    return d.get("response", ""), d.get("prompt_eval_count", 0), d.get("eval_count", 0)

total_ms = 0.0
total_tok = 0
supported_nuggets = 0
total_nuggets = 0

for kind, q in QUERIES:
    t0 = time.perf_counter()
    passages = retrieve(corpus, q, limit=3)
    ctx = "\n".join(f"[{i+1}] {p.get('original_text', '')[:300]}" for i, p in enumerate(passages))
    prompt = (
        f"Question: {q}\nEvidence:\n{ctx}\n\n"
        "List 2 atomic factual claims (nuggets) that answer the question, each marked [SUPPORTED by #] or [UNSUPPORTED]. Be concise."
    )
    ans, pt, et = ollama_chat(prompt)
    dt = (time.perf_counter() - t0) * 1000
    total_ms += dt
    total_tok += pt + et
    sup = ans.upper().count("[SUPPORTED")
    unsup = ans.upper().count("[UNSUPPORTED")
    supported_nuggets += sup
    total_nuggets += sup + unsup
    print(f"{kind}: passages={len(passages)}, supported={sup}, unsupported={unsup}, tokens={pt+et}, time={dt:.0f}ms")

print(f"TOTAL: nuggets_supported={supported_nuggets}/{total_nuggets}, total_tokens={total_tok}, avg_time={total_ms/len(QUERIES):.0f}ms")
