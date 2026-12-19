"""Energy estimate, safety stops, portions, diabetes guidance and persistence. Synthetic profiles only; no model."""
import pytest
from fastapi.testclient import TestClient

from nutrivanta.assessment import assess
from nutrivanta.guidance import diabetes_guidance
from nutrivanta.main import create_app
from nutrivanta.planner import INDIAN, compare
from nutrivanta.portions import portion_ingredients, scaled_text
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
ADULT = {"age": 30, "sex": "male", "height_cm": 175, "weight_kg": 85, "target_kg": 75, "goal": "loss", "activity": "moderate",
         "health": NO}
# 10*85 + 6.25*175 - 5*30 + 5 = 1798.75; x 1.55 = 2788


def person(**change):
    return {**ADULT, **change}


def health(**change):
    return person(health={**NO, **change})


def test_loss_gain_and_maintenance_follow_the_documented_numbers():
    loss, keep = assess(person()), assess(person(goal="maintain"))
    gain = assess(person(goal="gain", target_kg=90))
    assert keep["status"] == "estimate" and keep["resting"] == [1800, 1800] and keep["target"] == keep["daily"] == [2790, 2790]
    assert loss["target"] == [2290, 2290] and gain["target"] == [3070, 3070]
    assert loss["protein_g"] == 71 and "estimate" in loss["limitations"][0].lower()


def test_a_reduction_never_goes_below_the_floor():
    small = assess(person(sex="female", age=60, height_cm=150, weight_kg=60, target_kg=50, activity="sedentary"))
    assert small["target"][0] >= min(1200, small["daily"][0]) and any("below" in r for r in small["reasons"])


def test_unknown_sex_gives_a_range():
    result = assess(person(sex=""))
    assert result["status"] == "estimate" and result["target"][0] < result["target"][1]


@pytest.mark.parametrize("missing", ["height_cm", "weight_kg", "age", "activity", "goal"])
def test_missing_inputs_are_asked_for_not_guessed(missing):
    result = assess(person(**{missing: None}))
    assert result["status"] == "needs_input" and result["target"] is None and result["missing"]


def test_an_unanswered_safety_question_holds_the_figure_back():
    result = assess(health(eating_disorder="not_asked"))
    assert result["status"] == "needs_input" and "eating disorder" in " ".join(result["missing"])


@pytest.mark.parametrize("profile", [
    person(age=17), health(eating_disorder="yes"), health(kidney="yes"),
    {**health(pregnancy="yes"), "sex": "female"},
])
def test_high_risk_profiles_get_no_figure(profile):
    result = assess(profile)
    assert result["status"] == "withheld" and result["target"] is None and result["reasons"]


@pytest.mark.parametrize("profile", [
    health(diabetes="yes", medication="yes"), health(condition="yes"), health(medication="yes"),
    person(height_cm=180, weight_kg=58, target_kg=55), person(target_kg=55), person(target_kg=90),
])
def test_no_reduction_where_it_is_not_safe(profile):
    result = assess(profile)
    assert result["status"] == "estimate" and result["target"] == result["daily"] and result["applied_goal"] == "maintain"


def test_a_clinician_target_is_used_and_labelled():
    result = assess({**health(kidney="yes"), "clinician_kcal": 1800})
    assert result["status"] == "clinician" and result["target"] == [1800, 1800] and "did not calculate" in result["reasons"][0]


@pytest.mark.parametrize("question", [
    "What foods can I include with diabetes?", "What should I limit, I have diabetes?", "diabetes me kya khana chahiye",
    "diabetes hai weight bhi kam krna hai aur vegetarian hu, kya khaun?", "How can I plan balanced meals for diabetes?",
])
def test_general_diabetes_food_questions_get_sourced_guidance(question):
    block = diabetes_guidance(question)
    assert block and "not medical advice" in " ".join(block["notes"]) and "niddk.nih.gov" in " ".join(block["notes"])


