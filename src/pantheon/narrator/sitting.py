"""What the narrator has read this sitting, so that a turn's brief tells only what is new (MF17.S3, D-252).

`session prompt` starts a sitting: it prints the fixed rules and all the lasting material once, and notes a
mark for each piece in a file beside the save. From then on a brief leaves out a piece whose words have not
changed since, and names it instead. Whatever may ask for something this turn (a due hook, a foe, an offer)
is no such piece and is told every time. Without that file every brief is whole, as in `pantheon play`,
which sends each call from scratch.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path

RULES = "rules"  # The one group that is the same for every run.
BEHIND = "what is true behind the story"
# These are listed on the sheet or stand for themselves, so a brief names the group and not each piece.
_WHOLE = ("the character's skills", "the character's paths", "the price list", BEHIND, RULES)
AGAIN = "If you no longer have any of it, run `session prompt` before you go on"


class Kept(str):
    """A line of the brief that stays true until its words change. `group` and `name` say what it is, for the
    briefs that leave it out; a line with no name is its group's heading. `more` is told with it, but only by
    a narrator who reads it once."""

    group: str
    name: str
    more: str

    def __new__(cls, text: str, group: str, name: str = "", more: str = "") -> Kept:
        line = super().__new__(cls, text)
        line.group, line.name, line.more = group, name, more
        return line


class Sitting:
    """The marks of one narrator's sitting, for one run (`timeline`)."""

    def __init__(self, path: Path, timeline: str) -> None:
        self.path, self.timeline = path, timeline
        self.on = path.exists()
        self.marks: dict[str, dict[str, str]] = {}
        if self.on:
            try:
                found = json.loads(path.read_text(encoding="utf-8"))
                self.marks = {str(t): dict(rows) for t, rows in found.items()}
            except (OSError, ValueError, AttributeError, TypeError):
                self.marks = {}  # Unreadable: everything is told again.

    def begin(self) -> None:
        """A narrator who has read nothing yet."""
        self.on, self.marks = True, {}

    def save(self) -> None:
        if not self.on:
            return
        temp = self.path.with_name(self.path.name + ".tmp")
        temp.write_text(json.dumps(self.marks), encoding="utf-8")
        os.replace(temp, self.path)

    def _rows(self, group: str) -> dict[str, str]:
        return self.marks.setdefault("" if group == RULES else self.timeline, {})

    def has(self, group: str, name: str, text: str) -> bool:
        """Whether this narrator has read these very words."""
        return self.on and self._rows(group).get(f"{group}|{name}") == _mark(text)

    def read(self, group: str, name: str, text: str) -> None:
        if self.on:
            self._rows(group)[f"{group}|{name}"] = _mark(text)

    def tell(self, lines: Iterable[str], *, extras: bool = True) -> tuple[list[str], dict[str, list[str]]]:
        """The lines to print, and the names of those left out, by group. What is printed counts as read."""
        told: list[str] = []
        left: dict[str, list[str]] = {}
        heads: dict[str, str] = {}
        for line in lines:
            if not isinstance(line, Kept):
                told.append(line)
            elif not line.name:
                heads[line.group] = line
            elif self.has(line.group, line.name, line):
                left.setdefault(line.group, []).append(line.name)
            else:
                if head := heads.pop(line.group, ""):
                    told.append(head)
                told.append(f"{line} {line.more}" if extras and self.on and line.more else str(line))
                self.read(line.group, line.name, line)
        return told, left


def left_line(left: dict[str, list[str]]) -> str:
    """What a brief leaves out, by name: what stands here is still so, and what doesn't is gone."""
    if not left:
        return ""
    said = [group if group in _WHOLE else f"{group}: {', '.join(names)}" for group, names in left.items()]
    return f"[As you read it this sitting, and still so: {'; '.join(said)}. {AGAIN}.]"


def _mark(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]
