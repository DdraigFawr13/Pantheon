"""Talents for the affinities' own things (docs/specs/affinity-own.md, "Talents"; MP3.S13, D-199).

Most move the character's own thing by one step: the first path carried that has one (`own_paths.stepped`), by
that path's own rule (`Path.step`). Heal Instead and Repeat Combination are called on with a move, so
`talent_moves` settles whether they can be; Free Combination is a free use, as `talents.free_cast` has it.
The numbers are the Talent's params. `combat` and `tools` call these where the moment comes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from pantheon.engine import affinity, effects, outside_feats, own, own_paths, talent_ways
from pantheon.engine.checks import CheckResult, Outcome, adds, resolve_check
from pantheon.engine.own.parts import Path, heal, mark, marked
from pantheon.engine.state import Foe, GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill, Talent

SHARED = "shared_power"  # Marked by the turn's one step from another affinity.
ARMED, SPENT = "armed", "spent"  # `GameState.own_early`.
STEPS = ("own_start", "own_on_miss", "own_from_any", "own_carry")
JOINS = ("join_free", "join_again")
_ATTACKS = ("bolt", "strike")
KINDS = frozenset((*STEPS, *JOINS, "own_empty", "own_heal", "own_early"))  # The kinds `fits` answers for.


def _mine(state: GameState, data: GameData, start: bool = False) -> OwnThing | None:
    if not affinity.on(state):
        return None
    if start and talent_ways.grew(state, data, "own_start", 2) is not None:  # The player's choice (D-257).
        at = state.skill_notes.get("own_start", {}).get("at")
        if (row := _starts(state, data).get(str(at))) is not None:
            return row
    return own_paths.stepped(state, data, start)


def _starts(state: GameState, data: GameData) -> dict[str, OwnThing]:
    """By affinity, the first path carried that a fight can start a step in."""
    found: dict[str, OwnThing] = {}
    for row in own_paths.carried(state, data):
        if row.step == "any":
            found.setdefault(row.affinity, row)
    return found


def startable(state: GameState, data: GameData) -> list[str]:
    return list(_starts(state, data))


def keeps_sleeping(state: GameState, data: GameData) -> str | None:
    """Carry Over, way 1 (D-257): what is kept for the next fight stays through a full rest too."""
    return state.own_kept if talent_ways.grew(state, data, "own_carry", 1) is not None else None


def _step(sim: Simulation, row: OwnThing, steps: int, foe: Foe | None, start: bool = False) -> list[str]:
    """Move it. It goes on `foe`, or on the first one standing if that one is down or there is none."""
    fight = sim.state.fight
    assert fight is not None
    words = []
    for _ in range(steps):
        near = fight.reachable or fight.standing
        on = foe if foe is not None and foe.hp else next(iter(near), None)
        words += own.RULES[row.id].step(sim, row, on, start)
    return words


# Which of them an offer may hold ----------------------------------------------------------------------------


def near(state: GameState, data: GameData, skills: Sequence[Skill]) -> list[OwnThing]:
    """The paths with a rule that run now, or that one of these skills would start."""
    ids, up = {s.id for s in skills}, own.running(state, data)
    return [t for t in data.own_things if t.id in own.RULES and (t.id in up or not ids.isdisjoint(t.skills))]


def fits(
    state: GameState,
    data: GameData,
    chosen: Talent,
    skills: Sequence[Skill],
    paths: Sequence[OwnThing] | None = None,
) -> bool:
    """Whether one of these Talents would do something for the character; any other kind does not ask. As for
    every Talent (D-197), `skills` are those held and those on open offers, so a path that one of them starts
    counts as carried: the only offer comes before the first skill is picked. `paths` are those `near` finds,
    for a caller that asks about many Talents."""
    kind = chosen.kind
    if kind not in KINDS:
        return True
    if not affinity.on(state):
        return False
    if kind in JOINS:
        return own_paths.may_join(state, data)
    rows = near(state, data, skills) if paths is None else paths
    match kind:
        case "own_empty":
            return any(t.stock is not None for t in rows)
        case "own_heal":
            return any(type(own.RULES[t.id]).extra_hits is not Path.extra_hits for t in rows)
        case "own_early":
            return any(own.RULES[t.id].starts(state, data, t) > 0 for t in rows)
        case "own_start" | "own_carry":
            return any(t.step == "any" for t in rows)
        case "own_on_miss":
            return any(t.step for t in rows)
    attacks = [s for s in skills if s.form in _ATTACKS]
    steps = [t for t in rows if t.step and not own.RULES[t.id].any_hit]
    return any(a != t.affinity for t in steps for s in attacks for a in s.affinities)


# A fight's start and end ------------------------------------------------------------------------------------


def _first_step(state: GameState, data: GameData) -> OwnThing | None:
    """The first path carried whose stock a fight starts with: what Spend Early uses up."""
    up = own.running(state, data).values()
    return next((t for t in up if own.RULES[t.id].starts(state, data, t) > 0), None)


def started(sim: Simulation) -> None:
    """The fight begins with what Carry Over kept or Head Start gives, and without what was spent early."""
    state, data = sim.state, sim.rules.data
    kept, early, row = state.own_kept, state.own_early, _mine(state, data, start=True)
    if kept is not None:
        sim.emit("own_kept", {"path": None})
    gives = one(state, data, "own_start")
    if kept is not None and row is not None and row.id == kept:
        gives = one(state, data, "own_carry") or gives
    rested = talent_ways.grew(state, data, "own_start", 1)
    if rested is not None and outside_feats.kept(state, rested).get("rested"):  # After a short rest (D-257).
        outside_feats.spend_rested(sim, rested)
        if row is not None:
            _step(sim, row, 1, None, start=True)
    lent = talent_ways.grew(state, data, "own_early", 1)
    if lent is not None and outside_feats.kept(state, lent).get("ally"):  # Spent on the companion (D-257).
        from pantheon.engine import companion  # It imports the rules below this one.

        outside_feats.keep(sim, lent, {"ally": None})
        companion.steadied(sim, lent.id, lent.label, double=True)
    if gives is not None and row is not None:
        _step(sim, row, int(gives.params["steps"]), None, start=True)
        whole = int(gives.own.kept.get("carry", 0)) if gives.kind == "own_carry" else 0
        if whole and row.stock is not None and state.fight is not None:  # All of it, once a day (D-257).
            own.move_stock(sim, row, max(whole, state.fight.counts.get(row.stock, 0)), f"{gives.label}. ")
            kept_on = {k: v for k, v in gives.own.kept.items() if k != "carry"}
            sim.emit("talent_kept", {"talent": gives.id, "keeps": kept_on})
    if early:
        sim.emit("own_early", {"to": ""})
        if early == SPENT and (first := _first_step(state, data)) is not None:
            assert state.fight is not None and first.stock is not None
            own.move_stock(sim, first, state.fight.counts.get(first.stock, 0) - 1, "Spent early. ")


def fight_ending(sim: Simulation) -> None:
    """Carry Over: whether there is any of it left to keep, read before the fight is gone."""
    state, data = sim.state, sim.rules.data
    row, held = _mine(state, data, start=True), one(state, data, "own_carry")
    if state.fight is None or row is None or held is None:
        return
    if own.RULES[row.id].holds(state, row):
        said = f"{held.label}: a step of {row.name} is kept for the next fight"
        count = state.fight.counts.get(row.stock, 0) if row.stock is not None else 0
        if held.way(2) and count > 1 and held.own.kept.get("day") != state.day:  # D-257.
            sim.emit("talent_kept", {"talent": held.id, "keeps": {"carry": count, "day": state.day}})
            said = f"{held.label}: all of your {row.name} is kept for the next fight"
        sim.emit("own_kept", {"path": row.id, "tag": said})


# In a fight -------------------------------------------------------------------------------------------------


def missed(sim: Simulation, target: str | None) -> list[str]:
    """Learn from Misses: an attack has failed."""
    state, data = sim.state, sim.rules.data
    gives, row = one(state, data, "own_on_miss"), _mine(state, data)
    if gives is None or row is None or state.fight is None:
        return []
    foe = next((f for f in state.fight.standing if f.id == target), None)
    return _step(sim, row, int(gives.params["steps"]), foe)


def dodged(sim: Simulation) -> list[str]:
    """Learn from Misses, way 1 (D-257): a foe's attack has missed the character."""
    held = talent_ways.grew(sim.state, sim.rules.data, "own_on_miss", 1)
    return missed(sim, None) if held is not None else []


