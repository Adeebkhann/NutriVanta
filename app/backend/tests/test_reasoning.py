"""The Nutrition Reasoning Engine: arithmetic over recipe estimates, status on every quantity, references quoted from the corpus."""
import json
from pathlib import Path

import pytest

from nutrivanta import reasoning as R
from nutrivanta.composition import Composition
from nutrivanta.library import RecipeLibrary
from nutrivanta.planner import Planner

CHUNKS = Path(__file__).resolve().parents[3] / "data/rag/chunks"


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    lib.add_estimates(Composition())
    return lib


@pytest.fixture(scope="module")
def complete(library):
    ids = [rid for rid in library.recipes if library.nutrition_status(rid) == "complete" and library.estimates[rid]["basis"] == "serving"
           and all(v is not None for v in library.estimates[rid]["per_serving"][:5])]
    assert len(ids) >= 10
    return ids


def unknown_id(library):
    return next(rid for rid in library.recipes if library.nutrition_status(rid) == "unknown")


def test_every_reference_is_a_verbatim_passage_of_its_stored_chunk():
    for name, ref in R.REFERENCES.items():
        if not ref.get("chunk"):
            continue
        source = ref["chunk"].rsplit("-c", 1)[0]
        rows = [json.loads(line) for line in (CHUNKS / f"{source}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        text = next(r["original_text"] for r in rows if r["chunk_id"] == ref["chunk"])
        assert ref["quote"] in text, name
        assert ref["population"] and ref["jurisdiction"] and ref["date"] and ref["india_specific"] is False


def test_a_meal_is_its_per_serving_figures_times_servings(library, complete):
    rid = complete[0]
    one, two = R.meal_nutrients(library, rid, 1), R.meal_nutrients(library, rid, 2)
    assert one["energy"]["status"] == "complete"
    assert two["energy"]["value"] == pytest.approx(2 * one["energy"]["value"], abs=0.2)


def test_an_unknown_dish_is_unknown_never_zero(library, complete):
    q = R.meal_nutrients(library, unknown_id(library), 1)
    assert all(v["value"] is None and v["status"] == "unknown" for v in q.values())
    day = R.day_totals(library, [{"slot": "lunch", "recipe_id": unknown_id(library), "servings": 1}])
    assert day["totals"]["energy"]["value"] is None and day["status"] == "unknown"
    mixed = R.day_totals(library, [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}, {"slot": "dinner", "recipe_id": unknown_id(library), "servings": 1}])
    assert mixed["totals"]["energy"]["status"] == "partial" and mixed["status"] == "partial" and mixed["counted_meals"] == 1
    assert mixed["totals"]["energy"]["value"] == R.meal_nutrients(library, complete[0], 1)["energy"]["value"]


def test_a_day_and_a_week_add_up(library, complete):
    meals = [{"slot": s, "recipe_id": r, "servings": 1} for s, r in zip(("breakfast", "lunch", "dinner"), complete[:3])]
    day = R.day_totals(library, meals)
    assert day["totals"]["energy"]["value"] == pytest.approx(sum(R.meal_nutrients(library, m["recipe_id"], 1)["energy"]["value"] for m in meals), abs=0.3)
    plan_day = {"meals": [{"slot": m["slot"], "recipe": {"id": m["recipe_id"]}, "portion": {"servings": 1}} for m in meals]}
    week = R.week_totals(library, [plan_day, plan_day])
    assert week["totals"]["energy"]["value"] == pytest.approx(2 * day["totals"]["energy"]["value"], abs=0.5)
    assert week["complete_days"] == 2 and week["average_per_complete_day"]["energy"] == pytest.approx(day["totals"]["energy"]["value"], abs=0.5)


def test_adequacy_cites_its_reference_and_names_the_population(library, complete):
    meals = [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}]
    day = R.day_totals(library, meals)
    out = R.adequacy(day, {"health": {}, "age": 30, "weight_kg": 60, "energy": 1800})
    protein = out["protein"]["reference"]
    assert protein["amount"] == pytest.approx(49.8) and protein["india_specific"] is True and protein["caveat"] is None
    assert out["sodium"]["reference"]["amount"] == 2300 and "not specific to India" in out["sodium"]["reference"]["caveat"]
    assert out["fibre"]["reference"]["amount"] == 25 and out["fibre"]["reference"]["jurisdiction"] == "Nordic countries"


