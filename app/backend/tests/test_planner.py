"""The meal planner: scheduling, preferences, exclusions, repetition, swapping and failure cases. No model needed."""
import re

import pytest
from fastapi.testclient import TestClient

from nutrivanta.composition import Composition
from nutrivanta.library import RecipeLibrary
from nutrivanta.planner import SLOT_MEALS, SLOTS, Food, Planner, parse_terms


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    if not lib.recipes:
        pytest.skip("library not built: data/_scripts/build_recipe_library.py")
    lib.add_estimates(Composition())
    return lib


@pytest.fixture(scope="module")
def planner(library):
    return Planner(library)


def dishes(plan):
    return {m["slot"]: m["recipe"]["id"] for m in plan["meals"] if m["recipe"]}


def text_of(library, rid):
    r = library.recipes[rid]
    return " . ".join([r["title"], *r["_lines"], *r["steps"]]).lower()


def test_a_day_has_four_timed_meals_of_the_right_kind(planner, library):
    plan = planner.plan()
    assert [m["slot"] for m in plan["meals"]] == list(SLOTS)
    for meal in plan["meals"]:
        assert set(library.recipes[meal["recipe"]["id"]]["meals"]) & SLOT_MEALS[meal["slot"]]
        assert meal["reasons"] and meal["alternatives"]


def test_meal_times_set_the_order_and_the_start_time(planner, library):
    plan = planner.plan(times={"dinner": "06:00", "breakfast": "09:30"})
    assert [m["slot"] for m in plan["meals"]][0] == "dinner" and plan["meals"][1]["time"] == "09:30"
    assert Planner.start_by("00:10", 30) == "23:40 the day before" and Planner.start_by("08:00", None) is None


def test_the_same_request_gives_the_same_day(planner):
    assert dishes(planner.plan(variation=3)) == dishes(planner.plan(variation=3))


@pytest.mark.parametrize("cuisine", ["Indian", "South Indian", "Italian"])
def test_chosen_cuisines_are_kept(planner, library, cuisine):
    for rid in dishes(planner.plan(cuisines=[cuisine])).values():
        assert cuisine in library.recipes[rid]["cuisines"]


def test_vegan_and_cooking_time_are_applied(planner, library):
    plan = planner.plan(diet="vegan", max_minutes=60)
    assert dishes(plan)
    for rid in dishes(plan).values():
        assert "Vegan" in library.recipes[rid]["diet"] and 0 < library.recipes[rid]["total_minutes"] <= 60


def test_likes_and_available_ingredients_are_preferred_and_explained(planner, library):
    plan = planner.plan(have="chickpea")
    hits = [m for m in plan["meals"] if m["recipe"] and "chickpea" in text_of(library, m["recipe"]["id"])]
    assert hits and any("you have" in reason for reason in hits[0]["reasons"])
    assert planner.plan(likes="durian")["not_used"] == ["durian"]


@pytest.mark.parametrize("excluded,pattern", [
    ("onion", r"\b(onions?|shallots?|scallions?)\b"),
    ("garlic", r"\bgarlic\b"),
    ("chilli", r"\b(chill?i(es)?|chiles?|cayenne|jalape\w+|paprika)\b"),
    ("nuts", r"\b(almonds?|cashews?|walnuts?|pistachios?|pecans?|hazelnuts?|peanuts?|groundnuts?)\b"),
])
def test_excluded_ingredients_never_appear_in_dishes_or_alternatives(planner, library, excluded, pattern):
    for variation in range(4):
        plan = planner.plan(excluded=excluded, variation=variation, everyday=False)
        cards = [m["recipe"] for m in plan["meals"] if m["recipe"]] + [a for m in plan["meals"] for a in m["alternatives"]]
        assert cards
        for card in cards:
            assert not re.search(pattern, text_of(library, card["id"])), card["title"]
    assert plan["exclusions"][0]["removed"] > 0


def test_dairy_exclusion_covers_named_dairy_foods_but_not_coconut_milk(planner, library):
    for variation in range(4):
        for rid in dishes(planner.plan(excluded="dairy", variation=variation)).values():
            assert "milk" not in library.recipes[rid]["allergens"]
            assert not re.search(r"\b(ghee|paneer|cheese|yogh?urt|curd|parmesan|feta)\b", text_of(library, rid))
    assert not Food("dairy").in_line(frozenset({"coconut"}))


def test_unknown_contents_are_never_assumed_free_of_an_excluded_food(planner, library):
    stock = next(rid for rid, r in library.recipes.items() if "stock" in r["unknown_contents"])
    base = {"diet": "vegetarian", "eggs": False, "cuisines": [], "excluded": [Food("okra")], "likes": [], "have": [],
            "max_minutes": 0, "everyday": False, "variation": 0, "dislikes": [], "favourites": [],
            "favourite_ids": set(), "preferred_cuisines": [], "keto": False, "make_ahead": False}
    assert any("not known" in why for why in planner.blockers(stock, "lunch", base))
    for rid in dishes(planner.plan(excluded="okra")).values():
        assert not planner.unconfirmed(library.recipes[rid])


def test_words_and_regional_names_are_read(planner):
    assert parse_terms("no onion garlic, Bhindi and capsicum") == ["onion", "garlic", "bhindi", "capsicum"]
    assert parse_terms("bell pepper") == ["bell pepper"]
    assert Food("bhindi").in_line(frozenset({"okra"}))
    plan = planner.plan(excluded="onoin")
    assert plan["exclusions"] == [{"food": "onoin", "removed": 0}]


