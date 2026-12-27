"""MF8.S5 (D-225): a thread the player leaves alone rests, and the narrator is told a limit before it is
refused for it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import rifts, vows, wayback
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, Vow, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import MAX_ACTION_WORDS, apply_tool, outside_uses, tool_definition
from pantheon.engine.traits import skill_data
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import SCRIBE_PROMPT, SUGGEST_PROMPT
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import fight
from tests.engine.test_rifts import FIXTURE, RAT_ARG, at_stair, call, inside
from tests.narrator.test_loop import ACTIONS
from tests.narrator.test_skill_lines import played
from tests.test_m4_arcs import ARC_WORLD, DATA, _due_toll, _sim
from tests.test_session import Game

TOLL = "story:test_ferry"


def near_toll() -> Simulation:
    """The toll story with a step open, once the character has been to its place (D-236 S5d)."""
    sim = _due_toll()
    assert sim.state.story is not None
    sim.state.story.reached = True
    return sim


LED = [*ACTIONS[:2], {"label": "Settle the toll quarrel", "leads_to": TOLL}]


def next_turn(sim: Simulation, said: str = "I look at the river") -> Simulation:
    after = Simulation(sim.state, RngStreams.from_state({}, 1), sim.rules, sim.turn + 1)
    after.said = said
    wayback.begin(after)
    return after


def offer(sim: Simulation, actions: list[dict[str, Any]]) -> str:
    """What the menu was refused for, or nothing."""
    return apply_tool(sim, "suggest_actions", {"actions": actions}).reason


def passed_over(times: int, sim: Simulation | None = None) -> Simulation:
    """A due beat offered on this many menus in a row, each left alone."""
    sim = sim or near_toll()
    for _n in range(times):
        sim = next_turn(sim)
        assert offer(sim, LED) == ""
        wayback.settle(sim)
    return sim


def test_a_thread_left_alone_on_three_menus_rests_until_the_player_is_back_in_its_region() -> None:
    sim = next_turn(passed_over(2))
    assert "must lead back" in offer(sim, ACTIONS)  # Twice is not enough.
    sim = passed_over(3)
    home = DATA.beat_of("test_toll")[0].region  # type: ignore[index]
    assert sim.state.way_rests == {TOLL: home} and wayback.way_back(sim.state, DATA) is None
    due = due_material(sim.state, ARC_WORLD)
    assert "Way back:" not in due and "(resting)." in due and "Step test_toll" in due  # Still listed as due.
    sim = next_turn(sim)
    assert offer(sim, ACTIONS) == ""
    wayback.settle(sim)
    away = next(p for p in DATA.regions.places if p.region != home)
    back = next(p for p in DATA.regions.places if p.region == home)
    for place, rests in ((away, True), (back, False)):
        sim = next_turn(sim)
        assert apply_tool(sim, "travel_to", {"place": place.id, "reason": "the road"}).accepted
        assert (TOLL in sim.state.way_rests) is rests
    assert wayback.way_back(sim.state, DATA).id == TOLL  # type: ignore[union-attr]


def test_a_thread_woken_by_this_turns_own_calls_is_not_asked_for_before_the_brief_names_it() -> None:
    sim = passed_over(3)
    home = sim.state.way_rests[TOLL]
    for region in (next(p.region for p in DATA.regions.places if p.region != home), home):
        place = next(p for p in DATA.regions.places if p.region == region)
        sim = next_turn(sim)
        assert apply_tool(sim, "travel_to", {"place": place.id, "reason": "the road"}).accepted
    assert wayback.way_back(sim.state, DATA) is not None
    assert offer(sim, ACTIONS) == ""  # The brief said nothing was due.
    assert "must lead back" in offer(next_turn(sim), ACTIONS)


@pytest.mark.parametrize("said", ["Settle the toll quarrel", "settle the toll quarrel, and bring Sorrel."])
def test_taking_the_offer_starts_the_count_again_and_wakes_a_resting_thread(said: str) -> None:
    sim = next_turn(passed_over(2), said)
    assert sim.state.way_shown == {}
    resting = next_turn(passed_over(3), said)
    assert resting.state.way_rests == {} and offer(resting, LED) == ""


def test_a_resting_thread_leaves_the_way_back_to_the_next_most_urgent_one() -> None:
    sim = passed_over(3)
    sim.state.clocks["grain_war"] = next(c.start for c in DATA.clocks if c.id == "grain_war") + 1
    thread = wayback.way_back(sim.state, DATA)
    assert thread is not None and thread.id == "clock:grain_war"
    clock = [*ACTIONS[:2], {"label": "Ask what the granaries hold", "leads_to": thread.id}]
    for _n in range(3):
        sim = next_turn(sim)
        assert offer(sim, clock) == ""
        wayback.settle(sim)
    assert wayback.way_back(sim.state, DATA) is None
    sim.emit(
        "clock_advanced",
        {"clock": "grain_war", "name": "x", "value": sim.state.clocks["grain_war"] + 1, "segments": 8},
    )
    assert "clock:grain_war" not in sim.state.way_rests  # It moved, so it is news again.


def test_a_hook_rests_where_the_character_met_it() -> None:
    sim = _sim()
    args = {"description": "The reeve is short", "due_condition": "now", "due": "day >= 0"}
    assert apply_tool(sim, "register_hook", args).accepted
    hook = sim.state.hooks[-1]
    assert hook.region == sim.state.region != ""
    assert wayback._home(sim.state, DATA, f"hook:{hook.id}") == hook.region


def test_the_rest_is_rebuilt_from_the_events() -> None:
    sim = near_toll()
    before, log = sim.state.model_copy(deep=True), list(sim.events)
    for _n in range(3):
        sim = next_turn(sim)
        assert offer(sim, LED) == ""
        wayback.settle(sim)
        log += sim.events
    assert before.way_rests == {} and sim.state.way_rests
    assert replay(log, before).way_rests == sim.state.way_rests


def test_a_fight_that_starts_this_turn_says_why_leads_to_is_refused() -> None:
    sim = next_turn(_due_toll())
    foe = {"name": "Grey wolf", "tier": 1, "threat": "standard", "creature": "wolf"}
    assert apply_tool(sim, "start_fight", {"foes": [foe], "reason": "teeth"}).accepted
    assert "a fight is on" in offer(sim, LED)
    assert "start a fight" in due_material(_due_toll().state, ARC_WORLD)


# Limits named before a refusal ------------------------------------------------------------------------------


def test_the_steps_name_the_labels_limit() -> None:
    assert MAX_ACTION_WORDS == 12  # The steps say it in words, since they hold no digits of the engine's.
    assert "at most twelve words" in SCRIBE_PROMPT and "at most twelve words" in SUGGEST_PROMPT


@pytest.mark.parametrize(
    ("tool", "says"),
    [("register_hook", "at most 2"), ("advance_time", "At most 2"), ("introduce_npc", "at most 2"),
     ("remember_deed", "3 a turn")],
)  # fmt: skip
def test_a_tool_names_its_limit_a_turn(tool: str, says: str) -> None:
    assert says in " ".join(tool_definition(tool)["description"].split())


def test_two_days_on_a_cart_is_a_count_of_day() -> None:
    sim = _sim()
    day = sim.state.day
    assert apply_tool(sim, "advance_time", {"span": "day", "count": 2, "reason": "a cart"}).accepted
    assert sim.state.day == day + 2


def test_each_skill_is_listed_with_the_purposes_cast_really_takes() -> None:
    assert WORLD.data is not None
    state = played("hear_the_lie", "y_echo", "stoop", "leave_the_chair")
    due = due_material(state, WORLD)
    assert "hear_the_lie is False Note (cast; cast: find, persuade): " in due
    assert "y_echo is Echo (no fight move; cast: open, cross): " in due
    sim = Simulation(state, RngStreams.from_state({}, 1), _sim().rules, 1)
    for name in state.usable_skills:
        skill = skill_data(state, WORLD.data, name)
        assert skill is not None
        for purpose in [*(p.id for p in WORLD.data.purposes), "use"]:
            args = {"skill": name, "purpose": purpose, "target": "it", "stat": "resolve", "challenge_tier": 1}
            why = apply_tool(sim, "cast", args).reason
            wrong = "cannot serve" in why or "no use without a roll" in why
            assert wrong is (purpose not in outside_uses(state, WORLD.data, skill)), (name, purpose, why)
    refused = apply_tool(
        sim,
        "cast",
        {"skill": "y_echo", "purpose": "use", "target": "it", "stat": "resolve", "challenge_tier": 1},
    )
    assert "cast takes Echo for: open, cross; for anything else, request_check with it" in refused.reason


def test_the_brief_names_a_floors_foes_before_the_character_is_on_it() -> None:
    assert not rifts.lines(_sim().state, FIXTURE)
    sim = at_stair()
    assert any("floor 1: 1 at a time, each one of: test_rat (Test rat, Tier 1 minion)" in line
               for line in rifts.lines(sim.state, FIXTURE))  # fmt: skip
    sim = inside()
    said = "\n".join(rifts.lines(sim.state, FIXTURE))
    assert "floor 1: " in said and "floor 2: " in said and "last guardian" in said
    wrong = apply_tool(
        sim, "start_fight", {"foes": [{"name": "Eel", "tier": 1, "threat": "minion"}], "reason": "x"}
    )
    assert "test_rat (Test rat, Tier 1 minion)" in wrong.reason  # The first refusal, not the third.
    call(sim, "start_fight", foes=[RAT_ARG], reason="they come")


def rare_fight() -> Simulation:
    sim = fight(made(3))
    sim.emit("rare_learned", {"skill": "lead_the_dance", "name": "x", "rarity": "epic", "ready": True})
    return sim


def test_a_fights_menu_never_offers_an_ability_as_a_move_it_is_not() -> None:
    sim = rare_fight()
    dance = {"skill": "lead_the_dance"}
    settle = {"move": "settle", "stat": "presence", "target": "f1", "rare": dance}
    menu = [{"label": "Talk it down with a dance", "fight": settle}, *ACTIONS[:2]]
    assert "Lead the Dance is the whole move: use move rare" in offer(sim, menu)
    assert "with move rare: it is the whole move" in due_material(sim.state, WORLD)


def test_the_brief_says_where_a_ready_ability_works() -> None:
    state = rare_fight().state.model_copy(update={"fight": None})
    assert "Works only in a fight, as fight_move's rare, with move rare" in due_material(state, WORLD)


def test_a_taken_bountys_line_names_the_id_that_closes_it() -> None:
    sim = _sim()
    assert apply_tool(sim, "take_bounty", {"bounty_id": "stair_mouth"}).accepted
    assert "record_beat with beat_id stair_mouth." in due_material(sim.state, ARC_WORLD)


def test_a_vow_says_when_its_next_roll_opens() -> None:
    vow = Vow(id=1, words="I vow to mend it", kind="rolls", size="ordinary", tier=1, need=3, turn=2,
              counted=10, roll_ready=False)  # fmt: skip
    state = GameState(vows=[vow])
    gap = DATA.vows.roll_gap  # type: ignore[union-attr]
    said = [vows.lines(state, DATA, 10 + n)[1] for n in range(1, gap)]
    assert "no roll for it for 2 turns, this one included." in said[-2]
    assert "no roll for it this turn; the next turn may have one." in said[-1]


def test_the_tools_step_shows_the_fields_of_the_rolls_too(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    _, out = game("tools")
    for name in ("request_check", "cast", "craft", "gather", "fight_move", "suggest_actions"):
        assert out.count(f'"name": "{name}"') == 1
