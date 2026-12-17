"""Food patterns, quality classes, real photos and the personal details added to the profile. No model needed."""
import json
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from nutrivanta.library import RecipeLibrary
from nutrivanta.main import create_app
from nutrivanta.planner import Food, Planner
from nutrivanta.profiles import ProfileStore
from nutrivanta.quality import LEVELS, assess, fits, highlights


@pytest.fixture(scope="module")
def library():
    lib = RecipeLibrary()
    if not lib.recipes:
        pytest.skip("library not built: data/_scripts/build_recipe_library.py")
    return lib


@pytest.fixture(scope="module")
def planner(library):
    return Planner(library)


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return tmp_path_factory.mktemp("personal") / "profiles.sqlite3"


@pytest.fixture(scope="module")
def app(db):
    return create_app(vector_index=None, profiles=ProfileStore(db))


@pytest.fixture
def client(app):
    return TestClient(app)


def save(client, **choices):
    response = client.put("/api/profile", json=choices)
    assert response.status_code == 200, response.text
    return response.json()


def vegetarian(r):
    return fits(r, "vegetarian", False)


def cards(result):
    return [c for m in result["meals"] for c in [m["recipe"], *m["alternatives"]] if c]


def picks(result):
    return {m["slot"]: m["recipe"]["id"] for m in result["meals"] if m["recipe"]}


# ---- food patterns ------------------------------------------------------------------------------------------

def test_the_default_everywhere_is_vegetarian_without_egg(library, planner):
    assert any(r["animal"] for r in library.recipes.values())
    # A dish with animal food appears only where the recipe itself offers a version without it.
    for page in (1, 2, 3):
        assert all(vegetarian(library.recipes[c["id"]]) for c in library.search(page=page)["recipes"])
    assert library.search(q="chicken biryani")["total"] == 0
    assert all(vegetarian(library.recipes[c["id"]]) for c in cards(planner.plan(everyday=False)))
    assert library.options()["total"] == sum(vegetarian(r) for r in library.recipes.values())


def test_an_optional_animal_ingredient_is_shown_as_a_variant(library):
    variants = [r for r in library.recipes.values() if r.get("variant")]
    assert variants
    for r in variants:
        assert "Vegetarian" not in r["diet"] and set(r["animal"]) - set(r["variant"]["animal"])
        assert r["variant"]["leave_out"] or r["variant"]["use_vegetable_stock"]
        assert fits(r, "vegetarian", True) and not fits(r, "vegan", False)
        assert all(line in r["_lines"] for line in r["variant"]["leave_out"] + r["variant"]["use_vegetable_stock"])


def test_vegetarian_egg_and_non_vegetarian_filters(library):
    found = library.search(q="egg", diet="eggs")
    assert found["total"] and all(fits(library.recipes[c["id"]], "vegetarian", True) for c in found["recipes"])
    assert library.search(q="egg", diet="non-vegetarian")["total"] >= found["total"]
    assert library.search(diet="eggs")["total"] > library.search()["total"]
    assert library.search(diet="non-vegetarian", q="chicken biryani")["total"] > 0


def test_eggs_never_widen_a_vegan_choice(library):
    egg = next(r for r in library.recipes.values() if r["animal"] == ["egg"])
    assert fits(egg, "vegetarian", True) and fits(egg, "non-vegetarian", True)
    assert not fits(egg, "vegetarian", False) and not fits(egg, "non-vegetarian", False) and not fits(egg, "vegan", True)


@pytest.mark.parametrize("word,kinds", [("fish", {"fish"}), ("seafood", {"seafood"}), ("egg", {"egg"}),
                                        ("meat", {"chicken", "other poultry", "red meat", "other animal product"})])
def test_leaving_out_an_animal_category_removes_every_recipe_of_that_kind(library, planner, word, kinds):
    food = Food(word)
    assert all(planner.names(rid, food) for rid, r in library.recipes.items() if kinds & set(r["animal"]))
    for variation in range(4):
        result = planner.plan(diet="non-vegetarian", eggs=True, excluded=word, everyday=False, variation=variation)
        assert picks(result) and not any(kinds & set(library.recipes[c["id"]]["animal"]) for c in cards(result))


