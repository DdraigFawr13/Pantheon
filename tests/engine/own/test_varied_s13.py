"""The rarer skills of Blood, Mind, Song, Shadow, Binding, Space and Spirit that were copies, and the two
molten ones (MF16.S13b, D-251; docs/specs/varied-skills/s13.md): one test or more for each rule, at the moment
it matters."""

from typing import Any

import pytest

from pantheon.engine import own, way_out
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import varied_s13 as rules
from pantheon.engine.own.parts import Check, can_stop, note
from pantheon.engine.own.shared import stop_until
from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_hooks import MISS as FAILURE
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, PLAIN, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, HOUND, WOLF, damage, force
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

FOUR = (*THREE, {**HOUND, "threat": "elite"})
WEAK = (BRUTE, {**HOUND, "threat": "minion"})  # The second has the weaker attack.


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[n])


def chips(sim: Simulation) -> str:
    return " ".join(own.chips(sim.state, DATA))


def soon(sim: Simulation, n: int = 0) -> Foe:
    """The foe, stopped a turn ago: nothing may stop it now."""
    foe = the(sim).foes[n]
    note(sim, "stopped", the(sim).exchange - 1, foe)
    return foe


def hits(sim: Simulation, *left: int) -> None:
    for foe, n in zip(the(sim).foes, left, strict=False):
        foe.hits_left = n


def coming(sim: Simulation) -> list[int]:
    return [blow(sim, f) for f in the(sim).standing]


def well(sim: Simulation) -> Simulation:
    """Every foe attacks, and the character has all their HP."""
    sim.state.wounds = 0
    return armed(sim)  # type: ignore[no-any-return]


def refused(sim: Simulation, move: str = "attack", **more: Any) -> str:
    sim.state.cooldowns.clear()
    return no(sim, "fight_move", move=move, stat="vigor", **more)


def came(done: dict[str, Any]) -> int:
    """What the foes' attacks took from the character."""
    return damage(done["events"])


# Blood ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("bleeds", "lost"), [(False, 3), (True, 4)])
def test_eng01_a_wound_torn_wide_costs_more_and_stops_bleeding(force: Any, bleeds: bool, lost: int) -> None:
    sim = facing("pull_the_thread")
    force(HIT)
    if bleeds:
        the(sim).foes[0].conditions["bleeding"] = 3
    play(armed(sim), "pull_the_thread")
    done = play(sim, "pull_the_thread", choice=rules.WIDE)
    assert struck(done) == lost
    assert not the(sim).foes[0].conditions.get("bleeding")


def test_eng01_a_wound_cut_deep_bleeds_for_three_turns(force: Any) -> None:
    sim = facing("pull_the_thread")
    force(HIT)
    play(armed(sim), "pull_the_thread")
    before = the(sim).foes[0].hits_left
    play(sim, "pull_the_thread", choice=rules.DEEP)
    assert before - the(sim).foes[0].hits_left == 3  # Its 2 hits, and it bleeds.
    left = []
    for _ in range(3):
        left.append(the(sim).foes[0].conditions.get("bleeding", 0))
        play(armed(sim), how="guard")
    assert left == [2, 1, 0]


# Mind -------------------------------------------------------------------------------------------------------


def test_eng01_two_sidesteps_are_for_later_turns_and_leave_the_move(force: Any) -> None:
    sim = facing("t2_seer_not_there", foes=TWO)
    force(COST)
    play(armed(sim), "t2_seer_not_there", "guard")
    assert "2 sidesteps left" in chips(sim)
    assert "still have a sidestep" in refused(sim, "guard", skill="t2_seer_not_there")
    done = play(armed(sim), choice=rules.SIDESTEP)
    assert struck(done) > 0 and came(done) == 0
    assert came(play(armed(sim))) > 0  # Kept for when it matters.
    assert came(play(armed(sim), how="guard", choice=rules.SIDESTEP)) == 0
    assert "nothing to choose" in refused(sim, target="f1", choice=rules.SIDESTEP)


