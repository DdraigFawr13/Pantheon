"""What a run of scenes is missing, kept for the next brief (MF21.S5, D-309, D-290).

One scene can't show that nothing was risked for ten scenes, that the clock stood still, that a level was
never told of, or that the morning at the mill is still going on. So the turn counts these here, and the
brief says so in a line: a reminder, never a demand, and never shown to the player.

- The morning: a new game opens before the Sunken Stair gives way. The fall waits until the narrator says it
  was told (`fall` in `suggest_actions`), however many turns the player spends on the morning first (F13).
- Dice and clock: the scenes in a row, outside fights, with no roll (F14) and with no time recorded (F25).
- Gains: a level, skill or feat recorded after the prose, which no scene has told of yet (F14), and what the
  character picked up after it, each with what it is good for (MF22.S1, D-311).
- The need: what is still undone in this place, and how many scenes in a row went to something else (2F15).
- The place: where things are here, as scenes told it. The brief shows only the last scenes in full, so a
  stair or a broken board told five scenes ago was made up anew and told wrong (D-309, "S5 as built").
- Small things: a gift, a joke or a habit that a later scene may bring back.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from typing import Any

from pantheon.engine import talents
from pantheon.engine.state import EventRecord, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Item

MORNING = "[The game begins. Open with The Awakening. A morning at the mill."  # The opening's first words.
NO_ROLL = 4  # Scenes in a row with no roll before the brief says so.
NO_TIME = 3  # The same for the clock.
LONG_MORNING = 6  # The turn from which the brief asks for the way back to the mill floor.
MOST_GAINS = 8  # Kept; the rest are in the Ledger.
GAINS_A_SCENE = 2  # Told in one scene: four at once read as a list, and half of each was lost (D-311).
BACK_EVERY = 4  # One scene in this many is offered a small thing from before,
BACK_AFTER = 3  # which is at least this many turns old.
FOUND = "found: "  # How a find starts among the gains, so the brief can ask for it in its own words.
_GREW = {
    "vigor": "stronger and harder to bring down",
    "agility": "quicker with hands and feet",
    "intellect": "quicker to work things out and with more mana",
    "resolve": "harder to shake with fear, pain or pressure",
    "presence": "easier to trust, follow or fear",
}
MOST_PLACED = 8  # Facts of one place kept; the oldest go first.
_MOVED = frozenset({"arrived", "rift_entered", "rift_descended", "rift_left"})


def begin(sim: Simulation) -> None:
    """A turn begins: whether it opens the game with the morning, and what its brief told of."""
    if sim.said.startswith(MORNING) and sim.state.offer_resolved:
        sim.emit("morning_begun", {})
    sim.gains_told = _told_now(sim.state)


def check_fall(sim: Simulation, said: str) -> None:
    """Refuse a menu that leaves out whether the fall was told, while it waits. Any other time the word says
    nothing. The turn that opens the morning needs none."""
    opened = any(type_ == "morning_begun" for type_, _ in sim.events)
    if said or not falls(sim.state) or opened:
        return
    raise Rejected(
        "say in fall whether this scene told how the Sunken Stair gave way and the character fell: told or "
        "waits"
    )


def falls(state: GameState) -> bool:
    """Whether this scene may tell the fall: it waits, and nothing else has hold of the character."""
    return state.fall_waits and state.fight is None and not (state.dead or state.in_trial)


def _own_hours(state: GameState) -> bool:
    """Inside a loop story, whose hours the calendar doesn't count (D-264)."""
    now = state.loop_now if state.in_story_rift else None
    return now is not None and now[1].running


def settle(sim: Simulation, narration: str = "") -> None:
    """At the end of a story turn, whose prose may have told of a find already."""
    left = [g for g in sim.state.gains_untold if g not in sim.gains_told]
    data = sim.rules.data
    _note(sim, [*finds(sim.events, sim.state, data, narration), *left, *gains(sim.events, sim.state, data)])


def between(sim: Simulation) -> None:
    """After the player's own steps between two turns, such as picking a skill."""
    _note(sim, [*sim.state.gains_untold, *gains(sim.events, sim.state, sim.rules.data)])


