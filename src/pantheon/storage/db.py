"""SQLite storage (architecture section 5). WAL mode; every write is one transaction (OPS-03).

The event table is the only source of game state (ENG-06). Saves carry a schema version;
a newer save is refused and never written to (ENG-10, GAME-05).
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from pantheon.engine import legend_back
from pantheon.engine.state import PLAYER_SETTINGS, EventRecord, GameState, replay
from pantheon.engine.version import RULES_VERSION, SCHEMA_VERSION

SNAPSHOT_EVERY = 10


def _is_whole(value: Any) -> bool:
    """Whether a loaded snapshot named every field this build has. One it lacks, at any depth, came from an
    older build and holds a default, not what the events say (D-196)."""
    if isinstance(value, BaseModel):
        fields = type(value).model_fields
        return fields.keys() <= value.model_fields_set and all(_is_whole(getattr(value, f)) for f in fields)
    if isinstance(value, dict):
        return all(_is_whole(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(_is_whole(v) for v in value)
    return True


class SaveError(RuntimeError):
    """A save file this version of the game must not open."""


class ForkError(SaveError):
    """A fork or timeline request this save cannot honestly meet."""


@dataclass(frozen=True)
class Summary:
    """A stored scene or chapter summary (M3, D-086): turns `span_start` to `span_end`."""

    level: str
    span_start: int
    span_end: int
    text: str


@dataclass(frozen=True)
class StoryNote:
    """What the player told the narrator about the telling, outside play (D-291). `n` counts from 1."""

    n: int
    turn: int
    text: str
    followed: bool


@dataclass(frozen=True)
class TurnRecord:
    turn: int
    player_input: str
    narration: str
    is_fallback: bool = False
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    taken_back: bool = False  # Undone by a Take It Back Talent (D-207): told, but it never happened.


_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS timeline (
    id TEXT PRIMARY KEY, parent_id TEXT, fork_turn INTEGER, seed INTEGER NOT NULL,
    rng_state TEXT NOT NULL, rules_version TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS event (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), seq INTEGER NOT NULL, turn INTEGER NOT NULL,
    type TEXT NOT NULL, payload_json TEXT NOT NULL, PRIMARY KEY (timeline_id, seq)
);
CREATE TABLE IF NOT EXISTS snapshot (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, state_json TEXT NOT NULL,
    PRIMARY KEY (timeline_id, turn)
);
CREATE TABLE IF NOT EXISTS turn (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, player_input TEXT NOT NULL,
    narration TEXT NOT NULL, is_fallback INTEGER NOT NULL DEFAULT 0, tokens_in INTEGER, tokens_cached INTEGER,
    tokens_out INTEGER, PRIMARY KEY (timeline_id, turn)
);
CREATE TABLE IF NOT EXISTS summary (
    timeline_id TEXT NOT NULL REFERENCES timeline(id),
    level TEXT NOT NULL CHECK (level IN ('scene', 'chapter')),
    span_start INTEGER NOT NULL, span_end INTEGER NOT NULL, text TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS summary_span ON summary (timeline_id, level, span_start);
CREATE TABLE IF NOT EXISTS rng_checkpoint (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), turn INTEGER NOT NULL, stream TEXT NOT NULL,
    state TEXT NOT NULL, PRIMARY KEY (timeline_id, turn, stream)
);
CREATE TABLE IF NOT EXISTS story_note (
    timeline_id TEXT NOT NULL REFERENCES timeline(id), n INTEGER NOT NULL, turn INTEGER NOT NULL,
    text TEXT NOT NULL, followed INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (timeline_id, n), UNIQUE (timeline_id, turn, text)
);
"""


def _upgrade_1_to_2(conn: sqlite3.Connection) -> None:
    """Add per-turn RNG records for forks (ENG-08). A schema 1 save kept only its latest RNG state."""
    conn.execute(
        "CREATE TABLE rng_checkpoint (timeline_id TEXT NOT NULL REFERENCES timeline(id),"
        " turn INTEGER NOT NULL, stream TEXT NOT NULL, state TEXT NOT NULL,"
        " PRIMARY KEY (timeline_id, turn, stream))"
    )
    for tid, rng_state in conn.execute("SELECT id, rng_state FROM timeline").fetchall():
        (turn,) = conn.execute(
            "SELECT COALESCE(MAX(turn), 0) FROM event WHERE timeline_id = ?", (tid,)
        ).fetchone()
        for stream, state in json.loads(rng_state).items():
            conn.execute(
                "INSERT INTO rng_checkpoint (timeline_id, turn, stream, state) VALUES (?, ?, ?, ?)",
                (tid, turn, stream, json.dumps(state)),
            )


