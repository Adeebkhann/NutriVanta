"""Data Catalog / Inventory Service for NutriVanta AI."""
from __future__ import annotations

import json
from pathlib import Path

from .library import RecipeLibrary

ROOT = Path(__file__).resolve().parents[3]


def get_inventory_summary(corpus=None, comp=None, lib=None) -> dict:
    """Return live, traceable counts across active and staged NutriVanta datasets."""
    rag_sources = len(corpus.sources) if (corpus and hasattr(corpus, "sources")) else None
    rag_chunks = len(corpus.chunks) if (corpus and hasattr(corpus, "chunks")) else None
    comp_foods = len(comp.foods) if (comp and hasattr(comp, "foods")) else None

    if lib is None or not hasattr(lib, "recipes"):
        try:
            lib = RecipeLibrary()
        except Exception:
            lib = None
    wikibooks_recipes = len(lib.recipes) if (lib and hasattr(lib, "recipes")) else None

    cons_path = ROOT / "data/food/staging/keto_recipes_consolidated.jsonl"
    cons_count = (
        len([l for l in cons_path.read_text(encoding="utf-8").splitlines() if l.strip()])
        if cons_path.is_file()
        else None
    )

    fp_path = ROOT / "data/food/first_party/keto_recipes.jsonl"
    fp_rows = (
        [json.loads(l) for l in fp_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if fp_path.is_file()
        else None
    )

    return {
        "rag_sources": rag_sources,
        "rag_chunks": rag_chunks,
        "composition_records": comp_foods,
        "wikibooks_recipes": wikibooks_recipes,
        "verified_external_keto_recipes": cons_count,
        "first_party_keto_recipes": len(fp_rows) if fp_rows is not None else None,
        "first_party_indian_keto": sum(1 for r in fp_rows if "indian" in (r.get("cuisine") or "").lower()) if fp_rows is not None else None,
    }


def answer_catalog_query(corpus=None, comp=None, lib=None) -> dict:
    """Build a deterministic, source-backed Calculation card for inventory/dataset questions."""
    inv = get_inventory_summary(corpus, comp, lib)
    fmt = lambda v: str(v) if v is not None else "unavailable"
    block = {
        "title": "NutriVanta Data Catalog & Inventory",
        "summary": (
            f"NutriVanta holds {fmt(inv['composition_records'])} food-composition records, "
            f"{fmt(inv['wikibooks_recipes'])} Wikibooks recipes, {fmt(inv['rag_sources'])} scientific sources "
            f"({fmt(inv['rag_chunks'])} chunks), {fmt(inv['verified_external_keto_recipes'])} verified external keto recipes, "
            f"and {fmt(inv['first_party_keto_recipes'])} first-party Indian-first keto recipe specifications."
        ),
        "columns": ["Dataset / Domain", "Count", "Status"],
        "rows": [
            ["Food Composition (USDA SR + Foundation + CoFID 2021)", fmt(inv["composition_records"]), "Active" if inv["composition_records"] is not None else "Unavailable"],
            ["Wikibooks Cookbook Recipes (CC BY-SA 4.0)", fmt(inv["wikibooks_recipes"]), "Active" if inv["wikibooks_recipes"] is not None else "Unavailable"],
            ["Scientific Nutrition RAG Sources / Chunks", f"{fmt(inv['rag_sources'])} / {fmt(inv['rag_chunks'])}", "Active" if inv["rag_sources"] is not None else "Unavailable"],
            ["Verified External Keto Recipes (Wikibooks + Forkue)", fmt(inv["verified_external_keto_recipes"]), "Staged" if inv["verified_external_keto_recipes"] is not None else "Unavailable"],
            ["First-Party Original Keto Specifications (Indian-first)", fmt(inv["first_party_keto_recipes"]), "Active / Curated" if inv["first_party_keto_recipes"] is not None else "Unavailable"],
        ],
        "notes": [
            "Counts are read directly from active NutriVanta datasets and staging registers (no hardcoded fallbacks).",
            "First-party keto recipes are original gram-specified specifications calculated from Composition, not externally published or physically kitchen-tested recipes.",
        ],
        "sources": [{
            "food_id": "nutrivanta-catalog",
            "name": "NutriVanta Master Data Inventory",
            "dataset": "Internal Catalog",
            "dataset_record": "MASTER_DATA_INVENTORY.md",
            "licence": "Project Inventory",
            "licence_url": "",
            "attribution": "NutriVanta",
        }],
    }
    return {"status": "answered", "calculations": [block], "statements": [], "unanswered": []}
