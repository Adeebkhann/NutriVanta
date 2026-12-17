"""Batch 32: Markdown parser & nutrition verification for 1,359 Indian Kitchen Public Domain recipes."""
import json, re, sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "app/backend"))

from nutrivanta.foodanswer import Composition

comp = Composition()
pool = list(comp.foods.values() if isinstance(comp.foods, dict) else comp.foods)
rows = [json.loads(l) for l in Path("data/food/staging/indian_kitchen.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

SERV_RE = re.compile(r"(?:serves?|servings?|yield)\s*:?\s*(\d+)", re.I)
BULLET_RE = re.compile(r"^\s*[-*]\s+(.+)$", re.M)
ING_RE = re.compile(r"^\s*([0-9]+(?:\s+[0-9]+/[0-9]+|/[0-9]+|\.[0-9]+)?)\s*(g|grams?|kg|oz|lb|lbs|tbsp|tsp|cup|cups)?\s+(.+)$", re.I)


def parse_qty(s: str) -> float | None:
    try:
        return float(sum(Fraction(p) for p in s.strip().split()))
    except Exception:
        return None


def find_food(nm: str):
    clean = re.sub(r",.*$", "", nm).lower().strip()
    if not clean:
        return None
    return next((f for f in pool if clean in (f.get("name") or "").lower()), None)


with_bullets = 0
with_serv = 0
calc_ok = 0
staged = []
by_cls = {"keto_compatible": 0, "portion_dependent": 0, "usually_unsuitable": 0, "insufficient_data": 0}

for r in rows:
    body = r.get("body") or ""
    bullets = BULLET_RE.findall(body)
    if bullets:
        with_bullets += 1
    sm = SERV_RE.search(body)
    if not sm:
        by_cls["insufficient_data"] += 1
        continue
    with_serv += 1
    serv = int(sm.group(1))
    if not bullets or serv <= 0:
        by_cls["insufficient_data"] += 1
        continue
    tot_e = tot_p = tot_f = tot_c = tot_fib = tot_nc = 0.0
    ok = True
    for b in bullets:
        if any(k in b.lower() for k in ("salt", "water", "to taste")):
            continue
        m = ING_RE.match(b)
        if not m:
            ok = False
            break
        qty = parse_qty(m.group(1))
        u = (m.group(2) or "").lower()
        if not qty or u not in ("g", "gram", "grams", "kg", "oz", "lb", "lbs"):
            ok = False
            break
        g = qty * (1000.0 if u == "kg" else 28.3495 if u == "oz" else 453.592 if u in ("lb", "lbs") else 1.0)
        f = find_food(m.group(3))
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
    ps = {"energy": round(tot_e / serv, 1), "protein": round(tot_p / serv, 1), "fat": round(tot_f / serv, 1), "carbohydrate": round(tot_c / serv, 1), "fibre": round(tot_fib / serv, 1), "net_carbs_g": round(tot_nc / serv, 1)}
    pct = round((4.0 * ps["carbohydrate"] / ps["energy"]) * 100.0, 1)
    kcls = "keto_compatible" if pct <= 10.0 else ("portion_dependent" if pct <= 20.0 else "usually_unsuitable")
    by_cls[kcls] += 1
    if kcls in ("keto_compatible", "portion_dependent"):
        staged.append({"id": f"IK-{r.get('slug')}", "title": r.get("title"), "servings": serv, "per_serving": ps, "carb_energy_pct": pct, "keto_class": kcls, "source_url": r.get("source_url"), "license": r.get("license")})

Path("data/food/staging/keto_recipes_batch32.jsonl").write_text("\n".join(json.dumps(x) for x in staged), encoding="utf-8")
Path("data/food/staging/keto_batch32_summary.json").write_text(json.dumps({"total": len(rows), "with_bullet_ingredients": with_bullets, "with_servings": with_serv, "independently_calculated": calc_ok, "by_keto_class": by_cls, "staged_count": len(staged)}, indent=2), encoding="utf-8")
print("B32_TOTAL:", len(rows), "BULLETS:", with_bullets, "SERV:", with_serv, "CALC_OK:", calc_ok, "STAGED:", len(staged))
