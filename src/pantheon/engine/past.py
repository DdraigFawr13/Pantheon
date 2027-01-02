"""Past characters live on (MF.S11, D-179): retiring one, the short record an ended one leaves, and what the
next game makes of it: word of them, one meeting or a grave, and one small gift.

The player alone retires a character and picks who came before; neither is a narrator tool. A new game copies
the record into its own first events and never reads the old save again. Every number is in
`world/data/past.yaml`, and nothing here rolls.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, jobs, mixes, trust
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.progression import rank_cap
from pantheon.engine.state import START_REGION, START_SHRINE, GameState, Npc, PastCharacter, PastRecord
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, PastRules


def _rules(data: GameData) -> PastRules:
    if data.past is None:
        raise Rejected("nobody from an earlier game lives in this world")
    return data.past


# Ending a story while the character lives.


def retire(sim: Simulation) -> None:
    refuse_retiring(sim.state)
    sim.emit("retired", {"name": sim.state.name})


def refuse_retiring(state: GameState) -> None:
    if not state.created:
        raise Rejected("there is no character to retire")
    if state.dead:
        raise Rejected(f"{state.name} is dead; that story has already ended")
    if state.retired:
        raise Rejected(f"{state.name} is already retired")
    if state.fight is not None:
        raise Rejected("nobody retires in the middle of a fight")


def unretire(sim: Simulation) -> None:
    if not sim.state.retired:
        raise Rejected(f"{sim.state.name} is not retired")
    sim.emit("unretired", {"name": sim.state.name})


def retire_terms(state: GameState, data: GameData) -> str:
    """What retiring now would mean, before the player says yes."""
    left = _leaves(record(state, data, ended="retired"), data)
    asks = f"Retire {state.name} at {_standing(state)}?"
    if left:
        return f"{asks} A new character can seek them out and learn one lesson in {_skill_name(data, left)}."
    if state.steps < _rules(data).gift_from:
        below = f"Below {'Renown' if state.unwritten else 'Level'} {_rules(data).gift_from}, a"
        return f"{asks} {below} new character can hear of them but gets no lesson."
    return (
        f"{asks} A new character can hear of them but gets no lesson: they have no everyday skill to teach."
    )


# The record.


def record(state: GameState, data: GameData, ended: str = "") -> PastRecord:
    """An ended character as a later game may read them. The fields are `PastRecord`'s, and nothing else."""
    ended = ended or ("dead" if state.dead else "retired" if state.retired else "")
    if not state.created or not ended:
        raise Rejected("only a character who died for good or was retired leaves a record")
    return PastRecord.model_validate(
        {
            "name": state.name,
            "people": state.people,
            "ended": ended,
            "age": state.age,
            "flaw": state.flaw,
            "class_id": state.class_id,
            "path": state.path,
            "affinities": dict(state.affinities) if state.ruleset == "affinity" else {},
            "mix": dict(state.mix),
            "unwritten": state.unwritten,
            "level": state.level,
            "renown": state.renown,
            "tier": state.tier,
            "titles": list(state.titles),
            "vows_kept": len(state.vows_kept),
            "town": _last_town(state, data),
            "skill": _best_skill(state, data),
        }
    )


def _last_town(state: GameState, data: GameData) -> str:
    """Where their home stands, else the town they are in, else one of the region they are in."""
    if state.home is not None:
        return state.home.town
    here = jobs.town_of(state, data)
    towns = data.jobs.towns if data.jobs is not None else ()
    near = (t for t in towns if (p := data.regions.place_of(t)) is not None and p.region == state.region)
    return here or (START_SHRINE if state.region == START_REGION else next(near, START_SHRINE))


def _best_skill(state: GameState, data: GameData) -> str | None:
    """Their highest everyday skill; training toward the next rank, then the canon order, settle a tie."""
    ranked = [s for s in data.everyday_ids() if state.skills.get(s, 0) > 0]
    return max(ranked, key=lambda s: (state.skills[s], state.skill_progress.get(s, 0)), default=None)


def begin(sim: Simulation, who: PastRecord) -> None:
    """Give a new game its one past character, at creation only."""
    data = sim.rules.data
    _rules(data)
    if sim.turn != 0 or not sim.state.created or sim.state.past is not None:
        raise Rejected("a past character is picked once, when the character is made")
    if data.regions.place_of(who.town) is None or who.people not in {p.id for p in data.peoples}:
        raise Rejected(f"{who.name} comes from a world this game does not know")
    sim.emit("past_character_set", who.model_dump(mode="json"))


# Who they were, in words.


def _skill_name(data: GameData, skill: str) -> str:
    return next((s.name for s in data.everyday_skills if s.id == skill), skill)


