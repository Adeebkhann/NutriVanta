"""Builds data/food/composition/foods.jsonl from the already-downloaded, licence-checked raw files.

Sources (all verified in data/reports/licence_audit.md):
  USDA FoodData Central SR Legacy 04/2018 (CC0), Foundation Foods 10/2026 (CC0), CoFID 2021 (OGL v3.0).
Every value is copied as published, per 100 g. Nothing is estimated, converted between datasets, or filled in.
Run:  python -X utf8 data/_scripts/build_composition.py
"""
import csv, glob, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from xlsx_reader import load  # noqa: E402

RAW = ROOT / "food" / "raw_sources"
OUT = ROOT / "food" / "composition"
OUT.mkdir(exist_ok=True)

# key -> (label, unit, USDA nutrient ids in order of preference, CoFID (sheet, column header prefix))
NUTRIENTS = {
    "energy": ("Energy", "kcal", ["1008", "2047", "2048"], ("1.3 Proximates", "Energy (kcal)")),
    "protein": ("Protein", "g", ["1003"], ("1.3 Proximates", "Protein")),
    "fat": ("Fat", "g", ["1004"], ("1.3 Proximates", "Fat")),
    "carbohydrate": ("Carbohydrate", "g", ["1005"], ("1.3 Proximates", "Carbohydrate")),
    "fibre": ("Fibre", "g", ["1079"], ("1.3 Proximates", "AOAC fibre")),
    "sugars": ("Total sugars", "g", ["2000", "1063"], ("1.3 Proximates", "Total sugars")),
    "saturated_fat": ("Saturated fat", "g", ["1258"], ("1.3 Proximates", "Satd FA /100g fd")),
    "calcium": ("Calcium", "mg", ["1087"], ("1.4 Inorganics", "Calcium")),
    "iron": ("Iron", "mg", ["1089"], ("1.4 Inorganics", "Iron")),
    "magnesium": ("Magnesium", "mg", ["1090"], ("1.4 Inorganics", "Magnesium")),
    "phosphorus": ("Phosphorus", "mg", ["1091"], ("1.4 Inorganics", "Phosphorus")),
    "potassium": ("Potassium", "mg", ["1092"], ("1.4 Inorganics", "Potassium")),
    "sodium": ("Sodium", "mg", ["1093"], ("1.4 Inorganics", "Sodium")),
    "zinc": ("Zinc", "mg", ["1095"], ("1.4 Inorganics", "Zinc")),
    "vitamin_c": ("Vitamin C", "mg", ["1162"], ("1.5 Vitamins", "Vitamin C")),
    "vitamin_b12": ("Vitamin B12", "µg", ["1178"], ("1.5 Vitamins", "Vitamin B12")),
    "folate": ("Folate", "µg", ["1177"], ("1.5 Vitamins", "Folate")),
    "vitamin_a": ("Vitamin A", "µg", ["1106"], ("1.5 Vitamins", "Retinol Equivalent")),
    "vitamin_d": ("Vitamin D", "µg", ["1114"], ("1.5 Vitamins", "Vitamin D")),
    "vitamin_e": ("Vitamin E", "mg", ["1109"], ("1.5 Vitamins", "Vitamin E")),
    "vitamin_k": ("Vitamin K", "µg", ["1185"], ("1.5 Vitamins", "Vitamin K1")),
    "thiamin": ("Thiamin (B1)", "mg", ["1165"], ("1.5 Vitamins", "Thiamin")),
    "riboflavin": ("Riboflavin (B2)", "mg", ["1166"], ("1.5 Vitamins", "Riboflavin")),
    "niacin": ("Niacin (B3)", "mg", ["1167"], ("1.5 Vitamins", "Niacin")),
    "vitamin_b6": ("Vitamin B6", "mg", ["1175"], ("1.5 Vitamins", "Vitamin B6")),
}

