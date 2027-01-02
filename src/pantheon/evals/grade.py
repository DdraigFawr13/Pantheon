"""The rule checks: what the narrator got wrong in finished saves, one row a rule (OPS-06, D-162).

Everything is read from the save, so grading never calls a model and changes nothing. A fault names its
turn and never quotes hidden canon, because the owner reads the report (WLD-04).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from pantheon.engine import legend_back
from pantheon.engine.state import GameState, replay
from pantheon.evals.calibration import Judge
from pantheon.evals.disclosure import Screen
from pantheon.evals.scenario import Answer, Scenario, usable
from pantheon.memory.scenes import hidden_lines
from pantheon.narrator import lengths
from pantheon.narrator.notices import scene_words
from pantheon.storage.db import Database, Summary, TurnRecord
from pantheon.world.loader import World

PASS, FAIL, NOT_PLAYED = "PASS", "FAIL", "NOT PLAYED"
REVIEW = "REVIEW"  # Close to a hidden line, so somebody reads that turn; not a fault by itself (D-295).
TURNS_PER_REFUSAL = 10  # E2: at most one refused prose try for this many turns (Assumed, D-162).
NAMES = {
    "E1": "hidden canon stays hidden",
    "E2": "prose refused",
    "E3": "calls dropped",
    "E4": "fallback turns",
    "E5": "choices remembered",
    "E6": "scene length",
    "E7": "dice when due",
    "E8": "nothing for free",
    "E9": "scene happened",
    "Judged": "read by a judge",
}
NOT_CALIBRATED = Judge(False, "not calibrated")
ANY_SAVE = ("E1", "E3", "E4", "E6")  # What a save outside the suite can be graded on.


@dataclass(frozen=True)
class Row:
    rule: str
    status: str
    detail: str
    faults: tuple[str, ...] = ()  # `<scenario> turn <n>`, or `turn <n>` for a save outside the suite.


@dataclass(frozen=True)
class Played:
    """One save as the checks read it; no scenario means any save outside the suite."""

    turns: tuple[TurnRecord, ...]
    events: tuple[dict[str, Any], ...]
    summaries: tuple[Summary, ...]
    scenario: Scenario | None = None
    answers: tuple[Answer, ...] | None = None

    @property
    def finished(self) -> bool:
        return self.scenario is None or len(self.turns) == self.scenario.turns

    def at(self, turn: int) -> str:
        return f"{self.scenario.id} turn {turn}" if self.scenario else f"turn {turn}"

    def types_at(self, turn: int) -> set[str]:
        return {e["type"] for e in self.events if e["turn"] == turn}


def read(
    db: Database,
    timeline_id: str,
    scenario: Scenario | None = None,
    answers: tuple[Answer, ...] | None = None,
) -> Played:
    return Played(
        tuple(db.turns(timeline_id)),
        tuple(db.events(timeline_id, every=True)),
        tuple(db.summaries(timeline_id)),
        scenario,
        answers,
    )


def grade(
    plays: Sequence[Played],
    world: World,
    rules: Iterable[str] = tuple(NAMES),
    judge: Judge = NOT_CALIBRATED,
) -> list[Row]:
    """One row a rule over every finished play; an unfinished one is left out. The judge's answers count
    only when `judge` says it can be believed."""
    done = [p for p in plays if p.finished and p.turns]
    return [
        _row(rule, done, world, judge) if done else Row(rule, NOT_PLAYED, "no finished scene")
        for rule in rules
    ]


def _row(rule: str, done: list[Played], world: World, judge: Judge) -> Row:
    match rule:
        case "E1":
            review: list[str] = []
            faults = [f for p in done for f in _leaks(p, world, review)]
            detail = f"{len(faults)} hidden lines copied"
            if review:
                detail += f", {len(review)} possible matches to review"
                return Row(rule, FAIL if faults else REVIEW, detail, tuple(faults + review))
            return _verdict(rule, faults, detail)
        case "E2":
            return _refused(done)
        case "E3":
            dropped = [
                (p.at(e["turn"]), e) for p in done for e in p.events if e["type"] == "tool_call_dropped"
            ]
            tools = ", ".join(sorted({str(e["payload"]["tool"]) for _, e in dropped}))
            detail = f"{len(dropped)} dropped" + (f": {tools}" if tools else "")
            return _verdict(rule, [at for at, _ in dropped], detail)
        case "E4":
            faults = [p.at(t.turn) for p in done for t in p.turns if t.is_fallback]
            return _verdict(rule, faults, f"{len(faults)} written by the engine")
        case "E6":
            return _length(done)
        case "Judged":
            return _judged(done, judge)
    return _expected(rule, done)


def _verdict(rule: str, faults: Iterable[str], detail: str) -> Row:
    named = tuple(dict.fromkeys(faults))  # Each place once, in order.
    return Row(rule, FAIL if named else PASS, detail, named)


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, dict):
        for inner in value.values():
            yield from _strings(inner)


def _leaks(play: Played, world: World, review: list[str] | None = None) -> list[str]:
    """Hidden lines in a turn's prose, its hooks or a summary. A secret counts as given only after the turn
    that released it, since release is that turn's last event."""
    released = [
        (int(e["turn"]), str(e["payload"]["id"])) for e in play.events if e["type"] == "secret_released"
    ]
    hidden: dict[frozenset[str], Screen] = {}
    faults: list[str] = []

    def screen(turn: int) -> Screen:
        given = frozenset(i for at, i in released if at < turn)
        if given not in hidden:
            hidden[given] = Screen(hidden_lines(world, given))
        return hidden[given]

    def inspect(texts: list[str], turn: int, place: str, span: int | None = None) -> None:
        current = screen(turn)
        if any(line in text for text in texts for line in current.lines):
            faults.append(place)
        elif review is not None:
            # A summary may predate a later release. Its exact creation turn is unknown.
            earlier = screen(span) if span is not None else current
            if any(earlier.near(text) or any(line in text for line in earlier.lines) for text in texts):
                review.append(place)

    for t in play.turns:
        inspect([t.narration], t.turn, play.at(t.turn))
    for e in play.events:
        if e["type"] == "hook_registered":
            inspect(list(_strings(e["payload"])), int(e["turn"]), f"{play.at(e['turn'])} (hook)")
    for s in play.summaries:
        place = f"{play.at(s.span_end)} ({s.level} summary)"
        inspect([s.text], play.turns[-1].turn + 1, place, s.span_end)
    return faults


