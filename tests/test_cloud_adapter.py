"""MF21.S2 (D-274, D-305): the script that stands in for claude.ai on the Cloud page, run in Node."""

import subprocess

import pytest

from scripts.cloud_table import ROOT, page

HARNESS = (ROOT / "tests" / "cloud_harness.js").read_text(encoding="utf-8")


def run(case: str) -> None:
    script = str(ROOT / "scripts" / "cloud_table.js")
    done = subprocess.run(
        ["node", "-e", HARNESS + "(async () => {" + case + "})();", script],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert not done.returncode, done.stderr


def test_ui01_a_lost_answer_is_asked_for_again_under_the_same_id() -> None:
    run("""
const store = {}, a = await on(open(store));
a.answer = () => { throw new TypeError("offline"); };
assert.ok(!(await a.say("Pantheon move: 1")).says); // Unknown: the page's own words stand.
const b = await on(open(store)); // The page is loaded again.
b.answer = (path, o) => reply(200, { id: JSON.parse(o.body).id });
assert.equal(await b.say("Pantheon move: 1"), "sent");
assert.equal(sent(a)[0].id, sent(b)[0].id);
assert.match(sent(b)[0].id, /^[0-9a-f]{32}$/);
await b.say("Pantheon move: 1");
assert.notEqual(sent(b)[1].id, sent(b)[0].id); // Answered, so the same words are a new move.
""")


@pytest.mark.parametrize(
    ("status", "told", "lost", "says"),
    [
        (409, False, "false", "moved on"),
        (422, False, "false", "nothing changed"),
        (423, False, "false", "Continue my turn"),
        (401, False, "false", "private link"),
        (503, False, "true", "check your last move"),
    ],
)
def test_d309_saved_and_refused_read_apart(status: int, told: bool, lost: str, says: str) -> None:
    run(f"""
const t = await on(open({{}}));
t.answer = () => reply({status}, {{ told: {str(told).lower()} }});
const e = await t.say("Pantheon move: 1");
assert.equal(e.lost, {lost});
assert.match(e.says, /{says}/);
""")


def test_d309_an_answer_and_a_refusal_with_a_note_count_as_sent() -> None:
    run("""
const t = await on(open({}));
t.answer = (path, o) => reply(202, { id: JSON.parse(o.body).id, told: false });
assert.equal(await t.say("Pantheon move: yes"), "sent");
t.answer = () => reply(422, { told: true }); // The page's note says why.
assert.equal(await t.say("Pantheon move: 9"), "sent");
""")


def test_ui01_a_poll_that_fails_says_so_and_recovers() -> None:
    run("""
const t = await on(open({}));
t.answer = () => { throw new TypeError("offline"); };
await t.tick();
assert.match(t.banner.textContent, /Reconnecting/);
t.answer = () => reply(200, V2, "two");
await t.tick();
assert.equal(t.banner.hidden, true);
assert.ok(!t.asked.at(-1).headers["If-None-Match"]); // After a failure it asks for the whole screen.
assert.deepEqual(t.shown.map((s) => s.version), ["t:1", "t:2"]);
t.answer = () => reply(304);
await t.tick();
assert.equal(t.asked.at(-1).headers["If-None-Match"], "two");
assert.equal(t.shown.length, 2);
""")


def test_ui01_a_late_poll_never_replaces_a_newer_screen() -> None:
    run("""
const t = await on(open({}));
let late;
t.answer = () => new Promise((r) => { late = r; });
await t.tick();
t.answer = () => reply(200, V2, "two"); // Refresh, tapped while the poll is on its way.
show(t)(await (await t.claude.use("db")).doc("game/screen").get());
late(reply(200, V1, "one"));
await rest();
assert.deepEqual(t.shown.map((s) => s.version), ["t:1", "t:2"]);
t.answer = (path, o) => reply(200, { id: JSON.parse(o.body).id });
await t.say("Pantheon move: 1");
assert.equal(sent(t)[0].version, "t:2"); // A move is sent from the screen that stands there.
""")


def test_safe01_the_key_comes_from_the_link_and_leaves_the_address_bar() -> None:
    run("""
const store = {}, t = await on(open(store, "#key=a-long-secret"));
assert.equal(t.bar, "/");
assert.equal(t.asked[0].headers["X-Table-Key"], "a-long-secret");
const again = await on(open(store));
assert.equal(again.asked[0].headers["X-Table-Key"], "a-long-secret");
const none = await on(open({}));
assert.ok(!("X-Table-Key" in none.asked[0].headers));
none.answer = () => reply(401, {});
await none.tick();
assert.match(none.banner.textContent, /private link/);
""")


def test_d309_the_wait_says_when_the_narrator_must_be_asked() -> None:
    run("""
const w = open({}).cloud.waits;
assert.match(w(V1, false), /^Saving/);
assert.match(w(V1, true), /by itself in a moment/);
assert.match(w(V2, true), /Continue my turn/);
assert.match(w({ ...V2, note: "Which door?" }, true), /Continue my turn/); // So does an answer.
assert.ok(!/Continue/.test(w({ ...V2, preview: {} }, true))); // A preview waits for the player.
""")


def test_d274_the_page_holds_one_adapter_before_its_own_script() -> None:
    html = page()
    assert html.count("window.pantheonCloud = {") == 1
    assert html.index("window.pantheonCloud = {") < html.index("window.pantheonCloud || null")
