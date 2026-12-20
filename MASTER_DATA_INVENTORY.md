# NutriVanta — Master Data Inventory & Reconciliation

*Read-only audit conducted on 2026-12-17. Every count below is traced directly to live files, `Corpus`, `RecipeLibrary`, `Composition`, and `data/food/staging/`.*

## 1. Executive Summary
- **Scientific Nutrition RAG:** `54` active sources, `1,846` indexed chunks (`Corpus`).
- **Recipe Intelligence:** `3,763` total recipes (`3,763` unique `WB-*` IDs, `100%` `CC BY-SA 4.0` Wikibooks Cookbook).
- **Food Composition Database:** `11,159` total and distinct `food_id`s (`7,793` USDA SR Legacy, `480` USDA Foundation, `2,886` CoFID 2021).
- **Keto Food Intelligence (Staged, Unpublished):** `71` distinct keto food records (`11` Batch 1 + `60` Batch 2, `0` duplicates) and `10` verified `keto_compatible` (`<= 10%` carb energy) recipes.
- **External Batch 4/5 Datasets:** `jakevdp/open-recipe-data` (`CC BY 3.0`) and `josephrmartinez/recipe-dataset` (`CC BY-SA 3.0`) were audited in Batch 5 and **EXCLUDED** from ingestion (`0` records imported into `data/food/staging/keto_recipes_external.jsonl`) because both are scraped from third-party copyrighted recipe sites (`openrecipes` / Epicurious) and their repo licences do not cover underlying recipe content.

## 2. Consolidated Data-Count Table

| Domain | Status | Count | Distinct IDs | Licence / Provenance |
|---|---|---|---|---|
| **Scientific RAG Sources** | Active & searchable | `54` sources | `54` | Open-access PMC / guidelines (`CC BY 4.0`, etc.) |
| **Scientific RAG Chunks** | Active & searchable | `1,846` chunks | `1,846` | Extracted from the `54` active sources |
| **Recipe Library (`recipes.jsonl`)** | Active & searchable | `3,763` recipes | `3,763` | `CC BY-SA 4.0` (Wikibooks Cookbook) |
| **Food Composition (`Composition`)** | Active & searchable | `11,159` records | `11,159` | `CC0 / Public Domain` (`8,273` USDA), `OGL v3.0` (`2,886` CoFID) |
| **Keto Foods (Batch 1 + Batch 2)** | Staged (unpublished) | `71` records | `71` | `CC0 / Public Domain` & `OGL v3.0` |
| **Keto Recipes (Consolidated External)** | Staged (unpublished) | `13` recipes | `13` | `10` Wikibooks (`CC BY-SA 4.0`) + `3` Forkue (`CC-BY-4.0`) |
| **First-Party Indian Keto Specifications** | Active / Curated | `10` recipes | `10` | First-party original (`5` `keto_compatible`, `5` `portion_dependent`) |
| **Batch 4 External Datasets** | Shortlisted only (not imported) | `2` external repos | — | `CC BY 3.0` & `CC BY-SA 3.0` |

## 3. Detailed Breakdown by Dataset
- **Scientific Nutrition RAG:** `54` sources, `1,846` chunks.
- **Recipe Intelligence:** `3,763` unique `WB-*` recipes (`1,738` with explicit `servings`: `83` Indian + `1,655` International). Batch 8 confirmed all `83` Indian and `1,655` International recipes beyond the `10` already in `keto_recipes.jsonl` remain `insufficient_data` for per-serving nutrition without inventing unverified gram conversions.
- **Food Composition:** `7,793` `usda_sr` + `480` `usda_ff` (`total_by_difference_incl_fibre`) + `2,886` `cofid` (`available_excl_fibre`) = `11,159` distinct `food_id`s.
- **Keto Staging (`71` foods + `10` recipes):**
  - Batch 1 (`11` foods): `cofid-12-495` (`Cheese, Paneer`), `Okra` (raw/cooked), `Spinach` (raw/cooked), `New Zealand spinach` (raw/cooked, `equivalent`), `Eggplant` (raw/cooked), `Seeds, flaxseed`, `Oil, flaxseed`.
  - Batch 2 (`60` foods): `keto_compatible: 36`, `portion_dependent: 13`, `usually_unsuitable: 7` (including `Chickpea flour (besan)` at `47.02g` net carbs/100g), `insufficient_data: 4`.
  - Keto Recipes (`10` recipes): `vegetarian: 2` (`1` soup, `1` condiment), `egg: 6`, `non_vegetarian: 2` (`1` Indian `WB-4615207 Chicken Tikka`, `1` International `WB-4613398 Honey-Peppered Salmon`).

