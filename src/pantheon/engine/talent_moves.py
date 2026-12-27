"""Talents that act in a fight (docs/specs/talents-rework.md MT.S2, D-197).

`once` is a Talent the player calls on with a move, `uses` times a fight; it never fires by surprise. The
other kinds here run by themselves: `jump`, `shade`, `second_wind`, `foresight` and `wild`. The exchange in
`combat` calls these; the numbers are the Talent's params and `talents.yaml` `wild`.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import (
    adapted_talents,
    comeback,
    companion,
    effects,
    foe_hp,
    legend_fights,
    new_talents,
    own,
    skill_growth,
    talent_ways,
    talents,
    talents_on_talents,
)
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN, apply_condition, hit_conditions, hit_length
from pantheon.engine.state import Foe, GameState
from pantheon.engine.talents_held import Held, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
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
    new_talents.DOUBLE: ("attack", "cast", "flee"),  # The rest: `new_talents.py` (D-257).
    new_talents.ALL_MANA: ("attack", "guard", "cast", "flee"),
    new_talents.KEEP: ("attack", "guard", "cast", "study", "settle", "item"),
    new_talents.SKIP: ("attack", "guard", "cast", "flee"),
    new_talents.SETUP: ("guard", "cast"),
    new_talents.TALK: ("settle",),
    new_talents.DRINK: ("item",),
}
ON_TOP = ("release", "pet")  # The skill goes off with no cost and no roll, and the turn's own move follows.
AIMED = ("change", "cow", "insult", "weaken")  # These name a foe of their own in `talent_target`.
NO_ROLL = {
    "clean": Outcome.SUCCESS,
    "open": Outcome.SUCCESS,  # A triumph until D-257: the best sets of several Talents won too much with it.
    "trick": Outcome.SUCCESS,
    "settle": Outcome.SUCCESS,
    "flee": Outcome.TRIUMPH,
    "release": Outcome.SUCCESS,
    "pet": Outcome.SUCCESS,
    new_talents.ALL_MANA: Outcome.SUCCESS,
}
_BONUS_MOVES = {
    "foresight": ("guard",),
    **dict.fromkeys(("jump", "shade", "own_start", "own_on_miss", "own_from_any", "own_carry"), ("attack",)),
}


_ANY = ("attack", "guard", "cast", "study", "settle")
# The moves an act rides besides, once its Talent has grown in this way (D-257).
_RIDES_MORE: dict[str, tuple[int, tuple[str, ...]]] = {
    "clean": (2, ("guard", "cast", "flee")),
    "turn": (2, _ANY),
    "medic": (1, _ANY),
    new_talents.DOUBLE: (1, ("guard",)),
    "open": (2, ("cast", "guard")),  # With a spell over two turns that hits every foe.
}


def rides(state: GameState, held: Held) -> tuple[str, ...]:
    """The moves this Talent can be called on with."""
    act = str(talents.act_of(held))
    way, more = _RIDES_MORE.get(act, (0, ()))
    return tuple(dict.fromkeys((*RIDES[act], *(more if held.way(way) else ()))))


def bonus(state: GameState, held: Held, move: str | None, used: Skill | None) -> int:
    """What a Talent's grown `check_bonus` adds to this fight move."""
    if state.fight is None or move is None:
        return 0
    kind, act = held.kind, talents.act_of(held)
    counts = (
        (
            act not in (None, "release", "again", *adapted_talents.CALLS, *new_talents.ACTS)
            and act is not None
            and move in RIDES[act]
            and (act not in AIMED or move == "settle")
        )
        or move in _BONUS_MOVES.get(kind, ())
        or (kind == "held_spell" and state.fight.extra_move)
        or (kind == "second_wind" and state.hp * 2 < state.max_hp)
        or (kind == "wild" and used is not None and _spell(used))
    )
    warned = kind == "foresight" and held.way(2) and move == "guard"  # D-257.
    more = _WARNED if warned and any(f.intent == "heavy" for f in state.fight.standing) else 0
    return int(held.params["check_bonus"]) * counts + more


