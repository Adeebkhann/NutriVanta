"""Batch 16: Independent nutrition calculation & keto screening for UniTools 501 CC BY-SA 4.0 recipes."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app/backend"))

from nutrivanta.foodanswer import Composition
from nutrivanta.library import RecipeLibrary

comp = Composition()
lib = RecipeLibrary()
existing_titles = {(r.get("title") or "").lower() for r in lib.recipes.values()}
pool = list(comp.foods.values() if isinstance(comp.foods, dict) else comp.foods)

raw = json.loads(Path("data/food/staging/unitools-recipes-v1.json").read_text(encoding="utf-8"))
rows = raw if isinstance(raw, list) else raw.get("recipes", [])


ALIASES = {
    "tomato paste": "tomato products, canned, paste, without salt added",
    "plain flour": "wheat flour, white, all-purpose, unenriched",
    "olive oil": "oil, olive, salad or cooking",
    "butter": "butter, without salt",
    "garlic": "garlic, raw",
    "onion": "onions, raw",
    "egg": "egg, whole, raw, fresh",
    "eggs": "egg, whole, raw, fresh",
}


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


def to_grams(ing: dict, food: dict | None) -> float | None:
    qty = ing.get("quantity")
    unit = (ing.get("unit") or "").lower().strip()
    if qty is None or qty <= 0:
        return None
    if unit == "g":
        return float(qty)
    if unit == "kg":
        return float(qty) * 1000.0
    nm = ((ing.get("name") or {}).get("en") or "").lower()
    if unit == "ml" and "water" in nm:
        return float(qty)
    if food and food.get("portions"):
        for p in food["portions"]:
            p_unit = (p.get("unit") or p.get("description") or "").lower()
            gw = p.get("gram_weight") or p.get("grams") or 0
            if gw > 0 and unit and unit in p_unit:
                return float(qty) * float(gw)
    return None


staged = []
by_cls = {"keto_compatible": 0, "portion_dependent": 0, "usually_unsuitable": 0, "insufficient_data": 0}
calc_ok = 0

for i, r in enumerate(rows):
    title = (r.get("name") or {}).get("en") or r.get("slug", "")
    serv = r.get("baseServings")
    ings = r.get("ingredients") or []
    if not serv or not ings:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for ing in ings:
        nm = (ing.get("name") or {}).get("en") or ""
        unit = (ing.get("unit") or "").lower().strip()
        if unit == "totaste" or nm.lower() in ("salt", "water", "black pepper", "pepper", "salt and pepper"):
            continue
        f = find_food(nm)
        g = to_grams(ing, f)
        if not f or g is None:
            ok = False
            break
        nutr = f.get("nutrients") or {}
        e, p, fat, c, fib = nutr.get("energy"), nutr.get("protein"), nutr.get("fat"), nutr.get("carbohydrate"), nutr.get("fibre")
        if e is None or c is None:
            ok = False
            break
        tot_e += e * g / 100.0
        tot_p += (p or 0.0) * g / 100.0
        tot_f += (fat or 0.0) * g / 100.0
        tot_c += c * g / 100.0
        tot_fib += (fib or 0.0) * g / 100.0
        nc = c if f.get("source") == "cofid" else max(0.0, c - (fib or 0.0))
        tot_nc += nc * g / 100.0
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
            "id": f"UT-{r.get('slug', i)}",
            "title": title,
            "country": r.get("country"),
            "category": r.get("category"),
            "diets": r.get("diets") or [],
            "servings": serv,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": kcls,
            "reported_per_serving": r.get("nutritionPerServing"),
            "source": {
                "dataset": "UniTools World Recipes",
                "licence": "CC BY-SA 4.0",
                "attribution": "UniTools — theunitools.com",
                "url": "https://github.com/farcrak/unitools-recipes",
            },
        })

Path("data/food/staging/keto_recipes_batch16.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch16_summary.json").write_text(
    json.dumps({"unitools_inspected": len(rows), "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged)}, indent=2),
    encoding="utf-8",
)
print("UNITOOLS_INSPECTED:", len(rows), "CALC_OK:", calc_ok, "BY_CLASS:", by_cls, "STAGED_B16:", len(staged))
