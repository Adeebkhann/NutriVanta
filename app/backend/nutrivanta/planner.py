"""One day of meals chosen from the recipe library.

Stateless and deterministic: the same request gives the same plan. Every request re-checks every dish against
the person's restrictions, so a preference change or a swap can never leave a dish in place that breaks one.
Nothing here adds up a day's nutrition, prescribes a diet or calls a dish safe for an allergy.
"""
from __future__ import annotations

import hashlib
import unicodedata
import re
from functools import lru_cache

from .portions import portion_ingredients
from .composition import stem, tokens
from .library import RecipeLibrary, everyday_meal, total_with_waiting
from .regions import SOUTH_INDIAN, ZONES, south_by_name, zone_labels
from .quality import KETO_SHARE, LEVELS, fits

SLOTS = ("breakfast", "lunch", "snack", "dinner")
LABELS = {"breakfast": "Breakfast", "lunch": "Lunch", "snack": "Snack", "dinner": "Dinner"}
TIMES = {"breakfast": "08:00", "lunch": "13:00", "snack": "17:00", "dinner": "20:00"}
SLOT_MEALS = {
    "breakfast": {"Breakfast"},
    "lunch": {"Main dish", "Soup", "Salad", "Lunch"},
    "snack": {"Snack", "Salad"},
    "dinner": {"Main dish", "Soup", "Salad", "Dinner"},
}
NOT_A_MEAL = {"Dessert", "Drink", "Sauce or dip"}
# A recipe that waits this long (soaking, marinating, setting) has to be started well ahead.
MAKE_AHEAD = 240
# Recipes the source files under a meal that are really a component of one.
COMPONENT = re.compile(r"\b(?:marinade|dressing|chutney|sauce|paste|stock|broth|seasoning|spread|mix|masala powder|"
                       r"homemade paneer|hard tack)\b", re.I)
# The source's own description calling it something eaten with a dish rather than as one.
ACCOMPANIMENT = re.compile(r"\bas an? (?:condiment|dip|relish)\b|\bis an? (?:(?!dish\b|of\b|in\b|with\b|and\b)[\w-]+ ){0,4}"
                           r"(?:sauce|condiment|dip|relish|spread)\b", re.I)
# A serving estimated below this is not offered as lunch or dinner on its own.
LIGHTEST_MEAL_KCAL = 150
# Ready-made or open-ended ingredients, whose contents an exclusion cannot be checked against.
UNSTATED = re.compile(
    r"\b(?:of (?:your |one's )?(?:own )?(?:choice|choosing|liking|preference)|your (?:choice|favou?rite)|assorted|"
    r"mixed (?:spices|nuts|herbs|vegetables|fruits?)|ketchup|mayonnaise|sausages?|burgers?|pickles?|chutney|spread|"
    r"biscuits?|cookies?|crackers?|cake|tortillas?|wraps?|store[- ]bought|ready[- ]made|prepared|"
    r"(?:sambar|sambhar|rasam|chaat|garam|pav bhaji|tikka|chana|chole|biryani|five[- ]spice|jerk|taco|cajun|creole) "
    r"(?:powder|masala|seasoning|paste|blend|spice)|hummus|salsa|harissa|berbere|za'?atar|ras el hanout|sofrito|guacamole|"
    # American "chili powder" is often a blend with garlic and other spices.
    r"(?<!red )(?<!kashmiri )chili powder)\b", re.I)

# Names that mean the same food, or belong to a group a person may leave out.
GROUPS = [
    ("onion", "onions", "shallot", "scallion", "pyaz"),
    ("garlic", "lehsun"),
    ("ginger", "adrak"),
    ("chilli", "chili", "chile", "chillies", "cayenne", "jalapeno", "serrano", "chipotle", "poblano", "paprika", "mirch"),
    ("capsicum", "bell pepper", "sweet pepper", "green pepper", "red pepper", "yellow pepper", "shimla mirch"),
    ("potato", "aloo"),
    ("tomato", "tamatar"),
    ("eggplant", "aubergine", "brinjal", "baingan"),
    ("okra", "bhindi", "ladyfinger", "lady finger"),
    ("coriander", "cilantro", "dhania"),
    ("coconut", "nariyal", "copra"),
    ("mushroom",),
    ("yogurt", "yoghurt", "curd", "dahi"),
    ("chickpea", "chana", "chole", "garbanzo", "besan", "gram flour"),
    ("sesame", "til", "tahini", "gingelly", "gingely"),
    ("peanut", "groundnut", "mungfali", "moongphali"),
    ("soy", "soya", "soybean", "tofu", "tempeh", "edamame", "miso"),
    ("mustard", "sarson"),
    ("cauliflower", "gobi"),
    ("spinach", "palak"),
]
DAIRY_WORDS = ("milk", "butter", "ghee", "cream", "cheese", "paneer", "yogurt", "yoghurt", "curd", "dahi", "whey",
               "buttermilk", "khoa", "khoya", "malai", "casein", "parmesan", "mozzarella", "feta", "ricotta", "mascarpone", "cheddar",
               "kefir", "custard")
