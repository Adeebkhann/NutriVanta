"""Validation tests for Keto Batch 6 Indian recipe verification staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch6_report_and_staging():
    rep = json.loads((ROOT / "keto_recipes_indian_batch6_report.json").read_text(encoding="utf-8"))
    assert len(rep) == 9
    for r in rep:
        assert r["id"].startswith("WB-")
        assert r["source"]["licence"] == "CC BY-SA 4.0"
        assert r["keto_class"] == "insufficient_data"
    assert (ROOT / "keto_recipes_indian_batch6.jsonl").is_file()