def test_eng01_a_sidestep_is_not_for_the_turn_it_is_seen_in(force: Any) -> None:
    sim = facing("t2_seer_not_there", "tailwind", foes=TWO)
    force(HIT)
    play(armed(sim), "tailwind", "flee")  # Two moves next turn.
    play(sim, "t2_seer_not_there", "guard")
    assert "nothing to choose" in refused(sim, target="f1", choice=rules.SIDESTEP)


@pytest.mark.parametrize("wait", [1, 2, 3])
def test_eng01_on_the_named_turn_the_foe_stands_still_and_loses_more(force: Any, wait: int) -> None:
    sim = facing("t2_seer_bad_omen", hits=30)
    force(HIT)
    play(armed(sim), "t2_seer_bad_omen")
    play(sim, "t2_seer_bad_omen", choice=rules.IllPortent.WAITS[wait - 1])
    for _ in range(wait - 1):
        assert blow(armed(sim), the(sim).foes[0]) == PLAIN
        assert struck(play(sim)) == 1
    assert blow(armed(sim), the(sim).foes[0]) == 0
    assert struck(play(sim)) == 1 + wait
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN and struck(play(sim)) == 1


def test_eng01_a_foe_stopped_a_moment_ago_still_attacks_on_its_named_turn(force: Any) -> None:
    sim = facing("t2_seer_bad_omen", hits=30)
    force(HIT)
    soon(sim)
    play(armed(sim), "t2_seer_bad_omen")
    play(sim, "t2_seer_bad_omen", choice="next turn")
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN
    assert struck(play(sim)) == 2


def test_eng01_an_image_takes_an_attack_or_joins_one(force: Any) -> None:
    sim = facing("three_of_me")
    force(FAILURE)
    done = play(armed(sim), "three_of_me", "guard")
    assert came(done) == 0 and "1 beside you" in chips(sim)
    assert "still beside you" in refused(sim, "guard", skill="three_of_me")
    assert "only with an attack" in refused(sim, "guard", choice=rules.IMAGE)
    force(HIT)
    shows(sim, "guard")
    assert "a block doesn't stop that attack" in card(sim, move="attack", target="f1", choice=rules.IMAGE)
    assert struck(play(sim, choice=rules.IMAGE)) == 1  # Through the block.
    assert "beside you" not in chips(sim)
    force(FAILURE)
    assert came(play(armed(sim))) > 0


def test_eng01_a_heavy_attack_takes_every_image_with_it(force: Any) -> None:
    sim = facing("three_of_me", foes=TWO)
    force(COST)
    play(armed(sim, "guard"), "three_of_me", "guard")
    assert "2 beside you" in chips(sim)
    shows(sim, "heavy", "guard")
    assert came(play(sim)) == 0
    assert "beside you" not in chips(sim)


# Song -------------------------------------------------------------------------------------------------------


def stilled(sim: Simulation, songs: int) -> list[int]:
    """What the foe's attack does on the turns after the dirge, the first `songs` of them sung through."""
    play(armed(sim), "stilling_dirge")
    found = []
    for n in range(5):
        found.append(blow(armed(sim), the(sim).foes[0]))
        play(sim, "cracking_note" if n < songs else None, target="f2")
    return found


@pytest.mark.parametrize(("songs", "still"), [(0, 1), (1, 2), (5, 2)])
def test_eng01_the_dirge_lasts_while_you_sing_up_to_three_turns_on_an_elite(
    force: Any, songs: int, still: int
) -> None:
    sim = facing("stilling_dirge", "cracking_note", foes=TWO, hits=30)
    hits(sim, 30, 30)
    force(HIT)
    assert stilled(sim, songs) == [0] * still + [PLAIN] * (5 - still)


def test_eng01_the_dirge_holds_a_lesser_foe_for_four_turns_and_not_two_at_once(force: Any) -> None:
    sim = facing("stilling_dirge", "cracking_note", foes=(HOUND, WOLF), hits=30)
    hits(sim, 30, 30)
    force(HIT)
    assert [n > 0 for n in stilled(sim, 5)] == [False] * 3 + [True] * 2
    soon(sim)
    play(armed(sim), "stilling_dirge")
    assert "stilled by your song" not in marks(sim)


