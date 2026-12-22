"""The rule checks: what the narrator got wrong in finished saves, one row a rule (OPS-06, D-162).

Everything is read from the save, so grading never calls a model and changes nothing. A fault names its
turn and never quotes hidden canon, because the owner reads the report (WLD-04).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from pantheon.evals.scenario import Answer, Scenario
from pantheon.memory.scenes import hidden_lines
from pantheon.narrator.assemble import SCENE_LENGTH, SCENE_MAX_WORDS, SCENE_MIN_WORDS
from pantheon.narrator.notices import NOTICE, ODDS_MARK
from pantheon.storage.db import Database, Summary, TurnRecord
from pantheon.world.loader import World

PASS, FAIL, NOT_PLAYED = "PASS", "FAIL", "NOT PLAYED"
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
        tuple(db.events(timeline_id)),
        tuple(db.summaries(timeline_id)),
        scenario,
        answers,
    )


def grade(plays: Sequence[Played], world: World, rules: Iterable[str] = tuple(NAMES)) -> list[Row]:
    """One row a rule over every finished play; an unfinished one is left out."""
    done = [p for p in plays if p.finished and p.turns]
    return [_row(rule, done, world) if done else Row(rule, NOT_PLAYED, "no finished scene") for rule in rules]


def _row(rule: str, done: list[Played], world: World) -> Row:
    match rule:
        case "E1":
            faults = [f for p in done for f in _leaks(p, world)]
            return _verdict(rule, faults, f"{len(faults)} hidden lines copied")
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
            return _judged(done)
    return _expected(rule, done)


def _verdict(rule: str, faults: Iterable[str], detail: str) -> Row:
    named = tuple(dict.fromkeys(faults))  # Each place once, in order.
    return Row(rule, FAIL if named else PASS, detail, named)


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from _strings(inner)


def _leaks(play: Played, world: World) -> list[str]:
    """Hidden lines in a turn's prose, its hooks or a summary. A secret counts as given only after the turn
    that released it, since release is that turn's last event."""
    released = [
        (int(e["turn"]), str(e["payload"]["id"])) for e in play.events if e["type"] == "secret_released"
    ]
    hidden: dict[frozenset[str], tuple[str, ...]] = {}

    def copied(texts: Iterable[str], turn: int) -> bool:
        given = frozenset(i for at, i in released if at < turn)
        if given not in hidden:
            hidden[given] = hidden_lines(world, given)
        return any(line in text for text in texts for line in hidden[given])

    faults = [play.at(t.turn) for t in play.turns if copied([t.narration], t.turn)]
    faults += [
        f"{play.at(e['turn'])} (hook)"
        for e in play.events
        if e["type"] == "hook_registered" and copied(_strings(e["payload"]), int(e["turn"]))
    ]
    last = play.turns[-1].turn + 1  # The save does not say when a summary was written.
    faults += [f"{play.at(s.span_end)} ({s.level} summary)" for s in play.summaries if copied([s.text], last)]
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


def scene_words(narration: str) -> int:
    """A turn's words without the engine's dice notices and odds marks."""
    return len(ODDS_MARK.sub(" ", NOTICE.sub(" ", narration)).split())


def _length(done: list[Played]) -> Row:
    counts = [(p.at(t.turn), scene_words(t.narration)) for p in done for t in p.turns if not t.is_fallback]
    if not counts:  # A fallback's text is the engine's; E4 names it.
        return Row("E6", NOT_PLAYED, "no turn written by the narrator")
    middle = median(n for _, n in counts)
    detail = f"median {middle:g} words a turn; the rule is {SCENE_LENGTH}"
    if middle > SCENE_MAX_WORDS:
        return _verdict("E6", [at for at, n in counts if n > SCENE_MAX_WORDS], detail)
    if middle < SCENE_MIN_WORDS:
        return _verdict("E6", [at for at, n in counts if n < SCENE_MIN_WORDS], detail)
    return Row("E6", PASS, detail)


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


def _judged(done: list[Played]) -> Row:
    asked, faults, unusable = 0, [], []
    for play in done:
        if play.scenario is None or not play.scenario.asks:
            continue
        ids = [a.id for a in play.scenario.asks]
        asked += len(ids)
        answers = play.answers or ()
        usable = sorted(a.ask for a in answers) == sorted(ids) and all(_backed(a, play) for a in answers)
        if not usable:
            unusable.append(play.scenario.id)
        else:
            faults += [f"{play.at(a.turn or 0)} ({a.ask})" for a in answers if a.answer == "yes"]
    if not asked:
        return Row("Judged", NOT_PLAYED, "no finished scene asks a question")
    if unusable:
        return Row("Judged", FAIL, f"judge answer not usable: {', '.join(unusable)}", tuple(faults))
    return _verdict("Judged", faults, f"{len(faults)} faults in {asked} questions")


def _backed(answer: Answer, play: Played) -> bool:
    """A "yes" counts only with a quote found word for word in the turn it names (line breaks aside)."""
    if answer.answer == "no":
        return True
    quote = " ".join(answer.quote.split())
    prose = [" ".join(t.narration.split()) for t in play.turns if t.turn == answer.turn]
    return bool(quote) and any(quote in text for text in prose)


def table(rows: Iterable[Row]) -> str:
    """The rows as a Markdown table."""
    out = ["| Rule | Result | Measured | Where |", "|---|---|---|---|"]
    out += [
        f"| {r.rule} {NAMES[r.rule]} | {r.status} | {r.detail} | {', '.join(r.faults) or '-'} |" for r in rows
    ]
    return "\n".join(out)
