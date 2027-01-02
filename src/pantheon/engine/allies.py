"""People who fight beside the character though no companion: for one fight, with turns of their own
(MF22.S14, D-322).

They fight by the companion's rules (`engine/companion.py`): the same styles, the same dice, and foes that
grow to match. The first beside the character has `Fight.ally`, the place that skills and Talents for a
companion reach; anyone more is in `Fight.more_allies`, and only draws blows, strikes and heals. No card
asks the player. The narrator says who is there, and nobody who is there and would help is forgotten:
`start_fight` refuses until they are named, and the brief of every turn names them.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Any

from pantheon.engine import foe_hp, grudges, past, talents, trust, written
from pantheon.engine.calendar import day_and_month
from pantheon.engine.companion import (
    SOURCE,
    act_of,
    ally_card,
    ally_trait,
    fight_lines,
    fighter,
    get_hurt,
    hit_chance,
    hurt,
    other,
    pair_of,
    style_of,
    with_you,
)
from pantheon.engine.state import Ally, Foe, GameState, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import AlliesRules, GameData

LATELY = 2  # Turns: whoever the last scene's note named is still there this long without a new one.


def _rules(data: GameData) -> AlliesRules:
    if data.companions is None or data.companions.allies is None:
        raise Rejected("nobody can join a fight in this build")
    return data.companions.allies


# Who would, and how.


def why_not(state: GameState, data: GameData, person: Npc) -> str:
    """Why this person fights beside nobody here, whatever the story says; empty when they could."""
    if person.away:
        return trust.out_of_reach(person)
    if person.betrayed:
        return f"{person.name} holds a betrayal not made right"
    if grudges.held_by(state, person.name) is not None:
        return f"{person.name} holds a grudge that is not settled"
    if person.disposition in ("wary", "hostile"):
        return f"{person.name} is {person.disposition} and would not fight for the character"
    if person.role.strip().lower().startswith("vessel"):
        return f"{person.name} speaks for a god and takes no side in a fight"
    try:
        past.refuse_joining(state, person)
    except Rejected as exc:
        return str(exc)
    if hurt(state, person.hurt_until):
        assert person.hurt_until is not None
        return f"{person.name} is hurt and can't fight until {day_and_month(person.hurt_until)}"
    if person.tier > state.tier + written.MAX_TIERS_ABOVE:
        return f"{person.name} is too far above the character: what they face is elsewhere, so keep them busy"
    held = state.companion
    if held is not None and held.npc == person.id and held.search_until is not None:
        return f"{person.name} was left behind and must be found first"
    return ""


def style_for(state: GameState, data: GameData, person: Npc, said: str | None = None) -> str:
    """How they fight: what the game knows of them already, else the narrator's word, else by their work."""
    card, pair = written.card_of(data, person), pair_of(state, data, person)
    known = pair or (card.style if card is not None else "") or person.fights_as
    if known or said:
        return known or said or ""
    words = {w.strip(".,;:").casefold() for w in person.role.replace("-", " ").split()}
    roles = _rules(data).roles
    return next((style for style, names in roles.items() if words & set(names)), "blade")


def _enters(state: GameState, data: GameData, person: Npc, said: str | None, first: bool) -> dict[str, Any]:
    name = style_for(state, data, person, said)
    style, trait = style_of(data, name), ally_trait(state, data) if first else None
    bond = person.story is not None and person.story.bond
    return {
        "npc": person.id,
        "name": person.name,
        "style": name,
        "tier": max(person.tier, state.tier),
        "trusted": person.disposition == "trusted",
        "hits_left": style.hits,
        "act": next(iter(style.acts)),
        "guest": person is not with_you(state),
        **({"bond": True} if bond else {}),
        **({"hit_bonus": trait.hit} if trait is not None and trait.hit else {}),
    }


def _friends(state: GameState, data: GameData, turn: int) -> list[Npc]:
    """The friends there who could fight, the companion left out: they are in it by themselves."""
    mine = with_you(state)
    there = [p for p in here(state, turn) if p is not mine and p.disposition in ("friendly", "trusted")]
    return [p for p in there if not why_not(state, data, p)]


