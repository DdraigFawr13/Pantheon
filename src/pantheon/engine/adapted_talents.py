"""The Talents of MF7.S5 (D-216; docs/specs/pathfinder.md): some work outside fights, by a tool that only
their holder is offered, and the others in them.

What a Talent keeps for good is in `GameState.skill_notes` under its kind, and for a fight in
`Fight.talent_marks` or on the foe (`Foe.own`). Their rows are in `world/data/adapted/s5.yaml`, and the
numbers are the Talent's params. `combat`, `tools`, `talent_moves` and `companion` call these where the
moment comes.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import (
    affinity,
    foe_hp,
    jobs,
    limits,
    mix_talents,
    talent_draw,
    talent_limits,
    talent_ways,
    talents,
    talents_on_talents,
    trust,
)
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN, WEAK, apply_condition
from pantheon.engine.state import Foe, GameState, Npc
from pantheon.engine.talents_held import Held, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import known_skills
from pantheon.world.schemas import HOLDABLE, GameData, Skill

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

INSULT, PUSH, WEAKEN, PET, MEDIC = "insult", "push", "weaken", "pet", "medic"  # `talents.CALLED`.
CALLS = (INSULT, PUSH, WEAKEN, PET, mix_talents.SPARK)
MOVE = "talent"  # The `fight_move` that is a Talent and nothing else.
# The tools only a holder is offered, and the Talent each belongs to (`legend_people.shut_tools`).
TOOLS = {
    "record_half_truth": "half_right",
    "win_the_room": "win_the_room",
    "call_contact": "knows_someone",
    "send_animal": "small_companion",
}
CURSES = {"limp": "Limp", "pale": "Pale eyes", "loud": "Loud blood"}
_KNOWING = ("perception", "lore", "streetwise")  # Everyday skills whose rolls find something out.
_FINDING = ("find", "scout", "speak")  # And the purposes of a cast that do.
_TRUTHS_SHOWN = 5
_INSULTED, _NEXT = "insulted", "next_roll"  # On the foe: the turn it was insulted in. On the fight: a roll.
ALLY_NEXT = "ally_roll"  # The companion's next roll, seen too (D-257).
_DIGIT = re.compile(r"\d")


def _note(state: GameState, data: GameData, kind: str, key: str) -> Any:
    """What this Talent keeps for good, while it is held."""
    return state.skill_notes.get(kind, {}).get(key) if one(state, data, kind) is not None else None


def _plain(words: str, what: str) -> str:
    told = " ".join(words.split()).rstrip(".")
    if not told:
        raise Rejected(f"say {what}")
    if _DIGIT.search(told):
        raise Rejected(f"no digits in {what}; write them in words")
    return told


def _outside(state: GameState, data: GameData, kind: str) -> Held:
    """The Talent, or Rejected: it is not held, it was used too lately, or this is no time for it."""
    held = talents.ready(state, data, kind)
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")
    return held


# Half Right -------------------------------------------------------------------------------------------------


def half_right(sim: Simulation, outcome: Outcome, category: str | None, move: str | None, finds: bool) -> str:
    """A roll to know or find something out has failed: the engine settles which of two things told is the
    true one. Returns what the narrator must do, or nothing."""
    held = one(sim.state, sim.rules.data, "half_right")
    if outcome is not Outcome.FAILURE or sim.state.fight is not None or held is None:
        return ""
    if not (finds or category in _KNOWING or move in _FINDING):
        return ""
    first = sim.rng.roll("world", 2) == 1
    sim.emit("half_right_due", {"true_first": first, "name": held.label})
    return _half_words(first)


def _half_words(first: bool) -> str:
    one, two = ("true", "false") if first else ("false", "true")
    return (
        f"The roll failed, but the character still learns two things about it: tell the first so that it is "
        f"{one} and the second so that it is {two}, each as likely as the other, and never say or hint which "
        "is which. Then record_half_truth with both, in that order."
    )


def record_half_truth(sim: Simulation, first: str, second: str) -> dict[str, Any]:
    state = sim.state
    if state.half_due is None:
        raise Rejected("no failed roll to know or find something out is waiting for its two answers")
    first, second = _plain(first, "the first thing"), _plain(second, "the second thing")
    if first.casefold() == second.casefold():
        raise Rejected("the two things must differ: one is true and one is false")
    told = {"first": first, "second": second, "name": talents.name_of(state, sim.rules.data, "half_right")}
    sim.emit("half_truth_told", {**told, "true_first": state.half_due})
    return {"recorded": 2}


# Win the Room -----------------------------------------------------------------------------------------------


def _persuaded(sim: Simulation) -> tuple[bool, str | None]:
    """Whether someone was persuaded this turn, and who, if the engine knows."""
    casting: str | None = None
    found: tuple[bool, str | None] = (False, None)
    for type_, p in sim.events:
        if type_ == "skill_spent":
            casting = p.get("npc") if p.get("purpose") == "persuade" else None
        elif type_ == "gift_used" and p.get("npc"):
            found = (True, p["npc"])
        elif type_ == "check_resolved":
            who = casting or sim.asked.get(p["check_id"])
            talk = who is not None or p.get("category") == "persuasion"
            if talk and sim.checks.get(p["check_id"]) in CLEAN:
                found = (True, who)
            casting = None
    return found


def win_the_room(sim: Simulation, listeners: Sequence[str]) -> dict[str, Any]:
    """Whoever listened takes it as the one who was persuaded did: they agree, and warm if that one warmed."""
    state, data = sim.state, sim.rules.data
    held = _outside(state, data, "win_room")
    done, who = _persuaded(sim)
    if not done:
        raise Rejected("it follows a check that persuaded someone this turn")
    people: list[Npc] = []
    for wanted in listeners:
        person = trust.known(state, wanted)
        if person.id != who and person not in people:
            people.append(person)
    if not people:
        raise Rejected("name the known people who were listening, besides the one who was persuaded")
    warmed = any(t == "disposition_changed" and p.get("id") == who for t, p in sim.events)
    sim.emit("room_won", {"name": held.label, "people": [p.name for p in people]})
    talent_limits.spend(sim, held)
    turns = []
    for person in people if warmed else ():
        try:
            trust.check_persuade(state, person)
        except Rejected:
            continue  # As warm as words can make them, or warmed once today.
        turns.append(f"{person.name} turns {trust.persuade(sim, person)}.")
    agree = f"{_and([p.name for p in people])} {'takes' if len(people) == 1 else 'take'} it the same way."
    return {"summary": " ".join([agree, *turns])}


def _and(words: Sequence[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" and {words[-1]}"


# Knows Someone ----------------------------------------------------------------------------------------------


def contact_held(sim: Simulation) -> Held:
    """Refuse a contact that cannot be called on now. Returns the Talent."""
    held = _outside(sim.state, sim.rules.data, "knows_someone")
    if jobs.town_of(sim.state, sim.rules.data) is None:
        raise Rejected(f"{held.label} works in a town")
    return held


def call_contact(sim: Simulation, npc: str, gives: str, what: str) -> dict[str, Any]:
    """Someone the character knows here does one thing for them. `tools` introduces them if they are new."""
    held = contact_held(sim)
    person, what = trust.known(sim.state, npc), _plain(what, "what they do")
    sim.emit("contact_called", {"name": held.label, "npc": person.name, "gives": gives, "what": what})
    talent_limits.spend(sim, held)
    return {"npc": person.name, "gives": gives, "summary": f"{person.name} does it with no roll: {what}."}


# Small Companion --------------------------------------------------------------------------------------------


def animal_skill(state: GameState, data: GameData) -> str | None:
    """The skill the animal holds, if the character still has it."""
    skill = _note(state, data, "small_companion", "skill")
    return skill if skill in state.skills else None


def animal_skills(data: GameData, skills: Sequence[Skill]) -> list[str]:
    """Which of these it could hold: Common ones for a fight, of the forms a spell can be stored in."""
    return [
        s.id for s in skills if s.rarity == "common" and s.form in HOLDABLE and talent_draw.in_fights(data, s)
    ]


def _animal_options(state: GameState, data: GameData) -> dict[str, str]:
    rows = known_skills(state, data)
    mine = [rows[s] for s in state.skills if s in rows]
    return {i: rows[i].name for i in animal_skills(data, mine)}


def send_animal(sim: Simulation, errand: str, where: str, what: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    held = _outside(state, data, "small_companion")
    where = _plain(where, "where it goes")
    what = _plain(what, "the message" if errand == "message" else "what it saw")
    sim.emit("animal_sent", {"name": held.label, "errand": errand, "where": where, "what": what})
    talent_limits.spend(sim, held)
    return {"summary": f"It goes unseen and comes back safe. {where}: {what}."}


# A Useful Curse ---------------------------------------------------------------------------------------------


def curse(state: GameState, data: GameData) -> str | None:
    flaw = _note(state, data, "useful_curse", "curse")
    return str(flaw) if flaw else None


def gives(state: GameState, data: GameData, flaw: str) -> bool:
    """Whether the character has what comes with this flaw: the one chosen, or a second one whose gift alone
    they have (D-257)."""
    if talent_ways.grew(state, data, "useful_curse", 2) is not None:
        return flaw in (curse(state, data), _note(state, data, "useful_curse", "second"))
    return flaw == curse(state, data)


def flee_bonus(state: GameState, data: GameData, move: str | None) -> list[tuple[str, int]]:
    held = one(state, data, "useful_curse")
    if held is None or move != "flee" or curse(state, data) != "limp":
        return []
    return [(CURSES["limp"], -int(held.params["flee"]))]


def check_sneak(state: GameState, data: GameData, category: str | None = "stealth") -> None:
    if category == "stealth" and curse(state, data) == "loud":
        raise Rejected(f"{CURSES['loud']}: the character can't sneak or strike unseen")


# The player's own command: `session talent <what>` ----------------------------------------------------------


def command(sim: Simulation, what: str) -> None:
    """Know the Outcome looks at the next roll, A Useful Curse is chosen, Small Companion is given a skill."""
    state, data, wanted = sim.state, sim.rules.data, what.strip().lower()
    if (builds := talents_on_talents.takes(state, data, wanted)) is not None:
        talents_on_talents.command(sim, builds, wanted)
        return
    held = _commanded(state, data, wanted)
    if held is None:
        raise Rejected("the character's Talent asks for no such choice")
    kind, name = held.kind, held.label
    if kind in _CHOICES:
        _CHOICES[kind](sim, held, wanted)
    elif kind == "know_outcome":
        if wanted == "swap" and held.way(2):
            _swap_rolls(sim, held)
            return
        if wanted != "look":
            raise Rejected("say look, to see the next roll" + ", or swap" * held.way(2))
        _look(sim, held)
    elif kind == "useful_curse":
        if (flaw := curse(state, data)) is not None and held.way(2):
            _second_flaw(sim, held, flaw, wanted)
            return
        if flaw is not None:
            raise Rejected(f"{CURSES[flaw]} was chosen, and it is for good")
        if wanted not in CURSES:
            raise Rejected(f"choose one of: {', '.join(CURSES)}")
        if state.fight is not None:
            raise Rejected("a flaw is chosen outside a fight")
        _keep(sim, kind, {"curse": wanted}, f"{name}: {CURSES[wanted]}, for good")
    else:
        if state.fight is not None:
            raise Rejected("the animal is given a skill outside a fight")
        options = _animal_options(state, data)
        wanted = next((i for i, n in options.items() if wanted in (i, n.lower())), wanted)
        if wanted not in options:
            raise Rejected(f"it can hold one of: {', '.join(options) or 'none of the skills on the sheet'}")
        _keep(sim, kind, {"skill": wanted}, f"{name}: it holds {options[wanted]}")


def _commanded(state: GameState, data: GameData, wanted: str) -> Held | None:
    """Which Talent the player's words are for: the only one that takes any, or the one they fit."""
    able = {t.kind: t for t in working(state, data, "know_outcome", "useful_curse", "small_companion")}
    able |= {t.kind: t for t in working(state, data, *_CHOICES) if _asks(t)}
    if len(able) > 1:
        kind = "know_outcome" if wanted in ("look", "swap") else "useful_curse" if wanted in CURSES else ""
        kind = "wild" if wanted == "magic" else kind
        kind = "magic_weapon" if wanted.startswith("weapon ") else kind  # With another that takes one too.
        if not kind and (named := _affinities(state, data, wanted)):
            row = ("two_rivers",) if len(named) > 1 else ("moving_spark", "own_start", "magic_weapon")
            kind = next((k for k in row if k in able), "")
        return able.get(kind) or able.get("small_companion") or next(iter(able.values()))
    return next(iter(able.values()), None)


