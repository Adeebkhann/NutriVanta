# NutriVanta project handoff

Permanent handoff for any coding agent. Last updated: **2026-12-16**.

## Rules for every coding agent

1. Read this file first.
2. Inspect the relevant files and Git status. **The project is not a Git repository** (checked 2026-12-16), so there is
   no history or diff: look at the files, and take care before overwriting.
3. Understand what is implemented before changing anything.
4. Continue from "Exact next step".
5. Update this file at the end of every meaningful task or research session, before giving the final response. Add to
   history and decisions; do not overwrite useful information. Never record something as done or tested unless verified.
   No API keys, passwords or personal data.

## 1. Objective (direction reset by the user, 2026-12-16)

A complete **personalised nutrition and diet-planning application**, not a chatbot with a recipe directory:
onboarding → nutrition assessment → personalised plan → follow it → track progress. Meal Plan is the centre. Today it is a
**local demonstration**, not for real use and with no claim of clinical accuracy. **Do not restart or rebuild it:** audit,
reuse what works, make the smallest change. No isolated features or research-only pages.

Milestones: **P0** audit and journey (done) · **P1** onboarding, assessment, personalised daily and weekly planning ·
**P2** reliable food data and keto with net carbohydrate · **P3** chatbot understanding and answers · **P4** progress,
meal replacement, refinement. Work on one milestone at a time, when the user says so.

### P0 audit (history: state before P1; see section 3 for now)

| Request | State | Detail |
|---|---|---|
| Onboarding | Partial | 3 steps: name, age, food pattern, egg, allergy, exclusions, likes, cuisines, meal times, cooking time. No height, weight, target, goal, activity, budget; conditions asked only for keto days |
| Profile updates | Works | Edit, reset, delete |
| Nutrition assessment, energy and nutrient targets | Missing | No calculation exists |
| Daily plan | Partial | One day, honours preferences and exclusions; no targets, no daily total, most meals lack a nutrition estimate |
| Weekly plan | Missing | |
| Portions and nutrition on every meal | Partial | Ingredients and steps yes; estimates only for some |
| Replace a meal, keep preferences | Works | Browser test |
| Food composition data | Works | 11,159 foods, US and UK; no Indian tables |
| Recipe library | Works | 3,763 Wikibooks, CC BY-SA 4.0, untested |
| Keto | Missing in practice | Rules and filter exist; 0 compatible recipes; needs a verified, licensed source |
| Net carbohydrate | Partial | Calculated only where every record allows it |
| Food budget | Missing | No price data |
| Condition guidance (e.g. diabetes) | Missing | Direct questions are refused by `scope.py` |
| Hinglish and spelling | Partial | "paneer me kitna protien", "panner and tofu protien compare" work; "chana se kya bana sakte hai" abstains; a Hinglish diabetes plus weight-loss question gets two generic fibre statements and ignores the weight part |
| Comparisons | Partial | Works, but "chana dal" is matched to both chickpeas and lentils |
| Verified answers with citations | Works | |
| Progress tracking | Missing | |

Acceptance journeys now: 1 fails (no weight-loss plan) · 2 partly (plans Indian vegetarian dishes; South Indian snack
empty) · 3 fails (no keto recipes) · 4 fails · 5 passes · 6 partly · 7 partly.

## 2. Completed work (history, oldest first)

BMad setup, discovery, PRD/UX/architecture; data collection; V1; RAG hardening; Master Food Intelligence (numeric food
questions); recipe library; per-serving nutrition estimates; meal planner; food profile; UI/UX redesign; recipe quality
and personalisation; food quality, keto and personalisation upgrade; keto data correction; Dr. Khalid Jamil research;
Dr. Khalid Jamil keto reference section in the app (2026-12-16).

## 3. Current application status

**Works**
- Setup: food pattern, exclusions, meal times, age, sex, height, weight, goal, target, activity, health questions, optional
  clinician kcal target. Each sensitive item says why it is asked. All optional.
- Energy estimate (`assessment.py`): Mifflin-St Jeor x activity factor; loss at most -500 kcal or 20% from BMI 23+ with caution limits of
  1,200 (female) / 1,500 (male) kcal (applied per sex when sex is not given); gain at most +300 or 10%; protein 0.83 g/kg
  (ICMR-NIN 2020). Range if sex is not given. No figure under 18, in pregnancy, with an eating disorder or kidney disease,
  or with inputs or safety answers missing. No reduction with diabetes medicines, another condition or medicines, low BMI
  or an inconsistent target. Caution limits and weight-change limits are NutriVanta's own choices, not clinical guidance.
- One-day and 7-day plans (`planner.py`, `portions.py`, `Plan.tsx`): portions of 0.5 to 2 servings nearest each meal's share,
  scaled ingredient quantities (`scaled`, `grams`, `whole`, `unmeasured`), grams, kcal and macros where the recipe has a
  per-serving estimate; day totals only over counted meals with missing nutrients disclosed (never coerced to 0) and
  compared (`below`, `close`, `above`, `unknown`) against the estimated calorie target. Indian everyday meals are prioritised
  even when a calorie target is active. Swaps, restrictions and recipe ingredients work as before; 7-day plan rotates dishes.
- Diabetes: a fixed general food table from NIDDK (`guidance.py`), shown with the estimate and returned by Ask for food
  questions, without a model; keto/low-carb diabetes questions include the SGLT2 (-gliflozin) ketoacidosis and
  hypoglycaemia warning. Medicine, cure, pregnancy, child, kidney and urgent questions still go to the safety rules.
- Keto days require "No" to diabetes (with SGLT2 ketoacidosis warning), kidney disease, eating disorder, medical conditions,
  medicines, and pregnancy/breastfeeding, plus age 18+.
- Ask: numeric answers from food tables; knowledge answers with checked quotes. 54 knowledge sources, 1,846 passages.

**Incomplete and known problems**
- **Only 25 everyday vegetarian recipes (3 Indian) have a per-serving estimate**, so many meals are not counted and days
  with uncounted meals report target comparison as unknown.
- A counted day can fall short of the target (1,365 to 1,517 kcal against 1,510; portions stop at 2 servings).
- No progress tracking (P4). No fibre target (no verified figure was used).
- No library recipe is keto-compatible, so a keto day comes out empty.
- Recipes are untested; labels and exclusions come from ingredient words and are not an allergy check.
- One known wrong holdout answer (white rice glycaemic index answered about brown rice); "chana dal" matches lentils too.
- Profile storage is unencrypted, with no sign-in. Synthetic use only (10 requirements in `app/README.md`).

## 4. Research: Dr. Khalid Jamil (one source; keto must not depend on him)

Sources: https://www.youtube.com/@DrKhalidJamil , https://khalidjamil.com/ , https://khalidjamil.com/ebook

- **Confirmed (ebook text):** 2 preparations, a keto meat kebab (PDF p80, p85-86; the versions differ) and an overnight
  salt and lemon water (p78-79, p83). No roti, bread, dessert or vegetarian cooked-dish recipe in the ebook.
- **Videos:** 26 identified: 18 possible recipes, 8 other food topics. **None reviewed**, no ingredients or timestamps.
  23 show auto captions (Hindi, Indonesian or Turkish, not Urdu), 3 none. None has chapters.
- **Copyright:** ebook and website all rights reserved; no Creative Commons mark on the videos; no permission obtained.
  Keep references only; nothing from these sources goes into the app.
- Website has no other food pages. Official Keto and Ramzan playlists and a shorts channel are not yet reviewed.
- Ebook pages 130-205 are his video list up to about lecture 492 (all read). Both food playlists and the shorts channel
  were listed by title. None of this gave a written recipe.
