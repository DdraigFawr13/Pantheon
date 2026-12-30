"""Follow one freeform choice through training, a later ask, the Table and a fresh brief."""

import json
from pathlib import Path

import pytest

from pantheon.engine.tools import check_preview
from tests.engine.test_trust import ASK, DATA
from tests.test_session import Game
from tests.test_table_page import _screen

ACTIONS = [
    {"label": "Ask to borrow the skiff"},
    {"label": "Walk upstream to the footbridge", "cost": "Lose the morning"},
    {"label": "Wait for the water to drop"},
]


@pytest.mark.parametrize(
    ("kind", "mood", "change"), [("help", "friendly", 1), ("harm", "neutral", 0), ("betrayal", "wary", -1)]
)
def test_return_to_the_crossing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, mood: str, change: int
) -> None:
    game = Game(tmp_path, capsys)
    game.started()

    def step(move: str, line: str, tool: str, **args: str | int) -> None:
        code, out = game("begin", move)
        assert code == 0, out[-180:]
        assert game.narrate(line)[0] == 0
        code, out = game("tool", tool, json.dumps(args))
        assert code == 0, out[-240:]
        code, out = game("tool", "suggest_actions", json.dumps({"actions": ACTIONS, "here": ["Tam"]}))
        assert code == 0, out[-240:]
        code, out = game("commit")
        assert code == 0, out[-240:]

    step(
        "Follow the water to the landing.",
        "Tam had a foot on the gunwale and both hands on the painter.",
        "introduce_npc",
        name="Tam",
        role="ferry hand",
        tier=1,
        disposition="neutral",
    )
    start = check_preview(game.state()[0], DATA, ASK)
    step(
        "I brace the post with a loose board.",
        "The post held. Tam got the skiff tied off.",
        "remember_deed",
        npc="Tam",
        kind="help",
        how="saw",
        deed="You braced the rotten post",
    )
    step(
        "I spend three days learning to read the eddies.",
        "By the third morning Wren could pick out the slack water from the bank.",
        "train",
        skill="heritage_current_reader",
        days=3,
        reason="practice at the landing",
    )
    action = {
        "help": "You hauled her skiff above the flood",
        "harm": "You cracked the rudder and left it",
        "betrayal": "You showed the patrol where she hid the cargo",
    }[kind]
    step(
        action.replace("You ", "I ", 1),
        "Tam came running down the bank.",
        "remember_deed",
        npc="Tam",
        kind=kind,
        how="saw",
        deed=action,
    )
    page = _screen(game, tmp_path)
    row = next(p for p in page["cast"] if p["name"] == "Tam")
    assert page["heritage"]["earned"] and len(row["why"]) == 2
    resumed = Game(tmp_path, capsys)
    s, _ = resumed.state()
    later = check_preview(s, DATA, ASK)
    assert row["disposition"] == mood
    assert start.modifier is not None and later.modifier == start.modifier + change
    code, brief = resumed("begin", "I ask Tam to take me across. I study the eddies for a safe landing.")
    assert code == 0
    words = " ".join(brief.split())
    assert "braced the rotten post" in words and action in words
    assert "heritage_current_reader" in words and "surface eddies" in words
    check = dict(
        stat="intellect",
        difficulty="hard",
        challenge_tier=1,
        category="survival",
        stakes="grounding the skiff",
    )
    base = check_preview(s, DATA, check)
    check["speciality"] = "heritage_current_reader"
    trained = check_preview(s, DATA, check)
    assert base.modifier is not None and trained.modifier == base.modifier + 1
    code, offer = resumed("tool", "request_check", json.dumps(check))
    assert code == 0 and "Preview: " in offer, offer[-280:]
    preview = _screen(resumed, tmp_path)["preview"]
    assert ["Current Reader", 1] in preview["parts"], preview
    assert preview["sum"] == f"Intellect {trained.modifier:+d}"
    assert resumed.state()[1] == page["turn"]
    code, out = resumed("go")
    assert code == 0, out[-240:]
    roll = json.loads(out.split("Engine check: ")[1].split("\n")[0])
    assert roll["chance"] == trained.chance and ["Current Reader", 5] in roll["bonuses"], roll
    found = roll["outcome"] != "failure"
    line = (
        "Wren marked the slack water below the bend."
        if found
        else "The eddies broke up before Wren could read them."
    )
    assert resumed.narrate("Wren followed a curl of foam with one finger.\n\n<<CHECK>>\n\n" + line)[0] == 0
    assert resumed("tool", "suggest_actions", json.dumps({"actions": ACTIONS}))[0] == 0
    assert resumed("commit")[0] == 0
    end = _screen(resumed, tmp_path)
    assert end["turn"] == page["turn"] + 1 and not end["in_progress"]
    assert any(line in text for text in end["prose"])


def test_unresolved_betrayal_survives_three_later_deeds() -> None:
    from pantheon.narrator.assemble import due_material
    from tests.conftest import WORLD
    from tests.engine.test_trust import deed, meet, next_day

    sim = meet()
    reason = "You showed the patrol where she hid the cargo"
    deed(sim, "betrayal", reason)
    for item in ("oar", "sail", "rudder"):
        sim = next_day(sim)
        deed(sim, "help", f"You repaired her {item}")
    brief = due_material(sim.state, WORLD, sim.turn)
    assert reason in brief
    assert all(f"You repaired her {item}" in brief for item in ("oar", "sail", "rudder"))
    sim = next_day(sim)
    deed(sim, "amends", "You recovered her cargo from the patrol")
    assert reason not in due_material(sim.state, WORLD, sim.turn)
