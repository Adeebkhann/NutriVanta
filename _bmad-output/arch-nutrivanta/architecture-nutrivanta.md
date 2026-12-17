---
title: "NutriVanta system architecture (release 1 and growth path)"
status: final
created: "2026-12-14"
updated: "2026-12-14"
sources:
  - ../prd-nutrivanta/prd-nutrivanta.md
  - ../ux-nutrivanta/EXPERIENCE.md
  - ../ux-nutrivanta/DESIGN.md
---

# NutriVanta system architecture

## V1 as implemented (amendment, 2026-12-14)

This replaces AD-2, AD-3 and the planner design for V1.

| Area | As built (`app/`) |
|---|---|
| Stack | React, TypeScript, Vite; FastAPI, Pydantic; Motion and Lucide |
| Storage | No database file. JSONL and JSON under `data/` are read at start; SQLite FTS5 index held in memory |
| Retrieval | Eligibility filter, then keyword search. No embeddings. Superseded sources are not retrieved |
| Model | Local Ollama (`qwen2.5:7b`) behind a small provider interface |
| Citations | Model names sentence numbers; code copies the quote and checks it |
| API | `POST /api/ask`, `/api/explore`, `/api/swap`; `GET /api/ingredients`, `/api/recipes/{id}`, `/api/about` |
| Not built | Screening, personas, day planner, checker, nutrient calculator, release voiding |

## Shape

One web app and one API service, one read-only database, no accounts, no AI, no retrieval. The server is **stateless**: the browser holds the session, the server holds food data, rules and personas.

```mermaid
flowchart TB
  subgraph Browser
    UI[React app] --- SS[(Session: food rules, routine, feedback, plan)]
  end
  subgraph API[FastAPI service]
    V[Request validation] --> SC[Screening] --> EF[Exclusion filter] --> PL[Planner] --> CK[Independent checker] --> EX[Reasons]
    NC[Nutrition calculator]
  end
  UI <--> V
  DB[(SQLite, read only)] --> EF
  DB --> NC
  RF[Rule and persona files] --> SC
  RF --> PL
  IMP[Offline import and checks] --> DB
  SRC[CoFID and USDA files] --> IMP
```

## Components

| Component | Responsibility | Input → output | Method | On failure |
|---|---|---|---|---|
| Web app | Screens, session, void detection | Actions → requests | React, TypeScript | Retry; never show a cached plan as current |
| Request validation | Accept only listed values | JSON → typed request | Pydantic, closed enums | Reject |
| Screening | Sole authority to admit | Persona answers → continue, ask, block, refer | Ordered rules | No plan |
| Exclusion filter | Checked status, diet, allergen, excluded ingredient or dish, time, equipment | Dishes → eligible | Code | Unknown excluded |
| Planner | Valid days and swaps | Eligible + rules → day | Exhaustive search | "No plan" with reason |
| Checker | Independently re-verify status, diet, allergens, exclusions, time, equipment, slot, repetition and composition from ingredient rows | Day or alternative → pass or fail | Separate module | System error, release nothing (not "no plan") |
| Calculator | Values per serving, used only by dish and ingredient detail | Recipe → values or "not available" | Arithmetic | Never zero |
| Reasons | State facts the planner used | Trace → tags | Templates | Omit tag |
| Learn | Curated cards | Card ID → text and link | Static files | Hide card |
| Import tool | Load and verify data | Source files → database | Offline script | Stop the build |

The "orchestrator" is the request handler calling these in order. It holds no clinical or numerical authority.

## Request workflow

1. After persona choice, `POST /screen`. A refused persona stops here.
2. `POST /plans` sends `persona_id`, diet, allergen IDs, `excluded_ingredient_ids`, `not_for_me_ids`, `liked_ids`, `previous_dish_ids`, meal times, `max_minutes` (total time) and equipment.
3. Validate. Health answers are **not accepted from the browser**; they come from the persona file.
4. Screen (see Safety and failure), on every plan and swap request.
5. Filter, search, rank, then check independently.
6. Return the day or outcome, reasons, dishes removed per exclusion, `input_hash` and `release_id`.

**Swap:** `POST /plans/swap` sends the same request plus `current_day`, `slot` and `seen_ids`. It runs the whole pipeline, checks every alternative, and returns three at a time.

**Voiding:** one `release_id` covers data, rules, personas and app. The browser calls `GET /version` on load and on focus, voids the plan when `release_id` or any input changes, and discards a response whose `input_hash` is out of date. Detail requests carry `release_id`.

## Data model