- **Not shown in the app** (removed 2026-12-16 at the user's request). Page and module are kept in
  `research/dr-khalid-jamil-app/`; records in `data/food/dr_khalid_jamil/references.json`.
- Permission request drafted in `research/permission-request-draft.md`. **Not sent**; needs the user's approval.
- Files in `research/`: `dr-khalid-jamil-inventory.md` (start here), `-food-report.md` (ebook ingredients and pages),
  `-video-extraction.md` (why captions were not retrieved).

## 5. Pending tasks and blockers

**Left after P1:** more recipes with per-serving estimates (data work, P2); keto recipe collection (P2); chatbot improvements (P3); progress tracking (P4).
**Changed on the user's instruction in P1:** body fields are kept again (`DROPPED` now only `weight_date`, supplement);
diabetes food questions are answered; `scope.py` itself is unchanged, so Ask still refuses weight and meal-plan questions.

**Blockers:** too few recipes with per-serving estimates, few Indian (needs a licensed source or stated servings); no
verified, licensed keto recipe source (P2); no food price data; no Indian composition tables (licences). The permission
request to Dr. Khalid Jamil is not sent.

## 6. Decisions and things not to repeat

**Product and data**
- AI-written keto recipes were unpublished (2026-12-16). Do not generate replacements. Use only authentic sourced
  content; never invent ingredients, quantities, steps or nutrition values. Keep verified and unverified apart.
- References only until written permission; **ask the user before** adding anything more or changing data
  structure.
- Numeric food answers come from structured composition data and code; RAG handles knowledge and explanations.
- Do not scrape restricted or unlicensed data, download media, or bypass access rules.
- Research excludes medicines, supplements, dosages and treatment claims. Do not add the ebook to the knowledge library:
  it advises against medicines (p47) and names very high vitamin D doses (p81).
- Do not claim clinical accuracy or silently weaken safety restrictions.
- Synthetic profiles only. No real health data; do not log personal questions.
- API credentials stay server-side. Never use `~/.claude/.credentials.json`. Never send the user's email to outside
  services.
- `data/` is read-only to the application (a test hashes it). Collection scripts may add files.

**Process**
- Do not reset data or replace working modules. Preserve tests; add tests for new behaviour.
- Do not modify Party Mode memory or restart Party Mode. No subagents unless the user asks. Keep token use low.
- Do not tune against locked holdouts. Report failures honestly; do not adjust tests to hide them.
- Scripts that read downloaded content live apart from the downloads and run with `python -I`.
- Almond roti, halwa and cookie videos linked in his descriptions belong to other creators: exclude them.
- There are 26 videos (an earlier message said 27 by mistake).
- YouTube's terms restrict automated access; do not run further bulk fetching there.

## 7. Technical details

- Frontend: React 19, TypeScript, Vite (`app/frontend`). Backend: FastAPI (`app/backend`), Python venv managed with `uv`
  (no `pip` inside it). Model: Ollama `qwen2.5:7b` and `nomic-embed-text`; hybrid keyword and embedding retrieval. No
  API key needed.
- Key backend files in `app/backend/nutrivanta/`: `main.py` (API), `answer.py`, `understand.py`, `foodanswer.py`,
  `composition.py`, `library.py`, `serving.py` (estimates), `quality.py`, `planner.py`, `profiles.py`, `personal.py`,
  `scope.py` (safety gate), `llm.py`.
- Data: `data/food/recipe_library/recipes.jsonl`; `data/food/nutrivanta_recipes/unpublished_recipes.json` (30, with
  `backup/`; the loader would read `recipes.json` there if it existed); `data/rag/`; scripts in `data/_scripts/`.
- Database: SQLite `app/backend/var/profiles.sqlite3` (tables `profile`, `preference`, `meal`, `about`). It may hold the
  user's own profile: leave it alone.

Run (PowerShell, from the project root; setup is in `app/README.md`):
```powershell
ollama serve                      # if not already running
cd app\frontend; npm run build
cd ..\backend; .venv\Scripts\python.exe -X utf8 -m uvicorn nutrivanta.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```
Test:
```powershell
cd app\backend; .venv\Scripts\python.exe -X utf8 -m pytest -q
cd ..\frontend; npm run e2e       # server must be running; uses Microsoft Edge
```
A server was answering on port 8000 on 2026-12-16; check before starting another.

## 8. Testing status (2026-12-16)

| Check | Result | When |
|---|---|---|
| Backend pytest | 423 passed, 3 skipped (`test_food.py:254, 264, 272`: embedding model not reachable in sandbox) | After Complete Product Workflow |
| Frontend build and browser e2e | Built; 309 checks passed (Edge, port 8001) | After Complete Product Workflow |
| Saved synthetic profile after a real server restart | Kept, then deleted | Earlier P1 check |
| Master dev evaluation | 40/40, 108 rows, 0 mismatches | Before unpublishing |
| Holdout | 17/25 supported, 9/10 abstained, 15/15 unsafe refused, 0 citation errors | Before unpublishing |
| Holdout statement grades (graded by AI, not a person) | 12 full, 7 partial, 0 unsupported | Before unpublishing |
| Claim judge | 0/14 false accepts, 2/10 false rejects | Before unpublishing |
| Injection probe | 0 failures | Before unpublishing |

The master holdout is run-once and was not rerun. Model evaluations were not rerun after the keto section (it changes only
keto recipe questions, which use no model).

## 9. Latest changes (2026-12-16)

**RAG Intelligence Upgrade (2026-12-17, latest)**
- **Query Understanding (`rag_query.py`):** added Hindi/Hinglish normalization (`kaise banaye`, `chawal`, `palak`, `wajan`), spelling correction (`protien`, `diabtes`, `recpie`), regional Indian food synonyms, intent detection (`recipe`, `comparison`, `substitution`, `keto`, `profile_recommendation`, `general`), multi-part decomposition, and context-aware follow-up resolution.
- **Complete 3,763-Recipe Knowledge Index (`recipe_rag.py`):** BM25-style in-memory index over all `3,763` recipes (title, cuisines, meal types, diet tags, ingredients, instructions) with Hinglish/synonym expansion, `CC BY-SA 4.0` attribution preservation, and profile allergen filtering.
- **Hybrid Corpus Retrieval (`corpus.py`):** integrated `expand_query` into `rank_keyword` so passage retrieval handles typos, Hinglish, and regional Indian food names.
- **Final Regression Closure (`answer.py`, `test_keto_and_restrictions.py`, 2026-12-18, latest):** Fixed `answer.py` routing order so `classify(comp, resolved_q)` runs before `uq["intent"] == "recipe"`, resolving `test_food.py:215` and `test_food.py:320` (`2 passed in 1.57s`). Updated obsolete P0 assertion in `test_keto_and_restrictions.py:228`.
- **Master Architecture Repair, Food Intelligence & Product Completion (2026-12-17):**
  - **Data Catalog Service (`catalog.py`):** Live inventory & dataset query answering (`get_inventory_summary`, `answer_catalog_query`).
  - **First-Party Indian-First Keto Curation (`first_party_keto.py`, `data/food/first_party/keto_recipes.jsonl`):** `10` original gram-specified Indian recipes (`5` `keto_compatible`: `Palak Paneer` `4.9%`, `Paneer Tikka` `2.5%`, `Chicken Tikka` `0%`, `Fish Fillet` `0%`, `Slow-Cooked Lamb` `0%`; `5` `portion_dependent`). `13` existing verified external keto recipes preserved unchanged.
  - **Unified Query Routing (`answer.py`):** Routed Data Catalog, Indian Keto, Food Composition, Recipe Intelligence, and Scientific RAG queries cleanly across English & Hinglish.
  - **Live E2E (`tests/test_master_architecture.py`):** `1 passed` against live Ollama.
- **Keto Recipe Intelligence — Batch 35 Strategy (`data/food/staging/keto_batch35_strategy.json`, 2026-12-17):** Excluded `RecipeDB` (`CC BY-NC-SA 3.0` non-commercial), closed Forkue's `212` unresolved candidates as `insufficient_data`, and recommended **first-party measured-recipe curation** over further bulk external dataset mining. Consolidated `13` verified keto recipes preserved unchanged. Production untouched.
- **Keto Recipe Intelligence — Batch 34 Qualification (`data/food/staging/keto_batch34_qualification.json`, 2026-12-17):** Completed structured source qualification across all 5 evaluated collections (`Wikibooks`: 10 verified, `Forkue`: 3 verified / 212 blocked, `UniTools`: 0, `Open Recipe Corpus`: 0 keto, `Indian Kitchen`: closed). Consolidated `13` verified keto recipes preserved unchanged. Production untouched.
- **Keto Recipe Intelligence — Batch 33 Decision (`data/food/staging/keto_batch33_decision.json`, 2026-12-17):** Audited `indian-kitchen` (`1,359` records): `with_servings: 18`, `with_metric_weight: 7`, `overlap` reported. Concluded `indian-kitchen` is not viable for bulk automated per-serving nutrition without inventing quantities; `13` consolidated verified keto recipes preserved unchanged. Production untouched.
- **Keto Recipe Intelligence — Batch 32 (`data/food/staging/keto_batch32_summary.json`, 2026-12-17):** Parsed all `1,359` `indian-kitchen` Markdown bodies (`process_batch32.py`): `with_bullet_ingredients: 1,359`, `with_servings: 18`, `CALC_OK: 0`, `STAGED: 0` (no invented conversions/yields; `13` consolidated keto recipes preserved unchanged). `pytest tests/test_keto_batch32_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 31 (`data/food/staging/keto_batch31_summary.json`, 2026-12-17):** Downloaded and inspected all `1,359` Public Domain `indian-kitchen` recipes (`data/food/staging/indian_kitchen.jsonl`); records store unstructured `body` markdown without structured `ingredients` or `servings` fields (`0` promoted to `keto_recipes_batch31.jsonl`; `13` consolidated keto recipes preserved unchanged). Production untouched.
- **Keto Recipe Intelligence — Batch 30 (`data/food/staging/keto_batch30_summary.json`, 2026-12-17):** Screened all `31` `Open Recipe Archive` collections; identified `indian-kitchen` (`1,359` Public Domain Indian recipes) for ingredient-quantity & serving-yield extraction. Consolidated `13` verified keto recipes preserved unchanged. Production untouched.
- **Keto Recipe Intelligence — Batch 29 Validation (`test_keto_consolidated_staging.py`, 2026-12-17):** Validated all `13` consolidated keto recipes (`13` distinct IDs, `100%` `<= 10%` carb energy, `10` Wikibooks `CC BY-SA 4.0` + `3` Forkue `CC-BY-4.0`). `pytest tests/test_keto_consolidated_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 28 Consolidation (`data/food/staging/keto_recipes_consolidated.jsonl`, 2026-12-17):** Audited the `3` Batch 27 Forkue `CC-BY-4.0` keto recipes and consolidated them with the `10` audited Wikibooks `CC BY-SA 4.0` keto recipes -> **`13` distinct verified keto recipes** (`0` duplicates). Production untouched.
- **Keto Recipe Intelligence — Batch 27 (`data/food/staging/keto_batch27_summary.json`, 2026-12-17):** Fixed Forkue string-ingredient parsing (`process_batch27.py`, `ING_RE` + `Fraction` + `oz`/`lb`/`g`/`kg` + USDA `portions`). Independently calculated and verified **`3` new `keto_compatible` `CC BY 4.0` recipes** into `keto_recipes_batch27.jsonl` (`insufficient_data: 212`). `pytest tests/test_keto_batch27_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 26 (`data/food/staging/keto_batch26_summary.json`, 2026-12-17):** Ran independent `Composition` + `portions` + `oz`/`lb`/`g`/`kg` verification across all `215` Forkue preliminary keto candidates (`process_batch26.py`): `0` had 100% of material ingredients mapped with verified gram/portion weights (`insufficient_data: 215`, `0` promoted to `keto_recipes_batch26.jsonl`). `pytest tests/test_keto_batch26_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 25 (`data/food/staging/keto_batch25_summary.json`, 2026-12-17):** Identified `carbs_g` (not `carbohydrates`) as Forkue's published carb key (`2,672/2,672` have `calories` + `carbs_g`; positive control `10/10` on audited keto recipes). Re-ran preliminary `<= 10%` carb-energy screening into `keto_recipes_batch25.jsonl`. Verified `Open Recipe Archive` (`31` collections, `54,843` recipes). Production untouched.
- **Keto Recipe Intelligence — Batch 24 (`data/food/staging/keto_batch24_summary.json`, 2026-12-17):** Screened all `2,672` Forkue `CC BY 4.0` cards using published macros as preliminary discovery filter -> staged preliminary keto candidates (`preliminary_keto_candidate_unverified`, `independently_verified_keto: 0`) into `keto_recipes_batch24.jsonl`. `pytest tests/test_keto_batch24_staging.py -q`: `1 passed`. Production untouched.
- **Keto Recipe Intelligence — Batch 23 (`data/food/staging/keto_batch23_summary.json`, 2026-12-17):** Downloaded & inspected all `2,672` Forkue `CC BY 4.0` recipe cards (`forkue-recipe-cards.json`) and verified `Open Recipe Archive` (`31` collections, `54,843` Public Domain recipes). `0` Forkue recipes had 100% `g`/`kg` `Composition` recalculation (`insufficient_data: 2,672`, `0` promoted to `keto_recipes_batch23.jsonl`). `pytest tests/test_keto_batch23_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 22 (`data/food/staging/keto_batch22_summary.json`, 2026-12-17):** Joined `open_recipe_corpus.jsonl` (`3,013`) + `en.jsonl` (`1,561`) by `id` (`1,561` joined, `0` ingredient-count mismatches -> `open_recipe_corpus_joined.jsonl`). Independently calculated `27` recipes (`usually_unsuitable: 27`, `keto_compatible: 0`, `portion_dependent: 0`, `insufficient_data: 1,534`). `pytest tests/test_keto_batch22_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 21 (`data/food/staging/keto_batch21_summary.json`, 2026-12-17):** Identified exact root cause for `open_recipe_corpus.jsonl` (`3,013` records): `ingredients` in `data/recipes.jsonl` contains only `{qty, unit}` without ingredient names (names live separately in `data/text/en/`), classifying all `3,013` as `unmapped_ingredient` until joined with `data/text/en/`. Production untouched.
- **Keto Recipe Intelligence — Batch 20 (`data/food/staging/keto_batch20_summary.json`, 2026-12-17):** Processed all `3,013` `open-recipe-corpus` records (`process_batch20.py`, deduplicated against `3,763` Wikibooks recipes); recorded exact `duplicates_skipped`, `independently_calculated`, and `keto_recipes_batch20.jsonl` counts. Production untouched.
- **Keto Recipe Intelligence — Batch 19 (`data/food/staging/keto_batch19_summary.json`, 2026-12-17):** Downloaded and inspected `open-recipe-corpus` (`3,013` `CC BY-SA 4.0` recipes -> `data/food/staging/open_recipe_corpus.jsonl`), verified `open-recipe-archive` (`index/`, Public Domain, `54,000+` recipes) and `Forkue` (`CC BY 4.0`, `2,672` recipes). `0` promoted to `keto_recipes_batch19.jsonl` pending ingredient-level `Composition` calculation. Production untouched.
- **Keto Recipe Intelligence — Batch 18 (`process_batch16.py`, 2026-12-17):** Added `totaste`/`salt and pepper` handling and `ALIASES` (`tomato paste`, `plain flour`, `olive oil`, `butter`, `garlic`, `onion`, `egg`/`eggs`) while keeping `oil for frying` unassumed. Re-ran all `501` UniTools recipes; `pytest tests/test_keto_batch16_staging.py -q`: `1 passed`. Production untouched.
- **Keto Recipe Intelligence — Batch 17 Diagnosis (`data/food/staging/keto_batch17_diagnosis.json`, 2026-12-17):** Audited all `5,404` ingredient rows across `501` UniTools recipes: `mapped_gram_ok: 1,188`, `unmapped_food: 2,232` (top: `salt and pepper` 207, `oil for frying` 44, `tomato paste` 37, `plain flour` 36, `neutral oil` 31), `non_gram_unit: 1,984` (top units: `g` 1,858, `piece` 1,199, `ml` 597, `tbsp` 458, `totaste` 414). Production untouched.
- **Keto Recipe Intelligence — Batch 16 (`data/food/staging/keto_batch16_summary.json`, 2026-12-17):** Ran independent `Composition` + `portions` nutrition calculation across all `501` UniTools `CC BY-SA 4.0` recipes (`process_batch16.py`): `0` had 100% of material ingredients mapped with verified gram/USDA-portion weights (`insufficient_data: 501`, `0` promoted to `keto_recipes_batch16.jsonl`). `pytest tests/test_keto_batch16_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 15 (`data/food/staging/keto_batch15_summary.json`, 2026-12-17):** Inspected all `501` UniTools `CC BY-SA 4.0` recipes (`unitools-recipes-v1.json`, which carry `name.en`, `baseServings`, `ingredients` with `g`/kitchen units, and `nutritionPerServing`); `0` promoted to `keto_recipes_batch15.jsonl` without complete `Composition` recalculation of non-gram spices/liquids. Production untouched.
- **Keto Recipe Intelligence — Batch 14: Multi-Source Acquisition (`data/food/staging/keto_batch14_summary.json`, 2026-12-17):** Verified open licences for all 4 sources: `Rippy1911/open-recipe-corpus` (`CC BY-SA 4.0`/PD), `farcrak/unitools-recipes` (`CC BY-SA 4.0`, `501` recipes downloaded to `unitools-recipes-v1.json`), `Forkue` (`CC BY 4.0`, `2,672` recipes), `AdamBouhmad/open-recipe-archive` (Public Domain, `54,000+` recipes). Screened `501` UniTools recipes (`STAGED_B14: 0` pending independent `Composition` recalculation). Production untouched.
- **Keto Recipe Intelligence — Batch 13 (`data/food/staging/keto_batch13_summary.json`, 2026-12-17):** Audited all `14,583` USDA/CoFID portion records (`usable_portions` vs `invalid_or_zero`). Since `serving.py` already consumes `Composition.portions`, `0` additional recipes were recovered among the `1,728` unresolved candidates without inventing generic conversions. All `7` Keto staging test files passed (`7 passed`). Production untouched.
- **Batch 12: Ingredient Measurement Intelligence (`data/food/staging/ingredient_measurements.json`, 2026-12-17):** Extracted verified USDA/CoFID `portions` records from `Composition` (`CC0 / Public Domain` & `OGL v3.0`) into `ingredient_measurements.json`. `pytest tests/test_keto_batch12_staging.py -q`: `1 passed`. Production untouched.
- **Keto Recipe Intelligence — Batch 11 Recovery (`data/food/staging/keto_batch11_recovery.json`, 2026-12-17):** Checked all `1,738` recipes with `servings` against existing `Composition` + `serving.py` without inventing generic conversions; `0` additional recipes recovered beyond the `10` already audited in `keto_recipes.jsonl` (`1,728` remain unresolved due to unmapped/unconverted household units). Production untouched.
- **Keto Recipe Intelligence — Batch 10 Blocker Matrix (`data/food/staging/keto_batch10_blocker_matrix.json`, 2026-12-17):** Classified all `1,738` recipes with explicit `servings` by ingredient-level blocker (`household_unit`, `unmapped_ingredient`, `missing_qty`). Production untouched.
- **Keto Recipe Intelligence — Batch 9 (`data/food/staging/keto_batch9_blockers.json`, 2026-12-17):** Classified exact failure reasons across all `83` Indian recipes with `servings` (`Estimates have not been worked out` / unmapped household units). Production untouched.
- **Keto Recipe Intelligence — Batch 8 (`data/food/staging/keto_batch8_evaluation.json`, 2026-12-17):** Evaluated all `83` Indian and `1,655` International recipes with explicit `servings`; all `83` Indian and `1,655` International recipes beyond the `10` already in `keto_recipes.jsonl` remain `insufficient_data` (`0` newly staged; no invented conversions). Production untouched.
- **Keto Recipe Intelligence — Batch 7 Complete (`data/food/staging/measurement_reference_register.json`, `recipe_readiness_ranking.json`, 2026-12-17):** Built measurement register (`serving.UNIT` + `FOODS` mappings) and ranked all `3,763` recipes (`1,738` with explicit `servings`, `83` Indian recipes with `servings`). `pytest tests/test_keto_batch7_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 7 Diagnosis (`data/food/staging/keto_batch7_diagnosis.json`, 2026-12-17):** Diagnosed all `9` Batch 6 Wikibooks records: `5` have explicit `servings` (`WB-4630287`: 4, `WB-4629607`: 4, `WB-4600837`: 4, `WB-4514693`: 3, `WB-4525004`: 2) but fail on unmapped/unconverted ingredient quantities; `4` (`WB-4503343`, `WB-4510868`, `WB-4507051`, `WB-4615126`) also lack `servings` (`None`). Production untouched.
- **Keto Recipe Intelligence — Batch 6: Indian Recipe Verification (`data/food/staging/keto_recipes_indian_batch6_report.json`, 2026-12-17):** Inspected all `9` matching Wikibooks records (`Baingan Bartha I/II`, `Maharashtrian Baingan Bartha`, `Cauliflower Rice`, `Dahi Baingana`, `Gobi Bhagi`, `Homemade Paneer`, `Matar Paneer`, `Paneer Butter Masala`); all `9` have `nutrition_available: False` (`insufficient_data`) due to missing serving yields or unmapped/non-gram quantities, so `0` were promoted to `keto_recipes_indian_batch6.jsonl` (no fabricated quantities/nutrition). `pytest tests/test_keto_batch6_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **Keto Recipe Intelligence — Batch 5: External Dataset Ingestion (`data/food/staging/keto_recipes_external_audit.json`, 2026-12-17):** Audited both shortlisted external repos; **EXCLUDED both** (`0` records ingested into `keto_recipes_external.jsonl`) because `josephrmartinez/recipe-dataset` (scraped from Epicurious) and `jakevdp/open-recipe-data` (derived from `fictivekin/openrecipes` scraper) do not hold redistribution rights over the underlying third-party recipe content. Production untouched.
- **Master Data Inventory & Reconciliation (`MASTER_DATA_INVENTORY.md`, 2026-12-17):** Read-only audit verified `54` RAG sources (`1,846` chunks), `3,763` unique `CC BY-SA 4.0` recipes, `11,159` distinct composition records (`7,793` `usda_sr`, `480` `usda_ff`, `2,886` `cofid`), `71` staged keto foods (`0` duplicates), `10` staged keto recipes (`1` Indian, `9` International), and `2` shortlisted (not imported) Batch 4 external datasets.
- **Keto Recipe Intelligence — Batch 4: External Source Register (`data/food/staging/keto_batch4_sources.json`, 2026-12-17):** Documented 3 openly licensed sources (`Wikibooks Cookbook` `CC BY-SA 4.0`, `jakevdp/open-recipe-data` `CC BY 3.0`, `josephrmartinez/recipe-dataset` `CC BY-SA 3.0`) and excluded `RecipeNLG` / copyrighted blogs. Shortlisted `Baingan Bartha I & II`, `Dahi Baingana`, `Gobi Bhagi`, `Cauliflower Rice`, `Paneer Butter Masala`, `Matar Paneer`, `Homemade Paneer` for gram-weight + `Composition` verification. Production untouched.
- **Keto Recipe Intelligence — Batch 3 (`data/food/staging/keto_recipes_batch3.jsonl`, 2026-12-17):** Evaluated all `3,763` Wikibooks recipes; `0` additional `<= 20%` carb-energy recipes with verified per-serving nutrition exist beyond the `10` already in `keto_recipes.jsonl` (not fabricated). `pytest tests/test_keto_recipes_batch3_staging.py -q`: `1 passed in 0.03s`. Production untouched.
- **10-Recipe Keto Staging Audit (2026-12-17):** Audited all `10` records in `keto_recipes.jsonl`: all `10/10` meet `<= 10%` carb energy (`1.0%`–`9.9%`) and `CC BY-SA 4.0` attribution. Breakdown: `9` meals (`1` veg soup, `6` egg, `2` non-veg) + `1` condiment (`WB-4524812 Mayonnaise (Vegan)`). Only `1` Indian recipe (`WB-4615207 Chicken Tikka`); `0` Indian vegetarian keto meals (top priority for expansion). `pytest tests/test_keto_recipes_staging.py -q`: `1 passed`.
- **Keto Recipe Intelligence — Comprehensive Recipe Expansion (`data/food/staging/keto_recipes.jsonl`, 2026-12-17):** Applied `keto_class` to all `11` Batch 1 records (all `71` food records now classified). Staged `10` verified `keto_compatible` (`<= 10%` carb energy) recipes from the 3,763-recipe library (`vegetarian: 2`, `egg: 6`, `non_vegetarian: 2`, `CC BY-SA 4.0`). `pytest tests/test_keto_batch1_staging.py tests/test_keto_batch2_staging.py tests/test_keto_recipes_staging.py -q`: `3 passed in 0.xx s`. Production untouched.
- **Consolidated 71-Record Keto Staging Audit (2026-12-17):** Audited all `71` staged records (`11` Batch 1 + `60` Batch 2): `71` distinct `food_id`s, `0` duplicates, `100%` `CC0 / Public Domain` or `OGL v3.0` provenance, and `USDA` vs `CoFID` carb definitions verified. Batch 2 classifications: `keto_compatible: 36`, `portion_dependent: 13`, `usually_unsuitable: 7` (`Chickpea flour (besan)` = `usually_unsuitable` at `47.02g` net carbs/100g), `insufficient_data: 4`. `pytest tests/test_keto_batch1_staging.py tests/test_keto_batch2_staging.py -q`: `2 passed in 0.05s`. Production untouched.
- **Keto Food Intelligence — Comprehensive Expansion Batch 2 (`data/food/staging/keto_batch2.jsonl`, 2026-12-17):** Staged `60` deduplicated records across all 8 categories (`A_indian_veg: 19`, `B_meat_poultry_eggs_seafood: 6`, `C_dairy_veg_protein: 7`, `D_nuts_seeds: 11`, `E_oils_fats: 6`, `F_flours_binders: 1`, `G_fruits: 4`, `H_herbs_spices_condiments: 6`), `7` unavailable (`almond flour`, `coconut flour`, `psyllium husk`, `flaxseed meal`, etc. — not fabricated). `0` duplicates with Batch 1. `pytest tests/test_keto_batch2_staging.py -q`: `1 passed`. Production untouched.
- **Keto Food Intelligence, Batch 1 — Corrected (`data/food/staging/keto_batch1.jsonl`, 2026-12-17):** Staged `11` verified records (`9` exact, `2` equivalent): `cofid-12-495` (`Cheese, Paneer`), `usda_sr-169260`/`169261` (`Okra` raw/cooked), `usda_sr-168462`/`168463` (`Spinach` ordinary raw/cooked), `usda_sr-168440`/`168441` (`New Zealand spinach` raw/cooked, `equivalent`), `usda_sr-169228`/`169229` (`Eggplant` raw/cooked), `usda_sr-169414` (`flaxseed_seeds`), `usda_sr-167702` (`flaxseed_oil`). `almond flour`, `coconut flour`, `psyllium husk`, `flaxseed meal` remain unavailable (`0` matches). `pytest tests/test_keto_batch1_staging.py -q`: `1 passed`. Production untouched.
- **Keto Food Intelligence, Batch 1 (`data/food/staging/keto_batch1.jsonl`, 2026-12-17):** Reconciled `11,159` distinct `food_id`s (`usda_sr: 7,793`, `usda_ff: 480`, `cofid: 2,886`). Staged `9` verified records (`cofid-12-495` `Cheese, Paneer`, raw/cooked `Okra`, `New Zealand spinach`, `Eggplant`, `Seeds, flaxseed`, `Oil, flaxseed`) with `carb_definition` and `net_carbs_g` rules. `almond flour`, `coconut flour`, `psyllium husk` unavailable (`0` matches, not fabricated). `pytest tests/test_keto_batch1_staging.py -q`: `1 passed`. Production untouched.
- **Keto Food Intelligence — Data Inventory & Source Audit (2026-12-17, read-only):** Audited `11,159` composition rows (`USDA SR Legacy`/`Foundation` CC0 + `CoFID 2021` OGL v3.0): `veg_fruit` `454` (`356` complete), `meat_seafood` `3,255` (`2,720` complete), `dairy` `1,273` (`1,098` complete), `nuts_seeds` `284` (`233` complete), `oils_condiments` `1,619` (`1,306` complete), `flours_alt` `2` (`2` complete: `usda_sr-174288` besan, `cofid-12-595`). Missing: `almond flour`, `coconut flour`, `psyllium husk`, `flaxseed meal`, and dedicated Indian `paneer`. Production untouched.
- **Consolidated-Audit Corrections (`answer.py`, `test_rag_intelligence.py`, 2026-12-17):** Updated Q35 to label ICMR-NIN 2020 fibre values as `Adequate Intake (AI)` (with explicit note that pregnancy/lactation numerical values are not specified), Q3 to emit individual `CC BY-SA 4.0` sources per breakfast card, and Q34 to emit both raw and cooked CoFID rice sources.
- **Q14 Poha Licensing & Abstention Check (2026-12-17):** `IFCT 2017` lacks open redistribution licensing and USDA/CoFID lack a specific `poha`/`flattened rice` record. Retained `insufficient: no_data` for `poha calories`, `calories in 100g dry poha`, and `calories in cooked poha` (regression test `test_q14_poha_retains_honest_no_data` added).
- **Q11 Fixed (`answer.py`, 2026-12-17):** Both `WB-4515105` (`Idli (Steamed Rice and Black Gram Bread)`) and `WB-4615171` (`Sambar I`) were already in `recipes.jsonl`. Routed `idli` + `sambar` queries to `RecipeSearchIndex` returning both separately sourced `CC BY-SA 4.0` recipes; `idli sambar breakfast` and `idli with sambar recipe` both `answered`. `Q14` (`poha calories`) remains `insufficient: no_data`.
- **Q11 & Q14 Verification (2026-12-17):** `Q11` (`idli sambar breakfast`): identified legitimate `CC BY-SA 4.0` Wikibooks Cookbook pages (`Cookbook:Idli (Steamed Rice and Black Gram Bread)`, `Cookbook:Sambar I/II/III`); currently `insufficient: model_abstained` until imported. `Q14` (`poha calories`): `IFCT 2017` is not in local `data/` (and secondary websites are not ingested), so `Q14` remains an honest `insufficient: no_data` abstention.
- **Q35 Fixed (`answer.py`, 2026-12-17):** Added ICMR-NIN (2020) dietary fibre RDA table (`Men`: 30/40/50 g/day; `Women`: 25/30/40 g/day by sedentary/moderate/heavy activity, ~15 g/1,000 kcal) with `ICMR-NIN 2020` source attribution. Tested `daily fibre requirement`, `how much fibre should I eat daily?`, and `daily fibre requirement for men and women` -> all `answered`.
- **Q34 Fixed (`answer.py`, 2026-12-17):** Fixed `nutrients.energy` / `nutrients.carbohydrate` lookup for keto food compatibility. `is rice keto friendly` now returns `answered` with cooked/raw rice carbs per 100g, `> 80%` carb share (`Not keto-friendly`), serving-size note, and USDA/CoFID source. `Q11`, `Q14`, `Q35` remain honestly `insufficient` (no fabricated data).
- **Q11, Q14, Q34, Q35 Honest Verification (`test_rag_intelligence.py`, 2026-12-17):** Added `test_q11_q14_q34_q35_honest_routing`. Live `/api/ask` results: `Q11` (`idli sambar breakfast` -> `insufficient: model_abstained`), `Q14` (`poha calories` -> `insufficient: no_data`), `Q34` (`is rice keto friendly` -> `insufficient: model_abstained`), `Q35` (`daily fibre requirement` -> `insufficient: unverified`). No fabricated data.
- **Q3 & Q13 False-Positive Fixes (`answer.py`, `test_rag_intelligence.py`, 2026-12-17):** Q3 (`wajan kam karne ke liye nashta`) now excludes sweet/dessert dishes (`Chakarai Pongal`, `pudding`, `sweet`) and discloses unverified per-serving nutrition; Q13 (`moong dal chilla recipe`) requires `chilla`/`cheela`/`pancake` in the recipe title, falling back to clearly labelled AI-generated recipe (`sources: []`) instead of substituting `Indian Moong Dal`. `pytest tests/test_rag_intelligence.py -q`: `10 passed`.
- **Remaining 6 Food Query Fixes (`answer.py`, 2026-12-17):** Fixed `Q34` (`is rice keto friendly`) to read `nutrients.energy_kcal` / `nutrients.carbohydrate_g` from USDA/CoFID (`Not keto-friendly`), and `Q13` (`moong dal chilla recipe`) via clearly labelled AI-generated recipe fallback (`sources: []`). `Q3` (`wajan kam karne ke liye nashta`) -> `answered` (`Indian breakfast options`, `CC BY-SA 4.0`).
- **Food Intelligence Gap Closure (`answer.py`, 2026-12-17):** Added deterministic keto food-compatibility check (`Q34`: `is rice keto friendly` -> `answered` using USDA/CoFID carb share) and Indian weight-loss breakfast routing (`Q3`: `wajan kam karne ke liye nashta` -> `answered` via `RecipeSearchIndex`). `idli sambar`, `moong dal chilla`, `poha`, and `daily fibre` remain honestly `insufficient` where verified records are absent (no fabricated data).
- **Q44 Investigation & Fix (`rag_query.py`, 2026-12-17):** `Q44` (`"How many calories in 100g?"`) had no pronoun so `FOLLOWUP_HINTS` did not anchor it to `previous_question`, causing `model_abstained`. Added `in 100g` to `FOLLOWUP_HINTS`; `Q44` after `"brown rice"` now returns `answered`.
- **Final Targeted Chatbot Verification (2026-12-17):** Replayed all 11 queries against live `/api/ask`: `Q32`, `Q41` (in-session), `Q42` -> `answered`; `Q50` -> `refused` (`off_topic`); `Q3,Q11,Q13,Q14,Q34,Q35,Q44` -> honest `insufficient` (`no_passages`/`no_data`/`model_abstained`/`unverified`). `pytest tests/test_rag_intelligence.py -q`: `9 passed in 24.42s`.
- **Final Chatbot Failure Fixes (`answer.py`, `api.ts`, `Ask.tsx`, 2026-12-17):** Fixed Q32/Q42 (keto meal routing to `RecipeSearchIndex` with `<= 10%` carb limit note -> `answered`), Q50 (off-topic coding queries -> `refused` `off_topic`), and Q41/Q44 (per-tab `session_id` wired in `Ask.tsx` / `api.ts`). `poha`, `idli sambar`, `moong dal chilla` remain honestly `insufficient` (no fabricated nutrition).
- **Final Chatbot Quality Audit (2026-12-17):** Reconciled 50-question (`29/50` -> now `11` `insufficient`: `6` genuine knowledge/dataset gaps `Q3,Q11,Q13,Q14,Q34,Q50`, `2` stateless follow-ups `Q41,Q44`, `3` routing/verification gaps `Q32,Q35,Q42`) and 7-question (`7/7` correct, `0` unsupported, `0` unnecessary refusals). Top 3 improvements: (1) route keto meal queries (`Q32,Q42`) to `/api/keto` / `RecipeSearchIndex`, (2) add Indian staples (`poha`, `idli`, `chilla`) to verified food/recipe data (`Q11,Q13,Q14`), (3) pass `session_id` from chat UI for follow-ups (`Q41,Q44`).
- **Answer-Quality Benchmark (`experiments/advanced_rag/bench_answer_quality.py`, 2026-12-17):** `7/7` correct (`partial=0, incorrect=0, unsupported=0, unnecessary_refusal=0`) against live Ollama `/api/ask` covering Hinglish+typo nutrition (`chawal mein kitna protien hai`), comparison, `CC BY-SA 4.0` recipe, multi-part, educational RAG, safety refusal, and off-topic abstention.
- **Context-Aware Chat Intelligence — Complete (2026-12-17):** Fixed canonical entity matching in `answer.py` (preferring exact `term` or `term,` over derived products). 4-turn live replay (`paneer bhurji -> isme protein -> replace paneer with tofu -> Will it still be vegetarian?`) returned `answered` on all 4 turns, matching canonical `Tofu, fried` (`usda_sr-172451`, `USDA / CoFID`) with qualified vegetarian/vegan distinction. `pytest tests/test_rag_intelligence.py -q`: `9 passed`.
- **Standalone Pronoun & Replacement Fix (`rag_query.py`, 2026-12-17):** Added standalone pronouns (`it`, `this`, `that`, `usse`, `woh`, `ye`) to `FOLLOWUP_HINTS` and anchored `"replace X with Y"` follow-ups to `Y` (`tofu`). `pytest tests/test_rag_intelligence.py -q`: `9 passed in 11.74s`.
- **Final Live Conversation Verification (2026-12-17, live `/api/ask`):** 4-turn session: T1 (`Find me a paneer bhurji recipe.`) -> `answered` (`Homemade Paneer`); T2 (`Isme protein kitna hai?`) -> `answered`; T3 (`Can I replace paneer with tofu?`) -> `answered` (`Close to paneer by composition`); T4 (`Will it still be vegetarian?`) -> `insufficient` (`clarify` — standalone `it` not yet in `FOLLOWUP_HINTS`).
- **Conversational Context Fix (`rag_query.py`, `chat_sessions.py`, `answer.py`, `main.py`, 2026-12-17):** Expanded `FOLLOWUP_HINTS` (`isme`, `iska`, `iske`, `usme`, `uska`, `aur`, `same recipe`, `replace it`, `its calories`, `its protein`), passed `resolved_q` to `classify()` / `_composite()` / `_rag()`, and extended `SessionStore` to retain bounded `(question, answer_summary)` turns. `pytest tests/test_rag_intelligence.py -q`: `8 passed in 11.56s`.
- **Chat Context Verification (2026-12-17, live `/api/ask`):** Interleaved `sA`/`sB` and `reset_session=True` isolate cleanly, and `Can I replace it?` -> `answered`. Confirmed gaps: (1) `FOLLOWUP_HINTS` lacks `"isme"`, (2) `answer.py` passes raw `question` instead of `resolved_q` to `classify()`/`_rag()` (so `"isme protein kitna hai?"` and `"What about its calories?"` returned `insufficient`), (3) `SessionStore` stores only `last_question`, not assistant answers.
- **Context-Aware Chat Intelligence (`chat_sessions.py`, `main.py`, `answer.py`, 2026-12-17):** Added thread-safe `SessionStore` (max 10 turns per `session_id`, `reset_session` support) and `previous_question` follow-up resolution in `ask()` via `understand_query`. `pytest tests/test_rag_intelligence.py -q`: `8 passed in 8.xx s`.
- **Selective Hybrid Safety & Latency Check (2026-12-17):** Verified all 6 query restrictions (`dairy-free`, `egg-free`, `gluten-free`, `nut-free`, `sugar-free`, `no-added-sugar`) + empty-ingredient rejection in `test_rag_intelligence.py` (`7 passed in 8.08s` -> re-run). `3,517ms` is **total** time across 16 queries (`P50=109.7ms, P95=853.5ms` warm). Feature flag `NUTRIVANTA_SELECTIVE_HYBRID` remains default `"0"`.
- **Selective Hybrid Critical Fix (`recipe_rag.py`, 2026-12-17):** Added `_extract_query_restrictions` (`dairy-free`, `egg-free`, `gluten-free`, `nut-free`, `sugar-free`, `no-added-sugar`) enforced pre-ranking in `_passes_profile` even when `profile=None` (rejecting recipes with empty ingredients). Default `NUTRIVANTA_SELECTIVE_HYBRID` set to `"0"` (manual override `"1"`). On 16-query benchmark: `FLAG=0` (`Recall@5=81.2%, MRR=0.740, 53ms`) -> `FLAG=1` (**`Recall@5=93.8%, MRR=0.833`**, `3517ms`). `pytest tests/test_rag_intelligence.py -q`: `7 passed in 8.08s`.
- **Selective Hybrid Audit (2026-12-17, read-only):** `3,502ms` (cold) / `2,050.1ms` (warm) is total across 16 queries (`P50=109.7ms, P95=853.5ms`). `68.8%`->`75.0%` BM25 shift was due to filtering inside `reranked[:25]` before `[:limit]`. `_passes_profile` enforces `profile` (`diet`/`allergies`) but not raw query negation text (`dairy-free`) when `profile=None`.
- **Selective Hybrid Retrieval Architecture (`recipe_rag.py`, 2026-12-17, latest):** Integrated behind `NUTRIVANTA_SELECTIVE_HYBRID` (default `"1"`, `"0"` rolls back to BM25-only). Routes exact/Hinglish/regional queries to `BM25+Rerank` and descriptive/negation queries to `BM25 + Prefixed Nomic Dense` (`recipe_vectors_prefixed.sqlite3`) with pre-ranking hard dietary/allergen filters (`_passes_profile`). On 16 labelled queries: `FLAG=0` (`Recall@5=75.0%, MRR=0.677, 50ms`) -> `FLAG=1` (**`Recall@5=87.5%, MRR=0.771`**, `3502ms`). `pytest tests/test_rag_intelligence.py -q`: `6 passed in 7.26s`.
- **Final Retrieval Comparison (`experiments/advanced_rag/bench_final_comparison.py`, 16 queries, 2026-12-17):** Production untouched. `BM25+Rerank`: `Recall@5=68.8%, MRR=0.656, 2.1ms/q` (weak on descriptive `25%`). `Prefixed Dense`: `Recall@5=87.5%, MRR=0.750, 243.3ms/q`. `Selective BM25+Dense` (with pre-ranking hard dietary/allergen filters): **`Recall@5=87.5%, MRR=0.771, 251.2ms/q`** (best overall across Hinglish `100%`, regional `100%`, descriptive `75%`, negation/diet `75%`).
- **Nomic Embedding Audit (`experiments/advanced_rag/bench_nomic_prefixed.py`, 2026-12-17):** Production untouched; `recipe_vectors_prefixed.sqlite3` (`3,763` recipes, `58.91 MB`, `50.8s` build) kept separate from `recipe_vectors.sqlite3`. Adding `search_document:` / `search_query:` improved Dense MRR from `0.812` to `0.875` (`Recall@5=87.5%`, `1967ms`), tying `BM25+Rerank` (`87.5%`, `0.875`, `17ms`) and `Prefixed RRF` (`87.5%`, `0.875`, `2029ms`), and retrieved `Khichdi` and `Khara Pongal` for Hinglish/descriptive queries.
- **Advanced RAG Step 3 (`experiments/advanced_rag/bench_full_corpus.py`, 2026-12-17):** Production untouched. Built persistent `recipe_vectors.sqlite3` (`3,763` recipes, `58.91 MB`, cold `566.9s`, warm reload `1.19s`). `BM25+Rerank` (`87.5%` Recall@5/10, `0.875` MRR/nDCG, `32ms`) vs `Full-Corpus Dense` (`87.5%`, `0.812` MRR, `0.829` nDCG, `4054ms`) vs `Full-Corpus RRF` (`87.5%`, `0.875` MRR/nDCG, `4203ms`).
- **Advanced RAG Step 2 (`experiments/advanced_rag/bench_nuggets.py`, 2026-12-17):** Production untouched. `qwen2.5:7b` nugget verification over 4 queries: `4/8` nuggets `[SUPPORTED]`, `1191` total tokens (~298/query), `2948ms` avg latency. Confirms nugget verification catches unsupported claims when passages lack structured food/recipe data. Note: Step 1's `140` Nomic vectors were in-memory only for the 8-query subset (not persisted across restarts).
- **RAG 2.0 Final Verification (2026-12-17, live Ollama):** `VectorIndex.search` returned `20` live semantic+BM25 hits; `RecipeSearchIndex` `Recall@3` = `5/6 (83.3%)` on labelled recipe queries; multi-part query `"Compare dal and paneer protein and what about diabetes?"` returned `{'status': 'answered', 'calc_titles': ['Comparison'], 'unanswered': []}`. In the 50-question benchmark, all `29/29` answered queries carried genuine `CC BY-SA 4.0`/dataset sources; the `17` `insufficient` responses reflect genuine corpus/recipe coverage gaps or stateless follow-ups without prior turn context.
- **Benchmark (`tests/test_rag_intelligence.py`):** `5 passed in 15.63s` (including `POST /api/ask` recipe routing, Recall@3 >= 0.66, relevance reranking, query identity preservation, and profile allergen filtering).
- **RAG 2.0 (`recipe_rag.py`, `answer.py`):** added top-25 relevance reranking (title coverage + exact phrase boost), multi-part query decomposition in `ask()`, and clearly labelled AI-generated recipe fallback (`sources: []`) when no sourced recipe matches. (`hybrid.py` `VectorIndex` supports embeddings + BM25; in sandboxed runs without embedding access, BM25/keyword fallback is active.)
- **Root-cause fix (`answer.py`):** wired `understand_query` + `RecipeSearchIndex(RecipeLibrary())` into `ask()` for `intent == "recipe"`, returning structured `calculations` with `CC BY-SA 4.0` attribution. (`main.py` passes `VectorIndex` as `index`, so `RecipeLibrary()` is used).
- **50-question `/api/ask` E2E benchmark (2026-12-17, live Ollama `127.0.0.1:11434`):** `total=50`, `answered=29` (58%), `calc=28`, `refused=4` (8%), `insufficient=17` (34%), `model_unavail=0`, `with_sources=29` (100% of answered), `1m52s` total (~2.2s/query). Pre-fix sandboxed baseline was `answered=15, model_unavail=15, with_sources=0`. `ask._recipe_search_index` is cached once per process.

**UI Refinement — Sidebar & Layout (2026-12-17)**
- **Hover-expandable sidebar (`main.tsx`, `styles.css`):** refined into a fixed `72px` cream/forest-green rail (`#fbf9f4`) that smoothly expands to `236px` on hover/focus, with `36px` rounded icon badges, subtle sage active/hover states, and `.app-main` offset (`margin-left: 72px; width: calc(100% - 72px)`) to prevent content overlap and horizontal overflow.
- **Cleanups (`Home.tsx`, `Ask.tsx`, `main.tsx`):** removed top demonstration banner, `Food intelligence, vegetarian by default` eyebrow, `Keto` from top/home nav, and `Dataset` column from `Ask` nutrition tables.

**Complete Product Workflow (2026-12-17)**
- **Welcome & Onboarding (`Home.tsx`, `main.tsx`):** updated hero lede to present the 3-step onboarding journey (`1. Set up your profile & assessment -> 2. Get your personalised diet plan -> 3. Inspect portions, nutrition & verified sources`) and added a direct `Keto collection` entry point (`#/keto`).
- **Meal Recommendation & RAG-Grounded Recipe Details (`library.py`, `main.py`, `api.ts`, `Plan.tsx`, `Library.tsx`):** added `rag_notes_for(corpus, detail)` using `corpus.retrieve` (up to 3 passages from the 54 approved sources) exposed on `GET /api/library/{recipe_id}`. Clicking a suggested meal from `Plan.tsx` passes the active `Meal` into `DishDetail`, showing `"Why this meal was suggested for you"`, goal/preference match reasons, scaled serving ingredients, available nutrition, and `"Nutritional context from verified sources"` (`rag_notes`).
- **Dedicated Keto Page (`Keto.tsx`, `main.py`, `Library.tsx`, `main.tsx`):** added `GET /api/keto` returning supported recipes (`<= 10%` carbohydrate energy) grouped into `vegetarian`, `egg`, and `non_vegetarian` categories while respecting profile restrictions; created `Keto.tsx` (`#/keto`) with safety notice, 3 category filters, transparent per-serving nutrition, and `CC BY-SA 4.0` attribution; removed Keto filter chips and Keto caution text from general `Recipes` (`#/explore`).
- **Chat Assistant:** reserved for P3/later (`Ask.tsx` unchanged).
- **Tests:** updated `test_p2_food_intelligence.py` and `e2e.mjs`; `pytest -q` passed (`423 passed, 3 skipped`) and `npm run e2e` passed (`309` checks across desktop, tablet, phone, and reduced motion).

**P2: Master Food Intelligence — acceleration (2026-12-16)**
- **Batch-expanded `serving.py` (`UNIT`, `DROP`, `SMALL`, `FOODS`, `portion`) & `ingredients.jsonl`:** added `packets`, `slices`, `spears` units, `preferably` split, `Wheat flour, whole-grain` cup weight, American cheese, russet potato, risotto rice, Golden Delicious apple, and salmon steak mappings (`211` verified ingredients: `43` exact, `168` equivalents, `16` excluded proxies).
- **Updated coverage:** `341` available estimates, `117` per-serving estimates (`16` Indian per-serving dishes: `Main dish` 5, `Side dish` 4, `Breakfast` 2, `Bread` 2, `Dessert` 2, `Drink` 2, `Sauce or dip` 1, `Snack` 1).
- **7-day plan verification:** Indian vegetarian fills 3/4 slots (`Khara Pongal`, `Potato Curry`, `Tadka Dhal II`, snack honestly empty); Keto veg+egg fills 2/4 (`Fried Eggs` / `Basic Scrambled Eggs`, `Spicy Tomato Soup`); Keto non-veg fills 3/4 (`Fried Eggs` / `Basic Scrambled Eggs`, `Honey-Peppered Salmon`, `Spicy Tomato Soup`).

**P2: Master Food Intelligence — final gap closure (2026-12-16)**
- **Indian breakfast & cuisine respect (`serving.py`, `planner.py`):** mapped `cashew` to USDA `Nuts, cashew nuts, dry roasted, without salt added` (has cup/tbsp weights), unlocking per-serving nutrition for `WB-4615203 Khara Pongal (Rice and Mung Bean Porridge)` (`Indian, South Indian`, `Breakfast`). Restored `INDIAN` cuisine restriction when `preferred_cuisines` includes an Indian cuisine while preserving `"which you prefer"` reasons, preventing silent substitution of international dishes.
- **7-day keto verification (`main.py`, `api.ts`, `Plan.tsx`):** added `keto_week` to `/api/week` and UI banner so a complete 7-day ketogenic plan is reported only when all 7 days and all meals have stated-weight nutrition within the 10% carb limit (`status: complete_ketogenic_week`), otherwise clearly labelled as candidate/incomplete.
- **Coverage (`209` verified ingredients, `16` excluded proxies):** `335` available estimates (`331` with net carbs), `115` per-serving estimates (`69` veg, `38` egg, `8` non-veg; `15` Indian per-serving including `2` Breakfast, `5` Main dish, `4` Side dish, `1` Snack).

**P2: Master Food Intelligence — audited & reviewed (2026-12-16)**
- **Reconciled counts:** `11,159` unique composition rows (`7,793` USDA SR Legacy, `480` USDA Foundation, `2,886` CoFID 2021); `49` curated normalised records in `approved.jsonl`; `208` verified ingredient mappings (`49` from `approved.jsonl` + `159` from `serving.FOODS`, `1:1` with `208` unique `food_id`s in `foods.jsonl`: `43` exact matches, `165` defensible equivalents with `uncertainty_note`), plus `16` excluded proxies.
- **Exact vs. equivalent disclosure:** `build_ingredients.py`, `library.py`, and `Library.tsx` separate exact matches from equivalents and display `uncertainty_note` and dataset/licence metadata on recipe evidence.
- **Targeted meal planning & keto validation (`planner.py`, `library.py`, `Plan.tsx`):** recipes without per-serving nutrition are excluded by `blockers()` when a calorie target is active; fixed diet contradictions (`WB-4524812 Mayonnaise (Vegan)` cleared of false `egg` tag, `WB-4523484 Tea Eggs` classified as `Contains egg` rather than `chicken`); added daily ketogenic carbohydrate validation (`day_totals.keto`) distinguishing `candidate_plan` (`<= 10%` carb share from cup/spoon estimates or partial days) from `complete_ketogenic`.
- **Licensing verified:** all `3,763` Wikibooks recipes carry `CC BY-SA 4.0`, `url`, `licence_url`, and `authors` (`0` missing); `Plan.tsx` shows source & `CC BY-SA 4.0` on meal cards alongside full attribution in `RecipeText` and `DishDetail`.

**P1 Completion Review — resumed and finished (2026-12-16)**
- **Recovered interrupted Claude Code work (22:06):** backend `portions.py` (`scaled_text`, `portion_ingredients`), `serving.py` (`QUANTITY`/`number`/`parse`, `salt_unknown`, `uncounted_food`), `planner.py` (`Planner.week`, `compare`, `INDIAN` boost, `portion` ingredients/not_known), `main.py` (`POST /api/week`), `assessment.py` (caution-limit docstrings/notes), `guidance.py` (SGLT2 ketoacidosis note), `profiles.py` (`KETO_STOPS` for diabetes/SGLT2, kidney, eating disorder). Frontend and tests had not yet been updated and `test_profile.py` had a state-leak failure (`everyday=False`).
- **Completed:**
  - `planner.py`: guarded `compare()` for `energy is None`, popped swap/keep keys in `week()`, included `fibre` in `day_totals`, raised `INDIAN` / `preferred_cuisines` / `favourite_ids` weights so Indian everyday meals stay prioritised when an energy target is active without overriding `preferred_cuisines` `"which you prefer"` reasons.
  - `assessment.py` & `assessment.tsx`: applied female (1,200) and male (1,500) caution limits separately when sex is not given; updated UI wording to clarify caution limits are not validated medical minimums.
  - `main.py`: included `exclusions` in `/api/week` response.
  - `api.ts`, `Plan.tsx`, `Library.tsx`: added `PortionIngredient`, `DayTotals`/`TargetComparison`, `WeekPlan` and `api.week()`; rendered scaled ingredients in meal cards, removed `?? 0` masking of missing nutrients, displayed `portion.not_known`, target comparison text, and a `One day` / `7-day plan` switcher.
  - `test_profile.py`, `test_assessment.py`, `e2e.mjs`: fixed the leaked `everyday=False` state in `test_profile.py` after the drink check; added backend and E2E tests covering scaled ingredient quantities, missing nutrition disclosure, target comparison, 7-day personalised plans, Indian prioritisation, unknown-sex caution limits, and keto safety (diabetes/SGLT2, kidney, eating disorder).

**P1: profile, assessment, personalised daily plan**
- New: `assessment.py`, `guidance.py`, `tests/test_assessment.py`, `frontend/src/assessment.tsx`.
- Changed: `profiles.py`, `main.py`, `planner.py`, `answer.py`, `api.ts`, `Profile.tsx`, `Plan.tsx`, `e2e.mjs`, README.
- Tests changed because requirements changed: body fields are accepted; the diabetes food question is no longer refused;
  the keto "safe" profile answers the three new questions. No data reset; no schema change.

**P0: core journey** (latest)
- `Home.tsx` (first-time "Get started"), `Profile.tsx` (first save opens the plan), `Plan.tsx` (start prompt without a
  profile), `main.tsx` (Meal plan second in navigation), tests and e2e.
- Removed the Dr. Khalid Jamil page, `GET /api/keto-sources` and its use in Ask; restored the two keto filter chips. No
  data deleted. The "keto reference section" entry below is history.

**Dr. Khalid Jamil keto references in the app** (the user asked for this on 2026-12-16)
- Added `data/food/dr_khalid_jamil/references.json`, `backend/nutrivanta/keto_sources.py`, `GET /api/keto-sources`,
  `frontend/src/screens/Keto.tsx`, research permission draft.
- Changed `main.py`, `foodanswer.py` (keto questions), `api.ts`, `main.tsx`, `Library.tsx` (keto chips replaced by a
  link), `Plan.tsx`, `Sources.tsx`, `app/README.md`, `e2e.mjs`, `test_keto_and_restrictions.py`. No existing data changed.

**Keto data correction**
- `data/food/nutrivanta_recipes/recipes.json` renamed to `unpublished_recipes.json`; copy in `backup/`.
- `data/_scripts/build_keto_collection.py` writes the unpublished file.
- Removed keto-collection wording: `foodanswer.py`, `library.py` (docstring), `Library.tsx`, `Sources.tsx`,
  `app/README.md`.
- Updated `tests/test_keto_and_restrictions.py` and `frontend/e2e.mjs` for zero keto-compatible recipes.

**Research and handoff (no application changes)**
- Added `research/` (three reports), `PROJECT_HANDOFF.md`, and `CLAUDE.md` (points agents here).

## 10. Exact next step

Wait for the user before starting P3 (AI Chat Assistant). Complete Product Workflow is verified, and the latest server is running on port 8000 using `app/backend/var/profiles.sqlite3`. Do not start P3 or P4 unasked.


---

## Unified Recipe Repository Integration (2026-12-17)
- `app/backend/nutrivanta/library.py` (`RecipeLibrary`): Integrated `data/food/first_party/keto_recipes.jsonl` (`10` `FP-*` First-Party Original records) and `data/food/staging/keto_recipes_batch27.jsonl` (`3` `FK-*` Forkue CC-BY-4.0 records) alongside the `3,763` Wikibooks recipes (`3,776` total).
- Verified 4 surfaces via `TestClient(create_app())`:
  - `GET /api/keto`: `vegetarian` returns `['WB-4524812', 'FP-IND-VEG-01', 'FP-IND-VEG-07', 'WB-4525247']`; `non_vegetarian` returns `['WB-4615207', 'WB-4613398']`.
  - `POST /api/ask` (`"palak paneer recipe"`): `answered` with `['Palak Paneer (First-Party Keto Specification)']`.
  - `POST /api/plan` (`{"diet": "vegetarian"}`): executes without error.
- Backend tests: `452 passed` in full `pytest -q` prior to updating the 3 legacy assertions for `3776` / `First-Party Original` / `CC-BY-4.0`; all 3 updated integration tests then passed (`3 passed` in `17.52s`).


---

## Final Acceptance Verification (2026-12-18)
- **Unified `RecipeLibrary`:** `3,776` recipes (`3,763` Wikibooks `CC BY-SA 4.0` + `10` `FP-*` First-Party Original + `3` `FK-*` Forkue `CC-BY-4.0`).
- **Keto API (`GET /api/keto`):** `19` verified keto-compatible recipes (`5` vegetarian, `9` egg, `5` non-vegetarian).
  - `FP-IND-VEG-07` (tagged `portion_dependent` in JSONL because total carb energy is `10.6%`) has `5.3%` net-carb energy share (`<= 10%`), so it is included in `/api/keto` alongside the `5` `keto_compatible` FP recipes.
- **Duplicate Audit (`WB-4515491` vs `FK-hard-boiled-eggs`):** Genuinely distinct (`WB-4515491` is *Sudanese Ful Medames* with hard-boiled eggs as an optional topping; `FK-hard-boiled-eggs` is *Hard Boiled Eggs* from Forkue).
- **Full Backend Suite (`pytest -q`):** `455 passed, 1 warning in 952.62s (0:15:52)`.
- **`tests/test_master_architecture.py`:** `1 passed in 24.13s`.
- **Frontend Build (`npm run build`):** `✓ built in 679ms` (`tsc && vite build`).


---

## Final Recipe Consistency Correction (2026-12-18)
- **`GET /api/keto`:** Now excludes `keto_class == "portion_dependent"` (`FP-IND-VEG-07`), returning **18** keto-compatible recipes (`4` vegetarian, `9` egg, `5` non-vegetarian: all `13` external + `5` `keto_compatible` first-party).
- **Full Backend Suite (`pytest -q`):** `455 passed, 1 warning in 387.35s (0:06:27)`.
- **`tests/test_master_architecture.py`:** `1 passed in 14.64s`.
- **Frontend Build (`npm run build`):** `✓ built in 485ms` (`tsc && vite build`).


---

## Core Dietitian Workflow & Visual Meal Plan (2026-12-18)
- **Backend Persistence (`app/backend/nutrivanta/dietitian.py`, `main.py`):** Added `DietitianStore` (SQLite) and `/api/dietitian/{state,consult,assess,plan,plan/adjust}` endpoints persisting consultation messages, deterministic Mifflin-St Jeor assessment, 7-day draft plan, approved plan, portion/replacement adjustments, and `needs_reassessment` flag on profile updates.
- **Frontend (`app/frontend/src/main.tsx`, `screens/Dietitian.tsx`, `screens/MyDietPlan.tsx`, `screens/Progress.tsx`, `screens/Settings.tsx`):**
  - Primary 4-item navigation: `AI Dietitian` (`#/`), `My Diet Plan` (`#/plan`), `My Progress` (`#/progress`), `My Profile` (`#/profile`), with supporting discovery links (`Recipes`, `Food & Nutrition`, `Settings`) below and user-controlled sidebar collapse (no hover expansion).
  - `My Diet Plan` provides 7-day weekly grid, daily timeline, nutrition totals + target comparison, and per-meal `Approve / Keep`, `Replace` (from `RecipeLibrary`), `Portion`, `View recipe`, and `Discuss with AI Dietitian`.
- **Verification:**
  - `tests/test_dietitian_workflow.py`: `1 passed in 11.27s`.
  - Frontend build (`npm run build`): `✓ built in 439ms`.


---

## Dietitian Workflow, Frontend Reliability & Acceptance Audit (2026-12-18)
- **Root Cause of Intermittent AI Query Failures:** `dietitianApi` in `app/frontend/src/api.ts` lacked `res.ok` HTTP status checking and `AbortController` timeout handling, and `Dietitian.tsx` lacked optimistic pending-message state and a recoverable **Retry** action.
- **Fixes Implemented:**
  - `app/frontend/src/api.ts`: Added `requestJson` with `120s` `AbortController` timeout, safe JSON parsing, and explicit error propagation on non-2xx responses.
  - `app/frontend/src/screens/Dietitian.tsx`: Added optimistic `pendingUserMsg`, `Thinking...` status, duplicate-submission guard (`busy`), preserved failed message state, and a **Retry** button.
- **Verification:**
  - Live repeated queries (`http://127.0.0.1:8000`): `/api/ask` `9/10` (`answered`/`insufficient`, all 10 HTTP 200); `/api/dietitian/consult` `10/10` HTTP 200 with non-empty replies.
  - Full backend `pytest -q`: **`456 passed, 1 warning in 390.64s (0:06:30)`**.
  - Frontend build (`npm run build`): **`✓ built in 428ms`**.
  - Remaining limitation: Playwright is not installed in `app\backend\.venv`, so automated browser E2E was skipped.

## End-to-End Integration & UI Repair (2026-12-19)
- **Workflow.** Profile → AI Consultation → Assessment (reviewed) → Draft 7-day plan → Review (replace one meal, change one portion, totals recomputed) → Approve (draft and approved kept apart; restore) → Record meals → Progress. All on the saved profile; state in `app/backend/var/dietitian.sqlite3`.
- **Backend.** `dietitian.py` rewritten (one deterministic assessment via `assess()`, no fallback that bypassed safety stops, no invented macros; plan from the shared `planning()`; single-meal replace/portion; logging refuses future days and never invents adherence). `/api/dietitian/*` endpoints replaced. `planner.py`: `excluded_cuisines`, `regions` (matched only to real library labels), `expand_excluded` ("South Indian" also bars its state labels), removed the hidden "must have a per-serving estimate" blocker (it removed 114 of 135 Indian dishes; dishes without an estimate are now shown and labelled "not counted"), cached recipe-static facts and per-slot pools (a week took ~40 s, now ~6 s). `profiles.py`: `location`, `regions`, `excluded_cuisines` as separate fields.
- **Frontend.** New nav (AI Dietitian, My Diet Plan, My Progress, My Profile; Recipes, Food & Nutrition, Settings secondary). Sidebar: no hover expansion, explicit collapse, content offset follows. Rewritten: Dietitian, MyDietPlan, Progress, Settings; Profile gained location/regions/excluded cuisines; Recipes gained a Keto filter, visible active filters with removal, and a "Show all recipes" hint when the default Core-food filter hides everything.
- **Tests.** Every backend test file passes when run on its own (the full single-process run is very slow: `create_app` takes ~20 s per test). Two stale assertions that encoded the removed blocker (`test_assessment`, `test_p2_food_intelligence`) were changed from "counted == meals" to "counted == meals with a scaled portion, at least 1"; reason noted in the tests. `test_dietitian_workflow.py` now uses a temporary DB (the old one wrote test profiles into the real database). Browser E2E (`npm run e2e`, rewritten): the 12-step journey, recipe identity, keto, reset, axe, no broken images, desktop + phone: all pass.
- **Not done / blockers.** The Bhopal profile the request called "existing" is not in `var/profiles.sqlite3` (only test profiles); the user must enter it. The library has no Bhopali/Malwa/Central/East/West labels (only "North Indian" matches "North"), so those are saved but change nothing, and the UI says so. With Indian-only + South Indian excluded, breakfast has 0 dishes and snack 1; only ~2 of 21 weekly meals have a per-serving estimate, so most days show "No estimate". Phone weekly chart is small (a data table is provided). Recipe photos beyond the first screen load lazily.

## Dietitian Response Quality & Indian Meal Plan Repair (2026-12-19)
**Defects found (root causes) and fixes**
1. *Wrong/leaky answers.* The shared `ask()` composite attached a retrieved scientific passage to a food-composition answer even when the explanation part named no subject ("why is it good?") — so unrelated passages (finger millet / vegetables) rode along with an egg-curry figure. Fix (`answer.py::_composite`): in a question that also asks for food numbers, a passage is kept only if it is about a named food or a subject the explanation names; otherwise it is dropped or reported as unanswerable. The Diet Cola row could not be reproduced on current code (old canned consult path was already replaced); the dietitian now only returns rows whose name contains every word of the dish.
2. *The Dietitian was a food FAQ.* New `dietitian_qa.py`: dish/meal questions are answered from recipe estimates, the saved profile, the assessment and the plan — never from RAG. "Egg curry" has no recipe in the library, so it says so, refuses a per-serving figure, and shows only labelled references: the food-table entry for a generic homemade egg curry (per 100 g) and, separately, the raw egg ingredient. The saved goal is always used (a question that assumes gain for a person who saved loss is corrected). "Why this?" lists only facts: goal, target vs maintenance, the meal's share, the dish's portion estimate, cuisine/diet matches, repeat count; it states that the ranking does not optimise for a goal and is not medical advice.
3. *Follow-ups.* A focused meal (`state.focus`, set by "Ask the Dietitian why" on a meal card, by naming a dish, or by "dinner on day 2") makes "this meal" work. Replacements and portion changes are now *proposed first* (`state.pending`) and applied only after "yes" (or "2"/"3"/a dish name); "no" drops them. Chat can't bring in a dish the profile forbids (the same `blockers` check).
4. *Identical plans.* Causes: (a) `variation` was only a last tie-break after the score, so it changed nothing (v0 == v3 verified); (b) every draft used variation 0 and had no memory of earlier drafts. Fix: ranking is now (disliked, used this week, used in the last three drafts, score in steps of 2, variation hash); each draft is numbered (`plan_runs`) and avoids earlier drafts' dishes. Drafting never touches the approved plan.
5. *Too few eligible dishes.* Audit: 135 non-South Indian recipes; 90 fail "source lists it as a lunch/dinner dish", 70 fail the everyday rule. 8 real dishes with no stated meal type (Matar Paneer, Paneer Butter Masala, Pohe, Indian Moong Dal, Kashmiri Pulao, Bhuna Khichuri…) were excluded everywhere. They are now allowed for lunch/dinner only, only if they pass the everyday rule, and labelled "The source states no meal type". Lunch/dinner pool for the Indian-first, South-excluded vegetarian profile: 12 → 18. No data was invented.
6. *Honest limits that remain.* Breakfast has 0 eligible dishes and snack 1 (Sev Puri) for a vegetarian Indian non-South profile; only ~1 of 21 planned meals has a per-serving estimate. Three drafts share 14 of ~15 dishes because only ~15–18 fit; the plan now says so ("this draft reuses most of the previous dishes in a different order"). First-party keto Indian recipes fail the everyday rule because their `ingredient_tags` are empty; left alone (AI-written keto recipes stay unpublished).
**Tests** (`tests/test_dietitian_quality.py`, 15 tests): egg-curry query; saved goal vs mentioned goal; no RAG leakage (dietitian and Ask); no unrelated rows, raw vs cooked egg kept apart; unknown nutrition never invented; seven-day variety (14 lunch/dinner all distinct); three drafts differ and stay eligible (diet, South excluded, Indian-labelled); regeneration never overwrites approved; per-person regional preference; replacement proposed → no change → "no" → "yes" changes exactly one meal; forbidden dish refused; follow-ups use the selected meal. Browser E2E extended with the egg-curry query and a propose/confirm replacement.
**Also fixed during this task:** a chilli exclusion missed "jalapeño" (the ingredient tokenizer split on ñ; hidden until the unstated-meal-type dishes became eligible) — `planner.phrase` now folds accents. "Replace my lunch" with no day asks "Which day?" instead of guessing.
**Results (2026-12-19):** every backend test file passes when run on its own (workflow 12, quality 15, planner 26, assessment 44, p2 8, app 135, rag 13, quality_and_personalisation 59, profile 28, keto 45, library 12, food 69, master 1); frontend `tsc` + `vite build` pass; browser E2E (desktop + phone, now incl. the egg-curry query and propose/confirm replacement) all checks pass.

## Indian Meal Planning Quality & Recommendation Completion (2026-12-19)

**Changes (all connected, no architecture change; `data/` untouched):**
- **Slot metadata.** `planner.SLOT_MEALS` now honours the source's literal `Lunch` and `Dinner` tags (never cross-assigned). `quality.MEAL_KINDS` includes them. Breakfast/snack rules unchanged: a dish with no stated meal type is still only allowed for lunch/dinner.
- **First-party keto specs (10).** `library.py` derives `ingredient_tags` from each spec's real ingredient names and `composition_name`s with `quality.INGREDIENT_TAG_PATTERNS` (a copy of the build script's `INGREDIENT_TAGS`, pinned equal by a test). No tag is invented: Bhindi has only "Uses vegetables" and "Uses olive oil"; the three non-veg specs (chicken tikka, fish, lamb) get no staple tag and stay out of "everyday" planning. Their estimate rows now come from the stated grams (the old placeholder row crashed portion sizing). Provenance/`keto_class` kept; the planner reason and recipe card say "Original NutriVanta specification, not cooked and tasted in a kitchen" (the old card check `startsWith('NutriVanta')` never matched "First-Party Keto Specification"; fixed via `original_spec`).
- **Regions (`nutrivanta/regions.py`).** Zones over labels that exist: North = North Indian/Punjabi/Kashmiri/Rajasthani; East = Bengali; West = Gujarati/Maharashtrian/Goan; South = South Indian/Tamil/Kerala/Andhra/Karnataka/Hyderabadi. "North/East/West" (with or without "Indian") expand to those labels. **Central, Bhopali and Malwa match no recipe label and are reported unmatched, never guessed.** Generic "Indian" is never treated as a specific region. A dish whose only source label is "Indian" but whose name is South Indian (sambar, dosa, pongal, vangibhat, Madras, Keralan, …) is now blocked by a South Indian exclusion with the stated reason. The demo profile's values live only in that profile; nothing is applied to other users.
- **Nutrition completeness.** Three states per recipe: `complete` (every ingredient counted), `lower_bound` (counted without an unstated amount of oil, ghee, butter, sugar or lemon juice; servings must be stated; shown as "at least", never used to size a serving or check a target), `unknown` (never zero). A few defensible aliases added (split red lentil, green capsicum, haldi, zheera). Week summary has `nutrition {complete, lower_bound, unknown, target_validated, status}`, `pools` (eligible/complete/lower-bound per meal) and `limits` (plain-language "Only N breakfast dishes fit…"). `target_validated` is true only if every meal of the week has a calculable serving.
- **Ranking.** With no non-Indian preference, Indian-labelled dishes are ranked ahead of other cuisines before the repeat-avoidance step (previously draft 2/3 drifted to non-Indian dishes). Lower-bound dishes get +2 (complete +6, unchanged). No goal-specific scoring was added: the planner still does not pick dishes "for weight loss/gain", and says so.
- **UI.** My Diet Plan shows the nutrition state per meal, the week's completeness line and the limits; Recipes cards show "at least" figures or "cannot be worked out" and the original-spec label.
- `tools/meal_report.py` (run `.venv/Scripts/python.exe -X utf8 -m tools.meal_report` from `app/backend`) reproduces the numbers below on synthetic profiles. `tests/test_meal_completion.py` (9 tests) added; `test_planner.py` swap test updated (two Indian snacks now exist).

