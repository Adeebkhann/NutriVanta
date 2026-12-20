"""The Meal Decision Record: why one dish is in one meal, written at the moment it was chosen.

Everything in a record is read off the choice itself: the checks the dish passed, its estimate, the targets and the day's actual
totals, the dishes it was weighed against and the first tier on which each lost. Nothing is composed afterwards and no model is
involved. The meal card and the chat's `explain_meal` tool both read this same record, so they cannot disagree."""
from __future__ import annotations

from .library import total_with_waiting
from .selection import p_indian, ENERGY_BAND, PROTEIN_FLOOR, SIGNALS, Selector

VERSION = 1
TIER_TEXT = ["it would repeat a dish already used this week",
             "it is not from the cuisine you asked for",
             "it has no complete nutrition estimate, so that day could not be counted",
             "the day would fall outside your energy range",
             "the day's protein would fall short of your allowance",
             "it leaves the day without the meat, fish or egg main dish you eat",
             "it is not from a region you prefer",
             "its main ingredients overlap another dish that day",
             "it matched your choices less well",
             "it was in a recent draft",
             "the day would sit further from your estimate",
             "every criterion was equal, so the seeded tie-break decided"]


def _fmt(x) -> str:
    return "not known" if x is None else f"{x:,.0f}"


def constraints(planner, rid: str, slot: str, prefs: dict) -> list[str]:
    """The hard checks this dish passed, naming only those that were in force for this person."""
    r = planner.library.recipes[rid]
    out = [f"Food pattern: {prefs['diet']}{' with egg' if prefs['eggs'] else ''}"]
    if prefs["excluded"]:
        out.append(f"Does not name {', '.join(f.text for f in prefs['excluded'])} in its title, ingredients or method, and its contents are all known")
    if prefs["excluded_cuisines"]:
        out.append(f"Not labelled {', '.join(sorted(prefs['excluded_cuisines']))}, which you excluded")
    if prefs["cuisines"]:
        out.append(f"One of the cuisines you asked for: {', '.join(c for c in r['cuisines'] if c in prefs['cuisines'])}")
    if prefs["max_minutes"]:
        out.append(f"{total_with_waiting(r)} min with any waiting, within your {prefs['max_minutes']} min limit")
    if prefs["keto"]:
        out.append("Within the keto carbohydrate limit (<= 10% of energy)")
    if prefs["everyday"]:
        out.append("Passes the everyday-meals rule")
    meals = ", ".join(r["meals"]) if r["meals"] else None
    out.append(f"Listed by its source for this meal ({meals})" if meals else "Source lists no meal type; allowed as lunch or dinner by the everyday-meals rule")
    return out


def matches(planner, rid: str, prefs: dict) -> dict:
    r = planner.library.recipes[rid]
    return {"cuisines": r["cuisines"], "preferred_regions": [c for c in prefs["preferred_cuisines"] if c in r["cuisines"]],
            "favourite_dish": rid in prefs["favourite_ids"],
            "liked_foods": [f.text for f in prefs["likes"] + prefs["favourites"] if planner.names(rid, f)],
            "on_hand": [f.text for f in prefs["have"] if planner.names(rid, f)],
            "disliked_foods": [f.text for f in prefs["dislikes"] if planner.names(rid, f)],
            "diet": ", ".join(r["diet"])}


def lost_on(best, other, mid, low, high, protein, total_share, selector: Selector, prefs_diet_meat: bool = False) -> str:
    """The first tier on which a dish lost to the chosen one, in words, with the numbers from the dish it lost to."""
    meat = prefs_diet_meat
    kb = selector.final_key(best, mid, low, high, protein, total_share, meat)
    ko = selector.final_key(other, mid, low, high, protein, total_share, meat)
    for i, (a, b) in enumerate(zip(kb, ko)):
        if a == b:
            continue
        if i == 3 and mid and other.counted_share:
            return f"the day would total about {_fmt(other.energy)} kcal, outside your range"
        if i == 4 and protein:
            return f"the day's protein would be about {_fmt(other.protein)} g, under {round(PROTEIN_FLOOR * 100)}% of your {_fmt(protein)} g allowance"
        if i == 8:
            first = next((j for j, (x, y) in enumerate(zip(best.acc, other.acc)) if x != y), 0)
            return f"it matched {SIGNALS[first]} less well"
        return TIER_TEXT[min(i, len(TIER_TEXT) - 1)]
    return TIER_TEXT[-1]


