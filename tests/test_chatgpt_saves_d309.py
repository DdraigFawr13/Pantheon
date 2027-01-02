"""MF21.S7b (D-309): a save from ChatGPT's version opens here, fights and all, with nothing lost."""

import hashlib
import json
import shutil
import sqlite3
import zipfile
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, own_copy, replay
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli.app import ledger_lines
from scripts import chatgpt_save as script
from tests.engine.test_rest_skills_regions import DATA, call, make

FOE = {"name": "Mara Voss", "tier": 1, "threat": "standard", "person": True}


def test_eng06_d309_a_blow_a_block_stopped_on_chatgpts_version_loads_and_moves_nothing() -> None:
    """`guard_stopped` is that version's word for `attack_blocked`, and the Ledger reads the same."""
    sim = make()
    call(sim, "start_fight", foes=[FOE], reason="x")
    before = own_copy(sim.state)
    told: dict[str, Any] = {"foe": "f1", "name": "Mara Voss"}
    assert replay([("guard_stopped", told)], before) == before
    assert (
        ledger_lines([("guard_stopped", told)], DATA) == ledger_lines([("attack_blocked", told)], DATA) != []
    )


# The script that checks a save and brings it here -----------------------------------------------------------

MADE = json.loads((Path(__file__).parent / "fixtures/chatgpt/blocked_blow.json").read_text(encoding="utf-8"))
READ_BY = script.read_by  # The fixture below puts another in its place.


@pytest.fixture
def files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """What ChatGPT gives: a made-up character's save in the middle of a fight, as that version wrote its
    events, with two story notes and two receipts. That version's own reading of the save is in `MADE` too."""
    folder = tmp_path / "data" / "cloud"
    folder.mkdir(parents=True)
    rng = RngStreams.from_seed(5).state()
    with Database.open(folder / "game.db") as db:
        events = {n: [(t, p) for turn, t, p in MADE["events"] if turn == n] for n in range(3)}
        tid = db.create_timeline(5, rng, events[0])
        for n in (1, 2):
            db.commit_turn(tid, TurnRecord(n, "I fight.", "Made up."), events[n], rng, GameState())
        db.conn.execute("DROP TABLE story_note")  # That version has none.
    notes(folder, tid, [(1, "Shorter fights."), (2, 'Say "I", not "you".')])
    with closing(sqlite3.connect(folder / "receipts.sqlite")) as conn, conn:
        conn.execute("CREATE TABLE move (id TEXT PRIMARY KEY, digest TEXT, status INTEGER)")
        conn.executemany("INSERT INTO move VALUES (?, 'd', 200)", [("a",), ("b",)])
    monkeypatch.setattr(script, "read_by", lambda other, save: {tid: MADE["state"]})
    return folder


def notes(folder: Path, tid: str, rows: list[tuple[int, str]]) -> None:
    with closing(sqlite3.connect(folder / "game.story-notes.db")) as conn, conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS feedback(timeline TEXT, turn INTEGER, body TEXT,"
            " UNIQUE(timeline,turn,body))"
        )
        conn.executemany("INSERT INTO feedback VALUES (?, ?, ?)", [(tid, *row) for row in rows])


def live(folder: Path) -> str:
    with closing(sqlite3.connect(folder / "game.db")) as conn:
        return str(conn.execute("SELECT id FROM timeline").fetchone()[0])


def digests(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}


def test_eng10_d309_a_save_with_fights_comes_here_whole_and_its_files_stay_as_they_were(files: Path) -> None:
    before, out = digests(files), files.parents[1] / "moved" / "game.db"
    report = script.check(files, out, other=Path("there"), turn=2)
    assert report.problems == []
    assert digests(files) == before
    with Database.open(out) as db, Database.open(files / "game.db") as old:
        tid = live(files)
        assert db.events(tid) == old.events(tid) and db.turns(tid) == old.turns(tid)
        assert db.rng_state(tid) == old.rng_state(tid)
        state = db.load_state(tid)
        assert state.fight is not None and "guard_stopped" in {e["type"] for e in db.events(tid)}
        assert [(n.n, n.turn, n.text, n.followed) for n in db.story_notes(tid)] == [
            (1, 1, "Shorter fights.", True),
            (2, 2, 'Say "I", not "you".', True),
        ]


