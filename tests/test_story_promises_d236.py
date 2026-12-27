"""MF11.S5d (D-236, ENG-01, NAR-02): fixes from the second playtest of the slow mystery. A story does not rest
while the character is still on the road to it, the scene that tells an end stops once at a moment the player
gave their word to be at, and a story's own foes are as strong as the story says. Every story here is made up;
canon's are only counted."""

from typing import Any

import pytest

from pantheon.engine import stories, wayback
from pantheon.engine.state import GameState, StoryRun, replay
from pantheon.engine.tools import apply_tool
from pantheon.engine.wayback import MAX_ON_THE_ROAD, MAX_PASSED
from pantheon.narrator.loop import turn_tools
from pantheon.world.arcs import arc_problems
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.test_m4_arcs import DATA
from tests.test_stories_d236 import later, of, record, running
from tests.test_stories_s3_d236 import end, ending_with, find, paid, settle, tell, told
from tests.test_story_fixes_d236 import FAR, OWN, far_story, go, pass_over

HANDS = "At the well at dusk, as the character promised the test cook."


# The road.


def test_d236_a_story_does_not_rest_on_the_road_to_it() -> None:
    sim = running(far_story())
    for _ in range(MAX_ON_THE_ROAD - 1):
        sim = pass_over(sim)
        assert sim.state.way_rests == {} and "(resting)" not in told(sim.state, sim)
    assert OWN in pass_over(sim).state.way_rests  # Nobody travels for ever: ignored, it rests all the same.


def test_d236_once_reached_a_story_rests_as_before() -> None:
    sim = running(far_story())
    start = sim.state.model_copy(deep=True)
    start.place = FAR
    there = later(go(sim, FAR))
    wayback.settle(there)
    assert of(there, "story_reached") == [{"story": "single"}]
    assert replay(there.events, start) == there.state
    again = later(there)
    wayback.settle(again)
    assert of(again, "story_reached") == []
    sim = go(again, "cinder_ford")
    for _ in range(MAX_PASSED):
        assert OWN not in sim.state.way_rests
        sim = pass_over(sim)
    assert OWN in sim.state.way_rests


@pytest.mark.parametrize("moved", ["truth", "step"])
def test_d236_a_story_that_moved_was_reached(moved: str) -> None:
    sim = running(ending_with())
    if moved == "truth":
        assert find(sim) == "" and sim.state.story is not None and sim.state.story.reached
    else:
        sim.said = "I tell them the whole of it"
        assert record(sim, "single_a", way="one", chosen="I tell them the whole") == ""
        assert sim.state.story is not None and sim.state.story.reached


def test_d236_a_run_saved_before_loads() -> None:
    old = StoryRun(id="single", turn=1, moved=1).model_dump()
    del old["reached"]
    assert not StoryRun.model_validate(old).reached


# The promised moment.


def closing() -> Any:
    """The turn whose scene tells the end, before anything is recorded."""
    sim = later(end(running(ending_with(item="healing_tonic"))))
    stories.begin(sim)
    return sim


def hold(sim: Any, moment: str = HANDS) -> str:
    return apply_tool(sim, "hold_end", {"moment": moment}).reason or ""


def test_d236_the_end_waits_once_for_a_promised_moment() -> None:
    sim = closing()
    assert "never play it for them" in told(sim.state, sim) and "call hold_end" in told(sim.state, sim)
    start = sim.state.model_copy(deep=True)
    assert hold(sim) == ""
    settle(sim)
    assert paid(sim) == [] and sim.state.story_closing == "single" and sim.state.story_holds
    assert replay(sim.events, start) == sim.state
    brief = told(sim.state, sim)
    assert f"stopped at a moment of the character's own: {HANDS}" in brief
    assert "tells its end" in brief and "call hold_end" not in brief
    sim = later(sim)
    stories.begin(sim)
    assert "has waited once already" in hold(sim)
    settle(sim)
    assert paid(sim) and sim.state.story_closing is None
    assert paid(tell(sim)) == []


def test_d236_an_end_that_nothing_holds_is_told_at_once() -> None:
    assert paid(settle(closing()))


def test_d236_hold_end_is_offered_only_while_a_scene_tells_an_end() -> None:
    def offered(state: GameState) -> bool:
        return "hold_end" in turn_tools(state, "I look around", narrated=True)

    before = running(ending_with())
    assert not offered(before.state) and "tells no story's end" in hold(before)
    sim = closing()
    assert offered(sim.state) and "hold_end" not in turn_tools(sim.state, "I look around")
    hold(sim)
    settle(sim)
    assert not offered(sim.state)


def test_d236_a_fight_in_the_closing_scene_is_not_a_promised_moment() -> None:
    sim = closing()
    foe = {"name": "Test Hound", "threat": "minion", "tier": 0, "creature": "dog"}
    assert apply_tool(sim, "start_fight", {"foes": [foe], "reason": "it comes"}).accepted
    assert "not in a fight" in hold(sim)


# A story's own foes.


