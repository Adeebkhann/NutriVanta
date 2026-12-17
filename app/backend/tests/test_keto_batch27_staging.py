"""Automated validation tests for Batch 27 Forkue string-parsed staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch27_staging():
    summary = json.loads((ROOT / "keto_batch27_summary.json").read_text(encoding="utf-8"))
    assert summary["candidates_inspected"] == 215
    rows = [json.loads(l) for l in (ROOT / "keto_recipes_batch27.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == summary["staged_count"]
    for r in rows:
        assert r["id"].startswith("FK-")
        assert r["license"] in ("CC BY 4.0", "CC-BY-4.0")
        assert r["keto_class"] in ("keto_compatible", "portion_dependent")
        assert r["per_serving"]["energy"] > 0