NUT_WORDS = ("nut", "almond", "badam", "cashew", "kaju", "walnut", "akhrot", "pistachio", "pista", "pecan", "hazelnut",
             "macadamia", "peanut", "groundnut")
GLUTEN_WORDS = ("wheat", "atta", "maida", "semolina", "rava", "sooji", "suji", "barley", "rye", "bulgur", "couscous",
                "seitan", "asafoetida", "hing")
# A word for a whole group: its names, plus the library's own ingredient-name labels.
CATEGORIES = {
    "dairy": (DAIRY_WORDS, {"milk"}), "milk": (DAIRY_WORDS, {"milk"}),
    "nut": (NUT_WORDS, {"tree nuts", "peanut"}), "tree nut": (NUT_WORDS, {"tree nuts", "peanut"}),
    "gluten": (GLUTEN_WORDS, {"gluten"}), "wheat": (GLUTEN_WORDS, {"gluten"}),
    "soy": (GROUPS[16], {"soy"}), "soya": (GROUPS[16], {"soy"}),
    "peanut": (GROUPS[15], {"peanut"}), "sesame": (GROUPS[14], {"sesame"}), "mustard": (GROUPS[17], {"mustard"}),
}
MEAT = {"chicken", "other poultry", "red meat", "other animal product"}
# A word for animal foods: the kinds the recipe build found in a recipe's own text.
ANIMAL_CATEGORIES = {
    "meat": MEAT, "non veg": MEAT | {"fish", "seafood"}, "red meat": {"red meat"}, "poultry": {"chicken", "other poultry"},
    "fish": {"fish"}, "seafood": {"seafood"}, "shellfish": {"seafood"}, "shell fish": {"seafood"}, "egg": {"egg"},
}
ANIMAL_KEYS = {frozenset(stem(t) for t in tokens(name)): kinds for name, kinds in ANIMAL_CATEGORIES.items()}
# Plant foods that carry a dairy word.
PLANT = re.compile(r"\b(?:coconut|soy|soya|almond|oat|rice|cashew|peanut|cocoa|apple|nut) (?:milk|cream|butter)\b|"
                   r"\bcream of tartar\b|\bbutter (?:beans?|lettuce)\b|\bbutternut\b", re.I)


def phrase(text: str) -> frozenset[str]:
    # "jalapeño" must read as "jalapeno": the tokenizer splits on the ñ, which let a chilli exclusion miss it.
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return frozenset("chilli" if w in ("chilly", "chile", "chili") else w for w in (stem(t) for t in tokens(text)))


KNOWN = {phrase(name): group for group in GROUPS for name in group}


def parse_terms(text: str) -> list[str]:
    """The foods in a comma-separated box. 'onion garlic' is read as two foods."""
    out: list[str] = []
    for part in re.split(r"[,;\n/]|\band\b|&", text.lower()):
        part = re.sub(r"^\s*(?:no|without)\s+", "", part).strip(" .")
        words = part.split()
        if len(words) > 1 and phrase(part) not in KNOWN and all(phrase(w) in KNOWN or " ".join(sorted(phrase(w))) in CATEGORIES for w in words):
            out.extend(words)
        elif part and phrase(part):
            out.append(part)
    return list(dict.fromkeys(out))


