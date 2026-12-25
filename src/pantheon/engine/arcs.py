"""Arcs and the beat scheduler (M4.S2, D-135, spec `docs/specs/branching.md` D1 and D2).

After every commit `due.mark_due` asks `mark_beats_due` to check each unfired arc beat's `when`; a beat that
holds becomes due (`beat_due`, dated). A beat never forces a scene: the narrator sees it in the due material,
most urgent first, and `record_beat` closes it done or failed with the bounty evidence rules. A due beat left
past `expires` is missed when time passes: its `on_missed` effects run off-screen and the world moves on.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.gates import evaluate, parse
from pantheon.world.schemas import Arc, Beat, BeatEffects, GameData

_NEVER = 10**9  # Sorts a beat that never expires after every one that does.


def mark_beats_due(sim: Simulation, view: dict[str, Any]) -> None:
    """Emit `beat_due` for each arc beat not yet due or recorded whose `when` holds in `view`."""
    state = sim.state
    for arc in sim.rules.data.arcs:
        for beat in arc.beats:
            if beat.id in state.beats or beat.id in state.beats_due:
                continue
            if evaluate(parse(beat.when), view):
                sim.emit("beat_due", {"beat": beat.id, "arc": arc.id, "day": state.day})


def days_left(state: GameState, beat: Beat) -> int | None:
    """Whole days before a due beat is missed; None if it never expires."""
    if beat.expires is None:
        return None
    return state.beats_due[beat.id] + beat.expires - state.day


def due_beats(state: GameState, data: GameData) -> list[tuple[Arc, Beat]]:
    """Open due beats, most urgent first: nearest expiry, then arc order, then beat order."""
    found = [
        (left if (left := days_left(state, beat)) is not None else _NEVER, a, b, arc, beat)
        for a, arc in enumerate(data.arcs)
        for b, beat in enumerate(arc.beats)
        if beat.id in state.beats_due and beat.id not in state.beats
    ]
    return [(arc, beat) for *_, arc, beat in sorted(found, key=lambda f: f[:3])]


def record(
    sim: Simulation, beat_id: str, outcome: str, reason: str, way: str | None = None
) -> dict[str, Any]:
    """`record_beat` for an arc beat: only a due, open one; done names one of its ways when it has them
    (M4.S6). The caller checks the fight and the evidence first; the call counts last, so a rejected one
    spends none of the turn's limit."""
    found = sim.rules.data.beat_of(beat_id)
    assert found is not None
    arc, beat = found
    if beat_id in sim.state.beats:
        raise Rejected(f"{beat_id} is already recorded {sim.state.beats[beat_id]}")
    if beat_id not in sim.state.beats_due:
        raise Rejected(f"{beat_id} is not due")
    ways = [w.id for w in beat.ways]
    if way is not None and (outcome != "done" or way not in ways):
        raise Rejected(
            f"{beat_id} has no way {way} for {outcome}; ways when done: {', '.join(ways) or 'none'}"
        )
    if outcome == "done" and ways and way is None:
        raise Rejected(f"say which way {beat_id} was done: {', '.join(ways)}")
    sim.count_call("record_beat", 1)
    close(sim, arc, beat, outcome, reason, way)
    result: dict[str, Any] = {"beat": beat_id, "outcome": outcome}
    if way is not None:
        result["way"] = way
    return result


def lapse(sim: Simulation) -> None:
    """After time passes: each due beat past its expiry is missed, and its `on_missed` effects run."""
    state = sim.state
    for arc, beat in due_beats(state, sim.rules.data):
        left = days_left(state, beat)
        if left is not None and left < 0:
            close(sim, arc, beat, "missed", "left too long; it happened off-screen")


def close(sim: Simulation, arc: Arc, beat: Beat, outcome: str, reason: str, way: str | None = None) -> None:
    """Record the outcome, then run its effects: on_done (then the way's), on_failed (else on_missed) or
    on_missed."""
    payload: dict[str, Any] = {
        "beat": beat.id,
        "arc": arc.id,
        "name": arc.name,
        "outcome": outcome,
        "reason": reason,
    }
    if way is not None:
        payload["way"] = way
    sim.emit("beat_recorded", payload)
    if outcome == "done":
        effects = beat.on_done
    elif outcome == "failed":
        effects = beat.on_failed or beat.on_missed
    else:
        effects = beat.on_missed
    run_effects(sim, effects, f"beat:{beat.id}", arc.name, witnessed=outcome != "missed")
    for taken in beat.ways:
        if taken.id == way:
            run_effects(sim, taken.effects, f"beat:{beat.id}", arc.name, witnessed=True)


def run_effects(sim: Simulation, effects: BeatEffects, cause: str, reason: str, *, witnessed: bool) -> None:
    """Run written effects: a beat's outcome (cause `beat:<id>`) or a filled clock's (`clock:<id>`, M4.S4).
    A filled clock stays full (D-135 (3)): an effect never moves it again."""
    state, data = sim.state, sim.rules.data
    for key, value in effects.flags.items():
        sim.emit("flag_set", {"key": key, "value": value, "reason": cause})
    for entity, change in effects.standing.items():
        delta = data.rewards.standing[change[1:]] * (1 if change[0] == "+" else -1)
        change_standing(sim, entity, delta, reason)
        if witnessed:  # A deed the player took part in, as a bounty's poster witnesses one.
            sim.standing_causes.add(entity)
    for clock_id, step in effects.clocks.items():
        clock = next(c for c in data.clocks if c.id == clock_id)
        value = state.clocks.get(clock.id, clock.start)
        if value >= clock.segments or clock.id in state.clocks_filled:
            continue
        new_value = max(0, min(clock.segments, value + step))
        if new_value != value:
            sim.emit(
                "clock_advanced",
                {
                    "clock": clock.id,
                    "name": clock.name,
                    "was": value,
                    "value": new_value,
                    "segments": clock.segments,
                    "neglected": False,
                    "filled": new_value == clock.segments,
                    "cause": cause,
                },
            )
    if effects.rumour:
        sim.emit("rumour_recorded", {"text": effects.rumour})
    if effects.hook:
        add_engine_hook(sim, effects.hook, "when the story turns back to it", cause)
