"""Automated validation tests for Batch 26 Forkue 215-candidate verification."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch26_verification():
    summary = json.loads((ROOT / "keto_batch26_summary.json").read_text(encoding="utf-8"))
    assert summary["candidates_inspected"] == 215
    assert (ROOT / "keto_recipes_batch26.jsonl").is_file()