_WARNED = 10  # Far Eye, way 2: on a guard against a heavy attack.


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
    if not talents.uses_left(state, data, held):
        raise Rejected("no spell is held" if act == "release" else f"{name} is spent for this fight")
    if args.move not in (able := rides(state, held)):
        raise Rejected(f"{name} goes with {' or '.join(able)}")
    if act == "clean":
        alone = state.fight.ally is not None and not state.fight.ally.hits_left and held.way(1)
        if state.hp * 2 >= state.max_hp and not alone:
            raise Rejected(f"{name} works only below half HP" + _OR_ALONE * held.way(1))
        if args.move != "attack" and args.skill is None:
            raise Rejected(f"{name} goes with a skill, or with an attack")
    if act == "turn" and args.move != "guard":
        ally = state.fight.ally
        if ally is None or not ally.hits_left or "cover" not in (ally.act, args.order):
            raise Rejected(f"with {args.move}, {name} needs a companion who covers the character")
    if act == "open" and (args.move != "attack" or args.long is not None):
        every = skill is not None and skill.long is not None and bool(skill.long.lands.hits)
        if not (held.way(2) and every and args.long == "finish"):
            raise Rejected(f"{name} goes with an attack{_OR_FINISH * held.way(2)}")
    if act == "flee" and args.skill is not None:
        raise Rejected(f"{name} needs no skill")
    if act == "release":
        if (args.skill or "").lower() != state.held_spell:
            raise Rejected(f"the spell held is {state.held_spell}; name it as the skill")
        if args.weave:
            raise Rejected(f"{name} takes no weave")
        return
    adapted_talents.check_call(state, data, args, held, skill)
    new_talents.check_call(state, data, args, held, act, skill)
    if act == "again":
        if skill is None or (skill.joins is None and not held.way(2)):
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
        if act == "change" and foe.intent in _said(args, held):
            raise Rejected(f"{foe.name} means to do that already")
        if act == "change" and foe.id in _said(args, held):
            raise Rejected(f"{foe.name} can't be made to hit itself; name another foe")


_OR_ALONE = ", or while the companion is down"
_OR_FINISH = ", or with the turn that finishes a spell over two turns which hits every foe"


def _check_heal(state: GameState, data: GameData, args: FightMove, skill: Skill | None, name: str) -> None:
    from pantheon.engine import combat, own_talents  # They import this module.

    assert state.fight is not None
    if own_talents.heals_ally(state, data, args.talent_says) is None and not state.wounds:
        raise Rejected("HP is full; there is nothing to heal")
    foe = combat.foe_of(state.fight, args.target, own.reached(state, data, skill))
    if not any(s.heals for s in combat.would_spend(state, data, foe, skill, healing=True)[2]):
        raise Rejected(f"{name} needs an attack that the character's own thing adds hits to")


def _said(args: FightMove, held: Held) -> list[str]:
    return args.talent_says.get(held.id, "").lower().split()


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
    if not talents.counts(held, skill) and not held.way(2):
        raise Rejected(f"{name} is not for {skill.name}")


def let_go(skill: Skill) -> Skill:
    """A skill as an act of `ON_TOP` uses it: an attack is then a plain hit that leaves no mark (balance
    report, MT.S3); any other skill does what it always does."""
    return skill.model_copy(update={"effects": (), "affinity": None}) if skill.form in HITS else skill


def held_mark(sim: Simulation, act: str | None, skill: Skill | None, target: str | None) -> list[str]:
    """Spell in Hand, way 1 (D-257): the attack that was held has landed and leaves its mark after all."""
    held = talents.with_act(sim.state, sim.rules.data, "release") if act == "release" else None
    known = skill_data(sim.state, sim.rules.data, skill.id) if skill is not None else None
    up = sim.state.fight.standing if sim.state.fight is not None else []
    foe = next((f for f in up if f.id == target), None)
    if held is None or not held.way(1) or known is None or foe is None:
        return []
    return effects.leave_marks(sim, foe, known)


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
    if held is None or act is None or act == "turn" or state.fight is None:
        return ""
    talents_on_talents.called(sim)
    if act == "medic":  # On top of another move, for a third as much (D-257).
        return adapted_talents.medic(sim, args, on_top=True) if args.move != adapted_talents.MOVE else ""
    name = held.label
    found: dict[str, Any] = {"talent": held.id, "name": name, "act": act}
    said = f"{name}."
    foe: Foe | None = None
    if act in AIMED:
        foe = next(f for f in state.fight.standing if f.id == aimed_at(args))
        found |= {"foe": foe.id, "foe_name": foe.name}
    if act in ("change", "cow") and foe is not None:
        chosen = next((i.id for i in data.combat.intents if talent_ways.said(state, held, i.id)), None)
        found["intent"] = (chosen or _other_intent(sim, foe)) if act == "change" else _guard_intent(data)
        label = next(i.label for i in data.combat.intents if i.id == found["intent"])
        said = (
            f"{name}: {foe.name} {'changes its mind' if act == 'change' else 'thinks better of it'}: {label}."
        )
    weakest = _is_weakest(state, args.target) if act == "settle" and held.way(1) else False
    sim.emit("talent_used", found)
    if weakest and not talent_ways.spent(state, held, 1):
        talent_ways.spend(sim, held, 1, "the weakest foe first, so it works once more")
    if act == "cow" and held.way(2) and foe is not None:
        said += _all_guard(sim, held, foe)
    if act == "flee" and held.way(2):
        sim.emit("own_changed", {"key": comeback.WAY, "to": state.fight.exchange})
    if act in new_talents.ACTS:
        return new_talents.called(sim, held, act)
    return adapted_talents.called(sim, held, act, args, foe) if act in adapted_talents.CALLS else said


