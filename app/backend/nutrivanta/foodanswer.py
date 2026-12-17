"""Turns planned tasks into answers whose numbers come only from the composition datasets.

Each result block has a plain-language summary written by code from the table itself, the table, notes about what the numbers do and
do not mean, and the dataset records every row came from (name, record id, licence). The language model is not involved.
"""
from __future__ import annotations

import re

from .library import ASKS_EGG, ASKS_MEAT
from .personal import restrict
from .composition import GENERIC_HEADS, AVOID_UNLESS_ASKED, CATEGORY_GROUPS, DEFAULT_COMPARE, LABELS, PROCESSED, Composition, fmt, stem, tokens
from .understand import Task

BASIS_NOTE = ("Values are laboratory or calculated figures for the foods in the US (USDA) and UK (CoFID) datasets, per 100 g unless "
              "stated. Indian varieties, brands, soil, season and cooking method can differ.")
PANTRY = {"salt", "water", "oil", "turmeric", "ghee", "sugar", "pepper", "cumin", "chilli", "chili", "mustard"}


KETO_WORD = re.compile(r"\bketo(?:genic)?\b", re.I)
MEAL_WORD = re.compile(r"(?:breakfast|lunch|dinner|snacks?|meals?|dish(?:es)?|recipes?)", re.I)

def short(name: str) -> str:
    """A readable short name: 'Nuts, almonds, whole, raw' -> 'Almonds'; 'Cheese, parmesan, shredded' -> 'Parmesan cheese'."""
    parts = [p.strip() for p in name.split(",")]
    head = parts[0]
    if " ".join(tokens(head)) in GENERIC_HEADS and len(parts) > 1:
        second = parts[1]
        out = second if head.lower().startswith(("nut", "seed", "bean", "cereal")) else f"{second} {head.lower().rstrip('s')}"
    else:
        out = head
    out = re.sub(r"\s*\(.*?\)", "", out).strip()
    return out[:1].upper() + out[1:]


def _unit(key: str) -> str:
    return LABELS[key][1]


def _label(key: str) -> str:
    return LABELS[key][0]


def _block(kind: str, title: str, summary: str, columns: list, rows: list, notes: list[str], sources: list[dict]) -> dict:
    seen, unique = set(), []
    for s in sources:
        if s["food_id"] not in seen:
            seen.add(s["food_id"])
            unique.append(s)
    return {"kind": kind, "title": title, "summary": summary, "columns": columns, "rows": rows, "notes": notes, "sources": unique}


def _no_data(names: list[str]) -> str:
    return ("No composition data found for " + ", ".join(f"“{n}”" for n in names) +
            ". The datasets in use are USDA FoodData Central and UK CoFID; this food is not in them under that name, so no value is given.")


def _state_note(state: str | None) -> list[str]:
    return [f"You asked for the {state} form; entries were chosen to match it where one exists."] if state else []


COOKED_BY_DEFAULT = {"Cereal Grains and Pasta", "Legumes and Legume Products"}


DISH_DEFAULTS = {"avocado": "Avocados, raw, all commercial varieties", "apple": "Apples, raw, with skin (Includes foods for USDA's Food Distribution Program)",
                 "banana": "Bananas, raw"}


