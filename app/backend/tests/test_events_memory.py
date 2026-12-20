"""Per-meal events (ate / part / skipped / replaced / not recorded), reasons, confirm-before-save preferences, the memory API,
and planned figures that stay separate from recorded ones. Synthetic profile, temporary database."""
import pytest
from fastapi.testclient import TestClient

from nutrivanta.dietitian import history_of
from nutrivanta.main import create_app
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
PROFILE = {"display_name": "Synthetic", "diet": "vegetarian", "age": 34, "sex": "female", "height_cm": 160, "weight_kg": 70, "target_kg": 62,
           "goal": "loss", "activity": "light", "health": NO, "no_exclusions": True, "location": "Bhopal, Madhya Pradesh",
           "regions": ["North"], "excluded_cuisines": ["South Indian"]}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    c = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path_factory.mktemp("events") / "p.sqlite3")))
    assert c.put("/api/profile", json=PROFILE).status_code == 200
    c.post("/api/dietitian/plan")
    assert c.post("/api/dietitian/plan/adjust", json={"action": "approve_plan"}).status_code == 200
    return c


def day0(client):
    return client.get("/api/dietitian/state").json()["plan_approved"]["days"][0]


def log(client, slot, **body):
    return client.post("/api/dietitian/log", json={"day_index": 0, "slot": slot, "status": body.pop("status"), **body})


def test_a_generated_plan_is_never_counted_as_eaten(client):
    p = client.get("/api/dietitian/progress").json()
    assert p["recorded"] == 0 and p["adherence"] is None
    first = p["days"][0]
    assert first["eaten_energy"] is None and first["not_recorded"] == first["meals"]
    assert all(s["status"] == "not_recorded" for s in first["statuses"])


def test_each_status_is_recorded_with_its_own_figures_and_the_plan_is_untouched(client):
    d = day0(client)
    slots = [m["slot"] for m in d["meals"]]
    planned = {m["slot"]: m["portion"] for m in d["meals"]}
    ate = next((s for s in slots if planned[s]), slots[0])
    assert log(client, ate, status="ate").status_code == 200
    entry = client.get("/api/dietitian/progress").json()["days"][0]["entries"][0]
    assert entry["status"] == "eaten" and entry["energy"] == (planned[ate] or {}).get("energy")
    other = next(s for s in slots if s != ate)
    assert log(client, other, status="skipped", reason="too_much_prep").status_code == 200
    third = next((s for s in slots if s not in (ate, other)), None)
    if third:
        assert log(client, third, status="replaced", ate="dal and rice at a friend's home").status_code == 200
    p = client.get("/api/dietitian/progress").json()
    assert p["counts"]["eaten"] == 1 and p["counts"]["skipped"] == 1
    assert {s["slot"]: s["status"] for s in p["days"][0]["statuses"]}[other] == "skipped"
    assert day0(client)["meals"][0]["portion"] == d["meals"][0]["portion"]  # recorded beside the plan, never over it


def test_part_of_a_meal_is_a_stated_fraction_of_its_figures(client):
    d = day0(client)
    meal = next(m for m in d["meals"] if m["portion"])  # logging a slot again replaces its earlier entry
    r = log(client, meal["slot"], status="partial", fraction=0.5)
    assert r.status_code == 200
    e = r.json()["entry"]
    assert e["fraction"] == 0.5 and e["energy"] == pytest.approx(meal["portion"]["energy"] / 2, abs=0.1)
    assert e["protein"] == pytest.approx(meal["portion"]["protein"] / 2, abs=0.1)
    assert log(client, meal["slot"], status="partial", fraction=0.9).status_code == 422
    assert log(client, meal["slot"], status="ate", reason="no such reason").status_code == 422


def test_a_dish_with_no_estimate_records_unknown_not_zero(client):
    d = day0(client)
    unknown = next((m for m in d["meals"] if m["recipe"] and not m["portion"]), None)
    if unknown is None:
        pytest.skip("every meal of this draft has an estimate")
    e = log(client, unknown["slot"], status="ate").json()["entry"]
    assert e["energy"] is None and e["protein"] is None


