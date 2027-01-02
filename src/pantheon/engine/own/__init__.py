"""What each affinity has that no other does: its paths (MP3, D-199; docs/specs/affinity-own.md).

A row of `world/data/own_things.yaml` is one path: its affinity, which may have two, the skills that bring it
and its numbers. Its rule is a `Path` in the affinity's module here, by the row's id; `parts.py` says what a
path may do. A path runs for a character on the affinity ruleset who carries it: two at most, from any
affinities (`engine/own_paths.py`). When both paths of one affinity run they meet, which adds a rule.

This file is what the rest of the engine calls. Each function asks every path that runs, and does nothing for
anyone else. A path need not be a count; one that is has a `stock` in `Fight.counts`. All else a path keeps is
in `Fight.own`, `Fight.own_words` and `Foe.own`, moved by `own_changed`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from typing import Any, NamedTuple

from pantheon.engine import effects, own_paths
from pantheon.engine.affinity import on as affinity_on
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import (
    adapted_s1,
    adapted_s2,
    adapted_s3,
    adapted_s4,
    adapted_s5,
    adapted_s6,
    adapted_s7,
    adapted_s8,
    adapted_s9,
    adapted_s11,
    adapted_s12,
    arcane,
    beast,
    binding,
    blood,
    conjuring,
    death,
    evolutions,
    flame,
    force,
    frost,
    growth,
    illusion,
    iron,
    joined,
    joined_new,
    joined_second,
    life,
    light,
    mind,
    poison,
    promises,
    sand,
    shadow,
    skill_ways,
    song,
    space,
    spirit,
    stone,
    storm,
    summoning,
    tide,
    time,
    varied_s6,
    varied_s7,
    varied_s8,
    varied_s9,
    varied_s10,
    varied_s11,
    varied_s12,
    varied_s13,
    varied_s14,
    ways,
    wind,
)
from pantheon.engine.own.parts import (
    AGAIN,
    CAP,
    SOURCE,
    STAYS,
    TRIES,
    TWICE,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Path,
    Turn,
    fight_of,
    met,
    move_stock,
    pay,
    put,
    running,
    stops,
)
from pantheon.engine.state import AWAY, Fight, Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.lookup import once_for
from pantheon.world.schemas import Effect, GameData, OwnThing, Skill

__all__ = ["AGAIN", "CAP", "RULES", "SOURCE", "TWICE", "Blow", "Check", "met", "move_stock", "running"]

RULES: dict[str, Path] = {
    **wind.RULES,
    **shadow.RULES,
    **storm.RULES,
    **frost.RULES,
    # MP3.S4: growth and tide
    **growth.RULES,
    **tide.RULES,
    # MP3.S5: flame and iron
    **flame.RULES,
    **iron.RULES,
    # MP3.S6: stone, beast and life
    **stone.RULES,
    **beast.RULES,
    **life.RULES,
    # MP3.S7: light and mind
    **light.RULES,
    **mind.RULES,
    # MP3.S8: death and blood
    **death.RULES,
    **blood.RULES,
    # MP3.S9: binding and song
    **binding.RULES,
    **song.RULES,
    # MP3.S10: spirit and space
    **spirit.RULES,
    **space.RULES,
}
# What an `own` effect does that slips blows, this exchange's or the next's.
SLIPS = ("see_blow", "step", "ride")
# The order of the exchange's end (the spec, "Order at End"). A path that is not here goes first.
AT_END = (
    "fire", "tide", "charge", "thunder", "metal", "seed", "vine", "wishes", "out_of_body", "hidden",
    "shadow_self", "portal", "far", "thought", "hour", "breath", "beat", "verse", "note", "oath", "momentum",
)  # fmt: skip
# A joined skill's rule comes just before the path it is nearest to; one that is not here, with the first.
JOINED_BEFORE: dict[str, str] = {"haunting_tune": "thought"}
joined.RULES.update(joined_second.RULES)  # MP3.S12
joined.RULES.update(adapted_s1.RULES)  # MF7, one line for each slice (docs/specs/pathfinder.md).
joined.RULES.update(adapted_s2.RULES)
joined.RULES.update(adapted_s3.RULES)
joined.RULES.update(adapted_s4.RULES)
joined.RULES.update(adapted_s5.RULES)
joined.RULES.update(adapted_s6.RULES)
joined.RULES.update(adapted_s7.RULES)
joined.RULES.update(adapted_s8.RULES)
joined.RULES.update(adapted_s9.RULES)
joined.RULES.update(adapted_s11.RULES)
joined.RULES.update(adapted_s12.RULES)
joined.RULES.update(promises.RULES)  # D-218.
joined.RULES.update(varied_s6.RULES)  # MF16 (D-251), one line for each slice.
joined.RULES.update(varied_s7.RULES)
joined.RULES.update(varied_s8.RULES)
joined.RULES.update(varied_s9.RULES)
joined.RULES.update(varied_s10.RULES)
joined.RULES.update(varied_s11.RULES)
joined.RULES.update(varied_s12.RULES)
joined.RULES.update(varied_s13.RULES)
joined.RULES.update(varied_s14.RULES)
NEW = (force, arcane, poison, sand, illusion, conjuring, summoning, time)  # MF15 (D-247).
for _part in NEW:
    RULES.update(_part.RULES)
    joined.RULES.update(_part.SKILLS)
joined.RULES.update(joined_new.RULES)  # MF15.S10, between two of them.


def _paths(state: GameState, data: GameData) -> Sequence[tuple[Path, OwnThing]]:
    """The rules that run, with their data, in the order of `AT_END`: those of the paths carried and those of
    the skills held that have one of their own."""
    if not affinity_on(state):
        return ()
    skills, rows = _running_rows(state, data)
    found = [(joined.rule_of(skill), row) for skill, row in skills if not _small(state, skill)]
    found += [(RULES[row.id], row) for row in rows if row.id in RULES]
    found += ways.running(state, data)  # MF18.S7e.
    found += skill_ways.running(state, data)  # After the skill's own rule, which gives the mana (D-317).
    found += evolutions.running(state, data)  # MF23.S6.
    if len(found) > 1:
        found.sort(key=lambda f: _place(f[0].before or JOINED_BEFORE.get(f[1].id, f[1].id)))
    return found


def _small(state: GameState, skill: Skill) -> bool:
    """Whether this is a small use of it, or one that only blocks, which leaves its own rule out while the
    move is made (D-258)."""
    return state.fight is not None and state.fight.used_bare(skill.id)


def _ruled(state: GameState, data: GameData, skill: Skill) -> bool:
    return own_paths.has_rule(data, skill) and not _small(state, skill)


def not_carried(state: GameState, data: GameData, skill: Skill) -> OwnThing | None:
    """The path this skill can't be used in a fight without, when the character doesn't carry it. A skill
    older than the paths needs none, and neither does one with a rule of its own."""
    path = own_paths.path_of(data, skill) if affinity_on(state) and not _ruled(state, data, skill) else None
    return None if path is None or skill.id in path.older or path.id in running(state, data) else path


_MOST = 64  # Characters `_running_rows` remembers: a game has one, whose skills change now and then.
type _Held = tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]
type _Rows = tuple[tuple[tuple[Skill, OwnThing], ...], tuple[OwnThing, ...]]


@once_for
def _seen(*tables: object) -> dict[_Held, _Rows]:
    """What `_running_rows` has answered under these tables."""
    return {}


def _running_rows(state: GameState, data: GameData) -> _Rows:
    """The skills held with a rule of their own, each with its row, and the rows of the paths carried. A fight
    asks about thirty times an exchange, and the answer hangs on nothing but the skills held, those lent and
    the paths chosen, so the last answers are kept."""
    seen = _seen(data.skills, data.adapted.changed, data.effects, data.own_things)
    held = (tuple(state.skills), tuple(state.lent_skills), tuple(state.own_carried))
    known = seen.get(held)
    if known is None:
        if len(seen) >= _MOST:
            seen.clear()
        skills = tuple((s, joined.row_of(data, s)) for s in own_paths.ruled(state, data))
        known = seen[held] = (skills, tuple(running(state, data).values()))
    return known


def _acting(
    sim: Simulation, found: Sequence[tuple[Path, OwnThing]] | None = None
) -> Iterator[tuple[Path, OwnThing]]:
    """The same, where they may change the fight: what a skill's own rule does is that skill's doing, and
    what a path's does is that of the skill in use, if one is (`Simulation.by`)."""
    for p, row in _paths(sim.state, sim.rules.data) if found is None else found:
        by = row.skills[0] if isinstance(p, ways.GrownWay) else row.id  # Its row is of a way and a skill.
        with sim.done_by(by if isinstance(p, joined.Joined | ways.GrownWay) else sim.by):
            yield p, row


