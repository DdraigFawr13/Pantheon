"""A rescue, a voluntary aside, three follow-ups, a return and a clean exit."""

import json
from pathlib import Path

import pytest

from pantheon.narrator.assemble import assemble
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import assert_replays, call, make, refused, turn
from tests.test_session import Game
from tests.test_table_page import _screen

NEED = "The landing is cut off and the ferryman is checking the ladder."
BACK = "Ask how far the ladder reaches"
TALK = [
    {"label": "Ask who signed"},
    {"label": "Ask who paid"},
    {"label": "Call the clerk", "cost": "Be overheard"},
]
OPTIONS = [TALK[0], {"label": BACK}, {"label": "Shout up to the road", "cost": "Give away our position"}]


def test_eng02_aside_requires_an_actual_route_on_the_offered_menu() -> None:
    sim = make()
    for route in ("", BACK):
        assert "return_action" in refused(
            sim, "suggest_actions", actions=TALK, scene_need=NEED, aside=True, return_action=route
        )
    sim.told.append("Ask who signed <<ODDS 1>>.")
    assert "ODDS 2" in refused(
        sim, "suggest_actions", actions=OPTIONS, scene_need=NEED, aside=True, return_action=BACK
    )
    sim.told.append("Ask how far the ladder reaches <<ODDS 2>>.")
    call(sim, "suggest_actions", actions=OPTIONS, scene_need=NEED, aside=True, return_action=BACK)
    assert_replays(sim)
    sim = turn(sim)
    call(sim, "suggest_actions", actions=OPTIONS)
    assert sim.state.scene_need == NEED
    assert_replays(sim)


def test_eng06_return_after_reopening_and_a_trimmed_history(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    steps = [
        ("Pull Tam clear.", "Tam crawled clear. The ferryman lowered his ladder.", False),
        ("I want to hear about the receipt.", "Tam said the clerk had paid her once.", True),
        ("Ask who signed", "“I signed for my own pay,” Tam said.", True),
        ("Did the clerk see you?", "Tam nodded. The ladder scraped the stone.", True),
        ("Keep talking. What did he say?", "“He told me to come back on Friday.”", True),
        (BACK, "“Right to your feet,” the ferryman called.", False),
        ("Climb out.", "They stepped onto the road.", False),
    ]
    local = [
        "Check Tam for injuries",
        "Ask who signed",
        "Did the clerk see you?",
        "Ask what he said",
        "Offer to go with Tam",
    ]
    climb = [
        {"label": "Climb out"},
        {"label": "Steady the ladder for Tam"},
        {"label": "Check the lower landing", "cost": "Remain below alone"},
    ]
    road = [
        {"label": "Head home"},
        {"label": "Rest by the fence"},
        {"label": "Walk Tam home", "cost": "Take the longer route"},
    ]
    for i, (move, line, aside) in enumerate(steps):
        game = Game(tmp_path, capsys)
        state, _ = game.state()
        _, messages = assemble(state, WORLD, [], move)
        code, brief = game("begin", move)
        assert code == 0
        assert "return_action" in brief
        for text in (messages[-1]["content"], " ".join(brief.split())):
            if i:
                assert NEED in text
            if 2 <= i <= 5:
                assert f"Consecutive asides: {i - 1}" in text
            else:
                assert "Consecutive asides:" not in text
        options = [{"label": local[i]}, *OPTIONS[1:]] if i < 5 else climb if i == 5 else road
        choices = " / ".join(f"{a['label']} <<ODDS {n}>>" for n, a in enumerate(options, 1))
        assert game.narrate(line + "\n\n" + choices)[0] == 0
        args = dict(
            actions=options,
            now=line.strip("“”"),
            scene_need=NEED if i < 6 else "",
            aside=aside,
            return_action=BACK if aside else "",
        )
        code, out = game("tool", "suggest_actions", json.dumps(args))
        assert code == 0, out[-240:]
        assert game("commit")[0] == 0
        screen = _screen(game, tmp_path)
        assert NEED not in json.dumps(screen)
        if aside:
            assert BACK in json.dumps(screen)
    state, _ = game.state()
    assert not state.scene_need and not state.aside_count


def test_old_menu_shows_the_gm_what_alternatives_were_missing() -> None:
    sim = make()
    call(sim, "suggest_actions", actions=TALK)
    sim.emit("odds_shown", {"actions": [1, 2, 3]})
    _, messages = assemble(sim.state, WORLD, [], "Ask who signed")
    latest = messages[-1]["content"]
    assert "Previous options" in latest and "Call the clerk" in latest
    assert "Ask who paid" in latest