def marks_anyway(sim: Simulation, target: str | None, skill: Skill | None) -> list[str]:
    """Learn from Misses, way 2 (D-257): once a fight, an attack skill that fails still leaves its mark."""
    state, data = sim.state, sim.rules.data
    held = talent_ways.grew(state, data, "own_on_miss", 2)
    foe = next((f for f in state.fight.standing if f.id == target), None) if state.fight is not None else None
    if held is None or foe is None or skill is None or skill.form not in _ATTACKS:
        return []
    if talent_ways.spent(state, held, 2):
        return []
    talent_ways.spend(sim, held, 2)
    words = effects.leave_marks(sim, foe, skill)
    return [f"{held.label}: the attack fails and still leaves its mark.", *words]


def shared_cast(sim: Simulation, skill: Skill) -> list[str]:
    """Shared Power, way 2 (D-257): a skill of another affinity that worked moves it, with no damage done."""
    state, data = sim.state, sim.rules.data
    gives, row = talent_ways.grew(state, data, "own_from_any", 2), _mine(state, data)
    if gives is None or row is None or marked(state, SHARED) or not skill.affinities:
        return []
    if row.affinity in skill.affinities:
        return []
    mark(sim, SHARED)
    return _step(sim, row, int(gives.params["steps"]), None)


