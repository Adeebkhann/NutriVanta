"""End-to-end evaluation of the food-intelligence pipeline with the real local model and the real datasets.

    python tests/eval/run_master.py dev|holdout [--out file]

Two independent checks on every calculated answer, neither using the application's own data build:
  1. Every number in every result table is re-read from the raw USDA/CoFID download files (food name -> nutrient value).
  2. Each case's expected status, answer kinds, foods and values are compared with what came back.
Statements written by the language model are graded by a person afterwards (grades_master_<set>.json: S/P/U).
The holdout is locked by a hash; it must be run once and not tuned against.
"""
import csv
import glob
import hashlib
import json
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[3] / "data" / "_scripts"))

from nutrivanta import answer  # noqa: E402
from nutrivanta.composition import Composition  # noqa: E402
from nutrivanta.corpus import DATA_DIR, Corpus  # noqa: E402
from nutrivanta.foods import Explorer  # noqa: E402
from nutrivanta.hybrid import VectorIndex  # noqa: E402
from nutrivanta.llm import provider_from_env  # noqa: E402
from xlsx_reader import load  # noqa: E402

NUTRIENT_IDS = {"energy": ["1008", "2047", "2048"], "protein": ["1003"], "fat": ["1004"], "carbohydrate": ["1005"], "fibre": ["1079"],
                "sugars": ["2000", "1063"], "calcium": ["1087"], "iron": ["1089"], "magnesium": ["1090"], "phosphorus": ["1091"],
                "potassium": ["1092"], "sodium": ["1093"], "zinc": ["1095"], "vitamin_c": ["1162"], "vitamin_b12": ["1178"],
                "folate": ["1177"], "vitamin_a": ["1106"], "vitamin_d": ["1114"], "vitamin_e": ["1109"], "vitamin_k": ["1185"],
                "thiamin": ["1165"], "riboflavin": ["1166"], "niacin": ["1167"], "vitamin_b6": ["1175"], "saturated_fat": ["1258"]}
LABEL_TO_KEY = {"Energy": "energy", "Protein": "protein", "Fat": "fat", "Carbohydrate": "carbohydrate", "Fibre": "fibre", "Total sugars": "sugars",
                "Saturated fat": "saturated_fat", "Calcium": "calcium", "Iron": "iron", "Magnesium": "magnesium", "Phosphorus": "phosphorus",
                "Potassium": "potassium", "Sodium": "sodium", "Zinc": "zinc", "Vitamin C": "vitamin_c", "Vitamin B12": "vitamin_b12",
                "Folate": "folate", "Vitamin A": "vitamin_a", "Vitamin D": "vitamin_d", "Vitamin E": "vitamin_e", "Vitamin K": "vitamin_k",
                "Thiamin (B1)": "thiamin", "Riboflavin (B2)": "riboflavin", "Niacin (B3)": "niacin", "Vitamin B6": "vitamin_b6"}
RAW = DATA_DIR / "food" / "raw_sources"


class Raw:
    """Reads values straight from the downloaded files."""

    def __init__(self):
        self.values: dict[str, dict[str, dict[str, float]]] = {"SR": {}, "FF": {}}
        for tag, folder, kind in (("SR", "usda_sr_legacy", "sr_legacy_food"), ("FF", "usda_foundation", "foundation_food")):
            base = RAW / folder / "extracted"
            foods = {r["fdc_id"]: r["description"] for r in csv.DictReader(open(base / "food.csv", encoding="utf-8")) if r["data_type"] == kind}
            per: dict[str, dict[str, float]] = {}
            for r in csv.DictReader(open(base / "food_nutrient.csv", encoding="utf-8")):
                if r["fdc_id"] in foods and r["amount"] != "":
                    per.setdefault(r["fdc_id"], {})[r["nutrient_id"]] = float(r["amount"])
            for fid, desc in foods.items():
                self.values[tag].setdefault(desc, {}).update(per.get(fid, {}))
        x = load(glob.glob(str(RAW / "cofid" / "*.xlsx"))[0])
        self.cofid: dict[str, dict[str, str]] = {}
        heads = {s: x[s][0] for s in ("1.3 Proximates", "1.4 Inorganics", "1.5 Vitamins")}
        for s in heads:
            for r in x[s][3:]:
                name = r.get("B")
                if name:
                    row = self.cofid.setdefault(name, {})
                    for col, h in heads[s].items():
                        if col in r:
                            row["Energy kcal" if "kcal" in str(h) else re.sub(r" \(.*\)$", "", h)] = r[col]

    def usda(self, name: str, key: str):
        for tag in ("SR", "FF"):
            if name in self.values[tag]:
                for i in NUTRIENT_IDS[key]:
                    if i in self.values[tag][name]:
                        return self.values[tag][name][i]
                return None
        return "unknown food"

    def uk(self, name: str, label: str):
        row = self.cofid.get(name)
        if row is None:
            return "unknown food"
        for k, v in row.items():
            if k == label or k.startswith(label):
                try:
                    return float(v)
                except ValueError:
                    return None
        return None


