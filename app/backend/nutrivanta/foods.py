"""Food explorer: read-only recipe records, ingredient exclusion and dish swapping.

No nutrient totals, portions or allergy judgements are produced.
"""
from __future__ import annotations

import json
from pathlib import Path

from .corpus import DATA_DIR

ELIGIBLE_MATCH = {"exact", "defensible_limited"}
ALLERGENS = ("gluten", "milk", "peanut", "tree_nut", "soy", "sesame", "mustard")
TRACKED_NUTRIENTS = {
    "Energy": ("energy",), "Protein": ("protein",), "Fat": ("fat", "total lipid"),
    "Carbohydrate": ("carbohydrate",), "Fibre": ("fiber", "total dietary fiber", "aoac fibre", "nsp"),
    "Sodium": ("sodium",),
}
CHECK_LABEL = ("AI-drafted recipe. Never cooked or weighed. Checked against source downloads by a second "
               "AI agent; not verified by any person.")


class Explorer:
    def __init__(self, data_dir: Path = DATA_DIR):
        self.foods: dict[str, dict] = {}
        for line in (data_dir / "food/normalised_records/approved.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            food = json.loads(line)
            licence = food.get("licence", "")
            if food.get("match_classification") in ELIGIBLE_MATCH and (
                    "Open Government Licence" in licence or "CC0" in licence):
                self.foods[food["food_id"]] = food
        self.recipes: dict[str, dict] = {}
        for path in sorted((data_dir / "recipes/approved_recipes").glob("NV-REC-*.json")):
            recipe = json.loads(path.read_text(encoding="utf-8"))
            if str(recipe.get("review_status", "")).startswith("approved_for_synthetic_demonstration"):
                self.recipes[recipe["recipe_id"]] = recipe

    # ---- records ------------------------------------------------------------

    def ingredient_options(self) -> list[dict]:
        used: dict[str, set[str]] = {}
        for rid, recipe in self.recipes.items():
            for fid in recipe["ingredient_food_ids"]:
                used.setdefault(fid, set()).add(rid)
        return sorted(
            ({"food_id": fid, "name": self.foods[fid]["food_name"], "recipe_count": len(rids)}
             for fid, rids in used.items() if fid in self.foods),
            key=lambda option: option["name"])

    @staticmethod
    def _availability(food: dict) -> dict[str, str]:
        result = {}
        for label, prefixes in TRACKED_NUTRIENTS.items():
            states = [n["missing_value_status"] for n in food["nutrients"]
                      if n["nutrient_name"].lower().startswith(prefixes)]
            result[label] = ("recorded" if "present" in states
                             else states[0].replace("_", " ") if states else "not reported")
        return result

    def verification_problems(self, recipe: dict) -> list[str]:
        problems = []
        ids = recipe.get("ingredient_food_ids") or []
        names = recipe.get("ingredients") or []
        if not ids or len(ids) != len(names):
            problems.append("The ingredient list is incomplete.")
        for name, fid in zip(names, ids):
            if fid not in self.foods:
                problems.append(f"No eligible source record for {name}.")
        return problems

    def allergens(self, recipe: dict) -> list[dict]:
        out = []
        for allergen in ALLERGENS:
            values = {fid: ((self.foods.get(fid) or {}).get("allergens", {}).get(allergen) or {}).get("value", "unknown")
                      for fid in recipe["ingredient_food_ids"]}
            label = lambda fid: self.foods[fid]["food_name"] if fid in self.foods else fid
            contains = [label(f) for f, v in values.items() if v == "yes"]
            unknown = [label(f) for f, v in values.items() if v not in ("yes", "no")]
            # There is deliberately no "free from" state: cross-contact was never assessed.
            out.append({"allergen": allergen, "status": "contains" if contains else "not_confirmed",
                        "contains": contains, "unknown": unknown})
        return out

    def summary(self, recipe: dict) -> dict:
        problems = self.verification_problems(recipe)
        return {
            "recipe_id": recipe["recipe_id"], "name": recipe["recipe_name"],
            "ingredients": recipe["ingredients"], "dietary_tags": recipe.get("dietary_tags") or ["unknown"],
            "verification": CHECK_LABEL, "allergen_note": "Allergen status not confirmed",
            "verifiable": not problems, "problems": problems,
        }

    def detail(self, recipe_id: str) -> dict | None:
        recipe = self.recipes.get(recipe_id)
        if recipe is None:
            return None
        ingredients = []
        for name, fid, grams in zip(recipe["ingredients"], recipe["ingredient_food_ids"],
                                    recipe["ingredient_quantities"]):
            food = self.foods.get(fid)
            record = None if food is None else {
                "dataset": food["dataset_name"], "version": food["dataset_version"],
                "source_food_id": food["original_source_id"], "description": food["food_description"],
                "match": food["match_classification"], "match_reason": food["match_reason"],
                "licence": food["licence"], "url": food["source_url"],
                "nutrient_availability": self._availability(food),
            }
            ingredients.append({"food_id": fid, "name": name, "authored_grams": grams, "record": record})
        return {
            **self.summary(recipe),
            "method": recipe["preparation_method"], "water_ml": recipe["water_added"]["ml"],
            "serving_note": recipe["serving_definition"], "author": recipe["author"],
            "checker": recipe.get("independent_checker"), "review_status": recipe["review_status"],
            "missing": recipe.get("missing_data_status", []),
            "ingredient_records": ingredients, "allergens": self.allergens(recipe),
        }

    # ---- filtering ----------------------------------------------------------

    def filter(self, excluded: list[str]) -> dict:
        """The complete filtering process. Every listing and every swap goes through here."""
        options = {option["food_id"]: option["name"] for option in self.ingredient_options()}
        if set(excluded) - set(options):
            raise ValueError("An excluded ingredient is not one that is recorded, so it can't be checked.")
        eligible, removed = [], []
        for rid in sorted(self.recipes):
            recipe = self.recipes[rid]
            reasons = self.verification_problems(recipe)
            if "vegetarian" not in set(recipe.get("dietary_tags") or []):
                reasons.append("Vegetarian status is not confirmed.")
            reasons += [f"Lists {name}, which you excluded." for name, fid in
                        zip(recipe["ingredients"], recipe["ingredient_food_ids"]) if fid in excluded]
            if reasons:
                removed.append({**self.summary(recipe), "reasons": reasons})
            else:
                eligible.append(self.summary(recipe))
        return {"eligible": eligible, "removed": removed, "excluded": sorted(set(excluded))}

    def swap(self, excluded: list[str], current: str) -> dict:
        if current not in self.recipes:
            raise ValueError("That dish does not exist.")
        result = self.filter(excluded)
        ids = [r["recipe_id"] for r in result["eligible"]]
        order = [i for i in ids if i > current] + [i for i in ids if i < current]
        chosen = next((r for r in result["eligible"] if order and r["recipe_id"] == order[0]), None)
        message = None
        if chosen is None:
            message = ("No other dish passes your exclusions." if current in ids
                       else "No dish can be selected with these exclusions.")
        return {**result, "selected": chosen, "message": message}
