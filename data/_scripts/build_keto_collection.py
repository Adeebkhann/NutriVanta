"""Writes NutriVanta's own keto-style recipes: every ingredient with a stated weight and a named food record.

    python build_keto_collection.py            # writes food/nutrivanta_recipes/unpublished_recipes.json (no network; the app does not load it)

The dishes were written by an AI model for this demo. They have not been cooked, tasted or reviewed by a dietitian.
Nothing here is copied from a video, website or book. Whether a dish counts as keto-compatible is not decided in this
file: the application works it out from the food records, and can disagree with the collection a dish was written for.
"""
from __future__ import annotations

import json
import re
from datetime import date

import build_recipe_library as library

OUT = library.ROOT.parent / "nutrivanta_recipes"

# Short name: (how the ingredient line names it, exact food record name)
F = {
    "paneer": ("paneer", "Cheese, Paneer"),
    "tofu": ("firm tofu", "Tofu, raw, firm, prepared with calcium sulfate"),
    "egg": ("eggs, without shell", "Egg, whole, raw, fresh"),
    "chicken": ("boneless skinless chicken breast", "Chicken, broiler or fryers, breast, skinless, boneless, meat only, raw"),
    "thigh": ("boneless chicken thigh", "Chicken, broilers or fryers, dark meat, thigh, meat only, raw"),
    "salmon": ("salmon fillet", "Fish, salmon, Atlantic, farmed, raw"),
    "cod": ("cod fillet", "Fish, cod, Atlantic, raw"),
    "prawn": ("peeled prawns", "Crustaceans, shrimp, raw"),
    "lamb": ("minced lamb", "Lamb, ground, raw"),
    "olive_oil": ("olive oil", "Oil, olive, salad or cooking"),
    "mustard_oil": ("mustard oil", "Oil, mustard"),
    "coconut_oil": ("coconut oil", "Oil, coconut"),
    "ghee": ("ghee", "Butter, Clarified butter (ghee)"),
    "butter": ("unsalted butter", "Butter, without salt"),
    "cream": ("heavy cream", "Cream, fluid, heavy whipping"),
    "curd": ("plain whole-milk yogurt (curd)", "Yogurt, plain, whole milk"),
    "coconut_milk": ("canned coconut milk", "Nuts, coconut milk, canned (liquid expressed from grated meat and water)"),
    "mozzarella": ("whole-milk mozzarella", "Cheese, mozzarella, whole milk"),
    "feta": ("feta", "Cheese, feta"),
    "almond": ("almonds", "Nuts, almonds"),
    "walnut": ("walnuts", "Nuts, walnuts, english"),
    "chia": ("chia seeds", "Seeds, chia seeds, dried"),
    "pumpkin_seed": ("pumpkin seed kernels", "Seeds, pumpkin and squash seed kernels, dried"),
    "coconut": ("unsweetened desiccated coconut", "Nuts, coconut meat, dried (desiccated), not sweetened"),
    "avocado": ("avocado, flesh only", "Avocados, raw, all commercial varieties"),
    "raspberry": ("raspberries", "Raspberries, raw"),
    "strawberry": ("strawberries", "Strawberries, raw"),
    "cauliflower": ("cauliflower", "Cauliflower, raw"),
    "zucchini": ("zucchini", "Squash, summer, zucchini, includes skin, raw"),
    "spinach": ("spinach", "Spinach, raw"),
    "broccoli": ("broccoli", "Broccoli, raw"),
    "cabbage": ("cabbage", "Cabbage, raw"),
    "mushroom": ("mushrooms", "Mushrooms, white, raw"),
    "capsicum": ("green capsicum", "Peppers, sweet, green, raw"),
    "tomato": ("tomato", "Tomatoes, red, ripe, raw, year round average"),
    "onion": ("onion", "Onions, raw"),
    "cucumber": ("cucumber", "Cucumber, with peel, raw"),
    "lettuce": ("romaine lettuce", "Lettuce, cos or romaine, raw"),
    "beans": ("green beans", "Beans, snap, green, raw"),
    "lemon": ("lemon juice", "Lemon juice, raw"),
    "coriander": ("coriander leaves", "Coriander (cilantro) leaves, raw"),
    "basil": ("fresh basil", "Basil, fresh"),
    "ginger": ("ginger", "Ginger root, raw"),
    "garlic": ("garlic", "Garlic, raw"),
    "chilli": ("green chilli", "Peppers, hot chili, green, raw"),
    "salt": ("salt", "Salt, table"),
    "cumin": ("cumin seeds", "Spices, cumin seed"),
    "turmeric": ("ground turmeric", "Spices, turmeric, ground"),
    "chilli_powder": ("chilli powder", "Spices, chili powder"),
    "curry_powder": ("curry powder", "Spices, curry powder"),
    "black_pepper": ("black pepper", "Spices, pepper, black"),
}

