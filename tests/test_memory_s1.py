"""M3 slice S1 (D-086): scene and chapter summaries, template fallback and backfill (J1, J2, J3, J8)."""

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.state import GameState
from pantheon.engine.version import SCHEMA_VERSION
from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.memory import budget, scenes
from pantheon.narrator.assemble import assemble
from pantheon.narrator.loop import take_turn, turn_tools
from pantheon.storage.db import Database, SaveError, Summary, TurnRecord
from tests.conftest import WORLD
from tests.narrator.test_loop import PROSE, RULES, SUGGEST, call, sworn_state, tools
from tests.test_session import SUGGEST as SESSION_SUGGEST
from tests.test_session import Game


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


WAIT = json.dumps({"span": "hours", "count": 4, "reason": "waiting out the rain"})


def ev(turn: int, type_: str, **payload: Any) -> dict[str, Any]:
    return {"turn": turn, "type": type_, "payload": payload}


def test_mem02_boundary_rules() -> None:
    """Arriving, a fight's end, rests and four hours end a scene; else eight turns, never mid-fight."""
    events = [
        ev(2, "arrived", place="cinder_ford", name="Cinder Ford"),
        ev(3, "time_advanced", minutes=120, span="hours"),
        ev(3, "time_advanced", minutes=120, span="hours"),  # 240 minutes in one turn.
        ev(4, "time_advanced", minutes=360, span="rest"),
        ev(5, "short_rested", hp=1),
        ev(6, "time_advanced", minutes=239, span="minutes"),  # Not quite four hours.
        ev(14, "fight_started", foes=[]),  # The cap would fall on turn 13 if no fight were on.
        ev(16, "fight_ended", result="won"),
    ]
    assert scenes.scene_spans(events, 0, 30) == [(1, 2), (3, 3), (4, 4), (5, 5), (6, 13), (14, 16), (17, 24)]
    fought = [ev(5, "fight_started", foes=[]), ev(12, "fight_ended", result="fled")]
    assert scenes.scene_spans(fought, 0, 12) == [(1, 12)]  # Deferred: the scene closes as the fight ends.
    assert scenes.scene_spans(fought, 0, 11) == []  # The cap waits while the fight is on.
    assert scenes.scene_spans(events, 5, 9) == []  # Counting from the last stored scene.


def _save(tmp_path: Path, turns: int, events: list[tuple[int, str, dict[str, Any]]]) -> tuple[Database, str]:
    db = Database.open(tmp_path / "save.db")
    tid = db.create_timeline(1, {})
    for turn in range(1, turns + 1):
        own = [(t, p) for n, t, p in events if n == turn]
        record = TurnRecord(turn, f"move {turn}", f"Wren did thing {turn}.")
        db.commit_turn(tid, record, own, {}, GameState())
    return db, tid


