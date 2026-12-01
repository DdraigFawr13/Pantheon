"""Magic: skill forms and sizes in fights, and conditions on foes (docs/specs/magic.md; D-056, D-058).

Magic S1 builds forms in fights and the `held` condition. Every amount comes from `world/data/sizes.yaml` and
`conditions.yaml`; the narrator only names the skill, the move and the target (ENG-01, NAR-04, GAME-03).
"""

from __future__ import annotations

import math
from typing import Any

from pantheon.engine import talents
from pantheon.engine.checks import Outcome
from pantheon.engine.oaths import strongest
from pantheon.engine.state import Fight, Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Skill

CLEAN = frozenset({Outcome.TRIUMPH, Outcome.SUCCESS})
_STEPPED = ("ward_bonus", "move_bonus", "mend_percent", "sense_bonus")
_CAPS = {"mend_percent": 50, "move_bonus": 30, "sense_bonus": 30}
_CAST_FORMS = ("sense", "mend", "bind")
HELD = "held"


def size_of(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """A skill's size row: its rarity's row in `sizes.yaml`, plus `tier_step` per tier above 1, capped.

    `rarity` names the row used, for `form_applied`'s `size`.
    """
    skill = skill_data(data, skill_id)
    assert skill is not None and data.sizes is not None
    rarity = state.skill_rarity.get(skill.id, skill.rarity)
    row = data.sizes.rows[rarity].model_dump()  # type: ignore[index]
    step = data.sizes.tier_step * max(0, state.tier - 1)
    for key in _STEPPED:
        row[key] = min(row[key] + step, _CAPS.get(key, row[key] + step))
    return {"rarity": rarity, **row}


def check_form(data: GameData, skill: Skill | None, name: str, move: str) -> None:
    """A skill rides its form's move; a cast needs a Sense, Mend or Bind skill (Build rules, Fights)."""
    rule = data.form_rule(skill.form) if skill is not None else None
    if rule is not None and rule.move == "none":
        raise Rejected(f"{name} works only outside fights")
    if rule is not None and rule.move != move and move != "item":
        raise Rejected(f"{name} is a {rule.id}; use {rule.move}")
    if move == "cast" and (skill is None or skill.form not in _CAST_FORMS):
        raise Rejected("a cast needs a Sense, Mend or Bind skill")


def bonuses(
    state: GameState, data: GameData, skill: str | None, move: str | None, target: str | None
) -> list[tuple[str, int]]:
    """Magic's check bonuses, as (label, amount): Sense on the target foe, a Move skill on a flight, and the
    Talent's (magic S2)."""
    found = _talent_bonuses(state, data, skill_data(data, skill))
    fight = state.fight
    if fight is None:
        return found
    foe = next((f for f in fight.standing if f.id == target), None)
    if foe is not None and foe.sense_bonus:
        found.append(("Sensed", foe.sense_bonus))
    used = skill_data(data, skill)
    if move == "flee" and used is not None and used.form == "move" and used.id in state.skills:
        found.append((used.name, size_of(state, data, used.id)["move_bonus"]))
    return found


def _talent_bonuses(state: GameState, data: GameData, used: Skill | None) -> list[tuple[str, int]]:
    """`wounded_power` below half HP on any check that uses a skill; a facet's `check_bonus` on the kind's own
    checks: its forms (`extra_target`), Bind (`lingering`) or a free skill use (`first_cast_free`)."""
    kind = talents.kind(state, data)
    if kind is None or used is None or used.id not in state.skills:
        return []
    p, label = talents.params(state, data), talents.label(state, data)
    if kind == "wounded_power":
        return [(label, int(p["bonus"]))] if state.hp * 2 < state.max_hp else []
    if not p.get("check_bonus"):
        return []
    fight = state.fight
    mine = {
        "extra_target": used.form in p.get("forms", []),
        "lingering": used.form == "bind",
        "first_cast_free": fight is not None
        and (fight.free_exchange == fight.exchange or talents.free_cast(state, data, used)),
    }.get(kind, False)
    return [(label, int(p["check_bonus"]))] if mine else []


def purpose_bonus(state: GameState, data: GameData, purpose: str) -> list[tuple[str, int]]:
    """`purpose_bonus`: a bonus on `Cast` checks of that purpose, outside fights (magic S5 calls this)."""
    if talents.kind(state, data) != "purpose_bonus":
        return []
    p = talents.params(state, data)
    return [(talents.label(state, data), int(p["bonus"]))] if p["purpose"] == purpose else []


def extra_count(state: GameState, data: GameData, skill: Skill) -> int:
    """More foes a clean use of this form reaches: an `extra_target` Talent's count for its forms."""
    if talents.kind(state, data) != "extra_target":
        return 0
    p = talents.params(state, data)
    return int(p["count"]) if skill.form in p["forms"] else 0


def is_held(foe: Foe) -> bool:
    return foe.conditions.get(HELD, 0) > 0


def apply_condition(sim: Simulation, foe: Foe, condition: str, exchanges: int) -> str | None:
    """Put a condition on a foe, or record that it shook it off. Returns the words for the summary.

    A foe whose hold ended last exchange cannot be held this one (no stun-lock, third-pass rules).
    """
    fight = sim.state.fight
    assert fight is not None
    where = {"foe": foe.id, "name": foe.name, "condition": condition}
    if condition == HELD and foe.id in fight.held_last:
        sim.emit("condition_resisted", where)
        return f"{foe.name} shakes off the hold."
    if talents.kind(sim.state, sim.rules.data) == "lingering":
        exchanges += int(talents.params(sim.state, sim.rules.data)["exchanges"])
    sim.emit("condition_applied", {**where, "exchanges": exchanges})
    known = sim.rules.data.condition_of(condition)
    return f"{foe.name} is {known.name if known else condition}."


def hit_condition(data: GameData, skill: Skill) -> str | None:
    """The condition a clean Bolt or Strike of this skill's affinity puts on its target, if any."""
    if skill.affinity is None:
        return None
    return next((c.id for c in data.conditions if skill.affinity in c.applied_by), None)


def tick_conditions(sim: Simulation) -> dict[str, Any]:
    """Count every condition down one foe action, at the exchange's end before the victory test.

    Emits `condition_ended` for each that runs out and returns the `exchange_ended` payload keys: the counts
    left per foe and the foes whose hold ended (empty when no foe had a condition, so older payloads hold).
    """
    fight = sim.state.fight
    assert fight is not None
    counts: dict[str, dict[str, int]] = {}
    held_ended: list[str] = []
    for foe in fight.foes:
        if not foe.conditions:
            continue
        left = {c: n - 1 for c, n in foe.conditions.items() if n > 1}
        for condition in sorted(set(foe.conditions) - set(left)):
            sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})
            if condition == HELD:
                held_ended.append(foe.id)
        counts[foe.id] = left
    return {
        **({"conditions": counts} if counts else {}),
        **({"held_ended": held_ended} if held_ended else {}),
    }


def bolt_targets(fight: Fight, target: str, count: int) -> list[Foe]:
    """A Bolt's extra targets: the lowest-id standing foes other than its target (Build rules, Fights)."""
    return [f for f in fight.standing if f.id != target][:count]


def mend_heal(sim: Simulation, skill: Skill, outcome: Outcome) -> int:
    """HP a Mend restores: the size's percent of max HP (half on a costly success), times an Oath's
    `mend_boost` (D-060), never more than the wounds."""
    state, data = sim.state, sim.rules.data
    percent = int(size_of(state, data, skill.id)["mend_percent"])
    if outcome is Outcome.SUCCESS_AT_COST:
        percent //= 2
    elif outcome not in CLEAN:
        return 0
    boost = max(1, strongest(state, data, "mend_boost", "multiplier"))
    return min(math.ceil(state.max_hp * percent / 100) * boost, state.wounds)
