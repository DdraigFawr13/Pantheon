"""What the character's skills and class traits do for the companion in a fight (MF.S6c, D-181).

`world/data/ally_skills.yaml` gives each skill that names an ally one part, which comes with a clean outcome
on top of what the skill does for the character. A part needs someone in the fight: alone, nothing here emits
an event. A summon is never the companion and gets no parts; only a person or a bonded beast sets
`Fight.ally` (`engine/companion.py`, which spends the parts as blows are drawn and as they act).
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import prices, skill_growth
from pantheon.engine.checks import adds
from pantheon.engine.companion import ally_trait, check_order, full_hits
from pantheon.engine.state import Ally, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import AllySkill, AllyTrait, GameData, Skill


def _s(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _share(percent: int, name: str) -> str:
    whole = f"lands on the character instead of {name}"
    return whole if percent == 100 else f"costs {name} nothing, and {percent}% of it lands on the character"


def _words(rule: AllySkill, name: str, hits: int) -> str:
    """What a part does, for the preview and the summary. `hits` is what a mend gives back now."""
    blows = "next blow" if rule.blows == 1 else f"next {rule.blows} blows"
    each = "" if rule.blows == 1 else "each "
    exchanges = f"for {_s(rule.exchanges, 'exchange')}"
    said = {
        "mend": f"{name} gets back {_s(hits, 'hit')}",
        "raise": f"{name} gets up again with {_s(rule.hits, 'hit')}, still hurt after the fight",
        "shield": f"the {blows} on {name} {each}{'takes' if rule.blows == 1 else 'take'} 1 hit less",
        "take": f"the {blows} meant for {name} {each}{_share(rule.percent, name)}",
        "steady": f"{name} has {adds(rule.amount)} to hit {exchanges}",
        "sharpen": f"{name}'s hits take 1 more {exchanges}",
        "again": f"{name} acts once more this exchange",
    }
    return said.get(rule.part or "", "")


def for_two(state: GameState, data: GameData, skill: Skill | None) -> AllySkill | None:
    """The part of a skill that has grown For Two (D-258): its form's, as it has none of its own."""
    grown = skill is not None and skill_growth.has(state, skill, skill_growth.TWO)
    return data.ally_skills.two.get(skill.form or "") if grown and skill is not None else None