def _town_name(data: GameData, town: str) -> str:
    place = data.regions.place_of(town)
    return place.name if place is not None else town


def _standing(who: GameState | PastRecord) -> str:
    return f"Renown {who.renown}" if who.unwritten else f"Level {who.level}"


def _calling(who: PastRecord, data: GameData) -> str:
    known = data.class_of(who.class_id)
    return known.name if known is not None else mixes.name(data, who.mix) or "adventurer"


def _leaves(who: PastRecord, data: GameData) -> str | None:
    """The everyday skill their gift is in, or None when they leave only a name and a story."""
    steps = who.renown if who.unwritten else who.level
    return who.skill if steps >= _rules(data).gift_from else None


def summary(who: PastRecord, data: GameData) -> str:
    """One line for the new-character form."""
    people = next((p.name for p in data.peoples if p.id == who.people), who.people).removesuffix("s")
    skill = _leaves(who, data)
    if skill is None:
        gives = "Leaves a name and a story."
    elif who.ended == "retired":
        gives = f"Can teach one lesson in {_skill_name(data, skill)}."
    else:
        gives = f"Their grave holds a charm for {_skill_name(data, skill)}."
    fate = "Retired" if who.ended == "retired" else "Died"
    return f"{people} {_calling(who, data)}, {_standing(who)}. {fate}. {gives}"


def person_line(state: GameState, data: GameData, person: Npc) -> str:
    """The line under a past character in the People list, or nothing for anyone else."""
    who = state.past
    if who is None or who.npc != person.id:
        return ""
    lived = f"Lived about {_rules(data).years} years before you."
    skill = _leaves(who, data)
    if skill is None:
        return lived
    name = _skill_name(data, skill)
    if who.gift is not None:
        return f"{lived} Taught you one lesson in {name}."
    wait = " once your own rank in it can rise" if _at_cap(state, data, skill) else ""
    return f"{lived} Can teach you one lesson in {name}{wait}."


# In the new game.


def refuse_joining(state: GameState, person: Npc) -> None:
    """They have had their adventures: never a companion, never a housemate."""
    if state.past is not None and state.past.npc == person.id:
        raise Rejected(f"{person.name} is retired and stays where they are")


def waiting(state: GameState) -> bool:
    """Word of them has come, and they still have something to give or to say."""
    who = state.past
    return who is not None and any(h.id == who.hook and not h.resolved for h in state.hooks)


def _reached(state: GameState, data: GameData, who: PastCharacter) -> bool:
    """Whether people here know of them: one town, its region, or everywhere, by their Tier."""
    rules, town = _rules(data), data.regions.place_of(who.town)
    if who.tier >= rules.everywhere_tier:
        return True
    if who.tier >= rules.region_tier:
        return town is not None and town.region == state.region
    return jobs.town_of(state, data) == who.town


def _busy(state: GameState) -> bool:
    return state.fight is not None or state.rift is not None or state.downed


def settle(sim: Simulation) -> None:
    """Before a turn is saved: word of them comes once, as a thread nothing presses."""
    state, data, who = sim.state, sim.rules.data, sim.state.past
    if who is None or data.past is None or who.hook is not None or sim.turn < data.past.word_turn:
        return
    if state.story_holds:  # A written story goes first (D-236).
        return
    if _busy(state) or state.dead or not state.offer_resolved or not _reached(state, data, who):
        return
    town, role = _town_name(data, who.town), _calling(who, data)
    if who.ended == "retired":
        told, extra = f"{who.name}, a retired {role}, lives in {town}", {"who": who.name}
    else:
        told, extra = f"{who.name}, {role}, lies buried in {town}", {}
    source = "who came before"
    hook = add_engine_hook(sim, told, f"when the character seeks them in {town}", source, past=True, **extra)
    sim.emit("past_word_came", {"name": who.name, "set": {"hook": hook}})


def _at_cap(state: GameState, data: GameData, skill: str) -> bool:
    return state.skills.get(skill, 0) >= rank_cap(state, data, skill_data(state, data, skill))


