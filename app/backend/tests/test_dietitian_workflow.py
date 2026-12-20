"""The connected journey: profile, consultation, assessment, draft, replacement, portion, approval, record, restart.
Synthetic profiles and a temporary database only; nothing here touches var/."""
import pytest
from fastapi.testclient import TestClient

from nutrivanta.main import create_app
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
PROFILE = {"display_name": "Synthetic", "diet": "vegetarian", "age": 34, "sex": "female", "height_cm": 160, "weight_kg": 70,
           "target_kg": 62, "goal": "loss", "activity": "light", "health": NO, "no_exclusions": True,
           "location": "Bhopal, Madhya Pradesh", "regions": ["Bhopali", "Malwa", "North"], "excluded_cuisines": ["South Indian"]}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return tmp_path_factory.mktemp("dietitian") / "p.sqlite3"


@pytest.fixture(scope="module")
def make(db):
    return lambda cookies=None: TestClient(create_app(vector_index=None, profiles=ProfileStore(db)), cookies=cookies)


@pytest.fixture(scope="module")
def journey(make):
    client = make()
    assert client.put("/api/profile", json=PROFILE).status_code == 200
    return client


def meals(plan):
    return [(i, m) for i, d in enumerate(plan["days"]) for m in d["meals"]]


def test_the_dietitian_loads_the_saved_profile_and_says_it_is_an_ai(journey):
    state = journey.get("/api/dietitian/state").json()
    assert "AI assistant" in state["opening"] and "Bhopal" in state["opening"] and "vegetarian" in state["opening"]
    assert state["assessment"]["status"] == "estimate" and state["assessment"]["target"] and not state["assessment_reviewed"]
    # nothing already known is asked again
    assert state["profile_summary"]["missing_fields"] == []
    assert any("Bhopali" in n and "Malwa" in n for n in state["profile_summary"]["region_notes"])


def test_the_assessment_is_the_one_deterministic_calculation_and_invents_no_targets(journey):
    state = journey.get("/api/dietitian/state").json()
    a = state["assessment"]
    assert a["protein_g"] == round(0.83 * 70) and a["fat_g"] is None and a["carb_g"] is None
    assert journey.post("/api/dietitian/assess").json()["assessment_reviewed"] is True
    assert journey.get("/api/dietitian/state").json()["assessment_reviewed"] is True


def test_the_week_is_built_from_the_profile_and_totals_add_up(journey):
    plan = journey.post("/api/dietitian/plan").json()["plan"]
    assert plan["status"] == "draft" and len(plan["days"]) == 7
    for _, meal in meals(plan):
        if meal["recipe"]:
            assert "South Indian" not in meal["recipe"]["cuisines"] and "Tamil" not in meal["recipe"]["cuisines"]
    for day in plan["days"]:
        counted = [m["portion"] for m in day["meals"] if m["portion"]]
        assert day["day_totals"]["counted"] == len(counted)
        if counted and all(p["energy"] is not None for p in counted):
            assert day["day_totals"]["energy"] == round(sum(p["energy"] for p in counted))
        assert day["day_totals"]["comparison"]["status"] in ("close", "below", "above", "unknown")
    assert plan["summary"]["meals_planned"] > 0 and plan["summary"]["meals_counted"] <= plan["summary"]["meals_planned"]


def test_a_portion_rescales_the_ingredients_and_the_day_is_added_up_again(journey):
    plan = journey.get("/api/dietitian/state").json()["plan_draft"]
    i, meal = next((i, m) for i, m in meals(plan) if m["portion"])
    before = meal["portion"]
    new = 3.0 if before["servings"] != 3.0 else 1.0
    after = journey.post("/api/dietitian/plan/adjust", json={"action": "portion", "day_index": i, "slot": meal["slot"], "servings": new}).json()["plan"]
    sized = next(m for m in after["days"][i]["meals"] if m["slot"] == meal["slot"])["portion"]
    assert sized["servings"] == new and sized["energy"] == pytest.approx(before["energy"] * new / before["servings"], rel=0.02)
    scaled = [x for x in sized["ingredients"] if x["kind"] == "scaled"]
    assert scaled and any(a["text"] != b["text"] for a, b in zip(scaled, [x for x in before["ingredients"] if x["kind"] == "scaled"]))
    counted = [m["portion"]["energy"] for m in after["days"][i]["meals"] if m["portion"]]
    assert after["days"][i]["day_totals"]["energy"] == round(sum(counted))
    bad = journey.post("/api/dietitian/plan/adjust", json={"action": "portion", "day_index": i, "slot": meal["slot"], "servings": 7})
    assert bad.status_code == 422