BASE = [("salt", 3), ("black_pepper", 1)]
INDIAN = [("turmeric", 2), ("chilli_powder", 2), ("cumin", 2), ("salt", 4)]

# (title, meals, cuisines, minutes, wait_text or "", servings, [(food, grams)], [steps])
DISHES = [
    ("Paneer bhurji with capsicum", ["Breakfast", "Main dish"], ["Indian"], 20, "", 2,
     [("paneer", 200), ("capsicum", 80), ("onion", 40), ("tomato", 60), ("ghee", 15), ("chilli", 5), ("coriander", 5), *INDIAN],
     ["Heat the ghee and let the cumin seeds sizzle.", "Cook the onion and chilli until soft, then add the capsicum and tomato.",
      "Stir in the turmeric, chilli powder, salt and crumbled paneer. Cook for 3 to 4 minutes.", "Finish with coriander."]),
    ("Palak paneer", ["Main dish"], ["Indian", "North Indian"], 35, "", 3,
     [("spinach", 400), ("paneer", 250), ("onion", 50), ("garlic", 8), ("ginger", 8), ("chilli", 5), ("ghee", 20), ("cream", 30), *INDIAN],
     ["Blanch the spinach for 2 minutes, drain and blend to a purée.", "Fry the cumin, onion, garlic, ginger and chilli in the ghee.",
      "Add the spices and purée and simmer for 5 minutes.", "Add cubed paneer and the cream and warm through."]),
    ("Paneer tikka with mint-free curd marinade", ["Snack", "Main dish"], ["Indian"], 25, "Marinate for 30 minutes.", 2,
     [("paneer", 250), ("curd", 80), ("capsicum", 100), ("onion", 50), ("mustard_oil", 10), ("lemon", 10), ("ginger", 5), ("garlic", 5), *INDIAN],
     ["Mix the curd, oil, lemon juice, ginger, garlic and spices.", "Coat the paneer and vegetables and marinate for 30 minutes.",
      "Cook on a hot griddle or under a grill, turning, until lightly charred."]),
    ("Cauliflower rice with paneer and coriander", ["Main dish"], ["Indian"], 25, "", 2,
     [("cauliflower", 350), ("paneer", 180), ("ghee", 15), ("chilli", 5), ("coriander", 10), ("lemon", 10), *INDIAN],
     ["Grate the cauliflower into rice-sized pieces.", "Fry the cumin and chilli in the ghee, add the paneer and brown lightly.",
      "Add the cauliflower and spices and cook for 6 to 8 minutes.", "Finish with lemon juice and coriander."]),
    ("Tofu and capsicum stir-fry", ["Main dish"], [], 20, "", 2,
     [("tofu", 300), ("capsicum", 120), ("mushroom", 100), ("garlic", 8), ("ginger", 8), ("coconut_oil", 20), ("lemon", 10), *BASE],
     ["Press the tofu dry and cube it.", "Brown it in the oil and set aside.", "Stir-fry the garlic, ginger, mushrooms and capsicum.",
      "Return the tofu, season and finish with lemon juice."]),
    ("Mushroom paneer masala", ["Main dish"], ["Indian"], 30, "", 3,
     [("mushroom", 250), ("paneer", 200), ("tomato", 100), ("onion", 50), ("ghee", 20), ("cream", 40), ("garlic", 8), ("ginger", 8),
      ("curry_powder", 6), ("salt", 4)],
     ["Fry the onion, garlic and ginger in the ghee.", "Add the tomato and curry powder and cook until soft.",
      "Add the mushrooms and cook until their water has gone.", "Add paneer and cream and simmer for 3 minutes."]),
    ("Zucchini noodles with walnut basil sauce", ["Main dish"], [], 20, "", 2,
     [("zucchini", 400), ("walnut", 40), ("basil", 15), ("olive_oil", 30), ("feta", 60), ("garlic", 5), ("lemon", 15), *BASE],
     ["Cut the zucchini into ribbons or noodles.", "Crush or blend the walnuts, basil, garlic, olive oil and lemon juice.",
      "Warm the zucchini for 2 minutes, toss with the sauce and crumble the feta over."]),
    ("Avocado walnut salad", ["Salad"], [], 10, "", 2,
     [("avocado", 200), ("cucumber", 120), ("lettuce", 120), ("walnut", 30), ("olive_oil", 15), ("lemon", 15), *BASE],
     ["Slice the avocado, cucumber and lettuce.", "Whisk the oil, lemon juice, salt and pepper.", "Toss and scatter the walnuts over."]),
    ("Chia coconut pudding with raspberries", ["Breakfast"], [], 10, "Chill for 4 hours.", 2,
     [("chia", 30), ("coconut_milk", 200), ("raspberry", 60), ("almond", 15)],
     ["Stir the chia seeds into the coconut milk.", "Chill for at least 4 hours, stirring once after 15 minutes.",
      "Top with raspberries and chopped almonds."]),
    ("Paneer, avocado and lettuce salad", ["Salad", "Main dish"], [], 15, "", 2,
     [("paneer", 180), ("avocado", 150), ("lettuce", 120), ("tomato", 60), ("pumpkin_seed", 20), ("olive_oil", 15), ("lemon", 15), *BASE],
     ["Brown the paneer cubes in a little of the oil.", "Arrange the lettuce, tomato and avocado.",
      "Add the paneer and seeds and dress with the rest of the oil and the lemon juice."]),
    ("Palak tofu", ["Main dish"], ["Indian"], 30, "", 2,
     [("spinach", 300), ("tofu", 250), ("onion", 40), ("garlic", 8), ("ginger", 8), ("coconut_oil", 20), *INDIAN],
     ["Blanch and blend the spinach.", "Fry the cumin, onion, garlic and ginger in the oil.",
      "Add the spices, purée and cubed tofu and simmer for 8 minutes."]),
    ("Cabbage and paneer stir-fry", ["Main dish", "Side dish"], ["Indian"], 20, "", 2,
     [("cabbage", 300), ("paneer", 150), ("mustard_oil", 15), ("chilli", 5), ("coriander", 5), *INDIAN],
     ["Heat the oil until it shimmers and add the cumin and chilli.", "Cook the shredded cabbage with the spices until just tender.",
      "Fold in crumbled paneer and coriander."]),
    ("Spinach almond soup", ["Soup"], [], 25, "", 2,
     [("spinach", 250), ("almond", 30), ("onion", 30), ("garlic", 5), ("butter", 15), ("cream", 40), *BASE],
     ["Soften the onion and garlic in the butter.", "Add the spinach and 500 ml water and simmer for 5 minutes.",
      "Blend with the almonds until smooth, stir in the cream and season."]),
    ("Curd bowl with almonds and strawberries", ["Breakfast", "Snack"], [], 5, "", 1,
     [("curd", 100), ("cream", 30), ("almond", 20), ("strawberry", 40), ("chia", 8)],
     ["Stir the cream into the curd.", "Top with almonds, chia seeds and sliced strawberries."]),
    ("Broccoli and mozzarella bake", ["Main dish", "Side dish"], [], 30, "", 2,
     [("broccoli", 300), ("mozzarella", 120), ("cream", 60), ("garlic", 5), ("butter", 10), *BASE],
     ["Heat the oven to 200 °C.", "Steam the broccoli for 3 minutes and put it in a buttered dish with the garlic.",
      "Pour over the cream, add the cheese and bake for 15 minutes."]),
    ("Green beans with coconut", ["Side dish"], ["Indian", "South Indian"], 20, "", 3,
     [("beans", 300), ("coconut", 30), ("coconut_oil", 20), ("chilli", 5), ("cumin", 2), ("turmeric", 1), ("salt", 3)],
     ["Heat the oil and add the cumin and chilli.", "Add the chopped beans, turmeric, salt and a splash of water; cover until tender.",
      "Stir the coconut through."]),
    ("Egg bhurji", ["Breakfast", "Main dish"], ["Indian"], 15, "", 2,
     [("egg", 200), ("onion", 40), ("tomato", 60), ("chilli", 5), ("ghee", 15), ("coriander", 5), *INDIAN],
     ["Cook the onion, chilli and tomato in the ghee.", "Add the spices and beaten eggs.", "Stir until set and add coriander."]),
    ("Masala omelette with spinach", ["Breakfast"], ["Indian"], 15, "", 1,
     [("egg", 150), ("spinach", 50), ("onion", 20), ("chilli", 3), ("butter", 10), ("turmeric", 1), ("salt", 2)],
     ["Beat the eggs with the chopped spinach, onion, chilli, turmeric and salt.", "Melt the butter and pour in the mixture.",
      "Cook until the base is set, fold, and cook until the egg is set through."]),
    ("Egg and avocado salad", ["Salad", "Breakfast"], [], 15, "", 2,
     [("egg", 200), ("avocado", 140), ("lettuce", 100), ("olive_oil", 10), ("lemon", 10), *BASE],
     ["Hard-boil the eggs for 10 minutes, cool and peel.", "Chop with the avocado.", "Dress with oil and lemon juice and serve on the lettuce."]),
    ("Egg curry with coconut milk", ["Main dish"], ["Indian"], 35, "", 3,
     [("egg", 300), ("coconut_milk", 200), ("onion", 60), ("tomato", 80), ("garlic", 8), ("ginger", 8), ("coconut_oil", 15),
      ("curry_powder", 8), ("salt", 5)],
     ["Hard-boil, peel and halve the eggs.", "Fry the onion, garlic and ginger in the oil.",
      "Add the tomato and curry powder, then the coconut milk, and simmer for 8 minutes.", "Add the eggs and warm through."]),
    ("Tandoori-style chicken tikka", ["Snack", "Main dish"], ["Indian"], 30, "Marinate for 4 hours.", 3,
     [("chicken", 450), ("curd", 100), ("mustard_oil", 15), ("lemon", 15), ("ginger", 8), ("garlic", 8), *INDIAN],
     ["Mix the curd, oil, lemon juice, ginger, garlic and spices.", "Coat the chicken pieces and marinate in the fridge for 4 hours.",
      "Grill or bake at 220 °C until cooked through with no pink inside."]),
    ("Creamy chicken curry", ["Main dish"], ["Indian"], 40, "", 3,
     [("thigh", 450), ("cream", 80), ("onion", 60), ("tomato", 100), ("ghee", 20), ("garlic", 8), ("ginger", 8), ("curry_powder", 8), ("salt", 5)],
     ["Brown the onion, garlic and ginger in the ghee.", "Add the chicken and curry powder and sear.",
      "Add the tomato, cover and cook until the chicken is cooked through.", "Stir in the cream and simmer for 3 minutes."]),
    ("Grilled salmon avocado salad", ["Salad", "Main dish"], [], 25, "", 2,
     [("salmon", 300), ("avocado", 150), ("lettuce", 120), ("cucumber", 100), ("olive_oil", 15), ("lemon", 15), *BASE],
     ["Season the salmon and grill for about 4 minutes a side, until it flakes.", "Arrange the salad vegetables and avocado.",
      "Add the salmon and dress with oil and lemon juice."]),
    ("Mustard-oil fish fry", ["Main dish"], ["Indian", "Bengali"], 20, "Marinate for 30 minutes.", 2,
     [("cod", 350), ("mustard_oil", 30), ("lemon", 15), ("ginger", 5), ("garlic", 5), *INDIAN],
     ["Rub the fish with the lemon juice, ginger, garlic and spices and marinate for 30 minutes.",
      "Shallow-cook in the hot mustard oil for 3 to 4 minutes a side, until the fish flakes."]),
    ("Garlic butter prawns", ["Main dish", "Snack"], [], 15, "", 2,
     [("prawn", 300), ("butter", 25), ("garlic", 10), ("lemon", 15), ("coriander", 5), *BASE],
     ["Melt the butter and soften the garlic.", "Add the prawns and cook until pink and opaque.", "Finish with lemon juice and coriander."]),
    ("Chicken palak", ["Main dish"], ["Indian"], 40, "", 3,
     [("chicken", 400), ("spinach", 350), ("onion", 50), ("ghee", 25), ("garlic", 10), ("ginger", 8), *INDIAN],
     ["Blanch and blend the spinach.", "Fry the cumin, onion, garlic and ginger in the ghee.", "Add the chicken and spices and sear.",
      "Add the purée, cover and simmer until the chicken is cooked through."]),
    ("Lamb keema with capsicum", ["Main dish"], ["Indian"], 40, "", 4,
     [("lamb", 450), ("capsicum", 150), ("onion", 60), ("tomato", 80), ("ghee", 10), ("garlic", 10), ("ginger", 8), ("curry_powder", 8), ("salt", 5)],
     ["Fry the onion, garlic and ginger in the ghee.", "Add the lamb and brown it, breaking it up.",
      "Add the curry powder and tomato and cook for 15 minutes.", "Add the capsicum and cook until just tender."]),
    ("Chicken and avocado salad", ["Salad", "Main dish"], [], 25, "", 2,
     [("chicken", 300), ("avocado", 150), ("lettuce", 120), ("tomato", 60), ("walnut", 20), ("olive_oil", 20), ("lemon", 15), *BASE],
     ["Season and cook the chicken in a little oil until no pink remains, then slice.", "Arrange the salad and avocado.",
      "Add the chicken and walnuts and dress with the rest of the oil and lemon juice."]),
    ("Salmon with broccoli and almonds", ["Main dish"], [], 25, "", 2,
     [("salmon", 300), ("broccoli", 250), ("almond", 20), ("olive_oil", 20), ("garlic", 5), ("lemon", 15), *BASE],
     ["Heat the oven to 200 °C.", "Toss the broccoli with the oil and garlic on a tray and add the salmon.",
      "Bake for 15 minutes and finish with lemon juice and almonds."]),
    ("Prawn coconut curry", ["Main dish"], ["Indian", "South Indian"], 30, "", 3,
     [("prawn", 400), ("coconut_milk", 250), ("onion", 60), ("tomato", 80), ("coconut_oil", 15), ("garlic", 8), ("ginger", 8),
      ("curry_powder", 8), ("salt", 5)],
     ["Fry the onion, garlic and ginger in the oil.", "Add the curry powder and tomato and cook until soft.",
      "Add the coconut milk and simmer for 5 minutes.", "Add the prawns and cook until pink and opaque."]),
]


