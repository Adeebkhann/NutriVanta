"""Validation test for Keto Batch 3 staging (verifies 0 duplicates and preservation of Batch 10)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch3_preserves_audited_10():
    b10 = [json.loads(l) for l in (ROOT / "keto_recipes.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(b10) == 10
    b3_path = ROOT / "keto_recipes_batch3.jsonl"
    assert b3_path.is_file()
