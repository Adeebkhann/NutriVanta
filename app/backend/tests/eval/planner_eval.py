"""Planner evaluation over the 40 synthetic profiles: how a week of meals meets each person's choices and energy/protein estimate.

    python tests/eval/planner_eval.py LABEL        writes tests/eval/results_planner_LABEL.json

Each profile gets three successive weekly drafts, planned exactly as the Dietitian does (each draft avoids the dishes of the earlier
ones). Hard-constraint violations are re-checked here against the library's own flags, independently of how the planner chose.
Nothing in this file changes any data."""
from __future__ import annotations

import inspect
import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

from nutrivanta.composition import Composition  # noqa: E402
from nutrivanta.dietitian import dish_counts, new_plan  # noqa: E402
from nutrivanta.library import RecipeLibrary, total_with_waiting  # noqa: E402
from nutrivanta.main import PlanRequest  # noqa: E402
from nutrivanta.planner import SLOTS, Food, Planner, parse_terms  # noqa: E402
from nutrivanta.profiles import planning_arguments  # noqa: E402
from nutrivanta.quality import fits  # noqa: E402
from synthetic_profiles import PROFILES  # noqa: E402

ENERGY_BAND = 0.10     # a day's energy within 10% of the estimate's range (the planner's own CLOSE)
PROTEIN_FLOOR = 0.90   # a day's protein at least 90% of the assessment's allowance
WEEKS = 3


def build() -> Planner:
    library = RecipeLibrary()
    library.add_estimates(Composition())
    return Planner(library)


def violations(planner: Planner, args: dict, plan: dict) -> list[str]:
    """Every dish in the plan checked again against what the person asked for. Empty means no hard-constraint violation."""
    out = []
    excluded = [Food(t) for t in parse_terms(args.get("excluded", ""))]
    barred = planner.expand_excluded(args.get("excluded_cuisines"))
    for d, day in enumerate(plan["days"]):
        for m in day["meals"]:
            if not m["recipe"]:
                continue
            rid, r = m["recipe"]["id"], planner.library.recipes[m["recipe"]["id"]]
            if not fits(r, args["diet"], args["eggs"]):
                out.append(f"day{d + 1} {m['slot']} {rid}: outside food pattern")
            if any(planner.names(rid, f) for f in excluded):
                out.append(f"day{d + 1} {m['slot']} {rid}: names an excluded food")
            if excluded and planner.unconfirmed(r):
                out.append(f"day{d + 1} {m['slot']} {rid}: contents unknown with exclusions set")
            if barred & set(r["cuisines"]):
                out.append(f"day{d + 1} {m['slot']} {rid}: excluded cuisine")
            if args.get("max_minutes") and (not r["total_minutes"] or total_with_waiting(r) > args["max_minutes"]):
                out.append(f"day{d + 1} {m['slot']} {rid}: over the time limit")
            if not planner.course_ok(rid, m["slot"]):
                out.append(f"day{d + 1} {m['slot']} {rid}: not a dish for this meal")
    return out


def evaluate_profile(planner: Planner, profile: dict) -> dict:
    request = PlanRequest().model_dump()
    arguments, target, assessment = planning_arguments(profile, request)
    supported = set(inspect.signature(planner.plan).parameters)
    arguments = {k: v for k, v in arguments.items() if k in supported}
    protein = assessment.get("protein_g")
    avoid: dict[str, int] = {}
    history, weeks, all_violations = [], [], []
    started = time.time()
    for week in range(WEEKS):
        plan = new_plan(planner, arguments, target, avoid=avoid, variation=(week + 1) * 7)
        history.append(plan)
        for family, n in dish_counts(planner, plan).items():
            avoid[family] = avoid.get(family, 0) + n
        meals = [(m, d) for d in plan["days"] for m in d["meals"]]
        planned = [m for m, _ in meals if m["recipe"]]
        complete = [m for m in planned if m["portion"]]
        families = [planner.family(planner.library.recipes[m["recipe"]["id"]]) for m in planned]
        days_total = len(plan["days"])
        counted_days = [d for d in plan["days"] if d.get("day_totals") and d["day_totals"]["counted"] == d["day_totals"]["meals"]
                        and d["day_totals"]["meals"] and d["day_totals"]["energy"] is not None]
        in_band = [d for d in counted_days if target and target[0] * (1 - ENERGY_BAND) <= d["day_totals"]["energy"] <= target[1] * (1 + ENERGY_BAND)]
        protein_ok = [d for d in counted_days if protein and d["day_totals"]["protein"] is not None
                      and d["day_totals"]["protein"] >= PROTEIN_FLOOR * protein]
        both = [d for d in in_band if d in protein_ok]
        found = violations(planner, arguments, plan)
        all_violations += found
        weeks.append({"meals_slots": len(meals), "meals_planned": len(planned), "meals_complete": len(complete),
                      "days": days_total, "days_fully_counted": len(counted_days), "days_in_energy_band": len(in_band),
                      "days_protein_ok": len(protein_ok), "days_both": len(both),
                      "unique_families": len(set(families)), "repeated_meals": len(families) - len(set(families)),
                      "violations": len(found), "families": sorted(set(families))})
    seen = [f for w in weeks for f in w["families"]]
    return {"id": profile["display_name"], "diet": profile["diet"], "keto": profile["keto"], "target": target, "protein_g": protein,
            "seconds": round(time.time() - started, 2), "weeks": weeks, "violations": all_violations[:5],
            "violation_count": len(all_violations),
            "across_weeks": {"distinct_families": len(set(seen)), "family_slots": sum(w["meals_planned"] for w in weeks),
                             "reused_in_next_week": sum(len(set(weeks[i]["families"]) & set(weeks[i + 1]["families"])) for i in range(WEEKS - 1))}}


