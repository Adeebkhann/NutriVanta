"""First-party Indian-first keto recipe specifications calculated deterministically from Composition."""
from __future__ import annotations

import json
from pathlib import Path

from .foodanswer import Composition

ROOT = Path(__file__).resolve().parents[3]
OUT_PATH = ROOT / "data/food/first_party/keto_recipes.jsonl"

# Original gram-specified Indian-first keto recipe specifications using verified Composition food_ids.
SPECS = [
    {
        "id": "FP-IND-VEG-01",
        "title": "Palak Paneer (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "dinner",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "cofid-12-495", "name": "Paneer", "grams": 200, "state": "raw"},
            {"food_id": "usda_sr-168462", "name": "Spinach, raw", "grams": 250, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Blanch and puree spinach.", "Saute spinach puree in oil, fold in paneer cubes, simmer 5 minutes."],
    },
    {
        "id": "FP-IND-VEG-02",
        "title": "Paneer Tikka (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "dinner",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "cofid-12-495", "name": "Paneer", "grams": 250, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 15, "state": "raw"},
            {"food_id": "usda_sr-170427", "name": "Sweet green pepper", "grams": 80, "state": "raw"},
        ],
        "instructions": ["Coat paneer and pepper cubes in oil and spices.", "Grill or pan-sear until charred."],
    },
    {
        "id": "FP-IND-VEG-03",
        "title": "Bhindi Stir-Fry (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "lunch",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-169260", "name": "Okra, raw", "grams": 250, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Slice okra.", "Stir-fry in oil on medium heat until tender and crisp."],
    },
    {
        "id": "FP-IND-VEG-04",
        "title": "Baingan Bharta (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "dinner",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-169228", "name": "Eggplant, raw", "grams": 300, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Roast eggplant until soft, peel and mash.", "Saute in oil with spices."],
    },
    {
        "id": "FP-IND-VEG-05",
        "title": "Spiced Cauliflower Rice (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "lunch",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-169985", "name": "Cauliflower, raw", "grams": 300, "state": "raw"},
            {"food_id": "usda_sr-173410", "name": "Butter, without salt", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Grate cauliflower into rice-sized grains.", "Saute in butter for 5-6 minutes."],
    },
    {
        "id": "FP-IND-VEG-06",
        "title": "Garlic Mushroom Stir-Fry (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "snack",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-169251", "name": "Mushrooms, white, raw", "grams": 250, "state": "raw"},
            {"food_id": "usda_sr-173410", "name": "Butter, without salt", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Slice mushrooms.", "Saute in butter until browned."],
    },
    {
        "id": "FP-IND-VEG-07",
        "title": "Spiced Tofu Bhurji (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "breakfast",
        "diet_type": "vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-172451", "name": "Tofu", "grams": 200, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 15, "state": "raw"},
        ],
        "instructions": ["Crumble tofu.", "Saute in oil with turmeric and cumin for 5 minutes."],
    },
    {
        "id": "FP-IND-NV-01",
        "title": "Pan-Seared Chicken Tikka (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "dinner",
        "diet_type": "non_vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-171077", "name": "Chicken breast, raw", "grams": 300, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 20, "state": "raw"},
        ],
        "instructions": ["Cube chicken breast.", "Sear in oil with spices until cooked through."],
    },
    {
        "id": "FP-IND-NV-02",
        "title": "Pan-Fried Spiced Fish Fillet (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "dinner",
        "diet_type": "non_vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-175167", "name": "Salmon, Atlantic, wild, raw", "grams": 300, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 15, "state": "raw"},
        ],
        "instructions": ["Rub fish with turmeric and salt.", "Pan-fry in oil 4 minutes per side."],
    },
    {
        "id": "FP-IND-NV-03",
        "title": "Slow-Cooked Spiced Lamb (First-Party Keto Specification)",
        "cuisine": "Indian",
        "meal_category": "lunch",
        "diet_type": "non_vegetarian",
        "servings": 2,
        "ingredients": [
            {"food_id": "usda_sr-172578", "name": "Lamb, leg, raw", "grams": 300, "state": "raw"},
            {"food_id": "usda_sr-171413", "name": "Olive oil", "grams": 15, "state": "raw"},
        ],
        "instructions": ["Brown lamb in oil.", "Simmer covered until tender."],
    },
]


def build_first_party_keto(comp: Composition | None = None) -> list[dict]:
    """Calculate deterministic per-serving nutrition from Composition and write JSONL."""
    comp = comp or Composition()
    pool = comp.foods if isinstance(comp.foods, dict) else {f["food_id"]: f for f in comp.foods}
    out: list[dict] = []
    for spec in SPECS:
        tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
        mapped = []
        ok = True
        for ing in spec["ingredients"]:
            f = pool.get(ing["food_id"])
            if not f:
                ok = False
                break
            nutr = f.get("nutrients") or {}
            e, c = nutr.get("energy"), nutr.get("carbohydrate")
            if e is None or c is None:
                ok = False
                break
            g = ing["grams"]
            fib = nutr.get("fibre") or 0.0
            tot_e += e * g / 100.0
            tot_p += (nutr.get("protein") or 0.0) * g / 100.0
            tot_f += (nutr.get("fat") or 0.0) * g / 100.0
            tot_c += c * g / 100.0
            tot_fib += fib * g / 100.0
            tot_nc += (c if f.get("source") == "cofid" else max(0.0, c - fib)) * g / 100.0
            mapped.append({**ing, "composition_name": f.get("name"), "source": f.get("source")})
        if not ok or tot_e <= 0:
            continue
        serv = spec["servings"]
        ps = {
            "energy": round(tot_e / serv, 1),
            "protein": round(tot_p / serv, 1),
            "fat": round(tot_f / serv, 1),
            "carbohydrate": round(tot_c / serv, 1),
            "fibre": round(tot_fib / serv, 1),
            "net_carbs_g": round(tot_nc / serv, 1),
        }
        pct = round((4.0 * ps["carbohydrate"] / ps["energy"]) * 100.0, 1)
        out.append({
            **spec,
            "ingredients": mapped,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": "keto_compatible" if pct <= 10.0 else "portion_dependent",
            "provenance": "first_party_original_specification",
        })
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(json.dumps(r) for r in out), encoding="utf-8")
    return out