def test_eng01_of_two_foes_in_discord_only_the_stronger_attack_comes(force: Any) -> None:
    sim = facing("t2_cantor_sour_note", foes=THREE)
    hits(sim, 9, 9, 9)
    force(HIT)
    play(armed(sim, "guard"), "t2_cantor_sour_note")
    assert [bool(marks(sim, n)) for n in range(3)] == [True, True, False]
    force(FAILURE)
    shows(sim, "strike", "heavy", "guard")
    big = came(play(sim, target="f3"))
    assert not can_stop(sim, the(sim).foes[0])
    shows(sim, "guard", "heavy", "guard")
    sim.state.wounds = 0
    assert came(play(sim, target="f3")) == big > 0  # The weaker one was kept off, the stronger never.
    shows(sim, "strike", "heavy", "guard")
    sim.state.wounds = 0
    assert came(play(sim, target="f3")) > big  # Over.


def test_eng01_discord_confuses_a_foe_that_is_alone(force: Any) -> None:
    sim = facing("t2_cantor_sour_note")
    force(HIT)
    play(armed(sim), "t2_cantor_sour_note")
    assert the(sim).foes[0].conditions.get("confused") == 1  # Of 2, this turn is over.
    sim = facing("t2_cantor_sour_note", foes=TWO)
    soon(sim, 1)
    play(armed(sim), "t2_cantor_sour_note")
    assert not marks(sim) and not marks(sim, 1)


# Shadow -----------------------------------------------------------------------------------------------------


def test_eng01_the_snare_holds_two_until_you_attack_them_yourself(force: Any) -> None:
    sim = facing("shadow_snare", foes=THREE, hits=30)
    hits(sim, 30, 30, 30)
    force(HIT)
    done = play(armed(sim), "shadow_snare")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [0, 0, 0]
    armed(sim)
    assert coming(sim) == [0, 0, PLAIN]
    the(sim).foes[1].conditions["burning"] = 2  # Losing HP to something else frees nobody.
    shows(sim, "guard", "strike", "strike")
    assert struck(play(sim)) == 3  # A plain hit and 2 more, through the block.
    assert coming(armed(sim)) == [PLAIN, 0, PLAIN]
    play(sim, how="guard")
    assert coming(armed(sim)) == [PLAIN, PLAIN, PLAIN]
    assert not can_stop(sim, the(sim).foes[0])


def test_eng01_a_missed_attack_frees_a_snared_foe_too(force: Any) -> None:
    sim = facing("shadow_snare", foes=TWO)
    force(HIT)
    play(armed(sim), "shadow_snare")
    force(FAILURE)
    play(armed(sim))
    assert not marks(sim) and marks(sim, 1)
    force(HIT)
    assert struck(play(armed(sim))) == 1


def test_eng01_a_clean_cut_opens_when_you_say_so(force: Any) -> None:
    sim = facing("one_clean_cut", foes=TWO)
    force(HIT)
    assert struck(play(armed(sim), "one_clean_cut")) == 0
    play(armed(sim), target="f2")
    shows(sim, "guard", "strike")
    done = play(sim, how="guard", choice=rules.OPEN)
    assert struck(done) == 3  # Through a block, beside any move.
    assert "nothing to choose" in refused(sim, target="f1", choice=rules.OPEN)


def test_eng01_a_clean_cut_closes_after_three_turns(force: Any) -> None:
    sim = facing("one_clean_cut", hits=20)
    force(HIT)
    play(armed(sim), "one_clean_cut")
    for left in (3, 2, 1):
        assert marks(sim) == {"your cut, not open yet": left}
        play(armed(sim))
    assert not marks(sim)
    assert "nothing to choose" in refused(sim, target="f1", choice=rules.OPEN)