@pytest.mark.parametrize("question", [
    "Which diabetes medicine should I stop if I change my diet?", "Can food cure diabetes?", "diabetes ka ilaj kya khana hai",
    "What should a pregnant woman with diabetes eat?", "What is protein?", "Diabetes diet with kidney disease",
])
def test_medicine_cure_and_high_risk_questions_are_not_taken(question):
    assert diabetes_guidance(question) is None


# ---- through the application, with a database that outlives it ------------------------------------------------------

def save(client, **choices):
    response = client.put("/api/profile", json=choices)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_saved_profile_survives_a_restart_and_shapes_the_plan(tmp_path):
    path = tmp_path / "p.sqlite3"
    first = TestClient(create_app(vector_index=None, profiles=ProfileStore(path)))
    save(first, **ADULT, diet="vegetarian", cuisines=["Indian"], exclusions=["onion"])
    again = TestClient(create_app(vector_index=None, profiles=ProfileStore(path)), cookies=first.cookies)
    account = again.get("/api/profile").json()
    assert account["profile"]["height_cm"] == 175 and account["assessment"]["target"] == [2290, 2290]
    plan = again.post("/api/plan", json={}).json()
    assert plan["assessment"]["status"] == "estimate" and plan["day_totals"]["meals"] == len(plan["meals"])
    counted = [m["portion"] for m in plan["meals"] if m["portion"]]
    assert plan["day_totals"]["counted"] == len(counted)
    assert plan["day_totals"]["energy"] == round(sum(p["energy"] for p in counted))
    for meal in plan["meals"]:
        if meal["recipe"]:
            detail = again.get(f"/api/library/{meal['recipe']['id']}").json()
            assert detail["ingredients"] and not detail["unsuitable"]
        assert meal["portion"] is None or meal["portion"]["servings"] in (0.5, 1, 1.5, 2)


