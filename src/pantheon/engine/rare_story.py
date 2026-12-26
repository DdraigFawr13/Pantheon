"""The rare skills about people and the world (docs/specs/rare-abilities.md, MF4.S4, D-208).

Each handler checks everything first and then records what it did as one `wonder_` event with the line the
player reads (`tag`); `engine/rare_story_state.py` holds what stays in the save. Those that change what people
know, who is alive or who hunts the character are state here, so the narrator only tells them. `lines` is what
the narrator reads, `rows` what the player sees, and `settle` ends what time or people have ended.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from typing import Any

from pantheon.engine import grudges, rare, travel, trust
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.rare import Handler, RareUse
from pantheon.engine.rare_story_state import (
    PREFIX,
    Beaten,
    Brew,
    Castle,
    Errand,
    Giant,
    Ice,
    Lie,
    Mask,
    in_ice,
)
from pantheon.engine.state import Body, GameState, Hook, Npc, disposition_of
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, RareSkill

DAY = 1440
HALF_DAY = DAY // 2
ERRAND_MINUTES = 360
RIDE_MINUTES = 60
NO_SHADOW = -10
KIN_HURT_DAYS = 3
WOUND_DAYS = 3
MIRACLE_HITS = 1  # What a god's blow does to one foe.
MIRACLE_MEND = 33  # Percent of the most HP a god gives back in a fight; outside one, all of it.
# What a foe let out of its bottle is worth: the blows it takes, and how many exchanges lie between its own.
BOTTLED = {"minion": (1, 3), "standard": (1, 2), "elite": (1, 2)}
BOTTLE = "bottle"  # The `effect` of the body it stands as.
POISONS = {  # What Perfect Poison may do, and what the narrator is told of it at its hour.
    "sleep": "whoever took it sleeps for a night and can't be woken before",
    "sickness": "whoever took it is badly sick for three days",
    "death": "whoever took it dies",
}
POISON_HOURS = 144  # The furthest its hour may be: the next one can be made a day later.
TASKS = {"follow": "following", "listen": "listening to", "fetch": "bringing back"}
MIRACLES = ("mend", "cure", "shelter", "strike", "sign")
ME = ("me", "myself", "self", "you", "yourself", "the character")
_DIGIT = re.compile(r"\d")
_WHERE = 80  # Letters that may say where the castle stands.
_DEATH_KINDS = ("dies",)


def tell(sim: Simulation, event: str, tag: str, /, **more: Any) -> None:
    sim.emit(PREFIX + event, {**more, "tag": tag})


def _quiet(state: GameState) -> None:
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")


def _words(text: str, what: str) -> str:
    told = " ".join(text.split()).rstrip(".")
    if not told:
        raise Rejected(f"say {what}")
    if _DIGIT.search(told):
        raise Rejected(f"no digits in {what}; write them in words")
    return told


def _row(data: GameData, skill: str) -> RareSkill:
    found = rare.row(data, skill)
    assert found is not None
    return found


def _by_id(state: GameState, npc: str | None) -> Npc | None:
    return next((n for n in state.npcs if n.id == npc), None)


def _is_me(state: GameState, name: str) -> bool:
    return name.strip().casefold() in (*ME, state.name.casefold())


def dawn(state: GameState) -> int:
    """The minute of the next dawn, never less than half a day off, so nothing that lasts until then is
    wasted by the hour it was used."""
    at = (state.minutes // DAY + 1) * DAY
    return at if at - state.minutes >= HALF_DAY else at + DAY


# Frozen Sleep ---------------------------------------------------------------------------------------------


def _is_iced(state: GameState, args: RareUse) -> bool:
    ice = state.wonders.ice
    return ice is not None and args.target.strip().casefold() in ("", ice.what.casefold())


def frozen_sleep(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """Put `target` into the ice, or thaw what is in it: called again with the same target, or with none."""
    state = sim.state
    if _is_iced(state, args):
        return thaw(sim)
    _quiet(state)
    what = _words(args.target, "who or what goes into the ice")
    if state.wonders.ice is not None:
        raise Rejected(f"{state.wonders.ice.what} is still in the ice; thaw that first")
    if _is_me(state, what):
        raise Rejected("the character cannot put themselves into the ice")
    person = trust.find(state, what)
    if person is not None:
        trust.known(state, person.name)
        if state.wonders.risen is not None and state.wonders.risen.npc == person.id:
            raise Rejected(f"{person.name} has until dawn, and ice does not stretch the day")
        if person.disposition == "hostile":
            raise Rejected(f"{person.name} would resist, and it works only on what does not")
    threads = [h for h in state.hooks if not h.resolved and _can_wait(h) and _about(h, person, args.other)]
    if person is not None:
        _leave_side(sim, person, "ice")
    name = person.name if person is not None else what
    ice = Ice(
        what=name,
        npc=person.id if person is not None else None,
        hooks=[h.id for h in threads if not h.resolved],
        day=state.day,
    )
    tell(sim, "iced", f"Frozen Sleep: time has stopped for {name}", ice=ice.model_dump())
    return {"summary": f"{name} is in the ice. Time stands still for it until the character thaws it."}


def _can_wait(hook: Hook) -> bool:
    """A thread of the story's own. One the engine or a god closes goes on, ice or not."""
    held = (
        hook.petition_god,
        hook.bounty,
        hook.job,
        hook.grudge,
        hook.tests_vow,
        hook.written,
        hook.deal,
        hook.hunt,
    )
    return not any(held) and not hook.past