def test_alternatives_are_never_less_restrictive_than_the_recipe(library):
    for r in list(library.recipes.values())[::97]:
        for other in library.alternatives(r):
            assert set(library.recipes[other["id"]]["animal"]) <= set(r["animal"]) | ({"other animal product"} if r["animal"] else set()) \
                or "non-vegetarian" == ("non-vegetarian" if set(r["animal"]) - {"egg"} else "")


def test_ask_finds_animal_recipes_only_when_they_are_named(library):
    from types import SimpleNamespace
    from nutrivanta.foodanswer import _library_recipes
    block, _ = _library_recipes(library, SimpleNamespace(foods=["chicken"], text="recipes with chicken"))
    assert block and block["rows"]
    block, _ = _library_recipes(library, SimpleNamespace(foods=["potato"], text="recipes with potato"))
    titles = {row[0] for row in block["rows"]}
    assert all(vegetarian(r) for r in library.recipes.values() if r["title"] in titles)


# ---- quality classes and photos -------------------------------------------------------------------------------

def recipe(**change):
    base = {"title": "Plain dal", "_lines": ["1 cup red lentils", "1 tsp oil"], "steps": ["Boil the lentils."],
            "meals": ["Main dish"], "missing": [], "servings": "4", "unknown_contents": [], "contains_alcohol": False,
            "ingredient_tags": ["Uses pulses or legumes"], "animal": []}
    return {**base, **change}


def numbers(fat=5.0, sugars=3.0, saturated=1.0, sodium=100.0, grams=250, **change):
    """An estimate per serving: energy, protein, carbohydrate, fat, fibre, iron, calcium, sugars, saturated fat, sodium."""
    return {"available": True, "basis": "serving", "portion_grams": grams, "salt_unknown": False, "uncounted_food": [],
            "weighed": False, "per_serving": [300, 12, 40, fat, 8, 2, 50, sugars, saturated, sodium], **change}


@pytest.mark.parametrize("change,estimate,level", [
    ({}, numbers(), "everyday"),
    ({}, None, "insufficient"),
    ({}, numbers(basis="recipe"), "insufficient"),
    ({}, {"available": False, "reasons": []}, "insufficient"),
    ({}, numbers(saturated=None), "insufficient"),
    ({"missing": ["ingredient quantities"]}, numbers(), "insufficient"),
    ({"steps": ["Deep-fry until golden."]}, None, "occasional"),
    ({"processed_meat": True, "animal": ["red meat"]}, numbers(), "occasional"),
    ({}, numbers(saturated=9, sodium=900), "occasional"),
    ({}, numbers(saturated=9), "considerations"),
    ({}, numbers(fat=30), "considerations"),
    ({}, numbers(sugars=30), "considerations"),
    ({"_lines": ["1 cup lentils", "2 tbsp sugar"]}, numbers(), "considerations"),
    ({"animal": ["red meat"]}, numbers(), "considerations"),
    # Under 100 g a portion, the per-100 g levels apply.
    ({}, numbers(saturated=4, grams=60), "considerations"),
    ({}, numbers(saturated=4, grams=250), "everyday"),
])
def test_quality_classification(change, estimate, level):
    result = assess(recipe(**change), estimate)
    assert result["level"] == level and result["label"] == LEVELS[level] and result["reasons"]


@pytest.mark.parametrize("title", ["Healthy superfood bowl", "Deep-fried ice cream salad", "Butter cake"])
def test_a_dish_name_never_decides_its_class(title):
    assert assess(recipe(title=title), numbers())["level"] == "everyday"


def test_vegetables_or_protein_alone_do_not_make_a_dish_everyday():
    fried = assess(recipe(ingredient_tags=["Uses vegetables", "Uses chicken"], animal=["chicken"], steps=["Deep fry it."]), numbers())
    assert fried["level"] == "occasional"