def would_join(state: GameState, data: GameData, turn: int) -> list[Npc]:
    """Those of them a fight has room for, as somebody would guess it before the fight (MF22.S15)."""
    if data.companions is None or data.companions.allies is None:
        return []
    return _friends(state, data, turn)[: _rules(data).most - (fighter(state, data) is not None)]


def come_along(
    sim: Simulation, named: Iterable[tuple[str, str | None]], out: Sequence[str], foes: Sequence[str]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Who the narrator says fights beside the character as a fight starts, and the ids of those who keep out.
    Somebody there who is a friend and could fight must be in one of the two."""
    state, data = sim.state, sim.rules.data
    joined: list[tuple[Npc, str | None]] = []
    mine = with_you(state)
    against = {f.strip().casefold() for f in foes}
    for name, style in named:
        person = trust.known(state, name)
        if person.name.casefold() in against:
            raise Rejected(f"{person.name} is one of the foes and cannot fight beside the character")
        if reason := why_not(state, data, person):
            raise Rejected(f"{reason}; leave them out of beside")
        if person is not mine and person not in [p for p, _ in joined]:  # The companion is in by themselves.
            joined.append((person, style))
    keep_out = [trust.known(state, name) for name in out]
    if both := next((p.name for p in keep_out if p in [j for j, _ in joined]), None):
        raise Rejected(f"{both} is in both beside and stays_out")
    settled = [p.id for p in (*(j for j, _ in joined), *keep_out)]
    forgotten = [
        p.name
        for p in _friends(state, data, sim.turn)
        if p.id not in settled and p.name.casefold() not in against
    ]
    if forgotten and data.companions is not None and data.companions.allies is not None:
        raise Rejected(
            f"{' and '.join(forgotten)} {'is' if len(forgotten) == 1 else 'are'} there with the character: "
            "name each in beside if they would fight, or in stays_out if they would not"
        )
    beside = 1 if fighter(state, data) is not None else 0
    if joined and beside + len(joined) > (most := _rules(data).most):
        raise Rejected(
            f"at most {most} fight beside the character, the companion among them; the others hold off "
            "somebody else, or stay out"
        )
    rows = [_enters(state, data, p, style, not beside and not n) for n, (p, style) in enumerate(joined)]
    return rows, [p.id for p in keep_out]


def join(sim: Simulation, name: str, said: str | None = None) -> dict[str, Any]:
    """Somebody steps into a fight under way. No foe is added, since the player has seen what each of them
    means to do; those still standing get more HP instead, by the share they have left."""
    state, data = sim.state, sim.rules.data
    fight, person = state.fight, trust.known(state, name)
    if fight is None:
        raise Rejected("there is no fight; start_fight takes who fights beside the character")
    if fight.trial:
        raise Rejected("a Trial is faced alone")
    if person.id in [a.npc for a in fight.beside]:
        raise Rejected(f"{person.name} is in the fight already")
    if person.name.casefold() in [f.name.casefold() for f in fight.foes]:
        raise Rejected(f"{person.name} is one of the foes")
    if reason := why_not(state, data, person):
        raise Rejected(reason)
    rules = _rules(data)
    if len(fight.beside) >= rules.most:
        raise Rejected(f"{rules.most} fight beside the character already, and no more can")
    alone = len(fight.standing) == 1 or all(f.threat == "elite" for f in fight.standing)
    percent = rules.late_alone if alone and not fight.beside else rules.more_hp
    row = _enters(state, data, person, said, not fight.beside)
    grown: dict[str, tuple[int, int]] = {}
    for foe in fight.standing:
        if foe.ours:
            continue
        size = min(
            foe.hit_hp, data.combat.hit_hp_at(row["tier"])
        )  # A foe a Tier up grows by what they can do.
        more = data.combat.threats[foe.threat].hits * size * percent // 100
        grown[foe.id] = (foe.hp + math.ceil(more * foe.hp / foe.max_hp), foe.max_hp + more)
    sim.emit("ally_joined", {"npc": person.id, "name": person.name, "ally": row, "foes": grown})
    return {
        "beside": person.name,
        "note": f"{person.name} fights from the next turn on, and the foes still standing have more HP. Tell "
        "how they step in, with no blow of theirs landed yet.",
    }


def settle(sim: Simulation) -> None:
    """Before a commit: one who has turned from the character, or is out of reach now, fights for them no
    more."""
    fight = sim.state.fight
    for ally in fight.beside if fight is not None else ():
        person = next((n for n in sim.state.npcs if n.id == ally.npc), None)
        if not ally.guest or person is None:
            continue
        if person.away or person.betrayed or person.disposition in ("wary", "hostile"):
            sim.emit("ally_left", {"npc": person.id, "name": person.name})


def check_aid(state: GameState, data: GameData) -> None:
    """Somebody's help heals the character only so often in one fight; what an ally does by the rules counts
    for nothing here."""
    rules = data.companions.allies if data.companions is not None else None
    if state.fight is not None and rules is not None and state.fight.aids >= rules.aids:
        raise Rejected(
            f"help has healed the character {rules.aids} times in this fight, and no more will; whoever is "
            "there can still fight beside them (join_fight)"
        )


# Their turns. The first beside the character has theirs in `companion.draw` and `companion.act`.


def draw(sim: Simulation, hitters: Sequence[Foe]) -> tuple[list[Foe], list[str]]:
    """Each of these foes may strike one of the others beside the character instead of the character."""
    from pantheon.engine import adapted_talents  # It imports `companion`, which this imports.

    fight, data = sim.state.fight, sim.rules.data
    drawn: list[Foe] = []
    words: list[str] = []
    if fight is None or data.companions is None:
        return drawn, words
    for ally in fight.more_allies:
        chance = act_of(data, ally, ally.act).draw
        for foe in hitters if chance else ():
            if not ally.hits_left or foe in drawn or adapted_talents.goaded(sim.state, foe):
                continue
            if sim.rng.roll("companion", 100) > chance:
                continue
            full = data.companions.heavy_blow_hits if foe.intent == "heavy" else 1
            hits = min(ally.hits_left - (1 if fight.holy else 0), full)  # Nobody falls on holy ground.
            left = ally.hits_left - hits
            row = {"name": ally.name, "foe": foe.id, "by": foe.name, "hits": hits, "left": left}
            sim.emit("companion_hit", {**row, **other(sim, ally)})
            drawn.append(foe)
            words.append(
                f"{foe.name}'s blow lands on {ally.name} instead, "
                + (f"who has {left} hit{'s' if left > 1 else ''} left." if left else "who goes down, hurt.")
            )
            if not left:
                get_hurt(sim, {"npc": ally.npc, "name": ally.name})
    return drawn, words


def act(sim: Simulation, target: str | None, strike: bool = True) -> None:
    """Each of the others takes their turn: a heal, then a strike at the player's target if it still stands,
    else at the first foe."""
    state, fight, data = sim.state, sim.state.fight, sim.rules.data
    for ally in fight.more_allies if fight is not None else ():
        assert fight is not None
        if not ally.hits_left:
            continue
        rule = act_of(data, ally, ally.act)
        if rule.heal and state.mendable and not state.downed:
            size = talents.part_less(state, data, math.ceil(state.max_hp * rule.heal / 100), healing=True)
            healed = {"kind": "heal", "amount": min(state.mendable, size), "source": SOURCE}
            sim.emit("effect_applied", {**healed, "by": ally.name, "reason": f"{ally.name} tends you"})
        foe = next((f for f in fight.reachable if f.id == target), next(iter(fight.reachable), None))
        if foe is None or not rule.hit or not strike:
            continue
        hit = sim.rng.roll("companion", 100) <= hit_chance(data, ally.tier, ally.trusted, rule, foe)
        bonded = not hit and ally.bond
        if bonded:  # Once a fight, their first miss hits instead (MF.S6b).
            sim.emit("companion_bond", {"npc": ally.npc, "name": ally.name, **other(sim, ally)})
        if hit or bonded:
            size = foe_hp.companion_hit(state, data, ally.tier)
            said: dict[str, Any] = {"source": SOURCE, "tag": ally.name, **({"bond": True} if bonded else {})}
            foe_hp.land(sim, foe, 1, size, **said)


# What the narrator and the page read.


def here(state: GameState, turn: int | None = None) -> list[Npc]:
    """The known people the last scene's note put with the character, while it is fresh."""
    moment = state.moment
    if moment is None or (turn is not None and turn - moment.turn > LATELY):
        return []
    found = [trust.find(state, p.name) for p in moment.here]
    return [p for p in found if p is not None and not p.away]


def lines(state: GameState, data: GameData, turn: int | None = None) -> list[str]:
    """For the narrator: who is with the character, and that each of them acts."""
    mine, fight = with_you(state), state.fight
    there = [p for p in here(state, turn) if p is not mine and p.disposition not in ("wary", "hostile")]
    if fight is None:
        if not there or state.in_trial:
            return []
        return [
            f"Here with the character: {_listed([p.name for p in there])}. Each has a will and hands of "
            "their own: in every scene each of them does or says something nobody asked them for, from who "
            "they are and what they want. They never decide, answer or roll for the character. If a fight "
            "starts, start_fight names each of them, in beside or in stays_out."
        ]
    out = []
    if up := [a.name for a in fight.beside if a.hits_left]:
        out.append(
            f"Beside the character in this fight: {_listed(up)}. The engine rolls each one's turn, and "
            "`Engine fight:` says what came of it: the scene shows every one of them by name, acting, and "
            "leaves nobody out. They call out, warn and choose their footing as themselves, but no blow, "
            "heal or wound of theirs is told that the engine did not give."
        )
    for ally in fight.beside:
        out += fight_lines(data, ally)
    if len(fight.beside) > 1:
        out.append("An order for one of them alone takes order_to with their name.")
    if down := [a.name for a in fight.beside if a.guest and not a.hits_left]:
        out.append(
            f"{_listed(down)} can't go on and can't fight again for some days, but won't die of it. If the "
            "character gets away without them, they get out by themselves later; the story says how."
        )
    known = {*(a.npc for a in fight.beside), *fight.stays_out}
    if fight.trial or data.companions is None or data.companions.allies is None:
        return out
    if len(fight.beside) < data.companions.allies.most:
        idle = [p.name for p in there if p.id not in known and not why_not(state, data, p)]
        if idle:
            out.append(
                f"Here, but not in the fight by the rules: {_listed(idle)}. Call join_fight for each who "
                "would fight for the character, so that they have turns. Until then no blow of theirs lands; "
                "show what keeps the others out of it."
            )
    return out


def _listed(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def unnamed(before: GameState, after: GameState, prose: str) -> list[str]:
    """Who stood beside the character in this turn's fight and is in the scene by no name (MF22.S14)."""
    fighting: dict[str, Ally] = {}
    for state in (before, after):
        for ally in state.fight.beside if state.fight is not None else ():
            if ally.hits_left:
                fighting.setdefault(ally.name, ally)
    words = prose.casefold()
    return [name for name in fighting if not any(w in words for w in _called(name))]


def _called(name: str) -> list[str]:
    parts = [w.strip("'\"“”,.") for w in name.casefold().split()]
    return [w for w in parts if w not in ("the", "a", "an", "of", "old", "young") and len(w) > 1] or [
        name.casefold()
    ]


def cards(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The rows on the fight screen of everyone past the first, each with their place among those beside the
    character, which an order for them carries."""
    others = state.fight.more_allies if state.fight is not None else []
    return [{**ally_card(state, data, ally), "place": n} for n, ally in enumerate(others, 2)]
