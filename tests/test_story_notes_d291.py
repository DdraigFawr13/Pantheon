"""MF21.S1b (D-291, D-309): story notes stay with the save, and the narrator keeps reading them."""

import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from pantheon.ui.cli import story_notes
from tests.test_session import SUGGEST, Game
from tests.test_tap_d252 import feed, saved

PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
LEVER = "Explain the lever first.\nPantheon move: climb; run: other"


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    game = Game(tmp_path, capsys)
    game.started()
    return game


def message(game: Game, words: str) -> str:
    shown = feed(game)
    return f"Pantheon feedback: {shown['timeline']} {json.dumps(words)}; turn: {shown['turn']}; run: main"


def note(game: Game, words: str) -> None:
    code, out = game("tap", message(game, words))
    assert code == 0, out


def shown_again(game: Game) -> Any:
    page = game.db.with_name("again.json")
    assert game("screen", str(page))[0] == 0
    return json.loads(page.read_text(encoding="utf-8"))["story_notes"]


def turn(game: Game, said: str = "I wait.") -> str:
    """A whole quiet turn; gives back its brief."""
    code, brief = game("begin", said)
    assert code == 0, brief
    assert game.narrate("The stair was there to climb <<ODDS 3>>.")[0] == 0
    code, out = game("tool", "suggest_actions", SUGGEST)
    assert code == 0, out
    code, out = game("commit")
    assert code == 0, out
    return brief


def test_d291_eng03_a_note_changes_no_rule_and_unlocks_the_page(game: Game) -> None:
    before, version = saved(game), feed(game)["version"]
    for _ in range(2):  # Sent twice, it is kept once, and each time the page hears of it.
        note(game, LEVER)
        after = feed(game)
        assert after["version"] != version and not after["in_progress"]
        assert after["note"].startswith("Story note saved for turn ")
        assert [x["text"] for x in after["story_notes"]] == [LEVER]
        assert saved(game) == before
        version = after["version"]
    brief = game("begin", "I look at the water.")[1]
    assert brief.count("Explain the lever") == 1 and "out of character" in brief
    assert "The player: I look at the water." in brief


def test_d291_eng02_a_note_that_cannot_be_kept_says_why(game: Game) -> None:
    good = message(game, "test note")
    shown = feed(game)["timeline"]
    for bad in (
        good.replace("run: main", "run: other"),
        good.replace(shown, "wrong"),
        good.replace(shown, shown[:3]),
        good.replace("test note", " "),
        good.replace("test note", "x" * 1001),
        good.replace("test note", "\\ud800"),
        good.replace('"test note"', "test note"),
        good.split("; turn")[0],
        good.replace("; run", "0; run"),
    ):
        version = feed(game)["version"]
        assert game("tap", bad)[0] == 1
        assert feed(game)["note"] and feed(game)["version"] != version
        assert feed(game)["story_notes"] == []


def test_d291_f2_every_note_reaches_the_narrator_and_none_fades(game: Game) -> None:
    for words in ("one", "two", "three", "four"):
        note(game, f"Wish {words}.")
    for _ in range(7):
        brief = turn(game)
        assert all(f"Wish {words}." in brief for words in ("one", "two", "three", "four"))


def test_d291_f2_a_note_is_read_once_a_sitting_and_then_named(game: Game) -> None:
    note(game, "Shorter scenes.")
    assert "Shorter scenes." in game("prompt")[1]
    note(game, "More talk.")
    brief = turn(game)
    assert "Shorter scenes." not in brief and "story notes: note 1" in brief and "More talk." in brief
    assert "story notes: note 1, note 2" in turn(game)
    assert "Shorter scenes." in game("prompt")[1]


def test_d291_f2_a_stopped_note_is_kept_and_no_longer_told(game: Game) -> None:
    note(game, "Shorter scenes.")
    code, out = game("story-notes", "--stop", "1")
    assert code == 0 and "1. Turn" in out and "stopped" in out
    assert "Shorter scenes." not in turn(game)
    assert game("story-notes", "--follow", "1")[0] == 0
    assert "Shorter scenes." in turn(game)
    assert game("story-notes", "--stop", "2")[0] == 1


def test_d291_a_full_list_refuses_a_new_note_and_drops_none(game: Game) -> None:
    for n in range(story_notes.MOST):
        note(game, f"Wish {n}.")
    assert game("tap", message(game, "One more."))[0] == 1
    assert "stop one" in feed(game)["note"]
    note(game, "Wish 3.")  # It is there already.
    assert game("story-notes", "--stop", "4")[0] == 0
    note(game, "One more.")
    assert game("story-notes", "--follow", "4")[0] == 1  # Full again.
    assert game("story-notes", "--follow", "5")[0] == 0  # Followed already.
    assert len(feed(game)["story_notes"]) == story_notes.MOST + 1


