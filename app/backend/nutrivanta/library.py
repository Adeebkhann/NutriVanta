"""The recipe library: read-only search, filters, alternatives and ingredient food records.

Built by scripts in data/_scripts from the Wikibooks Cookbook. A second file, nutrivanta_recipes/recipes.json, is read
only if present; the AI-written collection it held was unpublished on 2026-12-16.

No allergy judgements are produced.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .composition import ALIASES, DEFAULTS_STEMMED, LABELS, Composition, stem, tokens
from .corpus import DATA_DIR, retrieve
from .ingredients import IngredientDatabase
from .quality import (ingredient_tags, ADDED_SUGAR, DEEP_FRIED, KETO, KETO_SHARE, KETO_SOURCE, LOW_CARB_SHARE, MEAL_KINDS, NOT_MEALS, STAPLES,
                      assess, fits, highlights, keto)
from .serving import NUTRIENTS as NUTRIENT_ORDER, estimate

PAGE_SIZE = 24
ALCOHOL = re.compile(r"beer|wine|rum\b|vodka|whisk|brandy|liqueur|\bgin\b|punch|cocktail|bowle|sangria|mojito|margarita|toddy", re.I)
SWEET_DRINK = re.compile(r"milkshake|eggnog|frapp|bubble|dalgona|float|cocoa|chocolate|hot chocolate|syrup", re.I)


def kinds_of(r: dict) -> list[str]:
    """Small informational labels, never filters: they are read from the recipe's own title, meals, cuisines and keto class."""
    found = []
    if re.search(r"avocado|guacamole", r["title"], re.I):
        found.append("Avocado")
    if "Drink" in r["meals"]:
        found.append("Drink")
    if "Indian" in r["cuisines"]:
        found.append("Indian")
    return found
FOODS = ("paneer cheese tofu spinach palak avocado tomato potato aloo onion garlic ginger carrot cabbage cauliflower broccoli mushroom okra bhindi eggplant brinjal "
         "cucumber zucchini pumpkin squash corn peas beetroot lettuce kale mint basil coriander methi chickpea chana lentil dal rajma beans moong rice oats quinoa pasta "
         "noodles bread roti naan paratha dosa idli egg chicken lamb mutton beef pork fish salmon tuna shrimp prawn yogurt curd milk butter cream coconut almond peanut "
         "cashew walnut sesame chocolate coffee honey lemon lime orange mango banana apple pear peach strawberry blueberry cranberry pineapple watermelon berries "
         "tamarind jaggery").split()
SEASONING = set("onion garlic ginger mint basil coriander butter cream milk honey sesame lemon lime tamarind jaggery".split())
FOOD_RE = re.compile(r"\b(" + "|".join(FOODS) + r")(?:s|es)?\b", re.I)


def main_ingredients(r: dict) -> list[str]:
    """Up to two main foods, read only from the recipe's own title and ingredient lines. A food named in the title comes first; otherwise
    the first foods listed in the ingredients, skipping seasonings and pantry items. Nothing is inferred or added."""
    found: list[str] = []
    for m in FOOD_RE.finditer(r["title"]):
        w = m.group(1).lower()
        if w not in found:
            found.append(w)
    for ing in r.get("ingredients", []):
        for m in FOOD_RE.finditer(ing.get("text") or ""):
            w = m.group(1).lower()
            if w not in found and w not in SEASONING:
                found.append(w)
    if "curd" in found and "yogurt" in found:
        found.remove("yogurt")
    return [w.capitalize() for w in found[:2]]


EVIDENCE = ("energy", "protein", "fibre", "iron", "calcium")
MEASURES = set((
    "a an of the to plus about approximately optional cup teaspoon tablespoon tsp tbsp tbs g gram kg kilogram ml l "
    "litre liter oz ounce lb pound pinch dash handful piece pc clove bunch sprig leaf can tin packet large medium small "
    "big fresh freshly ripe raw chopped finely thinly roughly coarsely sliced diced minced grated crushed peeled cubed "
    "halved quartered washed whole level heaped half quarter c t"
).split())
MEASURE_STEMS = {stem(w) for w in MEASURES}
NOTE_QUICK = 30
# The library's diet filter. An empty value is the default: vegetarian, without egg.
DIETS = {"": ("vegetarian", False), "vegetarian": ("vegetarian", False), "vegan": ("vegan", False),
         "eggs": ("vegetarian", True), "non-vegetarian": ("non-vegetarian", True)}