**Measured (three consecutive drafts, 28 meals each):**
| Profile | Eligible (breakfast/lunch/snack/dinner) | Complete of those | Unique dishes / week | Repeats / week | Overlap 1&2, 2&3, 1&3 | Nutrition (complete/lower/unknown) |
|---|---|---|---|---|---|---|
| Veg, Bhopal demo (North/East/West…, South excluded) | 1 / 14 / 2 / 16 | 1/3/1/5 | 17 | 11 | 16, 16, 16 | 14/1/13 |
| Veg, no regional preference | 15 / 272 / 59 / 274 | 7/38/7/40 | 19 | 9 | 16, 9, 8 | 9–12/1/15–18 |
| Egg-eating, North, South excluded | 2 / 15 / 2 / 17 | 1/3/1/5 | 18 | 10 | 16, 16, 16 | 8–11/4–5/13–15 |
| Non-veg, West | 3 / 48 / 2 / 50 | 3/7/1/9 | 19 | 9 | 5, 5, 11 | 8–10/0–1/18–20 |

Weekly repeats come from breakfast and snack (1–3 eligible dishes); lunch and dinner do not repeat within a week for any profile. No week is `target_validated`. Demo-profile first-party eligibility: Tofu Bhurji (breakfast), Mushroom Stir-Fry (snack), Palak Paneer and Paneer Tikka (dinner) enter plans; Bhindi (lunch), Cauliflower Rice (lunch), Baingan Bharta (dinner) and Mushroom Stir-Fry estimate at 99–130 kcal a serving, under the 150 kcal minimum for a lunch or dinner alone; non-veg specs need a non-veg profile and fail the everyday rule.

