"""Indian meal planning completion: eligibility metadata, regions, nutrition completeness."""
import re
from pathlib import Path

import pytest

from nutrivanta.composition import Composition
from nutrivanta.library import RecipeLibrary
from nutrivanta.planner import Planner
from nutrivanta.quality import INGREDIENT_TAG_PATTERNS
from nutrivanta.regions import south_by_name, zone_labels

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def planner():
    library = RecipeLibrary()
    library.add_estimates(Composition())
    return Planner(library)


def test_tag_patterns_match_the_build_script():
    source = (ROOT / "data/_scripts/build_recipe_library.py").read_text(encoding="utf-8")
    table = source[source.index("INGREDIENT_TAGS = {"):]
    for tag, pattern in INGREDIENT_TAG_PATTERNS.items():
        assert f'"{tag}"' in table
        words = re.search(rf'"{re.escape(tag)}":\s*words\("([^"]*)"\)', table)
        assert words and words.group(1) == pattern.pattern[len(r"\b(?:"):-len(r")(?:e?s)?\b")]


def test_first_party_tags_come_from_real_ingredients(planner):
    r = planner.library.recipes
    assert "Uses tofu, tempeh or paneer" in r["FP-IND-VEG-01"]["ingredient_tags"] and "Uses leafy greens" in r["FP-IND-VEG-01"]["ingredient_tags"]
    assert "Uses vegetables" in r["FP-IND-VEG-03"]["ingredient_tags"]
    # No pulses, whole grains, nuts or fruit in these ingredient lists, so none are claimed.
    assert not {"Uses pulses or legumes", "Uses whole grains", "Uses nuts or seeds"} & set(r["FP-IND-VEG-03"]["ingredient_tags"])
    assert r["FP-IND-NV-01"]["_everyday"] is False  # chicken alone with oil: no staple tag is invented for it


def test_literal_lunch_dinner_and_breakfast_tags_make_first_party_eligible(planner):
    prefs = planner.preferences(diet="vegetarian", excluded_cuisines=["South Indian"])
    assert planner.course_ok("FP-IND-VEG-03", "lunch")                 # listed as Lunch (its light serving is a separate rule)
    assert not planner.blockers("FP-IND-VEG-01", "dinner", prefs)      # listed as Dinner
    assert not planner.blockers("FP-IND-VEG-07", "breakfast", prefs)   # listed as Breakfast
    assert planner.blockers("FP-IND-VEG-03", "dinner", prefs)          # a Lunch dish is not cross-assigned to dinner


def test_first_party_is_disclosed_as_unverified_original_spec(planner):
    why = " ".join(planner.reasons("FP-IND-VEG-01", "dinner", planner.preferences()))
    assert "not been cooked and tasted" in why
    assert planner.library.card(planner.library.recipes["FP-IND-VEG-01"])["original_spec"] is True


def test_south_indian_exclusion_catches_dishes_labelled_only_indian(planner):
    prefs = planner.preferences(diet="vegetarian", excluded_cuisines=["South Indian"])
    named = [rid for rid, r in planner.library.recipes.items() if south_by_name(r)]
    assert named
    for rid in named:
        assert any("South Indian" in b for b in planner.blockers(rid, "lunch", prefs))
    # a dish with a specific non-southern label is never inferred southern
    assert not south_by_name({"cuisines": ["Bengali"], "title": "Dosa-style crepe"})


def test_zones_cover_only_labels_the_library_has(planner):
    labels = set(planner.labels)
    assert zone_labels("West", labels) == {"Gujarati", "Maharashtrian", "Goan"} & labels
    assert "Bengali" in zone_labels("East Indian", labels)
    assert zone_labels("Central", labels) == set()
    found = planner.region_matches(["Bhopali", "Malwa", "Central", "North"])
    assert found["Bhopali"] == found["Malwa"] == found["Central"] == [] and "North Indian" in found["North"]


def test_generic_indian_stays_distinct_from_specific_regions(planner):
    prefs = planner.preferences(diet="vegetarian", regions=["West"])
    assert "Indian" not in prefs["preferred_cuisines"]


def test_nutrition_status_never_treats_unknown_as_zero(planner):
    lib = planner.library
    states = {lib.nutrition_status(rid) for rid in lib.recipes}
    assert states == {"complete", "lower_bound", "unknown"}
    for rid in lib.recipes:
        if lib.nutrition_status(rid) == "unknown":
            assert lib.per_serving(rid) is None
        if lib.nutrition_status(rid) == "lower_bound":
            assert lib.per_serving(rid) is None and lib.lower_bound(rid)["left_out"]
            assert planner.portion(rid, 500) is None  # a lower bound is never used to size a serving


def test_week_is_not_target_validated_while_meals_are_unknown(planner):
    from nutrivanta.dietitian import new_plan
    plan = new_plan(planner, dict(diet="vegetarian", excluded_cuisines=["South Indian"], regions=["North"]), [1800, 2000])
    n = plan["summary"]["nutrition"]
    assert n["complete"] + n["lower_bound"] + n["unknown"] == plan["summary"]["meals_planned"]
    assert n["target_validated"] == (n["complete"] == plan["summary"]["meals_total"])
    if n["unknown"]:
        assert n["target_validated"] is False and n["status"] != "complete"
    assert set(plan["summary"]["pools"]) == {"breakfast", "lunch", "snack", "dinner"}
