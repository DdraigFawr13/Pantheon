"""People written in advance to meet and win over (MF.S6d, D-184), from `world/companions/`.

Word comes that one is near, as a thread nothing presses; the narrator brings them in with `introduce_npc`,
and the engine records their written card. From then on they are a person like any other, with a longer story
(`engine/own_story.py`). Until word comes nothing names them: not the save, the page or the narrator's
material.
Every number is under `written` in `world/data/companions.yaml`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import first_names, jobs, own_story
from pantheon.engine.hooks import add_engine_hook, told_today
from pantheon.engine.state import GameState, Hook, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.names import name_words, same_name
from pantheon.world.schemas import GameData, WrittenPerson

MAX_TIERS_ABOVE = 1  # Word comes only of someone who could join; `companion.py` reads it too.


def card_of(data: GameData, person: Npc) -> WrittenPerson | None:
    return next((p for p in data.written_people if person.written and p.id == person.written), None)


def _unmet(state: GameState, data: GameData) -> list[WrittenPerson]:
    """The written people this game may still meet. One whose name someone here already has never comes."""
    names = [state.name, *(n.name for n in state.npcs)]
    names += [state.past.name] if state.past is not None else []
    taken, ids = [name_words(name) for name in names if name_words(name)], {n.id for n in state.npcs}
    return [
        p
        for p in data.written_people
        if p.id not in ids and not any(same_name(words, name_words(p.name)) for words in taken)
    ]


def _word(state: GameState) -> Hook | None:
    return next((h for h in state.hooks if h.written and not h.resolved), None)


def _town(state: GameState, data: GameData) -> str:
    town = jobs.town_of(state, data)
    place = data.regions.place_of(town) if town else None
    return place.name if place is not None else ""


# Meeting them.


def _named(state: GameState, data: GameData, name: str) -> WrittenPerson | None:
    """The unmet person this name, or part of theirs, means; a longer name is someone else's."""
    words = set(name_words(name))
    return next((p for p in _unmet(state, data) if words and words <= set(name_words(p.name))), None)


def card_for(state: GameState, data: GameData, name: str) -> tuple[WrittenPerson, Hook] | None:
    """The person the narrator brings in with this name and the word that led to them; None when the name is
    free for someone else. Before word, or away from the town, it is refused without saying whose it is."""
    person, word = _named(state, data, name), _word(state)
    if person is None:
        return None
    if word is None or word.written != person.id or jobs.town_of(state, data) != word.town:
        raise Rejected(f"{name} is taken in this world; choose another name")
    return person, word


def meet(sim: Simulation, person: WrittenPerson, word: Hook) -> dict[str, Any]:
    """Record their written card, not the narrator's guess, and close the word that led to them."""
    card = {
        "id": person.id,
        "name": person.name,
        "role": person.role,
        "tier": person.tier,
        "disposition": "neutral",
        "turn": sim.turn,
        "region": sim.state.region,
    }
    more = {"cares": person.cares, "cannot_stand": person.cannot_stand, "story": {"id": person.id}}
    sim.emit("npc_introduced", {**card, **more, "written": person.id})
    _close(sim, word, f"the character met {person.name}")
    return {**card, "canon": True, "note": f"{person.name} is canon: use this card"}


def _close(sim: Simulation, word: Hook, reason: str) -> None:
    sim.emit("hook_closed", {"hook_id": word.id, "reason": reason})
    sim.emit("written_word_closed", {"turn": sim.turn})


def protect(state: GameState, data: GameData, people: Sequence[str]) -> None:
    """Nobody fights someone they have yet to meet, whatever the story calls the foe."""
    for name in people:
        if _named(state, data, name) is not None:
            raise Rejected(f"{name} is taken in this world; choose another name")


def heard_only(state: GameState, hook: Hook) -> bool:
    """Word that ended with nobody met: nothing was settled. Only the last word of someone met led to them."""
    if not hook.written or not hook.resolved:
        return False
    last = max(h.id for h in state.hooks if h.written == hook.written)
    return hook.id != last or all(n.written != hook.written for n in state.npcs)


# At the end of a story turn.