def menu(sim: Simulation, need: str | None, aside: bool, place: list[str], small: str = "") -> dict[str, Any]:
    """What a scene's menu says of the run of scenes, for its event: only what there is to say, and a count
    that is missing stands at none. `need` is None when it is as before. A roll or an hour recorded after the
    menu still sets its count back (`apply_event`)."""
    state, types = sim.state, {type_ for type_, _ in sim.events}
    again = 0 if "actions_suggested" in types else 1  # A second menu is no second scene.
    found: dict[str, Any] = {}
    if moved := bool(types & _MOVED):
        need = need or ""  # The old one was about the place they left.
    need = need if need is None else " ".join(need.split())
    if need is not None and need != state.scene_need:
        found["scene_need"] = need
    if aside and found.get("scene_need", state.scene_need):  # With nothing waiting it is no aside.
        found["asides"] = state.asides + again
    kept = [] if moved else state.placed
    place = [] if state.in_trial else place  # A Trial is no place to come back to.
    told = list(dict.fromkeys([*kept, *filter(None, (" ".join(p.split()) for p in place))]))[-MOST_PLACED:]
    if told != state.placed:
        found["placed"] = told
    if (what := " ".join(small.split())) and not state.in_trial:
        found["small"] = {"turn": sim.turn, "what": what}
    if state.in_trial or state.dead:
        return found
    rolled = any(type_ == "check_resolved" and not p.get("automatic") for type_, p in sim.events)
    fought = state.fight is not None or "fight_ended" in types
    if not (rolled or fought):
        found["no_roll"] = state.no_roll + again
    if not ("time_advanced" in types or fought or _own_hours(state)):
        found["no_time"] = state.no_time + again
    return found


def _note(sim: Simulation, found: list[str]) -> None:
    # What the character starts with is no gain, and the morning is told before the Ledger opens.
    start = sim.turn < 1 or (sim.turn == 1 and sim.state.fall_waits)
    by_weight = sorted(dict.fromkeys(found), key=lambda g: not g.startswith(FOUND))  # Finds go first.
    kept = [] if start else by_weight[-MOST_GAINS:]
    if kept != sim.state.gains_untold:
        sim.emit("gains_noted", {"gains": kept})


def gains(events: Iterable[EventRecord], state: GameState, data: GameData) -> list[str]:
    """What the character gained in these events, each with what it does, so that no scene tells a name
    alone (D-311). A hidden title is never here: the Ledger alone tells of one (D-163)."""
    rules = {held["id"]: held["rule"] for held in talents.summaries(state, data)}
    found: list[str] = []
    for type_, payload in events:
        if type_ == "level_up":
            up = [stat for stat, gain in payload["gains"].items() if gain]
            found = [f for f in found if not f.startswith("a new level")]
            grew = "".join(f", {_GREW[stat]}" for stat in up)
            found.append(f"a new level ({', '.join(up)} went up){grew}" if up else "a new level")
        elif type_ == "skill_gained":
            skill = skill_data(state, data, payload["skill"])
            name = skill.name if skill is not None else payload["skill"]
            what = f"{name}, a new skill" if payload["rank"] == 1 else f"{name}, which got better"
            found.append(_with(what, skill.fx if skill is not None else ""))
        elif type_ in ("talent_chosen", "talent_grown") and payload.get("name"):
            new = type_ == "talent_chosen"
            what = f"{payload['name']}, {'a new feat' if new else 'a feat that has grown'}"
            does = rules.get(payload["talent"], "") if new else payload.get("text", "")
            found.append(_with(what, does))
    return found


def _with(what: str, does: str) -> str:
    return f"{what} ({does.rstrip('.')})" if does else what


def _use(item: Item) -> str:
    """What a find is good for, in words with no amounts."""
    drink = {"health": item.heal_percent, "mana": item.mana_percent, "stamina": item.stamina_percent}
    if gives := [pool for pool, percent in drink.items() if percent]:
        return f"to drink, and it gives back {' and '.join(gives)}"
    if item.check:
        return f"worn, it helps with {item.check}"
    return {
        "weapon": "a weapon to fight with",
        "armour": "worn, it takes something off every blow",
        "material": "to sell, or for somebody who makes things",
    }.get(item.kind, "")


