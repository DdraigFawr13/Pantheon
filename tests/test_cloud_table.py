"""MF21.S2 (D-274, D-305, D-309): the Cloud page, its receipts, who may open it. No owner save is opened."""

import contextlib
import json
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from pantheon.ui.cli.app import main
from scripts import cloud_table as cloud
from tests.test_novel import CHOICES, NOTICE_LINE, save
from tests.test_session import Game
from tests.test_tap_d252 import saved

CREATE = "Pantheon create: quick=vigor | name=Tam Reed"
CLIMB = "Pantheon move: 3. Climb the broken stair"
SECRET = "a-long-secret-for-tests"


def in_process(*steps: str) -> int:
    """A step as the server runs it, without the seconds that a new process takes."""
    with (cloud.DATA / "latest.txt").open("w", encoding="utf-8") as out, contextlib.redirect_stdout(out):
        none = str(cloud.DATA / "none.toml")
        return main(["session", "--db", str(cloud.DATA / "game.db"), "--config", none, *steps])


@pytest.fixture
def table(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in ("PANTHEON_TABLE_SECRET", "PANTHEON_TABLE_HOST"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cloud, "DATA", tmp_path)
    monkeypatch.setattr(cloud, "SCREEN", tmp_path / "screen.json")
    monkeypatch.setattr(cloud, "session", in_process)
    cloud.SCREEN.write_text(json.dumps({"version": 0, "in_progress": False}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def game(table: Path, capsys: pytest.CaptureFixture[str]) -> Game:
    """A story whose opening has been told, on the Cloud page."""
    game = Game(table, capsys)
    game.started()
    assert game("screen", str(cloud.SCREEN))[0] == 0
    return game


type Ask = Callable[..., tuple[int, dict[str, str], bytes]]


@pytest.fixture
def ask(table: Path) -> Iterator[Ask]:
    """Ask the real server over HTTP. It answers in this thread, where the steps' own caches live."""
    with HTTPServer(("127.0.0.1", 0), cloud.Table) as server, ThreadPoolExecutor(1) as browser:
        server.timeout = 30

        def fetch(method: str, path: str, body: Any, headers: dict[str, str]) -> tuple[int, Any, bytes]:
            with contextlib.closing(HTTPConnection("127.0.0.1", server.server_port, timeout=30)) as client:
                client.request(method, path, None if body is None else json.dumps(body), headers)
                reply = client.getresponse()
                return reply.status, dict(reply.getheaders()), reply.read()

        def one(
            method: str, path: str, body: Any = None, **headers: str
        ) -> tuple[int, dict[str, str], bytes]:
            sent = {k.replace("_", "-"): v for k, v in headers.items()}
            coming = browser.submit(fetch, method, path, body, sent)
            server.handle_request()
            return coming.result()

        yield one


def shown() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(cloud.SCREEN.read_bytes())
    return found


def send(ask: Ask, text: str, key: str = "a", version: Any = None) -> tuple[int, dict[str, Any]]:
    move = {"id": key * 32, "version": shown()["version"] if version is None else version, "text": text}
    status, _, body = ask("POST", "/move", move, X_Table="play")
    return status, json.loads(body) if body.startswith(b"{") else {}


def brief() -> str:
    return (cloud.DATA / "latest.txt").read_text(encoding="utf-8")


# F5: an answer to the narrator's question ------------------------------------------------------------------


def test_ui01_an_answer_to_the_narrators_question_is_taken_and_reaches_the_narrator(
    game: Game, ask: Ask
) -> None:
    assert send(ask, "Pantheon move: I look at the gate.")[0] == 200
    told = brief()
    assert shown()["in_progress"] and "I look at the gate." in told
    assert game("note", "Which gate do you mean?")[0] == 0
    before, asked = saved(game), shown()
    status, reply = send(ask, "Pantheon move: The iron one, on the left.", "b")
    assert status == 202 and reply["id"] == "b" * 32
    assert saved(game) == before and shown() == asked and cloud.interrupted() is None  # No step was played.
    assert told in brief()  # The turn's own brief is still there, with the answer behind it.
    assert brief().endswith("The player answers: The iron one, on the left.\n")
    assert send(ask, "Pantheon move: The iron one, on the left.", "b")[0] == 202
    assert brief().count("The player answers") == 1  # The same move twice is one answer.
    assert send(ask, "Pantheon move: And I knock.", "c")[0] == 202
    assert "The iron one" in brief() and "And I knock." in brief()


# F5 and finding 4 of the second report: saved and refused are told apart -----------------------------------


def saves_unseen() -> None:
    """A step that saves a change and is gone before the page's screen is written."""
    old = cloud.SCREEN.read_bytes()
    assert in_process("set", "violence", "low") == 0
    cloud.SCREEN.write_bytes(old)


def cut(before_screen: Callable[[], None] | None) -> Callable[..., int]:
    def step(*steps: str) -> int:
        if before_screen:
            before_screen()
        return 1

    return step


def test_eng03_a_tap_that_saves_and_then_fails_is_never_called_refused(
    game: Game, ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    version = shown()["version"]
    monkeypatch.setattr(cloud, "session", cut(saves_unseen))
    assert send(ask, "Pantheon learn: cinder_shot")[0] == 503
    assert cloud.interrupted() == "a" * 32
    assert json.loads(ask("GET", "/screen")[2])["check_move"]
    after = saved(game)
    assert send(ask, "Pantheon learn: cinder_shot", "b", version)[0] == 503  # A second tap can't pay again.
    assert saved(game) == after


def test_ui01_a_tap_that_fails_with_nothing_saved_is_refused(
    game: Game, ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cloud, "session", cut(None))
    status, reply = send(ask, CLIMB)
    assert (status, reply["told"]) == (422, False) and cloud.interrupted() is None


def test_ui01_a_refusal_with_its_reason_on_the_page_says_so(game: Game, ask: Ask) -> None:
    before = saved(game)
    status, reply = send(ask, "Pantheon learn: no_such_skill")
    assert (status, reply["told"]) == (422, True) and shown()["note"]
    assert saved(game) == before


# F6: who may open it ---------------------------------------------------------------------------------------


def test_safe01_a_foreign_host_name_gets_nothing(game: Game, ask: Ask) -> None:
    for method, path in (("GET", "/"), ("GET", "/screen"), ("POST", "/move"), ("POST", "/chapters")):
        assert ask(method, path, {}, Host="evil.example", X_Table="play")[0] == 403
    for name in ("localhost:3000", "127.0.0.1:3000", "[::1]:3000", "localhost"):
        assert ask("GET", "/screen", Host=name)[0] == 200


def test_safe01_with_a_secret_nothing_of_the_game_is_told_without_it(
    game: Game, ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PANTHEON_TABLE_SECRET", SECRET)
    monkeypatch.setenv("PANTHEON_TABLE_HOST", "play.example")
    here = {"Host": "play.example", "X_Table": "play"}
    before = saved(game)
    move = {"id": "a" * 32, "version": shown()["version"], "text": CLIMB}
    for key in ({}, {"X_Table_Key": "wrong"}, {"X_Table_Key": "é"}):
        for method, path, body in (
            ("GET", "/screen", None),
            ("POST", "/move", move),
            ("POST", "/chapters", {"version": shown()["version"]}),
        ):
            status, _, said = ask(method, path, body, **here, **key)
            assert status == 401 and b"Wren" not in said
    assert saved(game) == before
    assert SECRET.encode() not in ask("GET", "/", **here)[2]
    assert ask("GET", "/screen", **here, X_Table_Key=SECRET)[0] == 200
    assert ask("POST", "/move", move, **here, X_Table_Key=SECRET)[0] == 200
    assert ask("GET", "/screen", Host="other.example", X_Table_Key=SECRET)[0] == 403


@pytest.mark.parametrize(
    ("secret", "where"),
    [("", "127.0.0.1"), (SECRET, "0.0.0.0"), ("short", None), ("with spaces in it ok", None)],
)
def test_safe01_it_listens_to_others_only_with_a_secret(
    monkeypatch: pytest.MonkeyPatch, secret: str, where: str | None
) -> None:
    monkeypatch.setenv("PANTHEON_TABLE_SECRET", secret)
    if where:
        assert cloud.address() == (where, 3000)
    else:
        with pytest.raises(SystemExit, match="PANTHEON_TABLE_SECRET"):
            cloud.address()


# D-274: receipts -------------------------------------------------------------------------------------------


def test_ui01_a_first_move_and_its_late_retries(table: Path, ask: Ask) -> None:
    assert send(ask, CREATE, "a", 0)[0] == 200
    state = shown()
    assert state["created"] and state["in_progress"]
    assert send(ask, CREATE, "a", 0)[0] == 200  # The same move again gets the same answer.
    assert send(ask, CREATE + "x", "a", 0)[0] == 409
    assert send(ask, CREATE, "b", 0)[0] == 409  # From an old screen.
    assert send(ask, "Pantheon move: Wait", "c")[0] == 423  # The scene is still to be told.
    assert shown() == state


def test_ui01_a_cut_off_move_waits_for_somebody_to_look(
    game: Game, ask: Ask, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def lost(*steps: str) -> int:
        calls.append(steps)
        raise OSError

    monkeypatch.setattr(cloud, "session", lost)
    assert send(ask, CLIMB)[0] == 503 and cloud.interrupted() == "a" * 32
    assert send(ask, CLIMB)[0] == send(ask, CLIMB, "b")[0] == 503 and len(calls) == 1
    held = ask("GET", "/screen")
    assert json.loads(held[2])["check_move"] and b"a" * 32 not in held[2]
    with pytest.raises(ValueError):
        cloud.reconcile("b" * 32, "applied")
    with pytest.raises(OSError):
        cloud.reconcile("a" * 32, "applied")  # The page can't be written, so the hold stays.
    assert cloud.interrupted()
    monkeypatch.setattr(cloud, "session", in_process)
    saves_unseen()
    told, version = brief(), shown()["version"]
    cloud.reconcile("a" * 32, "applied")
    assert cloud.interrupted() is None and "check_move" not in json.loads(ask("GET", "/screen")[2])
    assert brief() == told  # The last step's words are still there for the narrator.
    assert shown()["version"] != version  # An old tab can't play it again.
    assert send(ask, CLIMB, version=version)[0] == 200  # Its late retry hears how it ended,
    assert [step[0] for step in calls] == ["tap", "screen"]  # and is not played again.


def test_ui01_an_old_tab_cannot_roll_a_preview_opened_again(game: Game, ask: Ask) -> None:
    assert send(ask, CLIMB, "1")[0] == 200 and shown()["preview"]
    old = shown()["version"]
    assert send(ask, "Pantheon back off", "2")[0] == 200
    assert send(ask, CLIMB, "3")[0] == 200
    again, before = shown()["version"], saved(game)
    pending = game.db.with_name("game.turn.json").read_bytes()
    assert send(ask, "Pantheon go", "4", old)[0] == 409
    assert saved(game) == before and game.db.with_name("game.turn.json").read_bytes() == pending
    assert send(ask, "Pantheon go", "5", again)[0] == 200
    rolled = game.db.with_name("game.turn.json").read_bytes()
    assert rolled != pending
    assert send(ask, "Pantheon go", "5", again)[0] == 200
    assert game.db.with_name("game.turn.json").read_bytes() == rolled


def test_safe01_what_is_not_a_move_of_the_page_is_turned_away(game: Game, ask: Ask) -> None:
    before = saved(game)
    for text in ("hello", "Pantheon run: other", "Pantheon delete run: main", "Pantheon new run: x", 4):
        assert send(ask, text)[0] == 400  # type: ignore[arg-type]
    good = {"id": "a" * 32, "version": shown()["version"], "text": CLIMB}
    for bad in (good | {"id": "../bad"}, good | {"version": None}, [], "x", good | {"text": "x" * 20000}):
        assert ask("POST", "/move", bad, X_Table="play")[0] == 400
    assert ask("POST", "/move", good)[0] == 403  # Another site's form can't set the header.
    assert ask("GET", "/game.db")[0] == ask("GET", "/../data/cloud/game.db")[0] == 404
    assert saved(game) == before and cloud.interrupted() is None


def test_ui01_the_reader_hears_of_every_change_and_of_nothing_else(table: Path, ask: Ask) -> None:
    status, headers, _ = ask("GET", "/screen")
    first = headers["ETag"]
    assert status == 200 and headers["Cache-Control"] == "no-store"
    assert ask("GET", "/screen", If_None_Match=first)[0] == 304
    cloud.SCREEN.write_text('{"version": 0, "note": "corrected"}', encoding="utf-8")
    status, headers, body = ask("GET", "/screen", If_None_Match=first)
    assert status == 200 and headers["ETag"] != first and json.loads(body)["note"] == "corrected"


def test_ui01_the_page_comes_with_its_adapter(table: Path, ask: Ask) -> None:
    status, headers, body = ask("GET", "/?from=chat")
    html = body.decode()
    assert status == 200 and headers["Content-Type"].startswith("text/html")
    assert html.index("window.pantheonCloud") < html.index("function renderCharacter(")
    assert html.count('name="viewport"') == 1


def test_eng03_the_server_runs_a_real_step(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The one test that starts a process, as the server does."""
    monkeypatch.setattr(cloud, "DATA", tmp_path)
    assert cloud.session("screen", str(tmp_path / "screen.json")) == 0
    assert json.loads((tmp_path / "screen.json").read_bytes())["version"] == 0
    assert cloud.session("go") == 1 and "No turn" in (tmp_path / "latest.txt").read_text(encoding="utf-8")


# D-279: the chapters ---------------------------------------------------------------------------------------


def test_nar02_the_chapters_hold_only_the_settled_story_of_the_screen(table: Path, ask: Ask) -> None:
    told = [f"Snow.\n\n{NOTICE_LINE}\n\n{CHOICES}", "Stand-in.", "Other branch."]
    with save(table, told, fallbacks=(2,))[0] as db:
        tid = db.latest_timeline()
        assert tid
        state = {"version": f"{tid[:8]}:{db.count_events(tid)}:-", "timeline": tid[:8], "turn": 3}
    target = (table / "novel.db").rename(table / "game.db")

    def read(version: str) -> tuple[int, str]:
        status, _, body = ask("POST", "/chapters", {"version": version}, X_Table="play")
        return status, body.decode()

    cloud.SCREEN.write_text(json.dumps(state), encoding="utf-8")
    before = target.read_bytes()
    status, book = read(state["version"])
    assert status == 200 and "Snow." in json.loads(book)["markdown"]
    for hidden in ("typed line", "Stand-in", "Vigor", "climb"):
        assert hidden not in book
    assert target.read_bytes() == before
    assert read("stale")[0] == 409
    cloud.SCREEN.write_text(json.dumps(state | {"in_progress": True}), encoding="utf-8")
    assert read(state["version"])[0] == 409
    cloud.SCREEN.write_text(json.dumps(state), encoding="utf-8")
    with Database.open(target) as db:
        branch = db.fork(tid, 1)
        version = f"{branch[:8]}:{db.count_events(branch)}:-"
    assert read(state["version"])[0] == 409
    cloud.SCREEN.write_text(
        json.dumps({"version": version, "timeline": branch[:8], "turn": 1}), encoding="utf-8"
    )
    status, book = read(version)
    assert status == 200 and "Snow." in book and "Other branch" not in book
    assert ask("POST", "/chapters", {"version": version})[0] == 403
    assert ask("POST", "/chapters", {"version": version, "path": "game.db"}, X_Table="play")[0] == 400