def _dish(comp, _, task):
    """Adds up the foods a person says are in their dish. Without their weights, a clearly labelled 100 g example."""
    nutrients = task.nutrients
    chosen, missing = [], list(task.unresolved)
    for phrase in task.foods:
        if phrase == "rice":
            match = comp.best("rice white", "cooked")
            food = next((x for x in comp.foods if x["name"] == "Rice, white, long-grain, regular, enriched, cooked"), match and match.food)
        else:
            # "cooked a dish" describes the dish, not each food: fruit and vegetables stay raw.
            match = comp.best(phrase)
            food = match and match.food
            if phrase in DISH_DEFAULTS:
                food = next((x for x in comp.foods if x["name"] == DISH_DEFAULTS[phrase]), food)
            if food and food["category"] in COOKED_BY_DEFAULT and task.state != "raw":
                cooked = comp.best(phrase, "cooked")
                food = cooked.food if cooked else food
        if food:
            chosen.append((phrase, food))
        else:
            missing.append(phrase)
    if not chosen:
        return None, _no_data(missing or ["those foods"])
    given = all(p in task.amounts for p, _ in chosen)
    totals, gaps, rows = [0.0] * len(nutrients), set(), []
    for phrase, food in chosen:
        grams = task.amounts.get(phrase, None if given else 100.0)
        row = [food["name"], f"{fmt(grams)} g" + ("" if phrase in task.amounts else " (example)")]
        for i, n in enumerate(nutrients):
            v = comp.value(food, n)
            if v is None:
                row.append("not reported")
                gaps.add(_label(n).lower())
            else:
                totals[i] += v * grams / 100
                row.append(fmt(v * grams / 100))
        rows.append(row)
    rows.append(["Total", "", *[fmt(t) for t in totals]])
    total = ", ".join(f"{fmt(t)} {_unit(n)} {_label(n).lower()}" for t, n in zip(totals, nutrients))
    if given:
        summary = f"For the amounts you gave, the total is about {total}."
    else:
        summary = (f"Your amounts are needed for your dish. As an example only: with 100 g of each food"
                   f"{' (your amount where you gave one)' if task.amounts else ''}, the total is about {total}.")
    notes = [BASIS_NOTE, "Rice, grains and pulses are counted cooked unless you say raw. Fruit and vegetables are counted raw.",
             "Oil, ghee, sugar, milk or anything else you did not name is not included."]
    if not given:
        notes.append("For your own total, type the weights, for example: “protein and calories in 150 g cooked rice, "
                     "100 g banana, 100 g apple and 50 g avocado”.")
    if gaps:
        notes.append("Some values are not reported, so these totals are lower than the true amount: " + ", ".join(sorted(gaps)) + ".")
    if missing:
        notes.append(_no_data(missing) + " It is not in the total.")
    columns = ["Food", "Amount"] + [f"{_label(n)} ({_unit(n)})" for n in nutrients]
    return _block("dish", "Total for your dish", summary, columns, rows, notes,
                  [comp.source_note(food) for _, food in chosen]), None


def run(comp: Composition, explorer, task: Task, person=None) -> tuple[dict | None, str | None]:
    """Returns (block, problem). A problem is a plain sentence for the person. `person` is a saved profile's restrictions
    and applies to suggestions only."""
    handler = {"lookup": _lookup, "rank": _rank, "rank_groups": _rank_groups, "compare": _compare, "variants": _variants,
               "cooking": _cooking, "substitute": _substitute, "recipes": _recipes, "dish": _dish}.get(task.kind)
    if handler is None:
        return None, None
    if handler is _recipes:
        return _recipes(comp, explorer, task, person)
    block, problem = handler(comp, explorer, task)
    if block and person:
        block = restrict(block, person)
        if block is None:
            return None, "Everything found for this is ruled out by your saved food pattern or the foods you never include."
    return block, problem


def _resolve(comp: Composition, names: list[str], state: str | None):
    foods, missing = [], []
    for name in names:
        m = comp.best(name, state)
        if m and m.score >= 3.0:
            if m.food not in foods:
                foods.append(m.food)
        else:
            missing.append(name)
    return foods, missing


def _lookup(comp, _, task):
    foods, missing = _resolve(comp, task.foods, task.state)
    missing += task.unresolved
    if not foods:
        return None, _no_data(missing or ["that food"])
    nutrients = task.nutrients or ["energy", "protein", "fat", "carbohydrate", "fibre"]
    table = comp.lookup(foods, nutrients, task.grams)
    first = foods[0]
    parts = []
    for n in nutrients[:3]:
        v = comp.value(first, n)
        if v is not None:
            amount = v * task.grams / 100 if task.grams else v
            parts.append(f"{fmt(amount)} {_unit(n)} {_label(n).lower()}")
    where = f"{fmt(task.grams)} g of " if task.grams else ""
    summary = f"{where}{first['name']} has " + ", ".join(parts) + (" (per 100 g)." if not task.grams else ".") if parts else \
        f"{first['name']}: the requested values are not reported in the dataset."
    notes = [BASIS_NOTE, f"Basis: {table['basis']}."] + _state_note(task.state)
    if task.grams:
        notes.append("Scaled in proportion from the per-100 g value; no portion data was used.")
    if len(foods) > 1:
        notes.append("Each food is the closest dataset entry to the name used; the full dataset name is shown.")
    elif task.foods and first["name"].lower().split(",")[0] != task.foods[0].lower():
        notes.append(f"“{task.foods[0]}” matched the dataset entry “{first['name']}”. Say if you meant a different form.")
    if table["missing"]:
        notes.append("Not reported in the dataset: " + "; ".join(table["missing"]) + ".")
    if missing:
        notes.append(_no_data(missing))
    return _block("lookup", "Composition", summary, table["columns"], table["rows"], notes, table["sources"]), None