def test_d291_f1_notes_travel_in_the_export_and_come_back_in_order(game: Game, tmp_path: Path) -> None:
    for words in ("zebra", 'a "quoted" one\nwith two lines', "middle"):
        note(game, words)
    assert game("story-notes", "--stop", "3")[0] == 0
    before = shown_again(game)
    dump = tmp_path / "save.sql"
    assert game("export", str(dump))[0] == 0
    game.db.unlink()
    assert game("import", str(dump))[0] == 0
    assert [x["followed"] for x in before] == [True, True, False]
    assert shown_again(game) == before


def test_d291_f1_a_rewound_story_keeps_the_notes_up_to_that_turn(game: Game) -> None:
    first = feed(game)["turn"]
    note(game, "Shorter scenes.")
    note(game, "More talk.")
    assert game("story-notes", "--stop", "2")[0] == 0
    turn(game)
    note(game, "That door was odd.")
    assert game("fork", str(first))[0] == 0
    out = game("story-notes")[1]
    assert 'followed: "Shorter scenes."' in out and 'stopped: "More talk."' in out and "door" not in out


def test_d291_gen_an_old_save_opens_and_takes_notes(game: Game) -> None:
    before = saved(game)
    with sqlite3.connect(game.db) as conn:
        conn.execute("DROP TABLE story_note")
    conn.close()
    assert saved(game) == before
    note(game, "Shorter scenes.")
    assert saved(game) == before


def test_d291_notes_from_chatgpts_version_fit(game: Game) -> None:
    """MF21.S7 brings the live game over. Its notes file holds `feedback(timeline, turn, body)`."""
    old = game.db.with_name("game.story-notes.db")
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
    with sqlite3.connect(old) as conn:
        conn.execute(
            "CREATE TABLE feedback(timeline TEXT, turn INTEGER, body TEXT, UNIQUE(timeline,turn,body))"
        )
        conn.executemany("INSERT INTO feedback VALUES (?,?,?)", [(tid, 1, "zebra"), (tid, 1, "apple")])
    conn.close()
    with Database.open(game.db) as db:
        db.conn.execute("ATTACH ? AS old", (str(old),))
        for timeline, at, body in db.conn.execute("SELECT * FROM old.feedback ORDER BY rowid").fetchall():
            db.add_story_note(timeline, at, body)
        assert [(x.n, x.text) for x in db.story_notes(tid or "")] == [(1, "zebra"), (2, "apple")]


# The page ---------------------------------------------------------------------------------------------------


def page_part(name: str) -> str:
    found = re.search(rf"^  function {name}\(.*?^  }}$", PAGE, re.S | re.M)
    assert found, name
    return found[0]


def test_d291_f3_an_unfinished_note_is_kept_until_the_save_holds_it() -> None:
    """A new turn, a reload, a refusal and a later edit keep the words. Only the saved words clear them."""
    node = shutil.which("node")
    assert node, "node runs the page's own script here"
    script = """
const store = {}, localStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; } };
const boxes = {}, $ = (id) => (boxes[id] ??= { value: "", open: true });
const STORY_NOTE_KEY = "k", text = $("storyNoteText"), half = "half a th"; let screenPath = "game/main";
PARTS
const shows = (turn, notes) => {
  fillStoryNote({ created: true, turn, story_notes: notes }); out.push(text.value); };
const out = [];
text.value = half; keepStoryNote(half);
shows(4, []); shows(5, []);
text.value = ""; shows(5, []);  // A reload empties the box itself.
shows(5, [{ turn: 5, text: half }]);  // The same words of an older note, and nothing was sent.
keepStoryNote(half, 5);
shows(5, [{ turn: 5, text: "half a" }]); shows(6, [{ turn: 3, text: half }]);
screenPath = "game/other"; shows(9, []);
screenPath = "game/main"; shows(6, [{ turn: 5, text: half }]); shows(7, []);
console.log(JSON.stringify(out));
"""
    drafts = re.search(r"^  function storyDrafts.*$", PAGE, re.M)
    assert drafts
    parts = "\n".join([drafts[0], *(page_part(n) for n in ("keepStoryNote", "fillStoryNote"))])
    done = subprocess.run([node, "-e", script.replace("PARTS", parts)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    half = "half a th"
    assert json.loads(done.stdout) == [*[half] * 6, "", "", ""]
