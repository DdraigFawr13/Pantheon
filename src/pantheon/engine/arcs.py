"""The steps of a written story, and what they do to the world (M4.S2, D-135; MF11.S2, D-236).

`engine/stories.py` starts a story, opens its steps and ends it. This module lists the open steps, closes one
(`record_beat`, or time running out for the few that say so) and runs its written effects. A step never forces
a scene: the narrator sees it in the due material. Every step says in `proof` what closes it as done.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import offers
from pantheon.engine.checks import Outcome
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import WON, GameState, LoopRun
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.schemas import Arc, Beat, BeatEffects, GameData

_NEVER = 10**9  # Sorts a beat that never expires after every one that does.
_MIN_CHOSEN_WORDS = 3  # Of the player's own move, unless all of it is shorter (D-236, R8).


def days_left(state: GameState, beat: Beat) -> int | None:
    """Whole days before a due beat is missed; None if it never expires."""
    if beat.expires is None:
        return None
    return state.beats_due[beat.id] + beat.expires - state.day


def due_beats(state: GameState, data: GameData) -> list[tuple[Arc, Beat]]:
    """The open steps of the story under way, most urgent first: nearest expiry, then the file's order."""
    arc = data.arc_of(state.story.id) if state.story is not None else None
    if arc is None or state.story is None:
        return []
    opened = state.story.opened
    found = [b for b in arc.beats if b.id in opened and b.id not in state.beats]
    by_time = {b.id: _NEVER if (left := days_left(state, b)) is None else left for b in found}
    return [(arc, b) for b in sorted(found, key=lambda b: by_time[b.id])]


def paid_off(sim: Simulation) -> bool:
    """A check this turn that did not fail, or a won fight: the evidence a bounty or a step is done."""
    won = any(t == "fight_ended" and p["result"] in WON for t, p in sim.events)
    return won or any(o is not Outcome.FAILURE for o in sim.checks.values())


def _check_chosen(sim: Simulation, chosen: str, other_roll: str) -> None:
    """The words that settled a step are the player's own, this turn (D-236, R8 and R9). A failed roll undoes
    them unless it was about something else, `other_roll` (MF11.S13)."""
    if not other_roll.strip() and sim.checks and all(o is Outcome.FAILURE for o in sim.checks.values()):
        raise Rejected(
            "words don't undo a failed roll: leave chosen out, or record the step failed. Only if that roll "
            "was about something else than this step, say in other_roll what it was for"
        )
    check_quoted(sim, chosen)


def check_quoted(sim: Simulation, chosen: str) -> None:
    """`chosen` is what the player typed this turn, in their own words and enough of them."""
    said = "" if sim.said.lstrip().startswith("[") else offers.plain(sim.said)  # In brackets: the engine's.
    words = offers.plain(chosen)
    if not words or f" {words} " not in f" {said} ":
        raise Rejected("chosen must quote the player's own words of this turn, exactly as they typed them")
    if len(words.split()) < _MIN_CHOSEN_WORDS and words != said:
        raise Rejected(
            f"chosen quotes at least {_MIN_CHOSEN_WORDS} of the player's words, or their whole move"
        )


def _check_proof(sim: Simulation, beat: Beat, chosen: str, other_roll: str) -> None:
    if beat.proof == "happens":  # Words given with it are one too many, and no reason to refuse (MF11.S13).
        return
    if chosen and beat.proof == "roll" and not paid_off(sim):
        raise Rejected(f"{beat.id} is not closed by a choice alone; leave chosen out")
    if beat.proof == "choice" and chosen:
        _check_chosen(sim, chosen, other_roll)
    elif not paid_off(sim):
        ask = ", or with chosen: the player's own words that settled it" if beat.proof == "choice" else ""
        raise Rejected(f"{beat.id} is done only after a check that paid off or a won fight this turn{ask}")