def _place(path_id: str) -> int:
    return AT_END.index(path_id) if path_id in AT_END else -1


# What the player reads --------------------------------------------------------------------------------------


def rule_words(state: GameState, data: GameData, skill: Skill) -> str:
    """The rule a skill brings with it, as the player reads it; empty for a skill that brings none."""
    if skill.joins is not None and affinity_on(state):
        return "It counts as both affinities."
    path = own_paths.path_of(data, skill)
    return f"{path.name}: {path.text}" if path is not None and affinity_on(state) else ""


def held_rule_words(state: GameState, data: GameData, skill: Skill) -> str:
    """The same for a held skill, only under the first one learned of its path, with whether the path is
    carried; and what happens when it meets the affinity's other one, under the second of the two. A joined
    skill says when the path it leans on is not carried."""
    leans = next((t for t in data.own_things if t.id == skill.leans), None)
    if leans is not None and affinity_on(state) and leans.id not in running(state, data):
        return f"{leans.name} is not carried, so what this does for it is left out."
    path = own_paths.path_of(data, skill)
    if path is None and affinity_on(state) and _ruled(state, data, skill):
        return joined.rule_of(skill).lasts(state, joined.row_of(data, skill))
    if path is None or not affinity_on(state):
        return ""
    if skill.id != next((s for s in state.skills if s in path.skills), None):
        return ""
    up = list(running(state, data))
    said = [f"{path.name} ({'carried' if path.id in up else 'not carried'}): {path.text}"]
    said += [held] if (held := RULES.get(path.id, Path()).lasts(state, path)) else []
    pair = [t for t in own_paths.carried(state, data) if t.affinity == path.affinity]
    if path in pair and met(state, data, path.affinity) and pair[-1] is path:
        said += [f"With both paths: {t.meets}" for t in pair if t.meets]
    return " ".join(said)


def chips(state: GameState, data: GameData) -> list[str]:
    """What the fight panel shows on the character: the effects, the counts, then what the paths hold."""
    fight = fight_of(state)
    return effects.chips(data, fight) + [
        t for p, row in _paths(state, data) for t in p.tags(state, data, row)
    ]


def words(state: GameState, data: GameData) -> str:
    """The narrator's line in a fight: what the paths hold, and which skills no path is carried for."""
    held = [t for p, row in _paths(state, data) for t in p.tags(state, data, row)]
    up, known = running(state, data), {s.id: s.name for s in data.skills}
    idle = [
        known[s]
        for t in (own_paths.started(state, data) if affinity_on(state) else [])
        if t.id not in up
        for s in t.skills
        if s in state.skills and s not in t.older
    ]
    said = [f"The character's paths: {'; '.join(held)}. Never state their numbers."] if held else []
    said += [f"Not usable now, as their path is not carried: {', '.join(idle)}."] if idle else []
    return " ".join(said)


def foe_marks(state: GameState, data: GameData, foe: Foe) -> dict[str, int]:
    """What the paths left on a foe, shown on its row as a condition is."""
    return {k: n for p, row in _paths(state, data) for k, n in p.foe_marks(state, row, foe).items()}


def waiting_marks(state: GameState, data: GameData) -> set[str]:
    """The marks among them that don't count down now, as `end` stops where the character is Downed."""
    return {p.waits_down for p, _ in _paths(state, data) if p.waits_down} if state.downed else set()


# Before a move is paid for ----------------------------------------------------------------------------------


