"""MF13.S4 (D-240, D-259): a move worse than its offer asks before the roll, and the narrator is told
never to call a fight skill ready unless it is held, and never to add a change to a spell unasked."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import offers, preview
from pantheon.engine.state import Action, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_preview, tool_definitions
from pantheon.llm.client import LLMReply
from pantheon.narrator.assemble import offers_line
from pantheon.narrator.loop import take_turn
from tests.conftest import WORLD
from tests.narrator.test_loop import PROSE, SUGGEST, MockClient, call, tools
from tests.test_eval_play import ROOT
from tests.test_rolls_keep_their_word import DATA, RULES, fresh
from tests.test_rolls_keep_their_word import game as game  # A fixture.
from tests.test_session import Game

# As on turns 113 and 114 of the ordinary fighter: offered at one Tier, rolled in other words at the next.
TRACK = {"stat": "intellect", "difficulty": "routine", "challenge_tier": 1, "stakes": "he slips off"}
CLIMB = {**TRACK, "stat": "agility", "stakes": "a fall"}
CHASE = {**CLIMB, "challenge_tier": 2}
FOLLOW = {**CHASE, "idea": "Track Pinnock into the reeds"}  # The narrator says which idea it is (D-242).
WAYS: list[dict[str, Any]] = [
    {"label": "Track Pinnock into the reeds", "check": TRACK},
    {"label": "Ask the old woman what she saw"},
    {"label": "Turn back to the landing", "cost": "he gets away"},
]
CLOSING = "He could track him <<ODDS 1>>, ask <<ODDS 2>>, or turn back <<ODDS 3>>."
SAID = "I go straight at the cough"


def weighed(*ways: dict[str, Any]) -> Simulation:
    """A scene that has just printed the odds of these approaches."""
    _, sim = fresh()
    sim.state.stats |= {"agility": 55, "intellect": 75}  # Good at both, and better at the second.
    sim.emit("actions_suggested", {"actions": [Action(**w).model_dump() for w in ways]})
    sim.emit("odds_shown", preview.shown_event(sim.state, DATA, [*range(1, len(ways) + 1)]))
    return sim


def odds(state: GameState, check: dict[str, Any]) -> int:
    return check_preview(state, DATA, check).percent


def asked(sim: Simulation, check: dict[str, Any], said: str = SAID) -> dict[str, Any] | None:
    return preview.ask_first(sim.state, DATA, check, said)


# The rule --------------------------------------------------------------------------------------------------


def test_nar08_a_move_at_a_lower_modifier_than_the_scene_showed_asks_first() -> None:
    sim = weighed(*WAYS)
    seen = odds(sim.state, TRACK)
    assert sim.state.odds_seen == {1: seen} and odds(sim.state, CHASE) < seen
    card = asked(sim, FOLLOW)
    assert card is not None
    told = "Your modifier was +8 when the scene offered this. It is +6 now (no Intellect 75 +4)."
    assert told in preview.preview_text(sim.state, DATA, card)
    assert asked(sim, TRACK) is None  # The same terms roll at once, as before.


def test_nar08_of_several_approaches_the_one_the_move_is_counts() -> None:
    hard = {**CLIMB, "difficulty": "hard"}
    sim = weighed({"label": "Climb", "check": CLIMB}, {"label": "Jump", "check": hard}, WAYS[0])
    low, between = odds(sim.state, hard), odds(sim.state, CHASE)
    assert low == between  # So only the name of the approach can tell which one it is.
    assert asked(sim, CHASE, "Climb, with the rope") is not None
    assert asked(sim, CHASE, "Jump") is None and asked(sim, CHASE, "Up I go") is None


def test_nar08_nothing_seen_or_a_fight_leaves_a_routine_check_alone() -> None:
    assert asked(weighed(*WAYS[1:]), CHASE) is None
    old = weighed(*WAYS)
    old.emit("odds_shown", {"actions": [1, 2, 3]})  # As a save from before this rule recorded it.
    assert old.state.odds_shown == [1, 2, 3] and asked(old, FOLLOW) is None


def test_nar08_a_check_that_cannot_work_is_said_before_it_is_tried() -> None:
    sim = weighed(*WAYS)
    hopeless = {**CLIMB, "challenge_tier": 8, "approach": "force"}
    card = asked(sim, hopeless, "Track Pinnock into the reeds, by force")
    assert odds(sim.state, hopeless) == 0 and card is not None


def test_nar08_the_odds_seen_are_saved_and_go_with_the_next_scene() -> None:
    sim = weighed(*WAYS)
    events = [*sim.events]
    state, _ = fresh()
    assert replay(events).odds_seen == sim.state.odds_seen != {}
    assert GameState.model_validate_json(sim.state.model_dump_json()).odds_seen == sim.state.odds_seen
    sim.emit("actions_suggested", {"actions": []})
    assert sim.state.odds_seen == {} == state.odds_seen


# Both ways of play -----------------------------------------------------------------------------------------


def scene(game: Game) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate(CLOSING)
    assert game("tool", "suggest_actions", json.dumps({"actions": WAYS}))[0] == 0
    code, out = game("commit")
    assert code == 0, out


def test_nar08_the_session_shows_the_card_and_rolls_on_go(game: Game, tmp_path: Path) -> None:
    scene(game)
    _, out = game("begin", SAID)
    told = "Track Pinnock into the reeds (intellect, routine, Tier 1). If the player's move is one"
    assert told in " ".join(out.split())
    code, out = game("tool", "request_check", json.dumps(FOLLOW))
    assert code == 0 and "Engine check" not in out
    words = "What you added makes this something else than the scene offered."
    assert words in " ".join(out.split())
    assert game("screen", str(tmp_path / "screen.json"))[0] == 0
    page = json.loads((tmp_path / "screen.json").read_text("utf-8"))
    assert words in page["preview"]["text"] and page["preview"]["sum"].startswith("Agility ")
    assert sum(n for _, n in page["preview"]["parts"]) == int(page["preview"]["sum"].split()[1])
    code, out = game("go")
    assert code == 0 and "Engine check" in out


def test_nar08_the_session_rolls_what_was_offered_at_once(game: Game) -> None:
    scene(game)
    game("begin", WAYS[0]["label"])
    code, out = game("tool", "request_check", json.dumps(TRACK))
    assert code == 0 and "Engine check" in out and "Preview" not in out


@pytest.mark.parametrize("fell", [False, True])
def test_nar08_a_picked_approach_waits_only_if_its_modifier_fell_since(
    game: Game, monkeypatch: pytest.MonkeyPatch, fell: bool
) -> None:
    scene(game)
    if fell:  # Whatever changed between the turns, the page still shows the old number.
        real = preview.parts
        monkeypatch.setattr(preview, "parts", lambda *a: [*real(*a), ("Injured arm", -15)])
        cut = preview.modifier

        def worse(*a: Any) -> preview.Modifier:
            mine = cut(*a)
            return replace(mine, total=sum(n for _, n in mine.parts))

        monkeypatch.setattr(preview, "modifier", worse)
    code, out = game("begin", "--option", "1")
    assert code == 0 and ("Your modifier was" in out) is fell and ("Engine check" in out) is not fell


def test_nar08_the_api_loop_stops_for_it_and_rolls_on_a_yes() -> None:
    sim = weighed(*WAYS)

    client = MockClient([tools(call("request_check", **FOLLOW))])
    done = take_turn(client, WORLD, RULES, sim.state, sim.rng.state(), [], SAID, 3, locks={})
    assert done.preview is not None and done.events == []
    assert done.preview[offers.SEEN].startswith("Your modifier was +8")
    client = MockClient([LLMReply(text=PROSE), SUGGEST])
    more: dict[str, Any] = {"locks": {}, "chosen_check": done.preview, "previewed": True}
    done = take_turn(client, WORLD, RULES, sim.state, sim.rng.state(), [], SAID, 3, **more)
    assert done.preview is None and [p["chance"] for k, p in done.events if k == "check_resolved"]


# What the narrator is told ---------------------------------------------------------------------------------


def test_nar08_the_brief_lists_the_odds_and_no_fight_or_command_does() -> None:
    sim = weighed(*WAYS)
    both = offers_line(sim.state, SAID)
    assert "Offered last scene with no roll: Ask the old woman" in both and "Tier 1)" in both
    assert offers_line(sim.state, "[Narrate the moment.]") == ""
    assert "as a roll" in both and "%" not in both
    assert "as a roll" not in offers_line(sim.state, WAYS[1]["label"])


TEXTS = {
    "prompt": (ROOT / "prompts" / "narrator.md").read_text(encoding="utf-8"),
    "play skill": (ROOT / ".claude" / "skills" / "play" / "SKILL.md").read_text(encoding="utf-8"),
}


@pytest.mark.parametrize("text", TEXTS.values(), ids=TEXTS.keys())
def test_nar04_the_three_habits_are_in_both_texts(text: str) -> None:
    assert "A fight skill is never ready, gathered or waiting before its move" in text
    assert "only a spell on `held_spell` waits" in text
    assert "only when they name the change, ask for just what it does, or pick a choice that has it" in text
    assert "keeps" in text and "`sign`" in text and "word for word" in text
    assert "%" not in text.split("Closing thought")[1].split("\n")[0]  # A modifier, never a chance (D-259).


@pytest.mark.parametrize("tool", ["fight_move", "cast"])
def test_nar04_the_tools_say_when_a_change_may_be_added(tool: str) -> None:
    schema = next(d["input_schema"] for d in tool_definitions(DATA) if d["name"] == tool)
    assert "only when the player named the change" in schema["properties"]["weave"]["description"]
