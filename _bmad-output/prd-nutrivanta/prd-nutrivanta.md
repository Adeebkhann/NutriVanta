---
title: "NutriVanta: everyday Indian meal planning, vegetarian first"
template: prd
label: "Initiative PRD"
version: 1.5.0
status: final
created: "2026-12-14"
updated: "2026-12-14"
sources:
  - NutriVanta_AI_Master_Product_Blueprint.pdf
  - BMad discussions, 13-14 December 2026 (findings F1-F13)
---

# NutriVanta: everyday Indian meal planning, vegetarian first

## V1 as implemented (amendment, 2026-12-14)

The founder's implementation brief replaces the release 1 scope below where they differ. Everything else stands.

| Area | V1 as built |
|---|---|
| Modules | A general nutrition question assistant with sources, and a three-recipe food explorer. They are independent |
| AI and retrieval | Included. INV-10 (no free text) is relaxed for general questions only; nothing is stored or logged |
| Personas, screening, day plan, feedback | Not built. No health answers are collected at all |
| Substitution | Swap one dish for another that passes all ingredient exclusions |
| Allergies | No allergy rule is offered. Every allergen shows "not confirmed"; exclusion is a preference filter only |
| Nutrient values | No totals or per-serving values; only whether each ingredient record has them |

The code and how to run it are in `app/`.

## Table of Contents

