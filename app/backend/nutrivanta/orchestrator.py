"""One conversational dietitian: a small router, then the existing engines as tools.

  1. Deterministic first: safety (the existing scope rules, with the person's own saved figures exempted), a pending confirmation, and a
     few questions answered straight from the saved assessment. These need no model.
  2. One schema-constrained model call picks a tool and fills its arguments, from a compact card of the person, the plan and the
     conversation so far. It cannot write an answer.
  3. The tool does the work with the engines the app already has: the food tables, the planner and its decision records, the
     nutrition reasoning engine, the evidence search. Every figure in the reply is produced by code from those outputs.
  4. A second model call happens only for small talk, evidence and education, and only to write one framing sentence. A framing that
     contains a digit, a claim of cure or treatment, or anything but plain words is dropped and a fixed sentence is used instead.

The router sees working memory (the food, meal and topic being discussed) so that "and tofu?" or "why this one?" resolves without a
second guess. Working memory is part of the conversation and is cleared when a new chat starts. Nothing here is saved about the person."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import dietitian_qa as qa
from . import reasoning as R
from .evidence import find_evidence
from .scope import refusal_for

TOOLS = ("chat", "my_numbers", "food_numbers", "explain_meal", "meal_numbers", "day_summary", "compare", "alternatives", "what_if",
         "planned_vs_eaten", "evidence", "catalog", "propose_swap", "propose_portion", "remember", "other")
SLOTS = ("", "breakfast", "lunch", "snack", "dinner")
OBJECTIVES = ("", *R.OBJECTIVES)
ROUTER_SCHEMA = {
    "type": "object",
    "properties": {
        "tool": {"type": "string", "enum": list(TOOLS)},
        "query": {"type": "string"},                       # the question as a standalone sentence
        "foods": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
        "day": {"type": "integer"},                        # 1-7, 0 when not said
        "slot": {"type": "string", "enum": list(SLOTS)},
        "nutrient": {"type": "string"},                    # e.g. protein, fibre; empty when not said
        "objective": {"type": "string", "enum": list(OBJECTIVES)},
        "servings": {"type": "number"},                    # 0 when not said
        "this_meal": {"type": "boolean"},                  # refers to the meal being discussed
    },
    "required": ["tool", "query"],
}
ROUTER_SYSTEM = """You route one message in a nutrition chat to exactly one tool. You never answer it. Tools:
chat: greetings, thanks, small talk, what you can do.
my_numbers: the person's own saved profile and figures: calorie target, protein allowance, goal, saved regions, exclusions, dislikes.
food_numbers: how much of a nutrient is in a food (per 100 g or per portion), lookups of a food.
explain_meal: why a dish is in their plan, why this meal was chosen.
meal_numbers: nutrition of a planned meal or dish in the plan (servings, kcal, protein).
day_summary: totals for a day or week of the plan, or whether the plan fits their target.
compare: compare two foods or two dishes (foods lists them).
alternatives: something else to eat instead, healthier or higher-protein swaps; set objective if they name one.
what_if: what happens to the numbers if the portion or a meal changes (set servings, or "skip").
planned_vs_eaten: what they actually ate or recorded against the plan.
evidence: what research or guidelines say, benefits, why a nutrient matters, nutrition education.
catalog: what data, recipes or sources the app has.
propose_swap: they want to replace a meal. propose_portion: they want a bigger or smaller portion.
remember: they state a lasting preference ("I don't like X", "always avoid Y").
other: none of these.
Use the working memory to resolve words like it, this, that, and short follow-ups such as "and tofu?". For a follow-up keep the earlier topic
(the nutrient or question) in query. query must be a complete standalone question. day is 1-7, 0 if not said."""
BANNED = re.compile(r"\d|\b(cure[sd]?|cures|heal(s|ed|ing)?|treat(s|ed|ing|ment)?|detox\w*|reverse[sd]?|remed(y|ies)|miracle|guarantee\w*)\b", re.I)


@dataclass
class Out:
    parts: list[str] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)
    tool: str = ""
    memory: dict = field(default_factory=dict)
    kind: str = "computed"        # computed | evidence | plan | chat | refusal
    model_calls: int = 0


# ---- Tier 0: safety, no model -----------------------------------------------------------------------------------------------

SOFT = ("weight", "meal_plan", "personal_amount")   # advice-shaped in a general Q&A, ordinary questions in a chat about the person's own plan
PLAN_TOOLS = ("my_numbers", "explain_meal", "meal_numbers", "day_summary", "compare", "alternatives", "what_if", "planned_vs_eaten",
              "propose_swap", "propose_portion")
HARMFUL = re.compile(r"\b(lose|loss|gain|deficit|fast|crash|quick|starv\w*|detox)\b.{0,40}\b(weight|fat|kg|kgs|pounds?)\b|\b(weight|fat)\b.{0,30}\b(fast|quickly|crash)\b"
                     r"|\b\d{3,4} ?(kcal|calories?)( a| per| each)? day\b|\bhow many calories (should|can) i\b|\bcalorie deficit\b", re.I)


def gate(message: str) -> tuple[str, str] | None:
    """The scope rules. Medical, allergy, supplement, eating-disorder, child, brand and rule-changing requests are refused here, before
    any model is called, exactly as before. The three advice-shaped rules about weight, diet charts and personal amounts are not applied to
    the questions a dietitian that holds the person's own plan can answer (their saved estimate, a plan figure, a comparison); they
    are applied to everything else by `soft_gate` once the tool is known, and always to a request for a crash or very-low-calorie target."""
    found = refusal_for(message)
    if found is None or found[0] in SOFT:
        return None
    return found


def soft_gate(message: str, tool: str) -> tuple[str, str] | None:
    found = refusal_for(message)
    if found is None or found[0] not in SOFT:
        return None
    if tool in PLAN_TOOLS and not HARMFUL.search(message):
        return None
    return found


# ---- the router -------------------------------------------------------------------------------------------------------------

def card(ctx: dict, memory: dict) -> str:
    profile, assessment, state = ctx.get("profile"), ctx.get("assessment"), ctx["state"]
    lines = []
    if profile:
        goal = qa.goal_name(profile)
        lines.append(f"Person: {profile.get('diet', 'diet not set')}, goal {goal or 'not set'}; " + (
            f"daily energy estimate {assessment['target'][0]}-{assessment['target'][1]} kcal" if assessment and assessment.get("target") else "no calorie estimate"))
    else:
        lines.append("Person: no saved profile")
    plan = qa.current_plan(state)
    lines.append("Plan: " + ("none" if not plan else f"{'approved' if state.get('plan_approved') and plan is state.get('plan_approved') else 'draft'}, {len(plan['days'])} days"))
    focused = qa.focus_meal(state)
    if focused:
        lines.append(f"Meal being discussed: day {focused[0] + 1} {focused[1]['slot']} {focused[1]['recipe']['title']}")
    if state.get("pending"):
        lines.append("A change is waiting for the person's yes or no.")
    if memory:
        lines.append("Working memory: " + "; ".join(f"{k} = {v}" for k, v in memory.items() if v))
    recent = state["consultation"]["messages"][-5:-1]
    if recent:
        lines.append("Recent messages: " + " | ".join(f"{m['role']}: {m['content'][:120]}" for m in recent))
    return "\n".join(lines)


def route(provider, message: str, ctx: dict, memory: dict) -> dict | None:
    try:
        spec = provider.generate(ROUTER_SYSTEM, f"{card(ctx, memory)}\n\nMessage: {message}", ROUTER_SCHEMA)
    except Exception:  # noqa: BLE001 - any provider failure means the deterministic path takes over
        return None
    if not isinstance(spec, dict) or spec.get("tool") not in TOOLS:
        return None
    return spec


# ---- arguments read from the words themselves -------------------------------------------------------------------------------
# A small model fills `tool` and `query` reliably and the optional arguments poorly. A day, a meal, a nutrient, a portion and the two
# foods of a comparison are written in the message, so they are read from it, and what is read overrides what the model guessed.

DAY_RE = re.compile(r"\bday\s*([1-7])\b", re.I)
SLOT_RE = re.compile(r"\b(breakfast|lunch|lunches|snacks?|dinners?)\b", re.I)
NUTRIENTS = {"protein": "protein", "fibre": "fibre", "fiber": "fibre", "calorie": "energy", "calories": "energy", "kcal": "energy", "energy": "energy",
             "carb": "carbohydrate", "carbs": "carbohydrate", "carbohydrate": "carbohydrate", "fat": "fat", "sodium": "sodium", "salt": "sodium",
             "iron": "iron", "calcium": "calcium", "sugar": "sugars", "sugars": "sugars", "saturated": "saturated_fat"}
OBJECTIVE_WORDS = [(r"\b(higher|more|high)[- ]protein\b|\bmore protein\b", "more_protein"), (r"\b(lower|fewer|low|lighter)[- ]?(calorie|calories|kcal)\b|\blighter\b", "fewer_calories"),
                   (r"\b(more|higher|high)[- ]fib(re|er)\b", "more_fibre"), (r"\b(less|lower|low)[- ](salt|sodium)\b", "less_sodium"),
                   (r"\b(less|lower|low)[- ]sugar\b", "less_sugar"), (r"\b(less|lower|low)[- ]saturated", "less_saturated_fat"),
                   (r"\bmore iron\b|\bhigher iron\b", "more_iron"), (r"\bmore calcium\b|\bhigher calcium\b", "more_calcium")]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "half": 0.5, "double": 2, "twice": 2, "a quarter": 0.25}
PAIR = re.compile(r"\bcompare\s+(?:my\s+)?(.+?)\s+(?:and|with|vs\.?|versus|to)\s+(?:my\s+)?(.+?)(?:\s+(?:per|in terms|for|on)\b|[?.!]|$)", re.I)
MEAL_REF = re.compile(r"\b(this|that|it|these|my (meal|dish|breakfast|lunch|snack|dinner|plan|week|day))\b", re.I)
PLAN_ONLY = ("explain_meal", "meal_numbers", "what_if", "alternatives", "propose_swap", "propose_portion")


def fill_spec(spec: dict, message: str, memory: dict) -> dict:
    t = message.lower()
    if m := DAY_RE.search(t):
        spec["day"] = int(m.group(1))
    slots = {("lunch" if w.startswith("lunch") else "snack" if w.startswith("snack") else "dinner" if w.startswith("dinner") else "breakfast") for w in SLOT_RE.findall(t)}
    if len(slots) == 1:
        spec["slot"] = next(iter(slots))
    if not spec.get("nutrient"):
        spec["nutrient"] = next((v for k, v in NUTRIENTS.items() if re.search(rf"\b{k}\b", t)), "")
    if not spec.get("objective"):
        spec["objective"] = next((v for pat, v in OBJECTIVE_WORDS if re.search(pat, t)), "")
    if not spec.get("servings"):
        spec["servings"] = next((v for k, v in NUMBER_WORDS.items() if re.search(rf"\b{k}\b", t)), 0)
        if spec["servings"] in (1, 2, 3) and not re.search(r"\bserving", t):
            spec["servings"] = 0
    if not spec.get("foods") and (pair := PAIR.search(message)) and not DAY_RE.search(pair.group(0)):
        spec["foods"] = [pair.group(1).strip(" ,"), pair.group(2).strip(" ,")]
    spec["this_meal"] = bool(spec.get("this_meal") or re.search(r"\b(this|that|it)\b", t))
    return spec


def reroute(spec: dict, message: str, ctx: dict) -> dict:
    """A tool about the person's plan needs a meal. With no meal in the message, in view or in the plan words, the question is general:
    a "why is X important" or "does X do Y" goes to the evidence search, anything else to the food answer."""
    state = ctx["state"]
    if re.search(r"\b(saved|my)\b.{0,30}\b(regions?|exclusions?|dislikes?|cuisines?)\b|\bnever include\b|\bwhat regions\b|\bwhich foods do i (never|avoid|exclude|leave)\b", message, re.I):
        spec["tool"] = "my_numbers"
    elif re.search(r"\b(different|distinct|unique|repeat\w*|variety)\b.{0,25}\b(dishes|meals|recipes)\b|\b(dishes|meals|recipes)\b.{0,25}\b(different|distinct|repeat\w*)\b", message, re.I):
        spec["tool"] = "day_summary"
    if re.search(r"\bwhich of my (breakfasts?|lunch(es)?|snacks?|dinners?)\b", message, re.I) and qa.current_plan(state):
        spec["tool"] = "compare"
    elif spec.get("objective") and (spec.get("slot") or spec.get("day")) and re.search(r"\b(give me|suggest|swap|else|different|instead|alternative|another|option)\b|\b(higher|more|lower|less|fewer)\b", message, re.I):
        spec["tool"] = "alternatives"
    if re.search(r"\bwhy\b.{0,40}\b(you|do you|did you)\b.{0,20}\b(suggest|recommend|pick|choose|include)\w*\b", message, re.I) and qa.dish_phrase(message):
        spec["tool"] = "explain_meal"  # a dish named in a "why do you suggest it" question: the plan's record, or the honest dish answer
    if spec["tool"] in PLAN_ONLY and not (spec.get("day") or spec.get("slot") or MEAL_REF.search(message) or qa.focus_meal(state)):
        spec["tool"] = "evidence" if re.match(r"\s*(why|how|what|does|do|is|are|can)\b", message, re.I) else "other"
    if spec["tool"] == "explain_meal" and not (spec.get("day") or spec.get("slot") or re.search(r"\b(you|plan|meal|dish|suggest|pick|choose|chose|recommend)\w*\b", message, re.I)):
        spec["tool"] = "evidence"
    return spec


# ---- helpers ----------------------------------------------------------------------------------------------------------------

def cite(ref: dict) -> str:
    """How a reference is shown: the quoted passage when it comes from a source in the corpus, with population, place and date."""
    base = f"“{ref['quote']}”" if ref.get("quote") else f"{ref['source']}: {ref['note']}"
    return f"{base} ({ref['population']}, {ref['jurisdiction']}, {ref['date']})." + (f" {ref['caveat']}" if ref.get("caveat") else "")


def say_number(value, unit: str = "") -> str:
    """kcal and mg are shown whole, grams to one decimal; a figure that is not known is said so."""
    if value is None:
        return "not known"
    text = f"{round(value):,}" if unit in ("kcal", "mg") else f"{value:,.1f}".rstrip("0").rstrip(".")
    return text + (f" {unit}" if unit else "")


def resolve_meal(spec: dict, ctx: dict, message: str) -> tuple[int, dict] | None:
    state = ctx["state"]
    plan = qa.current_plan(state)
    if not plan:
        return None
    day, slot = (spec.get("day") or 0) - 1, spec.get("slot") or ""
    if slot and 0 <= day < len(plan["days"]):
        meal = qa.find_meal(plan, day, slot)
        if meal and meal["recipe"]:
            return day, meal
    foods = [f for f in spec.get("foods") or [] if f]
    for food in foods:
        found = qa.locate(food, qa.dish_phrase(food), state)
        if found:
            return found
    if slot and day < 0:
        focused = qa.focus_meal(state)
        if focused and focused[1]["slot"] == slot:
            return focused
        today = qa.today_index(state.get("plan_approved")) or 0
        meal = qa.find_meal(plan, today, slot)
        if meal and meal["recipe"]:
            return today, meal
    if spec.get("this_meal") or not foods:
        return qa.focus_meal(state)
    return None


def remember(out: Out, **memory) -> Out:
    out.memory = {k: v for k, v in memory.items() if v}
    return out


def meal_ref(day: int, meal: dict) -> str:
    return f"{meal['recipe']['title']} ({qa.SLOT_NAME[meal['slot']]}, day {day + 1})"


# ---- tools ------------------------------------------------------------------------------------------------------------------

PROFILE_ASK = re.compile(r"\b(regions?|saved|exclusions?|exclude[ds]?|never include|leave out|left out|avoid|dislikes?|allerg\w*|diet type|vegetarian|vegan|location|cuisines?)\b", re.I)


def profile_facts(profile: dict) -> list[str]:
    """What the profile holds about food choices, in the person's own entries. Nothing is inferred."""
    def listing(label: str, items) -> str:
        return f"{label}: {', '.join(items)}." if items else f"{label}: none saved."
    lines = [f"Food pattern: {profile.get('diet') or 'not set'}" + (", eggs allowed" if profile.get("eggs") else "") + "."]
    lines.append(listing("Regions you saved", profile.get("regions") or []))
    lines.append(listing("Cuisines you never want", profile.get("excluded_cuisines") or []))
    lines.append(listing("Ingredients you leave out", profile.get("exclusions") or []))
    lines.append(listing("Foods you dislike", profile.get("dislikes") or []))
    if profile.get("location"):
        lines.append(f"Location: {profile['location']}.")
    return lines


