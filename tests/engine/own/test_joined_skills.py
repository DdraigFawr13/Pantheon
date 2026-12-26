"""The first 19 joined skills, one test or more each (docs/specs/affinity-own.md, "Joined skills" and J5;
MP3.S11, D-199). The canon skills are used as they are, with no path carried unless the test says so."""

from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import binding
from pantheon.engine.own.parts import note
from pantheon.engine.state import AWAY
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import Skill
from tests.engine.own.test_shadow import TWO, hidden, the
from tests.engine.test_magic import DATA, HOUND, WOLF, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
THREE = (*TWO, {**WOLF, "threat": "elite"})
JOINED = {s.id: s for s in DATA.skills if s.joins is not None}
FIRST = (
    *(
        "blinding_gust",
        "scatter_seeds",
        "frozen_lightning",
        "electrify_water",
        "molten_blade",
        "molten_floor",
    ),
    *("deadly_frost", "healing_rain", "wall_of_roots", "blood_hunt", "ghost_pack", "cruel_mirror"),
    *("second_dawn", "shadow_ambush", "pin_in_place", "haunting_tune", "spirit_choir", "life_harvest"),
    "chain_two_foes",
)


def ready(sim: Simulation) -> Simulation:
    sim.state.cooldowns.clear()
    return sim


def use(sim: Simulation, skill: str, target: str = "f1", intent: str = "strike") -> dict[str, Any]:
    """The skill as its form is used, with every foe about to do `intent`."""
    form = JOINED[skill].form
    how = {"move": "flee", "ward": "guard", "guard": "guard"}.get(str(form), "attack")
    aim = {"target": target} if how == "attack" else {}
    return move(armed(ready(sim), intent), move=how, skill=skill, **aim)


def put(sim: Simulation, foe: int, condition: str, turns: int) -> None:
    apply_condition(sim, the(sim).foes[foe], condition, turns)


def marks(done: dict[str, Any]) -> list[tuple[str, str, int]]:
    return [(c["foe"], c["condition"], c["exchanges"]) for c in of(done["events"], "condition_applied")]


def wound(sim: Simulation, percent: int) -> int:
    """Bring the character to this share of its HP."""
    sim.state.wounds = sim.state.max_hp - sim.state.max_hp * percent // 100
    return sim.state.hp


def healed(done: dict[str, Any]) -> int:
    return sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal")


