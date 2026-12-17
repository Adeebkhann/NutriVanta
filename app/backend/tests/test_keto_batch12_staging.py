"""Automated validation tests for Batch 12 ingredient_measurements.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_ingredient_measurements_provenance():
    data = json.loads((ROOT / "ingredient_measurements.json").read_text(encoding="utf-8"))
    assert data["total_foods_with_portions"] > 0
    assert data["total_portion_records"] > 0
    for r in data["records"][:20]:
        assert r["food_id"] and r["licence"] in ("CC0 / Public Domain", "OGL v3.0")
        assert len(r["portions"]) > 0
