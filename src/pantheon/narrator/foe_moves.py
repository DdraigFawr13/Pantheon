"""What answers the moves the foes show next, told before the fight's choices are written (D-232 (6)).

The player asked why the best move was not on the buttons: the narrator writes them and was never told what a
shown move means, or which skills get past a guard. Every fact here is the engine's own rule for this state.
"""

from __future__ import annotations

from pantheon.engine import answers, casting, effects, own, own_paths, turns_up
from pantheon.engine.combat import blow_percent
from pantheon.engine.magic import guarding, skill_affinities, weak_to
from pantheon.engine.rare_foes import in_step
from pantheon.engine.state import Foe, GameState
from pantheon.engine.tools import can_attack
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Skill


def _attacks(state: GameState, data: GameData, foe: Foe) -> list[Skill]:
    """The attack skills the character could use on this foe now: known, rested and paid for."""
    found = []
    for name in state.usable_skills:
        skill = skill_data(state, data, name)
        if skill is None or skill.form not in effects.HIT_FORMS or own_paths.no_hit(data, skill):
            continue
        if can_attack(state, data, foe, name):
            found.append(skill)
    return found


def _past_guard(state: GameState, data: GameData, foe: Foe, skill: Skill) -> bool:
    acts = effects.active(state, data, skill)
    return (
        (skill.form == "strike" and not own_paths.guard_stops(data, skill))
        or effects.ignores_guard(acts)
        or own.ignores_guard(state, data, foe, skill)
    )


def _named(skills: list[Skill]) -> str:
    return ", ".join(f"{s.name} ({s.id})" for s in skills)


def _answer(state: GameState, data: GameData, foe: Foe) -> str:
    """What this foe's shown move asks for, or nothing for a plain one with no weakness to use."""
    ready, said = _attacks(state, data, foe), []
    intent = next(i for i in data.combat.intents if i.id == foe.intent)
    if guarding(data, foe) and not in_step(state):
        through = [s for s in ready if _past_guard(state, data, foe, s)]
        counters = [_named(through)] if through else []
        if own.ignores_guard(state, data, foe, None):
            counters.append("a plain attack")
        # Conjure Weapon cannot pass the generic probe without an explicit shape.
        if "conjure_weapon" in state.usable_skills and can_attack(
            state, data, foe, "conjure_weapon", choice="hammer"
        ):
            weapon = skill_data(state, data, "conjure_weapon")
            if weapon is not None:
                counters.append(f"{weapon.name} (conjure_weapon, choice hammer)")
        said.append("is on its guard: it strikes nobody this turn, and its guard weakens an attack")
        said.append(
            f"these get past the guard: {', '.join(counters)}"
            if counters
            else "no attack skill ready now gets past it, so it is a turn to heal, study, get ready or go "
            "for another foe"
        )
    elif intent.id == casting.HEAVY and blow_percent(state, data, foe):
        said.append("shows a heavy blow: guard against it, or stop it with an attack that lands")
    weak = set(weak_to(data, foe))
    if fits := [s for s in ready if weak & set(skill_affinities(state, data, s))]:
        said.append(f"it is weak to {_named(fits)}")
    return f"{foe.id} ({foe.name}) {'; '.join(said)}." if said else ""


def words(state: GameState, data: GameData) -> str:
    """The line for the step that writes a fight's choices; empty when the engine names the choices itself."""
    if state.fight is None or state.downed or answers.asked(state) or casting.building(state):
        return ""
    found = [a for f in state.fight.reachable if (a := _answer(state, data, f))]
    if turns_up.paired(state) and len(state.fight.reachable) == 2:
        leader = next(f for f in state.fight.foes if f.threat == "standard")
        partner = next(f for f in state.fight.foes if f.threat == "minion")
        found.append(
            f"Show their different risks through their footing. Left alone, {leader.name} tends to brace "
            f"and {partner.name} tends to rush. Keep the moves they show now."
        )
    if not found:
        return ""
    return (
        f"[What the foes show next. {' '.join(found)} One suggested action is the best answer to this, with "
        "its skill in the action's fight. Don't say which one it is.]"
    )
