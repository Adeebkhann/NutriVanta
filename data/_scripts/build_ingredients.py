"""Build the structured, traceable ingredient database from verified composition and normalised records.

    python data/_scripts/build_ingredients.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "backend"))

from nutrivanta.composition import ALIASES, NO_SAFE_MATCH  # noqa: E402
from nutrivanta.serving import FOODS  # noqa: E402

DATA = ROOT / "data" / "food"
OUT = DATA / "ingredients"

VERSIONS = {
    "usda_sr": "SR Legacy (April 2018)",
    "usda_ff": "Foundation Foods (October 2026)",
    "cofid": "CoFID 2021",
}
SOURCE_URLS = {
    "usda_sr": "https://fdc.nal.usda.gov/fdc-app.html#/food-details/{sid}/nutrients",
    "usda_ff": "https://fdc.nal.usda.gov/fdc-app.html#/food-details/{sid}/nutrients",
    "cofid": "https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid",
}
GENERIC_WORDS = {"oil", "flour", "sugar", "rice", "cheese", "milk", "cream", "butter", "bread", "fish", "meat", "beans", "peas", "pepper", "salt", "water"}
EQUIV_NOTE = "Equivalent USDA/CoFID record — regional cultivar, processing, or cooking state may differ."


KEY_NUTRIENTS = ("energy", "protein", "carbohydrate", "fat", "fibre", "sugars", "saturated_fat", "sodium", "iron", "calcium")


def _source_id_code(raw: str) -> str:
    return raw.split(",")[0].replace("FDC", "").replace("CoFID", "").strip()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((DATA / "composition" / "composition_sources.json").read_text(encoding="utf-8"))
    foods = [json.loads(line) for line in (DATA / "composition" / "foods.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    by_name: dict[str, dict] = {}
    by_source_id: dict[tuple[str, str], dict] = {}
    for f in reversed(foods):
        if f["source"] != "cofid" or f["name"] == "Cheese, Paneer":
            by_name.setdefault(f["name"], f)
        by_source_id[(_source_id_code(f["source_food_id"]), f["source"])] = f

    approved = [json.loads(line) for line in (DATA / "normalised_records" / "approved.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rejected = json.loads((DATA / "source_registry" / "rejected.json").read_text(encoding="utf-8"))

    # Group aliases by target USDA/CoFID food name from serving.FOODS
    grouped: dict[str, set[str]] = {}
    for alias, pair in FOODS.items():
        if not pair:
            continue
        raw_name = pair[0]
        if raw_name in by_name:
            grouped.setdefault(raw_name, set()).add(alias)

    # Also add Indian regional aliases from composition.ALIASES where they point to a mapped canonical food
    for regional, target in ALIASES.items():
        if regional in NO_SAFE_MATCH:
            continue
        for raw_name, aliases in grouped.items():
            if target in aliases or target == raw_name.lower():
                aliases.add(regional)

    records: list[dict] = []
    seen_food_ids: set[str] = set()
    idx = 1

    # 1. Include all 49 verified normalised records first (preserving exact provenance & classification)
    for app_rec in approved:
        src_code = str(app_rec["original_source_id"])
        src_key = "cofid" if "GOV.UK" in app_rec["original_source"] else None
        matched_food = None
        if src_key:
            matched_food = by_source_id.get((src_code, "cofid"))
        else:
            matched_food = by_source_id.get((src_code, "usda_ff")) or by_source_id.get((src_code, "usda_sr"))
        if matched_food is None:
            continue
        seen_food_ids.add(matched_food["food_id"])
        src_meta = meta["sources"][matched_food["source"]]
        aliases = sorted({app_rec["food_name"].lower(), *[a.lower() for a in app_rec.get("aliases", [])]} | grouped.get(matched_food["name"], set()))
        conf = "exact" if app_rec.get("match_classification") == "exact" else "defensible_equivalent"
        records.append({
            "ingredient_id": f"NV-ING-{idx:03d}",
            "canonical_name": app_rec["food_name"],
            "aliases": aliases,
            "food_id": matched_food["food_id"],
            "food_name": matched_food["name"],
            "dataset": matched_food["source"],
            "dataset_name": src_meta["name"],
            "dataset_version": app_rec.get("dataset_version") or VERSIONS[matched_food["source"]],
            "source_food_id": matched_food["source_food_id"],
            "source_url": app_rec.get("source_url") or src_meta["url"],
            "licence": app_rec.get("licence") or src_meta["licence"],
            "licence_url": src_meta["licence_url"],
            "attribution": src_meta["attribution"],
            "match_confidence": conf,
            "uncertainty_note": None if conf == "exact" else EQUIV_NOTE,
            "normalised_record_id": app_rec["food_id"],
            "nutrients": {k: matched_food["nutrients"].get(k) for k in KEY_NUTRIENTS},
        })
        idx += 1

    # 2. Add remaining verified FOODS mappings backed by foods.jsonl
    for raw_name in sorted(grouped):
        food = by_name[raw_name]
        if food["food_id"] in seen_food_ids:
            continue
        seen_food_ids.add(food["food_id"])
        src_meta = meta["sources"][food["source"]]
        aliases = sorted(grouped[raw_name])
        canonical = aliases[0]
        head = food["name"].lower().split(",")[0].strip()
        conf = "exact" if (canonical not in GENERIC_WORDS and canonical in (head, head.rstrip("s"))) else "defensible_equivalent"
        sid = _source_id_code(food["source_food_id"])
        records.append({
            "ingredient_id": f"NV-ING-{idx:03d}",
            "canonical_name": canonical,
            "aliases": aliases,
            "food_id": food["food_id"],
            "food_name": food["name"],
            "dataset": food["source"],
            "dataset_name": src_meta["name"],
            "dataset_version": VERSIONS[food["source"]],
            "source_food_id": food["source_food_id"],
            "source_url": SOURCE_URLS[food["source"]].format(sid=sid),
            "licence": src_meta["licence"],
            "licence_url": src_meta["licence_url"],
            "attribution": src_meta["attribution"],
            "match_confidence": conf,
            "uncertainty_note": None if conf == "exact" else EQUIV_NOTE,
            "normalised_record_id": None,
            "nutrients": {k: food["nutrients"].get(k) for k in KEY_NUTRIENTS},
        })
        idx += 1

    excluded = [r for r in rejected if "food_id" in r]
    for term in sorted(NO_SAFE_MATCH):
        if not any(term in r.get("food_name", "").lower() for r in excluded):
            excluded.append({
                "term": term,
                "match_classification": "excluded_proxy",
                "reason": "No verified Indian/equivalent composition record in USDA/CoFID; excluded to prevent false food matching.",
            })

    (OUT / "ingredients.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")
    (OUT / "excluded_proxies.json").write_text(json.dumps(excluded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = {
        "ingredients": len(records),
        "exact_matches": sum(1 for r in records if r["match_confidence"] == "exact"),
        "defensible_equivalents": sum(1 for r in records if r["match_confidence"] == "defensible_equivalent"),
        "excluded_proxies": len(excluded),
        "datasets": sorted({r["dataset"] for r in records}),
        "licences": sorted({r["licence"] for r in records}),
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
