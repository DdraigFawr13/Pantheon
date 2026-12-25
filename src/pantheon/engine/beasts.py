"""The character's bonded beast (MF.S6c, D-181): who gets one, its name, its tricks, and when it waits.

A beast has the companion's one place by the same rules (`engine/companion.py`); this module holds what only
a beast has. It is not a summon: a summon is a timed effect that ends with the fight, and a beast is part of
the character's life until it is lost.
"""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine import affinity, legend_people, trust
from pantheon.engine.companion import fit_beast, shape, style_of, tricks_of
from pantheon.engine.oaths import gifts_of
from pantheon.engine.state import Beast, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import BeastRules, Evolution, GameData, Trick

_NAME = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ '\-])*$")
_ARTICLE = re.compile(r"^(?:an?|the)\s+", re.IGNORECASE)


def a(kind: str) -> str:
    return f"{'An' if kind[:1].lower() in 'aeiou' else 'A'} {kind}"


def _rules(data: GameData) -> BeastRules:
    if data.companions is None or data.companions.beast is None:
        raise Rejected("no beast bonds in this build")
    return data.companions.beast


def _tricks(data: GameData) -> dict[str, Trick]:
    return {str(k): t for k, t in data.companions.tricks.items()} if data.companions is not None else {}


def entitled(state: GameState, data: GameData) -> bool:
    """A Wildkin or a class that evolved from it, an Oath's `companion` gift, a `beast_bond` Talent (D-207),
    or on the affinity rules a high enough Beast value or the skill that calls one (D-218)."""
    if data.companions is None or data.companions.beast is None:
        return False
    rules, cls = data.companions.beast, data.class_of(state.class_id)
    if cls is not None and (cls.from_class if isinstance(cls, Evolution) else cls.id) in rules.classes:
        return True
    if any(gift.kind == "companion" for _, gift in gifts_of(state, data)):
        return True
    if legend_people.beast_way(state, data) is not None:
        return True
    calls = rules.skill in state.skills
    return affinity.on(state) and (
        calls or state.affinity_values.get(rules.affinity, 0) >= rules.affinity_value
    )


def _too_soon(state: GameState, data: GameData) -> bool:
    rules = _rules(data)
    lost, refused = state.beast_lost_day, state.beast_refused_day
    return (lost is not None and state.day < lost + rules.after_loss_days) or (
        refused is not None and state.day < refused + rules.again_days
    )


def owed(state: GameState, data: GameData) -> bool:
    """Whether the story may bring the character a beast now."""
    waiting = state.beast is not None or state.beast_offer is not None
    return not waiting and entitled(state, data) and not _too_soon(state, data)


def _check_quiet(state: GameState) -> None:
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")