def at_a_cost(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether a success at a cost helps the companion too: a block For Two covers them unless it fails."""
    blocks = skill is not None and skill.form in skill_growth.BLOCKS
    return blocks and for_two(state, data, skill) is not None


def due(state: GameState, data: GameData, skill: Skill | None) -> tuple[AllySkill, Ally, str] | None:
    """The part this skill would give the companion now, with its words; None when it would do nothing."""
    ally = state.fight.ally if state.fight is not None else None
    rule = data.ally_skills.skills.get(skill.id) if skill is not None else None
    rule = for_two(state, data, skill) or rule
    if ally is None or rule is None or rule.part is None or rule.part == "hardy":
        return None
    if rule.part == "raise":
        if ally.hits_left or ally.raised:
            return None
        return rule, ally, _words(rule, ally.name, rule.hits)
    if not ally.hits_left:
        return None
    back = min(rule.hits, full_hits(data, ally) - ally.hits_left) if rule.part == "mend" else 0
    if rule.part == "mend" and back <= 0:
        return None
    return rule, ally, _words(rule, ally.name, back)


def helps(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether a clean use of this skill would do something for the companion now."""
    return due(state, data, skill) is not None


def preview(state: GameState, data: GameData, skill: Skill | None) -> str:
    """What a clean use adds for the companion, beside the skill's own effect."""
    found = due(state, data, skill)
    return found[2] if found is not None else ""


def apply(sim: Simulation, skill: Skill) -> list[str]:
    """A clean use: the companion gets the skill's part. Returns the words for the summary."""
    data = sim.rules.data
    found = due(sim.state, data, skill)
    if found is None:
        return _told(sim.state, data, skill)
    rule, ally, words = found
    hits = min(rule.hits, full_hits(data, ally) - ally.hits_left) if rule.part == "mend" else rule.hits
    given: dict[str, Any] = {"hits": hits, "blows": rule.blows, "percent": rule.percent}
    given |= {"amount": rule.amount, "exchanges": rule.exchanges}
    sim.emit(
        "ally_part",
        {
            "skill": skill.id,
            "by": skill.name,
            "name": ally.name,
            "part": rule.part,
            **{k: v for k, v in given.items() if v},
            "words": words,
        },
    )
    return [f"{words[:1].upper()}{words[1:]}."]


def _told(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """Words only: whose strikes a `named` summon's are, and the beast in a skill that names one."""
    ally = state.fight.ally if state.fight is not None else None
    up = ally if ally is not None and ally.hits_left else None
    rule = data.ally_skills.skills.get(skill.id)
    if rule is not None and rule.named:
        return [f"It is {up.name}, fighting all out." if up is not None else "A beast answers."]
    if skill.id in data.ally_skills.beasts and up is not None and up.beast:
        return [f"The beast in it is {up.name}."]
    return []


# Class traits: a button on the fight screen that goes along with the next move, as an order does.


def _check_trait(state: GameState, data: GameData, on: bool, act: str, mana: int) -> tuple[AllyTrait, Ally]:
    trait = ally_trait(state, data)
    if trait is None:
        raise Rejected("this class has no trait that helps a companion")
    fight = state.fight
    ally = fight.ally if fight is not None else None
    if ally is None:
        raise Rejected("no companion is in a fight")
    if not ally.hits_left:
        raise Rejected(f"{ally.name} is down")
    if state.downed:
        raise Rejected("the Downed cannot act")
    if trait.kind != "bulwark" and not on:
        raise Rejected(f"{trait.name} is used, never turned off")
    if trait.kind == "rally":
        if ally.rallied:
            raise Rejected(f"{trait.name} is spent for this fight")
        if act == "back":
            raise Rejected(f"{ally.name} stays back; give another order first")
    if trait.kind == "edge":
        if ally.touched:
            raise Rejected(f"{trait.name} works once an exchange")
        if ally.hits_left >= full_hits(data, ally):
            raise Rejected(f"{ally.name} has every hit")
        if mana < (cost := prices.now(state, trait.mana)):
            raise Rejected(f"{trait.name} costs {cost} mana, more than is left")
    return trait, ally


def check_trait(sim: Simulation, on: bool, order: str | None = None, spends: int = 0) -> None:
    """Refuse the trait before anything is recorded. `order` comes with it, and `spends` is the mana the
    same move takes."""
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    if order is not None:
        check_order(sim, order)
    act = order or (ally.act if ally is not None else "")
    _check_trait(sim.state, sim.rules.data, on, act, sim.state.mana - spends)


def use_trait(sim: Simulation, on: bool = True) -> None:
    check_trait(sim, on)
    trait, ally = ally_trait(sim.state, sim.rules.data), sim.state.fight.ally if sim.state.fight else None
    assert trait is not None and ally is not None
    if trait.kind == "bulwark" and ally.guarded == on:
        return
    given: dict[str, Any] = {}
    if trait.kind == "bulwark":
        given = {"on": on}
    elif trait.kind == "edge":
        given = {"hits": trait.hits, "mana": prices.now(sim.state, trait.mana)}
    sim.emit("ally_trait", {"kind": trait.kind, "trait": trait.name, "name": ally.name, **given})


def card(state: GameState, data: GameData) -> dict[str, Any]:
    """What the fight screen's companion row adds: parts still up, and the trait's button while it can be
    used."""
    ally = state.fight.ally if state.fight is not None else None
    trait = ally_trait(state, data)
    if ally is None or not ally.hits_left:
        return {}
    up = [
        f"next {_s(ally.shield, 'blow')} 1 hit less" if ally.shield else "",
        f"you take {ally.take_percent}% of the next {_s(ally.take_blows, 'blow')}" if ally.take_blows else "",
        f"{adds(ally.steady)} to hit, {_s(ally.steady_left, 'exchange')}" if ally.steady_left else "",
        f"+1 on hits, {_s(ally.sharpen_left, 'exchange')}" if ally.sharpen_left else "",
    ]
    shown: dict[str, Any] = {"up": [u for u in up if u]}
    if trait is None:
        return shown
    on = trait.kind != "bulwark" or not ally.guarded
    try:
        _check_trait(state, data, on, ally.act, state.mana)
    except Rejected:
        return shown
    button = {"label": trait.name, "does": trait.does}
    return {**shown, "trait": {**button, "on": ally.guarded} if trait.kind == "bulwark" else button}


def lines(state: GameState, data: GameData) -> list[str]:
    """For the narrator, in a fight: the trait the player may call on."""
    trait = card(state, data).get("trait")
    if trait is None:
        return []
    return [
        f"The character's {trait['label']} helps {state.fight.ally.name}: "  # type: ignore[union-attr]
        f"{trait['does']} Only when the player says so, fight_move takes ally_trait."
    ]
