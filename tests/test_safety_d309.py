"""MF21.S1 (D-309): the faults the two audits found in the safety fixes, beside the tests they came with."""

import inspect
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pantheon.engine import state as state_
from pantheon.llm.client import LLMReply
from pantheon.narrator import fallback, loop
from pantheon.ui.cli import session
from pantheon.ui.cli.app import ledger_lines
from tests.narrator.test_loop import NONE, PROSE, RULES, run
from tests.test_session import Game
from tests.test_table_page import TABLE_PAGE, _page_function
from tests.test_tap_d252 import feed

CLIMB = "Pantheon move: 3. Climb the broken stair"


# F20: a cut-off turn that changed nothing the player can see ------------------------------------------------


def test_nar07_a_cut_off_turn_with_only_a_refusal_says_nothing_has_changed() -> None:
    outcome, _ = run([NONE, LLMReply(text=""), LLMReply(text=PROSE), None])  # The empty scene was refused.
    assert outcome.is_fallback and [t for t, _ in outcome.events] == ["refusals_counted"]
    assert "Nothing has changed yet" in outcome.narration


@pytest.mark.parametrize("type_", sorted(fallback.UNSEEN))
def test_nar07_what_counts_as_unseen_is_a_real_record_with_no_ledger_line(type_: str) -> None:
    assert f'"{type_}"' in inspect.getsource(state_)
    assert ledger_lines([(type_, {"name": "Ana", "actions": []})], RULES.data) == []


# D-274: one order for the end of a turn ---------------------------------------------------------------------


def test_eng03_both_ways_to_play_end_a_turn_in_the_same_place() -> None:
    assert session.settle_turn is loop.settle_turn
    inside = inspect.getsource(loop.settle_turn)
    steps = [line.split("(")[0].strip() for line in inside.splitlines() if ".settle(sim" in line]
    assert len(steps) > 15 and steps.index("rare_story.settle") < steps.index("pointers.settle")
    for way in (loop.take_turn, session.Session.commit):
        assert not [s for s in steps if s in inspect.getsource(way)]  # None settled on its own beside it.


# D-276: a preview opened again is another screen ------------------------------------------------------------


def test_ui01_a_preview_closed_and_opened_again_has_a_new_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    seen = []
    for _ in range(2):
        assert game("tap", CLIMB)[0] == 0 and feed(game)["preview"]
        seen.append((game.db.with_name("game.turn.json").read_bytes(), feed(game)["version"]))
        assert game("tap", "Pantheon back off")[0] == 0
    (first, old), (second, new) = seen
    assert json.loads(first) == json.loads(second) and old != new


# D-305: an interrupted move locks the page ------------------------------------------------------------------


@pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")
def test_ui01_an_interrupted_move_locks_every_way_to_send_another() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert html.count("const CHECK_SAYS") == 1
    start = html.index("  function busy(")
    code = html[start : html.index("  function status(")] + _page_function(html, "waitSays") + "\n  }"
    proof = """
const assert = require("node:assert/strict");
let sentAt = null, away = null, sentMsg = "Pantheon move: wait";
const blowsLate = () => false;
const screen = {check_move: true};
for (const more of [{}, {in_progress: true}, {preview: {}}, {note: "Wait"}]) {
  Object.assign(screen, more);
  assert.equal(busy(), true);
  assert.match(waitSays(), /interrupted/);
}
delete screen.check_move;
assert.ok(!busy());  // A preview waits for the player, so its buttons work again.
"""
    subprocess.run(["node", "-e", code + proof], check=True, timeout=20)


def test_ui01_a_locked_page_locks_the_previews_buttons_too() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "#preview button[data-msg]" in _page_function(html, "status")