def test_one_meal_is_replaced_without_regenerating_the_week(journey):
    plan = journey.get("/api/dietitian/state").json()["plan_draft"]
    i, meal = next((i, m) for i, m in meals(plan) if m["recipe"] and m["slot"] in ("lunch", "dinner"))
    options = journey.get("/api/dietitian/plan/options", params={"day_index": i, "slot": meal["slot"]}).json()["options"]
    assert options and all(o["card"]["id"] != meal["recipe"]["id"] for o in options)
    for o in options:
        assert not {"South Indian"} & set(o["card"]["cuisines"])
    choice = options[0]["card"]["id"]
    after = journey.post("/api/dietitian/plan/adjust", json={"action": "replace", "day_index": i, "slot": meal["slot"], "recipe_id": choice}).json()["plan"]
    untouched = [(j, m["recipe"]["id"] if m["recipe"] else None) for j, m in meals(after) if not (j == i and m["slot"] == meal["slot"])]
    assert untouched == [(j, m["recipe"]["id"] if m["recipe"] else None) for j, m in meals(plan) if not (j == i and m["slot"] == meal["slot"])]
    assert next(m for m in after["days"][i]["meals"] if m["slot"] == meal["slot"])["recipe"]["id"] == choice


def test_a_replacement_that_breaks_a_restriction_is_refused(journey):
    plan = journey.get("/api/dietitian/state").json()["plan_draft"]
    i, meal = next((i, m) for i, m in meals(plan) if m["recipe"])
    response = journey.post("/api/dietitian/plan/adjust", json={"action": "replace", "day_index": i, "slot": meal["slot"], "recipe_id": "no-such-recipe"})
    assert response.status_code == 422
    meat = journey.post("/api/dietitian/plan/adjust", json={"action": "replace", "day_index": i, "slot": meal["slot"], "recipe_id": "WB-4615207"})
    assert meat.status_code == 422 and "can't be used" in meat.json()["message"]


def test_draft_and_approved_plans_stay_distinct_and_survive_a_restart(journey, make):
    assert journey.get("/api/dietitian/progress").json()["has_plan"] is False
    assert journey.post("/api/dietitian/log", json={"day_index": 0, "slot": "lunch", "status": "eaten"}).status_code == 422  # nothing approved
    approved = journey.post("/api/dietitian/plan/adjust", json={"action": "approve_plan"}).json()["plan_approved"]
    assert approved["status"] == "approved" and approved["start_date"]
    plan = journey.get("/api/dietitian/state").json()["plan_draft"]
    i, meal = next((i, m) for i, m in meals(plan) if m["portion"])
    change = 0.5 if meal["portion"]["servings"] != 0.5 else 1.5
    journey.post("/api/dietitian/plan/adjust", json={"action": "portion", "day_index": i, "slot": meal["slot"], "servings": change})
    state = journey.get("/api/dietitian/state").json()
    drafted = next(m for m in state["plan_draft"]["days"][i]["meals"] if m["slot"] == meal["slot"])["portion"]["servings"]
    kept = next(m for m in state["plan_approved"]["days"][i]["meals"] if m["slot"] == meal["slot"])["portion"]["servings"]
    assert drafted == change and kept == meal["portion"]["servings"]   # editing the draft leaves the approved plan alone
    restored = journey.post("/api/dietitian/plan/adjust", json={"action": "restore_approved"}).json()["plan_draft"]
    assert next(m for m in restored["days"][i]["meals"] if m["slot"] == meal["slot"])["portion"]["servings"] == kept
    again = make(journey.cookies).get("/api/dietitian/state").json()   # a new application on the same database
    assert again["plan_approved"]["approved_at"] == approved["approved_at"]
    assert again["profile_summary"]["location"] == "Bhopal, Madhya Pradesh"


