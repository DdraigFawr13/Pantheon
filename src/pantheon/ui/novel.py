"""`pantheon chronicle --format novel`: a timeline's story as a book in chapters (MEM-05, D-162).

Only the accepted prose is read, never the player's lines, the Ledger or anything unplayed. Dice notices
and the sentences that mark a choice's roll are cut, and no other word is changed (GAME-03).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pantheon.engine.calendar import date_of, format_date
from pantheon.engine.state import GameState, replay
from pantheon.memory.scenes import scene_spans
from pantheon.narrator.notices import NOTICE, ODDS_MARK
from pantheon.storage.db import Database

CHAPTER_MIN_WORDS = 1500  # A chapter is whole scenes up to at least this many words (D-162).
SCENE_BREAK = "* * *"
_NOTICE_AND_SPACE = re.compile(rf"[ \t]*{NOTICE.pattern}[ \t]*")
_BLANK_LINES = re.compile(r"\n\s*\n")
# A sentence and the space after it. It ends at . ! or ?, with any closing quotes or asterisks.
_SENTENCE = re.compile(r".*?[.!?][\"\u201d\u2019*]*(?:\s+|$)|.+$", re.DOTALL)


@dataclass(frozen=True)
class Chapter:
    first_turn: int
    last_turn: int
    date: str  # The in-world date its first turn began on.
    paragraphs: tuple[str, ...]
    words: int


@dataclass(frozen=True)
class Novel:
    name: str
    first_date: str
    last_date: str
    chapters: tuple[Chapter, ...]  # Empty when no turn holds any story yet.


def prose(narration: str) -> list[str]:
    """A turn's paragraphs without the engine's notices or any sentence that holds such a mark."""
    kept = []
    for block in _BLANK_LINES.split(_NOTICE_AND_SPACE.sub(" ", narration)):
        if ODDS_MARK.search(block):
            block = "".join(s for s in _SENTENCE.findall(block) if not ODDS_MARK.search(s))
        if text := block.strip():
            kept.append(text)
    return kept


def _word_count(paragraphs: list[str]) -> int:
    return sum(len(p.split()) for p in paragraphs)


def _scenes(db: Database, timeline_id: str) -> list[tuple[int, int]]:
    """Every turn in scenes: the stored summaries' spans, the scenes closed since, then the open turns."""
    spans = [(s.span_start, s.span_end) for s in db.summaries(timeline_id) if s.level == "scene"]
    last = db.last_turn(timeline_id)
    spans += scene_spans(db.events(timeline_id), spans[-1][1] if spans else 0, last)
    after = spans[-1][1] if spans else 0
    return spans + ([(after + 1, last)] if after < last else [])


def build(db: Database, timeline_id: str) -> Novel:
    """Read one timeline's prose into chapters of whole scenes."""
    final = db.load_state(timeline_id)
    # A fallback turn holds the engine's stand-in text, not story, and one that was taken back never happened
    # (D-207): None marks the break it leaves.
    told = {
        t.turn: None if t.is_fallback or t.taken_back else prose(t.narration) for t in db.turns(timeline_id)
    }
    spans: list[tuple[int, int]] = []
    start, words = None, 0
    for first, last in _scenes(db, timeline_id):
        start = first if start is None else start
        words += sum(_word_count(told.get(turn) or []) for turn in range(first, last + 1))
        if words >= CHAPTER_MIN_WORDS:
            spans.append((start, last))
            start, words = None, 0
    if start is not None:  # Too short for a chapter of its own, so it joins the one before it.
        spans.append((spans.pop()[0] if spans else start, last))
    if not any(told.values()):
        spans = []

    events = db.events(timeline_id)
    state, done = GameState(), -1  # The state after turn `done`.
    chapters = []
    for first, last in spans:
        own = [(e["type"], e["payload"]) for e in events if done < e["turn"] < first]
        state, done = replay(own, state), first - 1
        paragraphs: list[str] = []
        for turn in range(first, last + 1):
            text = told.get(turn, [])
            if text is not None:
                paragraphs += text
            elif paragraphs and paragraphs[-1] != SCENE_BREAK:
                paragraphs.append(SCENE_BREAK)
        if paragraphs[-1] == SCENE_BREAK:
            paragraphs.pop()
        count = _word_count([p for p in paragraphs if p != SCENE_BREAK])
        chapters.append(Chapter(first, last, format_date(date_of(state.day)), tuple(paragraphs), count))
    ending = format_date(date_of(final.day))
    return Novel(
        name=final.name or "An unwritten character",
        first_date=chapters[0].date if chapters else ending,
        last_date=ending,
        chapters=tuple(chapters),
    )


def render(novel: Novel) -> str:
    """The book as Markdown: the name and dates, then each chapter under its number and date."""
    dates = [novel.first_date] + ([novel.last_date] if novel.last_date != novel.first_date else [])
    out = [f"# {novel.name}", f"*{' to '.join(dates)}*"]
    for number, chapter in enumerate(novel.chapters, start=1):
        out += [f"## Chapter {number}", f"*{chapter.date}*", *chapter.paragraphs]
    return "\n\n".join(out) + "\n"
