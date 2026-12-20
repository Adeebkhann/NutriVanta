"""P2 Master Food Intelligence: ingredient provenance, chana dal matching guard, keto categories, and planner integration."""
import pytest
from fastapi.testclient import TestClient

from nutrivanta.composition import Composition
from nutrivanta.ingredients import IngredientDatabase
from nutrivanta.library import RecipeLibrary
from nutrivanta.main import create_app
from nutrivanta.planner import INDIAN, Planner
from nutrivanta.profiles import ProfileStore
from nutrivanta.quality import KETO_SHARE
from nutrivanta.serving import estimate
from nutrivanta.understand import classify

SAFE = {"age": 30, "health": {"condition": "no", "medication": "no", "pregnancy": "no",
                               "diabetes": "no", "kidney": "no", "eating_disorder": "no"}}


@pytest.fixture(scope="module")
def comp():
    return Composition()


@pytest.fixture(scope="module")
def library(comp):
    lib = RecipeLibrary()
    lib.add_estimates(comp)
    return lib


def test_ingredient_database_has_traceable_provenance_and_approved_licences():
    db = IngredientDatabase()
    assert len(db.records) >= 200 and len(db.excluded_proxies) >= 10
    allowed_licences = {
        "CC0 1.0 (public domain dedication)",
        "CC0 1.0 Universal (public domain dedication)",
        "Open Government Licence v3.0 (except where otherwise stated)",
    }
    for rec in db.records:
        assert rec["food_id"] and rec["source_url"] and rec["dataset_version"]
        assert rec["licence"] in allowed_licences
        assert rec["match_confidence"] in ("exact", "defensible_equivalent")
        assert (rec["match_confidence"] == "exact") == (rec["uncertainty_note"] is None)


def test_chana_dal_is_not_confused_with_chickpeas_or_lentils(comp):
    t1 = classify(comp, "What is the protein in chana dal?")
    assert t1[0].kind == "lookup" and t1[0].foods == [] and "chana dal" in t1[0].unresolved

    t2 = classify(comp, "Compare chana dal and chickpeas")
    assert t2[0].kind == "compare" and t2[0].foods == ["chickpeas"] and "chana dal" in t2[0].unresolved

    by_name = {f["name"]: f for f in reversed(comp.foods) if f["source"] != "cofid" or f["name"] == "Cheese, Paneer"}
    est = estimate({"servings": "2", "steps": ["Cook."], "_lines": ["1 cup chana dal"]}, comp, by_name)
    assert not est["available"] and any("chana dal" in r.lower() for r in est["reasons"])


def test_api_about_and_recipe_evidence_expose_ingredient_provenance(tmp_path):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    about = client.get("/api/about").json()
    assert about["ingredient_records"] >= 200 and about["excluded_proxies"] >= 10
    detail = client.get("/api/library/WB-4615205").json()
    assert detail["evidence"]["rows"]
    assert all("match_confidence" in r["source"] and "dataset_version" in r["source"] for r in detail["evidence"]["rows"])
    assert detail["rag_notes"] and all(n["quote"] and n["source"]["source_url"] for n in detail["rag_notes"])

    keto = client.get("/api/keto").json()
    cats = keto["categories"]
    assert cats["vegetarian"] and cats["egg"] and cats["non_vegetarian"]
    for group in cats.values():
        for item in group:
            assert item["keto_detail"]["carbs"]["energy_share"] <= KETO_SHARE + 0.001