| Table or file | Key fields |
|---|---|
| `source` | id, publisher, release, licence, rights_status (cleared, unclear, excluded), URL, checked_on |
| `ingredient` | id, name, source_id, source_food_code, match_note, state (raw, cooked), diet_class (vegan, dairy, egg, meat_fish, unknown), allergens (yes, no, unknown per listed allergen), allergen_evidence, checked_by |
| `ingredient_value` | ingredient_id, nutrient, amount per 100 g or null, definition, trace flag |
| `recipe` | id, version, name, meal slots, servings, total minutes, equipment, `has_protein`, `has_vegetable`, `main_ingredient_id`, declared allergens, steps, author, checker (not the author), status (draft, checked), image_id |
| `recipe_item` | recipe_id, ingredient_id, edible grams in the source record's state (raw or cooked), preparation note |
| `asset` | id, file, kind (photo, illustration, render), licence, source |
| `rules/*.yaml` | screening rules, composition rules, versions |
| `personas/*.yaml` | food defaults, routine, fixed health answers |

**Allergens and diet:** a closed allergen list; compound ingredients are expanded (compounded asafoetida carries wheat); an unreviewed ingredient is unknown. Vegetarian means no meat, fish or egg; dairy is allowed unless excluded; rennet of unknown origin is unknown. Cross-contact is not assessed, and the required notice says allergy safety is not assured.

**Displayed values:** energy, protein, fat, carbohydrate, fibre, sodium. A trace counts as zero in the sum and is marked "includes trace".

**Substitutions:** release 1 swaps whole dishes. Ingredient substitution comes later as a new recipe version, so allergens and values are recomputed, never patched.

## Food and nutrition data

