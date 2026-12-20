"""Retrieval quality on the dev questions of retrieval.json (the locked test split is never touched here).

    python tests/eval/retrieval_eval.py LABEL [hybrid|keyword|new]

For each question the retriever returns up to five passages. Measured: recall (an expected passage is among them), precision
(share of returned passages that are expected), irrelevant rate (returned passages whose text does not match the question's own
pattern), wrong-document rate, and the share of questions where nothing was returned."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from nutrivanta.corpus import Corpus, retrieve  # noqa: E402
from nutrivanta.hybrid import VectorIndex, retrieve_hybrid  # noqa: E402


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    mode = sys.argv[2] if len(sys.argv) > 2 else "hybrid"
    corpus = Corpus()
    index = VectorIndex.from_cache(corpus) if mode != "keyword" else None
    if mode != "keyword" and index is None:
        print("no vector index cache: falling back to keyword retrieval")
        mode = "keyword"
    if mode == "new":
        from nutrivanta.evidence import find_evidence as retriever  # noqa: PLC0415
        run = lambda question: retriever(corpus, index, question)["passages"]
    elif mode == "hybrid":
        run = lambda question: retrieve_hybrid(corpus, index, question)
    else:
        run = lambda question: retrieve(corpus, question)
    rows = []
    for item in json.loads((HERE / "retrieval.json").read_text(encoding="utf-8")):
        if item["split"] != "dev":
            continue
        chunks = run(item["question"])
        ids = [c["chunk_id"] for c in chunks]
        expected = set(item["expected_chunk_ids"])
        pattern = re.compile(item["pattern"], re.I | re.S)
        rows.append({"id": item["id"], "style": item["style"], "question": item["question"], "returned": len(ids),
                     "hit": bool(expected & set(ids)), "relevant": sum(c in expected for c in ids),
                     "irrelevant": sum(not pattern.search(c["original_text"]) for c in chunks),
                     "wrong_doc": sum(c["source_id"] not in item["documents"] for c in chunks)})
    n = len(rows)
    returned = sum(r["returned"] for r in rows)
    summary = {"mode": mode, "questions": n, "recall_at_5": round(sum(r["hit"] for r in rows) / n, 3),
               "precision": round(sum(r["relevant"] for r in rows) / max(returned, 1), 3),
               "irrelevant_rate": round(sum(r["irrelevant"] for r in rows) / max(returned, 1), 3),
               "wrong_document_rate": round(sum(r["wrong_doc"] for r in rows) / max(returned, 1), 3),
               "nothing_returned": round(sum(r["returned"] == 0 for r in rows) / n, 3), "passages_per_question": round(returned / n, 2)}
    (HERE / f"results_retrieval_{label}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