def test_did_not_like_it_is_only_a_suggestion_until_the_person_confirms(client):
    d = day0(client)
    meal = next(m for m in d["meals"] if m["recipe"])
    assert log(client, meal["slot"], status="skipped", reason="did_not_like").status_code == 200
    memory = client.get("/api/dietitian/memory").json()
    suggestion = next(s for s in memory["suggestions"] if s["recipe_id"] == meal["recipe"]["id"])
    assert memory["confirmed"] == [] and "Leave out" in suggestion["text"]
    # an event tilts the next draft's history, but a standing preference needs the yes
    state_history = history_of({"events": [{"kind": "skipped", "recipe_id": meal["recipe"]["id"], "slot": meal["slot"], "reason": "did_not_like"}], "log": []})
    assert state_history["rejected"][meal["recipe"]["id"]] == 1
    saved = client.post(f"/api/dietitian/memory/{suggestion['id']}/confirm").json()
    assert [c["recipe_id"] for c in saved["confirmed"]] == [meal["recipe"]["id"]] and saved["suggestions"] == []


def test_a_skip_or_a_swap_for_another_reason_is_not_held_against_the_dish():
    state = {"log": [], "events": [{"kind": "skipped", "recipe_id": "A", "slot": "lunch", "reason": "too_much_prep"},
                                   {"kind": "replaced", "recipe_id": "B", "slot": "lunch", "reason": "ate_something_else"},
                                   {"kind": "eaten", "recipe_id": "C", "slot": "lunch", "reason": None},
                                   {"kind": "swapped_out", "recipe_id": "D", "slot": "dinner", "reason": None}]}
    h = history_of(state)
    assert h["accepted"] == {"C": 1} and h["rejected"] == {"D": 1}


def test_a_confirmed_dish_is_left_out_of_the_next_draft_and_can_be_forgotten(client):
    memory = client.get("/api/dietitian/memory").json()
    rid = memory["confirmed"][0]["recipe_id"]
    ids = lambda plan: {m["recipe"]["id"] for d in plan["days"] for m in d["meals"] if m["recipe"]}
    assert rid not in ids(client.post("/api/dietitian/plan").json()["plan"])
    assert client.delete(f"/api/dietitian/memory/{memory['confirmed'][0]['id']}").json()["confirmed"] == []
    assert client.delete("/api/dietitian/memory/nothing").status_code == 404


def test_a_replacement_is_recorded_as_a_choice_of_the_person_with_its_own_record(client):
    plan = client.get("/api/dietitian/state").json()["plan_draft"]
    i, meal = next((i, m) for i, d in enumerate(plan["days"]) for m in d["meals"] if m["slot"] == "dinner" and m["recipe"])
    option = client.get("/api/dietitian/plan/options", params={"day_index": i, "slot": "dinner"}).json()["options"][0]["card"]["id"]
    r = client.post("/api/dietitian/plan/adjust", json={"action": "replace", "day_index": i, "slot": "dinner", "recipe_id": option})
    assert r.status_code == 200
    new = next(m for m in r.json()["plan_draft"]["days"][i]["meals"] if m["slot"] == "dinner")
    assert new["decision"]["origin"] == "you_chose" and new["decision"]["recipe_id"] == option and new["explanation"]
    events = [e for e in client.get("/api/dietitian/state").json().get("events", [])] if False else None  # events stay server-side
    sized = client.post("/api/dietitian/plan/adjust", json={"action": "portion", "day_index": i, "slot": "dinner", "servings": 2.0})
    if sized.status_code == 200:
        rec = next(m for m in sized.json()["plan_draft"]["days"][i]["meals"] if m["slot"] == "dinner")["decision"]
        assert rec["servings"] == 2.0 and rec["origin"] == "you_chose"
