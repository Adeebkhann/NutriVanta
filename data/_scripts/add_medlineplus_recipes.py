"""Writes data/food/sourced_recipes/recipes.json from MedlinePlus Healthy Recipes pages already parsed into medlineplus_parsed.json.

    python add_medlineplus_recipes.py slug [slug ...]

MedlinePlus lists its Healthy recipes as public domain (https://medlineplus.gov/about/using/usingcontent/). Text only: no photographs are
copied. Ingredient lines and method steps are kept as the page wrote them; nothing is invented. Diet, animal, allergen and tag fields use the
same screens as the Wikibooks library. Nutrition is never stored here: the library calculates it from the ingredient lines.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lib", HERE / "build_recipe_library.py")
lib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)
OUT = HERE.parent / "food" / "sourced_recipes"
PARSED = json.loads((OUT / "medlineplus_parsed.json").read_text(encoding="utf-8"))
# What the page's own text supports; anything not stated stays empty.
MEALS = {"indian-lentils-and-pasta": ["Main dish"], "green-pineapple-power-smoothie": ["Drink"], "peach-yogurt-smoothie": ["Drink"],
         "blueberry-tofu-smoothie": ["Drink"], "tofu-scramble": ["Breakfast"], "veggie-skillet-eggs": ["Breakfast"], "baked-tofu": ["Main dish"],
         "roasted-parsnips-and-carrots": ["Side dish"], "stovetop-bulgur": ["Side dish"], "watermelon-cooler": ["Drink"], "peanut-power-smoothie": ["Drink"],
         "summer-breeze-smoothie": ["Drink"]}
CUISINES = {"indian-lentils-and-pasta": ["Indian"]}  # the page's own title says Indian


def record(slug: str) -> dict:
    p = PARSED[slug]
    lines, steps, title = p["ingredients"], p["steps"], p["title"]
    animal = lib.animals(title, lines, steps)
    joined = " . ".join(lines)
    allergen_text = {n: (lib.PLANT_MILK if n == "milk" else lib.NOT_WHEAT_FLOUR).sub(" ", joined) if n in ("milk", "gluten") else joined for n in lib.ALLERGEN_WORDS}
    allergens = [n for n, pat in lib.ALLERGEN_WORDS.items() if pat.search(allergen_text[n])]
    allergens += [n for n, kind in (("egg", "egg"), ("fish", "fish"), ("shellfish", "seafood")) if kind in animal]
    diet = lib.dietary(lines, steps) if not animal else (["Contains egg"] if animal == ["egg"] else ["Non-vegetarian"])
    minutes = re.search(r"(\d+)\s*minutes", p["total_time"] or "")
    return {
        "id": "ML-" + slug, "title": title, "description": "", "ingredients": [{"text": t} for t in lines], "steps": steps,
        "time_text": p["total_time"], "total_minutes": int(minutes.group(1)) if minutes else None, "servings": p["servings"],
        "cuisines": CUISINES.get(slug, []), "meals": MEALS.get(slug, []), "diet": diet, "animal": animal,
        "variant": lib.variant(title, lines, steps), "processed_meat": bool(animal) and bool(lib.PROCESSED_MEAT.search(joined)),
        "ingredient_tags": [t for t, pat in lib.INGREDIENT_TAGS.items() if pat.search(lib.PLANT_MILK.sub(" ", joined))]
                           + [lab for kind, lab in (("egg", "Uses eggs"), ("chicken", "Uses chicken"), ("fish", "Uses fish"), ("seafood", "Uses seafood"), ("red meat", "Uses red meat")) if kind in animal],
        "allergens": allergens, "unknown_contents": sorted({m.group(0).lower() for line in lines for m in lib.COMPOUND.finditer(line)}),
        "contains_alcohol": bool(lib.ALCOHOL.search(joined)), "missing": [], "photo_file": None, "photo": None,
        "source": {"name": "MedlinePlus Healthy Recipes", "dataset": "MedlinePlus Healthy Recipes", "page_title": title,
                   "url": f"https://medlineplus.gov/recipes/{slug}/", "authors": "MedlinePlus (U.S. National Library of Medicine)",
                   "licence": "Public domain (MedlinePlus healthy recipes)", "licence_url": "https://medlineplus.gov/about/using/usingcontent/",
                   "revision": None, "retrieved": "2026-12-20",
                   "changes": "Ingredient lines and steps copied as published; no photograph used; nutrition calculated by NutriVanta from the ingredient lines, not copied."},
    }


if __name__ == "__main__":
    slugs = sys.argv[1:]
    (OUT / "recipes.json").write_text(json.dumps([record(s) for s in slugs], indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", len(slugs))
