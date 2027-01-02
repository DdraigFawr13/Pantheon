"""Magic: skill forms and sizes in fights, and conditions on foes (docs/specs/magic.md; D-056, D-058).

Magic S1 builds forms in fights and the `held` condition; S3 adds burning, blinded, shaken and foe elements.
Every amount comes from `world/data/sizes.yaml`, `conditions.yaml` and `elements.yaml`; the narrator only
names the skill, the move, the target and a foe's element (ENG-01, NAR-04, GAME-03).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine import (
    affinity,
    bestiary,
    foe_hp,
    new_talents,
    own_paths,
    rare_story,
    skill_growth,
    talent_ways,
    talents,
)
from pantheon.engine.branches import sized_rarity
from pantheon.engine.checks import Outcome
from pantheon.engine.oaths import strongest
from pantheon.engine.state import AWAY, UNIQUE_OPEN, Fight, Foe, GameState
from pantheon.engine.talents_held import Held, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import Condition, GameData, Skill

CLEAN = frozenset({Outcome.TRIUMPH, Outcome.SUCCESS})
_STEPPED = ("ward_bonus", "move_bonus", "mend_percent", "sense_bonus")
_CAPS = {"mend_percent": 50, "move_bonus": 30, "sense_bonus": 30}
MEND_CAP = _CAPS["mend_percent"]
_CAST_FORMS = ("sense", "mend", "bind")
HELD = "held"
INSIGHT_CAST = (
    5  # Check bonus for each step of Stronger (`GameState.insight`), for a skill with no fight effect (S5).
)

WEAK = "weak:"  # On a foe (`Foe.own`), before an affinity that a Talent made it weak to (D-216).


def size_rarity(state: GameState, data: GameData, skill_id: str) -> str:
    """The rarity whose row of `sizes.yaml` a skill reads."""
    skill = skill_data(state, data, skill_id)
    assert skill is not None
    return sized_rarity(state, data, skill, state.skill_rarity.get(skill.id, skill.rarity))


def size_of(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """A skill's size row: its rarity's row in `sizes.yaml` (one row up for a `size_up` branch's form, S7),
    plus `tier_step` per tier above 1, capped.

    `rarity` names the row used, for `form_applied`'s `size`.
    """
    rarity = size_rarity(state, data, skill_id)
    assert data.sizes is not None
    row = dict(data.sizes.rows[rarity])  # type: ignore[index]
    step, skill = data.sizes.tier_step * max(0, state.tier - 1), skill_data(state, data, skill_id)
    runs = own_paths.run_bonus(data, skill)
    if runs is not None:
        row["move_bonus"] = runs
    for key in _STEPPED:
        row[key] = min(row[key] + step, _CAPS.get(key, row[key] + step))
    if runs == 0:  # No bonus at any Tier (Disengage).
        row["move_bonus"] = 0
    if own_paths.one_foe(data, skill):
        row["extra_targets"] = 0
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
    state: GameState,
    data: GameData,
    skill: str | None,
    move: str | None,
    target: str | None,
    stat: str | None = None,
) -> list[tuple[str, int]]:
    """Magic's check bonuses, as (label, amount): backlash strain on the check's stat, in or out of fights;
    the Talent's (magic S2); Sense on the target foe and a Move skill on a flight."""
    found: list[tuple[str, int]] = []
    if stat is not None and state.strains.get(stat):
        found.append(("Strain", state.strains[stat]))
    used = skill_data(state, data, skill)
    found += _talent_bonuses(state, data, used, move)
    if used is not None:  # A shadow sent on an errand (D-208).
        found += rare_story.check_bonus(state, skill_affinities(state, data, used))
    fight = state.fight
    if fight is None:
        return found + _insight_cast(state, data, skill, move)
    foe = next((f for f in fight.standing if f.id == target), None)
    if foe is not None and foe.sense_bonus:
        found.append(("Sensed", foe.sense_bonus))
    if fight.cover == fight.exchange and data.fight_tricks is not None:  # A trick's cover (D-254).
        found.append(("Cover", data.fight_tricks.results["cover"].next_roll))
    studied = bestiary.edge(state, foe, move) if foe is not None else None
    if studied is not None:  # A creature the character knows well (MF.S3).
        found.append(studied)
    if foe is not None:  # Chilled and cursed foes are easier to act against, while the condition lasts (S3).
        found += [
            (f"{known.name.capitalize()} foe", known.check_bonus)
            for c, left in sorted(foe.conditions.items())
            if left > 0 and (known := data.condition_of(c)) is not None and known.check_bonus
        ]
    if move == "attack":  # A `bonus` on the character (Temper and its kin), or the stance they stand in.
        found += [(e.name, n) for e in fight.self_effects if (n := e.gives("attack"))]
    found += [  # A `check` bonus (Ancestor) helps every check the character makes in the fight (D-103).
        (e.name, n) for e in fight.self_effects if (n := e.gives("check"))
    ]
    found += _ground_bonuses(state, data, used, move)
    if move == "flee" and used is not None and used.form == "move" and used.id in state.usable_skills:
        runs = size_of(state, data, used.id)["move_bonus"]
        found += [(used.name, runs)] if runs else []
    return found


def _ground_bonuses(
    state: GameState, data: GameData, used: Skill | None, move: str | None
) -> list[tuple[str, int]]:
    """What the ground adds to a roll to flee, and to one made with a skill it suits (MP2.S12)."""
    fight = state.fight
    row = data.grounds.get(fight.ground.id) if fight is not None and fight.ground is not None else None
    if row is None or move == "trick":  # What the ground suits is the skill's own use (D-254).
        return []
    from pantheon.engine import adapted_talents  # It imports this module.

    limps = adapted_talents.gives(state, data, "limp")  # The ground never holds them.
    found = [(row.name, row.flee)] if row.flee and move == "flee" and not (limps and row.flee < 0) else []
    if row.skills is None or used is None or used.id not in state.usable_skills:
        return found
    suits = row.skills.affinity in skill_affinities(state, data, used)
    return [*found, (row.name, row.skills.bonus)] if suits else found


def _insight_cast(
    state: GameState, data: GameData, skill: str | None, move: str | None
) -> list[tuple[str, int]]:
    """+5 for each step of Stronger on a cast outside fights, for a skill with no fight effect: a Sense or
    Shape skill
    or one with `effects: []` (S5, D-104). A skill with a fight effect grows through its numbers instead."""
    used = skill_data(state, data, skill)
    level = state.insight.get(used.id, 0) if used is not None else 0
    purpose = data.purpose_of(move) if move else None
    if used is None or not level or purpose is None or not purpose.serves(used) or not _insight_casts(used):
        return []
    return [("Stronger", INSIGHT_CAST * level)]


def _insight_casts(skill: Skill) -> bool:
    """Whether Stronger helps this skill's casts outside fights, not the numbers of its effects."""
    return not skill.effects or skill.form in ("sense", "shape")


def insight_counts(data: GameData, skill: Skill) -> bool:
    """Whether Stronger changes anything for a skill: its casts outside fights, or a number of an effect that
    `grows`. The rest are never offered it (D-223, D-258)."""
    if _insight_casts(skill) and any(p.serves(skill) for p in data.purposes):
        return True
    rows = [e for e in map(data.effect_of, skill.effects or ()) if e is not None]
    return any(isinstance(e.params.get(key), int) and step for e in rows for key, step in e.grows.items())


def _talent_bonuses(
    state: GameState, data: GameData, used: Skill | None, move: str | None
) -> list[tuple[str, int]]:
    """`wounded_power` below half HP on any check that uses a skill; `purpose_bonus` on a `cast` of its
    purpose outside fights (the cast passes its purpose as `move`); a facet's `check_bonus` on the kind's own
    checks: its forms (`extra_target`), Bind (`lingering`) or a free skill use (`first_cast_free`). In a
    fight, `momentum`'s streak on every check and `riposte` after a full stop (D-156)."""
    return [
        (held.label, n)
        for held in working(state, data)
        if (n := _talent_bonus(state, data, held, used, move)) is not None
    ]


def _talent_bonus(
    state: GameState, data: GameData, held: Held, used: Skill | None, move: str | None
) -> int | None:
    """What one Talent adds, or None."""
    kind, p, fight, mark = held.kind, held.params, state.fight, held.in_fight(state)
    if fight is not None and kind == "momentum" and mark.streak:  # Every check while it lasts (D-156).
        return mark.streak
    if fight is not None and kind == "riposte" and mark.riposte and move == "attack":
        return int(p["bonus"])
    if kind == "last_stand" and fight is not None and move in ("guard", "flee"):
        return int(p["check_bonus"]) or None  # Unfallen: guard and flee (D-084).
    from pantheon.engine import talent_moves  # It imports this module.

    if grown := talent_moves.bonus(state, held, move, used if move != "trick" else None):
        return grown
    if used is None or used.id not in state.usable_skills:
        return None
    if kind == "wounded_power":
        return int(p["bonus"]) if state.hp * 2 < state.max_hp else None
    if move == "trick":  # The rest is for a skill's own form or its own use (D-254).
        return None
    if kind == "purpose_bonus":
        return int(p["bonus"]) if fight is None and move == p["purpose"] else None
    if not p["check_bonus"]:
        return None
    free = fight is not None and kind == "first_cast_free"
    mine = {
        "extra_target": used.form in p.get("forms", []),
        "lingering": used.form == "bind",
        "first_cast_free": free and _is_free(state, data, held, used),
        "join_free": used.joins is not None,
        "join_again": used.joins is not None,
        "second_element": any(a in (p.get("from"), p.get("also")) for a in used.affinities),
        "rider": used.form in p.get("forms", []) or ("spell" in p.get("forms", []) and bool(used.affinity)),
        "innate": fight is None and move is not None and talents.gift_serves(p, move),
        "refund": p.get("target") in used.affinities,
        "cure": used.form == "mend",
        "turncoat": fight is not None and bool(fight.stolen_left) and used.pool is not None,
        "two_rivers": any(a in talent_ways.rivers(state, data) for a in used.affinities),
        "guest": used.id in state.guest_skills and used.id not in state.skills,
        "price_swap": used.pool == "mana",
        "pool_swap": used.pool == "mana",  # Iron Breath: every mana skill it could pay for (D-084).
        "echo": fight is not None and mark.echo_form == used.form and used.pool is not None,
    }.get(kind, False)
    return int(p["check_bonus"]) if mine else None


def _is_free(state: GameState, data: GameData, held: Held, used: Skill) -> bool:
    """Whether this Talent has just paid for the skill's use, or would now."""
    assert state.fight is not None
    payer = talents.free_by(state, data, used)
    just = held.in_fight(state).free_exchange == state.fight.exchange
    return just or (payer is not None and payer.id == held.id)


def extra_count(state: GameState, data: GameData, skill: Skill) -> int:
    """More foes a clean use of this form reaches: each `extra_target` Talent's count for its forms."""
    reach = working(state, data, "extra_target")
    return sum(int(t.params["count"]) for t in reach if skill.form in t.params["forms"])


def is_held(foe: Foe) -> bool:
    return foe.conditions.get(HELD, 0) > 0


def has_effect(data: GameData, foe: Foe, *effects: str) -> bool:
    """Whether a condition on the foe has one of these effects (`conditions.yaml`)."""
    return any(
        left > 0 and (known := data.condition_of(c)) is not None and known.effect in effects
        for c, left in foe.conditions.items()
    )


_STOPPED = {  # A foe with a `no_blow` condition, as the summary tells it (D-198).
    AWAY: "is out of the world and cannot strike",
    HELD: "is held and cannot strike",
    "frightened": "is too frightened to strike",
    "lulled": "sleeps and does not strike",
    "fast_asleep": "is fast asleep and does not strike",
    "hare": "is a hare and cannot strike",
    "kneeling": "is on its knees and cannot strike",
    "stilled": "is stopped where it stands and cannot strike",
    "turned": "is turned round and cannot strike",
    "lifted": "is up in the air and cannot strike",
    "enchanted": "walks towards the song and does not strike",
    "forgetful": "has forgotten what it was about to do",
    "buried": "is buried in sand and cannot strike",
    "pinned": "is pinned and cannot strike",
}


def no_blow_words(foe: Foe) -> str:
    """Why a foe cannot strike this exchange, for the summary; empty if nothing stops it."""
    why = next((said for c, said in _STOPPED.items() if foe.conditions.get(c, 0) > 0), None)
    why = why or ("does what was foreseen, and it fails" if foe.foiled else None)
    return f"{foe.name} {why}." if why else ""


def strike_plus(state: GameState, data: GameData, skill: Skill | None) -> int:
    """What a Strike's clean hit does over any attack's: 1 hit more from Uncommon on (magic S1), or what makes
    it the number its own rule says (`own_hits`, MF16)."""
    if skill is None or skill.form != "strike":
        return 0
    if (own := own_paths.own_hits(data, skill)) is not None:
        return own - data.combat.attack_hits["success"]
    return int(size_of(state, data, skill.id)["rarity"] != "common")


def guarding(data: GameData, foe: Foe) -> bool:
    """A foe's guard intent takes a hit off attacks, unless it is held or shaken, or it was foreseen (MP3)."""
    guards = next(i for i in data.combat.intents if i.id == foe.intent).guards
    return (
        bool(guards)
        and not foe.foiled
        and not foe.own.get(UNIQUE_OPEN)
        and not has_effect(data, foe, "no_blow", "no_guard")
    )


def blow_cut(data: GameData, foe: Foe) -> int:
    """Percent points off the foe's blow from its conditions (`slowed`, `weakened`; each condition once)."""
    return sum(
        known.blow_cut
        for c, left in foe.conditions.items()
        if left > 0 and (known := data.condition_of(c)) is not None
    )


def hit_length(data: GameData, condition: str) -> int:
    """How many exchanges a clean hit's condition lasts (`hit_exchanges`, magic S3)."""
    known = data.condition_of(condition)
    return known.hit_exchanges if known else 1


def weak_to(data: GameData, foe: Foe) -> list[str]:
    """The affinities a foe is weak to: its own affinity's, and what a Talent made it weak to (D-216)."""
    row = data.elements.affinities.get(foe.affinity or "") if data.elements else None
    return [*(row.weak_to if row else ()), *(k.removeprefix(WEAK) for k in foe.own if k.startswith(WEAK))]


def hits_after_modifiers(
    data: GameData,
    foe: Foe,
    skill: Skill | None,
    hits: int,
    affinities: list[str] | None = None,
    plus: int = 0,
) -> tuple[int, str | None, str | None]:
    """A hit's element and pair steps (Build rules, hit order), after guard and before the clamp.

    Weak +1, or resists -1 but never below 1; then a listed pair +1, read from the foe's conditions
    before this hit's own condition. Only hits of at least 1 change, and only an attack with an element takes
    those two steps: a skill's, or one that a rule gives an attack with none (MF16).
    `affinities` are the elements the skill counts as (D-079: a Two-Natured or a lent element); with
    several, weak beats neutral beats resists, and at most one pair fires. `plus` is the hits a skill's
    `extra_hit` signatures add after both steps (S3), on a skill with no element too (D-159), and the hit a
    stance adds to any attack (MP.S2).
    Returns (hits, element, pair), where element is `weak`, `resists` or None.
    """
    mine = affinities if affinities is not None else list(skill.affinities if skill else ())
    if hits < 1:
        return hits, None, None
    if not mine or data.elements is None:
        return hits + plus, None, None
    element = None
    row = data.elements.affinities.get(foe.affinity or "")
    if any(a in weak_to(data, foe) for a in mine):
        hits, element = hits + 1, "weak"
    elif row is not None and all(a in row.resists for a in mine):
        hits, element = max(1, hits - 1), "resists"
    pair = next(
        (p for p in data.elements.pairs if p.affinity in mine and foe.conditions.get(p.condition, 0) > 0),
        None,
    )
    if pair is not None:
        hits += 1
    return hits + plus, element, pair.id if pair else None


def wake(sim: Simulation, foe: Foe) -> None:
    """A foe that took a hit wakes: each condition that `ends_on_hit` is over (D-102), or lightens to what it
    `wakes_to` for the turns it had left (D-210)."""
    for name in sorted(foe.conditions):
        known = sim.rules.data.condition_of(name)
        if known is not None and known.ends_on_hit and foe.conditions[name] > 0:
            left = foe.conditions[name]
            sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": name})
            if known.wakes_to is not None and foe.hp:
                apply_condition(sim, foe, known.wakes_to, left, exact=True)


def pair_ends(data: GameData, pair: str | None) -> str | None:
    """The condition a pair takes off its foe (shatter ends burning), if any."""
    found = next((p for p in data.elements.pairs if p.id == pair), None) if data.elements else None
    return found.condition if found is not None and found.ends else None


def apply_condition(
    sim: Simulation,
    foe: Foe,
    condition: str,
    exchanges: int,
    tag: str | None = None,
    second: bool = False,
    tied: bool = False,
    back: bool = False,
    exact: bool = False,
) -> str | None:
    """Put a condition on a foe, or record that it shook it off. Returns the words for the summary.

    `tag` is a signature's short words (`engine/effects.py`); the Ledger shows it instead of the plain line.
    `second` is Two Rivers' other mark, which lands once a fight (D-197). `tied` came through a tie from a
    foe that has it, for the same span, so nothing lengthens it again (MP2.S8). `back` is what a foe that
    was away returns with; its tag names the foe. `exact` keeps the span as given, whatever lengthens one.

    A foe whose hold ended last exchange cannot be held this one (no stun-lock, third-pass rules), and a
    foe sent away counts as held (MP2.S9).
    """
    fight = sim.state.fight
    assert fight is not None
    where = {"foe": foe.id, "name": foe.name, "condition": condition}
    if condition in (HELD, AWAY) and foe.id in fight.held_last and not _grips(sim):
        sim.emit("condition_resisted", where)
        return f"{foe.name} shakes off the hold."
    ground = sim.rules.data.grounds.get(fight.ground.id) if fight.ground is not None else None
    if (
        ground is not None and ground.bars == condition and not _grips(sim)
    ):  # Nothing burns on wet ground (MP2.S12).
        sim.emit("condition_resisted", {**where, "ground": ground.name})
        return f"{ground.name} keeps {foe.name} from {condition}."
    if not (tied or exact):
        longer = working(sim.state, sim.rules.data, "lingering")
        exchanges += sum(int(t.params["exchanges"]) for t in longer)
    more = {**({"tag": tag} if tag else {}), **({"second_mark": True} if second else {})}
    more |= {**({"tied": True} if tied else {}), **({"back": True} if back else {})}
    sim.emit("condition_applied", {**where, "exchanges": exchanges, **more})
    known = sim.rules.data.condition_of(condition)
    stopped = known is not None and known.effect == "no_blow"
    if stopped and affinity.on(sim.state) and own_paths.stops_foes(sim.state, sim.rules.data):
        # So that no path or joined skill stops it again too soon (MP3.S2, MP3.S11).
        sim.emit("own_changed", {"key": "stopped", "to": fight.exchange, "foe": foe.id})
    if not (tied or back or exact):
        new_talents.spreads(sim, foe, condition, exchanges)  # One for All (D-257).
    return f"{foe.name} is {known.name if known else condition}."


def _grips(sim: Simulation) -> bool:
    """Lingers, way 2 (D-257): once a fight, a mark that would be shaken off stays."""
    held = talent_ways.grew(sim.state, sim.rules.data, "lingering", 2)
    if held is None or talent_ways.spent(sim.state, held, 2):
        return False
    talent_ways.spend(sim, held, 2, "the mark can't be shaken off")
    return True


def attack_affinities(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """The elements an attack counts as, also one with no skill, which has only what a rule gives it."""
    if skill is not None:
        return skill_affinities(state, data, skill)
    weapon, given = new_talents.weapon_of(state, data), _given(state, data, None)  # Magic Weapon (D-257).
    return [*([weapon] if weapon is not None and weapon not in given else []), *given]


def _given(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """What a skill's rule makes an attack count as while it is at work (`Path.counts_as`, MF16)."""
    if state.fight is None:
        return []
    from pantheon.engine import own  # It reads this module.

    return own.counts_as(state, data, skill)


def skill_affinities(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """The elements a skill counts as: those of its own, of a Talent or lent, then what a rule at work in
    the fight adds."""
    found = _own_affinities(state, data, skill)
    return found + [a for a in _given(state, data, skill) if a not in found]


def _keeps_lent(state: GameState, data: GameData) -> bool:
    """Stolen Weave, way 1 (D-257): the player keeps the borrowed affinity for a later turn."""
    return any(talent_ways.said(state, t, "keep") for t in working(state, data, "turncoat"))


def _own_affinities(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """A skill's own elements, plus a `second_element` Talent's second; in a fight, a lent element
    (`turncoat`) replaces them for a costed skill (D-079)."""
    fight = state.fight
    lent = fight.stolen_element if fight is not None and fight.stolen_left else None
    if lent and skill.pool is not None and not _keeps_lent(state, data):
        return [lent]
    own = list(skill.affinities)  # Both, for a joined skill (MP3, D-199).
    found = list(own)
    for held in working(state, data, "two_rivers", "second_element"):
        if held.kind == "two_rivers":  # The two strongest count as each other (D-197).
            pair = talent_ways.rivers(state, data)
            found += [a for a in pair if a not in found] if set(own) & set(pair) else []
            continue
        first, also = str(held.params["from"]), str(held.params["also"])
        pairs = [(first, also)] + ([(also, first)] if held.params.get("both_ways") or held.way(1) else [])
        found += [new for has, new in pairs if has in own and new not in found]
    return found


def second_marks(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """Two Rivers (D-197): the marks a hit leaves only because the other strong affinity counts too."""
    if one(state, data, "two_rivers") is None:
        return []
    own = [c.id for c in data.conditions if any(a in c.applied_by for a in skill.affinities)]
    lent = {str(t.params[k]) for t in working(state, data, "second_element") for k in ("from", "also")}
    given = {*skill_affinities(state, data, skill)} - {*skill.affinities}
    given -= lent - {
        *talent_ways.rivers(state, data)
    }  # What a second element adds is a mark of its own (D-256).
    theirs = [c.id for c in data.conditions if any(a in c.applied_by for a in given)]
    return [c for c in hit_conditions(state, data, skill) if c not in own and c in theirs]


def hit_conditions(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """The conditions a clean Bolt or Strike puts on its target: one per element it counts as, in the order
    of `conditions.yaml`, each once."""
    mine = skill_affinities(state, data, skill)
    if (
        skill.effects and own_rule_marks(state, data, skill) is None
    ):  # Its signatures replace its own elements' conditions; a borrowed element still counts.
        mine = [a for a in mine if a not in skill.affinities]
    return [c.id for c in data.conditions if any(a in c.applied_by for a in mine)]


def own_rule_marks(state: GameState, data: GameData, skill: Skill) -> Held | None:
    """Two-Natured, way 2 (D-257): the Talent by which this skill, whose own rule takes the place of its
    affinity's mark, leaves the marks of both affinities all the same. Once a fight."""
    if state.fight is None or not skill.effects:
        return None
    for held in working(state, data, "second_element"):
        mine = {held.params["from"], *([held.params["also"]] if held.way(1) else [])}
        if held.way(2) and mine & set(skill.affinities) and not talent_ways.spent(state, held, 2):
            return held
    return None


def spend_lent(sim: Simulation, skill: Skill | None) -> None:
    """A costed skill used while an element is lent uses up one of its skills (D-079)."""
    fight = sim.state.fight
    kept = _keeps_lent(sim.state, sim.rules.data)
    if fight is not None and fight.stolen_left and not kept and skill is not None and skill.pool is not None:
        sim.emit("element_spent", {"element": fight.stolen_element, "skill": skill.id})


def rider_effect(sim: Simulation, skill: Skill, target: str | None, block: int, cost: bool = False) -> int:
    """Each `rider` Talent's added form after a clean use of one of its forms, in a fight (D-079): a Ward
    lifts this exchange's block, a Sense marks the target. `cost`: the roll was a success at a cost, which is
    enough for one that has grown so (D-257). Returns the block."""
    for held in working(sim.state, sim.rules.data, "rider"):
        if not cost or held.way(2):
            block = _ride(sim, held, skill, target, block)
    return block


def _ride(sim: Simulation, held: Held, skill: Skill, target: str | None, block: int) -> int:
    state, data, p = sim.state, sim.rules.data, held.params
    if state.fight is None:
        return block
    forms = list(p["forms"])
    if skill.form not in forms and not ("spell" in forms and skill.affinity is not None):
        return block
    assert data.sizes is not None
    rows = list(data.sizes.rows)
    row = rows[min(int(p.get("size_step", 0)), len(rows) - 1)]
    step = data.sizes.tier_step * max(0, state.tier - 1)
    size = data.sizes.rows[row].model_dump()
    applied = {"form": p["adds"], "rider": True, "size": row}
    if talent_ways.said(state, held, "companion") and state.fight.ally is not None:
        _rides_along(sim, held, int(size["sense_bonus"]) + step)
        return block
    if p["adds"] == "ward":
        ward = min(100, size["ward_bonus"] + step)
        block = max(block, ward) if skill.form in ("ward", "guard", "wall") else min(100, block + ward)
        sim.emit("form_applied", {**applied, "block_percent": block})
        return block
    sense = min(size["sense_bonus"] + step, _CAPS["sense_bonus"])
    foe = next((f for f in state.fight.standing if f.id == target), None)
    if foe is None:  # A Move is aimed at nobody: the first in reach that is not read yet (D-202).
        foe = next((f for f in state.fight.reachable if f.sense_bonus < sense), None)
    if foe is not None:
        sim.emit("form_applied", {**applied, "foe": foe.id, "name": foe.name, "sense_bonus": sense})
    return block


def _rides_along(sim: Simulation, held: Held, amount: int) -> None:
    """Second Nature, way 1 (D-257): the companion gets the extra effect."""
    ally = sim.state.fight.ally if sim.state.fight is not None else None
    assert ally is not None
    part: dict[str, Any] = {"part": "steady", "amount": amount, "exchanges": 1}
    words = f"{ally.name} is likelier to hit this turn"
    if held.params["adds"] == "ward":
        part = {"part": "shield", "blows": 1}
        words = f"the next attack on {ally.name} does less"
    sim.emit("ally_part", {"skill": held.id, "by": held.label, "name": ally.name, "words": words, **part})


def lose_hit_source(data: GameData, foe: Foe) -> str:
    """The condition that costs the foe a hit, by id (`burning` first, so older Ledgers read the same)."""
    named = [
        c
        for c, left in sorted(foe.conditions.items())
        if left > 0 and (known := data.condition_of(c)) is not None and known.effect == "lose_hit"
    ]
    return "burning" if "burning" in named else named[0]


def _always(foe: Foe, condition: str) -> bool:
    return True


def tick_conditions(
    sim: Simulation, counts_down: Callable[[Foe, str], bool] = _always
) -> tuple[dict[str, Any], int]:
    """At the exchange's end, before the victory test: each burning foe loses 1 hit, then every condition
    counts down one foe action (Build rules, Conditions), unless `counts_down` says it waits (MP3).

    Emits the burning `foe_hit`s and a `condition_ended` for each condition that runs out on a standing
    foe; a foe that is down loses its conditions without a line. Returns the `exchange_ended` payload keys
    (the counts left per foe and the foes whose hold ended; empty when no foe had a condition, so older
    payloads hold) and how many foes the burning brought down.
    """
    fight, data = sim.state.fight, sim.rules.data
    assert fight is not None
    burned = 0
    for foe in fight.standing:
        if has_effect(data, foe, "lose_hit") and not (foe.away or foe.under):
            foe_hp.land(sim, foe, 1, source=lose_hit_source(data, foe))
            burned += 0 if foe.hp else 1
    counts: dict[str, dict[str, int]] = {}
    held_ended: list[str] = []
    for foe in fight.foes:
        if not foe.conditions:
            continue
        ticked = {c: n - counts_down(foe, c) for c, n in foe.conditions.items()} if foe.hp else {}
        left = {c: n for c, n in ticked.items() if n > 0}
        for condition in sorted(set(foe.conditions) - set(left)) if foe.hp else []:
            sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})
            if condition in (HELD, AWAY):
                held_ended.append(foe.id)
        counts[foe.id] = left
    return {
        **({"conditions": counts} if counts else {}),
        **({"held_ended": held_ended} if held_ended else {}),
    }, burned


def aftermaths(sim: Simulation) -> list[tuple[Foe, Condition, str | None]]:
    """Before the exchange's tick: each standing foe with a condition about to run out that leaves another
    (`then`: a foe sent away comes back prone, MP2.S9), with the skill that left the first."""
    fight, data = sim.state.fight, sim.rules.data
    assert fight is not None
    return [
        (foe, known, foe.left_by.get(name))
        for foe in fight.standing
        for name, left in sorted(foe.conditions.items())
        if left == 1 and (known := data.condition_of(name)) is not None and known.then
    ]


def leave_marks(sim: Simulation, found: list[tuple[Foe, Condition, str | None]]) -> None:
    """After the tick, so each lasts its whole span from the next exchange on."""
    for foe, known, by in found:
        assert known.then is not None
        after = sim.rules.data.condition_of(known.then)
        said = f"{foe.name} is back, and {after.name if after else known.then}"
        with sim.done_by(by):
            apply_condition(sim, foe, known.then, known.then_exchanges, tag=said, back=True)


def bolt_targets(fight: Fight, target: str, count: int, named: Sequence[str] = ()) -> list[Foe]:
    """A Bolt's extra targets: the foes the player named (D-240), then the lowest-id standing ones other than
    its target (Build rules, Fights)."""
    return fight.others(target, named)[:count]


def mend_heal(sim: Simulation, skill: Skill, outcome: Outcome) -> int:
    """HP a Mend restores: its size, never more than the wounds."""
    return min(mend_size(sim, skill, outcome), sim.state.wounds)


def mend_size(sim: Simulation, skill: Skill, outcome: Outcome, percent: int | None = None) -> int:
    """HP a Mend is worth, wounds or not: its size's percent of max HP (half on a costly success), times an
    Oath's `mend_boost` (D-060). A rule of the skill's own may give another `percent` (MF16)."""
    state, data = sim.state, sim.rules.data
    if percent is None:
        percent = int(size_of(state, data, skill.id)["mend_percent"])
    if state.fight is not None:  # A `mend` bonus (Heal), up to the hard cap (Sizing).
        percent = min(
            percent + sum(e.gives("mend") for e in state.fight.self_effects),
            _CAPS["mend_percent"],
        )
    if outcome is Outcome.SUCCESS_AT_COST:
        percent //= 2
    elif outcome not in CLEAN:
        return 0
    boost = max(1, strongest(state, data, "mend_boost", "multiplier"))
    return talents.part_less(state, data, math.ceil(state.max_hp * percent / 100) * boost, healing=True)


def roll_backlash(sim: Simulation, skill: str, pool: str | None, stat: str, percent: int) -> str:
    """Roll one d100 on the `combat` stream for an overspent skill and record its backlash row (D-056, A8).

    At or below D-009's Injury chance the row is `injury`, and the caller runs `injure`; the next
    `lesser_band` points read `backlash.yaml`'s rows by `roll - chance`; above them, `none`. Returns the row.
    """
    data = sim.rules.data
    table = data.backlash
    assert table is not None
    chance = percent * data.combat.injury_chance_per_percent
    roll = sim.rng.roll("combat", 100)
    found = table.row_at(roll - chance) if roll > chance else None
    row = "injury" if roll <= chance else (found.id if found else "none")
    _land_backlash(sim, found, {"skill": skill, "pool": pool, "stat": stat, "percent": percent,
                                "chance": chance, "roll": roll, "row": row})  # fmt: skip
    return row


def _land_backlash(sim: Simulation, found: Any, head: dict[str, Any]) -> None:
    """Record a backlash roll and its lesser row's toll; overspending and weaves share it (MA.S4)."""
    state = sim.state
    amount = 0
    extra: dict[str, int] = {}
    if found is not None and found.id == "hp_loss":
        amount = min(math.ceil(state.max_hp * found.percent / 100), max(state.hp - 1, 0))
    elif found is not None and found.id == "strain":
        extra["strain"] = max(state.strains.get(head["stat"], 0) - found.amount, found.floor)
    sim.emit("backlash_rolled", {**head, "amount": amount, **extra})
    if amount:
        sim.emit(
            "effect_applied",
            {
                "kind": "damage",
                "amount": amount,
                "source": "backlash",
                "reason": f"backlash from {head['skill']}",
            },
        )


def weave_row(data: GameData, risk: int, roll: int) -> str:
    """The lesser row a weave's roll lands, spread over the whole band, or `none` above the risk (MA.S4)."""
    table = data.backlash
    assert table is not None
    if roll > risk or risk <= 0:
        return "none"
    found = table.row_at(1 + (roll - 1) * table.lesser_band // risk)
    return found.id if found is not None else "none"


def weave_backlash(sim: Simulation, skill: str, pool: str | None, stat: str, risk: int, roll: int) -> str:
    """A weave's risk roll (MA.S4): at or below `risk`, a lesser row lands, spread over the whole band;
    never an Injury. Returns the row, or `none` with nothing emitted."""
    table = sim.rules.data.backlash
    assert table is not None
    row = weave_row(sim.rules.data, risk, roll)
    found = next((r for r in table.rows if r.id == row), None)
    if found is not None:
        _land_backlash(sim, found, {"skill": skill, "pool": pool, "stat": stat, "percent": 0, "chance": 0,
                                    "roll": roll, "row": row, "source": "weave"})  # fmt: skip
    return row


DECLINE = "decline"


def count_use(
    sim: Simulation, skill: Skill | None, move: str, outcome: Outcome, outside: bool = False
) -> None:
    """Record a skill's check as `skill_resolved`, then see whether it brings a discovery (magic S6, J8).

    `move` is the fight move, or the purpose `outside` fights. Skills whose data cost is 0 never count, so
    only skills with a pool are recorded; a Surge-paid skill still counts (Build rules, Fights).
    """
    if skill is None or skill.pool is None or skill.form is None:
        return
    if skill.id in (*sim.state.lent_skills, sim.state.wish) and skill.id not in sim.state.skills:
        return  # A guest's spell, or a wished one (D-208), teaches nothing: it does not stay (D-197).
    sim.emit(
        "skill_resolved",
        {
            "skill": skill.id,
            "affinity": skill.affinity,
            "form": skill.form,
            "move": move,
            "clean": outcome in CLEAN,
            **(skill_growth.outside(sim, skill) if outside else {}),
        },
    )
    if outcome in CLEAN:
        affinity.grow(sim, skill)  # The affinity ruleset only (MA.S5, J7).
    maybe_offer_discovery(sim)


def count_practice(sim: Simulation, skill: Skill, purpose: str) -> None:
    """A use outside a fight that took no roll and was paid for counts toward the skill's own growth, within
    the same daily limit (D-319). Affinities and discoveries still take a use that was rolled for."""
    if not skill_growth.counts(sim.state, sim.rules.data, skill):
        return
    today = skill_growth.outside(sim, skill)
    if not today or "uncounted" in today:
        return
    kind = {"skill": skill.id, "affinity": skill.affinity, "form": skill.form, "move": purpose}
    sim.emit("skill_resolved", {**kind, "clean": True, **today, "practice": True})


def maybe_offer_discovery(sim: Simulation) -> None:
    """Offer one discovery whose clean uses are met, once per tier, declined or not (A6).

    "Once per tier" keys on `state.tier` at the offer. With more than one ready, the lowest skill id comes
    first (an S6 assumption in DECISIONS). A skill already on the sheet is never offered.
    """
    state, data = sim.state, sim.rules.data
    if state.discovery_offer is not None or state.tier in state.discovered_tiers:
        return
    ready = sorted(
        d.skill
        for d in data.discoveries
        if d.skill not in (*state.skills, *state.forgotten)
        and not affinity.retired(state, data, d.skill)
        and state.skill_uses.get(f"{d.needs.affinity}:{d.needs.form}", 0) >= d.needs.uses
    )
    if ready:
        sim.emit("discovery_offered", {"skill": ready[0], "tier": state.tier})


def choose_discovery(sim: Simulation, choice: str) -> None:
    """A player command: take the discovered skill at rank 1, or decline it. Either way the tier's offer is
    spent (J8). The skill needs rank 1 in its affinity, which its uses guarantee."""
    state = sim.state
    offered = state.discovery_offer
    if offered is None:
        raise Rejected("no discovery is on offer")
    choice = choice.strip().lower().replace("-", "_")
    if choice == DECLINE:
        sim.emit("discovery_declined", {"skill": offered})
        return
    if choice != offered:
        raise Rejected(f"choose {offered} or {DECLINE}")
    skill = skill_data(sim.state, sim.rules.data, offered)
    assert skill is not None
    if skill.affinity is not None and state.affinities.get(skill.affinity, 0) < 1:
        raise Rejected(f"{skill.name} needs rank 1 in {sim.rules.data.affinities.label(skill.affinity)}")
    sim.emit("skill_gained", {"skill": skill.id, "rank": 1, "rarity": skill.rarity, "from_discovery": True})
    affinity.offer_carry(sim)
