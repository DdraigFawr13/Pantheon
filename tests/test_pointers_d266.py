"""MF20.S6 (D-266 (7), (8)): the Ledger points once at something carried that would help, and somebody in town
speaks of the teachers."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import lessons, pointers
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.narrator.assemble import due_lines
from pantheon.narrator.loop import take_turn
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_lessons_d214 import WORLD, begun
from tests.narrator.test_loop import NONE, PROSE, RULES, sworn_state
from tests.narrator.test_loop import WORLD as NARRATED
from tests.test_level_page_d256 import happens
from tests.test_rules_cards import DATA
from tests.test_session import SUGGEST, Game

ROLL = {"category": "persuasion", "automatic": False}
TALK = "The baker asked about the road, and the rain came on."
TAUGHT = "“There's a woman by the mill who teaches that sort of thing,” said the baker."


def later(sim: Simulation, turn: int | None = None) -> Simulation:
    """The next turn, from the state this one left."""
    return Simulation(sim.state, sim.rng, sim.rules, turn or sim.turn + 1)


def heard() -> Simulation:
    """A character in Cinder Ford who knows of the teachers, so that only what they carry is left to say."""
    sim = begun()
    sim.state.pointed.append(pointers.TEACHERS)
    return later(sim, 5)


def give(sim: Simulation, item: str, n: int = 1) -> Simulation:
    sim.emit("item_changed", {"item": item, "quantity": n, "reason": "a friend"})
    return later(sim)


def rolled(sim: Simulation, **changes: Any) -> None:
    """A roll as the Ledger's readers find it, without the parts that no pointer reads."""
    sim.events.append(("check_resolved", {**ROLL, **changes}))


def told(sim: Simulation, scene: str = TALK) -> list[str]:
    """What the turn's end adds to the Ledger."""
    before = len(sim.events)
    pointers.settle(sim, scene)
    return ledger_lines(sim.events[before:], DATA)


# What is carried --------------------------------------------------------------------------------------------


def test_d266_a_charm_is_named_after_the_first_roll_it_would_have_helped() -> None:
    sim = give(heard(), "silver_ring")
    assert told(sim) == []  # No roll, so nothing it would have helped.
    rolled(sim)
    [line] = told(sim)
    assert "your Silver ring would have given +1 to this turn's roll" in line
    assert "bargain, lie and get people to agree" in line and "Character tab" in line
    sim = later(sim)
    rolled(sim)
    assert told(sim) == []  # Once.


@pytest.mark.parametrize("changes", [{"category": "stealth"}, {"category": None}, {"automatic": True}])
def test_d266_no_word_of_a_charm_that_would_have_changed_nothing(changes: dict[str, Any]) -> None:
    sim = give(heard(), "silver_ring")
    rolled(sim, **changes)
    assert told(sim) == []


def test_d266_a_charm_in_use_is_not_pointed_at_and_another_one_is_named_beside_it() -> None:
    sim = give(give(heard(), "silver_ring"), "rifters_cloak")
    sim.emit("item_equipped", {"slot": "charm", "item": "silver_ring"})
    sim = give(sim, "fine_silver_ring")  # It would have added nothing to the one in use.
    rolled(sim)
    assert told(sim) == []
    rolled(sim, category="stealth")
    [line] = told(sim)
    assert "your Rifter's cloak" in line and "in place of your Silver ring" in line


def test_d266_a_charm_says_what_it_is_for_when_it_comes_and_waits_a_turn_for_more() -> None:
    sim = heard()
    sim.emit("item_changed", {"item": "silver_ring", "quantity": 1, "reason": "a friend"})
    rolled(sim)
    assert told(sim) == []
    [line] = ledger_lines(sim.events[:1], DATA)
    assert line.startswith("+1 silver ring (a friend). While you wear it, it helps you bargain")
    sold = [("item_changed", {"item": "silver_ring", "quantity": -1, "reason": "sold"})]
    assert ledger_lines(sold, DATA) == ["-1 silver ring (sold)"]


def test_d266_better_gear_left_in_the_pack_is_named_once_beside_what_is_in_use() -> None:
    sim = heard()
    sim.emit("item_changed", {"item": "sword", "quantity": 1, "reason": "a friend"})
    assert told(sim) == []  # Its own line said it this turn.
    sim = later(sim)
    [line] = told(sim)
    assert "Better gear in your pack:" in line and "Sword. It gives your attacks +2 to hit" in line
    assert "Your Dagger gives your attacks +1 to hit" in line
    assert told(later(sim)) == []


def test_d266_gear_that_is_worse_or_would_cost_something_is_never_named() -> None:
    sim = give(heard(), "sword")
    sim.emit("item_equipped", {"slot": "weapon", "item": "sword"})
    assert told(later(sim)) == []  # The dagger in the pack does less.
    sim = give(later(sim), "chain_shirt")
    sim.state.skills["x_fistsworn_iron_body"] = 1  # Works only without armour.
    assert told(sim) == []
    del sim.state.skills["x_fistsworn_iron_body"]
    assert "Chain shirt" in told(sim)[0]


def test_d266_one_thing_a_turn_and_none_in_danger() -> None:
    sim = give(give(heard(), "sword"), "chain_shirt")
    sim.state.pressed = 1
    assert told(sim) == []
    sim.state.pressed = 0
    assert ["Sword" in line for line in told(sim)] == [True]
    assert "Chain shirt" in told(later(sim))[0]


