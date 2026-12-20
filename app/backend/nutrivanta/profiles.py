"""Saved food preferences. The only thing this app keeps about a person.

Body details and yes/no health answers are used only for the energy estimate, keto days and plan warnings.
One profile per browser. The browser holds a random secret in an HttpOnly cookie; the database holds only its
hash, so reading the database does not let anyone open a profile as that person. It can hold age and yes/no health
answers, unencrypted and with no sign-in, so this demonstration asks for made-up details. No names of conditions or
medicines are taken. Nothing here is logged. A field is kept only if something in the app uses it.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from .assessment import ACTIVITY, assess
from .library import ASKS_EGG, ASKS_MEAT
from .planner import SLOTS, TIMES, Food, Planner, parse_terms, phrase
from .quality import fits

DB_PATH = Path(os.environ.get("NUTRIVANTA_PROFILE_DB", Path(__file__).resolve().parents[1] / "var" / "profiles.sqlite3"))
MAX_ITEMS = 30
# A word list, so not proof against every phrasing. It stops the obvious ways health details end up in a food box.
HEALTH = re.compile(
    r"\b(?:diabet\w*|hypertens\w*|blood|pressure|pregnan\w*|thyroid|cholesterol|disease|disorder|condition|cancer|"
    r"insulin|pcos|pcod|c?o?eliac|allerg\w*|intoleran\w*|medic\w*|tablets?|doctor|diagnos\w*|surgery|weight|"
    r"calories?|bmi|kg)\b", re.I)
SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id TEXT PRIMARY KEY, display_name TEXT NOT NULL, diet TEXT NOT NULL CHECK (diet IN ('vegetarian', 'vegan')),
    everyday INTEGER NOT NULL, max_minutes INTEGER NOT NULL, no_exclusions INTEGER NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS preference (
    profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('cuisine', 'favourite_food', 'favourite_dish', 'dislike', 'exclusion')),
    value TEXT NOT NULL, PRIMARY KEY (profile_id, kind, value));
CREATE TABLE IF NOT EXISTS meal (
    profile_id TEXT NOT NULL REFERENCES profile(id) ON DELETE CASCADE,
    slot TEXT NOT NULL CHECK (slot IN ('breakfast', 'lunch', 'snack', 'dinner')), time TEXT NOT NULL, eaten INTEGER NOT NULL,
    PRIMARY KEY (profile_id, slot));
CREATE TABLE IF NOT EXISTS about (
    profile_id TEXT PRIMARY KEY REFERENCES profile(id) ON DELETE CASCADE, data TEXT NOT NULL);
"""
# Everything added after the first version lives in `about`, so an existing database needs no rebuild.
HEALTH_FLAGS = ("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder")
ABOUT = {"eggs": False, "age": None, "sex": "", "height_cm": None, "weight_kg": None, "target_kg": None, "goal": "",
         "activity": "", "clinician_kcal": None,
         # Where the person lives, the regions they prefer (their words; the library may have no recipe for them) and the
         # cuisines they never want suggested. Location and cuisine preference are separate on purpose.
         "location": "", "regions": [], "excluded_cuisines": [], "keto": False, "make_ahead": False, "pantry": [],
         "health": dict.fromkeys(HEALTH_FLAGS, "not_asked")}
# Collected by an earlier version and used by nothing, so removed from anything already saved.
DROPPED = ("$.weight_date", "$.health.supplement")
LISTS = {"cuisine": "cuisines", "favourite_food": "favourite_foods", "favourite_dish": "favourite_dishes",
         "dislike": "dislikes", "exclusion": "exclusions"}


class Rejected(ValueError):
    """A value that must not be saved. The message never repeats what was typed."""


def clean_name(text: str) -> str:
    text = " ".join(text.split())
    if len(text) > 40 or re.search(r"[\d@<>]", text):
        raise Rejected("Use a short name without numbers or email addresses.")
    if HEALTH.search(text):
        raise Rejected("Don't put health details in your name.")
    return text


def clean_place(text: str) -> str:
    """A town, state or region name: words only, never an address, number or contact detail."""
    text = " ".join(text.split())
    if len(text) > 60 or re.search(r"[\d@<>/\\]", text) or (text and not re.fullmatch(r"[^\W\d_][^\W\d_ ,.'’-]*(?:[ ,.'’-]+[^\W\d_][^\W\d_ ,.'’-]*)*", text)):
        raise Rejected("Use a place or region name in words, such as a city or state, without numbers or an address.")
    return text