@pytest.mark.parametrize("diet,eggs", [("vegetarian", False), ("vegetarian", True), ("non-vegetarian", True)])
def test_keto_planning_covers_vegetarian_egg_and_non_veg_within_strict_carb_limit(tmp_path, library, diet, eggs):
    client = TestClient(create_app(vector_index=None, profiles=ProfileStore(tmp_path / "p.sqlite3")))
    client.put("/api/profile", json={**SAFE, "age": 30, "sex": "male", "height_cm": 175, "weight_kg": 75,
                                      "goal": "maintain", "activity": "moderate", "diet": diet, "eggs": eggs, "keto": True})
    plan = client.post("/api/plan", json={}).json()
    planned = [m["recipe"] for m in plan["meals"] if m["recipe"]]
    assert planned
    for card in planned:
        assert not card["id"].startswith("NV-")
        e = library.estimates[card["id"]]
        assert e["carbs"]["energy_share"] <= KETO_SHARE + 0.001
        if e["carbs"]["net"] is not None:
            assert e["carbs"]["net"] == pytest.approx(max(e["carbs"]["total"] - e["carbs"]["fibre"], 0), abs=0.06)
    keto_summary = plan["day_totals"]["keto"]
    assert keto_summary["status"] == "candidate_plan" and keto_summary["carb_share"] <= KETO_SHARE

    week = client.post("/api/week", json={}).json()
    assert week["keto_week"] is not None
    assert week["keto_week"]["complete"] is False and week["keto_week"]["status"] == "candidate_or_incomplete_week"


def test_diet_contradictions_and_targeted_planning_exclusion(library):
    mayo = library.recipes["WB-4524812"]
    assert mayo["animal"] == [] and "Vegan" in mayo["diet"] and "Contains egg" not in mayo["diet"]
    tea_eggs = library.recipes["WB-4523484"]
    assert tea_eggs["animal"] == ["egg"] and tea_eggs["diet"] == ["Contains egg"]
    soup = library.recipes["WB-4525247"]
    assert soup["animal"] == [] and soup["diet"] == ["Vegetarian"]

    assert library.per_serving("WB-4615203")["basis"] == "serving"  # Khara Pongal Indian breakfast

    planner = Planner(library)
    veg = planner.plan(diet="vegetarian", eggs=False, preferred_cuisines=["Indian"], target=1800)
    # A dish with no per-serving estimate is shown, not hidden, so "counted" is exactly the meals whose portion has an energy.
    assert veg["day_totals"]["counted"] == sum(1 for m in veg["meals"] if m["portion"] and m["portion"]["energy"] is not None)
    assert veg["day_totals"]["counted"] >= 1
    assert all(INDIAN & set(m["recipe"]["cuisines"]) for m in veg["meals"] if m["recipe"])
    assert sum(1 for m in veg["meals"] if m["recipe"]) >= 3  # breakfast (Khara Pongal), lunch, dinner

    nonveg = planner.plan(diet="non-vegetarian", eggs=True, preferred_cuisines=["Indian"], make_ahead=True, target=2000)
    # A dish with no per-serving estimate is shown, not hidden, so "counted" is exactly the meals whose portion has an energy.
    assert nonveg["day_totals"]["counted"] == sum(1 for m in nonveg["meals"] if m["portion"] and m["portion"]["energy"] is not None)
    assert nonveg["day_totals"]["counted"] >= 1
    assert all(INDIAN & set(m["recipe"]["cuisines"]) for m in nonveg["meals"] if m["recipe"])
    assert any(m["recipe"] and library.recipes[m["recipe"]["id"]]["animal"] for m in nonveg["meals"])


def test_recipe_licensing_and_sharealike_attribution(library):
    for r in library.recipes.values():
        s = r["source"]
        if r["id"].startswith("FP-"):
            assert s["licence"] == "First-Party Original" and s["authors"]
        elif r["id"].startswith("FK-"):
            assert s["licence"] in ("CC-BY-4.0", "CC BY 4.0") and s["url"] and s["authors"]
        elif r["id"].startswith("ML-"):
            assert "Public domain" in s["licence"] and s["url"].startswith("https://medlineplus.gov/") and s["licence_url"] and s["authors"]
        else:
            assert s["licence"] == "CC BY-SA 4.0" and s["url"] and s["licence_url"] and s["authors"]
