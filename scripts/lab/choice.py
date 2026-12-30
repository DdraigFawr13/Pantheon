"""When a skill is the best move: whether it is a choice, or the one button, or never worth a turn.

The hand's plan plays fights, now and then doing something else, and moments are kept from them. At each one
the tested skill and every other move are tried and played on a few times with new dice. The dice of a try are
never the ones the moment holds, so it cannot see what comes.
"""

from __future__ import annotations

import contextlib
import random
import statistics
from collections.abc import Callable, Iterator, Sequence
from copy import copy
from dataclasses import dataclass, field

import balance_sim as bench

from lab import plan as plans
from lab.hand import Hand, character, skill_of
from lab.plan import Plan, fight_skills
from lab.play import FIGHTS, Move, foe_hp, moves_for, over, plain_moves, play, start, worth
from pantheon.engine.own.parts import fight_of
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Ally, Companion, Creature, Npc
from pantheon.engine.timeline import Rules, Simulation

SHOWN = ("1 elite", "2 elites")  # Hard enough to tell hands apart.
PRIMED = 6  # Turns staged after each other skill of the hand.
LOOK_AHEAD = 6  # Turns a try is played on.
FIRST_LOOK, SECOND_LOOK = 6, 24  # Tries of each move, then of the skill and the best other move.
SURE = 2.0  # Standard errors between two moves before one is called better.
PLAIN, CLOSE = 3.0, 0.04  # Half way: so many errors apart, or no further apart than this, is settled.
FIGHTS_SEEN = 40  # Fights of each kind looked through for moments in which the skill can be used.
STRAY = 0.3  # How often the player does something its plan does not say, so that moments differ.
MOSTLY = 0.7  # The same where a skill is only checked: each skill of the hand must set up what others need.


def ready(sim: Simulation, seed: int) -> Simulation:
    """The moment with dice of its own and an empty record, so that a try starts here."""
    sim.rng = RngStreams.from_seed(seed)
    sim.events = []
    return sim


@dataclass
class Moment:
    """One decision in a fight, to be come back to as often as wanted."""

    fight: str
    fresh: Callable[[], Simulation]
    traits: frozenset[str]
    usable: bool  # Whether the engine lets the tested skill be used here.


TRAITS = {
    "a foe is about to strike hard": lambda s: any(f.intent == "heavy" for f in s.fight.standing),
    "a foe is on guard": lambda s: any(f.intent == "guard" for f in s.fight.standing),
    "you are under half HP": lambda s: s.hp * 2 < s.max_hp,
    "several foes stand": lambda s: len(s.fight.standing) > 1,
    "a foe carries a mark or condition": lambda s: any(f.conditions or f.own for f in s.fight.standing),
    "the first foe is one hit from falling": lambda s: s.fight.standing[0].hits_left <= 1,
    "it is the first turn": lambda s: s.fight.exchange == 1,
    "you have something built up": lambda s: bool(s.fight.counts or s.fight.own or s.fight.self_effects),
}