- [Problem and users](#problem-and-users)
- [OKRs](#okrs)
- [Scope and non-goals](#scope-and-non-goals)
- [Invariants](#invariants)
- [Shared nouns and seams](#shared-nouns-and-seams)
- [Journeys](#journeys)
- [Scenarios and outcomes](#scenarios-and-outcomes)
- [Capabilities Matrix](#capabilities-matrix)
- [Epic map](#epic-map)
- [Deferred decisions and risks](#deferred-decisions-and-risks)
- [Assumptions](#assumptions)

## Problem and users

**Readers:** founders, designers, developers. **Builds on:** the master blueprint and findings F1-F13.

**Problem (a hypothesis, not validated):** deciding what to cook each day, within your food rules, time and family habits, is repetitive work. Generic diet charts ignore those rules and use unfamiliar food.

**Product:** a meal-planning companion that suggests familiar Indian vegetarian dishes, explains each suggestion, and lets you swap it in one step.

**Primary user:** an Indian adult, vegetarian, with no medical condition, who decides or cooks everyday meals.
**Job:** "Give me a day of meals I would actually cook, and let me change what does not work."
**Non-users in this release:** anyone under 18, pregnant or breastfeeding, managing a medical condition, or with a current or past eating disorder. Weight change is not offered: no weight goal is collected, and the Welcome screen says so.

**Product promise:** meals that respect your food rules and routine, with visible reasons. The product does **not** promise that a suggestion is healthier for a particular person.

## OKRs

All bands are proposals. No baseline exists.

**Objective 1: a demonstrator that can be trusted to do what it says.**

| ID | Measure | Passable | Good | Excellent | How measured, when | Epics |
|---|---|---|---|---|---|---|
| OKR-1 **Hard rules** | Diet, allergen or screening violations across all generated days and seeded cases | 0 | 0 | 0 | Automated suite, every change | E01-E03 |
| OKR-2 **Traceability** | Displayed values and reasons traceable to source and rule | 100% | 100% | 100% | Automated check plus sample audit, each release | E01, E03 |
| OKR-3 **Honest refusal** | Out-of-scope and infeasible cases that show the correct outcome and reason | 100% of seeded | 100% | 100% plus cases written by a second person | Scenario suite | E02, E03 |

**Objective 2: an experience people can finish and understand.** Measured with viewers of the demonstrator using a sample profile.

| ID | Measure | Passable | Good | Excellent | How measured, when | Epics |
|---|---|---|---|---|---|---|
| OKR-4 **Time to first day of meals** | From welcome to a plan | 3 min | 2 min | 90 s | Timed walkthroughs, before wider showing | E04 |
| OKR-5 **Swap success** | Viewers who replace a meal without help | 70% | 85% | 95% | Same walkthroughs | E03, E04 |
| OKR-6 **Limits understood** | Viewers who can say the product gives no medical or weight advice | 70% | 85% | 95% | One question after the walkthrough | E04, E05 |

**Counter-metrics:** OKR-4 must not remove a screening question (OKR-1). OKR-5 must not offer a dish that breaks an exclusion. A walkthrough result is not evidence of market demand.

## Scope and non-goals

**Release 1, the synthetic demonstrator**
- Sample personas; no accounts; no real health data.
- Screening with continue, ask, block and refer outcomes.
- Vegetarian diet pattern, allergen exclusions, "never use" ingredients, meal times, maximum cooking time, equipment.
- One day of four meals from a small curated dish set; swap; dish and ingredient detail.
- Reasons for each suggestion; curated "Learn" cards with links.
- Feedback in the session: "Like" (affects ranking) and "Not for me" (removes the dish, reversible).
- Five sample personas, one for each outcome: continue, ask, block, refer and no plan.
- **No AI model and no retrieval.** The product is not described as AI-powered until it uses AI.

**Later, each with its trigger**

| Capability | Comes in when |
|---|---|
| Real accounts and saved profiles | Privacy and security duties are met |
| Multi-day plans and shopping list | Dish set supports variety across days |
| Nutrient targets and personal guidance | Data rights cleared and a named qualified reviewer approves rules |
| Knowledge assistant with retrieval | A cleared source collection exists |
| AI preference capture and wording | It beats forms and templates in a comparison |
| Vegan and other patterns | Data and rules verified for each |
| Price, season, location | A licensed, current data source exists |

**Never:** diagnosis, treatment, medication or supplement advice, disease meal prescriptions, or emergency care.

## Invariants

- **INV-1 Hard exclusions:** IF a dish contains an excluded ingredient or its allergen status is unknown, THEN the planner shall exclude the dish.
- **INV-2 No invented values:** IF a source lacks a value, THEN NutriVanta shall show "not available".
- **INV-3 Screening first:** NutriVanta shall complete screening before it generates any meal.
- **INV-4 Unknown is not no:** IF a blocking screening answer is unknown, THEN NutriVanta shall ask before it generates any meal.
- **INV-5 No targets:** NutriVanta shall not compute or display a personal energy or nutrient target.
- **INV-6 Claims:** NutriVanta shall not state that a meal treats, prevents or manages a condition or changes body weight.
- **INV-7 Stale results:** WHEN an input, dish record or rule changes, NutriVanta shall void every affected result.
- **INV-8 Rights:** IF a source has no recorded right of use, THEN NutriVanta shall not load it.
- **INV-9 Visible provenance:** NutriVanta shall label composition values with their source and state that they are not Indian samples.
- **INV-10 Synthetic only:** WHILE running as a demonstrator, NutriVanta shall accept no free text.
- **INV-11 No stored health answers:** WHILE running as a demonstrator, NutriVanta shall store no health answer on a server.

## Shared nouns and seams

| Noun | Meaning and states | Record held by |
|---|---|---|
| Persona | Preset synthetic user | Persona files |
| Profile | Versioned preferences and routine | Session |
| Screening result | continue, ask, block, refer | Screening service |
| Source | cleared, unclear, excluded | Source register |
| Ingredient | One food with one source record | Food store |
| Recipe (Dish) | Versioned ingredient list; draft, checked | Food store |
| Exclusion | Hard rule: diet, allergy, "never use" ingredient, "not for me" dish | Session |
| Preference | Soft ranking signal: liked dishes | Session |
| Composition rule | NutriVanta's own meal-pattern rule | Rule files |
| Day plan | valid, void, none | Planner |
| Reason | Why a dish was chosen | Planner trace |
| Feedback | like (soft), not for me (hard) | Session |

```mermaid
flowchart LR
  F[CoFID and USDA files] -->|reviewed import| S[Food store]
  S --> P[Planner]
  R[Rule files] --> P
  U[Sample persona] --> C[Screening] --> P
  P --> W[Web app]
```

External seams: CoFID and USDA publish data files; NutriVanta imports fixed releases. No live food API.

## Journeys

**UJ-1 First day of meals.** Asha (sample persona, 28, vegetarian) opens the app, reads what it does and does not do, confirms food rules and routine, passes screening and receives four meals with reasons. (E02, E03, E04)

**UJ-2 Swap a meal.** Asha rejects lunch ("no time today"). NutriVanta offers valid alternatives with the other meals unchanged. (E03, E04)

**UJ-3 Understand a dish.** Asha opens a dish, sees ingredients, preparation, allergens, available values and their source. (E01, E04, E05)

**UJ-4 Change a rule.** Asha adds a peanut allergy. The plan becomes void and a new one is built. (E02, E03)

**UJ-5 Cannot recommend.** Ravi (sample persona, declares diabetes) is told plainly that NutriVanta cannot make meal suggestions for him, and why. (E02)

## Scenarios and outcomes

| Scenario | Outcome |
|---|---|
| Adult vegetarian, all blocking answers "no" | Continue |
| A blocking answer is unknown | Ask |
| Answers contradict each other | Ask |
| Under 18 | Block |
| Medical condition, relevant medicine, pregnancy, breastfeeding, eating disorder | Refer |
| Diabetes, kidney, heart or blood-pressure condition | Refer |
| Wants weight loss or gain | Not collected; Welcome states that weight change is not supported |
| Food allergy | Exclude; unknown status excluded |
| Very restrictive rules | No plan, with the rule that removes most options |
| Little time, limited equipment | Filter dishes; no plan if nothing fits |
| Limited budget | The Routine screen says "Cost is not assessed" |
| Dislikes a suggestion | Swap |
| Changes a rule or answer | Void and rebuild |

"Refer" tells the person to seek a qualified professional. NutriVanta names no provider.

## Capabilities Matrix

| ID | Capability | Owning Epics | OKRs Moved |
|---|---|---|---|
| CAP-1 | Trusted food and dish records | E01 | OKR-1, OKR-2 |
| CAP-2 | Screening and eligibility | E02 | OKR-1, OKR-3 |
| CAP-3 | Constraint-respecting meal planning and swaps | E03 | OKR-1, OKR-3, OKR-5 |
| CAP-4 | Guided consumer experience | E04 | OKR-4, OKR-5, OKR-6 |
| CAP-5 | Explanations and curated knowledge | E05 | OKR-2, OKR-6 |
| CAP-6 | Preferences, feedback and privacy | E06 | OKR-5 |

## Epic map

**Take E01 first:** every other epic depends on records that are lawful and checkable. It is also the least certain.

### E01: Food and dish records
CAP-1. Import cleared composition sources and author checked recipes. Outcome: every value traces to a source row. Moves OKR-1, OKR-2.
Saved for this epic: prove the data path with 3 dishes, then reach 12-20; batch fractions until dishes are weighed; no deep-fried dishes. Exit check: at least 3 eligible dishes per meal slot for Asha, before and after adding a peanut allergy. E01 assigns allergen and diet class from ingredient evidence, with a second-person check; unknown excludes.

### E02: Screening
CAP-2. Outcome: every seeded case gets the right result. Moves OKR-1, OKR-3. Needs no other epic.
Saved for this epic: yes, no, unknown, not asked.

### E03: Day planner and swaps
CAP-3. Outcome: valid days or a reasoned "no plan". Moves OKR-1, OKR-3, OKR-5. Needs E01, E02.
Saved for this epic: four meal slots; exhaustive search.

### E04: Consumer experience
CAP-4. Outcome: a viewer completes UJ-1 and UJ-2 unaided. Moves OKR-4 to OKR-6. Needs E02, E03.
Saved for this epic: premium visual direction, purposeful motion, reduced motion.

### E05: Reasons and Learn cards
CAP-5. Outcome: every suggestion shows true reasons; cards link their sources. Moves OKR-2, OKR-6. Needs E03.

### E06: Feedback, settings and privacy
CAP-6. Outcome: feedback changes ranking; a viewer can clear the session. Moves OKR-5. Needs E04.

## Deferred decisions and risks

| Open question | Who settles | Needed by |
|---|---|---|
| OQ-1 **Indian composition data:** will NIN permit use of its data? | Founders, by written request | Before any Indian accuracy claim |
| OQ-2 **Indian dish coverage:** can 12-20 familiar dishes be built from CoFID and USDA matches? | E01 | Start of E03 |
| OQ-3 **Qualified reviewer** for rules and screening | Founders | Before real users |
| OQ-4 **Regulatory and privacy position** | Founders with legal advice | Before real users or claims |
| OQ-5 **Demand:** will people return for this? | Founders | Before building beyond release 1 |
| OQ-6 **Brand name clearance** | Founders | Before public launch |

**Findings carried forward**

| Finding | Effect on this product | State |
|---|---|---|
| F1 no validated demand | OKR walkthroughs are not demand evidence; consumer direction stays a bet | Open |
| F2 goal not delivered | No weight goal is offered or collected | Addressed by scope |
| F3 food data and rights | INV-8, INV-9, E01 | Partial |
| F4 untrustworthy targets | INV-5: no targets | Addressed by removal |
| F5 unsafe cases pass | INV-3, INV-4, E02 | Partial |
| F6 validator shares bad data | Independent expected values in E01, E03 | Partial |
| F7 specialist layer | No agents | Addressed |
| F8 no reviewer | No claim of review; no real users | Open |
| F9 no valid meal | Exhaustive search, "no plan" | Addressed in design |
| F10 evidence looks right | No retrieval; reasons come from the planner | Partial |
| F11 real data in demo | INV-10 | Addressed in design |
| F12 official content restricted | INV-8; NIN content linked, not stored | Controlled |
| F13 medical-device exposure | INV-6; medical cases referred | Controlled, needs legal advice |

**Product risk the direction carries:** without targets or a reviewer, the demonstrator is a preference-aware meal picker. Incumbent apps already offer more features. Its visible difference is transparency and refusal, which may not be enough (see OQ-5).

## Assumptions

- [ASSUMPTION: viewers of release 1 use sample personas, not their own details.]
- [ASSUMPTION: all OKR bands.]
- [ASSUMPTION: four meal slots: breakfast, lunch, snack, dinner.]
- [ASSUMPTION: English only in release 1.]
- [ASSUMPTION: a responsive web app comes before any native app.]
