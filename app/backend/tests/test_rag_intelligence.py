"""Benchmark and unit tests for NutriVanta RAG Intelligence Upgrade."""
from nutrivanta.corpus import Corpus, retrieve
from nutrivanta.library import RecipeLibrary
from nutrivanta.rag_query import understand_query
from nutrivanta.recipe_rag import RecipeSearchIndex


def test_query_understanding_hinglish_typos_and_followup():
    q1 = understand_query("palak paneer kaise banaye")
    assert q1["intent"] == "recipe"
    assert "spinach" in q1["normalized"].lower()
    assert "recipe" in q1["normalized"].lower()

    q2 = understand_query("chawal mein kitna protien hai")
    assert "rice" in q2["normalized"].lower()
    assert "protein" in q2["normalized"].lower()

    q3 = understand_query("Compare dal and paneer and what about diabtes?")
    assert q3["intent"] == "comparison"
    assert len(q3["parts"]) >= 2

    q4 = understand_query("What about its fibre?", previous_question="brown rice")
    assert "brown rice" in q4["normalized"].lower()


def test_complete_recipe_index_covers_all_3763_recipes():
    lib = RecipeLibrary()
    idx = RecipeSearchIndex(lib)
    assert len(idx.docs) == len(lib.recipes) == 3776 + 7  # the recipe index follows the one library: 3,776 earlier recipes plus 7 MedlinePlus
    assert {"ML-indian-lentils-and-pasta", "ML-watermelon-cooler"} <= {d["id"] for d in idx.docs}

    # Hinglish / regional Indian recipe search
    hits = idx.search("palak paneer kaise banaye", limit=3)
    assert hits, "Expected matching recipe for palak paneer"
    top = hits[0]["recipe"]
    assert "source" in top and top["source"].get("licence") in ("CC BY-SA 4.0", "First-Party Original", "CC-BY-4.0", "CC BY 4.0")
    assert top.get("ingredients")

    # Profile allergen exclusion respected
    nut_free = idx.search("peanut", limit=5, profile={"allergies": ["peanut"]})
    for h in nut_free:
        assert "peanut" not in " ".join(h["recipe"].get("ingredients") or []).lower()


def test_hybrid_corpus_retrieval_handles_typos_and_hinglish():
    corpus = Corpus()
    passages = retrieve(corpus, "protien intake for adults", limit=3)
    assert passages, "Expected RAG passages even with misspelled 'protien'"
    assert all(p.get("chunk_id") and p.get("source_id") for p in passages)


def test_api_ask_routes_recipe_queries_to_recipe_index():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    for q in ("tomato soup recipe", "palak paneer kaise banaye"):
        res = client.post("/api/ask", json={"question": q})
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "answered", (q, data)
        assert data.get("calculations"), (q, data)
        calc = data["calculations"][0]
        assert calc["sources"][0]["licence"] in ("CC BY-SA 4.0", "First-Party Original", "CC-BY-4.0", "CC BY 4.0")


def test_recall_at_3_reranking_and_identity_preservation():
    lib = RecipeLibrary()
    idx = RecipeSearchIndex(lib)
    labelled = [
        ("palak paneer kaise banaye", "palak"),
        ("tomato soup recipe", "tomato"),
        ("khara pongal recipe", "pongal"),
    ]
    hits_at_3 = 0
    for q, expected_kw in labelled:
        res = idx.search(q, limit=3)
        if any(expected_kw in r["recipe"]["title"].lower() for r in res):
            hits_at_3 += 1
    assert hits_at_3 / len(labelled) >= 0.66

    # Query rewriting preserves medical & food identity
    q_med = understand_query("diabtes mein chawal aur dal")
    assert "diabetes" in q_med["normalized"].lower()
    assert "rice" in q_med["normalized"].lower()
    assert "dal" in q_med["normalized"].lower()


def test_selective_hybrid_rollback_and_hard_filters(monkeypatch):
    monkeypatch.setenv("NUTRIVANTA_SELECTIVE_HYBRID", "0")
    lib = RecipeLibrary()
    idx = RecipeSearchIndex(lib)
    res = idx.search("vegan mayonnaise without egg", limit=3, profile={"diet": "vegan", "allergies": ["egg"]})
    assert res
    for item in res:
        ings = " ".join(
            i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
            for i in (item["recipe"].get("ingredients") or [])
        ).lower()
        assert "egg" not in ings


