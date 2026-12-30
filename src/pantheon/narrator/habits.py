"""How the last scenes closed, for the next brief, so that scenes don't all close alike (D-235)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from pantheon.narrator.notices import NOTICE, ODDS_MARK

SCENES = 3  # How many of the last scenes the brief looks at.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _paragraphs(scene: str) -> list[str]:
    """A scene as the narrator wrote it, without dice lines and odds."""
    text = ODDS_MARK.sub("", NOTICE.sub("", scene))
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def endings_line(scenes: Sequence[str]) -> str:
    """The last scenes' closing sentences side by side: a narrator sees its own habit once it is laid out,
    and no list of words catches every threat (D-235, "Plain talk"). The newest is not quoted: the narrator
    has just written it, and a brief never reads it back (D-252)."""
    if len(scenes) < SCENES:
        return ""
    before = [_paragraphs(scene) for scene in scenes[-SCENES:-1]]
    shown = " / ".join(_SENTENCE_END.split(paragraphs[-1])[-1] for paragraphs in before if paragraphs)
    return (
        f"[The two scenes before the last one closed on: {shown} Vary the phrasing where it helps. "
        "The same problem can carry several turns. Let the situation decide where to stop.]"
    )


_HOUR = re.compile(
    r"\b(?:midnight|noon|dawn|dusk|sunrise|sunset|"
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) "
    r"(?:o['\u2019]clock|in the (?:morning|afternoon|evening)|at night(?:, before dawn)?))\b",
    re.IGNORECASE,
)


def hour_line(scenes: Sequence[str]) -> str:
    """An advisory cue from the preceding scene only. A mention may be a plan or recollection."""
    if not scenes:
        return ""
    mentions = _HOUR.findall(" ".join(_paragraphs(scenes[-1])))
    if not mentions:
        return ""
    return (
        f"[Last time mentioned in the previous scene: {mentions[-1]}. It may be a plan or a memory. "
        "Use the sheet's date and hour for now. Respect elapsed time and any story clock.]"
    )
