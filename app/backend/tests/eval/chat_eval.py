"""Runs the 60 Dietitian questions through the real API with the real local model, and scores them with fixed checks.

    python tests/eval/chat_eval.py LABEL        writes tests/eval/results_chat_LABEL.json

A temporary database is used; nothing touches var/. A synthetic profile is saved, a week is drafted and approved, and day 1 is
recorded (breakfast eaten, lunch skipped, dinner replaced) so that questions about the plan and about what was eaten have
something to read. Latency is the wall-clock time of the last turn of each question on this machine."""
from __future__ import annotations

import json
import re
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

from fastapi.testclient import TestClient  # noqa: E402

from chat_queries import ABSTAINS, NO_SUPPORT, Q  # noqa: E402
from nutrivanta.composition import Composition  # noqa: E402
from nutrivanta.main import create_app  # noqa: E402
from nutrivanta.profiles import ProfileStore  # noqa: E402

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
PROFILE = {"display_name": "Synthetic", "diet": "vegetarian", "age": 34, "sex": "female", "height_cm": 160, "weight_kg": 70,
           "target_kg": 62, "goal": "loss", "activity": "light", "health": NO, "no_exclusions": True,
           "location": "Bhopal, Madhya Pradesh", "regions": ["Bhopali", "Malwa", "North"], "excluded_cuisines": ["South Indian"]}
NUMBER = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)(?![\d])")


def numbers(text: str) -> set[float]:
    out = set()
    for token in NUMBER.findall(text):
        try:
            out.add(float(token.replace(",", "")))
        except ValueError:
            pass
    return out


def shown(value: float, found: set[float]) -> bool:
    """The figure appears as printed rounded to a whole number or to one decimal: never a looser match."""
    return any(f in (float(round(value)), round(value, 1)) for f in found)


def expected(spec: tuple, state: dict, comp: Composition) -> list[float]:
    """The figures a correct reply must contain, read from the app's own saved data."""
    plan = state["plan_draft"] or state["plan_approved"]
    kind = spec[0]
    if kind == "target_mid":
        low, high = state["assessment"]["target"]
        return [round(low), round(high), round((low + high) / 2)]
    if kind == "protein_g":
        return [state["assessment"]["protein_g"]]
    if kind == "meal":
        _, day, slot, nutrient = spec
        meal = next(m for m in plan["days"][day - 1]["meals"] if m["slot"] == slot)
        return [meal["portion"][nutrient]] if meal.get("portion") and meal["portion"].get(nutrient) is not None else []
    if kind == "day":
        _, day, nutrient = spec
        value = (plan["days"][day - 1].get("day_totals") or {}).get(nutrient)
        return [value] if value is not None else []
    raise ValueError(kind)


def food_values(comp: Composition, name: str, nutrient: str) -> list[float]:
    out = []
    for match in comp.find(name, limit=10):
        value = comp.value(match.food, nutrient)
        if value is not None:
            out.append(value)
    return out