def share(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


def lost(done: dict[str, Any], foe: str, source: str = "own") -> int:
    hits = of(done["events"], "foe_hit")
    return sum(h["hits"] for h in hits if h["foe"] == foe and h.get("source") == source)


def test_the_first_ones_are_all_here() -> None:
    assert set(FIRST) <= set(JOINED)
    pairs = [frozenset(s.affinities) for s in JOINED.values()]
    assert len(set(pairs)) == len(pairs)


@pytest.mark.parametrize("skill", FIRST)
def test_each_works_with_no_path_and_on_a_miss(force: Any, skill: str) -> None:
    for outcome in (HIT, MISS):
        force(outcome)
        sim = facing(skill, foes=THREE)
        assert own_paths.carried(sim.state, DATA) == []
        assert use(sim, skill)["result"]["summary"]
        assert sim.state.cooldowns[skill] > 0


def test_blinding_gust(force: Any) -> None:
    force(HIT)
    sim = facing("blinding_gust", foes=TWO)
    done = use(sim, "blinding_gust")
    assert marks(done) == [("f1", "blinded", 1), ("f2", "blinded", 1)] and not hidden(sim)
    assert "gets away" not in done["result"]["summary"]  # A step: the fight goes on.
    sim = facing("blinding_gust", "slip_away", foes=TWO)
    use(sim, "blinding_gust")
    assert hidden(sim)


def test_scatter_seeds(force: Any) -> None:
    force(HIT)
    sim = facing("scatter_seeds", foes=THREE)
    put(sim, 0, "chilled", 5)
    put(sim, 0, "sundered", 9)
    done = use(sim, "scatter_seeds")
    assert marks(done) == [
        *[(f, c, 2) for f in ("f2", "f3") for c in ("chilled", "sundered")],
        ("f1", "bleeding", 1),
    ]
    sim = facing("scatter_seeds", foes=TWO)
    assert marks(use(sim, "scatter_seeds")) == [("f2", "bleeding", 1), ("f1", "bleeding", 1)]


def test_scatter_seeds_cannot_lock_the_others(force: Any) -> None:
    force(HIT)
    sim = facing("scatter_seeds", foes=TWO)
    put(sim, 1, "held", 1)
    put(sim, 0, "held", 3)
    assert marks(use(sim, "scatter_seeds")) == [("f1", "bleeding", 1)]


def test_frozen_lightning(force: Any) -> None:
    force(HIT)
    plain = struck(use(facing("frozen_lightning", foes=THREE), "frozen_lightning"))
    for condition in ("chilled", "held"):
        sim = facing("frozen_lightning", foes=THREE)
        put(sim, 0, condition, 3)
        put(sim, 2, condition, 3)
        done = use(sim, "frozen_lightning")
        assert lost(done, "f3") == 1 and lost(done, "f2") == 0
        assert struck(done) > plain
    sim = facing("frozen_lightning", foes=THREE)
    note(sim, "cold", 1, the(sim).foes[1])  # The path's own cold.
    done = use(sim, "frozen_lightning")
    assert struck(done) == plain and (lost(done, "f2"), lost(done, "f3")) == (1, 0)


def test_only_frozen_lightning_reads_the_cold_so(force: Any) -> None:
    force(HIT)
    bare, with_it = facing("rime_dart"), facing("rime_dart", "frozen_lightning")
    for sim in (bare, with_it):
        put(sim, 0, "chilled", 3)
    assert struck(attack(bare, "rime_dart")) == struck(attack(with_it, "rime_dart"))


def test_only_life_harvest_reaps(force: Any) -> None:
    force(HIT)
    bare, with_it = facing("rime_dart"), facing("rime_dart", "life_harvest")
    for sim in (bare, with_it):
        put(sim, 0, "withered", 3)
    assert struck(attack(bare, "rime_dart")) == struck(attack(with_it, "rime_dart"))


def test_electrify_water(force: Any) -> None:
    force(HIT)
    sim = facing("electrify_water", foes=TWO)
    before = sim.state.hp
    assert marks(use(sim, "electrify_water")) == [("f1", "held", 2), ("f2", "held", 2)]
    assert sim.state.hp == before  # Nobody swings this turn,
    attack(sim)
    assert sim.state.hp == before  # nor the next,
    assert marks(use(sim, "electrify_water")) == []  # and none is stopped again so soon.
    assert sim.state.hp < before


def test_molten_blade(force: Any) -> None:
    force(HIT)
    sim = facing("molten_blade", hits=20)
    done = use(sim, "molten_blade")
    assert marks(done) == [("f1", "burning", 2)] and lost(done, "f1", "burning") == 1
    for _ in range(4):  # The metal sets as the fire goes out, for the fight (MF16.S13b).
        attack(sim)
    assert the(sim).foes[0].conditions["sundered"] > 0


def test_molten_floor(force: Any) -> None:
    force(HIT)
    sim = facing("molten_floor", foes=TWO)
    armed(sim)
    the(sim).foes[1].intent = "guard"
    done = move(sim, move="guard", skill="molten_floor")
    assert marks(done) == [] and lost(done, "f2") == 1 and lost(done, "f1") == 0  # Who stands still sinks.


def test_deadly_frost(force: Any) -> None:
    force(HIT)
    sim = facing("deadly_frost")
    assert {(c, n) for _, c, n in marks(use(sim, "deadly_frost"))} == {("withered", 3), ("held", 2)}
    assert not the(sim).foes[0].own.get("frozen")
    path = next(t for t in DATA.own_things if t.id == "cold")
    sim = facing("deadly_frost", path.skills[0])
    assert "cold" in own.running(sim.state, DATA)
    done = use(sim, "deadly_frost")
    assert the(sim).foes[0].own.get("frozen") and "freezes" in done["result"]["summary"]
    assert ("f1", "withered", 3) in marks(done)


def test_healing_rain(force: Any) -> None:
    force(HIT)
    sim = facing("healing_rain")
    wound(sim, 50)
    assert healed(use(sim, "healing_rain")) == share(sim, 10)


def test_wall_of_roots(force: Any) -> None:
    force(HIT)
    sim = facing("wall_of_roots", foes=TWO)
    armed(sim)
    the(sim).foes[1].intent = "guard"
    done = move(sim, move="guard", skill="wall_of_roots")
    assert marks(done) == [("f1", "held", 2)]  # Who swung; the swing itself came.
    assert the(sim).foes[0].conditions["held"] == 1
    assert "Wall of Roots: +15 defence" in str(own.chips(sim.state, DATA))
    assert the(sim).foes[1].conditions.get("held", 0) == 0
    armed(sim)  # f2 swings now, but the wall was for that turn alone.
    assert marks(move(sim, move="attack", target="f1")) == []


def test_blood_hunt(force: Any) -> None:
    force(HIT)
    sim = facing("blood_hunt")
    wound(sim, 50)
    done = use(sim, "blood_hunt")
    plain = struck(done)
    assert healed(done) == share(sim, 6)
    sim = facing("blood_hunt")
    put(sim, 0, "bleeding", 1)
    assert struck(use(sim, "blood_hunt")) - lost(done, "f1", "bleeding") >= plain + 1
    force(MISS)
    sim = facing("blood_hunt")
    wound(sim, 50)
    assert healed(use(sim, "blood_hunt")) == 0


def test_ghost_pack(force: Any) -> None:
    force(HIT)
    sim = facing("ghost_pack", foes=TWO)
    done = use(sim, "ghost_pack")
    assert lost(done, "f2") == 0 and "Ghost Pack: 2 turns" in own.chips(sim.state, DATA)
    ready(sim)
    assert no(armed(sim), "fight_move", move="guard", stat="resolve", skill="ghost_pack") == (
        "the pack is already here"
    )
    taken = [lost(attack(sim), "f2") for _ in range(3)]
    assert taken == [1, 1, 0] and not any("Ghost" in c for c in own.chips(sim.state, DATA))
    use(sim, "ghost_pack")  # Again.


def test_the_ghost_pack_can_win_the_fight(force: Any) -> None:
    force(HIT)
    sim = facing("ghost_pack", hits=1)
    use(sim, "ghost_pack")
    done = move(armed(sim), move="guard")
    assert lost(done, "f1") == 1 and of(done["events"], "fight_ended")


def test_cruel_mirror(force: Any) -> None:
    force(HIT)
    sim = facing("cruel_mirror")
    before = sim.state.hp
    assert set(marks(use(sim, "cruel_mirror"))) == {("f1", "frightened", 2), ("f1", "confused", 3)}
    attack(sim)
    assert sim.state.hp == before
    left = the(sim).foes[0].conditions
    assert left.get("frightened", 0) == 0 and left["confused"] == 1  # It strays when the fright is over.


@pytest.mark.parametrize(("at", "percent"), [(60, 8), (31, 8), (29, 25)])
def test_second_dawn(force: Any, at: int, percent: int) -> None:
    force(HIT)
    sim = facing("second_dawn")
    wound(sim, at)
    assert healed(use(sim, "second_dawn")) == share(sim, percent)


def test_shadow_ambush(force: Any) -> None:
    force(HIT)
    sim = facing("shadow_ambush", "slip_away")
    done = use(sim, "shadow_ambush", intent="guard")
    assert struck(done) > 0 and hidden(sim)
    more = use(sim, "shadow_ambush")  # From hiding: it is spent, and you are hidden again.
    assert "From hiding" in more["result"]["summary"] and hidden(sim)
    sim = facing("shadow_ambush")
    use(sim, "shadow_ambush")
    assert not hidden(sim)


def test_pin_in_place(force: Any) -> None:
    force(HIT)
    sim = facing("pin_in_place")
    put(sim, 0, "chilled", 2)
    put(sim, 0, "withered", 5)
    done = use(sim, "pin_in_place")
    assert set(marks(done)) == {("f1", "held", 2), ("f1", "chilled", 4), ("f1", "withered", 6)}
    sim = facing("pin_in_place")
    put(sim, 0, "frightened", 2)
    assert marks(use(sim, "pin_in_place")) == []  # A mark that stops the foe is never made longer.


def test_haunting_tune(force: Any) -> None:
    force(HIT)
    sim = facing("haunting_tune", foes=TWO, hits=20)
    done = use(sim, "haunting_tune")
    assert marks(done) == [("f1", "confused", 2)]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"haunting tune": 2}
    done = move(armed(sim, "guard"), move="guard")
    assert lost(done, "f1") == 0
    done = move(armed(sim, "guard"), move="guard")
    assert lost(done, "f1") == 1 and marks(done) == [("f2", "confused", 2)]
    assert [f.own.get("tune") for f in the(sim).foes] == [None, 2]
    assert lost(move(armed(sim, "guard"), move="guard"), "f2") == 0
    done = move(armed(sim, "guard"), move="guard")
    assert lost(done, "f2") == 1 and the(sim).foes[0].own["tune"] == 2  # And back.