# Binding ----------------------------------------------------------------------------------------------------


def test_eng01_each_attack_tightens_the_knot_until_it_shuts(force: Any) -> None:
    sim = facing("witchs_knot", hits=30)
    force(HIT)
    play(armed(sim, "guard"), "witchs_knot")
    force(COST)
    found = []
    for intent in ("strike", "guard", "strike", "strike", "strike", "strike"):
        (foe,) = shows(sim, intent)
        found.append(blow(sim, foe))
        play(sim)
    assert found == [PLAIN * 60 // 100, 0, PLAIN * 20 // 100, 0, 0, PLAIN]


def test_eng01_a_knot_that_cannot_shut_yet_stays_tight(force: Any) -> None:
    sim = facing("witchs_knot", hits=30)
    force(HIT)
    play(armed(sim, "guard"), "witchs_knot")
    force(COST)
    play(armed(sim))
    soon(sim)
    play(armed(sim))
    assert blow(armed(sim), the(sim).foes[0]) == PLAIN * 20 // 100


def test_eng01_one_knot_at_a_time(force: Any) -> None:
    sim = facing("witchs_knot", foes=TWO)
    force(HIT)
    play(armed(sim, "guard"), "witchs_knot")
    play(armed(sim, "guard"), "witchs_knot", target="f2")
    assert not marks(sim) and marks(sim, 1)


def test_eng01_a_failure_turned_round_stops_the_foe_once(force: Any) -> None:
    sim = facing("t2_hexer_turnabout", foes=TWO)
    play(armed(sim), "t2_hexer_turnabout", "flee")
    assert the(sim).exchange == 1  # The move is still to make.
    force(COST)
    play(armed(sim))  # No Failure, so it waits.
    force(FAILURE)
    shows(sim, "strike", "guard")
    assert came(play(sim)) == 0
    shows(sim, "strike", "guard")
    assert came(play(sim)) > 0


def test_eng01_a_reversal_is_kept_when_the_foe_cannot_be_stopped(force: Any) -> None:
    sim = facing("t2_hexer_turnabout", foes=TWO)
    play(armed(sim), "t2_hexer_turnabout", "flee")
    soon(sim)
    force(FAILURE)
    shows(sim, "strike", "guard")
    assert came(play(sim)) > 0
    shows(sim, "guard", "strike")
    assert came(play(sim, target="f2")) == 0


def test_eng01_the_rope_trips_the_next_heavy_attack_whenever_it_comes(force: Any) -> None:
    sim = facing("pull_the_knot", foes=TWO, hits=30)
    force(HIT)
    play(armed(sim), "pull_the_knot", "guard")
    assert "laid already" in refused(sim, "guard", skill="pull_the_knot")
    force(FAILURE)
    for _ in range(4):
        assert came(play(well(sim))) > 0  # Only a heavy attack trips.
    sim.state.wounds = 0
    shows(sim, "heavy", "heavy")
    assert came(play(sim)) == 0  # Both.
    shows(sim, "heavy", "guard")  # One such turn, and the rope is gone.
    assert blow(sim, the(sim).foes[0]) == BIG and came(play(sim)) > 0


def test_eng01_a_tied_foe_that_falls_pulls_at_the_rest_in_turn(force: Any) -> None:
    sim = facing("tie_them_all", foes=FOUR)
    hits(sim, 9, 9, 9, 9)
    force(HIT)
    done = play(armed(sim, "guard"), "tie_them_all", also=["f3", "f4"])
    assert [struck(done, f) for f in ("f1", "f2", "f3", "f4")] == [0, 0, 0, 0]  # It blocks, and is tied.
    tie = the(sim).tie
    assert tie is not None and tie.foes == ["f1", "f3", "f4"]
    assert struck(play(well(sim)), "f3") == 0  # Nothing is shared while they stand.
    hits(sim, 1, 9, 2, 9)
    done = play(well(sim))
    assert [struck(done, f) for f in ("f2", "f3", "f4")] == [0, 2, 4]


def test_eng01_a_foe_that_burns_down_pulls_and_one_talked_down_does_not(force: Any) -> None:
    for settled, lost in ((False, 2), (True, 0)):
        sim = facing("tie_them_all", foes=TWO)
        force(HIT)
        play(armed(sim), "tie_them_all")
        hits(sim, 1, 9)
        if settled:
            the(sim).foes[0].hits_left, the(sim).foes[0].settled = 0, True
        else:
            the(sim).foes[0].conditions["burning"] = 2
        assert struck(play(armed(sim), how="guard"), "f2") == lost


def test_eng01_a_fall_tightens_the_knot_of_bindings_path(force: Any) -> None:
    sim = facing("tighten_the_knot", "snap_the_knot", "tie_them_all", foes=THREE)
    hits(sim, 9, 9, 9)
    force(HIT)
    play(armed(sim), "tie_them_all")
    play(well(sim))
    assert the(sim).counts.get("knot", 0) == 0  # No hit goes through this tie while all of them stand.
    hits(sim, 1, 9, 9)
    done = play(well(sim))
    assert struck(done, "f2") == struck(done, "f3") == 2
    assert the(sim).counts["knot"] == 1


# Space ------------------------------------------------------------------------------------------------------


def test_eng01_a_pocketed_foe_falls_on_the_one_you_choose(force: Any) -> None:
    sim = facing("pocket_prison", foes=THREE)
    hits(sim, 9, 9, 9)
    force(HIT)
    shown = card(armed(sim), move="attack", target="f1", skill="pocket_prison")
    assert "It falls onto Ash Hound" in shown
    play(sim, "pocket_prison")
    play(sim, "pocket_prison", choice="onto f3")
    assert the(sim).foes[0].away and marks(sim, 2) == {"a foe will fall on it": 1}
    done = play(armed(sim), how="guard")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 1]
    assert [f.conditions.get("prone", 0) for f in the(sim).foes] == [2, 0, 2]
    assert not marks(sim, 2)