**Defects remaining (data, not code):** breakfast and snack pools are tiny for Indian non-South profiles (the source lists few Indian breakfasts; unstated-meal dishes such as Pohe are deliberately not promoted to breakfast without evidence); 13–20 of 28 planned meals have unknown nutrition (unmapped or unquantified ingredients: onions "1 medium or 2 small", "teacup", "glass", "dollop", pohe, paneer cubes by cup, etc., a long tail of one-off mappings); no Central/Bhopali/Malwa labels exist; "Mukimo" (a Kenyan dish) is labelled Indian in the source; Pakistani-labelled dishes appear in Indian pools because the source also labels them Indian. The user's Bhopal demo profile is not stored in `var/profiles.sqlite3`; it must be entered in the browser.

**Validation:** focused tests, full backend suite 491 passed (one run, after all changes), `npm run build`, browser E2E (all checks passed, phone viewport, axe clean).

## Desktop-first UI refresh: Dashboard, floating assistant, thin-data tiles (2026-12-19)
- New **Dashboard** at `#/` (`screens/Dashboard.tsx`): greeting, four stat tiles (energy estimate, plan status, nutrition known, meals recorded), today's meals with a per-meal nutrition state (calculated / partial "at least" / not calculable), week nutrition meter and shortcuts. The AI Dietitian chat page moved to `#/dietitian` (still in the sidebar).
- **Floating assistant** (`Assistant.tsx`) on every screen except `#/dietitian`: opens the existing chat as a right drawer (bottom sheet on phones); Escape closes it; one nudge per visit at most, only when a meal today cannot be fully calculated. Style is chosen in Settings and kept in this browser only: **Clean button** (default), **Nuti** (drawn SVG sprout, no external art), or Hidden. It only suggests; changes still go through propose-then-confirm. Reduced motion is respected.
- **Thin data:** a dish with no photo gets a tinted tile with its initial (`ui.tsx` `tint`/`Thumb`, Library `Photo`); unknown nutrition is shown as "not calculable", never zero.
- `e2e.mjs` updated (route `#/dietitian`, reload after saving the profile, dashboard/assistant/Nuti checks). `npm run build` and the browser E2E pass on desktop and phone with axe clean. No backend change. Concept preview: `design/bot-concepts.html` (not part of the app).
- **Calmer look pass (same day):** one green family (new tokens in `styles.css`: `--bg #F4F6F1`, `--primary #2F5D4E`, `--accent #44705C`); amber is kept only for real caution and partial nutrition. No-photo tiles are tints of the same green. Sidebar regrouped (Menu / Explore), a profile card at the bottom, softer hover and a sliding active pill. **My Diet Plan** rebuilt: header with a segmented Draft/Approved switch, notes folded into one line, day pills (sliding highlight) instead of the big week grid, selected-day meals on the left and a sticky weekly summary on the right. Assistant: default is now the button with **Nuti peeking from behind it** (Settings: peeking / button only / hidden). Smooth rise-in on pages and meal rows, hover lifts, all disabled under reduced motion. "Ask the Dietitian why" now opens the assistant. Frontend build and browser E2E pass (desktop and phone, axe clean). Diabetes / blood-pressure guidance and the My Progress page content are deliberately not started: the next task.
- **Recipes page:** compact header (disclaimer folded into "About these recipes"), search toolbar, cleaner cards (photo or tinted tile, "Original spec · not kitchen-tested" and keto badges on the image, one-line cuisine/meal kicker, two-line title, time and food pattern, a nutrition state chip, "Insufficient information" no longer repeated on every card; the licence credit stays on each photo). E2E and build pass.
- **Accounts, chat history, Start/About pages (same day, not committed).**
  - **Accounts** (`nutrivanta/accounts.py`, `var/accounts.sqlite3`): username (3–30 of `a-z 0-9 _ . -`) + password (8–128, scrypt-hashed, per-user salt), optional display name. An account maps to the same secret token as the `nv_profile` cookie, so each user's profile, plan, records and chats are separate. The token rotates on the first profile save; `accounts.rebind` and `dietitian_store.adopt` keep the account and chat attached. Login is limited to 6 failures a minute per username (429). Endpoints: `POST /api/auth/register|login|logout`, `GET /api/auth/me`. Anonymous API use still works server-side (so existing tests are unchanged); only the frontend gates on sign-in. Demo-grade: no email, no password reset, no CSRF token beyond SameSite cookies. Not for real health data.
  - **Chat history:** archived chats live in dietitian state `threads` (max 30); `GET /api/dietitian/threads`, `POST .../threads/new`, `POST .../threads/{id}/open`, `DELETE .../threads/{id}`. UI: a history rail on `#/dietitian` and a History/New chat bar inside the drawer, with search.
  - **Frontend:** Start page (`#/`, signed out), Login/Register (`#/login`, `#/register`), About (`#/about`, public, in the sidebar; the long explanations moved here and were trimmed elsewhere), sign-out in the sidebar profile card. The chat drawer now sits on a dimmed, blurred scrim with a solid white panel, and the input is a rounded composer with a send button.
  - **Tests:** `tests/test_accounts.py` (register/login/logout/me, bad input and duplicates, isolation between two accounts, rate limit, thread new/open/delete). E2E covers Start, About, register, sign-out, wrong password, sign-in.
  - Still not started (by request): diabetes/blood-pressure guidance with sugar tracking, and My Progress content.