def test_explicit_query_restrictions_without_profile():
    lib = RecipeLibrary()
    idx = RecipeSearchIndex(lib)
    res = idx.search("creamy dairy-free sandwich spread", limit=5, profile=None)
    for item in res:
        ings = " ".join(
            i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
            for i in (item["recipe"].get("ingredients") or [])
        ).lower()
        assert ings.strip()
        assert not any(x in ings for x in ("milk", "cheese", "butter", "cream", "yogurt", "ghee", "paneer"))

    # All 6 restrictions + incomplete ingredient rejection
    for r_q, forbidden in [
        ("egg-free cake", ("egg",)),
        ("gluten-free bread", ("wheat", "flour", "barley", "rye")),
        ("nut-free dessert", ("almond", "cashew", "walnut", "peanut")),
        ("sugar-free pudding", ("sugar", "honey", "syrup", "jaggery")),
        ("no-added-sugar smoothie", ("sugar", "honey", "syrup", "jaggery")),
    ]:
        for item in idx.search(r_q, limit=3, profile=None):
            ings = " ".join(
                i.get("text") or i.get("raw") or str(i) if isinstance(i, dict) else str(i)
                for i in (item["recipe"].get("ingredients") or [])
            ).lower()
            assert ings.strip()
            assert not any(f in ings for f in forbidden)

    # Insufficient/empty ingredients must never be certified compliant
    assert idx._passes_profile({"ingredients": []}, None, {"dairy-free"}) is False


def test_session_context_isolation_and_reset():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    r1 = client.post("/api/ask", json={"question": "tomato soup recipe", "session_id": "s1"})
    assert r1.status_code == 200 and r1.json()["status"] == "answered"

    # Follow-up in same session vs fresh isolated session
    r2 = client.post("/api/ask", json={"question": "What about its calories?", "session_id": "s1"})
    assert r2.status_code == 200

    # Reset session clears prior context
    r3 = client.post("/api/ask", json={"question": "tomato soup recipe", "session_id": "s1", "reset_session": True})
    assert r3.status_code == 200 and r3.json()["status"] == "answered"
    assert "tomato" in (r3.json()["calculations"][0]["title"]).lower()

    # Hinglish follow-up "isme protein kitna hai?"
    r4 = client.post("/api/ask", json={"question": "isme protein kitna hai?", "session_id": "s1"})
    assert r4.status_code == 200
    # After reset, old reference must not resolve
    r5 = client.post("/api/ask", json={"question": "What about its calories?", "session_id": "s1", "reset_session": True})
    assert r5.status_code == 200 and r5.json()["status"] == "insufficient"


def test_standalone_pronoun_resolves_replacement_target():
    q = understand_query("Will it still be vegetarian?", previous_question="Can I replace paneer with tofu?")
    assert "tofu" in q["normalized"].lower()

    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    client.post("/api/ask", json={"question": "Can I replace paneer with tofu?", "session_id": "veg_test"})
    res = client.post("/api/ask", json={"question": "Will it still be vegetarian?", "session_id": "veg_test"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "answered"
    assert "tofu" in data["calculations"][0]["title"].lower()


def test_q3_excludes_sweet_and_q13_rejects_generic_moong_dal():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    r_q3 = client.post("/api/ask", json={"question": "wajan kam karne ke liye nashta"}).json()
    assert r_q3["status"] == "answered"
    titles_q3 = " ".join(row[0].lower() for row in r_q3["calculations"][0]["rows"])
    assert "chakarai" not in titles_q3 and "pudding" not in titles_q3

    r_q13 = client.post("/api/ask", json={"question": "moong dal chilla recipe"}).json()
    if r_q13["status"] == "answered":
        assert r_q13["calculations"][0]["title"] != "Indian Moong Dal"


def test_q11_q14_q34_q35_honest_routing():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    for q in ("idli sambar breakfast", "poha calories", "is rice keto friendly", "daily fibre requirement"):
        res = client.post("/api/ask", json={"question": q})
        assert res.status_code == 200
        assert res.json()["status"] in ("answered", "insufficient")


def test_q14_poha_retains_honest_no_data():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    for q in ("poha calories", "calories in 100g dry poha", "calories in cooked poha"):
        res = client.post("/api/ask", json={"question": q}).json()
        assert res["status"] == "insufficient"


def test_audit_corrections_q3_q34_q35():
    from fastapi.testclient import TestClient
    from nutrivanta.main import create_app

    client = TestClient(create_app())
    r3 = client.post("/api/ask", json={"question": "wajan kam karne ke liye nashta"}).json()
    assert len(r3["calculations"][0]["sources"]) == len(r3["calculations"][0]["rows"])

    r34 = client.post("/api/ask", json={"question": "is rice keto friendly"}).json()
    assert len(r34["calculations"][0]["sources"]) == len(r34["calculations"][0]["rows"])

    r35 = client.post("/api/ask", json={"question": "daily fibre requirement"}).json()
    c35 = r35["calculations"][0]
    assert "Adequate Intake (AI)" in c35["title"]
    assert any("pregnancy or lactation" in n.lower() for n in c35["notes"])
