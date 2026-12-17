"""Automated validation tests for Keto Batch 2 consolidated staging dataset."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"
B1 = ROOT / "keto_batch1.jsonl"
B2 = ROOT / "keto_batch2.jsonl"


def test_keto_batch2_staging_completeness_and_consistency():
    assert B2.is_file(), "keto_batch2.jsonl must exist"
    b1_ids = {json.loads(l)["food_id"] for l in B1.read_text(encoding="utf-8").splitlines() if l.strip()}
    rows = [json.loads(l) for l in B2.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == 60
    seen: set[str] = set()
    for r in rows:
        fid = r["food_id"]
        assert fid not in seen, f"Duplicate food_id in Batch 2: {fid}"
        assert fid not in b1_ids, f"Duplicate food_id from Batch 1: {fid}"
        seen.add(fid)
        assert r["source"] in ("usda_sr", "usda_ff", "cofid")
        assert r["licence"] in ("CC0 / Public Domain", "OGL v3.0")
        assert r["state"] in ("raw", "cooked", "unspecified")
        nutr = r["nutrients_per_100g"]
        assert nutr.get("energy") is not None
        nc = r["net_carbs_g"]
        if r["source"] == "cofid":
            assert r["carb_definition"] == "available_excl_fibre"
            assert nc == nutr.get("carbohydrate")
        else:
            assert r["carb_definition"] == "total_by_difference_incl_fibre"
            if nutr.get("carbohydrate") is not None and nutr.get("fibre") is not None:
                assert nc == round(nutr["carbohydrate"] - nutr["fibre"], 2)
        if nc is None:
            assert r["keto_class"] == "insufficient_data"
        elif nc <= 5.0:
            assert r["keto_class"] == "keto_compatible"
        elif nc <= 15.0:
            assert r["keto_class"] == "portion_dependent"
        else:
            assert r["keto_class"] == "usually_unsuitable"
