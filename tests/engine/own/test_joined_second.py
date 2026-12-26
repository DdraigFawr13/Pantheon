"""The second 20 joined skills (docs/specs/affinity-own.md, MP3.S12, D-199). Each does its line,
what touches a path is done only while that path runs, and no worst case breaks a fight. ENG-01, ENG-02."""

from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import joined, joined_new, joined_second
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_beast import enraged, frenzy, healed, part
from tests.engine.own.test_flame import THREE, heat
from tests.engine.own.test_iron import hammered, metal
from tests.engine.own.test_light import marks, show, weak
from tests.engine.own.test_shadow import TWO, hidden, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
ROWS = {s.id: s for s in DATA.skills}
STANDS = {**HOUND, "threat": "elite"}


def cast(sim: Simulation, skill: str, how: str = "guard", intent: str = "strike") -> dict[str, Any]:
    """A ward, a guard or a move of one of these, with every foe about to strike and all of it ready."""
    sim.state.cooldowns.clear()
    return move(armed(sim, intent), move=how, skill=skill)


def again(sim: Simulation) -> Simulation:
    sim.state.cooldowns.clear()
    sim.state.wounds = 0
    return sim


def stock(sim: Simulation, count: str) -> int:
    return the(sim).counts.get(count, 0)


def give(sim: Simulation, count: str, n: int) -> Simulation:
    sim.emit("count_changed", {"count": count, "to": n, "tag": "set by the test"})
    return sim


# Fire, water and frost --------------------------------------------------------------------------------------


def test_burning_gale(force: Any) -> None:
    force(HIT)
    sim = facing("heat_burst", "burning_gale", foes=THREE)
    done = attack(sim, "burning_gale")
    assert struck(done) >= 1 and marks(done) == [(f, "burning", 2) for f in ("f1", "f2", "f3")]
    assert heat(sim) == 1  # As any clean Flame hit.
    alone = facing("burning_gale", foes=THREE)
    assert len(marks(attack(alone, "burning_gale"))) == 3 and heat(alone) == 0
    force(MISS)
    assert marks(attack(again(sim), "burning_gale")) == []


def test_water_the_seed(force: Any) -> None:
    force(HIT)
    sim = facing("plant_a_seed", "recall_the_tide", "water_the_seed", hits=30)
    give(give(sim, "seed", 1), "tide", 2)
    cast(sim, "water_the_seed")
    assert (stock(sim, "seed"), stock(sim, "tide")) == (
        4,
        1,
    )  # Not doubled once; 1 water is out.
    cast(sim, "water_the_seed")
    assert stock(sim, "seed") == 8 == DATA.counts["seed"].max
    bare = give(facing("plant_a_seed", "water_the_seed", hits=30), "seed", 1)
    cast(bare, "water_the_seed")
    assert (stock(bare, "seed"), stock(bare, "tide")) == (4, 0)  # No tide runs.
    none = facing("plant_a_seed", "water_the_seed", hits=30)
    cast(none, "water_the_seed")
    assert stock(none, "seed") == 0


def test_frozen_shadow(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "frozen_shadow", foes=TWO)
    done = attack(sim, "frozen_shadow")
    assert marks(done) == [("f1", "held", 2)] and hidden(sim)
    sim.state.cooldowns.clear()
    assert marks(attack(sim, "frozen_shadow")) == []  # Not twice in three exchanges.
    assert hidden(sim)  # It spent the hiding, and hid the character again.
    alone = facing("frozen_shadow", foes=TWO)
    assert len(marks(attack(alone, "frozen_shadow"))) == 1 and not hidden(alone)


