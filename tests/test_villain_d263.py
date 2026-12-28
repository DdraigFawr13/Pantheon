"""MF11.S8c (D-234, D-263): the story of a villain met three times.

Its text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.arcs import due_beats
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.turns_up import from_level
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine.test_tools import sworn
from tests.test_short_stories_d236 import _call, _next
from tests.test_stories_d236 import of, on_to_the_next
from tests.test_woven_stories_d263 import fell, fight, over, person

assert WORLD.data is not None
DATA = WORLD.data
PACE = DATA.stories
assert PACE is not None
STORY: Arc = next(a for a in DATA.arcs if a.id == "luckiest_man")
LEAD = STORY.lead_foe
assert LEAD is not None
HIM = LEAD.lead[0]
TRUTHS = {"rope", "shares", "hanne"}
FIRST = [("lr_day", "happens"), ("lr_kin", "nobody")]
SECOND = [("lr_toast", "let"), ("lr_alfie", "watch")]
Closes = list[tuple[str, str | None]]


def _begun(truths: set[str]) -> Simulation:
    base = sworn()
    data = DATA.model_copy(update={"arcs": (STORY,)})
    sim = Simulation(base.state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
    sim.emit("story_begun", {"story": STORY.id, "name": "x", "adopted": False, "turn": sim.turn})
    sim = _next(sim)
    for truth in sorted(truths):
        assert apply_tool(sim, "find_truth", {"truth": truth, "clue": 1}).accepted
        sim = _next(sim)
    return sim


def _on(sim: Simulation, closes: Closes) -> Simulation:
    """These steps closed one turn after another, over the gaps between the meetings."""
    for beat, way in closes:
        if sim.state.story_apart is not None:
            sim = on_to_the_next(sim, STORY)
            sim = _next(sim)
        if stories.to_come(sim.state, sim.rules.data, sim.turn):  # A step that waits for one turn more.
            sim = _next(sim)
        assert beat in {b.id for _, b in due_beats(sim.state, sim.rules.data)}
        result = _call(sim, beat, way)
        assert result.accepted, result.reason
        sim = _next(sim)
    return sim


def _ending(sim: Simulation) -> tuple[str | None, bool]:
    assert sim.state.story is None and sim.state.story_apart is None, "the story still runs"
    past = _next(sim).state.stories[STORY.id]
    return past.ending, past.paid


def _strike(sim: Simulation) -> Simulation:
    """He is fought for real and falls."""
    group = from_level(LEAD.strength, max(sim.state.steps, 1))
    first = next(iter(group))
    tier = sim.state.tier + first.endswith("_up")
    assert fight(sim, person(HIM, first.removesuffix("_up")) | {"tier": tier}) == ""
    fell(sim, HIM)
    over(sim, "victory")
    return _next(sim)


@pytest.mark.parametrize("town", ["cinder_ford", "tallyhouse_of_brannock"])
def test_d263_the_villains_story_comes_near_from_level_five(town: str) -> None:
    def near(level: int) -> str | None:
        base = sworn()
        state = base.state.model_copy(update={"place": town, "level": level}, deep=True)
        sim = Simulation(state, base.rng, base.rules, PACE.first_turn)
        stories.settle(sim)
        return sim.state.story_near.id if sim.state.story_near else None

    assert near(4) != STORY.id
    assert near(5) == near(9) == STORY.id


LAST: list[tuple[Closes, str]] = [
    ([("lr_offer", "stop"), ("lr_rollo", "square")], "square"),
    ([("lr_offer", "hold_rope"), ("lr_ledge", "raise"), ("lr_rollo", "names")], "names"),
    ([("lr_offer", "sign"), ("lr_ledge", "raise"), ("lr_rollo", "fight")], "felled"),
    ([("lr_offer", "sign"), ("lr_ledge", "some"), ("lr_rollo", "square")], "square_late"),
    ([("lr_offer", None), ("lr_ledge", None), ("lr_rollo", "names")], "names_late"),
    ([("lr_offer", "sign"), ("lr_ledge", None), ("lr_rollo", "fight")], "drop"),
    ([("lr_offer", "sign"), ("lr_ledge", "raise"), ("lr_rollo", "deal")], "partner"),
    ([("lr_offer", "stop"), ("lr_rollo", None)], "beaten_back"),
    ([("lr_offer", "sign"), ("lr_ledge", None), ("lr_rollo", None)], "toast"),
]


@pytest.mark.parametrize("last, ending", LAST, ids=[e for _, e in LAST])
def test_d263_the_villains_story_is_played_from_its_start_to_its_end(last: Closes, ending: str) -> None:
    sim = _on(_begun(TRUTHS), [*FIRST, *SECOND])
    assert sim.state.story_apart is not None and sim.state.story_apart.meeting == 3
    assert _ending(_on(sim, last)) == (ending, True)


@pytest.mark.parametrize(
    "way, ending", [("tell", "early_true"), ("pay", "early_paid"), ("silent", "early"), (None, "early")]
)
@pytest.mark.parametrize("before", [[], FIRST[:1], [*FIRST, *SECOND[:1]]], ids=["day", "road", "wake"])
def test_d263_the_villain_can_fall_early_and_the_story_goes_another_way(
    before: Closes, way: str | None, ending: str
) -> None:
    sim = _on(_begun(TRUTHS), before)
    if sim.state.story_apart is not None:
        sim = _next(on_to_the_next(sim, STORY))
    sim = _strike(sim)
    assert [b.id for _, b in due_beats(sim.state, sim.rules.data)] == ["lr_after"]
    assert "for good" in fight(sim, person(HIM, "elite"))
    assert _ending(_on(sim, [("lr_after", way)])) == (ending, True)


def test_d263_the_villain_may_fall_at_the_shaft_and_his_crew_is_still_to_be_saved() -> None:
    sim = _on(_begun(set()), [*FIRST, *SECOND, ("lr_offer", "sign")])
    sim = _strike(sim)
    assert _ending(_on(sim, [("lr_ledge", "raise")])) == ("felled", True)


NEEDS = [
    ([*FIRST, *SECOND], "lr_offer", "stop", {"rope"}),
    ([*FIRST, *SECOND, ("lr_offer", "sign"), ("lr_ledge", "raise")], "lr_rollo", "square", {"rope", "hanne"}),
    ([*FIRST, *SECOND, ("lr_offer", "sign"), ("lr_ledge", "raise")], "lr_rollo", "names", {"shares"}),
]


@pytest.mark.parametrize("before, beat, way, needs", NEEDS, ids=[n[2] for n in NEEDS])
def test_d263_a_way_that_needs_a_truth_stays_shut_without_it(
    before: Closes, beat: str, way: str, needs: set[str]
) -> None:
    for missing in sorted(needs):
        sim = _on(_begun(TRUTHS - {missing}), before)
        if sim.state.story_apart is not None:
            sim = _next(on_to_the_next(sim, STORY))
        result = _call(sim, beat, way)
        assert not result.accepted and missing in result.reason
    sim = _on(_begun(needs), before)
    if sim.state.story_apart is not None:
        sim = _next(on_to_the_next(sim, STORY))
    assert _call(sim, beat, way).accepted


def test_d263_with_nothing_found_the_villains_story_still_ends_well() -> None:
    last: Closes = [("lr_offer", "hold_rope"), ("lr_ledge", "raise"), ("lr_rollo", "fight")]
    assert _ending(_on(_begun(set()), [*FIRST, *SECOND, *last])) == ("felled", True)


@pytest.mark.parametrize("told", ["warn", "urge", "watch"])
def test_d263_what_was_said_in_the_second_meeting_is_heard_of_in_between(told: str) -> None:
    sim = _on(_begun(set()), [*FIRST, ("lr_toast", "let"), ("lr_alfie", told)])
    assert sim.state.story_apart is not None
    before = len(sim.state.rumours)
    sim = Simulation(sim.state, sim.rng, sim.rules, sim.turn + PACE.apart_turns // 2)
    stories.settle(sim)
    rumour = [e["text"] for e in of(sim, "rumour_recorded")]
    rows = STORY.meetings[1].meanwhile
    assert rumour == [rows[0 if told == "urge" else 1].effects.rumour]
    assert len(sim.state.rumours) == before + 1
    who = next(p.name.split()[0] for p in STORY.people if "potboy" in p.role)
    assert (who in rumour[0]) is (told == "urge")  # What he answers may be played before it is heard (S16).


def test_d263_the_villain_is_easier_to_beat_once_his_crew_is_safe() -> None:
    """W14: at every level the eased group is no more than the ordinary one, and a story from Level 5 has a
    strength for each level that was measured."""

    def weight(group: Any) -> int:
        worth = {"minion": 1, "standard": 2, "elite": 4, "standard_up": 6, "elite_up": 12}
        return sum(worth[role] * n for role, n in group.items())

    (eased,) = LEAD.eased
    for level in range(1, 21):
        full, light = from_level(LEAD.strength, level), from_level(eased.strength, level)
        assert sum(light.values()) < sum(full.values()) and weight(light) < weight(full)


def test_d263_the_villains_story_has_three_meetings_and_every_way_leaves_its_mark() -> None:
    ways = [w for b in STORY.beats for w in b.ways]
    assert len(STORY.meetings) == 2 and {b.meeting for b in STORY.beats} == {1, 2, 3}
    assert len({k for w in ways for k in w.effects.flags}) == len(ways)
    assert len(STORY.endings) == 12 and len({e.place.text for e in STORY.endings}) == 12
    assert all(b.expires is None and b.proof != "roll" for b in STORY.beats)
