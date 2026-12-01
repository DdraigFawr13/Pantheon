"""M0 acceptance: `pantheon new` creates a timeline with a seed; no opening gods are drawn (D-059)."""

from pathlib import Path

from pantheon.storage.db import Database
from pantheon.ui.cli.app import main


def test_new_creates_a_timeline_that_records_no_events(tmp_path: Path, capsys: object) -> None:
    db_path = tmp_path / "pantheon.db"
    assert main(["new", "--seed", "42", "--db", str(db_path)]) == 0
    with Database.open(db_path) as db:
        (tid,) = [r[0] for r in db.conn.execute("SELECT id FROM timeline")]
        assert db.events(tid) == []
        assert db.seed(tid) == 42


def test_new_is_deterministic_for_a_seed(tmp_path: Path) -> None:
    saved = []
    for name in ("a.db", "b.db"):
        main(["new", "--seed", "7", "--db", str(tmp_path / name)])
        with Database.open(tmp_path / name) as db:
            tid = db.conn.execute("SELECT id FROM timeline").fetchone()[0]
            saved.append((db.seed(tid), db.rng_state(tid)))
    assert saved[0] == saved[1]


def test_new_ignores_opening_gods_in_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text('[gameplay]\nopening_gods = ["kaul", "hurrow"]\n', encoding="utf-8")
    assert main(["new", "--seed", "7", "--db", str(tmp_path / "x.db"), "--config", str(cfg)]) == 0
    with Database.open(tmp_path / "x.db") as db:
        tid = db.conn.execute("SELECT id FROM timeline").fetchone()[0]
        assert db.events(tid) == []
