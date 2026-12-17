"""Batch 27: String-ingredient parsing, independent nutrition & keto verification for 215 Forkue candidates."""
import json, re, sys
from fractions import Fraction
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
    "chicken breast": "chicken, broilers or fryers, breast, meat only, raw",
    "chicken drumsticks": "chicken, broilers or fryers, drumstick, meat and skin, raw",
    "spinach": "spinach, raw",
    "heavy cream": "cream, fluid, heavy whipping",
    "cheddar": "cheese, cheddar",
    "mozzarella": "cheese, mozzarella",
    "paneer": "cheese, paneer",
    "fresh ginger": "ginger root, raw",
    "ginger": "ginger root, raw",
}

fk_raw = json.loads(Path("data/food/staging/forkue-recipe-cards.json").read_text(encoding="utf-8"))
fk_by_id = {f"FK-{r['id']}": r for r in (fk_raw if isinstance(fk_raw, list) else fk_raw.get("recipes", []))}
cands = [json.loads(l) for l in Path("data/food/staging/keto_recipes_batch25.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

ING_RE = re.compile(r"^\s*([0-9]+(?:\s+[0-9]+/[0-9]+|/[0-9]+|\.[0-9]+)?)\s+(lb|lbs|oz|g|kg|ml|l|tbsp|tsp|cup|cups|clove|cloves|piece|pieces)?\s*(.+)$", re.I)


def parse_qty(s: str) -> float | None:
    try:
        return float(sum(Fraction(p) for p in s.strip().split()))
    except Exception:
        return None


def find_food(name_en: str):
    nm = re.sub(r",.*$", "", name_en).lower().strip()
    if not nm:
        return None
    nm = ALIASES.get(nm, nm)
    exact = [f for f in pool if (f.get("name") or "").lower().startswith(f"{nm},") or (f.get("name") or "").lower() == nm]
    if exact:
        return exact[0]
    sub = [f for f in pool if nm in (f.get("name") or "").lower()]
    return sub[0] if sub else None


def to_grams(qty: float, unit: str, nm: str, food: dict | None) -> float | None:
    u = (unit or "").lower().strip()
    if u in ("g", "gram", "grams"):
        return qty
    if u in ("kg", "kilogram", "kilograms"):
        return qty * 1000.0
    if u in ("oz", "ounce", "ounces"):
        return qty * 28.3495
    if u in ("lb", "lbs", "pound", "pounds"):
        return qty * 453.592
    if u in ("ml",) and "water" in nm.lower():
        return qty
    if food and food.get("portions"):
        for p in food["portions"]:
            p_unit = (p.get("unit") or p.get("description") or "").lower()
            gw = p.get("gram_weight") or p.get("grams") or 0
            if gw > 0 and ((u and u in p_unit) or (not u and "1 " in p_unit)):
                return qty * float(gw)
    return None


staged = []
by_cls = {"keto_compatible": 0, "portion_dependent": 0, "usually_unsuitable": 0, "insufficient_data": 0}
calc_ok = 0

for c_row in cands:
    r = fk_by_id.get(c_row["id"])
    if not r:
        by_cls["insufficient_data"] += 1
        continue
    serv = r.get("servings")
    ings = r.get("ingredients") or []
    if not serv or not ings:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for raw_ing in ings:
        s = str(raw_ing).strip()
        if any(k in s.lower() for k in ("salt", "water", "black pepper", "to taste")):
            continue
        m = ING_RE.match(s)
        if not m:
            ok = False
            break
        qty = parse_qty(m.group(1))
        unit = m.group(2) or ""
        nm = m.group(3)
        f = find_food(nm)
        g = to_grams(qty, unit, nm, f) if qty else None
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
    if kcls in ("keto_compatible", "portion_dependent") and (r.get("name") or "").lower() not in existing_titles:
        staged.append({
            "id": c_row["id"],
            "title": r.get("name"),
            "cuisine": r.get("cuisine"),
            "course": r.get("course"),
            "diet": r.get("diet"),
            "servings": serv,
            "per_serving": ps,
            "carb_energy_pct": pct,
            "keto_class": kcls,
            "reported_nutrition": r.get("nutrition"),
            "url": r.get("url"),
            "license": r.get("license"),
        })

Path("data/food/staging/keto_recipes_batch27.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch27_summary.json").write_text(
    json.dumps({"candidates_inspected": len(cands), "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged)}, indent=2),
    encoding="utf-8",
)
print("B27_INSPECTED:", len(cands), "CALC_OK:", calc_ok, "BY_CLASS:", by_cls, "STAGED_B27:", len(staged))
