"""Who a recipe is allowed for, how it is prepared, what its numbers show, and whether it fits a ketogenic definition.

The overall class rests on two kinds of evidence only: what the method and ingredient list state (deep-frying, processed
meat, a listed sweetener or alcohol) and nutrient amounts worked out from food records. A dish's name never decides it.
Where the amounts are not known, the class says so instead of guessing.
"""
from __future__ import annotations

import re

LEVELS = {
    "everyday": "Everyday suitable",
    "considerations": "Suitable with considerations",
    "occasional": "Occasional choice",
    "insufficient": "Insufficient information",
}
MEAL_KINDS = {"Lunch", "Dinner", "Breakfast", "Soup", "Salad", "Main dish", "Side dish"}
NOT_MEALS = {"Dessert", "Drink", "Sauce or dip"}
# Foods a meal can be built on. Red meat is deliberately not one of them.
STAPLES = {"Uses pulses or legumes", "Uses whole grains", "Uses leafy greens", "Uses tofu, tempeh or paneer",
           "Uses vegetables", "Uses eggs", "Uses chicken", "Uses fish", "Uses seafood"}
ADDED_SUGAR = re.compile(r"\b(?:sugar|syrup|jaggery|honey|molasses|condensed milk)\b", re.I)
DEEP_FRIED = re.compile(r"\bdeep[- ]?fr(?:y|ied|ying|ies)\b", re.I)
FRIED = re.compile(r"\b(?:fry|fried|frying)\b", re.I)

# "High" for one portion: UK Department of Health front-of-pack guidance (per portion above 100 g; the per-100 g
# figures are used for smaller portions). Grams; salt is sodium x 2.5.
HIGH_PORTION = {"fat": 21.0, "saturated fat": 6.0, "total sugars": 27.0, "salt": 1.8}
HIGH_PER_100G = {"fat": 17.5, "saturated fat": 5.0, "total sugars": 22.5, "salt": 1.5}
# The overall class counts these three, the nutrients public-health advice asks people to limit. High total fat is
# shown, but on its own (nuts, oily fish, avocado) it does not make a dish an occasional choice.
LIMIT = ("saturated fat", "total sugars", "salt")
THRESHOLD_SOURCE = {"name": "UK Department of Health, front-of-pack nutrition labelling guidance",
                    "url": "https://www.gov.uk/government/publications/nutrition-labelling"}

# Kelly, Unwin and Finucane (2020), adapting Feinman et al. (2015): share of energy from carbohydrate.
KETO_SHARE, LOW_CARB_SHARE = 0.10, 0.26
KETO_SOURCE = {"name": "Kelly, Unwin & Finucane (2020), Int J Environ Res Public Health 17:2557, adapting Feinman et al. (2015)",
               "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC7177487"}
KETO = {
    "compatible": "Keto-compatible (calculated from stated weights)",
    "candidate": "Low-carb candidate (estimate)",
}


def fits(r: dict, diet: str, eggs: bool) -> bool:
    """Whether a recipe belongs to a food pattern. `eggs` never widens a vegan choice. A recipe whose animal
    ingredients are all optional also belongs where its version without them does."""
    if diet == "vegan":
        return "Vegan" in r["diet"]
    versions = [set(r.get("animal", []))]
    if r.get("variant"):
        versions.append(set(r["variant"]["animal"]))
    return any(("egg" not in animal or eggs) and (diet == "non-vegetarian" or not animal - {"egg"}) for animal in versions)


def salt_grams(estimate: dict) -> float | None:
    sodium = estimate["per_serving"][9]
    return None if sodium is None else round(sodium * 2.5 / 1000, 1)


def high_amounts(estimate: dict) -> tuple[list[str], list[str]]:
    """Which of fat, saturated fat, total sugars and salt are high in one serving, and which are not known."""
    v = estimate["per_serving"]
    amounts = {"fat": v[3], "saturated fat": v[8], "total sugars": v[7], "salt": salt_grams(estimate)}
    limits = HIGH_PORTION if estimate["portion_grams"] > 100 else {
        k: per100 * estimate["portion_grams"] / 100 for k, per100 in HIGH_PER_100G.items()}
    high = [f"{k} {v_:g} g" for k, v_ in amounts.items() if v_ is not None and v_ > limits[k]]
    return high, [k for k, v_ in amounts.items() if v_ is None]


def preparation(r: dict) -> list[str]:
    """What the method and ingredient list say was done or added."""
    lines, steps = " . ".join(r["_lines"]), " . ".join(r["steps"])
    out = []
    if DEEP_FRIED.search(steps):
        out.append("Deep-fried")
    elif FRIED.search(steps):
        out.append("Fried in oil or fat")
    if r.get("processed_meat"):
        out.append("Lists processed meat")
    if ADDED_SUGAR.search(lines):
        out.append("Lists a sweetener")
    if r.get("contains_alcohol"):
        out.append("Lists alcohol")
    return out