def _rank(comp, _, task):
    if not task.nutrients or not task.group:
        return None, None
    n = task.nutrients[0]
    r = comp.rank(task.group, n, task.n, task.state, ascending=task.ascending)
    if not r["rows"]:
        return None, f"No {r['group']} entries with a reported {_label(n).lower()} value were found."
    names = ", ".join(f"{short(row[1])} ({row[2]})" for row in r["rows"])
    way = "lowest" if task.ascending else "highest"
    summary = (f"Among everyday {r['group']} in the datasets, the {len(r['rows'])} with the {way} {_label(n).lower()} per 100 g "
               f"({_unit(n)}) are: {names}.")
    notes = [BASIS_NOTE,
             f"Ranked from {r['candidates']} common {r['group']} entries ({'raw' if task.state in (None, 'raw') else task.state}, vegetarian). "
             "“Common” means the food also appears in the UK dataset or in this system's list of regional names; unusual foods are left out.",
             "Dried, fresh and dry-weight foods differ in water content, so compare within the same kind of food."]
    if task.n != 5 or True:
        notes.append("Per 100 g of food as listed, not per serving.")
    return _block("rank", f"Top {r['group']} by {_label(n).lower()}", summary, r["columns"], r["rows"], notes, r["sources"]), None


def _rank_groups(comp, _, task):
    n = task.nutrients[0]
    rows, sources = [], []
    for group in ("legume", "nut", "dairy", "grain", "vegetable"):
        r = comp.rank(group, n, task.n)
        for i, row in enumerate(r["rows"]):
            rows.append([CATEGORY_GROUPS[group][0].capitalize() if i == 0 else "", row[1], row[2]])
        sources += r["sources"]
    if not rows:
        return None, f"No vegetarian foods with a reported {_label(n).lower()} value were found."
    summary = (f"Top vegetarian sources of {_label(n).lower()} per 100 g, by food group: " +
               "; ".join(f"{r[0]}: {short(r[1])} ({r[2]})" for r in rows if r[0]) + " (first of each group shown; see table).")
    notes = [BASIS_NOTE, "Groups are USDA food categories. Raw or dry foods are compared, so dry legumes and grains look much richer than cooked ones.",
             "Dairy is included because lacto-vegetarian diets use it; egg, meat and fish are excluded by name and category."]
    return _block("rank_groups", f"Vegetarian sources of {_label(n).lower()}", summary,
                  ["Food group", "Food", f"{_label(n)} ({_unit(n)} per 100 g)"], rows, notes, sources), None


def _compare(comp, _, task):
    foods, missing = _resolve(comp, task.foods, task.state)
    missing += task.unresolved
    if len(foods) < 2:
        if foods:
            note = _no_data(missing) if missing else ""
            lookup = _lookup(comp, None, Task("lookup", task.text, task.foods, task.nutrients, state=task.state))[0]
            if lookup:
                lookup["notes"].insert(0, "Only one of the foods you named has data, so this is a single-food table. " + note)
            return lookup, None
        return None, _no_data(missing or ["those foods"])
    nutrients = task.nutrients or DEFAULT_COMPARE
    cols = ["Nutrient (per 100 g)"] + [f["name"] for f in foods]
    rows = []
    for n in nutrients:
        row = [f"{_label(n)} ({_unit(n)})"]
        for f in foods:
            v = comp.value(f, n)
            row.append(fmt(v) if v is not None else "not reported")
        rows.append(row)
    sentences = []
    for n in nutrients[:2]:
        vals = [(comp.value(f, n), f) for f in foods if comp.value(f, n) is not None]
        if len(vals) >= 2:
            vals.sort(key=lambda x: -x[0])
            top, low = vals[0], vals[-1]
            if top[0] == low[0]:
                sentences.append(f"{_label(n)} is the same in each ({fmt(top[0])} {_unit(n)}).")
            else:
                sentences.append(f"{top[1]['name'].split(',')[0]} has the most {_label(n).lower()} ({fmt(top[0])} {_unit(n)}) and "
                                 f"{low[1]['name'].split(',')[0]} the least ({fmt(low[0])} {_unit(n)}) per 100 g.")
    notes = [BASIS_NOTE, "Foods are compared per 100 g as listed, not per serving; water content differs between, for example, dry and cooked foods."]
    notes += _state_note(task.state)
    if missing:
        notes.append(_no_data(missing))
    return _block("compare", "Comparison", " ".join(sentences) or "Comparison of the values below.", cols, rows, notes,
                  [comp.source_note(f) for f in foods]), None