def settle(sim: Simulation) -> None:
    """Word comes or goes stale, and the first step of someone met opens, or waits no longer."""
    state = sim.state
    if state.dead or state.fight is not None or state.rift is not None or state.downed:
        return
    _first_steps(sim)
    _hear(sim)


def _first_steps(sim: Simulation) -> None:
    state, rules = sim.state, sim.rules.data.companions
    if rules is None:
        return
    lasts = rules.written.first_step_lasts_turns
    for person in [n for n in state.npcs if n.written and not n.gone]:
        beside = state.companion is not None and state.companion.npc == person.id
        steps = [h for h in state.hooks if h.companion_step and h.who == person.name]
        waiting, tale = own_story.open_step(state, person), own_story.tale_of(sim.rules.data, person)
        if not steps and tale is not None:
            own_story.begin_step(sim, person, tale, 1)
        elif waiting is not None and not beside and sim.turn - waiting.turn >= lasts:
            # It opens again if they join.
            sim.emit("hook_closed", {"hook_id": waiting.id, "reason": "the moment passed"})


def _hear(sim: Simulation) -> None:
    state, data = sim.state, sim.rules.data
    if data.companions is None:
        return
    rules, open_word = data.companions.written, _word(state)
    if open_word is not None:
        if sim.turn - open_word.turn >= rules.word_lasts_turns:
            _close(sim, open_word, "they moved on")
        return
    if state.story_holds:  # A written story goes first (D-236).
        return
    closed = state.word_closed_turn
    if sim.turn < rules.first_word_turn or (closed is not None and sim.turn - closed < rules.word_gap_turns):
        return
    town = jobs.town_of(state, data)
    if town is None or not state.offer_resolved or state.offered_on or state.clash is not None:
        return
    person = _next(sim)
    if person is None:
        return
    told = f"{person.name}, {person.role}, is in {_town(state, data)}. {person.word}".rstrip(".")
    add_engine_hook(
        sim,
        told_today(sim, told),
        "when the character seeks them out",
        "word around town",
        who=person.name,
        written=person.id,
        town=town,
    )
    sim.emit("written_word", {"person": person.id})


def _next(sim: Simulation) -> WrittenPerson | None:
    """One picked at random of those this game has not heard of, else the one heard of longest ago."""
    state = sim.state
    near = [p for p in _unmet(state, sim.rules.data) if p.tier <= state.tier + MAX_TIERS_ABOVE]
    near = [p for p in near if not first_names.clashes(state, p.name)]  # D-240.
    fresh = [p for p in near if p.id not in state.written_heard]
    if fresh:
        return fresh[sim.rng.roll("companion", len(fresh)) - 1]
    return min(near, key=lambda p: state.written_heard.index(p.id), default=None)


# What the narrator reads.


def lines(state: GameState, data: GameData) -> list[str]:
    """Word of someone, how the ones met here talk, and a first step that waits with nobody along."""
    if state.fight is not None:
        return []
    out, word = [], _word(state)
    person = next((p for p in data.written_people if word is not None and p.id == word.written), None)
    if word is not None and person is not None and state.rift is None:
        told = f"Word of someone: {person.name}, {person.role}, Tier {person.tier}. {person.word}"
        if jobs.town_of(state, data) == word.town:
            out.append(
                f"{told} Voice: {person.voice}. Wants: {person.wants}. It is news, not a summons: let "
                "it come up once and leave the rest to the player. When a scene brings the character to "
                "them, introduce_npc with their name; the engine has their card."
            )
        else:
            place = data.regions.place_of(word.town)
            out.append(f"{told} They are in {place.name if place else word.town}; the player may ignore it.")
    held = state.companion
    for met in state.npcs:
        card = card_of(data, met)
        beside = held is not None and held.npc == met.id
        if card is None or met.gone or not (beside or met.region == state.region):
            continue
        out.append(f"{met.name}. Voice: {card.voice}. Wants: {card.wants}.")
        if not beside:  # `companion.lines` tells the step of someone who travels along.
            out += own_story.lines(state, data, met)
    return out


def person_rows(person: Npc) -> list[list[str]]:
    """What the People list adds for someone written in advance."""
    return [["Their story", "longer than most"]] if person.written else []