## 4. Missing-Data & Next Priorities
1. **Missing Keto Flours & Indian Gourds:** `almond flour`, `coconut flour`, `psyllium husk`, `flaxseed meal`, `bottle gourd`, `ridge gourd`, `snake gourd` (`0` exact records in `USDA`/`CoFID`).
2. **Missing Indian Vegetarian Keto Meals:** `0` Indian vegetarian keto meals in `keto_recipes.jsonl`; parse & verify shortlisted `Wikibooks` (`Baingan Bartha`, `Gobi Bhagi`, `Cauliflower Rice`) and `Batch 4` external datasets.
3. **Unlicensed Indian Composition Data:** `poha` (`IFCT 2017`) remains excluded due to redistribution licensing.


---

## Unified RecipeLibrary Final Counts (2026-12-18)
- **Total `RecipeLibrary` records:** `3,776` (`3,763` Wikibooks + `10` First-Party `FP-*` + `3` Forkue `FK-*`).
- **Keto API (`GET /api/keto`):** `19` verified keto-compatible recipes (`5` vegetarian, `9` egg, `5` non-vegetarian).
- **Remaining limitations:** `FK-*` (Forkue) records do not include preparation instructions or ingredient-level gram breakdowns from the Forkue API (source URLs and per-serving nutrition are preserved).


---

## Final Corrected Counts (2026-12-18)
- **Keto API (`GET /api/keto`):** `18` verified keto-compatible recipes (`4` vegetarian, `9` egg, `5` non-vegetarian). `FP-IND-VEG-07` remains `portion_dependent` and is excluded.


---

## Dietitian Persistence (2026-12-18)
- Added `dietitian.sqlite3` (`DietitianStore`) for consultation, deterministic assessment, and draft/approved 7-day meal plan persistence. No new food or recipe datasets were added.


---

## Acceptance Audit Note (2026-12-18)
- `My Progress` (`#/progress`) displays only verified assessment targets and draft/approved plan status; consumption logging is not implemented and no fabricated adherence metrics are shown.

## Integration changes (2026-12-19)
- No datasets added or changed. The 3,776 recipe records and their provenance are untouched; Settings shows live counts from `/api/library/options` instead of fixed numbers.
- `dietitian.sqlite3` now stores `assessment_reviewed`, `plan_draft`, `plan_approved`, `log` (meal records) and `weights`, plus consultation messages (deleted with the profile or via Settings). `profiles.sqlite3` gained `location`, `regions`, `excluded_cuisines`.

## Meal-planning coverage (2026-12-19)
- No data files changed. Derived at load time: first-party ingredient tags (from gram-specified ingredient names), per-recipe nutrition state (complete / lower_bound / unknown), zone mapping and name-evidence South Indian detection (`nutrivanta/regions.py`).
- Eligible dishes (vegetarian, South Indian excluded, Indian regions): breakfast 1, lunch 14, snack 2, dinner 16; nutrition-complete among them 1 / 3 / 1 / 5. With no regional preference: 15 / 272 / 59 / 274 eligible, 7 / 38 / 7 / 40 complete.
- First-party specs: 7 vegetarian specs are eligible by their stated meal (Tofu Bhurji breakfast; Mushroom Stir-Fry snack; Palak Paneer and Paneer Tikka dinner; Bhindi, Cauliflower Rice and Baingan Bharta are 109–130 kcal a serving, under the 150 kcal minimum for a lunch or dinner alone); the 3 non-veg specs are not "everyday" dishes. All are original specifications, not kitchen-tested.
- Region labels in the library: 42, none for Central/Bhopali/Malwa. Gaps and unmapped-ingredient causes are listed in PROJECT_HANDOFF.md.


## Upgrade note (2026-12-20)
- No data files added or changed. Premium/keto/regional attributes remain derived from the canonical food composition records; keto per-serving values are recomputed from composition and grams (`first_party_keto.recalculate`, `RecipeLibrary.first_party_estimate`), never read from duplicated stored figures.
- Not expanded: premium ingredients (no licensed price data) and avocado recipes (no licensed source or image tool; AI-written recipes stay unpublished).
- Complete per-serving estimates remain ~130 of 3,776 recipes.

## MedlinePlus recipes (2026-12-20)
- `data/food/sourced_recipes/recipes.json`: 7 recipes (ids `ML-*`) from MedlinePlus Healthy Recipes, public domain per its usage policy; text only, no photographs. `medlineplus_parsed.json` holds the parsed pages. Nutrition is derived at load time from the canonical food tables, never stored. Library total 3,783 recipes.