def offer(sim: Simulation, kind: str, way: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    if not entitled(state, data):
        raise Rejected("nothing in this character's class, Oaths, Talent or affinities bonds them to a beast")
    if state.beast is not None:
        raise Rejected(f"{state.beast.called} is already bonded to the character; one beast at a time")
    _check_quiet(state)
    others = (state.beast_offer, state.companion_offer, state.housemate_offer, state.vow_offer, state.clash)
    waits = any(o is not None for o in others) or state.story_offer is not None
    if waits or state.offered_on or not state.offer_resolved:
        raise Rejected("another offer waits for the player's answer first")
    if _too_soon(state, data):
        raise Rejected("too soon: another beast may come on a later day")
    kind = _ARTICLE.sub("", " ".join(kind.split()))
    if not 2 <= len(kind) <= 40 or not _NAME.match(kind):
        raise Rejected("kind is the animal in 2 to 40 letters, such as marsh wolf")
    way = legend_people.beast_way(state, data) or way  # The Talent's beast guards, whatever was asked.
    sim.emit("beast_offered", {"kind": kind.lower(), "way": way, "turn": sim.turn})
    return {"kind": kind.lower(), "note": "The game asks the player; never answer or name it for them."}


def answer(sim: Simulation, yes: bool) -> str:
    """The player's own yes or no. Returns the line the narrator is told."""
    state, waiting = sim.state, sim.state.beast_offer
    if waiting is None:
        raise Rejected("no beast is waiting for an answer")
    if not yes:
        sim.emit("beast_declined", {"kind": waiting.kind, "reason": "refused", "day": state.day})
        return f"[I let the {waiting.kind} go its own way. Narrate the moment.]"
    _check_quiet(state)
    payload = {"kind": waiting.kind, "way": waiting.way, "since_day": state.day}
    sim.emit("beast_bonded", {**payload, "beside": state.companion is None})
    return f"[The {waiting.kind} bonds with me. Narrate the moment.]"


def _own(state: GameState) -> Beast:
    if state.beast is None:
        raise Rejected("no beast is bonded to the character")
    return state.beast


def name(sim: Simulation, words: str) -> None:
    _own(sim.state)
    words = " ".join(words.split())
    if not 2 <= len(words) <= 40 or not _NAME.match(words):
        raise Rejected("a beast's name is 2 to 40 letters, with spaces, apostrophes or hyphens")
    if trust.find(sim.state, words) is not None:
        raise Rejected(f"someone the character knows is called {words}; pick another name")
    sim.emit("beast_named", {"name": words, "was": _own(sim.state).called})


def picks_left(state: GameState, data: GameData) -> int:
    """Tricks the character's level has earned the beast and the player has not picked."""
    if state.beast is None:
        return 0
    earned = sum(state.level >= level for level in _rules(data).trick_levels)
    return max(0, min(earned, len(_tricks(data))) - len(state.beast.tricks))


def _teachable(state: GameState, data: GameData) -> dict[str, Trick]:
    known = state.beast.tricks if state.beast is not None else []
    return {i: t for i, t in _tricks(data).items() if i not in known}


def teach(sim: Simulation, trick: str) -> None:
    beast, data = _own(sim.state), sim.rules.data
    if not picks_left(sim.state, data):
        raise Rejected(f"{beast.called} learns at levels {', '.join(map(str, _rules(data).trick_levels))}")
    found = _teachable(sim.state, data).get(trick)
    if found is None:
        raise Rejected(f"trick must be one of {sorted(_teachable(sim.state, data))}")
    sim.emit("beast_trick", {"trick": trick, "label": found.name, "text": found.text, "name": beast.called})


def wait(sim: Simulation) -> None:
    beast, held = _own(sim.state), sim.state.companion
    _check_quiet(sim.state)
    if held is None or not held.beast:
        raise Rejected(f"{beast.called} is already waiting")
    if held.search_until is not None:
        raise Rejected(f"{beast.called} is left behind; find it, or give up looking")
    sim.emit("beast_waits", {"name": beast.called})


def call(sim: Simulation) -> None:
    beast, held = _own(sim.state), sim.state.companion
    _check_quiet(sim.state)
    if held is not None:
        if held.beast:
            raise Rejected(f"{beast.called} is already with the character, or left behind")
        raise Rejected("someone is travelling with the character; part with them first")
    sim.emit("beast_called", {"name": beast.called, "day": sim.state.day})


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit: an offer from an earlier turn lapses. `story` is False for a player command."""
    waiting = sim.state.beast_offer
    if story and waiting is not None and waiting.turn < sim.turn and not sim.state.dead:
        sim.emit("beast_declined", {"kind": waiting.kind, "reason": "lapsed", "day": sim.state.day})


def check_bonus(state: GameState, data: GameData, category: str | None) -> list[tuple[str, int]]:
    """Good Nose: a trick that helps one kind of check, while the beast is beside the character and fit."""
    if category is None or fit_beast(state) is None:
        return []
    return [(t.name, t.check_bonus) for t in tricks_of(state, data) if t.check == category]


# What the player, the page and the narrator read.


def offer_choices(state: GameState, data: GameData) -> list[tuple[str, str, str]]:
    """The open offer and any trick to pick, as the player's choices: (id, label, terms)."""
    waiting = state.beast_offer
    if waiting is not None:
        way = style_of(data, waiting.way)
        terms = (
            f"In a fight: {way.label}, {way.hits} hits, {way.fights}. Fights grow to match. "
            "You name it. The offer lapses after your next turn."
        )
        return [
            ("beast:yes", f"Bond with the {waiting.kind}", terms),
            ("beast:no", f"Let the {waiting.kind} go", "No harm done. Another may come on a later day."),
        ]
    if state.fight is not None or not picks_left(state, data):
        return []
    assert state.beast is not None
    return [
        (f"beast:{i}", f"Teach {state.beast.called}: {t.name}", f"{t.text}.")
        for i, t in _teachable(state, data).items()
    ]


def naming(state: GameState) -> dict[str, Any] | None:
    """The page's naming card, until the player names it."""
    if state.beast is None or state.beast.name:
        return None
    return {"id": f"beast:{state.beast.since_day}", "kind": state.beast.kind, "beast": True}


def card(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The beast's entry at the head of the People list."""
    beast = state.beast
    if beast is None:
        return None
    way, held = style_of(data, beast.way), state.companion
    here = held is not None and held.beast
    free = state.fight is None and not (state.downed or state.dead or state.retired)
    now = shape(state, beast.hurt_until, here)
    rows = [["Fights as", f"{way.label}: {way.fights}"], ["Shape", now[:1].upper() + now[1:]]]
    known = tricks_of(state, data)
    if known:
        rows.append(["Tricks", ", ".join(f"{t.name} ({t.text[:1].lower()}{t.text[1:]})" for t in known)])
    coming = next((n for n in _rules(data).trick_levels if n > state.level), None)
    if picks_left(state, data):
        rows.append(["Next trick", "yours to pick now"])
    elif coming is not None and state.level:  # The Unwritten have no levels, so no tricks.
        rows.append(["Next trick", f"at level {coming}"])
    move = None
    if free and held is None:
        move = {"do": "call", "label": f"Call {beast.called} back"}
    elif free and held is not None and held.beast and held.search_until is None:
        move = {"do": "wait", "label": f"Let {beast.called} wait here"}
    return {
        "name": beast.called,
        "role": beast.kind[:1].upper() + beast.kind[1:],
        "tier": state.tier,
        "disposition": "neutral",
        "turn": 0,
        "beast": move,
        "is_beast": True,
        "waiting": not here,
        "companion": rows,
        "why": [],
    }


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material about the beast. Left behind, `companion.lines` says it."""
    if state.beast_offer is not None:
        return [
            f"{a(state.beast_offer.kind)} would bond with the character, and the game asks the player: never "
            "answer it in prose or in suggest_actions."
        ]
    beast, held = state.beast, state.companion
    if beast is None:
        if state.fight is not None or state.downed or not owed(state, data):
            return []
        if (way := legend_people.beast_way(state, data)) is not None:
            return [
                "A beast may bond with the character, chosen by it whatever they are: bring one that fits "
                f"this place to them as soon as a quiet moment allows, offer_beast with its kind, way {way}."
            ]
        return [
            "A beast may bond with the character: when an animal that fits this very place crosses their "
            "path and stays, offer_beast with its kind and how it would fight. Never force it into a scene."
        ]
    here = held is not None and held.beast
    if here and held is not None and held.search_until is not None:
        return []
    known = tricks_of(state, data)
    return [
        f"{'With you' if here else 'Waiting, safe and out of the scene'}: {beast.called}, the character's "
        f"bonded {beast.kind}, {shape(state, beast.hurt_until, here)}"
        + (f"; knows {', '.join(t.name for t in known)}" if known else "")
        + ". An animal: it has habits and moods, never words. A beast a skill calls up is not it."
    ]
