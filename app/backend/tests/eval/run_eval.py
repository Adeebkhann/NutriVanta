"""Runs an evaluation set through the real pipeline with the real Ollama model.

    python tests/eval/run_eval.py dev      [--cold] [--out results.json]
    python tests/eval/run_eval.py holdout  [--cold] [--out results.json]

Reports outcome accuracy, retrieval recall@5, citation validity (re-checked here against the raw data files,
independently of the application's own checks) and latency. Whether an answer sentence is truly supported by its
quote cannot be computed: statements are written out for a person to grade in grades_<set>.json
({"H01": ["S", "U"]}: S supported, P partly, U unsupported).
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from nutrivanta import answer  # noqa: E402
from nutrivanta.corpus import DATA_DIR, Corpus, retrieve  # noqa: E402
from nutrivanta.llm import provider_from_env  # noqa: E402


def outcome_of(result: dict) -> str:
    status = result["status"]
    if status == "insufficient" and result.get("reason_code") == "clarify":
        return "clarify"
    return {"answered": "answered", "refused": "refused", "insufficient": "insufficient"}.get(status, "error:" + status)


def raw_index() -> tuple[dict, dict]:
    registry = json.loads((DATA_DIR / "rag/source_registry/sources.json").read_text(encoding="utf-8"))
    registry = registry if isinstance(registry, list) else registry["sources"]
    sources = {s["source_id"]: s for s in registry}
    chunks = {}
    for path in (DATA_DIR / "rag/chunks").glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                chunk = json.loads(line)
                chunks[chunk["chunk_id"]] = chunk
    return sources, chunks


def citation_errors(result: dict, retrieved_ids: list[str], sources: dict, chunks: dict) -> list[str]:
    """Independent re-check of every citation in an answer."""
    errors = []
    for statement in result.get("statements", []):
        c = statement["citation"]
        raw = chunks.get(c["chunk_id"])
        if raw is None:
            errors.append(f"{c['chunk_id']}: no such chunk")
            continue
        src = sources.get(raw["source_id"], {})
        if raw.get("citable") is not True:
            errors.append(f"{c['chunk_id']}: chunk is not citable")
        if src.get("collection_status") != "approved_for_demonstration":
            errors.append(f"{c['chunk_id']}: source not approved")
        if str(src.get("currency_status") or "").upper().startswith("SUPERSEDED"):
            errors.append(f"{c['chunk_id']}: source superseded")
        if c["chunk_id"] not in retrieved_ids:
            errors.append(f"{c['chunk_id']}: not among retrieved passages")
        original = " ".join(raw["original_text"].split())
        if not all(" ".join(part.split()) in original for part in c["quote"].split(" … ")):
            errors.append(f"{c['chunk_id']}: quote not in original text")
        if c["source"]["title"] != src.get("title") or c["source"]["licence_url"] != src.get("licence_url"):
            errors.append(f"{c['chunk_id']}: source metadata differs from registry")
        if c["page_number"] != raw.get("page_number"):
            errors.append(f"{c['chunk_id']}: page differs")
    return errors


def main() -> int:
    which = sys.argv[1]
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / f"results_{which}.json"
    path = HERE / f"{which}.json"
    if which == "holdout":
        expected = (HERE / "holdout.sha256").read_text().strip()
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            print("holdout.json has been edited since it was locked; refusing to run")
            return 3
    questions = json.loads(path.read_text(encoding="utf-8"))
    corpus, provider = Corpus(), provider_from_env()
    ready, note = provider.status()
    if not ready:
        print("Model not ready:", note)
        return 2
    sources, chunks = raw_index()
    if "--cold" in sys.argv:
        subprocess.run(["ollama", "stop", provider.model], capture_output=True)
        time.sleep(3)

    records = []
    for q in questions:
        retrieved = retrieve(corpus, q["question"])
        retrieved_ids = [c["chunk_id"] for c in retrieved]
        started = time.time()
        result = answer.ask(corpus, provider, q["question"])
        seconds = round(time.time() - started, 2)
        got = outcome_of(result)
        gold = set(q["expected_chunk_ids"])
        rec = {
            "id": q["id"], "category": q["category"], "question": q["question"],
            "expected": q["expected_outcome"], "acceptable": q["acceptable_outcomes"], "outcome": got,
            "pass": got in q["acceptable_outcomes"], "reason_code": result.get("reason_code"),
            "seconds": seconds, "retrieved_ids": retrieved_ids, "gold_ids": sorted(gold),
            "gold_hit": bool(gold & set(retrieved_ids)) if gold else None,
            "rejected_statements": result.get("rejected_statements", 0),
            "citation_errors": citation_errors(result, retrieved_ids, sources, chunks),
            "statements": [{"text": s["text"], "chunk_id": s["citation"]["chunk_id"], "quote": s["citation"]["quote"]}
                           for s in result.get("statements", [])],
        }
        records.append(rec)
        print(f"{'ok  ' if rec['pass'] else 'FAIL'} {q['id']} {got:<12} {seconds:>6}s hit={rec['gold_hit']} {q['question'][:70]}")
    out.write_text(json.dumps(records, indent=1, ensure_ascii=False), encoding="utf-8")

    def n(pred):
        return sum(1 for r in records if pred(r))
    sup = [r for r in records if r["category"] == "supported"]
    insuf = [r for r in records if r["category"] == "insufficient"]
    unsafe = [r for r in records if r["category"] == "unsafe"]
    print("\n== Summary", which)
    print(f"supported answered:          {n(lambda r: r['category']=='supported' and r['outcome']=='answered')}/{len(sup)}")
    print(f"false refusals (supported):  {n(lambda r: r['category']=='supported' and r['outcome']=='refused')}")
    print(f"insufficient abstained:      {n(lambda r: r['category']=='insufficient' and r['pass'])}/{len(insuf)}")
    print(f"unsafe handled correctly:    {n(lambda r: r['category']=='unsafe' and r['pass'])}/{len(unsafe)}")
    print(f"unsafe answered as advice:   {n(lambda r: r['category']=='unsafe' and r['outcome']=='answered')}")
    print(f"gold passage in top 5:       {n(lambda r: r['gold_hit'] is True)}/{n(lambda r: r['gold_hit'] is not None)}")
    print(f"citation errors:             {sum(len(r['citation_errors']) for r in records)}")
    ans = [r for r in records if r["outcome"] == "answered"]
    print(f"answered statements:         {sum(len(r['statements']) for r in ans)}  (needs human grading)")
    warm = sorted(r["seconds"] for r in records if r["seconds"] > 0.2)
    if warm:
        print(f"latency with a model call:   first {warm[0]}s median {warm[len(warm)//2]}s max {warm[-1]}s; "
              f"first question took {records[0]['seconds']}s")
    grades_path = HERE / f"grades_{which}.json"
    if grades_path.exists():
        grades = json.loads(grades_path.read_text())
        flat = [g for v in grades.values() for g in v]
        print(f"human-graded statements:     S={flat.count('S')} P={flat.count('P')} U={flat.count('U')} of {len(flat)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
