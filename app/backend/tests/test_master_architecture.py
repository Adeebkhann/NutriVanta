"""End-to-end integration tests for NutriVanta Master Architecture (all 4 engines)."""
from fastapi.testclient import TestClient
from nutrivanta.main import create_app

client = TestClient(create_app())


def test_master_architecture_four_engines_and_hinglish():
    # 1. Food Composition (Hinglish)
    r_comp = client.post("/api/ask", json={"question": "100g paneer mein kitna protein hai?"}).json()
    assert r_comp["status"] == "answered"
    assert r_comp.get("calculations")

    # 2. Food Comparison (Hinglish)
    r_cmp = client.post("/api/ask", json={"question": "Palak aur methi compare karo."}).json()
    assert r_cmp["status"] == "answered"

    # 3. Data Catalog / Inventory (Hinglish)
    r_cat = client.post("/api/ask", json={"question": "NutriVanta ke paas kitni verified keto recipes hain?"}).json()
    assert r_cat["status"] == "answered"
    assert "Data Catalog" in r_cat["calculations"][0]["title"]

    # 4. First-Party Indian Vegetarian Keto Dinner
    r_keto = client.post("/api/ask", json={"question": "Mujhe Indian vegetarian keto dinner suggest karo."}).json()
    assert r_keto["status"] == "answered"
    titles = " ".join(row[0] for row in r_keto["calculations"][0]["rows"])
    assert "Palak Paneer" in titles and "Paneer Tikka" in titles

    # 5. Scientific Knowledge RAG
    r_rag = client.post("/api/ask", json={"question": "Why is adequate protein important for older adults?"}).json()
    assert r_rag["status"] == "answered"
    assert r_rag.get("statements")