def test_progress_shows_only_what_was_recorded(journey):
    before = journey.get("/api/dietitian/progress").json()
    assert before["recorded"] == 0 and before["adherence"] is None and before["weight_change"] is None
    approved = journey.get("/api/dietitian/state").json()["plan_approved"]
    day = approved["days"][0]
    eaten, skipped = day["meals"][0], day["meals"][1]
    assert journey.post("/api/dietitian/log", json={"day_index": 3, "slot": eaten["slot"], "status": "eaten"}).status_code == 422  # future
    r = journey.post("/api/dietitian/log", json={"day_index": 0, "slot": eaten["slot"], "status": "eaten", "rating": 4, "note": "tasty"})
    assert r.status_code == 200
    journey.post("/api/dietitian/log", json={"day_index": 0, "slot": skipped["slot"], "status": "skipped"})
    p = journey.get("/api/dietitian/progress").json()
    assert p["counts"] == {"eaten": 1, "partial": 0, "skipped": 1, "replaced": 0} and p["adherence"] == {"eaten": 1, "partial": 0, "of": 2}
    assert p["ratings"] == {"n": 1, "average": 4.0}
    day0 = p["days"][0]
    assert day0["recorded"] == 2
    if eaten["portion"]:
        assert day0["eaten_energy"] == round(eaten["portion"]["energy"])
    else:
        assert day0["eaten_energy"] is None          # no estimate for that dish: never invented
    journey.post("/api/dietitian/weight", json={"kg": 70})
    assert journey.get("/api/dietitian/progress").json()["weight_change"] is None   # one weight is not a trend
    assert journey.post("/api/dietitian/weight", json={"kg": 5}).status_code == 422


def test_chat_fills_only_missing_details_and_changes_the_plan(make):
    client = make()
    client.put("/api/profile", json={"display_name": "Chat", "diet": "vegetarian", "health": NO, "no_exclusions": True})
    first = client.post("/api/dietitian/consult", json={"message": "I am 34, female, 160 cm and 70 kg, I want to lose weight to 62 kg, light exercise"}).json()
    profile = client.get("/api/profile").json()["profile"]
    assert (profile["age"], profile["height_cm"], profile["weight_kg"], profile["target_kg"], profile["goal"], profile["activity"]) == (34, 160, 70, 62, "loss", "light")
    assert "added to your profile" in first["reply"] and "estimate" in first["reply"]
    second = client.post("/api/dietitian/consult", json={"message": "actually I weigh 90 kg"}).json()
    assert client.get("/api/profile").json()["profile"]["weight_kg"] == 70 and "stays as it is" in second["reply"]
    assert "draft" in client.post("/api/dietitian/consult", json={"message": "please make my meal plan"}).json()["reply"]
    reply = client.post("/api/dietitian/consult", json={"message": "replace dinner on day 2"}).json()["reply"]
    assert "Nothing has changed yet" in reply  # a change is proposed first
    assert "Only that meal changed" in client.post("/api/dietitian/consult", json={"message": "yes"}).json()["reply"]
    assert "Which day" in client.post("/api/dietitian/consult", json={"message": "replace my lunch"}).json()["reply"]
    food = client.post("/api/dietitian/consult", json={"message": "How much protein is in 100 g of paneer?"}).json()
    assert food["reply"] and food["blocks"]


def test_a_high_risk_profile_gets_no_figures_in_the_assessment_or_plan(make):
    client = make()
    client.put("/api/profile", json={**PROFILE, "display_name": "Risk", "health": {**NO, "eating_disorder": "yes"}})
    state = client.get("/api/dietitian/state").json()
    assert state["assessment"]["status"] == "withheld" and state["assessment"]["energy_target"] is None
    plan = client.post("/api/dietitian/plan").json()["plan"]
    assert all(d["day_totals"] is None for d in plan["days"]) and all(m["portion"] is None for _, m in meals(plan))
    chat = client.post("/api/dietitian/consult", json={"message": "I am 34, 160 cm, 50 kg, want to lose weight"}).json()["reply"]
    assert "kcal" not in chat


def test_without_a_profile_nothing_is_assessed_or_planned(make):
    client = make()
    state = client.get("/api/dietitian/state").json()
    assert state["assessment"]["energy_target"] is None and "My Profile" in state["opening"]
    assert client.post("/api/dietitian/plan").status_code == 409
    assert client.post("/api/dietitian/assess").status_code == 409
    assert "without a profile" in client.post("/api/dietitian/consult", json={"message": "I am 30 and 70 kg"}).json()["reply"]


def test_regions_are_matched_only_to_labels_the_library_really_has(make):
    client = make()
    client.put("/api/profile", json={**PROFILE, "display_name": "Regions"})
    notes = client.get("/api/profile").json()["conflicts"]
    assert any("Bhopali" in n and "Malwa" in n and "cannot be matched" in n for n in notes)
    assert any("North" in n and "North Indian" in n for n in notes)
    assert any("South Indian" in n and "ruled out" in n for n in notes)
    assert client.put("/api/profile", json={**PROFILE, "excluded_cuisines": ["Martian"]}).status_code == 422
    assert client.put("/api/profile", json={**PROFILE, "location": "12 Main St"}).status_code == 422
