"""Nutrition Reasoning Engine: deterministic arithmetic over the app's own per-serving estimates.

Nothing here calls a model, and nothing here is a health score. Every figure is a sum of recipe estimates, every comparison is a
subtraction or a ratio, and every statement about adequacy cites a reference that is quoted from the source corpus. A quantity has a
status and the status travels with it:

  complete  every counted dish had that figure
  partial   some dishes had it; the value is what was found and is a lower bound
  unknown   no dish had it

A missing figure is never zero. A total over a mix of known and unknown dishes is `partial`, not a smaller `complete`.
"""
from __future__ import annotations

from .serving import NUTRIENTS, nutrient_values

UNITS = {"energy": "kcal", "protein": "g", "carbohydrate": "g", "fat": "g", "fibre": "g", "iron": "mg", "calcium": "mg",
         "sugars": "g", "saturated_fat": "g", "sodium": "mg"}
LABEL = {"energy": "energy", "protein": "protein", "carbohydrate": "carbohydrate", "fat": "fat", "fibre": "fibre", "iron": "iron",
         "calcium": "calcium", "sugars": "sugars", "saturated_fat": "saturated fat", "sodium": "sodium"}
INDEX = {n: i for i, n in enumerate(NUTRIENTS)}
SLOTS = ("breakfast", "lunch", "snack", "dinner")

# Each reference is a statement from a document in the source corpus. `quote` is checked against the stored chunk by the tests, so a
# reference cannot drift from its source. None is specific to India, and the caveat says so wherever the reference is shown.
REFERENCES = {
    "protein": {
        "kind": "min", "unit": "g/day", "per": "kg body weight", "value": 0.83, "source": "ICMR-NIN Nutrient Requirements for Indians, 2020",
        "quote": None, "note": "0.83 g per kg of body weight a day for adults; the app's assessment multiplies it by the saved weight",
        "population": "healthy adults in India", "jurisdiction": "India", "date": "2020", "india_specific": True},
    "fibre": {
        "kind": "min", "unit": "g/day", "value": 25.0, "chunk": "pmc10619389-c0001",
        "quote": "advocating intakes of at least 25 g/day", "population": "adults in the Nordic countries (Nordic Nutrition Recommendations review)",
        "jurisdiction": "Nordic countries", "date": "2023-10-18", "india_specific": False},
    "sodium": {
        "kind": "max", "unit": "mg/day", "value": 2300.0, "chunk": "us-dga-2025-2030-c0013",
        "quote": "The general population, ages 14 and above, should consume less than 2,300 mg per day of sodium.",
        "population": "the general US population aged 14 and over", "jurisdiction": "United States", "date": "2026-01", "india_specific": False},
    "saturated_fat": {
        "kind": "max", "unit": "% of energy", "value": 10.0, "chunk": "us-dga-2020-2025-c0060", "quote": "Saturated Fat Limit: 10% of total energy",
        "population": "US adults", "jurisdiction": "United States", "date": "2020-12", "india_specific": False},
}
CAVEAT = "This reference is not specific to India and is not clinical advice; it is a general figure to compare a plan against."
# Adequacy is only worked out for an adult with none of these. For anyone else a general reference would mislead.
BLOCKING_FLAGS = ("kidney", "pregnancy", "eating_disorder", "diabetes", "condition")
OBJECTIVES = {  # objective -> (nutrient, direction, per)
    "more_protein": ("protein", "higher", "100kcal"), "fewer_calories": ("energy", "lower", "serving"), "more_fibre": ("fibre", "higher", "100kcal"),
    "less_sodium": ("sodium", "lower", "serving"), "less_saturated_fat": ("saturated_fat", "lower", "serving"),
    "less_sugar": ("sugars", "lower", "serving"), "more_iron": ("iron", "higher", "100kcal"), "more_calcium": ("calcium", "higher", "100kcal")}


# ---- quantities -------------------------------------------------------------------------------------------------------------

def quantity(value: float | None, status: str, counted: int = 0, of: int = 0) -> dict:
    return {"value": value, "status": status, "counted": counted, "of": of}


