"""Validation and provenance tests for Keto Batch 1 staging dataset."""
import json
from pathlib import Path

STAGING = Path(__file__).resolve().parents[3] / "data/food/staging/keto_batch1.jsonl"


def test_keto_batch1_staging_provenance_and_net_carbs():
    assert STAGING.is_file(), "keto_batch1.jsonl must exist"
    rows = [json.loads(l) for l in STAGING.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 11
    by_id = {r["food_id"]: r for r in rows}
    assert by_id["usda_sr-168440"]["candidate"] == "new zealand spinach"
    assert by_id["usda_sr-168462"]["candidate"] == "spinach (ordinary)"
    assert by_id["usda_sr-169414"]["candidate"] == "flaxseed_seeds"
    assert by_id["usda_sr-167702"]["candidate"] == "flaxseed_oil"
    for r in rows:
        assert r["food_id"] and r["source"] in ("usda_sr", "usda_ff", "cofid")
        assert r["match_type"] in ("exact", "equivalent")
        assert r["licence"] in ("CC0 / Public Domain", "OGL v3.0")
        nutr = r["nutrients_per_100g"]
        assert nutr.get("energy") is not None
        if r["source"] == "cofid":
            assert r["carb_definition"] == "available_excl_fibre"
            assert r["net_carbs_g"] == nutr.get("carbohydrate")
        else:
            assert r["carb_definition"] == "total_by_difference_incl_fibre"
            if nutr.get("carbohydrate") is not None and nutr.get("fibre") is not None:
                assert r["net_carbs_g"] == round(nutr["carbohydrate"] - nutr["fibre"], 2)