def test_no_dish_is_repeated_in_a_day(planner, library):
    for variation in range(12):
        picks = list(dishes(planner.plan(variation=variation)).values())
        assert len({Planner.family(library.recipes[p]) for p in picks}) == len(picks)


def test_a_new_day_prefers_dishes_not_yet_shown(planner):
    first = dishes(planner.plan())
    second = dishes(planner.plan(shown=list(first.values()), variation=1))
    assert not set(first.values()) & set(second.values())


def test_swap_changes_only_that_meal_and_rechecks_the_restrictions(planner, library):
    prefs = {"excluded": "garlic"}
    day = dishes(planner.plan(**prefs))
    shown = list(day.values())
    for _ in range(6):
        swapped = dishes(planner.plan(**prefs, keep=day, swap="lunch", shown=shown))
        assert swapped["lunch"] != day["lunch"] and {s: r for s, r in swapped.items() if s != "lunch"} == \
            {s: r for s, r in day.items() if s != "lunch"}
        assert "garlic" not in text_of(library, swapped["lunch"])
        day = swapped
        shown.append(day["lunch"])


def test_choosing_an_alternative_is_checked_too(planner, library):
    plan = planner.plan()
    day = dishes(plan)
    wanted = plan["meals"][3]["alternatives"][0]["id"]
    assert dishes(planner.plan(keep=day, swap="dinner", to=wanted))["dinner"] == wanted
    garlic = next(rid for rid, r in library.recipes.items() if "Main dish" in r["meals"] and "garlic" in text_of(library, rid))
    day = dishes(planner.plan(excluded="garlic"))
    refused = planner.plan(excluded="garlic", keep=day, swap="dinner", to=garlic)
    assert dishes(refused)["dinner"] == day["dinner"]
    assert "can't be used" in next(m for m in refused["meals"] if m["slot"] == "dinner")["note"]


def test_a_new_restriction_replaces_dishes_that_break_it_and_says_why(planner, library):
    day = dishes(planner.plan(everyday=False))
    plan = planner.plan(everyday=False, keep=day, diet="vegan", excluded="onion")
    for meal in plan["meals"]:
        old = day[meal["slot"]]
        if meal["recipe"] is None or meal["recipe"]["id"] != old:
            assert "was removed" in meal["note"]
    for rid in dishes(plan).values():
        assert "onion" not in text_of(library, rid) and "Vegan" in library.recipes[rid]["diet"]


def test_unknown_and_repeated_kept_ids_are_not_trusted(planner):
    day = dishes(planner.plan())
    plan = planner.plan(keep={"lunch": "WB-none", "dinner": day["lunch"], "breakfast": day["lunch"]})
    assert "WB-none" not in dishes(plan).values() and len(set(dishes(plan).values())) == len(dishes(plan))


def test_when_nothing_fits_the_slot_is_empty_and_says_so(planner):
    plan = planner.plan(cuisines=["North Indian"])
    breakfast = plan["meals"][0]
    assert breakfast["recipe"] is None and breakfast["alternatives"] == []
    assert "No breakfast recipe" in breakfast["note"] and "cuisine" in breakfast["note"]
    nothing = planner.plan(excluded="salt, water, oil", cuisines=["Korean"])
    assert not dishes(nothing)


def test_swap_with_no_other_fit_keeps_the_dish_and_says_so(planner):
    # Two Indian snacks now exist (one an original NutriVanta specification): a swap gives the other, and only a lone fit stays.
    day = dishes(planner.plan(cuisines=["Indian"]))
    after = planner.plan(cuisines=["Indian"], keep=day, swap="snack")
    snack = next(m for m in after["meals"] if m["slot"] == "snack")
    fits = [rid for rid in planner.pool("snack") if not planner.blockers(rid, "snack", planner.preferences(cuisines=["Indian"]))]
    if len(fits) == 1:
        assert snack["alternatives"] == [] and snack["recipe"]["id"] == day["snack"]
        assert snack["note"] == "No other recipe fits your choices, so this one stays."
    else:
        assert snack["recipe"]["id"] != day["snack"]


def test_incomplete_records_are_never_planned(planner, library):
    broken = [rid for rid, r in library.recipes.items() if not planner.usable(r)]
    assert broken
    for variation in range(8):
        assert not set(dishes(planner.plan(everyday=False, variation=variation)).values()) & set(broken)


def test_missing_information_is_listed_and_no_day_total_is_made(planner, library):
    plan = planner.plan()
    assert "total" not in plan and "nutrition" not in plan
    for meal in plan["meals"]:
        rid = meal["recipe"]["id"]
        assert (meal["recipe"]["per_serving"] is None) == ("nutrition estimate" in meal["missing"])
        assert set(library.recipes[rid]["missing"]) <= set(meal["missing"])


def test_the_api_validates_the_request(planner):
    from nutrivanta.main import create_app
    client = TestClient(create_app(vector_index=None))
    good = client.post("/api/plan", json={"excluded": "onion", "times": {"breakfast": "07:15"}})
    assert good.status_code == 200 and good.json()["meals"][0]["time"] == "07:15"
    for bad in ({"diet": "keto"}, {"times": {"breakfast": "25:00"}}, {"swap": "brunch"}, {"calories": 1200}):
        assert client.post("/api/plan", json=bad).status_code == 422