def combine(parts: list[dict]) -> dict:
    """Sum quantities. complete only when every part is complete; partial when some are known; unknown when none are."""
    if not parts:
        return quantity(None, "unknown", 0, 0)
    known = [p for p in parts if p["value"] is not None]
    if not known:
        return quantity(None, "unknown", 0, len(parts))
    total = round(sum(p["value"] for p in known), 1)
    complete = len(known) == len(parts) and all(p["status"] == "complete" for p in parts)
    return quantity(total, "complete" if complete else "partial", len(known), len(parts))


def serving_values(library, rid: str) -> tuple[list[float | None], str]:
    """Ten per-serving figures for the recipe and how far to trust them: complete, partial (a lower bound) or unknown."""
    e = library.estimates.get(rid)
    if e and e["available"] and e["basis"] == "serving":
        return list(e["per_serving"]), "complete"
    lower = getattr(library, "partial", {}).get(rid)
    if lower and lower["basis"] == "serving":
        return list(lower["per_serving"]), "partial"
    return [None] * len(NUTRIENTS), "unknown"


def meal_nutrients(library, rid: str | None, servings: float | None) -> dict:
    """{nutrient: quantity} for `servings` of one recipe."""
    if rid is None or not servings:
        return {n: quantity(None, "unknown", 0, 1) for n in NUTRIENTS}
    values, status = serving_values(library, rid)
    out = {}
    for n, v in zip(NUTRIENTS, values):
        out[n] = quantity(None if v is None else round(v * servings, 1), "unknown" if v is None else status, 0 if v is None else 1, 1)
    return out


def meals_of(day: dict) -> list[dict]:
    """The dishes of a plan day as [{slot, recipe_id, servings}]; a meal with no dish stays in the list as an unknown."""
    out = []
    for m in day.get("meals", []):
        rid = (m.get("recipe") or {}).get("id")
        servings = (m.get("portion") or {}).get("servings") or m.get("servings")
        out.append({"slot": m["slot"], "recipe_id": rid, "servings": servings})
    return out


def day_totals(library, meals: list[dict]) -> dict:
    """Day totals for [{slot, recipe_id, servings}]. A meal with no dish or no servings is an unknown part, never zero."""
    per_meal = [meal_nutrients(library, m["recipe_id"], m["servings"]) for m in meals]
    totals = {n: combine([p[n] for p in per_meal]) for n in NUTRIENTS}
    energy = totals["energy"]
    status = ("unknown" if energy["status"] == "unknown" else "complete" if energy["status"] == "complete" and all(
        totals[n]["status"] == "complete" for n in ("protein", "carbohydrate", "fat", "fibre")) else "partial")
    return {"status": status, "totals": totals, "meals": [{**m, "nutrients": p} for m, p in zip(meals, per_meal)],
            "counted_meals": sum(1 for p in per_meal if p["energy"]["value"] is not None), "meals_in_day": len(meals)}


def week_totals(library, days: list[dict]) -> dict:
    """Totals over a week of plan days, plus the average per day over the days whose energy is fully counted."""
    parts = [day_totals(library, meals_of(d)) for d in days]
    totals = {n: combine([p["totals"][n] for p in parts]) for n in NUTRIENTS}
    complete_days = [p for p in parts if p["status"] == "complete"]
    average = ({n: round(sum(p["totals"][n]["value"] for p in complete_days) / len(complete_days), 1) for n in NUTRIENTS
                if all(p["totals"][n]["value"] is not None for p in complete_days)} if complete_days else None)
    return {"totals": totals, "days": len(parts), "complete_days": len(complete_days), "average_per_complete_day": average,
            "status": "complete" if parts and len(complete_days) == len(parts) else "partial" if complete_days or any(
                p["status"] != "unknown" for p in parts) else "unknown"}


# ---- adequacy, always against a cited reference -----------------------------------------------------------------------------

