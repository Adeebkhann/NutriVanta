"""Verified ingredient database with provenance, licence, and match-confidence tracking."""
from __future__ import annotations

import json
from pathlib import Path

from .corpus import DATA_DIR


class IngredientDatabase:
    def __init__(self, data_dir: Path = DATA_DIR):
        root = data_dir / "food" / "ingredients"
        path = root / "ingredients.jsonl"
        excl = root / "excluded_proxies.json"
        self.records: list[dict] = (
            [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if path.is_file() else []
        )
        self.excluded_proxies: list[dict] = (
            json.loads(excl.read_text(encoding="utf-8")) if excl.is_file() else []
        )
        self.by_food_id: dict[str, dict] = {r["food_id"]: r for r in self.records}
        self.by_food_name: dict[str, dict] = {r["food_name"]: r for r in self.records}

    def provenance_for(self, food_id: str | None = None, food_name: str | None = None) -> dict | None:
        if food_id and food_id in self.by_food_id:
            return self.by_food_id[food_id]
        if food_name and food_name in self.by_food_name:
            return self.by_food_name[food_name]
        return None