def record(number: int, dish: tuple) -> dict:
    title, meals, cuisines, minutes, wait, servings, parts, steps = dish
    title = title.replace(" with mint-free curd marinade", " with curd marinade")
    rows = [{"ingredient": f"{grams} g {F[key][0]}", "food": F[key][1], "grams": grams} for key, grams in parts]
    lines = [r["ingredient"] for r in rows]
    animal = library.animals(title, lines, steps)
    joined = " . ".join(lines)
    allergen_text = {name: (library.PLANT_MILK if name == "milk" else library.NOT_WHEAT_FLOUR).sub(" ", joined)
                     if name in ("milk", "gluten") else joined for name in library.ALLERGEN_WORDS}
    allergens = [name for name, pattern in library.ALLERGEN_WORDS.items() if pattern.search(allergen_text[name])]
    allergens += [name for name, kind in (("egg", "egg"), ("fish", "fish"), ("shellfish", "seafood")) if kind in animal]
    diet = library.dietary(lines, steps) if not animal else ["Contains egg"] if animal == ["egg"] else ["Non-vegetarian"]
    tags = [t for t, p in library.INGREDIENT_TAGS.items() if p.search(library.PLANT_MILK.sub(" ", joined))]
    tags += [label for kind, label in (("egg", "Uses eggs"), ("chicken", "Uses chicken"), ("fish", "Uses fish"),
                                       ("seafood", "Uses seafood"), ("red meat", "Uses red meat")) if kind in animal]
    tags += [label for word, label in (("salmon", "Uses salmon"), ("almonds", "Uses almonds"), ("walnuts", "Uses walnuts"))
             if re.search(rf"\b{word}\b", joined)]
    south = ["South Indian"] if "South Indian" in cuisines else []
    return {
        "id": f"NV-{number:03d}", "title": title,
        "description": "A NutriVanta recipe with weighed ingredients, written for this demo and not yet cooked or tested.",
        "ingredients": [{"text": line} for line in lines], "weighed": rows, "steps": steps,
        "time_text": f"{minutes} minutes" + (f", plus: {wait.rstrip('.').lower()}" if wait else ""),
        "total_minutes": minutes, "servings": str(servings),
        "cuisines": [c for c in cuisines if c != "South Indian"] + south, "meals": meals, "diet": diet, "animal": animal,
        "processed_meat": False, "ingredient_tags": tags, "allergens": allergens,
        "unknown_contents": sorted({m.group(0).lower() for line in lines for m in library.COMPOUND.finditer(line)}),
        "contains_alcohol": False, "missing": [], "photo_file": None, "photo": None,
        "source": {"name": "NutriVanta keto collection", "page_title": title, "url": "", "history_url": "",
                   "revision": 1, "revised": date.today().isoformat(), "retrieved": date.today().isoformat(),
                   "authors": "Written by an AI model for NutriVanta; not cooked, tasted or professionally reviewed",
                   "licence": "Part of this demo", "licence_url": "", "changes": "Original text."},
    }


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    recipes = [record(i, dish) for i, dish in enumerate(DISHES, 1)]
    photos = OUT / "photos.json"
    chosen = json.loads(photos.read_text(encoding="utf-8")) if photos.exists() else {}
    for r in recipes:
        r["photo"] = chosen.get(r["title"])
    (OUT / "unpublished_recipes.json").write_text(json.dumps(recipes, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(recipes), "recipes;", sum(bool(r["photo"]) for r in recipes), "with a photo")


if __name__ == "__main__":
    build()
