"""Automated validation tests for Batch 23 Forkue staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch23_forkue_staging():
    summary = json.loads((ROOT / "keto_batch23_summary.json").read_text(encoding="utf-8"))
    assert summary["forkue_inspected"] == 2672
    assert summary["ora_summary"]["recipe_count"] == 54843
    assert (ROOT / "keto_recipes_batch23.jsonl").is_file()
