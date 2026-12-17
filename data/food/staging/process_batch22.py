"""Batch 22: Deterministic join of open_recipe_corpus.jsonl + en.jsonl, nutrition & keto screening."""
import json, sys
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

base_rows = [json.loads(l) for l in Path("data/food/staging/open_recipe_corpus.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
en_by_id = {
    r["id"]: r
    for r in (json.loads(l) for l in Path("data/food/staging/open_recipe_corpus_en.jsonl").read_text(encoding="utf-8").splitlines() if l.strip())
}

joined = []
mismatches = 0
for r in base_rows:
    en = en_by_id.get(r["id"])
    if not en:
        continue
    b_ings = r.get("ingredients") or []
    e_ings = en.get("ingredients") or []
    if len(b_ings) != len(e_ings):
        mismatches += 1
        continue
    merged_ings = [{**b, **e} for b, e in zip(b_ings, e_ings)]
    joined.append({**r, "title": en.get("name"), "summary": en.get("summary"), "ingredients": merged_ings, "steps": en.get("steps")})

Path("data/food/staging/open_recipe_corpus_joined.jsonl").write_text("\n".join(json.dumps(x) for x in joined), encoding="utf-8")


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
    qty = ing.get("qty")
    unit = (ing.get("unit") or "").lower().strip()
    if qty is None or qty <= 0:
        return None
    if unit == "g":
        return float(qty)
    if unit == "kg":
        return float(qty) * 1000.0
    nm = (ing.get("name") or "").lower()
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

for r in joined:
    title = r.get("title") or r["id"]
    serv = r.get("servings")
    ings = r.get("ingredients") or []
    if not serv or not ings:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for ing in ings:
        nm = (ing.get("name") or "").strip()
        unit = (ing.get("unit") or "").lower().strip()
        if unit == "to_taste" or nm.lower() in ("salt", "water", "black pepper", "pepper", "salt and pepper"):
            continue
        f = find_food(nm)
        g = to_grams(ing, f)
        if not f or g is None:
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
            "id": f"ORC-{r['id']}",
            "title": title,
            "cuisine": r.get("cuisine"),
            "category": r.get("category"),
            "servings": serv,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": kcls,
            "provenance": r.get("provenance"),
        })

Path("data/food/staging/keto_recipes_batch22.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch22_summary.json").write_text(
    json.dumps({"total_base": len(base_rows), "joined_en": len(joined), "mismatches": mismatches, "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged)}, indent=2),
    encoding="utf-8",
)
print("JOINED:", len(joined), "MISMATCHES:", mismatches, "CALC_OK:", calc_ok, "BY_CLASS:", by_cls, "STAGED_B22:", len(staged))
