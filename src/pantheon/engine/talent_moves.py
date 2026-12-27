"""Talents that act in a fight (docs/specs/talents-rework.md MT.S2, D-197).

`once` is a Talent the player calls on with a move, `uses` times a fight; it never fires by surprise. The
other kinds here run by themselves: `jump`, `shade`, `second_wind`, `foresight` and `wild`. The exchange in
`combat` calls these; the numbers are the Talent's params and `talents.yaml` `wild`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import adapted_talents, effects, foe_hp, legend_fights, own, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN, apply_condition, hit_conditions, hit_length
from pantheon.engine.state import Foe, GameState
from pantheon.engine.talents_held import Held, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

HITS = ("bolt", "strike")
GUARDS = ("ward", "guard", "wall")
# Each act of a `once` Talent: the moves it rides, and the move its `check_bonus` counts on.
RIDES: dict[str, tuple[str, ...]] = {
    "clean": ("attack",),
    "open": ("attack",),
    "swap": ("attack", "guard"),
    "turn": ("guard",),
    "change": ("attack", "guard", "cast", "study", "settle"),
    "cow": ("attack", "guard", "cast", "study", "settle"),
    "trick": ("cast",),
    "settle": ("settle",),
    "flee": ("flee",),
    "release": ("attack", "guard", "cast"),
    "again": ("attack", "guard", "cast", "flee"),  # A joined skill that waits (MP3.S13).
    "heal": ("attack",),
    "all": ("attack",),
    "two": ("attack",),
    "insult": ("attack", "guard", "cast", "study"),  # The last five: `adapted_talents.py` (D-216).
    "weaken": ("attack", "guard", "cast", "study"),
    "push": ("attack", "guard", "cast", "flee"),
    "pet": ("attack", "guard", "cast"),
    "medic": (adapted_talents.MOVE,),
    "spark": ("attack", "guard", "cast", "flee"),  # `mix_talents.py` (MF7.S11).
}
ON_TOP = ("release", "pet")  # The skill goes off with no cost and no roll, and the turn's own move follows.
AIMED = ("change", "cow", "insult", "weaken")  # These name a foe of their own in `talent_target`.
NO_ROLL = {
    "clean": Outcome.SUCCESS,
    "open": Outcome.TRIUMPH,  # At a success's one hit it cost more wins than it gave (balance report).
    "trick": Outcome.SUCCESS,
    "settle": Outcome.SUCCESS,
    "flee": Outcome.TRIUMPH,
    "release": Outcome.SUCCESS,
    "pet": Outcome.SUCCESS,
}
_BONUS_MOVES = {
    "foresight": ("guard",),
    **dict.fromkeys(("jump", "shade", "own_start", "own_on_miss", "own_from_any", "own_carry"), ("attack",)),
}


def bonus(state: GameState, held: Held, move: str | None, used: Skill | None) -> int:
    """What a Talent's grown `check_bonus` adds to this fight move."""
    if state.fight is None or move is None:
        return 0
    kind, act = held.kind, talents.act_of(held)
    counts = (
        (
            act not in (None, "release", "again", *adapted_talents.CALLS)
            and act is not None
            and move in RIDES[act]
            and (act not in AIMED or move == "settle")
        )
        or move in _BONUS_MOVES.get(kind, ())
        or (kind == "held_spell" and state.fight.extra_move)
        or (kind == "second_wind" and state.hp * 2 < state.max_hp)
        or (kind == "wild" and used is not None and _spell(used))
    )
    return int(held.params["check_bonus"]) if counts else 0


def _spell(skill: Skill) -> bool:
    return skill.affinity is not None and skill.pool is not None


# Calling on a `once` Talent ---------------------------------------------------------------------------------


def aimed_at(args: FightMove) -> str | None:
    return args.talent_target or args.target


