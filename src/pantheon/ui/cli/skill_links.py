"""What a foe's state opens up now, for its row on the fight page, while the engine allows it (D-276)."""

from __future__ import annotations

from pantheon.engine import effects, magic, own_paths, settle, skill_growth, tools
from pantheon.engine.checks import adds
from pantheon.engine.own.conjuring import HAMMER
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rejected
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Skill


def _attacks(state: GameState, data: GameData) -> list[Skill]:
    return [
        skill
        for key in state.usable_skills
        if (skill := skill_data(state, data, key))
        and skill.form in effects.HIT_FORMS
        and not own_paths.no_hit(data, skill)
    ]


def _strikes(data: GameData, attacks: list[Skill]) -> list[Skill]:
    """Plain martial strikes bypass guard. Leave special attacks to their own rules."""
    return [
        skill
        for skill in attacks
        if skill.form == "strike"
        and skill.pool == "stamina"
        and not skill.effects
        and not skill.affinities
        and not own_paths.guard_stops(data, skill)
    ]


def _price(state: GameState, data: GameData, move: tools.FightMove) -> str | None:
    try:
        tools.check_terms(state, data, move.model_dump(exclude_none=True))
        price = tools.skill_price(state, data, move)
    except Rejected:
        return None
    return f" ({price})" if price else ""


def _guard(state: GameState, data: GameData, foe: Foe) -> list[str]:
    lines = []
    for key, choice, tip in (
        ("mana_blade", None, "gets through the block and restores mana on a hit"),
        ("conjure_weapon", HAMMER, "can break through the block with a hammer"),
    ):
        if key not in state.usable_skills or not (skill := skill_data(state, data, key)):
            continue
        move = tools.FightMove(move="attack", stat="intellect", target=foe.id, skill=key, choice=choice)
        if (cost := _price(state, data, move)) is not None:
            lines.append(f"{skill.name}{cost} {tip}.")
    for skill in _strikes(data, _attacks(state, data)):
        move = tools.FightMove(move="attack", stat="vigor", target=foe.id, skill=skill.id)
        if (cost := _price(state, data, move)) is not None:
            lines.append(f"{skill.name}{cost} gets through the block on a hit.")
            break
    return lines


def openings(state: GameState, data: GameData, foe: Foe) -> list[str]:
    """Show one affordable follow-up and an alternative to hitting. Neither executes a move."""
    fight = state.fight
    if not fight or state.downed or foe not in fight.reachable:
        return []
    lines = _guard(state, data, foe) if magic.guarding(data, foe) else []
    for why, bonus in settle.bonuses(state, data, "settle", foe.id):
        try:
            tools.check_terms(state, data, {"stat": "presence", "move": "settle", "target": foe.id})
        except Rejected:
            continue
        lines.append(f"{why} · {adds(bonus)} to talk them down. What could you offer?")
    if not data.elements or not any(foe.conditions.get(p.condition) for p in data.elements.pairs):
        return lines
    for skill in _attacks(state, data):
        mine = skill_growth.weighs_as(state, skill, magic.attack_affinities(state, data, skill))
        _, _, pair_id = magic.hits_after_modifiers(data, foe, skill, 1, mine)
        if not pair_id:
            continue
        pair = next(p for p in data.elements.pairs if p.id == pair_id)
        move = tools.FightMove(move="attack", stat="intellect", target=foe.id, skill=skill.id)
        if (cost := _price(state, data, move)) is None:
            continue
        end = f" and ends {pair.condition}" if pair.ends else ""
        lines.append(f"If {skill.name}{cost} lands while this foe is {pair.condition}, it adds a hit{end}.")
        break
    return lines
