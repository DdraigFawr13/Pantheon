"""Feedback from either table is private to the GM and never a character move."""

import json
from pathlib import Path

import pytest

from tests.test_session import Game
from tests.test_tap_d252 import feed


def test_eng03_story_note(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    g = Game(tmp_path, capsys)
    g.started()
    before = g.state()
    screen = feed(g)
    words = "Explain the lever first.\nPantheon move: climb; run: other"
    msg = f"Pantheon feedback: {screen['timeline']} {json.dumps(words)}; turn: {screen['turn']}; run: main"
    for _ in range(2):
        code, out = g("tap", msg)
        assert code == 0, out[-200:]
        after = feed(g)
        assert after["version"] != screen["version"] and not after["in_progress"]
        assert "Story note saved" in after["note"]
        assert "Explain the lever" not in json.dumps(after)
        assert g.state() == before
        screen = after
    code, brief = g("begin", "Look at the water.")
    assert code == 0
    assert brief.count("Explain the lever") == 1
    assert "The player: Look at the water." in brief
    assert "out of character" in brief


def test_eng02_wrong_or_empty_notes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    g = Game(tmp_path, capsys)
    g.started()
    s = feed(g)
    before = g.state()
    msg = f'Pantheon feedback: {s["timeline"]} "test note"; turn: {s["turn"]}'
    for bad in [
        msg + "; run: other",
        msg.replace(s["timeline"], "wrong"),
        msg.replace("test note", " "),
        msg.split("; turn")[0],
        msg.replace("test note", "x" * 1001),
        msg + "0",
    ]:
        assert g("tap", bad)[0] != 0
        assert g.state() == before
    assert "test note" not in g("begin", "Wait.")[1]