def _about(hook: Hook, person: Npc | None, named: str) -> bool:
    if named.strip().removeprefix("hook").strip() == str(hook.id):
        return True
    return person is not None and hook.who.casefold() == person.name.casefold()


def _leave_side(sim: Simulation, person: Npc, why: str) -> None:
    from pantheon.engine import companion  # Here: it reads rules that read this module.

    if companion.with_you(sim.state) is person:
        companion.leave(sim, why)


def thaw(sim: Simulation) -> dict[str, Any]:
    ice = sim.state.wonders.ice
    if ice is None:
        raise Rejected("nothing is in the ice")
    _quiet(sim.state)
    days = sim.state.day - ice.day
    tell(sim, "thawed", f"Frozen Sleep: {ice.what} thaws, as it was", days=days)
    return {"summary": f"{ice.what} thaws exactly as it went in; for it no time has passed."}


# Ride the Wind --------------------------------------------------------------------------------------------


def ride_the_wind(sim: Simulation, args: RareUse) -> dict[str, Any]:
    from pantheon.engine.calendar import pass_time

    state, data = sim.state, sim.rules.data
    _quiet(state)
    if state.rift is not None:
        raise Rejected("no wind blows out of a rift")
    place = travel.known_place(state, data, args.target)
    if place.id == state.place:
        raise Rejected(f"the character is already at {place.name}")
    if place.region != state.region:
        raise Rejected(f"{place.name} is more than a day's road away; the wind carries them one day's road")
    travel.arrive(sim, place, "Ride the Wind")
    pass_time(sim, RIDE_MINUTES, "hours", "Ride the Wind")
    tell(sim, "rode", f"Ride the Wind: {place.name}, in an hour and unseen", place=place.id)
    return {
        "summary": f"The character and whoever held on are at {place.name} an hour later. Nobody saw "
        "them pass, and nothing on the road happened to them."
    }


def check_fight(sim: Simulation, people: Sequence[str]) -> None:
    """No fight finds a character who has just come by the wind, nor anyone in the ice."""
    if any(t == PREFIX + "rode" for t, _ in sim.events):
        raise Rejected("they came as cloud this turn: nothing on the road happened to them")
    ice = sim.state.wonders.ice
    if ice is not None and ice.what.casefold() in {p.strip().casefold() for p in people}:
        raise Rejected(f"{ice.what} is in the ice until the player thaws it")


# Send Your Shadow -----------------------------------------------------------------------------------------