# Words that show a person is asking about animal foods, so that recipe search may include them.
ASKS_MEAT = re.compile(r"\b(?:chicken|mutton|lamb|beef|pork|meat|bacon|ham|sausages?|turkey|duck|fish|salmon|tuna|prawns?|"
                       r"shrimps?|crabs?|seafood|non[- ]?veg\w*)\b", re.I)
ASKS_EGG = re.compile(r"\b(?:eggs?|omelettes?|omelets?)\b", re.I)


def everyday_meal(r: dict) -> bool:
    """A meal built on vegetables, pulses, whole grains, egg, chicken or fish, with no listed sweetener or deep-frying.

    A rule about the recipe's words, not a judgement that it is healthy: oil, salt and portions are not assessed."""
    meals = set(r["meals"])
    return bool(meals & MEAL_KINDS and not meals & NOT_MEALS and set(r["ingredient_tags"]) & STAPLES
                and not r.get("processed_meat") and not r.get("contains_alcohol")
                and not ADDED_SUGAR.search(" . ".join(r["_lines"]))
                and not DEEP_FRIED.search(" . ".join([r["title"], *r["steps"]])))


# Kinds of waiting, each counted once, at the shortest duration the recipe gives for it.
WAITS = {
    "soaking": r"soak\w*", "marinating": r"marinat\w*", "fermenting": r"ferment\w*", "rising": r"(?:rise|rising|prov(?:e|ing)|proof\w*)",
    "chilling": r"(?:chill(?:ed|ing)?|refrigerat\w*|freez\w*)", "resting": r"(?:rest(?:ing)?(?! of)|set aside|stand(?:ing)?|cool(?:ing)?)",
}
DURATION = re.compile(r"(\d+(?:\.\d+)?)(?:\s*(?:-|–|to|or)\s*\d+(?:\.\d+)?)?\s*(days?|hours?|hrs?|h\b|minutes?|mins?)|\b(overnight)\b", re.I)
STORAGE = re.compile(r"\b(?:keeps?|stor(?:e|ed|age|ing)|will last|shelf|up to \d+ (?:days|weeks|months))\b", re.I)


def wait_minutes(recipe: dict) -> tuple[int, list[str]]:
    """Soaking, marinating, resting and the like that the recipe states, and which of those it mentions."""
    found: dict[str, int] = {}
    for text in [recipe.get("time_text") or "", *recipe["steps"]]:
        for sentence in re.split(r"(?<=[.!?;])\s+", text.replace("½", ".5")):
            if STORAGE.search(sentence):
                continue
            kinds = [k for k, pattern in WAITS.items() if re.search(rf"\b{pattern}\b", sentence, re.I)]
            if not kinds:
                continue
            times = [480 if night else float(n) * (1440 if unit.lower().startswith("d") else 60 if unit.lower().startswith("h") else 1)
                     for n, unit, night in DURATION.findall(sentence)]
            if times:
                found[kinds[0]] = max(found.get(kinds[0], 0), int(min(times)))
    return sum(found.values()), [k for k, v in found.items() if v]


def total_with_waiting(r: dict) -> int | None:
    return r["total_minutes"] + r["_wait"] if r["total_minutes"] else None


def terms(text: str) -> list[set[str]]:
    """Each word of a search, with its regional-name equivalents."""
    words = re.findall(r"[a-z]+", text.lower())
    out = []
    for word in words:
        options = {stem(word)}
        if word in ALIASES:
            options.add(stem(ALIASES[word].split()[0]))
        options.update(stem(k) for k, v in ALIASES.items() if " " not in k and stem(v) == stem(word))
        out.append(options)
    return out


def food_name(line: str) -> str:
    """The bare food of an ingredient line: amounts, units and preparation words removed."""
    head = re.sub(r"\([^)]*\)", " ", line.lower())
    head = re.split(r"[,:;]| or | - | – ", head)[0]
    words = [w for w in tokens(head) if w not in MEASURE_STEMS]
    return " ".join(words)


