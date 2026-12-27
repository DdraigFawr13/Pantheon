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
        f"[The two scenes before the last one closed on: {shown} End this one on another kind of thing than "
        "those and the last.]"
    )
