"""MF12.S4 (D-237): a skill that gives a second move gives it in the same turn, in the session and in the API
loop; and days in bed with a healer count as the full rest a second Trial asks for."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import trials
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.narrator import loop
from pantheon.storage.db import Database
from pantheon.ui.cli import phone
from tests.conftest import WORLD
from tests.engine.test_healers_shrines import _injured_at
from tests.test_play import NEW_GAME, narration, play
from tests.test_session import Game

assert WORLD.data is not None
DATA = WORLD.data
FOE = {"name": "Ash Hound", "tier": 1, "threat": "elite", "person": True}
SPRING = {"move": "flee", "stat": "agility", "skill": "static_coat"}  # Build Charge: no roll of its own.
STRIKE = {"move": "attack", "target": "f1", "stat": "agility"}
GUARD = {"move": "guard", "stat": "vigor"}
BOTH = "Build Charge, and then I go for its throat"
SUGGEST = [
    {"label": "Go for the throat", "fight": STRIKE},
    {"label": "Hold your guard", "fight": GUARD, "cost": "ground"},
    {"label": "Run", "fight": {"move": "flee", "stat": "agility"}},
]


def _knows_and_fights(db_path: Path) -> None:
    """Teach Build Charge and start a fight, straight into the save."""
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        state = db.load_state(tid)
        sim = Simulation(state, loop.RngStreams.from_state(db.rng_state(tid)), rules(), db.last_turn(tid) + 1)
        sim.emit("skill_gained", {"skill": "static_coat", "rank": 1, "rarity": "common"})
        done = apply_tool(sim, "start_fight", {"foes": [FOE], "reason": "it lunges"})
        assert done.accepted, done.reason
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def rules() -> loop.Rules:
    return loop.Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})


def _events(db_path: Path) -> list[str]:
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        last = db.last_turn(tid)
        return [e["type"] for e in db.events(tid) if e["turn"] == last]


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    made = Game(tmp_path, capsys)
    made.started()
    _knows_and_fights(made.db)
    return made


def _move(game: Game, args: dict[str, Any]) -> tuple[int, str]:
    code, out = game("tool", "fight_move", json.dumps(args))
    return code, out


# The session ------------------------------------------------------------------------------------------------


def test_d237_s4_both_moves_the_player_typed_come_in_one_turn(game: Game) -> None:
    game("begin", BOTH)
    code, out = _move(game, SPRING)
    assert code == 0 and '"second_move": true' in out
    assert "leaves the character one more this turn" in out and "session tool fight_move" in out
    assert "never choose for them" in out and "A fight is on, so unless" not in out
    code, out = _move(game, STRIKE)
    assert code == 0, out
    assert "The character made 2 moves this turn" in out and "Dice were rolled for move 2 only" in out
    assert "`session tool fight_move" not in out  # The foes have struck, so no third.
    code, out = _move(game, STRIKE)
    assert code == 1 and "not available now" in out
    before = game.state()[1]
    marks = "Sparks ran up Wren's arms.\n\n<<CHECK>>\n\nShe went for it.\n\n<<CHECK>>"
    assert "once for each move that rolled dice: 1 here" in game.narrate(marks)[1]
    game.narrate("Sparks ran up Wren's arms.\n\n<<CHECK>>\n\nThe hound turned.")
    game("tool", "suggest_actions", json.dumps({"actions": SUGGEST}))
    assert game("commit")[0] == 0
    state, turn = game.state()
    assert turn == before + 1 and state.fight is not None and state.fight.exchange == 2
    assert not state.fight.extra_move
    types = _events(game.db)
    assert types.count("exchange_ended") == 1 and types.count("extra_move_granted") == 1


def test_d237_s4_a_second_move_nobody_named_waits_for_the_player(game: Game) -> None:
    game("begin", "Build Charge")
    _, out = _move(game, SPRING)
    assert "write the prose and never choose for them" in out
    assert "Prose accepted" in game.narrate("Sparks ran up Wren's arms.")[1]  # No dice, so no dice line.
    game("tool", "suggest_actions", json.dumps({"actions": SUGGEST}))
    assert game("commit")[0] == 0
    state, _ = game.state()
    assert state.fight is not None and state.fight.extra_move and state.fight.exchange == 1
    assert "exchange_ended" not in _events(game.db)
    game("begin", "Now its throat")  # It is the next turn's first move, and the only one.
    code, out = _move(game, STRIKE)
    assert code == 0 and "2 moves" not in out and "one more this turn" not in out
    assert _move(game, STRIKE)[0] == 1


def test_d237_s4_a_picked_first_move_leaves_the_second_open_too(game: Game) -> None:
    game("begin", "I look at it")
    game.narrate("The hound circled.")
    picks = [{"label": "Build Charge, then its throat", "fight": SPRING}, *SUGGEST[1:]]
    code, out = game("tool", "suggest_actions", json.dumps({"actions": picks}))
    assert code == 0, out
    assert game("commit")[0] == 0
    code, out = game("begin", "--option", "1")
    assert code == 0 and "leaves the character one more this turn" in out
    assert _move(game, STRIKE)[0] == 0


def test_d237_s4_a_new_weave_as_the_second_move_waits_for_the_next_turn(game: Game) -> None:
    game("begin", BOTH)
    _move(game, SPRING)
    _, out = _move(game, {**STRIKE, "skill": "static_coat", "weave": ["storm_surge"]})
    assert "let it be the player's next move" in out


def test_d237_s4_a_move_with_no_roll_is_the_whole_turn(game: Game) -> None:
    """Drinking a tonic rolls nothing, and still no second move follows it."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        given = {"item": "healing_tonic", "quantity": 2, "reason": "found"}
        hurt = {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"}
        events = [("item_changed", given), ("effect_applied", hurt)]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    game("begin", "I drink a tonic")
    code, out = _move(game, {"move": "item", "item": "healing_tonic", "stat": "vigor"})
    assert code == 0 and '"fight_over"' in out, out
    code, out = _move(game, STRIKE)
    assert code == 1 and "not available now" in out


# The API loop -----------------------------------------------------------------------------------------------


def _reply(*calls: dict[str, Any]) -> LLMReply:
    return LLMReply(tool_calls=tuple(ToolCall(f"m{n}", "fight_move", c) for n, c in enumerate(calls)))


def _told() -> list[LLMReply | None]:
    return [narration()[1], LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": SUGGEST}),))]


@pytest.mark.parametrize(
    ("replies", "ended"),
    [
        ([_reply(SPRING), _reply(STRIKE)], 1),
        ([_reply(SPRING, STRIKE)], 1),  # Both in one reply.
        ([_reply(SPRING, STRIKE, STRIKE)], 1),  # A third is refused.
        ([_reply(SPRING), LLMReply(text="NONE")], 0),
        ([_reply(STRIKE, STRIKE)], 1),  # With no skill that gives one, no second.
    ],
)
def test_d237_s4_the_api_loop_plays_a_second_move_in_the_same_turn(
    tmp_path: Path, replies: list[LLMReply | None], ended: int
) -> None:
    from tests.test_play import talk

    play(tmp_path, [*NEW_GAME, "1", "1", "1", "1", "", "/quit"], talk())
    _knows_and_fights(tmp_path / "game.db")
    _, state, _ = play(tmp_path, [BOTH, "/quit"], [*replies, *_told()])
    types = _events(tmp_path / "game.db")
    assert types.count("exchange_ended") == ended and state.fight is not None
    assert state.fight.extra_move is (ended == 0)
    assert "suggest" in " ".join(types)


# What both share --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rolled", "said"),
    [
        ([], ""),
        ([True], ""),
        ([False], "No dice were rolled for that move, so write no <<CHECK>>."),
        ([False, True], "Dice were rolled for move 2 only, so write <<CHECK>> once, for that move."),
        ([True, True], "Dice were rolled for each, so write <<CHECK>> 2 times, once for each roll."),
        ([False, False], "No dice were rolled, so write <<CHECK>> nowhere."),
        ([True, False, True], "Dice were rolled for move 1 and move 3 only, so write <<CHECK>> 2 times"),
    ],
)
def test_d237_s4_the_narrator_is_told_which_moves_rolled(rolled: list[bool], said: str) -> None:
    told = loop.moves_note(rolled)
    assert said in told and bool(told) is bool(said)


def test_d237_s4_no_result_card_for_a_fight_move_that_leaves_a_second() -> None:
    """The move list showed its odds already, as for any other fight move."""
    check = {
        "check_id": "c1",
        "difficulty": "hard",
        "stat": "agility",
        "chance": 50,
        "roll": 90,
        "outcome": "failure",
    }
    check |= {"modifier": 6, "needed": 17}
    events: list[tuple[str, dict[str, Any]]] = [("check_resolved", check), ("extra_move_granted", {})]
    assert phone.roll_moment(events, True) is None
    second = {**check, "check_id": "c2"}
    assert phone.roll_moment([*events, ("check_resolved", second), ("exchange_ended", {})], True) is None
    assert phone.roll_moment([("check_resolved", check)], False) is not None


# Days in bed ------------------------------------------------------------------------------------------------


def _lost_a_trial() -> Simulation:
    sim = _injured_at("greywater_shrine")
    sim.emit("trial_resolved", {"result": "breaking"})
    sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    sim.state.mana_spent, sim.state.cooldowns = 3, {"cleave": 2}
    return sim


def _asks_for_rest(state: GameState) -> bool:
    try:
        trials.check_trial(state, DATA)
    except Rejected as exc:
        return "must recover" in str(exc)
    return False


def test_d237_s4_days_in_bed_with_a_healer_are_the_rest_a_second_trial_asks_for() -> None:
    sim = _lost_a_trial()
    assert _asks_for_rest(sim.state)
    day = sim.state.day
    done = apply_tool(sim, "cure_injury", {"healer": "shrine_priest", "reason": "three days in bed"})
    assert done.accepted, done.reason
    state = sim.state
    assert not _asks_for_rest(state) and state.day == day + 3
    assert (state.wounds, state.mana_spent, state.cooldowns) == (0, 0, {})
    assert state.injuries == [] and set(state.stats) == set(STATS)
    again = apply_tool(sim, "advance_time", {"span": "rest", "reason": "x"})
    assert not again.accepted and "already rested" in str(again.reason)


def test_d237_s4_a_cure_after_a_rest_in_the_same_turn_still_goes_ahead() -> None:
    sim = _lost_a_trial()
    assert apply_tool(sim, "advance_time", {"span": "rest", "reason": "x"}).accepted
    day = sim.state.day
    assert apply_tool(sim, "cure_injury", {"healer": "shrine_priest", "reason": "x"}).accepted
    assert sim.state.injuries == [] and sim.state.day == day + 3 and not _asks_for_rest(sim.state)
