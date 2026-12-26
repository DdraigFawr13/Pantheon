"""The Common skills of Mind, Song, Shadow, Binding and Space that were copies (MF16.S9b, D-251;
docs/specs/varied-skills/s9.md): one test or two for each rule, at the moment it matters."""

from typing import Any

import pytest

from pantheon.engine import adapted_talents, own
from pantheon.engine.checks import outcome_for
from pantheon.engine.magic import apply_condition
from pantheon.engine.own import varied_s9 as rules
from pantheon.engine.own.parts import Check
from pantheon.engine.timeline import Simulation
from pantheon.narrator.notices import check_notice
from tests.engine.own.test_hooks import COST, HIT
from tests.engine.own.test_shadow import TWO, the
from tests.engine.own.test_varied_s6 import BIG, PLAIN, THREE, blow, card, play, shows
from tests.engine.test_magic import DATA, damage, force
from tests.engine.test_own import MISS as FAILURE
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import do, no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return own.foe_marks(sim.state, DATA, the(sim).foes[n])


def bonus(sim: Simulation, how: str) -> int:
    return sum(n for _, n in own.check_bonuses(sim.state, DATA, Check(how, None, "f1", None)))


# Mind -------------------------------------------------------------------------------------------------------


def test_eng01_a_word_that_fells_a_foe_makes_the_rest_easier_to_talk_down(force: Any) -> None:
    sim = facing("dread_word", foes=TWO, hits=2)
    force(HIT)
    play(armed(sim), "dread_word")
    assert bonus(sim, "settle") == 0
    play(armed(sim), "dread_word")
    assert (bonus(sim, "settle"), bonus(sim, "attack")) == (20, 0)


def test_eng01_the_foreseen_attack_misses_in_the_turn_chosen(force: Any) -> None:
    sim = facing("foreseen_blow", foes=TWO)
    force(COST)
    play(armed(sim), "foreseen_blow", "guard", choice="2")
    armed(sim)
    assert "has not passed" in no(
        sim, "fight_move", move="guard", stat="resolve", skill="foreseen_blow", choice="1"
    )
    assert "saw it coming" not in play(sim, how="guard")["result"]["summary"]
    done = play(armed(sim), how="guard")
    assert done["result"]["summary"].count("saw it coming") == 1  # The first of two.
    assert damage(done["events"]) > 0


def test_eng01_a_thread_that_is_cut_is_not_the_roll_that_is_made() -> None:
    sim = facing("x_seer_fate_s_thread", foes=TWO)
    for cut in (False, True):
        play(armed(sim), "x_seer_fate_s_thread", "guard")
        seen = adapted_talents.next_roll(sim.state)
        assert seen and any("Fate's Thread: with your next roll" in c for c in own.chips(sim.state, DATA))
        done = play(armed(sim), how="guard", **({"choice": rules.CUT} if cut else {}))
        rolled = next(p["roll"] for t, p in done["events"] if t == "check_resolved")
        assert (rolled == seen) is not cut
        assert not adapted_talents.next_roll(sim.state)


@pytest.mark.parametrize(("choice", "then"), [("attack", "strike"), ("block", "guard")])
def test_eng01_a_foe_does_what_it_was_told_next_turn(force: Any, choice: str, then: str) -> None:
    sim = facing("y_suggestion")
    force(HIT)
    shows(sim, "guard")  # A heavy attack was to come.
    play(sim, "y_suggestion", "cast", target="f1", choice=choice)
    assert the(sim).foes[0].intent == then


def test_eng01_calm_grows_until_an_attack_costs_hp(force: Any) -> None:
    sim = facing("y_mind_blank")
    force(HIT)
    grown = []
    for skill in ("y_mind_blank", None, "y_mind_blank", None):
        play(armed(sim), skill, "guard")
        grown.append(bonus(sim, "attack"))
    assert grown == [5, 10, 15, 15]
    force(FAILURE)
    play(armed(sim), how="guard")
    assert bonus(sim, "attack") == 0


def test_eng01_a_parry_learns_one_kind_of_attack(force: Any) -> None:
    sim = facing("mindsight_parry")
    (foe,) = shows(sim, "heavy")
    force(COST)
    play(sim, "mindsight_parry", "guard")
    assert marks(sim) == {}
    force(HIT)
    shows(sim, "heavy")
    play(sim, "mindsight_parry", "guard")
    shows(sim, "heavy")
    assert blow(sim, foe) == BIG * 67 // 100
    shows(sim, "strike")
    assert blow(sim, foe) == PLAIN


