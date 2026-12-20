"""What the AI Dietitian says about a dish or a meal in the person's plan.

A question about a dish is answered from the recipe estimates, the saved profile, the assessment and the plan, in that order, and
never from scientific passages. A reason for a suggestion is only ever a fact that can be read off those: nothing is invented.
A change to a meal is proposed first and made only after the person says yes."""

from __future__ import annotations

import re

from .composition import LABELS, fmt as _fmt
from .dietitian import PORTION_STEPS, adjust, options as plan_options, parse_intent, today_index

GOAL = {"loss": "weight loss", "gain": "weight gain", "maintain": "keeping your weight"}
SLOT_NAME = {"breakfast": "breakfast", "lunch": "lunch", "snack": "evening snack", "dinner": "dinner"}
SLOT_WORDS = {"breakfast": "breakfast", "lunch": "lunch", "snack": "snack", "snacks": "snack", "dinner": "dinner"}
FILLER = set("""how much many does do did provide provides give gives contain contains have has in of the a an my me i you your is are it this
that these those why suggest suggested suggesting recommend recommended recommend choose chose chosen pick picked select selected include included
put for and with to from be can could would should will please tell about what whats which diet meal meals dish dishes eat eating weight gain loss
goal protein proteins calorie calories kcal energy carb carbs carbohydrate carbohydrates fat fats fibre fiber per serving servings 100 g gram grams
nutrition nutritional value values breakfast lunch snack snacks dinner evening morning indian high low rich best most good better richest source sources food foods compare replace swap change instead another alternative different other so if or on at day today tomorrow plan week""".split())
DISH_WORDS = {"curry", "masala", "dal", "dhal", "daal", "sabzi", "sabji", "paratha", "biryani", "pulao", "pilau", "khichdi", "khichuri", "soup", "stew",
              "salad", "roti", "chapati", "bhurji", "korma", "kadhi", "kadhai", "tikka", "pakora", "bhaji", "upma", "poha", "pohe", "dosa", "idli",
              "sambar", "rasam", "chilla", "cheela", "omelette", "omelet", "bharta", "tadka", "kofta"}
GENERIC = DISH_WORDS | {"rice", "bread", "stir", "fry", "fried", "roast", "baked", "boiled"}
CONFIRM = re.compile(r"^\s*(yes|yep|yeah|y|ok|okay|sure|confirm|confirmed|go ahead|do it|please do|apply( it)?|make (the|that) change|haan|ha)\b", re.I)
DECLINE = re.compile(r"^\s*(no|nope|nah|cancel|never ?mind|don'?t|do not|keep (it|this|the)|leave it|nahi)\b", re.I)
CHOICE = re.compile(r"\b(?:option|number|no\.?|#)?\s*([123])\b|\b(first|second|third|1st|2nd|3rd)\b", re.I)
ORDINAL = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}
REFERS = re.compile(r"\b(this|that|it|these|the meal|the dish)\b", re.I)


def stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def dish_phrase(message: str) -> list[str]:
    """The words that name a dish: what is left of the question once question words, nutrient words and goal words are removed."""
    return [stem(w) for w in words(message) if w not in FILLER and len(w) > 1]


def title_has(title: str, phrase: list[str]) -> bool:
    have = {stem(w) for w in words(title)}
    return bool(phrase) and all(p in have for p in phrase)


def goal_name(profile: dict | None) -> str | None:
    return GOAL.get(profile["goal"]) if profile and profile.get("goal") else None


def fmt(n) -> str:
    return "not known" if n is None else _fmt(n)


def kcal(n) -> str:
    return "not known" if n is None else f"{round(n):,} kcal"


# ---- which meal --------------------------------------------------------------------------------------------------------

def current_plan(state: dict) -> dict | None:
    return state.get("plan_draft") or state.get("plan_approved")


def find_meal(plan: dict | None, day: int, slot: str) -> dict | None:
    if not plan or not 0 <= day < len(plan["days"]):
        return None
    return next((m for m in plan["days"][day]["meals"] if m["slot"] == slot), None)