def summarise(rows: list[dict]) -> dict:
    def total(key: str) -> int:
        return sum(w[key] for r in rows for w in r["weeks"])
    with_target = [r for r in rows if r["target"]]
    day_total = sum(w["days"] for r in with_target for w in r["weeks"])
    return {
        "profiles": len(rows), "profiles_with_energy_target": len(with_target), "weeks_planned": sum(len(r["weeks"]) for r in rows),
        "hard_constraint_violations": sum(r["violation_count"] for r in rows),
        "empty_slots": total("meals_slots") - total("meals_planned"),
        "meals_planned": total("meals_planned"),
        "complete_nutrition_share": round(total("meals_complete") / max(total("meals_planned"), 1), 3),
        "days_fully_counted_share": round(sum(w["days_fully_counted"] for r in with_target for w in r["weeks"]) / max(day_total, 1), 3),
        "energy_band_hit_rate_all_days": round(sum(w["days_in_energy_band"] for r in with_target for w in r["weeks"]) / max(day_total, 1), 3),
        "protein_ok_rate_all_days": round(sum(w["days_protein_ok"] for r in with_target for w in r["weeks"]) / max(day_total, 1), 3),
        "energy_and_protein_rate_all_days": round(sum(w["days_both"] for r in with_target for w in r["weeks"]) / max(day_total, 1), 3),
        "unique_families_per_week_mean": round(sum(w["unique_families"] for r in rows for w in r["weeks"]) / max(sum(len(r["weeks"]) for r in rows), 1), 1),
        "repeated_meals_per_week_mean": round(sum(w["repeated_meals"] for r in rows for w in r["weeks"]) / max(sum(len(r["weeks"]) for r in rows), 1), 2),
        "distinct_over_3_weeks_mean": round(sum(r["across_weeks"]["distinct_families"] for r in rows) / len(rows), 1),
        "dishes_carried_week_to_week_mean": round(sum(r["across_weeks"]["reused_in_next_week"] for r in rows) / len(rows), 2),
        "seconds_per_profile_mean": round(sum(r["seconds"] for r in rows) / len(rows), 2),
    }


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    planner = build()
    rows = [evaluate_profile(planner, p) for p in PROFILES]
    pools = {}
    for p in PROFILES[:1]:
        pass
    library = planner.library
    complete = [rid for rid in library.recipes if library.nutrition_status(rid) == "complete" and library.per_serving(rid)
                and library.per_serving(rid)["basis"] == "serving"]
    inventory = {"recipes_total": len(library.recipes), "complete_per_serving": len(complete),
                 "lower_bound": sum(library.nutrition_status(r) == "lower_bound" for r in library.recipes),
                 "unknown": sum(library.nutrition_status(r) == "unknown" for r in library.recipes),
                 "pool_by_slot": {s: len(planner.pool(s)) for s in SLOTS},
                 "pool_by_slot_complete": {s: sum(1 for r in planner.pool(s) if r in set(complete)) for s in SLOTS}}
    # Eligible per slot and pattern for a plain adult with no other choice.
    for diet, eggs in (("vegetarian", False), ("vegetarian", True), ("vegan", False), ("non-vegetarian", True)):
        prefs = planner.preferences(diet=diet, eggs=eggs, everyday=True)
        pools[f"{diet}{'+egg' if eggs else ''}"] = {s: {"eligible": (n := sum(1 for r in planner.pool(s) if not planner.blockers(r, s, prefs))),
                                                         "complete": sum(1 for r in planner.pool(s) if not planner.blockers(r, s, prefs)
                                                                         and planner.library.nutrition_status(r) == "complete")}
                                                     for s in SLOTS}
    out = {"label": label, "inventory": inventory, "eligible_by_pattern": pools, "summary": summarise(rows), "profiles": rows}
    path = HERE / f"results_planner_{label}.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({"inventory": inventory, "eligible_by_pattern": pools, "summary": out["summary"]}, indent=1))
    print("written", path)


if __name__ == "__main__":
    main()
