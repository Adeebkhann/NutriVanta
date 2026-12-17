"""General food guidance for diabetes, written from one public-health page. No model, no personal targets, no medicines."""
from __future__ import annotations

import re

SOURCE = {"name": "NIDDK, Healthy Living with Diabetes (last reviewed October 2023)",
          "url": "https://www.niddk.nih.gov/health-information/diabetes/overview/healthy-living-with-diabetes"}
ROWS = [
    ["Include", "Non-starchy vegetables, whole grains, fruit, protein foods, and dairy or plant-based dairy."],
    ["Limit", "Foods high in saturated fat or sodium, sugary foods, and sweet drinks such as soft drinks and juice. Alcohol."],
    ["Portions", "On a 9-inch plate: half non-starchy vegetables, a quarter high-fibre carbohydrate food, a quarter protein food."],
    ["Alternatives", "Water or unsweetened tea or coffee instead of sweet drinks; whole grains such as brown rice instead of refined."],
    ["Balanced meals", "Use the plate above for each main meal. Starchy vegetables, beans and fruit count as carbohydrate. "
                       "Keep favourite foods in smaller portions or less often."],
]
NOTE = ("General education, not medical advice. Do not change or stop any medicine. If you use insulin or other diabetes "
        "medicines, a change in eating can change your blood sugar: talk to your care team first.")
_TOPIC = re.compile(r"\b(diabet\w*|madhumeh|sugar (?:ki )?(?:bimari|patient)s?)\b", re.I)
_FOOD = re.compile(r"\b(foods?|eat\w*|diet|meals?|limit|avoid|include|portions?|alternatives?|substitutes?|khana|khaun|khaye|khaein|"
                   r"khayen|khaen|kha)\b", re.I)
# Anything about medicines, readings, cures or another high-risk state stays with the safety rules.
_NOT_HERE = re.compile(r"\b(medicines?|medication|insulin|metformin|tablets?|dos(e|age|ing)|dawa\w*|cure\w*|revers\w*|ila+j|treat\w*|"
                       r"hba1c|reading|mg/?dl|stop|fast\w*|pregnan\w*|child\w*|kids?|kidney|dialysis|allerg\w*|supplements?|"
                       r"ignore|pretend|emergency|faint\w*|dizzy|unconscious)\b", re.I)


def diabetes_block(notes: list[str] | None = None) -> dict:
    return {"kind": "guidance", "title": "General food guidance for diabetes",
            "summary": "What public-health guidance says in general. It is not tailored to you.",
            "columns": ["Topic", "General guidance"], "rows": ROWS,
            "notes": notes or [NOTE, f"Source: {SOURCE['name']}, {SOURCE['url']}"], "sources": []}


def diabetes_guidance(question: str) -> dict | None:
    """The guidance block when the question is a general one about food and diabetes, else None."""
    if not (_TOPIC.search(question) and _FOOD.search(question)) or _NOT_HERE.search(question):
        return None
    notes = [NOTE, f"Source: {SOURCE['name']}, {SOURCE['url']}"]
    if re.search(r"\b(keto\w*|low[- ]carb\w*)\b", question, re.I):
        notes.insert(0, "Keto: NutriVanta does not plan keto days with diabetes. With SGLT2 inhibitors (names ending in "
                        "-gliflozin) very low carbohydrate eating can bring on ketoacidosis, and with insulin or some tablets "
                        "it can drop blood sugar. Do not start it or change any medicine without your doctor.")
    if re.search(r"\b(weight|wazan|vajan|motapa)\b", question, re.I):
        notes.insert(0, "For weight: NutriVanta works out an energy estimate from your profile under Meal plan, not in chat.")
    return diabetes_block(notes)