def assess(r: dict, estimate: dict | None = None) -> dict:
    """{level, label, reasons, notes, preparation}. `r` carries `_lines`; `estimate` is the nutrition estimate."""
    facts = preparation(r)
    notes = []
    if "some ingredient quantities" in r["missing"]:
        notes.append("Some ingredient amounts are not given.")
    if re.search(r"\bsalt\b", " . ".join(r["_lines"]), re.I) and (not estimate or estimate.get("salt_unknown", True)):
        notes.append("Salt is added to taste or not measured, so the salt figure is not complete.")

    strong = [f"{f}." for f in facts if f in ("Deep-fried", "Lists processed meat")]
    mild = [f"{f}." for f in facts if f not in ("Deep-fried", "Lists processed meat")]
    if "red meat" in r.get("animal", []):
        mild.append("Uses red meat.")

    measured = bool(estimate and estimate["available"] and estimate["basis"] == "serving")
    high, unknown = high_amounts(estimate) if measured else ([], [])
    amounts = [f"High in one serving: {', '.join(high)}."] if high else []

    if "ingredient quantities" in r["missing"]:
        level, reasons = "insufficient", ["The source gives no ingredient amounts."] + strong
    elif strong or sum(h.startswith(LIMIT) for h in high) >= 2:
        level, reasons = "occasional", strong + amounts + mild
    elif not measured:
        why = ("the source does not say how many it serves" if estimate and estimate["available"]
               else "not every ingredient can be weighed and matched to a food record")
        level, reasons = "insufficient", [f"No nutrient amounts per serving, because {why}."] + mild
    elif high or mild:
        level, reasons = "considerations", amounts + mild
    elif unknown:
        level, reasons = "insufficient", [f"The food records do not report {', '.join(unknown)} for every ingredient."]
    else:
        level, reasons = "everyday", ["By this estimate, fat, saturated fat, total sugars and salt are each below the "
                                      "'high' level for one serving, and the method lists no deep-frying, processed meat, "
                                      "sweetener or alcohol."]
    return {"level": level, "label": LEVELS[level], "reasons": reasons, "notes": notes, "preparation": facts}


def keto(r: dict, estimate: dict | None) -> str | None:
    """'compatible', 'candidate' or None. Compatible needs a stated weight for every ingredient; an estimate from
    cups and spoons can only make a candidate."""
    if not estimate or not estimate["available"] or r.get("contains_alcohol"):
        return None
    # A stock or sauce read from a line could hold anything; a weighed ingredient names the record used.
    if r.get("unknown_contents") and not estimate["weighed"]:
        return None
    share = estimate["carbs"]["energy_share"]
    # A portion of a dish: the servings are known and it is something eaten as food, not a sauce, glaze or drink.
    meals = set(r["meals"])
    if share is None or estimate["basis"] != "serving" or not meals & (MEAL_KINDS | {"Snack"}) or meals & {"Drink", "Sauce or dip"}:
        return None
    # Something served alongside but not counted could be the bread or rice.
    if estimate["uncounted_food"]:
        return None
    if estimate["weighed"] and share <= KETO_SHARE:
        return "compatible"
    return "candidate" if share <= LOW_CARB_SHARE else None


def highlights(estimate: dict | None) -> list[str]:
    """High protein: 20% or more of the energy from protein. High fibre: 3 g or more per 100 kcal.
    Both are the EU nutrition-claim thresholds, applied to this app's own estimate, so they are estimates too."""
    if not estimate or not estimate["available"]:
        return []
    energy, protein, fibre = (estimate["per_serving"][i] for i in (0, 1, 4))
    if not energy or energy <= 0:
        return []
    out = []
    if protein is not None and protein * 4 / energy >= 0.2:
        out.append("High protein")
    if fibre is not None and fibre * 100 / energy >= 3:
        out.append("High fibre")
    return out


def _words(pattern: str) -> re.Pattern:
    return re.compile(rf"\b(?:{pattern})(?:e?s)?\b", re.I)


# Kept in step with INGREDIENT_TAGS in data/_scripts/build_recipe_library.py (a test compares them). The same words decide a
# recipe's tags there; first-party recipes get their tags here from their real ingredient names, never from a list written to pass a rule.
INGREDIENT_TAG_PATTERNS = {
    "Uses pulses or legumes": _words("lentil|dal|dhal|dahl|chickpea|chana|kidney bean|black bean|white bean|bean|mung|moong|rajma|pigeon pea|toor|urad|split pea|besan|gram flour|soybean"),
    "Uses tofu, tempeh or paneer": _words("tofu|tempeh|paneer|seitan"),
    "Uses whole grains": _words("whole[- ]wheat|whole[- ]grain|wholemeal|brown rice|oats?|oatmeal|quinoa|millet|ragi|jowar|bajra|barley|bulgur|buckwheat|wild rice"),
    "Uses leafy greens": _words("spinach|kale|chard|collard|amaranth leaves|fenugreek leaves|methi|palak|lettuce|cabbage|mustard greens"),
    "Uses nuts or seeds": _words("almond|cashew|walnut|pecan|pistachio|hazelnut|peanut|sesame|flax|chia|sunflower seed|pumpkin seed|poppy seed"),
    "Uses vegetables": _words("onion|tomato|potato|carrot|pea|pepper|capsicum|eggplant|aubergine|brinjal|cauliflower|broccoli|okra|zucchini|courgette|pumpkin|squash|mushroom|spinach|cabbage|beetroot|radish|cucumber|celery|leek|corn"),
    "Uses avocado": _words("avocado"),
    "Uses berries": _words("strawberr[a-z]*|blueberr[a-z]*|raspberr[a-z]*|blackberr[a-z]*|cranberr[a-z]*|mulberr[a-z]*|gooseberr[a-z]*"),
    "Uses olive oil": _words("olive oil"),
    "Uses fruit": _words("apple|banana|mango|orange|lemon juice|lime juice|strawberr[a-z]*|berr[a-z]*|pineapple|coconut|date|raisin|fig|apricot|peach|pear|plum|grape|papaya|guava|melon"),
}


def ingredient_tags(names: list[str]) -> list[str]:
    text = " . ".join(names)
    return [tag for tag, pattern in INGREDIENT_TAG_PATTERNS.items() if pattern.search(text)]