class RecipeLibrary:
    def __init__(self, data_dir: Path = DATA_DIR):
        self.root = data_dir / "food/recipe_library"
        self.images = self.root / "images"
        self.recipes: dict[str, dict] = {}
        path, own = self.root / "recipes.jsonl", data_dir / "food/nutrivanta_recipes/recipes.json"
        if path.is_file():
            loaded = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            if own.is_file():
                loaded += json.loads(own.read_text(encoding="utf-8"))
            sourced = data_dir / "food/sourced_recipes/recipes.json"  # recipes added from public-domain sources; same record shape
            if sourced.is_file():
                loaded += json.loads(sourced.read_text(encoding="utf-8"))
            for recipe in loaded:
                lines = [i["text"] for i in recipe["ingredients"] if "text" in i]
                # Fix word-screen contradictions (e.g. vegan mayonnaise flagged by negated description, or "chicken eggs" tagged as chicken meat).
                body_text = " ".join([recipe["title"], *lines, *recipe["steps"]])
                animal = list(recipe.get("animal", []))
                if "chicken" in animal and not re.search(r"\bchicken\b(?!\s+eggs?\b)", body_text, re.I):
                    animal = [a for a in animal if a != "chicken"]
                if "egg" in animal and not re.search(r"\beggs?\b", " ".join([recipe["title"], *lines]), re.I):
                    animal = [a for a in animal if a != "egg"]
                if animal != recipe.get("animal", []):
                    recipe["animal"] = animal
                    if not animal:
                        recipe["diet"] = ["Vegetarian", "Vegan"] if "vegan" in recipe["title"].lower() else ["Vegetarian"]
                        recipe["variant"] = None
                    elif animal == ["egg"]:
                        recipe["diet"] = ["Contains egg"]
                    if recipe.get("variant") and not (set(animal) - set(recipe["variant"]["animal"])):
                        recipe["variant"] = None
                recipe["_lines"] = lines
                recipe["_title"] = set(tokens(recipe["title"]))
                recipe["_ingredients"] = set(tokens(" ".join(lines)))
                recipe["_main"] = recipe["_ingredients"] - MEASURE_STEMS - {"salt", "water", "oil", "sugar", "pepper", "powder", "seed"}
                recipe["_everyday"] = everyday_meal(recipe)
                recipe["_quality"] = assess(recipe)
                recipe["_wait"], recipe["_waits"] = wait_minutes(recipe)
                recipe["_keto"] = None
                self.recipes[recipe["id"]] = recipe
        fp_path = data_dir / "food/first_party/keto_recipes.jsonl"
        if fp_path.is_file():
            for line in fp_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                fp = json.loads(line)
                rid = fp["id"]
                if rid in self.recipes:
                    continue
                diet = fp.get("diet_type", "vegetarian")
                self.recipes[rid] = {
                    "id": rid,
                    "title": fp["title"],
                    "photo": None,
                    "cuisines": [fp.get("cuisine", "Indian")],
                    "meal_types": [fp.get("meal_category", "dinner").capitalize()],
                    "meals": [fp.get("meal_category", "dinner").capitalize()],
                    "diet": ["Vegetarian"] if diet == "vegetarian" else ["Non-vegetarian"],
                    "diet_tags": ["Vegetarian"] if diet == "vegetarian" else ["Non-vegetarian"],
                    "animal": [] if diet == "vegetarian" else ["meat"],
                    "portion_grams": 200.0,
                    "uncounted_food": [],
                    "missing": [],
                    "unknown_contents": [],
                    "categories": [],
                    "total_minutes": None,
                    "time_text": "",
                    "allergens": [],
                    "ingredient_tags": ingredient_tags([f"{i['name']} {i.get('composition_name') or ''}" for i in fp.get("ingredients", [])]),
                    "servings": str(fp.get("servings")) if fp.get("servings") is not None else None,
                    "ingredients": [{"text": f"{i['grams']} g {i['name']}", "name": i["name"], "quantity": f"{i['grams']} g"} for i in fp.get("ingredients", [])],
                    "_lines": [f"{i['grams']} g {i['name']}" for i in fp.get("ingredients", [])],
                    "steps": fp.get("instructions") or [],
                    "source": {"name": "First-Party Keto Specification", "dataset": "First-Party Keto Specification", "licence": "First-Party Original", "url": "", "authors": ["NutriVanta"], "revision": "1.0"},
                    "per_serving": fp.get("per_serving"),
                    "keto_class": fp.get("keto_class"),
                    "provenance": fp.get("provenance"),
                    "_fp_ingredients": fp.get("ingredients", []),
                    "_quality": assess({"title": fp["title"], "_lines": [f"{i['grams']} g {i['name']}" for i in fp.get("ingredients", [])], "steps": fp.get("instructions") or [], "missing": [], "unknown_contents": []}),
                    "_title": set(tokens(fp["title"])),
                    "_ingredients": set(tokens(" ".join(f"{i['grams']} g {i['name']}" for i in fp.get("ingredients", [])))),
                    "_main": set(tokens(" ".join(i["name"] for i in fp.get("ingredients", [])))) - MEASURE_STEMS - {"salt", "water", "oil", "sugar", "pepper", "powder", "seed"},
                    "_everyday": everyday_meal({"meals": [fp.get("meal_category", "dinner").capitalize()], "ingredient_tags": ingredient_tags([f"{i['name']} {i.get('composition_name') or ''}" for i in fp.get("ingredients", [])]), "title": fp["title"], "_lines": [f"{i['grams']} g {i['name']}" for i in fp.get("ingredients", [])], "steps": fp.get("instructions") or []}),
                    "_wait": 0,
                    "_waits": [],
                    "_keto": fp.get("keto_class") == "keto_compatible",
                }
        fk_path = data_dir / "food/staging/keto_recipes_batch27.jsonl"
        if fk_path.is_file():
            for line in fk_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                fk = json.loads(line)
                rid = fk["id"]
                if rid in self.recipes:
                    continue
                self.recipes[rid] = {
                    "id": rid,
                    "title": fk["title"],
                    "photo": None,
                    "cuisines": [fk.get("cuisine") or "American"],
                    "meal_types": [fk.get("course") or "Breakfast"],
                    "meals": [fk.get("course") or "Breakfast"],
                    "diet": ["Contains egg"],
                    "diet_tags": ["Contains egg"],
                    "animal": ["egg"],
                    "portion_grams": 200.0,
                    "uncounted_food": [],
                    "missing": [],
                    "unknown_contents": [],
                    "categories": [],
                    "total_minutes": None,
                    "time_text": "",
                    "allergens": [],
                    "ingredient_tags": [],
                    "servings": str(fk.get("servings")) if fk.get("servings") is not None else None,
                    "ingredients": [],
                    "_lines": [],
                    "steps": [],
                    "source": {"name": "Forkue", "dataset": "Forkue", "licence": fk.get("license", "CC-BY-4.0"), "url": fk.get("url", ""), "authors": ["Forkue"], "revision": "1.0"},
                    "per_serving": fk.get("per_serving"),
                    "keto_class": fk.get("keto_class"),
                    "_quality": assess({"title": fk["title"], "_lines": [], "steps": [], "missing": [], "unknown_contents": []}),
                    "_title": set(tokens(fk["title"])),
                    "_ingredients": set(),
                    "_main": set(),
                    "_everyday": everyday_meal({"meals": [fk.get("course") or "Breakfast"], "ingredient_tags": [], "title": fk["title"], "_lines": [], "steps": []}),
                    "_wait": 0,
                    "_waits": [],
                    "_keto": fk.get("keto_class") == "keto_compatible",
                }
        self.estimates: dict[str, dict] = {}
        self.ingredients_db = IngredientDatabase(data_dir)
        self.order = sorted(self.recipes, key=lambda i: (self.recipes[i]["photo"] is None, self.recipes[i]["title"].lower()))

    def add_estimates(self, comp: Composition) -> None:
        """Estimates for every recipe that states enough to work one out."""
        by_name: dict[str, dict] = {}
        for food in comp.foods:
            # USDA entries, plus paneer, which only the UK table has.
            if food["source"] != "cofid" or food["name"] == "Cheese, Paneer":
                by_name.setdefault(food["name"], food)
        self.comp, self.by_name = comp, by_name  # kept so a figure can be traced to the ingredient that brings it
        self.estimates = {rid: estimate(r, comp, by_name) for rid, r in self.recipes.items()}
        # Recipes that only miss an amount for oil, ghee, butter, sugar or lemon juice: counted without them and labelled "at least".
        self.partial = {}
        for rid, r in self.recipes.items():
            if not self.estimates[rid]["available"] and not r.get("per_serving"):
                lenient = estimate(r, comp, by_name, lower_bound=True)
                if lenient["available"] and lenient["basis"] == "serving" and lenient["left_out"]:
                    self.partial[rid] = lenient
        for rid, r in self.recipes.items():
            if not self.estimates[rid]["available"] and r.get("per_serving"):
                # A first-party specification names a food record and a weight for each ingredient. Its figures are calculated here from
                # the canonical food tables, never read from the copy stored beside it, so the two cannot drift apart. A stub that
                # stores figures but no ingredients cannot be recalculated, so it has no estimate at all (it is not counted or called keto).
                computed = self.first_party_estimate(r, comp)
                if computed:
                    self.estimates[rid] = computed
                    ps, share = computed["per_serving"], computed["carbs"]["energy_share"]
                    r["per_serving"] = {"energy": ps[0], "protein": ps[1], "fat": ps[3], "carbohydrate": ps[2], "fibre": ps[4],
                                        "net_carbs_g": computed["carbs"]["net"]}
                    r["keto_class"] = "keto_compatible" if share <= KETO_SHARE else "portion_dependent"
                    r["_keto"] = r["keto_class"] == "keto_compatible"
        for rid, r in self.recipes.items():
            r["_quality"] = assess(r, self.estimates[rid])
            r["_keto"] = keto(r, self.estimates[rid])

    @staticmethod
    def first_party_estimate(r: dict, comp: Composition) -> dict | None:
        ingredients, servings = r.get("_fp_ingredients") or [], float(r.get("servings") or 0)
        if not ingredients or servings <= 0:
            return None
        totals: dict[str, float | None] = {k: 0.0 for k in NUTRIENT_ORDER}
        rows = []
        for i in ingredients:
            food = comp.by_id.get(i.get("food_id"))
            if food is None:
                return None
            rows.append({"ingredient": f"{i['grams']} g {i['name']}", "food": food["name"], "grams": i["grams"], "id": food["food_id"],
                         "values": [comp.value(food, k) for k in NUTRIENT_ORDER]})
            for k in NUTRIENT_ORDER:
                v = comp.value(food, k)
                totals[k] = None if totals[k] is None or v is None else totals[k] + v * i["grams"] / 100.0
        per = tuple(None if totals[k] is None else round(totals[k] / servings, 2) for k in NUTRIENT_ORDER)
        if per[0] is None or per[2] is None or not per[0]:
            return None
        carbs = per[2]
        return {"available": True, "basis": "serving", "per_serving": per,
                "carbs": {"total": carbs, "fibre": per[4] or 0.0, "net": round(carbs - (per[4] or 0.0), 2), "net_method": "total_minus_fibre",
                          "energy_share": round(carbs * 4.0 / per[0], 3)},
                "portion_grams": round(sum(i["grams"] for i in ingredients) / servings) or 200.0, "servings": servings, "rows": rows,
                "not_counted": [], "weighed": True, "salt_unknown": False, "uncounted_food": [], "missing": []}

    def highlights(self, rid: str) -> list[str]:
        return highlights(self.estimates.get(rid))

    def nutrition_status(self, rid: str) -> str:
        """complete: every ingredient counted. lower_bound: counted without an unstated amount of oil, ghee, butter, sugar or
        lemon juice, so every figure is at least that. unknown: it cannot be worked out. Unknown is never zero."""
        e = self.estimates.get(rid)
        if e and e["available"]:
            return "complete"
        return "lower_bound" if rid in getattr(self, "partial", {}) else "unknown"

    def lower_bound(self, rid: str) -> dict | None:
        e = getattr(self, "partial", {}).get(rid)
        if not e:
            return None
        return {"energy": e["per_serving"][0], "protein": e["per_serving"][1], "carbohydrate": e["carbs"]["total"],
                "left_out": [x for x in e["left_out"]]}

    def per_serving(self, rid: str) -> dict | None:
        e = self.estimates.get(rid)
        if not e or not e["available"]:
            return None
        return {"basis": e["basis"], "energy": e["per_serving"][0], "protein": e["per_serving"][1],
                "carbohydrate": e["carbs"]["total"], "net_carbohydrate": e["carbs"]["net"]}

    # ---- cards and search ---------------------------------------------------

    def card(self, r: dict) -> dict:
        photo = r["photo"]
        return {
            "id": r["id"], "title": r["title"], "per_serving": self.per_serving(r["id"]),
            "nutrition": self.nutrition_status(r["id"]), "at_least": self.lower_bound(r["id"]),
            "original_spec": r["source"]["name"] == "First-Party Keto Specification", "cuisines": r["cuisines"], "meals": r["meals"], "diet": r["diet"],
            "total_minutes": r["total_minutes"], "time_text": r["time_text"], "allergens": r["allergens"],
            "quality": r["_quality"]["level"], "highlights": self.highlights(r["id"]), "keto": r["_keto"],
            "wait_minutes": r["_wait"], "variant": r.get("variant"), "collection": r["source"]["name"], "kinds": kinds_of(r), "main_ingredients": main_ingredients(r),
            "photo": None if photo is None else {"url": f"/recipe-images/{photo['file']}", "creator": photo["creator"],
                                                 "licence": photo["licence"], "shows": photo.get("shows")},
        }

    def featured(self, allowed: set[str] | None = None) -> list[dict]:
        """A short curated set drawn from the library by fixed rules: avocado dishes, dishes the keto rule classes as compatible,
        a few Indian dishes and drinks. Nothing is added or changed; each card carries its own figures and licence. Drinks are not
        called healthy: the library holds no verified criterion for that."""
        def usable(r):
            return allowed is None or r["id"] in allowed

        def best(rows, key, n):
            return [r for r in sorted(rows, key=key) if usable(r)][:n]
        rows = list(self.recipes.values())
        has_nutrition = lambda r: bool(self.per_serving(r["id"]))
        avocado = best([r for r in rows if re.search(r"avocado|guacamole", r["title"], re.I)],
                       lambda r: (r["photo"] is None, not has_nutrition(r), r["title"]), 4)
        keto = best([r for r in rows if r["_keto"] == "compatible"], lambda r: (r["photo"] is None, r["id"]), 4)
        indian = best([r for r in rows if "Indian" in r["cuisines"] and has_nutrition(r) and "Vegetarian" in r["diet"]
                       and set(r["meals"]) & {"Main dish", "Breakfast", "Snack"}], lambda r: (r["photo"] is None, r["id"]), 3)
        drinks = best([r for r in rows if "Drink" in r["meals"] and (r["photo"] or has_nutrition(r)) and not ALCOHOL.search(r["title"])
                       and not SWEET_DRINK.search(r["title"])], lambda r: (r["photo"] is None, not has_nutrition(r), r["title"]), 3)
        picked, seen = [], set()
        for group in zip(*(g + [None] * (4 - len(g)) for g in (avocado, keto, indian, drinks))):  # mixed, not grouped
            for r in group:
                if r and r["id"] not in seen:
                    seen.add(r["id"])
                    picked.append(self.card(r))
        return picked

    def options(self, diet: str = "", allowed: set[str] | None = None) -> dict:
        pattern = DIETS.get(diet, DIETS[""])
        recipes = {i: r for i, r in self.recipes.items() if fits(r, *pattern) and (allowed is None or i in allowed)}

        def counts(key: str) -> list[dict]:
            found: dict[str, int] = {}
            for r in recipes.values():
                for value in r[key]:
                    found[value] = found.get(value, 0) + 1
            return [{"name": k, "count": v} for k, v in sorted(found.items(), key=lambda x: (-x[1], x[0]))]
        return {"cuisines": counts("cuisines"), "meals": counts("meals"), "tags": counts("ingredient_tags"),
                "total": len(recipes), "library_total": len(self.recipes),
                "everyday": sum(r["_everyday"] for r in recipes.values()),
                "keto": {status: sum(r["_keto"] == status for r in recipes.values()) for status in KETO},
                "with_nutrition": sum(bool(self.per_serving(i)) for i in recipes),
                "with_photo": sum(bool(r["photo"]) for r in recipes.values())}

    def search(self, q: str = "", cuisine: str = "", meal: str = "", diet: str = "", tag: str = "",
               exclude: str = "", photo_only: bool = False, quick: bool = False, page: int = 1,
               everyday: bool = False, nutrition: bool = False, quality: str = "", highlight: str = "", keto: str = "",
               allowed: set[str] | None = None, shuffle: str = "") -> dict:
        wanted = terms(q)
        # An exclusion is one ingredient per comma; every word of it must appear for a recipe to be removed.
        excluded = [terms(part) for part in exclude.split(",") if part.strip()]
        pattern = DIETS.get(diet, DIETS[""])
        found = []
        for rid in self.order:
            if allowed is not None and rid not in allowed:
                continue
            r = self.recipes[rid]
            text = r["_title"] | r["_ingredients"]
            if wanted and not all(options & text for options in wanted):
                continue
            if any(words and all(options & text for options in words) for words in excluded):
                continue
            if (cuisine and cuisine not in r["cuisines"]) or (meal and meal not in r["meals"]):
                continue
            if not fits(r, *pattern) or (tag and tag not in r["ingredient_tags"]):
                continue
            if (quality and r["_quality"]["level"] != quality) or (highlight and highlight not in self.highlights(rid)):
                continue
            if keto and r["_keto"] != keto:
                continue
            if nutrition and not self.per_serving(rid):
                continue
            if everyday and not r["_everyday"]:
                continue
            if (photo_only and not r["photo"]) or (quick and not (total_with_waiting(r) and total_with_waiting(r) <= NOTE_QUICK)):
                continue
            found.append(r)
        if wanted:  # dish-name matches first
            found.sort(key=lambda r: -sum(bool(options & r["_title"]) for options in wanted))
        elif shuffle:  # one seeded order for the whole collection, so every page of a visit agrees; dishes with a photo lead
            found.sort(key=lambda r: (r["photo"] is None, hashlib.sha1(f"{shuffle}:{r['id']}".encode()).hexdigest()))
        start = (max(page, 1) - 1) * PAGE_SIZE
        return {"total": len(found), "page": max(page, 1), "page_size": PAGE_SIZE,
                "recipes": [self.card(r) for r in found[start:start + PAGE_SIZE]]}

    # ---- one recipe ---------------------------------------------------------

    def alternatives(self, recipe: dict, limit: int = 6, allowed: set[str] | None = None) -> list[dict]:
        scored = []
        for other in self.recipes.values():
            if allowed is not None and other["id"] not in allowed:
                continue
            if other["id"] == recipe["id"] or (recipe["meals"] and not set(recipe["meals"]) & set(other["meals"])):
                continue
            # Never offer something less restrictive than the recipe being read.
            animal = set(recipe.get("animal", []))
            pattern = ("vegan", False) if "Vegan" in recipe["diet"] else ("vegetarian", False) if not animal else \
                ("vegetarian", True) if animal == {"egg"} else ("non-vegetarian", "egg" in animal)
            # An alternative must fit as written, not only once something is left out.
            if not fits({**other, "variant": None}, *pattern):
                continue
            union = recipe["_main"] | other["_main"]
            overlap = len(recipe["_main"] & other["_main"]) / len(union) if union else 0
            if overlap < 0.1:
                continue
            score = overlap + 0.15 * bool(set(recipe["cuisines"]) & set(other["cuisines"])) + 0.05 * bool(other["photo"])
            scored.append((-score, other["title"], other))
        return [self.card(o) for _, _, o in sorted(scored, key=lambda x: x[:2])[:limit]]

    def evidence(self, recipe: dict, comp: Composition) -> dict:
        """Food-table values for ingredients whose name is exactly a hand-checked one. Nothing else is guessed."""
        rows, seen = [], set()
        for line in recipe["_lines"]:
            name = food_name(line)
            aliased = next((v for k, v in ALIASES.items() if " ".join(tokens(k)) == name), name)
            exact = DEFAULTS_STEMMED.get(" ".join(tokens(aliased)))
            if not exact or name in seen:
                continue
            match = comp.best(aliased)
            if match is None or not match.food["name"].startswith(exact):
                continue
            seen.add(name)
            source = comp.source_note(match.food)
            prov = self.ingredients_db.provenance_for(match.food.get("food_id"), match.food["name"])
            if prov:
                source = {**source, "match_confidence": prov["match_confidence"], "uncertainty_note": prov.get("uncertainty_note"),
                          "dataset_version": prov["dataset_version"], "licence": prov["licence"]}
            rows.append({"ingredient": line, "food": match.food["name"],
                         "values": [comp.value(match.food, n) for n in EVIDENCE], "source": source})
        return {"columns": [f"{LABELS[n][0]} ({LABELS[n][1]})" for n in EVIDENCE], "rows": rows,
                "ingredient_count": len(recipe["_lines"])}

    def keto_detail(self, r: dict) -> dict | None:
        e = self.estimates.get(r["id"])
        if not e or not e["available"]:
            return None
        status = r["_keto"]
        note = ("Worked out from the stated weights and food records. It describes this recipe, not a diet, and is not a "
                "recommendation to follow a ketogenic diet." if status == "compatible" else
                "An estimate from amounts such as cups and spoons, so it cannot be confirmed as keto." if status == "candidate" else
                "Not classed as keto or low-carb.")
        return {"status": status, "label": KETO.get(status), "carbs": e["carbs"], "note": note, "source": KETO_SOURCE,
                "limits": {"keto": KETO_SHARE, "low_carb": LOW_CARB_SHARE}}

    def detail(self, recipe_id: str, comp: Composition, allowed: set[str] | None = None) -> dict | None:
        r = self.recipes.get(recipe_id)
        if r is None:
            return None
        public = {k: v for k, v in r.items() if not k.startswith("_") and k not in ("photo_file", "weighed")}
        public["main_ingredients"] = main_ingredients(r)
        public["photo"] = None if r["photo"] is None else {**r["photo"], "url": f"/recipe-images/{r['photo']['file']}"}
        nutrition = self.estimates.get(recipe_id) or {"available": False, "reasons": ["Estimates have not been worked out."]}
        return {**public, "quality": r["_quality"], "highlights": self.highlights(recipe_id), "nutrition": nutrition, "per_serving": self.per_serving(recipe_id), "evidence": self.evidence(r, comp), "alternatives": self.alternatives(r, allowed=allowed),
                "keto": self.keto_detail(r), "wait_minutes": r["_wait"], "waits": r["_waits"], "variant": r.get("variant")}


