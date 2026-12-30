"""One Cloud screen and isolated receipts. No owner save is opened."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import cloud_table as cloud


@pytest.fixture
def table(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    screen = tmp_path / "screen.json"
    monkeypatch.setattr(cloud, "DATA", tmp_path)
    monkeypatch.setattr(cloud, "SCREEN", screen)
    screen.write_text(json.dumps({"version": 0, "in_progress": False}))
    return screen


def test_cloud_first_move_and_late_retry(table: Path) -> None:
    move = "Pantheon create: quick=vigor | name=Tam Reed"
    assert cloud.submit("a" * 32, 0, move) == 200
    state = json.loads(table.read_text())
    assert state["created"] and state["in_progress"]
    assert cloud.submit("a" * 32, 0, move) == 200
    assert cloud.submit("a" * 32, 0, move + "x") == 409
    assert cloud.submit("b" * 32, 0, move) == 409
    assert cloud.submit("c" * 32, state["version"], "Pantheon move: Wait") == 409
    assert json.loads(table.read_text()) == state


def test_interruption_needs_inspection(table: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def cut(*args: str) -> int:
        calls.append(args)
        raise OSError

    monkeypatch.setattr(cloud, "session", cut)
    key = "b" * 32
    assert cloud.submit(key, 0, "Pantheon create") == 503
    assert cloud.interrupted() == key
    assert cloud.submit(key, 0, "Pantheon create") == 503
    assert cloud.submit("a" * 32, 0, "Pantheon create") == 503
    with pytest.raises(ValueError):
        cloud.reconcile("a" * 32, "applied")
    cloud.reconcile(key, "applied")
    assert cloud.interrupted() is None
    assert cloud.submit(key, 0, "Pantheon create") == 200
    assert len(calls) == 1


def test_refusal_and_preview(table: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def refuse(*args: str) -> int:
        calls.append(args)
        return 1

    monkeypatch.setattr(cloud, "session", refuse)
    screen = {"version": "run:2:preview", "in_progress": True, "preview": {"kind": "check"}}
    table.write_text(json.dumps(screen, indent=2))
    for _ in range(2):
        assert cloud.submit("d" * 32, "run:2:preview", "Pantheon back") == 422
    assert len(calls) == 1
    with pytest.raises(ValueError):
        cloud.submit("../bad", 0, "Pantheon move: Wait")


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Cloud adapter")
def test_lost_response_then_reload() -> None:
    script = """
