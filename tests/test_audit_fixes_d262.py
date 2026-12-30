"""D-262: the fixes from the second audit. A turn cut off after its save, a move that arrives twice, what the
page says and does when a send fails, and where the README sends its reader."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from pantheon.ui.cli.session import Session
from tests.test_session import SUGGEST, Game
from tests.test_table_page import TABLE_PAGE
from tests.test_tap_d252 import feed, saved

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


# A commit cut off between the save and its clean-up ---------------------------------------------------------


def cut_off(game: Game, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any]:
    """A second turn whose commit stopped right after the save. Returns the state and the dice it left."""
    game.started()
    assert game("begin", "I look up")[0] == 0
    assert game.narrate("The dark above her had no edge.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    with monkeypatch.context() as patch:

        def stop(self: Session, tid: str) -> None:
            raise InterruptedError

        patch.setattr(Session, "wrote", stop)
        with pytest.raises(InterruptedError):
            game("commit")
    assert game.db.with_name("game.turn.json").exists() and game.state()[1] == 2
    return saved(game)[:2]


@pytest.mark.parametrize("step", ["commit", "abandon"])
def test_ops_03_a_saved_turn_is_never_called_dropped(
    game: Game, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    left = cut_off(game, monkeypatch)
    code, out = game(step)
    assert code == 0 and "Turn 2 was saved. You can continue." in out and "nothing was saved" not in out
    assert saved(game) == (*left, {}) and game.state()[1] == 2
    assert feed(game)["turn"] == 2 and not feed(game)["in_progress"]
    assert "was saved" not in game("status")[1]  # Said once.


def test_ops_03_the_next_turn_begins_after_a_cut_off_commit(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    cut_off(game, monkeypatch)
    code, out = game("begin", "I climb")
    assert code == 0 and "Turn 2 was saved" in out
    assert saved(game)[2]["turn"] == 3 and saved(game)[2]["player_input"] == "I climb"


def test_ops_03_a_tap_after_a_cut_off_commit_plays_on(game: Game, monkeypatch: pytest.MonkeyPatch) -> None:
    cut_off(game, monkeypatch)
    code, out = game("tap", "Pantheon move: I climb; turn: 2")
    assert code == 0 and saved(game)[2]["turn"] == 3, out


def test_ops_03_a_turn_that_is_not_the_saved_one_is_left_alone(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    cut_off(game, monkeypatch)
    file = game.db.with_name("game.turn.json")
    held = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps(held | {"player_input": "I look down"}), encoding="utf-8")
    code, out = game("commit")
    assert code == 1 and "abandon" in out and file.exists()


# A move that arrives twice ----------------------------------------------------------------------------------


@pytest.mark.parametrize("message", ["move: I look up", "week: work"])
def test_d262_a_message_of_a_turn_already_played_plays_nothing(game: Game, message: str) -> None:
    game.started()
    assert game("tap", "Pantheon move: I look up; turn: 1; run: main")[0] == 0
    assert game.narrate("The dark above her had no edge.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    before = saved(game)
    assert game("tap", f"Pantheon {message}; turn: 1; run: main")[0] == 1
    assert saved(game) == before
    assert feed(game)["note"].startswith("That was sent from turn 1, and the story has moved on")
    assert game("tap", "Pantheon move: I look up; turn: 2; run: main")[0] == 0
    assert saved(game)[2]["turn"] == 3


def test_d262_the_page_counts_turns_as_the_game_does(game: Game) -> None:
    game.started()
    with Database.open(game.db) as db:
        assert feed(game)["turn"] == db.recent_turn_rows(db.latest_timeline() or "", 1)[-1][0] == 1


# The page, its own code run by node -------------------------------------------------------------------------

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

STAGE = """
let now = 0, timers = [], ids = 0, fail = null;
const Date = { now: () => now };
const setTimeout = (run, ms) => { timers.push({ id: ++ids, at: now + ms, run }); return ids; };
const clearTimeout = (id) => { timers = timers.filter((t) => t.id !== id); };
const pass = (ms) => {
  now += ms;
  const due = timers.filter((t) => t.at <= now);
  timers = timers.filter((t) => t.at > now);
  due.forEach((t) => t.run());
};
const kept = {}, sessionStorage = {
  setItem: (k, v) => { kept[k] = v; }, getItem: (k) => kept[k] || null,
  removeItem: (k) => { delete kept[k]; },
};
const el = (tag, cls, text) => text, document = { createTextNode: (t) => t }, runButton = (t) => t;
const box = { dataset: {}, said: [], replaceChildren(...all) { this.said = all; } };
box.querySelector = () => ({});
const $ = () => box;
let screen = { version: "v1", created: true, turn: 7, timeline: "t" }, screenPath = "game/main", away = null;
let switching = null, runIndex = { current: "main" }, comments = {};
let sentAt = null, sentMsg = null, sentLabel = "", sentTurn = null, sentBack = false;
const posted = [], post = async (text) => { posted.push(text); if (fail) throw { code: fail }; };
const busy = () => sentAt !== null, orderNow = () => "", traitNow = () => "", alongItems = () => [];
const talentNow = () => [];
const ownWords = () => "", setOwn = () => {}, status = () => {};
const showSent = () => {}, settled = () => {}, checkLink = () => {};
const moveDone = () => {}, render = () => renderUnsent();
"""


def on_the_page(play: str) -> Any:
    """Run the page's own sending code on a clock of the test's, and return what `play` returns."""
    html = TABLE_PAGE.read_text(encoding="utf-8")

    def part(start: str, end: str) -> str:
        found = html[html.index(start) :]
        return found[: found.index(end)]

    code = [
        part('const SENT_KEY = "pantheon-sent"', "  const turnOf ="),
        part("const turnOf =", "\n"),
        part("async function send(", "  // One comment to the narrator"),
    ]
    script = "\n".join(
        [STAGE, *code, f"(async () => {{ {play} }})().then((r) => console.log(JSON.stringify(r)));"]
    )
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_d262_a_failed_sends_timer_does_not_free_a_later_send() -> None:
    held = on_the_page("""
        fail = "upstream_error"; await send("Pantheon move: I look"); const failed = sentAt;
        pass(9 * 60000); fail = null; await send("Pantheon move: I look");
        pass(70000); const soon = sentAt; pass(9 * 60000); return [failed, soon, sentAt];
    """)
    assert held == [None, "v1", None]  # Held after 70 s, and still freed after its own ten minutes.


@needs_node
def test_d262_a_wait_kept_over_a_reload_still_ends() -> None:
    held = on_the_page("""
        await send("Pantheon move: I look"); sentAt = null; clearTimeout(sentTimer); pass(60000);
        restoreSent(screen); const back = sentAt; pass(8 * 60000); const soon = sentAt; pass(60000);
        return [back, soon, sentAt];
    """)
    assert held == ["v1", "v1", None]


@needs_node
@pytest.mark.parametrize(
    ("code", "head"),
    [
        ("upstream_error", "It may have arrived"),
        ("unavailable", "It may have arrived"),
        ("something_new", "It may have arrived"),
        ("claude_unavailable", "Not sent"),
        ("rate_limited", "Not sent"),
        ("thread_limit", "Not sent"),
    ],
)
def test_d262_not_sent_is_said_only_when_nothing_was_posted(code: str, head: str) -> None:
    said = on_the_page(f'fail = "{code}"; await send("Pantheon move: I look"); return box.said;')
    assert said[0] == head and ("may have arrived" in said[1]) == (head != "Not sent")


@needs_node
def test_d262_what_takes_a_turn_names_the_turn_and_a_second_send_repeats_it() -> None:
    sent = on_the_page("""
        fail = "upstream_error"; await send("Pantheon move: I look"); fail = null;
        const u = unsent; screen.turn = 8; await send(u.message, null, u.label, u.text); sentAt = null;
        await send("Pantheon week: work"); sentAt = null; await send("Pantheon go"); return posted;
    """)
    assert sent == [
        "Pantheon move: I look; turn: 7; run: main",
        "Pantheon move: I look; turn: 7; run: main",
        "Pantheon week: work; turn: 8; run: main",
        "Pantheon go; run: main",
    ]


# The README -------------------------------------------------------------------------------------------------


def test_d262_the_readme_leaves_the_state_to_the_handoff() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    status = readme.split("## Status\n")[1].split("\n## ")[0]
    assert "docs/HANDOFF.md" in status and not re.search(r"\bM\w?\d|PR #\d", status)


@needs_node
def test_late_error_cannot_unlock_another_move_on_the_same_screen() -> None:
    assert on_the_page("""
        fail = "upstream_error"; const first = send("Pantheon move: I look");
        pass(11 * 60000); fail = null; const second = send("Pantheon move: I wait");
        await Promise.all([first, second]); return [sentAt, sentMsg];
    """) == ["v1", "Pantheon move: I wait"]
