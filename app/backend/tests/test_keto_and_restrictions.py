"""Keto classes, waiting time, keto-day safety, and saved restrictions across every feature. No model needed."""
import json
import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient

from nutrivanta.composition import Composition
from nutrivanta.library import wait_minutes
from nutrivanta.main import create_app
from nutrivanta.profiles import ProfileStore
from nutrivanta.quality import KETO_SHARE, LOW_CARB_SHARE, fits, keto

SAFE = {"age": 30, "health": {"condition": "no", "medication": "no", "pregnancy": "no", "diabetes": "no", "kidney": "no", "eating_disorder": "no"}}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return tmp_path_factory.mktemp("keto") / "profiles.sqlite3"


@pytest.fixture(scope="module")
def parts(db):
    from nutrivanta.library import RecipeLibrary
    library = RecipeLibrary()
    library.add_estimates(Composition())
    return library, create_app(vector_index=None, profiles=ProfileStore(db))


@pytest.fixture(scope="module")
def library(parts):
    return parts[0]


@pytest.fixture
def client(parts):
    return TestClient(parts[1])


def save(client, **choices):
    response = client.put("/api/profile", json=choices)
    assert response.status_code == 200, response.text
    return response.json()


def cards(result):
    return [c for m in result["meals"] for c in [m["recipe"], *m["alternatives"]] if c]


# ---- the collection and its classes ---------------------------------------------------------------------------

def test_the_ai_written_recipes_are_unpublished_but_kept(library):
    assert not [i for i in library.recipes if i.startswith("NV-")]
    folder = library.root.parent / "nutrivanta_recipes"
    assert not (folder / "recipes.json").exists()
    for kept in (folder / "unpublished_recipes.json", folder / "backup/recipes_published_2026-12-16.json"):
        assert len(json.loads(kept.read_text(encoding="utf-8"))) == 30


def test_every_keto_class_rests_on_the_numbers(library):
    for rid, r in library.recipes.items():
        if not r["_keto"]:
            continue
        e = library.estimates[rid]
        share = e["carbs"]["total"] * 4 / e["per_serving"][0]
        assert e["basis"] == "serving" and not e["uncounted_food"], r["title"]
        if r["_keto"] == "compatible":
            assert e["weighed"] and share <= KETO_SHARE + 0.001, r["title"]
        else:
            assert share <= LOW_CARB_SHARE + 0.001, r["title"]


def estimate(share, **change):
    return {"available": True, "basis": "serving", "weighed": True, "uncounted_food": [],
            "carbs": {"energy_share": share}, **change}


DISH = {"meals": ["Main dish"], "unknown_contents": [], "contains_alcohol": False}


@pytest.mark.parametrize("dish,numbers,expected", [
    ({}, estimate(0.05), "compatible"),
    ({}, estimate(0.20), "candidate"),
    ({}, estimate(0.40), None),
    ({}, estimate(0.05, weighed=False), "candidate"),
    ({}, estimate(None), None),
    ({}, estimate(0.05, uncounted_food=["rice, to serve"]), None),
    ({}, estimate(0.05, basis="recipe"), None),
    ({}, {"available": False}, None),
    ({}, None, None),
    ({"meals": ["Sauce or dip"]}, estimate(0.05), None),
    ({"unknown_contents": ["stock"]}, estimate(0.05, weighed=False), None),
])
def test_keto_rule(dish, numbers, expected):
    assert keto({**DISH, **dish}, numbers) == expected


def test_net_carbohydrate_is_left_out_rather_than_guessed(library):
    for rid, e in library.estimates.items():
        if not e["available"]:
            continue
        carbs = e["carbs"]
        if carbs["net"] is None:
            assert carbs["net_method"] is None
        else:
            assert carbs["net"] == pytest.approx(max(carbs["total"] - carbs["fibre"], 0), abs=0.06) and carbs["net_method"]


# ---- waiting time ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("steps,minutes", [
    (["Soak the beans overnight."], 480),
    (["Marinate for 30 minutes.", "Cook for 20 minutes."], 30),
    (["Marinate for at least 1 hour, or overnight."], 60),
    (["Chill for 2 to 4 hours."], 120),
    (["Store in the fridge for up to 3 days."], 0),
    (["Add the chilli and fry for 5 minutes."], 0),
    (["Let the dough rise for 1 hour.", "Rest for 10 minutes."], 70),
])
def test_waiting_time_is_read_from_the_method(steps, minutes):
    assert wait_minutes({"time_text": None, "steps": steps})[0] == minutes