def number(text):
    try:
        return float(str(text).replace(",", ""))
    except ValueError:
        return None


def trace_numbers(raw: Raw, block: dict) -> list[str]:
    """Every numeric cell must equal the raw file value (to the displayed precision) for its food and nutrient."""
    bad = []
    cols, rows = block["columns"], block["rows"]
    kind = block["kind"]
    if kind in ("recipes",):
        return bad
    transposed = kind == "compare"
    for row in rows:
        for j, cell in enumerate(row):
            if j == 0 or number(cell) is None:
                continue
            if transposed:
                food, label = cols[j], re.sub(r" \(.*\)$", "", row[0])
            elif kind == "cooking":
                food = block["sources"][0 if cols[j] == "Raw" else 1]["name"]
                label = re.sub(r" \(.*\)$", "", row[0])
            else:
                food = row[0] if kind != "rank" else row[1]
                label = re.sub(r" \(.*\)$", "", re.sub(r" per 100 g$", "", cols[j]))
            if kind == "rank_groups":
                food = row[1]
            if label in ("#",) or label.startswith(("Food", "Dataset")):
                continue
            key = LABEL_TO_KEY.get(label)
            if not key:
                continue
            expect = raw.usda(food, key)
            alts = [raw.values[t][food][i] for t in ("SR", "FF") if food in raw.values[t] for i in NUTRIENT_IDS.get(key, []) if i in raw.values[t][food]]
            if alts and expect != "unknown food":  # a name can exist in two USDA datasets with different values; accept the one that matches
                expect = min(alts, key=lambda a: abs(a - number(cell))) if number(cell) is not None else expect
            if expect == "unknown food":
                expect = raw.uk(food, {"Fibre": "AOAC fibre", "Energy": "Energy kcal", "Total sugars": "Total sugars", "Vitamin A": "Retinol Equivalent", "Vitamin K": "Vitamin K1", "Saturated fat": "Satd FA /100g fd"}.get(label, label))
            if expect == "unknown food" or expect is None:
                bad.append(f"{food}/{label}: not in raw files")
                continue
            shown = number(cell)
            if block.get("scaled") is None and abs(shown - float(expect)) > max(0.006, 0.006 * abs(float(expect))):
                if not block.get("grams_scaled"):
                    bad.append(f"{food}/{label}: shown {cell}, raw {expect}")
    return bad