def crafter(salvage: int, purse: int) -> Simulation:
    sim = give(heard(), "rare_part")
    sim.state.profession, sim.state.profession_level = "enchanter", 1
    sim.state.coin, sim.state.coin_cp = divmod(purse, 100)
    return give(sim, "salvage", salvage) if salvage else sim


def test_d266_a_rare_part_is_named_once_when_it_can_be_used_here() -> None:
    [line] = told(crafter(3, 0))
    assert "Your rare part can be used now." in line and "improve your Dagger (damage 5 to 10)" in line
    assert "It takes 3 salvage and 8 hours." in line
    [line] = told(crafter(1, 200))
    assert "3 salvage (you can buy the 2 you lack in this town, for 2 silver)" in line


def test_d266_a_rare_part_waits_until_it_can_be_used() -> None:
    assert told(crafter(1, 199)) == []  # Too little coin for the rest.
    away = crafter(1, 200)
    away.state.place = "sunken_stair"  # No town, so nobody sells it.
    assert told(away) == []
    away.state.profession = "cook"
    away.state.inventory["salvage"] = 9
    assert told(away) == []  # A trade that improves nothing.


# The teachers -----------------------------------------------------------------------------------------------


def asks(state: GameState, turn: int = 3) -> list[str]:
    return pointers.lines(state, DATA, turn)


def test_d266_the_narrator_is_asked_until_somebody_has_said_it() -> None:
    sim = later(begun(), 3)
    [line] = asks(sim.state)
    assert "somebody from the town" in line and "teach magic for a little coin" in line
    assert asks(sim.state, 1) == []  # Never in the opening.
    [said] = told(sim, TAUGHT)
    count = sum(len(row) for row in lessons.taught(sim.state, DATA).values())
    assert f"can teach you {count} skills of your affinities, for 3 sp to 1 lsp each" in said
    assert "Lessons in town" in said and asks(sim.state) == []
    assert told(later(sim), TAUGHT) == []


def test_d266_after_three_scenes_without_it_the_ledger_says_it_alone() -> None:
    sim = begun()
    said = []
    for turn in (1, 2, 3, 4):
        sim = later(sim, turn)
        said.append(len(told(sim)))
    assert said == [0, 0, 0, 1]  # The opening does not count.


def test_d266_on_the_way_the_narrator_is_asked_for_the_scene_that_arrives() -> None:
    sim = later(begun(), 3)
    sim.state.place = "sunken_stair"
    [line] = asks(sim.state)
    assert "If this scene comes to one of these towns" in line and "Cinder Ford" in line
    assert told(sim, TAUGHT) == [] and not sim.state.teachers_unsaid  # Nobody teaches here.
    sim.state.place = "cinder_ford"
    assert len(told(sim, TAUGHT)) == 1


def test_d266_who_had_a_lesson_or_can_take_none_hears_nothing() -> None:
    sim = later(begun(), 3)
    skill = next(s for row in lessons.taught(sim.state, DATA).values() for s in row)
    lessons.learn(sim, skill.id)
    assert asks(sim.state) == [] and told(sim, TAUGHT) == []
    state = begun().state
    state.ruleset = "classes"
    assert asks(state) == []


def test_d266_what_was_pointed_at_replays_and_an_older_save_has_none() -> None:
    sim = later(begun(), 3)
    start = sim.state.model_copy(deep=True)
    told(sim)
    told(later(sim), TAUGHT)
    sim.emit("pointed_out", {"kind": "gear", "item": "sword"})
    assert start.teachers_unsaid == 0 and start.pointed == []
    after = replay([("teachers_unsaid", {"scenes": 1}), *[("pointed_out", {"item": "teachers"})]], start)
    assert after.teachers_unsaid == 1 and after.pointed == ["teachers"]


# In play ----------------------------------------------------------------------------------------------------


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_d266_a_saved_turn_shows_the_line_on_the_page(game: Game) -> None:
    game.started()
    happens(game, lambda sim: sim.emit("item_changed", {"item": "sword", "quantity": 1, "reason": "a gift"}))
    scenes = {True: "The man with the basket broke into a run.", False: "He sat down on a step."}
    for shown, scene in scenes.items():
        assert game("begin", "I look down the lane.")[0] == 0
        assert game.narrate(scene)[0] == 0
        code, out = game("tool", "suggest_actions", SUGGEST)
        assert code == 0, out
        code, out = game("commit")
        assert code == 0 and ("Better gear in your pack" in out) == shown, out
    assert game.state()[0].pointed == ["sword"]


def test_d266_the_brief_carries_the_ask() -> None:
    sim = later(begun(), 3)
    assert set(asks(sim.state)) <= set(due_lines(sim.state, WORLD, 3))
    sim.state.pointed.append(pointers.TEACHERS)
    assert not any("have teachers" in line for line in due_lines(sim.state, WORLD, 3))


def test_d266_the_api_loop_points_too() -> None:
    state, rng = sworn_state()
    state.inventory["sword"] = 1
    client = MockClient([NONE, LLMReply(text=PROSE)])
    done = take_turn(client, NARRATED, RULES, state, rng, [], "I look down the lane.", 3)
    assert [p["item"] for t, p in done.events if t == "pointed_out"] == ["sword"]