def adequacy_allowed(health: dict | None, age: int | None) -> tuple[bool, str | None]:
    if age is not None and age < 18:
        return False, "References for adults are not applied to someone under 18."
    for flag in BLOCKING_FLAGS:
        if (health or {}).get(flag) == "yes":
            return False, f"A general reference is not applied when a health condition is recorded ({flag.replace('_', ' ')}); a dietitian or doctor should set targets."
    return True, None


def reference_for(nutrient: str, weight_kg: float | None, energy_kcal: float | None) -> dict | None:
    """The cited reference converted to this person's figure, or None when it needs a number that is not known."""
    ref = REFERENCES.get(nutrient)
    if not ref:
        return None
    if nutrient == "protein":
        if not weight_kg:
            return None
        amount = round(ref["value"] * weight_kg, 1)
    elif nutrient == "saturated_fat":
        if not energy_kcal:
            return None
        amount = round(energy_kcal * ref["value"] / 100 / 9, 1)  # 9 kcal per gram of fat
    else:
        amount = ref["value"]
    return {**ref, "amount": amount, "unit": "g" if nutrient in ("protein", "fibre", "saturated_fat") else "mg", "caveat": None if ref["india_specific"] else CAVEAT}


def adequacy(day: dict, person: dict) -> dict:
    """{nutrient: {...}} from a day_totals result. person: health, age, weight_kg. Verdicts:
    meets / below (a minimum), within / above (a maximum), unknown, not_assessed. A partial total is a lower bound, so it can show
    "meets" a minimum or "above" a maximum, and never "below" a minimum or "within" a maximum."""
    ok, why_not = adequacy_allowed(person.get("health"), person.get("age"))
    energy = day["totals"]["energy"]["value"] if day["totals"]["energy"]["status"] == "complete" else person.get("energy")
    out = {}
    for n in REFERENCES:
        q = day["totals"][n]
        ref = reference_for(n, person.get("weight_kg"), energy)
        item = {"nutrient": n, "quantity": q, "reference": ref, "verdict": "not_assessed", "reason": why_not}
        if ok:
            if ref is None:
                item.update(verdict="unknown", reason="Needs a figure that is not known" + (" (saved weight)." if n == "protein" else " (a complete day's energy)."))
            elif q["value"] is None:
                item.update(verdict="unknown", reason="No dish in this day has this figure, so it is not counted as zero.")
            else:
                limit, kind, partial = ref["amount"], ref["kind"], q["status"] != "complete"
                if kind == "min":
                    item["verdict"] = "meets" if q["value"] >= limit else "unknown" if partial else "below"
                else:
                    item["verdict"] = "above" if q["value"] > limit else "unknown" if partial else "within"
                if item["verdict"] == "unknown":
                    item["reason"] = "Only some dishes in this day have the figure, so it is a lower bound and cannot show a shortfall or a safe margin."
                item["reason"] = item["reason"] if item["verdict"] == "unknown" else None
                item["difference"] = round(q["value"] - limit, 1)
        out[n] = item
    return out


# ---- contribution ----------------------------------------------------------------------------------------------------------

def contribution_by_meal(day: dict, nutrient: str) -> list[dict]:
    """Each meal's share of the day's total of one nutrient. Shares are of what is known: a meal with no figure has `share` None."""
    total = day["totals"][nutrient]["value"]
    out = []
    for m in day["meals"]:
        q = m["nutrients"][nutrient]
        share = round(q["value"] / total * 100, 1) if q["value"] is not None and total else None
        out.append({"slot": m["slot"], "recipe_id": m["recipe_id"], "value": q["value"], "status": q["status"], "share_percent": share})
    return out


