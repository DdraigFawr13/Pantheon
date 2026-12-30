"""MF11.S17. The Sent card changes its words without releasing a move."""

import shutil
import subprocess

import pytest

from tests.test_table_page import TABLE_PAGE, _page_function


def test_s17_week_offer_is_the_engines_and_closed_picks_are_forgotten() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "if (!blocked && s.week && !weekOpen)" in _page_function(page, "render")
    assert "renderWeek(s.week, blocked);" in _page_function(page, "render")
    card = _page_function(page, "renderWeek")
    assert "box.hidden = !w || blocked || !weekOpen" in card
    assert "if (!w) { weekOpen = false; weekPicks = []; weekFor = {}; }" in card


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")
def test_s17_a_minute_on_sent_and_a_reload_partway_through() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'el("div", "swait", sentWait())' in _page_function(page, "showSent")
    timer = page[page.index("  const SENT_KEY") : page.index("  function keepSent(")]
    assert "at: sentSince" in _page_function(page, "keepSent")
    assert "freeLater(kept.at + SENT_MS - Date.now())" in _page_function(page, "restoreSent")
    code = (
        timer
        + _page_function(page, "sentWait")
        + """
  }
  const assert = require("node:assert/strict");
  let clock = 0, sentAt = 7, sentMsg = "Pantheon move: Ask", line = "";
  const screen = {}, settingSent = () => false, moving = () => false;
  const showSent = () => { line = sentWait(); };
  Date.now = () => clock;
  const timers = new Map();
  const setTimeout = (task, ms) => { timers.set(task, clock + ms); return task; };
  const clearTimeout = (task) => timers.delete(task);
  freeLater(SENT_MS);
  assert.equal(timers.get(writingTimer), 60000);
  clock = 45000;
  freeLater(SENT_MS - clock);
  assert.equal(timers.size, 2);
  assert.equal(timers.get(writingTimer), 60000);
  assert.equal(timers.get(sentTimer), 600000);
  clock = 59999;
  assert.doesNotMatch(sentWait(), /still writing/);
  clock++;
  writingTimer();
  assert.match(line, /still writing/);
  assert.equal(sentAt, 7);
  clock += 1000;
  freeLater(SENT_MS - clock);
  assert.match(sentWait(), /still writing/);
  sentMsg = "Pantheon with: skill talk";
  assert.match(sentWait(), /saving/);
  sentAt = null;
  line = "";
  writingTimer();
  assert.equal(line, "");
"""
    )
    subprocess.run(["node", "-e", code], check=True)


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")
def test_cloud_wait_distinguishes_saving_from_a_turn_that_needs_chat() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    code = "\n".join(_page_function(page, name) + "\n  }" for name in ("cloudWait", "sentWait"))
    subprocess.run(
        [
            "node",
            "-e",
            code
            + """
const assert = require("node:assert/strict");
globalThis.pantheonCloud = true;
const screen = {in_progress: false};
let sentMsg = "Pantheon feedback: note";
assert.match(sentWait(), /No turn passes/);
sentMsg = null;
assert.match(sentWait(), /Saving to the Table/);
screen.in_progress = true;
assert.match(sentWait(), /Continue my turn/);
assert.doesNotMatch(sentWait(), /writing/);
screen.preview = {};
assert.doesNotMatch(sentWait(), /Continue my turn/);
screen.preview = null;
screen.note = "Choose first";
assert.doesNotMatch(sentWait(), /Continue my turn/);
""",
        ],
        check=True,
    )


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")
def test_s17_fight_feedback_before_an_order_and_after_a_fall() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    code = "\n".join(_page_function(page, f) + "\n  }" for f in ("allyRow", "renderFight"))
    code += """
const assert = require("node:assert/strict");
const el = (tag, cls, word="") => ({
  children: [word], style: {}, setAttribute(){},
  append(...xs){ this.children.push(...xs); },
  replaceChildren(...xs){ this.children=xs; },
  toString(){ return this.children.join(" "); }
});
const fight = el(), $ = () => fight, calm = () => true, mark = () => {};
const companion = {name:"Bo", hits_left:0, orders:[], revive_budget:"Save mana"};
const foe = {name:"Wolf", hp:1, max_hp:1, lost:0, intent_note:"Timer waits"};
renderFight({exchange:1, last_breath:1, breath_warning:"Final risk", foes:[foe]}, 1);
assert.match(String(fight), /Final risk/);
assert.match(String(fight), /Timer waits/);
assert.doesNotMatch(String(fight), /Last Breath 1 of 3/);
renderFight({exchange:2, companion}, 2);
assert.match(String(fight), /Save mana/);
assert.doesNotMatch(String(fight), /Final risk|Timer waits/);
renderFight({exchange:3, last_breath:1}, 3);
assert.match(String(fight), /Last Breath 1 of 3/);
assert.doesNotMatch(String(fight), /Save mana/);
"""
    subprocess.run(["node", "-e", code], check=True)


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")
def test_week_review_uses_both_targets_and_rejects_a_stale_selection() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    script = (
        _page_function(page, "weekReview")
        + """
}
const assert = require("node:assert/strict");
const w = {picks:[
  {id:"train", name:"Train", targets:[{id:"lore", name:"Lore"}]},
  {id:"work", name:"Work", gives:"7 sp"},
  {id:"heal", name:"Heal", off:"No injury"}
]};
const selected = ["work","train"];
assert.deepEqual(weekReview(w, selected, {train:"lore"}), [
  {name:"Work",detail:"7 sp"}, {name:"Train",detail:"Lore"}
]);
assert.equal(weekReview(w, selected, {train:"lost"})[1], null);
assert.equal(weekReview(w, selected, {})[1], null);
assert.deepEqual(weekReview(w, ["heal","missing"], {}), [null,null]);
"""
    )
    subprocess.run(["node", "-e", script], check=True)
