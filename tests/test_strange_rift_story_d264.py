"""MF11.S9c (D-234, D-264): the strange rift's own story.

Its text and its rule are kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and
effects only.
"""

from collections.abc import Callable

import pytest

from pantheon.engine import combat, stories
from pantheon.engine.arcs import due_beats
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.turns_up import foes_in, from_level
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine.test_tools import sworn
from tests.test_short_stories_d236 import _call, _near, _next

assert WORLD.data is not None
DATA = WORLD.data
PACE = DATA.stories
assert PACE is not None
STORY: Arc = next(a for a in DATA.arcs if a.id == "kites_over_tillowby")
assert STORY.loop is not None
LOOP = STORY.loop
TRUTHS = {"turns", "dilly", "alone"}
(FOE,) = STORY.foes
KEEPER = next(p for p in STORY.people if p.remembers)
Steps = list[tuple[str, str | None]]


def _begun(truths: set[str] = TRUTHS, level: int = 6) -> Simulation:
    """Taken up, gone in, and these truths found."""
    base = sworn()
    state = base.state.model_copy(update={"place": LOOP.place, "level": level}, deep=True)
    data = DATA.model_copy(update={"arcs": (STORY,)})
    sim = Simulation(state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
    begun = {"story": STORY.id, "name": "x", "adopted": False, "turn": sim.turn, "pass_turns": LOOP.turns}
    sim.emit("story_begun", begun)
    sim = _next(sim)
    assert apply_tool(sim, "enter_rift", {"rift": STORY.id, "reason": "r"}).accepted
    for n, truth in enumerate(sorted(truths)):
        if n % 2 == 0:  # Two a turn at most.
            sim = _next(sim)
        assert apply_tool(sim, "find_truth", {"truth": truth, "clue": 1}).accepted
    return _next(sim)


def _at(sim: Simulation) -> tuple[int, int]:
    now = sim.state.loop_now
    assert now is not None
    return now[1].n, now[1].left


def _on_to(sim: Simulation, n: int, left: int = 2) -> Simulation:
    """Scene after scene, up to this one of that time."""
    while _at(sim) != (n, left):
        assert sim.state.story is not None, "the story is over"
        sim = _next(sim)
    return sim


def _close(sim: Simulation, steps: Steps) -> Simulation:
    for beat, way in steps:
        assert beat in {b.id for _, b in due_beats(sim.state, sim.rules.data)}
        result = _call(sim, beat, way)
        assert result.accepted, result.reason
        sim = _next(sim)
    return sim


def _fell(sim: Simulation) -> Simulation:
    """The story's own foe is met at its strength, and the first of it dies."""
    group = foes_in(from_level(FOE.strength, max(sim.state.steps, 1)), max(sim.state.tier, 1))
    all_ = [(threat, tier) for threat, tier, n in group for _ in range(n)]
    foes = [
        {
            "name": f"Pale length {n}" if n else "Long thing",
            "threat": threat,
            "tier": tier,
            "creature": FOE.creature,
        }
        for n, (threat, tier) in enumerate(all_)
    ]
    result = apply_tool(sim, "start_fight", {"foes": foes, "reason": "r"})
    assert result.accepted, result.reason
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        sim.emit("foe_hit", {"foe": foe.id, "hits": 1, "damage": foe.hp, "name": foe.name})
    combat._end_exchange(sim, None, 0)
    return _next(sim)


def _ending(sim: Simulation) -> tuple[str | None, bool]:
    assert sim.state.story is None, "the story still runs"
    sim = _next(sim)
    assert not sim.state.in_story_rift
    past = sim.state.stories[STORY.id]
    return past.ending, past.paid


@pytest.mark.parametrize("town", ["cinder_ford", "tallyhouse_of_brannock"])
def test_d264_the_story_comes_near_in_town_from_level_six(town: str) -> None:
    assert _near(town, 5, ("luckiest_man",)) != STORY.id
    assert _near(town, 6, ("luckiest_man",)) == _near(town, 9, ("luckiest_man",)) == STORY.id


HOW: list[tuple[int, str, str | None, str]] = [
    (1, "together", "tell", "sisters"),
    (3, "together", "tell", "sisters"),
    (3, "fight", "tell", "sisters"),
    (4, "together", "tell", "summer"),
    (4, "fight", "tell", "summer"),
    (2, "together", "keep", "supper"),
    (2, "fight", None, "supper"),
    (2, "out", "tell", "road_told"),
    (4, "out", "keep", "road"),
    (2, "rest", "", "evening"),
    (2, "go", "", "kites"),
]


@pytest.mark.parametrize("n, way, then, ending", HOW, ids=[f"{w}-{t or 'none'}-{n}" for n, w, t, _ in HOW])
def test_d264_the_story_is_played_from_its_start_to_its_end(
    n: int, way: str, then: str | None, ending: str
) -> None:
    sim = _on_to(_begun(), n)
    sim = _fell(sim) if way == "fight" else _close(sim, [("ko_dusk", way)])
    assert sim.state.beat_ways["ko_dusk"] == way
    if then != "":
        sim = _close(sim, [("ko_dilly", then)])
    assert _ending(sim) == (ending, True)


def _by_itself(sim: Simulation) -> Simulation:
    while sim.state.story is not None:
        sim = _next(sim)
    return sim


def _leaves(sim: Simulation) -> Simulation:
    """In the last pass, for good: refused once, until the player has heard that there is no other."""
    sim = _next(_on_to(sim, LOOP.passes, LOOP.turns))
    assert apply_tool(sim, "leave_rift", {"reason": "r"}).accepted
    return _next(sim)


@pytest.mark.parametrize("last", [_by_itself, _leaves])
def test_d264_the_last_time_goes_by(last: Callable[[Simulation], Simulation]) -> None:
    assert _ending(last(_begun(set()))) == ("dark", True)


def test_d264_the_one_who_remembers_can_make_it_the_last_time() -> None:
    sim = _on_to(_begun(), 2, 1)
    sim = _close(sim, [("ko_granny", "stop")])
    assert _at(sim) == (2, 2)  # Two scenes are left to act in, whatever the hour was.
    assert _ending(_by_itself(sim)) == ("dark", True)


def test_d264_leaving_them_to_their_last_time_is_another_ending() -> None:
    sim = _close(_on_to(_begun(), 2, 5), [("ko_granny", "stop"), ("ko_dusk", "go")])
    assert _ending(sim) == ("last_kites", True)


@pytest.mark.parametrize("way", ["try", "please"])
def test_d264_a_settled_word_with_her_leaves_every_time_to_come(way: str) -> None:
    sim = _close(_on_to(_begun(), 2, 5), [("ko_granny", way)])
    sim = _on_to(sim, LOOP.passes)
    assert _ending(_close(sim, [("ko_dusk", "together"), ("ko_dilly", "tell")])) == ("summer", True)


NEEDS = [("together", {"alone"}), ("rest", {"turns", "dilly"}), ("go", {"turns"})]


@pytest.mark.parametrize("way, needs", NEEDS, ids=[w for w, _ in NEEDS])
def test_d264_a_way_that_needs_a_truth_stays_shut_without_it(way: str, needs: set[str]) -> None:
    for missing in sorted(needs):
        result = _call(_on_to(_begun(TRUTHS - {missing}), 1), "ko_dusk", way)
        assert not result.accepted and missing in result.reason
    assert _call(_on_to(_begun(needs), 1), "ko_dusk", way).accepted


def test_d264_with_nothing_found_the_story_can_still_end_well() -> None:
    for way in ("out", "fight"):
        sim = _on_to(_begun(set()), 2)
        sim = _fell(sim) if way == "fight" else _close(sim, [("ko_dusk", way)])
        refused = _call(sim, "ko_dilly", "tell")
        assert not refused.accepted and "dilly" in refused.reason
        assert _ending(_close(sim, [("ko_dilly", "keep")])) == ("supper" if way == "fight" else "road", True)


def test_d264_the_evening_is_asked_for_where_it_must_be() -> None:
    noon = _on_to(_begun(), 2, 5)
    for way in ("together", "rest"):
        assert not _call(noon, "ko_dusk", way).accepted
    assert "ko_dusk" not in noon.state.beats
    assert apply_tool(noon, "leave_rift", {"reason": "r"}).accepted
    outside = _next(noon)
    assert not _call(outside, "ko_dusk", "out").accepted
    assert _ending(_close(outside, [("ko_dusk", "go")])) == ("kites", True)


FATES = {
    "evening": ("rest", "live", "lost"),
    "kites": ("go", "lost", "lost"),
    "road": ("out", "live", "live"),
    "dark": (None, "live", "lost"),  # The last time goes by.
    "let_go": (None, "lost", "lost"),
}


@pytest.mark.parametrize("ending", list(FATES))
def test_d264_what_becomes_of_them_all(ending: str) -> None:
    way, keeper, guest = FATES[ending]
    sim = _on_to(_begun(), 2)
    ids = {}
    for who in (KEEPER, next(p for p in STORY.people if not p.remembers)):
        told = {"name": who.name, "role": "guest", "tier": 0, "disposition": "neutral", "reason": "r"}
        met = apply_tool(sim, "introduce_npc", told)
        assert met.accepted, met.reason
        ids[who.name] = next(n.id for n in sim.state.npcs if n.name == who.name)
    sim = _next(sim)
    if ending == "let_go":
        stories.offer(sim, STORY.id, leave=True)
        stories.answer(sim, yes=False)
    elif way is None:
        sim = _next(_by_itself(sim))
        assert sim.state.stories[STORY.id].ending == ending
    else:
        sim = _close(sim, [("ko_dusk", way), *([("ko_dilly", "keep")] if way == "out" else [])])
        sim = _next(sim)
    gone = {n.id: n.away for n in sim.state.npcs}
    assert [("lost" if gone[i] else "live") for i in ids.values()] == [keeper, guest]


def test_d264_let_go_it_pays_nothing() -> None:
    sim = _on_to(_begun(), 2, 4)
    stories.offer(sim, STORY.id, leave=True)
    stories.answer(sim, yes=False)
    past = sim.state.stories[STORY.id]
    assert past.result == "left" and not past.paid and not sim.state.in_story_rift


def test_d264_every_way_and_ending_leaves_its_own_mark() -> None:
    ways = [w for b in STORY.beats for w in b.ways]
    assert len(STORY.beats) == 4 and len(ways) == 10 and len(STORY.endings) == 9
    assert len({k for w in ways for k in w.effects.flags}) == len(ways)
    assert len({e.place.text for e in STORY.endings}) == len({e.shown for e in STORY.endings}) == 9
    assert all(b.proof != "roll" for b in STORY.beats)


def test_d264_the_best_ending_gives_its_title() -> None:
    sim = _close(_on_to(_begun(), 2), [("ko_dusk", "together"), ("ko_dilly", "tell")])
    stories.begin(sim)
    stories.settle(sim)
    assert list(sim.claims) == ["tillowbys_own"]
