"""Automated validation tests for Keto Recipe Intelligence staging dataset."""
import json
from pathlib import Path

STAGING = Path(__file__).resolve().parents[3] / "data/food/staging/keto_recipes.jsonl"


def test_keto_recipes_staging_provenance_and_nutrition():
    assert STAGING.is_file(), "keto_recipes.jsonl must exist"
    rows = [json.loads(l) for l in STAGING.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) > 0
    seen: set[str] = set()
    for r in rows:
        rid = r["id"]
        assert rid not in seen
        seen.add(rid)
        assert r["keto_class"] == "keto_compatible"
        assert r["keto_category"] in ("vegetarian", "egg", "non_vegetarian")
        assert rid.startswith("WB-")
        assert r["per_serving"]["energy"] is not None