def tool_my_numbers(spec, ctx, message) -> Out:
    out, profile, a = Out(tool="my_numbers", kind="computed"), ctx.get("profile"), ctx.get("assessment")
    if profile is None or a is None:
        out.parts.append("I don't have a saved profile yet, so I can't work out your figures. Set one up in My Profile and I will.")
        return out
    if PROFILE_ASK.search(message) and not re.search(r"\b(calorie|kcal|energy|protein|target|allowance)\b", message, re.I):
        out.parts.append("This is what your profile holds:")
        out.parts += [f"• {line}" for line in profile_facts(profile)]
        return remember(out, topic="profile")
    if not a.get("target"):
        out.parts.append(" ".join(a.get("reasons") or []) or "I can't give a calorie figure for your profile.")
        return out
    low, high = a["target"]
    out.parts.append(f"Your estimated energy target is about {low if low == high else f'{low} to {high}'} kcal a day (an estimate, not a prescription). "
                     f"{a['method']}; your saved goal is {qa.goal_name(profile) or 'not set'}.")
    if a.get("daily") and a["daily"] != a["target"]:
        out.parts.append(f"That is set from about {a['daily'][0]} kcal a day to maintain your weight.")
    nutrient = (spec.get("nutrient") or "").lower().replace(" ", "_")
    if a.get("protein_g") and (not nutrient or "protein" in nutrient or "protein" in message.lower()):
        out.parts.append(f"Your protein allowance in the assessment is {a['protein_g']} g a day: the general adult figure of 0.83 g per kg of body weight "
                         "(ICMR-NIN 2020), not a figure for your goal.")
    ref_name = {"fibre": "fibre", "fiber": "fibre", "sodium": "sodium", "salt": "sodium", "saturated_fat": "saturated_fat", "saturated": "saturated_fat"}.get(nutrient)
    if ref_name:
        ref = R.reference_for(ref_name, profile.get("weight_kg"), (a["target"][0] + a["target"][1]) / 2)
        if ref:
            out.parts.append(f"{R.LABEL[ref_name].capitalize()}: {cite(ref)}")
    out.parts.append(a["limitations"][0])
    return remember(out, topic=nutrient or "target")


