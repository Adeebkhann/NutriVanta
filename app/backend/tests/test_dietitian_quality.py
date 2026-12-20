"""Answer quality and meal variety for the AI Dietitian. Synthetic profiles, a temporary database, one shared app."""
import json
import re

import pytest
from fastapi.testclient import TestClient

from nutrivanta.library import RecipeLibrary
from nutrivanta.main import create_app
from nutrivanta.planner import INDIAN, SOUTH_INDIAN, Planner
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
GAIN = {"display_name": "Gain", "diet": "non-vegetarian", "eggs": True, "age": 30, "sex": "male", "height_cm": 175, "weight_kg": 55, "target_kg": 65,
        "goal": "gain", "activity": "moderate", "health": NO, "no_exclusions": True, "location": "Bhopal", "cuisines": ["Indian"],
        "regions": ["North"], "excluded_cuisines": ["South Indian"]}
VEG = {"display_name": "Veg", "diet": "vegetarian", "age": 34, "sex": "female", "height_cm": 160, "weight_kg": 70, "target_kg": 62, "goal": "loss",
       "activity": "light", "health": NO, "no_exclusions": True, "location": "Bhopal, Madhya Pradesh", "regions": ["Bhopali", "Malwa", "North"],
       "excluded_cuisines": ["South Indian"]}
EGG_CURRY = "How much protein does egg curry provide and why do you suggest it in my diet for weight gain?"
SOUTH = SOUTH_INDIAN | {"South Indian"}


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    return create_app(vector_index=None, profiles=ProfileStore(tmp_path_factory.mktemp("quality") / "p.sqlite3"))


def person(app, profile):
    client = TestClient(app)
    assert client.put("/api/profile", json=profile).status_code == 200
    return client


@pytest.fixture(scope="module")
def gain(app):
    return person(app, GAIN)


@pytest.fixture(scope="module")
def veg(app):
    return person(app, VEG)


@pytest.fixture(scope="module")
def planner():
    lib = RecipeLibrary()
    return Planner(lib)


def say(client, text):
    r = client.post("/api/dietitian/consult", json={"message": text})
    assert r.status_code == 200, r.text
    return r.json()


def draft(client):
    return client.post("/api/dietitian/plan").json()["plan"]


def ids(plan, slots=("lunch", "dinner")):
    return [m["recipe"]["id"] for d in plan["days"] for m in d["meals"] if m["recipe"] and m["slot"] in slots]


def plan_of(client):
    return client.get("/api/dietitian/state").json()["plan_draft"]


# 1-4. the failed query -------------------------------------------------------------------------------------------------

def test_egg_curry_query_answers_the_dish_asked_about_and_discloses_the_missing_recipe(gain):
    r = say(gain, EGG_CURRY)
    reply = r["reply"]
    assert "no “egg curry” recipe" in reply and "cannot work out a per-serving figure" in reply
    assert "did not suggest egg curry" in reply  # no invented reason for a dish that is not in the plan


def test_the_weight_goal_is_the_saved_one_never_weight_management(gain, veg):
    assert "Your saved goal is weight gain" in say(gain, EGG_CURRY)["reply"]
    wrong = say(veg, EGG_CURRY)["reply"]  # this person saved weight LOSS but asked about gain
    assert "saved goal is weight loss" in wrong and "You mentioned weight gain" in wrong
    assert "management" not in say(gain, EGG_CURRY)["reply"].lower()


def test_no_scientific_passage_leaks_into_a_food_composition_answer(gain):
    r = say(gain, EGG_CURRY)
    text = json.dumps(r).lower()
    for leak in ("finger millet", "ragi", "weight management", "citation", "passage", "pubmed", "doi"):
        assert leak not in text
    assert "statements" not in r


def test_only_rows_about_eggs_and_curry_are_returned_and_raw_is_kept_apart(gain):
    r = say(gain, EGG_CURRY)
    rows = [row for b in r["blocks"] for row in b["rows"]]
    assert rows and all("egg" in row[0].lower() for row in rows)
    assert not any("cola" in row[0].lower() for row in rows)
    cooked = [row for row in rows if "curry" in row[0].lower()]
    raw = [row for row in rows if "raw" in row[0].lower()]
    assert cooked and raw and cooked[0][1] != raw[0][1]  # cooked egg curry and raw egg are different figures
    block = r["blocks"][0]
    assert "per 100 g" in block["title"] and any("raw ingredient" in n for n in block["notes"])


def test_a_dish_with_no_recipe_nutrition_is_never_given_a_made_up_figure(gain):
    reply = say(gain, "How much protein does egg curry provide?")["reply"]
    assert "per-serving" in reply and not re.search(r"\b\d+(\.\d+)? g protein\b", reply)


