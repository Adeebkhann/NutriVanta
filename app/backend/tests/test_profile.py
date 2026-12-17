"""Saved profiles: storage, isolation, and that saved restrictions reach every plan and swap. No model needed."""
import hashlib
import re

import pytest
from fastapi.testclient import TestClient

from nutrivanta.main import COOKIE, create_app
from nutrivanta.profiles import ProfileStore


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return tmp_path_factory.mktemp("profiles") / "profiles.sqlite3"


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


def plan(client, **body):
    response = client.post("/api/plan", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def dishes(result):
    return {m["slot"]: m["recipe"]["id"] for m in result["meals"] if m["recipe"]}


def words(client, rid):
    d = client.get(f"/api/library/{rid}").json()
    return " . ".join([d["title"], *[i.get("text", "") for i in d["ingredients"]], *d["steps"]]).lower()


def test_no_profile_means_nothing_saved_and_no_cookie(client):
    assert client.get("/api/profile").json() == {"profile": None, "missing": False, "conflicts": [], "notices": []}
    assert plan(client)["applied"] is None and not client.cookies


def test_create_retrieve_and_update(client):
    saved = save(client, display_name="Asha", diet="vegan", cuisines=["Indian"], favourite_foods=["Chickpea"],
                 dislikes=["okra"], exclusions=["onion garlic"], times={"breakfast": "07:30"}, slots=["breakfast", "dinner"],
                 max_minutes=60)["profile"]
    assert saved["exclusions"] == ["onion", "garlic"] and saved["favourite_foods"] == ["chickpea"]
    assert client.get("/api/profile").json()["profile"] == saved
    assert saved["times"]["breakfast"] == "07:30" and saved["slots"] == ["breakfast", "dinner"]
    updated = save(client, display_name="Asha", exclusions=["garlic"])["profile"]
    assert updated["exclusions"] == ["garlic"] and updated["dislikes"] == [] and updated["diet"] == "vegetarian"


def test_the_cookie_is_private_and_only_its_hash_is_stored(client, db):
    response = client.put("/api/profile", json={"display_name": "Ravi"})
    header = response.headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=strict" in header
    token = client.cookies[COOKIE]
    stored = db.read_bytes()
    assert token.encode() not in stored and hashlib.sha256(token.encode()).hexdigest().encode() in stored


def test_one_person_never_sees_anothers_profile(app):
    asha, ravi = TestClient(app), TestClient(app)
    save(asha, display_name="Asha", exclusions=["onion"])
    assert ravi.get("/api/profile").json()["profile"] is None
    save(ravi, display_name="Ravi", exclusions=["mushroom"])
    assert asha.get("/api/profile").json()["profile"]["exclusions"] == ["onion"]
    assert plan(ravi)["applied"]["exclusions"] == ["mushroom"]
    ravi.delete("/api/profile")
    assert asha.get("/api/profile").json()["profile"]["display_name"] == "Asha"


def test_a_made_up_cookie_opens_nothing_and_is_never_adopted(app):
    intruder = TestClient(app, cookies={COOKIE: "guessed-value"})
    assert intruder.get("/api/profile").json() == {"profile": None, "missing": True, "conflicts": [], "notices": []}
    save(intruder, display_name="New")
    assert intruder.cookies.get(COOKIE, domain="testserver.local") != "guessed-value"


def test_saved_exclusions_apply_to_every_plan_and_swap(client):
    save(client, exclusions=["onion", "garlic"])
    result = plan(client, excluded="")  # the request cannot switch a saved exclusion off
    assert result["applied"]["exclusions"] == ["onion", "garlic"]
    day, shown = dishes(result), []
    for turn in range(5):
        for card in [m["recipe"] for m in result["meals"] if m["recipe"]] + [a for m in result["meals"] for a in m["alternatives"]]:
            assert not re.search(r"\b(onions?|garlic|shallots?)\b", words(client, card["id"])), card["title"]
        shown += dishes(result).values()
        result = plan(client, keep=dishes(result), swap=("lunch", "dinner")[turn % 2], shown=shown, variation=turn)
    assert day


def test_a_saved_vegan_diet_cannot_be_overridden(client):
    save(client, diet="vegan")
    for rid in dishes(plan(client, diet="vegetarian")).values():
        assert "Vegan" in client.get(f"/api/library/{rid}").json()["diet"]


def test_new_restrictions_remove_kept_dishes(client):
    save(client)
    day = dishes(plan(client, everyday=False))
    save(client, exclusions=["onion", "dairy", "wheat"], diet="vegan")
    after = plan(client, everyday=False, keep=day)
    for meal in after["meals"]:
        if meal["recipe"] is None or meal["recipe"]["id"] != day[meal["slot"]]:
            assert "was removed" in meal["note"]


def test_schedule_is_applied(client):
    save(client, slots=["dinner", "breakfast"], times={"dinner": "19:15"})
    meals = plan(client)["meals"]
    assert [m["slot"] for m in meals] == ["breakfast", "dinner"] and meals[1]["time"] == "19:15"


def test_dislikes_are_avoided_and_favourites_preferred(client):
    save(client, dislikes=["potato"])
    for variation in range(4):
        for rid in dishes(plan(client, variation=variation)).values():
            assert "potato" not in words(client, rid)
    save(client, favourite_dishes=["WB-4656174"], everyday=False)  # a drink: saving it does not make it a meal
    assert "WB-4656174" not in dishes(plan(client)).values()
    save(client)  # return to default everyday=True before picking a meal alternative
    first = plan(client)["meals"][3]
    wanted = first["alternatives"][0]["id"]
    saved = save(client, favourite_dishes=[wanted])
    assert saved["profile"]["favourite_dishes"][0]["title"]
    chosen = [m for m in plan(client)["meals"] if m["recipe"] and m["recipe"]["id"] == wanted]
    assert chosen and "You saved this dish as a favourite." in chosen[0]["reasons"]
    save(client, cuisines=["South Indian"])
    assert any("which you prefer" in r for m in plan(client)["meals"] for r in m["reasons"])


def test_exclusions_beat_favourites_and_the_conflict_is_shown(client):
    butter = client.post("/api/library", json={"q": "dal makhani", "everyday": False}).json()["recipes"][0]["id"]
    saved = save(client, favourite_foods=["paneer"], favourite_dishes=[butter], exclusions=["dairy"])
    assert any("paneer" in c for c in saved["conflicts"]) and any("will not be suggested" in c for c in saved["conflicts"])
    for variation in range(4):
        result = plan(client, variation=variation)
        assert butter not in dishes(result).values()
        for rid in dishes(result).values():
            assert "paneer" not in words(client, rid)


def test_unanswered_exclusions_are_not_the_same_as_none(client):
    assert save(client)["profile"]["no_exclusions"] is False
    assert save(client, no_exclusions=True)["profile"]["no_exclusions"] is True
    assert save(client, no_exclusions=True, exclusions=["okra"])["profile"]["no_exclusions"] is False


def test_reset_and_delete(client, db):
    save(client, display_name="Meera", exclusions=["mushroom"])
    reset = save(client, display_name="Meera")["profile"]
    assert reset["exclusions"] == [] and reset["favourite_dishes"] == []
    save(client, display_name="Meerakeyword", exclusions=["kohlrabi"])
    response = client.delete("/api/profile")
    assert response.json()["profile"] is None and not client.cookies
    assert b"Meerakeyword" not in db.read_bytes() and b"kohlrabi" not in db.read_bytes()


def test_a_lost_profile_stops_planning_instead_of_dropping_restrictions(app):
    lost = TestClient(app, cookies={COOKIE: "was-valid-once"})
    response = lost.post("/api/plan", json={})
    assert response.status_code == 409 and "no day was planned" in response.json()["message"]


def test_a_broken_database_stops_planning(tmp_path):
    path = tmp_path / "broken.sqlite3"
    path.write_text("this is not a database" * 50)
    broken = TestClient(create_app(vector_index=None, profiles=ProfileStore(path)), cookies={COOKIE: "x"})
    assert broken.post("/api/plan", json={}).status_code == 503


@pytest.mark.parametrize("body", [
    # Age, height, weight and yes/no health answers have fields of their own now; free text about health is still refused.
    {"age": 12}, {"weight_kg": 700}, {"conditions": ["diabetes"]}, {"health": {"condition": "diabetes"}},
    {"health": {"medication_name": "yes"}}, {"exclusions": ["diabetes"]},
    {"dislikes": ["peanut allergy"]}, {"display_name": "a@b.com"}, {"exclusions": ["9876543210"]},
    {"cuisines": ["Martian"]}, {"slots": []},
])
def test_personal_or_health_details_are_refused_and_not_echoed(client, body):
    response = client.put("/api/profile", json=body)
    assert response.status_code == 422
    assert not any(str(v) in response.text for value in body.values() for v in (value if isinstance(value, list) else [value])
                   if len(str(v)) > 4)
    assert not client.cookies


def test_ordinary_foods_with_medical_looking_words_are_accepted(client):
    assert save(client, exclusions=["kidney beans"])["profile"]["exclusions"] == ["kidney beans"]


def test_profile_contents_are_not_logged(client, caplog, capsys):
    caplog.set_level("DEBUG")
    save(client, display_name="Zebrafish", exclusions=["kumquat"])
    plan(client)
    output = caplog.text + "".join(capsys.readouterr())
    assert "Zebrafish" not in output and "kumquat" not in output
