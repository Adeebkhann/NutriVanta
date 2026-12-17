"""Deterministic food-composition engine. Every number comes from a stored dataset row; the language model never sees or writes one.

Datasets (licence-checked, see data/reports/licence_audit.md): USDA SR Legacy and Foundation (CC0), CoFID 2021 (OGL v3.0).
Values are per 100 g as published. Nothing is estimated, averaged across datasets or converted between datasets.
"""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "data" / "food" / "composition"

# What the question says -> nutrient key in the dataset.
NUTRIENT_WORDS = {
    "protein": "protein", "proteins": "protein", "iron": "iron", "calcium": "calcium", "fibre": "fibre", "fiber": "fibre",
    "dietary fibre": "fibre", "dietary fiber": "fibre", "carbs": "carbohydrate", "carbohydrate": "carbohydrate",
    "carbohydrates": "carbohydrate", "carbohydrate content": "carbohydrate", "fat": "fat", "fats": "fat", "calories": "energy",
    "calorie": "energy", "kcal": "energy", "energy": "energy", "sugar": "sugars", "sugars": "sugars", "sodium": "sodium",
    "salt": "sodium", "potassium": "potassium", "magnesium": "magnesium", "zinc": "zinc", "phosphorus": "phosphorus",
    "folate": "folate", "folic acid": "folate", "vitamin c": "vitamin_c", "ascorbic acid": "vitamin_c",
    "vitamin b12": "vitamin_b12", "b12": "vitamin_b12", "vitamin b 12": "vitamin_b12", "cobalamin": "vitamin_b12",
    "vitamin a": "vitamin_a", "vitamin d": "vitamin_d", "vitamin e": "vitamin_e", "vitamin k": "vitamin_k",
    "thiamin": "thiamin", "thiamine": "thiamin", "vitamin b1": "thiamin", "riboflavin": "riboflavin", "vitamin b2": "riboflavin",
    "niacin": "niacin", "vitamin b3": "niacin", "vitamin b6": "vitamin_b6", "saturated fat": "saturated_fat",
}
LABELS = {
    "energy": ("Energy", "kcal"), "protein": ("Protein", "g"), "fat": ("Fat", "g"), "carbohydrate": ("Carbohydrate", "g"),
    "fibre": ("Fibre", "g"), "sugars": ("Total sugars", "g"), "saturated_fat": ("Saturated fat", "g"), "calcium": ("Calcium", "mg"),
    "iron": ("Iron", "mg"), "magnesium": ("Magnesium", "mg"), "phosphorus": ("Phosphorus", "mg"), "potassium": ("Potassium", "mg"),
    "sodium": ("Sodium", "mg"), "zinc": ("Zinc", "mg"), "vitamin_c": ("Vitamin C", "mg"), "vitamin_b12": ("Vitamin B12", "µg"),
    "folate": ("Folate", "µg"), "vitamin_a": ("Vitamin A", "µg"), "vitamin_d": ("Vitamin D", "µg"), "vitamin_e": ("Vitamin E", "mg"),
    "vitamin_k": ("Vitamin K", "µg"), "thiamin": ("Thiamin (B1)", "mg"), "riboflavin": ("Riboflavin (B2)", "mg"),
    "niacin": ("Niacin (B3)", "mg"), "vitamin_b6": ("Vitamin B6", "mg"),
}
DEFAULT_COMPARE = ["energy", "protein", "fat", "carbohydrate", "fibre", "iron", "calcium"]