def test_a_plain_food_question_is_still_answered_from_the_composition_tables(gain):
    r = say(gain, "How much protein is in 100 g of paneer?")
    assert "26" in r["reply"] and r["blocks"]


# 6-8. variety, regeneration, Indian-first ------------------------------------------------------------------------------

def test_a_week_does_not_repeat_a_lunch_or_dinner_while_other_eligible_dishes_exist(veg, planner):
    plan = draft(veg)
    chosen = ids(plan)
    assert len(chosen) == 14 and len(set(chosen)) == 14  # eighteen eligible dishes: no repeat is needed
    for day in plan["days"]:
        families = [planner.family(planner.library.recipes[m["recipe"]["id"]]) for m in day["meals"] if m["recipe"]]
        assert len(families) == len(set(families))


def test_three_drafts_of_the_same_profile_are_three_different_eligible_weeks(veg, planner):
    weeks = [draft(veg) for _ in range(3)]
    sets = [ids(w) for w in weeks]
    for a, b in ((0, 1), (1, 2), (0, 2)):  # a repeated draft is allowed only when the pool is exhausted and the draft says so
        assert sets[a] != sets[b] or "reuses most of the previous dishes" in " ".join(weeks[b]["notices"])
    for a, b in ((0, 1), (1, 2), (0, 2)):  # not just a reshuffle of days: new dishes come in
        # new dishes come in, unless the pool is too small and the draft says so (only dishes with a complete estimate are counted)
        assert set(sets[a]) != set(sets[b]) or "reuses most of the previous dishes" in " ".join(weeks[b]["notices"])
    for week in weeks:
        for day in week["days"]:
            for meal in day["meals"]:
                if meal["recipe"]:
                    detail = veg.get(f"/api/library/{meal['recipe']['id']}").json()
                    assert detail["unsuitable"] == []  # passes the saved diet and exclusions
                    # a preferred region ranks below a day that can be counted; it is not a filter. The excluded region is still never offered.
                    assert not SOUTH & set(meal["recipe"]["cuisines"])
                    if not INDIAN & set(meal["recipe"]["cuisines"]):
                        assert any("not labelled Indian" in line for line in meal["decision"]["limitations"])  # the record says so
                if meal["portion"]:
                    assert meal["portion"]["energy"] > 0 and meal["portion"]["servings"] in (0.5, 1, 1.5, 2)
        assert week["target"] and week["summary"]["meals_planned"] >= 14


def test_pressing_draft_again_never_overwrites_the_approved_plan(app):
    client = person(app, VEG)
    first = draft(client)
    approved = client.post("/api/dietitian/plan/adjust", json={"action": "approve_plan"}).json()["plan_approved"]
    again = draft(client)
    state = client.get("/api/dietitian/state").json()
    assert ids(state["plan_approved"]) == ids(approved) == ids(first)
    assert ids(again) != ids(first) and state["plan_approved"]["status"] == "approved"


def test_indian_regional_preferences_apply_to_this_person_only(veg, app, planner):
    plan = draft(veg)
    main = indian = 0
    for d in plan["days"]:
        for m in d["meals"]:
            if m["recipe"]:
                assert not SOUTH & set(m["recipe"]["cuisines"])
                main += m["slot"] in ("lunch", "dinner")
                indian += m["slot"] in ("lunch", "dinner") and bool(INDIAN & set(m["recipe"]["cuisines"]))
    assert indian >= main * 0.5  # a preference: most main dishes are Indian even though few Indian dishes have a complete estimate
    other = person(app, {**VEG, "display_name": "Other", "regions": [], "excluded_cuisines": [], "location": "Chennai"})
    prefs = planner.preferences(diet="vegetarian", excluded_cuisines=[], regions=[], cuisines=[])
    south = next(rid for rid, r in planner.library.recipes.items() if "South Indian" in r["cuisines"] and not planner.blockers(rid, "lunch", prefs))
    assert not planner.blockers(south, "lunch", prefs)  # not excluded for someone who did not exclude it
    barred = planner.preferences(diet="vegetarian", excluded_cuisines=["South Indian"], regions=[], cuisines=[])
    assert any("excluded" in why for why in planner.blockers(south, "lunch", barred))
    assert other.get("/api/profile").json()["profile"]["excluded_cuisines"] == []


# 9-10. meal replacement and follow-ups ---------------------------------------------------------------------------------