def test_the_time_limit_counts_waiting(client, library):
    result = client.post("/api/plan", json={"max_minutes": 30, "everyday": False}).json()
    for card in cards(result):
        r = library.recipes[card["id"]]
        assert r["total_minutes"] + r["_wait"] <= 30, r["title"]


def test_dishes_started_hours_ahead_are_left_out_unless_allowed(client, library):
    for turn in range(5):
        result = client.post("/api/plan", json={"variation": turn, "everyday": False}).json()
        assert all(library.recipes[c["id"]]["_wait"] < 240 for c in cards(result))


def test_a_sauce_or_a_very_light_dish_is_not_offered_as_a_main_meal(library):
    from nutrivanta.planner import ACCOMPANIMENT, Planner
    assert ACCOMPANIMENT.search("Shitha is a traditional spicy sauce found in Gulf cuisines.")
    assert ACCOMPANIMENT.search("It is typically served as a condiment.")
    assert not ACCOMPANIMENT.search("This is a dish of noodles in a rich sauce, served with a spicy dip.")
    planner = Planner(library)
    for turn in range(40):
        for meal in planner.plan(variation=turn, everyday=turn % 2 == 0)["meals"]:
            if meal["recipe"] and meal["slot"] in ("lunch", "dinner"):
                r, serving = library.recipes[meal["recipe"]["id"]], library.per_serving(meal["recipe"]["id"])
                assert not ACCOMPANIMENT.search(r.get("description") or ""), r["title"]
                assert not serving or serving["basis"] != "serving" or serving["energy"] >= 150, r["title"]


# ---- keto days ----------------------------------------------------------------------------------------------------

def test_a_keto_day_needs_a_saved_profile(client):
    response = client.post("/api/plan", json={"keto": True})
    assert response.status_code == 409 and "saved profile" in response.json()["message"]


@pytest.mark.parametrize("change", [
    {"age": None},
    {"health": {"condition": "yes", "medication": "no", "pregnancy": "no"}},
    {"health": {"condition": "no", "medication": "yes", "pregnancy": "no"}},
    {"health": {"condition": "no", "medication": "no", "pregnancy": "yes"}},
    {"health": {"condition": "unknown", "medication": "no", "pregnancy": "no"}},
    {"health": {}},
])
def test_a_keto_day_is_refused_unless_every_answer_is_a_clear_no(client, change):
    save(client, **{**SAFE, **change})
    assert client.post("/api/plan", json={"keto": True}).status_code == 409


@pytest.mark.parametrize("diet,eggs", [("vegetarian", False), ("vegetarian", True), ("non-vegetarian", True)])
def test_a_keto_day_uses_only_keto_limit_recipes_and_leaves_unfilled_slots_empty(client, library, diet, eggs):
    save(client, **SAFE, diet=diet, eggs=eggs, keto=True)
    result = client.post("/api/plan", json={}).json()
    chosen = cards(result)
    assert chosen
    for card in chosen:
        e = library.estimates[card["id"]]
        assert e["available"] and e["carbs"]["energy_share"] <= KETO_SHARE + 0.001, card["title"]
    empty = [m for m in result["meals"] if not m["recipe"]]
    assert all(m["note"] for m in empty)


def test_no_suitable_dish_is_said_and_not_forced(client):
    save(client, **SAFE, diet="vegetarian", keto=True, exclusions=["paneer", "dairy", "egg", "avocado", "cauliflower"])
    result = client.post("/api/plan", json={}).json()
    empty = [m for m in result["meals"] if not m["recipe"]]
    assert empty and all("No " in m["note"] for m in empty)


# ---- restrictions everywhere --------------------------------------------------------------------------------------

def test_saved_restrictions_apply_to_the_recipe_list_and_alternatives(client, library):
    save(client, diet="vegetarian", exclusions=["paneer"])
    found = client.post("/api/library", json={"diet": "non-vegetarian", "q": "paneer"}).json()
    assert found["total"] == 0 and found["hidden_by_profile"] > 0
    everything = client.post("/api/library", json={"diet": "non-vegetarian"}).json()
    assert all(not library.recipes[c["id"]]["animal"] or library.recipes[c["id"]].get("variant") for c in everything["recipes"])
    some = next(i for i, r in library.recipes.items() if "tofu" in r["title"].lower())
    for other in client.get(f"/api/library/{some}").json()["alternatives"]:
        assert "paneer" not in " ".join(library.recipes[other["id"]]["_lines"]).lower()
    assert client.get("/api/library/options").json()["total"] < library.options()["total"]


