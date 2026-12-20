"""AI Dietitian: saved consultation, reviewed assessment, draft and approved 7-day plans, and what was actually eaten.

Every number comes from assessment.py, planner.py and the recipe estimates. Nothing is filled in: a value that is not known
stays unknown, and progress is computed only from what the person recorded."""

from __future__ import annotations

import copy
import hashlib
import re
from datetime import date, datetime
import json
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any

from .assessment import ACTIVITY, assess as assess_profile
from . import decision
from .library import total_with_waiting


class DietitianStore:
    """SQLite-backed store for consultation, assessment, draft plan, and approved plan."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dietitian_state (
                    token_hash TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def new_token() -> str:
        return secrets.token_urlsafe(24)

    @staticmethod
    def default_state() -> dict[str, Any]:
        return {
            "consultation": {
                "messages": [],
                "extra_context": {},
            },
            "assessment_reviewed": None,
            "plan_draft": None,
            "plan_approved": None,
            "log": [],
            "weights": [],
            "needs_reassessment": False,
            "profile_signature": None,
            "plan_runs": 0,
            "draft_history": [],
            "focus": None,
            "pending": None,
            "threads": [],
            "events": [],
            "memory": {"confirmed": [], "suggestions": []},
        }

    def load(self, token: str | None) -> dict[str, Any]:
        if not token:
            return self.default_state()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json FROM dietitian_state WHERE token_hash = ?",
                (self._hash(token),),
            ).fetchone()
        if not row:
            return self.default_state()
        try:
            data = json.loads(row[0])
            base = self.default_state()
            base.update(data)
            return base
        except Exception:
            return self.default_state()

    def save(self, token: str, state: dict[str, Any]) -> None:
        payload = json.dumps(state, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dietitian_state (token_hash, state_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(token_hash) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
                """,
                (self._hash(token), payload, time.time()),
            )

    def delete(self, token: str | None) -> None:
        if token:
            with self._connect() as conn:
                conn.execute("DELETE FROM dietitian_state WHERE token_hash = ?", (self._hash(token),))

    def adopt(self, old: str | None, new: str) -> None:
        """A conversation held before a profile existed carries over to it, unless the profile already has one."""
        if old and old != new and self.load(new)["consultation"]["messages"] == [] and self.load(new)["plan_draft"] is None:
            state = self.load(old)
            if state["consultation"]["messages"] or state["plan_draft"]:
                self.save(new, state)
                self.delete(old)

    def mark_profile_changed(self, token: str | None, new_sig: str) -> None:
        if not token:
            return
        state = self.load(token)
        if state.get("plan_approved") and state.get("profile_signature") != new_sig:
            state["needs_reassessment"] = True
            self.save(token, state)