# Regional / alternative names -> words that find the same food in the datasets. Only exact or near-exact equivalents;
# a name with no safe equivalent (for example ragi, bajra) is deliberately absent, so the system says it has no data.
ALIASES = {
    "bhindi": "okra", "ladyfinger": "okra", "lady finger": "okra", "ladies finger": "okra", "palak": "spinach",
    "aloo": "potato", "alu": "potato", "gobi": "cauliflower", "phool gobi": "cauliflower", "patta gobi": "cabbage",
    "baingan": "eggplant", "brinjal": "eggplant", "aubergine": "eggplant", "lauki": "gourd calabash", "dudhi": "gourd calabash",
    "bottle gourd": "gourd calabash", "karela": "balsam pear", "bitter gourd": "balsam pear", "bitter melon": "balsam pear",
    "tamatar": "tomato", "tomatoes": "tomato", "pyaz": "onion", "pyaaz": "onion", "lehsun": "garlic", "adrak": "ginger root",
    "ginger": "ginger root", "kela": "banana", "aam": "mango", "mangoes": "mango", "amrud": "guava", "santra": "orange",
    "anar": "pomegranate", "papita": "papaya", "nariyal": "coconut", "jeera": "cumin seed", "cumin": "cumin seed",
    "haldi": "turmeric", "dhania": "coriander leaf", "coriander": "coriander leaf", "shakarkandi": "sweet potato",
    "arbi": "taro", "kaddu": "squash", "pumpkin": "pumpkin", "matar": "peas green", "green peas": "peas green",
    "rajma": "kidney beans", "kidney bean": "kidney beans", "chole": "chickpeas", "chana": "chickpeas", "kabuli chana": "chickpeas",
    "garbanzo": "chickpeas", "chickpea": "chickpeas", "lobia": "cowpeas", "black eyed peas": "cowpeas", "moong": "mung beans",
    "mung": "mung beans", "moong dal": "mung beans", "masoor": "lentils", "masoor dal": "lentils", "lentil": "lentils",
    "toor": "pigeon peas", "toor dal": "pigeon peas", "tur dal": "pigeon peas", "arhar": "pigeon peas", "arhar dal": "pigeon peas",
    "dal": "lentils", "daal": "lentils", "jowar": "sorghum", "atta": "wheat flour whole-grain", "whole wheat flour": "wheat flour whole-grain",
    "maida": "wheat flour white all-purpose", "besan": "chickpea flour", "gram flour": "chickpea flour", "sooji": "semolina",
    "suji": "semolina", "rava": "semolina", "dahi": "yogurt plain", "curd": "yogurt plain", "yoghurt": "yogurt plain",
    "yogurt": "yogurt plain", "ghee": "butter oil anhydrous", "til": "sesame seeds", "peanut": "peanuts", "mooongfali": "peanuts",
    "moongphali": "peanuts", "soybean": "soybeans", "soya": "soybeans", "soya beans": "soybeans", "tofu": "tofu", "paneer": "paneer",
    "rice": "rice white", "brown rice": "rice brown", "white rice": "rice white", "basmati": "rice white", "oats": "oats",
    "oatmeal": "oats", "quinoa": "quinoa", "curry leaves": "curry leaf", "mushroom": "mushrooms", "capsicum": "peppers sweet",
    "bell pepper": "peppers sweet", "shimla mirch": "peppers sweet", "cabbage": "cabbage", "carrot": "carrots", "gajar": "carrots",
    "spinach": "spinach", "methi": "fenugreek", "fenugreek": "fenugreek", "amaranth": "amaranth", "chaulai": "amaranth",
    "makhana": "lotus seeds", "fox nuts": "lotus seeds", "kishmish": "raisins", "badam": "almonds", "kaju": "cashew nuts",
    "akhrot": "walnuts", "pista": "pistachio nuts", "khajoor": "dates", "angoor": "grapes", "seb": "apples", "apple": "apples",
    "nashpati": "pears", "tarbooz": "watermelon", "kharbuja": "melon cantaloupe", "ananas": "pineapple", "chikoo": "sapodilla",
    "jamun": "jambolan", "lychee": "litchi", "sugarcane": "sugar-cane", "nimbu": "lemon", "lemon": "lemon", "lime": "lime",
    "khira": "cucumber", "kheera": "cucumber", "mooli": "radish", "chukandar": "beets", "beetroot": "beets", "shalgam": "turnip",
    "sem": "broad beans", "french beans": "snap beans green", "green beans": "snap beans green", "sarson": "mustard greens",
    "bathua": "lambsquarters", "drumstick": "drumstick pods", "sahjan": "drumstick pods", "moringa": "drumstick pods",
}
# The entry shown when a plain, common food name is asked for (exact dataset names, chosen by hand and checked by a test).
DEFAULTS = {
    "avocado": "Avocados, raw, all commercial varieties",
    "tofu": "Tofu, raw, firm, prepared with calcium sulfate", "tomato": "Tomatoes, red, ripe, raw, year round average",
    "sweet potato": "Sweet potato, raw, unprepared", "rice white": "Rice, white, long-grain, regular, raw, enriched",
    "rice brown": "Rice, brown, long-grain, raw", "oats": "Oats, whole grain, rolled, old fashioned",
    "milk": "Milk, whole, 3.25% milkfat, with added vitamin D", "yogurt plain": "Yogurt, plain, whole milk",
    "potato": "Potatoes, flesh and skin, raw", "apples": "Apples, raw, with skin (Includes", "banana": "Bananas, raw",
    "egg": "Egg, whole, raw, fresh", "lentils": "Lentils, raw", "wheat flour white all purpose": "Wheat flour, white, all-purpose, enriched, unbleached",
    "wheat flour whole grain": "Wheat flour, whole-grain (Includes", "chickpeas": "Chickpeas (garbanzo beans, bengal gram), mature seeds, raw",
    "onion": "Onions, raw", "carrots": "Carrots, raw", "spinach": "Spinach, raw", "cabbage": "Cabbage, raw", "cauliflower": "Cauliflower, raw",
    "mango": "Mangos, raw", "soybeans": "Soybeans, mature seeds, raw", "pigeon peas": "Pigeon peas (red gram), mature seeds, raw",
    "mung beans": "Mung beans, mature seeds, raw", "kidney beans": "Beans, kidney, all types, mature seeds, raw",
    "peas green": "Peas, green, raw", "okra": "Okra, raw", "cucumber": "Cucumber, with peel, raw", "peanuts": "Peanuts, all types, raw",
    "almonds": "Nuts, almonds", "cashew nuts": "Nuts, cashew nuts, raw", "walnuts": "Nuts, walnuts, english", "quinoa": "Quinoa, uncooked",
    "semolina": "Semolina, enriched", "sorghum": "Sorghum grain", "chickpea flour": "Chickpea flour (besan)", "butter oil anhydrous": "Butter oil, anhydrous",
    "sesame seeds": "Seeds, sesame seeds, whole, dried", "orange": "Oranges, raw, all commercial varieties", "guava": "Guavas, common, raw",
    "papaya": "Papayas, raw", "pomegranate": "Pomegranates, raw", "grapes": "Grapes, red or green (European type", "pineapple": "Pineapple, raw, all varieties",
    "watermelon": "Watermelon, raw", "lemon": "Lemons, raw, without peel", "garlic": "Garlic, raw", "ginger root": "Ginger root, raw",
    "eggplant": "Eggplant, raw", "pumpkin": "Pumpkin, raw", "beets": "Beets, raw", "radish": "Radishes, raw",
}
GENERIC_HEADS = {"nut", "seed", "cheese", "bean", "pepper", "cereal", "milk", "flour", "pea", "squash", "melon", "lettuce", "cabbage", "yogurt", "mushroom",
                 "bread", "pasta", "noodle", "rice", "oat", "wheat", "corn", "onion", "potato", "tomato", "apple", "orange", "peach", "plum", "pear", "grape"}
