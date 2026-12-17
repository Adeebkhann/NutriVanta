"""Automated validation tests for Batch 24 Forkue preliminary candidate staging."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/food/staging"


def test_keto_batch24_preliminary_candidates():
    summary = json.loads((ROOT / "keto_batch24_summary.json").read_text(encoding="utf-8"))
    assert summary["forkue_inspected"] == 2672
    rows = [json.loads(l) for l in (ROOT / "keto_recipes_batch24.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) == summary["preliminary_keto_candidates"]
    for r in rows[:20]:
        assert r["status"] == "preliminary_keto_candidate_unverified"
        assert r["license"] == "CC BY 4.0"