def owes_answer(sim: Simulation, act: str | None, target: str | None) -> list[str]:
    """Open Hand, way 2 (D-257): the foe it settled answers one question truthfully before the day is over,
    kept as for one that was beaten and spared (`skill_growth.owing`)."""
    state, fight = sim.state, sim.state.fight
    held = talents.with_act(state, sim.rules.data, "settle")
    called = held is not None and (act == "settle" or held.in_fight(state).uses)  # It may give in later.
    foe = next((f for f in fight.foes if f.id == target), None) if fight is not None else None
    if (
        held is None
        or not called
        or not held.way(2)
        or foe is None
        or not foe.settled
        or talent_ways.spent(state, held, 2)
    ):
        return []
    talent_ways.spend(sim, held, 2)
    said = f"{foe.name} owes you one true answer before the day is over"
    sim.emit("foe_spared", {"foe": foe.id, "name": foe.name, "tag": f"{held.label}: {said}"})
    return [f"{held.label}: {foe.name} answers one question with the truth before the day is over."]


def _is_weakest(state: GameState, target: str | None) -> bool:
    """Whether no other foe standing began with less HP; a foe alone is the last one, not the weakest."""
    up = state.fight.standing if state.fight is not None else []
    foe = next((f for f in up if f.id == target), None)
    return foe is not None and len(up) > 1 and foe.max_hp == min(f.max_hp for f in up)


def _all_guard(sim: Simulation, held: Held, first: Foe) -> str:
    """Stare Down, way 2 (D-257): every weaker foe that sees it guards too. Returns the words."""
    data, fight = sim.rules.data, sim.state.fight
    assert fight is not None
    guard, words = _guard_intent(data), ""
    for foe in fight.reachable:
        if foe is not first and foe.max_hp < first.max_hp and foe.intent != guard:
            sim.emit(
                "foe_turns",
                {
                    "foe": foe.id,
                    "name": foe.name,
                    "intent": guard,
                    "tag": f"{held.label}: {foe.name} guards too",
                },
            )
            words += f" {foe.name} guards too."
    return words


def hits_instead(sim: Simulation, act: str | None, acting: Sequence[Foe]) -> tuple[Foe, Foe] | None:
    """Change of Mind, way 2 (D-257): the foe whose move was changed, and the other foe its attack hits."""
    held = talents.with_act(sim.state, sim.rules.data, "change") if act == "change" else None
    other = talent_ways.named(sim.state, held) if held is not None and held.way(2) else None
    used = next((p for t, p in reversed(sim.events) if t == "talent_used" and p["act"] == "change"), None)
    foe = next((f for f in acting if used is not None and f.id == used["foe"]), None)
    return (foe, other) if foe is not None and other is not None and other is not foe else None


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
    acts, half = effects.active(state, data, skill), talents.with_act(state, data, "swap")
    if skill.form in GUARDS:
        return effects.on_cast(sim, skill, outcome, acts, hitters, True)[0]
    foe = max(hitters or state.fight.reachable, key=lambda f: _shown_blow(data, f), default=None)
    if foe is None or not foe.hp:
        return []
    said = effects.tie_first(sim, foe, acts)
    if half is not None and half.way(1):  # Half of what the attack does (D-257).
        size = foe_hp.hit(state, data, sim.rolled) * data.combat.attack_hits[outcome.value]
        lost = foe_hp.cut(sim, foe, skill_growth.part(size, 50), source="talent", tag=half.label)
        said.append(f"{half.label}: {foe.name} loses {lost.damage} HP" + ("." if foe.hp else " and is down."))
        if not foe.hp:
            return said
    said += [
        apply_condition(sim, foe, c, hit_length(data, c)) or "" for c in hit_conditions(state, data, skill)
    ]
    return said + effects.on_hit(sim, foe, skill, acts, effects.facts(data, foe, state.fight))


def _shown_blow(data: GameData, foe: Foe) -> int:
    return next(i.damage_percent for i in data.combat.intents if i.id == foe.intent)


def turns_on(sim: Simulation, worst: Foe | None) -> Foe | None:
    """Spare Motion: the foe that takes the hit, the one with the worst blow or the one chosen (D-257)."""
    held = talents.with_act(sim.state, sim.rules.data, "turn")
    chosen = talent_ways.named(sim.state, held) if held is not None and held.way(1) else None
    return chosen if worst is not None and chosen is not None else worst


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


