"""The Table page's feed after the owner's fight playtest (D-080 (5), (17); D-082)."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.ui.cli.session import Session
from pantheon.ui.cli.words import STAT_WORDS, skill_words
from pantheon.world.loader import World
from tests.test_session import Game, _start_a_fight


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _groups(world: World, state: Any) -> list[dict[str, Any]]:
    return Session.choice_groups(SimpleNamespace(world=world), state)  # type: ignore[arg-type]


def test_d080_each_fight_move_shows_one_rule_line(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    attack, guard, shout = json.loads(page.read_text(encoding="utf-8"))["options"]
    assert attack["rule"].startswith(("A success takes 1 hit and stops its blow", "It is guarding"))
    assert "Triumph takes" in attack["rule"]
    assert guard["rule"] == "Blocks every blow on a success, 50 % at a cost."
    assert shout["rule"] == ""  # Not a fight move: no rule line.


def test_d080_free_points_ask_for_every_point_with_what_each_stat_does(world: World, game: Game) -> None:
    game.create()
    state, _ = game.state()
    state.free_points = 2
    point = next(g for g in _groups(world, state) if g["kind"] == "point")
    assert point["count"] == 2 and point["title"] == "Place your free points (2)"
    assert [o["blurb"] for o in point["options"]] == [STAT_WORDS[o["id"]] for o in point["options"]]
    assert "2 max HP" in STAT_WORDS["vigor"]


def test_d080_skill_picks_describe_each_spell(world: World, game: Game) -> None:
    game.create()
    state, _ = game.state()
    state.skill_offers = [["spark_bolt", "mending_tide"]]
    skill = next(g for g in _groups(world, state) if g["kind"] == "skill")
    bolt, mend = (o["blurb"] for o in skill["options"])
    # D-102: Static Dart has the Shock signature, which replaces Storm's old "held" hit rule.
    assert bolt.startswith("Bolt · Storm · 5 mana. In a fight, an attack; signature: Shock (1) on its target")
    assert mend.startswith("Mend · Water · 5 mana · rests 2 exchanges after use. Heals you 10 % of max HP")
    assert mend.endswith("Outside fights: mend.")
    assert skill_words(state, world.data, "no_such_skill") == ""  # type: ignore[arg-type]


def test_d080_the_talent_is_asked_before_class(world: World, game: Game) -> None:
    game.create()
    state, _ = game.state()
    assert state.needs_class
    state.talent_offers = [t.id for t in world.data.talents.talents[:3]]  # type: ignore[union-attr]
    kinds = [g["kind"] for g in _groups(world, state)]
    assert kinds[0] == "talent" and "class" in kinds


TABLE_PAGE = Path(__file__).resolve().parents[1] / "docs" / "play" / "pantheon-table.html"


def test_d151_full_screen_button_asks_only_from_a_tap() -> None:
    """M5.S2: a Full screen button, hidden where the page cannot go full screen.

    Browsers grant full screen only inside a tap's handler, so the request lives in the click listener.
    """
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert '<button type="button" class="fsbtn" id="fsBtn" hidden' in html
    listener = html.index('$("fsBtn").addEventListener("click"')
    request = html.index("requestFullscreen")
    assert html.count("requestFullscreen(") == 0  # Called through `req.call`, never on page load.
    assert listener < request < html.index("start();", listener)
    assert "document.fullscreenEnabled" in html  # The button shows only where full screen works.
    assert '"fullscreenchange"' in html  # Back on Android leaves full screen; the label follows.


def test_d155_a_sent_move_survives_leaving_the_page() -> None:
    """D-155: a Go or move sent before leaving still shows as sent on return, until a new screen arrives."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    keep = html.index("function keepSent()")
    assert "sessionStorage.setItem(SENT_KEY" in html[keep : keep + 300]
    assert "if (sentAt === mine) keepSent();" in html  # Stored only once the send went through.
    render = html.index("function render() {")
    assert "restoreSent(s);" in html[render : render + 120]  # Restored before anything is drawn.
    restore = html.index("function restoreSent(s)")
    assert "kept.version !== s.version" in html[restore : restore + 500]  # A new screen ends it.


def test_d155_an_optional_talent_rename_can_be_kept_and_put_away() -> None:
    """D-155: the optional rename card (D-080 (11)) has a Keep this name button the page remembers."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    naming = html.index("function renderNaming(t, blocked)")
    body = html[naming : html.index("\n  }\n", naming)]
    assert '"Keep this name"' in body
    assert "const show = !!t && !blocked && !kept;" in body
    assert "pantheon-keepname:${screenPath}:${t.id}" in body  # Per run and per Talent.