# Names whose dataset entry is a different food from the Indian one (for example "poha" is cape gooseberry in USDA SR,
# and "chana dal" is split desi Bengal gram rather than whole/Kabuli chickpeas or generic lentils).
NO_SAFE_MATCH = {"poha", "kala", "til oil", "chana dal", "channa dal", "chana dhal", "kadalai paruppu", "kala chana"}
STATE_WORDS = {"raw", "cooked", "boiled", "fried", "roasted", "baked", "steamed", "dry", "dried", "fresh", "canned", "frozen"}
STOP = {"the", "a", "an", "of", "in", "and", "or", "is", "are", "how", "much", "many", "what", "which", "does", "do", "has", "have",
        "with", "for", "to", "per", "from", "about", "me", "my", "i", "can", "you", "tell", "give", "show", "some", "any", "than", "vs",
        "versus", "compare", "difference", "between", "contain", "contains", "content", "amount", "food", "foods", "nutrient", "nutrients",
        "eat", "get", "high", "highest", "rich", "good", "best", "top", "most", "more", "less", "lowest", "low", "source", "sources",
        "g", "grams", "gram", "100", "cup", "cups", "bowl", "serving", "one", "two", "three", "four", "five", "six", "ten", "list",
        "name", "types", "type", "kinds", "kind", "different", "same", "similar", "like", "also", "both", "each", "all", "nutritional"}