def _asks(held: Held) -> bool:
    way = _CHOICE_WAY[held.kind]
    return not way or held.way(way)


def _affinities(state: GameState, data: GameData, wanted: str) -> list[str]:
    """The awake affinities these words name, in the order they were said."""
    names = {n: a for a in affinity.awake(state) for n in (a, data.affinities.label(a).lower())}
    found = [names[w] for w in re.split(r"[^\w]+", wanted) if w in names]
    return list(dict.fromkeys(found))


def _quiet(state: GameState, name: str) -> None:
    if state.fight is not None:
        raise Rejected(f"{name} is set outside a fight")


def _pick_pair(sim: Simulation, held: Held, wanted: str) -> None:
    """Two Rivers, way 1 (D-257): which two affinities count as each other, once between full rests."""
    state, data = sim.state, sim.rules.data
    _quiet(state, held.label)
    pair = _affinities(state, data, wanted)
    if len(pair) != 2:
        raise Rejected(f"name two of the character's own affinities: {', '.join(affinity.awake(state))}")
    if state.skill_notes.get(held.kind, {}).get("chosen"):
        raise Rejected(f"{held.label} has been set since the last full rest")
    said = " and ".join(data.affinities.label(a) for a in pair)
    kept = {"one": pair[0], "two": pair[1], "chosen": 1}
    sim.emit("skill_noted", {"skill": held.kind, "set": kept, "tag": f"{held.label}: {said}"})


