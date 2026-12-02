"""Token estimates and the chronicle cap (M3, MEM-04, D-086). The trim order comes in S3."""

from __future__ import annotations

import math

from pantheon.storage.db import Summary

CHRONICLE_CAP = 3_000  # Estimated tokens for the Story so far layer (D-086).


def estimate(text: str) -> int:
    """An estimate, not a count: a quarter of the characters, rounded up (D-086)."""
    return math.ceil(len(text) / 4)


def chronicle(summaries: list[Summary], cap: int = CHRONICLE_CAP) -> str:
    """The Story so far: the newest chapter, the open chapter's scenes, then older chapters, under the cap.

    Older chapters that do not fit drop out of this layer (S2 makes them reachable by retrieval). What is
    kept prints in story order, chapters before the scenes that follow them.
    """
    chapters = sorted((s for s in summaries if s.level == "chapter"), key=lambda s: s.span_start)
    done = chapters[-1].span_end if chapters else 0
    open_scenes = sorted(
        (s for s in summaries if s.level == "scene" and s.span_start > done), key=lambda s: s.span_start
    )
    wanted = [*chapters[-1:], *reversed(open_scenes), *reversed(chapters[:-1])]
    kept: list[Summary] = []
    used = 0
    for summary in wanted:
        cost = estimate(_line(summary)) + 1
        if used + cost > cap:
            continue
        kept.append(summary)
        used += cost
    kept.sort(key=lambda s: (s.span_start, s.level != "chapter"))
    return "\n".join(_line(s) for s in kept)


def _line(summary: Summary) -> str:
    if summary.text.startswith("Turns "):  # The engine's template already says where it falls.
        return f"- {summary.text}"
    where = "Chapter, turns" if summary.level == "chapter" else "Turns"
    return f"- {where} {summary.span_start} to {summary.span_end}: {summary.text}"
