"""Ended characters from the owner's other games, for a new one to pick from (MF.S11, D-179).

`scripts/saves.sh pull` of a new run hands over text copies of the other runs' saves. Each is built into a
throwaway database, read, and dropped: no save and no branch is ever written. What a new game may use goes
to `past.json` beside its own save, and `session create --past <id>` copies one record from there.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from pantheon.engine import past
from pantheon.engine.state import GameState, PastRecord
from pantheon.engine.talent_draw import LEGENDARY
from pantheon.engine.unique.kept import KIND
from pantheon.storage.db import Database, SaveError
from pantheon.world.schemas import GameData

FILE = "past.json"
HAD = "had-talents.txt"


@dataclass(frozen=True)
class Found:
    """`ended` maps an id (the run, then `<run>.2` for the second in one save) to a record; `going` names
    the characters still in play, and `unread` the runs that could not be read."""

    ended: dict[str, PastRecord]
    going: list[str]
    unread: list[str]


def characters(db: Database) -> list[GameState]:
    """The newest state of each character in a save: a first timeline and every fork of it are one."""
    newest: dict[str, str] = {}
    root: dict[str, str] = {}
    for tid, parent, _ in db.timelines():  # Oldest first, so a fork always follows its parent.
        root[tid] = root[parent] if parent is not None else tid
        newest[root[tid]] = tid
    return [state for state in map(db.load_state, newest.values()) if state.created]


def had_talents(db: Database, there: Path, data: GameData) -> frozenset[str]:
    """The unique and Legendary Talents of every character so far, none of which is dealt again (D-261): those
    in this save, and those of the other runs, deleted ones too, as `scripts/saves.sh pull` lists them in
    `there`."""
    here = {t for s in characters(db) for t in s.talent_ids}
    try:
        listed = there.read_text(encoding="utf-8").split()
    except OSError:
        listed = []
    known = data.talents.talents if data.talents is not None else ()
    legends = {t.id for t in known if t.rarity == LEGENDARY}
    return frozenset(t for t in (*here, *listed) if t.startswith(f"{KIND}_") or t in legends)


def gather(folder: Path, data: GameData) -> Found:
    """Read every `<run>.sql` in the folder."""
    from pantheon.ui.cli.session import SessionError, import_db  # Here: session imports this module.

    ended: dict[str, PastRecord] = {}
    going: list[str] = []
    unread: list[str] = []
    for dump in sorted(folder.glob("*.sql"), key=lambda p: (p.stem != "main", p.stem)):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / "copy.db"
            try:
                import_db(dump, copy)
                with Database.open(copy) as db:
                    states = characters(db)
            except (SessionError, SaveError, sqlite3.Error, OSError, ValueError) as exc:
                unread.append(f"{dump.stem}: {exc}")
                continue
        over = [s for s in states if s.dead or s.retired]
        going += [s.name for s in states if not (s.dead or s.retired)]
        for number, state in enumerate(over, 1):
            ended[dump.stem if number == 1 else f"{dump.stem}.{number}"] = past.record(state, data)
    return Found(ended, going, unread)


def write(found: Found, out: Path) -> None:
    rows = {k: r.model_dump(mode="json") for k, r in found.ended.items()}
    out.write_text(json.dumps({"ended": rows, "going": found.going}, indent=1), encoding="utf-8")


def read(path: Path) -> Found:
    """What `write` left, or nobody: a missing or broken list never stops a new game."""
    try:
        held: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        ended = {k: PastRecord.model_validate(r) for k, r in held["ended"].items()}
        return Found(ended, [str(n) for n in held["going"]], [])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ValidationError):
        return Found({}, [], [])


def form(found: Found, data: GameData) -> dict[str, Any] | None:
    """The choice on the new-character form, or None with nobody to choose."""
    if not found.ended or data.past is None:
        return None
    hint = (
        f"They lived about {data.past.years} years before you. Word of them reaches you once your own story "
        "is under way."
    )
    if found.going:
        names = list(dict.fromkeys(found.going))
        those = "that game is" if len(names) == 1 else "those games are"
        verb = "isn't" if len(names) == 1 else "aren't"
        hint += f" {' and '.join(names)} {verb} listed: {those} still going."
    return {"rows": [[k, r.name, past.summary(r, data)] for k, r in found.ended.items()], "hint": hint}
