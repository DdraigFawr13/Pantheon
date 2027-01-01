"""ENG-06 (D-196): a snapshot from an older build lacks the fields added since. It must not stand in for the
events, which hold what those fields should say."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.state import EventRecord, GameState, replay
from pantheon.storage.db import SNAPSHOT_EVERY, Database, TurnRecord

EVENTS: list[EventRecord] = [
    ("profession_chosen", {"profession": "enchanter"}),
    (
        "npc_introduced",
        {
            "id": "tam",
            "name": "Tam",
            "role": "smith",
            "tier": 1,
            "disposition": "neutral",
            "turn": 1,
            "trust": 0,
        },
    ),
]
LATER: list[EventRecord] = [
    ("skill_resolved", {"affinity": "tide", "clean": True, "form": "mend", "skill": "mending_tide"})
]


def saved(db: Database, drop: Any = None) -> str:
    """A run with a snapshot and one turn after it. `drop` edits the snapshot as an older build left it."""
    tid = db.create_timeline(seed=1, rng_state={})
    state = replay(EVENTS)
    db.commit_turn(tid, TurnRecord(SNAPSHOT_EVERY, "a", "b"), EVENTS, {}, state)
    if drop is not None:
        old = json.loads(state.model_dump_json())
        drop(old)
        db.conn.execute("UPDATE snapshot SET state_json = ? WHERE timeline_id = ?", (json.dumps(old), tid))
        db.conn.commit()
    db.commit_turn(tid, TurnRecord(SNAPSHOT_EVERY + 1, "c", "d"), LATER, {}, replay(LATER, state))
    return tid


def stored(db: Database) -> list[tuple[Any, ...]]:
    return [tuple(r) for r in db.conn.execute("SELECT turn, state_json FROM snapshot ORDER BY turn")]


@pytest.mark.parametrize(
    "drop",
    [
        lambda old: old.pop("profession_level"),
        lambda old: old.update(profession_level="invalid"),
        lambda old: old["npcs"][0].pop("betrayed"),  # Inside a person, as well as at the top.
    ],
)
def test_eng06_a_snapshot_that_lacks_a_field_gives_way_to_the_events(tmp_path: Path, drop: Any) -> None:
    with Database.open(tmp_path / "p.db") as db:
        tid = saved(db, drop)
        db.conn.execute("UPDATE event SET payload_json = replace(payload_json, 'Tam', 'Tamsin')")
        db.conn.commit()  # So a state read from the events can be told from the snapshot's.
        before = stored(db)
        state = db.load_state(tid)
        assert (state.profession_level, state.npcs[0].name) == (1, "Tamsin")
        assert state.skill_clean_uses == {"mending_tide": 1}
        assert stored(db) == before  # Loading writes nothing to the save.


def test_eng06_a_snapshot_from_this_build_is_still_used(tmp_path: Path) -> None:
    with Database.open(tmp_path / "p.db") as db:
        tid = saved(db)
        db.conn.execute("DELETE FROM event WHERE turn <= ?", (SNAPSHOT_EVERY,))
        db.conn.commit()
        state: GameState = db.load_state(tid)
        assert state.profession_level == 1 and state.npcs[0].name == "Tam"


def test_unreadable_cache_and_history(tmp_path: Path) -> None:
    from pantheon.storage.db import SaveError

    with Database.open(tmp_path / "p.db") as db:
        tid = saved(db)
        db.conn.execute("UPDATE snapshot SET state_json = '{'")
        before = stored(db)
        assert db.load_state(tid) == replay(EVENTS + LATER)
        assert stored(db) == before
        db.conn.execute("UPDATE event SET payload_json = '{' WHERE seq = 0")
        with pytest.raises(SaveError):
            db.load_state(tid)
        db.conn.execute("DELETE FROM event WHERE seq = 0")
        with pytest.raises(SaveError, match="incomplete"):
            db.load_state(tid)
        assert stored(db) == before