def test_the_tune_ends_with_no_other_foe(force: Any) -> None:
    force(HIT)
    sim = facing("haunting_tune", hits=20)
    use(sim, "haunting_tune")
    lost_each = [lost(move(armed(sim, "guard"), move="guard"), "f1") for _ in range(4)]
    assert lost_each == [0, 1, 0, 0] and not the(sim).foes[0].own.get("tune")


def test_the_tune_moves_on_from_a_foe_it_fells(force: Any) -> None:
    force(HIT)
    sim = facing("haunting_tune", foes=(BRUTE, HOUND))
    note(sim, "tune", 1, the(sim).foes[0])
    the(sim).foes[0].hits_left = 1
    done = move(armed(sim, "guard"), move="guard")
    assert lost(done, "f1") == 1 and the(sim).foes[1].own["tune"] == 2


def test_the_tune_waits_in_a_foe_out_of_reach(force: Any) -> None:
    force(HIT)
    sim = facing("haunting_tune", foes=TWO, hits=20)
    use(sim, "haunting_tune")
    put(sim, 0, "away", 3)
    move(armed(sim, "guard"), move="guard")
    assert the(sim).foes[0].own["tune"] == 2


def test_spirit_choir(force: Any) -> None:
    force(HIT)
    sim = facing("spirit_choir")
    wound(sim, 40)
    hp = sim.state.hp
    use(sim, "spirit_choir", intent="guard")
    assert "Spirit Choir: +15 attack" in str(own.chips(sim.state, DATA))
    for _ in range(4):
        move(armed(sim, "guard"), move="guard")
    assert sim.state.hp == hp + 3 * share(sim, 2)