def send_your_shadow(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state = sim.state
    _quiet(state)
    if args.choice not in TASKS:
        raise Rejected(f"choice is the errand: one of {list(TASKS)}")
    about = _words(args.target, "whom or what the errand is about")
    if state.wonders.errand is not None:
        raise Rejected("the shadow is still away, or has only just come back")
    errand = Errand(task=args.choice, about=about, back_at=state.minutes + ERRAND_MINUTES)
    tell(sim, "shadow_sent", f"Your shadow leaves, {TASKS[args.choice]} {about}", errand=errand.model_dump())
    return {"summary": "The shadow is gone for about six hours. The character casts none until it is back."}


def _shadow_away(state: GameState) -> bool:
    errand = state.wonders.errand
    return errand is not None and errand.back_turn is None


def check_bonus(state: GameState, affinities: list[str]) -> list[tuple[str, int]]:
    """A Shadow skill is weaker while the character's shadow is away."""
    return [("No shadow", NO_SHADOW)] if _shadow_away(state) and "shadow" in affinities else []


# Move a Wound ---------------------------------------------------------------------------------------------


def beaten(state: GameState, name: str) -> Beaten | None:
    """A foe of the last fight won, if that was today."""
    if state.wonders.beaten_day != state.day:
        return None
    wanted = name.strip().casefold()
    return next((b for b in state.wonders.beaten if b.name.casefold() == wanted), None)


def _injury_named(state: GameState, words: str) -> int | None:
    """Which Injury the words mean: the one they name, else the first."""
    said = words.casefold()
    named = (n for n, i in enumerate(state.injuries) if (i.stat or i.skill).replace("_", " ") in said)
    return next(named, 0 if state.injuries else None)


def move_a_wound(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """`target` is who carries it now and `other` who will. It never vanishes."""
    from pantheon.engine import combat, tools

    state, data = sim.state, sim.rules.data
    _quiet(state)
    giver, taker = _words(args.target, "who carries it now"), _words(args.other, "who it goes into")
    mine, to_me = _is_me(state, giver), _is_me(state, taker)
    if (mine and to_me) or giver.casefold() == taker.casefold():
        raise Rejected("it must go from one living thing into another")
    foe = None if to_me else beaten(state, taker)
    willing = None
    if not to_me and foe is None:
        willing = trust.known(state, taker)
        if willing.disposition not in ("friendly", "trusted"):
            raise Rejected(f"{willing.name} is not willing to carry it, and was not beaten in a fight today")
    index = _injury_named(state, args.words) if mine else None
    beast = (
        state.beast if state.beast is not None and giver.casefold() == state.beast.called.casefold() else None
    )
    person = None if mine or beast is not None else trust.known(state, giver)
    if index is not None:
        hurt = state.injuries[index]
        what = f"{hurt.stat or _skill_name(state, data, hurt.skill)} Injury"
    else:
        what = _words(args.words, "what is moved, such as a fever or a broken arm")
    if index is not None:
        tools.lift_injury(sim, index, f"moved into {taker}", {"skill": "move_a_wound"})
    until = state.day + WOUND_DAYS
    tell(
        sim,
        "wound_moved",
        f"Move a Wound: {what}, from {'you' if mine else giver} into {'you' if to_me else taker}",
        what=what,
        until=until,
        **({"from_npc": person.id} if person is not None else {}),
        **({"from_beast": True} if beast is not None else {}),
        **({"to_npc": willing.id} if willing is not None else {}),
    )
    if to_me:
        combat.injure(sim, f"{what}, taken from {giver}")
    if person is not None:
        _thanks(sim, person, f"You took the {_no_digits(what)} out of them.")
    note = f" {willing.name} carries it now and is laid low for days." if willing is not None else ""
    return {"summary": f"The {what} has left {giver} and is in {taker}.{note} It did not vanish."}


def _skill_name(state: GameState, data: GameData, skill: str) -> str:
    found = skill_data(state, data, skill)
    return found.name if found is not None else skill


def _no_digits(text: str) -> str:
    return " ".join(_DIGIT.sub("", text).split())


def _thanks(sim: Simulation, person: Npc, text: str) -> None:
    if not any(d.text == text for d in person.deeds):
        trust.remember(sim, person, "help", text)


# False Death ----------------------------------------------------------------------------------------------


def thought_dead(state: GameState) -> bool:
    return state.wonders.dead_since is not None


def false_death(sim: Simulation, args: RareUse) -> dict[str, Any]:
    from pantheon.engine import combat

    state = sim.state
    if state.downed:
        raise Rejected("the character is Downed already; it must come before that")
    if thought_dead(state):
        raise Rejected("the world already thinks the character dead")
    fought = state.fight is not None
    tell(sim, "played_dead", "False Death: you drop dead, and everyone believes it", day=state.day)
    if fought:
        combat.leave_fight(sim, "the character dropped dead")
    grudges.lose_trail(sim)
    over = " The fight is over and nothing was taken." if fought else ""
    return {
        "summary": f"The character lies dead, as far as anyone can tell.{over} Whoever hunts them stops. "
        "It holds until someone who knows them sees them alive."
    }


def seen(sim: Simulation, person: Npc) -> None:
    """Someone who knows the character has met them: a companion and a Blood Kin always knew."""
    from pantheon.engine import companion

    state = sim.state
    if not thought_dead(state) or companion.with_you(state) is person or state.wonders.kin == person.id:
        return
    tell(sim, "seen_alive", f"{person.name} has seen you alive: False Death is over", npc=person.id)


# Take a Memory --------------------------------------------------------------------------------------------


def _same(text: str, words: str) -> bool:
    a, b = text.casefold().rstrip("."), words.casefold().rstrip(".")
    return a in b or b in a


def take_a_memory(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state = sim.state
    _quiet(state)
    person = trust.known(state, args.target)
    if person.role.strip().lower().startswith("vessel"):
        raise Rejected(f"{person.name} speaks for a god, and the god would remember")
    what = _words(args.words, "the one thing they forget")
    if any(_same(t, what) for t in person.taken):
        raise Rejected(f"{person.name} has already forgotten that")
    at = next((n for n, d in enumerate(person.deeds) if _same(d.text, what)), None)
    owed = next(
        (
            h
            for h in state.hooks
            if h.promise and not h.resolved and h.deal is None and h.who == person.name
            if _same(h.promise, what)
        ),
        None,
    )
    more: dict[str, Any] = {}
    if at is not None:
        deed, left = person.deeds[at], [d for n, d in enumerate(person.deeds) if n != at]
        betrayed = person.betrayed and (deed.kind != "betrayal" or any(d.kind == "betrayal" for d in left))
        level = max(-100, min(100, person.trust - deed.moved))
        if betrayed:
            level = min(level, trust.BETRAYED_CAP)
        more = {"deed": at, "trust": level, "to": disposition_of(level), "betrayed": betrayed}
        what = deed.text.rstrip(".")
    tell(
        sim, "memory_taken", f"Take a Memory: {person.name} forgets: {what}", npc=person.id, what=what, **more
    )
    if owed is not None:
        sim.emit("hook_closed", {"hook_id": owed.id, "reason": f"{person.name} no longer remembers it"})
    if at is not None:
        grudges.forgotten(sim, person.name, what)
    return {
        "summary": f"{person.name} has forgotten it: {what}. The character remembers it for them. "
        f"They see the character as {person.disposition}."
    }


def _found_out(sim: Simulation, person: Npc) -> None:
    what = person.taken[-1]
    tell(sim, "memory_known", f"{person.name} knows you took a memory from them", npc=person.id)
    trust.remember(sim, person, "betrayal", f"You took a memory from them: {_as_part(what)}.")


def _as_part(what: str) -> str:
    return what[:1].lower() + what[1:]


# Blood Kin ------------------------------------------------------------------------------------------------


def blood_kin(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state = sim.state
    _quiet(state)
    person = trust.known(state, args.target)
    if state.wonders.kin == person.id:
        raise Rejected(f"{person.name} is already Blood Kin")
    if person.disposition not in ("friendly", "trusted"):
        raise Rejected(f"{person.name} is {person.disposition}; only someone friendly or closer is willing")
    old = kin(state)
    if old is not None:
        tell(sim, "kin_ended", f"Blood Kin: {old.name} is your kin no longer")
    tell(sim, "kin_made", f"Blood Kin: {person.name} is your kin", npc=person.id)
    return {"summary": f"{person.name} and the character are kin. Each knows where the other is."}


def kin(state: GameState) -> Npc | None:
    return _by_id(state, state.wonders.kin)


def _kin_can(state: GameState) -> Npc | None:
    """The kin, if they can take a share now: alive, whole, and not in the ice."""
    person = kin(state)
    if person is None or person.gone or in_ice(state, person.id):
        return None
    return None if person.hurt_until is not None and state.day < person.hurt_until else person


def share_harm(sim: Simulation, amount: int) -> int:
    """HP about to be lost. If it would bring the character down, their kin takes half, and is laid low."""
    state = sim.state
    person = _kin_can(state) if amount >= state.hp > 0 else None
    left = amount - amount // 2
    if person is None or left >= state.hp:
        return amount
    until = state.day + KIN_HURT_DAYS
    tell(
        sim,
        "kin_took",
        f"Blood Kin: {person.name} takes half the harm, and you stay up",
        npc=person.id,
        until=until,
    )
    return left


def takes_for_kin(state: GameState, data: GameData, npc: str | None, percent: int) -> bool:
    """Whether the character takes half of a blow that would bring their kin down beside them. `percent` is
    the blow's points; never one whose half would bring the character down."""
    return (
        npc is not None
        and state.wonders.kin == npc
        and not state.downed
        and data.combat.hp_at(state.tier) * percent / 200 < state.hp
    )


# One More Day ---------------------------------------------------------------------------------------------


def one_more_day(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state = sim.state
    _quiet(state)
    person = trust.find(state, args.target)
    if person is None:
        raise Rejected(f"{args.target} is not in the known people; introduce_npc them as they were, then ask")
    if person.id in state.wonders.raised:
        raise Rejected(f"{person.name} has had their one day; nobody has a second")
    if state.wonders.risen is not None:
        raise Rejected("someone is already living their one day")
    if person.gone and person.fate not in _DEATH_KINDS:
        raise Rejected(f"{trust.out_of_reach(person)}, not dead")
    tell(
        sim,
        "risen",
        f"One More Day: {person.name} lives until the next dawn",
        npc=person.id,
        until=dawn(state),
    )
    return {
        "summary": f"{person.name} lives again, as themselves, and knows it is one day. Then they are gone."
    }


# Everyone Believes ----------------------------------------------------------------------------------------


def everyone_believes(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    _quiet(state)
    lie = _words(args.words, "the one false thing")
    if len(lie.split()) > trust.MAX_WORDS - 5:
        raise Rejected(f"one false thing is at most {trust.MAX_WORDS - 5} words")
    if state.wonders.lie is not None:
        raise Rejected("a lie is already believed; it ends at dawn")
    here = data.regions.place_of(state.place or "")
    mine = next((p.name for p in state.locations if p.id == state.place), None)
    place = args.target.strip() or (here.name if here is not None else mine) or "this place"
    heard = [trust.known(state, n) for n in args.other.split(",") if n.strip()]
    told = Lie(words=lie, place=place, until=dawn(state), heard=[n.id for n in heard])
    tell(
        sim,
        "lie_told",
        f"Everyone Believes: in {place} it is true that {_as_part(lie)}",
        lie=told.model_dump(),
    )
    return {
        "summary": f"Everyone in {place} believes it until the next dawn: {lie}. Then they know it was a lie "
        "and who told it."
    }


def castle_until_dawn(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """MF15.S7, D-247."""
    state = sim.state
    _quiet(state)
    where = _words(args.target, "where the castle stands")
    if len(where) > _WHERE:
        raise Rejected(f"say where the castle stands in {_WHERE} letters at most")
    castle = Castle(where=where, until=dawn(state))
    tell(sim, "castle_made", f"Castle Until Dawn: it stands {_as_part(where)}", castle=castle.model_dump())
    return {
        "summary": f"A small castle stands {_as_part(where)}, with walls, a gate, beds and a fire. It stands "
        "until the next dawn, and nothing gets in unless the character opens the gate."
    }


def _lie_ends(sim: Simulation, lie: Lie) -> None:
    state = sim.state
    tell(sim, "lie_known", f"Dawn: {lie.place} knows it was a lie, and that you told it")
    for person in [n for n in state.npcs if n.id in lie.heard and not n.gone]:
        trust.remember(sim, person, "harm", f"You made them believe a lie: {_as_part(lie.words)}.")
    add_engine_hook(
        sim,
        f"{lie.place} knows the character lied to everyone there: {lie.words}",
        "when the character is next there, or meets someone from there",
        "Everyone Believes",
        known=f"{lie.place} knows you lied to everyone there",
    )


# Perfect Poison -------------------------------------------------------------------------------------------


def perfect_poison(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """`choice` is what it does, `target` whom or what it is meant for, `other` in how many hours it works."""
    state = sim.state
    _quiet(state)
    if args.choice not in POISONS:
        raise Rejected(f"choice is what it does: one of {list(POISONS)}")
    meant = _words(args.target, "whom or what the poison is meant for")
    hours = int(args.other) if args.other.strip().isdecimal() else 0
    if not 1 <= hours <= POISON_HOURS:
        raise Rejected(f"other is in how many hours it works: a number from 1 to {POISON_HOURS}")
    if state.wonders.brew is not None:
        raise Rejected("the last one has not worked yet")
    brew = Brew(does=args.choice, meant=meant, at=state.minutes + hours * 60)
    tell(sim, "poison_made", f"Perfect Poison: {args.choice}, for {meant}", brew=brew.model_dump())
    return {
        "summary": f"The character has one poison that nobody can taste, find or trace: {args.choice}, for "
        f"{meant}. It does nothing before its hour. Getting it into someone is still up to the character."
    }


# False Place ----------------------------------------------------------------------------------------------


def false_place(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """`target` is a place the character can see, `words` what it looks like until the next dawn."""
    state = sim.state
    _quiet(state)
    place = _words(args.target, "which place it is")
    looks = _words(args.words, "what the place looks like")
    if state.wonders.mask is not None:
        raise Rejected("another place still looks like what it is not; that ends at dawn")
    mask = Mask(place=place, looks=looks, until=dawn(state))
    tell(sim, "place_masked", f"False Place: {place} looks like {looks}", mask=mask.model_dump())
    return {
        "summary": f"Until the next dawn {place} looks like {looks}. Everyone who comes near sees that, and "
        "nothing else about the place changes."
    }


# Summon Colossus --------------------------------------------------------------------------------------------

COLOSSUS = {"break": "breaking", "hold": "holding", "carry": "carrying everyone across"}


def summon_colossus(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """`choice` is the one thing it does, `target` what it does it to."""
    state = sim.state
    _quiet(state)
    if args.choice not in COLOSSUS:
        raise Rejected(f"choice is the one thing it does: one of {list(COLOSSUS)}")
    at = _words(args.target, "what it breaks, holds or carries everyone across")
    minutes = int(_row(sim.rules.data, "summon_colossus").params["minutes"])
    came = Giant(task=args.choice, at=at, until=state.minutes + minutes)
    tell(sim, "colossus_came", f"Summon Colossus: {COLOSSUS[args.choice]} {at}", colossus=came.model_dump())
    return {
        "summary": f"A creature as tall as a tower comes, and it is {COLOSSUS[args.choice]} {at}. It works "
        "without a check. In ten minutes it goes home, and it does nothing else before that."
    }


# Bottle a Foe ---------------------------------------------------------------------------------------------


def _breaks(state: GameState, args: RareUse) -> bool:
    return state.wonders.bottle is not None and state.fight is not None


def bottle_a_foe(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """Seal a foe beaten today, `target`, into `other`; in a fight, break the bottle."""
    from pantheon.engine import rival

    state = sim.state
    if _breaks(state, args):
        return break_bottle(sim)
    _quiet(state)
    if state.wonders.bottle is not None:
        raise Rejected(f"{state.wonders.bottle.name} is still in the bottle; one at a time")
    foe = beaten(state, args.target)
    if foe is None:
        names = [b.name for b in state.wonders.beaten] if state.wonders.beaten_day == state.day else []
        raise Rejected(f"only a foe beaten in the last fight, today: {names or 'nobody'}")
    if rival.named(sim.rules.data, foe.name):
        raise Rejected(f"{foe.name} slips it: the rival is never the character's to keep")
    held = args.other.strip() or "bottle"
    tell(sim, "bottled", f"Bottle a Foe: {foe.name} is sealed into your {held}", foe=foe.model_dump())
    return {
        "summary": f"{foe.name} is sealed into the {held}. Broken, it fights one fight for the character."
    }


def break_bottle(sim: Simulation) -> dict[str, Any]:
    state, foe = sim.state, sim.state.wonders.bottle
    if foe is None:
        raise Rejected("no foe is in a bottle")
    if state.fight is None or state.downed:
        raise Rejected("break it in a fight, while the character still stands")
    blows, every = BOTTLED[foe.threat]
    tell(sim, "bottle_broken", f"The bottle breaks: {foe.name} fights for you")
    old = state.fight.body
    body = Body(effect=BOTTLE, name=foe.name, blows=blows, max=blows, every=every, since=state.fight.exchange)
    said = (
        f"Your {old.name} is gone; {foe.name} stands in its place" if old else f"{foe.name} stands with you"
    )
    sim.emit("body_changed", {"body": body.model_dump(), "tag": said})
    return {
        "summary": f"{foe.name} is out and fights for the character until this fight ends. Then it is free."
    }


def fight_ending(sim: Simulation) -> None:
    """The foe from the bottle has fought its one fight. It is free, and it remembers."""
    foe = sim.state.wonders.freed
    if foe is None:
        return
    tell(sim, "bottled_foe_left", f"{foe.name} is free, and goes")
    grudges.hold(sim, foe, "bottled")


# Call a Miracle -------------------------------------------------------------------------------------------


def _oath_asked(state: GameState, data: GameData, god: str) -> tuple[str, str, str]:
    """The Oath the miracle is asked on, its god's id and name: the god named, else the main Oath's."""
    kept = [o for o in data.oaths if o.id in state.oaths and o.id not in state.breached]
    wanted = god.strip().casefold()
    names = {g.id: g.name for g in data.gods}
    for oath in sorted(kept, key=lambda o: o.id != state.main_oath):
        if not wanted or wanted in (oath.god.casefold(), names[oath.god].casefold()):
            return oath.id, oath.god, names[oath.god]
    raise Rejected("only a god whose Oath the character has sworn and kept can be asked")


def call_a_miracle(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """`words` is what the player asked, `choice` how the god answers, `other` what it wants back."""
    from pantheon.engine import combat, tools
    from pantheon.engine.magic import wake

    state, data = sim.state, sim.rules.data
    if state.downed:
        raise Rejected("the character is Downed and cannot ask")
    oath, god_id, god = _oath_asked(state, data, args.target)
    asked = _words(args.words, "what the character asked, in the player's own words")
    price = _words(args.other, "what the god asks back")
    if args.choice not in MIRACLES:
        raise Rejected(f"choice is how the god answers: one of {list(MIRACLES)}")
    if any(h.miracle and not h.resolved for h in state.hooks):
        raise Rejected("a god still waits for what it asked back for the last miracle")
    fight = state.fight
    if args.choice in ("shelter", "strike") and fight is None:
        raise Rejected(f"{args.choice} answers only in a fight")
    if args.choice == "cure" and (fight is not None or not state.injuries):
        raise Rejected("cure lifts an Injury, outside a fight")
    if args.choice == "mend" and not state.mendable:
        raise Rejected("the character has no wounds a god could mend now")
    if args.choice == "strike" and fight is not None and not fight.reachable:
        raise Rejected("no foe is within reach")
    if args.choice == "strike" and state.hp * 2 >= state.max_hp:
        raise Rejected("a god strikes only in need: once the character is below half HP")
    said = {
        "mend": "wounds close" if fight is not None else "every wound closes",
        "cure": "an Injury is gone",
        "shelter": "the fight ends, and nobody follows",
        "strike": "a blow falls from above",
        "sign": "the answer comes in its own way",
    }[args.choice]
    tell(sim, "miracle", f"{god} answers: {said}", answer=args.choice, god=god_id, asked=asked)
    if args.choice == "mend":
        why = f"{god}'s miracle"
        most = math.ceil(state.max_hp * MIRACLE_MEND / 100) if fight is not None else state.mendable
        healed = {"kind": "heal", "amount": min(most, state.mendable), "source": "miracle", "reason": why}
        sim.emit("effect_applied", healed)
    elif args.choice == "cure":
        tools.lift_injury(sim, 0, f"{god}'s miracle", {"skill": "call_a_miracle"})
    elif args.choice == "strike":
        assert fight is not None
        foe = max(fight.reachable, key=lambda f: f.hp)
        took = rare.hit(sim, foe, MIRACLE_HITS, _row(data, "call_a_miracle"))
        wake(sim, foe)
        said = rare.taken(foe, took)
    elif args.choice == "shelter":
        combat.leave_fight(sim, f"{god} ended it")
        grudges.lose_trail(sim)
    add_engine_hook(
        sim,
        f"{god} asks, for the miracle: {price}",
        "before the deadline",
        "Call a Miracle",
        petition_god=god_id,
        miracle=oath,
        deadline_day=state.day + data.rewards.oath.request_days,
        known=f"{god} asks, for the miracle: {price}",
    )
    return {
        "summary": f"{god} answers: {said}. In return {god} asks: {price}. Refused or left undone, it is a "
        "Breach of the Oath."
    }


def price_unpaid(sim: Simulation, hook: Hook) -> None:
    """What a god asked back for a miracle was refused or left undone."""
    from pantheon.engine import oaths

    if (
        hook.miracle is not None
        and hook.miracle in sim.state.oaths
        and hook.miracle not in sim.state.breached
    ):
        oaths.breach(sim, hook.miracle, "refusal", "a miracle left unpaid")


# What comes out later -------------------------------------------------------------------------------------


def light_shut(state: GameState) -> bool:
    """Whether nothing is hidden that could come out."""
    return not thought_dead(state) and not any(n.taken and not n.gone for n in state.npcs)


def come_to_light(sim: Simulation, what: str, npc: str) -> dict[str, Any]:
    person = trust.known(sim.state, npc)
    if what == "false_death":
        if not thought_dead(sim.state):
            raise Rejected("nobody thinks the character dead")
        seen(sim, person)
        if thought_dead(sim.state):
            raise Rejected(f"{person.name} always knew")
    else:
        if not person.taken:
            raise Rejected(f"no memory was taken from {person.name}")
        _found_out(sim, person)
    return {"npc": person.name, "disposition": person.disposition}


# Time, and the end of a turn ------------------------------------------------------------------------------


def time_passed(sim: Simulation) -> None:
    """What ends at a dawn, or when the shadow is due back."""
    state = sim.state
    held = state.wonders
    if held.lie is not None and state.minutes >= held.lie.until:
        _lie_ends(sim, held.lie)
    if held.castle is not None and state.minutes >= held.castle.until:
        tell(sim, "castle_gone", "Dawn: your castle is gone")
    if held.risen is not None and state.minutes >= held.risen.until:
        person = _by_id(state, held.risen.npc)
        assert person is not None
        _leave_side(sim, person, "dawn")
        tell(sim, "laid_to_rest", f"Dawn: {person.name}'s one day is over", npc=person.id)
    if held.errand is not None and held.errand.back_turn is None and state.minutes >= held.errand.back_at:
        tell(sim, "shadow_back", "Your shadow is back", turn=sim.turn)
    if held.mask is not None and state.minutes >= held.mask.until:
        tell(sim, "place_shown", f"Dawn: {held.mask.place} looks like itself again")
    if held.colossus is not None and state.minutes >= held.colossus.until:
        tell(sim, "colossus_left", "The colossus goes home")
    if held.brew is not None and held.brew.turn is None and state.minutes >= held.brew.at:
        tell(sim, "poison_works", f"Perfect Poison: the hour has come ({held.brew.does})", turn=sim.turn)


def settle(sim: Simulation) -> None:
    """Before a commit: what the shadow brought has been told, and a kin who turned away is kin no longer."""
    state = sim.state
    errand = state.wonders.errand
    if errand is not None and errand.back_turn is not None and errand.back_turn < sim.turn:
        tell(sim, "shadow_told", "")
    brew = state.wonders.brew
    if brew is not None and brew.turn is not None and brew.turn < sim.turn:
        tell(sim, "poison_told", "")
    person = kin(state)
    if person is not None and (person.gone or person.disposition in ("wary", "hostile")):
        tell(sim, "kin_ended", f"Blood Kin: {person.name} is your kin no longer")


# What the narrator reads and the player sees --------------------------------------------------------------


def _where(state: GameState, data: GameData, person: Npc) -> str:
    region = data.regions.region_of(person.region or state.region)
    where = f"in {region.name}" if region is not None else "somewhere"
    hurt = person.hurt_until is not None and state.day < person.hurt_until
    return f"{where}, {'in the ice' if in_ice(state, person.id) else 'hurt' if hurt else 'well'}"


# What each takes, for the narrator: said only while it is ready.
ASKS = {
    "frozen_sleep": "target: who or what goes into the ice; other: the id of a thread that waits with it. "
    "Called again with the same target, it thaws, at no cost.",
    "ride_the_wind": "target: a known place in this region.",
    "send_your_shadow": "choice: follow, listen or fetch; target: whom or what.",
    "move_a_wound": "target: who carries it now; other: who it goes into; words: what is moved. The "
    "character is me.",
    "false_death": "nothing more.",
    "take_a_memory": "target: a known person; words: the one thing they forget. For a deed they remember "
    "or a promise, its words as the brief has them.",
    "blood_kin": "target: a known person who has just agreed.",
    "one_more_day": "target: the dead person; introduce_npc them first if they are not known.",
    "everyone_believes": "words: the one false thing; target: the place; other: the known people there, "
    "with commas.",
    "false_place": "target: a place the character can see, such as a camp, a house or a ship; words: what it "
    "looks like instead.",
    "castle_until_dawn": "target: where it stands, in a few words, such as on the hill above the road.",
    "summon_colossus": "choice: break, hold or carry; target: the wall it breaks, the gate it holds, or what "
    "it carries everyone across.",
    "perfect_poison": "choice: sleep, sickness or death; target: whom or what it is meant for; other: in how "
    "many hours it works, as a number.",
    "bottle_a_foe": "target: a foe beaten in the last fight, today; other: the object. Called in a fight, it "
    "breaks the bottle, at no cost.",
    "call_a_miracle": "words: what the player asked; choice: how the god answers, yours to pick as that god "
    "would (mend; cure an Injury, outside a fight; shelter ends a fight; strike a foe, below half HP; or "
    "sign for anything else, told small); other: what the god asks back, one deed that costs something and "
    "can be done.",
}


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material."""
    held = state.wonders
    found = [f"{_row(data, i).name} takes {ASKS[i]}" for i in state.rare_ready if i in ASKS]
    if held.ice is not None:
        found.append(
            f"Frozen Sleep: {held.ice.what} is in ice. Time does not pass for it: it neither speaks, worsens "
            "nor mends, and nothing reaches it until the player thaws it."
        )
    if (errand := held.errand) is not None and errand.back_turn is None:
        found.append(
            f"The character's shadow is away, {TASKS[errand.task]} {errand.about}. They cast no shadow, and "
            "people may notice. Tell nothing of what it finds until it is back."
        )
    elif errand is not None:
        brings = (
            "the one small thing it was sent for, light enough for one hand, or word of why it could not"
            if errand.task == "fetch"
            else "what it saw or heard, from the facts in your brief alone; it never hints at a secret"
        )
        found.append(f"The shadow is back from {TASKS[errand.task]} {errand.about}. Tell now: {brings}.")
    if thought_dead(state):
        found.append(
            "False Death: the world thinks the character is dead. Nobody hunts, visits or waits for them. "
            "The moment someone who knows them sees them alive, come_to_light with false_death."
        )
    found += [
        f"{n.name} has forgotten, and never brings it up: {'; '.join(n.taken)}. If the story has them learn "
        "it was taken, come_to_light with memory."
        for n in state.npcs
        if n.taken and not n.gone
    ]
    found += [
        f"{n.name} carries what was moved into them: {'; '.join(n.ailments)}."
        for n in state.npcs
        if n.ailments
    ]
    if (person := kin(state)) is not None:
        found.append(
            f"Blood Kin: {person.name} is {_where(state, data, person)}. The character always knows where "
            "they are and how they fare; tell it true."
        )
    if held.risen is not None and (person := _by_id(state, held.risen.npc)) is not None:
        found.append(
            f"One More Day: {person.name} was dead and lives until the next dawn, as themselves. They know "
            "it is one day. They know no secret your brief does not tell."
        )
    if held.lie is not None:
        found.append(
            f"Everyone Believes: until the next dawn everyone in {held.lie.place} takes this as true: "
            f"{held.lie.words}. They act on it and no check is needed to be believed. It is still false."
        )
    if held.castle is not None:
        found.append(
            f"Castle Until Dawn: until the next dawn the character's small castle stands "
            f"{_as_part(held.castle.where)}, with walls, a gate, beds and a fire. Nothing gets in "
            "unless the character opens the gate. At dawn it is gone."
        )
    if held.brew is not None and held.brew.turn is None:
        found.append(
            f"Perfect Poison: one poison for {held.brew.meant}, {held.brew.does}. Nobody can taste, find or "
            "trace it, and it does nothing before its hour. The engine says when that is."
        )
    elif held.brew is not None:
        found.append(
            f"The hour of Perfect Poison has come. If it got into someone, meant or not ({held.brew.meant}), "
            f"{POISONS[held.brew.does]}, and nobody can tell why. Tell it when the character sees or hears "
            "of it. If nobody took it, it is only wasted."
        )
    if held.mask is not None:
        found.append(
            f"False Place: until the next dawn {held.mask.place} looks like {held.mask.looks}. Everyone who "
            "comes near sees that. Only the look is changed: sounds, smells and what a hand touches are as "
            "they were."
        )
    if held.colossus is not None:
        found.append(
            f"Summon Colossus: a creature as tall as a tower is {COLOSSUS[held.colossus.task]} "
            f"{held.colossus.at}. It does that one thing and nothing else, fights nobody for the character, "
            "and goes home within ten minutes."
        )
    if held.bottle is not None:
        found.append(f"{held.bottle.name} is sealed in an object the character carries, and cannot act.")
    return found


def rows(state: GameState, data: GameData) -> dict[str, str]:
    """What the page and the terminal sheet add under each: what still holds."""
    held, found = state.wonders, {}
    if held.ice is not None:
        found["frozen_sleep"] = f"{held.ice.what} is in the ice until you thaw it."
    if (errand := held.errand) is not None:
        away = f"Your shadow is away, {TASKS[errand.task]} {errand.about}. Shadow skills roll at {NO_SHADOW}."
        found["send_your_shadow"] = away if errand.back_turn is None else "Your shadow is back."
    if thought_dead(state):
        found["false_death"] = "The world thinks you are dead, until someone who knows you sees you."
    if took := [f"{n.name} forgot: {'; '.join(n.taken)}." for n in state.npcs if n.taken]:
        found["take_a_memory"] = " ".join(took)
    if (person := kin(state)) is not None:
        found["blood_kin"] = f"{person.name} is {_where(state, data, person)}."
    if held.risen is not None and (person := _by_id(state, held.risen.npc)) is not None:
        found["one_more_day"] = f"{person.name} lives until the next dawn."
    if held.lie is not None:
        found["everyone_believes"] = f"Until dawn, {held.lie.place} believes: {held.lie.words}."
    if held.castle is not None:
        found["castle_until_dawn"] = f"Your castle stands {_as_part(held.castle.where)} until dawn."
    if held.brew is not None:
        when = max(0, -(-(held.brew.at - state.minutes) // 60))
        found["perfect_poison"] = f"One poison for {held.brew.meant}: {held.brew.does}, " + (
            f"in {when} hour{'' if when == 1 else 's'}." if when else "now."
        )
    if held.mask is not None:
        found["false_place"] = f"Until dawn, {held.mask.place} looks like {held.mask.looks}."
    if held.colossus is not None:
        found["summon_colossus"] = f"It is {COLOSSUS[held.colossus.task]} {held.colossus.at}."
    if held.bottle is not None:
        found["bottle_a_foe"] = f"{held.bottle.name} is in the bottle. Break it in a fight."
    return found


HANDLERS = {
    "frozen_sleep": Handler(frozen_sleep, goes_on=_is_iced),
    "ride_the_wind": Handler(ride_the_wind),
    "send_your_shadow": Handler(send_your_shadow),
    "move_a_wound": Handler(move_a_wound),
    "false_death": Handler(false_death),
    "take_a_memory": Handler(take_a_memory),
    "blood_kin": Handler(blood_kin),
    "one_more_day": Handler(one_more_day),
    "everyone_believes": Handler(everyone_believes),
    "castle_until_dawn": Handler(castle_until_dawn),
    "perfect_poison": Handler(perfect_poison),
    "false_place": Handler(false_place),
    "summon_colossus": Handler(summon_colossus),
    "bottle_a_foe": Handler(bottle_a_foe, goes_on=_breaks),
    "call_a_miracle": Handler(call_a_miracle),
}
