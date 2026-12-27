"""MF11.S7 (D-234, D-236): the two one-sitting stories.

Their text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from itertools import product
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.arcs import due_beats
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine.test_tools import sworn

assert WORLD.data is not None
DATA = WORLD.data
PACE = DATA.stories
assert PACE is not None
OTHER = next(a for a in DATA.arcs if a.id == "other_you")
GOOSE = next(a for a in DATA.arcs if a.id == "rights_of_a_goose")
SHORT = [OTHER, GOOSE]
TOWNS = ("cinder_ford", "tallyhouse_of_brannock")


def _next(sim: Simulation) -> Simulation:
    stories.begin(sim)
    stories.settle(sim)
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _near(place: str, level: int, over: tuple[str, ...] = ()) -> str | None:
    """The story that comes near there, once those in `over` have been let go."""
    base = sworn()
    state = base.state.model_copy(update={"place": place, "level": level}, deep=True)
    data = DATA.model_copy(update={"arcs": tuple(a for a in DATA.arcs if a.id not in over)})
    sim = Simulation(state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
    stories.settle(sim)
    return sim.state.story_near.id if sim.state.story_near else None


def _begun(story: Arc, truths: set[str]) -> Simulation:
    base = sworn()
    data = DATA.model_copy(update={"arcs": (story,)})
    sim = Simulation(base.state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
    sim.emit("story_begun", {"story": story.id, "name": "x", "adopted": False, "turn": sim.turn})
    sim = _next(sim)
    for truth in sorted(truths):
        assert apply_tool(sim, "find_truth", {"truth": truth, "clue": 1}).accepted
        sim = _next(sim)
    return sim


def _call(sim: Simulation, beat: str, way: str | None) -> Any:
    """Close a step on the player's own words, or as failed when no way is given."""
    told: dict[str, Any] = {"beat_id": beat, "outcome": "done" if way else "failed", "reason": "r"}
    if way == "happens":
        return apply_tool(sim, "record_beat", told)
    if way:
        sim.said = "I have made up my mind"
        told |= {"way": way, "chosen": "made up my mind"}
    return apply_tool(sim, "record_beat", told)


def _play(story: Arc, *closes: tuple[str, str | None], truths: set[str] | None = None) -> Simulation:
    """The story after these steps and the scene that tells its end."""
    sim = _begun(story, {t.id for t in story.truths} if truths is None else truths)
    for beat, way in closes:
        assert beat in {b.id for _, b in due_beats(sim.state, sim.rules.data)}
        result = _call(sim, beat, way)
        assert result.accepted, result.reason
        sim = _next(sim)
    assert sim.state.story is None, "a step is still open"
    assert not sim.state.stories[story.id].paid
    return _next(sim)


@pytest.mark.parametrize("town", TOWNS)
def test_d236_the_short_stories_come_near_in_town_from_their_level(town: str) -> None:
    assert _near(town, 1) is None
    assert _near(town, 2) == GOOSE.id
    assert _near(town, 3) == GOOSE.id
    assert _near(town, 3, (GOOSE.id,)) == ("rooks_toll" if town == "cinder_ford" else None)
    assert _near(town, 5) == "luckiest_man"  # MF11.S8c: a story with several meetings comes first (W7).
    assert _near(town, 5, ("luckiest_man",)) == OTHER.id
    assert _near("rooks_road", 9) is None


def test_d236_a_short_story_comes_between_two_long_ones() -> None:
    order: list[str] = []
    while found := _near("cinder_ford", 5, tuple(order)):
        order.append(found)
    at = [order.index(i) for i in (OTHER.id, "quiet_dog", GOOSE.id, "rooks_toll")]
    assert at == sorted(at)


VERDICTS = {"he_tells": "owned_up", "name_him": "named", "nobody": "cleared"}


@pytest.mark.parametrize("offer", ["agree", "refuse", None])
@pytest.mark.parametrize("verdict", [*VERDICTS, "give_up", None])
def test_d236_every_pair_of_choices_ends_the_first_as_written(offer: str | None, verdict: str | None) -> None:
    lost = "sent_away" if offer == "agree" else "convicted"
    sim = _play(GOOSE, ("rg_court", "happens"), ("rg_offer", offer), ("rg_verdict", verdict))
    past = sim.state.stories[GOOSE.id]
    assert (past.ending, past.paid) == (VERDICTS.get(verdict or "", lost), True)
    assert sim.state.day == 0  # No date to wait for.


NAMES = {"own_name": "neighbour", "share": "two_of_you", "take": "name_back", None: "slipped_away"}


@pytest.mark.parametrize("meet", ["openly", "quietly", None])
@pytest.mark.parametrize("hill, name", [*product(["together", "instead"], NAMES), ("alone", ""), (None, "")])
def test_d236_every_choice_ends_the_second_as_written(
    meet: str | None, hill: str | None, name: str | None
) -> None:
    closes = [("oy_meet", meet), ("oy_hill", hill)]
    if name == "":  # Nothing is left to decide.
        ending = "grave" if hill else "beasts"
    else:
        closes.append(("oy_name", name))
        ending = NAMES[name]
    past = _play(OTHER, *closes).state.stories[OTHER.id]
    assert (past.ending, past.paid) == (ending, True)


@pytest.mark.parametrize(
    "story, before, beat, way, needs",
    [
        (GOOSE, [("rg_court", "happens"), ("rg_offer", "refuse")], "rg_verdict", "he_tells", "the_fire"),
        (GOOSE, [("rg_court", "happens"), ("rg_offer", "refuse")], "rg_verdict", "name_him", "the_fire"),
        (OTHER, [("oy_meet", "openly"), ("oy_hill", "together")], "oy_name", "own_name", "the_wall"),
    ],
)
def test_d236_a_short_storys_way_stays_shut_until_its_truth_is_found(
    story: Arc, before: list[tuple[str, str]], beat: str, way: str, needs: str
) -> None:
    for found in (False, True):
        sim = _begun(story, {needs} if found else {t.id for t in story.truths} - {needs})
        for step, taken in before:
            assert _call(sim, step, taken).accepted
            sim = _next(sim)
        result = _call(sim, beat, way)
        assert result.accepted is found
        assert found or needs in result.reason


def test_d236_with_nothing_found_the_short_stories_still_end() -> None:
    goose = _play(
        GOOSE, ("rg_court", "happens"), ("rg_offer", "refuse"), ("rg_verdict", "nobody"), truths=set()
    )
    assert goose.state.stories[GOOSE.id].ending == "cleared"
    other = _play(OTHER, ("oy_meet", "quietly"), ("oy_hill", "instead"), ("oy_name", "share"), truths=set())
    assert other.state.stories[OTHER.id].ending == "two_of_you"


@pytest.mark.parametrize("story", SHORT, ids=lambda a: a.id)
def test_d236_a_short_story_is_short_and_every_way_leaves_its_mark(story: Arc) -> None:
    ways = [w for b in story.beats for w in b.ways]
    assert len(story.beats) <= 3 and len(story.people) <= 3
    assert len({k for w in ways for k in w.effects.flags}) == len(ways)
    assert len({e.place.text for e in story.endings}) == len(story.endings)
    assert all(b.expires is None and b.proof != "roll" for b in story.beats)
    # A one-sitting story pays a major with a thing at best (R14).
    assert all(e.pays.xp != "milestone" for e in story.endings)