def _pick_start(sim: Simulation, held: Held, wanted: str) -> None:
    """Head Start, way 2 (D-257): which affinity's own thing starts a step in."""
    from pantheon.engine import own_talents  # It imports the affinities' own rules.

    state, data = sim.state, sim.rules.data
    _quiet(state, held.label)
    able = own_talents.startable(state, data)
    found = next((a for a in _affinities(state, data, wanted) if a in able), None)
    if found is None:
        raise Rejected(f"name one of: {', '.join(able) or 'none has a step to start with'}")
    _keep(sim, held.kind, {"at": found}, f"{held.label}: {data.affinities.label(found)} starts a step in")


def _place_spark(sim: Simulation, held: Held, wanted: str) -> None:
    """Moving Spark, way 1 (D-257): where the spark sits, between fights."""
    state, data = sim.state, sim.rules.data
    _quiet(state, held.label)
    found = next(iter(_affinities(state, data, wanted)), None)
    if found is None:
        raise Rejected(f"name one of the character's own affinities: {', '.join(affinity.awake(state))}")
    _keep(sim, held.kind, {"at": found}, f"{held.label}: the spark is in {data.affinities.label(found)} now")


def _set_weapon(sim: Simulation, held: Held, wanted: str) -> None:
    """Magic Weapon, way 1 (D-257): what plain attacks count as, once between full rests."""
    state, data = sim.state, sim.rules.data
    _quiet(state, held.label)
    found = next(iter(_affinities(state, data, wanted.removeprefix("weapon "))), None)
    if found is None:
        raise Rejected(f"name one of the character's own affinities: {', '.join(affinity.awake(state))}")
    if state.skill_notes.get(held.kind, {}).get("chosen"):
        raise Rejected(f"{held.label} has been set since the last full rest")
    said = f"{held.label}: plain attacks are {data.affinities.label(found)} now"
    sim.emit("skill_noted", {"skill": held.kind, "set": {"at": found, "chosen": 1}, "tag": said})