def test_life_harvest(force: Any) -> None:
    force(HIT)
    for left, percent in ((1, 16), (9, 0)):
        sim = facing("life_harvest", foes=TWO, hits=left)
        wound(sim, 40)
        assert healed(use(sim, "life_harvest")) == (share(sim, percent) if percent else 0)
    plain = struck(use(facing("life_harvest"), "life_harvest"))
    for condition, more in (("withered", 1), ("bleeding", 1), ("chilled", 0)):
        sim = facing("life_harvest")
        put(sim, 0, condition, 1)
        done = use(sim, "life_harvest")
        assert struck(done) - lost(done, "f1", "bleeding") == plain + more


def test_chain_two_foes(force: Any) -> None:
    """The hit goes through its own tie; the third foe is left out, and no path means no knot."""
    force(HIT)
    sim = facing("chain_two_foes", foes=THREE, hits=20)
    done = use(sim, "chain_two_foes")
    assert marks(done) == [("f1", "sundered", 2), ("f2", "sundered", 2)]
    assert lost(done, "f2", "tie") == 1 and lost(done, "f3", "tie") == 0
    assert the(sim).tie and the(sim).tie.foes == ["f1", "f2"] and not the(sim).counts.get("knot")
    force(MISS)
    sim = facing("chain_two_foes", foes=TWO)
    assert marks(use(sim, "chain_two_foes")) == [] and the(sim).tie is None