def test_eng01_a_pocketed_foe_that_is_alone_falls_all_the_same(force: Any) -> None:
    sim = facing("pocket_prison")
    force(HIT)
    done = play(armed(sim), "pocket_prison")
    assert struck(done) == 0 and came(done) == 0
    done = play(armed(sim), how="guard")
    assert struck(done) == 1 and came(done) == 0
    sim = facing("pocket_prison")
    soon(sim)
    play(armed(sim), "pocket_prison")
    assert not the(sim).foes[0].away


def test_eng01_the_fold_turns_each_foe_back_once_and_shows_its_back(force: Any) -> None:
    sim = facing("folded_wall", foes=TWO)
    hits(sim, 9, 9)
    force(FAILURE)
    shows(sim, "strike", "guard")
    assert came(play(sim, "folded_wall", "guard")) == 0
    assert marks(sim) == {"has its back to you": 1} and not marks(sim, 1)
    force(HIT)
    shows(sim, "guard", "strike")
    done = play(sim)
    assert struck(done) == 2 and came(done) == 0  # Through its block; the other is turned back now.
    force(FAILURE)
    shows(sim, "strike", "guard")
    assert came(play(sim)) > 0


def test_eng01_a_ripple_grows_until_nothing_hits_and_then_is_over(force: Any) -> None:
    said = []
    for seed in range(40):
        sim = facing("t2_riftwalker_ripple")
        sim.rng = type(sim.rng).from_seed(seed)
        force(FAILURE)
        lost = [came(play(armed(sim), "t2_riftwalker_ripple", "guard"))]
        while "Ripple" in chips(sim) and not lost[-1]:
            lost.append(came(play(armed(sim))))
        said.append([bool(n) for n in lost])
        assert "Ripple" not in chips(sim)  # It ends with the first HP lost, or after its third turn.
    ends = [len(s) for s in said]
    assert {1, 2, 3} == set(ends) and not any(s[2] for s in said if len(s) == 3)


