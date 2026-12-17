"""A saved profile's restrictions, applied to the things that are not the recipe library: Ask NutriVanta's suggestion
tables and the older demonstration dishes. Looking a food up by name is never hidden; only suggestions are."""
from __future__ import annotations

from dataclasses import dataclass

from .planner import DAIRY_WORDS, PLANT, Food, phrase

# Answer tables that put foods or dishes forward, as opposed to reporting the ones a person named.
SUGGESTIONS = {"rank", "rank_groups", "variants", "substitute"}
LEFT_OUT = "Some entries were left out because of your saved food pattern or the foods you never include."


@dataclass
class Person:
    diet: str
    eggs: bool
    exclusions: list[str]
    allowed: set[str]  # recipe ids of the library that the profile leaves in

    def reasons(self, name: str) -> list[str]:
        """Why a food or dish of this name is not to be suggested."""
        out = []
        for text in self.exclusions:
            food = Food(text)
            if food.in_line(phrase(PLANT.sub(" ", name) if food.dairy else name)):
                out.append(f"Names {text}, which you never include.")
        if self.diet == "vegan":
            plain = phrase(PLANT.sub(" ", name))
            if any(phrase(word) <= plain for word in (*DAIRY_WORDS, "egg", "honey")):
                out.append("Is not vegan by its name.")
        return out


def restrict(block: dict, person: Person) -> dict | None:
    """The block without the rows the person must not be offered. None when nothing is left to suggest."""
    if block["kind"] not in SUGGESTIONS:
        return block
    # The first row of a substitute table is the food that was asked about.
    keep = [row for i, row in enumerate(block["rows"])
            if (block["kind"] == "substitute" and i == 0)
            or not any(person.reasons(cell) for cell in row if isinstance(cell, str))]
    if len(keep) == len(block["rows"]):
        return block
    if len(keep) <= (1 if block["kind"] == "substitute" else 0):
        return None
    return {**block, "rows": keep, "summary": f"{LEFT_OUT} The rest are in the table.", "notes": [LEFT_OUT, *block["notes"]]}
