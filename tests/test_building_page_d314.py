"""MF22.S6 (D-314): while a turn is written, a card with changing words stands over the gray story page."""

import itertools
import json
import re
import shutil
import subprocess
from typing import Any

import pytest

from tests.test_table_page import TABLE_PAGE

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
HTML = TABLE_PAGE.read_text(encoding="utf-8")

# The page's own code on a stage of the test's: a clock, one box for the card, and the page's state.
STAGE = """
let now = 1000, ticks = [];
const Date = { now: () => now }, SENT_MS = 600000, LONG_MS = 60000;
const setInterval = (run, ms) => { ticks.push({ run, ms, at: now + ms }); return ticks.at(-1); };
const clearInterval = (t) => { ticks = ticks.filter((x) => x !== t); };
const pass = (ms) => {
  const end = now + ms;
  while (ticks.length && ticks[0].at <= end) { const t = ticks[0]; now = t.at; t.at += t.ms; t.run(); }
  now = end;
};
const node = (cls) => ({ cls, textContent: "", hidden: false, kids: [], on: {}, set: new Set(),
  get firstChild() { return this.kids[0]; }, append(...k) { this.kids.push(...k); },
  replaceChildren() { this.kids = []; },
  querySelector(q) { return this.kids.find((k) => "." + k.cls === q); },
  setAttribute() {}, addEventListener(name, run) { this.on[name] = run; },
  classList: null });
const made = (cls, text) => { const n = node(cls); n.textContent = text || "";
  n.classList = { add: (c) => n.set.add(c), remove: (c) => n.set.delete(c),
    toggle: (c, on) => (on ? n.set.add(c) : n.set.delete(c)) }; return n; };
const el = (tag, cls, text) => made(cls, text), boxes = { building: made(), "tab-story": made() };
const $ = (id) => boxes[id], document = { hidden: false };
let screen = { created: true }, cloud = null, away = null, sentMsg = null, sentLabel = "", sentSince = 0;
const busy = () => away !== null || sentMsg !== null || !!screen.check_move
  || (screen.in_progress && !screen.preview && !screen.note);
const sent = (msg, label = "") => { sentMsg = msg; sentLabel = label; sentSince = now; showBuilding(); };
const up = () => { showBuilding(); return !$("building").hidden && $("tab-story").set.has("building"); };
const says = () => $("building").querySelector(".bsays").textContent;
"""


def on_the_page(play: str) -> Any:
    start = HTML.index("  const BUILD_SAYS = {")
    code = HTML[start : HTML.index("  async function send(", start)]
    script = "\n".join([STAGE, code, f"console.log(JSON.stringify((() => {{ {play} }})()));"])
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
@pytest.mark.parametrize(
    ("state", "grayed"),
    [
        ('sentMsg = "Pantheon move: I look";', True),
        ('sentMsg = "Pantheon go"; screen.preview = {}; screen.in_progress = true;', True),
        ('sentMsg = "Pantheon week: rest";', True),
        ('sentMsg = "Pantheon trial";', True),
        ('sentMsg = "Pantheon choose: offer story:yes";', True),
        ('sentMsg = "Pantheon choose: affinity fire"; screen.rolled = {};', True),
        ("screen.in_progress = true;", True),  # Begun in the chat.
        ("", False),
        ("screen.in_progress = true; screen.preview = {};", False),  # An odds card waits for the player.
        ("screen.in_progress = true; screen.note = 'Which door?';", False),
        ('sentMsg = "Pantheon back off"; screen.preview = {}; screen.in_progress = true;', False),
        ('sentMsg = "Pantheon choose: point vigor";', False),
        ('sentMsg = "Pantheon paths: a b";', False),
        ('sentMsg = "Pantheon story note: more trees";', False),
        ('sentMsg = "Pantheon set violence: low";', False),
        ('sentMsg = "Pantheon delete run: two";', False),
        ('sentMsg = "Pantheon move: I look"; screen.check_move = true;', False),
        ('sentMsg = "Pantheon move: I look"; away = "two";', False),
        ('sentMsg = "Pantheon move: I look"; cloud = {};', False),  # There the player has a step to take.
        ('sentMsg = "Pantheon move: I look"; screen = null;', False),
        ('sentMsg = "Pantheon create: Wren"; screen.created = false;', False),
    ],
)
def test_d314_only_a_turn_being_written_grays_the_page(state: str, grayed: bool) -> None:
    assert on_the_page(f"{state} return up();") is grayed


@needs_node
def test_d314_it_goes_with_the_wait_and_never_stays_for_good() -> None:
    assert on_the_page("""
        sent("Pantheon move: I look"); const first = up(); sentMsg = null; const landed = up();
        sent("Pantheon move: I look"); pass(599000); const late = up(); pass(6000);
        const freed = !$("building").hidden; return [first, landed, late, freed, ticks.length];
    """) == [True, False, True, False, 0]


@needs_node
def test_d314_the_button_lifts_it_for_this_turn_only() -> None:
    assert on_the_page("""
        sent("Pantheon move: I look"); $("building").kids.at(-1).on.click(); const lifted = up();
        screen.in_progress = true; const still = up(); screen.in_progress = false; sentMsg = null; up();
        sent("Pantheon move: I go"); return [lifted, still, up()];
    """) == [False, False, True]


@needs_node
def test_d314_the_words_change_fit_the_move_and_come_once() -> None:
    seen, fit, count = on_the_page("""
        sent("Pantheon move: 2", "I ask the clerk"); const seen = [says()];
        const all = BUILD_SAYS.talk.length + BUILD_SAYS.any.length;
        for (let i = 0; i < all + 20; i++) { pass(5000); seen.push(says()); }
        return [seen, BUILD_SAYS.talk, all];
    """)
    assert seen[0] in fit and len(set(seen[:count])) == count
    assert all(a != b for a, b in itertools.pairwise(seen))


@needs_node
def test_d314_a_fights_result_stands_clear_and_gets_its_own_words() -> None:
    was, clear, fit = on_the_page("""
        screen.fight = {}; sent("Pantheon move: 1", "I swing"); const was = BUILD_SAYS.fight.includes(says());
        screen.in_progress = true; screen.blows = {}; up();
        return [was, $("tab-story").set.has("result"), BUILD_SAYS.told.includes(says())];
    """)
    assert was and clear and fit
    assert "#tab-story.building.result > :is(#blows, #fight, #sent) { opacity: 1; filter: none; }" in HTML


@needs_node
def test_d314_there_are_many_words_and_none_is_there_twice() -> None:
    told = on_the_page("return Object.values(BUILD_SAYS).flat();")
    assert len(told) > 80 and len(set(told)) == len(told)
    assert all(len(line) <= 60 and line.endswith("…") for line in told)


def test_d314_the_card_is_on_the_story_page_and_keeps_still_when_asked() -> None:
    story = HTML[HTML.index('<div id="tab-story"') : HTML.index("</main>")]
    assert 'id="building" hidden' in story
    calm = [
        m for m in re.findall(r"@media \(prefers-reduced-motion: reduce\) \{.*", HTML) if "building-card" in m
    ]
    assert calm and "animation: none" in calm[0] and "transition: none" in calm[0]
