"""How a hand is best played, found by trying, so that nobody writes a plan for each new skill.

A plan is a list of rules, best first: a skill or a plain move, and when to use it. The search starts from the
habit in `START`, changes one rule at a time, and keeps a change that does better in the same fights with the
same dice. It is quick, not perfect: `docs/skill-testing.md` says how it compares with plans written by hand.
"""

from __future__ import annotations

import random
import statistics
from collections.abc import Callable, Sequence
from functools import cache

import balance_kits

from lab import play
from lab.hand import FIGHT_FORMS, GUARDS, Hand, character, skill_of
from lab.play import PLAIN_ATTACK, PLAIN_GUARD, Move
from pantheon.engine import effects
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rules, Simulation

Rule = tuple[str, str]  # What to use, and when: a key of WHEN.
Plan = tuple[Rule, ...] | str  # Its rules, or the name of a kit whose own hand-written plan is played.


def _built(s: GameState) -> int:
    assert s.fight is not None
    return max([0, *s.fight.counts.values(), *(v for v in s.fight.own.values() if v <= 9)])


def _marked(s: GameState) -> bool:
    assert s.fight is not None
    foe = next(iter(s.fight.reachable), None)
    return foe is not None and bool(any(foe.conditions.values()) or foe.own)


def _danger(s: GameState) -> bool:
    """A heavy blow is coming and nothing is done about it yet: a second move follows a step that did it."""
    assert s.fight is not None
    return not s.fight.extra_move and any(f.intent == "heavy" for f in s.fight.reachable)


def _spent(s: GameState) -> int:
    """What must be built up before letting it go fells the first foe, 3 at most."""
    assert s.fight is not None
    return min(3, s.fight.reachable[0].hits_left - 1) if s.fight.reachable else 0


WHEN: dict[str, Callable[[GameState], bool]] = {
    "always": lambda s: True,
    "a heavy blow is coming": _danger,
    "no heavy blow is coming": lambda s: not _danger(s),
    "no foe strikes": lambda s: all(f.intent == "guard" for f in s.fight.reachable),
    "the foe is marked": _marked,
    "the foe is unmarked": lambda s: not _marked(s),
    "the foe needs 2 hits": lambda s: any(f.hits_left >= 2 for f in s.fight.reachable[:1]),
    "nothing is up or waiting": lambda s: not (s.fight.self_effects or _built(s) or effects.waiting(s.fight)),
    "something waits to land": lambda s: bool(effects.waiting(s.fight)),
    "enough is built to fell it": lambda s: 0 < _spent(s) <= _built(s),
    "too little is built to fell it": lambda s: _built(s) < _spent(s),
    "2 are built": lambda s: _built(s) >= 2,
    "under 2 are built": lambda s: _built(s) < 2,
    "several foes stand": lambda s: len(s.fight.standing) > 1,
    "under half HP": lambda s: s.hp * 2 < s.max_hp,
}  # type: ignore[union-attr]
TUNED_ON = ("1 elite", "2 elites", "3 minions")
ROUNDS = 12  # Changes tried for each skill of the hand, and as many again for the plain moves.
QUICK, FULL = 4, 16  # Seeds of each fight: a change that loses the quick look is dropped.
FINAL = range(2001, 2041)  # New seeds that settle between the plan found, the habit and a kit's own plan.


def fight_skills(rules: Rules, hand: Hand) -> list[str]:
    return [s for s in hand.skills if skill_of(rules.data, s).form in FIGHT_FORMS]


def start_plan(rules: Rules, hand: Hand) -> tuple[Rule, ...]:
    """The habit every search starts from: mend when hurt, guard from a heavy blow, otherwise attack."""
    held = {s: str(skill_of(rules.data, s).form) for s in fight_skills(rules, hand)}
    return (
        *((s, "under half HP") for s, f in held.items() if f == "mend"),
        *((s, "a heavy blow is coming") for s, f in held.items() if f == "move"),
        *((s, "a heavy blow is coming") for s, f in held.items() if f in GUARDS),
        (PLAIN_GUARD, "a heavy blow is coming"),
        *((s, "the foe is unmarked") for s, f in held.items() if f == "bind"),
        *((s, "always") for s, f in reversed(held.items()) if f in ("bolt", "strike")),
    )