def duration(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return " ".join(filter(None, [hours and f"{hours} h", rest and f"{rest} min"]))


class Food:
    """One typed food, with every way the library might name it."""

    def __init__(self, text: str):
        self.text = text
        key = " ".join(sorted(phrase(text)))
        words, self.allergens = CATEGORIES.get(key, CATEGORIES.get(" ".join(stem(t) for t in tokens(text)), (None, set())))
        self.dairy = self.allergens == {"milk"}
        self.animal = ANIMAL_KEYS.get(frozenset(stem(t) for t in tokens(text)), set())
        names = words or KNOWN.get(phrase(text), (text,))
        self.phrases = {phrase(n) for n in (text, *names)}
        self.hits: dict[str, bool] = {}  # per recipe, for the length of one request

    def in_line(self, words: frozenset[str]) -> bool:
        return any(p <= words for p in self.phrases)


# How a day's energy is shared between meals, renormalised over the meals eaten. A convention, not a requirement.
MEAL_SHARE = {"breakfast": 0.25, "lunch": 0.35, "snack": 0.10, "dinner": 0.30}
PORTIONS = (0.5, 1.0, 1.5, 2.0)
# The library's labels for Indian cooking. A profile that prefers any of them is not given other cuisines to fill a slot.
INDIAN = SOUTH_INDIAN | {"Indian", "North Indian", "Punjabi", "Bengali", "Gujarati", "Rajasthani", "Maharashtrian", "Goan", "Kashmiri"}
# A day within this share of the estimate is called close to it. This app's choice, not a nutritional tolerance.
CLOSE = 0.10


def compare(totals: dict, target: list[int]) -> dict:
    """What the counted meals say against the estimate. A day with a meal not counted cannot be called met or short."""
    low, high = target
    energy = totals["energy"]
    if energy is None:
        return {"status": "unknown", "difference": None, "target": target}
    if totals["counted"] and energy > high * (1 + CLOSE):
        status = "above"
    elif totals["counted"] < totals["meals"]:
        status = "unknown"
    elif energy < low * (1 - CLOSE):
        status = "below"
    else:
        status = "close"
    return {"status": status, "difference": energy - round((low + high) / 2), "target": target}


@lru_cache(maxsize=None)
def _family_name(title: str) -> str:
    name = re.sub(r"\([^)]*\)", " ", title)
    return re.sub(r"\b[IVX]+\b", " ", name).strip().lower()


class Planner:
    def __init__(self, library: RecipeLibrary):
        self.library = library
        self._static: dict[str, tuple] = {}
        self._pools: dict[str, list[str]] = {}
        self.labels = sorted({c for r in library.recipes.values() for c in r["cuisines"]})
        self.lines: dict[str, list[frozenset[str]]] = {}
        self.plant_free: dict[str, list[frozenset[str]]] = {}
        self.unstated: dict[str, list[str]] = {}
        for rid, r in library.recipes.items():
            texts = [r["title"], *(i.get("text") or i.get("group") or "" for i in r["ingredients"]), *r["steps"]]
            self.lines[rid] = [phrase(t) for t in texts]
            self.plant_free[rid] = [phrase(PLANT.sub(" ", t)) for t in texts]
            found = list(r["unknown_contents"]) + [m.group(0).lower() for m in UNSTATED.finditer(" . ".join(r["_lines"]))]
            self.unstated[rid] = list(dict.fromkeys(found))

    # ---- restrictions -------------------------------------------------------

    def names(self, rid: str, food: Food) -> bool:
        if rid not in food.hits:
            r = self.library.recipes[rid]
            food.hits[rid] = bool(food.allergens & set(r["allergens"]) or food.animal & set(r.get("animal", []))) or any(
                food.in_line(words) for words in (self.plant_free if food.dairy else self.lines)[rid])
        return food.hits[rid]

    def restrictions(self, rid: str, diet: str, eggs: bool, exclusions: list[str]) -> list[str]:
        """Why a person's saved restrictions rule this recipe out, whatever meal it is."""
        r = self.library.recipes[rid]
        out = [] if fits(r, diet, eggs) else ["it is outside your food pattern"]
        excluded = [Food(t) for t in exclusions]
        out += [f"it names or may contain {f.text}" for f in excluded if self.names(rid, f)]
        if excluded and self.unconfirmed(r):
            out.append(f"the contents of {', '.join(self.unconfirmed(r)[:3])} are not known, so it cannot be checked")
        return out

    def allowed(self, diet: str, eggs: bool, exclusions: list[str]) -> set[str]:
        """Every recipe that a person's saved food pattern and exclusions leave in. The same test as `restrictions`."""
        excluded = [Food(t) for t in exclusions]
        return {rid for rid, r in self.library.recipes.items()
                if fits(r, diet, eggs) and not any(self.names(rid, f) for f in excluded)
                and not (excluded and self.unconfirmed(r))}

    def usable(self, r: dict) -> bool:
        return len(r["_lines"]) >= 2 and bool(r["steps"]) and "ingredient quantities" not in r["missing"]

    def unconfirmed(self, r: dict) -> list[str]:
        return self.unstated[r["id"]]

    def course_ok(self, rid: str, slot: str) -> bool:
        """The source lists it for this meal. A cooked dish whose source states no meal type at all (Matar Paneer, Pohe) may
        still be a lunch or dinner, but only if it passes the everyday-food rule; it is labelled as such in the plan."""
        meals = set(self.library.recipes[rid]["meals"])
        if meals & SLOT_MEALS[slot]:
            return True
        return not meals and slot in ("lunch", "dinner") and self.static(rid)[3]

    def static(self, rid: str) -> tuple[bool, bool, bool, bool]:
        """Facts about a recipe alone (complete, not a meal, an accompaniment, passes the everyday rule), found once:
        they were the slow part of planning a week."""
        found = self._static.get(rid)
        if found is None:
            r = self.library.recipes[rid]
            found = self._static[rid] = (self.usable(r), bool(set(r["meals"]) & NOT_A_MEAL or COMPONENT.search(r["title"])),
                                         bool(ACCOMPANIMENT.search(r.get("description") or "")), everyday_meal({**r, "meals": ["Main dish"]}))
        return found

    def blockers(self, rid: str, slot: str, prefs: dict) -> list[str]:
        """Why this recipe cannot be this meal. Empty means it can."""
        r = self.library.recipes[rid]
        meals = set(r["meals"])
        out = []
        usable, not_meal, accompaniment, everyday_ok = self.static(rid)
        if not usable:
            out.append("its record is incomplete (amounts or method are missing)")
        if not self.course_ok(rid, slot) or not_meal:
            out.append(f"the source does not list it as a {LABELS[slot].lower()} dish")
        if accompaniment:
            out.append("the source describes it as a sauce or accompaniment")
        serving = self.library.per_serving(rid)
        if slot in ("lunch", "dinner") and serving and serving["basis"] == "serving" and serving["energy"] is not None \
                and serving["energy"] < LIGHTEST_MEAL_KCAL:
            out.append(f"a serving is estimated at under {LIGHTEST_MEAL_KCAL} kcal, too little for a {LABELS[slot].lower()} by itself")
        if not fits(r, prefs["diet"], prefs["eggs"]):
            out.append("it is not vegan by ingredient names" if prefs["diet"] == "vegan" else
                       "it contains egg" if r.get("animal") == ["egg"] else "it is not vegetarian")
        if prefs["cuisines"] and not set(prefs["cuisines"]) & set(r["cuisines"]):
            out.append("it is not one of your cuisines")
        barred = set(prefs.get("excluded_cuisines") or ()) & set(r["cuisines"])
        if barred:
            out.append(f"it is labelled {', '.join(sorted(barred))}, a cuisine you excluded")
        elif "South Indian" in (prefs.get("excluded_cuisines") or ()) and south_by_name(r):
            out.append("its name marks it as a South Indian dish (its source label is only “Indian”), a cuisine you excluded")
        if prefs["max_minutes"]:
            if not r["total_minutes"]:
                out.append("it states no cooking time")
            elif total_with_waiting(r) > prefs["max_minutes"]:
                out.append(f"with any soaking or resting, it takes longer than {prefs['max_minutes']} minutes")
        if r["_wait"] >= MAKE_AHEAD and not prefs["make_ahead"]:
            out.append("it has to be started hours ahead")
        if prefs["keto"]:
            e = self.library.estimates.get(rid)
            share = e["carbs"]["energy_share"] if e and e["available"] else None
            if r["_keto"] != "compatible" and not (r["_keto"] == "candidate" and share is not None and share <= KETO_SHARE):
                out.append("it is not within the keto carbohydrate limit (<= 10% of energy) by this app's calculation")
        # A snack is not one of the everyday meal kinds, so only the food rules apply here.
        if prefs["everyday"] and not everyday_ok:
            out.append("it does not pass the everyday-meals rule")
        if prefs["everyday"] and r["_quality"]["level"] == "occasional":
            out.append("it is classed as an occasional choice")
        for food in prefs["excluded"]:
            if self.names(rid, food):
                out.append(f"it names or may contain {food.text}")
        if prefs["excluded"] and self.unconfirmed(r):
            out.append(f"the contents of {', '.join(self.unconfirmed(r)[:3])} are not known, so your exclusions cannot be checked")
        return out

    # ---- choosing -------------------------------------------------------------

    @staticmethod
    def family(r: dict) -> str:
        """'Sambar I' and 'Sambar II (Kerala style)' are the same dish for repetition."""
        return _family_name(r["title"])

    def overlap(self, a: dict, b: dict) -> float:
        union = a["_main"] | b["_main"]
        return len(a["_main"] & b["_main"]) / len(union) if union else 0.0

    def score(self, rid: str, slot: str, prefs: dict, chosen: list[dict]) -> float:
        r = self.library.recipes[rid]
        value = 3.0 * sum(self.names(rid, f) for f in prefs["likes"] + prefs["favourites"])
        value += 10.0 * (rid in prefs["favourite_ids"]) + 8.5 * bool(set(prefs["preferred_cuisines"]) & set(r["cuisines"]))
        value += 2.0 * sum(self.names(rid, f) for f in prefs["have"])
        value += {"everyday": 1.5, "considerations": 0.5}.get(r["_quality"]["level"], 0.0)
        # A person who chose meat or fish gets one such dish among lunch and dinner where one fits.
        # India-first: with no cuisine preference (or an Indian one), Indian everyday dishes stay ahead even with a target.
        india_first = not prefs["preferred_cuisines"] or bool(set(prefs["preferred_cuisines"]) & INDIAN)
        value += 8.0 * (india_first and bool(INDIAN & set(r["cuisines"])))
        value += 7.5 * (prefs["diet"] == "non-vegetarian" and bool(r.get("animal")) and slot in ("lunch", "dinner")
                        and not any(o.get("animal") for o in chosen))
        # With an energy estimate to aim at, a dish whose serving can be counted is worth more than one that cannot.
        if prefs.get("target"):
            serving = self.library.per_serving(rid)
            value += 6.0 * bool(serving and serving["basis"] == "serving")
            value += 2.0 * (self.library.nutrition_status(rid) == "lower_bound")
        value += 1.0 * bool(r["photo"]) + 0.25 * bool(r["total_minutes"]) + 0.25 * bool(r["servings"])
        # Lunch and dinner lean to main dishes, the snack to recipes the source calls a snack.
        value += 0.75 * ({"lunch": "Main dish", "dinner": "Main dish", "snack": "Snack"}.get(slot) in r["meals"])
        value -= 6.0 * max((self.overlap(r, other) for other in chosen), default=0.0)
        return value

    def pool(self, slot: str) -> list[str]:
        """Recipes that can ever be this meal, whatever the person's choices: complete, listed for the slot, not an accompaniment.
        The same three tests `blockers` always applies, found once so a week is not planned from the whole library."""
        found = self._pools.get(slot)
        if found is None:
            found = []
            for rid, r in self.library.recipes.items():
                usable, not_meal, accompaniment, _ = self.static(rid)
                if usable and not not_meal and not accompaniment and self.course_ok(rid, slot):
                    found.append(rid)
            self._pools[slot] = found
        return found

    def ranked(self, slot: str, prefs: dict, chosen: list[dict], shown: set[str]) -> list[str]:
        """Allowed recipes, best first: disliked foods last, unseen before shown, never one already in the day."""
        used = {self.family(r) for r in chosen}
        scored = []
        india_first = not prefs["preferred_cuisines"] or bool(set(prefs["preferred_cuisines"]) & INDIAN)
        for rid in self.pool(slot):
            r = self.library.recipes[rid]
            if self.family(r) in used or self.blockers(rid, slot, prefs):
                continue
            tie = hashlib.sha256(f"{prefs['variation']}:{slot}:{rid}".encode()).hexdigest()
            disliked = any(self.names(rid, f) for f in prefs["dislikes"])
            times = shown.get(self.family(r), 0) if isinstance(shown, dict) else int(rid in shown)
            # Dishes already used this week come last; then dishes from the earlier drafts the person asked to replace; then the
            # score, in steps of 2 so that near-equal dishes are ordered by the draft number (variation) instead of always the same way.
            earlier = (prefs.get("avoid") or {}).get(self.family(r), 0)
            # Indian-first: a dish with an Indian label is chosen before any other, so asking for a new draft varies the Indian
            # dishes first and only turns to other cuisines when the Indian ones that fit are used up.
            foreign = india_first and not (INDIAN & set(r["cuisines"]))
            scored.append((disliked, foreign, times, earlier, -round(self.score(rid, slot, prefs, chosen) / 2), tie, rid))
        return [x[-1] for x in sorted(scored)]

    def why_empty(self, slot: str, prefs: dict) -> str:
        """Which restriction, lifted alone, would let something through."""
        lifts = {
            "your cuisine choice": {"cuisines": []}, "the cooking-time limit": {"max_minutes": 0},
            "the everyday-meals rule": {"everyday": False}, "your left-out ingredients": {"excluded": []},
            "the keto setting": {"keto": False}, "whether dishes may be started hours ahead": {"make_ahead": True},
            "the food pattern": {"diet": "non-vegetarian", "eggs": True},
            "the calorie-target requirement": {"target": None},
        }
        active = {name: change for name, change in lifts.items()
                  if any(prefs[k] != v for k, v in change.items())}
        helpful = [name for name, change in active.items()
                   if any(not self.blockers(rid, slot, {**prefs, **change}) for rid in self.library.recipes)]
        text = f"No {LABELS[slot].lower()} recipe in the library fits all your choices."
        if helpful:
            return f"{text} Changing {' or '.join(helpful)} would give some."
        return f"{text} More than one choice would need to change."

    # ---- one dish in the plan -------------------------------------------------

    def reasons(self, rid: str, slot: str, prefs: dict) -> list[str]:
        r = self.library.recipes[rid]
        out = [f"The source lists it as: {', '.join(r['meals'])}." if r["meals"] else
               "The source states no meal type for it, so it is offered only as a lunch or dinner."]
        preferred = [c for c in prefs["preferred_cuisines"] if c in r["cuisines"]]
        if preferred:
            out.append(f"{', '.join(preferred)}, which you prefer.")
        matched = [c for c in prefs["cuisines"] if c in r["cuisines"] and c not in prefs["preferred_cuisines"]]
        if matched:
            out.append(f"{', '.join(matched)}, as you chose.")
        if rid in prefs["favourite_ids"]:
            out.append("You saved this dish as a favourite.")
        disliked = [f.text for f in prefs["dislikes"] if self.names(rid, f)]
        if disliked:
            out.append(f"Names {', '.join(disliked)}, which you dislike: nothing without it ranked higher for this meal.")
        for label, key in (("is one of your favourites", "favourites"), ("you said you like", "likes"), ("you said you have", "have")):
            hits = [f.text for f in prefs[key] if self.names(rid, f)]
            if hits:
                out.append(f"Names {', '.join(hits)}, which {label}.")
        if r["_wait"]:
            out.append(f"Includes about {duration(r['_wait'])} of {' and '.join(r['_waits'])}.")
        if prefs["max_minutes"]:
            out.append(f"{duration(total_with_waiting(r))} in all, within your {prefs['max_minutes']} minutes.")
        if prefs["keto"]:
            if r["_keto"] == "compatible":
                out.append("Keto-compatible (<= 10% carbohydrate energy) by this app's calculation from stated weights. That is not advice to eat this way.")
            else:
                out.append("Within the keto carbohydrate limit (<= 10% of energy) by an estimate from cups, spoons or counts. That is not advice to eat this way.")
        if prefs["diet"] == "vegan":
            out.append("Vegan by its ingredient names.")
        elif not r.get("animal"):
            out.append("No meat, fish or egg word in its text.")
        elif prefs["diet"] == "vegetarian" and r.get("variant"):
            left = r["variant"]["leave_out"] + [f"the meat stock in “{x}” (use vegetable stock)" for x in r["variant"]["use_vegetable_stock"]]
            out.append(f"Suits your food pattern only if you leave out: {'; '.join(left)}.")
        quality = r["_quality"]
        out.append(f"{LEVELS[quality['level']]}: {' '.join(quality['reasons'])}")
        if self.library.highlights(rid):
            out.append(f"{' and '.join(self.library.highlights(rid))}, going by this app's estimate.")
        status = self.library.nutrition_status(rid)
        if status == "lower_bound":
            out.append("Nutrition is a lower bound: the amount of " + ", ".join(self.library.lower_bound(rid)["left_out"]).lower()
                       + " is not stated, so the figures are at least this and are not used to check your target.")
        elif status == "unknown":
            out.append("Nutrition cannot be worked out from its ingredient list, so it is not counted toward your target.")
        if r["source"]["name"] == "First-Party Keto Specification":
            out.append("An original NutriVanta specification with gram amounts. It has not been cooked and tasted in a kitchen; "
                       "its nutrition is a calculation, not a lab result.")
        if prefs["excluded"]:
            out.append(f"Does not name {', '.join(f.text for f in prefs['excluded'])} in its title, ingredients or method.")
        if prefs["everyday"]:
            out.append("Passes the everyday-meals rule (vegetables, pulses, whole grains, egg, chicken or fish; no listed "
                       "sweetener or deep-frying).")
        return out

    def missing(self, rid: str) -> list[str]:
        r = self.library.recipes[rid]
        out = list(r["missing"])
        if not r["photo"]:
            out.append("photo")
        if not self.library.per_serving(rid):
            out.append("nutrition estimate")
        return out

    def portion(self, rid: str, wanted: float | None, servings: float | None = None) -> dict | None:
        """Servings of this recipe nearest the meal's share of the day (or the servings asked for), with their estimates."""
        e = self.library.estimates.get(rid)
        if not e or not e["available"] or e["basis"] != "serving" or not e["per_serving"][0]:
            return None
        if servings is None:
            servings = min(PORTIONS, key=lambda n: abs(n * e["per_serving"][0] - (wanted or 0)))
        values = dict(zip(("energy", "protein", "carbohydrate", "fat", "fibre"), e["per_serving"]))
        return {"servings": servings,
                "ingredients": portion_ingredients(self.library.recipes[rid]["_lines"], e["rows"], servings / e["servings"]),
                "not_known": e["uncounted_food"] + (["salt"] if e["salt_unknown"] else []), "grams": round(e["portion_grams"] * servings) if e.get("portion_grams") else None,
                "recipe_servings": e["servings"],
                **{k: None if v is None else round(v * servings, 1) for k, v in values.items()}}

    @staticmethod
    def start_by(at: str, minutes: int | None) -> str | None:
        if not minutes:
            return None
        hours, mins = map(int, at.split(":"))
        days, total = divmod(hours * 60 + mins - minutes, 24 * 60)
        when = f"{total // 60:02d}:{total % 60:02d}"
        return when if days == 0 else f"{when} the day before" if days == -1 else f"{when}, {-days} days before"

    # ---- the day ----------------------------------------------------------------

    def totals(self, meals: list[dict], keto: bool = False) -> dict:
        """Day totals over the meals with a portion estimate. A missing figure leaves its total unknown, never zero."""
        counted = [m["portion"] for m in meals if m["portion"]]
        totals = {"counted": len(counted), "meals": len(meals)}
        for key in ("energy", "protein", "carbohydrate", "fat", "fibre"):
            values = [p[key] for p in counted]
            # A figure missing for any counted meal leaves that total unknown; it is never taken as zero.
            totals[key] = None if any(v is None for v in values) else round(sum(values))
        if keto:
            carb_share = round(totals["carbohydrate"] * 4 / totals["energy"], 3) if totals["energy"] and totals["carbohydrate"] is not None else None
            complete = totals["counted"] == totals["meals"] and totals["meals"] > 0 and all(m["recipe"] is not None for m in meals)
            all_weighed = bool(counted) and all(self.library.estimates[m["recipe"]["id"]]["weighed"] for m in meals if m["recipe"])
            kstatus = ("complete_ketogenic" if complete and all_weighed and carb_share is not None and carb_share <= KETO_SHARE
                       else "candidate_plan" if carb_share is not None and carb_share <= KETO_SHARE
                       else "exceeds_keto" if carb_share is not None else "unknown")
            totals["keto"] = {"status": kstatus, "carb_share": carb_share, "carbohydrate_g": totals["carbohydrate"],
                              "complete": complete, "all_weighed": all_weighed}
        return totals

    PREF_KEYS = ("diet", "eggs", "cuisines", "excluded", "likes", "have", "max_minutes", "everyday", "keto", "make_ahead", "target",
                 "dislikes", "favourites", "favourite_ids", "preferred_cuisines", "excluded_cuisines", "regions")

    def eligible_counts(self, arguments: dict) -> dict[str, dict]:
        """Per meal: how many dishes can be it under these choices, and how many of them have a complete per-serving estimate."""
        prefs = self.preferences(**{k: v for k, v in arguments.items() if k in self.PREF_KEYS})
        out = {}
        for slot in SLOTS:
            ok = [rid for rid in self.pool(slot) if not self.blockers(rid, slot, prefs)]
            out[slot] = {"eligible": len(ok), "complete": sum(self.library.nutrition_status(r) == "complete" for r in ok),
                         "lower_bound": sum(self.library.nutrition_status(r) == "lower_bound" for r in ok)}
        return out

    def week(self, days: int = 7, variation: int = 0, avoid: dict[str, int] | None = None, **arguments) -> list[dict]:
        """A day at a time, preferring the dishes used least so far. A small pool repeats rather than being widened."""
        for key in ("keep", "swap", "to", "shown"):
            arguments.pop(key, None)
        used: dict[str, int] = {}
        out = []
        for day in range(days):
            result = self.plan(**arguments, variation=variation + day, shown=used, avoid=avoid)
            out.append(result)
            for meal in result["meals"]:
                if meal["recipe"]:
                    family = self.family(self.library.recipes[meal["recipe"]["id"]])
                    used[family] = used.get(family, 0) + 1
        return out

    def region_labels(self, regions: list[str] | None) -> dict[str, str | None]:
        """Each region the person named, matched only to a label the library really uses ("North" to "North Indian").
        None means no recipe carries that label: nothing is guessed."""
        known = {c.lower(): c for c in self.labels}
        out = {}
        for name in regions or []:
            key = " ".join(name.lower().split())
            out[name] = known.get(key) or known.get(f"{key} indian")
        return out

    def region_matches(self, regions: list[str] | None) -> dict[str, list[str]]:
        """Every library label each named region stands for: a zone ("West") covers the labels in it. Empty means no recipe
        carries one (Bhopali, Malwa and Central India today): nothing is guessed."""
        exact, labels = self.region_labels(regions), set(self.labels)
        return {name: sorted({exact[name]} - {None} | zone_labels(name, labels)) for name in regions or []}

    def expand_excluded(self, labels: list[str] | None) -> set[str]:
        """Excluding "South Indian" also excludes the library's labels for the southern states, so nothing slips through."""
        out = set(labels or [])
        if "South Indian" in out:
            out |= SOUTH_INDIAN
        return out

    def preferences(self, *, diet="vegetarian", eggs=False, cuisines=None, excluded="", likes="", have="", max_minutes=0,
                    everyday=True, variation=0, keto=False, make_ahead=False, target=None, dislikes=None, favourites=None,
                    favourite_ids=None, preferred_cuisines=None, excluded_cuisines=None, regions=None) -> dict:
        matched = [label for labels in self.region_matches(regions).values() for label in labels]
        preferred_cuisines = list(dict.fromkeys([*(preferred_cuisines or []), *matched]))
        barred = self.expand_excluded(excluded_cuisines)
        preferred_cuisines = [c for c in preferred_cuisines if c not in barred]
        prefs = {"diet": diet, "eggs": eggs and diet != "vegan", "cuisines": cuisines or [], "excluded": [Food(t) for t in parse_terms(excluded)],
                 "likes": [Food(t) for t in parse_terms(likes)], "have": [Food(t) for t in parse_terms(have)],
                 # A keto day is defined by its own rule; the core-foods rule would rule most of it out.
                 "max_minutes": max_minutes, "everyday": everyday and not keto, "variation": variation,
                 "keto": keto, "make_ahead": make_ahead, "target": target, "excluded_cuisines": barred,
                 "dislikes": [Food(t) for t in dislikes or []], "favourites": [Food(t) for t in favourites or []],
                 "favourite_ids": set(favourite_ids or []), "preferred_cuisines": preferred_cuisines}
        preferred = set(preferred_cuisines)
        if not prefs["cuisines"] and preferred & INDIAN:
            prefs["cuisines"] = sorted((preferred | INDIAN) - barred)
        return prefs

    def plan(self, diet: str = "vegetarian", cuisines: list[str] | None = None, excluded: str = "", likes: str = "",
             have: str = "", max_minutes: int = 0, everyday: bool = True, times: dict[str, str] | None = None,
             keep: dict[str, str] | None = None, swap: str | None = None, to: str | None = None,
             shown: list[str] | None = None, variation: int = 0, slots: list[str] | None = None,
             dislikes: list[str] | None = None, favourites: list[str] | None = None,
             favourite_ids: list[str] | None = None, preferred_cuisines: list[str] | None = None,
             eggs: bool = False, keto: bool = False, make_ahead: bool = False, target: float | None = None,
             excluded_cuisines: list[str] | None = None, regions: list[str] | None = None, avoid: dict[str, int] | None = None) -> dict:
        eaten = [s for s in SLOTS if slots is None or s in slots]
        prefs = self.preferences(diet=diet, eggs=eggs, cuisines=cuisines, excluded=excluded, likes=likes, have=have,
                                 max_minutes=max_minutes, everyday=everyday, variation=variation, keto=keto, make_ahead=make_ahead,
                                 target=target, dislikes=dislikes, favourites=favourites, favourite_ids=favourite_ids,
                                 preferred_cuisines=preferred_cuisines, excluded_cuisines=excluded_cuisines, regions=regions)
        prefs["avoid"] = avoid or {}
        at = {**TIMES, **(times or {})}
        keep, recipes = keep or {}, self.library.recipes
        seen = shown if isinstance(shown, dict) else set(shown or [])
        picks: dict[str, str] = {}
        notes: dict[str, str] = {}

        # First settle the dishes that stay, so that new ones are chosen around them.
        for slot in eaten:
            rid = keep.get(slot)
            if not rid or slot == swap:
                continue
            why = self.blockers(rid, slot, prefs) if rid in recipes else ["it is no longer in the library"]
            if not why and self.family(recipes[rid]) in {self.family(recipes[p]) for p in picks.values()}:
                why = ["it is already in this day"]
            if why:
                title = recipes[rid]["title"] if rid in recipes else "The previous dish"
                notes[slot] = f"{title} was removed: {'; '.join(why)}."
            else:
                picks[slot] = rid

        swap = swap if swap in eaten else None
        order = ([swap] if swap else []) + [s for s in eaten if s != swap]
        for slot in order:
            if slot in picks:
                continue
            chosen = [recipes[p] for p in picks.values()]
            old = keep.get(slot) if slot == swap else None
            found = self.ranked(slot, prefs, chosen, seen | {old} if old else seen)
            if slot == swap and to:
                if to in found:
                    picks[slot] = to
                    continue
                why = self.blockers(to, slot, prefs) if to in recipes else ["it is not in the library"]
                notes[slot] = f"That dish can't be used: {'; '.join(why) or 'it is already in this day'}."
                found = [old] if old in found else found
            elif old:
                others = [rid for rid in found if rid != old]
                if others:
                    found = others
                    if others[0] in seen:
                        notes[slot] = "Every other dish that fits has been shown, so this one is a repeat."
                elif old in found:
                    notes[slot] = "No other recipe fits your choices, so this one stays."
                else:
                    why = self.blockers(old, slot, prefs) if old in recipes else []
                    if why:
                        notes[slot] = f"{recipes[old]['title']} was removed: {'; '.join(why)}."
            if found:
                picks[slot] = found[0]

        meals = []
        for slot in sorted(eaten, key=lambda s: (at[s], SLOTS.index(s))):
            rid = picks.get(slot)
            meal = {"slot": slot, "label": LABELS[slot], "time": at[slot], "recipe": None, "reasons": [], "missing": [],
                    "alternatives": [], "start_by": None, "note": notes.get(slot), "portion": None, "nutrition": None}
            if rid is None:
                meal["note"] = " ".join(filter(None, [notes.get(slot), self.why_empty(slot, prefs)]))
            else:
                others = [recipes[p] for s, p in picks.items() if s != slot]
                alternatives = [a for a in self.ranked(slot, prefs, others, seen) if a != rid][:3]
                meal["nutrition"] = self.library.nutrition_status(rid)
                meal.update(recipe=self.library.card(recipes[rid]), reasons=self.reasons(rid, slot, prefs),
                            missing=self.missing(rid), start_by=self.start_by(at[slot], total_with_waiting(recipes[rid])),
                            alternatives=[self.library.card(recipes[a]) for a in alternatives])
                if target:
                    meal["share_kcal"] = target * MEAL_SHARE[slot] / sum(MEAL_SHARE[s] for s in eaten)
                    meal["portion"] = self.portion(rid, meal["share_kcal"])
            meals.append(meal)

        exclusions = [{"food": f.text, "removed": sum(self.names(rid, f) for rid in recipes)} for f in prefs["excluded"]]
        unmatched = [f.text for key in ("likes", "have") for f in prefs[key]
                     if not any(self.names(rid, f) for rid in picks.values())]
        totals = self.totals(meals, keto) if target else None
        return {"day_totals": totals, "meals": meals, "exclusions": exclusions, "not_used": list(dict.fromkeys(unmatched))}