def test_eng01_two_foes_take_each_other_for_you(force: Any) -> None:
    sim = facing("crowded_room", foes=THREE)
    force(COST)
    foes = shows(sim, "heavy", "strike", "strike")
    done = play(sim, "crowded_room", "guard", choice="fool f1 f2")
    assert [struck(done, f.id) for f in foes] == [0, 1, 0]  # The heavy attack went at the other.
    shows(sim, "strike", "strike", "strike")
    assert [blow(sim, f) for f in foes] == [0, 0, PLAIN]
    force(HIT)
    play(sim, target="f2")
    assert (marks(sim, 0), marks(sim, 1)) == ({}, {})  # The turn it lasted to is over.
    play(sim, "crowded_room", "guard", choice="fool f1 f3")
    assert not own.foe_marks(sim.state, DATA, foes[0])  # Stopped a short while ago.
    assert marks(sim, 2)


def test_eng01_a_hit_makes_a_fooled_foe_see_again(force: Any) -> None:
    sim = facing("crowded_room", foes=TWO)
    force(HIT)
    play(armed(sim), "crowded_room", "guard")
    assert marks(sim, 0) and marks(sim, 1)
    done = play(armed(sim), target="f1")
    assert "sees clearly again" in done["result"]["summary"]


def test_eng01_the_aura_is_a_plain_block_against_one(force: Any) -> None:
    sim = facing("crowded_room")
    force(HIT)
    play(armed(sim), "crowded_room", "guard")
    assert marks(sim) == {}


# Song -------------------------------------------------------------------------------------------------------


def test_eng01_a_lullaby_heals_on_in_turns_that_no_foe_attacks(force: Any) -> None:
    sim = facing("mending_hum")
    sim.emit("effect_applied", {"kind": "damage", "amount": 60, "source": "test", "reason": "test"})
    force(HIT)

    def healed(done: dict[str, Any]) -> int:
        own_heal = (p for t, p in done["events"] if t == "effect_applied" and p["kind"] == "heal")
        return sum(p["amount"] for p in own_heal if p["reason"] == "Lullaby" and p["source"] == "own")

    share = -(-sim.state.max_hp * 4 // 100)
    shows(sim, "guard")
    assert healed(play(sim, "mending_hum", "cast")) == share
    shows(sim, "strike")
    assert healed(play(sim, how="guard")) == 0  # Blocked, but it did attack.
    for left in (share, share, 0):
        shows(sim, "guard")
        assert healed(play(sim, how="guard")) == left


def test_eng01_each_word_works_once_on_each_foe(force: Any) -> None:
    sim = facing("x_cantor_command_voice", foes=TWO)
    force(HIT)
    voice = {"skill": "x_cantor_command_voice", "how": "cast"}
    play(armed(sim), **voice, target="f1", choice="drop")
    foe = the(sim).foes[0]
    assert foe.conditions.get("disarmed") == 2 and not foe.conditions.get("held")
    done = play(armed(sim), **voice, target="f1", choice="speak")
    assert "weak to" in done["result"]["summary"] and "will show" in done["result"]["summary"]
    assert not foe.conditions.get("held")
    done = play(armed(sim), **voice, target="f1", choice="halt")
    assert any(t == "condition_applied" and p["condition"] == "held" for t, p in done["events"])
    sim.state.cooldowns.clear()
    again = {"move": "cast", "stat": "resolve", "skill": "x_cantor_command_voice", "choice": "drop"}
    assert "has heard drop already" in no(sim, "fight_move", **again, target="f1")
    play(armed(sim), **voice, target="f2", choice="drop")


def test_eng01_a_shield_rings_and_hurts_the_others(force: Any) -> None:
    sim = facing("bellsong_blow", foes=TWO)
    force(HIT)
    shows(sim, "guard", "strike")
    done = play(sim, "bellsong_blow")
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 1]
    shows(sim, "strike", "strike")
    done = play(sim, "bellsong_blow")
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 0]


