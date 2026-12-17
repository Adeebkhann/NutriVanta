"""Automated validation tests for consolidated 13-recipe keto staging collection."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_consolidated_13_recipes():
    rows = [json.loads(l) for l in (ROOT / "keto_recipes_consolidated.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 13
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == 13
    for r in rows:
        ps = r["per_serving"]
        assert ps["energy"] > 0
        pct = (4.0 * ps["carbohydrate"] / ps["energy"]) * 100.0
        assert pct <= 10.0, (r["id"], pct)
