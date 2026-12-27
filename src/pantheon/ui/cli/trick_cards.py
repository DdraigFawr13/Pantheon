"""What a trick in a fight would do, before it rolls (MF16.S2, D-254; docs/specs/tricks.md).

The four results come from the commit's own code, run on a copy of the fight (`fight_tricks.land`, GAME-02),
so the card names the foes that would still attack and how hard.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine import fight_tricks
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.fight_tricks import FightTrick
from pantheon.engine.rng import RngStreams
from pantheon.engine.skill_growth import QUICK
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import trick_price
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import Card, card, listed
from pantheon.world.schemas import GameData, Skill

type Attackers = Callable[[GameState], list[Foe]]


def is_trick(check: dict[str, Any] | None) -> bool:
    return bool(check) and check is not None and check.get("move") == fight_tricks.MOVE


def trick_card(
    state: GameState, rules: Rules, check: dict[str, Any], attackers: Attackers, first: Sequence[str]
) -> Card:
    """The bullets under a trick. `attackers` says which foes would attack in a state, and `first` is what
    else in the fight changes this move."""
    trick, data = FightTrick.model_validate(check["trick"]), rules.data
    assert state.fight is not None
    foe = next((f for f in state.fight.standing if f.id == check.get("target")), None)
    skill = skill_data(state, data, check.get("skill"))
    done, *second = [_does(data, result, under, foe) for result, under in fight_tricks.parts(trick)]
    now = attackers(state)
    safe = ", and no attack reaches you this turn" if now else ""
    quick = bool((check.get("grown") or {}).get("quick"))
    cost = _at_a_cost(state, rules, trick, check, now, attackers)
    works = [f"If it works: {done}{safe}.", *(f"On a Triumph also: {also}." for also in second)]
    if quick:  # The foes attack whatever the roll, unless the trick itself stops them (D-258).
        works = [f"If it works, even at a cost: {done}{cost}.", *works[1:]]
    turn = "It takes your turn."
    if quick and data.skill_growth is not None:
        turn = f"{data.skill_growth.way(QUICK).name}: you still make your move this turn, before they attack."
    does = [
        *first,
        *filter(None, [_fit(trick)]),
        *works,
        *([] if quick else [f"At a cost: it works{cost}."]),
        f"If it fails: nothing happens{f', and {_attack(now)} you' if now else ''}.",
        *_price(state, data, check),
        f"{turn} {_once(data, trick, skill)} once a fight.",
    ]
    return card("", does)


def _fit(trick: FightTrick) -> str:
    """What speaks for the idea and against it, and never a grade (D-259)."""
    graded = trick.graded
    assert graded is not None
    if graded.first:
        return "Rewording it doesn't make it easier."
    against = " and ".join(graded.against)
    if graded.helps:
        return f"{graded.helps} helps{f', but {against}' if against else ''}."
    return f"{against[0].upper()}{against[1:]}." if against else ""


def _does(data: GameData, result: str, under: str | None, foe: Foe | None) -> str:
    """What one result does, for whom and how long."""
    row = fight_tricks.rules(data).results[result]
    if under is not None:
        return f"you all fight on [[ground_{under}|{data.grounds[under].name.lower()}]] from now on"
    if foe is None or not row.on_foe:
        return row.card
    turns = row.lasts[foe.threat] - 1  # type: ignore[index]  # This turn is counted, and nobody attacks in it.
    now = row.now
    if row.condition is not None:
        now = f"is [[{row.condition}|{now.removeprefix('is ')}]]"
    return f"{foe.name} {now} for the next {'turn' if turns == 1 else f'{turns} turns'}"


def _attack(foes: Sequence[Foe]) -> str:
    return f"{listed([f.name for f in foes])} still attack{'s' if len(foes) == 1 else ''}"


def _at_a_cost(
    state: GameState,
    rules: Rules,
    trick: FightTrick,
    check: dict[str, Any],
    now: Sequence[Foe],
    attackers: Attackers,
) -> str:
    """Who would attack all the same, each as hard as the result leaves it."""
    if not now:
        return ""
    sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
    _, stops = fight_tricks.land(sim, trick, check.get("target"), check.get("skill"), Outcome.SUCCESS_AT_COST)
    after = [] if stops >= 100 else attackers(sim.state)
    if not after:
        return ", and no attack reaches you this turn"
    was = {f.id: blow_percent(state, rules.data, f) for f in now}
    less = [f.name for f in after if blow_percent(sim.state, rules.data, f) < was.get(f.id, 0)]
    half = f", {listed(less)} with half the damage" if less else ""
    return f", but {_attack(after)} you{half}"


def _price(state: GameState, data: GameData, check: dict[str, Any]) -> list[str]:
    cost = trick_price(state, data, check)
    return [f"It costs {cost}, whatever you roll."] if cost else []


def _once(data: GameData, trick: FightTrick, skill: Skill | None) -> str:
    """What a trick that works uses up."""
    thing, row = fight_tricks.called(trick), fight_tricks.rules(data).results[trick.result]
    used = [f"the {thing}" if thing else "", skill.name if skill is not None else "", row.used]
    said = listed([u for u in used if u])
    return f"{said[0].upper()}{said[1:]} each work"