def test_eng01_a_ringing_foe_pays_for_the_next_song_hit_on_another(force: Any) -> None:
    sim = facing("strike_the_bell", foes=TWO)
    force(HIT)
    play(armed(sim), "strike_the_bell")
    assert marks(sim)["rings"] == 2
    assert struck(play(armed(sim), target="f2"), "f1") == 0  # No Song in it.
    done = play(armed(sim), "strike_the_bell", target="f2")
    assert [struck(done, f) for f in ("f1", "f2")] == [1, 1]
    assert "rings" not in marks(sim) and marks(sim, 1)["rings"] == 2


# Shadow -----------------------------------------------------------------------------------------------------


def test_eng01_dusk_waits_for_the_foes_next_attack(force: Any) -> None:
    sim = facing("pinch_of_night")
    force(HIT)
    play(armed(sim), "pinch_of_night")
    (foe,) = shows(sim, "guard")
    play(sim, how="guard")
    shows(sim, "heavy")
    assert blow(sim, foe) == BIG // 2
    play(sim, how="guard")
    shows(sim, "heavy")
    assert blow(sim, foe) == BIG


def test_eng01_a_foe_that_held_back_loses_sight_of_you(force: Any) -> None:
    sim = facing("veil_of_soot", foes=TWO)
    force(HIT)
    foes = shows(sim, "guard", "strike")
    play(sim, "veil_of_soot", "guard")
    shows(sim, "heavy", "heavy")
    assert [blow(sim, f) > 0 for f in foes] == [False, True]
    shows(sim, "heavy", "strike")
    play(sim, "veil_of_soot", "guard")
    shows(sim, "heavy", "strike")
    assert blow(sim, foes[0])  # It can't be stopped again so soon.


def test_eng01_nobody_hears_you_go_nor_come(force: Any) -> None:
    sim = facing("y_silent_steps", foes=TWO)
    force(HIT)
    assert "10 more chances in 100" in card(sim, move="flee", skill="y_silent_steps")
    done = play(armed(sim), "y_silent_steps", "flee")
    assert done["result"]["fight_over"]
    assert own.lasting(sim.state, DATA)[0]["name"] == "Silent Steps"
    do(sim, "start_fight", foes=[{**f, "name": f"Other {n}"} for n, f in enumerate(TWO)], reason="they wait")
    foes = shows(sim, "heavy", "strike")
    assert [blow(sim, f) for f in foes] == [0, 0]
    assert not own.lasting(sim.state, DATA)
    play(sim, how="guard")
    shows(sim, "heavy", "strike")
    assert all(blow(sim, f) for f in foes)


def test_eng01_a_failed_flight_is_heard(force: Any) -> None:
    sim = facing("y_silent_steps")
    force(FAILURE)
    play(armed(sim), "y_silent_steps", "flee")
    assert not own.lasting(sim.state, DATA)


# Binding ----------------------------------------------------------------------------------------------------


def test_eng01_the_hardest_attack_goes_back_to_its_maker(force: Any) -> None:
    sim = facing("debt_ward", foes=TWO)
    force(HIT)
    foes = shows(sim, "strike", "heavy")
    was = [f.hp for f in foes]
    costs = DATA.combat.blow_cost(sim.state.tier, blow(sim, foes[1]))
    done = play(sim, "debt_ward", "guard")
    assert damage(done["events"]) == 0
    assert was[0] == foes[0].hp and 0 < was[1] - foes[1].hp <= costs


def test_eng01_a_condition_goes_to_another_foe(force: Any) -> None:
    sim = facing("slip_the_knot", foes=TWO)
    force(HIT)
    ask = {"move": "flee", "stat": "resolve", "skill": "slip_the_knot"}
    assert "no foe has a condition" in no(sim, "fight_move", **ask, target="f2")
    one, two = shows(sim, "strike", "strike")
    apply_condition(sim, one, "blinded", 3)
    choice = "blinded from f1"
    assert "another foe" in no(sim, "fight_move", **ask, target="f1", choice=choice)
    play(sim, "slip_the_knot", "flee", target="f2", choice=choice)
    assert not one.conditions.get("blinded") and two.conditions["blinded"] == 3
    assert the(sim).extra_move


