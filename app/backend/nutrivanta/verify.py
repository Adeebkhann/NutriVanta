"""Checks that a statement is supported by the quote it cites.

Two layers, neither a proof of meaning:
1. Deterministic guards: wording overlap, numbers, added negation, added certainty, lost hedging.
2. A separate model call that sees only the claim and the quote (not the question, not other passages) and must
   say whether the quote supports the claim. Only "supported" passes. Its accuracy is measured with labelled pairs
   in tests/eval/judge_pairs.json; it can still be wrong.
"""
from __future__ import annotations

import re

from .llm import Provider

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "reason": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["supported", "partly_supported", "not_supported", "contradicted"]},
                },
                "required": ["id", "reason", "verdict"],
            },
        },
    },
    "required": ["verdicts"],
}

JUDGE_SYSTEM = """You are a strict fact checker. For each item you get a claim and the source text it cites.
Decide only from the source text. Ignore everything you know yourself.

Verdicts:
- supported: the source text states the claim, or it follows directly from it, with the same strength and nothing added.
- partly_supported: some of the claim is in the source text, but part of it is not.
- not_supported: the source text does not say it, or says it about a different group, place or amount.
- contradicted: the source text says the opposite, reverses a negation, or the claim states as certain something the
  source text only reports as an association or possibility.

Any added fact, number, advice, cause, group of people or amount makes it at most partly_supported.
Give a short reason first, then the verdict."""

_NEGATORS = r"\b(not|no|never|none|neither|nor|without|cannot|can't|isn't|aren't|doesn't|don't|negligible|unable)\b"
_CERTAIN = r"\b(cures?|prevents?|guarantees?|always|every|all|never|proven|proves?|eliminates?|ensures?|must|only)\b"
_HEDGE = r"\b(may|might|could|suggests?|suggested|associated|association|linked|possible|possibly|probably|likely|appears?|indicates?|tend|tends)\b"
_CAUSAL = r"\b(causes?|leads? to|reduces?|lowers?|prevents?|improves?|increases?|decreases?|protects?|cures?|treats?)\b"


def guard_problem(statement: str, quote: str) -> str | None:
    """Cheap, deterministic reasons to drop a statement."""
    s, q = statement.lower(), quote.lower()
    added_negation = set(re.findall(_NEGATORS, s)) - set(re.findall(_NEGATORS, q))
    if added_negation:
        return "adds a negation the quote does not have"
    added_certainty = set(re.findall(_CERTAIN, s)) - set(re.findall(_CERTAIN, q))
    if added_certainty:
        return "states something more strongly than the quote"
    if re.search(_HEDGE, q) and not re.search(_HEDGE, s) and re.search(_CAUSAL, s) and not re.search(_CAUSAL, q):
        return "turns an association or possibility into a cause"
    return None


def judge(provider: Provider, pairs: list[tuple[str, str]]) -> list[str]:
    """One verdict per (claim, quote). A missing or malformed verdict counts as not_supported."""
    if not pairs:
        return []
    items = [{"id": i, "claim": claim, "source_text": quote} for i, (claim, quote) in enumerate(pairs)]
    import json
    reply = provider.generate(JUDGE_SYSTEM, json.dumps({"items": items}, ensure_ascii=False), JUDGE_SCHEMA)
    out = ["not_supported"] * len(pairs)
    for verdict in (reply.get("verdicts") if isinstance(reply, dict) else None) or []:
        if isinstance(verdict, dict) and type(verdict.get("id")) is int and 0 <= verdict["id"] < len(pairs) \
                and verdict.get("verdict") in ("supported", "partly_supported", "not_supported", "contradicted"):
            out[verdict["id"]] = verdict["verdict"]
    return out
