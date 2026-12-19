"""Meal-planning quality report on synthetic profiles: pool sizes, nutrition completeness, three consecutive drafts.
Run from app/backend:  .venv/Scripts/python.exe -X utf8 -m tools.meal_report"""
import pathlib, sys, tempfile
from collections import Counter

from fastapi.testclient import TestClient
from nutrivanta.main import create_app
from nutrivanta.profiles import ProfileStore

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
BASE = dict(display_name="Synthetic", age=34, sex="female", height_cm=160, weight_kg=70, target_kg=62, goal="loss", activity="light",
            no_exclusions=True, health=NO)
PROFILES = {
    "veg, Bhopal demo (North/East/West/Central/Bhopali/Malwa, South excluded)": dict(diet="vegetarian", location="Bhopal, Madhya Pradesh",
        regions=["Bhopali", "Malwa", "Central", "North", "East", "West"], excluded_cuisines=["South Indian"]),
    "veg, no regional preference": dict(diet="vegetarian"),
    "egg-eating, North, South excluded": dict(diet="vegetarian", eggs=True, regions=["North"], excluded_cuisines=["South Indian"]),
    "non-veg, West": dict(diet="non-vegetarian", regions=["West"]),
}


def main() -> None:
    d = pathlib.Path(tempfile.mkdtemp())
    app = create_app(vector_index=None, profiles=ProfileStore(d / "p.sqlite3"))
    c = TestClient(app)
    planner = app.state.planner if hasattr(app.state, "planner") else None
    for name, extra in PROFILES.items():
        print(f"\n== {name}")
        c.put("/api/profile", json={**BASE, **extra})
        weeks = []
        for n in range(3):
            plan = c.post("/api/dietitian/plan").json()["plan"]
            ids = [[m["recipe"]["id"] if m["recipe"] else None for m in day["meals"]] for day in plan["days"]]
            flat = [i for day in ids for i in day if i]
            s = plan["summary"]
            weeks.append(set(flat))
            cats = Counter(m["slot"] for day in plan["days"] for m in day["meals"] if m["recipe"])
            zones = Counter(cu for day in plan["days"] for m in day["meals"] if m["recipe"] for cu in (m["recipe"]["cuisines"] or ["(none)"]))
            print(f"draft {n+1}: planned {s['meals_planned']}/{s['meals_total']} unique {len(set(flat))} repeats-in-week {len(flat)-len(set(flat))} "
                  f"slots {dict(cats)} nutrition {s['nutrition']}\n   cuisines {dict(zones)}")
            print("   ids", " | ".join(",".join(i[3:] if i else "-" for i in day) for day in ids))
            if n == 0:
                print("   eligible/complete/lower-bound per meal:", {k: (v["eligible"], v["complete"], v["lower_bound"]) for k, v in s["pools"].items()})
                for line in s["limits"]:
                    print("   limit:", line)
            gaps = Counter(m["note"] for day in plan["days"] for m in day["meals"] if not m["recipe"] and m["note"])
            for note, k in gaps.items():
                print(f"   unavailable x{k}: {note[:160]}")
        print("cross-week overlap 1&2", len(weeks[0] & weeks[1]), "2&3", len(weeks[1] & weeks[2]), "1&3", len(weeks[0] & weeks[2]),
              "distinct across 3", len(weeks[0] | weeks[1] | weeks[2]))


if __name__ == "__main__":
    main()
