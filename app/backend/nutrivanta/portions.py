"""One portion's share of a recipe's ingredients. Only amounts that can be read with certainty are rescaled."""
from __future__ import annotations

import re

from .serving import QUANTITY, number, parse


def _amount(value: float) -> str:
    """Two significant figures: exact enough to cook with, and never rounded to zero."""
    return f"{value:.0f}" if value >= 10 else f"{float(f'{value:.2g}'):g}"


def _grams(value: float) -> float:
    return round(value) if value >= 10 else float(f"{value:.2g}")


def scaled_text(line: str, factor: float) -> str | None:
    """The line with its leading amount rescaled, or None when another amount in it would be left unscaled."""
    # A bracketed figure ("(400 g)") restates the whole-recipe amount, so it is dropped; grams are shown separately.
    text = re.sub(r"\s*\([^)]*[\d½¼¾⅓⅔⅛][^)]*\)", "", line.replace("⁄", "/")).strip()
    match = QUANTITY.match(text)
    if not match or not re.match(r"[\d½¼¾⅓⅔⅛]", match.group(1)):
        return None
    rest = text[match.end():]
    # "1-inch piece" is a size, not a count; "1 cup plus 2 tbsp" has a second amount.
    if rest.startswith("-") or re.match(r"(?:inch|cm)\b", rest, re.I) or re.search(r"[\d½¼¾⅓⅔⅛]", rest):
        return None
    amount = _amount(number(match.group(1)) * factor)
    if match.group(2):
        amount += f" to {_amount(number(match.group(2)) * factor)}"
    return f"{amount} {rest}"


def portion_ingredients(lines: list[str], rows: list[dict], factor: float) -> list[dict]:
    """kind: scaled, grams (only the weight is reliable), unmeasured (no amount in the recipe) or whole (not rescaled)."""
    weights = {r["ingredient"]: r["grams"] for r in rows}
    out = []
    for line in lines:
        grams = weights.get(line)
        grams = None if grams is None else _grams(grams * factor)
        text = scaled_text(line, factor)
        if text:
            out.append({"text": text, "grams": grams, "kind": "scaled"})
        elif grams is not None:
            out.append({"text": parse(line)["name"] or line, "grams": grams, "kind": "grams"})
        else:
            out.append({"text": line, "grams": None, "kind": "whole" if re.search(r"[\d½¼¾⅓⅔⅛]", line) else "unmeasured"})
    return out
