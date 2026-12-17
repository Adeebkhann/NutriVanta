"""Reads a food question and decides which kind(s) of answer it needs.

Rule-based on purpose: it is fast, it needs no model call, and every decision can be read and tested. Numbers are never decided here;
this module only picks a task (look up, rank, compare, ...) and the foods and nutrients it applies to. Anything it cannot place
becomes a "knowledge" task, which goes to the passage search and the language model, with every claim checked against its quote.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .composition import ALIASES, GROUP_WORDS, NO_SAFE_MATCH, NUTRIENT_WORDS, STATE_WORDS, STOP, Composition, stem, tokens

NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
INTENT_WORDS = {"reduce", "reduces", "reduced", "destroy", "destroys", "destroyed", "boil", "boils", "boiled", "boiling", "steam", "steamed", "fry", "fried", "cooking", "cook", "cooked", "change", "changes", "happen", "happens", "lose", "loss", "lost", "affect", "effect", "effects",
                "vegetarian", "vegan", "indian", "healthy", "healthier", "better", "worse", "daily", "everyday", "available", "ingredient",
                "ingredients", "meal", "meals", "recipe", "recipes", "dish", "dishes", "prepare", "make", "replace", "substitute", "alternative",
                "alternatives", "instead", "swap", "why", "explain", "means", "mean", "matter", "matters", "important", "need", "needed", "use",
                "used", "uses", "using", "usually", "typically", "common", "commonly", "rank", "ranking", "ordered", "order", "sources",
                "source", "table", "detail", "detailed", "brief", "briefly", "short", "simple", "simply", "words", "plain", "number", "numbers",
                "value", "values", "amount", "amounts", "percentage", "whether", "there", "their", "them", "they", "these", "those", "that",
                "this", "when", "where", "who", "whom", "whose", "would", "should", "could", "will", "shall", "may", "might", "must", "being",
                "been", "were", "was", "its", "it", "if", "so", "but", "not", "no", "yes", "per", "while", "during", "after", "before", "into",
                "out", "up", "down", "over", "under", "again", "other", "another", "such", "own", "only", "just", "very", "too", "much", "many",
                "contain", "contains", "containing", "provide", "provides", "offer", "offers", "give", "gives", "include", "includes", "found",
                "find", "list", "pick", "choose", "choice", "options", "option", "what", "which", "how", "does", "differ", "differs", "differences",
                "difference", "compare", "comparison", "versus", "vs", "than", "same", "similar", "like", "types", "type", "kinds", "kind",
                "varieties", "variety", "different", "various", "highest", "lowest", "most", "least", "top", "best", "worst", "richest",
                "rich", "high", "low", "good", "great", "nutritional", "nutrition", "nutrient", "nutrients", "content", "composition", "food",
                "foods", "eat", "eating", "eaten", "get", "getting", "got", "tell", "show", "give", "me", "my", "i", "we", "you", "your",
                "can", "could", "are", "is", "do", "did", "has", "have", "had", "of", "on", "at", "by", "for", "from", "with", "without", "in",
                "to", "the", "a", "an", "and", "or", "about", "between", "also", "both", "each", "all", "any", "some", "more", "less", "few",
                "grams", "gram", "g", "kg", "cup", "cups", "bowl", "serving", "portion", "100", "per100g", "hundred", "tablespoon", "teaspoon",
                "approximately", "around", "roughly", "exactly", "total", "whole", "fresh", "plain", "natural", "regular", "normal", "kinds"}


@dataclass
class Task:
    kind: str                      # lookup | rank | rank_groups | compare | variants | cooking | substitute | recipes | knowledge
    text: str                      # the part of the question this task answers
    foods: list[str] = field(default_factory=list)
    nutrients: list[str] = field(default_factory=list)
    group: str | None = None
    n: int = 5
    grams: float | None = None
    state: str | None = None
    ascending: bool = False
    unresolved: list[str] = field(default_factory=list)
    amounts: dict = field(default_factory=dict)   # grams given per food, for a dish total


def _split_parts(question: str) -> list[str]:
    q = question.strip()
    pieces = re.split(r"\?+|;|\.\s+(?=[A-Z])", q)
    parts: list[str] = []
    for piece in pieces:
        piece = piece.strip(" .,")
        if not piece:
            continue
        # "X, and what is Y" / "X and how does Y": a second question started after "and"
        sub = re.split(r"(?:,\s*|\s+)(?:and\s+then|and\s+also|then|and|also|plus)\s+(?=(?:what|how|why|which|does|do|is|are|can|compare|explain|tell|give|show|list)\b)", piece, flags=re.I)
        parts += [s.strip(" ,") for s in sub if s.strip(" ,")]
    return parts or [q]


def _count(text: str, default: int = 5) -> int:
    m = re.search(r"\b(?:top|best|first)?\s*(\d{1,2})\b(?!\s*(?:g|gm|grams?|mg|kcal|%))", text)
    if m and 1 <= int(m.group(1)) <= 15:
        return int(m.group(1))
    for w, v in NUMBER_WORDS.items():
        if re.search(rf"\b{w}\b", text):
            return v
    return default


def _grams(text: str) -> float | None:
    m = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:g|gm|gms|gram|grams)\b", text)
    if m and 0 < float(m.group(1)) <= 5000:
        return float(m.group(1))
    return None


def _state(text: str) -> str | None:
    for word in ("cooked", "boiled", "raw", "roasted", "fried", "baked"):
        if re.search(rf"\b{word}\b", text):
            return "boiled" if word == "boiled" else word
    return None


def _phrases(comp: Composition, text: str) -> tuple[list[str], list[str]]:
    """Foods named in the text: the longest word runs that resolve to a dataset entry, left to right."""
    words = re.findall(r"[a-z]+", text.lower().replace("-", " "))
    strict = set(NUTRIENT_WORDS) | STOP | INTENT_WORDS | STATE_WORDS
    blocked = strict | set(GROUP_WORDS)
    words = [w if (w in blocked or w in ALIASES) else comp.correct(w) for w in words]
    found: list[str] = []
    unresolved: list[str] = []
    i = 0
    while i < len(words):
        hit = None
        skipped = None
        for n in range(min(4, len(words) - i), 0, -1):
            span = words[i:i + n]
            phrase = " ".join(span)
            if phrase in NO_SAFE_MATCH:
                skipped = (phrase, n)
                break
            if any(w in strict and w not in ALIASES for w in span):
                continue
            if n == 1 and span[0] in GROUP_WORDS and span[0] not in ALIASES and span[0] not in {"lentils", "dal", "beans"}:
                continue
            m = comp.find(phrase, limit=1)
            if m and m[0].score >= 4.0:
                hit = (phrase, n)
                break
        if skipped:
            unresolved.append(skipped[0])
            i += skipped[1]
        elif hit:
            found.append(hit[0])
            i += hit[1]
        else:
            i += 1
    return found, unresolved


DISH_WORDS = re.compile(r"\b(dish|contain\w*|total|altogether|together|combined|meal|bowl|plate|cooked|made|ate|eat|mix|mixed|salad|smoothie|chaat)\b")
NOT_A_TOTAL = re.compile(r"\b(which|compare|comparison|versus|vs|or|than|higher|lower|more|less|difference|each|replace|instead)\b")


def _amounts(text: str, foods: list[str]) -> dict[str, float]:
    """Grams the person gave for a named food: "150 g rice", "rice 150 g"."""
    out, number = {}, r"(\d+(?:\.\d+)?)\s*(?:g|gm|gms|gram|grams)\b"
    for food in foods:
        name = re.escape(food)
        before = re.search(rf"{number}\s+(?:of\s+)?(?:(?:cooked|boiled|raw|a|an)\s+)?{name}", text)
        after = re.search(rf"\b{name}\w*\s+(?:is\s+|was\s+)?{number}(?!\s*(?:of\s+)?[a-z]*{name})", text)
        if before or after:
            out[food] = float((before or after).group(1))
    return out


def classify(comp: Composition, question: str) -> list[Task]:
    tasks: list[Task] = []
    for part in _split_parts(question):
        low = part.lower()
        low = " ".join(w if (w in NUTRIENT_WORDS or w in STOP or w in INTENT_WORDS or w in ALIASES) else comp.correct(w) for w in re.findall(r"[a-z0-9.%]+", low))
        nutrients = comp.nutrient_in(low)
        foods, blocked_foods = _phrases(comp, re.sub(r"\b(?:vitamin|vit)\s+[a-z]\d*\b", " ", low))
        state = _state(low)
        wants_list = bool(re.search(r"\b(which|what)\b.*\b(foods?|fruits?|vegetables?|veggies|legumes?|pulses?|beans|lentils|grains?|cereals?|nuts?|seeds?|dairy|dals?)\b|\btop\b|\bhighest\b|\brichest\b|\bbest sources?\b|\blist\b|\bname\b|\bgive me\b.*\b(fruits?|vegetables?|foods?)\b", low))

        group = None if blocked_foods else next((GROUP_WORDS[w] for w in re.findall(r"[a-z]+", low) if w in GROUP_WORDS), None)
        if group == "legume" and foods and not wants_list:
            group = None
        if group and wants_list:
            foods = [f for f in foods if f not in GROUP_WORDS]
        amounts = _amounts(low, foods)
        # Asking for keto dishes is a recipe search. Asking whether to follow the diet is not.
        if re.search(r"\bketo(?:genic)?\b", low) and re.search(r"\b(?:recipes?|meals?|dish(?:es)?|breakfast|lunch|dinner|snacks?)\b", low) \
                and not re.search(r"\b(?:should|why|safe|is it|does|benefit|risk|lose|weight)\b", low):
            tasks.append(Task("recipes", part, foods))
            continue
        if len(foods) >= 2 and nutrients and (amounts or DISH_WORDS.search(low)) and not NOT_A_TOTAL.search(low):
            tasks.append(Task("dish", part, foods[:8], nutrients, state=state, amounts=amounts))
        elif re.search(r"\b(replace|replacement|substitute|substitutes|alternative|alternatives|instead of|swap|in place of|stand in)\b", low) and foods:
            tasks.append(Task("substitute", part, foods[:1]))
        elif re.search(r"\b(what|which)\b.*\b(can|could)\b.*\b(cook|make|prepare|eat)\b.*\b(with|using|from)\b|\b(recipes?|meals?|dish(?:es)?)\b.*\b(with|using|from)\b|\bavailable ingredients?\b|\bi have\b.*\b(cook|make|prepare)\b|\bwhat (?:to|can i) (?:cook|make|prepare)\b", low):
            tasks.append(Task("recipes", part, foods))
        elif re.search(r"\b(types?|kinds?|varieties|variety|different)\b.*\b(of)\b", low) and foods and not group:
            tasks.append(Task("variants", part, foods[:1], nutrients))
        elif re.search(r"\bduring cooking\b|\bwhen (?:you |we |it(?:'s| is) )?cook(?:ed|ing)?\b|\bcooking (?:affect|change|effect|destroy|reduce|lose)\w*|\b(?:raw|cooked) (?:vs|versus|or|and|to)\b|\bafter cooking\b|\bboiling\b|\bnutrients? (?:are )?lost\b|\bhappens? to (?:the )?nutrients\b", low):
            tasks.append(Task("cooking", part, foods[:1], nutrients))
        elif re.search(r"\b(compare|comparison|versus|vs|difference|differences|differ|differs|better than|healthier than|higher than|lower than|more than|less than|or)\b|\b(higher|lower|more|less|better|healthier)\b.*\bthan\b", low) and (len(foods) >= 2 or (foods and blocked_foods)):
            tasks.append(Task("compare", part, foods[:6], nutrients, state=state, unresolved=blocked_foods))
        elif re.search(r"\b(compare|comparison)\b", low) and nutrients and not foods:
            tasks.append(Task("rank_groups", part, [], nutrients[:1], n=3))
        elif nutrients and not foods and not group and re.search(r"\b(sources? of|rich in|high in|foods? (?:rich|high)|best)\b", low) and not re.search(r"\b(why|explain|importance|important|role)\b", low):
            tasks.append(Task("rank_groups", part, [], nutrients[:1], n=3))
        elif len(foods) == 1 and re.search(r"\b(or|vs|versus|than)\b", low) and re.search(r"\b(better|healthier|more|less|higher|lower|compare|vs|versus|difference)\b", low):
            tail = re.split(r"\b(?:or|vs|versus|than)\b", low)[-1].split()
            tail = [w for w in tail if w not in STOP | INTENT_WORDS | set(NUTRIENT_WORDS) | STATE_WORDS]
            tasks.append(Task("compare", part, foods, nutrients, state=state, unresolved=[" ".join(tail)] if tail else []))
        elif re.search(r"\b(compare|comparison|difference|differences|differ|differs|versus|vs)\b", low) and len(foods) < 2 and not group and not nutrients:
            tasks.append(Task("clarify", part, foods, [], unresolved=["compare"]))
        elif group and nutrients and (wants_list or re.search(r"\b(contain|contains|rich|high|source|sources|provide|provides|have)\b", low)):
            asc = bool(re.search(r"\b(lowest|least|low in|low-in|less)\b", low))
            tasks.append(Task("rank", part, [], nutrients[:1], group, _count(low), state=state, ascending=asc))
        elif foods and nutrients:
            tasks.append(Task("lookup", part, foods[:6], nutrients, grams=_grams(low), state=state, unresolved=blocked_foods))
        elif foods and re.search(r"\b(nutrition|nutritional|nutrients?|calories?|macros?|composition|content)\b", low) and not re.search(r"\b(why|explain|importance|important|benefit)", low):
            tasks.append(Task("lookup", part, foods[:6], [], grams=_grams(low), state=state, unresolved=blocked_foods))
        elif blocked_foods and (nutrients or re.search(r"\b(nutrition|nutritional|nutrients?|calories?|macros?|composition|content)\b", low)):
            tasks.append(Task("lookup", part, [], nutrients, grams=_grams(low), state=state, unresolved=blocked_foods))
        elif nutrients and not foods and not group and (m := re.search(
                r"\b(?:in|of|does|do|has|have)\s+(?:a |an |the |one |100 ?g of |\d+ ?g of )?([a-z][a-z\- ]{2,30}?)\s*(?:\?|$|contain|have|per|and |vs |have )", low + " ")):
            guess = re.sub(r"\b(?:of|the|a|an)\b", " ", m.group(1)).split()
            guess = [w for w in guess if w not in STOP | INTENT_WORDS | set(NUTRIENT_WORDS)]
            if guess and not re.search(r"\b(why|explain|importance|important|role|function|benefit|benefits|need|needs|deficiency|absorb|absorption)\b", low):
                tasks.append(Task("lookup", part, [], nutrients, unresolved=[" ".join(guess)]))
            else:
                tasks.append(Task("knowledge", part, foods, nutrients))
        else:
            tasks.append(Task("knowledge", part, foods, nutrients))
    # a "detailed" request adds an explanation even when the numbers are answered by calculation
    return tasks


def wants_detail(question: str) -> bool:
    return bool(re.search(r"\b(explain|in detail|detailed|why|how does|how do|what does it mean|elaborate)\b", question.lower()))


def wants_brief(question: str) -> bool:
    return bool(re.search(r"\b(briefly|in one line|one line|short answer|just tell|quick|in a sentence|one sentence|in short)\b", question.lower()))