def _variants(comp, _, task):
    phrase = task.foods[0]
    base = comp.best(phrase)
    if not base:
        return None, _no_data([phrase])
    head = base.food["_head"]
    pool: dict[str, dict] = {}
    for f in comp.index.get(head[0], []):
        if f["_head"] != head or f["vegetarian"] == "no":
            continue
        names = f["_set"]
        if not names & {"raw", "uncooked", "dry"} or names & (AVOID_UNLESS_ASKED - {"dry", "dried"}) or names & PROCESSED - {"enriched"}:
            continue
        if re.search(r"\b[A-Z]{4,}\b", f["name"]):
            continue
        key = " ".join(tokens(", ".join(f["name"].split(",")[:2])))
        if key not in pool or {"usda_sr": 0, "usda_ff": 1, "cofid": 2}[f["source"]] < {"usda_sr": 0, "usda_ff": 1, "cofid": 2}[pool[key]["source"]]:
            pool[key] = f
    foods = sorted(pool.values(), key=lambda f: f["name"])[:10]
    if len(foods) < 2:
        return None, f"Fewer than two different kinds of “{phrase}” were found in the datasets, so there is nothing to compare."
    nutrients = task.nutrients or ["energy", "protein", "fat", "carbohydrate", "fibre", "iron"]
    t = comp.lookup(foods, nutrients)
    summary = f"{len(foods)} kinds of {phrase} are listed in the datasets (raw or dry). Their values per 100 g are below."
    notes = [BASIS_NOTE, "Only entries in the datasets are shown; regional Indian varieties may be missing. Raw (dry) values are compared; cooked values differ."]
    return _block("variants", f"Kinds of {phrase}", summary, t["columns"], t["rows"], notes, t["sources"]), None


def _cooking(comp, _, task):
    if not task.foods:
        return None, None
    r = comp.cooking(task.foods[0])
    if not r:
        return None, f"No matching raw and cooked pair was found for “{task.foods[0]}” in the datasets."
    sentences = []
    for key, label in (("protein", "protein"), ("folate", "folate"), ("vitamin_c", "vitamin C")):
        a, b = comp.value(r["raw"], key), comp.value(r["cooked"], key)
        if a is not None and b is not None:
            sentences.append(f"{label} {fmt(a)} → {fmt(b)} {_unit(key)}")
    summary = f"{r['raw']['name']} versus {r['cooked']['name']}, per 100 g: " + "; ".join(sentences) + "." if sentences else "Raw and cooked values per 100 g are below."
    notes = [BASIS_NOTE,
             "Each column is per 100 g of that form as listed. Cooked foods have a different water content (and any added salt or fat), so "
             "these differences alone do not show how much of a nutrient is lost in cooking.",
             f"Raw entry: {r['raw']['name']}. Cooked entry: {r['cooked']['name']}."]
    return _block("cooking", f"Raw and cooked {task.foods[0]}", summary, r["columns"], r["rows"], notes, r["sources"]), None


def _substitute(comp, _, task):
    r = comp.substitutes(task.foods[0])
    if not r:
        return None, _no_data([task.foods[0]])
    names = ", ".join(f["name"].split(",")[0] for f in r["foods"][:4])
    summary = (f"Foods in the datasets with a composition per 100 g closest to {r['reference']['name']} (protein, fat, carbohydrate, calcium "
               f"and energy): {names}.")
    notes = [BASIS_NOTE, "These are nearest matches by nutrient values only. Taste, texture, cooking behaviour, allergens and how the foods are "
             "usually eaten were not assessed. Items may be cooked or processed forms; check the full name.",
             "Allergen status is not assessed here (for example soy, nuts or milk)."]
    return _block("substitute", f"Close to {task.foods[0]} by composition", summary, r["columns"], r["rows"], notes, r["sources"]), None