def clean_foods(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        value = " ".join(value.split()).lower()
        if not value:
            continue
        if HEALTH.search(value):
            raise Rejected("Enter food names only, such as peanut or dairy. Health and allergy details are not saved; "
                           "type just the food to leave out.")
        if len(value) > 40 or not re.fullmatch(r"[^\W\d_][^\d_@<>]*", value):
            raise Rejected("Each food must be a short name without numbers or symbols.")
        found = parse_terms(value)
        if not found:
            raise Rejected("One of the foods could not be read. Type its name in words.")
        out.extend(found)
    out = list(dict.fromkeys(out))
    if len(out) > MAX_ITEMS:
        raise Rejected(f"Keep each list to {MAX_ITEMS} foods or fewer.")
    return out


class ProfileStore:
    def __init__(self, path: Path = DB_PATH):
        self.path = Path(path)

    @staticmethod
    def key(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _open(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA secure_delete = ON")  # deleted choices are overwritten, not just unlinked
        db.executescript(SCHEMA)
        paths = ", ".join("?" * len(DROPPED))
        with db:
            db.execute(f"UPDATE about SET data = json_remove(data, {paths}) WHERE data != json_remove(data, {paths})",
                       DROPPED * 2)
        return db

    def load(self, token: str) -> dict | None:
        if not self.path.is_file():
            return None
        with closing(self._open()) as db:
            pid = self.key(token)
            row = db.execute("SELECT display_name, diet, everyday, max_minutes, no_exclusions FROM profile WHERE id = ?",
                             (pid,)).fetchone()
            if row is None:
                return None
            profile = {"display_name": row[0], "diet": row[1], "everyday": bool(row[2]), "max_minutes": row[3],
                       "no_exclusions": bool(row[4]), **{field: [] for field in LISTS.values()}}
            for kind, value in db.execute("SELECT kind, value FROM preference WHERE profile_id = ? ORDER BY rowid", (pid,)):
                profile[LISTS[kind]].append(value)
            meals = {slot: (time, bool(eaten)) for slot, time, eaten in
                     db.execute("SELECT slot, time, eaten FROM meal WHERE profile_id = ?", (pid,))}
            extra = db.execute("SELECT data FROM about WHERE profile_id = ?", (pid,)).fetchone()
        stored = json.loads(extra[0]) if extra else {}
        profile.update({key: stored.get(key, default) for key, default in ABOUT.items()})
        # A value an earlier version stored in another form is treated as not given.
        if profile["goal"] not in ("", "loss", "gain", "maintain"):
            profile["goal"] = ""
        if profile["activity"] not in ("", *ACTIVITY):
            profile["activity"] = ""
        profile["health"] = {k: profile["health"].get(k, "not_asked") for k in HEALTH_FLAGS}
        if stored.get("non_vegetarian"):
            profile["diet"] = "non-vegetarian"
        profile["times"] = {s: meals.get(s, (TIMES[s], True))[0] for s in SLOTS}
        profile["slots"] = [s for s in SLOTS if meals.get(s, (TIMES[s], True))[1]]
        return profile

    def save(self, token: str | None, profile: dict) -> str:
        """Replace the whole profile. An unknown token is never adopted: a new secret is issued instead."""
        if token is None or self.load(token) is None:
            token = secrets.token_urlsafe(32)
        pid = self.key(token)
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM profile WHERE id = ?", (pid,))
            db.execute("INSERT INTO profile VALUES (?, ?, ?, ?, ?, ?, ?)", (
                pid, profile["display_name"], "vegan" if profile["diet"] == "vegan" else "vegetarian", int(profile["everyday"]), profile["max_minutes"],
                int(profile["no_exclusions"]), date.today().isoformat()))
            db.executemany("INSERT INTO preference VALUES (?, ?, ?)",
                           [(pid, kind, value) for kind, field in LISTS.items() for value in profile[field]])
            db.executemany("INSERT INTO meal VALUES (?, ?, ?, ?)",
                           [(pid, s, profile["times"].get(s, TIMES[s]), int(s in profile["slots"])) for s in SLOTS])
            data = {key: profile.get(key, default) for key, default in ABOUT.items()}
            data["non_vegetarian"] = profile["diet"] == "non-vegetarian"
            db.execute("INSERT INTO about VALUES (?, ?)", (pid, json.dumps(data)))
        return token

    def delete(self, token: str) -> None:
        if self.path.is_file():
            with closing(self._open()) as db, db:
                db.execute("DELETE FROM profile WHERE id = ?", (self.key(token),))


def plan_arguments(profile: dict, request: dict, sent: set[str]) -> dict:
    """What the planner is asked for. Saved exclusions are added to every request, and a request may narrow the saved
    food pattern but never widen it; the other saved choices fill in whatever the request leaves unsaid."""
    out = dict(request)
    out["excluded"] = ", ".join(filter(None, [request.get("excluded", ""), *profile["exclusions"]]))
    order = ("vegan", "vegetarian", "non-vegetarian")
    out["diet"] = min(profile["diet"], request["diet"] if "diet" in sent else profile["diet"], key=order.index)
    out["eggs"] = profile["eggs"] and (request["eggs"] if "eggs" in sent else True)
    out["have"] = ", ".join(filter(None, [request.get("have", ""), *profile["pantry"]]))
    for field in ("everyday", "max_minutes", "times", "slots", "keto", "make_ahead"):
        if field not in sent:
            out[field] = profile[field]
    out.update(excluded_cuisines=profile["excluded_cuisines"], regions=profile["regions"])
    out.update(dislikes=profile["dislikes"], favourites=profile["favourite_foods"],
               favourite_ids=profile["favourite_dishes"], preferred_cuisines=profile["cuisines"])
    return out


def planning_arguments(profile: dict, request: dict, sent: set[str] | frozenset = frozenset()) -> tuple[dict, list[int] | None, dict]:
    """The planner's arguments for a saved profile, the energy target range and the assessment. One place, shared by the API and the
    evaluation, so both plan from the same inputs. The protein figure is the assessment's allowance, passed as a day-level target."""
    arguments = plan_arguments(profile, request, set(sent))
    assessment = assess(profile)
    target = assessment["target"]
    arguments["target"] = target and sum(target) / 2
    arguments["target_range"] = target
    arguments["protein_target"] = assessment.get("protein_g")
    return arguments, target, assessment


def blocked(profile: dict) -> str | None:
    """A reason not to suggest anything at all."""
    if "yes" in (profile["health"]["allergy"], profile["health"]["intolerance"]) and not profile["exclusions"]:
        return ("You told us you have a food allergy or intolerance but no food to leave out is saved, so no day was "
                "planned. Add the foods under Never include on your profile.")
    return None


# Why automated keto planning is off, said for the answer given. General diabetes food guidance is separate and stays on.
KETO_STOPS = {
    "diabetes": "Automated keto planning is off for anyone with diabetes, because this app does not know your type of diabetes "
                "or your medicines. With SGLT2 inhibitors (names ending in -gliflozin), very low carbohydrate eating can bring "
                "on ketoacidosis, even with near-normal blood sugar; with insulin or some tablets it can drop blood sugar. "
                "General diabetes food guidance is still shown. Do not change or stop any medicine; talk to your doctor.",
    "kidney": "With kidney disease, a keto diet needs individual advice about protein and minerals. Ask your doctor or dietitian.",
    "eating_disorder": "A restrictive diet is not planned where there is an eating disorder. Please speak with your care team.",
}


def keto_blocked(profile: dict | None) -> str | None:
    """Why no keto day is planned. Anything short of a clear 'no' to each question stops it."""
    if profile is None:
        return ("A keto day is only planned for a saved profile that has answered the age, medical-condition, medicine "
                "and pregnancy questions. Open Profile to set it up.")
    if profile["age"] is None:
        return "No keto day was planned: your age is not on your profile, and keto days are for adults only."
    for flag, reason in KETO_STOPS.items():
        if profile["health"][flag] == "yes":
            return f"No keto day was planned. {reason}"
    asked = ["condition", "medication", "diabetes", "kidney", "eating_disorder"] + (["pregnancy"] if profile["sex"] != "male" else [])
    if any(profile["health"][k] != "no" for k in asked):
        return ("No keto day was planned. A ketogenic diet can be unsafe with some medical conditions and medicines and "
                "in pregnancy or breastfeeding, and this app cannot judge that. Ask a doctor or dietitian first.")
    return None


def notices(profile: dict) -> list[str]:
    """What the suggestions do not take into account."""
    health, out = profile["health"], []
    if any(health[k] == "yes" for k in ("allergy", "intolerance")):
        out.append("Leaving foods out by name is not an allergy check. Read every label and ingredient list yourself.")
    elif any(health[k] in ("unknown", "not_asked") for k in ("allergy", "intolerance")):
        out.append("Food allergies and intolerances are not known for this profile, so none are assumed to be absent.")
    named = [label for key, label in (("condition", "a medical condition"), ("medication", "medicines"),
                                      ("pregnancy", "pregnancy or breastfeeding"),
                                      ("diabetes", "diabetes"), ("kidney", "kidney disease"), ("eating_disorder", "an eating disorder"))
             if health[key] == "yes"]
    if named:
        out.append(f"You told us about {', '.join(named)}. These suggestions do not take that into account; ask a doctor "
                   "or dietitian before changing how you eat.")
    return out


def conflicts(profile: dict, planner: Planner) -> list[str]:
    """Saved choices that contradict each other, and which one wins."""
    out = []
    excluded = [Food(t) for t in profile["exclusions"]]
    disliked = [Food(t) for t in profile["dislikes"]]
    vegan = profile["diet"] == "vegan"
    pattern = (profile["diet"], profile["eggs"] and not vegan)

    def clash(favourite: str, other: Food) -> bool:
        return other.in_line(phrase(favourite)) or Food(favourite).in_line(phrase(other.text))

    for favourite in profile["favourite_foods"]:
        for food in excluded:
            if clash(favourite, food):
                out.append(f"“{favourite}” is a favourite, but you never include {food.text}. It stays left out.")
        for food in disliked:
            if clash(favourite, food):
                out.append(f"“{favourite}” is a favourite and {food.text} is a dislike. Change one of them.")
        meat, egg = ASKS_MEAT.search(favourite), ASKS_EGG.search(favourite)
        if (meat and profile["diet"] != "non-vegetarian") or (egg and not pattern[1]):
            out.append(f"“{favourite}” is a favourite, but it is outside your food pattern. The food pattern wins.")
        elif vegan and Food("dairy").in_line(phrase(favourite)):
            out.append(f"“{favourite}” is a favourite, but your diet is vegan. The vegan setting wins.")
    for rid in profile["favourite_dishes"]:
        r = planner.library.recipes.get(rid)
        if r is None:
            out.append("A saved favourite dish is no longer in the library.")
            continue
        why = [f"it names or may contain {f.text}" for f in excluded if planner.names(rid, f)]
        if excluded and planner.unconfirmed(r):
            why.append("some of its contents are not known")
        if not fits(r, *pattern):
            why.append("it is not vegan by ingredient names" if vegan else "it is outside your food pattern")
        if why:
            out.append(f"“{r['title']}” is a favourite but will not be suggested: {'; '.join(why)}.")
    out.extend(region_notes(profile, planner))
    return out


def region_notes(profile: dict, planner: Planner) -> list[str]:
    """What the library can and cannot do for the regions and cuisines saved. Said plainly, never guessed."""
    out = []
    matched = planner.region_labels(profile["regions"])
    missing = [name for name, label in matched.items() if label is None]
    if missing:
        out.append(f"No recipe in the library is labelled {', '.join(missing)}, so those regions cannot be matched. "
                   "They are saved but change nothing.")
    for name, label in matched.items():
        if label and label not in ("Indian",):
            count = sum(label in r["cuisines"] for r in planner.library.recipes.values())
            out.append(f"“{name}” matches the library label “{label}” ({count} recipes).")
    barred = planner.expand_excluded(profile["excluded_cuisines"])
    if barred:
        count = sum(bool(barred & set(r["cuisines"])) for r in planner.library.recipes.values())
        out.append(f"Never suggested: {', '.join(profile['excluded_cuisines'])}"
                   f"{' (including its state labels)' if 'South Indian' in barred else ''}. {count} recipes are ruled out of plans.")
    return out
