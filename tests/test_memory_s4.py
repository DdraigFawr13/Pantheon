"""M3 slice S4 (D-086): secrets released by their reveal gates, quietly (J7, NAR-02).

Test reports name secrets by id only: their text must not appear in a failure message (WLD-04).
"""

from pathlib import Path
from typing import Any

import pytest

from pantheon import memory
from pantheon.engine.reveal import release
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.memory import scenes
from pantheon.storage.db import Database, Summary, TurnRecord
from pantheon.ui.cli.app import ledger_lines, rules_for
from pantheon.world.gates import parse
from pantheon.world.loader import World
from tests.conftest import WORLD
from tests.narrator.test_loop import sworn_state
from tests.test_session import SUGGEST, Game

RULES = rules_for(WORLD)
RIFTS = "secret_foreshadow_rifts"  # Gate: flags.rifts_closed >= 1 and tier >= 2.
OPEN = {"level": 11, "flags": {"rifts_closed": 1}}  # A built state its gate passes (no rift setter yet).


def _lines(entry_id: str) -> list[str]:
    return [s for line in WORLD.by_id(entry_id).body.splitlines() if len(s := line.strip()) >= 40]


def _leaks(text: str, ids: list[str]) -> list[str]:
    return [i for i in ids if any(line in text for line in _lines(i))]


def _sim(**update: Any) -> Simulation:
    state, _ = sworn_state()
    return Simulation(state.model_copy(update=update, deep=True), RngStreams.from_seed(3), RULES, 5)


def test_nar02_release_on_gate() -> None:
    """J7: a gate that holds emits `secret_released` once and folds into `state.released`."""
    shut = _sim()
    release(shut)
    assert shut.events == [] and shut.state.released == []
    sim = _sim(**OPEN)
    release(sim)
    assert sim.events == [("secret_released", {"id": RIFTS})]
    assert sim.state.released == [RIFTS]
    release(sim)
    assert len(sim.events) == 1, "released once, never again"


def test_nar02_only_world_secret_entries_have_gates() -> None:
    """Sealed canon is never released by S4 (NAR-02); every `world/secret/` entry is gated."""
    ids = [i for i, _ in RULES.secret_gates]
    assert ids == sorted(ids)
    secret = [e.id for e in WORLD.lore if e.visibility == "secret" and e.type != "sealed-lore"]
    assert sorted(secret) == ids
    assert not any(WORLD.by_id(i).type == "sealed-lore" for i in ids)


def test_nar02_release_replays_and_forks(tmp_path: Path) -> None:
    """J7: the release is an event, so a replay and a fork after it keep it; a fork before it does not."""
    sim = _sim(**OPEN)
    release(sim)
    with Database.open(tmp_path / "r.db") as db:
        tid = db.create_timeline(3, sim.rng.state())
        db.commit_turn(tid, TurnRecord(1, "wait", "Wren waited."), [], sim.rng.state(), sim.state)
        db.commit_turn(tid, TurnRecord(2, "wait", "Wren waited."), sim.events, sim.rng.state(), sim.state)
        events = [(e["type"], e["payload"]) for e in db.events(tid)]
        assert replay(events).released == [RIFTS]
        assert db.load_state(db.fork(tid, 2)).released == [RIFTS]
        assert db.load_state(db.fork(tid, 1)).released == []


def test_nar02_release_is_quiet() -> None:
    """D-086 (6): no notice; the Ledger shows nothing for a release."""
    assert ledger_lines([("secret_released", {"id": RIFTS})], WORLD.data) == []


def test_nar02_fresh_release_is_served_without_a_match(tmp_path: Path) -> None:
    """A secret released in the open scene rides in the lore layer even when no term matches it."""
    state, rng = sworn_state()
    state = state.model_copy(update={"released": [RIFTS]})
    with Database.open(tmp_path / "f.db") as db:
        tid = db.create_timeline(3, rng)
        db.commit_turn(tid, TurnRecord(1, "wait", "Wren waited."), [], rng, state)
        db.commit_turn(
            tid, TurnRecord(2, "wait", "Wren waited."), [("secret_released", {"id": RIFTS})], rng, state
        )
        fresh = memory.layers(state, WORLD, db, tid, "I sit by the fire.")
        assert _leaks(fresh.text(), [RIFTS]) == [RIFTS]
        assert fresh.found[0].startswith("Released secret:")  # First of the retrieved, so trimmed last.
        db.add_summary(tid, Summary("scene", 1, 2, "Wren waited by the fire twice."))
        later = memory.layers(state, WORLD, db, tid, "I sit by the fire.")
        assert _leaks(later.text(), [RIFTS]) == [], "after its scene, only a matching term brings it"


def test_nar02_summary_may_quote_a_released_secret(tmp_path: Path) -> None:
    """The summary's copy check covers only what is still hidden: released text was given to the narrator."""
    state, rng = sworn_state()
    with Database.open(tmp_path / "s.db") as db:
        tid = db.create_timeline(3, rng)
        for turn in range(1, 9):
            events = [("secret_released", {"id": RIFTS})] if turn == 2 else []
            db.commit_turn(tid, TurnRecord(turn, "walk", f"Wren walked on, mile {turn}."), events, rng, state)
        owed = scenes.owed(db, tid, WORLD, 10)
        assert owed is not None
        assert not set(_lines(RIFTS)) & set(owed.hidden_lines)
        assert set(_lines("secret_the_seat")) <= set(owed.hidden_lines)


@pytest.fixture
def game(tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch) -> Game:
    """A session whose rifts gate reads only the flag, so the test needs no Level 11 character (its picks)."""
    monkeypatch.setattr(World, "secret_gates", lambda self: ((RIFTS, parse("flags.rifts_closed >= 1")),))
    return Game(tmp_path, capsys)


def _open_gate(game: Game) -> None:
    """Close one Rift in the save, as M3.5 content will; the commands' own commit is not run."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        event = ("flag_set", {"key": "rifts_closed", "value": 1})
        db.commit_events(tid, db.last_turn(tid) + 1, [event], db.rng_state(tid))


def _turn(game: Game, said: str, prose: str) -> str:
    code, out = game("begin", said)
    assert code == 0, out
    assert game.narrate(prose)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, done = game("commit")
    assert code == 0, done
    return out


def test_nar02_session_commit_releases_and_the_next_brief_serves_it(game: Game) -> None:
    """Session play: the commit releases it, quietly, and the next brief carries it; before, no brief did."""
    game.started()
    secret = [e.id for e in WORLD.lore if e.visibility == "secret" and e.type != "sealed-lore"]
    assert (
        _leaks(
            _turn(
                game, "[Wren asks about the rifts and the ledger.]", "Wren looked down the slope at the ford."
            ),
            secret,
        )
        == []
    )
    _open_gate(game)
    code, out = game("begin", "[Wren asks about the rifts and the ledger.]")
    assert code == 0, out
    assert _leaks(out, secret) == []
    assert game.narrate("The ferry rope creaked as the river rose.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, done = game("commit")
    assert code == 0, done
    assert "secret" not in done.lower(), "a release has no notice (D-086 (6))"
    state, _ = game.state()
    assert state.released == [RIFTS]
    assert _leaks(
        _turn(game, "[Wren sits by the fire.]", "Smoke curled up from the damp kindling."), secret
    ) == [RIFTS]
