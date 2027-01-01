"""The hours and days the story has told, so that the next scene goes on from them (MF20.S7, D-266).

The calendar only moves when the narrator records time, so a scene can name an hour that the calendar has not
reached. The last hour a scene named is kept in the scene's own words, with what the calendar said then. The
brief shows it for the rest of that day, beside the days on which the character came to the last places.
"""

from __future__ import annotations

import re

from pantheon.engine.calendar import DAWN_HOUR, MINUTES_PER_DAY, hour_of
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation

MOST_WORDS = 30  # Of the sentence that is kept.
SLACK = 90  # Minutes that a told hour may lie behind the calendar and still be this scene's.
_NUMBER = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
_PART = r"half|(?:a )?quarter|five|ten|twenty(?:[- ]five)?"
# Noon and midnight name an hour only where it has come: "the noon boat" and "before noon" name none.
_HOUR = re.compile(
    rf"(?<!from )\b(?:(?:{_NUMBER}) o[\u2019']clock"
    rf"|(?:{_PART})(?: minutes)? (?:past|to) (?:{_NUMBER}|noon|midnight)"
    rf"|(?:{_NUMBER}) (?:in the (?:early |late )?(?:morning|afternoon|evening)|at night)"
    r"|(?:it was|was|just|past|nearly|almost|struck|rang) (?:noon|midnight))\b"
    r"(?! (?:start|boat|ferry|shift))",
    re.IGNORECASE,
)
# A sentence about another day, or about what is still to come, is no hour of this scene.
_OTHER = re.compile(
    r"\b(?:yesterday|tomorrow|tonight|last (?:night|week)|ago|next|every|each|until|till|before|by|will)\b"
    r"|[\u2019']ll\b",
    re.IGNORECASE,
)
WAKING = (
    "Let the player hear how long the character was gone and what hour it is now. The sheet's `hour` does "
    "not move by itself when somebody dies, so record what passed with advance_time. The hours inside a "
    "rift's own story are not the sheet's."
)
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]*")
_DAYS = ("today", "yesterday", *(f"{n} days ago" for n in _NUMBER.split("|")[1:]))


def _behind(named: str, now: int) -> bool:
    """Whether an hour, as named, lies well behind the calendar, so that the scene only looks back at it:
    "my first line has six in the morning beside it", said in the afternoon."""
    words = named.casefold()
    if "noon" in words.split():
        hours = [12]
    elif "midnight" in words:
        hours = [0]
    else:
        hour = (_NUMBER.split("|").index(re.findall(rf"\b(?:{_NUMBER})\b", words)[-1]) + 1) % 12
        hours = [hour] if "morning" in words else [hour + 12] if "in the" in words else [hour, hour + 12]
    told = max((h - DAWN_HOUR) % 24 * 60 for h in hours)
    return told < now % MINUTES_PER_DAY - SLACK


def hour_in(scene: str, now: int | None = None) -> str:
    """The last sentence of a scene that names an hour of its own, cut to `MOST_WORDS`, or nothing. An hour
    far behind the calendar's `now` is none."""
    for sentence in reversed(_SENTENCE.findall(scene)):
        found = _HOUR.search(sentence)
        if found is None or _OTHER.search(sentence) or (now is not None and _behind(found[0], now)):
            continue
        words = sentence.split()
        first = max(0, len(sentence[: found.start()].split()) - MOST_WORDS // 2)
        return " ".join(words[first : first + MOST_WORDS])
    return ""


def _pass(state: GameState) -> str:
    """Which run through a loop story's hours this is: another one has hours of its own (D-264)."""
    now = state.loop_now if state.in_story_rift else None
    return f"{now[0]}:{now[1].n}" if now is not None and now[1].running else ""


def settle(sim: Simulation, scene: str) -> None:
    """At the end of a story turn, whose prose is `scene` (empty when the engine wrote it)."""
    if any(type_ in ("pass_begun", "rift_entered", "rift_left") for type_, _ in sim.events):
        return  # The scene's hour may belong to the other side of that door.
    within = _pass(sim.state)  # The hours of a loop story are not the calendar's.
    if said := hour_in(scene, None if within else sim.state.minutes):
        payload = {"said": said, "minutes": sim.state.minutes, "pass": within}
        sim.emit("hour_told", payload)


def _since(minutes: int) -> str:
    if minutes < 10:
        return "a few minutes at most"
    if minutes < 45:
        return "less than an hour"
    hours = round(minutes / 60) or 1
    return "about an hour" if hours == 1 else f"about {_NUMBER.split('|')[min(hours, 12) - 1]} hours"


def lines(state: GameState) -> list[str]:
    """For the narrator: the last hour told today, and when the character came to the last places."""
    found, told = [], state.hour_told
    if (
        told is not None
        and state.fight is None
        and told.minutes // MINUTES_PER_DAY == state.day
        and told.in_pass == _pass(state)
    ):
        by_calendar = "" if told.in_pass else f", when the sheet said {hour_of(told.minutes)}"
        found.append(
            f"The last hour a scene told today: “{told.said}”{by_calendar}. Since then "
            f"{_since(state.minutes - told.minutes)} has passed. The story never goes back: an hour named in "
            "this scene is later than that one. If the sheet's `hour` is behind what was told, the told one "
            "holds, and advance_time in the scribe step brings the sheet up to it."
        )
    if state.woke_at is not None and state.fight is None and state.woke_at // MINUTES_PER_DAY == state.day:
        found.append(
            f"The character died and woke again when the sheet's `hour` was {hour_of(state.woke_at)}. Since "
            f"then {_since(state.minutes - state.woke_at)} has passed. {WAKING}"
        )
    came = [(c.name, state.day - c.day) for c in state.reached if state.day - c.day < len(_DAYS)]
    if any(days for _, days in came):
        listed = "; ".join(f"{name}, {_DAYS[days]}" for name, days in came)
        found.append(f"When the character came to the last places: {listed}. Count days back from this.")
    return found