def contribution_by_ingredient(library, rid: str, servings: float, nutrient: str) -> dict:
    """Which ingredients bring a nutrient to `servings` of a dish: grams stated in the recipe times the food-table value."""
    e = library.estimates.get(rid)
    if not e or not e["available"] or e["basis"] != "serving":
        return {"status": "unknown", "items": [], "reason": "This dish has no complete per-serving estimate."}
    i = INDEX[nutrient]
    items = []
    for row in e["rows"]:
        values = row.get("values")
        if values is None:  # the saved estimate keeps only the food's name; its figures are read from the same food table
            food = getattr(library, "by_name", {}).get(row.get("food")) or getattr(library, "comp", None) and library.comp.by_id.get(row.get("id"))
            values = nutrient_values(library.comp, food) if food else None
        if not values or values[i] is None or row.get("grams") is None:
            items.append({"ingredient": row["ingredient"], "value": None, "share_percent": None})
            continue
        items.append({"ingredient": row["ingredient"], "value": round(values[i] * row["grams"] / 100 / e["servings"] * servings, 2)})
    known = [x["value"] for x in items if x["value"] is not None]
    total = sum(known)
    for x in items:
        x.setdefault("share_percent", round(x["value"] / total * 100, 1) if x["value"] is not None and total else None)
    items.sort(key=lambda x: -(x["value"] if x["value"] is not None else -1))
    return {"status": "complete" if len(known) == len(items) else "partial", "nutrient": nutrient, "unit": UNITS[nutrient],
            "total": round(total, 2), "items": items}


# ---- comparison, alternatives, what-ifs -------------------------------------------------------------------------------------

def per_basis(library, rid: str, servings: float, basis: str = "serving") -> dict:
    """The ten figures for a dish per serving (for `servings`) or per 100 kcal. Unknown stays unknown."""
    values, status = serving_values(library, rid)
    energy = values[0]
    out = {}
    for n, v in zip(NUTRIENTS, values):
        if v is None:
            out[n] = None
        elif basis == "100kcal":
            out[n] = None if not energy or n == "energy" else round(v / energy * 100, 2)
        else:
            out[n] = round(v * servings, 1)
    return {"status": status, "basis": basis, "values": out}


def compare(library, a: tuple[str, float], b: tuple[str, float], nutrients: tuple = ("energy", "protein", "carbohydrate", "fat", "fibre")) -> dict:
    """Two (recipe_id, servings) pairs side by side per serving and per 100 kcal, with the difference where both are known."""
    out = {"nutrients": []}
    for basis in ("serving", "100kcal"):
        pa, pb = per_basis(library, a[0], a[1], basis), per_basis(library, b[0], b[1], basis)
        rows = []
        for n in nutrients:
            va, vb = pa["values"][n], pb["values"][n]
            rows.append({"nutrient": n, "unit": UNITS[n] if basis == "serving" else f"{UNITS[n]} per 100 kcal", "a": va, "b": vb,
                         "difference": None if va is None or vb is None else round(vb - va, 2)})
        out[basis] = {"a_status": pa["status"], "b_status": pb["status"], "rows": rows}
    return out


def what_if_portion(library, rid: str, servings_from: float, servings_to: float, day: dict | None = None, slot: str | None = None) -> dict:
    """The dish's figures at two portion sizes, and the day's total before and after when a day is given."""
    before, after = meal_nutrients(library, rid, servings_from), meal_nutrients(library, rid, servings_to)
    out = {"recipe_id": rid, "from": servings_from, "to": servings_to,
           "change": {n: (None if before[n]["value"] is None or after[n]["value"] is None else round(after[n]["value"] - before[n]["value"], 1))
                      for n in NUTRIENTS}, "before": before, "after": after}
    if day and slot:
        swapped = [{**m, "servings": servings_to} if m["slot"] == slot and m["recipe_id"] == rid else m for m in day["meals"]]
        recalculated = day_totals(library, [{k: m[k] for k in ("slot", "recipe_id", "servings")} for m in swapped])
        out["day_before"], out["day_after"] = day["totals"], recalculated["totals"]
    return out


