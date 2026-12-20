"""Forty synthetic profiles for planner evaluation. Made-up people only; nothing here is real health data.

Every profile has answered the health questions with "no", so an energy estimate exists, and then varies the choices that
decide which dishes may be planned: food pattern, goal, region, exclusions, time limit, meals eaten, and keto."""
from __future__ import annotations

NO = dict.fromkeys(("allergy", "intolerance", "condition", "medication", "pregnancy", "diabetes", "kidney", "eating_disorder"), "no")
SLOTS4 = ["breakfast", "lunch", "snack", "dinner"]
TIMES = {"breakfast": "08:00", "lunch": "13:00", "snack": "17:00", "dinner": "20:00"}

# id, diet, eggs, sex, age, height, weight, target_kg, goal, activity, regions, cuisines, excluded cuisines, exclusions, dislikes,
# max_minutes, slots, keto, favourite foods
ROWS = [
    ("p01", "vegetarian", False, "female", 34, 160, 70, 62, "loss", "light", ["North"], [], [], [], [], 0, SLOTS4, False, []),
    ("p02", "vegetarian", False, "male", 41, 172, 82, 74, "loss", "sedentary", ["West"], [], [], ["peanut"], ["bhindi"], 0, SLOTS4, False, []),
    ("p03", "vegetarian", False, "female", 27, 158, 52, 56, "gain", "moderate", ["East"], [], [], [], [], 0, SLOTS4, False, ["paneer"]),
    ("p04", "vegetarian", False, "male", 29, 178, 70, None, "maintain", "active", [], ["North Indian"], [], [], ["mushroom"], 0, SLOTS4, False, []),
    ("p05", "vegetarian", False, "female", 52, 155, 66, 60, "loss", "light", ["Bhopali", "Malwa", "North"], [], ["South Indian"], [], [], 0, SLOTS4, False, []),
    ("p06", "vegetarian", False, "male", 36, 169, 90, 78, "loss", "moderate", ["Punjabi"], [], [], ["onion", "garlic"], [], 0, SLOTS4, False, []),
    ("p07", "vegetarian", False, "female", 31, 162, 58, None, "maintain", "light", ["Gujarati"], [], [], ["dairy"], [], 0, SLOTS4, False, []),
    ("p08", "vegetarian", False, "male", 45, 175, 76, None, "maintain", "sedentary", [], [], [], ["gluten"], [], 0, SLOTS4, False, []),
    ("p09", "vegetarian", False, "female", 38, 165, 74, 66, "loss", "sedentary", ["South"], [], [], [], ["brinjal"], 0, SLOTS4, False, []),
    ("p10", "vegetarian", False, "male", 23, 181, 64, 70, "gain", "active", ["Maharashtrian"], [], [], [], [], 0, SLOTS4, False, ["chickpea"]),
    ("p11", "vegetarian", False, "female", 47, 152, 61, None, "maintain", "light", ["Bengali"], [], [], [], [], 0, ["breakfast", "lunch", "dinner"], False, []),
    ("p12", "vegetarian", False, "male", 55, 168, 84, 76, "loss", "light", ["Rajasthani"], [], [], ["soy"], [], 0, SLOTS4, False, []),
    ("p13", "vegetarian", False, "female", 26, 163, 55, None, "maintain", "moderate", [], ["Italian"], [], [], [], 0, SLOTS4, False, []),
    ("p14", "vegetarian", False, "male", 33, 174, 80, 72, "loss", "very_active", ["North"], [], [], [], [], 30, SLOTS4, False, []),
    ("p15", "vegetarian", True, "female", 30, 161, 63, None, "maintain", "light", ["North"], [], [], [], [], 0, SLOTS4, False, []),
    ("p16", "vegetarian", True, "male", 39, 176, 88, 80, "loss", "moderate", ["Bengali"], [], [], [], ["cauliflower"], 0, SLOTS4, False, []),
    ("p17", "vegetarian", True, "female", 24, 157, 49, 53, "gain", "active", [], [], [], ["peanut"], [], 0, SLOTS4, False, []),
    ("p18", "vegetarian", True, "male", 50, 170, 79, None, "maintain", "sedentary", ["Gujarati"], [], [], [], [], 60, SLOTS4, False, []),
    ("p19", "vegetarian", True, "female", 43, 159, 72, 64, "loss", "light", ["West"], [], [], [], [], 0, ["breakfast", "lunch", "dinner"], False, []),
    ("p20", "vegetarian", True, "male", 28, 180, 72, None, "maintain", "moderate", [], ["Indian"], [], [], [], 0, SLOTS4, False, []),
    ("p21", "vegan", False, "female", 35, 164, 68, 60, "loss", "light", ["South"], [], [], [], [], 0, SLOTS4, False, []),
    ("p22", "vegan", False, "male", 32, 177, 75, None, "maintain", "active", ["North"], [], [], [], [], 0, SLOTS4, False, []),
    ("p23", "vegan", False, "female", 49, 156, 59, None, "maintain", "sedentary", [], [], [], ["soy"], [], 0, SLOTS4, False, []),
    ("p24", "vegan", False, "male", 25, 183, 70, 76, "gain", "very_active", ["West"], [], [], ["peanut"], [], 0, SLOTS4, False, []),
    ("p25", "vegan", False, "female", 40, 160, 77, 68, "loss", "moderate", ["East"], [], [], [], ["mushroom"], 30, SLOTS4, False, []),
    ("p26", "non-vegetarian", True, "male", 37, 175, 85, 77, "loss", "light", ["North"], [], [], [], [], 0, SLOTS4, False, []),
    ("p27", "non-vegetarian", True, "female", 29, 162, 57, None, "maintain", "moderate", ["Bengali"], [], [], [], [], 0, SLOTS4, False, []),
    ("p28", "non-vegetarian", True, "male", 46, 171, 92, 80, "loss", "sedentary", [], [], [], ["peanut"], [], 0, SLOTS4, False, []),
    ("p29", "non-vegetarian", True, "female", 33, 158, 51, 55, "gain", "light", ["South"], [], [], [], [], 0, SLOTS4, False, []),
    ("p30", "non-vegetarian", True, "male", 27, 182, 78, None, "maintain", "active", ["Punjabi"], [], [], [], [], 0, SLOTS4, False, ["chicken"]),
    ("p31", "non-vegetarian", True, "female", 54, 154, 68, 60, "loss", "light", ["Goan"], [], [], [], [], 0, ["breakfast", "lunch", "dinner"], False, []),
    ("p32", "vegetarian", False, "male", 35, 173, 78, None, "maintain", "moderate", ["North"], [], [], [], [], 30, ["lunch", "dinner"], False, []),
    ("p33", "vegetarian", False, "female", 42, 161, 69, 63, "loss", "light", [], [], [], ["onion", "garlic", "potato"], [], 0, SLOTS4, False, []),
    ("p34", "vegetarian", False, "male", 60, 166, 73, None, "maintain", "sedentary", ["Gujarati"], [], [], [], [], 60, SLOTS4, False, []),
    ("p35", "vegetarian", False, "female", 22, 165, 60, None, "maintain", "active", ["Punjabi", "Rajasthani"], [], [], [], ["cabbage"], 0, SLOTS4, False, []),
    ("p36", "vegetarian", False, "male", 44, 176, 95, 82, "loss", "moderate", ["West"], [], ["South Indian"], [], [], 0, SLOTS4, False, []),
    ("p37", "vegetarian", False, "female", 37, 159, 64, None, "maintain", "light", ["Kashmiri"], [], [], [], [], 0, SLOTS4, False, []),
    ("p38", "vegetarian", False, "male", 31, 170, 68, None, "maintain", "moderate", [], [], [], [], [], 0, SLOTS4, True, []),
    ("p39", "vegetarian", True, "female", 36, 163, 66, None, "maintain", "light", [], [], [], [], [], 0, SLOTS4, True, []),
    ("p40", "vegetarian", False, "female", 58, 150, 62, None, "maintain", "sedentary", ["Odia"], [], [], [], [], 0, SLOTS4, False, []),
]


def profile(row: tuple) -> dict:
    (pid, diet, eggs, sex, age, height, weight, target_kg, goal, activity, regions, cuisines, barred, exclusions, dislikes,
     minutes, slots, keto, favourites) = row
    return {"display_name": pid, "diet": diet, "eggs": eggs, "everyday": not keto, "max_minutes": minutes, "no_exclusions": not exclusions,
            "cuisines": cuisines, "favourite_foods": favourites, "favourite_dishes": [], "dislikes": dislikes, "exclusions": exclusions,
            "age": age, "sex": sex, "height_cm": height, "weight_kg": weight, "target_kg": target_kg, "goal": goal, "activity": activity,
            "clinician_kcal": None, "location": "", "regions": regions, "excluded_cuisines": barred, "keto": keto, "make_ahead": False,
            "pantry": [], "health": dict(NO), "times": dict(TIMES), "slots": list(slots)}


PROFILES = [profile(row) for row in ROWS]
assert len(PROFILES) == 40 and len({p["display_name"] for p in PROFILES}) == 40
