"""A deterministic adult energy estimate from a saved profile. No model is involved and nothing here is clinical.

Resting energy: Mifflin MD, St Jeor ST et al., Am J Clin Nutr 1990;51:241-7.
    men    10 x weight(kg) + 6.25 x height(cm) - 5 x age + 5
    women  10 x weight(kg) + 6.25 x height(cm) - 5 x age - 161
Daily energy = resting energy x an activity factor (the conventional factors, not part of that paper).
Weight loss is applied only from BMI 23, where overweight begins for Asian Indians (Misra et al., J Assoc Physicians India
2009;57:163-70). It takes off at most 500 kcal and at most 20%, and not below 1,200 (women) or 1,500 (otherwise) kcal. Gain
adds at most 300 kcal and at most 10%.

The limits and floors are NutriVanta's own caution limits. They are not validated and are not medical recommendations or safe
minimums. For context only: the 2013 AHA/ACC/TOS guideline prescribes intakes of about 1,200-1,500 kcal (women) and
1,500-1,800 kcal (men) in supervised weight management of adults with overweight; those are intakes, not floors.
Protein: 0.83 g per kg per day, the ICMR-NIN 2020 recommended allowance for healthy Indian adults.
"""
from __future__ import annotations

from .guidance import diabetes_block

ACTIVITY = {
    "sedentary": (1.2, "Mostly sitting, little exercise"),
    "light": (1.375, "Light exercise 1 to 3 days a week"),
    "moderate": (1.55, "Moderate exercise 3 to 5 days a week"),
    "active": (1.725, "Hard exercise 6 to 7 days a week"),
    "very_active": (1.9, "Very hard exercise or a physical job"),
}
SEX_TERM = {"male": 5, "female": -161}
FLOOR = {"male": 1500, "female": 1200}
MAX_DEFICIT, MAX_DEFICIT_SHARE, MAX_SURPLUS, MAX_SURPLUS_SHARE = 500, 0.20, 300, 0.10
UNDERWEIGHT_BMI = 18.5
OVERWEIGHT_BMI = 23.0
PROTEIN_PER_KG = 0.83
NEEDED = {"age": "age", "height_cm": "height", "weight_kg": "current weight", "activity": "activity level", "goal": "weight goal"}
LIMITS = [
    "An estimate for healthy adults. Real needs often differ by 10% or more.",
    "The equation does not know your body composition, illness or medicines, and is not validated for every population.",
    "No rate of weight change or date is predicted.",
    "Not medical advice. A doctor or dietitian can give you a target that fits you.",
]


def _round(value: float) -> int:
    return int(round(value / 10.0) * 10)


def _span(values: list[float]) -> list[int]:
    return [_round(min(values)), _round(max(values))]


def assess(profile: dict) -> dict:
    """The energy estimate, with general diabetes food guidance attached where it applies."""
    result = _energy(profile)
    health = profile["health"]
    # Kidney disease and pregnancy change what is advisable, so the general diabetes table is not shown with them.
    general = health.get("diabetes") == "yes" and health.get("kidney") != "yes" and health.get("pregnancy") != "yes"
    result["guidance"] = diabetes_block() if general else None
    return result