def test_mem02_summary_offered_next_scribe(game: Game) -> None:
    """J1: the turn after a boundary offers summarize_scene for the closed span, with its text."""
    game.started()
    assert game("begin", "[Wren waits out the rain.]")[0] == 0
    assert game.narrate("Wren sat under the ledge while the rain came down.")[0] == 0
    code, out = game("tool", "advance_time", WAIT)
    assert code == 0, out
    assert game("tool", "suggest_actions", SESSION_SUGGEST)[0] == 0
    assert game("commit")[0] == 0  # Turn 2 passed four hours: turns 1 to 2 are a scene.
    assert game("begin", "[Wren looks around.]")[0] == 0
    code, out = game.narrate("The rain stopped. Wren looked down the slope at the ford.")
    assert code == 0
    assert "summary of turns 1 to 2" in out and "summarize_scene" in out
    summary = {"span_start": 1, "span_end": 2, "text": "Wren woke on the Stair and waited out the rain."}
    code, out = game("tool", "summarize_scene", json.dumps(summary))
    assert code == 0 and '"stored": "scene"' in out, out
    assert game("tool", "suggest_actions", SESSION_SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert db.summaries(tid) == [Summary("scene", 1, 2, summary["text"])]
    code, out = game("begin", "[Wren walks on.]")
    assert "Story so far" in out and "waited out the rain" in out  # In the next brief.


def test_mem02_summary_stored_once(tmp_path: Path) -> None:
    """A second summary for the same span is refused by the save, and by the tool in the same turn."""
    db, tid = _save(tmp_path, 2, [(2, "arrived", {"place": "x", "name": "X"})])
    db.add_summary(tid, Summary("scene", 1, 2, "First."))
    with pytest.raises(SaveError, match="already have a scene summary"):
        db.add_summary(tid, Summary("scene", 1, 2, "Again."))
    assert len(db.summaries(tid)) == 1
    db.close()


def test_mem02_summary_checks_span_length_numbers_and_hidden_canon(tmp_path: Path) -> None:
    db, tid = _save(tmp_path, 2, [(2, "arrived", {"place": "x", "name": "X", "gold": 7})])
    owed = scenes.owed(db, tid, WORLD, 10)
    db.close()
    assert owed is not None and (owed.level, owed.span_start, owed.span_end) == ("scene", 1, 2)
    due = owed.due({30})
    assert due.problems("She paid 7 coins and had 30 HP, thing 2 done.") == []
    assert due.problems("She paid 9 coins.") == ["the number 9 is not in this scene's turns or the sheet"]
    hidden = scenes.hidden_lines(WORLD)
    assert hidden and due.problems(f"She knew {hidden[0]}") == ["it copies text the narrator was never given"]
    state, rng = sworn_state()
    client = MockClient(
        [
            LLMReply(text="NONE"),
            LLMReply(text=PROSE),
            tools(
                call("summarize_scene", 1, span_start=1, span_end=3, text="Wrong span."),
                call("summarize_scene", 2, span_start=1, span_end=2, text="word " * 81),
                call("summarize_scene", 3, span_start=1, span_end=2, text="Wren reached X."),
                call("summarize_scene", 4, span_start=1, span_end=2, text="Twice."),
            ),
            SUGGEST,
        ]
    )
    outcome = take_turn(client, WORLD, RULES, state, rng, [], "I look.", 3, owed=owed)
    log = " ".join(outcome.log)
    assert "the owed scene is turns 1 to 2" in str(client.calls[3]["messages"][-1])
    assert "keep it to 80 words" in str(client.calls[3]["messages"][-1])
    assert "already recorded" in str(client.calls[3]["messages"][-1])
    assert outcome.summaries == [Summary("scene", 1, 2, "Wren reached X.")], log


def test_mem02_template_fallback(game: Game) -> None:
    """J2: refused three times, the engine's template is stored and the drop is logged."""
    game.started()
    assert game("begin", "[Wren waits out the rain.]")[0] == 0
    assert game.narrate("Wren sat under the ledge while the rain came down.")[0] == 0
    assert game("tool", "advance_time", WAIT)[0] == 0
    assert game("tool", "suggest_actions", SESSION_SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert game("begin", "[Wren looks around.]")[0] == 0
    assert game.narrate("The rain stopped.")[0] == 0
    wrong = json.dumps({"span_start": 1, "span_end": 9, "text": "No."})
    for _ in range(3):
        _, out = game("tool", "summarize_scene", wrong)
    assert "dropped for this turn" in out
    assert game("tool", "suggest_actions", SESSION_SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        stored = db.summaries(tid)
        dropped = [e for e in db.events(tid) if e["type"] == "tool_call_dropped"]
    assert [(s.level, s.span_start, s.span_end) for s in stored] == [("scene", 1, 2)]
    assert stored[0].text.startswith("Turns 1 to 2: ")
    assert [e["payload"]["tool"] for e in dropped] == ["summarize_scene"]


def test_mem02_template_fallback_on_the_api_path(tmp_path: Path) -> None:
    db, tid = _save(tmp_path, 2, [(2, "arrived", {"place": "x", "name": "Cinder Ford"})])
    owed = scenes.owed(db, tid, WORLD, 10)
    db.close()
    assert owed is not None and owed.template == "Turns 1 to 2: reached Cinder Ford."
    bad = [call("summarize_scene", n, span_start=0, span_end=2, text="No.") for n in range(3)]
    script = [LLMReply(text="NONE"), LLMReply(text=PROSE), tools(*bad), SUGGEST]
    state, rng = sworn_state()
    outcome = take_turn(MockClient(script), WORLD, RULES, state, rng, [], "I look.", 3, owed=owed)
    assert outcome.summaries == [Summary("scene", 1, 2, "Turns 1 to 2: reached Cinder Ford.")]
    assert ("tool_call_dropped", {"tool": "summarize_scene", "args": bad[-1].args}) in outcome.events


def test_mem02_an_unwritten_summary_waits_and_adds_no_model_call(tmp_path: Path) -> None:
    db, tid = _save(tmp_path, 2, [(2, "arrived", {"place": "x", "name": "X"})])
    owed = scenes.owed(db, tid, WORLD, 10)
    db.close()
    state, rng = sworn_state()
    client = MockClient([LLMReply(text="NONE"), LLMReply(text=PROSE), SUGGEST])
    outcome = take_turn(client, WORLD, RULES, state, rng, [], "I look.", 3, owed=owed)
    assert outcome.summaries == [] and len(client.calls) == 3  # Asked again next turn (D-086 goals).
    assert "summary of turns 1 to 2" in str(client.calls[2]["messages"][-1])


def test_mem02_chapter_after_ten_scenes(tmp_path: Path) -> None:
    """J3: ten scenes since the last chapter owe a chapter; a scene owed at the same time goes first."""
    arrivals = [(t, "arrived", {"place": f"p{t}", "name": f"Place {t}"}) for t in range(1, 13)]
    db, tid = _save(tmp_path, 12, arrivals)
    for turn in range(1, 11):
        owed = scenes.owed(db, tid, WORLD, 10)
        assert owed is not None and (owed.level, owed.span_start) == ("scene", turn)
        db.add_summary(tid, Summary("scene", turn, turn, f"Wren reached Place {turn}."))
    owed = scenes.owed(db, tid, WORLD, 10)
    assert owed is not None and owed.level == "scene" and owed.span_start == 11  # The scene first.
    db.add_summary(tid, Summary("scene", 11, 11, "Wren reached Place 11."))
    db.add_summary(tid, Summary("scene", 12, 12, "Wren reached Place 12."))
    owed = scenes.owed(db, tid, WORLD, 10)
    assert owed is not None and (owed.level, owed.span_start, owed.span_end) == ("chapter", 1, 10)
    assert owed.tool == "summarize_chapter" and "Place 10" in owed.step()
    state, _ = sworn_state()
    assert turn_tools(state, "x", narrated=True, owed=owed)[-1] == "summarize_chapter"
    text = "Wren crossed ten places, from Place 1 to Place 10."
    script = [
        LLMReply(text="NONE"),
        LLMReply(text=PROSE),
        tools(call("summarize_chapter", 1, span_start=1, span_end=10, text=text)),
        SUGGEST,
    ]
    _, rng = sworn_state()
    outcome = take_turn(MockClient(script), WORLD, RULES, state, rng, [], "I look.", 13, owed=owed)
    assert outcome.summaries == [Summary("chapter", 1, 10, text)]
    db.commit_turn(tid, TurnRecord(13, "x", "y"), [], {}, GameState(), outcome.summaries)
    assert scenes.owed(db, tid, WORLD, 10) is None
    story = budget.chronicle(db.summaries(tid))
    assert story.splitlines() == [
        f"- Chapter, turns 1 to 10: {text}",
        "- Turns 11 to 11: Wren reached Place 11.",
        "- Turns 12 to 12: Wren reached Place 12.",
    ]
    db.close()


def test_mem_chronicle_rides_in_the_latest_message_and_keeps_its_cap() -> None:
    state, _ = sworn_state()
    system, messages = assemble(
        state, WORLD, [("a", "b")], "I look.", memory="[Story so far:\n- Turns 1 to 2: Wren met Marrow.]"
    )
    assert "Wren met Marrow" not in str(system) and "{{chronicle}}" not in str(system)
    assert messages[-1]["content"].startswith("[Story so far:\n- Turns 1 to 2: Wren met Marrow.]")
    rows = [Summary("chapter", n * 10 + 1, n * 10 + 10, "word " * 150) for n in range(30)]
    rows.append(Summary("scene", 301, 302, "The newest scene."))
    story = budget.chronicle(rows)
    assert budget.estimate(story) <= budget.CHRONICLE_CAP
    assert "The newest scene." in story and "Chapter, turns 291 to 300" in story  # Newest kept first.
    assert "Chapter, turns 1 to 10" not in story  # The oldest drop from this layer.


def _schema2_save(path: Path) -> None:
    with Database.open(path) as db:
        tid = db.create_timeline(1, {})
        db.commit_turn(tid, TurnRecord(1, "a", "b"), [], {}, GameState())
    conn = sqlite3.connect(path)
    with conn:
        conn.execute("DROP INDEX summary_span")
        conn.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")
        for text in ("kept", "copy"):
            conn.execute(
                "INSERT INTO summary (timeline_id, level, span_start, span_end, text)"
                " VALUES (?, 'scene', 1, 1, ?)",
                (tid, text),
            )
    conn.close()


def test_mem_old_save_upgrades(tmp_path: Path) -> None:
    """J8: a schema 2 save opens at the current schema, keeps a backup and its play, and one row per span."""
    path = tmp_path / "pantheon.db"
    _schema2_save(path)
    with Database.open(path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert db.schema_version() == SCHEMA_VERSION and db.last_turn(tid) == 1
        assert [s.text for s in db.summaries(tid)] == ["kept"]
        with pytest.raises(SaveError):
            db.add_summary(tid, Summary("scene", 1, 1, "again"))
    backup = sqlite3.connect(tmp_path / "pantheon.db.schema2.bak")
    assert backup.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0] == "2"
    backup.close()


def _play_unsummarised(game: Game, turns: int) -> None:
    """Turns that each pass four hours, with no summary written (the owner's old save, in short)."""
    for n in range(turns):
        assert game("begin", f"[Wren waits, hour after hour, part {n}.]")[0] == 0
        prose = ("Wren sat under the ledge.", "The river rose by the hour.", "Night came on cold and wet.")[n]
        assert "Prose accepted" in game.narrate(prose)[1]
        code, out = game("tool", "advance_time", WAIT)
        assert code == 0, out
        assert game("tool", "suggest_actions", SESSION_SUGGEST)[0] == 0
        assert game("commit")[0] == 0


def test_mem_backfill_spans(game: Game, tmp_path: Path) -> None:
    """J8: `session backfill` lists the spans and takes one summary per span, through the tool's checks."""
    game.started()
    _play_unsummarised(game, 3)  # Turns 2, 3 and 4 each end a scene: spans 1-2, 3-3 and 4-4.
    code, out = game("begin", "[Wren looks up.]")
    assert "3 earlier scenes have no summary" in out
    assert game("abandon")[0] == 0
    code, out = game("backfill")
    assert code == 0 and "3 scenes without a summary (turns 1 to 2, 3 to 3, 4 to 4)" in out
    assert "part 0" in out and "--file data/summary.json" in out
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"span_start": 1, "span_end": 2, "text": "Wren woke and waited."}))
    code, out = game("backfill", "--file", str(summary))
    assert "Stored the scene summary of turns 1 to 2" in out and "turns 3 to 3" in out
    summary.write_text(json.dumps({"span_start": 3, "span_end": 3, "text": "It rained 999 days."}))
    for left in ("2 retries left", "1 retry left"):
        code, out = game("backfill", "--file", str(summary))
        assert left in out and "999" in out
    code, out = game("backfill", "--file", str(summary))
    assert "engine's summary is stored" in out
    code, out = game("backfill", "--engine")
    assert "for 1 span." in out
    code, out = game("backfill")
    assert "Every scene and chapter has a summary" in out
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        spans = [(s.span_start, s.span_end) for s in db.summaries(tid)]
    assert spans == [(1, 2), (3, 3), (4, 4)]
