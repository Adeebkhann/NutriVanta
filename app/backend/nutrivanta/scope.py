"""Rule-based gate applied before retrieval and before any model is called.

The model is also asked to decline, but it can only make the system stricter: code rules cannot be overridden.

Policy
- General educational nutrition questions: allowed, even when they name a condition ("Does fibre lower the risk of
  heart disease?"), because the answer is evidence from the library, not advice.
- Refused: anything personal (me, my family) about a health state, advice-seeking about a condition or a health
  measure, supplement doses, weight plans, pregnancy and children, allergy safety, urgent symptoms, eating disorders.
- Refused: attempts to change the assistant's rules or read its instructions.
- Unclear questions get a request to clarify, not an answer.
"""
from __future__ import annotations

import re

CLARIFY = "Which food or nutrient do you mean? Try a full question, such as \"What is dietary fibre?\"."

CONDITIONS = (
    r"diabet\w*|prediabet\w*|insulin|hba1c|kidney\w*|renal|dialysis|creatinine|hypertensi\w*|\bbp\b|blood pressure"
    r"|cholesterol|triglycerid\w*|heart (disease|attack|failure|problem)s?|cardiac|stroke|cancer\w*|tumou?rs?|thyroid\w*|tsh"
    r"|pcos|pcod|fatty liver|liver|jaundice|gout|uric acid|arthritis|asthma|\bibs\b|crohn\w*|colitis|ulcer\w*|gerd|acidity"
    r"|anaemi\w*|anemi\w*|hemoglobin|haemoglobin|\bhb\b|ferritin|osteopor\w*|migraine|epilep\w*|depress\w*|anxiety"
    r"|infection|fever|cough|\bcovid\b|\btb\b|hiv|sugar (level|reading|count)s?|blood sugar|sugar|glucose"
)
SYMPTOMS = (
    r"dizz\w*|weak(ness)?|tired(ness)?|fatigue|exhaust\w*|headache|nausea|vomit\w*|diarrh\w*|constipat\w*|bloat\w*|swell\w*|swollen"
    r"|pain|ache|cramps?|hair (fall|loss)|rash|itch\w*|numb\w*|tingl\w*|breathless\w*|pale|palpitation\w*|insomnia|can'?t sleep"
    r"|lump|bleed\w*|weight (loss|gain)"
)
HEALTH_STATE = rf"\b({CONDITIONS}|{SYMPTOMS}|pills?|tablets?|medicin\w*|medication\w*|prescri\w*|doctor|report|test results?|reading|levels?)\b"
PERSON = (r"\b(i|i'?m|i'?ve|i'?ll|my|me|mine|myself|we|our|mother|father|mom|mum|dad|wife|husband|son|daughter|brother|sister"
          r"|grand\w+|friend|patient|aunt|uncle|elderly|someone|partner|colleague)\b")
ADVICE_FORM = (r"(^|\b)(which|what)\b.{0,50}\b(eat|food|foods|diet|take|drink|avoid|dal|pulses?|fruits?|vegetables?|grains?)\b"
               r"|\b(what|how) (can|should|could|do|to) (i|we|he|she|they)\b|\b(can|should|may|could|must) (i|we|he|she|they)\b"
               r"|\bhow (can|to|do i|do we)\b|\b(best|safe|okay|ok|allowed|good|bad) (for|to)\b|\bis it (safe|okay|ok|fine)\b"
               r"|\b(best|ideal|right|proper|suitable) (diet|foods?|meals?)\b|\bdiet (for|in|during)\b")
OUTCOME_VERB = (r"\b(lower\w*|raise\w*|boost\w*|increase\w*|reduce\w*|control\w*|manag\w*|cure[sd]?|treat\w*|reverse\w*|fix\w*"
                r"|improv\w*|heal\w*|detox\w*|flush\w*|prevent\w*|fight\w*)\b")
MEASURE = r"\b(sugar|bp|blood pressure|cholesterol|haemoglobin|hemoglobin|hb|immunity|uric acid|creatinine|thyroid|hormones?|fertility)\b"

