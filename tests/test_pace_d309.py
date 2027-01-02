"""MF21.S5 (D-309): what a run of scenes is missing, where things are, and the morning at the mill."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import pace
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, HeldTalent, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator import lengths, opening, outcomes
from pantheon.narrator.assemble import due_lines, prompt_lore_ids
from pantheon.narrator.loop import settle_turn
from tests.narrator.test_loop import ACTIONS, NONE, PROSE, RULES, SUGGEST, WORLD, run, sworn_state
from tests.test_session import SUGGEST as MENU
from tests.test_session import Game
from tests.test_tap_d252 import feed

BEAM = "Tam is still under the beam."
HATCH = "The cellar hatch is behind the bar, and its hinge is snapped."


def does(sim: Simulation, name: str, args: dict[str, Any]) -> None:
    result = apply_tool(sim, name, args)
    assert result.accepted, result.reason


def scene(state: GameState, turn: int, *calls: tuple[str, dict[str, Any]], **menu: Any) -> GameState:
    """One story turn: what was recorded, then the menu, then the end of the turn."""
    sim = Simulation(state, RngStreams.from_seed(turn), RULES, turn)
    pace.begin(sim)
    for name, args in calls:
        if name == "event":
            sim.emit(args["type"], args["payload"])
        else:
            does(sim, name, args)
    does(sim, "suggest_actions", {"actions": ACTIONS, **menu})
    settle_turn(sim, PROSE)
    return sim.state


def brief(state: GameState) -> str:
    return " ".join(pace.lines(state))


@pytest.fixture
def state() -> GameState:
    return sworn_state()[0]


# F14 and F25: dice and clock ------------------------------------------------------------------------------


def test_f14_the_brief_says_so_after_four_scenes_without_a_roll_and_a_roll_ends_it(state: GameState) -> None:
    for turn in range(2, 5):
        state = scene(state, turn)
    assert state.no_roll == 3 and "No dice" not in brief(state)
    state = scene(state, 5)
    assert "No dice for 4 scenes" in brief(state) and "No dice for 4 scenes" in " ".join(
        due_lines(state, WORLD)
    )
    climb = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "the climb"}
    state = scene(state, 6, ("request_check", climb))
    assert state.no_roll == 0 and "No dice" not in brief(state)


def test_f25_the_brief_says_so_after_three_scenes_with_the_clock_still(state: GameState) -> None:
    for turn in range(2, 5):
        state = scene(state, turn)
    assert "The clock has stood still for 3 scenes" in brief(state)
    searched = {"span": "minutes", "count": 30, "reason": "a search"}
    assert scene(state, 5, ("advance_time", searched)).no_time == 0
    sim = Simulation(state, RngStreams.from_seed(5), RULES, 5)  # Recorded after the menu, it still counts.
    does(sim, "suggest_actions", {"actions": ACTIONS})
    does(sim, "advance_time", searched)
    assert sim.state.no_time == 0


def test_f14_a_second_menu_in_one_scene_is_no_second_scene(state: GameState) -> None:
    sim = Simulation(state, RngStreams.from_seed(2), RULES, 2)
    for _ in range(2):
        does(sim, "suggest_actions", {"actions": ACTIONS, "scene_need": BEAM, "aside": True})
    assert (sim.state.no_roll, sim.state.no_time, sim.state.asides) == (1, 1, 1)


# F14: a level, a skill or a feat no scene told of ---------------------------------------------------------


def test_f14_a_level_recorded_after_the_prose_is_told_of_in_the_next_scene_once(state: GameState) -> None:
    level = {"level": state.level + 1, "gains": {"vigor": 1}}
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    sim.events.append(("level_up", level))
    pace.settle(sim)
    assert "a new level (vigor went up)" in brief(sim.state) and "Tell it early" in brief(sim.state)
    assert "Gained" not in brief(scene(sim.state, 4))


def test_f14_a_gain_of_the_players_own_step_between_two_turns_is_told_of_too(state: GameState) -> None:
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    sim.events.append(("skill_gained", {"skill": "mana_blade", "rank": 1}))
    pace.between(sim)
    assert "a new skill" in brief(sim.state)


def test_f14_a_level_from_the_first_scene_is_told_of_in_the_second(state: GameState) -> None:
    """Found by the narrator check: a game that opens on a story turn lost what its first scene gained."""
    up = ("level_up", {"level": 2, "gains": {"vigor": 2}})
    for waits, told in (
        (False, True),
        (True, False),
    ):  # Told after the fall, since the morning has no Ledger.
        sim = Simulation(
            state.model_copy(deep=True, update={"fall_waits": waits}), RngStreams.from_seed(3), RULES, 1
        )
        sim.events.append(up)
        pace.settle(sim)
        assert ("a new level" in " ".join(sim.state.gains_untold)) is told


# 2F15 and F21: what is still undone, and a scene that goes to something else ------------------------------


def test_2f15_the_count_of_asides_ends_with_any_scene_that_was_none(state: GameState) -> None:
    state = scene(state, 2, scene_need=BEAM)
    assert BEAM in brief(state) and "went to something else" not in brief(state)
    state = scene(scene(state, 3, aside=True), 4, aside=True)
    assert "The last 2 scenes went to something else" in brief(state)
    state = scene(state, 5)
    assert state.asides == 0 and BEAM in brief(state)
    assert scene(state, 6, scene_need="").scene_need == ""


def test_f21_an_aside_needs_no_action_that_leads_back(state: GameState) -> None:
    state = scene(scene(state, 2, scene_need=BEAM), 3, aside=True)
    assert state.asides == 1 and "never pull them back" in brief(state)


def test_f21_an_aside_from_nothing_is_none(state: GameState) -> None:
    assert scene(state, 2, aside=True).asides == 0


# Where things are (the comparison of 2027-01-01) ----------------------------------------------------------


def test_where_things_are_stays_in_the_brief_long_after_the_scene_that_showed_it(state: GameState) -> None:
    state = scene(state, 2, place=[HATCH])
    for turn in range(3, 9):
        state = scene(state, turn, place=["A lamp hangs by the arch"] if turn == 5 else [])
    assert f"Where things are here, as told so far: {HATCH} A lamp hangs by the arch." in brief(state)
    assert HATCH in " ".join(due_lines(state, WORLD))


def test_where_things_are_keeps_the_newest_eight_and_each_once(state: GameState) -> None:
    for turn in range(2, 12):
        state = scene(state, turn, place=[f"Door {'x' * turn} is shut.", HATCH])
    assert len(state.placed) == pace.MOST_PLACED and state.placed.count(HATCH) <= 1


@pytest.mark.parametrize("type_", sorted(pace._MOVED))
def test_leaving_a_place_clears_what_was_undone_and_where_things_were(type_: str) -> None:
    sim = Simulation(sworn_state()[0], RngStreams.from_seed(2), RULES, 2)
    sim.state.placed, sim.state.scene_need = [HATCH], BEAM
    sim.events.append((type_, {}))
    assert pace.menu(sim, None, False, ["A well stands in the yard."]) == {
        "scene_need": "",
        "placed": ["A well stands in the yard."],
        "no_roll": 1,
        "no_time": 1,
    }


def test_every_way_to_leave_a_place_is_a_real_event() -> None:
    engine = "".join(p.read_text("utf-8") for p in Path(pace.__file__).parent.glob("*.py"))
    assert all(f'emit("{type_}"' in "".join(engine.split()) for type_ in pace._MOVED)


def test_a_small_thing_comes_back_in_every_fourth_scene_once_it_is_old(state: GameState) -> None:
    gift = "Osk lent Wren his left glove."
    seen = []
    for turn in range(2, 13):
        state = scene(state, turn, now="They wait", small=gift if turn == 2 else "")
        seen += [turn] if gift in brief(state) else []
    assert seen == [7, 11]
    for turn in range(13, 21):
        state = scene(state, turn, small=f"Small thing {'x' * turn}.")
    assert len(state.small) == 6 and gift not in [s.what for s in state.small]


def test_a_menu_from_an_older_save_changes_nothing_else(state: GameState) -> None:
    before = state.model_dump(exclude={"suggested"})
    apply_event(state, "actions_suggested", {"actions": ACTIONS})
    assert state.model_dump(exclude={"suggested"}) == before


# F13 and 2F10: the morning, and the fall that waits -------------------------------------------------------


def morning(state: GameState) -> GameState:
    sim = Simulation(state, RngStreams.from_seed(1), RULES, 1)
    sim.said = opening.OPENING_INPUT
    pace.begin(sim)
    does(sim, "suggest_actions", {"actions": ACTIONS})
    settle_turn(sim, PROSE)
    return sim.state


def test_f13_the_fall_is_still_due_after_any_number_of_mornings_scenes(state: GameState) -> None:
    state = morning(state)
    for turn in range(2, 9):
        cue = opening.handoff(state, turn)
        assert "has not given way yet" in cue and "Tell the collapse" in cue
        assert ("run long" in cue) is (turn >= pace.LONG_MORNING)
        state = scene(state, turn, fall="waits")
    state = scene(state, 9, fall="told")
    assert not state.fall_waits and opening.handoff(state, 10) == ""


def test_f13_a_menu_must_say_whether_the_fall_was_told_while_it_waits(state: GameState) -> None:
    with pytest.raises(AssertionError, match="told or waits"):
        scene(morning(state), 2)


def test_f13_the_opening_lore_stays_while_the_fall_waits(state: GameState) -> None:
    state.awakened = True  # As every new character's Ledger is (D-059).
    waits = morning(state)
    during = set(prompt_lore_ids(waits))
    told = scene(waits, 4, fall="told")
    assert during - set(prompt_lore_ids(told))


def test_f13_a_game_that_opened_with_the_fall_never_hears_of_a_morning(state: GameState) -> None:
    sim = Simulation(state, RngStreams.from_seed(1), RULES, 1)
    sim.said = "[The game begins. Open with The Awakening. The Sunken Stair gives way.]"
    pace.begin(sim)
    assert not sim.state.fall_waits and opening.handoff(scene(sim.state, 2), 3) == ""


@pytest.mark.parametrize("origin", sorted(opening._WORK))
def test_2f10_the_opening_is_a_morning_with_its_feeling_first(state: GameState, origin: str) -> None:
    state.origin = origin
    words = opening.workday(state, 1)
    assert words.startswith(pace.MORNING) and words.endswith("]") and "The job, if it fits" in words
    assert words.index("what the character feels") < words.index("their old work taught them")
    assert lengths.OPENING.words in words and lengths.OPENING.words in lengths.rule(state, 1)
    assert "Nothing breaks in this scene" in words and "collapse" not in words
    assert words == opening.workday(state, 1) != opening.workday(state, 2)


# Both ways to play, and the page --------------------------------------------------------------------------


def test_eng03_the_loop_counts_a_scene_and_not_a_turn_in_the_engines_words() -> None:
    told, _ = run([NONE, type(SUGGEST)(text=PROSE), SUGGEST])
    assert (told.state.no_roll, told.state.no_time) == (1, 1)
    cut, _ = run([NONE, None])
    assert cut.is_fallback and cut.state.no_roll == 0


def test_eng03_a_session_keeps_it_through_a_save_and_never_shows_it_on_the_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    assert game("begin", "I look at the bar.")[0] == 0 and game.narrate("The bar was wet.")[0] == 0
    menu = json.dumps({**json.loads(MENU), "place": [HATCH], "scene_need": BEAM})
    assert game("tool", "suggest_actions", menu)[0] == 0 and game("commit")[0] == 0
    state, _ = game.state()
    assert state.placed == [HATCH] and state.scene_need == BEAM
    page = json.dumps(feed(game))
    assert HATCH not in page and BEAM not in page
    code, text = game("begin", "I wait.")
    assert code == 0 and HATCH in " ".join(text.split()) and HATCH not in json.dumps(feed(game))


# D-281 and D-299: what a fight's end asks of the scene ----------------------------------------------------


def ended(result: str, *events: tuple[str, dict[str, Any]]) -> str:
    sim = Simulation(sworn_state()[0], RngStreams.from_seed(2), RULES, 2)
    sim.events.extend([*events, ("fight_ended", {"result": result})])
    return outcomes.notes(sim)


def test_d281_one_who_gave_in_lives_and_the_player_decides_what_comes_next() -> None:
    said = ended("settled", ("foe_settled", {"foe": "f1", "name": "Osk", "left": 0}))
    assert "Osk gave in and is alive" in said and "is for the player to say" in said


def test_d281_a_flight_is_over_and_a_lost_story_fight_leaves_a_way_open() -> None:
    assert "takes no more rolls" in ended("fled")
    assert "a way that is still open" in ended("defeat", ("story_fought", {"won": False}))


def test_d281_a_quiet_turn_gets_no_note(state: GameState) -> None:
    assert outcomes.notes(Simulation(state, RngStreams.from_seed(2), RULES, 2)) == ""


# MF22.S1 (D-311): a gain says what it does, and a find nobody told of is told -----------------------------


def test_d311_a_gain_is_named_with_what_it_does(state: GameState) -> None:
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    sim.events += [
        ("level_up", {"level": state.level + 1, "gains": {"vigor": 1}}),
        ("skill_gained", {"skill": "mana_blade", "rank": 1}),
        ("talent_grown", {"talent": "x", "way": 1, "name": "Pay the Toll", "text": "You may pay with mana."}),
    ]
    pace.between(sim)
    told = " ".join(sim.state.gains_untold)
    assert "harder to bring down" in told and "Pay the Toll, a feat that has grown (You may pay with" in told
    skill = next(s for s in RULES.data.skills if s.id == "mana_blade")
    assert f"a new skill ({skill.fx.rstrip('.')})" in told


def test_d311_a_new_feat_is_named_with_its_rule(state: GameState) -> None:
    feat = RULES.data.talent_of("lucky_pockets")
    assert feat is not None
    state = state.model_copy(deep=True)
    state.talents.append(HeldTalent(id=feat.id))
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    sim.events.append(("talent_chosen", {"talent": feat.id, "name": feat.name}))
    pace.between(sim)
    assert "Lucky Pockets, a new feat (Once a day" in brief(sim.state)


def test_d311_many_gains_are_told_two_a_scene_and_none_is_lost(state: GameState) -> None:
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    pace._note(sim, [f"feat {n} (does {n})" for n in range(5)])
    state, seen = sim.state, []
    for turn in range(4, 7):
        told = brief(state)
        seen.append([n for n in range(5) if f"does {n}" in told])
        assert ("waits for the next scenes" in told) is (turn < 6)
        state = scene(state, turn)
    assert seen == [[0, 1], [2, 3], [4]] and "Gained" not in brief(state)


def loot(state: GameState, prose: str = "") -> GameState:
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    sim.emit("loot_granted", {"source": "a nest"})
    sim.emit("item_changed", {"item": "strong_tonic", "quantity": 1, "reason": "a nest"})
    shard = {"kind": "skill", "target": "tide", "rarity": "common", "fragment": True}
    sim.emit("shard_gained", shard)
    pace.settle(sim, prose)
    return sim.state


def test_d311_a_find_the_prose_never_named_is_told_in_the_next_scene(state: GameState) -> None:
    told = brief(loot(state, "He took what was worth having."))
    assert "Picked up last scene" in told and "gives back health" in told and "Water skill" in told
    assert "Gained, and no scene" not in told  # A find is no change in the character.
    assert "Picked up" not in brief(scene(loot(state), 4))  # Once is enough.


def test_d311_a_find_already_told_or_already_known_is_left_out(state: GameState) -> None:
    assert "Picked up" not in brief(loot(state, "A strong tonic lay there, and a shard fragment."))
    known = loot(loot(state, "a tonic and a fragment"))
    assert "Picked up" not in brief(known)


def test_d311_finds_give_way_to_a_level_or_a_feat(state: GameState) -> None:
    found = [f"{pace.FOUND}thing {n}" for n in range(pace.MOST_GAINS)]
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    pace._note(sim, ["a new level", *found])
    assert "a new level" in sim.state.gains_untold and len(sim.state.gains_untold) == pace.MOST_GAINS


# MF22.S1 (D-311): "(no roll)" beside what could fail ------------------------------------------------------

CHECK = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "a fall"}


@pytest.mark.parametrize(
    ("risky", "says"),
    [
        ({"label": "Go over and read it", "cost": "You come within reach of his axe"}, "within reach"),
        ({"label": "Go down to the landing", "cost": "The steps are slick"}, "slick"),
        ({"label": "Strike at the bird", "violent": True}, "fight back"),
    ],
)
def test_d311_what_could_fail_is_never_offered_with_no_roll(
    state: GameState, risky: dict[str, Any], says: str
) -> None:
    rest = [{"label": "Wait here", "cost": "Time"}, {"label": "Ask Tam"}]
    sim = Simulation(state, RngStreams.from_seed(3), RULES, 3)
    refused = apply_tool(sim, "suggest_actions", {"actions": [risky, *rest]})
    assert not refused.accepted and says in (refused.reason or "")
    does(sim, "suggest_actions", {"actions": [{**risky, "check": CHECK}, *rest]})


def test_d311_work_that_just_went_wrong_is_not_offered_with_no_roll(state: GameState) -> None:
    rest = [{"label": "Wait here", "cost": "Time"}, {"label": "Rest before you climb"}]
    climb = {"actions": [{"label": "Climb back up to Bram"}, *rest]}
    for outcome, refused in (("failure", True), ("success_at_cost", True), ("success", False)):
        sim = Simulation(state.model_copy(deep=True), RngStreams.from_seed(3), RULES, 3)
        sim.events.append(("check_resolved", {"stat": "agility", "outcome": outcome, "automatic": False}))
        done = apply_tool(sim, "suggest_actions", climb)
        assert done.accepted is not refused, outcome
        assert not refused or "just gone wrong" in (done.reason or "")
        if refused:  # Talk of such work, or a rest before it, could not go wrong.
            does(sim, "suggest_actions", {"actions": [{"label": "Ask Bram about the climb"}, *rest]})


def test_d311_a_sure_price_or_a_drawn_knife_needs_no_roll(state: GameState) -> None:
    calm = [
        {"label": "Send the rope up first", "cost": "You wait in the cold"},
        {"label": "Draw your knife", "violent": True},
        {"label": "Take Bram up", "cost": "Nobody is hurt by it, but the others wait"},
    ]
    does(Simulation(state, RngStreams.from_seed(3), RULES, 3), "suggest_actions", {"actions": calm})
