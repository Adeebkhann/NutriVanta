"""Query understanding, Hinglish/Hindi normalization, typo correction, and intent detection."""
from __future__ import annotations

import re

TYPOS_AND_HINGLISH: dict[str, str] = {
    # Common spelling mistakes
    "protien": "protein",
    "proten": "protein",
    "proteen": "protein",
    "calori": "calorie",
    "calory": "calorie",
    "caloris": "calories",
    "carbo": "carbohydrate",
    "carbs": "carbohydrates",
    "fibar": "fibre",
    "fiver": "fibre",
    "fiber": "fibre",
    "diabtes": "diabetes",
    "diabeties": "diabetes",
    "diabetis": "diabetes",
    "recpie": "recipe",
    "recepie": "recipe",
    "recipi": "recipe",
    "ingrediants": "ingredients",
    "substitue": "substitute",
    "nutriton": "nutrition",
    "nutritions": "nutrition",
    # Hinglish / Hindi -> English nutrition & cooking terms
    "kya": "what",
    "kaise": "how",
    "banaye": "make recipe",
    "banayein": "make recipe",
    "banao": "make recipe",
    "banane": "make recipe",
    "vidhi": "recipe",
    "kitna": "how much",
    "kitni": "how much",
    "kitne": "how many",
    "batao": "tell",
    "bataye": "tell",
    "khana": "food",
    "nashta": "breakfast",
    "subah": "morning breakfast",
    "dopahar": "lunch",
    "raat": "dinner",
    "wajan": "weight",
    "vajan": "weight",
    "kam": "loss",
    "ghatana": "loss",
    "badhana": "gain",
    "motapa": "weight",
    "sugar": "diabetes",
    "madhumeh": "diabetes",
    # Regional Indian food synonyms
    "chawal": "rice",
    "bhaat": "rice",
    "roti": "wheat flatbread",
    "chapati": "wheat flatbread",
    "phulka": "wheat flatbread",
    "daal": "dal",
    "dhal": "dal",
    "mung": "moong",
    "dahi": "yogurt curd",
    "makhan": "butter",
    "makkhan": "butter",
    "anda": "egg",
    "ande": "eggs",
    "murga": "chicken",
    "murg": "chicken",
    "machli": "fish",
    "macchi": "fish",
    "aloo": "potato",
    "alu": "potato",
    "pyaz": "onion",
    "tamatar": "tomato",
    "palak": "spinach",
    "bhindi": "okra",
    "baingan": "eggplant",
    "gobi": "cauliflower",
    "gobhi": "cauliflower",
    "matar": "peas",
    "chai": "tea",
    "haldi": "turmeric",
    "jeera": "cumin",
    "adrak": "ginger",
    "lehsun": "garlic",
    "mirch": "chilli",
}

STOPWORDS = {
    "mein", "me", "hai", "hain", "ka", "ki", "ke", "ko", "se", "aur", "ya",
    "the", "is", "are", "in", "of", "for", "to", "a", "an", "and", "or",
}

RECIPE_HINTS = re.compile(
    r"\b(recipe|recipes|how to make|how to cook|prepare|preparation|ingredients|banaye|banao|vidhi|dish)\b",
    re.I,
)
KETO_HINTS = re.compile(r"\b(keto|ketogenic|low[- ]carb)\b", re.I)
COMPARE_HINTS = re.compile(r"\b(compare|comparison|versus|vs\.?|better than|difference between)\b", re.I)
SUB_HINTS = re.compile(r"\b(substitute|substitution|replace|replacement|instead of|alternative)\b", re.I)
PROFILE_HINTS = re.compile(r"\b(for me|my profile|my diet|my goal|recommend|suggest me)\b", re.I)
FOLLOWUP_HINTS = re.compile(
    r"^(what about|how about|and for|instead|aur\b)|"
    r"\b(isme|iska|iske|usme|uska|usse|woh|ye|same recipe|replace it|its calories|its protein|in 100g|it|this|that)\b",
    re.I,
)


def normalize_query(question: str) -> str:
    """Normalize Hinglish, typos, and regional Indian food names without altering intent."""
    tokens = re.findall(r"[A-Za-z0-9'-]+|[^\w\s]", question)
    out: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in TYPOS_AND_HINGLISH:
            out.append(TYPOS_AND_HINGLISH[low])
        else:
            out.append(tok)
    return " ".join(out)


def expand_query(question: str) -> str:
    """Return original + normalized query terms for hybrid retrieval."""
    norm = normalize_query(question)
    if norm.lower() == question.strip().lower():
        return question
    return f"{question} {norm}"


def detect_intent(question: str) -> str:
    """Detect primary user intent from the normalized question."""
    q = normalize_query(question)
    if COMPARE_HINTS.search(q):
        return "comparison"
    if SUB_HINTS.search(q):
        return "substitution"
    if RECIPE_HINTS.search(q):
        return "recipe"
    if KETO_HINTS.search(q):
        return "keto"
    if PROFILE_HINTS.search(q):
        return "profile_recommendation"
    return "general"


def decompose_question(question: str) -> list[str]:
    """Split multi-part questions into distinct sub-questions when appropriate."""
    parts = [p.strip() for p in re.split(r"\?\s+|\s+;\s+", question.strip()) if p.strip()]
    if len(parts) > 1:
        return parts
    and_parts = [p.strip() for p in re.split(r"\s+\band\s+(?=(?:what|how|why|when|where|is|are|can|tell)\b)", question.strip(), flags=re.I) if p.strip()]
    if len(and_parts) >= 2 and all(len(p.split()) >= 3 for p in and_parts):
        return and_parts
    return [question.strip()]


def understand_query(question: str, previous_question: str | None = None) -> dict:
    """Return normalized query, intent, sub-questions, and follow-up resolution."""
    raw = question.strip()
    if previous_question and FOLLOWUP_HINTS.search(raw):
        m = re.search(r"\breplace\s+.+?\s+with\s+([a-zA-Z0-9\s-]+?)[?.!]*$", previous_question.strip(), re.I)
        anchor = m.group(1).strip() if m else previous_question.strip()
        combined = f"{anchor} — {raw}"
    else:
        combined = raw
    normalized = normalize_query(combined)
    return {
        "raw": raw,
        "normalized": normalized,
        "expanded": expand_query(combined),
        "intent": detect_intent(normalized),
        "parts": decompose_question(normalized),
    }