def build(planner, prefs: dict, slot: str, rid: str, meal: dict, origin: str, day: dict, eaten: list[str], choice: dict | None) -> dict:
    """One meal's record. `meal` carries the portion; `day` the day's totals and comparison (None without an estimate)."""
    r = planner.library.recipes[rid]
    status = planner.library.nutrition_status(rid)
    portion = meal.get("portion")
    totals = day.get("day_totals") if day else None
    comparison = (totals or {}).get("comparison")
    rng = prefs.get("target_range")
    record = {
        "version": VERSION, "origin": origin, "recipe_id": rid, "title": r["title"], "slot": slot,
        "servings": portion["servings"] if portion else None,
        "constraints": constraints(planner, rid, slot, prefs),
        "nutrition": {"status": status, "counted": bool(portion),
                      "meal": {k: portion[k] for k in ("energy", "protein", "carbohydrate", "fat", "fibre")} if portion else None},
        "targets": {"energy_day": rng, "energy_mid": prefs.get("target"), "protein_day_g": prefs.get("protein_target"),
                    "slot_share_kcal": meal.get("share_kcal"), "energy_band": ENERGY_BAND, "protein_floor": PROTEIN_FLOOR,
                    "source": "your saved assessment" if rng else None},
        "matches": matches(planner, rid, prefs),
        "limitations": [],
    }
    record["actual"] = day_part(record, portion, totals, comparison, prefs)
    if choice is not None:
        info = choice["pools"].get(slot) or {}
        runners, seen = [], {rid}
        best, ranked = choice["best"], choice["ranked"]
        shares = choice["shares"]
        total_share = sum(shares.values()) or 1.0
        selector = planner.selector
        mid, protein = prefs.get("target"), prefs.get("protein_target")
        low, high = (rng or [None, None])
        for st in ranked:
            pick = next((c for s, c, _ in st.picks if s == slot), None)
            if pick is None or pick.rid in seen:
                continue
            seen.add(pick.rid)
            runners.append({"id": pick.rid, "title": planner.library.recipes[pick.rid]["title"],
                            "lost_because": lost_on(best, st, mid, low, high, protein, total_share, selector, prefs["diet"] == "non-vegetarian")})
            if len(runners) == 3:
                break
        record["alternatives"] = {"eligible_for_meal": info.get("eligible"), "with_complete_estimate": info.get("complete"),
                                  "weighed": info.get("considered"), "runners_up": runners}
    else:
        record["alternatives"] = {"eligible_for_meal": None, "with_complete_estimate": None, "weighed": 0, "runners_up": []}
    record["pool"] = {k: (choice["pools"].get(slot) or {}).get(k) for k in ("eligible", "complete")} if choice is not None else None
    record["limitations"] = limitations(planner, record, prefs, slot, status)
    record["why"] = why(record)
    return record


def day_part(record: dict, portion, totals, comparison, prefs: dict) -> dict:
    """The day's actual figures against the targets: a missing figure stays missing."""
    mid, protein = prefs.get("target"), prefs.get("protein_target")
    share = record["targets"]["slot_share_kcal"]
    out = {"day_energy": totals["energy"] if totals else None, "day_protein": totals["protein"] if totals else None,
           "day_counted": totals["counted"] if totals else None, "day_meals": totals["meals"] if totals else None,
           "energy_status": comparison["status"] if comparison else None,
           "meal_energy_vs_share": round(portion["energy"] - share) if portion and portion["energy"] is not None and share else None,
           "day_energy_vs_target": comparison["difference"] if comparison else None,
           "day_protein_vs_allowance": None, "protein_ok": None}
    full = totals and totals["counted"] == totals["meals"] and totals["meals"]
    if full and protein and totals["protein"] is not None:
        out["day_protein_vs_allowance"] = round(totals["protein"] - protein)
        out["protein_ok"] = totals["protein"] >= PROTEIN_FLOOR * protein
    return out