def test_eng01_you_stay_behind_a_foe_while_you_keep_attacking_it(force: Any) -> None:
    sim = facing("behind_you", foes=TWO, hits=30)
    force(HIT)
    assert struck(play(armed(sim), "behind_you")) == 2
    force(FAILURE)
    for _ in range(3):
        assert coming(well(sim)) == [PLAIN // 2, PLAIN]
        play(sim)
    play(well(sim), target="f2")
    assert coming(armed(sim)) == [PLAIN, PLAIN]
    force(HIT)
    play(sim, "behind_you")
    play(armed(sim), how="guard")
    assert coming(armed(sim)) == [PLAIN, PLAIN]


def test_eng01_foes_leave_the_maze_one_at_a_time_the_weakest_first(force: Any) -> None:
    sim = facing("maze_of_doors", foes=(BRUTE, {**HOUND, "threat": "minion"}, HOUND, WOLF))
    hits(sim, 9, 9, 9, 9)
    force(HIT)
    done = play(armed(sim), "maze_of_doors", "guard")
    away = [[f.id for f in the(sim).foes if f.away]]
    assert came(done) == 0
    assert the(sim).foes[1].conditions.get("prone") == 2
    for _ in range(2):
        play(armed(sim), how="guard")
        away.append([f.id for f in the(sim).foes if f.away])
    assert [len(a) for a in away] == [3, 2, 0] and "f2" not in away[0] and "f1" in away[1]


def test_eng01_the_maze_does_not_take_a_foe_stopped_a_moment_ago(force: Any) -> None:
    sim = facing("maze_of_doors", foes=TWO)
    hits(sim, 9, 9)
    soon(sim, 1)
    force(HIT)
    play(armed(sim), "maze_of_doors", "guard")
    assert not the(sim).foes[1].conditions.get("prone")
    assert the(sim).foes[0].conditions.get("prone") == 2


# Spirit -----------------------------------------------------------------------------------------------------


def test_eng01_a_ghost_takes_a_foes_strength_for_its_next_hit(force: Any) -> None:
    sim = facing("thin", foes=TWO)
    done = play(armed(sim), "thin", "flee", target="f1", choice="its strength")
    assert came(done) == 0 and "your next hit does more" in chips(sim)
    assert coming(armed(sim)) == [PLAIN // 2, PLAIN]
    force(FAILURE)
    play(sim)
    force(HIT)
    assert [struck(play(armed(sim))) for _ in range(2)] == [2, 1]


def test_eng01_a_ghost_takes_a_foes_block_or_its_plan(force: Any) -> None:
    sim = facing("thin")
    play(armed(sim), "thin", "flee", target="f1", choice="its block")
    force(HIT)
    assert struck(play(armed(sim, "guard"))) == 1
    sim = facing("thin", foes=TWO)
    plain = card(sim, move="attack", target="f1")
    play(armed(sim), "thin", "flee", target="f1", choice="its plan")
    assert marks(sim) == {"you know its plan": 1} and len(the(sim).foes[0].intent_queue) >= 2
    assert card(sim, move="attack", target="f1") != plain
    bonus = [own.check_bonuses(sim.state, DATA, Check("attack", None, f, None)) for f in ("f1", "f2")]
    assert bonus == [[("Ghost Form", 10)], []]


# Joined -----------------------------------------------------------------------------------------------------


def test_eng01_molten_metal_sets_when_the_fire_goes_out(force: Any) -> None:
    sim = facing("molten_blade", hits=30)
    force(HIT)
    play(armed(sim), "molten_blade")
    assert marks(sim) == {"molten metal on it": 1}
    assert not the(sim).foes[0].conditions.get("sundered")
    play(armed(sim))
    assert not marks(sim) and the(sim).foes[0].conditions["sundered"] > 50
    assert struck(play(armed(sim, "guard"))) == 1


@pytest.mark.parametrize("cold", ["rime_dart", "water_lash"])
def test_eng01_cold_sets_the_metal_at_once_and_holds_the_foe(force: Any, cold: str) -> None:
    sim = facing("molten_blade", cold, hits=30)
    force(HIT)
    play(armed(sim), "molten_blade")
    done = play(armed(sim), cold)
    foe = the(sim).foes[0]
    assert came(done) == 0 and foe.conditions["held"] == 1 and foe.conditions["sundered"] > 50
    assert not foe.conditions.get("burning")


def test_eng01_whoever_stands_still_sinks_into_the_molten_floor(force: Any) -> None:
    sim = facing("molten_floor", foes=THREE)
    hits(sim, 9, 9, 9)
    force(HIT)
    shows(sim, "strike", "guard", "guard")
    done = play(sim, "molten_floor", "guard")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [0, 1, 1]
    lost = []
    for _ in range(3):
        lost.append(struck(play(armed(sim, "guard"), how="guard"), "f2"))
    assert lost == [1, 1, 0]


def test_eng01_a_stop_that_was_refused_leaves_no_trace(force: Any) -> None:
    """The no-lock rule, for the spans kept here: a second one can't follow at once."""
    sim = facing("witchs_knot")
    foe = the(sim).foes[0]
    assert stop_until(sim, foe, "probe", the(sim).exchange)
    assert not stop_until(sim, foe, "other", the(sim).exchange + 1)
    assert "other" not in foe.own and blow_percent(sim.state, DATA, foe) == PLAIN


# What the player says and sees ------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["t2_cantor_sour_note", "shadow_snare"])
def test_eng01_the_player_may_say_which_foe_is_the_second(force: Any, skill: str) -> None:
    sim = facing(skill, foes=THREE)
    hits(sim, 9, 9, 9)
    force(HIT)
    play(armed(sim, "guard"), skill, also=["f3"])
    assert [bool(marks(sim, n)) for n in range(3)] == [True, False, True]


def test_eng01_a_reversal_and_a_ghost_stay_in_the_fight_with_no_roll(force: Any) -> None:
    sim = facing("t2_hexer_turnabout", "thin", foes=TWO)
    rows = {s.id: s for s in DATA.skills}
    for skill, choice in (("t2_hexer_turnabout", None), ("thin", "its plan")):
        assert way_out.way(sim.state, DATA, rows[skill], choice) == way_out.STAYS
    assert "f1" in refused(sim, "flee", skill="thin", choice="its plan")  # It asks which foe.


def test_eng01_what_is_at_work_shows_on_the_foe_and_on_you(force: Any) -> None:
    force(HIT)
    sim = facing("t2_seer_bad_omen", hits=30)
    play(armed(sim), "t2_seer_bad_omen")
    play(sim, "t2_seer_bad_omen", choice="in 2 turns")
    assert marks(sim) == {"fears a turn, turns to its end": 2}
    for skill, shown in (
        ("stilling_dirge", {"stilled by your song": 1}),
        ("behind_you", {"you stay behind it": 1}),
    ):
        sim = facing(skill, hits=30)
        play(armed(sim), skill)
        assert marks(sim) == shown
    sim = facing("pull_the_knot")
    play(armed(sim), "pull_the_knot", "guard")
    assert "Tripping Rope: a heavy attack on you trips" in chips(sim)


@pytest.mark.parametrize(
    ("skill", "how", "order", "said"),
    [
        ("t2_seer_not_there", "guard", rules.SIDESTEP, "No attack reaches you this turn."),
        ("one_clean_cut", "attack", rules.OPEN, "Right after your move, the cut in Brute opens."),
    ],
)
def test_eng01_the_card_says_what_an_order_does(
    force: Any, skill: str, how: str, order: str, said: str
) -> None:
    sim = facing(skill)
    force(HIT)
    play(armed(sim), skill, how)
    assert said in card(armed(sim), move="attack", target="f1", choice=order)


def test_eng01_the_card_says_what_a_ghost_takes(force: Any) -> None:
    sim = facing("thin")
    shown = card(sim, move="flee", target="f1", skill="thin", choice="its block")
    assert "It can't block for some turns." in shown