def _look_wild(sim: Simulation, held: Held, wanted: str) -> None:
    from pantheon.engine import talent_moves  # It imports this module.

    if wanted != "magic":
        raise Rejected("say magic, to see what the next spell does besides")
    talent_moves.look_wild(sim, held)


# Talents that ask for a choice between turns once they have grown in one way: that way, and the choice.
_CHOICE_WAY = {
    "magic_weapon": 1,
    "borrowed_talent": 0,
    "two_rivers": 1,
    "own_start": 2,
    "moving_spark": 1,
    "wild": 2,
}
_CHOICES: dict[str, Callable[[Simulation, Held, str], None]] = {
    "two_rivers": _pick_pair,
    "own_start": _pick_start,
    "moving_spark": _place_spark,
    "wild": _look_wild,
    "magic_weapon": _set_weapon,
    "borrowed_talent": talents_on_talents.borrow,
}


def _second_flaw(sim: Simulation, held: Held, first: str, wanted: str) -> None:
    """A Useful Curse, way 2 (D-257): what comes with a second flaw, without the flaw."""
    state, name = sim.state, held.label
    if (second := state.skill_notes.get(held.kind, {}).get("second")) is not None:
        raise Rejected(f"what comes with {CURSES[str(second)]} was chosen, and it is for good")
    left = [flaw for flaw in CURSES if flaw != first]
    if wanted not in left:
        raise Rejected(f"choose one of: {', '.join(left)}")
    _quiet(state, name)
    _keep(sim, held.kind, {"second": wanted}, f"{name}: what comes with {CURSES[wanted]}, without the flaw")


