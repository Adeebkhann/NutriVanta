"""Automated validation tests for Batch 32 Indian Kitchen markdown parser staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch32_staging():
    summary = json.loads((ROOT / "keto_batch32_summary.json").read_text(encoding="utf-8"))
    assert summary["total"] == 1359
    assert (ROOT / "keto_recipes_batch32.jsonl").is_file()