def moves_of(sim: Simulation, stat: str, plan: Plan) -> list[Move]:
    """The plan's moves for this turn, best first; the last two are plain, and one is always allowed."""
    plain = dict(reversed(play.plain_moves(sim, stat)))
    if isinstance(plan, str):
        kit = next(k for k in balance_kits.KITS if k.name == plan)
        return [*kit.policy(sim, stat, "fight"), plain[PLAIN_ATTACK], plain[PLAIN_GUARD]]
    found = [
        plain[name] if name in plain else play.moves_for(sim, stat, name)[0]
        for name, when in plan
        if WHEN[when](sim.state)
    ]
    return [*found, plain[PLAIN_ATTACK], plain[PLAIN_GUARD]]


def step(sim: Simulation, stat: str, plan: Plan, rnd: random.Random) -> None:
    for move in moves_of(sim, stat, plan):
        if play.play(sim, move, rnd)[0]:
            return
    raise AssertionError("no move was accepted")  # pragma: no cover  (one plain move always is)


def fight(rules: Rules, hand: Hand, plan: Plan, name: str, seed: int) -> tuple[float, bool]:
    """One whole fight: how it went (`play.worth`), and whether it was won."""
    sim, rnd = character(rules, hand, seed), random.Random(seed)
    play.start(sim, play.FIGHTS[name])
    sim.events = []
    before, turns = play.foe_hp(sim), 0
    while not play.over(sim) and turns < play.bench.EXCHANGE_CAP:
        step(sim, hand.stat, plan, rnd)
        turns += 1
    return play.worth(sim, before), play.won(sim)


def score(rules: Rules, hand: Hand, plan: Plan, seeds: Sequence[int]) -> float:
    return statistics.fmean(fight(rules, hand, plan, f, s)[0] for f in TUNED_ON for s in seeds)


def _changed(plan: tuple[Rule, ...], names: Sequence[str], rnd: random.Random) -> tuple[Rule, ...]:
    rows, kind = list(plan), rnd.random()
    at = rnd.randrange(len(rows)) if rows else 0
    if kind < 0.35 and rows:  # Another moment for a rule.
        rows[at] = (rows[at][0], rnd.choice(list(WHEN)))
    elif kind < 0.6 and len(rows) > 1:  # Another place.
        rows.insert(rnd.randrange(len(rows)), rows.pop(at))
    elif kind < 0.75 and rows:
        rows.pop(at)
    else:
        rows.insert(rnd.randrange(len(rows) + 1), (rnd.choice(names), rnd.choice(list(WHEN))))
    return tuple(rows)


_TUNED: dict[tuple[int, Hand], tuple[Rules, Plan]] = {}


def tuned(rules: Rules, hand: Hand) -> Plan:
    """The best plan the search finds for the hand; found once for each, since skills share hands."""
    key = (id(rules), hand)
    if key not in _TUNED:
        _TUNED[key] = (rules, _tune(rules, hand))
    return _TUNED[key][1]


def _tune(rules: Rules, hand: Hand) -> Plan:
    rnd, names = random.Random("|".join(hand.skills)), [*fight_skills(rules, hand), PLAIN_ATTACK, PLAIN_GUARD]
    quick, rest = range(1001, 1001 + QUICK), range(1001 + QUICK, 1001 + FULL)

    @cache
    def looked(plan: Plan) -> float:
        return score(rules, hand, plan, quick)

    @cache
    def whole(plan: Plan) -> float:
        return (QUICK * looked(plan) + (FULL - QUICK) * score(rules, hand, plan, rest)) / FULL

    best = start_plan(rules, hand)
    for _ in range(ROUNDS * (1 + len(names) - 2)):
        other = _changed(best, names, rnd)
        if rnd.random() < 0.3:
            other = _changed(other, names, rnd)
        if other != best and looked(other) > looked(best) - 0.02 and whole(other) > whole(best):
            best = other
    tried: list[Plan] = [best, start_plan(rules, hand), *([hand.kit] if hand.kit else [])]
    return max(dict.fromkeys(tried), key=lambda plan: score(rules, hand, plan, FINAL))


def said(rules: Rules, plan: Plan) -> str:
    """The plan in words, for the report."""
    if isinstance(plan, str):
        return f"as the kit {plan} is played"
    names = {s.id: s.name for s in rules.data.skills}
    return "; ".join(f"{names.get(n, n)} when {w}" if w != "always" else names.get(n, n) for n, w in plan)