def check(state: GameState, data: GameData, args: FightMove, skill: Skill | None) -> None:
    """Refuse a call on the Talent that cannot be, and a move it bars, from state alone (GAME-02)."""
    legend_fights.check_second(state, args.move, skill)
    legend_fights.check_off(state, data, args.move, skill, choice=args.choice)
    if not args.talent:
        if args.talent_target is not None:
            raise Rejected("talent_target goes with talent: true")
        if args.which_talent is not None:
            raise Rejected("which_talent goes with talent: true")
        if args.move == adapted_talents.MOVE:
            raise Rejected("move talent needs talent: true")
        return
    held = talents.called(state, data, args)
    act = talents.act_of(held) if held is not None else None
    if held is None or act is None or state.fight is None:
        raise Rejected("the character's Talent is not one to call on in a fight")
    name = held.label
    if not talents.uses_left(state, held):
        raise Rejected("no spell is held" if act == "release" else f"{name} is spent for this fight")
    if args.move not in RIDES[act]:
        raise Rejected(f"{name} goes with {' or '.join(RIDES[act])}")
    if act == "clean" and state.hp * 2 >= state.max_hp:
        raise Rejected(f"{name} works only below half HP")
    if act == "flee" and args.skill is not None:
        raise Rejected(f"{name} needs no skill")
    if act == "release":
        if (args.skill or "").lower() != state.held_spell:
            raise Rejected(f"the spell held is {state.held_spell}; name it as the skill")
        if args.weave:
            raise Rejected(f"{name} takes no weave")
        return
    adapted_talents.check_call(state, data, args, held, skill)
    if act == "again":
        if skill is None or skill.joins is None:
            raise Rejected(f"{name} uses a joined skill")
        if not state.cooldowns.get(skill.id):
            raise Rejected(f"{skill.name} is not waiting, so it needs no Talent")
    if act == "heal":
        _check_heal(state, data, args, skill, name)
    if act in (legend_fights.ALL, legend_fights.TWO):
        aim = next((f for f in state.fight.standing if f.id == args.target), None)
        legend_fights.check_call(state, act, aim, name)
    if act in ("swap", "trick"):
        if args.weave:
            raise Rejected(f"{name} takes no weave")
        _check_turned(state, args, held, act, skill)
    if act in AIMED:
        foe = next((f for f in state.fight.reachable if f.id == aimed_at(args)), None)
        if foe is None:
            raise Rejected(f"talent_target must be one of {[f.id for f in state.fight.reachable]}")
        if act == "cow" and foe.intent == _guard_intent(data):
            raise Rejected(f"{foe.name} is already on its guard")


def _check_heal(state: GameState, data: GameData, args: FightMove, skill: Skill | None, name: str) -> None:
    from pantheon.engine import combat  # It imports this module.

    assert state.fight is not None
    if not state.wounds:
        raise Rejected("HP is full; there is nothing to heal")
    foe = combat.foe_of(state.fight, args.target, own.reached(state, data, skill))
    if not any(s.heals for s in combat.would_spend(state, data, foe, skill, healing=True)[2]):
        raise Rejected(f"{name} needs an attack that the character's own thing adds hits to")


def _check_turned(state: GameState, args: FightMove, held: Held, act: str, skill: Skill | None) -> None:
    name = held.label
    if skill is None or skill.id not in state.usable_skills:
        raise Rejected(f"{name} needs a skill from the sheet")
    if act == "trick":
        if skill.form != "shape":
            raise Rejected(f"{name} takes an everyday spell with no use in a fight")
        return
    wanted = GUARDS if args.move == "attack" else HITS
    if skill.form not in wanted:
        kinds = "a guard skill to attack" if args.move == "attack" else "an attack skill to guard"
        raise Rejected(f"{name} uses {kinds}")
    if not talents.counts(held, skill):
        raise Rejected(f"{name} is not for {skill.name}")


def let_go(skill: Skill) -> Skill:
    """A skill as an act of `ON_TOP` uses it: an attack is then a plain hit that leaves no mark (balance
    report, MT.S3); any other skill does what it always does."""
    return skill.model_copy(update={"effects": (), "affinity": None}) if skill.form in HITS else skill


def turned(state: GameState, data: GameData, args: FightMove, skill: Skill | None) -> Skill | None:
    """The move's skill as the Talent turns it: an attack skill as a Ward, a guard skill as a Strike, an
    everyday spell as a Bind. Its own signatures belong to its own form, so `own_effect` runs them apart."""
    held = talents.called(state, data, args)
    act = talents.act_of(held) if held is not None else None
    if act in ON_TOP and skill is not None:
        return let_go(skill)
    if skill is None or act not in ("swap", "trick"):
        return skill
    form = "bind" if act == "trick" else "ward" if args.move == "guard" else "strike"
    return skill.model_copy(update={"form": form, "effects": ()})