def test_eng01_a_foe_stopped_lately_does_not_take_a_hold(force: Any) -> None:
    sim = facing("slip_the_knot", foes=THREE)
    one, two, _ = shows(sim, "strike", "strike", "strike")
    apply_condition(sim, one, "held", 2)
    two.own["stopped"] = 1
    play(sim, "slip_the_knot", "flee", target="f2", choice="held from f1")
    assert one.conditions["held"] == 2 and not two.conditions.get("held")


@pytest.mark.parametrize(
    ("thing", "does", "other"), [("attack", "strike", "guard"), ("block", "guard", "strike")]
)
def test_eng01_a_hex_costs_a_hit_each_time_and_three_times(
    force: Any, thing: str, does: str, other: str
) -> None:
    sim = facing("x_hexer_hex", hits=20)
    force(HIT)
    shows(sim, does)
    assert struck(play(sim, "x_hexer_hex", "cast", target="f1", choice=thing)) == 0  # It is held.
    taken = []
    for shown in (does, other, does, does, does):
        shows(sim, shown)
        taken.append(struck(play(sim, how="guard")))
    assert taken == [1, 0, 1, 1, 0]


def test_eng01_a_charm_saves_a_roll_that_fails_by_a_little(monkeypatch: Any) -> None:
    sim = facing("y_lucky_charm")
    play(armed(sim), "y_lucky_charm", "guard")
    (held,) = own.lasting(sim.state, DATA)
    assert held["name"] == "Lucky Charm"
    rolls = iter((100, 0))
    chance = 0
    was = sim.rng.roll

    def roll(stream: str, sides: int) -> int:
        """First a roll that nothing saves, then one that 10 more chances would have."""
        return (100 if next(rolls) else chance + 20) if stream == "checks" else was(stream, sides)

    monkeypatch.setattr(sim.rng, "roll", roll)
    done = play(armed(sim))
    first = next(p for t, p in done["events"] if t == "check_resolved")
    assert first["outcome"] == "failure" and "saved_by" not in first and own.lasting(sim.state, DATA)
    chance = first["chance"]
    done = play(armed(sim))
    second = next(p for t, p in done["events"] if t == "check_resolved")
    assert outcome_for(second["chance"], second["roll"]).value == "failure"
    assert (second["outcome"], second["saved_by"]) == ("success_at_cost", "Lucky Charm")
    assert "a failure that Lucky Charm saved" in check_notice(second)
    assert not own.lasting(sim.state, DATA)


def test_eng01_a_chained_foe_attacks_only_when_you_do(force: Any) -> None:
    sim = facing("chainbound_parry", foes=TWO)
    force(COST)
    shows(sim, "strike", "guard")
    play(sim, "chainbound_parry", "guard")
    assert marks(sim)["chained"] == 1 and not marks(sim, 1)  # An elite: next turn only.
    shows(sim, "strike", "guard")
    assert damage(play(sim, how="guard")["events"]) == 0
    sim = facing("chainbound_parry", foes=TWO)
    force(COST)
    shows(sim, "strike", "guard")
    play(sim, "chainbound_parry", "guard")
    shows(sim, "strike", "guard")
    assert damage(play(sim, target="f2")["events"]) > 0


def test_eng01_the_seal_closes_on_who_stepped_on_it(force: Any) -> None:
    sim = facing("sealed_step", foes=TWO)
    force(HIT)
    shows(sim, "strike", "guard")
    play(sim, "sealed_step", "guard")
    foes = shows(sim, "heavy", "heavy")
    assert "seal closes on Brute" in card(sim, move="guard", choice=rules.CLOSE)
    force(FAILURE)
    play(sim, how="guard", choice=rules.CLOSE)
    held = [p["foe"] for t, p in sim.events if t == "condition_applied" and p["condition"] == "held"]
    assert held == [foes[0].id]
    assert "nothing to choose" in no(sim, "fight_move", move="guard", stat="vigor", choice=rules.CLOSE)


# Space ------------------------------------------------------------------------------------------------------


def test_eng01_a_blink_leaves_the_fight_or_goes_behind_a_foe(force: Any) -> None:
    sim = facing("short_fold", foes=TWO)
    force(FAILURE)  # It never rolls.
    done = play(armed(sim), "short_fold", "flee", choice="behind f1")
    assert "Brute attacks where the character stood." in done["result"]["summary"]
    assert damage(done["events"]) > 0  # The other one.
    force(HIT)
    shows(sim, "guard", "strike")
    assert struck(play(sim)) == 1  # Its block doesn't help it.
    shows(sim, "guard", "strike")
    assert struck(play(sim)) == 0
    assert play(armed(sim), "short_fold", "flee")["result"]["fight_over"]