- Sources: [CoFID](https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid) (Open Government Licence, with attribution) first; [USDA FoodData Central](https://fdc.nal.usda.gov/api-guide) (public domain) for gaps. Import fixed releases; no live calls.
- IFCT, INDB and ICMR-NIN content are not loaded. `rights_status` must be `cleared` or the import fails.
- These are not Indian samples. A dish without a true ingredient match is left out.
- Prefer one source per recipe. If two sources define a nutrient differently, that total is "not comparable".
- Per serving = sum over items of (grams × amount ÷ 100), divided by servings. Any null makes the total "not available". Round only for display.
- No gram or household-measure portions until dishes are cooked and weighed.
- Price, season and locality have no fields in release 1.

## Meal planning

A dish is a **whole meal for one slot** (for example dal, rice and a vegetable together is one recipe).

**Hard rules (never relaxed):** only `checked` recipes; diet pattern; allergens (unknown counts as present); excluded ingredients; "not for me" dishes; equipment; `max_minutes`; slot fit; no dish twice in a day.

**Composition rules (NutriVanta's own, versioned, unreviewed, not a nutrition standard):** lunch and dinner each have `has_protein` and `has_vegetable`; no `main_ingredient_id` appears more than twice a day.

**Search:** no candidate trimming. Evaluate every combination, with at most 20 dishes per slot (160,000 days).

**Ranking:** more liked dishes, then fewer repeats from `previous_dish_ids`, then shorter total time, then recipe ID, so results repeat.

**Swap:** fix the other three dishes; return valid alternatives three at a time.

**No plan:** relax each editable rule on its own (time, equipment, excluded ingredients, "not for me") and report which would give valid days. Never relax diet or allergy.

| Method | Verdict |
|---|---|
| Exhaustive search | **Chosen:** complete, explainable, trivial at this size |
| Greedy rule selection | Can miss a valid day |
| Constraint solver or optimiser | Adds a dependency and tuning; revisit if search exceeds 500 ms |
| LLM generation | Cannot guarantee exclusions |

## Safety and failure

```mermaid
flowchart LR
  A[Request] --> B{Listed values?}
  B -- no --> X[Reject]
  B -- yes --> C{Under 18?}
  C -- yes --> K[Block]
  C -- no --> D{Condition, medicine, pregnancy or eating disorder?}
  D -- yes --> R[Refer]
  D -- no --> E{Unknown or contradictory?}
  E -- yes --> Q[Ask]
  E -- no --> P[Plan] --> F{Checker passes and valid day?}
  F -- no --> N[No plan]
  F -- yes --> O[Show]
```

A disclosed condition refers even when another answer is unknown. Planning continues only with an adult age and every required answer explicitly "no"; a missing or "not asked" answer counts as unknown. Weight goals are not collected. Data that fails load checks stops the service from starting.

## RAG and knowledge

**Release 1: no retrieval and no model.** Learn cards are written in NutriVanta's own words, each with a link, publisher, date checked and reviewer field (empty until one exists). Cards contain no disease or weight content, a second person checks each against its source, and superseded cards are removed.

**Why:** nothing we could load is clearly licensed for this use. ICMR-NIN bars electronic reproduction for creating a product without written permission; WHO reuse is generally non-commercial; FSSAI's published terms conflict. RSSDI is disease guidance and out of scope.

**Later design, when a cleared collection exists:**

| Concern | Decision |
|---|---|
| Purpose | General education questions and supporting text only |
| Register | publisher, edition, date, jurisdiction, population, licence, status (active, superseded, withdrawn) |
| Chunks | By section, keeping tables, footnotes, conditions and page |
| Retrieval | SQLite full-text keyword search with metadata filters; add vectors and reranking only if a labelled question set shows misses |
| Answer | Model writes only from retrieved chunks, cites chunk IDs; code checks each ID and quoted span exists |
| Refusal | No adequate chunk, or a personal or medical question: say so |
| Updates | Superseded sources leave retrieval; answers record edition |

RAG never calculates, supplies composition, judges allergy safety or eligibility, sets targets or overrides the checker. A valid citation still needs a human to confirm it supports the claim.

## LLM integration

None in release 1. Later candidates: turning typed preferences into listed values the user confirms, and wording explanations from computed reasons. Condition for adding one: it beats forms and templates on a written test. It stays behind one adapter, receives no health data, and cannot change a plan, value or outcome. **LangGraph and agents:** not used; nothing here branches under model control or pauses for hours.

## API

| Endpoint | Purpose |
|---|---|
| `GET /options`, `GET /personas`, `GET /version` | Listed choices and `release_id` |
| `POST /screen` | Outcome for a persona |
| `POST /plans` | Screen and plan, or return the outcome |
| `POST /plans/swap` | Alternatives for one slot |
| `GET /dishes/{id}`, `GET /ingredients/{id}` | Detail with sources |
| `GET /cards`, `GET /credits` | Learn and licences |

Outcomes are normal responses with `outcome`, `reason_code` and `message`, not errors.

## Security, privacy, operations

**Release 1:** synthetic personas; no free text, uploads, accounts, analytics trackers or third-party scripts; fonts self-hosted; request bodies not logged (log outcome and reason codes); HTTPS if hosted; dependencies pinned; database read-only; session cleared on request and on tab close.

**Before real users:** privacy duties (DPDP phases), consent, authentication, access control, encryption, retention and deletion, breach handling, backups with restore tests, and a move to PostgreSQL. Legal advice on device classification.

**Versioning:** `release_id` on every response.

## Technology stack

| Choice | Why | Rejected | Cost | Change when |
|---|---|---|---|---|
| React, TypeScript, Vite | Rich interaction, typed, static build | Next.js: server rendering unneeded. Server templates: weak for this motion | Medium | Public pages need search indexing |
| CSS variables from DESIGN.md; accessible headless components | One token source | Heavy component kit: generic look | Low | Team adopts a system |
| Motion library, CSS transitions | Swap and card motion | Full animation engines: oversized | Low | — |
| Pre-rendered 3D images | Visual depth, no runtime cost | WebGL: weight, battery, fallback work | Very low | Interaction needs 3D |
| Python, FastAPI, Pydantic | Typed validation, fits data work | Node backend: second data toolchain | Low | Team skills differ |
| SQLite, YAML rules | Reviewable, zero operations | PostgreSQL: no writes yet. Vector DB: no retrieval | Very low | Accounts exist |
| pytest, Playwright, axe checks | Logic, journeys, accessibility | Manual demos | Low | — |
| Single container or local run | Simple | Kubernetes, microservices | Very low | Real load |

Native apps come after the web app shows repeat use.

## Decisions

- **AD-1:** Stateless server, browser session. Removes stored health data from release 1.
- **AD-2:** Health answers come only from persona files.
- **AD-3:** No model, agents or retrieval in release 1.
- **AD-4:** No nutrient targets; composition rules are labelled as ours.
- **AD-5:** Rights status is enforced at import.
- **AD-6:** The checker shares no planning code with the planner.

## Acceptance tests

| Test | Pass |
|---|---|
| All single and pairwise food rules plus random combinations | 0 diet, allergen or unknown-allergen violations |
| Draft recipe present in data | Never served |
| Swap with screening, exclusion and checker cases | Same guarantees as planning |
| Learn cards against the banned-content list | 0 disease or weight claims |
| Seeded screening cases, including unknown plus condition | Expected outcome, 100% |
| Health field sent by a client | Rejected |
| Source rows against source files | 100% match |
| Dish values against a hand sheet | Within 0.5% |
| Null, trace, mixed definition | Never shown as zero |
| Declared and derived allergens differ | Import fails |
| Uncleared source | Import fails |
| Seeded wrong grams, unit, food code, allergen | Caught |
| Impossible rules | "No plan" with reasons; allergy never suggested for removal |
| Same request twice | Same result |
| Input or version change | Old plan void |
| Server failure | No stale plan shown as current |
| Journeys UJ-1 to UJ-5 | Pass on phone and desktop widths |
| Keyboard, screen reader labels, reduced motion | No blocking failures |
| `/plans` and swap at 20 dishes per slot | 95th percentile under 500 ms |
| Page budgets in EXPERIENCE.md, including images and fonts (fonts under 120 KB) | Met |

The checker cannot catch a wrong value that is the same in the source. Passing shows the software follows its data and rules, not that a meal is suitable.

## Open items

NIN permission; whether 12-20 familiar dishes can be matched (prove the data path with 3 first); dish image rights; qualified reviewer; hosting.