def finds(events: Iterable[EventRecord], state: GameState, data: GameData, narration: str) -> list[str]:
    """What the character picked up that is new to them and the prose never named. Loot is mostly rolled once
    the prose is written, so scenes said "he took what was worth having" and no more (D-311)."""
    came = [(t, p) for t, p in events if t in ("loot_granted", "item_changed", "shard_gained")]
    if not any(t == "loot_granted" for t, _ in came):
        return []
    told, found = narration.casefold(), []
    items = Counter(p["item"] for t, p in came if t == "item_changed" for _ in range(p["quantity"]))
    for item_id, count in items.items():
        item = data.item_of(item_id)
        if item is None or state.inventory.get(item_id, 0) > count:  # They know what it is by now.
            continue
        if re.sub(r"\s*\(.*\)", "", item.name).split()[-1].casefold() not in told:
            found.append(FOUND + _with(item.name, _use(item)))
    pieces = Counter((p["kind"], p["target"]) for t, p in came if t == "shard_gained" and p.get("fragment"))
    for (kind, target), count in pieces.items():
        held = sum(s.fragment and (s.kind, s.target) == (kind, target) for s in state.shards)
        if held > count or "fragment" in told or "shard" in told:
            continue
        label = data.affinities.label(target)
        then = f"teaches a {label} skill" if kind == "skill" else f"makes their {label} stronger"
        found.append(FOUND + _with(f"a {label} shard fragment", f"a few alike make a shard that {then}"))
    return found


def _back_line(state: GameState) -> list[str]:
    """Every fourth scene, outside fights: small things from before, for one of them to come back."""
    last = state.moment.turn if state.moment is not None else 0
    old = [s.what for s in state.small if last - s.turn >= BACK_AFTER]
    if not old or last % BACK_EVERY != BACK_EVERY - 1:
        return []
    return [
        f"Small things from earlier scenes: {' '.join(_sentence(w) for w in old)} If one fits here, let it "
        "come back by itself, changed a little by what has happened since. If none fits, leave them."
    ]


def _sentence(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else f"{text}."


def _told_now(state: GameState) -> list[str]:
    """The gains this scene's brief asks for: every find, and the oldest two of the rest."""
    if state.fight is not None or state.in_trial or state.fall_waits:
        return []
    picked = [g for g in state.gains_untold if g.startswith(FOUND)]
    return [*picked, *[g for g in state.gains_untold if g not in picked][:GAINS_A_SCENE]]


def _gain_lines(state: GameState) -> list[str]:
    now = _told_now(state)
    picked = [g.removeprefix(FOUND) for g in now if g.startswith(FOUND)]
    grown = [g for g in now if not g.startswith(FOUND)]
    lines = []
    if grown:
        later = len(state.gains_untold) > len(now)
        lines.append(
            f"Gained, and no scene has told of it yet: {'; '.join(grown)}. Tell it early in this scene, in a "
            "plain sentence or two with no numbers: what the character notices in themself, what it lets "
            "them do now, and that they are glad of it or wary of it. Never a name without what it does, and "
            "where it does two things, both. Once is enough."
            + (" What else the sheet shows as new waits for the next scenes." if later else "")
        )
    if picked:
        lines.append(
            f"Picked up last scene, and the prose never said what: {'; '.join(picked)}. Say it in passing, "
            "in one plain sentence with no numbers: what it is, and what it is good for."
        )
    return lines


def lines(state: GameState) -> list[str]:
    """For the narrator."""
    found = _gain_lines(state)
    if state.placed and not (state.in_trial or state.dead):
        found.append(
            f"Where things are here, as told so far: {' '.join(_sentence(p) for p in state.placed)} Keep to "
            "it. Where a scene above says otherwise, the scene is right."
        )
    if state.fight is not None or state.in_trial or state.dead:
        return found
    found += _back_line(state)
    if state.scene_need:
        turned = {0: "", 1: " The last scene went to something else."}.get(
            state.asides, f" The last {state.asides} scenes went to something else."
        )
        found.append(
            f"Still undone here, as last reported: {state.scene_need}{turned} Answer what the player does "
            "first. Let it show only where it would, and never pull them back to it: they may leave it."
        )
    if state.fall_waits:
        return found  # A calm morning needs neither a roll nor a clock.
    if state.no_roll >= NO_ROLL:
        found.append(
            f"No dice for {state.no_roll} scenes. If the player now tries something that could fail and "
            "whose failure would be interesting (searching for what somebody hid, a trail, a lie, a climb, a "
            "favour somebody could refuse), it rolls. If something is at stake here, let at least one of "
            "the choices be such a try. In a calm stretch, leave it so."
        )
    if state.no_time >= NO_TIME:
        found.append(
            f"The clock has stood still for {state.no_time} scenes. Record what those and this one took with "
            "advance_time: minutes for a search or a talk, more for a walk or a job of work. What works once "
            "an hour or once a day comes back only when time is recorded."
        )
    return found