const assert = require("node:assert/strict");
const source = require("node:fs").readFileSync("scripts/cloud_table.js","utf8");
global.window = global;
global.document = {body:{prepend(){}}, createElement:()=>({style:{}})};
let stored, ids = [];
global.sessionStorage = {getItem:()=>stored,setItem:(k,v)=>stored=v,removeItem:()=>stored=null};
global.fetch = async (url, opts) => {
  if(url === "/screen") return {ok:true,json:async()=>({version:"a:1:pending"})};
  const move = JSON.parse(opts.body);
  ids.push(move.id);
  if(ids.length === 1) throw Error("lost reply");
  return {ok:true,status:200,json:async()=>({id:move.id})};
};
async function reload(){
  eval(source);
  const doc = (await claude.use("db")).doc("game/screen");
  await new Promise(resolve => {const stop = doc.onSnapshot(()=>{stop();resolve()})});
  return (await claude.use("comments")).sendToClaude({text:"Pantheon move: Wait"});
}
(async()=>{
  await assert.rejects(reload(), /lost reply/);
  assert.ok(stored);
  await reload();
  assert.equal(ids.length,2);
  assert.equal(ids[0],ids[1]);
  assert.equal(stored,null);
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", script], check=True, timeout=10)


def test_two_tabs_delayed_go_after_cancel_and_reopen(table: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The old tab must not roll a newly reopened preview, even after restarting the server."""
    from tests.test_session import Game
    from tests.test_tap_d252 import saved

    game = Game(table.parent, capsys)
    game.started()
    assert game("screen", str(table))[0] == 0
    move = "Pantheon move: 3. Climb the broken stair"

    def version() -> str:
        return str(json.loads(table.read_bytes())["version"])

    assert cloud.submit("1" * 32, version(), move) == 200
    old = version()
    assert json.loads(table.read_bytes())["preview"]
    assert cloud.submit("2" * 32, old, "Pantheon back off") == 200
    assert cloud.submit("3" * 32, version(), move) == 200
    reopened = version()
    before = saved(game)
    assert cloud.submit("4" * 32, old, "Pantheon go") == 409
    assert saved(game) == before
    assert cloud.submit("5" * 32, reopened, "Pantheon go") == 200
    rolled = saved(game)
    assert rolled != before
    assert cloud.submit("5" * 32, reopened, "Pantheon go") == 200
    assert saved(game) == rolled


def test_private_chapters_follow_the_current_screen_only(table: Path) -> None:
    from tests.test_novel import CHOICES, NOTICE_LINE, save

    with save(
        table.parent, [f"Snow.\n\n{NOTICE_LINE}\n\n{CHOICES}", "Stand-in.", "Other branch."], fallbacks=(2,)
    )[0] as db:
        tid = db.latest_timeline()
        assert tid
        state = {"version": f"{tid[:8]}:0:-", "timeline": tid[:8], "turn": 3}
    source = table.parent / "novel.db"
    target = table.parent / "game.db"
    source.rename(target)
    table.write_text(json.dumps(state))
    before = target.read_bytes()
    book = cloud.chapters(state["version"])
    assert book and "Snow." in book["markdown"]
    for secret in ("typed line", "Stand-in", "Vigor", "climb"):
        assert secret not in json.dumps(book)
    assert target.read_bytes() == before
    assert cloud.chapters("stale") is None
    table.write_text(json.dumps(state | {"in_progress": True}))
    assert cloud.chapters(state["version"]) is None
    table.write_text(json.dumps(state))
    from pantheon.storage.db import Database

    with Database.open(target) as db:
        branch = db.fork(tid, 1)
        version = f"{branch[:8]}:{db.count_events(branch)}:-"
    assert cloud.chapters(state["version"]) is None
    table.write_text(json.dumps({"version": version, "timeline": branch[:8], "turn": 1}))
    book = cloud.chapters(version)
    assert book and "Snow." in book["markdown"] and "Other branch" not in json.dumps(book)


def test_unwritten_compass_before_the_first_crossing(table: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from tests.test_session import Game

    game = Game(table.parent, capsys)
    code, out = game(
        "create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--unwritten"
    )
    assert code == 0, out
    assert game("screen", str(table))[0] == 0
    screen = json.loads(table.read_bytes())
    assert screen["unwritten"]
    gate = " ".join(screen["compass"]["gate"])
    assert "Crossing" in gate and "Renown" in gate and "Level" not in gate


def test_private_chapters_require_an_explicit_table_request(table: Path) -> None:
    from http.client import HTTPConnection
    from threading import Thread

    with cloud.ThreadingHTTPServer(("127.0.0.1", 0), cloud.Table) as server:
        worker = Thread(target=server.serve_forever, args=(0.02,))
        worker.start()
        try:
            client = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            headers = {"X-Table": "play"}
            for method, body, sent, expected in (
                ("GET", "", headers, 404),
                ("POST", '{"version":"old"}', {}, 403),
                ("POST", '{"version":"old","path":"game.db"}', headers, 400),
                ("POST", '{"version":"old"}', headers, 409),
            ):
                client.request(method, "/chapters", body, sent)
                response = client.getresponse()
                assert response.status == expected
                if expected == 409:
                    assert response.getheader("Cache-Control") == "no-store"
                    assert response.read() == b"null"
                response.read()
            client.close()
            assert not (table.parent / "game.db").exists()
        finally:
            server.shutdown()
            worker.join()


def test_screen_validator_tracks_corrections_and_interruption(
    table: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from http.client import HTTPConnection
    from threading import Thread

    with cloud.ThreadingHTTPServer(("127.0.0.1", 0), cloud.Table) as server:
        worker = Thread(target=server.serve_forever, args=(0.02,))
        worker.start()
        try:

            def read(tag: str = "") -> tuple[int, str, bytes]:
                client = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                client.request("GET", "/screen", headers={"If-None-Match": tag})
                response = client.getresponse()
                assert response.getheader("Cache-Control") == "no-store"
                etag = response.getheader("ETag")
                assert etag
                return response.status, etag, response.read()

            status, first, body = read()
            assert status == 200 and json.loads(body)["version"] == 0
            assert read(first) == (304, first, b"")
            table.write_text('{"version":0,"note":"corrected"}')
            status, second, body = read(first)
            assert status == 200 and second != first and json.loads(body)["note"] == "corrected"
            monkeypatch.setattr(cloud, "interrupted", lambda: "private-id")
            status, third, body = read(second)
            assert status == 200 and json.loads(body)["check_move"] and b"private-id" not in body
            assert read(third) == (304, third, b"")
            monkeypatch.setattr(cloud, "interrupted", lambda: None)
            assert read(third) == read()
        finally:
            server.shutdown()
            worker.join()


def test_poll_delivers_corrections_and_recovers_from_dropped_connection() -> None:
    script = """
const assert = require("node:assert/strict");
global.window = global;
const banner = {style:{}};
global.document = {body:{prepend(){}}, createElement:()=>banner};
let tick, tag = 'a', fail = false;
global.setTimeout = fn => {tick=fn};
const seen = [], sent = [];
global.fetch = async (url, opts) => {
  const previous = opts?.headers?.["If-None-Match"];
  sent.push(previous);
  if (fail) throw Error();
  if (previous === tag) return {status:304};
  return {ok:true,headers:{get:()=>tag},json:async()=>({version:1,note:tag})};
};
eval(require("node:fs").readFileSync("scripts/cloud_table.js","utf8"));
(async()=>{
  const doc = (await claude.use("db")).doc("game/screen");
  const stop = doc.onSnapshot(s=>seen.push(s.data().note));
  await new Promise(resolve=>setImmediate(resolve));
  await tick();
  tag='b';
  await tick();
  assert.deepEqual(seen,['a','b']);
  fail=true;
  await tick();
  assert.equal(banner.hidden,false);
  fail=false;
  await tick();
  assert.equal(banner.hidden,true);
  const normal = global.fetch;
  let release;
  global.fetch = () => new Promise(resolve => {release = resolve});
  const late = tick();
  global.fetch = normal;
  tag = 'c';
  const fresh = await doc.get();
  fresh.onDisplay();
  release({ok:true,headers:{get:()=>'old'},json:async()=>({version:0,note:'old'})});
  await late;
  await tick();
  assert.deepEqual(sent,[undefined,'a','a','b',undefined,undefined,'c']);
  assert.deepEqual(seen,['a','b','b']);
  stop();
})().catch(e=>{console.error(e);process.exit(1)});
"""
    subprocess.run(["node", "-e", script], check=True, timeout=10)
