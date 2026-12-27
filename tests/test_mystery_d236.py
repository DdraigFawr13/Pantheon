"""MF11.S4 (D-234, D-236): the slow mystery, canon's second written story.

Its text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from itertools import permutations
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.arcs import due_beats
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from tests.conftest import WORLD
from tests.engine.test_tools import sworn

assert WORLD.data is not None
DATA = WORLD.data
PACE = DATA.stories
assert PACE is not None
STORY = next(a for a in DATA.arcs if a.id == "quiet_dog")
TOLL = next(a for a in DATA.arcs if a.id == "rooks_toll")
TRUTHS = {t.id for t in STORY.truths}
HONEY, SALE = "qd_honey", "qd_sale"


def _next(sim: Simulation) -> Simulation:
    stories.begin(sim)
    stories.settle(sim)
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _at(place: str, level: int) -> Simulation:
    sim = sworn()
    state = sim.state.model_copy(update={"place": place, "level": level}, deep=True)
    return Simulation(state, sim.rng, sim.rules, PACE.first_turn)


def _begun(truths: set[str] = TRUTHS) -> Simulation:
    """The turn after the yes, with these truths found."""
    base = sworn()
    data = DATA.model_copy(update={"arcs": (STORY,)})
    sim = Simulation(base.state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
    sim.emit("story_begun", {"story": STORY.id, "name": "x", "adopted": False, "turn": sim.turn})
    sim = _next(sim)
    for truth in sorted(truths):
        assert apply_tool(sim, "find_truth", {"truth": truth, "clue": 1}).accepted
        sim = _next(sim)
    return sim


def _close(sim: Simulation, beat: str, way: str | None) -> Simulation:
    """Close a step on the player's own words, or as failed when no way is given."""
    told: dict[str, Any] = {"beat_id": beat, "outcome": "done" if way else "failed", "reason": "r"}
    if way:
        sim.said = "I have made up my mind"
        told |= {"way": way, "chosen": "made up my mind"}
    result = apply_tool(sim, "record_beat", told)
    assert result.accepted, result.reason
    return _next(sim)


def _decided(sim: Simulation) -> Simulation:
    """Welcomed, and the character's own choice made: both last steps are open."""
    assert apply_tool(
        sim, "record_beat", {"beat_id": "qd_welcome", "outcome": "done", "reason": "r"}
    ).accepted
    sim = _close(_next(sim), "qd_jar", "refuse")
    assert {b.id for _, b in due_beats(sim.state, sim.rules.data)} == {HONEY, SALE}
    return sim


@pytest.mark.parametrize("town", ["cinder_ford", "tallyhouse_of_brannock"])
def test_d236_the_mystery_comes_near_in_town_from_level_4(town: str) -> None:
    sim = _at(town, 4)
    stories.settle(sim)
    assert sim.state.story_near is not None and sim.state.story_near.id == STORY.id
    early = _at(town, 3)
    stories.settle(early)
    near = early.state.story_near
    assert (near.id if near else None) == (TOLL.id if town == "cinder_ford" else None)
    away = _at("rooks_road", 4)
    stories.settle(away)
    assert away.state.story_near is None


SALES = ("undo", "hold", "sign", None)
ENDINGS = {
    "stop": ("grieving", "grieving", "grieving_poor", "grieving_poor"),
    "tell": ("chosen", "chosen", "chosen_poor", "chosen_poor"),
    "leave": ("content", "meadow", "sold", "sold"),
    None: ("content", "meadow", "sold", "sold"),
}


@pytest.mark.parametrize("honey", ENDINGS)
def test_d236_every_pair_of_choices_ends_as_written_in_either_order(honey: str | None) -> None:
    for sale, ending in zip(SALES, ENDINGS[honey], strict=True):
        for order in permutations(((HONEY, honey), (SALE, sale))):
            sim = _decided(_begun())
            for beat, way in order:
                assert sim.state.story is not None
                sim = _close(sim, beat, way)
            assert not sim.state.stories[STORY.id].paid
            sim = _next(sim)  # The scene that tells the end.
            past = sim.state.stories[STORY.id]
            assert (past.ending, past.paid) == (ending, True), (order, past.ending)
            assert sim.state.day == 0  # No date to wait for.


@pytest.mark.parametrize(
    "beat, way, needs",
    [
        (SALE, "undo", {"the_buyer"}),
        (HONEY, "stop", {"the_honey"}),
        (HONEY, "tell", {"the_honey", "the_keeper"}),
    ],
)
def test_d236_a_way_stays_shut_until_its_truths_are_found(beat: str, way: str, needs: set[str]) -> None:
    for missing in needs:
        sim = _decided(_begun(TRUTHS - {missing}))
        sim.said = "I have made up my mind"
        told = {"beat_id": beat, "outcome": "done", "reason": "r", "way": way, "chosen": "made up my mind"}
        refused = apply_tool(sim, "record_beat", told)
        assert not refused.accepted and missing in refused.reason
    assert _close(_decided(_begun(needs)), beat, way).state.beat_ways[beat] == way


def test_d236_with_nothing_found_the_mystery_still_ends() -> None:
    sim = _decided(_begun(set()))
    sim = _close(_close(sim, SALE, "hold"), HONEY, "leave")
    assert sim.state.stories[STORY.id].ending == "meadow"


def test_d236_every_way_leaves_its_own_mark() -> None:
    ways = [w for b in STORY.beats for w in b.ways]
    assert len({k for w in ways for k in w.effects.flags}) == len(ways)
    assert len({e.place.text for e in STORY.endings}) == len(STORY.endings)
    assert all(b.expires is None and b.proof != "roll" for b in STORY.beats)
