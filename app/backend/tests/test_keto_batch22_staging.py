"""Automated validation tests for Batch 22 joined Open Recipe Corpus staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch22_join_and_staging():
    summary = json.loads((ROOT / "keto_batch22_summary.json").read_text(encoding="utf-8"))
    assert summary["total_base"] == 3013
    assert summary["joined_en"] == 1561
    assert summary["mismatches"] == 0
    rows = [json.loads(l) for l in (ROOT / "keto_recipes_batch22.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == summary["staged_count"]
    for r in rows:
        assert r["id"].startswith("ORC-")
        assert r["keto_class"] in ("keto_compatible", "portion_dependent")
        assert r["per_serving"]["energy"] > 0