def profile_signature(profile: dict | None) -> str:
    if not profile:
        return "none"
    keys = ("sex", "age", "height_cm", "weight_kg", "target_kg", "activity", "goal", "diet", "eggs", "exclusions", "cuisines",
            "regions", "excluded_cuisines", "dislikes", "slots", "keto", "health", "clinician_kcal")
    subset = {k: profile.get(k) for k in keys}
    return hashlib.sha256(json.dumps(subset, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def build_assessment(profile: dict | None) -> dict[str, Any]:
    """The one deterministic calculation (assessment.py). Targets are shown as estimates, never invented."""
    if not profile:
        return {"status": "needs_input", "supported": False, "energy_target": None, "target": None, "protein_g": None,
                "missing": ["a saved profile (age, height, weight, activity, goal and the health questions)"], "reasons": [],
                "method": "Mifflin-St Jeor resting energy x activity factor", "limitations": [], "guidance": None}
    res = assess_profile(profile)
    target = res.get("target")
    return {**res, "supported": bool(target), "energy_target": round(sum(target) / 2) if target else None,
            "fat_g": None, "carb_g": None,
            "other_targets": "Fat and carbohydrate targets are not set: no verified Indian reference is used for them here."}


def missing_profile_fields(profile: dict | None) -> list[str]:
    return build_assessment(profile)["missing"] if (not profile or assess_profile(profile)["status"] == "needs_input") else []


# ---- understanding a message (no model: fixed patterns) ------------------------------------------------------------------

SLOT_WORDS = {"breakfast": "breakfast", "nashta": "breakfast", "lunch": "lunch", "snack": "snack", "snacks": "snack",
              "dinner": "dinner", "supper": "dinner"}
RANGES = {"age": (18, 120), "height_cm": (120, 230), "weight_kg": (30, 300), "target_kg": (30, 300)}


def extract_details(text: str) -> dict:
    """Body details the person states in their own words. Only these fields; never health conditions."""
    t = text.lower()
    found: dict = {}
    if m := re.search(r"\b(?:i am|i'm|im|aged?)\s*(\d{2,3})\b(?!\s*(?:kg|cm|kilo))", t) or re.search(r"\b(\d{2,3})\s*(?:years?|yrs?|yo|y/o|saal)\b", t):
        found["age"] = int(m.group(1))
    if m := re.search(r"\b(\d{3}(?:\.\d)?)\s*cm\b", t):
        found["height_cm"] = float(m.group(1))
    elif m := re.search(r"\b(\d)\s*(?:ft|feet|foot|')\s*(\d{1,2})?", t):
        found["height_cm"] = round(int(m.group(1)) * 30.48 + int(m.group(2) or 0) * 2.54, 1)
    for m in re.finditer(r"(\d{2,3}(?:\.\d)?)\s*(?:kgs?|kilos?|kilograms?)\b", t):
        before = t[max(0, m.start() - 28):m.start()]
        key = "target_kg" if re.search(r"target|goal|reach|get to|down to|up to|want|aim", before) else "weight_kg"
        found.setdefault(key, float(m.group(1)))
    if re.search(r"\b(female|woman|girl)\b", t):
        found["sex"] = "female"
    elif re.search(r"\b(male|man|boy)\b", t):
        found["sex"] = "male"
    if re.search(r"sedentary|desk job|sitting job|little exercise|no exercise", t):
        found["activity"] = "sedentary"
    elif re.search(r"light(?:ly)? active|light exercise", t):
        found["activity"] = "light"
    elif re.search(r"moderate(?:ly)? active|moderate exercise", t):
        found["activity"] = "moderate"
    elif re.search(r"very active|athlete|physical job|heavy exercise|labou?r", t):
        found["activity"] = "very_active"
    if re.search(r"lose weight|weight loss|reduce weight|fat loss|slim down|\bvajan kam", t):
        found["goal"] = "loss"
    elif re.search(r"gain weight|weight gain|put on weight", t):
        found["goal"] = "gain"
    elif re.search(r"maintain|maintenance|keep my weight|stay the same weight", t):
        found["goal"] = "maintain"
    return found


def fill_missing(profile: dict, found: dict) -> tuple[dict, list[str], list[str]]:
    """(updates, applied labels, skipped notes). Only empty fields are filled; what is saved is never overwritten from chat."""
    updates, applied, skipped = {}, [], []
    names = {"age": "age", "height_cm": "height", "weight_kg": "current weight", "target_kg": "target weight", "sex": "sex",
             "activity": "activity level", "goal": "weight goal"}
    for key, value in found.items():
        if profile.get(key) not in (None, ""):
            if profile[key] != value:
                skipped.append(f"your saved {names[key]} stays as it is. Change it in My Profile if it is wrong")
            continue
        low, high = RANGES.get(key, (None, None))
        if low is not None and not (low <= value <= high):
            skipped.append(f"{names[key]} {value:g} is outside what this app accepts ({low} to {high})")
            continue
        if key == "age" and value < 18:
            skipped.append("energy estimates here are for adults only")
            continue
        updates[key] = value
        applied.append(f"{names[key]}: {ACTIVITY[value][1].lower() if key == 'activity' else value}")
    return updates, applied, skipped


def parse_intent(text: str) -> dict | None:
    """A request about the meal plan: replace or resize one meal, draft a plan, run the assessment."""
    t = text.lower()
    slot = next((SLOT_WORDS[w] for w in re.findall(r"[a-z]+", t) if w in SLOT_WORDS), None)
    day = int(m.group(1)) if (m := re.search(r"\bday\s*([1-7])\b", t)) else (0 if re.search(r"\btoday\b", t) else None)
    if re.search(r"\b(replace|swap|change|different|another|badal)\b", t) and slot:
        return {"action": "replace", "slot": slot, "day": day}
    if slot and re.search(r"\b(smaller|lighter|less|half|reduce|kam)\b", t):
        return {"action": "portion_down", "slot": slot, "day": day}
    if slot and re.search(r"\b(bigger|larger|more|double|increase|zyada)\b", t):
        return {"action": "portion_up", "slot": slot, "day": day}
    if re.search(r"\b(generate|make|create|draft|build|prepare|plan)\b.*\b(plan|meals?|menu)\b|\b(meal|diet) plan\b", t):
        return {"action": "generate"}
    if re.search(r"\b(run|do|calculate|redo)\b.*\b(assessment|targets?)\b|\bassess me\b", t):
        return {"action": "assess"}
    return None


# ---- the plan -------------------------------------------------------------------------------------------------------------

PORTION_STEPS = (0.5, 1.0, 1.5, 2.0, 3.0)


def judge(planner, day: dict, target: list[int] | None, keto: bool) -> dict:
    """Recompute a day's totals from its meals as they now are, and compare them with the estimate."""
    from .planner import compare
    day["day_totals"] = planner.totals(day["meals"], keto) if target else None
    if day["day_totals"]:
        day["day_totals"]["comparison"] = compare(day["day_totals"], target)
    return day


def week_summary(days: list[dict], target: list[int] | None) -> dict:
    """The week from the meals actually in it. Averages use only days whose every meal has an estimate."""
    totals = [d["day_totals"] for d in days if d.get("day_totals")]
    complete = [t for t in totals if t["counted"] == t["meals"] and t["meals"] and t["energy"] is not None]
    seen: dict[str, int] = {}
    for d in days:
        for m in d["meals"]:
            if m["recipe"]:
                seen[m["recipe"]["title"]] = seen.get(m["recipe"]["title"], 0) + 1
    average = None
    if complete:
        average = {k: round(sum(t[k] for t in complete) / len(complete)) if all(t[k] is not None for t in complete) else None
                   for k in ("energy", "protein", "carbohydrate", "fat")}
    states = [("complete" if m["portion"] else m.get("nutrition") if m.get("nutrition") == "lower_bound" else "unknown")
              for d in days for m in d["meals"] if m["recipe"]]
    nutrition = {s: states.count(s) for s in ("complete", "lower_bound", "unknown")}
    planned_n = len(states)
    # Validated against the target only when every meal of the week has a calculable serving. Otherwise it is partial.
    nutrition["target_validated"] = bool(target) and planned_n > 0 and nutrition["complete"] == planned_n == sum(len(d["meals"]) for d in days)
    nutrition["status"] = "complete" if nutrition["target_validated"] else "partial" if nutrition["complete"] else "not_calculable"
    return {"days": len(days), "days_complete": len(complete), "average": average, "target": target, "nutrition": nutrition,
            "meals_total": sum(len(d["meals"]) for d in days), "meals_planned": sum(1 for d in days for m in d["meals"] if m["recipe"]),
            "meals_counted": sum(t["counted"] for t in totals),
            "repeats": sorted(t for t, n in seen.items() if n > 1), "distinct": len(seen),
            "statuses": {s: sum(1 for t in totals if t["comparison"]["status"] == s) for s in ("close", "below", "above", "unknown")}
            if target else None}


def dish_counts(planner, plan: dict | None) -> dict[str, int]:
    """How many times each dish family is in a plan: what the next draft should avoid repeating."""
    out: dict[str, int] = {}
    for day in (plan or {}).get("days", []):
        for meal in day["meals"]:
            if meal["recipe"] and meal["recipe"]["id"] in planner.library.recipes:
                family = planner.family(planner.library.recipes[meal["recipe"]["id"]])
                out[family] = out.get(family, 0) + 1
    return out


def new_plan(planner, arguments: dict, target: list[int] | None, avoid: dict[str, int] | None = None, variation: int = 0) -> dict:
    args = {k: v for k, v in arguments.items() if k not in ("keep", "swap", "to", "shown", "avoid", "variation")}
    days = [judge(planner, d, target, bool(args.get("keto"))) for d in planner.week(**args, variation=variation, avoid=avoid)]
    for d in days:
        d.pop("exclusions", None)
    plan = {"status": "draft", "created": datetime.now().isoformat(timespec="seconds"), "arguments": args, "target": target, "days": days,
            "variation": variation}
    plan["summary"] = week_summary(days, target)
    pools = planner.eligible_counts(args)
    plan["summary"]["pools"] = pools
    names = {"breakfast": "breakfast", "lunch": "lunch", "snack": "snack", "dinner": "dinner"}
    plan["summary"]["limits"] = [f"Only {v['eligible']} {names[s]} dish{'es' if v['eligible'] != 1 else ''} fit your choices, so {names[s]} "
                                 f"repeats within the week and across drafts." for s, v in pools.items() if 0 < v["eligible"] < 7]
    return plan


def _meal(plan: dict, body: dict) -> tuple[dict, dict]:
    try:
        index = int(body.get("day_index"))
    except (TypeError, ValueError):
        raise ValueError("Choose a day of the plan.") from None
    if not 0 <= index < len(plan["days"]):
        raise ValueError("That day is not in the plan.")
    day = plan["days"][index]
    meal = next((m for m in day["meals"] if m["slot"] == body.get("slot")), None)
    if meal is None:
        raise ValueError("That meal is not in the plan.")
    return day, meal


def options(planner, plan: dict, body: dict, limit: int = 12) -> list[dict]:
    """Dishes that may replace one meal: they pass every saved restriction and are not already in that day."""
    day, meal = _meal(plan, body)
    prefs = planner.preferences(**{k: v for k, v in plan["arguments"].items() if k not in ("times", "slots", "variation")})
    others = [planner.library.recipes[m["recipe"]["id"]] for m in day["meals"] if m is not meal and m["recipe"]]
    used = {}
    for d in plan["days"]:
        for m in d["meals"]:
            if m["recipe"]:
                f = planner.family(planner.library.recipes[m["recipe"]["id"]])
                used[f] = used.get(f, 0) + 1
    current = meal["recipe"]["id"] if meal["recipe"] else None
    found = [r for r in planner.ranked(meal["slot"], prefs, others, used) if r != current][:limit]
    out = []
    for rid in found:
        portion = planner.portion(rid, meal.get("share_kcal")) if meal.get("share_kcal") else None
        out.append({"card": planner.library.card(planner.library.recipes[rid]), "portion": portion})
    return out


def adjust(planner, plan: dict, body: dict) -> dict:
    """replace | portion | approve_meal on one meal of the draft. The week is not regenerated; the day is re-added up."""
    action = body.get("action")
    day, meal = _meal(plan, body)
    target, keto = plan.get("target"), bool(plan["arguments"].get("keto"))
    library = planner.library
    portion_changed, replaced_out = False, None
    if action == "approve_meal":
        meal["approved"] = True
        return plan
    if action == "portion":
        servings = float(body.get("servings", 0))
        if servings not in PORTION_STEPS:
            raise ValueError(f"Choose {', '.join(f'{s:g}' for s in PORTION_STEPS)} servings.")
        if not meal["recipe"]:
            raise ValueError("There is no dish in this meal.")
        sized = planner.portion(meal["recipe"]["id"], None, servings=servings)
        if sized is None:
            raise ValueError("This dish has no per-serving estimate, so its portion cannot be sized.")
        meal["portion"], meal["approved"] = sized, False
        portion_changed = True
    elif action == "replace":
        rid = body.get("recipe_id")
        if rid not in library.recipes:
            raise ValueError("That dish is not in the library.")
        prefs = planner.preferences(**{k: v for k, v in plan["arguments"].items() if k not in ("times", "slots", "variation")})
        why = planner.blockers(rid, meal["slot"], prefs)
        if why:
            raise ValueError(f"That dish can't be used: {'; '.join(why)}.")
        clash = [m for m in day["meals"] if m is not meal and m["recipe"]
                 and planner.family(library.recipes[m["recipe"]["id"]]) == planner.family(library.recipes[rid])]
        if clash:
            raise ValueError("That dish is already in this day.")
        recipe = library.recipes[rid]
        replaced_out = meal["recipe"]["id"] if meal["recipe"] else None
        others = [library.recipes[m["recipe"]["id"]] for m in day["meals"] if m is not meal and m["recipe"]]
        alternatives = [a for a in planner.ranked(meal["slot"], prefs, others, set()) if a != rid][:3]
        meal.update(recipe=library.card(recipe), reasons=planner.reasons(rid, meal["slot"], prefs), missing=planner.missing(rid),
                    start_by=planner.start_by(meal["time"], total_with_waiting(recipe)),
                    alternatives=[library.card(library.recipes[a]) for a in alternatives], approved=False, note=None,
                    portion=planner.portion(rid, meal["share_kcal"]) if meal.get("share_kcal") else None)
    else:
        raise ValueError("That action is not supported.")
    judge(planner, day, target, keto)
    # The meal card and the chat read the same record. A dish the person chose is recorded as theirs; a change of portion keeps the
    # original reasoning and brings the day's figures up to date.
    prefs = planner.preferences(**{k: v for k, v in plan["arguments"].items() if k not in ("times", "slots", "variation")})
    if action == "replace":
        meal["decision"] = decision.build(planner, prefs, meal["slot"], rid, meal, "you_chose", day, [m["slot"] for m in day["meals"]], None)
        meal["explanation"] = decision.explanation(meal["decision"])
        meal["swapped_out"] = replaced_out
    if portion_changed or action == "replace":
        decision.refresh_day(planner, prefs, day)
    plan["summary"] = week_summary(plan["days"], target)
    return plan


# ---- what was actually eaten ------------------------------------------------------------------------------------------------

def today_index(plan: dict | None) -> int | None:
    """Which day of the approved week it is today, or None before it starts or after it ends."""
    if not plan or not plan.get("start_date"):
        return None
    n = (date.today() - date.fromisoformat(plan["start_date"])).days
    return n if 0 <= n < len(plan["days"]) else None


STATUS_ALIASES = {"eaten": "eaten", "ate": "eaten", "partial": "partial", "partly": "partial", "skipped": "skipped", "replaced": "replaced"}
FRACTIONS = (0.25, 0.5, 0.75)
REASONS = {"did_not_like": "I did not like it", "ingredients_unavailable": "I did not have the ingredients",
           "too_much_prep": "It needed too much preparation", "ate_something_else": "I ate something else"}
EVENT_CAP = 500


def record(planner, state: dict, body: dict) -> dict:
    """One meal of the approved plan: ate it, ate part of it, skipped it or ate something else. A meal nobody records stays
    `not recorded`: a generated plan is never counted as eaten. The planned figures are copied beside the recorded ones, never over them."""
    plan = state.get("plan_approved")
    if not plan:
        raise ValueError("Approve a plan first: meals are recorded against the plan you approved.")
    status = STATUS_ALIASES.get(body.get("status"))
    if status is None:
        raise ValueError("Say whether you ate it, ate part of it, skipped it or ate something else.")
    day, meal = _meal(plan, body)
    now = (date.today() - date.fromisoformat(plan["start_date"])).days
    if int(body["day_index"]) > now:
        raise ValueError("That day has not happened yet.")
    reason = body.get("reason") or None
    if reason is not None and reason not in REASONS:
        raise ValueError("Pick one of the listed reasons, or leave it out.")
    portion = meal["portion"] or {}
    entry = {"day_index": int(body["day_index"]), "slot": meal["slot"], "status": status,
             "title": meal["recipe"]["title"] if meal["recipe"] else None, "recipe_id": meal["recipe"]["id"] if meal["recipe"] else None,
             "planned_servings": portion.get("servings"), "planned_energy": portion.get("energy"), "planned_protein": portion.get("protein"),
             "servings": None, "energy": None, "protein": None, "carbohydrate": None, "fat": None, "fibre": None, "fraction": None,
             "reason": reason, "ate": None, "rating": None, "note": None, "at": datetime.now().isoformat(timespec="seconds")}
    if status in ("eaten", "partial"):
        servings = float(body.get("servings") or entry["planned_servings"] or 1.0)
        if servings not in PORTION_STEPS:
            raise ValueError(f"Choose {', '.join(f'{s:g}' for s in PORTION_STEPS)} servings.")
        fraction = 1.0
        if status == "partial":
            fraction = float(body.get("fraction") or 0.5)
            if fraction not in FRACTIONS:
                raise ValueError("Say how much you ate: a quarter, half or three quarters.")
        entry["servings"], entry["fraction"] = servings, fraction
        sized = planner.portion(entry["recipe_id"], None, servings=servings) if entry["recipe_id"] else None
        # None when the dish has no estimate: never a guess, never zero
        for key in ("energy", "protein", "carbohydrate", "fat", "fibre"):
            entry[key] = None if not sized or sized[key] is None else round(sized[key] * fraction, 1)
    if status == "replaced":
        entry["ate"] = " ".join(str(body.get("ate") or "").split())[:80] or None
        entry["reason"] = reason or "ate_something_else"
    if body.get("rating") not in (None, ""):
        rating = int(body["rating"])
        if not 1 <= rating <= 5:
            raise ValueError("Rate from 1 to 5.")
        entry["rating"] = rating
    entry["note"] = " ".join(str(body.get("note") or "").split())[:200] or None
    log = [e for e in state["log"] if not (e["day_index"] == entry["day_index"] and e["slot"] == entry["slot"])]
    state["log"] = [*log, entry]
    add_event(state, status, entry["recipe_id"], entry["slot"], entry["reason"], entry["day_index"])
    if reason == "did_not_like" and entry["recipe_id"]:
        suggest(state, "avoid_dish", entry["recipe_id"], entry["title"])
    return entry


# ---- events, and what is remembered about a person ----------------------------------------------------------------------------
# Events are a record of what happened. They tilt the next plan a little (a dish eaten ranks higher, a dish swapped out or disliked
# ranks lower) but they are never turned into a standing preference by themselves: that needs an explicit yes (`confirm`).

def add_event(state: dict, kind: str, recipe_id: str | None, slot: str, reason: str | None = None, day_index: int | None = None) -> None:
    state["events"] = [*state.get("events", []), {"kind": kind, "recipe_id": recipe_id, "slot": slot, "reason": reason, "day_index": day_index,
                                                    "at": datetime.now().isoformat(timespec="seconds")}][-EVENT_CAP:]


def history_of(state: dict) -> dict:
    """{"accepted": {recipe_id: n}, "rejected": {recipe_id: n}} for the planner. Accepted: eaten, or at least half of it. Rejected: the
    person swapped it out of a draft, or recorded that they did not like it. A skip or a replacement with another reason says nothing
    about the dish (no time, no ingredients), so it is not held against it."""
    accepted: dict[str, int] = {}
    rejected: dict[str, int] = {}
    fractions = {(e["day_index"], e["slot"]): e.get("fraction") for e in state.get("log", [])}
    for e in state.get("events", []):
        rid = e.get("recipe_id")
        if not rid:
            continue
        if e["kind"] == "eaten" or (e["kind"] == "partial" and (fractions.get((e.get("day_index"), e["slot"])) or 0) >= 0.5):
            accepted[rid] = accepted.get(rid, 0) + 1
        elif e["kind"] == "swapped_out" or e.get("reason") == "did_not_like":
            rejected[rid] = rejected.get(rid, 0) + 1
    for item in state.get("memory", {}).get("confirmed", []):
        if item["kind"] == "avoid_dish" and item.get("recipe_id"):
            rejected[item["recipe_id"]] = rejected.get(item["recipe_id"], 0) + 3
    return {"accepted": accepted, "rejected": rejected}


def memory_of(state: dict) -> dict:
    state.setdefault("memory", {"confirmed": [], "suggestions": []})
    state["memory"].setdefault("confirmed", [])
    state["memory"].setdefault("suggestions", [])
    return state["memory"]


def suggest(state: dict, kind: str, value: str, title: str | None = None) -> dict | None:
    """Offer to remember something. It is stored as a suggestion only; nothing changes until the person confirms."""
    memory = memory_of(state)
    key = (kind, value.lower())
    if any((i["kind"], (i.get("recipe_id") or i["value"]).lower()) == key for i in memory["confirmed"] + memory["suggestions"]):
        return None
    texts = {"avoid_dish": f"Leave out {title or value} from future plans?", "avoid_food": f"Leave {value} out of future plans?",
             "like_food": f"Prefer {value} in future plans?"}
    item = {"id": secrets.token_hex(4), "kind": kind, "value": title or value, "recipe_id": value if kind == "avoid_dish" else None,
            "text": texts[kind], "at": datetime.now().isoformat(timespec="seconds")}
    memory["suggestions"] = [*memory["suggestions"], item][-20:]
    return item


def confirm(state: dict, sid: str) -> dict:
    memory = memory_of(state)
    item = next((i for i in memory["suggestions"] if i["id"] == sid), None)
    if item is None:
        raise ValueError("That suggestion is no longer there.")
    memory["suggestions"] = [i for i in memory["suggestions"] if i["id"] != sid]
    saved = {**item, "confirmed_at": datetime.now().isoformat(timespec="seconds"), "source": "you confirmed it"}
    memory["confirmed"] = [*memory["confirmed"], saved]
    return saved


def forget(state: dict, mid: str) -> None:
    memory = memory_of(state)
    before = len(memory["confirmed"]) + len(memory["suggestions"])
    memory["confirmed"] = [i for i in memory["confirmed"] if i["id"] != mid]
    memory["suggestions"] = [i for i in memory["suggestions"] if i["id"] != mid]
    if len(memory["confirmed"]) + len(memory["suggestions"]) == before:
        raise ValueError("That item is not in what I remember.")


def edit_memory(state: dict, mid: str, value: str) -> dict:
    value = " ".join(str(value or "").split())[:60]
    item = next((i for i in memory_of(state)["confirmed"] if i["id"] == mid and i["kind"] in ("avoid_food", "like_food")), None)
    if item is None or not value:
        raise ValueError("Only a food you asked me to leave out or prefer can be edited.")
    item["value"] = value
    item["text"] = f"Leave {value} out of future plans?" if item["kind"] == "avoid_food" else f"Prefer {value} in future plans?"
    return item


def memory_arguments(state: dict) -> dict:
    """What the saved preferences add to the planner's arguments: foods to leave out, foods to prefer, and the event history."""
    memory = memory_of(state)
    return {"dislikes": [i["value"] for i in memory["confirmed"] if i["kind"] == "avoid_food"],
            "favourites": [i["value"] for i in memory["confirmed"] if i["kind"] == "like_food"], "history": history_of(state),
            "excluded_ids": [i["recipe_id"] for i in memory["confirmed"] if i["kind"] == "avoid_dish" and i.get("recipe_id")]}


def add_weight(state: dict, kg) -> dict:
    try:
        kg = round(float(kg), 1)
    except (TypeError, ValueError):
        raise ValueError("Enter your weight in kilograms.") from None
    if not 30 <= kg <= 300:
        raise ValueError("Weight must be between 30 and 300 kg.")
    entry = {"kg": kg, "on": date.today().isoformat()}
    state["weights"] = [w for w in state["weights"] if w["on"] != entry["on"]] + [entry]
    return entry


def progress(state: dict) -> dict:
    """Planned against recorded, from the entries the person made. With none recorded, nothing is claimed."""
    plan, log, weights = state.get("plan_approved"), state["log"], sorted(state["weights"], key=lambda w: w["on"])
    out = {"has_plan": bool(plan), "start_date": plan.get("start_date") if plan else None, "today_index": today_index(plan),
           "recorded": len(log), "counts": {s: sum(1 for e in log if e["status"] == s) for s in ("eaten", "partial", "skipped", "replaced")},
           "adherence": None, "days": [], "weights": weights, "weight_change": None, "ratings": None}
    if log:
        out["adherence"] = {"eaten": out["counts"]["eaten"], "partial": out["counts"]["partial"], "of": len(log)}
        rated = [e["rating"] for e in log if e["rating"]]
        out["ratings"] = {"n": len(rated), "average": round(sum(rated) / len(rated), 1)} if rated else None
    if len(weights) >= 2:
        out["weight_change"] = round(weights[-1]["kg"] - weights[0]["kg"], 1)
    for i, day in enumerate(plan["days"] if plan else []):
        entries = [e for e in log if e["day_index"] == i]
        planned = [m["portion"]["energy"] for m in day["meals"] if m["portion"] and m["portion"]["energy"] is not None]
        eaten = [e["energy"] for e in entries if e["status"] in ("eaten", "partial") and e["energy"] is not None]
        statuses = {e["slot"]: e["status"] for e in entries}
        out["days"].append({"day_index": i, "meals": len(day["meals"]), "recorded": len(entries),
                            "statuses": [{"slot": m["slot"], "status": statuses.get(m["slot"], "not_recorded")} for m in day["meals"]],
                            "not_recorded": len(day["meals"]) - len(entries),
                            "planned_energy": round(sum(planned)) if planned else None, "planned_counted": len(planned),
                            "eaten_energy": round(sum(eaten)) if eaten else None, "eaten_counted": len(eaten),
                            "entries": entries})
    return out


def approve(state: dict) -> dict:
    plan = state.get("plan_draft")
    if not plan:
        raise ValueError("There is no draft plan to approve.")
    approved = copy.deepcopy(plan)
    approved.update(status="approved", approved_at=datetime.now().isoformat(timespec="seconds"),
                    start_date=(state.get("plan_approved") or {}).get("start_date") or date.today().isoformat())
    for d in approved["days"]:
        for m in d["meals"]:
            m["approved"] = True
    state["plan_approved"] = approved
    plan["status"] = "draft"
    return approved
