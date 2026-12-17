"""Measures the claim-versus-quote judge and the deterministic guards on labelled pairs, using the real model.

    python tests/eval/judge_eval.py [--one-by-one]

False accepts (a wrong claim judged "supported") are the dangerous error; false rejects only lose an answer.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from nutrivanta.llm import provider_from_env  # noqa: E402
from nutrivanta.answer import MIN_SUPPORT, support  # noqa: E402
from nutrivanta.verify import guard_problem, judge  # noqa: E402

pairs = json.loads((HERE / "judge_pairs.json").read_text(encoding="utf-8"))
provider = provider_from_env()
started = time.time()
size = 1 if "--one-by-one" in sys.argv else 4   # the application judges at most 4 statements at once
verdicts = []
for i in range(0, len(pairs), size):
    verdicts += judge(provider, [(p["claim"], p["source_text"]) for p in pairs[i:i + size]])
print(f"judge time {time.time() - started:.1f}s for {len(pairs)} pairs")

false_accept = false_reject = guard_fa = 0
for p, v in zip(pairs, verdicts):
    guard = guard_problem(p["claim"], p["source_text"])
    wording = support(p["claim"], p["source_text"]) >= MIN_SUPPORT
    accepted = v == "supported" and guard is None and wording
    wrong = accepted != (p["label"] == "supported")
    false_accept += accepted and p["label"] != "supported"
    false_reject += (not accepted) and p["label"] == "supported"
    guard_fa += guard is None and v == "supported" and p["label"] != "supported"
    print(f"{'WRONG' if wrong else 'ok   '} {p['id']} {p['label']:<13} judge={v:<17} guard={guard or '-':<40} wording={'ok' if wording else 'LOW'} {p['kind']}")
neg = sum(p["label"] != "supported" for p in pairs)
pos = len(pairs) - neg
print(f"\nfalse accepts: {false_accept}/{neg}   false rejects: {false_reject}/{pos}")