def check(
    state: GameState,
    data: GameData,
    skill: Skill | None,
    target: str | None,
    choice: str | None,
    move: str = "",
    long: bool = False,
) -> None:
    """Refuse, before anything is spent, a skill of a path that is not carried, one its path has no use for
    now, and one whose target or choice is missing. A skill older than the paths needs none, and a skill with
    a rule of its own needs no path carried. A rule may also bar the move itself (`Path.bars`),
    or a kind of skill (`Path.bars_skill`). `long`: its long version, which has no choice of its own."""
    barred = next((why for p, row in _paths(state, data) if (why := p.bars(state, row, move))), None)
    ordered = orders(state, data)
    if barred is None and skill is not None:
        barred = forbidden(state, data, skill)
    if move == "flee" and barred is None and not _stays(state, data, skill, choice):
        barred = next((why for p, row in _paths(state, data) if (why := p.bars_flight(state, row))), None)
    barred = barred or _no_order(state, data, choice, skill, move)
    if barred is not None:
        raise Rejected(barred)
    path = own_paths.path_of(data, skill) if skill is not None and affinity_on(state) else None
    rule = RULES.get(path.id, Path()) if path is not None else Path()
    asks = path is not None and path.id in running(state, data)
    if skill is not None and affinity_on(state) and _ruled(state, data, skill):
        path, rule, asks = joined.row_of(data, skill), joined.rule_of(skill), True
    if skill is None or path is None:
        if choice is not None and choice not in ordered:
            raise Rejected(_not_ordered(ordered))
        return
    if (off := not_carried(state, data, skill)) is not None:
        raise Rejected(f"you aren't carrying this path: {skill.name} belongs to {off.name}")
    if move == "trick":  # What the skill needs for its own effect doesn't stop one (D-254).
        return
    choices = () if long else rule.options(state, data, path, skill)
    if choice is not None and choice not in choices and ordered and not choices:
        if choice not in ordered:
            raise Rejected(_not_ordered(ordered))
    elif choice is not None and choice not in choices:
        if choices:
            raise Rejected(f"choice must be one of {list(choices)}")
        why = rule.refusal(state, data, path, skill) if asks else None
        raise Rejected(why or f"{skill.name} has nothing to choose")
    if choices and choice is None and not rule.may_leave_out:
        raise Rejected(f"{skill.name} needs a choice: one of {list(choices)}")
    if choices and choice is not None and (unfit := rule.not_with(state, choice, target)) is not None:
        raise Rejected(unfit)
    within = [f.id for f in fight_of(state).reachable]
    if rule.aims(skill) and target not in within:
        raise Rejected(f"{skill.name} needs a target: one of {within}")
    why = rule.refusal(state, data, path, skill) if asks else None
    foe = next((f for f in fight_of(state).reachable if f.id == target), None)
    if why is None and asks and foe is not None:
        why = rule.skill_not_on(state, data, path, skill, foe)
    if why is not None:
        raise Rejected(why)


def any_choice(state: GameState, data: GameData, skill: Skill) -> str | None:
    """One of the choices the skill needs, for a move that is only tried; None if it needs none."""
    if not affinity_on(state) or not _ruled(state, data, skill):
        return None
    rule = joined.rule_of(skill)
    choices = () if rule.may_leave_out else rule.options(state, data, joined.row_of(data, skill), skill)
    return choices[0] if choices else None


def orders(state: GameState, data: GameData) -> tuple[str, ...]:
    """What may be chosen with any move now, from every rule at work (MF7)."""
    return tuple(o for p, row in _paths(state, data) for o in p.orders(state, row))


def _no_order(
    state: GameState, data: GameData, choice: str | None, skill: Skill | None, move: str
) -> str | None:
    """Why the order that comes with this move can't, by the rule it is for (`Path.no_order`)."""
    if choice is None:
        return None
    given = [(p, row) for p, row in _paths(state, data) if choice in p.orders(state, row)]
    return next((why for p, row in given if (why := p.no_order(state, data, row, choice, skill, move))), None)


def _not_ordered(ordered: tuple[str, ...]) -> str:
    return f"choice must be one of {list(ordered)}" if ordered else "this move has nothing to choose"


def asks(state: GameState, data: GameData, skill: Skill | None, target: str | None) -> tuple[str, ...]:
    """What an attack with this skill on this foe asks the player once its roll is clean (MF7)."""
    if skill is None or not affinity_on(state) or not _ruled(state, data, skill):
        return ()
    foe = next((f for f in fight_of(state).foes if f.id == target), None)
    return joined.rule_of(skill).asks_of(state, data, skill, foe) if foe is not None else ()


def led_astray(sim: Simulation, target: str | None) -> str | None:
    """The foe an attack really goes at: another one if a rule leads it astray (MF7)."""
    for p, row in _paths(sim.state, sim.rules.data):
        if (to := p.leads_astray(sim, row, target)) is not None:
            return to
    return target


def forbidden(state: GameState, data: GameData, skill: Skill) -> str | None:
    """Why no skill of this kind can be used now, in a fight or outside one (`Path.bars_skill`, D-218)."""
    return next((why for p, row in _paths(state, data) if (why := p.bars_skill(state, row, skill))), None)


def check_choice(state: GameState, data: GameData, choice: str | None) -> None:
    """Refuse a choice, with a move that has none of its own, that no rule at work lets it carry."""
    if choice is not None and choice not in (ordered := orders(state, data)):
        raise Rejected(_not_ordered(ordered))
    if (why := _no_order(state, data, choice, None, "")) is not None:
        raise Rejected(why)


def _asked_by(
    state: GameState, data: GameData, skill: Skill | None, choice: str | None
) -> tuple[Path, OwnThing] | None:
    """The rule of the skill, or of its path, when the choice is one of its own and so no order."""
    if skill is None or choice is None or not affinity_on(state):
        return None
    path = own_paths.path_of(data, skill)
    if _ruled(state, data, skill):
        rule, row = joined.rule_of(skill), joined.row_of(data, skill)
    elif path is not None and path.id in running(state, data):
        rule, row = RULES.get(path.id, Path()), path
    else:
        return None
    return (rule, row) if choice in rule.options(state, data, row, skill) else None


