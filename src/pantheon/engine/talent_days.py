"""Talents about affinities, prices and the day (docs/specs/talents-rework.md MT.S3, D-197).

`guest` lends an affinity's everyday spells from one full rest to the next and `morning_gift` any one skill
(D-207), `toll` buys a failed check with
HP, and `held_spell` casts a fight spell ahead and lets it go on top of a move. `two_rivers` lives in
`magic.skill_affinities` and `price_swap` in `tools`, where costs are paid.
"""

from __future__ import annotations

import math
from typing import Any

from pantheon.engine import (
    affinity,
    limits,
    new_talents,
    outside_feats,
    own_paths,
    talent_draw,
    talent_ways,
    talents,
    talents_on_talents,
)
from pantheon.engine.checks import Outcome, check_odds
from pantheon.engine.oaths import settled_words
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.world.schemas import HOLDABLE, GameData, Skill

HOLD = "hold"  # A `cast` with this purpose holds the spell for the next fight.


def after_rest(sim: Simulation) -> None:
    """A full rest is over: another guest comes, and a spell can be held again."""
    state, data = sim.state, sim.rules.data
    limits.after_rest(sim)
    talents_on_talents.after_rest(sim)
    outside_feats.after_rest(sim)
    if sim.state.skill_notes.get("magic_weapon", {}).get("chosen"):
        sim.emit("skill_noted", {"skill": "magic_weapon", "set": {"chosen": None}})
    if sim.state.skill_notes.get("two_rivers", {}).get("chosen"):  # The pair may be chosen again (D-257).
        sim.emit("skill_noted", {"skill": "two_rivers", "set": {"chosen": None}})
    if state.spells_held and one(state, data, "held_spell") is not None:
        sim.emit("hold_ready", {})
    if (gift := one(state, data, "morning_gift")) is not None:
        _lend(sim, gift)
    host = one(state, data, "guest")
    if host is None:
        return
    later = () if affinity.on(state) else data.affinities.later  # MF15's are for the affinity rules alone.
    away = [
        a
        for a in data.affinities.all_named()
        if not state.affinities.get(a) and a in data.affinity_kits and a not in later
    ]
    others = [a for a in away if a != state.guest] or away
    if not others:
        return
    guest = others[sim.rng.roll("world", len(others)) - 1]
    sim.emit("guest_arrived", {**_guest(sim, host, guest), "name": host.label})
    if host.way(1):  # A second one waits, and the player may take it instead (D-257).
        more = [a for a in away if a != guest]
        other = _guest(sim, host, more[sim.rng.roll("world", len(more)) - 1]) if more else None
        name = f"{data.affinities.label(other['affinity'])} would visit instead" if other else ""
        outside_feats.keep(sim, host, {"other": other}, name)


def _guest(sim: Simulation, host: Held, guest: str) -> dict[str, Any]:
    """An affinity that visits, with what it brings: its everyday spells and, for one that has grown so, a
    Common skill for a fight (D-257)."""
    state, data = sim.state, sim.rules.data
    skills = [s for s in data.affinity_kits[guest] if s not in state.skills]
    if host.way(2):
        able = [s for s in lendable(state, data) if s.affinity == guest and s.rarity == "common"]
        able = sorted((s for s in able if talent_draw.in_fights(data, s)), key=lambda s: s.id)
        skills += [able[sim.rng.roll("world", len(able)) - 1].id] if able else []
    return {"affinity": guest, "skills": skills}


def lendable(state: GameState, data: GameData) -> list[Skill]:
    """What a Morning Gift may lend (D-207): a skill of an affinity, awake or not, that was never learned,
    costs something and is of the character's tier or below. One that does its work only beside something
    else is left out: a path's, a class path's, an evolution's, a joined one, or one that needs another."""
    basics, tier = data.basic_ids(), max(1, state.tier)
    return [
        s
        for s in data.skills
        if s.affinity is not None
        and s.id not in (*state.skills, *state.forgotten)
        and s.pool is not None
        and s.tier <= tier
        and s.id not in basics
        and not affinity.retired(state, data, s.id)
        and not (s.cut or s.path or s.evolution or s.joins or s.needs)
        and own_paths.path_of(data, s) is None
        and not own_paths.needs_another(data, s)
        and (affinity.on(state) or not s.affinity_only)
    ]


def _lend(sim: Simulation, held: Held) -> None:
    """The night's gift takes the place of the last one, and is not the same one twice running."""
    state, data = sim.state, sim.rules.data
    pool = sorted((s for s in lendable(state, data) if s.id != state.morning_skill), key=lambda s: s.id)
    if not pool:
        return
    lent = pool[sim.rng.roll("world", len(pool)) - 1]
    sim.emit("skill_lent", {"skill": lent.id, "affinity": lent.affinity, "name": held.label})


# Pay the Toll -----------------------------------------------------------------------------------------------


def toll_held(state: GameState, data: GameData) -> Held | None:
    return one(state, data, "toll")


def toll_price(state: GameState, held: Held) -> int:
    return math.ceil(state.max_hp * int(held.params["hp_percent"]) / 100)


def toll_mana(state: GameState, held: Held) -> int | None:
    """What it costs in mana, for one that has grown so (D-257), or None when it can't be paid."""
    price = math.ceil(state.max_mana * int(held.params["hp_percent"]) / 100)
    return price if held.way(1) and state.mana >= price else None


def toll_words(state: GameState, held: Held) -> str:
    """What the player may pay now, such as "15 HP or 12 mana"."""
    price, mana = toll_price(state, held), toll_mana(state, held)
    ways = [f"{price} HP"] if state.hp > price else []
    return " or ".join([*ways, *([f"{mana} mana"] if mana is not None else [])])