def _upgrade_2_to_3(conn: sqlite3.Connection) -> None:
    """One summary per span (M3, D-086). Play never wrote the table before schema 3, so a duplicate row can
    only be a copy; the first one written is kept."""
    conn.execute(
        "DELETE FROM summary WHERE rowid NOT IN"
        " (SELECT MIN(rowid) FROM summary GROUP BY timeline_id, level, span_start)"
    )
    conn.execute("CREATE UNIQUE INDEX summary_span ON summary (timeline_id, level, span_start)")


def _new_cp(old_cp: int) -> int:
    """Old copper (12 to the silver) as new copper (100 to the silver), rounded half up (D-150)."""
    return (old_cp * 25 + 1) // 3


def _upgrade_3_to_4(conn: sqlite3.Connection) -> None:
    """The x10 coin ladder (D-150): a silver keeps its worth and now holds 100 copper, not 12. Each timeline's
    purse is re-counted as a running total, so every rounding lands once and the purse after any event is
    its old worth in new copper; snapshots get the same total. A cure's listed cost is re-counted alone."""
    for (tid,) in conn.execute("SELECT id FROM timeline").fetchall():
        purse = 0  # Old copper.
        rows = conn.execute(
            "SELECT seq, type, payload_json FROM event WHERE timeline_id = ? ORDER BY seq", (tid,)
        ).fetchall()
        for seq, type_, payload_json in rows:
            payload = json.loads(payload_json)
            if type_ == "character_created":
                purse += int(payload["coin"]) * 12
                continue
            if type_ == "currency_changed":
                after = purse + int(payload["delta_cp"])
                payload["delta_cp"] = _new_cp(after) - _new_cp(purse)
                purse = after
            elif type_ == "injury_cured" and payload.get("cost_cp"):
                payload["cost_cp"] = _new_cp(int(payload["cost_cp"]))
            else:
                continue
            conn.execute(
                "UPDATE event SET payload_json = ? WHERE timeline_id = ? AND seq = ?",
                (json.dumps(payload), tid, seq),
            )
        snaps = conn.execute("SELECT turn, state_json FROM snapshot WHERE timeline_id = ?", (tid,)).fetchall()
        for turn, state_json in snaps:
            state = json.loads(state_json)
            old = int(state.get("coin", 0)) * 12 + int(state.get("coin_cp", 0))
            state["coin"], state["coin_cp"] = divmod(_new_cp(old), 100)
            conn.execute(
                "UPDATE snapshot SET state_json = ? WHERE timeline_id = ? AND turn = ?",
                (json.dumps(state), tid, turn),
            )


_FORK_COPIES = (  # Fixed names, never input: table, columns, and the column that limits the copy.
    ("event", "seq, turn, type, payload_json", "turn"),
    ("snapshot", "turn, state_json", "turn"),
    ("turn", "turn, player_input, narration, is_fallback, tokens_in, tokens_cached, tokens_out", "turn"),
    ("summary", "level, span_start, span_end, text", "span_end"),
    ("rng_checkpoint", "turn, stream, state", "turn"),
    ("story_note", "n, turn, text, followed", "turn"),
)
# One step per schema version. Each runs in one transaction, so a failure leaves the save as it was (ENG-10).
UPGRADES: dict[int, Callable[[sqlite3.Connection], None]] = {
    1: _upgrade_1_to_2,
    2: _upgrade_2_to_3,
    3: _upgrade_3_to_4,
}