def _keep(sim: Simulation, kind: str, what: dict[str, str], tag: str) -> None:
    sim.emit("skill_noted", {"skill": kind, "set": what, "tag": tag})


# Know the Outcome -------------------------------------------------------------------------------------------


def _look(sim: Simulation, held: Held) -> None:
    name, fight = held.label, sim.state.fight
    if fight is None or sim.state.downed:
        raise Rejected(f"{name} works in a fight")
    if not talents.fight_left(sim.state, held, sim.rules.data):
        raise Rejected(f"{name} is spent for this fight")
    sim.emit("talent_used", {"talent": held.id, "name": name, "act": "look"})
    talents_on_talents.called(sim)
    see_roll(sim, name)
    ally = fight.ally
    if held.way(2) and ally is not None and ally.hits_left:  # D-257.
        roll = sim.rng.roll("companion", 100)
        tag = f"{name}: with {ally.name}'s next roll, {worth(roll)}"
        sim.emit("talent_marked", {"set": {ALLY_NEXT: roll}, "tag": tag})


def _swap_rolls(sim: Simulation, held: Held) -> None:
    """Know the Outcome, way 2 (D-257): the character's next roll and the companion's change places."""
    fight = sim.state.fight
    mine, theirs = next_roll(sim.state), fight.talent_marks.get(ALLY_NEXT) if fight is not None else None
    if not mine or not theirs:
        raise Rejected("both rolls must have been seen, and neither used yet")
    tag = f"{held.label}: the rolls change places. With yours, {worth(theirs)}"
    sim.emit("talent_marked", {"set": {_NEXT: theirs, ALLY_NEXT: mine}, "tag": tag})


def see_roll(sim: Simulation, name: str) -> None:
    """The next roll of the fight is made now, and the player is told what it is good for."""
    roll = sim.rng.roll("checks", 100)
    sim.emit("talent_marked", {"set": {_NEXT: roll}, "tag": f"{name}: with your next roll, {worth(roll)}"})


def worth(roll: int) -> str:
    """What a roll is good for, in the words of the odds and never the number (D-080 (18))."""
    from pantheon.engine import legend_rolls  # It imports the skills' rules.

    return "almost everything fails" if roll > 95 else legend_rolls.worth(roll)


def next_roll(state: GameState) -> int | None:
    """The roll that was looked at and not yet used."""
    return state.fight.talent_marks.get(_NEXT) if state.fight is not None else None


def roll_used(sim: Simulation) -> None:
    sim.emit("talent_marked", {"set": {_NEXT: 0}})


# Called on with a move --------------------------------------------------------------------------------------


def weakens(state: GameState, data: GameData, args: FightMove) -> str:
    """Make a Weakness: the affinity named, or the only one awake."""
    awake: list[str] = [a for a, n in state.affinities.items() if n]
    if affinity.on(state):
        awake = list(affinity.awake(state))
    wanted = (args.talent_affinity or "").strip().lower()
    if not wanted and len(awake) == 1:
        return awake[0]
    found = next((a for a in awake if wanted in (a, data.affinities.label(a).lower())), "")
    if found not in awake:
        raise Rejected(f"talent_affinity must be one of the character's own: {', '.join(awake)}")
    return found


def check_call(state: GameState, data: GameData, args: FightMove, held: Held, skill: Skill | None) -> None:
    """Refuse a call on one of these that cannot be, from state alone (GAME-02)."""
    name, act = held.label, talents.act_of(held)
    if args.talent_affinity is not None and act not in (WEAKEN, mix_talents.SPARK):
        raise Rejected("talent_affinity is for a Talent that names an affinity")
    if act == PUSH and (skill is None or not (state.cooldowns.get(skill.id) or held.way(2))):
        raise Rejected(f"{name} is for a skill that is still waiting")
    if act == WEAKEN:
        weakens(state, data, args)
    if act == mix_talents.SPARK:
        mix_talents.check_spark(state, data, args, name, skill)
    if act == PET:
        carried = animal_skill(state, data)
        if carried is None:
            raise Rejected(f"the animal holds no skill yet: {_CHOOSE}")
        if (args.skill or "").lower() != carried:
            raise Rejected(f"the animal holds {carried}; name it as the skill")
        if args.weave:
            raise Rejected(f"{name} takes no weave")
    if act == MEDIC:
        _heals_whom(state, data, args)


_CHOOSE = "the player picks with `session talent <skill>`, outside a fight"