def test_ice_lens(force: Any) -> None:
    force(HIT)

    def lens(sim: Simulation) -> list[bool]:
        attack(again(sim), "ice_lens")
        return weak(sim)

    sim = facing("reveal_weakness", "ice_lens", foes=(BRUTE, STANDS, STANDS), hits=30)
    sim.emit("condition_applied", {"foe": "f2", "name": "x", "condition": "chilled", "exchanges": 3})
    assert lens(sim) == [True, True, False]  # The one it hit, as any Light hit, and the cold one.
    assert lens(sim) == [False, True, False]  # The one it hit is not cold, and its weak spot was used.
    show(sim, "f1").emit("own_changed", {"key": "cold", "to": 1, "foe": "f1"})
    done = attack(again(sim), "ice_lens")
    assert struck(done) == 2 and weak(sim) == [True, True, False]  # A cold one shows another.
    attack(again(sim))
    assert weak(sim) == [False, True, False]  # Used, and lit in that one turn only.
    done = attack(again(sim), "ice_lens")
    assert done["result"]["summary"].count("Brute's weak spot shows") == 1
    force(MISS)
    sim = facing("reveal_weakness", "ice_lens", foes=TWO)
    sim.emit("own_changed", {"key": "cold", "to": 1, "foe": "f2"})
    assert lens(sim) == [False, False]
    force(HIT)
    move(armed(again(sim), "guard"), move="attack", target="f1", skill="ice_lens")
    assert weak(sim) == [False, False]  # A guard took it.


def test_the_cold_a_lens_brings_does_not_count(force: Any) -> None:
    """With Frost's path the hit itself chills: that cold came too late for this lens."""
    force(HIT)
    sim = show(facing("reveal_weakness", "deep_chill", "ice_lens", foes=TWO, hits=30), "f1")
    attack(sim, "ice_lens")
    assert the(sim).foes[0].own.get("cold") == 1 and weak(sim) == [False, False]


# Storm, stone and iron --------------------------------------------------------------------------------------


def test_draw_the_lightning(force: Any) -> None:
    force(HIT)
    sim = give(facing("spark_dodge", "draw_the_lightning", foes=TWO, hits=30), "static", 1)
    cast(sim, "draw_the_lightning")
    assert stock(sim, "static") == 3  # One for each foe that struck, and this guard loses none.
    assert "Drawing the lightning: 1 turn" in own.chips(sim.state, DATA)
    move(armed(again(sim)), move="guard")
    assert stock(sim, "static") == min(5, DATA.counts["static"].max)
    assert not [c for c in own.chips(sim.state, DATA) if c.startswith("Drawing")]
    held = stock(sim, "static")
    move(armed(again(sim)), move="guard")
    assert stock(sim, "static") == held - 1  # It is over: a guard loses one again.


def test_draw_the_lightning_draws_nothing_from_a_foe_that_does_not_strike(force: Any) -> None:
    force(HIT)
    sim = give(facing("spark_dodge", "draw_the_lightning", foes=TWO), "static", 1)
    cast(sim, "draw_the_lightning", intent="guard")
    assert stock(sim, "static") == 1
    bare = facing("draw_the_lightning", foes=TWO)
    cast(bare, "draw_the_lightning")
    assert stock(bare, "static") == 0


def test_mudslide(force: Any) -> None:
    force(HIT)
    done = attack(facing("mudslide", foes=TWO), "mudslide")
    assert sorted(marks(done)) == [(f, c, 2) for f in ("f1", "f2") for c in ("chilled", "prone")]


def test_storm_song_with_no_verses(force: Any) -> None:
    force(HIT)
    sim = give(facing("spark_dodge", "storm_song", hits=30), "static", 1)
    cast(sim, "storm_song")
    assert stock(sim, "static") == 2  # One more, and this guard loses none.
    bare = facing("storm_song")
    cast(bare, "storm_song")
    assert stock(bare, "static") == 0