def _payable(state: GameState, held: Held) -> bool:
    return state.hp > toll_price(state, held) or toll_mana(state, held) is not None


def ally_toll(sim: Simulation) -> bool:
    """Way 2 (D-257): the companion's attack has missed. The character pays, as the player said, and it
    hits."""
    state, data = sim.state, sim.rules.data
    held = talent_ways.grew(state, data, "toll", 2)
    if held is None or not talent_ways.said(state, held, "companion") or not talents.day_left(state, held):
        return False
    price, name = toll_price(state, held), held.label
    if state.hp <= price:
        return False
    begun = len(sim.events)
    sim.emit("toll_paid", {"talent": held.id})
    sim.emit("effect_applied", {"kind": "damage", "amount": price, "source": "talent", "reason": name})
    new_talents.paid_hp(sim, begun)
    return True


def tollable(sim: Simulation) -> str | None:
    """The check a toll would turn now, or None: the last call rolled it, it failed by the dice, out of a
    fight, a use is left today, and the character would still stand."""
    state, data = sim.state, sim.rules.data
    check_id = sim.last_check
    if check_id is None or state.fight is not None or sim.checks.get(check_id) is not Outcome.FAILURE:
        return None
    held = toll_held(state, data)
    if held is None or not talents.day_left(state, held) or not _payable(state, held):
        return None
    if check_odds(sim.check_requests[check_id]).outcome is not None:
        return None  # The tier gap decided it, as for a reroll.
    return check_id


def toll(sim: Simulation, check_id: str, mana: bool = False) -> dict[str, Any]:
    """Pay HP, or mana once it has grown so (D-257), and the failed check is a success. It rides
    `check_rerolled`, so every reader of a check's last word sees it; `toll` keeps it off the
    Oath's reroll count."""
    state, data = sim.state, sim.rules.data
    held = toll_held(state, data)
    if held is None:
        raise Rejected("no Talent of the character's pays for a failed check")
    price, name = toll_price(state, held), held.label
    in_mana = toll_mana(state, held) if mana else None
    if tollable(sim) != check_id:
        if not talents.day_left(state, held):
            raise Rejected(f"{name} has been used today")
        if state.hp <= price:
            raise Rejected(f"it costs {price} HP, which would drop the character")
        raise Rejected("it needs a check that just failed by the dice, out of a fight")
    if mana and in_mana is None:
        raise Rejected("it can't be paid in mana now")
    if not mana and state.hp <= price:
        raise Rejected(f"it costs {price} HP, which would drop the character; mana can pay instead")
    outcome = Outcome.SUCCESS
    sim.checks[check_id] = outcome
    begun = len(sim.events)
    if in_mana is not None:
        sim.emit("pool_paid", {"pool": "mana", "amount": in_mana, "reason": name})
    else:
        sim.emit("effect_applied", {"kind": "damage", "amount": price, "source": "talent", "reason": name})
        new_talents.paid_hp(sim, begun)
    sim.emit(
        "check_rerolled",
        {
            "check_id": check_id,
            "outcome": outcome.value,
            "roll": None,
            "chance": None,
            "complication": False,
            "toll": name,
            "talent": held.id,
        },
    )
    words = settled_words(sim, check_id, outcome)
    return {
        "check_id": check_id,
        "outcome": outcome.value,
        "complication": False,
        **({"hp_paid": price} if in_mana is None else {"mana_paid": in_mana}),
        **({"summary": words} if words else {}),
    }


# Spell in Hand ----------------------------------------------------------------------------------------------


def hold_terms(state: GameState, data: GameData, skill_id: str) -> tuple[Held, Skill, int]:
    """The Talent that holds it, the spell to hold and its cost, or Rejected."""
    name = skill_id.lower()
    skill, held = skill_data(state, data, name), one(state, data, "held_spell")
    if held is None:
        raise Rejected("only a Spell in Hand Talent holds a spell")
    if state.fight is not None:
        raise Rejected("a spell is held ahead of a fight, not in one")
    if name not in state.skills or skill is None:
        raise Rejected(f"{skill_id} is not on the sheet")
    if skill.form not in HOLDABLE or skill.affinity is None or skill.pool is None:
        raise Rejected(f"{skill.name} is not a fight spell that can be held")
    if state.held_spell is not None:
        raise Rejected("a spell is already held")
    if not talents.holds_left(state, data):
        raise Rejected("no more spells can be held until a full rest")
    if state.cooldowns.get(name):
        raise Rejected(f"{skill.name} is cooling down")
    cost = skill_cost(state, data, skill)
    if cost > (state.mana if skill.pool == "mana" else state.stamina):
        raise Rejected(
            f"{skill.name} costs more {skill.pool} than is left, and nobody overspends to hold one"
        )
    return held, skill, cost


def hold(sim: Simulation, skill_id: str) -> dict[str, Any]:
    """Cast it now, with no roll; it waits for the next fight. It gives no `outcome`, so the turn's check is
    still open (D-240)."""
    held, skill, cost = hold_terms(sim.state, sim.rules.data, skill_id)
    sim.emit("skill_spent", {"skill": skill.id, "pool": skill.pool, "cost": cost, "cooldown": 0})
    sim.emit("spell_held", {"skill": skill.id, "name": held.label})
    said = f"{skill.name} is cast and held, ready to let go in the next fight. Nothing else happens yet."
    return {"held": skill.name, "summary": said}
