"""Batch 20: Bulk normalization, nutrition calculation & keto screening for Open Recipe Corpus (3,013)."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app/backend"))

from nutrivanta.foodanswer import Composition
from nutrivanta.library import RecipeLibrary

comp = Composition()
lib = RecipeLibrary()
existing_ids = set(lib.recipes.keys())
pool = list(comp.foods.values() if isinstance(comp.foods, dict) else comp.foods)

rows = [json.loads(l) for l in Path("data/food/staging/open_recipe_corpus.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

staged = []
by_cls = {"keto_compatible": 0, "portion_dependent": 0, "usually_unsuitable": 0, "insufficient_data": 0}
dups = 0
calc_ok = 0

for r in rows:
    rid = r.get("id", "")
    if rid in existing_ids:
        dups += 1
        continue
    serv = r.get("servings")
    ings = r.get("ingredients") or []
    if not serv or not ings:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for ing in ings:
        if not isinstance(ing, dict):
            ok = False
            break
        nm = (ing.get("name") or ing.get("item") or "").lower().strip()
        if nm in ("salt", "water", "black pepper", "pepper"):
            continue
        qty = ing.get("qty") or ing.get("quantity") or ing.get("amount")
        unit = (ing.get("unit") or "").lower().strip()
        if not qty or unit not in ("g", "kg"):
            ok = False
            break
        g = float(qty) * (1000.0 if unit == "kg" else 1.0)
        f = next((x for x in pool if nm and nm in (x.get("name") or "").lower()), None)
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
    if kcls in ("keto_compatible", "portion_dependent"):
        staged.append({
            "id": f"ORC-{rid}",
            "cuisine": r.get("cuisine"),
            "category": r.get("category"),
            "servings": serv,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": kcls,
            "provenance": r.get("provenance"),
        })

Path("data/food/staging/keto_recipes_batch20.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch20_summary.json").write_text(
    json.dumps({"orc_inspected": len(rows), "duplicates_skipped": dups, "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged)}, indent=2),
    encoding="utf-8",
)
print("ORC_INSPECTED:", len(rows), "DUPS:", dups, "CALC_OK:", calc_ok, "BY_CLASS:", by_cls, "STAGED_B20:", len(staged))
