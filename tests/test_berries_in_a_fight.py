"""D-228: Healing Berries can be eaten in a fight on top of the move, one a turn, as they say."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.timeline import Simulation
from pantheon.narrator.loop import ON_TOP_PROMPT, referee_prompt, take_turn, turn_tools
from tests.conftest import WORLD as LOOP_WORLD
from tests.engine.test_adapted_s2 import TOUGH, grown
from tests.engine.test_magic import fight
from tests.engine.test_own import CANON, facing
from tests.narrator.test_loop import NONE, PROSE, SUGGEST, LLMReply, MockClient, call, tools
from tests.test_session import _affinity_fight, main

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

BERRY = {
    "skill": "healing_berries",
    "purpose": "use",
    "target": "self",
    "stat": "presence",
    "challenge_tier": 1,
}
GUARD = {"move": "guard", "stat": "vigor"}


def hurt() -> Simulation:
    sim = fight(grown(), "strike", foes=(TOUGH,))
    sim.emit(
        "effect_applied", {"kind": "damage", "amount": sim.state.max_hp // 2, "source": "x", "reason": "x"}
    )
    return sim


def test_only_someone_with_such_a_skill_is_offered_cast_in_a_fight() -> None:
    state = hurt().state
    assert turn_tools(state, "x") == ("fight_move", "cast") and turn_tools(state, "x", rolled=True) == ()
    assert "healing_berries, call cast for it first" in referee_prompt(state, "x")
    plain = facing("y_fire_rune").state
    assert turn_tools(plain, "x") == ("fight_move",) and ON_TOP_PROMPT[:15] not in referee_prompt(plain, "x")


def test_a_berry_and_the_move_go_in_one_turn_of_session_play(tmp_path: Path, capsys: Any) -> None:
    held = (
        ("skill_gained", {"skill": "healing_berries", "rank": 1, "rarity": "common"}),
        ("skill_noted", {"skill": "healing_berries", "set": {"berries": 3}, "tag": "x"}),
    )
    wound = ("effect_applied", {"kind": "damage", "amount": 20, "source": "x", "reason": "x"})
    base, db_path = _affinity_fight(tmp_path, *held, during=(wound,))
    assert main([*base, "begin", "I eat a berry and keep my guard up"]) == 0
    capsys.readouterr()
    assert main([*base, "tool", "cast", json.dumps(BERRY)]) == 0
    out = capsys.readouterr().out
    assert "eats a berry and gets back" in out and "Preview:" not in out
    main([*base, "tool", "cast", json.dumps(BERRY)])
    assert "one berry has been eaten this turn" in capsys.readouterr().out
    assert main([*base, "tool", "fight_move", json.dumps(GUARD)]) == 0
    turn = json.loads(db_path.with_name("g.turn.json").read_text(encoding="utf-8"))
    assert [c["name"] for c in turn["calls"]] == ["cast", "fight_move"]


def loop(*replies: LLMReply) -> tuple[list[str], str]:
    sim = hurt()
    client = MockClient([*replies, LLMReply(text=PROSE), SUGGEST])
    done = take_turn(
        client, LOOP_WORLD, CANON, sim.state, sim.rng.state(), [], "I eat, then guard.", 1, locks={}
    )
    return [kind for kind, _ in done.events], str(client.calls[len(replies)]["messages"][-1]["content"])


def test_the_api_loop_still_asks_for_the_move_after_a_berry() -> None:
    berry, guard = call("cast", **BERRY), call("fight_move", **GUARD)
    for replies in ([tools(berry, guard)], [tools(berry), tools(guard)]):
        kinds, told = loop(*replies)
        assert "skill_spent" in kinds and "exchange_ended" in kinds and "eats a berry" in told
    kinds, told = loop(tools(berry), NONE)
    assert "exchange_ended" not in kinds and "eats a berry" in told