AVOID_UNLESS_ASKED = {"babyfood", "baby", "canned", "juice", "frozen", "dehydrated", "instant", "restaurant", "fast", "commodity",
                      "imitation", "mix", "formula", "infant", "snacks", "candies", "pie", "cookies", "cake", "usda",
                      "school", "lunch", "ns", "as", "to", "sauce", "soup", "gravy", "stew", "substitute", "dessert", "drink",
                      "beverage", "powder", "flavored", "sweetened", "spread", "bar", "chips", "pickled", "pickles", "relish",
                      "oil", "syrup", "nectar", "concentrate", "squash", "paste", "puree", "dried", "dehydrated", "dry"}
PROCESSED = {"puffed", "gelatinized", "sprouted", "fried", "salted", "fermented", "organic", "and", "soy", "analog", "bran", "germ",
             "flour", "flake", "extruded", "breaded", "stuffed", "pickled", "smoked", "microwaved", "pan", "deep", "battered", "enriched"}
CATEGORY_GROUPS = {
    "fruit": ("fruits", {"Fruits and Fruit Juices"}), "vegetable": ("vegetables", {"Vegetables and Vegetable Products"}),
    "legume": ("legumes and pulses", {"Legumes and Legume Products"}), "grain": ("cereal grains", {"Cereal Grains and Pasta"}),
    "nut": ("nuts and seeds", {"Nut and Seed Products"}), "dairy": ("dairy", {"Dairy and Egg Products"}),
}
GROUP_WORDS = {"fruits": "fruit", "fruit": "fruit", "vegetables": "vegetable", "vegetable": "vegetable", "veggies": "vegetable",
               "legumes": "legume", "legume": "legume", "pulses": "legume", "pulse": "legume", "dals": "legume", "dal": "legume",
               "lentils": "legume", "beans": "legume", "grains": "grain", "grain": "grain", "cereals": "grain", "cereal": "grain",
               "nuts": "nut", "nut": "nut", "seeds": "nut", "dairy": "dairy", "milk products": "dairy"}


def stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "sses", "oes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z]+", text.lower())]


DEFAULTS_STEMMED = {" ".join(stem(w) for w in k.split()): v for k, v in DEFAULTS.items()}


def fmt(value: float) -> str:
    if value == 0:
        return "0"
    if abs(value) >= 100:
        return f"{value:.0f}"
    if abs(value) >= 10:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{value:.2f}".rstrip("0").rstrip(".")


@dataclass
class Match:
    food: dict
    score: float


