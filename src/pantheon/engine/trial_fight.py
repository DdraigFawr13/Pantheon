"""What a Trial's fight holds for the player before they take it, and the engine's own moves in it
(MF8.S10b, D-233).
The rules of the fight are in `engine/trials.py`; this module also reads the tools, which read that."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pantheon.engine import effects, foe_hp, own_paths, trials
from pantheon.engine.checks import CheckOdds, Outcome
from pantheon.engine.combat import blow_percent, foretell
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool, can_attack, check_preview
from pantheon.engine.traits import rolled_stat, skill_data
from pantheon.world.schemas import GameData, Skill


@dataclass(frozen=True, slots=True)
class Terms:
    """How the fight stands before its first move."""

    foe: str
    attack: str  # The character's strongest: a skill's name, or empty for a plain attack.
    hits: int  # How many Successes with it bring the foe down.
    strikes: int  # How many of the foe's plain strikes the character can take and still stand.
    odds: CheckOdds  # Of that attack, and the stat it rolls on.
    stat: str


def _opened(state: GameState, rules: Rules) -> GameState:
    """The fight on a copy, with its foe about to strike."""
    sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
    trials.fight(sim)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = next(
        i.id for i in rules.data.combat.intents if i.damage_percent and not i.guards
    )
    return sim.state


def _attacks(state: GameState, rules: Rules) -> list[Skill | None]:
    """A plain attack, and each attack skill that could be used in the first turn."""
    assert state.fight is not None
    found: list[Skill | None] = [None]
    for name in state.usable_skills:
        skill = skill_data(state, rules.data, name)
        if skill is None or skill.form not in effects.HIT_FORMS or own_paths.no_hit(rules.data, skill):
            continue
        if can_attack(state, rules.data, state.fight.foes[0], name):
            found.append(skill)
    return found


def _stat(state: GameState, data: GameData, skill: Skill | None) -> str:
    """The best stat, or the one the skill's affinity rolls."""
    return rolled_stat(
        state, data, skill.id if skill is not None else None, foe_hp.best_stat(state), "attack"
    )


def _move(state: GameState, data: GameData, skill: Skill | None) -> dict[str, Any]:
    named = {"skill": skill.id} if skill is not None else {}
    return {"move": "attack", "target": "f1", "stat": _stat(state, data, skill), **named}


def _strongest(now: GameState, rules: Rules) -> tuple[Skill | None, int, CheckOdds]:
    """The attack whose Success takes the most HP from the foe, that HP, and what it rolls with."""
    assert now.fight is not None
    foe, best = now.fight.foes[0], []
    for skill in _attacks(now, rules):
        after, _ = foretell(now, rules, foe.id, Outcome.SUCCESS, skill, _stat(now, rules.data, skill))
        assert after.fight is not None
        odds = check_preview(now, rules.data, _move(now, rules.data, skill))
        best.append((foe.hp - after.fight.foes[0].hp, odds.chance, skill, odds))
    size, _, skill, odds = max(best, key=lambda row: row[:2])
    return skill, size, odds


def terms(state: GameState, rules: Rules) -> Terms:
    now = _opened(state, rules)
    assert now.fight is not None
    foe = now.fight.foes[0]
    skill, size, odds = _strongest(now, rules)
    blow = rules.data.combat.blow_cost(now.tier, blow_percent(now, rules.data, foe))
    return Terms(
        foe=foe.name,
        attack=skill.name if skill is not None else "",
        hits=-(-foe.hp // max(1, size)),
        strikes=(now.hp - 1) // max(1, blow),
        odds=odds,
        stat=_stat(now, rules.data, skill),
    )


def ensure(sim: Simulation) -> bool:
    """With no choices from the narrator, the engine offers its own: attack, block or talk (NAR-07)."""
    state = sim.state
    if not state.in_trial_fight or sim.suggested:
        return False
    skill, _, _ = _strongest(state, sim.rules)
    stat = foe_hp.best_stat(state)
    actions = [
        {
            "label": f"Attack with {skill.name}" if skill is not None else "Attack with all you have",
            "fight": _move(state, sim.rules.data, skill),
            "violent": True,
            "cost": "it can strike back",
        },
        {"label": "Block what comes", "fight": {"move": "guard", "stat": stat}},
        {"label": "Talk your foe into giving up", "fight": {"move": "settle", "target": "f1", "stat": stat}},
    ]
    told = apply_tool(sim, "suggest_actions", {"actions": actions})
    if not told.accepted:
        raise Rejected(told.reason)
    return True