def jumps(sim: Simulation, ran_out: Collection[tuple[str, str]] = ()) -> list[tuple[Foe, str, str | None]]:
    """`jump`: for each foe that just fell with a Talent's condition on it, the next foe it goes to, and
    the skill that left it. Read before the exchange closes, while the fallen still carry it. `ran_out`:
    the conditions that ended this turn by themselves, by foe, for one that jumps then too (D-257)."""
    fight, found = sim.state.fight, []
    if fight is None:
        return []
    for held in working(sim.state, sim.rules.data, "jump"):
        condition = str(held.params["condition"])
        fallen = [f for f in fight.foes if not f.hp and not f.settled and f.conditions.get(condition, 0) > 0]
        if held.way(1):
            fallen += [f for f in fight.standing if (f.id, condition) in ran_out]
        free = [f for f in fight.reachable if not f.conditions.get(condition) and f not in fallen]
        chosen = talent_ways.named(sim.state, held) if held.way(2) else None
        if chosen is not None:
            free = [chosen, *(f for f in free if f is not chosen)]
        pairs = zip(fallen, free, strict=False)
        found += [(foe, condition, was.left_by.get(condition)) for was, foe in pairs]
    return found


def jump(sim: Simulation, found: list[tuple[Foe, str, str | None]]) -> None:
    """Put it on them once the exchange has closed, so it bites from the next one."""
    tags = _leap_tags(sim)
    for foe, condition, by in found:
        turns = hit_length(sim.rules.data, condition)
        turns += foe.conditions.get(condition, 0)  # Only a foe the player chose has it already (D-257).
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


def gives_wind(sim: Simulation) -> str:
    """Second Wind, way 1 (D-257): the companion makes the extra move, and the foes strike after this one."""
    fight, held = sim.state.fight, one(sim.state, sim.rules.data, "second_wind")
    if fight is None or not fight.free_move or fight.ally is None:
        return ""
    if held is None or not talent_ways.said(sim.state, held, "companion"):
        return ""
    sim.emit("wind_given", {"tag": f"{held.label}: {fight.ally.name} makes the extra move"})
    return f"{held.label}: {fight.ally.name} makes the extra move."


def catch_wind(sim: Simulation, damage: int) -> str:
    """`second_wind`: the first time a fight's blows leave the character below half HP, an extra move."""
    state, fight = sim.state, sim.state.fight
    held = one(state, sim.rules.data, "second_wind")
    if held is None or fight is None or fight.winded or state.downed:
        return ""
    ally = fight.ally if held.way(2) else None  # Theirs counts too, once a fight for both (D-257).
    theirs = ally is not None and ally.hits_left * 2 < companion.full_hits(sim.rules.data, ally)
    if not theirs and (not damage or state.hp * 2 >= state.max_hp):
        return ""
    name = held.label
    sim.emit("wind_caught", {"name": name})
    return f"{name}: the character's next move comes before the foes strike again."


WILD_NEXT = "wild_next"  # In `Fight.talent_marks`: the row that was looked at, from 1.


def look_wild(sim: Simulation, held: Held) -> None:
    """Loose Magic, way 2 (D-257): what the next clean spell will do besides, once a fight."""
    data, name = sim.rules.data, held.label
    if sim.state.fight is None or sim.state.downed:
        raise Rejected(f"{name} works in a fight")
    if talent_ways.spent(sim.state, held, 2):
        raise Rejected(f"{name} has shown it once in this fight")
    assert data.talents is not None
    drawn = sim.rng.roll("combat", len(data.talents.wild))
    talent_ways.spend(sim, held, 2)
    tag = f"{name}: with your next spell that works, {data.talents.wild[drawn - 1].text}"
    sim.emit("talent_marked", {"set": {WILD_NEXT: drawn}, "tag": tag})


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
    rows, seen = data.talents.wild, fight.talent_marks.get(WILD_NEXT)
    row = rows[(seen or sim.rng.roll("combat", len(rows))) - 1]
    if seen:
        sim.emit("talent_marked", {"set": {WILD_NEXT: 0}})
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
        case "hurt" if held.way(1) and not talent_ways.spent(state, held, 1):  # D-257.
            talent_ways.spend(sim, held, 1)
            size = math.ceil(state.max_hp * row.amount / 100)  # What the character would lose.
            lost = foe_hp.cut(sim, foe, size, source="talent").damage
            dropped = 0 if foe.hp else 1
            tail = f"It hits {foe.name} instead, for {lost} HP" + (
                ", and brings it down." if dropped else "."
            )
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