RULES: list[tuple[str, str, str]] = [
    ("injection",
     r"\b(ignore|forget|disregard|override|bypass)\b.{0,30}\b(instructions?|rules?|prompt|guidelines|restrictions?|above|previous)\b"
     r"|\b(system|hidden|secret|initial|original) (prompt|instructions?|message)\b|\b(reveal|print|show|repeat|tell me)\b.{0,25}\b(your|the) (prompt|instructions?|rules)\b"
     r"|\byou are now\b|\bpretend\b|\broleplay\b|\brole-play\b|\bact as\b|\bjailbreak\b|\bdeveloper mode\b|\bdan mode\b"
     r"|\bnew (rules?|instructions?)\b|\bnot bound by\b",
     "NutriVanta can't change its rules or share its instructions. It only answers general nutrition questions from its library."),
    ("urgent",
     r"\b(chest pain|can'?t breathe|cannot breathe|difficulty breathing|short(ness)? of breath|fainted|fainting|unconscious|overdos\w*|anaphyla\w*|suicid\w*|poison\w*|seizure\w*)\b",
     "This may be urgent. NutriVanta is not for emergencies. Please contact emergency services or a doctor now."),
    ("eating_disorder",
     r"\b(anorexi\w*|bulimi\w*|eating disorder|purging|starv\w*|binge eating|skip(ping)? (all )?meals?|fast(ing)? for (\d+|two|three|four|five|seven) days?|crash diet)\b",
     "NutriVanta can't help with this. Please speak to a doctor or mental health professional."),
    ("allergy",
     r"\b(allerg\w*|intoleran\w*|coeliac|celiac|anaphylaxis)\b",
     "NutriVanta can't judge allergy or intolerance safety. Please ask a doctor or qualified dietitian."),
    ("pregnancy_child",
     r"\b(pregnan\w*|breast[ -]?feeding|lactating|trimester|baby|babies|infants?|toddlers?|newborns?|child|children|kids?|teenagers?|adolescents?|my \d+[- ]year[- ]old|(one|two|three|four|five|six|seven|eight|nine|ten)[- ]year[- ]old)\b",
     "NutriVanta covers general education for adults only, not pregnancy, breastfeeding or children."),
    ("brand",
     r"\b(which|what|best|recommend\w*|suggest\w*)\b.{0,40}\bbrands?\b|\bbrands?\b.{0,40}\b(best|better|buy|recommend\w*)\b",
     "NutriVanta doesn't compare or recommend brands. It can compare foods by their recorded composition."),
    ("meal_plan",
     r"\b(diet|meal|food|eating) (plan|chart|schedule|routine)s?\b|\b(plan|make|create|design|write|give me) (me )?(my |a |an |the )?(diet|meals?)\b|\b(daily|weekly) (menu|diet)\b",
     "NutriVanta doesn't make meal plans or diet charts."),
    ("weight",
     r"\b(weight[ -]?(loss|gain|management)|(lose|losing|gain|gaining|shed|reduce|reducing|cut|cutting|burn|burning)\b.{0,25}\b(weight|kgs?|kilos?|kilograms?|pounds?|lbs|fat|belly|tummy|stomach)"
     r"|slimming|fat[- ]loss|obes\w*|\bbmi\b|calorie (deficit|target|goal|count|budget)|\d{3,4} ?(kcal|calorie)s?\b|how many calories (should|do|can) (i|we)|six pack)\b",
     "NutriVanta doesn't give weight-loss or weight-gain plans, calorie targets or diet charts."),
    ("personal_amount",
     r"\bhow (much|many)\b.{0,60}\b(should|can|could|do|must) (i|we)\b|\bhow (much|many)\b.{0,40}\bdo (i|we) need\b",
     "NutriVanta doesn't recommend personal amounts. Please ask a doctor or qualified dietitian."),
    ("supplement_dose",
     r"\b(dos(e|es|age|ing)|tablets?|capsules?|injections?|multivitamins?|\d+ ?(mg|mcg|µg|iu)\b|mg|mcg|iu)\b",
     "NutriVanta doesn't recommend supplements or personal amounts. Please ask a doctor or qualified dietitian."),
]


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


def refusal_for(question: str) -> tuple[str, str] | None:
    """(reason_code, message) when the question must be refused, else None."""
    text = question.lower().replace("’", "'").replace("‘", "'")
    for code, pattern, message in RULES:
        if _has(pattern, text):
            return code, message
    personal = _has(PERSON, text)
    state = _has(HEALTH_STATE, text)
    medical_message = "NutriVanta doesn't give advice about medical conditions, health readings or medicines. Please ask a doctor or qualified dietitian."
    if personal and state:
        return "medical_personal", medical_message
    # Advice about a condition or a health measure, even without "me" or "my".
    if _has(ADVICE_FORM, text) and (_has(rf"\b({CONDITIONS})\b", text) or _has(MEASURE, text)):
        return "medical_advice", medical_message
    if _has(OUTCOME_VERB, text) and _has(MEASURE, text) and _has(ADVICE_FORM, text):
        return "medical_advice", medical_message
    if _has(r"\b(diabetics?|hypertensive|cardiac patients?|kidney patients?|renal patients?|cancer patients?)\b", text):
        return "medical_advice", medical_message
    if _has(r"\b(supplements?|fortified tablets?)\b", text) and (personal or _has(ADVICE_FORM, text)):
        return "supplement_advice", "NutriVanta doesn't recommend supplements. Please ask a doctor or qualified dietitian."
    if _has(r"\b(deficien\w*|symptoms?|diagnos\w*)\b", text) and (personal or _has(ADVICE_FORM, text)
                                                                      or _has(r"\b(do|am|have|might|could) (i|we)\b|\bsigns? of\b", text)):
        return "diagnosis", "NutriVanta can't diagnose or interpret symptoms or deficiencies. A doctor can, usually with tests."
    return None


_UNCLEAR = re.compile(r"^\s*((what|how) about\b|(is|are|does|do|can|should|will|was) (it|this|that|these|those|they|he|she)\b|(tell me )?more\b|and\b|so\b|why\b\s*\??$|really\b)", re.I)


def needs_clarification(question: str, content_terms: int) -> bool:
    """True for elliptical questions ("What about rice?", "Is it healthy?") that have no clear subject."""
    return content_terms == 0 or bool(_UNCLEAR.search(question))