def focus_meal(state: dict) -> tuple[int, dict] | None:
    """The meal the conversation is about, if it is still in the plan."""
    focus = state.get("focus")
    if not focus:
        return None
    meal = find_meal(current_plan(state), focus["day"], focus["slot"])
    if meal and meal["recipe"] and meal["recipe"]["id"] == focus["recipe_id"]:
        return focus["day"], meal
    state["focus"] = None
    return None


def set_focus(state: dict, day: int, meal: dict) -> None:
    state["focus"] = {"day": day, "slot": meal["slot"], "recipe_id": meal["recipe"]["id"]} if meal.get("recipe") else None


def locate(message: str, phrase: list[str], state: dict) -> tuple[int, dict] | None:
    """The plan meal a message points at: a slot and day ("dinner on day 2"), a dish in the plan by name, or "this"."""
    plan = current_plan(state)
    if not plan:
        return None
    t = message.lower()
    slot = next((SLOT_WORDS[w] for w in words(t) if w in SLOT_WORDS), None)
    day = int(m.group(1)) - 1 if (m := re.search(r"\bday\s*([1-7])\b", t)) else None
    if day is None and re.search(r"\btoday\b", t):
        day = today_index(state.get("plan_approved")) or 0
    if slot and day is not None and (meal := find_meal(plan, day, slot)) and meal["recipe"]:
        return day, meal
    generic = bool(re.search(r"\b\d+\s*(g|gm|gms|gram|grams|kg|ml)\b|\bper 100\b", t))  # "protein in 100 g of paneer" is about the food, not a meal
    if phrase and not generic:
        hits = [(i, m) for i, d in enumerate(plan["days"]) for m in d["meals"] if m["recipe"] and title_has(m["recipe"]["title"], phrase)]
        if hits:
            focus = state.get("focus")
            return next(((i, m) for i, m in hits if focus and (i, m["slot"]) == (focus["day"], focus["slot"])), hits[0])
        return None
    if slot and day is None:
        focused = focus_meal(state)
        if focused and focused[1]["slot"] == slot:
            return focused
    if REFERS.search(t):
        return focus_meal(state)
    return None


def library_matches(library, phrase: list[str]) -> list[str]:
    """Recipes whose title has every word of the phrase, exact names first. "Egg curry" does not match a recipe that only has eggs in it."""
    ids = [rid for rid, r in library.recipes.items() if title_has(r["title"], phrase)]
    return sorted(ids, key=lambda rid: (len(library.recipes[rid]["title"]), rid))


# ---- numbers ----------------------------------------------------------------------------------------------------------

def nutrient_keys(comp, message: str) -> list[str]:
    keys = [k for k in comp.nutrient_in(message) if k in LABELS] if comp is not None else []
    return keys or ["protein", "energy"]


def recipe_numbers(planner, rid: str, meal: dict | None) -> tuple[str, dict | None]:
    """(text, values) for a recipe: the planned portion if the plan has one, a per-serving estimate if the library has one,
    and otherwise an honest statement of what is missing."""
    r = planner.library.recipes[rid]
    if meal and meal.get("portion"):
        p = meal["portion"]
        unknown = f" Not counted: {', '.join(p['not_known'])}." if p.get("not_known") else ""
        return (f"{p['servings']:g} serving{'s' if p['servings'] != 1 else ''} of {r['title']} in your plan (about {p['grams']} g, from a recipe that makes "
                f"{p['recipe_servings']:g}) provides about {fmt(p['protein'])} g protein and {kcal(p['energy'])}, with {fmt(p['carbohydrate'])} g carbohydrate and "
                f"{fmt(p['fat'])} g fat. These are estimates added up from the recipe's listed ingredient amounts and the food tables.{unknown}"), p
    s = planner.library.per_serving(rid)
    if s and s["basis"] == "serving":
        return (f"{r['title']}: one serving is estimated at about {fmt(s['protein'])} g protein and {kcal(s['energy'])} (an estimate added up from its ingredient "
                "amounts and the food tables)."), s
    if s:
        return (f"{r['title']} has an estimate only for the whole recipe (about {fmt(s['protein'])} g protein, {kcal(s['energy'])}). Its source does not say how many "
                "servings it makes, so I cannot give a per-serving figure."), None
    return (f"{r['title']} has no nutrition estimate in the library: some ingredient amounts or food-table matches are missing. I won't guess a figure for it."), None