class Database:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @classmethod
    def open(cls, path: Path) -> Database:
        path.parent.mkdir(parents=True, exist_ok=True)
        existed = path.exists()
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            if existed:
                cls._prepare_existing(conn, path)
        except (SaveError, sqlite3.Error, ValueError, KeyError) as exc:
            conn.close()
            if isinstance(exc, SaveError):
                raise
            raise SaveError(f"{path} cannot be read as a Pantheon save, so it was left alone: {exc}") from exc
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.executescript(_SCHEMA)
            conn.execute(
                "INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),)
            )
        return cls(conn)

    @classmethod
    def _prepare_existing(cls, conn: sqlite3.Connection, path: Path) -> None:
        """Refuse what must not be opened and upgrade an older save one step at a time (GAME-05)."""
        (tables,) = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
        version = cls._read_version(conn)
        if version is None:
            if tables:
                raise SaveError(f"{path} is not a Pantheon save, so it was left alone.")
            return
        if version > SCHEMA_VERSION:
            raise SaveError(
                f"{path} was saved by a newer version of Pantheon (schema {version} > {SCHEMA_VERSION})."
            )
        if version < SCHEMA_VERSION:
            cls._backup(conn, path, version)
        while version < SCHEMA_VERSION:
            version = cls._upgrade_step(conn, path, version)

    @staticmethod
    def _backup(conn: sqlite3.Connection, path: Path, version: int) -> None:
        """Copy the old save beside it before changing it. An earlier copy is never replaced."""
        target = path.with_name(f"{path.name}.schema{version}.bak")
        if target.exists():
            return
        copy = sqlite3.connect(target)
        try:
            conn.backup(copy)
        finally:
            copy.close()

    @staticmethod
    def _upgrade_step(conn: sqlite3.Connection, path: Path, version: int) -> int:
        step = UPGRADES.get(version)
        if step is None:
            raise SaveError(f"{path}: no upgrade from schema {version}, so it was left alone.")
        conn.execute("BEGIN IMMEDIATE")
        try:
            step(conn)
            conn.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(version + 1),))
        except (sqlite3.Error, ValueError, KeyError) as exc:
            conn.rollback()
            raise SaveError(f"{path}: the upgrade from schema {version} failed: {exc}") from exc
        conn.commit()
        return version + 1

    @staticmethod
    def _read_version(conn: sqlite3.Connection) -> int | None:
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        except sqlite3.DatabaseError as exc:
            if "no such table" in str(exc):
                return None
            raise
        return int(row[0]) if row else None

    def schema_version(self) -> int:
        version = self._read_version(self.conn)
        assert version is not None
        return version

    def create_timeline(
        self, seed: int, rng_state: dict[str, Any], events: Iterable[EventRecord] = ()
    ) -> str:
        """The timeline row, its RNG record and any first events (turn 0) in one transaction (OPS-03)."""
        tid = uuid.uuid4().hex
        with self.conn:
            self.conn.execute(
                "INSERT INTO timeline (id, seed, rng_state, rules_version, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (tid, seed, json.dumps(rng_state), RULES_VERSION, datetime.now(UTC).isoformat()),
            )
            self._record_rng(tid, 0, rng_state)
            for seq, (type_, payload) in enumerate(events):
                self.conn.execute(
                    "INSERT INTO event (timeline_id, seq, turn, type, payload_json) VALUES (?, ?, 0, ?, ?)",
                    (tid, seq, type_, json.dumps(payload, sort_keys=True)),
                )
        return tid

    def _record_rng(self, timeline_id: str, turn: int, moved: dict[str, Any]) -> None:
        self.conn.executemany(
            "INSERT OR REPLACE INTO rng_checkpoint (timeline_id, turn, stream, state) VALUES (?, ?, ?, ?)",
            [(timeline_id, turn, stream, json.dumps(state)) for stream, state in moved.items()],
        )

    def find_timeline(self, prefix: str) -> str:
        rows = self.conn.execute(
            "SELECT id FROM timeline WHERE substr(id, 1, length(?)) = ? ORDER BY rowid", (prefix, prefix)
        ).fetchall()
        if len(rows) != 1:
            raise ForkError(f"{len(rows)} timelines start with {prefix!r}; give one that names exactly one.")
        return str(rows[0][0])

    def seed(self, timeline_id: str) -> int:
        (seed,) = self.conn.execute("SELECT seed FROM timeline WHERE id = ?", (timeline_id,)).fetchone()
        return int(seed)

    def rng_state_at(self, timeline_id: str, turn: int) -> dict[str, Any]:
        """Each stream as it stood at the end of a turn, or ForkError if this save did not record that far."""
        streams = set(self.rng_state(timeline_id))
        found: dict[str, Any] = {}
        rows = self.conn.execute(
            "SELECT stream, state FROM rng_checkpoint WHERE timeline_id = ? AND turn <= ? ORDER BY turn",
            (timeline_id, turn),
        ).fetchall()
        for stream, state in rows:
            found[stream] = json.loads(state)
        if set(found) != streams:
            (first,) = self.conn.execute(
                "SELECT MIN(turn) FROM rng_checkpoint WHERE timeline_id = ?", (timeline_id,)
            ).fetchone()
            raise ForkError(
                f"This save only recorded its dice from turn {first}, so it cannot fork from turn {turn}."
            )
        return found

    def fork(self, timeline_id: str, turn: int) -> str:
        """A new timeline with everything up to the end of a turn and the RNG as it stood then (ENG-08)."""
        last = self.last_turn(timeline_id)
        if not 0 <= turn <= last:
            raise ForkError(f"There is no turn {turn} to fork from; this timeline has turns 0 to {last}.")
        rng_state = self.rng_state_at(timeline_id, turn)
        tid = uuid.uuid4().hex
        with self.conn:
            self.conn.execute(
                "INSERT INTO timeline (id, parent_id, fork_turn, seed, rng_state, rules_version, created_at)"
                " SELECT ?, id, ?, seed, ?, rules_version, ? FROM timeline WHERE id = ?",
                (tid, turn, json.dumps(rng_state), datetime.now(UTC).isoformat(), timeline_id),
            )
            for table, columns, limit in _FORK_COPIES:
                self.conn.execute(
                    f"INSERT INTO {table} (timeline_id, {columns}) SELECT ?, {columns} FROM {table}"
                    f" WHERE timeline_id = ? AND {limit} <= ?",
                    (tid, timeline_id, turn),
                )
        later: dict[str, Any] = {}
        for e in self.events(timeline_id, every=True):
            if e["type"] == "settings_set" and e["turn"] > turn:
                later |= {k: v for k, v in e["payload"].items() if k in PLAYER_SETTINGS}
        if later:  # The player's wishes, not part of the story they go back on (ENG-14).
            self.append_event(tid, turn + 1, "settings_set", later)
        return tid

    def append_event(self, timeline_id: str, turn: int, type_: str, payload: dict[str, Any]) -> int:
        with self.conn:
            (seq,) = self.conn.execute(
                "SELECT COALESCE(MAX(seq) + 1, 0) FROM event WHERE timeline_id = ?", (timeline_id,)
            ).fetchone()
            self.conn.execute(
                "INSERT INTO event (timeline_id, seq, turn, type, payload_json) VALUES (?, ?, ?, ?, ?)",
                (timeline_id, seq, turn, type_, json.dumps(payload, sort_keys=True)),
            )
        return int(seq)

    def latest_timeline(self) -> str | None:
        row = self.conn.execute(
            "SELECT id FROM timeline ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        return str(row[0]) if row else None

    def timelines(self) -> list[tuple[str, str | None, int | None]]:
        """Every timeline as (id, parent id, fork turn), oldest first; the last one is the latest."""
        rows = self.conn.execute(
            "SELECT id, parent_id, fork_turn FROM timeline ORDER BY created_at, rowid"
        ).fetchall()
        return [(str(i), p, f) for i, p, f in rows]

    def last_turn(self, timeline_id: str) -> int:
        (turn,) = self.conn.execute(
            "SELECT COALESCE(MAX(turn), 0) FROM turn WHERE timeline_id = ?", (timeline_id,)
        ).fetchone()
        return int(turn)

    def last_said(self, timeline_id: str) -> tuple[int, str] | None:
        """The number of the last saved turn, taken back or not, and what the player said in it."""
        row = self.conn.execute(
            "SELECT turn, player_input FROM turn WHERE timeline_id = ? ORDER BY turn DESC LIMIT 1",
            (timeline_id,),
        ).fetchone()
        return (int(row[0]), str(row[1])) if row else None

    def rng_state(self, timeline_id: str) -> dict[str, Any]:
        row = self.conn.execute("SELECT rng_state FROM timeline WHERE id = ?", (timeline_id,)).fetchone()
        state: dict[str, Any] = json.loads(row[0])
        return state

    def load_state(self, timeline_id: str) -> GameState:
        """Rebuild the state from the nearest snapshot and the events after it (ENG-06), or from every event
        if an older build wrote that snapshot. Reading never changes the save."""
        row = self.conn.execute(
            "SELECT turn, state_json FROM snapshot WHERE timeline_id = ? ORDER BY turn DESC LIMIT 1",
            (timeline_id,),
        ).fetchone()
        try:
            start = GameState.model_validate_json(row[1]) if row else None
        except ValidationError:
            logging.getLogger(__name__).warning(
                "Unreadable snapshot on %s. Replaying events.", timeline_id[:8]
            )
            start = None
        if start is not None and not _is_whole(start):
            start = None
        after = row[0] if start is not None else -1
        records = self.conn.execute(
            "SELECT seq, type, payload_json FROM event WHERE timeline_id = ? AND turn > ? ORDER BY seq",
            (timeline_id, after),
        ).fetchall()
        if (
            row
            and start is None
            and (not records or records[0][0] != 0 or any(record[0] != i for i, record in enumerate(records)))
        ):
            raise SaveError(f"Timeline {timeline_id[:8]} has incomplete event history.")
        try:
            logged = legend_back.live(
                {"seq": r[0], "type": r[1], "payload": json.loads(r[2])} for r in records
            )
            return replay(((e["type"], e["payload"]) for e in logged), start)
        except (
            ValueError,
            KeyError,
            TypeError,
        ) as exc:  # Never guess at a log this build cannot read (GAME-05).
            raise SaveError(f"Timeline {timeline_id[:8]} cannot be read by this build: {exc}") from exc

    def turns(self, timeline_id: str) -> list[TurnRecord]:
        """Every committed turn in order, for the chronicle and playtest write-ups."""
        rows = self.conn.execute(
            "SELECT turn, player_input, narration, is_fallback, tokens_in, tokens_cached, tokens_out"
            " FROM turn WHERE timeline_id = ? ORDER BY turn",
            (timeline_id,),
        ).fetchall()
        undone = self.taken_back(timeline_id)
        return [
            TurnRecord(
                int(r[0]),
                r[1],
                r[2],
                bool(r[3]),
                int(r[4] or 0),
                int(r[5] or 0),
                int(r[6] or 0),
                r[0] in undone,
            )
            for r in rows
        ]

    def taken_back(self, timeline_id: str) -> set[int]:
        """The turns a Take It Back Talent undid (D-207)."""
        rows = self.conn.execute(
            "SELECT payload_json FROM event WHERE timeline_id = ? AND type = ?",
            (timeline_id, legend_back.BACK),
        ).fetchall()
        return {int(json.loads(r[0])["turn"]) for r in rows}

    def _marked(self, timeline_id: str, rows: Iterable[sqlite3.Row]) -> list[tuple[int, str, str]]:
        """Turns as the narrator reads them: one that was taken back says so before what the player said."""
        undone = self.taken_back(timeline_id)
        return [
            (int(r[0]), f"{legend_back.MARK} {r[1]}" if r[0] in undone else str(r[1]), str(r[2]))
            for r in rows
        ]

    def recent_turn_rows(
        self, timeline_id: str, count: int, *, every: bool = False
    ) -> list[tuple[int, str, str]]:
        """The last `count` turns that stand, as (turn, player_input, narration), oldest first: what the
        player sees (the phone page, D-069). One that was taken back is left out, or with `every` marked, as
        the narrator reads it."""
        undone = set() if every else self.taken_back(timeline_id)
        rows = self.conn.execute(
            "SELECT turn, player_input, narration FROM turn WHERE timeline_id = ? ORDER BY turn DESC LIMIT ?",
            (timeline_id, count + len(undone)),
        ).fetchall()
        stand = [(int(r[0]), r[1], r[2]) for r in rows if r[0] not in undone][:count]
        return self._marked(timeline_id, [*reversed(rows)]) if every else stand[::-1]

    def told_scenes(self, timeline_id: str, before: int, *, fighting: bool) -> list[str]:
        """The scenes a trick may quote (D-254), oldest first: the last `before` that stand, or with a fight
        on each one since it began and the `before` ones before it."""
        if not fighting:
            return [told for _, _, told in self.recent_turn_rows(timeline_id, before)]
        undone = self.taken_back(timeline_id)
        began = self.conn.execute(
            "SELECT turn FROM event WHERE timeline_id = ? AND type = 'fight_started' ORDER BY seq DESC",
            (timeline_id,),
        )
        start = next((int(r[0]) for r in began if r[0] not in undone), 0)
        since = self.last_turn(timeline_id) - start + 1
        rows = self.recent_turn_rows(timeline_id, since + before)
        old = [told for turn, _, told in rows if turn < start]
        return [*old[max(0, len(old) - before) :], *(told for turn, _, told in rows if turn >= start)]

    def last_scene(self, timeline_id: str) -> str:
        """The prose of the last turn that stands, or empty before the opening."""
        rows = self.recent_turn_rows(timeline_id, 1)
        return rows[-1][2] if rows else ""

    def recent_turns(self, timeline_id: str, count: int) -> list[tuple[str, str]]:
        """The last `count` turns as the narrator reads them, oldest first."""
        rows = self.conn.execute(
            "SELECT turn, player_input, narration FROM turn WHERE timeline_id = ? ORDER BY turn DESC LIMIT ?",
            (timeline_id, count),
        ).fetchall()
        return [(said, told) for _, said, told in self._marked(timeline_id, reversed(rows))]

    def commit_events(
        self, timeline_id: str, turn: int, events: Iterable[EventRecord], rng_state: dict[str, Any]
    ) -> None:
        """Append player-command events and the RNG state in one transaction."""
        with self.conn:
            self._write_events(timeline_id, turn, events, rng_state)

    def commit_turn(
        self,
        timeline_id: str,
        record: TurnRecord,
        events: Iterable[EventRecord],
        rng_state: dict[str, Any],
        state: GameState,
        summaries: Iterable[Summary] = (),
    ) -> None:
        """Write a whole turn, or nothing (OPS-03). Every tenth turn also stores a snapshot.

        A summary the turn's scribe step wrote (M3) is saved in the same transaction.
        """
        with self.conn:
            self._write_events(timeline_id, record.turn, events, rng_state)
            for summary in summaries:
                self._insert_summary(timeline_id, summary)
            self.conn.execute(
                "INSERT INTO turn (timeline_id, turn, player_input, narration, is_fallback, tokens_in,"
                " tokens_cached, tokens_out) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    timeline_id,
                    record.turn,
                    record.player_input,
                    record.narration,
                    int(record.is_fallback),
                    record.tokens_in,
                    record.tokens_cached,
                    record.tokens_out,
                ),
            )
            if record.turn % SNAPSHOT_EVERY == 0:
                self.conn.execute(
                    "INSERT INTO snapshot (timeline_id, turn, state_json) VALUES (?, ?, ?)",
                    (timeline_id, record.turn, state.model_dump_json()),
                )

    def take_back(
        self,
        timeline_id: str,
        undone: int,
        turn: int,
        events: Iterable[EventRecord],
        rng_state: dict[str, Any],
    ) -> None:
        """Record that a turn was taken back (D-207). Its events and prose stay. What was worked out from it
        goes: a snapshot, which the events rebuild, and a summary of it, which the save then owes again."""
        with self.conn:
            self.conn.execute(
                "DELETE FROM snapshot WHERE timeline_id = ? AND turn >= ?", (timeline_id, undone)
            )
            self.conn.execute(
                "DELETE FROM summary WHERE timeline_id = ? AND span_end >= ?", (timeline_id, undone)
            )
            self._write_events(timeline_id, turn, events, rng_state)

    def add_summary(self, timeline_id: str, summary: Summary) -> None:
        """Store one summary outside a turn (`session backfill`). A second one for a span is refused."""
        with self.conn:
            self._insert_summary(timeline_id, summary)

    def _insert_summary(self, timeline_id: str, summary: Summary) -> None:
        try:
            self.conn.execute(
                "INSERT INTO summary (timeline_id, level, span_start, span_end, text) VALUES (?, ?, ?, ?, ?)",
                (timeline_id, summary.level, summary.span_start, summary.span_end, summary.text),
            )
        except sqlite3.IntegrityError as exc:
            raise SaveError(
                f"turns {summary.span_start} to {summary.span_end} already have a {summary.level} summary"
            ) from exc

    def summaries(self, timeline_id: str) -> list[Summary]:
        """Every stored summary, scenes and chapters, in story order."""
        rows = self.conn.execute(
            "SELECT level, span_start, span_end, text FROM summary WHERE timeline_id = ?"
            " ORDER BY span_start, level DESC",
            (timeline_id,),
        ).fetchall()
        return [Summary(r[0], int(r[1]), int(r[2]), r[3]) for r in rows]

    def story_notes(self, timeline_id: str) -> list[StoryNote]:
        """Every note of a timeline, oldest first. They are no events: nothing in the game reads them."""
        rows = self.conn.execute(
            "SELECT n, turn, text, followed FROM story_note WHERE timeline_id = ? ORDER BY n", (timeline_id,)
        ).fetchall()
        return [StoryNote(int(r[0]), int(r[1]), str(r[2]), bool(r[3])) for r in rows]

    def add_story_note(self, timeline_id: str, turn: int, text: str) -> None:
        """Keep a note. The same words on the same turn, as when a message arrives twice, are kept once."""
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO story_note (timeline_id, n, turn, text)"
                " SELECT ?, COALESCE(MAX(n), 0) + 1, ?, ? FROM story_note WHERE timeline_id = ?",
                (timeline_id, turn, text, timeline_id),
            )

    def follow_story_note(self, timeline_id: str, n: int, followed: bool) -> bool:
        """Whether the narrator keeps to a note from now on. False when there is no such note."""
        with self.conn:
            done = self.conn.execute(
                "UPDATE story_note SET followed = ? WHERE timeline_id = ? AND n = ?",
                (int(followed), timeline_id, n),
            )
        return done.rowcount == 1

    def turn_rows(self, timeline_id: str, first: int, last: int) -> list[tuple[int, str, str]]:
        """Turns `first` to `last` as (turn, player_input, narration), as the narrator reads them."""
        rows = self.conn.execute(
            "SELECT turn, player_input, narration FROM turn WHERE timeline_id = ? AND turn BETWEEN ? AND ?"
            " ORDER BY turn",
            (timeline_id, first, last),
        ).fetchall()
        return self._marked(timeline_id, rows)

    def _write_events(
        self, timeline_id: str, turn: int, events: Iterable[EventRecord], rng_state: dict[str, Any]
    ) -> None:
        (seq,) = self.conn.execute(
            "SELECT COALESCE(MAX(seq) + 1, 0) FROM event WHERE timeline_id = ?", (timeline_id,)
        ).fetchone()
        for offset, (type_, payload) in enumerate(events):
            self.conn.execute(
                "INSERT INTO event (timeline_id, seq, turn, type, payload_json) VALUES (?, ?, ?, ?, ?)",
                (timeline_id, seq + offset, turn, type_, json.dumps(payload, sort_keys=True)),
            )
        before = self.rng_state(timeline_id)
        moved = {stream: state for stream, state in rng_state.items() if before.get(stream) != state}
        self._record_rng(timeline_id, turn, moved)
        self.conn.execute(
            "UPDATE timeline SET rng_state = ? WHERE id = ?", (json.dumps(rng_state), timeline_id)
        )

    def count_events(self, timeline_id: str) -> int:
        """How many events were ever saved, those of a turn taken back too."""
        (n,) = self.conn.execute(
            "SELECT COUNT(*) FROM event WHERE timeline_id = ?", (timeline_id,)
        ).fetchone()
        return int(n)

    def events(self, timeline_id: str, *, every: bool = False) -> list[dict[str, Any]]:
        """The events that stand, in order; with `every`, also those of a turn taken back (D-207)."""
        rows = self.conn.execute(
            "SELECT seq, turn, type, payload_json FROM event WHERE timeline_id = ? ORDER BY seq",
            (timeline_id,),
        ).fetchall()
        logged = [{"seq": r[0], "turn": r[1], "type": r[2], "payload": json.loads(r[3])} for r in rows]
        return logged if every else legend_back.live(logged)