def called(sim: Simulation, held: Held, act: str, args: FightMove, foe: Foe | None) -> str:
    """What the call does as the move begins, after `talent_used`. Returns the words."""
    state, data, name = sim.state, sim.rules.data, held.label
    assert state.fight is not None
    if act == INSULT and foe is not None and any(held.way(n) for n in (1, 2)):
        return _insults(sim, held, foe)
    if act == INSULT and foe is not None:
        _on_foe(sim, foe, _INSULTED, state.fight.exchange, f"{name}: {foe.name} comes for you next turn")
        return f"{name}: next turn {foe.name} can't guard and attacks only the character."
    if act == WEAKEN and foe is not None:
        weak = weakens(state, data, args)
        label = data.affinities.label(weak)
        _on_foe(sim, foe, WEAK + weak, 1, f"{name}: {foe.name} is weak to {label}")
        for other in talent_ways.stays_weak(sim, held, foe, weak):
            _on_foe(sim, other, WEAK + weak, 1, f"{name}: {other.name} is weak to {label}")
        if held.way(1):
            return f"{name}: {foe.name} and all of its kind are weak to {label} until your next full rest."
        return f"{name}: {foe.name} is weak to {label} for this fight."
    if act == mix_talents.SPARK:
        return mix_talents.move_spark(sim, args, name)
    if act == PUSH:
        skill = known_skills(state, data)[str(args.skill).lower()]
        if sim.rng.roll("combat", int(held.params["one_in"])) > 1:
            return f"{name}: {skill.name} works again at once."
        limits.burn(sim, skill, f"{name}: {skill.name} burns out until your next full rest")
        return f"{name}: {skill.name} works again at once, then burns out until the next full rest."
    return f"{name}."


def _insults(sim: Simulation, held: Held, foe: Foe) -> str:
    """Cutting Words once it has grown (D-257): every foe hears it, or the one it is for drops its plan."""
    state, data, name = sim.state, sim.rules.data, held.label
    assert state.fight is not None
    heard = state.fight.reachable if held.way(1) else [foe]
    for one_foe in heard:
        said = f"{name}: {one_foe.name} comes for you next turn"
        _on_foe(sim, one_foe, _INSULTED, state.fight.exchange, said)
    words = f"{name}: next turn {_and([f.name for f in heard])} can't guard and "
    words += f"{'attacks' if len(heard) == 1 else 'attack'} only the character."
    blows = sorted((i for i in data.combat.intents if i.damage_percent), key=lambda i: i.damage_percent)
    plain = next(i for i in blows if i.id != "heavy" and not i.guards)
    if held.way(2):
        for angry in [f for f in heard if f.intent == "heavy"]:
            tag = f"{name}: {angry.name} drops its heavy attack for a plain one"
            what = {"foe": angry.id, "name": angry.name, "intent": plain.id, "tag": tag}
            sim.emit("foe_turns", what)
            words += f" {angry.name} drops its heavy attack for a plain one."
    return words


def _on_foe(sim: Simulation, foe: Foe, key: str, to: int, tag: str) -> None:
    sim.emit("own_changed", {"key": key, "to": to, "foe": foe.id, "tag": tag})


def goads(state: GameState, foe: Foe) -> bool:
    """Cutting Words: whether the next move this foe picks must be an attack on the character."""
    return state.fight is not None and foe.own.get(_INSULTED) == state.fight.exchange


def goaded(state: GameState, foe: Foe) -> bool:
    """Whether the move it makes now is that attack, so it goes for nobody else."""
    return state.fight is not None and foe.own.get(_INSULTED) == state.fight.exchange - 1


def second_target_left(state: GameState, data: GameData) -> Held | None:
    """The Talent by which a missed attack skill would hit another foe now."""
    held = one(state, data, "second_target")
    return held if held is not None and talents.fight_left(state, held) else None


def second_target(sim: Simulation, target: str | None, skill: Skill | None) -> tuple[list[str], int]:
    """Second Target: an attack skill failed, so it does a hit to another foe, one that is not guarding.
    With nobody to hit, the use is kept. Returns (the words, how many fell)."""
    from pantheon.engine import combat  # It imports this module.

    state, data = sim.state, sim.rules.data
    held = second_target_left(state, data)
    if skill is None or state.fight is None or held is None:
        return [], 0
    others = [f for f in state.fight.others(target, sim.also) if not combat.guards(data, f)]
    if not others:
        return [], 0
    foe, name = others[0], held.label
    said = {"talent": held.id, "name": name, "act": "second", "foe": foe.id, "foe_name": foe.name}
    sim.emit("talent_used", said)
    words = [combat.plain_hit(sim, foe, name)]
    if held.way(1) and foe.hp:  # The skill's mark as well (D-257).
        from pantheon.engine import effects  # It imports this one's callers.

        words += effects.leave_marks(sim, foe, skill)
    return words, int(not foe.hp)