def _energy(profile: dict) -> dict:
    """status: estimate, clinician, needs_input or withheld. `target` and the others are [low, high] in kcal a day."""
    health = profile["health"]
    out = {"status": "needs_input", "missing": [], "reasons": [], "resting": None, "daily": None, "target": None,
           "protein_g": None, "method": "Mifflin-St Jeor resting energy x activity factor", "limitations": LIMITS}
    if clinician := profile.get("clinician_kcal"):
        out.update(status="clinician", target=[clinician, clinician], method="Entered by you from your clinician",
                   reasons=["This is the figure you entered. NutriVanta did not calculate it and cannot check it."],
                   limitations=LIMITS[-1:])
        return out

    def withheld(*reasons: str) -> dict:
        out.update(status="withheld", reasons=list(reasons))
        return out

    if profile.get("age") is not None and profile["age"] < 18:
        return withheld("Energy estimates here are for adults only.")
    if health.get("eating_disorder") == "yes":
        return withheld("No calorie figures are shown where there is an eating disorder. Please work with your care team.")
    sex = profile.get("sex") or ""
    if sex != "male" and health.get("pregnancy") == "yes":
        return withheld("The equation does not apply in pregnancy or breastfeeding. Please ask your doctor or dietitian.")
    if health.get("kidney") == "yes":
        return withheld("With kidney disease, energy and protein need individual advice. Enter your clinician's target if you have one.")

    out["missing"] = [label for key, label in NEEDED.items() if not profile.get(key)]
    asked = {"eating_disorder": "the eating disorder question", "kidney": "the kidney disease question"}
    if sex != "male":
        asked["pregnancy"] = "the pregnancy or breastfeeding question"
    goal = profile.get("goal")
    if goal in ("loss", "gain"):
        asked.update(diabetes="the diabetes question", condition="the medical condition question", medication="the medicines question")
    out["missing"] += [label for key, label in asked.items() if health.get(key) not in ("yes", "no")]
    if out["missing"]:
        return out

    age, height, weight, target_kg = profile["age"], profile["height_cm"], profile["weight_kg"], profile.get("target_kg")
    factor = ACTIVITY[profile["activity"]][0]
    terms = [SEX_TERM[sex]] if sex in SEX_TERM else list(SEX_TERM.values())
    resting = [10 * weight + 6.25 * height - 5 * age + t for t in terms]
    daily = [r * factor for r in resting]
    out.update(status="estimate", resting=_span(resting), daily=_span(daily), protein_g=round(PROTEIN_PER_KG * weight))
    if sex not in SEX_TERM:
        out["reasons"].append("The equation has a male and a female form. You did not say which applies, so a range is shown.")
    if age > 78:
        out["reasons"].append("The equation was studied in people aged 19 to 78, so it is less reliable for you.")

    bmi = lambda kg: kg / (height / 100) ** 2
    change = goal
    if goal == "loss":
        no_deficit = None
        if bmi(weight) < UNDERWEIGHT_BMI:
            no_deficit = "Your current weight is already low for your height"
        elif target_kg and bmi(target_kg) < UNDERWEIGHT_BMI:
            no_deficit = "Your target weight would be too low for your height"
        elif target_kg and target_kg >= weight:
            no_deficit = "Your target weight is not below your current weight"
        elif bmi(weight) < OVERWEIGHT_BMI:
            no_deficit = f"Your BMI is under {OVERWEIGHT_BMI:.0f}, where overweight begins for Indian adults"
        elif health.get("diabetes") == "yes" and health.get("medication") == "yes":
            no_deficit = "Eating less while on diabetes medicines can drop blood sugar too far, so your clinician should set this"
        elif health.get("diabetes") != "yes" and "yes" in (health.get("condition"), health.get("medication")):
            no_deficit = "With a medical condition or medicines, your clinician should set a weight-loss target"
        if no_deficit:
            change = "maintain"
            out["reasons"].append(f"{no_deficit}. No reduction is applied; the figure shown is for keeping your weight.")
    elif goal == "gain" and target_kg and target_kg <= weight:
        change = "maintain"
        out["reasons"].append("Your target weight is not above your current weight, so no increase is applied.")

    if change == "loss":
        floors = [FLOOR[sex]] if sex in SEX_TERM else [FLOOR[k] for k in SEX_TERM]
        target = [min(d, max(d - min(MAX_DEFICIT, MAX_DEFICIT_SHARE * d), f)) for d, f in zip(daily, floors)]
        hit = [f for d, f in zip(daily, floors) if d - min(MAX_DEFICIT, MAX_DEFICIT_SHARE * d) < f]
        if hit:
            limit_text = f"{hit[0]}" if len(set(hit)) == 1 else "1,200 (female) or 1,500 (male)"
            out["reasons"].append(f"The reduction is limited so the figure does not go below {limit_text} kcal, NutriVanta's own caution limit (not a validated medical minimum).")
    elif change == "gain":
        target = [d + min(MAX_SURPLUS, MAX_SURPLUS_SHARE * d) for d in daily]
    else:
        target = daily
    out["target"] = _span(target)
    out["applied_goal"] = change
    if health.get("diabetes") == "yes":
        out["reasons"].append("With diabetes, check any change in how much you eat with your care team. Do not change medicines yourself.")
    return out