def scene(state: GameState, data: GameData, skill: Skill | None, choice: str | None) -> str:
    """What a scene must have shown for this choice (`Path.scene`), or nothing."""
    mine = _asked_by(state, data, skill, choice) if state.fight is not None else None
    return mine[0].scene(str(choice)) if mine is not None else ""


def _choosing(
    state: GameState, data: GameData, skill: Skill | None, choice: str | None
) -> list[tuple[Path, OwnThing]]:
    """Whose choice it is: the skill's own, or that of each rule at work which takes it as an order."""
    if choice is None or state.fight is None:
        return []
    if (mine := _asked_by(state, data, skill, choice)) is not None:
        return [mine]
    return [(p, row) for p, row in _paths(state, data) if choice in p.orders(state, row)]


class Price(NamedTuple):
    """What a choice costs besides the move's skill (MF16)."""

    pool: str
    amount: int
    name: str


def choice_price(state: GameState, data: GameData, skill: Skill | None, choice: str | None) -> Price | None:
    for p, row in _choosing(state, data, skill, choice):
        if (found := p.order_price(state, data, row, str(choice))) is not None:
            return Price(*found, row.name)
    return None


def check_price(
    state: GameState,
    data: GameData,
    skill: Skill | None,
    choice: str | None,
    pool: str | None = None,
    cost: int = 0,
) -> Price | None:
    """The same, or Rejected if it can't be paid on top of the skill's `cost` from its `pool`."""
    due = choice_price(state, data, skill, choice)
    if due is not None:
        left = (state.mana if due.pool == "mana" else state.stamina) - (cost if pool == due.pool else 0)
        if left < due.amount:
            raise Rejected(f"{choice} costs {due.amount} {due.pool}, and too little is left for it")
    return due


def choice_bonus(
    state: GameState, data: GameData, skill: Skill | None, choice: str | None
) -> tuple[tuple[str, int], ...]:
    """What the choice that goes with a skill adds to the move's roll, by name (MF16)."""
    mine = _asked_by(state, data, skill, choice) if state.fight is not None else None
    more = mine[0].choice_bonus(state, mine[1], str(choice)) if mine is not None else 0
    return ((mine[1].name, more),) if mine is not None and more else ()


def warnings(
    state: GameState, data: GameData, move: str, skill: Skill | None, target: str | None
) -> list[str]:
    """What this move would do to the rules at work, for the card under it (MF16)."""
    if state.fight is None:
        return []
    act = Act(act_of(move, skill), skill, target, state.fight.first_act, move=move)
    return [said for p, row in _paths(state, data) if (said := p.warns(state, data, row, act))]


def take_price(sim: Simulation, due: Price | None) -> None:
    if due is not None:
        pay(sim, *due)


def choice_words(state: GameState, data: GameData, skill: Skill | None, choice: str) -> list[str]:
    """What a choice does now, for the card under a fight choice, from the rule it belongs to (MF16)."""
    whose = _choosing(state, data, skill, choice)
    return [w for p, row in whose for w in p.choice_words(state, data, row, choice)]


def ordered(sim: Simulation, choice: str | None, skill: Skill | None = None) -> list[str]:
    """Each rule at work that takes orders hears this turn's, or that none was given, before the move is
    played. A choice that is the skill's own is no order: only its rule hears it (`Path.picked`)."""
    if (mine := _asked_by(sim.state, sim.rules.data, skill, choice)) is not None:
        for p, row in _acting(sim, [mine]):
            p.picked(sim, row, str(choice))
        choice = None
    found = [
        (p, row, some) for p, row in _paths(sim.state, sim.rules.data) if (some := p.orders(sim.state, row))
    ]
    given = {row.id: choice if choice in some else None for _, row, some in found}
    up = [(p, row) for p, row, _ in found]
    said = [w for p, row in _acting(sim, up) for w in p.ordered(sim, row, given[row.id])]
    return [*said, *(w for p, row in _acting(sim) for w in p.begins(sim, row))]


