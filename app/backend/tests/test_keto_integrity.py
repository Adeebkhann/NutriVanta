"""The stored keto figures are a copy. Everything that shows a figure or a class works from the canonical food tables."""
import json
from pathlib import Path

from nutrivanta.composition import Composition
from nutrivanta.first_party_keto import recalculate
from nutrivanta.library import RecipeLibrary

FILE = Path(__file__).resolve().parents[3] / "data/food/first_party/keto_recipes.jsonl"


def rows():
    return [json.loads(line) for line in FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_stored_figures_equal_the_figures_worked_out_again_from_the_food_tables():
    comp = Composition()
    stored = rows()
    fresh = {r["id"]: r for r in recalculate(stored, comp)}
    assert fresh and len(fresh) == len(stored)  # none dropped for a missing record
    for r in stored:
        f = fresh[r["id"]]
        assert f["per_serving"] == r["per_serving"] and f["carb_energy_pct"] == r["carb_energy_pct"] and f["keto_class"] == r["keto_class"], r["id"]


def test_a_stale_stored_figure_is_replaced_not_shown():
    comp = Composition()
    stale = {**rows()[0], "per_serving": {"energy": 1.0}, "carb_energy_pct": 99.0, "keto_class": "portion_dependent"}
    fresh = recalculate([stale], comp)[0]
    assert fresh["per_serving"]["energy"] > 100 and fresh["carb_energy_pct"] < 10 and fresh["keto_class"] == "keto_compatible"


def test_a_row_with_an_unknown_food_record_is_left_out_rather_than_shown_with_an_old_figure():
    bad = {**rows()[0], "ingredients": [{"food_id": "no-such-food", "name": "x", "grams": 10}]}
    assert recalculate([bad], Composition()) == []


def test_the_library_estimate_comes_from_the_ingredients_not_the_stored_copy():
    library, comp = RecipeLibrary(), Composition()
    library.recipes["FP-IND-VEG-01"]["per_serving"] = {"energy": 1.0, "protein": 1.0, "carbohydrate": 99.0, "fat": 1.0, "fibre": 1.0}
    library.add_estimates(comp)
    e = library.estimates["FP-IND-VEG-01"]
    assert e["available"] and e["weighed"] and 400 < e["per_serving"][0] < 500
    assert e["per_serving"][8] is not None and e["per_serving"][9] is not None  # saturated fat and sodium come from the tables too
    assert library.recipes["FP-IND-VEG-01"]["keto_class"] == "keto_compatible"
    assert all(not library.estimates[r]["available"] for r, rec in library.recipes.items() if rec["source"]["name"] == "Forkue" and not rec.get("_fp_ingredients"))