def reference_rows(comp, phrase: list[str], message: str) -> tuple[list[dict], list[str]]:
    """Food-table entries that really are this dish, and raw ingredients, kept apart and labelled. Never rows that merely share a word."""
    if comp is None or not phrase:
        return [], []
    foods, notes = [], []
    seen = set()
    for m in comp.find(" ".join(phrase), limit=5):
        f = m.food
        if all(p in {stem(w) for w in words(f["name"])} for p in phrase) and f["food_id"] not in seen:
            seen.add(f["food_id"])
            foods.append(f)
            break
    for w in phrase:
        if w in GENERIC:
            continue
        got = comp.best(w, "raw")
        if got and got.food["food_id"] not in seen and w in {stem(x) for x in words(got.food["name"])}:
            seen.add(got.food["food_id"])
            foods.append(got.food)
            notes.append(f"“{got.food['name']}” is the raw ingredient, not the cooked dish, so its values are not those of the {' '.join(phrase)}.")
    return foods, notes


def goal_lines(profile: dict | None, message: str) -> list[str]:
    """The saved goal, and a correction when the question assumes a different one. The saved goal is always the one used."""
    goal = goal_name(profile)
    t = message.lower()
    asked_gain = bool(re.search(r"\b(gain|gaining|bulk|bulking)\b", t))
    asked_loss = bool(re.search(r"\b(loss|lose|losing)\b", t))
    if not goal:
        return ["• No weight goal is saved in your profile, so none was used."]
    out = [f"• Your saved goal is {goal}."]
    if (asked_gain and profile["goal"] != "gain") or (asked_loss and profile["goal"] != "loss"):
        out.append(f"• You mentioned {'weight gain' if asked_gain else 'weight loss'}, but your saved goal is {goal}; I use the saved goal. Change it in My Profile if it is wrong.")
    return out


# ---- answers ----------------------------------------------------------------------------------------------------------

def explain_choice(planner, profile: dict | None, assessment: dict | None, state: dict, day: int, meal: dict, message: str = "") -> str:
    """Why this dish is in this slot: only facts that can be read off the profile, the assessment, the recipe estimate and the plan."""
    plan = current_plan(state)
    r = meal["recipe"]
    lines = [f"{r['title']} is your {SLOT_NAME[meal['slot']]} on day {day + 1}. Here is what led to it:"]
    lines.extend(goal_lines(profile, message))
    target = (assessment or {}).get("target")
    daily = (assessment or {}).get("daily")
    if target:
        low, high = target
        rel = ""
        if daily and low > daily[1]:
            rel = f", above your estimated {kcal(daily[0])} to maintain, because your goal is to gain"
        elif daily and high < daily[0]:
            rel = f", below your estimated {kcal(daily[0])} to maintain, because your goal is to lose"
        lines.append(f"• Your estimated energy target is about {low if low == high else f'{low} to {high}'} kcal a day{rel} (an estimate, not a prescription).")
    else:
        lines.append("• There is no calorie estimate for your profile, so this dish was not sized to a target.")
    p = meal.get("portion")
    share = meal.get("share_kcal")
    if p and share:
        lines.append(f"• {SLOT_NAME[meal['slot']].capitalize()} is planned as about {kcal(share)} of the day. {p['servings']:g} serving{'s' if p['servings'] != 1 else ''} "
                     f"gives about {kcal(p['energy'])} and {fmt(p['protein'])} g protein (estimates).")
        protein_day = (assessment or {}).get("protein_g")
        if protein_day and p["protein"] is not None:
            lines.append(f"• That protein is about {round(100 * p['protein'] / protein_day)}% of the {protein_day} g a day in your assessment, which is the general adult figure, not a figure for your goal.")
    else:
        lines.append("• This dish has no per-serving nutrition estimate, so I cannot say how much of your target it covers. It was chosen by the rules below, not by its numbers.")
    for reason in meal.get("reasons") or []:
        lines.append(f"• {reason}")
    used = sum(1 for d in plan["days"] for m in d["meals"] if m["recipe"] and m["recipe"]["id"] == r["id"]) if plan else 1
    if used > 1:
        lines.append(f"• It appears {used} times this week, because only a few dishes fit your choices.")
    elif plan:
        lines.append("• It is used once this week; dishes not yet used were ranked first.")
    lines.append("I pick from dishes that pass your food pattern, exclusions and cuisine choices. I do not rank dishes by how well they suit a goal, and I cannot say a dish is right for you medically.")
    return "\n".join(lines)


