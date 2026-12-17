"""Batch 23: Independent nutrition calculation & keto screening for Forkue 2,672 CC BY 4.0 recipe cards."""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app/backend"))

from nutrivanta.foodanswer import Composition
from nutrivanta.library import RecipeLibrary

comp = Composition()
lib = RecipeLibrary()
existing_titles = {(r.get("title") or "").lower() for r in lib.recipes.values()}
pool = list(comp.foods.values() if isinstance(comp.foods, dict) else comp.foods)

ALIASES = {
    "olive oil": "oil, olive, salad or cooking",
    "butter": "butter, without salt",
    "garlic": "garlic, raw",
    "onion": "onions, raw",
    "egg": "egg, whole, raw, fresh",
    "eggs": "egg, whole, raw, fresh",
    "tomato": "tomatoes, red, ripe, raw",
    "tomatoes": "tomatoes, red, ripe, raw",
    "chicken breast": "chicken, broilers or fryers, breast, meat only, raw",
    "spinach": "spinach, raw",
    "cucumber": "cucumber, with peel, raw",
    "heavy cream": "cream, fluid, heavy whipping",
    "cream": "cream, fluid, heavy whipping",
    "cheddar": "cheese, cheddar",
    "mozzarella": "cheese, mozzarella",
    "paneer": "cheese, paneer",
}

raw = json.loads(Path("data/food/staging/forkue-recipe-cards.json").read_text(encoding="utf-8"))
rows = raw if isinstance(raw, list) else raw.get("recipes", raw.get("data", []))


def find_food(name_en: str):
    nm = name_en.lower().strip()
    if not nm:
        return None
    nm = ALIASES.get(nm, nm)
    exact = [f for f in pool if (f.get("name") or "").lower().startswith(f"{nm},") or (f.get("name") or "").lower() == nm]
    if exact:
        return exact[0]
    sub = [f for f in pool if nm in (f.get("name") or "").lower()]
    return sub[0] if sub else None


staged = []
by_cls = {"keto_compatible": 0, "portion_dependent": 0, "usually_unsuitable": 0, "insufficient_data": 0}
calc_ok = 0

for r in rows:
    title = r.get("name") or ""
    serv = r.get("servings")
    ings = r.get("ingredients") or []
    if not serv or not ings:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for ing in ings:
        if isinstance(ing, dict):
            nm = (ing.get("name") or ing.get("ingredient") or "").strip()
            qty = ing.get("quantity") or ing.get("amount") or ing.get("qty")
            unit = (ing.get("unit") or "").lower().strip()
        else:
            ok = False
            break
        if nm.lower() in ("salt", "water", "black pepper", "pepper", "salt and pepper"):
            continue
        if not qty or unit not in ("g", "kg"):
            ok = False
            break
        g = float(qty) * (1000.0 if unit == "kg" else 1.0)
        f = find_food(nm)
        if not f:
            ok = False
            break
        nutr = f.get("nutrients") or {}
        e, c = nutr.get("energy"), nutr.get("carbohydrate")
        if e is None or c is None:
            ok = False
            break
        fib = nutr.get("fibre") or 0.0
        tot_e += e * g / 100.0
        tot_p += (nutr.get("protein") or 0.0) * g / 100.0
        tot_f += (nutr.get("fat") or 0.0) * g / 100.0
        tot_c += c * g / 100.0
        tot_fib += fib * g / 100.0
        tot_nc += (c if f.get("source") == "cofid" else max(0.0, c - fib)) * g / 100.0
    if not ok or tot_e <= 0:
        by_cls["insufficient_data"] += 1
        continue
    calc_ok += 1
    ps = {
        "energy": round(tot_e / serv, 1),
        "protein": round(tot_p / serv, 1),
        "fat": round(tot_f / serv, 1),
        "carbohydrate": round(tot_c / serv, 1),
        "fibre": round(tot_fib / serv, 1),
        "net_carbs_g": round(tot_nc / serv, 1),
    }
    pct = round((4.0 * ps["carbohydrate"] / ps["energy"]) * 100.0, 1)
    kcls = "keto_compatible" if pct <= 10.0 else ("portion_dependent" if pct <= 20.0 else "usually_unsuitable")
    by_cls[kcls] += 1
    if kcls in ("keto_compatible", "portion_dependent") and title.lower() not in existing_titles:
        staged.append({
            "id": f"FK-{r.get('id')}",
            "title": title,
            "cuisine": r.get("cuisine"),
            "course": r.get("course"),
            "diet": r.get("diet"),
            "servings": serv,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": kcls,
            "reported_nutrition": r.get("nutrition"),
            "source": {
                "dataset": "Forkue",
                "licence": r.get("license", "CC BY 4.0"),
                "url": r.get("url"),
                "attribution": r.get("attribution"),
            },
        })

Path("data/food/staging/keto_recipes_batch23.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch23_summary.json").write_text(
    json.dumps({"forkue_inspected": len(rows), "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged), "ora_summary": {"collection_count": 31, "recipe_count": 54843}}, indent=2),
    encoding="utf-8",
)
print("FORKUE_2672:", by_cls, "CALC_OK:", calc_ok, "STAGED_B23:", len(staged))