def test_iron_mountain(force: Any) -> None:
    force(HIT)
    sim = facing("hold_firm", "forge_blade", "iron_mountain", hits=30)
    cast(sim, "iron_mountain", intent="guard")
    assert the(sim).own["guards"] == 2 and metal(sim) == 2  # Blow or none.
    move(armed(again(sim), "guard"), move="guard")
    assert the(sim).own["guards"] == 3 and metal(sim) == 2
    cast(sim, "iron_mountain")
    assert the(sim).own["guards"] == 3 and metal(sim) == 3  # The most of each.
    bare = facing("iron_mountain")
    cast(bare, "iron_mountain")
    assert "guards" not in the(bare).own and metal(bare) == 0


def test_iron_in_the_blood(force: Any) -> None:
    force(HIT)
    sim = hammered(facing("forge_blade", "iron_in_the_blood", hits=30), 3)
    done = attack(again(sim), "iron_in_the_blood")
    assert the(sim).own["edge"] == the(sim).own["plate"] == 24
    paid = [e["amount"] for e in of(done["events"], "effect_applied") if "Blood" in str(e.get("reason"))]
    assert paid == [part(sim, 5)]
    assert metal(sim) == 1  # All of it went, and the hit hammered one more.
    assert {"Forged edge: +24", "Forged armour: +24"} <= set(ledger_lines(done["events"], DATA))
    none = facing("forge_blade", "iron_in_the_blood", hits=30)
    done = attack(none, "iron_in_the_blood")
    assert "Iron in the Blood costs" not in done["result"]["summary"] and "edge" not in the(none).own


def test_iron_in_the_blood_never_takes_the_last_hp(force: Any) -> None:
    force(HIT)
    sim = hammered(facing("forge_blade", "iron_in_the_blood", hits=30), 1)
    sim.state.wounds = sim.state.max_hp - 1
    move(armed(sim, "guard"), move="attack", target="f1", skill="iron_in_the_blood")
    assert sim.state.hp == 1 and the(sim).own["edge"] == 8


# Life, death and dread --------------------------------------------------------------------------------------


def test_life_for_life(force: Any) -> None:
    force(HIT)
    for hits, times in ((9, 1), (1, 2)):
        sim = facing("life_for_life", foes=TWO, hits=hits)
        sim.state.wounds = sim.state.max_hp // 2
        done = attack(sim, "life_for_life")
        assert healed(done) == [part(sim, 10 * times)], hits
        assert marks(done) == ([("f1", "withered", 3)] if times == 1 else [])
    force(MISS)
    assert healed(attack(facing("life_for_life"), "life_for_life")) == []


def test_waking_nightmare(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "waking_nightmare", foes=THREE)
    assert marks(attack(sim, "waking_nightmare")) == [("f1", "frightened", 3)]
    sim = facing("slip_away", "waking_nightmare", foes=THREE)
    cast(sim, "slip_away", "flee")
    assert hidden(sim)
    done = attack(sim, "waking_nightmare")
    assert marks(done) == [(f, "frightened", 3) for f in ("f1", "f2", "f3")] and not hidden(sim)
    assert damage(done["events"]) == 0  # None of them strikes.
    force(MISS)
    assert [damage(attack(sim)["events"]) > 0 for _ in range(3)] == [False, False, True]


def test_a_nightmare_that_fells_its_foe_still_shows_you(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "waking_nightmare", foes=TWO, hits=1)
    cast(sim, "slip_away", "flee")
    done = attack(sim, "waking_nightmare")
    assert marks(done) == [("f2", "frightened", 3)] and not hidden(sim)


def fallen(*skills: str) -> Simulation:
    sim = facing(*skills, foes=THREE)
    the(sim).foes[2].hits_left = 0
    return again(sim)


