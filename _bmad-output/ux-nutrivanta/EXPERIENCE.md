---
title: "NutriVanta experience contract"
status: final
updated: "2026-12-14"
sources: ["../prd-nutrivanta/prd-nutrivanta.md", "DESIGN.md"]
---

# NutriVanta experience contract

## V1 as implemented (amendment, 2026-12-14)

Screens: Home, Ask, Explore (ingredient exclusion and dish swap), Recipe, Sources. Navigation: Home, Ask, Explore, Sources.
The onboarding, personas, Today, Profile and Learn screens below are not in V1. Illustrations are original vector
drawings, not rendered 3D or photographs. Visual tokens in DESIGN.md apply.

## Current screens (amendment, 2026-12-16; supersedes the V1 amendment above)

Home (question box, three starting points, profile prompt), Ask (food data and knowledge in one place), Recipes and
recipe detail, Meal plan (meals first; today's choices beside them, folded on smaller screens), Profile, Sources and
prototype dishes (reached from the footer and Recipes). A recipe opened from the meal plan links back to the plan.

## Foundation

Responsive web app, phone first. Release 1 is a synthetic demonstrator: sample personas, no account, no free text, no AI, no retrieval. Visual tokens live in [DESIGN.md](DESIGN.md). Behaviour here follows the [PRD invariants](../prd-nutrivanta/prd-nutrivanta.md#invariants).

## Information architecture

Phone: bottom bar **Today**, **Learn**, **Profile**. Desktop: left rail, same order. Onboarding is a full-screen flow. Meal and ingredient details open as sheets (phone) or side panels (desktop), at most two deep.

| # | Screen | Responsibility | Release |
|---|---|---|---|
| 1 | Welcome | What it does, what it does not, start | 1 |
| 2 | Onboarding: who | Pick a sample persona; see its fixed health answers; screening runs at once | 1 |
| 3 | Profile | Persona age and health answers (read-only); edit food rules and routine | 1 |
| 4 | Food rules | Diet pattern, allergies, "never use" ingredients | 1 |
| 5 | Routine | Meal times, cooking time, equipment | 1 |
| 6 | Home (Today) | Plan status and next meal; one screen with 7 | 1 |
| 7 | Day planner | Four meals, swap, rebuild | 1 |
| 8 | Meal detail | Why, ingredients, steps, values | 1 |
| 9 | Ingredient detail | Source, values, allergens | 1 |
| 10 | Substitutions | Swap a whole dish | 1 (ingredient swaps later) |
| 11 | Knowledge | Curated cards with links | 1 as "Learn"; question assistant later |
| 12 | Feedback | Like, Not for me | 1 (session only) |
| 13 | Settings and privacy | What is held, clear session, credits and licences | 1 |

## Onboarding

Three short steps with a progress bar, under 2 minutes: **Who** (persona), **Food** (chips: diet, allergies, "never use" ingredients), **Day** (meal times, maximum cooking time, equipment; "Cost is not assessed"). Screening runs right after **Who**: a refused persona never reaches Food or Day.

**Personas:** Asha (continue), Meera (ask: one unknown answer), Kabir (block: under 18), Ravi (refer: diabetes), Sunil (no plan: very restrictive rules). No height or weight is asked, because no target is computed. Health questions appear as the persona's fixed answers, each shown as yes, no or unknown. "Why we ask" opens one plain sentence.

## Component patterns

- **Meal card:** shows its meal time. The card link and the "Swap" button are siblings, never nested.
- **Why this:** lists only facts the planner used, for example "Vegetarian", "No peanut", "Ready within 20 min", "Not repeated today". Never "good for you".
- **Swap sheet:** valid alternatives, three at a time, each with what differs. "None of these" only shows the next three; it records nothing and excludes nothing. When none remain, it says so. After a swap, focus moves to the new card and the change is announced.
- **Feedback:** "Like" affects ranking. "Not for me" removes the dish and swaps that slot; Profile can undo it.
- **Editing:** Profile edits to food rules and routine use Save or Cancel. Changing persona asks first, then clears edits, feedback and plan.
- **After an exclusion changes:** show how many dishes it removed and why, for example "4 removed: contain peanut or status unknown".
- **Values:** collapsed under "Details". Each shows source. Heading: "Estimates from UK and US food data, not Indian samples."
- **Portion:** "1 of 4 servings of this recipe". No grams or katori claims.

## State patterns

| State | Behaviour |
|---|---|
| First run | Welcome; no empty dashboard |
| Building | Four card skeletons; "Checking your food rules" only if over 400 ms |
| Ask | Caution panel: which answer is unknown, and "Choose another persona" |
| Block | Block panel: what is out of scope. No retry that bypasses it |
| Refer | Refer panel: "NutriVanta can't suggest meals for this profile. A doctor or qualified dietitian can help. NutriVanta is not for emergencies; for urgent symptoms, seek urgent care." No food shown; Learn is not offered from this panel |
| No plan | "No day of meals fits all your rules", and which editable rule would open valid days. Diet and allergy rules are never offered for removal |
| Check failed | "Something went wrong building this day". No food shown. Not presented as "no plan" |
| Loading a persona, detail or card | Skeleton; on failure, message and retry |
| Image fails | Illustrated placeholder |
| Swapping | The one card shows a skeleton |
| Rebuild finds nothing | Old cards are removed; No plan panel |
| Feedback given | Button shows selected, with undo |
| Clear session | Confirm, then Welcome |
| Refresh or deep link with no session | Welcome |
| Void | Old cards dim with "Your rules changed" and "Rebuild". Dimmed cards cannot be opened as current |
| Value missing | "Not available" |
| Offline or server error | Keep the screen, show retry; never show a cached plan as current |
| Session ended | Return to welcome |

## Interaction and motion

| Moment | Motion | Time |
|---|---|---|
| Screen change | Fade with 8px rise | 200 ms |
| Card entrance | Stagger, 40 ms apart | 240 ms |
| Swap | Old card slides out, new slides in, others still | 280 ms |
| Sheet | Slide from edge | 240 ms |
| Chip select | Fill and tick | 120 ms |
| Outcome panel | Fade only: no shake, no celebration | 200 ms |

- Animate transform and opacity only. Input is never blocked by motion.
- Hover lift only on devices with hover; every action works by touch and keyboard.
- `prefers-reduced-motion`: no movement or stagger; instant change or 120 ms fade.
- No charts with targets. The only "progress" is onboarding steps.

## Voice

**Required notice** on every plan and meal detail: "Demonstration. Rules unreviewed. Not for real use. Allergy safety not assured." Welcome also says: "Not for emergencies. Does not help with weight change or medical conditions."

Plain, warm, short. "Here's a day that fits your food rules." Not "Your optimal diet". Refusals state the reason without apology or alarm. The product never says healthy for you, treats, manages, burns or slims.

## Accessibility floor

- WCAG 2.2 AA target.
- Targets at least 44px; visible 2px `{colors.focus}` ring.
- Full keyboard path; sheets trap and return focus; Escape closes.
- Outcome panels and plan changes announced to screen readers.
- Text scales to 200% without loss; no horizontal scroll at 320px.
- Alt text names the dish; decorative 3D has empty alt.

## Performance floor

Proposed budgets on a mid-range phone on 4G: largest content in under 2.5 s; initial script under 200 KB compressed; hero image under 150 KB with fixed dimensions; no layout shift when images load.

## Key flows

**UJ-1, Asha's first day.** Welcome → pick "Asha" → food chips → routine → four cards rise in, each with two true reasons. Climax: the day is visibly built from her rules. Failure: an unknown answer shows the Ask panel.

**UJ-2, swapping lunch.** Swap → three alternatives → pick one → only lunch changes.

**UJ-3, understanding a dish.** Card → Why this → ingredients and steps → Details → source.

**UJ-4, adding an allergy.** Profile → add peanut → Save → plan dims → Rebuild → notice of dishes removed → peanut dishes gone, including any with unknown status.

**UJ-5, Ravi cannot be helped.** Pick "Ravi" → refer panel straight away → Choose another persona. No food appears.

## Key screen layouts

```
TODAY (phone)                      MEAL DETAIL
[demo banner]                      [image or illustration]
Thursday        [Profile]          Dish name (Fraunces)
[thali hero: four bowls]           20 min · 1 of 4 servings
NEXT: Lunch 1:00 (large card)
[Breakfast card      Swap]         Why this: [tag][tag]
[Lunch card          Swap]         Contains: milk
[Snack card          Swap]         Ingredients  >
[Dinner card         Swap]         Steps        >
[Today | Learn | Profile]          Details (values, source) >
                                   [Like] [Not for me] [Swap]
```

**Today hero:** one pre-rendered thali with four bowls, one per meal; selecting or swapping a meal lifts or cross-fades its bowl (static under reduced motion). Bowls are generic illustrations, not claims about the dish's look. The next meal gets the large card; the others are compact. Learn and refusal screens use an editorial layout, not a dashboard.

Desktop: hero and next meal left, the other meals beside them, detail panel on the right.

**Welcome:** 3D thali beside the headline "Meals that respect your food rules", two lines of what it does and does not do, one button, demo banner.

## Open questions

| Question | Owner | Revisit |
|---|---|---|
| Visual direction and name lockup | Founder | Before high-fidelity mock-ups |
| Real dish photography or illustration | Founder | Before E04 |
| Hindi and regional languages | Founder | Before real users |