def test_eng10_d309_a_zip_works_too_with_rows_that_are_still_in_the_side_file(files: Path) -> None:
    """SQLite keeps the newest rows in `game.db-wal` while the server runs. A copy without it loses a turn."""
    tid, packed = live(files), files.parents[1] / "save.zip"
    with closing(sqlite3.connect(files / "game.db")) as conn:
        conn.execute("PRAGMA wal_autocheckpoint = 0")
        with conn:
            conn.execute(
                "INSERT INTO turn (timeline_id, turn, player_input, narration) VALUES (?, 3, 'I wait.', 'x')",
                (tid,),
            )
        assert (files / "game.db-wal").stat().st_size
        with zipfile.ZipFile(packed, "w") as made:
            for path in files.iterdir():
                made.write(path, f"data/cloud/{path.name}")
    out = files.parents[1] / "moved.db"
    assert script.main([str(packed), "--out", str(out), "--turn", "3"]) == 0
    with Database.open(out) as db:
        assert db.last_turn(tid) == 3


def add(folder: Path, type_: str, payload: dict[str, Any]) -> None:
    with Database.open(folder / "game.db") as db:
        db.append_event(live(folder), 2, type_, payload)


def run_sql(folder: Path, name: str, words: str) -> None:
    with closing(sqlite3.connect(folder / name)) as conn, conn:
        conn.execute(words)


LEARNED = {"skill": "moon_edge", "rank": 1, "rarity": "uncommon"}
LATE = {"skill": "fake_a_sickness", "growth": 3, "options": ["moonlight", "mix:mind"]}
WRONG: dict[str, tuple[Callable[[Path], object], str]] = {
    "an unknown event": (lambda f: add(f, "moon_fell", {}), "the event moon_fell is not known here"),
    "an unknown skill": (lambda f: add(f, "skill_gained", LEARNED), "has the skill moon_edge"),
    "an unknown skill on offer": (
        lambda f: add(f, "skill_offered", {"level": 0, "options": ["moon_edge"]}),
        "may pick the skill moon_edge",
    ),
    "an unknown growth": (lambda f: add(f, "growth_offered", LATE), "may grow, by moonlight"),
    "an unknown item": (
        lambda f: add(f, "item_changed", {"item": "moon_cheese", "quantity": 1, "reason": "x"}),
        "carries moon_cheese",
    ),
    "another number": (
        lambda f: add(f, "currency_changed", {"delta_cp": 5, "reason": "x"}),
        "not the same as there: coin_cp",
    ),
    "a turn that is missing": (
        lambda f: run_sql(f, "game.db", "DELETE FROM turn WHERE turn = 1"),
        "turn 1 is missing",
    ),
    "a turn in progress": (lambda f: (f / "game.turn.json").write_text("{}"), "a turn is in progress"),
    "a move cut off": (
        lambda f: run_sql(f, "receipts.sqlite", "INSERT INTO move VALUES ('c', 'd', NULL)"),
        "a move was cut off",
    ),
    "a note of another game": (lambda f: notes(f, "other", [(1, "x")]), "is for another game"),
    "a note of a turn to come": (lambda f: notes(f, live(f), [(9, "x")]), "turn 9 can't be one of this game"),
    "a damaged file": (lambda f: (f / "game.db").write_bytes(b"SQLite format 3\0" + b"x" * 5000), "game.db"),
}


@pytest.mark.parametrize("wrong", WRONG)
def test_eng10_d309_anything_wrong_is_named_and_nothing_is_written(files: Path, wrong: str) -> None:
    spoil, said = WRONG[wrong]
    spoil(files)
    out = files.parents[1] / "moved.db"
    report = script.check(files, out, other=Path("there"))
    assert [p for p in report.problems if said in p], report.problems
    assert not out.exists()