def test_missing_and_incomplete_ingredients_are_said_and_not_filled_in(library, planner):
    incomplete = [r for r in library.recipes.values() if "ingredient quantities" in r["missing"]]
    assert incomplete and all(r["_quality"]["level"] == "insufficient" for r in incomplete)
    assert all(not planner.usable(r) for r in incomplete)
    assert any("Some ingredient amounts are not given." in r["_quality"]["notes"] for r in library.recipes.values())


def test_highlights_need_an_estimate():
    assert highlights(None) == [] and highlights({"available": False}) == []
    assert highlights({"available": True, "per_serving": [400, 25, 0, 0, 14, 0, 0]}) == ["High protein", "High fibre"]
    assert highlights({"available": True, "per_serving": [400, None, 0, 0, None, 0, 0]}) == []


def test_every_photo_shown_is_the_one_its_own_recipe_page_names(library):
    store = json.loads((library.root / "photos.json").read_text(encoding="utf-8"))
    with_photo = [r for r in library.recipes.values() if r["photo"]]
    assert with_photo
    own = json.loads((library.root.parent / "nutrivanta_recipes/photos.json").read_text(encoding="utf-8"))
    for r in with_photo:
        if r["id"].startswith("NV-"):
            # A photo of the kind of dish, chosen for this collection, and labelled as such.
            assert own[r["title"]]["file"] == r["photo"]["file"] and r["photo"]["licence"] and "not this recipe" in r["photo"]["shows"]
        else:
            assert store[r["photo_file"]]["file"] == r["photo"]["file"], r["title"]


# ---- the profile ------------------------------------------------------------------------------------------------

def test_create_and_edit_personal_details(client):
    saved = save(client, diet="non-vegetarian", eggs=True, age=30, pantry=["rice"], make_ahead=True,
                 health={"allergy": "no"})["profile"]
    assert saved["diet"] == "non-vegetarian" and saved["eggs"] and saved["make_ahead"] and saved["pantry"] == ["rice"]
    assert saved["health"]["allergy"] == "no" and saved["health"]["pregnancy"] == "not_asked"
    updated = save(client, **{**saved, "favourite_dishes": [], "age": 31})["profile"]
    assert updated["age"] == 31 and updated["diet"] == "non-vegetarian"
    assert client.get("/api/profile").json()["profile"] == updated


def test_missing_information_stays_missing(client):
    saved = save(client, display_name="Sam")
    profile = saved["profile"]
    assert profile["age"] is None and not profile["keto"]
    assert set(profile["health"].values()) == {"not_asked"}
    assert any("not known" in n for n in saved["notices"])
    assert any("not known" in n for n in client.post("/api/plan", json={}).json()["notices"])


@pytest.mark.parametrize("body", [
    {"age": 17}, {"health": {"allergy": "maybe"}}, {"sex": "other"},
    # Out of range, not one of the listed choices, or a field nothing uses.
    {"height_cm": 80}, {"weight_kg": 10}, {"goal": "lose"}, {"activity": "high"}, {"health": {"supplement": "yes"}},
    {"clinician_kcal": 500},
])
def test_impossible_or_unused_details_are_refused(client, body):
    assert client.put("/api/profile", json=body).status_code == 422


def test_an_allergy_with_no_food_named_stops_the_plan(client):
    save(client, health={"allergy": "yes"})
    response = client.post("/api/plan", json={})
    assert response.status_code == 409 and "allergy" in response.json()["message"]
    save(client, health={"allergy": "yes"}, exclusions=["peanut"])
    result = client.post("/api/plan", json={}).json()
    assert picks(result) and any("not an allergy check" in n for n in result["notices"])


def test_health_answers_are_stated(client):
    notes = " ".join(save(client, health={"condition": "yes", "pregnancy": "unknown"})["notices"])
    assert "medical condition" in notes