def limitations(planner, record: dict, prefs: dict, slot: str, status: str) -> list[str]:
    out = []
    if prefs.get("target") and not record["nutrition"]["counted"]:
        out.append({"lower_bound": "Its estimate is a lower bound (an amount is not stated), so it is not counted toward your target.",
                    "unknown": "Its nutrition cannot be worked out from its ingredient list, so it is not counted toward your target."}.get(
            status, "It has no per-serving estimate, so it is not counted toward your target."))
    if prefs.get("india_first") and not set(planner.library.recipes[record["recipe_id"]]["cuisines"]) & p_indian():
        out.append("It is not labelled Indian: your preference for Indian dishes ranks below a day that can be counted against your target, "
                   "and few Indian dishes have a complete estimate.")
    info = record.get("pool")
    if info:
        if info.get("complete") == 0 and prefs.get("target"):
            out.append("No dish with a complete estimate fits this meal under your choices, so this one was chosen without numbers.")
        elif info.get("complete") is not None and info["complete"] < 7 and prefs.get("target"):
            out.append(f"Only {info['complete']} of the {info.get('eligible')} dishes that fit this meal have a complete estimate, so some meals in the week are not counted toward your target.")
        if info.get("eligible") == 0:
            out.append("Nothing in the library fits your choices for this meal.")
    act = record["actual"]
    if act["day_counted"] is not None and act["day_meals"] and act["day_counted"] < act["day_meals"]:
        out.append(f"Only {act['day_counted']} of {act['day_meals']} meals this day have an estimate, so the day cannot be checked against your target.")
    return out


def why(record: dict) -> list[str]:
    """The reasons, in the order the tiers applied, each a statement of fact about this choice."""
    out = ["Passed every hard check for your food pattern, exclusions and meal kind."]
    n, a, act = record["nutrition"], record["alternatives"], record["actual"]
    if n["counted"] and record["servings"] is not None:
        m = n["meal"]
        line = f"{record['servings']:g} serving{'s' if record['servings'] != 1 else ''} gives about {_fmt(m['energy'])} kcal and {_fmt(m['protein'])} g protein"
        if act["meal_energy_vs_share"] is not None:
            line += f" ({act['meal_energy_vs_share']:+,} kcal against this meal's share of the day)"
        out.append(line + ".")
    if act["energy_status"] in ("close", "below", "above") and act["day_energy"] is not None and record["targets"]["energy_mid"]:
        verb = {"close": f"within {round(ENERGY_BAND * 100)}% of your estimate", "below": "below your estimate", "above": "above your estimate"}[act["energy_status"]]
        out.append(f"The day adds up to about {_fmt(act['day_energy'])} kcal, {verb} of {_fmt(record['targets']['energy_mid'])} kcal.")
    if act["protein_ok"] is not None:
        out.append(f"Protein for the day: about {_fmt(act['day_protein'])} g, {'reaching' if act['protein_ok'] else 'short of'} {round(PROTEIN_FLOOR * 100)}% of your {_fmt(record['targets']['protein_day_g'])} g allowance.")
    m = record["matches"]
    liked = []
    if m["favourite_dish"]:
        liked.append("a dish you saved as a favourite")
    if m["preferred_regions"]:
        liked.append(f"your preferred region ({', '.join(m['preferred_regions'])})")
    if m["liked_foods"]:
        liked.append(f"food you like ({', '.join(m['liked_foods'])})")
    if m["on_hand"]:
        liked.append(f"ingredients you have ({', '.join(m['on_hand'])})")
    if liked:
        out.append("It also matches " + "; ".join(liked) + ".")
    if m["disliked_foods"]:
        out.append(f"It names {', '.join(m['disliked_foods'])}, which you dislike: no better dish passed the earlier checks.")
    if a["runners_up"]:
        first = a["runners_up"][0]
        out.append(f"Weighed against {a['weighed']} dishes; for example {first['title']} lost because {first['lost_because']}.")
    return out


def explanation(record: dict) -> list[str]:
    """The short version for the meal card: at most four lines from the record, then any limitation."""
    lines = record["why"][1:4] or record["why"][:1]
    return lines + record["limitations"][:1]


def refresh_day(planner, prefs: dict, day: dict) -> None:
    """After a meal in a day changes size or dish, bring every record's day figures up to date. Choices already made are not re-argued."""
    totals = day.get("day_totals")
    comparison = (totals or {}).get("comparison")
    for meal in day["meals"]:
        record = meal.get("decision")
        if not record or not meal.get("recipe"):
            continue
        portion = meal.get("portion")
        record["servings"] = portion["servings"] if portion else None
        record["nutrition"].update(counted=bool(portion), meal={k: portion[k] for k in ("energy", "protein", "carbohydrate", "fat", "fibre")} if portion else None)
        record["targets"]["slot_share_kcal"] = meal.get("share_kcal")
        record["actual"] = day_part(record, portion, totals, comparison, prefs)
        record["limitations"] = limitations(planner, record, prefs, meal["slot"], planner.library.nutrition_status(record["recipe_id"]))
        record["why"] = why(record)
        meal["explanation"] = explanation(record)
