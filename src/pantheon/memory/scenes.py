"""Scenes and chapters (M3, D-086): where a scene ends, which summary the save owes, and its template.

Everything here is derived from the save: the stored events, turns and summaries. Nothing is kept beside
it, so a crash or a `/compact` loses no owed summary; the next scribe step simply asks again.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from pantheon.engine.timeline import SummaryDue
from pantheon.storage.db import Database, Summary
from pantheon.world.loader import World

SCENE_CAP_TURNS = 8  # A scene ends after this many turns since the last boundary (D-086 (2)).
LONG_SPELL_MINUTES = 240  # Time passing in one turn that ends a scene: four hours.
SCENE_WORDS = 80
CHAPTER_WORDS = 150
SECRET_LINE = 40  # A hidden-canon line this long found verbatim is a leak (the NAR-02 test's rule).
_BOUNDARY_EVENTS = ("arrived", "fight_ended", "short_rested")
_DIGITS = re.compile(r"\d+")


def is_boundary_turn(events: Iterable[tuple[str, Mapping[str, Any]]]) -> bool:
    """A turn whose own events end a scene: an arrival, a fight's end, a rest, or four hours passing."""
    minutes = 0
    for type_, payload in events:
        if type_ in _BOUNDARY_EVENTS:
            return True
        if type_ == "time_advanced":
            if payload.get("span") == "rest":
                return True
            minutes += int(payload.get("minutes", 0))
    return minutes >= LONG_SPELL_MINUTES


def scene_spans(events: list[dict[str, Any]], after: int, last_turn: int) -> list[tuple[int, int]]:
    """Every closed scene from turn `after` + 1 to `last_turn`, by the boundary rule (D-086 (2)).

    The eight-turn cap counts from `after` (0 at first) and waits while a fight is on; a fight's end is a
    boundary itself, so a deferred scene closes on the turn the fight ended.
    """
    by_turn: dict[int, list[tuple[str, Mapping[str, Any]]]] = {}
    fighting = False
    for event in events:
        turn = int(event["turn"])
        if turn <= after:
            if event["type"] == "fight_started":
                fighting = True
            elif event["type"] == "fight_ended":
                fighting = False
            continue
        by_turn.setdefault(turn, []).append((event["type"], event["payload"]))
    spans = []
    start = after + 1
    for turn in range(after + 1, last_turn + 1):
        own = by_turn.get(turn, [])
        for type_, _ in own:
            if type_ == "fight_started":
                fighting = True
            elif type_ == "fight_ended":
                fighting = False
        if is_boundary_turn(own) or (turn - start + 1 >= SCENE_CAP_TURNS and not fighting):
            spans.append((start, turn))
            start = turn + 1
    return spans


def numbers_in_text(value: Any) -> set[int]:
    """Every whole number in a value: strings, lists and dicts walked all the way down."""
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value}
    if isinstance(value, str):
        return {int(d) for d in _DIGITS.findall(value)}
    if isinstance(value, Mapping):
        return set().union(*(numbers_in_text(v) for v in value.values())) if value else set()
    if isinstance(value, (list, tuple)):
        return set().union(*(numbers_in_text(v) for v in value)) if value else set()
    return set()


def _clause(type_: str, payload: Mapping[str, Any]) -> str | None:
    match type_:
        case "arrived":
            return f"reached {payload.get('name') or payload.get('place')}"
        case "fight_ended" if payload.get("result") == "trial":
            return "won the fight of a Trial"
        case "fight_ended":
            return f"a fight ended ({payload.get('result', 'over')})"
        case "npc_introduced":
            return f"met {payload['name']}"
        case "hook_registered":
            return str(payload["description"]).rstrip(".")
        case "job_progressed" if payload.get("proved") and payload.get("name"):
            return f"job {payload['name']} is awaiting payment"
        case "beat_recorded" if payload.get("job") and payload.get("name"):
            result = {"done": "was paid", "failed": "failed", "lapsed": "expired"}.get(
                payload.get("outcome", "")
            )
            return f"job {payload['name']} {result}" if result else None
        case "deed_remembered" if payload.get("npc") and payload.get("text"):
            return f"{payload['npc']} remembers: {payload['text'].rstrip('.')}"
        case "injury_gained":
            return f"suffered an injury affecting {payload.get('skill') or payload['stat']}"
        case "injury_cured":
            return f"recovered from an injury affecting {payload.get('injured_skill') or payload['stat']}"
        case "short_rested":
            return "took a short rest"
        case "time_advanced" if payload.get("span") == "rest":
            return "rested"
        case "level_up":
            return f"reached Level {payload['level']}"
        case "renown_gained":
            return f"reached Renown {payload['renown']}"
        case "crossed":
            return f"crossed into Tier {payload['tier']}"
    return None


def template(events: list[dict[str, Any]], start: int, end: int, max_words: int) -> str:
    """The engine's summary when the narrator's was refused three times (GAME-03): one clause per event."""
    head = f"Turns {start} to {end}: "
    clauses = []
    # The closure carries the posted job id in beat. Its job field is a reusable template id.
    span = [e for e in events if start <= int(e["turn"]) <= end]
    closed = {
        e["payload"]["beat"]
        for e in span
        if e["type"] == "beat_recorded" and e["payload"].get("job") and "beat" in e["payload"]
    }
    for event in span:
        if event["type"] == "job_progressed" and event["payload"].get("job") in closed:
            continue
        clause = _clause(event["type"], event["payload"])
        # Repeated state transitions matter. A second injury can undo a recovery.
        change = event["type"] in {"injury_gained", "injury_cured", "deed_remembered"}
        if clause and (change or clause not in clauses):
            clauses.append(clause)
    # An old obligation must not crowd out the words that settle it at the end.
    # Drop whole older clauses before cutting a sentence in the middle.
    used = len(head.split()) + sum(len(c.split()) for c in clauses)
    while used > max_words and len(clauses) > 1:
        used -= len(clauses.pop(0).split())
    text = head + ("; ".join(clauses) if clauses else "the story went on") + "."
    words = text.split()
    if len(words) > max_words:
        text = " ".join(words[: max_words - 1]).rstrip(";,") + " ..."
    return text


