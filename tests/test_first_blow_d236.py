"""MF11.S5d (D-236, ENG-04, NAR-06): a first blow the player types lands in the turn they type it, and a dare
can start a fight. Until now a fight began only after the prose, so the blow had to be chosen again."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.narrator.loop import REFEREE_PROMPT, TurnOutcome, take_turn, turn_tools
from pantheon.narrator.notices import CHECK_MARKER
from tests.engine.test_tools import sworn
from tests.narrator.test_loop import NONE, PROSE, RULES, WORLD, sworn_state, tools
from tests.test_session import FIGHT_SUGGEST, SUGGEST, Game
from tests.test_session_tricks import MOVE
from tests.test_session_tricks import TOLD as SCENE

HIT = "I hit the hound first, as hard as I can"
HOUND = {"name": "Ash Hound", "tier": 0, "threat": "standard", "creature": "hound"}
START = {"foes": [HOUND], "reason": "Wren strikes first"}
BLOW = {"move": "attack", "stat": "vigor", "target": "f1"}
CHECK = {"stat": "presence", "difficulty": "routine", "challenge_tier": 1, "stakes": "the dare"}
TOLD = LLMReply(text=PROSE)


def calls(*named: tuple[str, dict[str, Any]]) -> LLMReply:
    return tools(*(ToolCall(f"c{n}", name, args) for n, (name, args) in enumerate(named)))


def loop(*script: LLMReply, said: str = HIT, **more: Any) -> tuple[TurnOutcome, MockClient]:
    state, rng = sworn_state()
    client = MockClient(script)
    return take_turn(client, WORLD, RULES, state, rng, [], said, 1, **more), client


def types(outcome: TurnOutcome) -> list[str]:
    return [t for t, _ in outcome.events]


# The model over the API.


def test_d236_a_typed_first_blow_lands_in_the_same_turn() -> None:
    menu = calls(("suggest_actions", json.loads(FIGHT_SUGGEST)))
    outcome, client = loop(calls(("start_fight", START)), calls(("fight_move", BLOW)), TOLD, menu)
    found = types(outcome)
    assert found.index("fight_started") < found.index("check_resolved")
    asked, prose = (str(c["messages"][-1]["content"]) for c in client.calls[1:3])
    assert "The fight is on: f1 Ash Hound" in asked and "call fight_move for exactly that now" in asked
    assert "The engine has decided" in prose and "The fight is on" not in prose
    assert outcome.narration == PROSE


def test_d236_a_dare_starts_the_fight_and_chooses_no_blow() -> None:
    outcome, client = loop(calls(("start_fight", START)), NONE, TOLD, said="I dare the hound to come on")
    assert "fight_started" in types(outcome) and "check_resolved" not in types(outcome)
    prose = str(client.calls[2]["messages"][-1]["content"])
    assert "Nobody has been struck yet" in prose and f"write no {CHECK_MARKER}" in prose
    assert "never a Presence check" in REFEREE_PROMPT


@pytest.mark.parametrize("locks", [None, {}])
def test_d236_a_check_beside_a_fight_that_begins_is_not_rolled(locks: dict[str, Any] | None) -> None:
    both = calls(("request_check", CHECK), ("start_fight", START))
    if locks is None:
        both = calls(("start_fight", START), ("request_check", CHECK))
    outcome, _ = loop(both, calls(("fight_move", BLOW)), TOLD, locks=locks)
    rolled = [p["stat"] for t, p in outcome.events if t == "check_resolved"]
    assert rolled == ["vigor"]


def test_d236_a_first_move_that_waits_brings_its_fight_back_on_the_go() -> None:
    """A trick shows its card first: the fight that began before it is begun again with the player's yes."""
    script = [calls(("start_fight", START)), calls(("fight_move", MOVE))]
    waits, _ = loop(*script, locks={}, told=[SCENE])
    assert waits.preview is not None and waits.events == []
    assert waits.first == [("start_fight", START)] and waits.state.fight is not None
    more = {"chosen_check": waits.preview, "first": waits.first, "previewed": True, "told": [SCENE]}
    outcome, client = loop(TOLD, **more)
    found = types(outcome)
    assert found.index("fight_started") < found.index("check_resolved")
    assert "the fight is on: f1 Ash Hound" in str(client.calls[0]["messages"][-1]["content"])


def test_d236_only_a_turn_outside_a_fight_and_a_trial_can_begin_one() -> None:
    state = sworn().state
    assert "start_fight" in turn_tools(state, HIT)
    assert "start_fight" not in turn_tools(state, "[The game speaks]")
    assert "start_fight" not in turn_tools(state, HIT, rolled=True)


# The chat's own way, `pantheon session`.


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    made = Game(tmp_path, capsys)
    made.aftermath()
    return made


def test_d236_a_typed_first_blow_lands_in_the_same_turn_in_a_session(game: Game) -> None:
    out = game("begin", HIT)[1]
    assert "session tool start_fight" in out
    code, out = game("tool", "start_fight", json.dumps(START))
    assert code == 0 and "The fight is on: f1 Ash Hound" in out and "session tool fight_move" in out
    code, out = game("tool", "fight_move", json.dumps(BLOW))
    assert code == 0 and "Engine check:" in out and "Engine fight:" in out
    over = "The fight is over." in out
    assert game.narrate("Wren swung.\n<<CHECK>>\nThe hound reeled.")[0] == 0
    assert "Rejected" not in game("tool", "suggest_actions", SUGGEST if over else FIGHT_SUGGEST)[1]
    assert game("commit")[0] == 0
    state, _ = game.state()
    assert state.checks_made >= 1 and (state.fight is None) == over


def test_d236_backing_off_keeps_a_blow_that_rolled_and_drops_a_fight_nobody_struck_in(game: Game) -> None:
    before, turn = game.state()
    game("begin", HIT)
    game("tool", "start_fight", json.dumps(START))
    assert "dropped" in game("abandon")[1]
    assert game.state() == (before, turn)
    game("begin", HIT)
    game("tool", "start_fight", json.dumps(START))
    rolled = game("tool", "fight_move", json.dumps(BLOW))[1].split("Engine check:")[1].split("\n")[0]
    out = game("abandon")[1]
    assert "The roll stands" in out and rolled in out


def test_d236_a_fight_the_scribe_step_starts_goes_with_its_prose(game: Game) -> None:
    game("begin", "I look around")
    game.narrate("A hound came up the bank, low and quiet.")
    assert "Rejected" not in game("tool", "start_fight", json.dumps(START))[1]
    assert "dropped" in game("abandon")[1]
