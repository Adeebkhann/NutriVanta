"""Automated tests for Keto Batch 7 measurement register and readiness ranking."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch7_register_and_ranking():
    reg = json.loads((ROOT / "measurement_reference_register.json").read_text(encoding="utf-8"))
    assert reg["ingredient_mappings_count"] > 0
    assert reg["unit_pattern"]
    rank = json.loads((ROOT / "recipe_readiness_ranking.json").read_text(encoding="utf-8"))
    assert rank["total"] == 3763
    assert rank["with_servings"] == 1738
    assert rank["indian_with_servings"] == 83