class Composition:
    def __init__(self, path: Path | None = None):
        folder = path or DATA
        self.foods: list[dict] = []
        with open(folder / "foods.jsonl", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                r["_tok"] = tokens(r["name"])
                r["_head"] = tokens(r["name"].split(",")[0])
                r["_head2"] = set(tokens(" ".join(r["name"].split(",")[:2])))
                parts = [s.strip() for s in r["name"].split(",")]
                r["_alt"] = " ".join(tokens(parts[1])) if len(parts) > 1 else ""
                r["_id"] = " ".join(tokens(parts[0] + (" " + parts[1] if len(parts) > 1 and " ".join(tokens(parts[0])) in GENERIC_HEADS else "")))
                r["_set"] = set(r["_tok"])
                self.foods.append(r)
        self.meta = json.loads((folder / "composition_sources.json").read_text(encoding="utf-8"))
        self.by_id = {r["food_id"]: r for r in self.foods}
        self.index: dict[str, list[dict]] = {}
        for r in self.foods:
            for t in r["_set"]:
                self.index.setdefault(t, []).append(r)
        # "Common" foods: the head name also appears in CoFID (everyday UK foods) or is a name this system knows regionally.
        known = {r["_id"] for r in self.foods if r["source"] == "cofid"}
        known |= {" ".join(tokens(v)) for v in ALIASES.values()} | {" ".join(tokens(v.split(",")[0])) for v in DEFAULTS.values()}
        self.common = known
        self.vocabulary = sorted({t for t in self.index if len(t) >= 4} | {w for w in NUTRIENT_WORDS if " " not in w and len(w) >= 5}
                                 | {"compare", "difference", "vegetables", "vegetarian", "cooking", "contain", "which", "types"})
        self.alias_keys = sorted(ALIASES, key=len, reverse=True)

    # ---------- reading the question ----------
    def nutrient_in(self, text: str) -> list[str]:
        """Nutrient keys named in the text, in the order they appear."""
        low = " " + re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("-", " ")) + " "
        low = re.sub(r"\s+", " ", low)
        found: list[tuple[int, str]] = []
        for word in sorted(NUTRIENT_WORDS, key=len, reverse=True):
            m = re.search(rf" {re.escape(word)} ", low)
            if m and not any(abs(m.start() - p) < len(word) for p, _ in found):
                found.append((m.start(), NUTRIENT_WORDS[word]))
        seen, out = set(), []
        for _, k in sorted(found):
            if k not in seen:
                seen.add(k)
                out.append(k)
        if "saturated_fat" in out and "fat" in out:
            out.remove("fat")
        return out

    def correct(self, word: str) -> str:  # noqa: C901
        """Fixes a likely spelling slip against the dataset's own vocabulary (never changes known words)."""
        if len(word) < 5 or stem(word) in self.index or word in ALIASES:
            return word
        close = difflib.get_close_matches(word, self.vocabulary + [a for a in ALIASES if " " not in a], n=1, cutoff=0.8 if len(word) >= 6 else 0.84)
        return close[0] if close else word

    def expand(self, phrase: str) -> list[str]:
        """Phrase -> search words, applying regional names and spelling correction."""
        low = " ".join(re.findall(r"[a-z]+", phrase.lower().replace("-", " ")))
        for key in self.alias_keys:
            if re.fullmatch(re.escape(key), low):
                return tokens(ALIASES[key])
        words = [self.correct(w) for w in low.split()]
        low = " ".join(words)
        for key in self.alias_keys:
            if re.fullmatch(re.escape(key), low):
                return tokens(ALIASES[key])
        out: list[str] = []
        for w in words:
            out += tokens(ALIASES[w]) if w in ALIASES and w not in {"rice", "apple", "spinach", "cabbage", "lemon", "lime", "tofu", "quinoa", "oats", "paneer", "fenugreek", "amaranth", "pumpkin"} else tokens(w)
        return out

    # ---------- finding foods ----------
    def find(self, phrase: str, state: str | None = None, limit: int = 5) -> list[Match]:
        want = [t for t in self.expand(phrase) if t not in STOP and t not in STATE_WORDS]
        if not want or " ".join(tokens(phrase)) in NO_SAFE_MATCH:
            return []
        asked = set(tokens(phrase))
        pool = None
        for t in want:
            hits = self.index.get(t, [])
            pool = hits if pool is None else [r for r in pool if t in r["_set"]]
            if not pool:
                return []
        scored = []
        for r in pool:
            s = 0.0
            head = r["_head"]
            if all(t in r["_head2"] for t in want):
                s += 5 + (3 if len(r["_head2"]) == len(set(want)) else 0)
            s -= 2.5 * len((r["_set"] & PROCESSED) - asked)
            s -= 0.35 * max(0, len(r["_set"] - set(want) - STATE_WORDS - {"without", "salt", "with", "skin"}))
            if "regular" in r["_set"] or "enriched" in r["_set"] and "white" in r["_set"]:
                s += 0.5
            names = r["_set"]
            if state in (None, "raw") and "raw" in names:
                s += 2.5
            if state in ("cooked", "boiled") and (names & {"cooked", "boiled"}):
                s += 2.5
            if state and state not in ("raw",) and state in names:
                s += 1.5
            bad = (names & AVOID_UNLESS_ASKED) - asked
            s -= 4 * len(bad)
            if state is None and names & {"cooked", "boiled", "fried", "roasted", "baked", "steamed", "toasted"} and "raw" not in names:
                s -= 1.0
            s += {"usda_sr": 0.3, "usda_ff": 0.2}.get(r["source"], 0.0)
            scored.append(Match(r, s))
        default = DEFAULTS_STEMMED.get(" ".join(want))
        if default and state in (None, "raw"):
            for m in scored:
                if m.food["source"] != "cofid" and m.food["name"].startswith(default):
                    m.score += 20
        scored.sort(key=lambda m: (-m.score, len(m.food["name"])))
        return scored[:limit]

    def best(self, phrase: str, state: str | None = None) -> Match | None:
        got = self.find(phrase, state, 1)
        return got[0] if got else None

    # ---------- values ----------
    @staticmethod
    def value(food: dict, nutrient: str) -> float | None:
        return food["nutrients"].get(nutrient)

    def source_note(self, food: dict) -> dict:
        s = self.meta["sources"][food["source"]]
        return {"food_id": food["food_id"], "name": food["name"], "dataset": s["name"], "dataset_record": food["source_food_id"],
                "licence": s["licence"], "licence_url": s["licence_url"], "url": s["url"], "attribution": s["attribution"]}

    def lookup(self, foods: list[dict], nutrients: list[str], grams: float | None = None) -> dict:
        cols = ["Food"] + [f"{LABELS[n][0]} ({LABELS[n][1]})" for n in nutrients]
        rows, missing = [], []
        for f in foods:
            row = [f["name"]]
            for n in nutrients:
                v = self.value(f, n)
                if v is None:
                    row.append("not reported")
                    missing.append(f"{f['name']}: {LABELS[n][0]}")
                else:
                    row.append(fmt(v * grams / 100) if grams else fmt(v))
            rows.append(row)
        basis = f"for {fmt(grams)} g (scaled from per 100 g)" if grams else "per 100 g as published"
        return {"columns": cols, "rows": rows, "basis": basis, "missing": missing,
                "sources": [self.source_note(f) for f in foods]}

    def _group_pool(self, group: str, state: str | None, vegetarian: bool) -> list[dict]:
        """USDA entries of a food group. CoFID is left out of group rankings because its group codes are not documented here."""
        cats = CATEGORY_GROUPS[group][1]
        want_raw = state in (None, "raw")
        pool = []
        for r in self.foods:
            if r["source"] == "cofid" or r["category"] not in cats or (vegetarian and r["vegetarian"] == "no"):
                continue
            names = r["_set"]
            if names & AVOID_UNLESS_ASKED - {"dry", "dried"} or names & {"peel", "flour", "meal", "bran", "leaf"} - {"leaf"} and group != "grain":
                continue
            if want_raw and "raw" not in names and group not in ("nut", "dairy"):
                continue
            if group == "nut" and names & {"cooked", "boiled", "roasted", "fried", "dried", "dry", "oil", "butter", "paste"} and want_raw:
                if "raw" not in names:
                    continue
            if state in ("cooked", "boiled") and not names & {"cooked", "boiled"}:
                continue
            pool.append(r)
        return pool

    def rank(self, group: str, nutrient: str, n: int = 5, state: str | None = None, vegetarian: bool = True, ascending: bool = False,
             common_only: bool = True) -> dict:
        label = CATEGORY_GROUPS[group][0]
        best: dict[str, dict] = {}
        for r in self._group_pool(group, state, vegetarian):
            v = self.value(r, nutrient)
            if v is None or (common_only and r["_id"] not in self.common and r["_alt"] not in self.common):
                continue
            key = " ".join(r["_head"]) + " " + " ".join(sorted(r["_set"] - set(r["_head"]) - {"raw", "with", "without", "skin", "salt", "year", "round", "all", "commercial", "varieties"}))
            if key not in best or {"usda_sr": 0, "usda_ff": 1, "cofid": 2}[r["source"]] < {"usda_sr": 0, "usda_ff": 1, "cofid": 2}[best[key]["source"]]:
                best[key] = r
        ordered = sorted(best.values(), key=lambda r: (self.value(r, nutrient) if ascending else -self.value(r, nutrient), r["name"]))
        top, seen_heads, picked = [], set(), []
        for r in ordered:  # one entry per head food, so five different foods rather than five apple varieties
            head = r["_id"]
            if head in seen_heads:
                continue
            seen_heads.add(head)
            picked.append(r)
            if len(picked) == n:
                break
        name, unit = LABELS[nutrient]
        rows = [[i + 1, r["name"], fmt(self.value(r, nutrient)), {"usda_sr": "USDA SR Legacy", "usda_ff": "USDA Foundation", "cofid": "CoFID (UK)"}[r["source"]]]
                for i, r in enumerate(picked)]
        return {"columns": ["#", "Food", f"{name} ({unit} per 100 g)", "Dataset"], "rows": rows, "foods": picked, "group": label,
                "candidates": len(best), "sources": [self.source_note(r) for r in picked]}

    def cooking(self, phrase: str) -> dict | None:
        raw = self.best(phrase, "raw")
        if not raw or "raw" not in raw.food["_set"]:
            return None
        base = raw.food
        options = [f for f in self.index.get(base["_head"][0], []) if f["source"] == base["source"] and f["_head"] == base["_head"]
                   and f["_set"] & {"cooked", "boiled"} and not f["_set"] & {"fried", "dried", "canned", "sprouted", "stewed", "frozen"}]
        if not options:
            return None
        options.sort(key=lambda f: (0 if {"without", "salt"} <= f["_set"] else 1 if "salt" not in f["_set"] else 2, len(f["name"])))
        cooked = options[0]
        keys = [k for k in ["energy", "protein", "fat", "carbohydrate", "fibre", "iron", "calcium", "potassium", "folate", "vitamin_c", "thiamin"]
                if self.value(base, k) is not None and self.value(cooked, k) is not None]
        rows = [[f"{LABELS[k][0]} ({LABELS[k][1]})", fmt(self.value(base, k)), fmt(self.value(cooked, k))] for k in keys]
        return {"columns": ["Nutrient", "Raw", "Cooked"], "rows": rows, "raw": base, "cooked": cooked,
                "sources": [self.source_note(base), self.source_note(cooked)]}

    def substitutes(self, phrase: str, n: int = 6) -> dict | None:
        ref = self.best(phrase)
        if not ref:
            return None
        base = ref.food
        keys = [k for k in ("protein", "fat", "carbohydrate", "calcium", "energy") if self.value(base, k) is not None]
        if len(keys) < 4:
            return None
        scale = {k: max(self.value(r, k) or 0 for r in self.foods if r["source"] != "cofid") or 1 for k in keys}
        protein_foods = {"Dairy and Egg Products", "Legumes and Legume Products", "Nut and Seed Products"}
        cats = protein_foods if (self.value(base, "protein") or 0) >= 8 else {base["category"]}
        best: dict[str, tuple[float, dict]] = {}
        for r in self.foods:
            if r["source"] == "cofid" or r["category"] not in cats or r["vegetarian"] == "no" or r is base:
                continue
            if r["_head"] == base["_head"] or any(self.value(r, k) is None for k in keys):
                continue
            if r["_set"] & (AVOID_UNLESS_ASKED - {"dried", "dry"}) or r["_set"] & {"product", "food", "fillet", "analog", "imitation", "spread", "dip",
                                                                                   "fortified", "cooked", "boiled", "fried", "roasted", "cream", "salted"}:
                continue
            ref_p, p = self.value(base, "protein") or 0, self.value(r, "protein") or 0
            if ref_p >= 8 and not 0.5 * ref_p <= p <= 1.6 * ref_p:
                continue
            if re.search(r"\b[A-Z]{4,}\b", r["name"]):
                continue
            d = sum(((self.value(r, k) - self.value(base, k)) / (scale[k] or 1)) ** 2 for k in keys) ** 0.5
            head = r["_id"]
            if head not in best or d < best[head][0]:
                best[head] = (d, r)
        picks = [r for _, r in sorted(best.values(), key=lambda x: x[0])[:n]]
        cols = ["Food", "Protein (g)", "Fat (g)", "Carbohydrate (g)", "Calcium (mg)", "Energy (kcal)"]
        rows = [[f["name"]] + [fmt(self.value(f, k)) if self.value(f, k) is not None else "not reported"
                               for k in ("protein", "fat", "carbohydrate", "calcium", "energy")] for f in [base] + picks]
        return {"columns": cols, "rows": rows, "reference": base, "foods": picks,
                "sources": [self.source_note(f) for f in [base] + picks]}