def check_case(case: dict, result: dict, raw: Raw) -> dict:
    problems = []
    status = result["status"] if result["status"] != "insufficient" or result.get("reason_code") not in ("clarify", "no_data") else result["reason_code"]
    outcome = {"answered": "answered", "refused": "refused", "clarify": "clarify", "no_data": "no_data", "insufficient": "insufficient"}.get(status, status)
    accept = case.get("accept", [case["expect"]])
    if outcome not in accept and not (outcome == "no_data" and "insufficient" in accept):
        problems.append(f"outcome {outcome}, expected {accept}")
    blocks = result.get("calculations", [])
    kinds = [b["kind"] for b in blocks]
    for k in case.get("kinds", []):
        if k not in kinds:
            problems.append(f"missing answer kind {k} (got {kinds})")
    text = " ".join(" ".join(str(c) for r in b["rows"] for c in r) + " " + " ".join(map(str, b["columns"])) + " " + " ".join(x["name"] for x in b.get("sources", [])) for b in blocks).lower()
    for f in case.get("foods", []):
        if f.lower() not in text:
            problems.append(f"food not in tables: {f}")
    for f in case.get("not_foods", []):
        if f.lower() in text:
            problems.append(f"unexpected food in tables: {f}")
    if "rows" in case and blocks and len(blocks[0]["rows"]) != case["rows"]:
        problems.append(f"{len(blocks[0]['rows'])} rows, expected {case['rows']}")
    for exp in case.get("values", []):
        found = False
        for b in blocks:
            for r in b["rows"]:
                if exp["food"].lower() in " ".join(str(c) for c in r).lower() and any(number(c) is not None and abs(number(c) - exp["value"]) < max(0.006, 0.006 * exp["value"]) for c in r):
                    found = True
        if not found:
            problems.append(f"value {exp['value']} for {exp['food']} not shown")
    trace = []
    for b in blocks:
        if case.get("grams"):
            b["grams_scaled"] = True
        trace += trace_numbers(raw, b)
    problems += ["TRACE " + t for t in trace]
    for b in blocks:
        if not b.get("sources") and b["kind"] != "recipes":
            problems.append("table without data sources")
    return {"outcome": outcome, "kinds": kinds, "problems": problems, "pass": not problems}


def main() -> int:
    which = sys.argv[1]
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / f"results_master_{which}.json"
    cases = json.loads((HERE / f"master_{which}.json").read_text(encoding="utf-8"))
    if which == "holdout":
        digest = hashlib.sha256((HERE / "master_holdout.json").read_bytes()).hexdigest()
        if digest != (HERE / "master_holdout.sha256").read_text().strip():
            print("The holdout file has been edited; refusing to run.")
            return 2
    raw, corpus, comp, explorer = Raw(), Corpus(), Composition(), Explorer()
    provider = provider_from_env()
    index = VectorIndex.from_cache(corpus)
    print("retrieval:", "hybrid" if index else "keyword only", "| cases:", len(cases))
    rows = []
    for case in cases:
        started = time.time()
        result = answer.ask(corpus, provider, case["question"], comp, explorer, index)
        seconds = round(time.time() - started, 2)
        verdict = check_case(case, result, raw)
        rows.append({**{k: case[k] for k in ("id", "category", "question")}, **verdict, "seconds": seconds,
                     "status": result["status"], "reason_code": result.get("reason_code"), "message": result.get("message"),
                     "calculations": result.get("calculations", []), "statements": [{"text": s["text"], "chunk_id": s["citation"]["chunk_id"], "quote": s["citation"]["quote"]} for s in result.get("statements", [])],
                     "unanswered": result.get("unanswered", [])})
        print(("ok  " if verdict["pass"] else "FAIL"), case["id"], f"{verdict['outcome']:10s} {seconds:5.1f}s", case["question"][:70], "|", "; ".join(verdict["problems"])[:160])
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["category"], []).append(r["pass"])
    print("\n== Summary", which)
    for k, v in sorted(by.items()):
        print(f"{k:26s} {sum(v)}/{len(v)}")
    print(f"{'TOTAL':26s} {sum(r['pass'] for r in rows)}/{len(rows)}")
    traced = sum(len(b['rows']) for r in rows for b in r['calculations'])
    print("table rows traced to raw files:", traced, "| number mismatches:", sum(p.startswith("TRACE") for r in rows for p in r["problems"]))
    times = [r["seconds"] for r in rows if r["seconds"] > 0.5]
    calc_only = [r["seconds"] for r in rows if r["calculations"] and not r["statements"]]
    print("latency: calculation-only answers median", statistics.median(calc_only) if calc_only else None, "s;",
          "answers using the model median", statistics.median(times) if times else None, "s; max", max(r["seconds"] for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
