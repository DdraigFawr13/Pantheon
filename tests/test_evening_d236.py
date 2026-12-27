"""MF11.S6 (D-234, D-236): the grand evening, canon's third written story.

Its text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from itertools import permutations, product

import pytest

from pantheon.engine import stories
from pantheon.engine.arcs import due_beats
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from tests.conftest import WORLD
from tests.engine.test_tools import sworn

assert WORLD.data is not None and WORLD.data.stories is not None
DATA, PACE = WORLD.data, WORLD.data.stories
STORY = next(a for a in DATA.arcs if a.id == "river_betrothal")
TRUTHS = {t.id for t in STORY.truths}
NED, PAIR, DANCE, UNCLE = "rb_ned", "rb_pair", "rb_dance", "rb_humphrey"


def _next(sim: Simulation) -> Simulation:
    stories.begin(sim)
    stories.settle(sim)
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _open(sim: Simulation) -> set[str]:
    return {b.id for _, b in due_beats(sim.state, sim.rules.data)}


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


def _tell(sim: Simulation, beat: str, way: str | None) -> str:
    """Close a step on the player's own words, or as failed with no way; why it was refused, or nothing."""
    told = {"beat_id": beat, "outcome": "done" if way else "failed", "reason": "r"}
    if way:
        sim.said = "I have made up my mind"
        told |= {"way": way, "chosen": "made up my mind"}
    return apply_tool(sim, "record_beat", told).reason or ""


def _close(sim: Simulation, beat: str, way: str | None) -> Simulation:
    assert _tell(sim, beat, way) == ""
    return _next(sim)


def _happens(sim: Simulation, beat: str) -> Simulation:
    assert apply_tool(sim, "record_beat", {"beat_id": beat, "outcome": "done", "reason": "r"}).accepted
    return _next(sim)


def _until(sim: Simulation, beat: str) -> Simulation:
    """Turns go by, with nothing done, until this step has come."""
    for _ in range(6):
        if beat in _open(sim):
            return sim
        sim = _next(sim)
    raise AssertionError(f"{beat} never came")


def _last_dance(sim: Simulation) -> Simulation:
    """The evening as far as its last dance, with the last three choices open."""
    sim = _close(_until(_happens(sim, "rb_welcome"), NED), NED, "both")
    sim = _until(_happens(_until(sim, "rb_toast"), "rb_toast"), DANCE)
    return sim


@pytest.mark.parametrize("town", ["cinder_ford", "tallyhouse_of_brannock"])
def test_d236_the_evening_comes_near_in_town_once_it_is_its_turn(town: str) -> None:
    def near(level: int, place: str = town) -> str | None:
        base = sworn()
        data = DATA.model_copy(update={"arcs": (STORY,)})
        state = base.state.model_copy(update={"place": place, "level": level}, deep=True)
        sim = Simulation(state, base.rng, Rules(data, base.rules.flag_setters), PACE.first_turn)
        stories.settle(sim)
        return sim.state.story_near.id if sim.state.story_near else None

    assert near(5) == STORY.id
    assert near(4) is None and near(5, "rooks_road") is None


def test_d236_the_evening_goes_on_by_itself() -> None:
    """Two free turns after the welcome and after the second asking, three between the toast and the dance."""
    sim = _begun(set())
    assert _open(sim) == {"rb_welcome"}
    came = {}
    for beat, before, way in (
        (NED, "rb_welcome", None),
        ("rb_toast", NED, "both"),
        (DANCE, "rb_toast", None),
    ):
        closed = sim.turn
        sim = _close(sim, before, way) if way else _happens(sim, before)
        sim = _until(sim, beat)
        came[beat] = sim.turn - closed - 1  # Settled at the end of the turn before.
    assert came == {NED: 2, "rb_toast": 2, DANCE: 3}
    assert _open(sim) == {PAIR, DANCE} and sim.state.day == 0