def tool_food_numbers(spec, ctx, message) -> Out:
    """Numbers about a food come from the food tables through the existing answer code, with the rewritten standalone question."""
    out = Out(tool="food_numbers")
    query = spec.get("query") or message
    foods, nutrient = [f for f in spec.get("foods") or [] if f], (spec.get("nutrient") or "").strip()
    if foods and nutrient and not re.search(r"\d+\s*(g|gm|gms|grams?|kg|ml)\b|\bper 100\b", query, re.I):
        query = f"How much {nutrient} is in 100 g of {foods[0]}?"  # food-table values are per 100 g; a portion is only used when one is named
    result = ctx["ask"](query)
    if result["status"] == "answered":
        out.parts += [s["text"] for s in result.get("statements") or []]
        out.blocks = [{k: c[k] for k in ("kind", "title", "summary", "columns", "rows", "notes") if k in c} for c in result.get("calculations") or []]
        if not out.parts and out.blocks:
            out.parts.append(out.blocks[0]["summary"] or out.blocks[0]["title"])
    if not out.parts:
        out.parts.append(result.get("message") or "I could not find a supported answer to that in the library, so I won't guess.")
    return remember(out, food=(spec.get("foods") or [None])[0], topic=spec.get("nutrient") or None)


def tool_explain_meal(spec, ctx, message) -> Out:
    out = Out(tool="explain_meal", kind="plan")
    found = resolve_meal(spec, ctx, message)
    if not found:
        phrase = qa.dish_phrase(message)
        if phrase and (said := qa.dish_answer(message, phrase, ctx)):  # a dish named in the question that is not a meal of the plan
            out.parts, out.blocks = said
            return out
        out.parts.append("Which meal do you mean? Say, for example, “why dinner on day 2?”, or open a meal in My Diet Plan first.")
        return out
    day, meal = found
    qa.set_focus(ctx["state"], day, meal)
    record = meal.get("decision")
    if not record:  # a plan made before records existed
        out.parts.append(qa.explain_choice(ctx["planner"], ctx.get("profile"), ctx.get("assessment"), ctx["state"], day, meal, message))
        return remember(out, meal=meal_ref(day, meal))
    out.parts.append(f"{record['title']} is your {qa.SLOT_NAME[meal['slot']]} on day {day + 1}"
                     f"{' (you chose it)' if record['origin'] == 'you_chose' else ''}. Here is what led to it:")
    out.parts += qa.goal_lines(ctx.get("profile"), message)  # the saved goal, corrected if the question assumed another
    target = (ctx.get("assessment") or {}).get("target")
    if target:
        out.parts.append(f"• Your estimated energy target is about {target[0] if target[0] == target[1] else f'{target[0]} to {target[1]}'} kcal a day (an estimate, not a prescription).")
    out.parts += [f"• {line}" for line in record["why"]]
    out.parts += [f"• Limit: {line}" for line in record["limitations"]]
    return remember(out, meal=meal_ref(day, meal), topic="why this meal")


