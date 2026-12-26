"""Illusion's two paths and its own skills (docs/specs/affinity-illusion.md; MF15.S6, D-247)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.fight_cards import fight_card
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import on, shows, use, wait
from tests.engine.own.test_shadow import TWO, hidden, percent, the
from tests.engine.test_adapted_s6 import luck
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed
from tests.test_session_tricks import Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force", "luck"]  # The fixtures are imported so pytest finds them here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
YOU, ELSE = 1, 2  # What a foe that guesses rolls: the character, or a double; and a miss, or none.
MANY = ("make_doubles", "strike_together")
FALSE = ("false_attack", "fool_them_all")


def doubles(sim: Simulation) -> int:
    return the(sim).counts.get("double", 0)


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return dict(own.foe_marks(sim.state, DATA, the(sim).foes[n]))


def missed(sim: Simulation, intent: str = "strike") -> dict[str, Any]:
    """A turn of attacks on a character whose own attack fails."""
    return move(armed(sim, intent), move="attack", target="f1")


# Which One Is You -------------------------------------------------------------------------------------------


def test_eng01_doubles_stand_from_the_turns_end_and_take_attacks(force: Any, luck: Any) -> None:
    force(MISS)
    luck(ELSE)
    sim = facing(*MANY, hits=30)
    assert damage(use(sim, "make_doubles")["events"]) > 0 and doubles(sim) == 2  # Not in time for this one.
    for left in (1, 0):
        done = missed(sim)
        assert damage(done["events"]) == 0 and doubles(sim) == left
        assert "strikes a double" in str(of(done["events"], "blow_strayed"))
    assert damage(missed(sim)["events"]) > 0


def test_eng01_a_foe_that_picks_the_character_leaves_the_doubles(force: Any, luck: Any) -> None:
    force(MISS)
    luck(YOU)
    sim = facing(*MANY, hits=30)
    use(sim, "make_doubles")
    assert damage(missed(sim)["events"]) > 0 and doubles(sim) == 2


def test_eng01_a_foe_you_hit_knows_you_for_one_attack_and_a_blind_one_never_guesses(
    force: Any, luck: Any
) -> None:
    luck(ELSE)
    sim = facing(*MANY, hits=30)
    use(sim, "make_doubles")
    force(HIT)
    attack(sim)
    assert marks(sim) == {"knows which one is you": 1}
    force(MISS)
    assert damage(missed(sim)["events"]) > 0 and doubles(sim) == 2 and not marks(sim)
    on(sim)["blinded"] = 9
    assert damage(missed(sim)["events"]) > 0 and doubles(sim) == 2
    on(sim).clear()
    assert damage(missed(sim)["events"]) == 0 and doubles(sim) == 1


def test_eng01_no_new_doubles_while_one_stands(force: Any, luck: Any) -> None:
    force(MISS)
    luck(ELSE)
    sim = facing(*MANY, "hide_among_doubles", hits=30)
    use(sim, "make_doubles")
    missed(sim)
    sim.state.cooldowns.clear()
    assert "a double still stands" in no(sim, "fight_move", move="guard", stat="vigor", skill="make_doubles")
    luck(YOU)
    use(sim, "hide_among_doubles", "flee")
    assert doubles(sim) == 1
    luck(ELSE)
    missed(sim)
    assert doubles(sim) == 0
    use(sim, "make_doubles")
    assert doubles(sim) == 2


def test_eng01_strike_together_spends_the_doubles(force: Any) -> None:
    force(HIT)
    sim = facing(*MANY, hits=30)
    assert struck(use(sim, "strike_together", "attack")) == 1
    use(sim, "make_doubles")
    assert struck(use(sim, "strike_together", "attack")) == 3 and doubles(sim) == 0


# Real or False ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("times", "hits"), [(1, 2), (2, 4)])
def test_eng01_a_fooled_foe_takes_more_from_the_real_hit(force: Any, times: int, hits: int) -> None:
    force(MISS)  # A false attack needs no roll.
    sim = facing(*FALSE, hits=30)
    for _ in range(times):
        done = use(sim, "false_attack", "attack", intent="heavy")
        assert struck(done) == 0 and damage(done["events"]) == 0
    assert marks(sim) == {"fooled": times}
    force(HIT)
    assert struck(attack(sim)) == hits and not marks(sim)
    assert struck(attack(sim)) == 1


def test_eng01_nobody_is_fooled_three_times_or_blind(force: Any) -> None:
    sim = facing(*FALSE, hits=30)
    again = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "false_attack"}
    on(sim)["blinded"] = 2
    assert "can't see" in no(sim, "fight_move", **again)
    on(sim).clear()
    for _ in range(2):
        use(sim, "false_attack", "attack")
    assert "hit it for real first" in no(sim, "fight_move", **again)


def test_eng01_fool_them_all_fools_everyone_and_stops_one(force: Any) -> None:
    sim = facing(*FALSE, foes=TWO, hits=30)
    done = use(sim, "fool_them_all", "attack")
    assert [marks(sim, n) for n in (0, 1)] == [{"fooled": 1}] * 2
    assert damage(done["events"]) > 0  # The other one's attack.


def test_eng01_with_both_paths_a_double_fools_who_strikes_it(force: Any, luck: Any) -> None:
    force(MISS)
    luck(ELSE)
    sim = facing(*MANY, hits=30)
    use(sim, "make_doubles")
    missed(sim)
    assert not marks(sim)  # Not with one path alone.
    sim = facing(*MANY, *FALSE, hits=30)
    use(sim, "make_doubles")
    missed(sim)
    assert marks(sim) == {"fooled": 1}


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_eng01_false_blade_draws_a_block_that_is_no_use(force: Any) -> None:
    force(HIT)
    sim = facing("false_blade", hits=30)
    use(sim, "false_blade", "attack")
    foe = the(sim).foes[0]
    assert foe.intent == "guard" and marks(sim) == {"blocks a false blade": 1}
    assert struck(move(sim, move="attack", target="f1")) == 1
    assert the(sim).foes[0].intent == "heavy" and not marks(sim)
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0  # Its own block works.


def test_eng01_false_blade_does_not_fool_twice_in_a_row(force: Any) -> None:
    force(HIT)
    sim = facing("false_blade", hits=30)
    use(sim, "false_blade", "attack")
    sim.state.cooldowns.clear()
    move(sim, move="attack", target="f1", skill="false_blade")
    assert the(sim).foes[0].intent == "heavy" and not marks(sim)


def test_eng01_false_pit_asks_where_to_and_back_is_out_of_reach_for_a_turn(force: Any) -> None:
    force(HIT)
    sim = facing("false_pit", foes=TWO, hits=30)
    use(sim, "false_pit", "attack")
    assert the(sim).exchange == 1  # The turn waits for the answer.
    ask = {"move": "attack", "target": "f1", "skill": "false_pit"}
    card = str(fight_card(sim.state, sim.rules, {**ask, "stat": "vigor", "choice": "back"}))
    assert "out of reach next turn" in card
    move(sim, **ask, choice="back")
    assert marks(sim) == {"out of reach": 1}
    assert "f1" not in [f.id for f in the(sim).reachable]
    shows(shows(sim, 0, "strike"), 1, "guard")
    force(MISS)
    assert damage(move(sim, move="attack", target="f2")["events"]) == 0
    assert "f1" in [f.id for f in the(sim).reachable] and not marks(sim)


def test_eng01_false_pit_toward_you_opens_the_foe_for_a_turn(force: Any) -> None:
    force(HIT)
    sim = facing("false_pit", hits=30)
    whole = percent(sim)
    use(sim, "false_pit", "attack")  # Alone, it is not asked about.
    assert marks(sim) == {"guard open": 1} and percent(sim) == whole // 2
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 2
    assert not marks(sim) and percent(sim) == whole


def test_eng01_shimmer_blurs_until_you_hit_and_not_among_doubles(force: Any, luck: Any) -> None:
    force(MISS)
    luck(1)
    sim = facing("shimmer", *MANY, hits=30)
    assert damage(use(sim, "shimmer")["events"]) == 0
    force(HIT)
    attack(sim)
    assert marks(sim) == {"sees you clearly": 1}
    force(MISS)
    assert damage(missed(sim)["events"]) > 0
    use(sim, "shimmer")
    assert not marks(sim) and damage(missed(sim)["events"]) == 0  # A new blur is one for all.
    use(sim, "shimmer")
    use(sim, "make_doubles")
    assert damage(missed(sim)["events"]) > 0  # It picks the character, and no blur helps.


def test_eng01_shimmer_lasts_three_turns(force: Any, luck: Any) -> None:
    force(MISS)
    luck(1)
    sim = facing("shimmer", hits=30)
    use(sim, "shimmer")
    assert [damage(missed(sim)["events"]) > 0 for _ in range(3)] == [False, False, True]


def test_eng01_play_dead_slips_attacks_and_adds_to_the_next_hit(force: Any) -> None:
    sim = facing("play_dead", hits=30)
    assert damage(use(sim, "play_dead", "flee", intent="heavy")["events"]) == 0
    force(MISS)
    missed(sim)
    force(HIT)
    assert [struck(attack(sim)) for _ in range(2)] == [2, 1]


def test_eng01_false_arrows_halve_the_others_attacks(force: Any) -> None:
    force(HIT)
    sim = facing("false_arrows", foes=TWO, hits=30)
    whole = damage(attack(sim)["events"])
    halved = damage(use(sim, "false_arrows", "attack")["events"])
    assert halved == pytest.approx(whole / 2, abs=1) and halved > 0
    assert damage(attack(sim)["events"]) == whole


def test_eng01_wrong_face_turns_the_others_on_one(force: Any) -> None:
    force(HIT)
    sim = facing("wrong_face", foes=THREE, hits=30)
    done = use(sim, "wrong_face", "attack", target="f2")
    assert damage(done["events"]) == 0 and lost(done, "f2") == 2 == struck(done, "f2")
    ask = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "wrong_face"}
    shows(armed(sim, "guard"), 0, "strike")
    assert "no other foe is about to attack" in no(sim, "fight_move", **ask)


def test_eng01_false_crowd_scares_off_the_weak_and_the_heavy_attack(force: Any) -> None:
    force(HIT)
    sim = facing("false_crowd", foes=THREE, hits=30)
    the(sim).foes[2].hits_left = 1
    use(sim, "false_crowd", intent="guard")  # A heavy attack follows a block.
    assert [f.id for f in the(sim).standing] == ["f1", "f2"]
    seen = []
    for _ in range(3):
        seen.append(the(sim).foes[0].intent)
        wait(sim, "guard")
    assert seen == ["strike"] * 3 and the(sim).foes[0].intent == "heavy"


def test_eng01_in_an_unreal_world_a_miss_hits_another_foe(force: Any, luck: Any) -> None:
    force(MISS)
    luck(1)
    sim = facing("nothing_is_real", foes=TWO, hits=30)
    done = use(sim, "nothing_is_real")
    assert damage(done["events"]) == 0 and (lost(done, "f1"), lost(done, "f2")) == (1, 1)
    luck(2)
    assert damage(missed(sim)["events"]) > 0


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_a_false_wound_hurts_for_two_turns_after(force: Any) -> None:
    force(HIT)
    sim = facing("see_and_believe", hits=30)
    done = use(sim, "see_and_believe", "attack")
    assert struck(done) == 1 and marks(sim) == {"false wound": 2}
    assert [lost(wait(sim), "f1") for _ in range(3)] == [1, 1, 0]


def test_eng01_hide_among_doubles_needs_each_path_for_its_part(force: Any) -> None:
    sim = facing("hide_among_doubles", hits=30)
    assert damage(use(sim, "hide_among_doubles", "flee")["events"]) == 0 and doubles(sim) == 0
    sim = facing("hide_among_doubles", *MANY, "slip_away", hits=30)
    use(sim, "hide_among_doubles", "flee")
    assert doubles(sim) == 2 and hidden(sim)


def test_eng01_bent_light_sends_the_first_attack_elsewhere(force: Any) -> None:
    force(MISS)
    sim = facing("bend_the_light", foes=TWO, hits=30)
    done = use(sim, "bend_the_light")
    assert (lost(done, "f1"), lost(done, "f2")) == (0, 1)
    assert len(of(done["events"], "blow_strayed")) == 1 and damage(done["events"]) > 0
    sim = facing("bend_the_light", hits=30)
    done = use(sim, "bend_the_light")
    assert damage(done["events"]) == 0 and struck(done) == 0


def test_eng01_false_fire_burns_one_and_stops_the_rest(force: Any) -> None:
    force(HIT)
    sim = facing("false_fire", foes=TWO, hits=30)
    done = use(sim, "false_fire", "attack")
    assert "burning" in on(sim) and damage(done["events"]) == 0
    assert damage(use(sim, "false_fire", "attack")["events"]) > 0  # Not twice in a row (the lock rule).


# The page ---------------------------------------------------------------------------------------------------


def test_ui_the_page_unlocks_at_false_pits_question_and_at_its_answer(
    force: Any, tmp_path: Path, capsys: Any
) -> None:
    """Each hand-back changes the screen's version, or the page stays locked on "Sent"."""
    woke = {"affinity": "illusion", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}
    table = Table(
        tmp_path,
        capsys,
        ("affinity_value_changed", {**woke, "tenths": 0}),
        ("affinity_woke", woke),
        ("skill_gained", {"skill": "false_pit", "rank": 1, "rarity": "common"}),
    )
    force(HIT)
    table("begin", "I open a pit that isn't there beside the first hound")
    versions = [table.screen()["version"]]
    cast = {"move": "attack", "stat": "vigor", "target": "f1", "skill": "false_pit"}
    assert "the player chooses now" in table("tool", "fight_move", json.dumps(cast))
    versions.append(table.screen()["version"])
    (tmp_path / "p.md").write_text("The first hound shies from the hole.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    labels = {"back": "Make it jump back", "toward you": "Make it jump toward me"}
    offers = [{"label": said, "fight": {**cast, "choice": c}} for c, said in labels.items()]
    table("tool", "suggest_actions", json.dumps({"actions": offers}))
    table("commit")
    versions.append(table.screen()["version"])
    said = table("begin", "I make it jump toward me")
    if "guard open" not in said:
        said = table("tool", "fight_move", json.dumps(offers[1]["fight"]))
    assert "guard open" in said, said
    versions.append(table.screen()["version"])
    assert len(set(versions)) == 4
