"""What each affinity has that no other does (MP3, D-199; docs/specs/affinity-own.md).

A row of `world/data/own_things.yaml` is one own thing: its affinity, which may have several, the skills that
bring it and its numbers. Its rule is a function here, by the row's id. `running` says which rules run for a
character: on the affinity ruleset, those with a skill they hold. A thing need not be a count; one that is has
a `stock`, a number in `Fight.counts` moved by `count_changed`.

The fight calls in at a clean hit (`spending`, `after_hit`), when the blows land (`soften`) and at the
exchange's end (`end`). `act_of` says what a move was; with two moves in a turn, `Fight.first_act` keeps the
first one's.

Wind, momentum: a turn in motion builds it, and each makes blows hurt less; stopping loses it.
"""

from __future__ import annotations

from pantheon.engine.affinity import on as affinity_on
from pantheon.engine.effects import Active, Spend, stance_of
from pantheon.engine.magic import apply_condition
from pantheon.engine.state import Fight, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill


def running(state: GameState, data: GameData) -> dict[str, OwnThing]:
    """The own things whose rules run for this character, by id."""
    if not affinity_on(state):
        return {}
    return {t.id: t for t in data.own_things if any(s in state.usable_skills for s in t.skills)}


def rule_words(state: GameState, data: GameData, skill: Skill) -> str:
    """The rules a skill brings with it, as the player reads them; empty for a skill that brings none."""
    return " ".join(_words(t) for t in data.own_things if skill.id in t.skills and affinity_on(state))


def held_rule_words(state: GameState, data: GameData, skill: Skill) -> str:
    """The same for a held skill, each rule only under the first held skill that brings it."""
    firsts = [(t, next((s for s in t.skills if s in state.usable_skills), None)) for t in data.own_things]
    return " ".join(_words(t) for t, first in firsts if first == skill.id and affinity_on(state))


def _words(thing: OwnThing) -> str:
    return f"{thing.name}: {thing.text}"


def _move(sim: Simulation, row: OwnThing, to: int, said: str = "") -> None:
    """Set an own count; `said` is why, before where it stands. The exchange's words read the event."""
    fight = sim.state.fight
    assert fight is not None and row.stock is not None
    rule = sim.rules.data.counts[row.stock]
    to = max(0, min(rule.max, to))
    if to == fight.counts.get(row.stock, 0):
        return
    tag = f"{said}{rule.name}: {to} of {rule.max}"
    sim.emit("count_changed", {"count": row.stock, "to": to, "tag": tag})


# A clean hit ------------------------------------------------------------------------------------------------


def _spends_all(acts: list[Active]) -> list[Active]:
    return [a for a in acts if a.kind == "own" and a.params["does"] == "spend_all"]


def spending(fight: Fight, skill: Skill | None, acts: list[Active], base: int) -> list[Spend]:
    """What a clean hit that already does `base` hits spends of a count all at once. As with a `release`, a
    hit that does nothing, such as one a guard took, spends nothing."""
    found = []
    for a in _spends_all(acts) if skill is not None else []:
        count = str(a.params["count"])
        held = fight.counts.get(count, 0)
        spent = held if base > 0 and held >= int(a.params["least"]) else 0
        found.append(Spend(a.effect.name, count, spent, int(a.params["hits"]) if spent else 0))
    return found


def after_hit(sim: Simulation, acts: list[Active], spends: list[Spend]) -> list[str]:
    """Once a clean hit has landed: what spending the whole count puts on every foe still within reach."""
    fight = sim.state.fight
    assert fight is not None
    spent = {s.kind for s in spends if s.spent}
    words = []
    for a in _spends_all(acts):
        if a.params["count"] not in spent or not a.params.get("condition"):
            continue
        name, turns = str(a.params["condition"]), int(a.params["exchanges"])
        said = f"{a.effect.name}: {name} ({turns})"
        words += [apply_condition(sim, foe, name, turns, tag=said) or "" for foe in fight.reachable]
    return words


# The blows, and the exchange's end --------------------------------------------------------------------------


def act_of(move: str, skill: Skill | None) -> str:
    """What kind of turn a move makes: `attack`, `guard`, `step` (a Move skill), `run` (a plain flight) or
    `still` (a cast, an item, a look, talk)."""
    if move == "flee":
        return "step" if skill is not None and skill.form == "move" else "run"
    return move if move in ("attack", "guard") else "still"


def first_act(state: GameState, data: GameData, move: str, skill: Skill | None) -> dict[str, str]:
    """What `extra_move_granted` keeps of a first move, for a character with an own thing only."""
    return {"act": act_of(move, skill)} if running(state, data) else {}


def soften(state: GameState, data: GameData, percent: int) -> tuple[int, list[str]]:
    """The blows' percent after the momentum held, and the words for it."""
    speed = running(state, data).get("momentum")
    if state.fight is None or speed is None or percent <= 0:
        return percent, []
    less = speed.params["soften"] * state.fight.counts.get(speed.stock or "", 0)
    if not less:
        return percent, []
    return percent * (100 - less) // 100, [f"{speed.name}: blows hurt {less} % less."]


def end(sim: Simulation, act: str, damage: int) -> None:
    """The exchange's end, while the character is up and a foe stands. `act` is what the move was, `damage`
    the HP the blows cost."""
    state = sim.state
    if state.downed or state.fight is None or not state.fight.standing:
        return
    if (speed := running(state, sim.rules.data).get("momentum")) is not None:
        _momentum(sim, speed, {act, state.fight.first_act}, damage)


def _momentum(sim: Simulation, speed: OwnThing, acts: set[str], damage: int) -> None:
    """An attack or a step in the turn is motion, and adds. A turn on guard or standing still loses it all,
    unless a stance `keeps` it on guard. A plain flight that failed does neither. Then a blow that cost HP
    takes its part."""
    fight = sim.state.fight
    assert fight is not None and speed.stock is not None
    most, stance = sim.rules.data.counts[speed.stock].max, stance_of(fight)
    keeps = stance is not None and stance.params.get("keeps") == speed.stock
    to, why = fight.counts.get(speed.stock, 0), ""
    if acts & {"attack", "step"}:
        to = min(most, to + speed.params["gain"])
    elif "still" in acts or ("guard" in acts and not keeps):
        to, why = 0, "You lose your speed. "
    if damage and to:
        to, why = max(0, to - speed.params["drop"]), "The blow slows you. "
    _move(sim, speed, to, why)