def test_eng01_a_block_reaches_into_the_next_turn(force: Any) -> None:
    plain = facing("bent_path")
    force(FAILURE)
    whole = damage(play(armed(plain))["events"])
    for result, share in ((HIT, 50), (COST, 30)):
        sim = facing("bent_path")
        force(result)
        play(armed(sim), "bent_path", "guard")
        force(FAILURE)
        half = damage(play(armed(sim))["events"])
        assert abs(half - whole * (100 - share) / 100) <= 1
        assert damage(play(armed(sim))["events"]) == whole


def test_eng01_only_an_arm_goes_through_the_fold(force: Any) -> None:
    sim = facing("edge_of_the_fold")
    force(FAILURE)
    whole = damage(play(armed(sim))["events"])
    assert abs(damage(play(armed(sim), "edge_of_the_fold")["events"]) - whole / 2) <= 1
    force(HIT)
    done = play(armed(sim), "edge_of_the_fold")
    assert struck(done) == 1 and abs(damage(done["events"]) - whole / 2) <= 1


def test_eng01_a_spell_is_undone_and_its_magic_kept(force: Any) -> None:
    fire = {**TWO[0], "affinity": "flame"}
    sim = facing("x_arcanist_counterspell", foes=(fire, TWO[1]))
    force(HIT)
    ask = {"move": "guard", "stat": "intellect", "skill": "x_arcanist_counterspell"}
    assert "has no affinity" in no(sim, "fight_move", **ask, target="f2")
    alone = facing(foes=(TWO[1],))
    force(FAILURE)
    one = damage(play(armed(alone))["events"])
    force(HIT)
    done = play(armed(sim), "x_arcanist_counterspell", "guard", target="f1")
    assert damage(done["events"]) == one  # The other's attack, with no block at all.
    assert own.counts_as(sim.state, DATA, None) == ["flame"]
    play(armed(sim))
    assert own.counts_as(sim.state, DATA, None) == []


def test_eng01_a_door_shuts_on_an_arm_or_holds_it(force: Any) -> None:
    for choice, hits, held in (("shut", 1, 0), ("hold", 0, 1)):
        sim = facing("bad_door", foes=TWO)
        force(HIT)
        done = play(armed(sim), "bad_door", "guard", choice=choice)
        assert [struck(done, f) for f in ("f1", "f2")] == [hits, 0]
        assert the(sim).foes[0].conditions.get("held", 0) == held


def test_eng01_a_hit_cancels_the_turns_part_of_the_pain(force: Any) -> None:
    lost = []
    for result in (FAILURE, HIT):
        sim = facing("spread_the_pain")
        force(COST)
        shows(sim, "heavy")
        play(sim, "spread_the_pain", "guard")
        due = list(the(sim).harm)
        assert due and due[0] > 0
        force(result)
        apply_condition(sim, shows(sim, "guard")[0], "shaken", 2)  # So its block takes no hit.
        done = play(sim)["events"]
        lost.append(sum(p["amount"] for t, p in done if t == "effect_applied" and p["kind"] == "damage"))
    assert lost[0] > 0 and lost[1] == 0


# Outside a fight --------------------------------------------------------------------------------------------


def test_eng01_what_works_outside_a_fight_needs_no_roll(force: Any) -> None:
    sim = facing("y_mind_blank", "y_lucky_charm", "slip_the_knot", "short_fold")
    play(armed(sim), "short_fold", "flee")
    use = {"purpose": "use", "stat": "resolve", "challenge_tier": 1}
    for skill in ("y_mind_blank", "y_lucky_charm"):
        sim.state.cooldowns.clear()
        do(sim, "cast", skill=skill, **use, target="me")
        assert "already" in no(sim, "cast", skill=skill, **use, target="me")
    assert {h["name"] for h in own.lasting(sim.state, DATA)} == {"Mind Blank", "Lucky Charm"}
    done = do(sim, "cast", skill="slip_the_knot", **use, target="the rope")
    assert not any(t == "check_resolved" for t, _ in done["events"])