def test_a_request_can_narrow_the_saved_food_pattern_but_not_widen_it(client, library):
    save(client, diet="vegetarian")
    result = client.post("/api/plan", json={"diet": "non-vegetarian", "eggs": True, "everyday": False}).json()
    assert picks(result) and not any(library.recipes[c["id"]]["animal"] for c in cards(result))
    save(client, diet="non-vegetarian", eggs=True)
    result = client.post("/api/plan", json={"diet": "vegetarian", "eggs": False}).json()
    assert picks(result) and not any(library.recipes[c["id"]]["animal"] for c in cards(result))


def test_a_non_vegetarian_day_offers_meat_or_fish_and_every_swap_is_rechecked(client, library):
    save(client, diet="non-vegetarian", eggs=True, exclusions=["onion", "red meat"])
    result = client.post("/api/plan", json={}).json()
    assert any(library.recipes[rid]["animal"] for rid in picks(result).values())
    shown = []
    for turn in range(6):
        assert len({Planner.family(library.recipes[p]) for p in picks(result).values()}) == len(picks(result))
        for card in cards(result):
            d = client.get(f"/api/library/{card['id']}").json()
            assert not d["unsuitable"], (card["title"], d["unsuitable"])
            assert "red meat" not in d["animal"]
        shown += picks(result).values()
        body = {"keep": picks(result), "swap": ("lunch", "dinner", "snack")[turn % 3], "shown": shown, "variation": turn}
        result = client.post("/api/plan", json=body).json()


def test_a_recipe_outside_the_restrictions_says_so(client, library):
    meat = next(rid for rid, r in library.recipes.items() if "chicken" in r["animal"])
    assert client.get(f"/api/library/{meat}").json()["unsuitable"] == []
    save(client, exclusions=["onion"])
    assert "it is outside your food pattern" in client.get(f"/api/library/{meat}").json()["unsuitable"]


def test_conflicting_preferences_are_reported(client):
    result = save(client, diet="vegetarian", favourite_foods=["chicken", "paneer"], dislikes=["paneer"],
                  exclusions=["dairy"])
    text = " ".join(result["conflicts"])
    assert "outside your food pattern" in text and "paneer" in text


def test_reasons_explain_the_choice(planner):
    for meal in planner.plan()["meals"]:
        if meal["recipe"]:
            assert any(r.startswith(tuple(LEVELS.values())) for r in meal["reasons"])


def test_a_profile_saved_by_the_earlier_version_still_opens(tmp_path):
    path = tmp_path / "old.sqlite3"
    store = ProfileStore(path)
    token = store.save(None, {"display_name": "Old", "diet": "vegan", "everyday": True, "max_minutes": 0,
                              "no_exclusions": False, "cuisines": [], "favourite_foods": [], "favourite_dishes": [],
                              "dislikes": [], "exclusions": ["onion"], "times": {}, "slots": ["lunch"]})
    db = sqlite3.connect(path)
    db.execute("DROP TABLE about")
    db.commit()
    db.close()
    profile = store.load(token)
    assert profile["diet"] == "vegan" and profile["exclusions"] == ["onion"] and not profile["eggs"]
    assert set(profile["health"].values()) == {"not_asked"}


def test_deleting_the_profile_removes_the_personal_details(client, db):
    save(client, age=44, health={"medication": "yes"})
    before = sqlite3.connect(db).execute("SELECT COUNT(*) FROM about").fetchone()[0]
    client.delete("/api/profile")
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM about").fetchone()[0] == before - 1


@pytest.mark.parametrize("line,counted", [
    ("500 g boneless chicken breast", True), ("500 g chicken breast", False), ("500 g cooked boneless chicken breast", False),
    ("200 g peeled prawns", True), ("200 g prawns", False), ("500 g chicken", False),
])
def test_meat_and_seafood_are_weighed_only_when_the_line_leaves_no_doubt(line, counted):
    from nutrivanta.composition import Composition
    from nutrivanta.serving import estimate
    comp = Composition()
    foods = {f["name"]: f for f in reversed(comp.foods) if f["source"] != "cofid"}
    result = estimate({"servings": "2", "steps": ["Cook."], "_lines": [line]}, comp, foods)
    assert result["available"] == counted, result