def shared(sim: Simulation, blow: own.Blow) -> list[str]:
    """Shared Power: a clean hit with a skill of another affinity moves it too, once a turn. Not when any hit
    does already, nor when this one has just used it up; and a joined skill of its own affinity only if
    nothing in it moves it."""
    state, data = sim.state, sim.rules.data
    gives, row = one(state, data, "own_from_any"), _mine(state, data)
    if gives is None or row is None or marked(state, SHARED):
        return []
    if blow.skill is None and gives.way(1) and blow.hits and not own.RULES[row.id].any_hit:  # D-257.
        mark(sim, SHARED)
        return _step(sim, row, int(gives.params["steps"]), blow.foe)
    if blow.skill is None or not (blow.hits or gives.way(2)):
        return []
    rule, of = own.RULES[row.id], blow.skill.affinities
    moved = row.affinity in of and (rule.fed or blow.skill.leans == row.id)
    if rule.any_hit or moved or not any(a != row.affinity for a in of) or rule.used_up(row, blow):
        return []
    mark(sim, SHARED)
    return _step(sim, row, int(gives.params["steps"]), blow.foe)


def heal_instead(sim: Simulation, hits: int) -> list[str]:
    """Heal Instead: what `hits` its own thing would have added are worth, together."""
    if not hits:
        return []
    held = one(sim.state, sim.rules.data, "own_heal")
    assert held is not None
    name = held.label
    if talent_ways.said(sim.state, held, "companion") and _ally_hurt(sim.state, sim.rules.data):
        return [_heal_ally(sim, held, int(held.params["percent"]) * hits)]
    healed = heal(sim, int(held.params["percent"]) * hits, name)
    return [f"{name}: {hits} extra hit{'s' if hits > 1 else ''} not struck, {healed} HP healed instead."]