TAG_QUERIES = {
    "Uses pulses or legumes": "pulses legumes lentils chickpeas protein fibre",
    "Uses whole grains": "whole grains fibre",
    "Uses leafy greens": "leafy greens spinach vegetables",
    "Uses vegetables": "vegetables dietary fibre",
    "Uses tofu, tempeh or paneer": "tofu soy paneer plant protein",
    "Uses nuts or seeds": "nuts seeds",
    "Uses fish": "fish omega-3 protein",
    "Uses eggs": "eggs protein",
    "Uses chicken": "poultry chicken protein",
}


def rag_notes_for(corpus, detail: dict) -> list[dict]:
    """Retrieve grounded, citable RAG passages matching the recipe's food groups/highlights."""
    queries = [(tag, TAG_QUERIES[tag]) for tag in detail.get("ingredient_tags", []) if tag in TAG_QUERIES]
    if "High fibre" in detail.get("highlights", []):
        queries.append(("High fibre", "dietary fibre benefits"))
    if "High protein" in detail.get("highlights", []):
        queries.append(("High protein", "protein plant-based"))
    seen_chunks: set[str] = set()
    notes: list[dict] = []
    for label, q in queries[:3]:
        hits = retrieve(corpus, q, limit=2)
        for chunk in hits:
            cid = chunk["chunk_id"]
            if cid in seen_chunks:
                continue
            seen_chunks.add(cid)
            notes.append({
                "topic": label,
                "quote": chunk["original_text"],
                "source": corpus.sources[chunk["source_id"]],
                "page_number": chunk.get("page_number"),
                "section_heading": chunk.get("section_heading"),
            })
            break
    return notes[:3]