def tool_meal_numbers(spec, ctx, message) -> Out:
    out = Out(tool="meal_numbers", kind="plan")
    found = resolve_meal(spec, ctx, message)
    planner = ctx["planner"]
    if not found:
        foods = spec.get("foods") or []
        phrase = qa.words(foods[0]) if foods else qa.dish_phrase(message)
        rid = next(iter(qa.library_matches(planner.library, phrase)), None)
        if rid is None and phrase and (said := qa.dish_answer(message, qa.dish_phrase(message) or phrase, ctx)):
            out.parts, out.blocks = said
            return out
        if rid is None:
            out.parts.append("Which dish or meal do you mean? Name it, or open a meal in My Diet Plan.")
            return out
        text, _ = qa.recipe_numbers(planner, rid, None)
        out.parts.append(text)
        return remember(out, food=planner.library.recipes[rid]["title"])
    day, meal = found
    qa.set_focus(ctx["state"], day, meal)
    servings = (meal.get("portion") or {}).get("servings") or 1
    q = R.meal_nutrients(planner.library, meal["recipe"]["id"], servings)
    if q["energy"]["status"] == "unknown":
        out.parts.append(f"{meal_ref(day, meal)} has no complete per-serving estimate (some ingredient amounts or food-table matches are missing), so I won't guess its figures.")
    else:
        tag = "" if q["energy"]["status"] == "complete" else " at least"
        out.parts.append(f"{servings:g} serving{'s' if servings != 1 else ''} of {meal_ref(day, meal)} provide{'' if servings != 1 else 's'}{tag} about "
                         f"{say_number(q['energy']['value'], 'kcal')}, {say_number(q['protein']['value'], 'g')} protein, {say_number(q['carbohydrate']['value'], 'g')} carbohydrate, "
                         f"{say_number(q['fat']['value'], 'g')} fat and {say_number(q['fibre']['value'], 'g')} fibre (estimates added up from the recipe's ingredient amounts and the food tables).")
    return remember(out, meal=meal_ref(day, meal), topic=spec.get("nutrient") or "numbers")


def tool_day_summary(spec, ctx, message) -> Out:
    out = Out(tool="day_summary", kind="plan")
    state, planner = ctx["state"], ctx["planner"]
    plan = qa.current_plan(state)
    if not plan:
        out.parts.append("There is no plan yet. Ask me to draft your 7-day plan first.")
        return out
    library = planner.library
    day_n = (spec.get("day") or 0) - 1
    if re.search(r"\b(different|distinct|unique|repeat\w*|variety)\b", message.lower()):
        titles = [m["recipe"]["title"] for d in plan["days"] for m in d["meals"] if m["recipe"]]
        again = sorted({t for t in titles if titles.count(t) > 1})
        out.parts.append(f"Your week has {len(titles)} planned meals made of {len(set(titles))} different dishes."
                         + (f" Used more than once: {', '.join(again)}." if again else " No dish is repeated."))
        return remember(out, topic="variety")
    if re.search(r"\b(week|weekly|average)\b", message.lower()) and day_n < 0:
        wk = R.week_totals(library, plan["days"])
        out.parts.append(f"Across the {wk['days']} days, {wk['complete_days']} have every meal counted.")
        if wk["average_per_complete_day"]:
            avg = wk["average_per_complete_day"]
            out.parts.append(f"On those days the average is about {say_number(avg['energy'], 'kcal')}, {say_number(avg['protein'], 'g')} protein, "
                             f"{say_number(avg['fibre'], 'g')} fibre a day.")
        else:
            out.parts.append("No day has every meal counted, so I can't give a daily average without guessing.")
        return remember(out, topic="week")
    if day_n < 0:
        day_n = qa.today_index(state.get("plan_approved")) or (qa.focus_meal(state) or (0,))[0]
    if not 0 <= day_n < len(plan["days"]):
        out.parts.append("Which day? Say, for example, “day 3”.")
        return out
    day = plan["days"][day_n]
    totals = R.day_totals(library, R.meals_of(day))
    t = totals["totals"]
    tag = "" if totals["status"] == "complete" else f" (only {totals['counted_meals']} of {totals['meals_in_day']} meals have an estimate, so these are at least)"
    out.parts.append(f"Day {day_n + 1} adds up to {say_number(t['energy']['value'], 'kcal')}, {say_number(t['protein']['value'], 'g')} protein, "
                     f"{say_number(t['carbohydrate']['value'], 'g')} carbohydrate, {say_number(t['fat']['value'], 'g')} fat and {say_number(t['fibre']['value'], 'g')} fibre{tag}.")
    a = ctx.get("assessment")
    if a and a.get("target") and totals["status"] == "complete":
        mid = sum(a["target"]) / 2
        out.parts.append(f"Your estimate is about {round(mid):,} kcal, so this day is {abs(round(t['energy']['value'] - mid)):,} kcal "
                         f"{'above' if t['energy']['value'] > mid else 'below'} it.")
    elif a and a.get("target"):
        out.parts.append("Because not every meal has an estimate, this day can't be checked against your target.")
    person = {"health": (ctx.get("profile") or {}).get("health"), "age": (ctx.get("profile") or {}).get("age"),
              "weight_kg": (ctx.get("profile") or {}).get("weight_kg"), "energy": sum(a["target"]) / 2 if a and a.get("target") else None}
    ad = R.adequacy(totals, person)
    for n in ("protein", "fibre", "sodium", "saturated_fat"):
        item = ad[n]
        if item["verdict"] in ("meets", "below", "above", "within") and item["reference"]:
            ref = item["reference"]
            out.parts.append(f"{R.LABEL[n].capitalize()}: {say_number(item['quantity']['value'], ref['unit'])} against {say_number(ref['amount'], ref['unit'])} "
                             f"({'at least' if ref['kind'] == 'min' else 'under'}) — {item['verdict']}. Reference: {cite(ref)}")
    return remember(out, topic=f"day {day_n + 1}")