def _ally_hurt(state: GameState, data: GameData) -> int:
    """The hits the companion in the fight has lost, if they are up."""
    from pantheon.engine import companion  # It imports the rules below this one.

    ally = state.fight.ally if state.fight is not None else None
    return companion.full_hits(data, ally) - ally.hits_left if ally is not None and ally.hits_left else 0


def heals_ally(state: GameState, data: GameData, says: dict[str, str]) -> Held | None:
    """Heal Instead, way 1 (D-257): the Talent, if this move heals a companion who is hurt."""
    held = talent_ways.grew(state, data, "own_heal", 1)
    wants = held is not None and "companion" in says.get(held.id, "").lower().split()
    return held if wants and _ally_hurt(state, data) else None


def _heal_ally(sim: Simulation, held: Held, percent: int) -> str:
    from pantheon.engine import companion

    ally = sim.state.fight.ally if sim.state.fight is not None else None
    assert ally is not None
    full = companion.full_hits(sim.rules.data, ally)  # They count in hits, and get at least one back.
    hits = min(math.ceil(full * percent / 100), full - ally.hits_left)
    words = f"{ally.name} gets back {hits} hit{'' if hits == 1 else 's'}"
    part = {"skill": held.id, "by": held.label, "name": ally.name, "part": "mend", "hits": hits}
    sim.emit("ally_part", {**part, "words": words})
    return f"{held.label}: {words}."


def won(sim: Simulation) -> None:
    """Heal Instead, way 2 (D-257): what is still held as a fight is won heals once more."""
    state, data = sim.state, sim.rules.data
    held, row = talent_ways.grew(state, data, "own_heal", 2), _mine(state, data)
    if held is not None and row is not None and own.RULES[row.id].holds(state, row):
        heal(sim, int(held.params["percent"]), held.label)


def _empty(state: GameState, data: GameData) -> Held | None:
    """Empty Reserves, while the first path carried with a stock holds none."""
    gives = one(state, data, "own_empty")
    if gives is None or state.fight is None:
        return None
    stock = next((t.stock for t in own.running(state, data).values() if t.stock is not None), None)
    if stock is None:
        return None
    lasts = gives.way(1) and gives.in_fight(state).emptied == state.fight.exchange  # One turn more (D-257).
    return gives if lasts or not state.fight.counts.get(stock, 0) else None


def emptied(state: GameState, data: GameData) -> dict[str, dict[str, int]]:
    """As a turn begins with none held: the Talent whose bonus also counts in the next one (D-257)."""
    gives = talent_ways.grew(state, data, "own_empty", 1)
    if gives is None or state.fight is None:
        return {}
    stock = next((t.stock for t in own.running(state, data).values() if t.stock is not None), None)
    none = stock is not None and not state.fight.counts.get(stock, 0)
    return {gives.id: {"emptied": state.fight.exchange + 1}} if none else {}


def defence_bonus(state: GameState, data: GameData) -> int:
    gives = _empty(state, data)
    return int(gives.params["defence"]) if gives is not None else 0


# On a check -------------------------------------------------------------------------------------------------


def check_bonus(state: GameState, data: GameData, move: str | None) -> list[tuple[str, int]]:
    """What they add to a check, by the Talent's name: an attack with none held, or the one roll outside a
    fight that Spend Early was called for."""
    found = []
    gives = _empty(state, data)
    if gives is not None and (move == "attack" or (gives.way(2) and move in ("trick", "settle"))):
        found.append((gives.label, int(gives.params["attack"])))
    early = one(state, data, "own_early")
    if early is not None and state.fight is None and state.own_early == ARMED:
        found.append((early.label, int(early.params["bonus"])))
    return found


def can_spend_early(state: GameState, data: GameData) -> bool:
    ready = one(state, data, "own_early") is not None and state.fight is None and not state.own_early
    return ready and _first_step(state, data) is not None


