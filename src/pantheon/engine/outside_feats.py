"""The six feats for outside fights (MF18.S3d, D-257; docs/specs/new-talents.md) and what the older ones
that have grown do there.

Some work by one tool, `use_feat`: the narrator tells what happens, as the player asked, and records it.
Others are the player's own command, `session talent <word>`. The six have their rows in
`world/data/adapted/mf18_s3d.yaml` and count their days as `talent_limits` does. What a grown way keeps,
and the day it was last used, is in `GameState.skill_notes` under `feat:<id>`, so a save from before has
nothing to convert. `tools`, `talent_days`, `professions` and `own_talents` ask here where the moment comes.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pantheon.engine import jobs, talent_limits, talent_ways, talents, trust
from pantheon.engine.calendar import day_and_month, pass_time
from pantheon.engine.state import GameState, Npc
from pantheon.engine.talents_held import Held, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import S3D_KINDS, GameData, Skill, Talent

if TYPE_CHECKING:
    from pantheon.engine.tools import UseFeat

TIME, REST, RUMOUR, WANT, FRIEND, SPELL = S3D_KINDS
HOUR, HOUR_BONUS = 60, 10  # Take Your Time: minutes, and what its way 1 adds to the roll.
AFTER_FIGHT = 30  # Quick Recovery: how many minutes after a fight still count as right after it.
BELIEVED = 3  # Start a Rumour: days.
_SHOWN = 4  # Rumours, and wants learned, that the narrator is still told of.
_DIGIT = re.compile(r"\d")
RULES = {
    TIME: "Outside a fight, a skill can cost you one hour instead of its price.",
    REST: "{often}, right after a fight, you get what a short rest gives, and no time passes.",
    RUMOUR: "{often}, start a rumour in a town. Within three days, people there believe it.",
    WANT: "{often}, learn the one thing a person wants most right now.",
    FRIEND: "{often}, when you are in trouble outside a fight, someone who thinks well of you turns up "
    "and helps.",
    SPELL: "{often}, leave one of your skills on a door, an object or a place, and say what sets it off. You "
    "pay its price now. It goes off with no roll.",
}


def rule(kind: str, params: Mapping[str, Any]) -> str:
    often = talent_limits.often(params) if talent_limits.EVERY in params else ""
    return RULES.get(kind, "").format(often=often)


def works(chosen: Talent, skills: list[Skill]) -> bool:
    """Whether any of these skills sets one of the six off (`talent_draw.works`)."""
    return chosen.kind not in (TIME, SPELL) or any(s.pool is not None for s in skills)


# What a Talent keeps ----------------------------------------------------------------------------------------


def _key(held: Held) -> str:
    return f"feat:{held.id}"


def kept(state: GameState, held: Held) -> dict[str, Any]:
    return state.skill_notes.get(_key(held), {})


def keep(sim: Simulation, held: Held, what: Mapping[str, Any], tag: str = "") -> None:
    said = {"tag": f"{held.label}: {tag}"} if tag else {}
    sim.emit("skill_noted", {"skill": _key(held), "set": dict(what), **said})


def used_today(state: GameState, held: Held) -> bool:
    """Whether what one of its ways does once a day has been done today."""
    return bool(kept(state, held).get("day") == state.day)


def _once_a_day(state: GameState, held: Held) -> None:
    if used_today(state, held):
        raise Rejected(f"{held.label} has done this today; it can again tomorrow")


def _plain(words: str, what: str) -> str:
    told = " ".join(words.split()).rstrip(".")
    if not told:
        raise Rejected(f"say {what}")
    if _DIGIT.search(told):
        raise Rejected(f"no digits in {what}; write them in words")
    return told


def _quiet(state: GameState) -> None:
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")


# `use_feat` -------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Use:
    """One thing `use_feat` does: whose it is, by the Talent's rule key, and in which way it must have grown
    (0: it always can)."""

    key: str
    way: int
    does: Callable[[Simulation, Held, UseFeat], str]


def _rumour(sim: Simulation, held: Held, args: UseFeat) -> str:
    state, data = sim.state, sim.rules.data
    _quiet(state)
    town = jobs.town_of(state, data)
    if town is None:
        raise Rejected(f"{held.label} works in a town")
    said, source = _plain(args.what, "what the rumour says"), " ".join(args.who.split())
    if source and not held.way(1):
        raise Rejected("nobody can be named as its source; leave who out")
    place = next((p.name for p in data.regions.places if p.id == town), town)
    by = state.day + BELIEVED
    row = {"says": said, "town": place, "from": source, "by": by}
    where = f"{place} and in the next town" if held.way(2) else place
    begun = f" as something {source} said" if source else ""
    tag = f"a rumour starts{begun} in {where}: {said}. People believe it by {day_and_month(by)}"
    keep(sim, held, {"rumours": [*kept(state, held).get("rumours", []), row][-_SHOWN:]}, tag)
    talent_limits.spend(sim, held)
    told = f"By {day_and_month(by)} people in {where} believe it: {said}."
    return f"{told} Nobody traces it to the character."


def _want(sim: Simulation, held: Held, args: UseFeat) -> str:
    state = sim.state
    if state.downed or (state.fight is not None and not held.way(1)):
        raise Rejected("not in a fight or while the character is Downed")
    wants = _plain(args.what, "what they want most")
    if state.fight is None:
        who = _plain(args.who, "whose wish it is")
    else:
        asked, foes = args.who.strip().casefold(), state.fight.standing
        found = next((f.name for f in foes if asked in (f.id, f.name.casefold())), None)
        if found is None:
            raise Rejected(f"in a fight, who is one of: {', '.join(f.name for f in foes)}")
        who = found
    fears = _plain(args.more, "what they most fear to lose") if held.way(2) else ""
    also = f", and most fears to lose {fears}" if fears else ""
    row = {"who": who, "wants": wants, "fears": fears}
    said = f"{who} most wants {wants}{also}"
    keep(sim, held, {"wants": [*kept(state, held).get("wants", []), row][-_SHOWN:]}, said)
    talent_limits.spend(sim, held)
    return f"{said}. It is true."


def friends(state: GameState) -> list[Npc]:
    """Who could turn up: everyone who likes the character and is alive and within reach, but not whoever is
    with them now. Those who trust them most come first."""
    beside = state.companion.npc if state.companion is not None else None
    able = [
        n
        for n in state.npcs
        if n.disposition in ("trusted", "friendly") and not n.gone and not n.dead and n.id != beside
    ]
    return sorted(able, key=lambda n: n.disposition != "trusted")


def _who_comes(state: GameState, held: Held) -> Npc | None:
    """The one the engine names: another one each week, so that it is never the narrator's pick."""
    able = friends(state)
    return able[state.day // int(held.params[talent_limits.EVERY]) % len(able)] if able else None


def _friend(sim: Simulation, held: Held, args: UseFeat) -> str:
    state = sim.state
    _quiet(state)
    comes = _who_comes(state, held)
    if comes is None:
        raise Rejected("nobody the character knows is Friendly or Trusted yet")
    if held.way(2):
        asked = trust.known(state, args.who)
        if asked.id not in {n.id for n in friends(state)}:
            raise Rejected(f"choose one of: {', '.join(n.name for n in friends(state))}")
        comes = asked
    elif args.who.strip().casefold() != comes.name.casefold():
        raise Rejected(f"the one who turns up is {comes.name}")
    helps = _plain(args.what, "how they help")
    keep(sim, held, {"last": comes.name}, f"{comes.name} turns up. {helps}")
    talent_limits.spend(sim, held)
    return f"{comes.name} turns up and helps with no roll: {helps}."


def _leaves(sim: Simulation, held: Held, args: UseFeat) -> str:
    from pantheon.engine import tools  # It imports this module.

    state, data = sim.state, sim.rules.data
    _quiet(state)
    where, when = _plain(args.who, "what it is left on"), _plain(args.what, "what sets it off")
    skill, waiting = skill_data(state, data, args.skill), kept(state, held).get("spells", [])
    if skill is None or skill.id not in state.usable_skills or skill.pool is None:
        raise Rejected("skill must be one on the sheet that has a price")
    tools.leave_skill(sim, skill)
    most = 2 if held.way(1) else 1
    row = {"skill": skill.id, "name": skill.name, "on": where, "when": when, "place": state.place}
    faded = [s["name"] for s in waiting[: max(0, len(waiting) + 1 - most)]]
    keep(sim, held, {"spells": [*waiting, row][-most:]}, f"{skill.name} waits on {where}, until {when}")
    talent_limits.spend(sim, held)
    gone = f" {faded[0]}, which was left before, fades." if faded else ""
    return f"{skill.name} waits on {where} and goes off when {when}.{gone}"


def _goes_off(sim: Simulation, held: Held, args: UseFeat) -> str:
    state, waiting = sim.state, kept(sim.state, held).get("spells", [])
    said = args.skill.strip().casefold()
    at = next(
        (
            i
            for i, s in enumerate(waiting)
            if said in (s["skill"], s["name"].casefold(), s["on"].casefold(), "")
        ),
        None,
    )
    if at is None:
        raise Rejected(
            f"left and waiting: {', '.join(f'{s["skill"]} on {s["on"]}' for s in waiting) or 'nothing'}"
        )
    spell, does = waiting[at], _plain(args.what, "what it does")
    by = _plain(args.who, "who or what set it off") if held.way(2) else ""
    known = f". {by} set it off" if by else ""
    keep(
        sim,
        held,
        {"spells": [s for i, s in enumerate(waiting) if i != at] or None},
        f"{spell['name']} goes off on {spell['on']}: {does}{known}",
    )
    if state.fight is None and spell["place"] == state.place:  # A fight that starts here can build on it.
        done = {"purpose": "left", "target": spell["on"], "outcome": "success"}
        sim.emit("spell_worked", {**done, "skill": spell["skill"], "turn": sim.turn})
    return f"{spell['name']} works with no roll: {does}{known}."


def _plan(sim: Simulation, held: Held, args: UseFeat) -> str:
    """Far Eye, way 1: what someone plans."""
    _quiet(sim.state)
    _once_a_day(sim.state, held)
    who, plans = _plain(args.who, "whose plan it is"), _plain(args.what, "what they plan to do next")
    keep(sim, held, {"day": sim.state.day}, f"{who} plans this next: {plans}")
    return f"{who} means to do this next, and it is true: {plans}."


def _asks_shade(sim: Simulation, held: Held, args: UseFeat) -> str:
    """Grave Gleaner, way 2: one question to a shade, once a day."""
    _quiet(sim.state)
    _once_a_day(sim.state, held)
    who, told = _plain(args.who, "whose shade it is"), _plain(args.what, "what it answers")
    keep(sim, held, {"day": sim.state.day}, f"the shade of {who} answers truly: {told}")
    return f"The shade of {who} answers truly: {told}."


def _backs_down(sim: Simulation, held: Held, args: UseFeat) -> str:
    """Stare Down, way 1: one person gives way, once a day."""
    _quiet(sim.state)
    _once_a_day(sim.state, held)
    who, does = _plain(args.who, "who backs down"), _plain(args.what, "what they do instead")
    keep(sim, held, {"day": sim.state.day}, f"{who} backs down: {does}")
    return f"{who} backs down with no roll: {does}."


def _holds(sim: Simulation, held: Held, args: UseFeat) -> str:
    """Party Tricks, way 2: an everyday spell holds someone for a moment, once a day."""
    state, data = sim.state, sim.rules.data
    _quiet(state)
    _once_a_day(state, held)
    skill = skill_data(state, data, args.skill)
    if skill is None or skill.id not in state.usable_skills or skill.form != "shape":
        raise Rejected(f"{held.label} takes an everyday spell with no use in a fight, named in skill")
    who, how = _plain(args.who, "who or what it holds"), _plain(args.what, "how it holds them")
    keep(sim, held, {"day": state.day}, f"{skill.name} holds {who}: {how}")
    return f"{skill.name} holds {who} for a minute, with no roll: {how}."


# By what `use_feat` calls it.
USES: dict[str, Use] = {
    "rumour": Use(RUMOUR, 0, _rumour),
    "want": Use(WANT, 0, _want),
    "friend": Use(FRIEND, 0, _friend),
    "leave_spell": Use(SPELL, 0, _leaves),
    "spell_goes_off": Use(SPELL, 0, _goes_off),
    "plan": Use("foresight", 1, _plan),
    "shade": Use("shade", 2, _asks_shade),
    "backs_down": Use("once:cow", 1, _backs_down),
    "holds": Use("once:trick", 2, _holds),
}
# The Talents that `use_feat` belongs to, and the way each needs: the list of tools has no game data to ask.
_ITS_TOOL = {
    "start_a_rumour": 0,
    "what_they_want": 0,
    "friend_in_need": 0,
    "leave_a_spell": 0,
    "far_eye": 1,
    "grave_gleaner": 2,
    "stare_down": 1,
    "party_tricks": 2,
}


def has_tool(state: GameState) -> bool:
    return any(not (way := _ITS_TOOL.get(t.id, -1)) or way in t.ways for t in state.held_talents)


def _of_key(state: GameState, data: GameData, key: str, way: int) -> Held | None:
    kind = key.partition(":")[0]
    mine = [t for t in working(state, data, kind) if t.row.rule_key == key]
    return next((t for t in mine if not way or t.way(way)), None)


def use(sim: Simulation, args: UseFeat) -> dict[str, Any]:
    asked, state, data = USES[args.use], sim.state, sim.rules.data
    if asked.key in S3D_KINDS and args.use != "spell_goes_off":
        held: Held | None = talents.ready(state, data, asked.key)
    else:
        held = _of_key(state, data, asked.key, asked.way)
    if held is None:
        raise Rejected("nothing the character has does this")
    return {"summary": asked.does(sim, held, args)}


# An hour for a price, and the first skill after a short rest ------------------------------------------------


def takes_time(state: GameState, data: GameData) -> Held:
    """Take Your Time, or Rejected: a skill outside a fight can be paid for with an hour now."""
    held = one(state, data, TIME)
    if held is None:
        raise Rejected("only the feat Take Your Time pays with an hour")
    if state.in_trial:
        raise Rejected("a Trial gives nobody an hour")
    return held


def spend_hour(sim: Simulation, skill: Skill) -> None:
    held = takes_time(sim.state, sim.rules.data)
    calm = ", and nothing disturbs it" if held.way(2) else ""
    pass_time(sim, HOUR, "minutes", f"{held.label}: {skill.name} takes an hour{calm}")


def hour_bonus(state: GameState, data: GameData, paid: bool) -> list[tuple[str, int]]:
    held = one(state, data, TIME) if paid else None
    return [(held.label, HOUR_BONUS)] if held is not None and held.way(1) else []


def first_free(state: GameState, data: GameData, skill: Skill) -> Held | None:
    """A free first cast, way 2: after a short rest, the first skill with a price used outside a fight."""
    held = talent_ways.grew(state, data, "first_cast_free", 2)
    if held is None or state.fight is not None or skill.pool is None:
        return None
    return held if kept(state, held).get("rested") else None


def _rested(sim: Simulation) -> None:
    """What some that have grown gain from a short rest."""
    state, data = sim.state, sim.rules.data
    for kind, way in (("first_cast_free", 2), ("own_start", 1)):
        held = talent_ways.grew(state, data, kind, way)
        if held is not None and not kept(state, held).get("rested"):
            keep(sim, held, {"rested": 1})


def spend_rested(sim: Simulation, held: Held, tag: str = "") -> None:
    keep(sim, held, {"rested": None}, tag)


# A short rest, and one that takes no time -------------------------------------------------------------------


def short_rest(sim: Simulation, reason: str, quick: bool = False) -> None:
    """What a short rest gives. `quick`: Quick Recovery's, which counts as none and takes no time."""
    from pantheon.engine import limits, own  # They read rules that read the Talents.

    state, data = sim.state, sim.rules.data
    short, more = data.rewards.short_rest, own.short_rest(state, data)  # D-218.
    hp, mana, stamina = (
        math.ceil(full * (percent + more[pool]) / 100)
        for pool, full, percent in (
            ("hp", state.max_hp, short.hp_percent),
            ("mana", state.max_mana, short.mana_percent),
            ("stamina", state.max_stamina, short.stamina_percent),
        )
    )
    given = {
        "hp": min(state.wounds, hp),
        "mana": min(max(state.mana_spent, 0), mana),
        "stamina": min(max(state.stamina_spent, 0), stamina),
    }
    sim.emit("short_rested", {**given, "reason": reason, **({"quick": True} if quick else {})})
    own.short_rested(sim)
    _rested(sim)
    if talent_ways.grew(state, data, "push_luck", 1) is not None:  # D-257.
        limits.after_rest(sim)


def fight_over(sim: Simulation) -> None:
    """Read before the fight is gone: when it ended, for Quick Recovery."""
    held = one(sim.state, sim.rules.data, REST)
    if held is not None:
        keep(sim, held, {"fought": sim.state.minutes})


def can_recover(state: GameState, data: GameData) -> bool:
    held = one(state, data, REST)
    if held is None or state.fight is not None or talent_limits.refusal(state, held) is not None:
        return False
    fought = kept(state, held).get("fought")
    return fought is not None and state.minutes - int(fought) <= AFTER_FIGHT


def recover(sim: Simulation) -> None:
    """Quick Recovery: `session talent recover`."""
    from pantheon.engine import companion  # It imports what imports this module.

    state, data = sim.state, sim.rules.data
    held = talents.ready(state, data, REST)
    if state.fight is not None:
        raise Rejected(f"{held.label} works right after a fight, not in one")
    if not can_recover(state, data):
        raise Rejected(f"{held.label} works right after a fight")
    talent_limits.spend(sim, held)
    keep(sim, held, {"fought": None})
    short_rest(sim, held.label, quick=True)
    if held.way(1) and (better := companion.tend(sim)):
        keep(sim, held, {}, better.rstrip("."))
    if held.way(2):
        _ends_worst(sim, held)


def _ends_worst(sim: Simulation, held: Held) -> None:
    """Way 2: exhaustion ends, or else one strain."""
    state = sim.state
    ends = [("exhaustion", None)] if state.exhausted else [(f"{s} strain", s) for s in sorted(state.strains)]
    if ends:
        what, stat = ends[0]
        tag = f"{held.label}: the {what} ends"
        gone = {"effect": REST, "skill": REST, "tag": tag, "ended": what, "stat": stat}
        sim.emit("backlash_cleansed", gone)


# Harm, and cures --------------------------------------------------------------------------------------------


def stands(sim: Simulation) -> bool:
    """A last stand, way 2: once a day, harm outside a fight that would bring the character down does not."""
    held = talent_ways.grew(sim.state, sim.rules.data, "last_stand", 2)
    if held is None or used_today(sim.state, held):
        return False
    keep(sim, held, {"day": sim.state.day}, "you stay up with 1 HP")
    return True


@dataclass(frozen=True)
class Cure:
    """A Mend that is for something other than the character's own HP and Injuries."""

    held: Held
    what: str
    person: Npc | None = None
    beside: bool = False  # It is the companion, or the beast, at the character's side.


def cure_for(state: GameState, data: GameData, target: str) -> Cure:
    """What a clean Mend with this target would cure, or Rejected. Way 1: someone else. Way 2: a poison or an
    illness of the character's own."""
    from pantheon.engine import companion  # It imports what imports this module.

    held = next((t for t in working(state, data, "cure") if t.way(1) or t.way(2)), None)
    if held is None:
        raise Rejected("a Mend outside a fight heals the caster: target self")
    if held.own.cured_on is not None and state.day - held.own.cured_on < int(held.params["days"]):
        raise Rejected(f"{held.label} has cured someone too lately")
    person, side = trust.find(state, target), companion.beside(state)
    near = side is not None and side.name.casefold() == target.strip().casefold()
    if person is not None or near:
        if not held.way(1):
            raise Rejected("a Mend outside a fight heals the caster: target self")
        if person is not None and person.gone:
            raise Rejected(f"{person.name} is out of reach")
        name = person.name if person is not None else target.strip()
        return Cure(held, name, person, near)
    if not held.way(2):
        raise Rejected("target must be self, or a known person by name")
    return Cure(held, _plain(target, "the poison or the illness"))


def cured(sim: Simulation, cure: Cure) -> str:
    """It worked: the Talent's cure is spent on them, or on it."""
    from pantheon.engine import companion

    if cure.person is None and not cure.beside:
        said = f"{cure.what} is cured"
        sim.emit("talent_cured", {"talent": cure.held.id, "tag": f"{cure.held.label}: {said}"})
        return f"{said[0].upper()}{said[1:]}."
    npc = {"npc": cure.person.id} if cure.person is not None else {}
    tag = f"{cure.held.label}: {cure.what} is well again"
    sim.emit("talent_cured", {"talent": cure.held.id, **npc, "tag": tag})
    side = companion.hurt_beside(sim.state) if cure.beside else None
    if side is not None:
        sim.emit("companion_tended", {**side.tag, "until": sim.state.day})
    return f"{cure.what} is cured of one Injury, poison or illness."


# The player's own command: `session talent <word>` ----------------------------------------------------------


def _forget_flaw(sim: Simulation, held: Held) -> None:
    """A Useful Curse, way 1: the flaw and what comes with it are off for an hour, once a day."""
    state = sim.state
    _quiet(state)
    _once_a_day(state, held)
    if not state.skill_notes.get(held.kind, {}).get("curse"):
        raise Rejected("no flaw has been chosen yet")
    until = state.minutes + HOUR
    keep(sim, held, {"day": state.day, "off": until}, "the flaw is off for an hour, with what it gives")


def flaw_off(state: GameState, data: GameData) -> bool:
    held = talent_ways.grew(state, data, "useful_curse", 1)
    return held is not None and state.minutes < int(kept(state, held).get("off", 0))


def _which_is_false(sim: Simulation, held: Held) -> None:
    """Half Right, way 1: once a day, which of the last two things was the false one."""
    state = sim.state
    _once_a_day(state, held)
    if not state.half_truths:
        raise Rejected("you have not been told two things yet")
    false = state.half_truths[-1].false
    if false in kept(state, held).get("known", []):
        raise Rejected("you know already which of the last two is false")
    known = [*kept(state, held).get("known", []), false][-_SHOWN:]
    keep(sim, held, {"day": state.day, "known": known}, f"this one is false: {false}")


def known_false(state: GameState, data: GameData) -> list[str]:
    held = talent_ways.grew(state, data, "half_right", 1)
    return list(kept(state, held).get("known", [])) if held is not None else []


def _look_around(sim: Simulation, held: Held) -> None:
    """Green Thumb, way 1: what a gathering here and today would bring is drawn now, and shown."""
    from pantheon.engine import professions  # It asks this module.

    state, data = sim.state, sim.rules.data
    _quiet(state)
    gathering, _ = professions.gathering_for(state, data)
    if seen(state, data) is not None:
        raise Rejected("you have looked here today")
    finds = professions.draw(sim, gathering, professions.most_found(state, data))
    names = [item.name if (item := data.item_of(i)) is not None else i for i in finds]
    where = {"finds": finds, "place": state.place or "", "day": state.day}
    keep(sim, held, where, f"here today you would find, in this order: {', '.join(names)}")


def seen(state: GameState, data: GameData) -> list[str] | None:
    """What the character has seen that grows here today, if they looked."""
    held = talent_ways.grew(state, data, "choose_find", 1)
    notes = kept(state, held) if held is not None else {}
    here = notes.get("day") == state.day and notes.get("place") == (state.place or "")
    return list(notes.get("finds") or []) if here else None


def picked(sim: Simulation) -> None:
    """It has been gathered."""
    held = talent_ways.grew(sim.state, sim.rules.data, "choose_find", 1)
    if held is not None and kept(sim.state, held).get("finds"):
        keep(sim, held, {"finds": None})


def _other_guest(sim: Simulation, held: Held) -> None:
    """Guest in the Blood, way 1: the other of the two that came after the full rest."""
    _quiet(sim.state)
    other = kept(sim.state, held).get("other")
    if not other:
        raise Rejected("no other guest is waiting; two come after each full rest")
    keep(sim, held, {"other": None})
    sim.emit("guest_arrived", {**other, "name": held.label})


# The words, the kind each is for, and the way it must have grown (0: it always can).
_WORDS: dict[str, tuple[str, int, Callable[[Simulation, Held], None]]] = {
    "off": ("useful_curse", 1, _forget_flaw),
    "false": ("half_right", 1, _which_is_false),
    "finds": ("choose_find", 1, _look_around),
    "guest": ("guest", 1, _other_guest),
}


def command(sim: Simulation, wanted: str) -> bool:
    """Do what the word asks, or say that it is for another Talent."""
    state, data = sim.state, sim.rules.data
    if wanted == "recover":
        recover(sim)
        return True
    kind, way, does = _WORDS.get(wanted, ("", 0, None))
    held = talent_ways.grew(state, data, kind, way) if does is not None else None
    if held is None or does is None:
        return False
    does(sim, held)
    return True


# A full rest ------------------------------------------------------------------------------------------------


def after_rest(sim: Simulation) -> None:
    """What a short rest had readied is gone."""
    for held in working(sim.state, sim.rules.data, "first_cast_free", "own_start"):
        if kept(sim.state, held).get("rested"):
            spend_rested(sim, held)


# What the narrator reads, and the sheet ---------------------------------------------------------------------


def _record(use: str) -> str:
    return f"Record it with use_feat, use: {use}."


def lines(state: GameState, data: GameData, held: Held) -> list[str]:
    """The narrator's due material for one Talent: what it left in the world, and what it can do now."""
    left = _left_lines(state, held)
    if state.fight is not None:
        told = held.kind == WANT and held.way(1) and talent_limits.refusal(state, held) is None
        return [*left, _WANT_READY.format(name=held.label, who="a foe here", also="")] if told else left
    if held.kind in S3D_KINDS and talent_limits.refusal(state, held) is not None:
        return left
    return left + _ready(state, data, held)


_WANT_READY = (
    "{name} is ready: when the player calls on it, tell what {who} wants most right now{also}. It is true, "
    "it needs no roll, and it is one plain thing. Record it with use_feat, use: want."
)


def _left_lines(state: GameState, held: Held) -> list[str]:
    notes, name, found = kept(state, held), held.label, []
    for r in notes.get("rumours", []):
        by = f" {r['from']} is taken for its source." if r["from"] else ""
        now = "believe" if state.day >= r["by"] else f"hear, and by {day_and_month(r['by'])} believe,"
        also = ", and in the next town," if held.way(2) else ""
        found.append(f"{name}: people in {r['town']}{also} {now} this: {r['says']}.{by}")
    for w in notes.get("wants", []):
        fears = f" and most fears to lose {w['fears']}" if w["fears"] else ""
        found.append(f"{name}: the character knows that {w['who']} most wants {w['wants']}{fears}.")
    for s in notes.get("spells", []):
        who = " Say who or what set it off: the character knows at once." if held.way(2) else ""
        found.append(
            f"{name}: {s['name']} waits on {s['on']}. The moment {s['when']}, it goes off with no roll.{who} "
            + _record("spell_goes_off")
        )
    heard = notes.get("heard")
    if heard and state.day - heard["day"] in (0, 1):
        when = "by tomorrow" if state.day == heard["day"] else "today"
        found.append(f"{name}: {when}, people who were not there have heard it and agree: {heard['what']}.")
    return found


def _ready(state: GameState, data: GameData, held: Held) -> list[str]:
    name, today = held.label, used_today(state, held)
    match held.row.rule_key:
        case "take_time":
            calm = " Nothing attacks or interrupts that hour." if held.way(2) else ""
            return [
                f"{name}: outside a fight, a skill costs an hour and no mana or stamina when the player "
                f"says so (pay_with_time: true).{calm}"
            ]
        case "rumour" if jobs.town_of(state, data) is not None:
            who = " The player may name someone as its source (who)." if held.way(1) else ""
            return [
                f"{name} is ready: when the player starts a rumour in this town, people believe it "
                f"within three days.{who} {_record('rumour')}"
            ]
        case "want":
            also = ", and what they most fear to lose (more)" if held.way(2) else ""
            return [_WANT_READY.format(name=name, who="a person", also=also)]
        case "friend" if (comes := _who_comes(state, held)) is not None:
            who = f"{comes.name} turns up"
            if held.way(2):
                able = ", ".join(n.name for n in friends(state)[:6])
                who = f"the one the player names turns up ({able})"
            return [
                f"{name} is ready: when the character is in trouble outside a fight and the player calls "
                f"on it, {who} and gets them out of it or helps with one thing, with no roll. "
                + _record("friend")
            ]
        case "leave_spell":
            return [
                f"{name} is ready: the player may leave a skill on a door, an object or a place (who) and "
                f"say what sets it off (what). It is paid for now. {_record('leave_spell')}"
            ]
        case "foresight" if held.way(1) and not today:
            return [
                f"{name}: once today, when the player asks, tell what a person here plans to do next. It is "
                f"true. {_record('plan')}"
            ]
        case "shade" if held.way(2) and not today:
            return [
                f"{name}: once today, the player may ask the shade of someone who died here one question. It "
                f"answers truly. {_record('shade')}"
            ]
        case "once:cow" if held.way(1) and not today:
            return [
                f"{name}: once today, when the player calls on it, one person backs down with no roll. "
                + _record("backs_down")
            ]
        case "once:trick" if held.way(2) and not today:
            return [
                f"{name}: once today, when the player calls on it, an everyday spell holds one person or "
                f"thing for a minute, with no roll. {_record('holds')}"
            ]
        case "innate" if held.way(2):
            return [f"{name}: the character can take one other person along, or let them do it instead."]
        case "two_rivers" if held.way(2):
            one_, two = (data.affinities.label(a) for a in talent_ways.rivers(state, data))
            return [f"{name}: the character can do with {two} what an everyday {one_} spell does, and back."]
    return []


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the sheet adds to the rule, with a space in front: what waits, and the word of a command."""
    notes, today = kept(state, held), used_today(state, held)
    ways, kind = held.own.ways, held.kind
    if kind == REST and can_recover(state, data):
        return " You can recover now."
    if kind == SPELL and (spells := notes.get("spells")):
        return " Left now: " + "; ".join(f"{s['name']} on {s['on']}" for s in spells) + "."
    if kind == "first_cast_free" and notes.get("rested"):
        return " Your next skill outside a fight is free."
    if kind == "own_start" and notes.get("rested"):
        return " Your next fight starts one more step in."
    if kind == "guest" and notes.get("other"):
        return f" Waiting instead: {data.affinities.label(notes['other']['affinity'])}."
    if kind == "useful_curse" and flaw_off(state, data):
        return " It is off now."
    daily = {"foresight": 1, "shade": 2, "last_stand": 2, "useful_curse": 1, "half_right": 1}
    way = {"once:cow": 1, "once:trick": 2}.get(held.row.rule_key, daily.get(kind, 0))
    if way in ways and state.fight is None:
        return " Used outside a fight today." if today else " Ready outside a fight."
    return ""