KETO_NOTE = ("Keto-compatible means this app worked it out from stated weights and food records. It is not a recommendation to "
             "follow a ketogenic diet, which can be unsafe with some medical conditions and medicines, in pregnancy and "
             "for children.")


def _library_recipes(library, task, person=None):
    keto = bool(KETO_WORD.search(task.text))
    # "keto dinner recipes": the diet and the meal are not ingredients.
    foods = [f for f in task.foods if not KETO_WORD.search(f) and not (keto and MEAL_WORD.fullmatch(f))]
    words = " ".join(foods)
    # Vegetarian without egg unless the person named an animal food themselves or saved a wider pattern.
    asked = f"{words} {task.text}" if keto else words
    diet = "non-vegetarian" if ASKS_MEAT.search(asked) else "eggs" if ASKS_EGG.search(asked) else ""
    if not diet and person:
        diet = "eggs" if person.diet == "vegetarian" and person.eggs else person.diet
    allowed = person.allowed if person else None
    found = library.search(q=words, diet=diet, keto="compatible" if keto else "", allowed=allowed)
    limited = " Your saved food pattern and exclusions were applied." if person else ""
    if not found["total"]:
        what = "is keto-compatible by this app's calculation and " if keto else ""
        lists = "lists all of " + " and ".join(f"“{p}”" for p in foods) if foods else "fits"
        return None, (f"No recipe in the library {what}{lists}. {library.options(diet, allowed)['total']} recipes were searched, "
                      f"so this is a gap in the library.{limited}")
    rows = [[r["title"], ", ".join(r["meals"]) or "not stated", r["time_text"] or "not stated"] for r in found["recipes"][:8]]
    with_foods = f" list {' and '.join(foods)}" if foods else ""
    kind = "keto-compatible " if keto else ""
    summary = f"{found['total']} {kind}library recipes{with_foods}. Open Recipes to see them all.{limited}"
    notes = ["Recipes are from the Wikibooks Cookbook (CC BY-SA 4.0). None has been tested by NutriVanta.",
             "Matching is by ingredient words only. It is not an allergy check."]
    if keto:
        notes.insert(0, KETO_NOTE)
    return _block("recipes", "Recipes using your ingredients", summary, ["Recipe", "Meal", "Time"], rows, notes, []), None


def _recipes(comp, explorer, task, person=None):
    if not task.foods and not KETO_WORD.search(task.text):
        return None, "Which ingredients do you have? Name a few (for example “potato and spinach”) and I will check the recipes in the library."
    library = getattr(explorer, "library", None)
    if library is not None and library.recipes:
        return _library_recipes(library, task, person)
    if explorer is None or not explorer.recipes:
        return None, "No recipes are available."
    wanted = []
    for phrase in task.foods:
        m = comp.best(phrase)
        wanted.append((phrase, set(tokens(phrase)) | (set(m.food["_head"]) if m else set())))
    scored = []
    for rid, recipe in explorer.recipes.items():
        if person and any(person.reasons(n) for n in [recipe["recipe_name"], *recipe["ingredients"]]):
            continue
        names = [(n, set(tokens(n))) for n in recipe["ingredients"]]
        hits = [p for p, toks in wanted if any(toks & nt for _, nt in names)]
        main = [n for n, nt in names if not (nt & {stem(p) for p in PANTRY}) and not any(toks & nt for _, toks in wanted)]
        if hits:
            scored.append((len(hits), recipe, hits, main))
    scored.sort(key=lambda x: (-x[0], len(x[3])))
    if not scored:
        return None, ("None of the library's recipes use " + " or ".join(f"“{p}”" for p, _ in wanted) +
                      ". The library has only " + str(len(explorer.recipes)) + " demonstration recipes, so this is a gap in the library, not a judgement about your ingredients.")
    rows = [[r["recipe_name"], ", ".join(h), ", ".join(m) or "nothing else"] for _, r, h, m in scored[:5]]
    summary = f"{len(scored)} of the {len(explorer.recipes)} library recipes use at least one of your ingredients; best matches first."
    notes = ["Recipes are original demonstration recipes drafted by AI and never cooked or tested.",
             "“Also needs” excludes salt, water, oil and common spices. Open the dish in the Food Explorer for its ingredient list."]
    return _block("recipes", "Recipes using your ingredients", summary, ["Recipe", "Uses your", "Also needs"], rows, notes, []), None