def test_without_a_profile_nothing_is_hidden(client, library):
    assert client.post("/api/library", json={}).json()["hidden_by_profile"] == 0


def test_ask_suggestions_respect_the_saved_exclusions(client):
    question = {"question": "Which legumes are highest in protein?"}
    before = client.post("/api/ask", json=question).json()["calculations"][0]["rows"]
    assert any("peanut" in str(row).lower() for row in before)
    save(client, exclusions=["peanut"])
    after = client.post("/api/ask", json=question).json()
    for block in after.get("calculations", []):
        assert not any("peanut" in str(row).lower() for row in block["rows"])


def test_looking_a_food_up_is_never_hidden(client):
    save(client, exclusions=["peanut"])
    result = client.post("/api/ask", json={"question": "How much protein is in peanuts?"}).json()
    assert "peanut" in result["calculations"][0]["rows"][0][0].lower()


def test_asking_for_keto_recipes_says_there_are_none(client):
    result = client.post("/api/ask", json={"question": "Give me keto dinner recipes"}).json()
    assert result["status"] in ("answered", "insufficient")
    assert "keto-compatible" in json.dumps(result)


def test_source_references_are_not_published(client, library):
    assert client.get("/api/keto-sources").status_code == 404 or "entries" not in client.get("/api/keto-sources").text
    assert not [i for i in library.recipes if i.startswith("DKJ-")]


def test_demo_dishes_respect_saved_exclusions_and_swaps(client):
    everything = client.post("/api/explore", json={"excluded": []}).json()["eligible"]
    name = everything[0]["ingredients"][0]
    save(client, exclusions=["onion" if "Onion" in " ".join(everything[0]["ingredients"]) else name.split(",")[0].split()[0]])
    result = client.post("/api/explore", json={"excluded": []}).json()
    assert len(result["eligible"]) < len(everything)
    allowed = {d["recipe_id"] for d in result["eligible"]}
    for dish in everything:
        swapped = client.post("/api/swap", json={"excluded": [], "current": dish["recipe_id"]}).json()
        assert swapped["selected"] is None or swapped["selected"]["recipe_id"] in allowed


# ---- privacy ----------------------------------------------------------------------------------------------------

def test_one_browser_never_sees_another_profile(parts):
    first, second = TestClient(parts[1]), TestClient(parts[1])
    save(first, display_name="Asha", exclusions=["okra"], age=33)
    assert second.get("/api/profile").json()["profile"] is None
    assert second.post("/api/library", json={}).json()["hidden_by_profile"] == 0


def test_profile_values_are_not_written_to_logs(client, caplog, capsys):
    with caplog.at_level(logging.DEBUG):
        save(client, display_name="Zubin", age=47, exclusions=["saffron"], health={"condition": "yes"})
        client.get("/api/profile")
        client.post("/api/plan", json={})
        client.post("/api/library", json={})
        client.delete("/api/profile")
    output = capsys.readouterr()
    text = caplog.text + output.out + output.err
    assert all(word not in text for word in ("Zubin", "saffron"))


def test_unused_fields_are_removed_from_an_older_saved_profile(tmp_path):
    path = tmp_path / "old.sqlite3"
    store = ProfileStore(path)
    token = store.save(None, {"display_name": "Old", "diet": "vegetarian", "everyday": True, "max_minutes": 0,
                              "no_exclusions": False, "cuisines": [], "favourite_foods": [], "favourite_dishes": [],
                              "dislikes": [], "exclusions": [], "times": {}, "slots": ["lunch"]})
    db = sqlite3.connect(path)
    db.execute("UPDATE about SET data = ?", (json.dumps({"weight_date": "2025-01-01", "goal": "lose",
                                                         "health": {"supplement": "yes", "allergy": "no"}}),))
    db.commit()
    db.close()
    profile = store.load(token)
    assert "weight_date" not in profile and profile["goal"] == "" and "supplement" not in profile["health"]
    stored = sqlite3.connect(path).execute("SELECT data FROM about").fetchone()[0]
    assert "weight_date" not in stored and "supplement" not in stored
    assert json.loads(stored)["health"] == {"allergy": "no"}