def armed(**more: Any) -> Any:
    """A running story with foes of its own: two hands who are people, and a hound."""
    raw = ending_with().model_dump(mode="json")
    hands = {
        "called": ["ferry hand", "rope thief"],
        "who": "two ferry hands",
        "fights": "whoever holds the rope",
    }
    hound = {"called": ["hound"], "who": "the ferry's hound", "fights": "whoever runs", "creature": "hound"}
    raw["foes"] = [
        {**hands, "strength": {"1": {"elite": 1, "minion": 1}, "6": {"standard_up": 1, "minion": 1}}},
        {**hound, "strength": {"1": {"elite": 1}}},
    ]
    return running(Arc.model_validate(raw), **more)


def hand(name: str, threat: str, tier: int = 1, **more: Any) -> dict[str, Any]:
    return {"name": name, "threat": threat, "tier": tier, "person": True, **more}


def fight(sim: Any, *foes: dict[str, Any]) -> str:
    return apply_tool(sim, "start_fight", {"foes": list(foes), "reason": "they turn on Wren"}).reason or ""


def test_d236_the_narrator_hears_who_fights_and_how_strong() -> None:
    brief = told(armed(level=5).state, armed(level=5))
    assert "ferry hand: two ferry hands; person: true; fights whoever holds the rope" in brief
    assert "1 Tier 1 elite with 1 Tier 1 minion" in brief
    assert "1 Tier 2 standard with 1 Tier 1 minion" in told(armed(level=6).state, armed(level=6))
    assert "Who fights here" not in told(running(ending_with()).state, running(ending_with()))


def test_d236_a_storys_own_foe_is_never_weaker_than_the_story_says() -> None:
    sim = armed(level=6)
    weak = fight(sim, hand("The tall ferry hand", "standard"))
    assert (
        "the story sets how strong its own foes are (ferry hand): 1 Tier 2 standard with 1 Tier 1 minion"
        in weak
    )
    assert "weaker" not in weak and sim.state.fight is None
    assert "the story sets" in fight(sim, hand("First ferry hand", "minion"), hand("Ferry hand", "minion"))
    assert fight(sim, hand("The tall ferry hand", "standard", 2), hand("Ferry hand", "minion")) == ""


@pytest.mark.parametrize(
    "foe",
    [
        hand("Ferry hand", "elite"),  # The other is not there.
        hand("Ferry hand", "standard", was="elite"),  # A plan weakened him first (D-232).
        hand("A passing thief", "standard"),  # Nobody of the story's.
    ],
)
def test_d236_what_the_story_allows_of_its_foes(foe: dict[str, Any]) -> None:
    assert fight(armed(level=5), foe) == ""


@pytest.mark.parametrize("name", ["Ferry hands", "The rope-thief", "One of the ferry-hands", "Ferry hand"])
def test_d236_a_storys_foe_is_known_by_any_of_its_words(name: str) -> None:
    assert "how strong its own foes are (ferry hand)" in fight(armed(level=5), hand(name, "minion"))


def test_d236_a_kind_of_the_games_own_keeps_its_own_strength() -> None:
    """A rift's floor asks for its kinds as they are, whatever a story calls its foes."""
    assert WORLD.data is not None
    kind = next(k for k in DATA.foes if k.tier == 1 and k.threat == "standard")
    sim = armed(level=5)
    word = {"called": (kind.name,), "creature": None}
    arc = sim.rules.data.arcs[0]
    arc.foes[0].__dict__.update(word)
    foe = {"name": kind.name, "tier": kind.tier, "threat": kind.threat}
    assert "the story sets" in fight(sim, {**foe, "person": True})
    assert fight(sim, {**foe, "kind": kind.id}) == ""


def test_d236_a_foe_is_known_by_its_creature_too() -> None:
    beast = {"name": "Old Grey", "threat": "minion", "tier": 1, "creature": "hound"}
    assert "the story sets" in fight(armed(level=5), beast)
    assert fight(armed(level=5), {**beast, "threat": "elite"}) == ""


def test_d236_foes_of_a_story_that_is_over_are_like_any_other() -> None:
    sim = tell(end(armed(level=5)))
    assert fight(later(sim), hand("Ferry hand", "standard")) == ""


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"strength": {2: {"elite": 1}}}, "strength starts at level 1"),
        ({"strength": {1: {"minion": 5}}}, "a group is over max_foes"),
        ({"called": ("ferryman", "the hounds")}, "called like others in this story"),
        ({"called": ("the",)}, "called like others in this story"),
    ],
)
def test_d236_the_loader_checks_a_storys_foes(change: dict[str, Any], problem: str) -> None:
    arc = armed().rules.data.arcs[0]
    bad = arc.model_copy(update={"foes": (arc.foes[1], arc.foes[0].model_copy(update=change))})
    assert f"arc single: foes 2: {problem}" in arc_problems((bad,), DATA, set())


def test_d236_canon_stories_with_a_fight_say_how_strong_their_foes_are() -> None:
    """Measured with `scripts/balance_danger.py`: never as light as one foe of the character's own Tier."""
    assert WORLD.data is not None
    foes = [f for a in WORLD.data.arcs for f in a.foes]
    assert foes and all(a.foes for a in WORLD.data.arcs)
    for own in foes:
        for level, group in own.strength.items():
            first = next(iter(group))
            up = ("standard_up", "elite_up")
            fits = up if 6 <= level <= 10 else ("elite", "standard_up") if level == 5 else ("elite",)
            assert first in fits