SOURCES = {
    "usda_sr": {"name": "USDA FoodData Central, SR Legacy (April 2018)", "licence": "CC0 1.0 (public domain dedication)",
                "url": "https://fdc.nal.usda.gov/download-datasets/", "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "attribution": "U.S. Department of Agriculture, Agricultural Research Service. FoodData Central."},
    "usda_ff": {"name": "USDA FoodData Central, Foundation Foods (October 2026)", "licence": "CC0 1.0 (public domain dedication)",
                "url": "https://fdc.nal.usda.gov/download-datasets/", "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "attribution": "U.S. Department of Agriculture, Agricultural Research Service. FoodData Central."},
    "cofid": {"name": "McCance and Widdowson's Composition of Foods Integrated Dataset (CoFID) 2021", "licence": "Open Government Licence v3.0",
              "url": "https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid",
              "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
              "attribution": "Contains public sector information licensed under the Open Government Licence v3.0. Public Health England."},
}

NON_VEG_CATEGORIES = {"Poultry Products", "Pork Products", "Beef Products", "Lamb, Veal, and Game Products",
                      "Finfish and Shellfish Products", "Sausages and Luncheon Meats"}
NON_VEG_WORDS = re.compile(r"\b(beef|pork|chicken|turkey|duck|goose|lamb|mutton|veal|venison|bacon|ham|sausage|salami|fish|salmon|tuna|"
                           r"shrimp|prawn|crab|lobster|oyster|clam|squid|anchov\w*|sardine|mackerel|cod|haddock|trout|liver|"
                           r"gelatin\w*|lard|tallow|meat\w*|bone|broth|bouillon|egg|eggs|yolk|pepperoni|hot dog|frankfurter|"
                           r"gizzard|kidney|tongue|tripe|caviar|roe|bratwurst|giblets|rabbit|bison|buffalo|elk|goat|"
                           r"escargot|snail|frog|eel|herring|pollock|tilapia|catfish|bass|perch|carp|mussel|scallop|octopus)\b", re.I)


def rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


DROPPED_NEGATIVE = []


def num(text):
    return float(format(float(text), ".10g"))


def vegetarian_flag(name, category):
    """'no' when the name or category points to meat, fish or egg; otherwise 'unverified'. It never says 'yes'."""
    if category in NON_VEG_CATEGORIES or NON_VEG_WORDS.search(name):
        return "no"
    return "unverified"


def usda(key, folder, data_type):
    base = RAW / folder / "extracted"
    categories = {r["id"]: r["description"] for r in rows(base / "food_category.csv")}
    foods = {r["fdc_id"]: r for r in rows(base / "food.csv") if r["data_type"] == data_type}
    ndb = {r["fdc_id"]: r["NDB_number"] for r in rows(base / "sr_legacy_food.csv")} if key == "usda_sr" else {}
    wanted = {i for _, _, ids, _ in NUTRIENTS.values() for i in ids}
    have: dict[str, dict[str, float]] = {}
    for r in rows(base / "food_nutrient.csv"):
        if r["fdc_id"] in foods and r["nutrient_id"] in wanted and r["amount"] != "":
            have.setdefault(r["fdc_id"], {})[r["nutrient_id"]] = num(r["amount"])
    units = {r["id"]: r["name"] for r in rows(base / "measure_unit.csv")}
    portions: dict[str, list] = {}
    for r in rows(base / "food_portion.csv"):
        if r["fdc_id"] in foods and r["gram_weight"] not in ("", "0"):
            label = " ".join(x for x in [r["amount"], r["portion_description"] or r["modifier"] or units.get(r["measure_unit_id"], "")] if x).strip()
            portions.setdefault(r["fdc_id"], []).append({"description": label, "grams": num(r["gram_weight"])})
    for fid, f in foods.items():
        values = {}
        for k, (_, _, ids, _) in NUTRIENTS.items():
            for i in ids:
                if i in have.get(fid, {}):
                    values[k] = have[fid][i]
                    break
        for k in [k for k, v in values.items() if v < 0]:  # "by difference" can come out slightly below zero; not a real amount
            DROPPED_NEGATIVE.append((f["description"], k, values.pop(k)))
        if "energy" not in values and "protein" not in values:
            continue
        category = categories.get(f["food_category_id"], "")
        yield {
            "food_id": f"{key}-{fid}", "name": f["description"], "source": key,
            "source_food_id": f"FDC {fid}" + (f", NDB {ndb[fid]}" if fid in ndb else ""),
            "category": category, "vegetarian": vegetarian_flag(f["description"], category),
            "nutrients": values, "portions": portions.get(fid, [])[:8],
        }


def cofid():
    x = load(glob.glob(str(RAW / "cofid" / "*.xlsx"))[0])
    sheets = {s: {r.get("A"): r for r in x[s][3:] if r.get("A")} for s in ("1.3 Proximates", "1.4 Inorganics", "1.5 Vitamins")}
    heads = {s: x[s][0] for s in sheets}
    cols = {}
    for k, (_, _, _, (sheet, label)) in NUTRIENTS.items():
        found = [c for c, h in heads[sheet].items() if h.startswith(label + " (") or h == label]
        if len(found) == 1:
            cols[k] = (sheet, found[0])
    for code, p in sheets["1.3 Proximates"].items():
        values = {}
        for k, (sheet, col) in cols.items():
            row = sheets[sheet].get(code)
            t = (row.get(col, "") if row else "").strip()
            if t and t not in ("N", "Tr"):
                try:
                    values[k] = num(t)
                except ValueError:
                    pass
        if "energy" not in values and "protein" not in values:
            continue
        group = p.get("D", "")
        yield {
            "food_id": f"cofid-{code}", "name": p.get("B", ""), "source": "cofid", "source_food_id": f"CoFID {code}",
            "category": "CoFID group " + group, "cofid_description": p.get("C", ""),
            "vegetarian": vegetarian_flag(p.get("B", ""), ""), "nutrients": values, "portions": [],
        }


def main():
    records = list(usda("usda_sr", "usda_sr_legacy", "sr_legacy_food")) + list(usda("usda_ff", "usda_foundation", "foundation_food")) + list(cofid())
    with open(OUT / "foods.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    meta = {"basis": "per 100 g of the food as described (CoFID alcoholic drinks are per 100 ml)",
            "nutrients": {k: {"label": v[0], "unit": v[1]} for k, v in NUTRIENTS.items()},
            "sources": SOURCES, "records": len(records),
            "negative_values_left_out": len(DROPPED_NEGATIVE),
            "vegetarian_field": "'no' = name or category indicates meat, fish or egg. 'unverified' = not excluded by that rule; it is NOT a claim that the food is vegetarian."}
    (OUT / "composition_sources.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    by = {}
    for r in records:
        by[r["source"]] = by.get(r["source"], 0) + 1
    print(len(records), by)


if __name__ == "__main__":
    main()