def shared_wait(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """The path skills that wait with this one: those that slip share one wait (the spec, "Terms"), also one
    that slips the next exchange's blows."""

    def slip(effect: Effect | None) -> bool:
        path = effect is not None and effect.kind == "own" and effect.params["does"] in SLIPS
        path = path or (effect is not None and bool(effect.params.get("slips")))  # A rule of its own (MF16).
        return path or (effect is not None and effect.kind == "slip")

    def slips(s: Skill) -> bool:
        path = own_paths.path_of(data, s)
        fresh = path is not None and s.id not in path.older
        return fresh and any(slip(data.effect_of(i)) for i in s.effects)

    if skill is None or not affinity_on(state) or not slips(skill):
        return []
    usable = state.usable_skills  # Built anew at each reading.
    return [s.id for s in data.skills if s.id != skill.id and s.id in usable and slips(s)]


def heals_past_full(state: GameState, data: GameData, skill: Skill) -> bool:
    return any(p.heals_past_full(state, data, row, skill) for p, row in _paths(state, data))


# An attack --------------------------------------------------------------------------------------------------


def attack_bonuses(state: GameState, data: GameData, move: str | None) -> list[tuple[str, int]]:
    """What the paths add to an attack's check, by name."""
    if state.fight is None or move != "attack":
        return []
    found = [(row.name, p.attack_bonus(state, data, row)) for p, row in _paths(state, data)]
    return [(name, n) for name, n in found if n]


def check_bonuses(state: GameState, data: GameData, check: Check) -> list[tuple[str, int]]:
    """What the rules add to this one roll, in a fight or outside one, by name (MF7)."""
    found = [(row.name, p.check_bonus(state, data, row, check)) for p, row in _paths(state, data)]
    return [(name, n) for name, n in found if n]


def luck(state: GameState, data: GameData, check: Check, kind: str) -> tuple[Path, OwnThing] | None:
    """The first rule that rolls twice, or again, for this roll (MF7)."""
    return next((f for f in _paths(state, data) if f[0].luck(state, data, f[1], check) == kind), None)


def second_rolls(state: GameState, data: GameData) -> bool:
    """Whether a rule the character has can give a roll a second one (MF7)."""
    return any(type(rule).luck is not Path.luck for rule, _ in _paths(state, data))


def near(state: GameState, data: GameData, check: Check) -> tuple[Path, OwnThing, int] | None:
    """The rule that would save this roll if it fails by little, and by how many chances in 100 (MF16)."""
    return next(
        ((p, row, n) for p, row in _paths(state, data) if (n := p.near(state, data, row, check))), None
    )


def before_roll(sim: Simulation, choice: str | None) -> None:
    """A move of a fight is about to roll; `choice` goes to the rule whose order it is (MF16)."""
    for p, row in _acting(sim):
        p.before_roll(sim, row, choice if choice in p.orders(sim.state, row) else None)


def rolled(sim: Simulation, check: Check) -> None:
    for p, row in _acting(sim):
        p.rolled(sim, row, check)


def sure(state: GameState, data: GameData, move: str, skill: str | None, target: str | None) -> str | None:
    """The name of what makes this move of a fight work with no roll (MF7)."""
    if state.fight is None:
        return None
    return next(
        (row.name for p, row in _paths(state, data) if p.sure(state, data, row, move, skill, target)), None
    )


def hands_over(sim: Simulation) -> str | None:
    """An item has been used in a fight: the words if it leaves the turn's move, which this uses up (MF7)."""
    for p, row in _acting(sim):
        if (said := p.hands_over(sim, row)) is not None:
            return said
    return None


def quick(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether a skill's own rule leaves the turn's move after it (D-218)."""
    return any(p.quick(row, skill) for p, row in _paths(state, data))


def size(state: GameState, data: GameData, foe: Foe, skill: Skill | None, clean: bool = True) -> int:
    """How big an attack on this foe is now, in percent, by the rules at work (MF18.S7e)."""
    percent = 100
    for p, row in _paths(state, data):
        percent = percent * p.size(state, data, row, foe, skill, clean) // 100
    return percent


def ignores_guard(state: GameState, data: GameData, foe: Foe, skill: Skill | None) -> bool:
    return any(p.ignores_guard(state, data, row, foe, skill) for p, row in _paths(state, data))


def goes_on(state: GameState, data: GameData, skill: Skill, acts: list[Active]) -> int:
    """How many more foes a rule takes this attack to (D-240)."""
    return max((int(p.goes_on(state, row, skill, acts)) for p, row in _paths(state, data)), default=0)


def reached(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """The foes out of reach, by id, that this attack gets to all the same."""

    def gets_to(p: Path, row: OwnThing, foe: Foe) -> bool:
        within = foe.far or (p.through_walls and (foe.walled or foe.under))
        return within and p.reaches(state, data, row, foe, skill)

    up = [f for f in state.fight.standing if not f.away] if state.fight is not None else []
    out = [f for f in up if f.far or f.walled or f.under]
    return [f.id for f in out if any(gets_to(p, row, f) for p, row in _paths(state, data))]


def steps_to(sim: Simulation, target: str | None) -> None:
    """The character goes where an attack on this foe can be made (MF16)."""
    foe = next((f for f in fight_of(sim.state).standing if f.id == target), None)
    if foe is None:
        return
    for p, row in _acting(sim):
        p.steps_to(sim, row, foe)


def heard(state: GameState, data: GameData) -> list[str]:
    """The foes behind a wall, by id, that the character can still talk to (MF7)."""
    walled = [f.id for f in fight_of(state).standing if f.walled]
    return walled if walled and any(p.heard(state, row) for p, row in _paths(state, data)) else []


def most_hits(state: GameState, data: GameData, skill: Skill | None) -> int | None:
    """The most hits this attack may do to its target now, if a rule at work limits it (MF16)."""
    found = [n for p, row in _paths(state, data) if (n := p.most_hits(state, row, skill)) is not None]
    return min(found, default=None)


def spending(
    state: GameState, data: GameData, foe: Foe, skill: Skill | None, acts: list[Active], base: int, needs: int
) -> list[Spend]:
    """The hits the paths add to a clean attack that already does `base`, `CAP` at most, and what each takes.

    Free ones come first, then what spends a whole count, then what spends one for each hit the foe still
    needs (`needs` in all). A hit that does nothing, such as one a guard took, gets and spends nothing."""
    found = _spends_all(fight_of(state), acts)
    found += [s for p, row in _paths(state, data) for s in p.extra_hits(state, data, row, foe, skill, acts)]
    if base < 1:
        return [Spend(s.by, s.kind, 0, 0) for s in found if s.kind]
    room, need, settled = CAP, max(0, needs - base), []
    for s in sorted(found, key=lambda s: (s.as_needed, bool(s.kind))):
        hits = min(s.hits, room, need) if s.as_needed else min(s.hits, room)
        spent = hits if s.as_needed and s.kind else s.spent  # Hits a foe's own mark gives take no count.
        settled.append(Spend(s.by, s.kind, spent, hits, s.as_needed))
        room, need = room - hits, max(0, need - hits)
    return settled


def room(state: GameState, data: GameData, settled: Sequence[Spend]) -> dict[str, int]:
    """What the cap leaves for a `release` that spends a running path's count, such as Dive Strike's."""
    left = max(0, CAP - sum(s.hits for s in settled))
    return {t.stock: left for t in running(state, data).values() if t.stock is not None}


def _whole(acts: list[Active]) -> list[Active]:
    return [a for a in acts if a.kind == "own" and a.params["does"] == "spend_all"]


def price(state: GameState, data: GameData, skill: Skill, cost: int) -> int:
    """What a skill costs in this fight once every rule has had its say (MF16)."""
    for p, row in _paths(state, data):
        cost = max(0, p.price(state, data, row, skill, cost))
    return cost


def covers(state: GameState, data: GameData, skill: Skill, choice: str | None) -> bool:
    """Whether what the player chose with this move has paid for its skill already, so that it costs nothing
    and does not wait (MF15.S3)."""
    if choice is None or state.fight is None:
        return False
    return any(p.covers(state, row, skill, choice) for p, row in _paths(state, data))


def ready(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether a skill that waits may be used all the same (MF16)."""
    return state.fight is not None and any(p.ready(state, data, row, skill) for p, row in _paths(state, data))


def counts_as(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """The affinities a skill, or an attack with none, counts as in this fight besides its own (MF16)."""
    return [a for p, row in _paths(state, data) for a in p.counts_as(state, row, skill)]


def goes(state: GameState, data: GameData, skill: Skill | None, choice: str | None) -> str:
    """What a Move skill's own rule says it does with the fight, if it says so (`Path.goes`)."""
    if skill is None or skill.form != "move" or not affinity_on(state) or not _ruled(state, data, skill):
        return ""
    return joined.rule_of(skill).goes(state, data, joined.row_of(data, skill), choice)


def _stays(state: GameState, data: GameData, skill: Skill | None, choice: str | None) -> bool:
    """`way_out.stays`, which is built on this package."""
    return (goes(state, data, skill, choice) or STAYS * effects.is_step(data, skill)) in (STAYS, TRIES)


def _of_its_own(state: GameState, data: GameData, skill: Skill) -> tuple[Path, OwnThing] | None:
    ruled = affinity_on(state) and _ruled(state, data, skill)
    return (joined.rule_of(skill), joined.row_of(data, skill)) if ruled else None


def grips(state: GameState, data: GameData, skill: Skill, choice: str | None) -> bool:
    """Whether a Bind skill holds its foe with this choice (MF16)."""
    mine = _of_its_own(state, data, skill)
    return mine is None or mine[0].grips(mine[1], choice)


def mend_percent(state: GameState, data: GameData, skill: Skill, percent: int) -> int:
    """What a Mend heals in this fight, in percent, by its own rule (MF16)."""
    mine = _of_its_own(state, data, skill)
    return mine[0].mend_percent(state, mine[1], percent) if mine is not None else percent


def on_the_way_out(sim: Simulation, skill: Skill | None) -> list[str]:
    """What a skill's own rule does as the character runs from the fight with it, before they are gone."""
    mine = _of_its_own(sim.state, sim.rules.data, skill) if skill is not None else None
    return mine[0].on_the_way_out(sim, mine[1]) if mine is not None else []


def longer(sim: Simulation) -> bool:
    """Every rule at work for some turns, and of use to the character, lasts 1 more (Anchored, MF16)."""
    return any([p.longer(sim, row) for p, row in _acting(sim)])


def got_away(sim: Simulation, skill: Skill | None) -> None:
    """The character has just run from the fight, with this skill or none (MF16)."""
    mine = _of_its_own(sim.state, sim.rules.data, skill) if skill is not None else None
    if mine is not None:
        mine[0].got_away(sim, mine[1])


def _spends_all(fight: Fight, acts: list[Active]) -> list[Spend]:
    """What each `own` that does `spend_all` takes off its count, all at once: nothing under its `least`."""
    found = []
    for a in _whole(acts):
        count = str(a.params["count"])
        held = fight.counts.get(count, 0)
        spent = held if held >= int(a.params["least"]) else 0
        found.append(Spend(a.effect.name, count, spent, int(a.params["hits"]) if spent else 0))
    return found


def after_hit(sim: Simulation, blow: Blow) -> list[str]:
    """Once a clean attack has landed: what spending a whole count puts on every foe within reach, then each
    path's own."""
    state, spent = sim.state, {s.kind for s in blow.spends if s.spent}
    words = []
    for a in _whole(blow.acts):
        if a.params["count"] not in spent or not a.params.get("condition"):
            continue
        name, turns = str(a.params["condition"]), int(a.params["exchanges"])
        said = f"{a.effect.name}: {name} ({turns})"
        words += [apply_condition(sim, f, name, turns, tag=said) or "" for f in fight_of(state).reachable]
    for p, row in _acting(sim):
        words += p.after_hit(sim, row, blow)
    return words


def brought_down(sim: Simulation, skill: Skill, foe: Foe) -> list[str]:
    """An attack with this skill, clean or not, took the foe's last hit."""
    mine = (f for f in _acting(sim) if skill.id in f[1].skills)
    return [w for p, row in mine for w in p.brought_down(sim, row, foe)]


# Any other skill --------------------------------------------------------------------------------------------


def after_cast(
    sim: Simulation,
    skill: Skill,
    outcome: Outcome,
    acts: list[Active],
    target: str | None = None,
    choice: str | None = None,
) -> list[str]:
    return [
        w for p, row in _acting(sim) for w in p.after_cast(sim, row, skill, outcome, acts, target, choice)
    ]


def landed(sim: Simulation, skill: Skill, target: str | None, short: int) -> list[str]:
    """A two-turn spell has landed (D-210)."""
    return [w for p, row in _acting(sim) for w in p.landed(sim, row, skill, target, short)]


def healed(sim: Simulation, skill: Skill | None, asked: int, given: int) -> None:
    for p, row in _acting(sim) if asked > 0 else ():
        p.healed(sim, row, skill, asked, given)


def acted(
    sim: Simulation,
    move: str,
    skill: Skill | None,
    target: str | None,
    last: bool = True,
    choice: str | None = None,
    outcome: Outcome | None = None,
    again: str = "",
) -> list[str]:
    """A move of any kind is done, before the foes strike. `last`: no second move comes first. `again`: the
    row whose rule gives that second move."""
    fight = sim.state.fight
    if fight is None or not fight.standing:
        return []
    act = Act(act_of(move, skill), skill, target, fight.first_act, last, choice, outcome, again, move)
    return [w for p, row in _acting(sim) for w in p.acted(sim, row, act)]


def another(
    state: GameState,
    data: GameData,
    move: str,
    skill: Skill | None,
    target: str | None,
    choice: str | None = None,
    outcome: Outcome | None = None,
) -> tuple[str, str] | None:
    """The row whose rule gives another move after this one, before the foes strike, and its words; never
    after a second move already (MF16). `outcome` is None before the roll, for a card."""
    fight = state.fight
    if fight is None or fight.extra_move or not fight.standing:
        return None
    act = Act(act_of(move, skill), skill, target, choice=choice, outcome=outcome, move=move)
    said = ((row.id, p.again(state, data, row, act)) for p, row in _paths(state, data))
    return next(((i, words) for i, words in said if words is not None), None)


# The blows --------------------------------------------------------------------------------------------------


def defence_bonus(state: GameState, data: GameData) -> int:
    return sum(p.defence_bonus(state, data, row) for p, row in _paths(state, data))


def blow_cut(state: GameState, data: GameData, foe: Foe) -> int:
    return sum(p.blow_cut(state, data, row, foe) for p, row in _paths(state, data))


def blow(state: GameState, data: GameData, foe: Foe, percent: int) -> int:
    """This foe's blow once every rule has had its part of it (MF7)."""
    for p, row in _paths(state, data) if percent > 0 else ():
        percent = max(0, p.blow(state, data, row, foe, percent))
    return percent


def unarmoured(state: GameState, data: GameData) -> bool:
    """Whether the armour the character wears protects them from nothing now (MF16)."""
    return any(p.unarmoured(state, row) for p, row in _paths(state, data))


def weak(state: GameState, data: GameData) -> int:
    """The points of an attack, before armour and defence, up to which it does nothing (MF16)."""
    return max((p.weak(state, row) for p, row in _paths(state, data)), default=0)


def block(sim: Simulation, percent: int, act: str = "") -> tuple[int, list[str]]:
    """The exchange's block with what the paths add, 100 at most, and why. `act` is what the move was."""
    acts = _acts(sim.state, act)
    found = [p.block(sim, row, acts) for p, row in _acting(sim)]
    return min(100, percent + sum(n for n, _ in found)), [w for n, w in found if n]


def slipping(state: GameState, data: GameData) -> str | None:
    return next((n for p, row in _paths(state, data) if (n := p.slips(state, row))), None)


def astray(sim: Simulation, coming: list[Foe]) -> tuple[list[Foe], list[str]]:
    """Of the blows above 0, in fight order, those that miss by a skill's own rule, and the words (MF7)."""
    missed: list[Foe] = []
    for p, row in _acting(sim):
        missed += p.dodges(sim, row, [f for f in coming if f not in missed])
    gone, words = _gone([f for f in coming if f not in missed], sim, lambda p, row, f: p.strays(sim, row, f))
    return [*missed, *gone], [*(f"{f.name}'s attack misses." for f in missed), *words]


def means(state: GameState, data: GameData, foe: Foe, intent: str) -> str:
    """What a foe shows for the next turn, once every rule has had its say."""
    for p, row in _paths(state, data):
        intent = p.means(state, row, foe, intent)
    return intent


def take_blows(sim: Simulation, coming: list[Foe]) -> tuple[list[Foe], list[str]]:
    """Of the blows still coming, in fight order, those a path makes nothing of, and the words."""
    return _gone(coming, sim, lambda p, row, foe: p.takes_blow(sim, row, foe))


def _gone(
    coming: list[Foe], sim: Simulation, asked: Callable[[Path, OwnThing, Foe], str | None]
) -> tuple[list[Foe], list[str]]:
    gone, words = [], []
    for foe in coming:
        for p, row in _acting(sim):
            if (said := asked(p, row, foe)) is not None:
                gone.append(foe)
                words.append(said)
                break
    return gone, words


def soften(state: GameState, data: GameData, percent: int) -> tuple[int, list[str]]:
    """The blows' percent, all together, after the paths' part, and the words for it."""
    words = []
    for p, row in _paths(state, data) if percent > 0 else ():
        percent, said = p.soften(state, data, row, percent)
        words.append(said)
    return percent, [w for w in words if w]


SAVED = "A blow that would bring the character down does not"


def saved(sim: Simulation) -> int | None:
    """The HP a rule leaves the character with, who would be at 0 (`Path.saves`), or None."""
    for p, row in _acting(sim):
        if (left := p.saves(sim, row)) is not None:
            done = {"effect": row.id, "name": row.name, "skill": row.id, "saved": True}
            sim.emit("effect_fired", {**done, "tag": f"{row.name}: you are not brought down"})
            return min(max(1, left), sim.state.hp)
    return None


def saved_words(events: Sequence[tuple[str, dict[str, Any]]]) -> list[str]:
    return [f"{SAVED}: {p['name']}." for t, p in events if t == "effect_fired" and p.get("saved")]


def cap(state: GameState, data: GameData, amount: int) -> int:
    for p, row in _paths(state, data) if amount > 0 else ():
        amount = min(amount, p.cap(state, data, row, amount))
    return amount


def pays_hp(sim: Simulation, amount: int) -> tuple[int, list[str]]:
    """The HP that blows, or held harm, still cost once the rules that pay for some of it have, and the words
    (MF15.S3)."""
    words = []
    for p, row in _acting(sim) if amount > 0 else ():
        paid, said = p.pays_hp(sim, row, amount)
        amount -= paid
        words += [said] if said else []
    return amount, words


# A turn of doing nothing (MF15.S9) --------------------------------------------------------------------------


def idles(state: GameState, data: GameData, choice: str | None) -> str:
    """The words, if this order makes the whole turn one of doing nothing."""
    if choice is None or state.fight is None:
        return ""
    given = [(p, row) for p, row in _paths(state, data) if choice in p.orders(state, row)]
    return next((said for p, row in given if (said := p.idles(state, row, choice))), "")


def takes_turn(sim: Simulation) -> str:
    """The words, if a rule takes the character's next turn now."""
    return next((said for p, row in _acting(sim) if (said := p.takes_turn(sim, row))), "")


# The turn, and the exchange's end ---------------------------------------------------------------------------


def act_of(move: str, skill: Skill | None) -> str:
    """What kind of turn a move makes: `attack`, `guard`, `step` (a Move skill), `run` (a plain flight) or
    `still` (a cast, an item, a look, talk)."""
    if move == "flee":
        return "step" if skill is not None and skill.form == "move" else "run"
    return move if move in ("attack", "guard") else "still"


def first_act(state: GameState, data: GameData, move: str, skill: Skill | None) -> dict[str, str]:
    """What `extra_move_granted` keeps of a first move, for a character with a path that runs only."""
    return {"act": act_of(move, skill)} if running(state, data) else {}


def _acts(state: GameState, act: str) -> frozenset[str]:
    """What the exchange's moves were, `act` being the last of them."""
    return frozenset({act, fight_of(state).first_act} - {""})


def scan(sim: Simulation, begun: int) -> Found:
    """Which conditions came off a foe, which foes fell and which skills were used, in the events since
    `begun`. One that fell keeps its conditions until `exchange_ended`, so they can still be read."""
    by_id = {f.id: f for f in fight_of(sim.state).foes}
    ended, fell, used, tied = [], [], [], False
    for type_, p in sim.events[begun:]:
        tied = tied or (type_ == "foe_hit" and p.get("source") in ("tie", "tether") and p["hits"] > 0)
        if type_ == "condition_ended":
            ended.append((by_id[p["foe"]], str(p["condition"])))
        elif type_ == "foe_hit" and by_id[p["foe"]].hp <= 0 and by_id[p["foe"]] not in fell:
            fell.append(by_id[p["foe"]])
        elif type_ == "skill_spent":
            used.append(str(p["skill"]))
    return Found(ended, fell, used, tied)


def started(sim: Simulation) -> None:
    for p, row in _acting(sim):
        p.started(sim, row)


def between(sim: Simulation, begun: int) -> None:
    """The first of two moves is done: what it saw is told now, as the second one's scan starts later."""
    if list(_paths(sim.state, sim.rules.data)):
        found = scan(sim, begun)
        for p, row in _acting(sim):
            p.between(sim, row, found)


def end(sim: Simulation, act: str, damage: int, hitters: Sequence[Foe] = (), begun: int = 0) -> int:
    """The exchange's end, while the character is up and a foe stands. `act` is what the move was, `damage`
    the HP the blows cost, `hitters` whose blow was above 0 %. Returns how many foes the paths felled. A path
    whose turn comes once none stands is not asked: the fight is won."""
    state, fight = sim.state, sim.state.fight
    if fight is None or not (up := list(_paths(state, sim.rules.data))):
        return 0
    acts, up_first = _acts(state, act), len(fight.standing)
    for p, row in _acting(sim, up):
        if state.downed or not fight.standing:
            break
        p.end(sim, row, Turn(acts, damage, tuple(hitters), scan(sim, begun)))
    return up_first - len(fight.standing)


def ticks(sim: Simulation, foe: Foe, condition: str) -> bool:
    """Whether a condition counts down at this exchange's end. One that stops a foe always does."""
    data = sim.rules.data
    if condition == AWAY or stops(data, condition):
        return True
    return all(p.counts_down(sim.state, row, foe, condition) for p, row in _paths(sim.state, data))


def after_tick(sim: Simulation, begun: int) -> list[Later]:
    """Once the conditions have ticked, before victory is tested. What it returns is put on by `land`."""
    state = sim.state
    if state.downed or state.fight is None or not state.fight.standing:
        return []
    up = list(_paths(state, sim.rules.data))
    found = scan(sim, begun) if up else Found()
    return [replace(x, by=sim.by) for p, row in _acting(sim, up) for x in p.after_tick(sim, row, found)]


def land(sim: Simulation, later: Sequence[Later]) -> None:
    """The exchange is closed and the fight goes on: what `after_tick` left goes on the foes, and each path
    sees what they show next."""
    for x in later:
        if x.foe.hp:
            with sim.done_by(x.by):
                put(sim, x.foe, x.condition, x.exchanges, x.tag)
    for p, row in _acting(sim):
        p.drawn(sim, row)


def won(sim: Simulation) -> None:
    for p, row in _acting(sim):
        p.won(sim, row)


# Uses with no roll (MF7) -----------------------------------------------------------------------------------


def check_hazard(state: GameState, data: GameData, hazard: str) -> None:
    """A skill's own rule may keep one kind of hazard from ever doing damage (Rolling Fall)."""
    for p, row in _paths(state, data):
        if p.keeps_off(row, hazard):
            raise Rejected(f"{row.name} keeps {hazard.strip()} from hurting the character")


def has_use(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether the skill's own rule ever works with no roll, whatever stops it just now."""
    if not affinity_on(state) or not _ruled(state, data, skill):
        return False
    return type(joined.rule_of(skill)).no_use is not Path.no_use


def on_top(state: GameState) -> list[str]:
    """The character's skills whose `use` also works in a fight, on top of the turn's move (MF7, D-228)."""
    if state.fight is None or not affinity_on(state):
        return []
    return [s for s in state.usable_skills if (rule := joined.RULES.get(s)) is not None and rule.on_top]


def no_use(state: GameState, data: GameData, skill: Skill, target: str) -> str | None:
    """Why the skill can't be used with no roll now, or None if it can: outside a fight, and in one if its
    rule says so (`on_top`)."""
    if not affinity_on(state) or not _ruled(state, data, skill):
        return f"{skill.name} has no use of this kind outside a fight"
    if state.fight is not None and not joined.rule_of(skill).on_top:
        return "in a fight, a skill rides fight_move"
    return joined.rule_of(skill).no_use(state, data, joined.row_of(data, skill), target)


def free_use(state: GameState, data: GameData, skill: Skill, target: str) -> bool:
    """Whether this use outside a fight has been paid for already (MF15.S3)."""
    return joined.rule_of(skill).free_use(state, joined.row_of(data, skill), target)


def use(sim: Simulation, skill: Skill, target: str) -> str:
    return joined.rule_of(skill).use(sim, joined.row_of(sim.rules.data, skill), target)


def lasting(state: GameState, data: GameData) -> list[dict[str, str]]:
    """What the skills with a rule of their own hold between fights, as `lasting.rows` gives its own (MF7)."""
    if not affinity_on(state):
        return []
    return [
        {"name": row.name, "does": said}
        for p, row in joined.rules(state, data)
        if (said := p.lasts(state, row))
    ]


def short_rest(state: GameState, data: GameData) -> dict[str, int]:
    """What the skills held add to a short rest taken now, in percent points by pool (D-218)."""
    found = {"hp": 0, "mana": 0, "stamina": 0}
    for p, row in _paths(state, data):
        for pool, more in p.short_rest(state, row).items():
            found[pool] += more
    return found


def short_rested(sim: Simulation) -> None:
    for p, row in _acting(sim):
        p.short_rested(sim, row)


def rested(sim: Simulation) -> None:
    for p, row in _acting(sim):
        p.rested(sim, row)