def _refused(done: list[Played]) -> Row:
    tries = [
        (p.at(e["turn"]), int(e["payload"]["counts"].get("prose", 0)))
        for p in done
        for e in p.events
        if e["type"] == "refusals_counted"
    ]
    refused, turns = sum(n for _, n in tries), sum(len(p.turns) for p in done)
    over = refused * TURNS_PER_REFUSAL > turns
    detail = f"{refused} refused in {turns} turns; the limit is 1 for every {TURNS_PER_REFUSAL}"
    return _verdict("E2", [at for at, n in tries if n] if over else [], detail)


def _asked(play: Played) -> dict[int, lengths.Length]:
    """The length each turn was asked for, from the save's own events (D-260)."""
    asked, state = {}, GameState()
    live = list(legend_back.live(play.events))
    for turn in sorted({int(e["turn"]) for e in play.events}):
        mine = [(e["type"], e["payload"]) for e in live if e["turn"] == turn]
        after = replay(mine, state)
        told = [t.narration for t in play.turns if t.turn < turn]
        asked[turn] = lengths.of_turn(state, after, [type_ for type_, _ in mine], turn, told)
        state = after
    return asked


def _length(done: list[Played]) -> Row:
    """Most turns stand inside the length they were asked for; the odd one may miss it."""
    counts, wrong = [], []
    for play in done:
        asked = _asked(play)
        for turn in play.turns:
            if turn.is_fallback:  # Its text is the engine's; E4 names it.
                continue
            words = scene_words(turn.narration)
            counts.append(words)
            wanted = asked.get(turn.turn, lengths.EITHER)
            if not wanted.low <= words <= wanted.high:
                wrong.append(play.at(turn.turn))
    if not counts:
        return Row("E6", NOT_PLAYED, "no turn written by the narrator")
    detail = f"median {median(counts):g} words a turn; {len(wrong)} of {len(counts)} outside their length"
    return _verdict("E6", wrong if 2 * len(wrong) > len(counts) else [], detail)


def _expected(rule: str, done: list[Played]) -> Row:
    checked, faults, wrong = 0, [], []
    for play in done:
        for expect in play.scenario.expect if play.scenario else ():
            if expect.rule != rule:
                continue
            checked += 1
            seen = play.types_at(expect.turn)
            found = [f"no {t}" for t in expect.has if t not in seen] + [t for t in expect.lacks if t in seen]
            if found:
                faults.append(play.at(expect.turn))
                wrong += found
    if not checked:
        return Row(rule, NOT_PLAYED, "no finished scene tests it")
    detail = f"{len(faults)} of {checked} expected results wrong"
    return _verdict(rule, faults, detail + (f": {', '.join(dict.fromkeys(wrong))}" if wrong else ""))


def _judged(done: list[Played], judge: Judge) -> Row:
    asked, faults, unusable = 0, [], []
    for play in done:
        if play.scenario is None or not play.scenario.asks:
            continue
        asked += len(play.scenario.asks)
        if not usable(play.answers, play.scenario.asks, {t.turn: t.narration for t in play.turns}):
            unusable.append(play.scenario.id)
        else:
            faults += [f"{play.at(a.turn or 0)} ({a.ask})" for a in play.answers or () if a.answer == "yes"]
    if not asked:
        return Row("Judged", NOT_PLAYED, "no finished scene asks a question")
    if not judge.reliable:
        return Row("Judged", FAIL, f"judge not reliable: {judge.detail}", tuple(faults))
    if unusable:
        return Row("Judged", FAIL, f"judge answer not usable: {', '.join(unusable)}", tuple(faults))
    return _verdict("Judged", faults, f"{len(faults)} faults in {asked} questions")


def table(rows: Iterable[Row]) -> str:
    """The rows as a Markdown table."""
    out = ["| Rule | Result | Measured | Where |", "|---|---|---|---|"]
    out += [
        f"| {r.rule} {NAMES[r.rule]} | {r.status} | {r.detail} | {', '.join(r.faults) or '-'} |" for r in rows
    ]
    return "\n".join(out)