def alternatives(library, planner, current: tuple[str, float], slot: str, objective: str, prefs: dict, limit: int = 5) -> dict:
    """Dishes that pass every saved restriction for this slot, ranked only by the objective the person named, with the difference from
    the current dish. Dishes without a complete estimate cannot be compared and are counted, not ranked."""
    if objective not in OBJECTIVES:
        return {"status": "unsupported", "objectives": sorted(OBJECTIVES)}
    nutrient, direction, basis = OBJECTIVES[objective]
    base = per_basis(library, current[0], current[1], basis)["values"][nutrient]
    found, unrated = [], 0
    for rid in planner.ranked(slot, prefs, [], {}):
        if rid == current[0]:
            continue
        v = per_basis(library, rid, 1.0, basis)["values"][nutrient]
        if v is None:
            unrated += 1
            continue
        # With no complete figure for the current dish there is nothing to beat: the dishes are ranked on the figure itself
        if base is None or (v > base if direction == "higher" else v < base):
            found.append((abs(v - base) if base is not None else (v if direction == "higher" else -v), rid, v))
    found.sort(key=lambda x: (-x[0], x[1]))
    return {"status": "ok", "objective": objective, "nutrient": nutrient, "basis": basis, "current": base, "direction": direction,
            "options": [{"recipe_id": rid, "value": v, "difference": None if base is None else round(v - base, 2)} for _, rid, v in found[:limit]],
            "better_found": len(found), "not_rated": unrated}


def meal_fit(library, rid: str, servings: float, share_kcal: float | None, day_range: list | None = None) -> dict:
    """Does this serving suit the meal's share of the day? low/high bounds are the planner's own (half to 1.75 times the share)."""
    from .selection import MEAL_HIGH, MEAL_LOW
    q = meal_nutrients(library, rid, servings)["energy"]
    if q["value"] is None or not share_kcal:
        return {"status": "unknown", "reason": "Either the dish has no complete estimate or no energy estimate is saved."}
    ratio = round(q["value"] / share_kcal, 2)
    return {"status": "fits" if MEAL_LOW <= ratio <= MEAL_HIGH else "too_large" if ratio > MEAL_HIGH else "too_small",
            "energy": q["value"], "meal_share": round(share_kcal), "ratio": ratio, "bounds": [MEAL_LOW, MEAL_HIGH]}


# ---- planned against recorded -----------------------------------------------------------------------------------------------

def planned_vs_recorded(library, day: dict, record: dict | None) -> dict:
    """Planned and recorded stay apart. `record` maps slot -> {status: ate|partial|skipped|replaced, fraction, recipe_id?, energy?, protein?}.
    A slot with no record is `not_recorded`: it adds nothing to the recorded total and is not treated as eaten or as skipped."""
    planned = day_totals(library, meals_of(day))
    rows, recorded_parts = [], []
    for m in day["meals"]:
        r = (record or {}).get(m["slot"])
        status = r["status"] if r else "not_recorded"
        p = planned["meals"][[x["slot"] for x in planned["meals"]].index(m["slot"])]["nutrients"]
        if status in ("ate", "partial") and r:
            f = 1.0 if status == "ate" else float(r.get("fraction") or 0.5)
            q = {n: quantity(None if p[n]["value"] is None else round(p[n]["value"] * f, 1), p[n]["status"], p[n]["counted"], 1) for n in NUTRIENTS}
            recorded_parts.append(q)
        elif status == "replaced" and r:
            q = {n: quantity(r.get(n), "complete" if r.get(n) is not None else "unknown", 1 if r.get(n) is not None else 0, 1) for n in NUTRIENTS}
            recorded_parts.append(q)
        elif status == "skipped":
            recorded_parts.append({n: quantity(0.0, "complete", 1, 1) for n in NUTRIENTS})
        rows.append({"slot": m["slot"], "planned": p["energy"], "status": status, "fraction": (r or {}).get("fraction")})
    recorded_known = len(recorded_parts) == len(day["meals"]) and bool(day["meals"])
    recorded = ({n: combine([q[n] for q in recorded_parts]) for n in NUTRIENTS} if recorded_parts else None)
    return {"planned": planned["totals"], "planned_status": planned["status"], "recorded": recorded, "meals": rows,
            "recorded_meals": len(recorded_parts), "meals_in_day": len(day["meals"]),
            "recorded_complete": recorded_known and all(q["energy"]["status"] == "complete" for q in recorded_parts)}