def similar_dishes(planner, profile_args: dict, head: str, limit: int = 3) -> list[str]:
    """Library dishes that name the same main ingredient and pass this person's choices for at least one meal."""
    prefs = planner.preferences(**{k: v for k, v in profile_args.items() if k not in ("times", "slots", "variation", "keep", "swap", "to", "shown", "avoid")})
    out = []
    for rid, r in planner.library.recipes.items():
        if head not in {stem(w) for w in words(r["title"])} and head not in {stem(w) for w in words(" ".join(i.get("text") or "" for i in r["ingredients"][:4]))}:
            continue
        if any(not planner.blockers(rid, slot, prefs) for slot in ("lunch", "dinner", "breakfast", "snack")):
            out.append(r["title"])
        if len(out) >= limit:
            break
    return out


def dish_answer(message, phrase, ctx) -> tuple[list[str], list[dict]] | None:
    """A question about a dish by name or "this": its nutrition and/or why it is suggested. None when it is not about a dish."""
    planner, comp, state, profile, assessment = ctx["planner"], ctx["comp"], ctx["state"], ctx["profile"], ctx["assessment"]
    t = message.lower()
    wants_why = bool(re.search(r"\bwhy\b|\b(reason|rationale|how come)\b", t))
    nutrients = bool(comp.nutrient_in(message)) if comp is not None else False
    refers = bool(REFERS.search(t)) and not phrase
    where = locate(message, phrase, state)
    if where:
        day, meal = where
        set_focus(state, day, meal)
        parts, blocks = [], []
        if nutrients or not wants_why:
            parts.append(recipe_numbers(planner, meal["recipe"]["id"], meal)[0])
        if wants_why:
            parts.append(explain_choice(planner, profile, assessment, state, day, meal, message))
        return parts, blocks
    if refers:
        return ["Which meal do you mean? Ask about a dish by name, or say for example “why dinner on day 2?”. I do not have a meal selected yet."], []
    if len(phrase) < 2 or not (set(phrase) & DISH_WORDS or library_matches(planner.library, phrase)):
        return None  # one word is an ingredient or a general question: the general food answer handles it
    if not (nutrients or wants_why):
        return None
    ids = library_matches(planner.library, phrase)
    name = " ".join(phrase)
    parts, blocks = [], []
    if ids:
        rid = ids[0]
        parts.append(recipe_numbers(planner, rid, None)[0])
        if len(ids) > 1:
            parts.append("Other recipes with that name: " + ", ".join(planner.library.recipes[i]["title"] for i in ids[1:4]) + ".")
        if wants_why:
            plan = current_plan(state)
            inplan = plan and any(m["recipe"] and m["recipe"]["id"] == rid for d in plan["days"] for m in d["meals"])
            parts.append(f"{planner.library.recipes[rid]['title']} is in your plan; ask “why dinner on day 2?” (or whichever meal) for the reasons." if inplan else
                         f"I did not suggest {planner.library.recipes[rid]['title']}: it is not in your current plan.")
        return parts, blocks
    parts.append(f"There is no “{name}” recipe in the recipe library, so I cannot work out a per-serving figure for it, and it is not in your plan.")
    foods, notes = reference_rows(comp, phrase, message)
    if foods:
        keys = nutrient_keys(comp, message)
        table = comp.lookup(foods, keys)
        blocks.append({"kind": "lookup", "title": f"Food-table reference for {name} (per 100 g, not a serving)", "summary": None,
                       "columns": table["columns"], "rows": table["rows"],
                       "notes": ["Values are per 100 g as published for a generic food-table entry. They are not a portion and not a recipe in this app.", *notes]})
        parts.append("The closest food-table entry is shown below as a reference only; the dish-named row is for a generic homemade version, and any raw ingredient row is labelled raw.")
    else:
        parts.append("I found no food-table entry that matches it, so I have no figure to give.")
    if wants_why:
        parts.append(f"I did not suggest {name}: it is not in your plan, so there is no reason of mine to give.")
        parts.extend(line.lstrip("• ") for line in goal_lines(profile, message))
        head = next((w for w in phrase if w not in GENERIC), None)
        if head and ctx.get("args"):
            options = similar_dishes(planner, ctx["args"], head)
            if options:
                parts.append(f"Library dishes with {head} that fit your choices: {', '.join(options)}.")
            else:
                parts.append(f"No library dish with {head} fits all your saved choices.")
    return parts, blocks


