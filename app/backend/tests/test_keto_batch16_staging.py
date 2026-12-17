"""Automated validation tests for Batch 16 external keto recipe staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch16_staging():
    summary = json.loads((ROOT / "keto_batch16_summary.json").read_text(encoding="utf-8"))
    assert summary["unitools_inspected"] == 501
    rows = [json.loads(l) for l in (ROOT / "keto_recipes_batch16.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == summary["staged_count"]
    for r in rows:
        assert r["id"].startswith("UT-")
        assert r["source"]["licence"] == "CC BY-SA 4.0"
        assert r["keto_class"] in ("keto_compatible", "portion_dependent")
        assert r["per_serving"]["energy"] > 0