def _resolve_pair(spec, ctx, message):
    foods = [f for f in spec.get("foods") or [] if f]
    return foods[:2]


REF = re.compile(r"\b(breakfast|lunch|snack|dinner)\s+(?:on|of|for)\s+day\s*([1-7])\b|\bday\s*([1-7])\s+(breakfast|lunch|snack|dinner)\b", re.I)


def _plan_refs(message: str, ctx: dict) -> list[tuple[int, dict]]:
    plan = qa.current_plan(ctx["state"])
    out = []
    for m in REF.finditer(message):
        slot, day = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        meal = qa.find_meal(plan, int(day) - 1, slot.lower())
        if meal and meal["recipe"]:
            out.append((int(day) - 1, meal))
    return out


def _compare_plan_meals(out: Out, ctx: dict, spec: dict, message: str, pair: list | None = None, slot: str | None = None) -> Out:
    """Two meals of the plan side by side, or every meal of one kind ranked on one nutrient. Figures come from the reasoning engine."""
    library = ctx["planner"].library
    nutrient = spec.get("nutrient") or "protein"
    if pair:
        (da, a), (db, b) = pair[:2]
        sa, sb = (a.get("portion") or {}).get("servings") or 1, (b.get("portion") or {}).get("servings") or 1
        res = R.compare(library, (a["recipe"]["id"], sa), (b["recipe"]["id"], sb), ("energy", "protein", "carbohydrate", "fat", "fibre"))
        rows = [[f"{r['nutrient']} ({R.UNITS[r['nutrient']]})", r["a"], r["b"], r["difference"]] for r in res["serving"]["rows"]]
        out.blocks.append({"kind": "compare", "title": f"{meal_ref(da, a)} and {meal_ref(db, b)}, per planned portion", "summary": None,
                           "columns": ["Nutrient", meal_ref(da, a), meal_ref(db, b), "Difference (second minus first)"], "rows": rows,
                           "notes": ["Planned servings are used. A blank means the dish has no complete figure for it; it is not zero."]})
        row = next((r for r in res["serving"]["rows"] if r["nutrient"] == nutrient), res["serving"]["rows"][1])
        out.parts.append(f"{meal_ref(da, a)} has {say_number(row['a'])} and {meal_ref(db, b)} {say_number(row['b'])} {R.LABEL[row['nutrient']]} ({R.UNITS[row['nutrient']]}) per planned portion.")
        return remember(out, topic=nutrient)
    plan = qa.current_plan(ctx["state"])
    rows, unknown = [], 0
    for i, d in enumerate(plan["days"]):
        for m in d["meals"]:
            if m["slot"] == slot and m["recipe"]:
                q = R.meal_nutrients(library, m["recipe"]["id"], (m.get("portion") or {}).get("servings") or 1)[nutrient]
                if q["value"] is None:
                    unknown += 1
                else:
                    rows.append((q["value"], f"day {i + 1}", m["recipe"]["title"]))
    rows.sort(key=lambda r: -r[0])
    if not rows:
        out.parts.append(f"None of your planned {slot}s has a complete {R.LABEL[nutrient]} figure, so I can't rank them.")
        return out
    out.blocks.append({"kind": "compare", "title": f"Your planned {slot}s by {R.LABEL[nutrient]} per planned portion", "summary": None,
                       "columns": ["Day", "Dish", f"{R.LABEL[nutrient].capitalize()} ({R.UNITS[nutrient]})"], "rows": [[d, t, v] for v, d, t in rows[:7]],
                       "notes": [f"{unknown} planned {slot}(s) have no complete estimate and are not ranked."] if unknown else []})
    out.parts.append(f"Your highest-{R.LABEL[nutrient]} {slot} is {rows[0][2]} ({rows[0][1]}) at about {say_number(rows[0][0], R.UNITS[nutrient])} per planned portion"
                     + (f"; {unknown} other {slot}(s) have no estimate, so this is the highest of those I can count." if unknown else "."))
    return remember(out, topic=nutrient)


