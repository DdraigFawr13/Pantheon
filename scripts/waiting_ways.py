"""Which skills that characters hold have no ways of their own to grow yet (MF23, D-325), and which evolutions
are still to be written for a character who picked the skills for them (D-327).

  uv run python scripts/waiting_ways.py <save> [<save> ...]

A save is a .db file, or the .sql backup of one from the `saves` branch. Saves are only read. The skill
nearest to its next growth comes first: its five ways are the next to write (docs/specs/true-growth.md).
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from pantheon.engine import evolutions, skill_growth
from pantheon.engine.state import GameState
from pantheon.engine.traits import plain_skill
from pantheon.storage.db import Database
from pantheon.world.loader import load_world
from pantheon.world.schemas import GameData

WORLD = Path(__file__).resolve().parent.parent / "world"


def waiting(state: GameState, data: GameData) -> list[tuple[int, str]]:
    """Each such skill, with the uses left until it grows: none left means that its choice waits already."""
    found = []
    for skill_id in state.skills:
        skill = plain_skill(state, data, skill_id)
        if skill is None or not skill_growth.waits(state, data, skill):
            continue
        if progress := skill_growth.progress(state, data, skill):
            found.append((max(0, progress[1] - progress[0]), skill.name))
    return sorted(found)


def unwritten(state: GameState, data: GameData) -> list[tuple[str, ...]]:
    """The skills, or pairs of them, whose evolution this character waits for (docs/specs/evolutions.md). One
    skill may stand there twice."""
    rows = [
        [s for i in p.skills if (s := plain_skill(state, data, i)) is not None]
        for p in evolutions.missing(state, data)
    ]
    return [tuple(s.name for s in row) for row in rows]


def last_state(save: Path) -> GameState | None:
    """The newest state of a save, read from a copy."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "copy.db"
        if save.suffix == ".sql":
            made = sqlite3.connect(copy)
            made.executescript(save.read_text(encoding="utf-8"))
            made.close()
        else:
            copy.write_bytes(save.read_bytes())
        with Database.open(copy) as db:
            timeline = db.latest_timeline()
            return db.load_state(timeline) if timeline is not None else None


def main(paths: Sequence[str]) -> int:
    if not paths:
        print(__doc__)
        return 2
    data = load_world(WORLD).data
    assert data is not None
    for path in map(Path, paths):
        state = last_state(path)
        if state is None:
            print(f"{path.name}: no character yet")
            continue
        found = waiting(state, data)
        print(f"{path.name}: {state.name}, {len(found)} skills without ways of their own")
        for left, name in found:
            print(f"  {name}: {f'grows after {left} more uses' if left else 'ready to grow, and waits'}")
        for names in unwritten(state, data):
            print(f"  no evolution written for {' and '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