def test_wake_the_fallen(force: Any) -> None:
    force(HIT)
    sim = facing("wake_the_fallen", foes=THREE)
    no(armed(sim), "fight_move", move="guard", stat="intellect", skill="wake_the_fallen")  # None has fallen.
    sim = fallen("wake_the_fallen")
    before = the(sim).foes[0].hits_left
    cast(sim, "wake_the_fallen", intent="guard")
    assert the(sim).body is not None and the(sim).foes[0].hits_left == before
    why = no(again(sim), "fight_move", move="guard", stat="intellect", skill="wake_the_fallen")
    assert "standing beside you already" in str(why)
    force(MISS)
    done = attack(sim)
    assert the(sim).body is None and struck(done) == 1 == before - the(sim).foes[0].hits_left
    attack(again(sim))
    assert the(sim).foes[0].hits_left == before - 1  # Once.


def test_the_fallen_one_may_strike_the_last_foe_down(force: Any) -> None:
    force(MISS)  # A guard that stops everything leaves it no blow to take.
    sim = facing("wake_the_fallen", foes=TWO, hits=1)
    the(sim).foes[1].hits_left = 0
    done = cast(sim, "wake_the_fallen")  # It takes this blow, and strikes in the same turn.
    assert sim.state.fight is None and of(done["events"], "fight_ended")


def test_rise_from_the_ashes(force: Any) -> None:
    force(HIT)
    sim = facing("rise_from_the_ashes", foes=TWO, hits=30)
    sim.state.wounds = sim.state.max_hp - 1
    move(armed(sim, "guard"), move="guard")
    assert sim.state.hp == 1  # Knowing it does nothing.
    done = cast(sim, "rise_from_the_ashes", intent="guard")
    assert "Rise from the Ashes: the next blow that would Down you" in done["result"]["summary"]
    why = no(again(sim), "fight_move", move="guard", stat="intellect", skill="rise_from_the_ashes")
    assert "waiting already" in str(why)
    force(MISS)
    sim.state.wounds = sim.state.max_hp - 1
    done = attack(sim)
    assert not sim.state.downed and sim.state.hp == part(sim, 20)
    assert marks(done) == [("f1", "burning", 2), ("f2", "burning", 2)]
    assert "The character rises from the ashes" in ledger_lines(done["events"], DATA)
    force(HIT)
    why = no(again(sim), "fight_move", move="guard", stat="intellect", skill="rise_from_the_ashes")
    assert "used once a fight" in str(why)
    force(MISS)
    sim.state.wounds = sim.state.max_hp - 1
    attack(sim)
    assert sim.state.downed  # Once a fight.


# Beasts -----------------------------------------------------------------------------------------------------


def test_overgrown_beast(force: Any) -> None:
    force(HIT)
    sim = enraged(facing("build_frenzy", "overgrown_beast", foes=(BRUTE, STANDS), hits=9), 2)
    before = [f.hits_left for f in the(sim).foes]
    armed(sim, "guard").state.fight.foes[1].intent = "strike"
    move(sim, move="guard", skill="overgrown_beast")
    assert [f.hits_left for f in the(sim).foes] == [before[0], before[1] - 1]  # Only who struck.
    assert frenzy(sim) == 2
    move(armed(again(sim)), move="guard")
    assert frenzy(sim) == 0  # Any other guard costs it.


def test_war_howl(force: Any) -> None:
    force(HIT)
    sim = facing("build_frenzy", "war_howl", foes=TWO)
    done = cast(sim, "war_howl")
    assert frenzy(sim) == 2 and marks(done) == [("f1", "frightened", 1), ("f2", "frightened", 1)]
    assert damage(done["events"]) == 0
    assert marks(cast(again(sim), "war_howl")) == []  # Not twice in three exchanges.
    assert frenzy(sim) == min(4, DATA.counts["frenzy"].max)
    bare = facing("war_howl", foes=TWO)
    assert len(marks(cast(bare, "war_howl"))) == 2 and frenzy(bare) == 0


# Binding and Song -------------------------------------------------------------------------------------------


