"""A scripted sitting on the API and Session paths with the same starting save."""

import json
from pathlib import Path

import pytest

from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.narrator.loop import take_turn
from pantheon.storage.db import Database
from pantheon.ui.cli.session import export_db, import_db
from tests.narrator.test_loop import NONE, RULES, WORLD, call, tools
from tests.test_finish_d160 import SUGGESTED, finish
from tests.test_session import CLIMB, Game


def test_eng03_same_sitting_and_restored_history(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid
        state, rng, seed = db.load_state(tid), db.rng_state(tid), db.seed(tid)
        count = db.count_events(tid)
    history: list[tuple[str, str]] = []
    scenes = [
        ("rope", "The ferryman held out a frayed end. Someone had cut through most of the strands."),
        ("cart", "A wheel lay in the ditch. The axle was still attached."),
        ("boat", "He pointed downriver to a punt tied up among the reeds."),
        ("ford", "Brown water curled over the last of the stepping stones."),
        ("bridge", "Only the posts were left. A heron watched from the nearest one."),
        ("rain", "The old man turned his palm up to catch the first drops."),
        ("gate", "A chain ran through both handles. The padlock hung open."),
        ("mill", "From the wheelhouse came the low rumble of a stone turning against grain."),
        ("stair", "Wren put her boot on the first step.\n\n<<CHECK>>"),
    ]
    for turn, (word, prose) in enumerate(scenes, 2):
        action = f"I ask about the {word}."
        climb = word == "stair"
        if climb:
            action = "I climb the broken stair."
        assert game("begin", action)[0] == 0
        if climb:
            assert game("tool", "request_check", CLIMB)[0] == 0
            assert game("go")[0] == 0
        code, reason = finish(game, prose, [SUGGESTED])
        assert code == 0, reason
        referee = tools(call("request_check", **json.loads(CLIMB))) if climb else NONE
        client = MockClient(
            [referee, LLMReply(text=prose), tools(call("suggest_actions", **SUGGESTED["args"]))]
        )
        out = take_turn(client, WORLD, RULES, state, rng, history, action, turn, seed=seed)
        assert not out.is_fallback
        if climb:
            assert any(kind == "check_resolved" for kind, _ in out.events)
        with Database.open(game.db) as db:
            events = db.events(tid, every=True)[count:]
            assert [[e["type"], e["payload"]] for e in events] == json.loads(json.dumps(out.events))
            assert db.load_state(tid) == out.state
            assert db.rng_state(tid) == out.rng_state
            count += len(events)
        state, rng = out.state, out.rng_state
        history.append((action, out.narration))
    dump = tmp_path / "backup.sql"
    copy = tmp_path / "restored.db"
    export_db(game.db, dump)
    import_db(dump, copy)
    with Database.open(copy) as restored:
        assert restored.load_state(tid) == state
        assert restored.rng_state(tid) == rng
        assert restored.count_events(tid) == count