# ---- proposing and making a change ------------------------------------------------------------------------------------------

def propose_replacement(ctx, day: int, meal: dict, indian_only: bool = False) -> tuple[list[str], list[dict]]:
    planner, state = ctx["planner"], ctx["state"]
    plan = state["plan_draft"]
    body = {"day_index": day, "slot": meal["slot"]}
    choices = plan_options(planner, plan, body, limit=400 if indian_only else 12)  # the cuisine is asked for in so many words: look through them all
    if indian_only:
        from .planner import INDIAN
        choices = [c for c in choices if INDIAN & set(c["card"]["cuisines"])][:12]
    set_focus(state, day, meal)
    if not choices:
        state["pending"] = None
        return [f"No other {'Indian ' if indian_only else ''}dish in the library fits your saved choices for {SLOT_NAME[meal['slot']]} on day {day + 1}, so nothing changes."], []
    top = choices[:3]
    state["pending"] = {"action": "replace", "day": day, "slot": meal["slot"], "options": [c["card"]["id"] for c in top]}
    lines = [f"Instead of {meal['recipe']['title']} for {SLOT_NAME[meal['slot']]} on day {day + 1}, these fit your profile:"]
    rows = []
    for i, c in enumerate(top, 1):
        p = c["portion"]
        rows.append([str(i), c["card"]["title"], ", ".join(c["card"]["cuisines"]) or "not stated",
                     f"{kcal(p['energy'])}, {fmt(p['protein'])} g protein ({p['servings']:g} serving)" if p else "no nutrition estimate"])
    lines.append(f"Nothing has changed yet. Say “yes” to use {top[0]['card']['title']}, or “2” or “3” for another, or “no” to keep {meal['recipe']['title']}.")
    return lines, [{"kind": "options", "title": "Alternatives", "summary": None, "columns": ["#", "Dish", "Cuisine", "Your portion (estimate)"], "rows": rows, "notes": []}]


def propose_portion(ctx, day: int, meal: dict, direction: int) -> list[str]:
    state = ctx["state"]
    now = (meal.get("portion") or {}).get("servings")
    if now is None:
        return ["That dish has no per-serving estimate, so its portion can't be sized."]
    steps = list(PORTION_STEPS)
    new = steps[max(0, min(len(steps) - 1, steps.index(now) + direction))]
    if new == now:
        return [f"It is already at the {'smallest' if direction < 0 else 'largest'} portion I can set ({now:g} servings)."]
    set_focus(state, day, meal)
    state["pending"] = {"action": "portion", "day": day, "slot": meal["slot"], "servings": new}
    return [f"I can change {SLOT_NAME[meal['slot']]} on day {day + 1} from {now:g} to {new:g} servings. Nothing has changed yet. Say “yes” to confirm or “no” to keep it."]