def call(sim: Simulation, args: FightMove) -> str:
    """Spend a use as the move begins; a turned blow (`turn`) spends its own when it lands. Returns the
    line."""
    state, data = sim.state, sim.rules.data
    held = talents.called(state, data, args)
    act = talents.act_of(held) if held is not None else None
    if held is None or act is None or act in ("turn", "medic") or state.fight is None:
        return ""
    name = held.label
    found: dict[str, Any] = {"talent": held.id, "name": name, "act": act}
    said = f"{name}."
    foe: Foe | None = None
    if act in AIMED:
        foe = next(f for f in state.fight.standing if f.id == aimed_at(args))
        found |= {"foe": foe.id, "foe_name": foe.name}
    if act in ("change", "cow") and foe is not None:
        found["intent"] = _other_intent(sim, foe) if act == "change" else _guard_intent(data)
        label = next(i.label for i in data.combat.intents if i.id == found["intent"])
        said = (
            f"{name}: {foe.name} {'changes its mind' if act == 'change' else 'thinks better of it'}: {label}."
        )
    sim.emit("talent_used", found)
    return adapted_talents.called(sim, held, act, args, foe) if act in adapted_talents.CALLS else said


def _guard_intent(data: GameData) -> str:
    return next(i.id for i in data.combat.intents if i.guards)


def _other_intent(sim: Simulation, foe: Foe) -> str:
    """A different next move for the foe, by the shared weights."""
    others = [i for i in sim.rules.data.combat.intents if i.id != foe.intent]
    roll = sim.rng.roll("combat", sum(i.weight for i in others))
    for intent in others:
        roll -= intent.weight
        if roll <= 0:
            return intent.id
    raise AssertionError("a foe has more than one intent")


def own_effect(sim: Simulation, skill: Skill, outcome: Outcome, hitters: list[Foe]) -> list[str]:
    """`swap`: what the skill does in its own form still happens after a clean move. An attack skill's marks
    go on the foe with the worst blow, a guard skill's on the character and whoever strikes."""
    state, data = sim.state, sim.rules.data
    if state.fight is None or outcome not in CLEAN:
        return []
    acts = effects.active(state, data, skill)
    if skill.form in GUARDS:
        return effects.on_cast(sim, skill, outcome, acts, hitters, True)[0]
    foe = max(hitters or state.fight.reachable, key=lambda f: _shown_blow(data, f), default=None)
    if foe is None or not foe.hp:
        return []
    said = effects.tie_first(sim, foe, acts)
    said += [
        apply_condition(sim, foe, c, hit_length(data, c)) or "" for c in hit_conditions(state, data, skill)
    ]
    return said + effects.on_hit(sim, foe, skill, acts, effects.facts(data, foe, state.fight))


def _shown_blow(data: GameData, foe: Foe) -> int:
    return next(i.damage_percent for i in data.combat.intents if i.id == foe.intent)


def turn_blow(sim: Simulation, foe: Foe) -> str:
    """Spare Motion: the guard stopped the blow and the foe takes the hit."""
    held = talents.with_act(sim.state, sim.rules.data, "turn")
    assert held is not None
    name = held.label
    sim.emit("talent_used", {"talent": held.id, "name": name, "act": "turn", "foe": foe.id})
    lost = foe_hp.land(sim, foe, 1, source="talent").damage
    end = "is down." if not foe.hp else f"has {foe.hp} left."
    return f"{name} turns the blow back: {foe.name} loses {lost} HP and {end}"


# The ones that run by themselves ----------------------------------------------------------------------------


def jumps(sim: Simulation) -> list[tuple[Foe, str, str | None]]:
    """`jump`: for each foe that just fell with a Talent's condition on it, the next foe it goes to, and
    the skill that left it. Read before the exchange closes, while the fallen still carry it."""
    fight, found = sim.state.fight, []
    if fight is None:
        return []
    for held in working(sim.state, sim.rules.data, "jump"):
        condition = str(held.params["condition"])
        fallen = [f for f in fight.foes if not f.hp and not f.settled and f.conditions.get(condition, 0) > 0]
        free = [f for f in fight.reachable if not f.conditions.get(condition)]
        pairs = zip(fallen, free, strict=False)
        found += [(foe, condition, was.left_by.get(condition)) for was, foe in pairs]
    return found