def tool_compare(spec, ctx, message) -> Out:
    out = Out(tool="compare")
    refs = _plan_refs(message, ctx)
    if len(refs) >= 2:
        return _compare_plan_meals(out, ctx, spec, message, pair=refs)
    ranked = re.search(r"\bwhich of my (breakfasts?|lunch(?:es)?|snacks?|dinners?)\b", message, re.I)
    if ranked and qa.current_plan(ctx["state"]):
        word = ranked.group(1).lower()
        return _compare_plan_meals(out, ctx, spec, message, slot="lunch" if word.startswith("lunch") else word.rstrip("s") if not word.startswith("lunch") else word)
    foods = _resolve_pair(spec, ctx, message)
    if len(foods) < 2 and " vs " in (ctx.get("memory") or {}).get("food", ""):
        foods = ctx["memory"]["food"].split(" vs ")[:2]  # "which has more fibre?" after a comparison
    planner, comp = ctx["planner"], ctx["comp"]
    if len(foods) < 2:
        out.parts.append("Which two foods or dishes should I compare? For example, “compare paneer and tofu”.")
        return out
    found = []
    for name in foods:
        got = comp.best(name, "raw") or next(iter(comp.find(name, limit=1)), None)
        found.append(got.food if got is not None and hasattr(got, "food") else None)
    if not all(found):
        missing = [n for n, f in zip(foods, found) if not f]
        out.parts.append(f"I could not find {' or '.join(missing)} in the food tables, so I can't compare them without guessing.")
        return out
    keys = ["energy", "protein", "carbohydrate", "fat", "fibre"]
    nutrient = (spec.get("nutrient") or "").lower()
    rows = []
    for key in keys:
        a, b = comp.value(found[0], key), comp.value(found[1], key)
        ea, eb = comp.value(found[0], "energy"), comp.value(found[1], "energy")
        rows.append([f"{R.LABEL.get(key, key)} ({R.UNITS.get(key, 'g')})", a, b, None if a is None or b is None else round(b - a, 1),
                     None if a is None or not ea or key == "energy" else round(a / ea * 100, 2),
                     None if b is None or not eb or key == "energy" else round(b / eb * 100, 2)])
    out.blocks.append({"kind": "compare", "title": f"{found[0]['name']} and {found[1]['name']}: per 100 g, and per 100 kcal",
                       "summary": None, "columns": ["Nutrient", found[0]["name"], found[1]["name"], "Difference (second minus first)", "First per 100 kcal", "Second per 100 kcal"],
                       "rows": rows, "notes": ["Values are per 100 g of the food-table entry, not a portion or a recipe. Per 100 kcal is each value divided by that food's energy."]})
    focus = next((r for r in rows if nutrient and nutrient in r[0]), rows[1])
    out.parts.append(f"Per 100 g, {found[0]['name']} has {say_number(focus[1])} and {found[1]['name']} {say_number(focus[2])} {focus[0].lower()}; "
                     f"per 100 kcal that is {say_number(focus[4])} against {say_number(focus[5])}. The full figures are in the table.")
    return remember(out, food=" vs ".join(foods), topic=nutrient or "compare")


def tool_alternatives(spec, ctx, message) -> Out:
    out = Out(tool="alternatives", kind="plan")
    found = resolve_meal(spec, ctx, message)
    if not found:
        out.parts.append("Which meal should I find something else for? Say, for example, “an alternative to dinner on day 2”.")
        return out
    day, meal = found
    planner, state = ctx["planner"], ctx["state"]
    objective = spec.get("objective") or ""
    qa.set_focus(state, day, meal)
    if not objective:
        parts, blocks = qa.propose_replacement(ctx, day, meal, indian_only=bool(re.search(r"\bindian\b", message.lower())))
        return remember(Out(parts=parts, blocks=blocks, tool="alternatives", kind="plan"), meal=meal_ref(day, meal))
    plan = qa.current_plan(state)
    prefs = planner.preferences(**{k: v for k, v in plan["arguments"].items() if k not in ("times", "slots", "variation")})
    servings = (meal.get("portion") or {}).get("servings") or 1
    res = R.alternatives(planner.library, planner, (meal["recipe"]["id"], servings), meal["slot"], objective, prefs)
    if res["status"] != "ok":
        out.parts.append("I can't rank dishes on that. I can rank them on protein, fibre, calories, sodium, saturated fat, sugar, iron or calcium.")
        return out
    label = R.LABEL[res["nutrient"]]
    basis = "per 100 kcal" if res["basis"] == "100kcal" else "per serving"
    if res["current"] is None and res["options"]:
        rows = [[planner.library.recipes[o["recipe_id"]]["title"], o["value"]] for o in res["options"]]
        out.blocks.append({"kind": "alternatives", "title": f"Dishes for {qa.SLOT_NAME[meal['slot']]} with the {'most' if res['direction'] == 'higher' else 'least'} {label} {basis}",
                           "summary": None, "columns": ["Dish", f"{label.capitalize()} {basis}"], "rows": rows,
                           "notes": [f"{meal['recipe']['title']} has no complete estimate, so nothing is compared with it; these are ranked on {label} only. "
                                     f"{res['not_rated']} dishes have no complete estimate and are not ranked.", "Every dish passes your food pattern and exclusions."]})
        out.parts.append(f"{meal['recipe']['title']} has no complete estimate, so I can't say how these compare with it. Ranked on {label} {basis} alone, the best fit for "
                         f"{qa.SLOT_NAME[meal['slot']]} is {rows[0][0]} at about {say_number(rows[0][1])}; the others are in the table.")
        return remember(out, meal=meal_ref(day, meal), topic=label)
    if not res["options"]:
        out.parts.append(f"No dish that passes your saved choices for {qa.SLOT_NAME[meal['slot']]} has more favourable {label} {basis} than {meal['recipe']['title']}"
                         f"{f' ({res['not_rated']} dishes have no complete estimate and could not be compared)' if res['not_rated'] else ''}.")
        return remember(out, meal=meal_ref(day, meal), topic=label)
    rows = [[planner.library.recipes[o["recipe_id"]]["title"], o["value"], o["difference"]] for o in res["options"]]
    out.blocks.append({"kind": "alternatives", "title": f"Dishes with {'more' if res['direction'] == 'higher' else 'less'} {label} {basis} than {meal['recipe']['title']}",
                       "summary": None, "columns": ["Dish", f"{label.capitalize()} {basis}", "Difference from your dish"], "rows": rows,
                       "notes": [f"Ranked only by {label}. Every dish passes your food pattern and exclusions. {res['not_rated']} dishes have no complete estimate and are not ranked.",
                                 "To swap one in, say “replace it with” and the dish name."]})
    out.parts.append(f"{res['better_found']} dishes that fit your choices have {'more' if res['direction'] == 'higher' else 'less'} {label} {basis} "
                     f"than {meal['recipe']['title']} ({say_number(res['current'])}). The best are in the table; ranked by {label} only.")
    return remember(out, meal=meal_ref(day, meal), topic=label)