@dataclass(frozen=True)
class Owed:
    """The one summary the save owes now: the oldest unsummarised scene, else a full chapter."""

    level: str  # "scene" or "chapter"
    span_start: int
    span_end: int
    turns: tuple[tuple[int, str, str], ...]  # The span's turns: (turn, the player, the narration).
    scenes: tuple[str, ...]  # A chapter's scene summaries, in order; empty for a scene.
    numbers: frozenset[int]  # Numbers the span's prose and events hold.
    template: str
    hidden_lines: tuple[str, ...]  # Hidden-canon lines a summary may never copy (NAR-02).

    @property
    def tool(self) -> str:
        return f"summarize_{self.level}"

    @property
    def max_words(self) -> int:
        return SCENE_WORDS if self.level == "scene" else CHAPTER_WORDS

    def due(self, sheet_numbers: set[int]) -> SummaryDue:
        """The check the scribe tool runs: numbers from the span or the sheet, and no hidden canon."""
        allowed = set(self.numbers) | sheet_numbers

        def problems(text: str) -> list[str]:
            found = [
                f"the number {n} is not in this {self.level}'s turns or the sheet"
                for n in sorted({int(d) for d in _DIGITS.findall(text)})
                if n not in allowed
            ]
            if any(line in text for line in self.hidden_lines):
                found.append("it copies text the narrator was never given")
            return found

        return SummaryDue(self.level, self.span_start, self.span_end, self.max_words, problems)

    def summary(self, text: str) -> Summary:
        return Summary(self.level, self.span_start, self.span_end, text)

    def step(self, shown_from: int | None = None) -> str:
        """The scribe step's instruction, with the span's text the narrator has not just been shown."""
        lines = [
            f"[Memory: the save owes a {self.level} summary of turns {self.span_start} to {self.span_end}. "
            f"Call {self.tool} with span_start {self.span_start}, span_end {self.span_end} and the text: "
            + (
                "2 to 4 plain sentences, at most 80 words, of what happened and what was said, promised "
                "or owed, naming people and places."
                if self.level == "scene"
                else "at most 150 words over the scene summaries below, the threads that still matter first."
            )
            + " Give the latest outcome of any changed promise, injury or relationship. "
            "Keep who did what and why, and what somebody answered when the character asked. "
            "Leave the outcome open if the record does. "
            "Numbers only from those turns or the sheet.]"
        ]
        if self.level == "chapter":
            lines += [f"- {text}" for text in self.scenes]
        else:
            for turn, said, narration in self.turns:
                if shown_from is None or turn < shown_from:
                    lines.append(f"Turn {turn}, the player: {said}\n{narration}")
        return "\n\n".join(lines)


def hidden_lines(world: World, released: Collection[str] = ()) -> tuple[str, ...]:
    """Lines of unreleased secret and any sealed canon long enough to count as a copy if found verbatim
    (NAR-02). A released secret was given to the narrator, so a summary may use it (D-094)."""
    return tuple(
        stripped
        for entry in world.lore
        if entry.type == "sealed-lore" or (entry.visibility == "secret" and entry.id not in released)
        for line in entry.body.splitlines()
        if len(stripped := line.strip()) >= SECRET_LINE
    )


def _scene_rows(summaries: list[Summary], level: str) -> list[Summary]:
    return sorted((s for s in summaries if s.level == level), key=lambda s: s.span_start)


def owed_spans(db: Database, tid: str) -> list[tuple[int, int]]:
    """Every scene the save owes a summary for, oldest first (the backfill's list)."""
    scenes = _scene_rows(db.summaries(tid), "scene")
    after = scenes[-1].span_end if scenes else 0
    return scene_spans(db.events(tid), after, db.last_turn(tid))


def owed(db: Database, tid: str, world: World, scenes_per_chapter: int) -> Owed | None:
    """The summary the next scribe step owes, or None. A scene comes before a chapter (D-086)."""
    summaries = db.summaries(tid)
    texts: tuple[str, ...] = ()
    scenes = _scene_rows(summaries, "scene")
    events = db.events(tid)
    after = scenes[-1].span_end if scenes else 0
    spans = scene_spans(events, after, db.last_turn(tid))
    if spans:
        start, end = spans[0]
        level, words = "scene", SCENE_WORDS
    else:
        chapters = _scene_rows(summaries, "chapter")
        done = chapters[-1].span_end if chapters else 0
        open_scenes = [s for s in scenes if s.span_start > done]
        if scenes_per_chapter < 1 or len(open_scenes) < scenes_per_chapter:
            return None
        group = open_scenes[:scenes_per_chapter]
        start, end = group[0].span_start, group[-1].span_end
        level, words, texts = "chapter", CHAPTER_WORDS, tuple(s.text for s in group)
    turns = tuple(db.turn_rows(tid, start, end))
    numbers = numbers_in_text([[said, narration] for _, said, narration in turns])
    numbers |= numbers_in_text([e["payload"] for e in events if start <= int(e["turn"]) <= end])
    numbers |= numbers_in_text(list(texts))
    return Owed(
        level,
        start,
        end,
        turns if level == "scene" else (),
        texts,
        frozenset(numbers),
        template(events, start, end, words),
        hidden_lines(world, {str(e["payload"]["id"]) for e in events if e["type"] == "secret_released"}),
    )
