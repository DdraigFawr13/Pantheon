"""ENG-02, ENG-06, D-024, D-031: story tools (spec m2c-story-tools, S1 people and places, S3 clocks)."""

from typing import Any

import pytest

from pantheon.engine import adapted_talents
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Fight, Foe, GameState, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import (
    MAX_LOCATIONS_PER_TURN,
    MAX_NPCS_PER_TURN,
    apply_tool,
    resolve_offer,
    tool_definitions,
)
from pantheon.narrator.loop import SCRIBE_TOOLS, turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(
    DATA,
    {k: f.set_by for k, f in WORLD.flags.items() if not f.needs_npc_role},
    flag_roles={k: f.needs_npc_role for k, f in WORLD.flags.items() if f.needs_npc_role},
)
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)
TAM = {"name": "Tam", "role": "rifter", "tier": 1, "disposition": "wary"}
CELLAR = {
    "name": "The Drowned Cellar",
    "region": "ford_reaches",
    "description": "A flooded cellar under the old toll house, reached by a rope.",
}


def sworn() -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "cutpurse")
    choose_profession(sim, "merchant")
    return sim


def next_turn(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def with_tam() -> Simulation:
    sim = sworn()
    assert apply_tool(sim, "introduce_npc", TAM).accepted
    return next_turn(sim)


def reason(sim: Simulation, tool: str, args: dict[str, Any]) -> str:
    result = apply_tool(sim, tool, args)
    assert not result.accepted, result
    return result.reason


def test_eng02_introduce_npc_records_and_shows_the_person() -> None:
    sim = sworn()
    sim.turn = 3
    before = len(sim.events)
    result = apply_tool(sim, "introduce_npc", TAM)
    assert result.accepted, result.reason
    assert [t for t, _ in sim.events[before:]] == ["npc_introduced"]
    npc = sim.state.npcs[-1]  # The rival came first, at the profession choice (D-124).
    assert (npc.id, npc.name, npc.role, npc.tier, npc.disposition, npc.turn) == (
        "tam",
        "Tam",
        "rifter",
        1,
        "wary",
        3,
    )
    assert ledger_lines(sim.events[before:]) == ["Met: Tam, rifter (Tier 1, wary)"]
    assert replay(sim.events).npcs == sim.state.npcs  # The fold alone rebuilds the cast (ENG-06).


def test_eng02_introduce_npc_rejects_duplicates_tier_above_the_cap_and_a_third_a_turn() -> None:
    sim = with_tam()
    assert reason(sim, "introduce_npc", {**TAM, "name": "tam"}) == "Tam is already known"
    assert reason(sim, "introduce_npc", {**TAM, "name": "Tam the Rifter"}) == "Tam is already known"
    assert (
        reason(sim, "introduce_npc", {**TAM, "name": "Stranger", "tier": 4})
        == "nobody above Tier 3 lives in The Ford Reaches (regions.yaml cap)"
    )
    assert reason(sim, "introduce_npc", {**TAM, "name": "...", "role": "rifter"}) == "a name needs letters"
    assert "vessel:nobody" in reason(sim, "introduce_npc", {**TAM, "name": "Odd", "role": "vessel:nobody"})
    assert (
        sim.events == [] and sim.call_counts["introduce_npc"] == 0
    )  # Rejected calls spent none of the count.
    assert MAX_NPCS_PER_TURN == 2
    assert apply_tool(sim, "introduce_npc", {**TAM, "name": "Ilse"}).accepted
    assert apply_tool(sim, "introduce_npc", {**TAM, "name": "Odo"}).accepted
    assert reason(sim, "introduce_npc", {**TAM, "name": "Garth"}) == "at most 2 people a turn"
    sim = next_turn(sim)
    met = apply_tool(sim, "introduce_npc", {**TAM, "name": "Pell"})  # A canon person: their card (D-124).
    assert met.accepted and (met.data["name"], met.data["tier"], met.data["role"]) == (
        "Edric Pell",
        3,
        "Tallyhouse Registrar",
    )
    assert reason(sim, "introduce_npc", {**TAM, "name": "Pell"}) == "Edric Pell is already known"
    assert [n.name for n in sim.state.npcs] == ["Sorrel Calloway", "Tam", "Ilse", "Odo", "Edric Pell"]


def test_eng02_introduce_location_records_once_and_knows_the_map() -> None:
    sim = with_tam()
    result = apply_tool(sim, "introduce_location", CELLAR)
    assert result.accepted, result.reason
    place = sim.state.locations[0]
    assert (place.id, place.region, place.region_name) == (
        "drowned_cellar",
        "ford_reaches",
        "The Ford Reaches",
    )
    assert ledger_lines(sim.events) == ["Found: The Drowned Cellar (The Ford Reaches)"]
    assert replay(sim.events, None).locations == sim.state.locations
    assert (
        reason(sim, "introduce_location", {**CELLAR, "name": "Cinder Ford"})
        == "Cinder Ford is already on the map (regions.yaml)"
    )
    assert reason(sim, "introduce_location", {**CELLAR, "name": "Elsewhere", "region": "nowhere"}) == (
        "there is no region nowhere"
    )
    assert reason(sim, "introduce_location", {**CELLAR, "name": "The Drowned Cellar"}) == (
        "The Drowned Cellar is already on the map"
    )
    assert MAX_LOCATIONS_PER_TURN == 1
    assert reason(sim, "introduce_location", {**CELLAR, "name": "The Salt Pans"}) == "at most 1 place a turn"
    assert len(sim.state.locations) == 1


def test_d031_people_and_places_are_scribe_tools_only() -> None:
    state = sworn().state
    names = {"introduce_npc", "introduce_location"}
    assert names <= set(SCRIBE_TOOLS) and names <= {d["name"] for d in tool_definitions()}
    # Before the prose: the referee's (D-121 work), and a fight that the player begins (D-236 S5d).
    referee = ("request_check", "cast", "craft", "gather", "start_fight")
    assert turn_tools(state, "I look around") == referee
    assert turn_tools(state, "I look around", checked=True) == referee
    after = turn_tools(state, "I look around", narrated=True, checked=True)
    assert names <= set(after)
    # Only with one to meet (MF.S11), a vow open (MF2.S3), the Talent it belongs to (D-207), a rarer
    # ability known (D-208), or the affinity rules (D-214).
    rare = (
        "meet_past_character",
        "offer_vow_end",
        "offer_story",  # Only while a written story may start or is under way (D-236).
        "find_truth",  # Only while one is under way (D-236).
        "job_step",  # Only while a held job has a step left (D-266).
        "hold_end",  # Only while a scene tells a story's end (D-236).
        "skip_hours",  # Only in one kind of written story's rift (D-264).
        "join_fight",  # Only in a fight (MF22.S14).
        "make_deal",
        "ask_truth",
        "use_rare_skill",
        "learn_in_town",
        "come_to_light",
        "use_feat",  # Only with a feat or a grown one for outside fights (D-257).
        *adapted_talents.TOOLS,  # Each only to who holds its Talent (D-216).
    )
    everyday = tuple(n for n in SCRIBE_TOOLS if n not in rare)
    assert after == tuple(n for n in everyday if n != "propose_vow")  # Only when they swear (MF.S9).
    assert turn_tools(state, "I vow to come back", narrated=True, checked=True) == everyday
    unanswered = GameState(offers=["fair_wager", "open_hand"], created=True)
    assert turn_tools(unanswered, "I listen", narrated=True) == ("suggest_actions",)
    foe = Foe(id="f1", name="Ash Hound", tier=0, threat="standard", hits_left=2, intent="strike")
    downed = state.model_copy(update={"downed": True, "fight": Fight(foes=[foe])})
    assert turn_tools(downed, "I hold on") == ()


def test_d024_met_drovash_vessel_opens_after_the_vessel_is_introduced() -> None:
    sim = sworn()
    assert "met_drovash_vessel" not in RULES.flag_setters
    key = {"key": "met_drovash_vessel", "value": True}
    assert reason(sim, "set_flag", key) == "needs a known person with role vessel:drovash"
    assert reason(sim, "introduce_npc", {**TAM, "name": "Brother Ash", "role": "Vessel:nobody"}) == (
        "Vessel:nobody names no god"
    )
    assert apply_tool(sim, "introduce_npc", {**TAM, "name": "Brother Ash", "role": "vessel:veshra"}).accepted
    assert reason(sim, "set_flag", key) == "needs a known person with role vessel:drovash"  # Another god's.
    sim = next_turn(sim)
    assert apply_tool(
        sim, "introduce_npc", {**TAM, "name": "Sister Ember", "role": "Vessel:Drovash"}
    ).accepted
    assert apply_tool(sim, "set_flag", key).accepted
    assert apply_tool(sim, "set_flag", {**key, "value": False}).accepted
    assert sim.state.flags["met_drovash_vessel"] is False
    assert reason(sim, "set_flag", {"key": "prophecy_bought", "value": True}) == (
        "prophecy_bought cannot be set by the narrator in this build"
    )


def test_src01_tool_descriptions_read_regions_and_tier_cap_from_canon() -> None:
    plain = {d["name"]: d for d in tool_definitions()}
    canon = {d["name"]: d for d in tool_definitions(DATA)}
    region = canon["introduce_location"]["input_schema"]["properties"]["region"]["description"]
    assert all(r.id in region for r in DATA.regions.regions)
    assert (
        "ford_reaches"
        not in plain["introduce_location"]["input_schema"]["properties"]["region"]["description"]
    )
    cap = DATA.regions.region_of("ford_reaches")
    assert cap is not None
    tier = canon["introduce_npc"]["input_schema"]["properties"]["tier"]["description"]
    assert f"Tier {cap.tier_cap}" in tier


@pytest.mark.parametrize("bad", [{"disposition": "furious"}, {"tier": 9}, {"name": "A"}, {"role": ""}])
def test_eng02_introduce_npc_rejects_malformed_arguments(bad: dict[str, Any]) -> None:
    sim = sworn()
    before = list(sim.state.npcs)
    assert not apply_tool(sim, "introduce_npc", {**TAM, **bad}).accepted
    assert sim.state.npcs == before


# S3: clocks with causes (J6, J7).


def ironmarch_seen(sim: Simulation, entity: str = "ironmarch", witness: str = "npc:Tam") -> None:
    args = {
        "entity": entity,
        "kind": "slight",
        "direction": "+",
        "witness": witness,
        "reason": "held the ford",
    }
    assert apply_tool(sim, "adjust_standing", args).accepted


def move_grain_war(sim: Simulation, cause: str = "standing:ironmarch") -> Any:
    return apply_tool(
        sim, "advance_clock", {"clock_id": "grain_war", "cause": cause, "reason": "Ironmarch talk"}
    )


def later(sim: Simulation, days: int) -> Simulation:
    while days > 0:
        step = min(days, 90)
        assert apply_tool(sim, "advance_time", {"span": "days", "count": step, "reason": "road"}).accepted
        days -= step
        sim = next_turn(sim)
    return sim


def test_eng02_advance_clock_moves_a_clock_for_a_witnessed_standing_cause() -> None:
    sim = sworn()
    ironmarch_seen(sim)
    result = move_grain_war(sim)
    assert result.accepted, result.reason
    assert result.data == {"clock": "grain_war", "value": 3, "segments": 6, "filled": False}
    advanced = [p for t, p in sim.events if t == "clock_advanced"]
    assert advanced == [
        {
            "clock": "grain_war",
            "name": "The Toll War",
            "was": 2,
            "value": 3,
            "segments": 6,
            "neglected": False,
            "filled": False,
            "story": True,
            "reason": "Ironmarch talk",
            "counted_day": 0,
        }
    ]
    assert (
        "clock_engaged",
        {"clock": "grain_war", "counted_day": 0, "reason": "Ironmarch talk"},
    ) in sim.events
    assert "The Toll War moves: 3 of 6, was 2" in ledger_lines(sim.events)
    folded = replay(sim.events)
    assert folded.clocks_story_advanced == {"grain_war": 0} == sim.state.clocks_story_advanced  # ENG-06.


@pytest.mark.parametrize(
    ("clock", "cause", "why"),
    [
        ("lanterns_price", "standing:hale", "does not turn on"),
        ("grain_war", "standing:hale", "no witnessed deed"),
        ("grain_war", "beat:grain_war", "no bounty tied"),
        ("nonsense", "standing:ironmarch", "no clock"),
    ],
)
def test_eng02_advance_clock_refuses_an_untied_cause_and_records_nothing(
    clock: str, cause: str, why: str
) -> None:
    sim = sworn()
    ironmarch_seen(sim)
    before = len(sim.events)
    result = apply_tool(sim, "advance_clock", {"clock_id": clock, "cause": cause, "reason": "x"})
    assert not result.accepted
    assert why in result.reason
    assert len(sim.events) == before


def test_eng02_a_rumour_or_a_petition_lapse_is_no_cause() -> None:
    sim = sworn()
    ironmarch_seen(sim, witness="none")  # Unseen: a rumour, Standing unchanged.
    assert "no witnessed deed" in move_grain_war(sim).reason
    assert sim.standing_causes == set()


def test_eng02_advance_clock_once_a_season_and_not_when_filled() -> None:
    sim = sworn()
    ironmarch_seen(sim)
    assert move_grain_war(sim).accepted
    sim = later(next_turn(sim), 30)
    ironmarch_seen(sim)
    assert "this season" in move_grain_war(sim).reason
    sim = later(next_turn(sim), 60)  # 90 counted days after the first move.
    ironmarch_seen(sim)
    assert move_grain_war(sim).accepted, "a new season allows one more story move"
    sim = next_turn(sim)
    sim.state.clocks["grain_war"] = 6
    ironmarch_seen(sim)
    assert "already filled" in move_grain_war(sim).reason


def test_eng02_advance_clock_not_on_a_day_the_clock_was_engaged() -> None:
    sim = sworn()
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1}
    assert apply_tool(sim, "request_check", check).accepted
    assert apply_tool(sim, "engage_clock", {"clock_id": "grain_war", "reason": "scouted"}).accepted
    ironmarch_seen(sim)
    assert "touched today" in move_grain_war(sim).reason


