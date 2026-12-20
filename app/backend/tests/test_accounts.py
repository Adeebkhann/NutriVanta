"""Accounts and chat history. Synthetic users and a temporary database only; nothing here touches var/."""
import pytest
from fastapi.testclient import TestClient

from nutrivanta.main import create_app
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
PROFILE = {"display_name": "Synthetic", "diet": "vegetarian", "age": 34, "sex": "female", "height_cm": 160, "weight_kg": 70,
           "target_kg": 62, "goal": "loss", "activity": "light", "health": NO, "no_exclusions": True,
           "location": "Bhopal", "regions": ["North"], "excluded_cuisines": []}
PW = "correct-horse-9"


@pytest.fixture()
def make(tmp_path):
    db = tmp_path / "p.sqlite3"
    return lambda: TestClient(create_app(vector_index=None, profiles=ProfileStore(db)))


def test_register_login_logout_me(make):
    c = make()
    assert c.get("/api/auth/me").json()["authenticated"] is False
    assert c.post("/api/auth/register", json={"username": "asha_1", "password": PW, "name": "Asha"}).status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["authenticated"] and me["username"] == "asha_1" and me["name"] == "Asha"
    c.post("/api/auth/logout")
    assert c.get("/api/auth/me").json()["authenticated"] is False
    assert c.post("/api/auth/login", json={"username": "asha_1", "password": "wrong-password"}).status_code == 401
    assert c.post("/api/auth/login", json={"username": "asha_1", "password": PW}).status_code == 200
    assert c.get("/api/auth/me").json()["username"] == "asha_1"


def test_register_refuses_bad_input_and_duplicates(make):
    c = make()
    assert c.post("/api/auth/register", json={"username": "ab", "password": PW}).status_code == 422
    assert c.post("/api/auth/register", json={"username": "valid_name", "password": "short"}).status_code == 422
    assert c.post("/api/auth/register", json={"username": "valid_name", "password": PW}).status_code == 200
    assert make().post("/api/auth/register", json={"username": "valid_name", "password": PW}).status_code == 422


def test_each_account_keeps_its_own_data(make):
    a, b = make(), make()
    a.post("/api/auth/register", json={"username": "user_a", "password": PW})
    b.post("/api/auth/register", json={"username": "user_b", "password": PW})
    assert a.put("/api/profile", json=PROFILE).status_code == 200
    assert a.get("/api/profile").status_code == 200
    assert b.get("/api/profile").json() in (None, {}) or b.get("/api/profile").status_code in (404, 200)
    assert "Synthetic" not in b.get("/api/profile").text
    a.post("/api/auth/logout")
    a.post("/api/auth/login", json={"username": "user_a", "password": PW})
    assert "Synthetic" in a.get("/api/profile").text


def test_login_is_rate_limited(make):
    c = make()
    c.post("/api/auth/register", json={"username": "limited", "password": PW})
    codes = [c.post("/api/auth/login", json={"username": "limited", "password": "nope-nope-1"}).status_code for _ in range(8)]
    assert codes[0] == 401 and 429 in codes


def test_chat_threads_new_open_delete(make):
    c = make()
    c.post("/api/auth/register", json={"username": "chatty", "password": PW})
    c.put("/api/profile", json=PROFILE)
    c.post("/api/dietitian/consult", json={"message": "How much protein is in 100 g of paneer?"})
    assert c.get("/api/dietitian/threads").json()["current"]["count"] > 0
    assert c.post("/api/dietitian/threads/new").status_code == 200
    listing = c.get("/api/dietitian/threads").json()
    assert listing["current"] is None and len(listing["threads"]) == 1
    tid = listing["threads"][0]["id"]
    assert "paneer" in listing["threads"][0]["title"].lower()
    assert c.post(f"/api/dietitian/threads/{tid}/open").status_code == 200
    assert c.get("/api/dietitian/threads").json()["current"]["count"] > 0
    c.post("/api/dietitian/threads/new")
    tid = c.get("/api/dietitian/threads").json()["threads"][0]["id"]
    assert c.delete(f"/api/dietitian/threads/{tid}").status_code == 200
    assert c.get("/api/dietitian/threads").json()["threads"] == []