def ally_missed(sim: Simulation, target: Foe, hit: int) -> None:
    """Second Target, way 2 (D-257): the companion missed, so another foe takes their hit."""
    from pantheon.engine import combat

    state, data = sim.state, sim.rules.data
    held = second_target_left(state, data)
    if state.fight is None or held is None or not held.way(2) or state.fight.ally is None:
        return
    foe = next((f for f in state.fight.others(target.id) if not combat.guards(data, f)), None)
    if foe is not None:
        said = {"talent": held.id, "name": held.label, "act": "second", "foe": foe.id, "foe_name": foe.name}
        sim.emit("talent_used", said)
        foe_hp.land(sim, foe, 1, hit, source="companion", tag=state.fight.ally.name)


# Battle Medic -----------------------------------------------------------------------------------------------


def _heals_whom(state: GameState, data: GameData, args: FightMove) -> str:
    """`self`, or `companion` when the move names them; Rejected if there is nothing to heal."""
    from pantheon.engine import companion  # It imports this module.

    assert state.fight is not None
    ally = state.fight.ally
    whom = (args.talent_target or "self").strip().casefold()
    if whom in ("self", "me"):
        held = one(state, data, "battle_medic")
        eases = held is not None and held.way(2) and (state.exhausted or state.strains)
        if state.mendable <= 0 and not eases:
            raise Rejected("HP is full; there is nothing to heal")
        return "self"
    if ally is None or whom not in ("companion", ally.name.casefold()):
        raise Rejected("talent_target is self, or companion while one is in the fight")
    if ally.hits_left >= companion.full_hits(data, ally):
        raise Rejected(f"{ally.name} is not hurt")
    return "companion"


def _ends_strain(sim: Simulation, held: Held) -> str:
    """Battle Medic, way 2 (D-257): it also ends what a spell that went wrong left behind."""
    state, ended = sim.state, []
    stats = [("exhaustion", None)] if state.exhausted else []
    for what, stat in [*stats, *((f"{s} strain", s) for s in sorted(state.strains))]:
        tag = f"{held.label}: the {what} ends"
        sim.emit(
            "backlash_cleansed", {"effect": MEDIC, "skill": MEDIC, "tag": tag, "ended": what, "stat": stat}
        )
        ended.append(what)
    return f" It ends the {_and(ended)}." if ended else ""


def medic(sim: Simulation, args: FightMove, on_top: bool = False) -> str:
    """The whole move is healing: no roll and no cost. `on_top`: it goes with another move, for a third
    (D-257). Returns the words."""
    from pantheon.engine import companion

    state, data = sim.state, sim.rules.data
    held = one(state, data, "battle_medic")
    assert state.fight is not None and held is not None
    whom, name, share = _heals_whom(state, data, args), held.label, int(held.params["percent"])
    share = math.ceil(share / 3) if on_top else share
    sim.emit("talent_used", {"talent": held.id, "name": name, "act": MEDIC})
    if whom == "self":
        size = min(math.ceil(state.max_hp * share / 100), state.mendable)
        sim.emit("effect_applied", {"kind": "heal", "amount": size, "source": "talent", "reason": name})
        eased = _ends_strain(sim, held) if held.way(2) else ""
        return f"{name}: the character heals {size} HP.{eased}"
    ally = state.fight.ally
    assert ally is not None
    full = companion.full_hits(data, ally)  # They count in hits, and get at least one back.
    hits = min(math.ceil(full * share / 100), full - ally.hits_left)
    words = f"{ally.name} gets back {hits} hit{'' if hits == 1 else 's'}"
    part = {"skill": MEDIC, "by": name, "name": ally.name, "part": "mend", "hits": hits, "words": words}
    sim.emit("ally_part", part)
    return f"{name}: {words}."


# A fight's start, and the blows -----------------------------------------------------------------------------