def _check_loop(loop: LoopRun, beat: Beat, outcome: str, way: str | None) -> None:
    """A loop story's step (MF11.S9b, D-264): what goes wrong in one pass is no failed step, and some ways
    need the character to be there, the evening, or a death."""
    if outcome == "failed" and not beat.can_fail and not loop.done:
        raise Rejected(
            f"{beat.id} is not failed yet: the same hours come again, so record nothing and let the next "
            "time be the answer"
        )
    taken = next((w for w in beat.ways if w.id == way), None)
    if taken is None:
        return
    if not loop.at(taken.at):
        there = "in there" if taken.at == "inside" else "in there in the last two scenes before it ends"
        raise Rejected(f"{taken.id} is done only {there}; what is planned before that settles nothing")
    if taken.fell is not None and taken.fell not in loop.felled:
        raise Rejected(
            f"{taken.id} is done only once that foe has died in these hours; driven off, talked down or fled "
            "doesn't count"
        )


def record(
    sim: Simulation,
    beat_id: str,
    outcome: str,
    reason: str,
    way: str | None = None,
    chosen: str = "",
    other_roll: str = "",
) -> dict[str, Any]:
    """`record_beat` for a story's step: only an open one, and not on the turn it opened; done needs its
    proof, and one of its ways when it has them (M4.S6). The call counts last, so a rejected one spends none
    of the turn's limit."""
    found = sim.rules.data.beat_of(beat_id)
    assert found is not None
    arc, beat = found
    if sim.state.fight is not None:
        raise Rejected("end the fight first")
    if beat_id in sim.state.beats:
        raise Rejected(f"{beat_id} is already recorded {sim.state.beats[beat_id]}")
    if sim.state.story is None or sim.state.story.id != arc.id or beat_id not in sim.state.story.opened:
        raise Rejected(f"{beat_id} is not due")
    if sim.state.story.opened[beat_id] >= sim.turn:
        raise Rejected(f"{beat_id} opens this turn, so it can close on the next one at the soonest")
    if outcome == "failed" and beat.proof == "happens":
        raise Rejected(f"{beat_id} happens, so it cannot fail; record it done once the scene took place")
    ways = [w.id for w in beat.ways]
    if way is not None and (outcome != "done" or way not in ways):
        raise Rejected(
            f"{beat_id} has no way {way} for {outcome}; ways when done: {', '.join(ways) or 'none'}"
        )
    needs = next((w.needs for w in beat.ways if w.id == way), ())
    if unknown := [t for t in needs if t not in sim.state.story.truths]:
        raise Rejected(
            f"{way} needs {', '.join(unknown)}, which the character has not found out; if a scene has shown "
            "it, call find_truth first"
        )
    if sim.state.story.loop is not None:
        _check_loop(sim.state.story.loop, beat, outcome, way)
    if outcome == "done":
        _check_proof(sim, beat, chosen, other_roll)
        if ways and way is None:
            raise Rejected(f"say which way {beat_id} was done: {', '.join(ways)}")
    sim.count_call("record_beat", 1)
    close(sim, arc, beat, outcome, reason, way)
    result: dict[str, Any] = {"beat": beat_id, "outcome": outcome}
    if way is not None:
        result["way"] = way
    return result


def lapse(sim: Simulation) -> None:
    """After time passes: each open step past its expiry is missed, and its `on_missed` effects run."""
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
        "turn": sim.turn,
    }
    if way is not None:
        payload["way"] = way
    if arc.loop is not None and beat.proof == "happens":  # It got the player nowhere (D-264).
        payload["happens"] = True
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
            run_effects(sim, taken.effects, f"beat:{beat.id}", _did(taken.after) or arc.name, witnessed=True)


def _did(after: str) -> str:
    """What the character did, from the words a way is told in: why a god or a faction thinks of them as it
    does (MF11.S5b, D-236). What came of it is left to the story's end."""
    act = after.split(", and ")[0].split("; ")[0].rstrip(".")
    return f"you {act.removeprefix('You ')}" if act.startswith("You ") else act


def run_effects(sim: Simulation, effects: BeatEffects, cause: str, reason: str, *, witnessed: bool) -> None:
    """Run written effects, by cause: a step's outcome (`beat:<id>`), a story's end (`story:<id>`) or a filled
    clock (`clock:<id>`, M4.S4). A filled clock stays full (D-135 (3)): an effect never moves it again."""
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