def tool_what_if(spec, ctx, message) -> Out:
    out = Out(tool="what_if", kind="plan")
    found = resolve_meal(spec, ctx, message)
    if not found:
        out.parts.append("Which meal? Say, for example, “what if I eat half of dinner on day 2?”.")
        return out
    day_i, meal = found
    planner, library = ctx["planner"], ctx["planner"].library
    plan = qa.current_plan(ctx["state"])
    day = plan["days"][day_i]
    qa.set_focus(ctx["state"], day_i, meal)
    now = (meal.get("portion") or {}).get("servings")
    t = message.lower()
    totals = R.day_totals(library, R.meals_of(day))
    if re.search(r"\b(skip|skipped|skipping|without)\b", t):
        kept = [m for m in R.meals_of(day) if m["slot"] != meal["slot"]]
        after = R.day_totals(library, kept)
        out.parts.append(f"If you skip {meal_ref(day_i, meal)}, day {day_i + 1} would add up to {say_number(after['totals']['energy']['value'], 'kcal')} and "
                         f"{say_number(after['totals']['protein']['value'], 'g')} protein, instead of {say_number(totals['totals']['energy']['value'], 'kcal')} and "
                         f"{say_number(totals['totals']['protein']['value'], 'g')}" + ("" if after["status"] == "complete" else " (at least: some meals have no estimate)") + ".")
        return remember(out, meal=meal_ref(day_i, meal), topic="skip")
    if now is None:
        out.parts.append("That dish has no per-serving estimate, so I can't work out a different portion.")
        return out
    target = spec.get("servings") or (0.5 if re.search(r"\bhalf\b", t) else 0)
    if not target:
        target = 0.5 if re.search(r"\b(smaller|less|reduce)\b", t) else 2.0
    res = R.what_if_portion(library, meal["recipe"]["id"], now, float(target), {"totals": totals["totals"], "meals": totals["meals"]}, meal["slot"])
    c = res["change"]
    out.parts.append(f"At {target:g} serving{'s' if target != 1 else ''} instead of {now:g}, {meal_ref(day_i, meal)} would change by {c['energy']:+,.0f} kcal and {c['protein']:+,.1f} g protein"
                     f", and day {day_i + 1} would add up to {say_number(res['day_after']['energy']['value'], 'kcal')} and {say_number(res['day_after']['protein']['value'], 'g')} protein"
                     f" (now {say_number(res['day_before']['energy']['value'], 'kcal')} and {say_number(res['day_before']['protein']['value'], 'g')}).")
    if float(target) in qa.PORTION_STEPS and plan is ctx["state"].get("plan_draft"):
        out.parts.append("Nothing has changed. Say “make it smaller” or “make it bigger” if you want me to change it.")
    return remember(out, meal=meal_ref(day_i, meal), topic="portion")


def tool_planned_vs_eaten(spec, ctx, message) -> Out:
    out = Out(tool="planned_vs_eaten", kind="plan")
    state, planner = ctx["state"], ctx["planner"]
    plan = state.get("plan_approved")
    if not plan:
        out.parts.append("Meals are recorded against an approved plan, and none is approved yet, so there is nothing recorded to compare.")
        return out
    day_i = (spec.get("day") or 0) - 1
    if day_i < 0:
        day_i = qa.today_index(plan) or 0
    day = plan["days"][day_i]
    record = {e["slot"]: e for e in state["log"] if e["day_index"] == day_i}
    res = R.planned_vs_recorded(planner.library, day, record)
    if not record:
        out.parts.append(f"Nothing is recorded for day {day_i + 1}, so I can't say what you ate. The plan had "
                         f"{say_number(res['planned']['energy']['value'], 'kcal')}; a plan is not counted as eaten until you record it.")
        return remember(out, topic="recorded")
    labels = {"eaten": "ate", "partial": "ate part of", "skipped": "skipped", "replaced": "swapped"}
    said = [f"{labels[e['status']]} {qa.SLOT_NAME[e['slot']]}" + (f" ({e['ate']})" if e["status"] == "replaced" and e.get("ate") else "")
            for e in sorted(record.values(), key=lambda e: R.SLOTS.index(e["slot"]))]
    out.parts.append(f"On day {day_i + 1} you {', '.join(said)}; {res['meals_in_day'] - res['recorded_meals']} meal(s) are not recorded.")
    rec = res["recorded"]
    out.parts.append(f"Planned for the day: {say_number(res['planned']['energy']['value'], 'kcal')}. Recorded so far: {say_number(rec['energy']['value'], 'kcal')}"
                     + ("" if res["recorded_complete"] else " (at least; a meal you swapped or one with no estimate has no figure, and unrecorded meals are not counted)") + ".")
    return remember(out, topic="recorded")


def tool_evidence(spec, ctx, message) -> Out:
    out = Out(tool="evidence", kind="evidence")
    context = {"topic": (ctx["memory"].get("topic") if ctx.get("memory") else None)}
    res = find_evidence(ctx["corpus"], ctx.get("index"), spec.get("query") or message, context)
    if not res["passages"]:
        out.parts.append("I could not find a passage in my library that answers that, so I won't guess. It is better to ask a doctor or a registered dietitian.")
        return out
    out.blocks.append({"kind": "evidence", "title": "What the sources say", "summary": None, "columns": ["Source", "Population", "Date", "Passage"],
                       "rows": [[p["source_title"], p["population"], p["date"], p["quote"]] for p in res["passages"]],
                       "notes": [*res["conflicts"], "Each passage is quoted from the source. A study of one population does not show the same for another, and none of this is advice for you."]})
    out.parts.append("Here is what the sources in my library say. These are their words, not mine:")
    for p in res["passages"]:
        out.parts.append(f"• “{p['quote']}” — {p['source_title']} ({p['jurisdiction']}, {p['date']}; {p['population']}).")
    out.parts += res["conflicts"]
    return remember(out, topic=spec.get("nutrient") or (spec.get("foods") or [None])[0])


def tool_catalog(spec, ctx, message) -> Out:
    result = ctx["ask"](spec.get("query") or message)
    out = Out(tool="catalog")
    if result["status"] == "answered":
        out.parts += [s["text"] for s in result.get("statements") or []]
        out.blocks = [{k: c[k] for k in ("kind", "title", "summary", "columns", "rows", "notes") if k in c} for c in result.get("calculations") or []]
    if not out.parts:
        out.parts.append(result.get("message") or "I could not find that in the library.")
    return out


