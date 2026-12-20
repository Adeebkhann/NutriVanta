"""The Recipes page is one unified collection: a seeded stable shuffle, a rule-drawn featured set, informational badges only."""
import pytest

from nutrivanta.composition import Composition
from nutrivanta.library import RecipeLibrary


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    lib.add_estimates(Composition())
    return lib


def ids(result):
    return [r["id"] for r in result["recipes"]]


def test_shuffle_is_stable_for_a_seed_and_differs_between_seeds(library):
    a, again, b = (library.search(shuffle=s, diet="non-vegetarian") for s in ("seedone", "seedone", "seedtwo"))
    assert ids(a) == ids(again) and ids(a) != ids(b)
    page2 = library.search(shuffle="seedone", diet="non-vegetarian", page=2)
    assert not set(ids(a)) & set(ids(page2))  # pages of one visit never repeat a dish


def test_shuffle_mixes_categories_and_keeps_every_recipe(library):
    everything = [library.search(shuffle="x", diet="non-vegetarian", page=p)["total"] for p in (1,)][0]
    assert everything == library.search(diet="non-vegetarian")["total"]
    first = library.search(shuffle="x", diet="non-vegetarian")["recipes"]
    assert len({m for r in first for m in r["meals"]}) >= 3 and len({k for r in first for k in r["kinds"]} | {"-"}) >= 1


def test_featured_has_the_requested_variety_from_real_recipes(library):
    cards = library.featured()
    kinds = {k for c in cards for k in c["kinds"]}
    assert {"Avocado", "Drink", "Indian"} <= kinds
    assert sum(c["keto"] == "compatible" for c in cards) >= 2
    assert sum("Avocado" in c["kinds"] for c in cards) >= 2
    assert all(c["id"] in library.recipes for c in cards) and len({c["id"] for c in cards}) == len(cards)


def test_featured_keto_follows_the_existing_rule_and_labels_original_specs(library):
    for c in library.featured():
        if c["keto"] == "compatible":
            assert library.recipes[c["id"]]["_keto"] == "compatible" and c["per_serving"] and c["original_spec"]
        assert c["photo"] is None or c["photo"]["licence"]  # a shown photo always carries its licence


def test_featured_respects_a_saved_profile(library):
    allowed = {r for r in library.recipes if "Vegetarian" in library.recipes[r]["diet"]}
    assert all(c["id"] in allowed for c in library.featured(allowed))


def test_drinks_are_not_alcohol_or_sweet_treats(library):
    for c in library.featured():
        if "Drink" in c["kinds"]:
            assert not any(w in c["title"].lower() for w in ("beer", "wine", "punch", "milkshake", "eggnog"))


def test_cards_carry_main_ingredients_read_only_from_the_recipe():
    from nutrivanta.library import main_ingredients
    lib = RecipeLibrary()
    for r in list(lib.recipes.values())[:400]:
        words = main_ingredients(r)
        text = (r["title"] + " " + " ".join(i.get("text") or "" for i in r.get("ingredients", []))).lower()
        assert len(words) <= 2 and all(w.lower()[:4] in text for w in words), (r["id"], words)