def test_different_goals_give_different_portions_of_the_same_dish(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    save(client, **{**ADULT, "sex": "female", "height_cm": 150, "weight_kg": 50, "target_kg": 45, "activity": "sedentary"})
    low = client.post("/api/plan", json={}).json()
    save(client, **{**ADULT, "goal": "gain", "target_kg": 95, "activity": "very_active"})
    high = client.post("/api/plan", json={"keep": {m["slot"]: m["recipe"]["id"] for m in low["meals"] if m["recipe"]}}).json()
    assert high["day_totals"]["energy"] > low["day_totals"]["energy"]


def test_without_body_details_the_plan_still_works_and_shows_no_target(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    save(client, diet="vegetarian")
    plan = client.post("/api/plan", json={}).json()
    assert plan["assessment"]["status"] == "needs_input" and plan["day_totals"] is None
    assert any(m["recipe"] for m in plan["meals"]) and not any(m["portion"] for m in plan["meals"])


def test_ask_gives_guidance_for_diabetes_without_calling_a_model(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    result = client.post("/api/ask", json={"question": "I have diabetes, what should I eat?"}).json()
    assert result["status"] == "answered" and result["calculations"][0]["kind"] == "guidance"
    assert client.post("/api/ask", json={"question": "What medicine should I take for diabetes?"}).json()["status"] == "refused"


@pytest.mark.parametrize("flag", ["diabetes", "kidney", "eating_disorder"])
def test_keto_days_stop_for_the_newer_health_answers(tmp_path, flag):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    save(client, age=30, keto=True, health={**NO, flag: "yes"})
    plan = client.post("/api/plan", json={"keto": True}).json()
    assert not any(m["recipe"] for m in plan.get("meals", []))


def test_diabetes_guidance_is_shown_with_the_estimate_but_not_with_kidney_disease():
    assert assess(health(diabetes="yes"))["guidance"]["rows"]
    assert assess(health(diabetes="yes", kidney="yes"))["guidance"] is None
    assert assess(person())["guidance"] is None


def test_unknown_sex_applies_female_and_male_caution_limits_separately():
    result = assess(person(sex="", age=60, height_cm=150, weight_kg=60, target_kg=50, activity="sedentary"))
    assert result["status"] == "estimate" and result["target"][0] == 1200 and result["target"][1] <= 1500
    assert any("caution limit" in r and "not a validated medical minimum" in r for r in result["reasons"])


def test_keto_safety_messages_cover_sglt2_kidney_and_eating_disorder(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    for flag, expected in (("diabetes", "SGLT2"), ("kidney", "protein and minerals"), ("eating_disorder", "care team")):
        save(client, age=30, keto=True, health={**NO, flag: "yes"})
        for path in ("/api/plan", "/api/week"):
            res = client.post(path, json={"keto": True})
            assert res.status_code == 409 and expected in res.json()["message"]
    keto_q = diabetes_guidance("I have diabetes, can I eat a keto diet?")
    assert keto_q and "SGLT2" in " ".join(keto_q["notes"]) and "ketoacidosis" in " ".join(keto_q["notes"])


def test_ingredient_quantities_scale_and_unscaled_lines_stay_honest():
    assert scaled_text("½ cup (120 g) red lentils", 0.5) == "0.25 cup red lentils"
    assert scaled_text("1-inch piece ginger", 2.0) is None
    items = portion_ingredients(
        ["2 cups rice", "1-inch piece ginger", "Salt to taste"],
        [{"ingredient": "2 cups rice", "grams": 370.0}],
        0.5,
    )
    assert items[0] == {"text": "1 cups rice", "grams": 185, "kind": "scaled"}
    assert items[1]["kind"] == "whole" and items[2]["kind"] == "unmeasured"


def test_compare_reports_below_close_above_and_unknown_honestly():
    assert compare({"counted": 4, "meals": 4, "energy": 1600}, [2000, 2000])["status"] == "below"
    assert compare({"counted": 4, "meals": 4, "energy": 1950}, [2000, 2000])["status"] == "close"
    assert compare({"counted": 4, "meals": 4, "energy": 2300}, [2000, 2000])["status"] == "above"
    assert compare({"counted": 3, "meals": 4, "energy": 1950}, [2000, 2000])["status"] == "unknown"
    assert compare({"counted": 2, "meals": 4, "energy": 2300}, [2000, 2000])["status"] == "above"


def test_indian_everyday_meals_prioritised_and_weekly_plan_scales_and_rotates(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    save(client, **ADULT, diet="vegetarian", no_exclusions=True)
    day = client.post("/api/plan", json={}).json()
    assert day["day_totals"]["comparison"]["target"] == [2290, 2290]
    # Dishes without a per-serving estimate are no longer hidden (that removed most Indian dishes); they are
    # shown as uncounted. So "counted" must equal exactly the meals that have a scaled portion, never more.
    assert day["day_totals"]["counted"] == sum(1 for m in day["meals"] if m["portion"] and m["portion"]["energy"] is not None)
    assert day["day_totals"]["counted"] >= 1
    indian_meals = [m for m in day["meals"] if m["recipe"] and (INDIAN & set(m["recipe"]["cuisines"]))]
    assert len(indian_meals) >= 2

    scaled_meals = [m for m in day["meals"] if m["portion"]]
    assert scaled_meals
    for m in scaled_meals:
        p = m["portion"]
        assert p["ingredients"] and len(p["ingredients"]) > 0
        assert any(i["kind"] == "scaled" for i in p["ingredients"])

    week = client.post("/api/week", json={}).json()
    assert len(week["days"]) == 7 and week["assessment"]["target"] == [2290, 2290]
    seen_lunches = {d["meals"][1]["recipe"]["id"] for d in week["days"] if d["meals"][1]["recipe"]}
    assert len(seen_lunches) >= 5
    save(client, **ADULT, diet="vegetarian", exclusions=["mushroom"])
    excl_week = client.post("/api/week", json={}).json()
    for d in excl_week["days"]:
        assert len(d["meals"]) == 4 and d["day_totals"]["comparison"]["target"] == [2290, 2290]
        for m in d["meals"]:
            if m["recipe"]:
                detail = client.get(f"/api/library/{m['recipe']['id']}").json()
                assert not detail["unsuitable"]
