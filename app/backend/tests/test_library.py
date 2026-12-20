"""The recipe library: provenance, screening, photos, search and filters. No model needed."""
import json

import pytest

from nutrivanta.composition import Composition
from nutrivanta.library import RecipeLibrary, food_name


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    if not lib.recipes:
        pytest.skip("library not built: data/_scripts/build_recipe_library.py")
    return lib


def test_every_recipe_has_ingredients_steps_and_a_licensed_source(library):
    for r in library.recipes.values():
        if not r["id"].startswith("FK-"):
            assert len(r["_lines"]) >= 2 and r["steps"], r["title"]
        if r["id"].startswith("NV-"):
            assert "not cooked, tasted or professionally reviewed" in r["source"]["authors"] and not r["source"]["url"]
        elif r["id"].startswith("FP-"):
            assert r["source"]["licence"] == "First-Party Original"
        elif r["id"].startswith("FK-"):
            assert r["source"]["licence"] in ("CC-BY-4.0", "CC BY 4.0") and r["source"]["url"]
        elif r["id"].startswith("ML-"):  # MedlinePlus Healthy Recipes: public domain, no revision number is published
            assert "Public domain" in r["source"]["licence"] and r["source"]["url"].startswith("https://medlineplus.gov/recipes/")
            assert ("Vegetarian" in r["diet"]) == (not r["animal"])
            continue
        else:
            assert r["source"]["licence"] == "CC BY-SA 4.0" and r["source"]["url"].startswith("https://en.wikibooks.org/")
        assert r["source"]["revision"] and ("Vegetarian" in r["diet"]) == (not r["animal"])


def test_no_obvious_meat_fish_or_egg_ingredient(library):
    import re
    plain = re.compile(r"\b(chicken|beef|pork|bacon|lamb|salmon|tuna|shrimp|anchov\w+|biltong|gelatine?)\b", re.I)
    allowed = re.compile(r"\b(vegan|vegetarian|veggie|soy|soya|tofu|mock|imitation|plant)\b", re.I)
    bad = [(r["title"], line) for r in library.recipes.values() if "Vegetarian" in r["diet"] for line in r["_lines"]
           if plain.search(line) and not allowed.search(line)]
    assert not bad, bad[:5]


def test_every_photo_exists_and_is_attributed_and_reviewed(library):
    rejected = json.loads((library.root / "photo_review.json").read_text(encoding="utf-8"))["rejected"]
    for r in library.recipes.values():
        photo = r["photo"]
        if photo is None:
            continue
        assert (library.images / photo["file"]).is_file() and photo["file"] not in rejected, r["title"]
        assert photo["licence"] and photo["creator"] and photo["page_url"].startswith("https://")
        assert " nc" not in photo["licence"].lower() and "-nd" not in photo["licence"].lower()


def test_search_understands_regional_names_and_exclusions(library):
    assert library.search(q="bhindi")["total"] == library.search(q="okra")["total"] > 0
    with_onion = library.search(q="potato")["total"]
    without = library.search(q="potato", exclude="onion")
    assert 0 < without["total"] < with_onion
    assert all("onion" not in library.recipes[c["id"]]["_ingredients"] for c in without["recipes"])


def test_filters_and_missing_values(library):
    assert all("Vegan" in c["diet"] for c in library.search(diet="vegan")["recipes"])
    assert all(c["total_minutes"] and c["total_minutes"] <= 30 for c in library.search(quick=True)["recipes"])
    assert all(c["photo"] for c in library.search(photo_only=True)["recipes"])
    assert any(r["servings"] is None for r in library.recipes.values())  # unknown stays unknown, not zero


def test_food_records_are_shown_only_for_exact_names(library):
    assert food_name("2 large potatoes, cubed and par-boiled") == "potato"
    assert food_name("1 cup coconut milk") != "milk"
    comp = Composition()
    some = next(i for i, r in library.recipes.items() if any(food_name(line) == "potato" for line in r["_lines"]))
    detail = library.detail(some, comp)
    assert detail["evidence"]["rows"] and "nutrition_total" not in detail
    assert len(detail["evidence"]["rows"]) <= detail["evidence"]["ingredient_count"]


def test_everyday_meals_leave_out_sweets_drinks_and_deep_frying(library):
    from nutrivanta.library import everyday_meal
    from nutrivanta.quality import fits
    chosen = [r for r in library.recipes.values() if everyday_meal(r)]
    assert 0 < len(chosen) < len(library.recipes)
    assert not any(set(r["meals"]) & {"Dessert", "Drink", "Sauce or dip"} for r in chosen)
    assert library.search(everyday=True, diet="non-vegetarian")["total"] == len(chosen)
    assert library.search(everyday=True)["total"] == sum(fits(r, "vegetarian", False) for r in chosen)


@pytest.fixture(scope="module")
def estimated(library):
    comp = Composition()
    library.add_estimates(comp)
    return comp


def test_per_serving_estimate_matches_a_hand_calculation(library, estimated):
    porridge = next(i for i, r in library.recipes.items() if r["title"] == "Oat Porridge")
    result = library.detail(porridge, estimated)["nutrition"]
    weights = {row["food"]: row["grams"] for row in result["rows"]}
    assert sorted(weights.values()) == [45.0, 183.0]  # 45 g printed by the recipe; 3/4 cup of milk
    protein = sum(next(f for f in estimated.foods if f["name"] == name)["nutrients"]["protein"] * g / 100
                  for name, g in weights.items())
    assert result["per_serving"][1] == round(protein / result["servings"], 1)


def test_no_partial_totals_and_no_wrong_stand_ins(library, estimated):
    from nutrivanta.serving import parse
    assert parse("2 cups dry split peas, picked over")["name"] == "split pea"
    for rid, e in library.estimates.items():
        if e["available"]:
            assert (e["basis"] == "serving") == bool(e["servings"]) and len(e["rows"]) + len(e["not_counted"]) == len(library.recipes[rid]["_lines"])
        else:
            assert "per_serving" not in e and e["reasons"]


def test_flour_is_not_read_as_a_quantity():
    from nutrivanta.serving import parse
    assert parse("all purpose flour")["name"] == "all purpose flour" and parse("all purpose flour")["amount"] is None
    assert parse("a pinch of salt")["amount"] == 1


def test_drained_pulses_are_cooked_and_printed_weights_win():
    from nutrivanta.serving import grams_for, parse
    assert parse("2 cups (480 g) chickpeas, drained")["cooked"] and not parse("1 cup lentils, rinsed and drained")["cooked"]
    assert grams_for(parse("1 large (2.5 kg / 5 lb) fresh cabbage"), {"name": "Cabbage, raw", "portions": []}) == 2500


def test_no_estimate_when_part_of_the_ingredients_is_thrown_away(library, estimated):
    rid = next(i for i, r in library.recipes.items() if r["title"] == "Homemade Paneer")
    result = library.estimates[rid]
    assert not result["available"] and any("Whey" in reason for reason in result["reasons"])