def test_a_partial_total_can_exceed_a_maximum_but_never_show_a_shortfall_or_a_safe_margin(library, complete):
    person = {"health": {}, "age": 30, "weight_kg": 60, "energy": 1800}
    partial = R.day_totals(library, [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}, {"slot": "dinner", "recipe_id": unknown_id(library), "servings": 1}])
    assert partial["totals"]["protein"]["status"] == "partial"
    low = {**partial, "totals": {**partial["totals"], "protein": R.quantity(5.0, "partial", 1, 2), "sodium": R.quantity(100.0, "partial", 1, 2)}}
    out = R.adequacy(low, person)
    assert out["protein"]["verdict"] == "unknown" and out["sodium"]["verdict"] == "unknown"  # a lower bound cannot say "below" or "within"
    high = {**partial, "totals": {**partial["totals"], "protein": R.quantity(80.0, "partial", 1, 2), "sodium": R.quantity(3000.0, "partial", 1, 2)}}
    out = R.adequacy(high, person)
    assert out["protein"]["verdict"] == "meets" and out["sodium"]["verdict"] == "above"
    full = {**partial, "totals": {**partial["totals"], "protein": R.quantity(5.0, "complete", 2, 2), "sodium": R.quantity(100.0, "complete", 2, 2)}}
    out = R.adequacy(full, person)
    assert out["protein"]["verdict"] == "below" and out["sodium"]["verdict"] == "within"


def test_no_general_reference_is_applied_to_a_child_or_someone_with_a_recorded_condition(library, complete):
    day = R.day_totals(library, [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}])
    for person in ({"health": {"diabetes": "yes"}, "age": 40, "weight_kg": 70}, {"health": {}, "age": 15, "weight_kg": 50},
                   {"health": {"kidney": "yes"}, "age": 40, "weight_kg": 70}):
        out = R.adequacy(day, person)
        assert all(v["verdict"] == "not_assessed" and v["reason"] for v in out.values())


def test_a_missing_weight_means_protein_is_unknown_not_assumed(library, complete):
    day = R.day_totals(library, [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}])
    out = R.adequacy(day, {"health": {}, "age": 30})
    assert out["protein"]["verdict"] == "unknown"


def test_saturated_fat_limit_is_ten_percent_of_energy(library):
    ref = R.reference_for("saturated_fat", None, 1800)
    assert ref["amount"] == 20.0 and ref["unit"] == "g"
    assert R.reference_for("saturated_fat", None, None) is None


def test_contribution_by_meal_shares_what_is_known(library, complete):
    meals = [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}, {"slot": "dinner", "recipe_id": complete[1], "servings": 1},
             {"slot": "snack", "recipe_id": unknown_id(library), "servings": 1}]
    day = R.day_totals(library, meals)
    shares = R.contribution_by_meal(day, "energy")
    assert shares[2]["share_percent"] is None and shares[2]["status"] == "unknown"
    assert sum(s["share_percent"] for s in shares[:2]) == pytest.approx(100, abs=0.3)


def test_contribution_by_ingredient_adds_up_to_the_dish(library, complete):
    rid = complete[0]
    out = R.contribution_by_ingredient(library, rid, 1, "energy")
    assert out["status"] in ("complete", "partial") and out["items"]
    assert out["total"] == pytest.approx(R.meal_nutrients(library, rid, 1)["energy"]["value"], rel=0.05)
    assert R.contribution_by_ingredient(library, unknown_id(library), 1, "energy")["status"] == "unknown"