def test_chain_two_foes_when_one_falls_or_is_alone(force: Any) -> None:
    force(HIT)
    sim = facing("chain_two_foes", foes=TWO, hits=20)
    the(sim).foes[0].hits_left = 1
    assert marks(use(sim, "chain_two_foes")) == [("f2", "sundered", 2)]
    sim = facing("chain_two_foes", hits=20)
    assert marks(use(sim, "chain_two_foes")) == [("f1", "sundered", 2)] and the(sim).tie is None


def test_chain_two_foes_leaves_the_foe_of_an_older_tie(force: Any) -> None:
    """Its own tie replaces that one. With the other foe out of reach it makes none, so it sunders one."""
    force(HIT)
    sim = facing("chain_two_foes", "tie_together", foes=THREE, hits=20)
    move(armed(sim), move="attack", skill="tie_together", target="f2")
    assert the(sim).tie and the(sim).tie.foes == ["f2", "f1"]
    assert marks(use(sim, "chain_two_foes", "f3")) == [("f1", "sundered", 2), ("f3", "sundered", 2)]
    assert the(sim).tie.foes == ["f3", "f1"]
    sim = facing("chain_two_foes", "tie_together", foes=TWO, hits=20)
    move(armed(sim), move="attack", skill="tie_together", target="f1")
    put(sim, 1, AWAY, 3)
    assert marks(use(sim, "chain_two_foes")) == [("f1", "sundered", 2)]


@pytest.mark.parametrize(("before", "after"), [(0, 2), (1, 2), (2, 3), (3, 3)])
def test_chain_two_foes_tightens_the_knot(
    force: Any, monkeypatch: pytest.MonkeyPatch, before: int, after: int
) -> None:
    """To 2, or 1 more; the pull of its own hit adds the path's 1 at the end of the turn, turned off here."""
    force(HIT)
    sim = facing("tighten_the_knot", "chain_two_foes", foes=TWO, hits=20)
    sim.emit("count_changed", {"count": "knot", "to": before, "tag": "set by the test"})
    with monkeypatch.context() as m:
        m.setattr(binding.Knot, "end", lambda *_: None)
        use(sim, "chain_two_foes")
        assert the(sim).counts["knot"] == after
    sim = facing("tighten_the_knot", "chain_two_foes", foes=TWO, hits=20)
    use(sim, "chain_two_foes")
    assert the(sim).counts["knot"] == 3
    sim = facing("tighten_the_knot", "chain_two_foes", hits=20)
    use(sim, "chain_two_foes")  # A foe alone is tied to nobody.
    assert not the(sim).counts.get("knot")


PATHS = [(s, t) for s in FIRST for t in DATA.own_things if t.affinity in JOINED[s].affinities]


@pytest.mark.parametrize(("skill", "path"), PATHS, ids=[f"{s}-{t.id}" for s, t in PATHS])
def test_each_works_beside_every_path_of_its_affinities(force: Any, skill: str, path: Any) -> None:
    force(HIT)
    sim = facing(path.skills[0], skill, foes=THREE)
    assert path.id in own.running(sim.state, DATA)
    for _ in range(2):
        use(sim, skill) if skill != "ghost_pack" or not the(sim).own.get("pack") else attack(sim)


def test_skills_name_a_path_they_lean_on() -> None:
    def leans(s: Skill) -> str | None:
        return s.leans

    assert {s: leans(JOINED[s]) for s in FIRST if leans(JOINED[s])} == {
        "blinding_gust": "hidden",
        "deadly_frost": "cold",
        "shadow_ambush": "hidden",
    }