def can_spend_late(sim: Simulation) -> str | None:
    """Spend Early, way 2 (D-257): the check whose result the bonus would still make better, or None. It was
    the last thing done, outside a fight, and the dice decided it."""
    state, data, check_id = sim.state, sim.rules.data, sim.last_check
    held = talent_ways.grew(state, data, "own_early", 2)
    if held is None or check_id is None or not can_spend_early(state, data) or check_id in sim.put_away:
        return None
    now, was = _with_bonus(sim, held, check_id), sim.checks[check_id]
    searched = sim.search_check is not None and sim.search_check[0] == check_id
    if was is not Outcome.FAILURE and (searched or check_id in sim.studies or check_id in sim.vow_checks):
        return None  # What it found has been told already.
    return check_id if now is not None and _BETTER.index(now.outcome) < _BETTER.index(was) else None


_BETTER = (Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE)


def _with_bonus(sim: Simulation, held: Held, check_id: str) -> CheckResult | None:
    """The same roll with the bonus on it; None for a check with no roll of its own."""
    said = (p for t, p in reversed(sim.events) if t in ("check_rerolled", "check_resolved"))
    roll = next((p.get("roll") for p in said if p["check_id"] == check_id), None)
    if roll is None:
        return None
    request = sim.check_requests[check_id]
    more = replace(request, bonus=request.bonus + int(held.params["bonus"]))
    return resolve_check(sim.rng, more, roll)


def spend_late(sim: Simulation, check_id: str) -> dict[str, Any]:
    """The bonus goes on the roll just seen, and the next fight starts with 1 less."""
    from pantheon.engine.oaths import settled_words  # It reads rules that read the Talents.

    held = talent_ways.grew(sim.state, sim.rules.data, "own_early", 2)
    if held is None or can_spend_late(sim) != check_id:
        raise Rejected("it would not change the last roll, or nothing is left to spend")
    result = _with_bonus(sim, held, check_id)
    assert result is not None
    sim.checks[check_id] = result.outcome
    sim.emit("own_early", {"to": SPENT, "tag": f"{held.label}: spent on the roll you have just seen"})
    found = {"check_id": check_id, "outcome": result.outcome.value, "complication": result.complication}
    odds = {"chance": result.chance, "modifier": result.modifier, "needed": result.needed}
    sim.emit("check_rerolled", {**found, "roll": result.roll, **odds, "late": held.label})
    words = settled_words(sim, check_id, result.outcome)
    return {**found, **({"summary": words} if words else {})}


def spend_for_ally(sim: Simulation) -> None:
    """Way 1 (D-257): it goes to the companion, whose first attack of the next fight almost always hits."""
    held = talent_ways.grew(sim.state, sim.rules.data, "own_early", 1)
    if held is None:
        raise Rejected("only the character's own roll gets it")
    _check_early(sim, held)
    sim.emit("own_early", {"to": SPENT})
    outside_feats.keep(sim, held, {"ally": 1}, "it goes to your companion's first attack in the next fight")


def spend_early(sim: Simulation) -> None:
    """Spend Early: the next check outside a fight gets the bonus, and the next fight starts with 1 less."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, "own_early")
    if held is None:
        raise Rejected("no Talent of the character's spends a fight's first step early")
    stock = _check_early(sim, held)
    more = adds(int(held.params["bonus"]))
    said = f"{held.label}: {more} on the next roll, and the next fight starts with 1 less"
    sim.emit("own_early", {"to": ARMED, "tag": f"{said} ({data.counts[stock].name})"})


def _check_early(sim: Simulation, held: Held) -> str:
    """Refuse to spend what is not there. Returns the stock it comes from."""
    state, name = sim.state, held.label
    if state.fight is not None:
        raise Rejected(f"{name} works outside a fight")
    if state.own_early:
        how = "ready for the next roll" if state.own_early == ARMED else "used until the next fight"
        raise Rejected(f"{name} is {how} already")
    row = _first_step(state, sim.rules.data)
    if row is None or row.stock is None:
        raise Rejected("a fight would start with nothing to spend early")
    return row.stock
