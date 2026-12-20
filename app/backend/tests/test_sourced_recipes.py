"""Recipes added from MedlinePlus Healthy Recipes (public domain): provenance, nutrition from the food tables, keto rule, planner and
Dietitian retrieval from the one RecipeLibrary, and no copy of any recipe in the scientific knowledge base."""
import json

import pytest

from nutrivanta.composition import Composition
from nutrivanta.corpus import Corpus, DATA_DIR
from nutrivanta.library import RecipeLibrary
from nutrivanta.planner import Planner

FOLDER = DATA_DIR / "food/sourced_recipes"


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    lib.add_estimates(Composition())
    return lib


@pytest.fixture(scope="module")
def added(library):
    return {r["id"]: r for r in library.recipes.values() if r["id"].startswith("ML-")}


def test_six_to_eight_recipes_with_real_provenance(added):
    assert 6 <= len(added) <= 8
    for r in added.values():
        s = r["source"]
        assert s["url"].startswith("https://medlineplus.gov/recipes/") and "Public domain" in s["licence"] and s["licence_url"].startswith("https://medlineplus.gov/")
        assert r["_lines"] and r["steps"] and r["servings"] and all(any(c.isdigit() for c in line) or "pinch" in line for line in r["_lines"][:3])
        assert r["photo"] is None and r["photo_file"] is None  # no photograph was copied; the placeholder shows
        assert "per_serving" not in r  # nutrition is never stored with the recipe
    assert len({r["title"] for r in added.values()}) == len(added)


def test_no_duplicate_of_an_existing_recipe(library, added):
    others = {r["title"].lower() for r in library.recipes.values() if r["id"] not in added}
    assert not [r["title"] for r in added.values() if r["title"].lower() in others]


def test_nutrition_is_calculated_from_weighed_ingredients_and_close_to_the_published_figure(library, added):
    page = json.loads((FOLDER / "medlineplus_parsed.json").read_text(encoding="utf-8"))
    complete = [r for r in added.values() if library.per_serving(r["id"])]
    assert len(complete) >= 4
    for r in complete:
        e = library.estimates[r["id"]]
        assert e["basis"] == "serving" and all("to taste" in u for u in e["uncounted_food"])  # only seasoning "to taste" is left out
        published = page[r["id"][3:]]["page_cal"]
        assert abs(e["per_serving"][0] - published) / published <= 0.30, r["title"]  # a cross-check only; the page figure is never used
    for r in added.values():  # an unmapped line is stated, never counted as zero
        if not library.per_serving(r["id"]):
            assert library.estimates[r["id"]]["reasons"] and library.card(r)["nutrition"] == "unknown"


def test_keto_is_evaluated_by_the_documented_rule_only(library, added):
    for r in added.values():
        e = library.estimates[r["id"]]
        if r["_keto"] == "compatible":
            assert e["carbs"]["total"] * 4 / e["per_serving"][0] <= 0.10 + 0.001
        else:
            assert r["_keto"] in (None, "candidate")
    assert "keto" not in json.dumps([r["source"] for r in added.values()]).lower()  # no external keto label was imported


def test_the_planner_can_use_complete_vegetarian_recipes_and_respects_diet(library, added):
    planner = Planner(library)
    veg = planner.allowed("vegetarian", False, [])
    assert "ML-indian-lentils-and-pasta" in veg and "ML-roasted-parsnips-and-carrots" in veg
    assert not [i for i in added if i in veg and "Non-vegetarian" in added[i]["diet"]]
    assert "ML-indian-lentils-and-pasta" not in planner.allowed("vegetarian", False, ["lentil"])


def test_recipe_search_finds_them_by_the_one_canonical_id(library):
    found = library.search(q="indian lentils pasta", diet="non-vegetarian")["recipes"]
    assert found and found[0]["id"] == "ML-indian-lentils-and-pasta" and found[0]["kinds"] == ["Indian"]
    drinks = {c["id"] for c in library.search(meal="Drink", diet="non-vegetarian", shuffle="t")["recipes"]}
    assert library.detail("ML-watermelon-cooler", Composition(), None)["id"] == "ML-watermelon-cooler" and drinks


def test_featured_collection_picks_up_eligible_new_recipes(library):
    only_new = {i for i in library.recipes if i.startswith("ML-")}
    ids = {c["id"] for c in library.featured(only_new)}  # the rules accept them: complete nutrition, no photo needed
    assert {"ML-indian-lentils-and-pasta", "ML-watermelon-cooler"} <= ids


def test_recipes_are_not_copied_into_the_scientific_knowledge_base():
    corpus = Corpus()
    text = json.dumps(list(corpus.chunks.values()), default=str).lower()
    assert len(text) > 1000
    for needle in ("ml-indian-lentils", "watermelon cooler", "peanut power smoothie", "medlineplus.gov/recipes"):
        assert needle not in text
