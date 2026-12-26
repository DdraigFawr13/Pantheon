"""Token estimates, the chronicle cap and the per-turn trim (M3, MEM-04, D-086).

The budget covers one model call's layers 3 to 8 as text: the recent turns, the Story so far, the lore and
dossiers, the sheet, the due material and the player's words with the reminder. The cached system blocks
and the tool definitions are fixed and not counted (spec Builder notes, "Budget scope").
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from pantheon.storage.db import Summary

CHRONICLE_CAP = 3_000  # Estimated tokens for the Story so far layer (D-086).
MAX_INPUT = 20_000  # `max_input_tokens_per_turn` (MEM-04); `Config` reads the owner's value.
MIN_RECENT = 2  # Trimming never takes the recent turns below this (D-086 trim order).


def estimate(text: str) -> int:
    """An estimate, not a count: a quarter of the characters, rounded up (D-086)."""
    return math.ceil(len(text) / 4)


def chronicle(summaries: list[Summary], cap: int = CHRONICLE_CAP) -> str:
    """The Story so far: the newest chapter, the open chapter's scenes, then older chapters, under the cap.

    Older chapters that do not fit drop out of this layer (S2 makes them reachable by retrieval). What is
    kept prints in story order, chapters before the scenes that follow them.
    """
    return story_text(chronicle_kept(summaries, cap))


def chronicle_kept(summaries: list[Summary], cap: int = CHRONICLE_CAP) -> list[Summary]:
    """The summaries `chronicle` keeps, most wanted first: the newest chapter is first, and the end of the
    list goes first when the turn is over budget (older chapters, then the open chapter's oldest scenes)."""
    chapters = sorted((s for s in summaries if s.level == "chapter"), key=lambda s: s.span_start)
    done = chapters[-1].span_end if chapters else 0
    open_scenes = sorted(
        (s for s in summaries if s.level == "scene" and s.span_start > done), key=lambda s: s.span_start
    )
    wanted = [*chapters[-1:], *reversed(open_scenes), *reversed(chapters[:-1])]
    kept: list[Summary] = []
    used = 0
    for summary in wanted:
        cost = estimate(summary_line(summary)) + 1
        if used + cost > cap:
            continue
        kept.append(summary)
        used += cost
    return kept


def story_text(kept: list[Summary]) -> str:
    """The kept summaries in story order, chapters before the scenes that follow them."""
    ordered = sorted(kept, key=lambda s: (s.span_start, s.level != "chapter"))
    return "\n".join(summary_line(s) for s in ordered)


def summary_line(summary: Summary) -> str:
    if summary.text.startswith("Turns "):  # The engine's template already says where it falls.
        return f"- {summary.text}"
    where = "Chapter, turns" if summary.level == "chapter" else "Turns"
    return f"- {where} {summary.span_start} to {summary.span_end}: {summary.text}"


@dataclass(frozen=True)
class Memory:
    """Layers 4 and 5 in the parts the trim can drop (`pantheon.memory.layers`)."""

    story: list[Summary] = field(default_factory=list)  # `chronicle_kept` order: the newest chapter first.
    digests: list[str] = field(default_factory=list)  # Each lore file's opening: never trimmed.
    found: list[str] = field(default_factory=list)  # Retrieved sections and dossiers, best rank first.

    def text(self) -> str:
        story = story_text(self.story)
        lore = "\n\n".join([*self.digests, *self.found])
        parts = [f"[Story so far:\n{story}]"] if story else []
        if lore:
            parts.append(f"[Lore and dossiers for this turn:\n{lore}]")
        return "\n".join(parts)


@dataclass(frozen=True)
class Fit:
    """What one model call sends after the trim, and its estimate (D-086)."""

    recent: list[tuple[str, str]]
    memory: str
    estimate: int
    over: bool  # Still over the cap with nothing left to trim: sent anyway and logged `over_budget`.
    trimmed: list[str]  # What was dropped, one note per kind, for the turn's log.
    parts: Memory = field(default_factory=Memory)  # `memory` before it became one text.


def latest(memory: str, rest: str) -> str:
    """The latest message: layers 4 and 5 first, then the sheet, due material and the player (D-086)."""
    return f"{memory}\n{rest}" if memory else rest


def turn_estimate(recent: list[tuple[str, str]], latest_message: str) -> int:
    """One estimate over everything the call sends as text below the cached prefix."""
    chars = sum(len(said) + len(narration) for said, narration in recent) + len(latest_message)
    return math.ceil(chars / 4)


def fit(recent: list[tuple[str, str]], memory: Memory, rest: str, cap: int = MAX_INPUT) -> Fit:
    """Trim one call to `cap` estimated tokens in D-086's order.

    Recent turns go first, oldest first, down to `MIN_RECENT`; then retrieved sections, lowest rank first;
    then the Story so far from its least wanted end (older chapters, then the open chapter's oldest scenes).
    The sheet, the due material, the core digests and the newest chapter are never trimmed. Still over: the
    call goes out as it is and `over` is set.
    """
    recent = list(recent)
    mem = replace(memory, story=list(memory.story), found=list(memory.found))
    dropped = {"recent turn": 0, "lore section": 0, "story summary": 0}

    def total() -> int:
        return turn_estimate(recent, latest(mem.text(), rest))

    while total() > cap and len(recent) > MIN_RECENT:
        recent.pop(0)
        dropped["recent turn"] += 1
    while total() > cap and mem.found:
        mem.found.pop()
        dropped["lore section"] += 1
    newest_chapter = 1 if mem.story and mem.story[0].level == "chapter" else 0
    while total() > cap and len(mem.story) > newest_chapter:
        mem.story.pop()
        dropped["story summary"] += 1
    used = total()
    notes = [f"trimmed {n} {_plural(kind, n)}" for kind, n in dropped.items() if n]
    return Fit(recent, mem.text(), used, used > cap, notes, mem)


def _plural(kind: str, n: int) -> str:
    if n == 1:
        return kind
    return kind[:-1] + "ies" if kind.endswith("y") else kind + "s"