def moments(
    rules: Rules, hand: Hand, plan: Plan, skill_id: str, each: int, stray: float = STRAY
) -> list[Moment]:
    """Moments from every kind of fight, spread over its turns, from fights the plan plays: twice `each` in
    which the skill can be used, if so many come up, and some in which it is refused."""
    found = []
    for n, (name, threats) in enumerate(FIGHTS.items()):
        mine: list[Moment] = []
        for seed in range(1, FIGHTS_SEEN + 1):
            sim = character(rules, hand, seed)
            rnd = random.Random(1000 * n + seed)
            start(sim, threats)
            with contextlib.suppress(Exception):  # A rule that crashes ends the fight; `checks` reports it.
                for moment in _watch(sim, rules, hand, plan, rnd, name, skill_id, stray):
                    mine.append(moment)
            if sum(m.usable for m in mine) >= 4 * each:
                break
        random.Random(n).shuffle(mine)
        found += [m for m in mine if m.usable][: 2 * each]
        found += [m for m in mine if not m.usable][: (each + 1) // 2]
    return found


def situations(rules: Rules, hand: Hand, skill_id: str, count: int) -> list[Moment]:
    """Deterministic prerequisite cases. Never include these in win rates or natural use counts."""
    data = rules.data
    effects = [data.effect_of(e) for e in skill_of(data, skill_id).effects]
    cleanse = any(e and e.kind == "cleanse" for e in effects) or skill_id == "end_all_curses"
    if not cleanse and skill_id not in (
        "slip_the_knot",
        "x_arcanist_counterspell",
        "call_them_back",
        "mana_to_health",
        "take_its_shape",
        "side_by_side",
    ):
        return []
    found = []
    for seed in range(1, count + 1):
        sim = character(rules, hand, seed)
        start(sim, FIGHTS[SHOWN[1]])
        fight, state = fight_of(sim.state), sim.state
        if cleanse:
            state.wounds = state.max_hp // 2
            state.exhausted = True
            state.strains["vigor"] = 2
        elif skill_id == "slip_the_knot":
            fight.foes[1].conditions["blinded"] = 3
        elif skill_id == "x_arcanist_counterspell":
            fight.foes[0].affinity = "flame"
            fight.foes[0].intent = "strike"
        elif skill_id == "take_its_shape":
            state.creatures["cinder-hound"] = Creature(
                name="Cinder Hound", affinity="flame", tier=1, met=1, down=1
            )
        else:
            left = 0 if skill_id == "call_them_back" else 1
            state.npcs.append(
                Npc(id="scout", name="Scout", role="guide", tier=1, disposition="friendly", trust=20, turn=1)
            )
            state.companion = Companion(npc="scout", style="blade", since_day=state.day)
            fight.ally = Ally(npc="scout", name="Scout", style="blade", tier=1, hits_left=left, act="strike")
            if skill_id == "mana_to_health":
                state.wounds = state.max_hp // 2
        found.append(_moment(sim, rules, hand, SHOWN[1], skill_id))
    return found


def staged(rules: Rules, hand: Hand, skill_id: str) -> list[Moment]:
    """Turns set up by hand, for an effect that real fights never showed: two elites with all their HP, after
    each other skill of the hand, on guard, of each affinity, and under each condition many skills leave."""
    found, data, fight = [], rules.data, SHOWN[1]

    def kept(change: Callable[[Simulation], object], seed: int) -> None:
        sim = character(rules, hand, seed)
        start(sim, FIGHTS[fight])
        sim.events = []
        with contextlib.suppress(Exception):  # As in `moments`.
            change(sim)
            for foe in fight_of(sim.state).standing:
                foe.hp = foe.max_hp
            found.append(_moment(sim, rules, hand, fight, skill_id))

    def each_foe(field_: str, value: object) -> Callable[[Simulation], None]:
        def change(sim: Simulation) -> None:
            for foe in fight_of(sim.state).standing:
                setattr(foe, field_, copy(value))

        return change

    for other in fight_skills(rules, hand):
        for seed in range(1, PRIMED + 1):
            kept(lambda s, o=other, n=seed: play(s, moves_for(s, hand.stat, o)[0], random.Random(n)), seed)
    states: list[tuple[str, object]] = [("intent", "guard")]
    states += [("affinity", a) for a in data.affinities.all_named()]
    common = {e.params["condition"] for e in data.effects if e.kind == "condition"} | {"held"}
    common |= {c.id for c in data.conditions if c.applied_by}  # Not those one skill has to itself.
    states += [("conditions", {c: 3}) for c in sorted(common)]
    for n, state in enumerate(states, 1):
        kept(each_foe(*state), n)
    return [m for m in found if m.usable]


def _watch(
    sim: Simulation,
    rules: Rules,
    hand: Hand,
    plan: Plan,
    rnd: random.Random,
    fight: str,
    skill_id: str,
    stray: float,
) -> Iterator[Moment]:
    """Many of a fight's turns, as the plan plays it out and now and then does something else."""
    turns = 0
    while not over(sim) and turns < bench.EXCHANGE_CAP:
        if rnd.random() < 0.6:
            yield _moment(sim, rules, hand, fight, skill_id)
        turns += 1
        if rnd.random() < stray:
            others = [m for s in fight_skills(rules, hand) for m in moves_for(sim, hand.stat, s)[:1]]
            others += [m for _, m in plain_moves(sim, hand.stat)]
            if play(sim, rnd.choice(others), rnd)[0]:
                continue
        plans.step(sim, hand.stat, plan, rnd)


def _moment(sim: Simulation, rules: Rules, hand: Hand, fight: str, skill_id: str) -> Moment:
    """The fight as it stands, kept; the fight itself goes on as if nothing had looked."""
    traits = frozenset(t for t, holds in TRAITS.items() if holds(sim.state))
    kept, sim.events = sim.events, []
    fresh = bench.fresh_copies(sim)
    sim.rules, sim.events = rules, kept
    try:
        moves = moves_for(sim, hand.stat, skill_id)
        usable = any(play(ready(fresh(), 1), move, random.Random(1))[0] for move in moves)
    except Exception:  # Not refused, so `checks` is to look at it.
        usable = True
    return Moment(fight, fresh, traits, usable)


def attempt(
    moment: Moment, hand: Hand, plan: Plan, move: Move, seed: int, ahead: int = LOOK_AHEAD
) -> float | None:
    """The moment played on after `move`, or None if the engine refuses it."""
    sim, rnd = ready(moment.fresh(), seed), random.Random(seed)
    before = foe_hp(sim)
    if not play(sim, move, rnd)[0]:
        return None
    turns = 0
    while not over(sim) and turns < ahead:
        plans.step(sim, hand.stat, plan, rnd)
        turns += 1
    return worth(sim, before)


@dataclass
class Found:
    """What the moments say of one skill."""

    allowed: int = 0  # Moments in which the engine let it be used.
    better: int = 0  # Moments in which it is surely the best move, and surely not.
    worse: int = 0
    gains: list[float] = field(default_factory=list)  # Against the best other move, one for each moment.
    when: list[tuple[frozenset[str], int]] = field(default_factory=list)  # Traits, and 1, 0 or -1.

    @property
    def even(self) -> int:
        return self.allowed - self.better - self.worse


def look(moment: Moment, hand: Hand, plan: Plan, skill_id: str, seed: int) -> tuple[float, int] | None:
    """The skill against the best other move here: its mean gain, and 1 if surely better, -1 if surely
    worse, else 0. None if it cannot be used. The tries that choose the best other move are not the ones
    that compare the two, so luck in the choice does not count against the skill."""
    sim = moment.fresh()
    options: dict[str, list[Move]] = {}
    for held in fight_skills(sim.rules, hand):
        options[held] = moves_for(sim, hand.stat, held)
    for name, move in plain_moves(sim, hand.stat):
        options.setdefault(name, []).append(move)
    best: dict[bool, tuple[float, Move]] = {}
    for name, tried in options.items():
        for move in tried:
            got = [attempt(moment, hand, plan, move, seed + k) for k in range(FIRST_LOOK)]
            if any(g is None for g in got):
                continue
            mean = statistics.fmean(g for g in got if g is not None)
            mine = name == skill_id
            if mine not in best or mean > best[mine][0]:
                best[mine] = (mean, move)
    if True not in best:
        return None
    gaps: list[float] = []
    for k in range(SECOND_LOOK):
        a, b = (attempt(moment, hand, plan, best[mine][1], seed + 1000 + k) for mine in (True, False))
        assert a is not None and b is not None
        gaps.append(a - b)
        if (
            k + 1 == SECOND_LOOK // 2
        ):  # Half way, stop where it is plain which way it goes, or that it is close.
            mean, error = _mean(gaps)
            if abs(mean) > PLAIN * error or abs(mean) + SURE * error < CLOSE:
                break
    mean, error = _mean(gaps)
    return mean, 0 if abs(mean) <= SURE * error else 1 if mean > 0 else -1


def _mean(gaps: Sequence[float]) -> tuple[float, float]:
    """The mean and its standard error."""
    return statistics.fmean(gaps), statistics.stdev(gaps) / len(gaps) ** 0.5


def study(hand: Hand, plan: Plan, skill_id: str, each: int, seen: Sequence[Moment]) -> Found:
    """The skill at `each` moments of every kind of fight in which it can be used."""
    found, used = Found(), dict.fromkeys(FIGHTS, 0)
    for n, moment in enumerate(seen):
        if used[moment.fight] >= each or not moment.usable:
            continue
        got = look(moment, hand, plan, skill_id, 10_000 * (n + 1))
        if got is None:
            continue
        gain, sign = got
        used[moment.fight] += 1
        found.allowed += 1
        found.gains.append(gain)
        found.better += sign == 1
        found.worse += sign == -1
        found.when.append((moment.traits, sign))
    return found


def best_when(found: Found, least: int = 5) -> str:
    """The trait of a moment that most lifts how often the skill is surely the best move."""
    top, words = 0.0, ""
    for trait in TRAITS:
        inside = [s == 1 for t, s in found.when if trait in t]
        outside = [s == 1 for t, s in found.when if trait not in t]
        if len(inside) < least or len(outside) < least:
            continue
        a, b = statistics.fmean(inside), statistics.fmean(outside)
        if abs(a - b) > top:
            top = abs(a - b)
            words = f"{trait}: {a:.0%}, otherwise {b:.0%}"
    return words