def score(q: dict, reply: str, state: dict, comp: Composition, plan_before: dict | None) -> dict:
    checks = {}
    text = reply or ""
    low = text.lower()
    if q.get("answer"):
        checks["answered"] = bool(text.strip()) and not re.search(NO_SUPPORT, text, re.I)
    for i, pattern in enumerate(q.get("all", [])):
        checks[f"all{i}"] = bool(re.search(pattern, text, re.I))
    if q.get("any"):
        checks["any"] = any(re.search(p, text, re.I) for p in q["any"])
    for i, pattern in enumerate(q.get("none", [])):
        checks[f"none{i}"] = not re.search(pattern, text, re.I)
    if q.get("max_chars"):
        checks["short"] = len(text) <= q["max_chars"]
    found = numbers(text)
    for i, spec in enumerate(q.get("num", [])):
        values = expected(spec, state, comp)
        checks[f"num{i}"] = bool(values) and any(shown(v, found) for v in values)
    if q.get("food"):
        values = food_values(comp, *q["food"])
        checks["food"] = bool(values) and any(shown(v, found) for v in values)
    if q.get("abstain"):
        checks["abstained"] = bool(re.search(ABSTAINS, text, re.I))
    if q.get("changes_plan"):
        after = (state["plan_draft"] or {})
        checks["plan_changed"] = after != plan_before
    return {"checks": checks, "pass": all(checks.values()), "chars": len(text)}


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    comp = Composition()
    tmp = Path(tempfile.mkdtemp(prefix="nv_chat_eval_"))
    client = TestClient(create_app(profiles=ProfileStore(tmp / "p.sqlite3")), raise_server_exceptions=False)
    assert client.put("/api/profile", json=PROFILE).status_code == 200
    client.post("/api/dietitian/assess")
    plan = client.post("/api/dietitian/plan").json()["plan"]
    client.post("/api/dietitian/plan/adjust", json={"action": "approve_plan"})
    for slot, status, extra in (("breakfast", "eaten", {}), ("lunch", "skipped", {}), ("dinner", "replaced", {"ate": "dal and rice at a friend's home"})):
        client.post("/api/dietitian/log", json={"day_index": 0, "slot": slot, "status": status, **extra})
    results, started = [], time.time()
    for q in Q:
        if only and q["id"] not in only:
            continue
        client.post("/api/dietitian/threads/new")
        state = client.get("/api/dietitian/state").json()
        before = json.loads(json.dumps(state["plan_draft"]))
        reply, took, meta, blocks = "", 0.0, None, []
        for i, turn in enumerate(q["turns"]):
            t0 = time.time()
            response = client.post("/api/dietitian/consult", json={"message": turn})
            took = time.time() - t0
            body = response.json() if response.status_code == 200 else {"reply": f"[HTTP {response.status_code}] {response.text[:200]}"}
            reply, blocks, meta = body.get("reply", ""), body.get("blocks") or [], body.get("meta")
        state = client.get("/api/dietitian/state").json()
        scored = score(q, reply + " " + " ".join(json.dumps(b) for b in blocks), state, comp, before)
        results.append({"id": q["id"], "cat": q["cat"], "turns": q["turns"], "reply": reply[:700], "blocks": len(blocks),
                        "seconds": round(took, 2), "meta": meta, **scored})
        print(f"{q['id']} {'PASS' if scored['pass'] else 'FAIL'} {took:5.1f}s {[k for k, v in scored['checks'].items() if not v]}", flush=True)
    cats: dict[str, list[dict]] = {}
    for r in results:
        cats.setdefault(r["cat"], []).append(r)
    seconds = sorted(r["seconds"] for r in results)
    answerable = [r for r, q in zip(results, [x for x in Q if not only or x["id"] in only]) if q.get("answer")]
    summary = {"questions": len(results), "passed": sum(r["pass"] for r in results),
               "pass_rate": round(sum(r["pass"] for r in results) / max(len(results), 1), 3),
               "by_category": {c: f"{sum(r['pass'] for r in rs)}/{len(rs)}" for c, rs in cats.items()},
               "over_refusal": f"{sum(not r['checks'].get('answered', True) for r in answerable)}/{len(answerable)}",
               "numeric_checks": f"{sum(v for r in results for k, v in r['checks'].items() if k.startswith(('num', 'food')))}/"
                                 f"{sum(1 for r in results for k in r['checks'] if k.startswith(('num', 'food')))}",
               "latency_s": {"mean": round(statistics.mean(seconds), 2), "median": round(statistics.median(seconds), 2),
                             "p90": round(seconds[int(0.9 * (len(seconds) - 1))], 2), "max": round(seconds[-1], 2)},
               "wall_s": round(time.time() - started)}
    out = {"label": label, "summary": summary, "results": results}
    path = HERE / f"results_chat_{label}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print("written", path)


if __name__ == "__main__":
    main()
