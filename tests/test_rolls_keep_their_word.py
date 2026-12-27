"""MF8.S4 (D-224): "(no roll)" means no roll, a plan's credit is shown, and grave stakes ask first."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import offers
from pantheon.engine.preview import ask_first, lock, modifier, preview_text, settle
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Action, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import Cast, apply_tool, check_preview, check_said
from pantheon.narrator.loop import REFEREE_PROMPT, referee_prompt, turn_tools
from pantheon.narrator.notices import NOTICE, check_notice
from tests.conftest import WORLD
from tests.narrator.test_loop import RULES, sworn_state
from tests.test_play import checks_in, narration, play, referee, started_game, talk
from tests.test_session import Game

assert WORLD.data is not None
DATA = WORLD.data
ASK = "Ask Bertram how long he has gone without wages"
LABELS = [
    {"label": ASK},
    {"label": "Bargain for time", "cost": "it may remember"},
    {
        "label": "Speak for her at the hearing",
        "check": {
            "stat": "presence",
            "difficulty": "routine",
            "challenge_tier": 0,
            "stakes": "her freedom",
            "grave": True,
        },
    },
]
TALK = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0, "stakes": "his temper"}
ROPE = {"plan": "the rope around the beam", "without_plan": "hard"}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def fresh() -> tuple[GameState, Simulation]:
    state, rng = sworn_state()
    return state, Simulation(state, RngStreams.from_state(rng), RULES, 2)


def offered(game: Game, prose: str = "He could ask <<ODDS 1>>, bargain, or speak <<ODDS 3>>.") -> None:
    """A scene that offers one approach with no roll and one whose stakes are grave."""
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate(prose)
    assert game("tool", "suggest_actions", json.dumps({"actions": LABELS}))[0] == 0
    code, out = game("commit")
    assert code == 0, out


def offering() -> tuple[GameState, Simulation]:
    _, sim = fresh()
    sim.state.suggested = [Action(**a) for a in LABELS]
    sim.state.odds_shown = [1, 3]
    return sim.state, sim


# "(no roll)" -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("step", [("--option", "1"), (ASK,), (ASK.lower() + "?",)])
def test_nar08_a_move_offered_with_no_roll_never_rolls(game: Game, step: tuple[str, ...]) -> None:
    offered(game)
    code, out = game("begin", *step)
    assert code == 0 and "nothing rolls for it" in out
    code, out = game("tool", "request_check", json.dumps(TALK))
    assert code == 1 and "request_check is not available now" in out
    code, out = game("tool", "craft", json.dumps({"recipe": "healing_tonic", "reason": "tea"}))
    assert code == 1 and "not available" in out


def test_nar08_adding_to_a_no_roll_offer_asks_before_it_rolls(game: Game) -> None:
    offered(game)
    _, out = game("begin", f"{ASK}, sitting on Pym's feet")
    assert f"Offered last scene with no roll: {ASK}." in out
    code, out = game("tool", "request_check", json.dumps(TALK))
    assert "say in added what the player added" in out and "Engine check" not in out
    code, out = game("tool", "request_check", json.dumps({**TALK, "added": "sitting on Pym's feet."}))
    assert code == 0 and "Engine check" not in out  # Routine, and it still waits.
    card = "You were offered this with no roll. What you added needs one: sitting on Pym's feet."
    assert f"Preview: {card} Presence " in " ".join(out.split())
    code, out = game("go")
    assert code == 0 and "Engine check" in out


def test_nar08_an_option_with_no_roll_never_drops_the_players_words(game: Game) -> None:
    offered(game)
    code, out = game("begin", "Ask, and sit on Pym", "--option", "1")
    assert code == 1 and "begin with the words" in " ".join(out.split())


def test_nar08_an_approach_with_no_mark_promised_nothing(game: Game) -> None:
    offered(game)
    game("begin", "--option", "2")  # "Bargain for time" had no "(no roll)" beside it.
    code, out = game("tool", "request_check", json.dumps(TALK))
    assert code == 0 and "Engine check" in out


def test_nar08_the_engine_keeps_the_word_whatever_tool_would_roll() -> None:
    state, sim = offering()
    sim.said = ASK
    refused = apply_tool(sim, "request_check", TALK)
    assert not refused.accepted and "with no roll, so nothing rolls" in refused.reason
    with pytest.raises(Rejected, match="with no roll"):
        check_said(state, DATA, ASK, TALK)
    assert turn_tools(state, ASK) == ("cast", "start_fight")
    assert referee_prompt(state, ASK) != REFEREE_PROMPT == referee_prompt(state, "I climb the wall")
    sim.said = "I climb the wall"
    assert apply_tool(sim, "request_check", TALK).accepted


def test_nar08_added_needs_an_offer_and_is_never_suggested() -> None:
    _, sim = fresh()
    refused = apply_tool(sim, "request_check", {**TALK, "added": "a shove"})
    assert not refused.accepted and "leave added out" in refused.reason
    _, sim = offering()
    actions = [LABELS[0], LABELS[1], {"label": "Push past", "check": {**TALK, "added": "a shove"}}]
    refused = apply_tool(sim, "suggest_actions", {"actions": actions})
    assert not refused.accepted and "only for the player's own move" in refused.reason


def test_nar08_play_keeps_the_word_too(tmp_path: Path, capsys: Any) -> None:
    closing = "The dust settled around her. She could wait <<ODDS 1>>."
    opening = talk()
    prose = next(i for i, r in enumerate(opening) if r is not None and r.text)
    label = opening[prose + 1].tool_calls[0].args["actions"][0]["label"]  # type: ignore[union-attr]
    opening[prose] = type(opening[prose])(text=f"{opening[prose].text}\n\n{closing}")  # type: ignore
    script = [*opening, referee(TALK), *narration()]
    _, _, tid = play(tmp_path, [*started_game(), label, "/quit"], script)
    assert "(no roll)" in capsys.readouterr().out
    assert checks_in(tmp_path, tid) == []


# A plan's credit ------------------------------------------------------------------------------------------


def test_nar08_a_plan_that_makes_a_check_easier_is_named_first() -> None:
    state, sim = fresh()
    check = {**TALK, **ROPE}
    assert modifier(state, DATA, check).parts[1] == ("Your plan: the rope around the beam", 4)
    assert ask_first(state, DATA, check, "I show him the rope") is None
    planned, plain = check_preview(state, DATA, check), check_preview(state, DATA, TALK)
    assert planned.chance == plain.chance  # The balance is the same.
    assert planned.needed == (plain.needed or 0) + 4  # A plan never changes what is needed (D-259).
    result = apply_tool(sim, "request_check", check)
    assert result.accepted
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    notice = check_notice(rolled)
    assert "(Your plan: the rope around the beam +4)" in notice and NOTICE.fullmatch(
        notice
    )  # The novel can still cut it.


@pytest.mark.parametrize(
    ("extra", "reason"),
    [
        ({"plan": "a rope"}, "go together"),
        ({"without_plan": "hard"}, "go together"),
        ({"difficulty": "hard", "plan": "a rope", "without_plan": "hard"}, "must be harder"),
        ({"difficulty": "hard", "plan": "a rope", "without_plan": "routine"}, "must be harder"),
        ({"plan": "10 feet of rope", "without_plan": "hard"}, "without digits"),
        ({"plan": "a " * 13, "without_plan": "hard"}, "words each"),
        ({**ROPE, "job": "j1"}, "difficulty is fixed"),
        ({"grave": True, "stakes": ""}, "needs stakes"),
    ],
)
def test_nar08_a_credit_or_a_warning_that_is_not_true_is_refused(extra: dict[str, Any], reason: str) -> None:
    _, sim = fresh()
    refused = apply_tool(sim, "request_check", {**TALK, **extra})
    assert not refused.accepted and reason in refused.reason


def test_d050_a_better_plan_after_backing_off_keeps_the_difficulty_and_gets_no_credit() -> None:
    state, _ = sworn_state()
    seen: dict[str, dict[str, Any]] = {}
    lock(seen, {**TALK, "difficulty": "hard"})
    kept = lock(seen, {**TALK, **ROPE})
    assert kept["difficulty"] == "hard" and "plan" not in kept and "without_plan" not in kept
    assert preview_text(state, DATA, kept).endswith("Rewording it doesn't make it easier.")
    assert "rope" not in str(modifier(state, DATA, kept).parts)
    severe = lock(seen, {**TALK, "plan": "a rope", "without_plan": "severe"})
    assert severe["plan"] == "a rope"  # Hard is still easier than severe.
    cast = settle(DATA, lock(seen, settle(DATA, {**TALK, "purpose": "mend"})))
    assert "same_try" not in cast  # A cast's purpose sets its difficulty, not the first try.


# Grave stakes ---------------------------------------------------------------------------------------------


def test_nar08_a_routine_check_with_grave_stakes_asks_first(game: Game, tmp_path: Path) -> None:
    offered(game)
    code, out = game("begin", "I speak for her")
    code, out = game("tool", "request_check", json.dumps({**TALK, "stakes": "Her freedom.", "grave": True}))
    assert code == 0 and "Engine check" not in out
    said = " ".join(out.split())
    assert "Preview: If this fails, it can't be undone. Presence " in said
    assert "At stake: Her freedom. Nothing has been rolled yet." in said
    game("screen", str(tmp_path / "screen.json"))
    screen = json.loads((tmp_path / "screen.json").read_text(encoding="utf-8"))
    assert screen["preview"]["text"].startswith("If this fails, it can't be undone.")
    assert screen["preview"]["stakes"] == "Her freedom"
    code, out = game("go")
    rolled = json.loads(re.search(r"Engine check: (.*)", out)[1])  # type: ignore[index]
    assert rolled["grave"] is True


def test_nar08_a_grave_approach_asks_even_when_its_modifier_was_shown(game: Game) -> None:
    offered(game)
    code, out = game("begin", "--option", "3")
    assert code == 0 and "Engine check" not in out and "Preview: If this fails" in out


def test_nar08_a_cast_says_what_is_at_stake() -> None:
    state, _ = sworn_state()
    fields = Cast.model_fields
    assert {"stakes", "grave", "added", "plan"} <= set(fields) and "without_plan" not in fields
    assert offers.asks_first({"purpose": "mend", "difficulty": "routine", "grave": True})
    assert offers.free(state) == []
    assert offers.stakes({"stakes": " her freedom. "}) == "her freedom"