def started(sim: Simulation) -> None:
    """Loud Blood: every foe starts the fight frightened."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, "useful_curse")
    if held is not None and gives(state, data, "loud") and state.fight is not None:
        for foe in state.fight.standing:
            apply_condition(sim, foe, "frightened", int(held.params["turns"]))


def distrusts(state: GameState, data: GameData, foe: Foe, percent: int) -> int:
    """Distrust Magic: the blow of a foe with an affinity does less."""
    return talents.part_less(state, data, percent) if foe.affinity else percent


def foe_notes(state: GameState, data: GameData, foe: Foe) -> list[str]:
    """What these Talents did to a foe, for the fight panel."""
    made = [data.affinities.label(k.removeprefix(WEAK)) for k in foe.own if k.startswith(WEAK)]
    found = [f"Weak to {_and(made)}"] if made else []
    return [*found, "It attacks only you"] if goaded(state, foe) else found


# What the narrator reads, and the sheet ---------------------------------------------------------------------


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material for these Talents."""
    found = _half_lines(state)
    for held in working(state, data):
        found += _ready_lines(state, data, held)
    return found


def _ready_lines(state: GameState, data: GameData, held: Held) -> list[str]:
    name = held.label
    if held.kind == "useful_curse":
        if (flaw := curse(state, data)) is not None:
            second = _note(state, data, "useful_curse", "second") if held.way(2) else None
            if held.way(2) and second is None and state.fight is None:
                ask = "the player may choose what comes with a second flaw (`session talent <flaw>`)"
                return [f"{name}: {_FLAWS[flaw]} Also, {ask}."]
            return [f"{name}: {_FLAWS[flaw]}{_GIFTS[str(second)] if second else ''}"]
        if state.fight is not None:
            return []
        return [f"{name}: the player has yet to choose a flaw (`session talent limp`, `pale` or `loud`)."]
    if state.fight is not None or talent_limits.refusal(state, held) is not None:
        return []
    match held.kind:
        case "win_room":
            return [
                f"{name} is ready: when the player calls on it as a check persuades someone, every known "
                "person who was listening takes it the same way. Record it with win_the_room."
            ]
        case "knows_someone" if jobs.town_of(state, data) is not None:
            return [
                f"{name} is ready: when the player calls on it, they know someone in this town. The "
                "player says who that is and how they met; ask if they did not. The person gets them one "
                "meeting, one piece of news or one hiding place, with no roll. Record it with "
                "call_contact."
            ]
        case "small_companion":
            return [
                f"{name} is ready: the character's small animal can carry one message or look at one place "
                "today, when the player sends it. It is not seen and needs no roll. Record it with "
                "send_animal."
            ]
    return []


_FLAWS = {
    "limp": "the character limps. The ground never knocks them over, trips them or holds them, whatever it "
    "is (ice, mud, a trapdoor, a snare): no roll and no harm from it.",
    "pale": "the character has pale eyes. They can't read anything in daylight. In the dark nothing hides "
    "from them: they see all of it with no roll.",
    "loud": "the character has loud blood. They can never sneak, hide or strike unseen.",
}


_GIFTS = {  # What comes with a second flaw, without the flaw (D-257).
    "limp": " Also, the ground never knocks them over, trips them or holds them.",
    "pale": " Also, in the dark nothing hides from them: they see all of it with no roll.",
    "loud": " Also, their foes start every fight frightened, though they can sneak as well as anyone.",
}


def _half_lines(state: GameState) -> list[str]:
    found = [_half_words(state.half_due)] if state.half_due is not None else []
    if state.half_truths:
        found.append(
            "Told to the character, one true and one false. Keep to it, and never say or hint which is which "
            "until the story itself shows it:"
        )
        found += [f"- True: {t.true}. False: {t.false}." for t in state.half_truths[-_TRUTHS_SHOWN:]]
    return found


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent holds at this moment, after its rule on the sheet, with a space in front."""
    kind = held.kind
    if kind == "useful_curse":
        flaw = curse(state, data)
        second = _note(state, data, kind, "second") if held.way(2) else None
        also = f" What comes with {CURSES[str(second)]} is yours too." if second else ""
        return f" Yours: {CURSES[flaw]}.{also}" if flaw else " Not chosen yet: limp, pale or loud."
    if kind == "small_companion":
        skill = animal_skill(state, data)
        holds = f" It holds {known_skills(state, data)[skill].name}." if skill else " It holds no skill yet."
        return holds + talent_limits.now(state, held).replace(" Ready", " Its errand is ready")
    if kind == "know_outcome" and (roll := next_roll(state)):
        return f" Your next roll: {worth(roll)}."
    return ""