def test_a_replacement_is_proposed_first_and_changed_only_after_yes(app):
    client = person(app, VEG)
    before = draft(client)
    proposal = say(client, "replace dinner on day 2")
    assert "Nothing has changed yet" in proposal["reply"]
    assert plan_of(client) == before  # nothing moved
    rows = proposal["blocks"][0]["rows"]
    for _, title, *_ in rows:  # every offer fits the saved profile
        rid = next(r for r in client.post("/api/library", json={"q": title, "diet": ""}).json()["recipes"] if r["title"] == title)["id"]
        assert client.get(f"/api/library/{rid}").json()["unsuitable"] == []
    assert plan_of(client) == before
    say(client, "no")
    assert plan_of(client) == before
    say(client, "replace dinner on day 2")
    done = say(client, "2" if len(rows) > 1 else "yes")["reply"]
    after = plan_of(client)
    changed = [(i, m["slot"]) for i, (d0, d1) in enumerate(zip(before["days"], after["days"])) for m0, m1 in zip(d0["meals"], d1["meals"])
               if m0["recipe"] != m1["recipe"] for m in (m1,)]
    assert done.startswith("Done") and changed == [(1, "dinner")]


def test_a_replacement_cannot_bring_in_a_dish_the_profile_forbids(app):
    client = person(app, VEG)
    draft(client)
    r = client.post("/api/dietitian/plan/adjust", json={"action": "replace", "day_index": 0, "slot": "dinner", "recipe_id": "WB-4615207"})  # chicken tikka
    assert r.status_code == 422
    say(client, "replace dinner on day 1")
    reply = say(client, "chicken tikka")["reply"]  # not one of the offered dishes: nothing is applied
    assert "Done" not in reply


def test_follow_ups_about_this_meal_use_the_selected_meal(app):
    client = person(app, GAIN)
    plan = draft(client)
    assert "Which meal" in say(client, "Why did you suggest this?")["reply"]  # nothing selected yet: it does not guess
    day, meal = next((i, m) for i, d in enumerate(plan["days"]) for m in d["meals"] if m["slot"] == "dinner" and m["recipe"])
    assert client.post("/api/dietitian/focus", json={"day_index": day, "slot": "dinner"}).status_code == 200
    title = meal["recipe"]["title"]
    why = say(client, "Why did you suggest this?")["reply"]
    assert title in why and "saved goal is weight gain" in why and "estimated energy target" in why
    assert "above your estimated" in why  # gain: the target is above maintenance
    assert "Your saved goal is weight loss" not in why and "management" not in why.lower()
    protein = say(client, "How much protein does this meal provide?")["reply"]
    assert title in protein
    if meal["portion"]:
        assert f"{meal['portion']['servings']:g}" in protein and "estimates" in protein
    else:
        assert "won't guess" in protein
    swap = say(client, "Can I replace this with another Indian dish?")
    assert "Nothing has changed yet" in swap["reply"] and title in swap["reply"]
    assert all(INDIAN & set(c.strip() for c in row[2].split(",")) for row in swap["blocks"][0]["rows"])
    say(client, "yes")
    new = plan_of(client)["days"][day]
    assert next(m for m in new["meals"] if m["slot"] == "dinner")["recipe"]["title"] != title
    assert client.get("/api/dietitian/state").json()["focus"]["slot"] == "dinner"  # the conversation follows the new dish


def test_a_planned_dish_with_an_estimate_is_explained_from_its_own_numbers(app):
    client = person(app, VEG)
    plan = draft(client)
    day, meal = next((i, m) for i, d in enumerate(plan["days"]) for m in d["meals"] if m["portion"])
    r = say(client, f"Why did you suggest {meal['recipe']['title']}? How much protein does it have?")["reply"]
    p = meal["portion"]
    assert meal["recipe"]["title"] in r and f"{round(p['protein'])}" in r.replace(".0", "") or f"{p['protein']:.1f}" in r
    assert "of the day" in r and "g protein" in r


# the Ask page's shared answer: numbers and explanation must be about the same food ------------------------------------

def test_an_unrelated_scientific_passage_is_not_attached_to_a_food_composition_answer(gain, monkeypatch):
    import nutrivanta.answer as answer
    unrelated = {"text": "Vegetables, fruits, and berries are good sources of fibre, vitamin C and folate.", "citation": {"chunk_id": "x"}}
    monkeypatch.setattr(answer, "_rag", lambda *a, **k: {"status": "answered", "statements": [unrelated], "rejected_statements": 0})
    r = gain.post("/api/ask", json={"question": "How much protein does egg curry provide and why is it a good food?"}).json()
    assert r["status"] == "answered" and r["calculations"] and not r["statements"]  # the numbers stay, the stray passage goes
    assert all("egg" in row[0].lower() for c in r["calculations"] for row in c["rows"])
    # a passage that really is about the named food is still kept
    about = {"text": "Eggs are a source of protein and choline.", "citation": {"chunk_id": "y"}}
    monkeypatch.setattr(answer, "_rag", lambda *a, **k: {"status": "answered", "statements": [about], "rejected_statements": 0})
    kept = gain.post("/api/ask", json={"question": "How much protein does egg curry provide and why is it a good food?"}).json()
    assert [s["text"] for s in kept["statements"]] == [about["text"]]