@pytest.mark.parametrize(
    ("type_", "payload"),
    [
        ("skill_offered", {"level": 0, "options": ["held_edge"], "rest": True}),
        ("skill_gained", {"skill": "held_edge", "rank": 1, "rarity": "uncommon", "from_offer": True}),
    ],
)
def test_eng10_d309_held_edge_comes_along_on_offer_or_learned(
    files: Path, type_: str, payload: dict[str, Any]
) -> None:
    """MF21.S7d: ChatGPT's version offers it at the first full rest to who has Arcane and Conjuring."""
    if type_ == "skill_gained":
        add(files, "skill_offered", {"level": 0, "options": ["held_edge"], "rest": True})
    add(files, type_, payload)
    out = files.parents[1] / "moved.db"
    assert script.check(files, out).problems == []
    with Database.open(out) as db:
        state = db.load_state(live(files))
    assert "held_edge" in state.skills or ["held_edge"] in state.skill_offers


@pytest.mark.parametrize("way", ["catch_breath", "reserve", "fieldwork"])
@pytest.mark.parametrize("taken", [False, True])
def test_eng10_d309_a_way_of_the_last_growth_comes_along_on_offer_or_taken(
    files: Path, monkeypatch: pytest.MonkeyPatch, way: str, taken: bool
) -> None:
    """MF21.S7e: ChatGPT's version offers these three at Tier 2."""
    add(files, "growth_offered", {"skill": "fake_a_sickness", "growth": 3, "options": [way, "sooner"]})
    if taken:
        add(files, "growth_chosen", {"skill": "fake_a_sickness", "way": way})
    with Database.open(files / "game.db") as db:
        there = db.load_state(live(files)).model_dump(mode="json")
    monkeypatch.setattr(script, "read_by", lambda other, save: {live(files): there})
    out = files.parents[1] / "moved.db"
    assert script.check(files, out, other=Path("there")).problems == []
    with Database.open(out) as db:
        state = db.load_state(live(files))
    if taken:
        assert state.skill_growth["fake_a_sickness"].ways == [way] and state.growth_offer is None
    else:
        assert state.growth_offer is not None and way in state.growth_offer.options


def test_eng10_d309_another_turn_than_told_stops_it(files: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = files.parents[1] / "moved.db"
    assert script.main([str(files), "--out", str(out), "--turn", "4"]) == 1
    assert "STOP: the last turn is 2, not 4." in capsys.readouterr().out and not out.exists()


def test_eng10_d309_it_replaces_no_file_and_takes_only_one_save(files: Path) -> None:
    out = files.parents[1] / "moved.db"
    out.write_text("mine")
    with pytest.raises(script.Refused, match="never replaced"):
        script.check(files, out)
    assert out.read_text() == "mine"
    with pytest.raises(script.Refused, match=r"no game\.db"):
        empty = files.parents[1] / "empty"
        empty.mkdir()
        script.check(empty, files.parents[1] / "new.db")
    shutil.copytree(files, files / "copy")
    with pytest.raises(script.Refused, match="more than one"):
        script.check(files, files.parents[1] / "new.db")


def test_d291_d309_of_more_notes_than_are_followed_the_oldest_come_along_stopped(files: Path) -> None:
    notes(files, live(files), [(2, f"Note {n}.") for n in range(21)])
    out = files.parents[1] / "moved.db"
    assert script.check(files, out).problems == []
    with Database.open(out) as db:
        kept = db.story_notes(live(files))
    assert len(kept) == 23 and [n.n for n in kept if not n.followed] == [1, 2, 3]


def test_eng10_d309_another_checkout_reads_the_save_with_its_own_code(files: Path, tmp_path: Path) -> None:
    """This checkout stands in for ChatGPT's: what it reads is what is read here."""
    with Database.open(files / "game.db") as db:
        mine = json.loads(db.load_state(live(files)).model_dump_json())
    assert READ_BY(script.ROOT, files / "game.db") == {live(files): mine}
    with pytest.raises(script.Refused, match="uv sync"):
        READ_BY(tmp_path, files / "game.db")