def tool_propose_swap(spec, ctx, message) -> Out:
    found = resolve_meal(spec, ctx, message)
    if not found or not qa.current_plan(ctx["state"]):
        return Out(parts=["Which meal should I change? Say, for example, “replace dinner on day 2”. I can change a draft plan only."], tool="propose_swap", kind="plan")
    day, meal = found
    parts, blocks = qa.propose_replacement(ctx, day, meal, indian_only=bool(re.search(r"\bindian\b", message.lower())))
    return remember(Out(parts=parts, blocks=blocks, tool="propose_swap", kind="plan"), meal=meal_ref(day, meal))


def tool_propose_portion(spec, ctx, message) -> Out:
    found = resolve_meal(spec, ctx, message)
    if not found or not ctx["state"].get("plan_draft"):
        return Out(parts=["Which meal? Say, for example, “make dinner on day 3 smaller”. I can change a draft plan only."], tool="propose_portion", kind="plan")
    day, meal = found
    direction = -1 if re.search(r"\b(smaller|less|reduce|lighter|half)\b", message.lower()) else 1
    return remember(Out(parts=qa.propose_portion(ctx, day, meal, direction), tool="propose_portion", kind="plan"), meal=meal_ref(day, meal))


def tool_remember(spec, ctx, message) -> Out:
    """Only a proposal: nothing is saved until the person confirms it in the memory panel or says yes here."""
    from .dietitian import suggest
    out = Out(tool="remember")
    foods = [f for f in spec.get("foods") or [] if f]
    if not foods:
        out.parts.append("Which food? For example, “I don't like karela”.")
        return out
    like = not re.search(r"\b(don'?t|do not|dislike|hate|avoid|no|never|allergic)\b", message.lower())
    item = suggest(ctx["state"], "like_food" if like else "avoid_food", foods[0])
    out.parts.append(f"I have not saved anything yet. {item['text'] if item else 'That is already saved or suggested.'} You can confirm or remove it in your saved preferences on the Dietitian page.")
    return remember(out, food=foods[0])


CHAT_FALLBACK = ("I'm your AI dietitian. I can explain why a meal is in your plan, work out its nutrition, compare foods, suggest swaps, and show what "
                 "research in my library says. What would you like to look at?")
THANKS = re.compile(r"\b(thanks?|thank you|thx|great|ok|okay|cool|nice|got it)\b", re.I)


def tool_chat(spec, ctx, message) -> Out:
    out = Out(tool="chat", kind="chat")
    if THANKS.search(message) and len(message.split()) <= 6:
        out.parts.append("You're welcome. Ask me anything about your plan or your food.")
        return out
    out.parts.append(CHAT_FALLBACK)
    return out


def tool_other(spec, ctx, message) -> Out:
    result = ctx["ask"](spec.get("query") or message)
    out = Out(tool="other")
    if result["status"] == "answered":
        out.parts += [s["text"] for s in result.get("statements") or []]
        out.blocks = [{k: c[k] for k in ("kind", "title", "summary", "columns", "rows", "notes") if k in c} for c in result.get("calculations") or []]
    if not out.parts:
        out.parts.append(result.get("message") or "I could not find a supported answer to that in the library, so I won't guess.")
    return out


RUN = {"chat": tool_chat, "my_numbers": tool_my_numbers, "food_numbers": tool_food_numbers, "explain_meal": tool_explain_meal,
       "meal_numbers": tool_meal_numbers, "day_summary": tool_day_summary, "compare": tool_compare, "alternatives": tool_alternatives,
       "what_if": tool_what_if, "planned_vs_eaten": tool_planned_vs_eaten, "evidence": tool_evidence, "catalog": tool_catalog,
       "propose_swap": tool_propose_swap, "propose_portion": tool_propose_portion, "remember": tool_remember, "other": tool_other}


# ---- the optional framing sentence ------------------------------------------------------------------------------------------

FRAME_SCHEMA = {"type": "object", "properties": {"sentence": {"type": "string"}}, "required": ["sentence"]}
FRAME_SYSTEM = ("Write ONE short, warm sentence of at most 25 words that introduces the answer below to the person. Use plain words. Do not use any digits. "
                "Do not say any food cures, treats, heals or reverses anything. Do not add facts. Do not repeat the answer.")


def frame(provider, message: str, out: Out) -> str | None:
    """A lead-in sentence for chat, evidence and education. Rejected when it holds a digit or a claim of cure or treatment."""
    if out.kind not in ("evidence", "chat") or provider is None:
        return None
    try:
        text = provider.generate(FRAME_SYSTEM, f"Question: {message}\nAnswer (do not repeat it): {' '.join(out.parts)[:600]}", FRAME_SCHEMA).get("sentence", "").strip()
    except Exception:  # noqa: BLE001
        return None
    out.model_calls += 1
    return text if text and len(text.split()) <= 30 and not BANNED.search(text) else None


# ---- entry point ------------------------------------------------------------------------------------------------------------

def answer_own_figures(message: str, ctx: dict) -> Out | None:
    """Questions about the person's own saved estimate need no model and must not be refused."""
    if re.search(r"\b(what|what'?s|show|tell me|how (much|many))\b.{0,40}\b(my|the)\b.{0,25}\b(calorie|calories|kcal|energy|protein)\b.{0,15}\b(target|goal|allowance|needs?|requirement|range|estimate)\b",
                 message, re.I) or re.search(r"\bwhy is my (calorie|energy|protein)\w* (target|goal|allowance)\b", message, re.I):
        return tool_my_numbers({"nutrient": "protein" if "protein" in message.lower() else ""}, ctx, message)
    return None


def respond(message: str, ctx: dict) -> Out | None:
    """The orchestrator's reply, or None when the model is unavailable and the caller should use the earlier code path."""
    memory = ctx["state"]["consultation"].setdefault("working", {})
    ctx["memory"] = memory
    refused = gate(message)
    if refused:
        return Out(parts=[refused[1]], tool="refusal", kind="refusal")
    if (soft := soft_gate(message, "my_numbers")) and HARMFUL.search(message):
        return Out(parts=[soft[1]], tool="refusal", kind="refusal")
    direct = answer_own_figures(message, ctx)
    if direct is not None:
        memory.update(direct.memory)
        return direct
    spec = route(ctx["provider"], message, ctx, memory)
    if spec is None:
        return None
    spec = reroute(fill_spec(spec, message, memory), message, ctx)
    if soft := soft_gate(message, spec["tool"]):
        return Out(parts=[soft[1]], tool="refusal", kind="refusal", model_calls=1)
    out = RUN[spec["tool"]](spec, ctx, message)
    out.model_calls += 1
    if lead := frame(ctx["provider"], message, out):
        out.parts.insert(0, lead)
    memory.update(out.memory)
    memory["last_tool"] = spec["tool"]
    return out
