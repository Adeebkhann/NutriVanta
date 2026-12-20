"""Tiered, deterministic choice of a day's meals. No weights: each tier is a yes/no or a count, compared in a fixed order.

The order, from the most important:
  Tier 0  hard constraints (Planner.blockers): food pattern, exclusions, excluded cuisines, meal kind, time. Never relaxed here.
  Tier 1  nutrition: only meals with a complete per-serving estimate are counted, and a dish that can be counted comes before one
          that cannot. The counted energy must fall inside the estimate's range (scaled to the share of the day it covers) plus or
          minus ENERGY_BAND, and counted protein must reach PROTEIN_FLOOR of the allowance. Recipe and number of servings are
          chosen together, from the servings in PORTIONS only. A dish family is never used twice in a week while another passes,
          so when the dishes that can be counted run out, uncounted ones follow, and the plan says so.
  Tier 2/3  a main dish with meat, fish or egg for a person who eats them; no dish family twice in a week while another passes
          (a small pool repeats rather than being widened); a preferred region; no near-identical main ingredients in a day; then, in
          order, favourite dish, disliked food, earlier rejections, liked foods, earlier acceptances, ingredients on hand,
          everyday-food rating, preparation time; dishes of the last drafts last. No dish family is ever twice in one day.
A tie after all of this is broken by a seeded hash, so the same request always gives the same day.

The search is a small beam search over (dish, servings) per meal. It is deterministic and uses no solver."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

ENERGY_BAND = 0.10        # the planner's own CLOSE: a day within 10% of the estimate's range is "close"
PROTEIN_FLOOR = 0.90      # counted protein at least 90% of the allowance (the allowance is a recommended intake, not a ceiling)
MEAL_LOW, MEAL_HIGH = 0.5, 1.75   # a meal's energy as a multiple of its share of the day: keeps portions reasonable
OVERLAP_CAP = 0.5         # main-ingredient overlap above which two dishes in one day count as near-identical
PORTIONS = (0.5, 1.0, 1.5, 2.0)
BEAM = 48
TOP_ACCEPT, TOP_PROTEIN, TOP_ENERGY = 24, 8, 8
SIGNALS = ("a favourite dish", "no disliked food", "no earlier rejection", "your preferred region", "foods you like",
           "earlier acceptance", "ingredients you have", "everyday-food rating", "preparation time")
REGION = 3


@dataclass(frozen=True)
class Cand:
    rid: str
    slot: str
    family: str
    main: frozenset
    values: tuple | None       # energy, protein, carbohydrate, fat, fibre per recipe serving; None when not countable
    signals: tuple
    animal: bool               # names meat, fish or egg: a person who eats them gets one such main dish a day
    cls: int                   # 0 new this week and not in the last drafts, 1 new this week, 2 already this week
    asked: bool                # a cuisine was asked for and this dish is not from it
    seen: int                  # how many times its family was in the last drafts (more means more recently overused)
    tie: int


@dataclass(frozen=True)
class State:
    picks: tuple               # ((slot, Cand, servings), ...)
    energy: float
    protein: float
    counted_share: float
    incomplete: int
    families: frozenset
    repeats: int
    recent: int
    region_miss: int
    asked_miss: int            # dishes outside a cuisine the person asked for in so many words (a saved region is only region_miss)
    overlap: int
    meat: int
    acc: tuple
    tie: int


def tie_of(variation: int, slot: str, rid: str) -> int:
    return int(hashlib.sha256(f"{variation}:{slot}:{rid}".encode()).hexdigest()[:12], 16)


class Selector:
    def __init__(self, planner):
        self.p = planner

    # ---- candidates ----------------------------------------------------------------------------------------------

    def signals(self, rid: str, slot: str, prefs: dict) -> tuple:
        p, r = self.p, self.p.library.recipes[rid]
        hist = prefs.get("_hist") or {}
        family = p.family(r)
        indian = prefs["india_first"] and bool(p_indian() & set(r["cuisines"]))
        preferred = bool(set(prefs["preferred_cuisines"]) & set(r["cuisines"]))
        rejected = hist.get("rej_family", {}).get(family, 0) + sum(n for main, n in hist.get("rej_mains", ()) if main and r["_main"] and
                                                                   len(main & r["_main"]) / len(main | r["_main"]) >= 0.6)
        minutes = r["total_minutes"]
        return (int(rid in prefs["favourite_ids"]),
                0 if any(p.names(rid, f) for f in prefs["dislikes"]) else 1,
                -min(3, rejected),
                2 if preferred else 1 if indian else 0,
                sum(p.names(rid, f) for f in prefs["likes"] + prefs["favourites"]),
                min(3, hist.get("acc_family", {}).get(family, 0)),
                sum(p.names(rid, f) for f in prefs["have"]),
                {"everyday": 2, "considerations": 1}.get(r["_quality"]["level"], 0),
                -(8 if not minutes else min(8, minutes // 15)))

    def values(self, rid: str) -> tuple | None:
        e = self.p.library.estimates.get(rid)
        if not e or not e["available"] or e["basis"] != "serving" or not e["per_serving"][0]:
            return None
        v = e["per_serving"]
        return None if any(x is None for x in v[:5]) else tuple(v[:5])

    def eligible(self, slot: str, prefs: dict) -> list[tuple]:
        """(rid, family, main, values, signals) for every dish that passes Tier 0 for this meal. Found once per set of choices."""
        cache = prefs["_cache"]
        if slot not in cache:
            rows = []
            for rid in self.p.pool(slot):
                if self.p.blockers(rid, slot, prefs):
                    continue
                r = self.p.library.recipes[rid]
                rows.append((rid, self.p.family(r), frozenset(r["_main"]), self.values(rid), self.signals(rid, slot, prefs), bool(r.get("animal"))))
            cache[slot] = rows
        return cache[slot]

    def candidates(self, slot: str, prefs: dict, used: dict, avoid: dict, exclude: set, share: float | None, need_numbers: bool) -> tuple[list[Cand], dict]:
        rows = self.eligible(slot, prefs)
        counted = [r for r in rows if r[3] is not None]
        out = []
        for rid, family, main, values, signals, animal in rows:
            if rid in exclude:
                continue
            cls = 2 if used.get(family) else 1 if avoid.get(family) else 0
            out.append(Cand(rid, slot, family, main, values, signals, animal, cls, bool(prefs["preferred_cuisines"]) and signals[REGION] < 2, min(3, avoid.get(family, 0)), tie_of(prefs["variation"], slot, rid)))
        # Within each freshness class a dish whose serving can be counted comes first, so the numbers decide before taste does.
        order = lambda c: (int(c.cls == 2), int(need_numbers and c.values is None), int(c.signals[REGION] == 0), c.cls, c.seen, tuple(-s for s in c.signals), c.tie)
        out.sort(key=order)
        beam = out[:TOP_ACCEPT]
        if need_numbers and share:
            fresh = [c for c in out if c.cls < 2 and c.values]
            beam += sorted(fresh, key=lambda c: (-c.values[1] / c.values[0], c.tie))[:TOP_PROTEIN]
            beam += sorted(fresh, key=lambda c: (abs(c.values[0] - share), c.tie))[:TOP_ENERGY]
        seen, unique = set(), []
        for c in beam:
            if c.rid not in seen:
                seen.add(c.rid)
                unique.append(c)
        return unique, {"eligible": len(rows), "complete": len(counted), "considered": len(unique)}

    # ---- the day ---------------------------------------------------------------------------------------------------

    def choose(self, slots: list[str], fixed: dict, prefs: dict, used: dict, avoid: dict, exclude: dict, eaten: list[str],
               shares: dict[str, float], mid: float | None, protein: float | None, target_range: list | None) -> dict:
        """slots: meals still to choose, in order. fixed: slot -> (rid, servings or None) already settled. exclude: slot -> rids not to pick.
        Returns the best state, the runner-up states, and what each meal had to choose from."""
        need = mid is not None
        meat = prefs["diet"] == "non-vegetarian" and any(s in ("lunch", "dinner") for s in eaten)
        total_share = sum(shares.values()) if shares else 1.0
        low, high = (target_range or [mid, mid]) if need else (None, None)
        pools: dict[str, dict] = {}
        initial = self.start(fixed, prefs, used, avoid, shares, total_share, need)
        states = [initial]
        for slot in slots:
            cands, info = self.candidates(slot, prefs, used, avoid, exclude.get(slot, set()), shares.get(slot), need)
            pools[slot] = info
            nxt = []
            for st in states:
                for c in cands:
                    if c.family in st.families:
                        continue
                    options = [None] if (not need or c.values is None) else [s for s in PORTIONS
                                                                              if MEAL_LOW * shares[slot] <= s * c.values[0] <= MEAL_HIGH * shares[slot]]
                    for servings in options:
                        nxt.append(self.add(st, slot, c, servings, shares, total_share, mid, need))
            if not nxt:   # nothing fits this meal at all: leave it to the caller to report
                continue
            nxt.sort(key=lambda s: self.partial_key(s, mid, total_share, meat))
            states = nxt[:BEAM]
        final = sorted(states, key=lambda s: self.final_key(s, mid, low, high, protein, total_share, meat))
        return {"best": final[0], "ranked": final[:60], "pools": pools, "shares": shares,
                "key": self.final_key(final[0], mid, low, high, protein, total_share, meat), "fixed": initial}

    def start(self, fixed: dict, prefs: dict, used: dict, avoid: dict, shares: dict, total_share: float, need: bool) -> State:
        st = State((), 0.0, 0.0, 0.0, 0, frozenset(), 0, 0, 0, 0, 0, 0, tuple(0 for _ in SIGNALS), 0)
        for slot, (rid, servings) in fixed.items():
            r = self.p.library.recipes[rid]
            family = self.p.family(r)
            cand = Cand(rid, slot, family, frozenset(r["_main"]), self.values(rid), self.signals(rid, slot, prefs), bool(r.get("animal")),
                        2 if used.get(family) else 1 if avoid.get(family) else 0, False, min(3, avoid.get(family, 0)), 0)
            st = self.add(st, slot, cand, servings, shares, total_share, None, need)
        return st

    def add(self, st: State, slot: str, c: Cand, servings, shares: dict, total_share: float, mid, need: bool) -> State:
        counted = need and c.values is not None and servings is not None
        energy = st.energy + (servings * c.values[0] if counted else 0.0)
        protein = st.protein + (servings * c.values[1] if counted else 0.0)
        overlap = st.overlap + sum(1 for _, o, _ in st.picks if c.main and o.main and len(c.main & o.main) / len(c.main | o.main) >= OVERLAP_CAP)
        return State(st.picks + ((slot, c, servings),), energy, protein, st.counted_share + (shares.get(slot, 0.0) if counted else 0.0),
                     st.incomplete + (1 if need and not counted else 0), st.families | {c.family},
                     st.repeats + (c.cls == 2), st.recent + (c.seen if c.cls == 1 else 0), st.region_miss + (c.signals[REGION] == 0), st.asked_miss + c.asked, overlap,
                     st.meat + (c.animal and slot in ("lunch", "dinner")),
                     tuple(a + b for a, b in zip(st.acc, c.signals)), st.tie ^ c.tie)

    def partial_key(self, st: State, mid, total_share: float, meat: bool = False) -> tuple:
        bucket = 0
        if mid and st.counted_share:
            bucket = int(abs(st.energy - mid * st.counted_share / total_share) / (0.05 * mid))
        return (st.repeats, st.asked_miss, st.incomplete, 0 if st.meat or not meat else 1, st.region_miss, st.overlap, bucket, tuple(-a for a in st.acc), st.recent, st.tie)

    def day_status(self, st: State, mid, low, high, protein, total_share: float) -> dict:
        """Where the counted meals stand against the estimate: proportional to the share of the day they cover."""
        if mid is None or not st.counted_share:
            return {"energy_ok": None, "protein_ok": None, "fraction": 0.0, "deviation": None}
        f = st.counted_share / total_share
        energy_ok = low * f * (1 - ENERGY_BAND) <= st.energy <= high * f * (1 + ENERGY_BAND)
        protein_ok = None if not protein else st.protein >= PROTEIN_FLOOR * protein * f
        return {"energy_ok": energy_ok, "protein_ok": protein_ok, "fraction": f, "deviation": (st.energy - mid * f) / (mid * f)}

    def final_key(self, st: State, mid, low, high, protein, total_share: float, meat: bool = False) -> tuple:
        s = self.day_status(st, mid, low, high, protein, total_share)
        dev = 0 if s["deviation"] is None else round(abs(s["deviation"]) * 50)
        return (st.repeats, st.asked_miss, st.incomplete, 0 if s["energy_ok"] in (True, None) else 1, 0 if s["protein_ok"] in (True, None) else 1,
                0 if st.meat or not meat else 1, st.region_miss, st.overlap, tuple(-a for a in st.acc), st.recent, dev, st.tie)


def p_indian() -> frozenset:
    from .planner import INDIAN
    return INDIAN