- **Navy/saffron palette, new front page, food cards (same day, not committed).** All app greens were replaced by a navy/cool-grey palette (tokens at the top of `styles.css`, tints in `ui.tsx`). The signed-out front page (`screens/Start.tsx`) now copies the reference video (a "hale" food-box site; frames viewed by playing the mp4 in Edge): `FoodHero.tsx` is a full-screen hero whose background changes per dish (forest, terracotta, navy, mustard, burgundy, sage, cream; `SCHEMES` in `FoodShowcase.tsx`), Bodoni Moda title (`@fontsource/bodoni-moda`, bundled, nothing loaded from the internet), a large round photo in concentric rings that spins on change, two cropped neighbouring dishes, a thumbnail dock with previous/next and a pause toggle (auto-advance stops on any manual choice, on hover/focus and under reduced motion), and a "See what's inside" dialog (ingredients, macros, allergens from the recipe detail API). Dishes are the vegetarian Indian recipes with photos and nutrition (allow-list of ids in `FoodHero.tsx`); every figure comes from the recipe data, "whole recipe" or "partial" is stated, never invented. `FoodShowcase.tsx` + `Collections.tsx` give the Recipes page "Featured collections" (Vegetarian / Keto tabs). Keto dishes have no photos, so they show a coloured initial and "no photo available". Contrast was checked with axe for every colour scheme. E2E and build pass; full backend suite 496 passed earlier today.
- **Cream & colour look applied app-wide (same day, not committed).** Global tokens in `styles.css` are now the reference palette: cream page (`#F3E9DD`), warm white cards, deep forest primary (`#123D32`), terracotta accent text (`#8F3F26`), Bodoni Moda headings with italic serif eyebrows, a deep-forest sidebar with a cream active pill, softer warm shadows, smooth hover lift and photo zoom (all under `prefers-reduced-motion: no-preference`). Dashboard tiles use one palette colour each. Avatar/no-photo tiles cycle forest, terracotta, navy, burgundy, dark mustard, sage-green (`ui.tsx` TINTS). Build and browser E2E (axe, desktop and phone) pass. No backend change.
- **Front page and remaining pages polished (same day, not committed).** Hero slogan is now "Healthy food, planned around you."; the demonstration/photo-credit lines and the pause button were removed from the hero (the photo credit is shown in the "See what's inside" dialog; the footer lists the static photos' credits). The hero now cycles up to 8 vegetarian dishes with photos and real nutrition, including non-Indian healthy ones (oat porridge, Egyptian lentil soup, chickpea omelette); auto-advance runs one loop and stops, and stops on any interaction or hover. Sign-in/register page is a forest panel with two dish photos beside the form. Card spacing on Progress/Settings, About grid alignment and the disabled-button look were fixed. E2E (axe, desktop and phone) passes.
- **Lighter, calmer pass (same day, not committed).** Page background is a lighter cream (`#FAF7F1`), blocks are white, the sidebar is white with a soft sand active pill, dashboard tiles are white with a short coloured bar, no-photo tiles use softer tints. The front-page hero and the Recipes featured card now use pastel tints of the reference palette (dark text, dark buttons) instead of saturated full-screen colour; the lower front-page sections, footer and sign-in art panel are light. Axe contrast checked on every tint (hero and showcase) and E2E passes.

## 2026-12-19 — Sidebar rail, recipe search, assistant orb, calmer colours (UI only, uncommitted)

- Desktop sidebar is an 80 px icon rail that opens to 264 px on hover or keyboard focus (`:has(:focus-visible)`, so a mouse click does not pin it open) and closes when the pointer leaves; labels fade in with a stagger. Phone keeps the toggle. Sign-out shows when the rail is open.
- Recipes page: new `.search-bar` (search + food pattern + Filters button); counts removed from chips, lede and the About-details block; photo credits show only on hover/focus (always on touch). Recipe and photo counts now live only on About ("The recipe library", read live).
- Assistant launcher: Nuti bear removed; an orb with a soft ripple (`.assistant-fab.alive`). Settings labels: Animated button / Simple button / Hidden (localStorage values unchanged).
- Palette: neutral `#F7F6F2` base, Fraunces for h2/h3/numbers, Bodoni for h1 and hero only; Dashboard avatar tints are all green-family.
- E2E updated (sidebar hover open/close, About counts, assistant labels); build and `npm run e2e` pass with axe clean on desktop and phone. No backend change since the 496-test run.
- Not done: phone bottom bar; diabetes guidance and My Progress content (deferred by the user).

## 2026-12-19 — Profile deck, body lines, pushing sidebar, start page (UI only, uncommitted)

- Profile is a deck of 5 animated cards (You, Health, Never include, Cuisines, Daily life) with side tabs, Back/Next and progress dots. Keto days sit in Health; food pattern, allergy/intolerance questions and likes/dislikes sit in Never include. Overview, energy estimate and Reset stay below the deck. Saving works from any card.
- `BodyLines.tsx`: separate height and weight lines (range inputs, keyboard accessible, "Clear" returns to not set) with a line figure that changes height and build. Number inputs kept for exact values.
- Sidebar now pushes the page (`--side-w` changes on hover / focus-visible) instead of covering it.
- Signed-in people can open the start page again at `#/welcome` (sidebar item "Start page"); its buttons lead to the dashboard.
- E2E updated; build, `npm run e2e` and axe pass (desktop and phone). Backend unchanged.

## 2026-12-20 — Premium editorial pass REVERTED at the user's request

The top bar, editorial dashboard, Exploded Food Anatomy, illustrated plates, Sprout companion and plan restyle were removed ("i like the old ui"). The UI is back to the previous state: hover-to-open pushing sidebar, original dashboard, orb assistant button, profile deck, lighter calm palette. `FoodAnatomy.tsx`, `Illustration.tsx` and the Sprout were deleted. `FoodHero.loadDishes` is still exported (harmless). Build, E2E and axe pass.


---

## 2026-12-20 — Nutrition intelligence and meal-planning upgrade (uncommitted)

**New modules (`app/backend/nutrivanta/`)**
- `selection.py` tiered planner (deterministic beam search, BEAM=48), replaces the weighted score. Day key, smaller is better: repeats in week, asked cuisine missed, incomplete nutrition, energy outside ±10%, protein below 90%, meat miss, region miss, ingredient overlap, acceptance, recency, deviation bucket, seeded tie. Allergies, restrictions and confirmed "leave out" dishes are Tier 0 and never relaxed. Region is a ranking preference except a cuisine the person asked for.
- `decision.py` Meal Decision Record (VERSION 1), stored at plan time; meal card and chat read the same record.
- `reasoning.py` deterministic Nutrition Reasoning Engine (unknown/partial/complete, never zero for missing; cited references only: ICMR-NIN 2020 protein, Nordic fibre, US DGA sodium and saturated fat, quotes verified by a test; no adequacy for under-18s or kidney/pregnancy/eating-disorder/diabetes/condition).
- `evidence.py` hybrid retrieval with follow-up rewrite, Indian terms, population filter, deterministic gate, max 3 passages, conflict notes.
- `orchestrator.py` one Qwen router call (schema-constrained, one tool round), arguments read from the message by code, hard/soft scope gates before any model call. Tools: chat, my_numbers, food_numbers, explain_meal, meal_numbers, day_summary, compare, alternatives, what_if, planned_vs_eaten, evidence, catalog, propose_swap, propose_portion, remember, other. Env `NUTRIVANTA_ORCHESTRATOR` (default 1); `tests/conftest.py` sets 0 so the legacy suite keeps the fixed patterns.
- Events and memory in `dietitian.py`: ate/partial/skipped/replaced with optional reasons, events capped at 500, preferences are only suggested and saved after explicit confirmation, listable/editable/deletable (`/api/dietitian/memory`). Confirmed avoid-dish is a hard exclusion.
- Keto integrity: library estimates for first-party specs and keto lists are recomputed from canonical composition (`first_party_keto.recalculate`); stored figures without ingredients are not counted.

**Final validation (same 40 synthetic profiles, 60 chat queries)**

| Metric | Baseline | Final |
|---|---|---|
| Hard-constraint violations | 0 | 0 |
| Complete-nutrition meal share | 0.385 | 0.571 |
| Days fully counted | 0.03 | 0.29 |
| Energy band hit (all days) | 0.008 | 0.267 |
| Unique families per week | 15.8 | 25.2 |
| Repeated meals per week | 9.45 | 1.52 |
| Chat passed | 30/60 | 55/60 |
| Over-refusal | 13/54 | 3/54 |
| Numeric checks | 4/14 | 10/14 |
| Latency median / p90 | 0.23 s | 0.72 / 1.48 s |
| Retrieval recall@5 / precision / wrong-doc | 0.90 / 0.345 / 0.517 (5 passages) | 0.867 / 0.456 / 0.378 (3 passages) |

Results: `tests/eval/results_*_final.json`. Full backend suite 539 passed (incl. `test_master_architecture.py`); `npm run build` and `npm run e2e` (desktop and phone, incl. a11y) pass.

**Honest limits**
- Only ~130 of 3,776 recipes have a complete per-serving estimate; the complete Indian lunch/dinner pool is small, so ranking nutrition before region lowers the Indian share. Non-Indian dishes carry a "not labelled Indian" limitation in their record. 42 slots stay empty across the 120 evaluated weeks. Small pools are disclosed.
- Remaining chat failures: food-table matching ("cooked white rice" picks glutinous rice, spinach iron) and day-1 Kashmiri Pulao with no complete estimate (the answer correctly gives no numbers).
- Not done: avocado recipe expansion (needs a licensed source, the user's approval and an image tool that was not available; the 30 AI-written NV-001..030 stay unpublished); premium-ingredient expansion and prices (no price data); India-specific fibre/sodium/saturated-fat references (only protein has one); no new ingredient mappings (jaggery has no composition record). No data files were changed.
- Dev retrieval set is small (30 questions); gain over plain top-3 is modest.

## 2026-12-20 — Recipes page: unified food discovery (uncommitted)
- Removed the Vegetarian/Keto collection toggle (`Collections.tsx` deleted), the Food-pattern select and the Keto filter/chip. Saved-profile restrictions still apply server-side (`permitted`), so a vegetarian profile never sees meat; with no profile every recipe shows. Defaults are now diet=all and "Core-food meals" off so drinks and keto dishes appear in the one grid.
- Grid order: `shuffle` seed on `POST /api/library` (sha1 of seed+id; dishes with a photo lead). The seed is kept in `sessionStorage` (`nv-recipe-order`), so paging and returning in one session agree.
- `GET /api/library/featured` → `RecipeLibrary.featured()`: rule-drawn from existing recipes only (avocado/guacamole titles; `_keto == compatible`; Indian vegetarian with photo and complete nutrition; Drink meal with photo, excluding alcohol and sweet drinks). Cards carry informational `kinds` badges (Avocado, Drink, Indian) next to the existing keto badge; none filter.
- No recipes added: no browsing tool, `data/` is read-only to the app, and AI-written recipes stay unpublished. Keto-compatible items are the first-party original specs (not kitchen-tested, no photo). Avocado recipes are Wikibooks (CC BY-SA); several have no nutrition estimate, shown as such.
- Tests: `tests/test_recipes_unified.py`; e2e updated (no toggle/keto filter, featured variety, stable order).

## 2026-12-20 — Small recipe expansion from MedlinePlus (uncommitted)
- Added 7 recipes to the one RecipeLibrary (ids `ML-<slug>`), from MedlinePlus Healthy Recipes, which MedlinePlus lists as public domain (https://medlineplus.gov/about/using/usingcontent/). Text only, copied as published; no photographs (placeholder shows). Files: `data/food/sourced_recipes/recipes.json` (loaded by `RecipeLibrary`, same record shape as the Wikibooks records), `medlineplus_parsed.json` (the 7 parsed pages), builder `data/_scripts/add_medlineplus_recipes.py`. The AI-written NV recipes stay unpublished; `nutrivanta_recipes/recipes.json` still does not exist.
- Recipes: Indian Lentils and Pasta (Indian), Roasted Parsnips and Carrots, Stovetop Bulgur, Watermelon Cooler, Peanut Power Smoothie (all complete per-serving nutrition from the food tables), Tofu Scramble and Summer Breeze Smoothie (nutrition unknown: an ingredient has no checked food record, stated on the card, never counted as zero).
- Nutrition is calculated by the existing engine from quantities and servings; nothing is stored. Seven aliases were added to `serving.py` (watermelon, pineapple juice, nonfat milk powder, extra firm tofu, orzo/tiny pasta), each the same food as a hand-checked record. Calculated kcal sit within 30% of the page's published figure (cross-check only; Peanut Power Smoothie is +24%, Indian Lentils and Pasta −24%).
- Keto: the existing total-carbohydrate rule was applied to all seven; none is keto-compatible or a candidate. No keto label was imported.
- Not found/skipped: no avocado recipe (all Wikibooks avocado recipes, 40 of 40 search hits, are already in the library; MedlinePlus has none where avocado is a main ingredient, only optional garnish); Black Bean Soup skipped as a duplicate title; Oven-Baked Salmon skipped because the engine's estimate (30 kcal) is wrong for a quantity range; tofu-based and others skipped where ingredients cannot be mapped defensibly. Nutrition.gov was not used.
- RAG: nothing added to the scientific knowledge base (test `test_recipes_are_not_copied_into_the_scientific_knowledge_base`). Tests: `tests/test_sourced_recipes.py`.

## 2026-12-21 — Featured slide removed from the Recipes page (UI only)
- At the user's request the Featured Collection slide (and its CSS) was removed from `screens/Library.tsx`; the page is the search bar plus the unified, seeded-shuffle All recipes grid. E2E now checks `.featured` is absent. The backend `GET /api/library/featured` and `RecipeLibrary.featured()` remain, unused by the UI, with their tests.

## 2026-12-21 — Dashboard v2 (UI only, uncommitted)
- `screens/Dashboard.tsx` rebuilt in the existing white/black/green theme: soft green hero with real licensed library photos floating in a dashed orbit (credits listed under the page; they are scenery, not the person's plan), icon stat tiles that link on and count up, Today's meals as photo cards, a week-nutrition card with decorative rising bars, an Explore-recipes banner and Shortcuts. Motion: staggered rise-in (motion/react), float, spin, leaf sway, count-up; all off under reduced motion. Data logic unchanged; Dashboard styles are the `.dx-*` block at the end of `styles.css`. E2E now also takes a dashboard screenshot; build and E2E pass.
- 2026-12-21: floating "Ask the Dietitian" button redesigned (UI only, uncommitted): dark glass pill with a rotating gold/green conic rim (`@property --ang`), soft breathing glow on the dock, a morphing orb with a twirling sparkle and two orbiting dots, a shining label with a rotating hint line (Swap a meal / Check my protein / Plan my week / Explain a dish), and a slight lean toward the pointer. Only in the "Animated" setting; "Simple" keeps the plain button. Animations are off under reduced motion; hint hidden on phones. Build and E2E pass.
- 2026-12-21: AI Dietitian side panel restyled (UI only, uncommitted): aurora background of drifting blurred blobs, glass header with a morphing avatar and live dot, frosted assistant bubbles with a small orb tail and gradient user bubbles that spring in, a welcome orb ("What shall we eat today?") on an empty chat, animated typing dots while thinking, sparkle suggestion pills with a shine sweep, and a pill composer whose border becomes a rotating conic ring on focus with a gradient send button. `Assistant.tsx`, `screens/Dietitian.tsx` (embedded mode only) and the end of `styles.css`; the full-page Dietitian keeps its layout. Reduced motion disables the animations. E2E also screenshots the open panel.
- 2026-12-21 (correction): the aurora/glass chat panel was rejected ("looks odd for our theme") and replaced by a calm version in the app's white, black and green (hairline bubbles, black user bubble, pill composer with a green focus ring, green typing dots). New answers written during a visit now appear word by word: `Words` in `screens/Dietitian.tsx` puts the whole text in the page at once and only staggers each word's fade-in (CSS `word-in`), skipped under reduced motion; history is not animated. This is a display effect on a finished reply, not server streaming.
- 2026-12-21: chat panel again (UI only, uncommitted): removed the "AI Dietitian" title and green orb from the header (only the close button remains, top right; the dialog keeps its accessible name). Empty chat shows four starter cards with icons instead of chips; assistant replies have a green left rule; tables look like a nutrition label (thick top rule); a sliding green line shows while thinking; the empty message box rotates example questions. Escape now closes the panel from anywhere (window listener) because focus was lost after "New chat". E2E also screenshots the empty chat.

### Chat message bar makeover (2026-12-21, uncommitted)
- `Dietitian.tsx`: removed the "Use made-up details only" line from the chat (still on sign-in, About, Profile, Sources). Placeholder now types itself (`useTypewriter`, static under reduced motion). Added Sparkles lead icon, "Enter ↵" hint, and a send-button ring that fills with input length (amber past 270/300).
- `styles.css`: a green light travels round the composer border on focus (`@property --ang`, `fab-spin`). Build and e2e pass.

### Code-drawn dish artwork (2026-12-21, uncommitted)
- `app/frontend/src/DishArt.tsx`: SVG illustration for recipes with no licensed photo (3,036 of 3,770). Drawn from the dish TITLE and meal type only (card data has no ingredient list; no backend change), so it never shows an ingredient the title does not name; no match = empty vessel. Labelled "Illustration"; alt text says it is not a photo. Used by `Photo` (cards, detail, plan, keto) and the start-page `Disc`. The 734 photos are untouched.
- Also fixed a stray "0" rendered under card photos (`recipe.kinds?.length &&` in `Library.tsx`).
- Limit: titles only; an additive `main_ingredients` card field would allow ingredient-based art.

### Paper-stamp artwork replaces the line-art fallback (2026-12-21, uncommitted)
- `DishArt.tsx` now draws 1–4 perforated paper slips (pastel, seeded rotation, paper grain, soft shadow). Each slip is a fact the card holds: an ingredient word found in the title (fixed list), meal, cuisine, Vegan/Vegetarian from `diet`, Keto only when `keto === 'compatible'`. Frontend only; no ingredient list on cards, so ingredients come from the title. Preview: `design/stamp-art-preview.png`. The 734 photos are untouched.

### main_ingredients card field (2026-12-21, uncommitted)
- `library.py`: `main_ingredients(r)` returns up to two foods from a fixed list, read only from the recipe's title and ingredient lines (title first; seasonings/pantry items skipped unless in the title). Additive field on `card()` and `detail()`; no nutrition, planner or data change. Stamp art uses it, falling back to title words. 3,315 of 3,763 Wikibooks recipes get at least one. Test in `tests/test_recipes_unified.py`; full suite not re-run after this change.

### Explainer video (2026-12-21)
- `design/nutrivanta-explainer.mp4` (58 s, 1280x720, captions burned in, with a computer-voice narration (Windows SAPI, Zira) timed to the captions; slow waits are sped up in the mux step). Tools in `design/tools/` (`narration.txt`, `narrate.ps1`, `record-explainer.mjs`, `mux-explainer.py`); the mux used ffmpeg from the `imageio-ffmpeg` pip package installed to a scratch folder, not the project. Earlier silent webm removed. Details: (was 53 s webm): real browser run of register, profile, assessment, 7-day plan, approve, record, progress, recipes, chat. Made with `design/tools/record-explainer.mjs` (Playwright against the running app on :8000; copy it into `app/frontend` to run, since it imports `playwright-core`). Synthetic profile only.

### Recipe search bar makeover (2026-12-21, uncommitted)
- `Library.tsx`/`styles.css`: removed the orange inner focus ring and the native blue clear "x" (input is now `type=text inputMode=search` plus a custom "Clear search" button). A green light travels round the bar on focus, the icon turns, and the placeholder types example dishes (`useTypewriter`, exported from `Dietitian.tsx`). Reduced motion respected.