def test_compare_gives_per_serving_and_per_100_kcal(library, complete):
    a, b = complete[0], complete[1]
    out = R.compare(library, (a, 1), (b, 2))
    row = {r["nutrient"]: r for r in out["serving"]["rows"]}["protein"]
    assert row["difference"] == pytest.approx(row["b"] - row["a"], abs=0.01)
    per100 = {r["nutrient"]: r for r in out["100kcal"]["rows"]}
    ea = R.serving_values(library, a)[0]
    assert per100["protein"]["a"] == pytest.approx(ea[1] / ea[0] * 100, abs=0.01)
    with_unknown = R.compare(library, (a, 1), (unknown_id(library), 1))
    assert all(r["b"] is None and r["difference"] is None for r in with_unknown["serving"]["rows"])


def test_a_portion_what_if_recalculates_the_dish_and_the_day(library, complete):
    meals = [{"slot": "lunch", "recipe_id": complete[0], "servings": 1}, {"slot": "dinner", "recipe_id": complete[1], "servings": 1}]
    day = R.day_totals(library, meals)
    out = R.what_if_portion(library, complete[0], 1, 2, day, "lunch")
    e = R.meal_nutrients(library, complete[0], 1)["energy"]["value"]
    assert out["change"]["energy"] == pytest.approx(e, abs=0.3)
    assert out["day_after"]["energy"]["value"] == pytest.approx(day["totals"]["energy"]["value"] + e, abs=0.5)


def test_alternatives_are_ranked_only_by_the_objective_and_counted_when_not_rated(library, complete):
    planner = Planner(library)
    prefs = planner.preferences(diet="vegetarian", eggs=True, target=1800)
    base = next(r for r in complete if r in set(planner.ranked("lunch", prefs, [], {})))
    out = R.alternatives(library, planner, (base, 1), "lunch", "more_protein", prefs)
    assert out["status"] == "ok" and out["not_rated"] >= 0
    for opt in out["options"]:
        assert opt["difference"] > 0 and opt["value"] > out["current"]
    assert [o["difference"] for o in out["options"]] == sorted((o["difference"] for o in out["options"]), reverse=True)
    assert R.alternatives(library, planner, (base, 1), "lunch", "healthier", prefs)["status"] == "unsupported"
    nobase = R.alternatives(library, planner, (unknown_id(library), 1), "lunch", "more_protein", prefs)  # nothing to beat: ranked on the figure itself
    assert nobase["status"] == "ok" and nobase["current"] is None and all(o["difference"] is None for o in nobase["options"])
    assert [o["value"] for o in nobase["options"]] == sorted((o["value"] for o in nobase["options"]), reverse=True)


def test_meal_fit_uses_the_planners_own_bounds(library, complete):
    e = R.meal_nutrients(library, complete[0], 1)["energy"]["value"]
    assert R.meal_fit(library, complete[0], 1, e)["status"] == "fits"
    assert R.meal_fit(library, complete[0], 1, e / 3)["status"] == "too_large"
    assert R.meal_fit(library, complete[0], 1, e * 3)["status"] == "too_small"
    assert R.meal_fit(library, unknown_id(library), 1, 500)["status"] == "unknown"


def test_planned_and_recorded_are_kept_apart_and_unrecorded_is_not_eaten(library, complete):
    day = {"meals": [{"slot": s, "recipe": {"id": r}, "portion": {"servings": 1}} for s, r in zip(("breakfast", "lunch", "dinner"), complete[:3])]}
    planned = R.day_totals(library, R.meals_of(day))["totals"]["energy"]["value"]
    none = R.planned_vs_recorded(library, day, None)
    assert none["recorded"] is None and none["recorded_meals"] == 0 and none["planned"]["energy"]["value"] == planned
    record = {"breakfast": {"status": "ate"}, "lunch": {"status": "skipped"}, "dinner": {"status": "replaced", "energy": 400.0, "protein": 12.0}}
    out = R.planned_vs_recorded(library, day, record)
    first = R.meal_nutrients(library, complete[0], 1)["energy"]["value"]
    assert out["recorded"]["energy"]["value"] == pytest.approx(first + 0 + 400.0, abs=0.3)
    assert out["planned"]["energy"]["value"] == planned  # the plan is untouched
    half = R.planned_vs_recorded(library, day, {"breakfast": {"status": "partial", "fraction": 0.5}})
    assert half["recorded"]["energy"]["value"] == pytest.approx(first / 2, abs=0.2) and half["recorded_complete"] is False