def meet(sim: Simulation, reason: str) -> dict[str, Any]:
    """The scene has brought the character to them, or to their grave: they leave what they leave."""
    state, data, who = sim.state, sim.rules.data, sim.state.past
    if who is None or not waiting(state):
        raise Rejected("no past character is waiting to be found")
    if _busy(state):
        raise Rejected("not in a fight, inside a rift or while Downed")
    if jobs.town_of(state, data) != who.town:
        raise Rejected(f"{who.name} is in {_town_name(data, who.town)}, and the character is not")
    if not reason.strip():
        raise Rejected("say how the character came to them")
    skill = _leaves(who, data)
    if who.ended == "dead":
        sim.emit("past_visited", {"name": who.name, "ended": "dead", "set": {"visited": True}})
        return _finish(
            sim, {"grave": who.name, **({"keepsake": _keepsake(sim, who, skill)} if skill else {})}
        )
    person = next((n for n in state.npcs if n.id == who.npc), None)
    if person is not None and skill is not None:  # A second visit is only ever for the lesson.
        trust.known(state, person.name)
        if _at_cap(state, data, skill):
            raise Rejected(f"the lesson in {skill} waits: the character's own rank cannot rise yet")
        if person.disposition in ("wary", "hostile"):
            raise Rejected(f"{person.name} is {person.disposition} and teaches the character nothing")
    met: dict[str, Any] = {"met": who.name}
    if person is None:
        _introduce(sim, who)
    if skill is None:
        return _finish(sim, {**met, "note": "They leave a name and a story, and teach nothing."})
    if skill in state.forgotten:  # A Skill for a Life (D-207).
        return _finish(
            sim, {**met, "note": f"They would teach {skill}, but the character gave it up for good."}
        )
    if _at_cap(state, data, skill):
        return {**met, "note": f"A lesson in {skill} waits until the character's own rank in it can rise."}
    rank = min(
        state.skills.get(skill, 0) + _rules(data).lesson_ranks,
        rank_cap(state, data, skill_data(state, data, skill)),
    )
    rarity = state.skill_rarity.get(skill, "common")
    sim.emit("skill_gained", {"skill": skill, "rank": rank, "rarity": rarity, "from_past": who.name})
    sim.emit("past_gift_given", {"name": who.name, "set": {"gift": "lesson"}})
    return _finish(sim, {**met, "lesson": skill, "rank": rank, **affinity.offer_carry(sim)})


def _finish(sim: Simulation, result: dict[str, Any]) -> dict[str, Any]:
    assert sim.state.past is not None
    sim.emit("hook_closed", {"hook_id": sim.state.past.hook, "reason": "the past character was found"})
    return result


def _introduce(sim: Simulation, who: PastCharacter) -> None:
    npc = "past_" + ("_".join(who.name.lower().split()) or "character")
    sim.emit(
        "npc_introduced",
        {
            "id": npc,
            "name": who.name,
            "role": f"retired {_calling(who, sim.rules.data)}",
            "tier": who.tier,
            "disposition": "neutral",
            "turn": sim.turn,
            "region": sim.state.region,
        },
    )
    sim.emit("past_visited", {"name": who.name, "ended": "retired", "set": {"visited": True, "npc": npc}})


def _keepsake(sim: Simulation, who: PastCharacter, skill: str) -> str:
    item = next(i for i in sim.rules.data.items if i.keepsake and i.check == skill)  # The loader checks it.
    sim.emit("item_changed", {"item": item.id, "quantity": 1, "reason": f"from the grave of {who.name}"})
    sim.emit("past_gift_given", {"name": who.name, "set": {"gift": "keepsake"}})
    return item.name


def lines(state: GameState, data: GameData) -> list[str]:
    """What the narrator reads: who they were, only where they can matter, and what is still to come."""
    who = state.past
    if who is None or data.past is None or _busy(state) or who.hook is None:
        return []
    here, met = jobs.town_of(state, data) == who.town, who.npc is not None
    if not waiting(state) and not (met and here):
        return []
    if not here and not _reached(state, data, who):
        return []
    town = _town_name(data, who.town)
    if who.ended == "retired":
        fate = f"about {who.age + data.past.years} years old, living quietly in {town}"
    else:
        fate = f"dead these {data.past.years} years and buried in {town}"
    named = (
        " The player's character was named after them; make plain which one is meant."
        if _namesake(state)
        else ""
    )
    out = f"Past character: {who.name}, {_calling(who, data)}, Tier {who.tier}, {fate}.{named}"
    if not here:
        return [f"{out} People here may speak of them; the player may ignore it."]
    traits = [f"Flaw: {who.flaw}"] if who.flaw else []
    titles = [t.name for t in data.titles if t.id in who.titles]
    traits += [f"Remembered as {', '.join(titles)}"] if titles else []
    traits += ["Known for keeping their vows"] if who.vows_kept else []
    if traits:
        out += "".join(f" {t.rstrip('.')}." for t in traits)
    if waiting(state):
        out += (
            " When the scene brings the character to them, call meet_past_character: it says what they "
            "leave. Until then promise nothing, and the player may ignore them."
        )
    return [f"{out} They tell of old days only in general; invent no event of this year's world for them."]


def _namesake(state: GameState) -> bool:
    return state.past is not None and state.past.name.casefold() == state.name.casefold()