def test_d236_the_evenings_floor_can_be_settled_as_soon_as_everybody_knows() -> None:
    sim = _close(_until(_happens(_begun(), "rb_welcome"), NED), NED, "tell")
    assert DANCE not in _open(sim)
    sim = _close(sim, UNCLE, "show")
    assert DANCE in _open(sim)
    sim = _close(_close(sim, DANCE, "clear"), PAIR, "part")
    sim = _next(_happens(_until(sim, "rb_toast"), "rb_toast"))
    assert sim.state.stories[STORY.id].ending == "parted"


PAIRS = {"wed": "wedding", "part": "parted", "ruin": "uproar", "stand": "betrothed", None: "betrothed"}


def _ending(pair: str | None, dance: str | None, uncle: str | None) -> str:
    gone = uncle in ("show", "send")
    if dance is None:
        return "drowned" if gone else "drowned_keeper"
    if gone:
        return PAIRS[pair]
    return {"ruin": "keeper", "wed": "wedding_watched", "part": "parted_watched"}.get(pair or "", "at_peace")


@pytest.mark.parametrize("uncle", ["show", "send", "let_be", None])
def test_d236_every_way_through_the_evening_ends_as_written(uncle: str | None) -> None:
    start = _last_dance(_begun())
    assert _open(start) == {PAIR, DANCE, UNCLE}
    for pair, dance in product(PAIRS, ("clear", "mend", "pull_out", None)):
        for order in permutations(((PAIR, pair), (DANCE, dance), (UNCLE, uncle))):
            sim = Simulation(start.state, start.rng, start.rules, start.turn)
            for beat, way in order:
                assert sim.state.story is not None
                sim = _close(sim, beat, way)
            assert not sim.state.stories[STORY.id].paid
            sim = _next(sim)  # The scene that tells the end.
            past = sim.state.stories[STORY.id]
            assert (past.ending, past.paid) == (_ending(pair, dance, uncle), True), order
            assert sim.state.day == 0


@pytest.mark.parametrize(
    "beat, way, needs",
    [
        (PAIR, "wed", "both_unwilling"),
        (PAIR, "part", "both_unwilling"),
        (DANCE, "mend", "the_floor"),
        (UNCLE, "show", "the_uncle"),
        (UNCLE, "send", "the_uncle"),
    ],
)
def test_d236_a_way_of_the_evening_waits_for_its_truth(beat: str, way: str, needs: str) -> None:
    sim = _last_dance(_begun(TRUTHS - {needs}))
    if beat == UNCLE:
        sim = _close(sim, DANCE, "clear")
    assert needs in _tell(sim, beat, way)
    assert apply_tool(sim, "find_truth", {"truth": needs, "clue": 2}).accepted
    assert _tell(sim, beat, way) == ""


def test_d236_with_nothing_found_the_evening_still_ends() -> None:
    sim = _last_dance(_begun(set()))
    sim = _close(_close(_close(sim, DANCE, "pull_out"), PAIR, "ruin"), UNCLE, "let_be")
    assert sim.state.stories[STORY.id].ending == "keeper"


def test_d236_every_way_of_the_evening_leaves_its_own_mark() -> None:
    ways = [w for b in STORY.beats for w in b.ways]
    assert len({k for w in ways for k in w.effects.flags}) == len(ways)
    assert len({e.place.text for e in STORY.endings}) == len(STORY.endings)
    assert all(b.expires is None and b.proof != "roll" for b in STORY.beats)


def test_d236_the_evenings_own_foes_are_never_weak() -> None:
    foe = {"name": f"{STORY.foes[0].called[0]}", "person": True, "tier": 1}
    weak = apply_tool(_begun(), "start_fight", {"reason": "r", "foes": [{**foe, "threat": "minion"}]})
    assert not weak.accepted and "how strong its own foes are" in weak.reason
    strong = apply_tool(_begun(), "start_fight", {"reason": "r", "foes": [{**foe, "threat": "elite"}]})
    assert strong.accepted, strong.reason