def tied_up(*skills: str, foes: Any = (BRUTE, STANDS, STANDS), hits: int = 20) -> Simulation:
    """The first two foes tied to each other, and nobody else."""
    sim = facing("tie_together", *skills, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    attack(sim, "tie_together")
    again(sim)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def left(sim: Simulation) -> list[int]:
    return [f.hits_left for f in the(sim).foes]


def test_sworn_truth(force: Any) -> None:
    force(HIT)
    sim = tied_up("reveal_weakness", "sworn_truth")
    attack(sim, "sworn_truth")
    assert weak(sim) == [True, True, False]
    attack(again(sim), "sworn_truth")
    assert weak(sim) == [True, True, False]  # It used the first one's, and the tie shows it again.
    other = tied_up("reveal_weakness", "sworn_truth")
    armed(other)
    move(other, move="attack", target="f3", skill="sworn_truth")
    assert weak(other) == [False, False, True]  # That one is not tied.
    bare = tied_up("sworn_truth")
    attack(bare, "sworn_truth")
    assert weak(bare) == [False] * 3
    force(MISS)
    attack(again(other), "sworn_truth")
    assert weak(other) == [False, False, True]


def test_sworn_truth_that_fells_one_of_two_still_shows_the_other(force: Any) -> None:
    force(HIT)
    sim = tied_up("reveal_weakness", "sworn_truth")
    the(sim).foes[0].hits_left = 1
    attack(sim, "sworn_truth")
    assert the(sim).foes[0].hits_left == 0 and weak(sim)[1:] == [True, False]


def test_swear_in_blood(force: Any) -> None:
    force(HIT)
    sim = tied_up("swear_in_blood")
    force(MISS)  # Nothing the character does turns a blow.
    before = left(sim)
    done = cast(sim, "swear_in_blood")
    assert damage(done["events"]) > 0
    now = [before[0] - 1, before[1] - 1, before[2]]
    assert left(sim) == now  # The turn it is sworn in counts, and the third foe is not tied.
    assert "Swear in Blood: 2 turns" in own.chips(sim.state, DATA)
    sim.state.wounds = 0
    move(armed(sim, "guard"), move="guard")
    assert left(sim) == now  # No blow came.
    sim.state.wounds = 0
    move(armed(sim), move="attack", target="f1")
    now = [now[0] - 1, now[1] - 1, now[2]]
    assert left(sim) == now
    sim.state.wounds = 0
    move(armed(sim), move="attack", target="f1")
    assert left(sim) == now  # Three turns, and it is over.


def test_swear_in_blood_ties_the_first_foe_when_none_is(force: Any) -> None:
    force(MISS)
    sim = facing("swear_in_blood", foes=(BRUTE, STANDS), hits=20)
    before = left(sim)
    cast(sim, "swear_in_blood")
    assert [e.params["foe"] for e in the(sim).self_effects if e.kind == "tether"] == ["f1"]
    assert left(sim) == [before[0] - 1, before[1]]  # Once, not by Shared Pain's rule and again by this.


def test_swear_in_blood_tightens_the_knot(force: Any) -> None:
    force(HIT)
    sim = tied_up("tighten_the_knot", "swear_in_blood")
    give(sim, "knot", 0)
    force(MISS)
    cast(sim, "swear_in_blood")
    assert stock(sim, "knot") == 1


def test_swear_in_blood_costs_hp_and_never_the_last(force: Any) -> None:
    force(HIT)
    sim = facing("swear_in_blood", foes=(BRUTE,), hits=20)
    cast(sim, "swear_in_blood", intent="guard")
    assert sim.state.max_hp - sim.state.hp == part(sim, 10) and left(sim) == [20]  # It is no blow.
    low = facing("swear_in_blood", foes=(BRUTE,), hits=20)
    low.state.wounds = low.state.max_hp - 2
    cast(low, "swear_in_blood", intent="guard")
    assert low.state.hp == 1
    low.state.cooldowns.clear()
    why = no(low, "fight_move", move="guard", stat="intellect", skill="swear_in_blood")
    assert "no HP left" in str(why)


def test_storm_song_with_verses(force: Any) -> None:
    force(HIT)
    sim = facing("spark_dodge", "resounding_chorus", "storm_song", hits=30)
    give(give(sim, "static", 1), "verse", 2)
    cast(sim, "storm_song")
    assert stock(sim, "static") == 3 and stock(sim, "verse") >= 2  # The verses stay.
    none = give(facing("spark_dodge", "resounding_chorus", "storm_song", hits=30), "static", 1)
    cast(none, "storm_song")
    assert stock(none, "static") == 1  # No verse held, and still this guard loses none.


# Spirit and Space -------------------------------------------------------------------------------------------


def test_everywhere_at_once(force: Any) -> None:
    force(MISS)
    sim = facing("open_a_portal", "everywhere_at_once", foes=TWO, hits=20)
    move(armed(sim), move="flee", skill="everywhere_at_once")
    assert the(sim).extra_move and stock(sim, "portal") == 1
    sim.state.cooldowns.clear()
    why = no(sim, "fight_move", move="flee", stat="intellect", skill="everywhere_at_once")
    assert "second move" in str(why)
    before = left(sim)
    done = attack(sim)
    assert stock(sim, "portal") == 0 and left(sim)[0] == before[0] - 1  # Used in the turn it opened.
    assert "goes into a portal" in done["result"]["summary"]
    bare = facing("everywhere_at_once", foes=TWO, hits=20)
    move(armed(bare), move="flee", skill="everywhere_at_once")
    assert the(bare).extra_move and stock(bare, "portal") == 0


def test_bright_spirits(force: Any) -> None:
    force(MISS)
    sim = facing("spirit_circle", "bright_spirits", hits=20)
    sim.emit("own_changed", {"key": "asks", "to": "aunt"})
    plain = cast(facing("bright_spirits", hits=20), "bright_spirits")["result"]["block_percent"]

    def turn(**how: Any) -> tuple[int, int, bool]:
        """What the spirits did: the hits lost, the HP healed, and whether the next one asks."""
        sim.state.wounds = 30
        had = left(sim)[0]
        done = move(armed(sim), **how)
        assert the(sim).own_words["asks"] in ("aunt", "midwife")
        return had - left(sim)[0], len(healed(done)), the(sim).own_words["asks"] == "midwife"

    done = cast(facing("spirit_circle", "bright_spirits", hits=20), "bright_spirits")
    assert done["result"]["block_percent"] == plain  # No spirits stand yet.
    assert "spirits" not in done["result"]["summary"]
    assert turn(move="guard", skill="bright_spirits") == (1, 1, False)  # All three, and who asks stays.
    assert turn(move="attack", target="f1") == (1, 1, False)  # The next turn too, whatever it is.
    assert turn(move="attack", target="f1") == (0, 0, False)  # No more.


def test_bright_spirits_block_as_the_aunt_does_in_both_turns(force: Any) -> None:
    force(MISS)

    def blocks(*skills: str) -> list[int]:
        sim = facing("bright_spirits", *skills, hits=20)
        if skills:
            sim.emit("own_changed", {"key": "asks", "to": "soldier"})
        found = [cast(sim, "bright_spirits")]
        found += [move(armed(sim), move="guard") for _ in range(2)]
        return [d["result"]["block_percent"] for d in found]

    more = next(t for t in DATA.own_things if t.id == "wishes").params["block"]
    with_them, without = blocks("spirit_circle"), blocks()
    assert with_them == [min(100, without[0] + more), min(100, without[1] + more), without[2]]


@pytest.mark.parametrize("path", [(), ("push_far",)])
def test_endless_hallway(force: Any, path: tuple[str, ...]) -> None:
    """It runs the same whether or not Near and far is carried."""
    force(HIT)
    sim = facing("endless_hallway", *path, foes=TWO, hits=20)
    done = attack(sim, "endless_hallway")
    foe = the(sim).foes[0]
    assert struck(done) == 1 and foe.far and marks(done) == []
    assert own.foe_marks(sim.state, DATA, foe) == {"far": 1}
    sim.state.cooldowns.clear()
    why = no(sim, "fight_move", move="attack", target="f2", stat="intellect", skill="endless_hallway")
    assert "is far off already" in str(why)
    done = move(armed(sim), move="guard")
    assert not foe.far and marks(done) == [("f1", "confused", 2)]
    assert foe.conditions["confused"] == 2
    assert marks(move(armed(sim), move="guard")) == []  # Once.


def test_an_endless_hallway_ends_when_the_foe_is_pulled_near(force: Any) -> None:
    force(HIT)
    sim = facing("endless_hallway", "push_far", "pull_near", foes=TWO, hits=20)
    attack(sim, "endless_hallway")
    done = attack(sim, "pull_near")
    assert not the(sim).foes[0].far and ("f1", "confused", 2) in marks(done)


def test_an_endless_hallway_does_not_lock_a_foe(force: Any) -> None:
    force(HIT)
    sim = facing("endless_hallway", hits=20)
    foe = the(sim).foes[0]
    attack(sim, "endless_hallway")
    move(armed(again(sim)), move="guard")
    done = attack(again(sim), "endless_hallway")
    assert struck(done) == 1 and not foe.far and "so soon" in done["result"]["summary"]
    assert marks(done) == []  # It walked nowhere.


# All of them ------------------------------------------------------------------------------------------------


def test_each_rule_belongs_to_a_joined_skill() -> None:
    assert all(ROWS[s].joins is not None for s in joined_second.RULES)


@pytest.mark.parametrize("skill", [s.id for s in DATA.skills if s.joins is not None])
def test_joined_skills(force: Any, skill: str) -> None:
    """Each can be learned and used with no path, in a fight that saves and loads as it was."""
    force(HIT)
    row = ROWS[skill]
    sim = armed(fallen(skill))
    if skill == "frozen_blood":
        apply_condition(sim, the(sim).foes[0], "bleeding", 2)
    if skill == "blood_for_mana":  # Refused while the mana is full.
        sim.emit("pool_paid", {"pool": "mana", "amount": 9, "reason": "test"})
    if skill in ("throw_what_stands", "sand_copy"):  # They need something that stands.
        sim.emit("own_changed", {"key": "things", "to": "sword:1"})
    if skill == "buried_spell":  # It needs a spell to bury.
        sim.state.skills["force_bolt"] = 1
    if skill == "teach_a_spell":  # It needs a spell used in this fight.
        sim.emit("own_changed", {"key": "last_common_spell", "to": "force_bolt"})
    if skill in ("trade_wounds", "teach_a_spell", "arm_your_creature", "take_its_turn"):  # A creature.
        for key, to in (("creature", "summon_giant"), ("creature_uses", 2), ("creature_since", 1)):
            sim.emit("own_changed", {"key": key, "to": to})
    if row.form == "mend":  # Refused while the HP is full.
        sim.state.wounds = 9
    before, start = sim.state.model_copy(deep=True), len(sim.events)
    how = {"move": "flee", "ward": "guard", "guard": "guard", "mend": "cast"}.get(row.form or "", "attack")
    aims = how == "attack" or (own_paths.has_rule(DATA, row) and joined.rule_of(row).aims(row))
    choices = joined.rule_of(row).choices(row) if own_paths.has_rule(DATA, row) else ()
    if skill in joined_new.RULES:  # What they offer hangs on what is there.
        choices = joined.rule_of(row).options(sim.state, DATA, joined.row_of(DATA, row), row)
    more = {"target": "f1"} if aims else {}
    move(sim, move=how, skill=skill, **more, **({"choice": choices[0]} if choices else {}))
    assert sim.state.cooldowns[skill] > 0
    assert replay(sim.events[start:], before) == sim.state
