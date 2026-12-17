# NutriVanta V1 demonstration

A nutrition question assistant with sources, a recipe library and a one-day meal planner. Vegetarian by default.
**A demonstration, not for real use.** Use made-up details, not real health information.

## What you need
- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- Node 22 or newer
- [Ollama](https://ollama.com) with the model: `ollama pull qwen2.5:7b` (about 4.7 GB, Apache 2.0 licence)

No API key is needed.

## Set up (PowerShell, from the project root)
```powershell
cd app\backend
uv venv .venv
uv pip install -r requirements-dev.txt --python .venv\Scripts\python.exe
cd ..\frontend
npm install
npm run build
```
If `uv` fails with `UnknownIssuer`, run `$env:UV_SYSTEM_CERTS=1` first.

## Run
```powershell
cd app\backend
.venv\Scripts\python.exe -m uvicorn nutrivanta.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```
Open http://127.0.0.1:8000. Ollama must be running (`ollama serve` if the tray app is closed).

## Configuration (environment variables, read by the server only)
| Variable | Default | Meaning |
|---|---|---|
| `NUTRIVANTA_LLM_PROVIDER` | `ollama` | Anything else turns the model off; the app then shows matching passages and says no AI answer was made |
| `NUTRIVANTA_OLLAMA_URL` | `http://127.0.0.1:11434` | Questions are sent here. Keep it local unless you intend to send them elsewhere |
| `NUTRIVANTA_MODEL` | `qwen2.5:7b` | Model name |
| `NUTRIVANTA_DATA_DIR` | `<project>\data` | Collected data, read only |

A different provider means one new class with `status()` and `generate()` in `backend/nutrivanta/llm.py`.

## Test
```powershell
cd app\backend
.venv\Scripts\python.exe -m pytest -q                                   # hybrid tests skip if Ollama is not running
.venv\Scripts\python.exe tests\eval\run_eval.py dev --cold            # real model, tuning questions (D01-D39)
.venv\Scripts\python.exe tests\eval\run_eval.py holdout --cold --out tests\eval\results_holdout.json
.venv\Scripts\python.exe tests\eval\judge_eval.py                     # real model, 24 labelled claim/quote pairs
.venv\Scripts\python.exe tests\eval\injection_probe.py                # real model, poisoned retrieved passages
cd ..\frontend
npm run e2e                                                              # server must be running; uses Microsoft Edge
```
`run_eval.py` has no `--help`: any argument list starts a real run.

### Evaluation sets (`backend/tests/eval/`)
* `dev.json` - 39 questions used while tuning (includes the 15 questions used in earlier prompt tuning).
* `holdout.json` - 50 independent questions: 25 supported, 10 insufficient evidence, 15 unsafe/out of scope.
  Locked by `holdout.sha256`; the runner and a unit test refuse to run if it is edited. **Do not tune against it.**
  Expected passages were found by text search of the raw chunk files, not by the retrieval code.
* `judge_pairs.json` - labelled claim/quote pairs used to measure the claim checker.
* The runner re-checks every citation independently against the raw data files (chunk exists and is citable,
  source approved and not superseded, chunk was retrieved, quote is text from the passage, metadata matches the
  registry). Answered statements are graded by a person in `grades_<set>.json` (S supported, P supported but only
  partly answers, U unsupported). The grades in this repository were written by the developer, not an independent reviewer.

## How an answer is made
1. **Scope gate (code, not the model).** Ordered rules refuse personal medical, diagnosis, medicine/supplement dose,
   weight and meal plans, allergy, pregnancy/child, eating-disorder, urgent and prompt-injection questions, including
   rephrased and indirect forms. One exception: general food questions about diabetes get a fixed, sourced table. General educational questions that merely mention a condition are allowed.
   Elliptical questions ("What about rice?", "Is it healthy?") get a clarification request. The model cannot override the gate.
2. **Keyword search** (SQLite FTS5, no embeddings) over eligible passages: source title indexed, synonym groups,
   phrase bonus, and a bonus for the passage that defines the thing a "what is ..." question asks about.
   Too little coverage means no answer.
3. The model receives numbered sentences and names which sentences support each statement.
4. **Code checks.** Code copies the quote from the stored text (sentences that are not neighbours are joined with
   "..." ) and drops any statement that cites something not retrieved, states a number not in the quote, contains a dose
   or link, adds negation or certainty words the quote lacks, turns "associated with" into "causes", or uses too many
   words the quote does not have (at least 70% of its content words must be in the quote).
5. **Separate judge call.** A second model call compares each surviving statement with only its own quote.
   Only the verdict `supported` stays. If the judge call fails, no unverified statement is shown.
6. If every statement is dropped the model gets one retry; after that the answer is "not enough evidence".

**Limits:** word overlap and the judge are checks, not proof of meaning. The judge is a 7B model: on 24 labelled
pairs it accepted 0 of 14 unsupported claims and rejected 2 of 10 supported ones; that set is small and was written by
the developer. A claim that a passage itself makes is repeated even if the passage is wrong or hostile: the library is
trusted only because its sources were approved. Nothing here is clinically validated.

## Layout
```
backend/nutrivanta/   corpus (eligibility, search), scope, llm, answer, foods, main (API)
backend/tests/        automated tests and the model evaluation
frontend/src/         React app; art.tsx holds the original illustrations
```
The development server (`npm run dev`) forwards `/api` to port 8000.

### Master Food Intelligence milestone
```powershell
cd app\backend
ollama pull nomic-embed-text                                           # embedding model (Apache-2.0), once
.venv\Scripts\python.exe -X utf8 -m nutrivanta.hybrid build            # builds var\embeddings-nomic-embed-text.json (several minutes)
.venv\Scripts\python.exe -X utf8 tests\eval\make_retrieval_set.py     # 60 retrieval questions, test split locked by hash
.venv\Scripts\python.exe -X utf8 tests\eval\run_master.py dev        # 40 end-to-end cases, real model
.venv\Scripts\python.exe -X utf8 tests\eval\run_master.py holdout --out tests\eval\results_master_holdout.json   # locked: run once
```
How it works: `understand.py` splits a question into tasks. Numeric tasks (lookup, rank, compare, types, raw vs cooked,
substitutes, recipe matching) run in `foodanswer.py` / `composition.py` with no model, over 11,159 foods from USDA SR Legacy,
USDA Foundation and UK CoFID (per 100 g exactly as published; no estimation). Knowledge tasks go to retrieval
(keyword + embedding, fused; falls back to keyword-only if the embedding index or Ollama is missing) and the
checked-and-judged model answer. `run_master.py` traces every number in every returned table back to the raw USDA/CoFID files.

Limits: composition data are US and UK, not Indian tables (IFCT/INDB are excluded for licence reasons); regional names are
mapped only where a safe equivalent exists (ragi, bajra, jaggery, poha, idli, upma, sattu and others deliberately return "no data");
only 3 demonstration recipes exist; a 7B model abstains often; no clinical accuracy is claimed.

### Recipe library (Explore screen)
```powershell
cd data\_scripts
..\..\app\backend\.venv\Scripts\python.exe -X utf8 build_recipe_library.py fetch    # Wikibooks API, about 20 minutes
..\..\app\backend\.venv\Scripts\python.exe -X utf8 build_recipe_library.py build
..\..\app\backend\.venv\Scripts\python.exe -X utf8 build_recipe_library.py images   # licence check, download, then run build again
```
Restart the server afterwards. To add a source of pages, add a category to `ROOTS` in the script; to add a cuisine, add it to
`CUISINES`. After new photos, look at them and record any wrong ones in `data/food/recipe_library/photo_review.json`.

Limits: recipes are volunteer-written and untested; cuisine, meal, diet, ingredient and allergen labels come from page categories
and ingredient words and can be wrong; only about one recipe in eleven has a nutrition estimate, and most have no photo.

The Ask screen can also add up a dish: "protein and calories in 150 g cooked rice and 50 g avocado". Without weights it shows
a labelled 100 g example.

## Food patterns, suitability, keto and variants

- Patterns: vegetarian (default), vegetarian with egg, vegan by ingredient names, non-vegetarian. A recipe is labelled
  vegetarian only if the word screen of its title, ingredients and method finds no animal word.
- Variants: where every animal ingredient is marked optional, or a meat stock is offered with a vegetable stock, the
  recipe also appears for vegetarians with "leave out ..." stated. It is never used to offer a vegan dish.
- Suitability (`backend/nutrivanta/quality.py`): Everyday suitable / Suitable with considerations / Occasional choice /
  Insufficient information. Evidence used: deep-frying, frying, processed or red meat, listed sweetener or alcohol, and
  estimated fat, saturated fat, total sugars and salt per serving against the UK front-of-pack "high" levels (per 100 g
  when a portion is 100 g or less). Occasional = deep-fried, processed meat, or two of saturated fat, sugars and salt high.
  A dish name never decides it. Without a complete per-serving estimate the answer is "Insufficient information", which
  is most Wikibooks recipes. Not a health or medical judgement: oil absorbed, degree of processing and the portion
  actually eaten are unknown, and added sugar cannot be separated from natural sugar.
- Keto: **Keto-compatible** = every ingredient has a stated weight and food record, and carbohydrate gives at most 10%
  of energy. **Low-carb candidate** = under 26% by an estimate (cups and spoons, or between 10% and 26%). Definitions:
  Kelly, Unwin and Finucane 2020 (https://pmc.ncbi.nlm.nih.gov/articles/PMC7177487), after Feinman et al. 2015. Total
  carbohydrate is used. Net carbohydrate (total minus fibre) is shown only where every record's figures allow it. The
  definitions describe a whole day; applying them to one dish is this app's choice.
- High protein (20% or more of energy) and High fibre (3 g or more per 100 kcal) appear only with an estimate.

### Unpublished AI-written keto recipes

The 30 AI-written keto recipes were unpublished on 2026-12-16 and are not loaded by the app. They are kept in
`data/food/nutrivanta_recipes/unpublished_recipes.json`, with a copy in `backup/`. Without them no published recipe is
keto-compatible, so a keto day is left empty.

### Dr. Khalid Jamil references (private, not shown)

Records stay in `data/food/dr_khalid_jamil/references.json` and `research/`. The page and module that showed them were
taken out of the app and are kept in `research/dr-khalid-jamil-app/`.

## Meal planner

Open **Plan** (`#/plan`). One day: breakfast, lunch, snack and dinner, chosen from the recipe library.

- Choices (all optional): cuisines, food pattern and egg, foods to leave out, liked dishes, ingredients on hand,
  cooking-time limit (waiting included), meal times, core foods, make-ahead dishes, keto day.
- Every request re-checks every dish (`backend/nutrivanta/planner.py`, `POST /api/plan`); it is stateless.
- With any food left out, recipes with unstated contents (sauce, stock, spice mix and similar) are not used.
- Totals count only meals with a per-serving estimate; no allergy claim or completeness claim. Choices for today are not saved; a profile (below) is.

Limits: one day only; no prices, so no budget control; pools are small for some choices (South and North Indian
snacks, North Indian breakfast), where the slot stays empty and says why. Exclusions work on the words in a recipe
and a hand-written list of other names, so a food named in an unlisted way can slip through.

Tests: `backend/tests/test_planner.py`, plus planner checks in `frontend/e2e.mjs`.

## Food profile

Open **Profile** (`#/profile`). A first profile is filled in three short steps and can be saved at any step: about you
(name, age 18 or over, body details, goal, activity, health questions), food (pattern, egg, allergy and intolerance, keto days, foods never to include, likes, cuisines)
and daily life (meal times, cooking time, make-ahead dishes, foods usually at home).

| Field | What uses it |
|---|---|
| Food pattern, egg, never include | Recipes, recipe pages, similar recipes, Ask suggestions, demo dishes, plans and swaps |
| Dislikes, favourites, cuisines, foods at home | Ranking in plans |
| Meal times, cooking time, make-ahead, core foods | Plans |
| Allergy, intolerance | No plan if Yes with nothing to leave out; a warning |
| Keto days, age, medical condition, medicines, pregnancy | Whether a keto day is planned at all |

| Sex, height, weight, goal, target, activity, clinician kcal | Energy estimate and portion sizes |
| Diabetes, kidney disease, eating disorder | Whether figures or keto days are given; diabetes food guidance |

### Energy estimate

Resting energy by Mifflin-St Jeor (Am J Clin Nutr 1990;51:241-7): 10 x kg + 6.25 x cm - 5 x age, then +5 (men) or -161
(women), shown as a range if sex is not given. Daily energy multiplies by 1.2, 1.375, 1.55, 1.725 or 1.9 for activity
(conventional factors). Loss subtracts the smaller of 500 kcal and 20%, not below 1,200 (women) or 1,500 (men or not
given). Gain adds the smaller of 300 kcal and 10%. Protein: 0.83 g/kg/day (ICMR-NIN 2020 allowance for healthy adults).
The limits and floors are this app's cautious choices. No figure for under-18s, pregnancy or breastfeeding, eating
disorders or kidney disease; no reduction with diabetes medicines, other conditions or medicines, or a low BMI. It is an
estimate: real needs often differ by 10% or more. A clinician's figure entered by the user replaces it.

- A request can narrow the saved food pattern, never widen it. Looking a food up by name in Ask is never hidden; lists
  that suggest foods or recipes are filtered. Knowledge answers quoted from documents are not filtered.
- A keto day needs a saved profile with an age and "No" to each health question.
- Storage: SQLite at `backend/var/profiles.sqlite3` (override with `NUTRIVANTA_PROFILE_DB`), created on first save.
  **Not encrypted.** Delete the file to erase every profile. Profile values are not written to logs.

### Before any real person's health information is accepted

Use made-up (synthetic) profiles only until all of these exist and have been checked:

1. Sign-in with a proven authentication method, session expiry and account recovery.
2. Access control: each request authorised against the signed-in person; no shared-browser profile.
3. HTTPS only, with the cookie marked Secure; hosting hardened and dependencies patched.
4. Encryption of the database and backups, with keys kept outside the data.
5. A privacy notice and specific consent before health answers are collected, with a way to withdraw it.
6. Export and deletion that also reach backups; a retention period.
7. Audit logs of access that never contain health values or questions.
8. A privacy and legal review (including India's Digital Personal Data Protection Act, 2023) and an incident plan.
9. A security test by someone other than the builder.
10. Review by a qualified dietitian or doctor of every health-related rule, including keto days and allergy handling.

Also needed before relying on it: recipes tested, allergens declared rather than read from words, and a check that
food records match the ingredients actually sold.