def test_d031_advance_clock_is_a_scribe_tool_only() -> None:
    state = sworn().state
    assert "advance_clock" in SCRIBE_TOOLS and "advance_clock" in {d["name"] for d in tool_definitions()}
    assert "advance_clock" not in turn_tools(state, "I look around")
    assert "advance_clock" in turn_tools(state, "I look around", narrated=True, checked=True)


def test_d121_every_engine_tool_is_offered_at_some_step() -> None:
    """The Tier 2 playtest found `craft`, `gather` and `buy_shard` in the engine but in no step's list, so
    no narrator could ever call them. Each tool is offered before the prose, after it, or in a fight."""
    state = sworn().state
    foe = Foe(id="f1", name="Ash Hound", tier=0, threat="standard", hits_left=2, intent="strike")
    fighting = state.model_copy(update={"fight": Fight(foes=[foe])})
    offered = {
        *turn_tools(state, "I work the seam"),
        *turn_tools(state, "I look around", narrated=True, checked=True),
        *turn_tools(state, "I vow to come back", narrated=True),  # A vow is weighed only then (MF.S9).
        *turn_tools(fighting, "I strike"),
        "summarize_scene",
        "summarize_chapter",  # Offered only when the save owes a summary (M3).
        "meet_past_character",  # Offered only while one waits (MF.S11; tests/engine/test_past.py).
        "set_trial",  # Offered only while a Trial opens, before the prose (D-233; test_trial_d233.py).
        "offer_vow_end",  # Offered only while a vow is open (MF2.S3; tests/engine/test_vow_early.py).
        "offer_story",  # Only while a story is near or under way (D-236; tests/test_stories_d236.py).
        "find_truth",  # Only while one is under way (D-236; tests/test_stories_s3_d236.py).
        "job_step",  # Only while a held job has a step left (D-266; tests/test_finished_jobs_d266.py).
        "hold_end",  # Only while a scene tells a story's end (D-236; tests/test_story_promises_d236.py).
        "skip_hours",  # Only in one kind of story's rift (D-264; tests/test_strange_rift_d264.py).
        "join_fight",  # Only in a fight (MF22.S14; tests/engine/test_allies_d321.py).
        "make_deal",  # Each offered only to who holds its Talent (D-207; test_legend_people_d207.py).
        "ask_truth",
        "come_to_light",  # Offered only while a rare skill hides something (D-208; test_rare_story_d208.py).
        "use_rare_skill",  # Only to who knows a rarer ability (D-208; test_rare_d208.py).
        "learn_in_town",  # Only on the affinity rules (D-214; test_lessons_d214.py).
        "use_feat",  # Only with a feat for outside fights (D-257; test_outside_feats_d257.py).
        *adapted_talents.TOOLS,  # Each only to who holds its Talent (D-216; test_adapted_s5.py).
    }
    assert {d["name"] for d in tool_definitions()} <= offered
    assert {"craft", "gather"} <= set(turn_tools(state, "I work the seam"))  # They roll, so before the prose.