def answer_pending(message: str, ctx) -> list[str] | None:
    """Carry out, change or drop a proposed change. None when no change is waiting, or the message is about something else."""
    state, planner = ctx["state"], ctx["planner"]
    pending = state.get("pending")
    plan = state.get("plan_draft")
    if not pending:
        return None
    if DECLINE.search(message):
        state["pending"] = None
        return ["Okay, I left the meal as it is."]
    pick = None
    if pending["action"] == "replace":
        if m := CHOICE.search(message):
            n = int(m.group(1)) if m.group(1) else ORDINAL[m.group(2).lower()]
            if n <= len(pending["options"]) and len(message.split()) <= 6:
                pick = pending["options"][n - 1]
        if pick is None:
            for rid in pending["options"]:
                if title_has(planner.library.recipes[rid]["title"], dish_phrase(message)) and dish_phrase(message):
                    pick = rid
        if pick is None and CONFIRM.search(message):
            pick = pending["options"][0]
    elif CONFIRM.search(message):
        pick = True
    if pick is None:
        return None
    if plan is None:
        state["pending"] = None
        return ["The draft plan is gone, so I could not make that change."]
    body = {"day_index": pending["day"], "slot": pending["slot"]}
    state["pending"] = None
    try:
        if pending["action"] == "replace":
            adjust(planner, plan, {**body, "action": "replace", "recipe_id": pick})
            meal = find_meal(plan, pending["day"], pending["slot"])
            set_focus(state, pending["day"], meal)
            return [f"Done: {SLOT_NAME[pending['slot']]} on day {pending['day'] + 1} is now {meal['recipe']['title']}. Only that meal changed and the day was added up again. "
                    "It is still a draft until you approve it in My Diet Plan."]
        adjust(planner, plan, {**body, "action": "portion", "servings": pending["servings"]})
        return [f"Done: {SLOT_NAME[pending['slot']]} on day {pending['day'] + 1} is now {pending['servings']:g} servings and the day was added up again. It is still a draft until you approve it."]
    except ValueError as error:
        return [f"I could not make that change: {error}"]


def handle(message: str, ctx: dict) -> tuple[list[str], list[dict]] | None:
    """The dietitian's reply to a message about meals, or None to let the general food answer take it."""
    state = ctx["state"]
    done = answer_pending(message, ctx)
    if done is not None:
        return done, []
    phrase = dish_phrase(message)
    t = message.lower()
    plan = state.get("plan_draft")
    intent = parse_intent(message)
    if intent and intent["action"] in ("portion_down", "portion_up"):
        if not plan:
            return ["There is no draft plan yet. Ask me to draft your 7-day plan first."], []
        where = locate(message, [], state)
        if not where or not where[1]["recipe"]:
            return ["Which day? Say, for example, “make dinner on day 3 smaller”."], []
        return propose_portion(ctx, where[0], where[1], -1 if intent["action"] == "portion_down" else 1), []
    asks_swap = re.search(r"\b(replace|swap|change|another|alternative|alternatives|instead|different|other)\b", t)
    if asks_swap and plan and (re.search(r"\b(this|that|it)\b", t) or re.search(r"\bday\s*[1-7]\b", t) or any(w in SLOT_WORDS for w in words(t))):
        where = locate(message, [] if re.search(r"\b(this|that|it)\b", t) or re.search(r"\bday", t) else phrase, state)
        if where and where[1]["recipe"]:
            return propose_replacement(ctx, where[0], where[1], indian_only=bool(re.search(r"\bindian\b", t)))
        return ["Which day? Say, for example, “replace dinner on day 2”, or pick a meal first with “Ask the Dietitian why” in My Diet Plan."], []
    return dish_answer(message, phrase, ctx)