def jump(sim: Simulation, found: list[tuple[Foe, str, str | None]]) -> None:
    """Put it on them once the exchange has closed, so it bites from the next one."""
    tags = _leap_tags(sim)
    for foe, condition, by in found:
        turns = hit_length(sim.rules.data, condition)
        with sim.done_by(by):
            apply_condition(sim, foe, condition, turns, tags[condition])


def _leap_tags(sim: Simulation) -> dict[str, str]:
    """By the condition that jumps: the Talent it jumps by, and what it is called."""
    data, found = sim.rules.data, {}
    for held in working(sim.state, data, "jump"):
        condition = str(held.params["condition"])
        known = data.condition_of(condition)
        found[condition] = f"{held.label}: {known.name if known else condition}"
    return found


def leapt(sim: Simulation, events: Sequence[tuple[str, dict[str, Any]]]) -> list[str]:
    """The lines of what `jump` did in these events."""
    tags = set(_leap_tags(sim).values())
    return [f"{p['tag']} leaps to {p['name']}." for t, p in events if p.get("tag") in tags]


def raise_shade(sim: Simulation, skill: Skill | None, dropped: int) -> str:
    """`shade`: a foe felled by a skill that counts leaves a shade in front of the character."""
    held = one(sim.state, sim.rules.data, "shade") if dropped else None
    if held is None or not talents.counts(held, skill):
        return ""
    name = held.label
    sim.emit("shade_raised", {"name": name})
    return f"{name}: its shade steps in front of the character."


def foresight(sim: Simulation) -> int:
    """How many moves past the shown one the character sees of each foe."""
    held = one(sim.state, sim.rules.data, "foresight")
    return int(held.params["ahead"]) if held is not None else 0


def catch_wind(sim: Simulation, damage: int) -> str:
    """`second_wind`: the first time a fight's blows leave the character below half HP, an extra move."""
    state, fight = sim.state, sim.state.fight
    if fight is None or fight.winded or not damage or state.downed or state.hp * 2 >= state.max_hp:
        return ""
    held = one(state, sim.rules.data, "second_wind")
    if held is None:
        return ""
    name = held.label
    sim.emit("wind_caught", {"name": name})
    return f"{name}: the character's next move comes before the foes strike again."


def wild(sim: Simulation, skill: Skill, outcome: Outcome, target: str | None) -> tuple[int, str]:
    """`wild`: a clean spell in a fight also does one of the rows of `talents.yaml` `wild`. Returns (foes it
    brought down, the line)."""
    state, data = sim.state, sim.rules.data
    fight = state.fight
    held = one(state, data, "wild")
    if held is None or outcome not in CLEAN or not _spell(skill):
        return 0, ""
    if fight is None or not fight.reachable or data.talents is None:
        return 0, ""
    rows = data.talents.wild
    row = rows[sim.rng.roll("combat", len(rows)) - 1]
    foe = next((f for f in fight.reachable if f.id != target), fight.reachable[0])
    name = held.label
    sim.emit("wild_rolled", {"name": name, "row": row.id, "text": row.text, "bad": row.bad})
    dropped, tail = 0, ""
    match row.does:
        case "hit":
            lost = foe_hp.land(sim, foe, row.amount, source="talent").damage
            dropped = 0 if foe.hp else 1
            tail = f"{foe.name} loses {lost} HP" + (" and is down." if dropped else ".")
        case "condition":
            tail = apply_condition(sim, foe, str(row.condition), row.amount) or ""
        case "mend" | "hurt":
            size = math.ceil(state.max_hp * row.amount / 100)
            size = min(size, state.mendable if row.does == "mend" else state.hp - 1)
            if size > 0:
                kind = "heal" if row.does == "mend" else "damage"
                sim.emit("effect_applied", {"kind": kind, "amount": size, "source": "talent", "reason": name})
                tail = f"{size} HP {'back' if kind == 'heal' else 'lost'}, leaving {state.hp}."
        case "refund":
            spent = next((p for t, p in reversed(sim.events) if t == "skill_spent"), None)
            if spent is not None and spent["skill"] == skill.id and spent["cost"]:
                paid = {"skill": skill.id, "pool": spent["pool"], "amount": spent["cost"], "name": name}
                sim.emit("skill_refunded", paid)
                tail = f"{spent['cost']} {spent['pool']} back."
        case "shade":
            sim.emit("shade_raised", {"name": name})
    return dropped, f"{name}: {row.text}. {tail}".strip()
