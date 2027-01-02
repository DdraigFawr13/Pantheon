"""The joined skills between two of MF15's affinities (MF15.S10, D-247; docs/specs/joined-new.md), and Held
Edge from ChatGPT's version (MF21.S7d, D-309).
What each does is taken from that spec. The rules are ENG-01's."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import summoning
from pantheon.engine.own.arcane import CAST
from pantheon.engine.own.conjuring import things
from pantheon.engine.own.parts import marked
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_force import near, on, shown, shows, use, wait
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted_s6 import luck
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force", "luck"]  # The fixtures are imported so pytest finds them here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
ALL = tuple(s.id for s in DATA.skills if any(e.startswith("own_mf7_") for e in s.effects) and s.id in (
    "pendulum", "bursting_double", "throw_what_stands", "teach_a_spell", "buried_spell", "brew_poison",
    "imaginary_poison", "poisoned_long_ago", "hourglass", "sand_copy", "arm_your_creature", "take_its_turn",
    "held_edge",
))  # fmt: skip
STAND = ("conjure_sword", "conjure_shield", "conjure_net")
CALL = ("summon_hunter", "summon_giant", "send_it_forward", "fight_as_one")
DOSE = ("poison_dart", "paralyse")


def ready(*skills: str, foes: Any = None, hits: int = 40) -> Simulation:
    sim = facing(*skills, **({"foes": foes} if foes else {}))
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def chips(sim: Simulation) -> str:
    return " | ".join(own.chips(sim.state, DATA))


def marks(sim: Simulation, n: int = 0) -> dict[str, int]:
    return dict(own.foe_marks(sim.state, DATA, the(sim).foes[n]))


def kept(sim: Simulation, key: str, to: Any, foe: str | None = None) -> Simulation:
    sim.emit("own_changed", {"key": key, "to": to, **({"foe": foe} if foe else {})})
    return sim


def make(sim: Simulation, *kinds: str) -> Simulation:
    return kept(sim, "things", " ".join(f"{k}:{the(sim).exchange}" for k in kinds))


def up(sim: Simulation) -> list[str]:
    return [t.kind for t in things(sim.state)]


def hurt(sim: Simulation, intent: str = "strike", **more: Any) -> int:
    """The HP a turn of attacks costs a character whose own attack fails."""
    sim.state.wounds = 0
    return damage(move(armed(sim, intent), move="attack", target="f1", **more)["events"])


def refused(sim: Simulation, skill: str, how: str = "guard", **more: Any) -> str:
    sim.state.cooldowns.clear()
    return no(armed(sim), "fight_move", move=how, stat="vigor", skill=skill, **more)


def burns(done: dict[str, Any]) -> list[str]:
    """Who was set alight in this turn; a burn of 1 turn is over at its end."""
    return [e["foe"] for e in of(done["events"], "condition_applied") if e["condition"] == "burning"]


def called(sim: Simulation, skill: str = "summon_hunter") -> Simulation:
    use(sim, skill, intent="guard")
    return sim


# Pendulum ---------------------------------------------------------------------------------------------------


def test_eng01_a_pendulum_comes_back_every_two_turns_harder_and_stops_after_three(force: Any) -> None:
    force(HIT)
    sim = ready("pendulum")
    assert struck(use(sim, "pendulum", "attack")) == 1
    assert "Pendulum: comes back in 1 turn" in chips(sim)
    back = [lost(wait(sim), "f1") for _ in range(8)]
    assert back == [0, 1, 0, 2, 0, 3, 0, 0]
    assert "Pendulum" not in chips(sim)


def test_eng01_a_pendulum_you_do_not_block_hits_you_and_never_fells_you(force: Any) -> None:
    force(HIT)
    sim = ready("pendulum")
    use(sim, "pendulum", "attack")
    wait(sim)
    sim.state.wounds = 0
    done = attack(shows(sim, 0, "guard"))
    cost = [e["amount"] for e in of(done["events"], "effect_applied") if e.get("reason") == "Pendulum"]
    assert cost == [-(-sim.state.max_hp * 8 // 100)] and not lost(done, "f1")
    assert [lost(wait(sim), "f1") for _ in range(3)] == [0, 0, 0]
    use(sim, "pendulum", "attack")
    wait(sim)
    sim.state.wounds = sim.state.max_hp - 1
    move(armed(sim, "guard"), move="attack", target="f1")
    assert sim.state.hp == 1


def test_eng01_a_block_can_aim_the_pendulum_and_a_miss_starts_none(force: Any) -> None:
    force(MISS)
    sim = ready("pendulum", foes=TWO)
    use(sim, "pendulum", "attack")
    assert "Pendulum" not in chips(sim)
    force(HIT)
    use(sim, "pendulum", "attack")
    wait(sim)
    done = wait(sim, target="f2")
    assert (lost(done, "f1"), lost(done, "f2")) == (0, 1)


# Bursting Double --------------------------------------------------------------------------------------------


def test_eng01_a_double_bursts_in_the_face_of_whoever_strikes_it(force: Any, luck: Any) -> None:
    force(MISS)
    luck(2)
    sim = ready("make_doubles", "strike_together", "bursting_double")
    use(sim, "bursting_double")
    assert the(sim).counts["double"] == 1  # None stood, so one appears once the attacks are over.
    done = attack(sim)
    assert lost(done, "f1") == 1 and not damage(done["events"]) and not the(sim).counts.get("double")
    use(sim, "make_doubles")
    assert lost(attack(sim), "f1") == 0  # The last one was gone, and with it the force.


def test_eng01_doubles_made_while_one_stands_or_in_the_same_turn_burst_too(force: Any, luck: Any) -> None:
    force(MISS)
    luck(2)
    sim = ready("make_doubles", "strike_together", "bursting_double", foes=TWO)
    use(sim, "make_doubles")
    done = use(sim, "bursting_double")
    assert (lost(done, "f1"), lost(done, "f2")) == (1, 1)
    assert the(sim).counts["double"] == 1  # Both were struck, so a new one steps out.
    kept(sim, "doubles_made", the(sim).exchange)
    luck(2)
    assert "hurt" in chips(sim)
    attack(sim)
    assert the(sim).counts["double"] == 2 and "hurt" in chips(sim)  # All of them, not one alone.


def test_eng01_a_foe_that_strikes_no_double_is_not_hurt(force: Any, luck: Any) -> None:
    force(MISS)
    luck(2)
    sim = ready("make_doubles", "strike_together", "bursting_double")
    use(sim, "make_doubles", intent="guard")
    done = use(sim, "bursting_double", intent="guard")
    assert lost(done, "f1") == 0 and the(sim).counts["double"]  # It only blocks.


def test_eng01_without_its_path_a_bursting_double_is_a_block(force: Any) -> None:
    force(HIT)
    sim = ready("bursting_double")
    use(sim, "bursting_double")
    assert not the(sim).counts.get("double") and not the(sim).own.get("bursting_double")


# Throw What Stands ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "stands", "hits", "gets"),
    [
        ("sword", "burning_sword", 3, {}),
        ("shield", "shield", 2, {"prone": 1}),
        ("net", "net", 2, {"held": 1}),
    ],
)
def test_eng01_each_thing_thrown_does_something_else_and_is_gone(
    force: Any, kind: str, stands: str, hits: int, gets: dict[str, int]
) -> None:
    force(MISS)
    sim = make(ready(*STAND, "throw_what_stands"), stands, "sword" if kind != "sword" else "net")
    use(sim, "throw_what_stands", "attack", "guard", choice=kind)
    assert stands in up(sim) and not on(sim)  # A miss keeps it.
    force(HIT)
    done = use(sim, "throw_what_stands", "attack", choice=kind)
    assert struck(done) - lost(done, "f1") == hits and stands not in up(sim) and len(up(sim)) == 1
    assert {k: n for k, n in on(sim).items() if n} == gets


def test_eng01_only_a_sword_goes_through_a_block_and_nothing_is_thrown_that_does_not_stand(
    force: Any,
) -> None:
    force(HIT)
    sim = ready(*STAND, "throw_what_stands")
    assert "nothing stands beside you" in refused(sim, "throw_what_stands", "attack", target="f1")
    make(sim, "sword", "shield")
    why = refused(sim, "throw_what_stands", "attack", target="f1", choice="net")
    assert "one of ['sword', 'shield']" in why
    assert struck(use(sim, "throw_what_stands", "attack", "guard", choice="shield")) == 0
    assert up(sim) == ["sword", "shield"]
    assert struck(use(sim, "throw_what_stands", "attack", "guard", choice="sword")) == 3
    assert up(sim) == ["shield"]


# Teach a Spell ----------------------------------------------------------------------------------------------


def test_eng01_a_creature_casts_the_last_common_spell_when_it_attacks(force: Any) -> None:
    force(HIT)
    sim = called(ready(*CALL, "teach_a_spell", "arcane_bolt", "cinder_shot"))
    assert "no Common attack spell" in refused(sim, "teach_a_spell")
    use(sim, "cinder_shot", "attack", "guard")
    use(sim, "teach_a_spell")
    assert "your creature casts" in chips(sim)
    on(sim).clear()
    mana = sim.state.mana
    done = wait(sim, choice="attack")
    if not lost(done, "f1"):
        done = wait(sim)
    paid = [e["amount"] for e in of(done["events"], "pool_paid")]
    assert lost(done, "f1") == 2 and paid == [6] and sim.state.mana < mana + 1
    assert on(sim).get("burning")


def test_eng01_with_too_little_mana_the_creature_only_attacks_and_what_it_knows_goes_with_it(
    force: Any,
) -> None:
    force(HIT)
    sim = called(ready(*CALL, "teach_a_spell", "cinder_shot"))
    use(sim, "cinder_shot", "attack", "guard")
    use(sim, "teach_a_spell")
    kept(sim, "creature_attacks", 1)
    kept(sim, "creature_since", 0)
    sim.state.mana_spent = sim.state.max_mana - 2
    done = move(armed(sim, "guard"), move="guard")
    assert lost(done, "f1") == 1 and not of(done["events"], "pool_paid")
    called(sim, "summon_giant")
    assert "casts" not in chips(sim)


def test_eng01_a_creature_sent_forward_casts_at_once(force: Any) -> None:
    force(HIT)
    sim = called(ready(*CALL, "teach_a_spell", "cinder_shot", foes=TWO))
    use(sim, "cinder_shot", "attack", "guard")
    use(sim, "teach_a_spell", intent="guard")
    sim.state.mana_spent = 0  # Enough for the creature's cast.
    done = use(sim, "send_it_forward", "flee", "guard", target="f2")
    assert lost(done, "f2") == 2  # Its own, and the spell's.
    assert burns(done) == ["f2"]


# Buried Spell -----------------------------------------------------------------------------------------------


def test_eng01_a_buried_spell_waits_for_the_first_attacker_from_next_turn(force: Any) -> None:
    force(HIT)
    sim = ready("buried_spell", "cinder_shot", foes=TWO)
    cost = next(s.cost for s in DATA.skills if s.id == "cinder_shot")
    before = sim.state.mana_spent
    done = use(sim, "buried_spell", choice="cinder_shot")
    assert not lost(done, "f1")  # Not in the turn it is buried in.
    spent = sum(e["amount"] for e in of(done["events"], "pool_paid"))
    assert spent == cost and sim.state.mana_spent >= before
    assert "waits for the first foe" in chips(sim)
    assert "buried already" in refused(sim, "buried_spell", choice="cinder_shot")
    assert not lost(wait(sim), "f1") and "waits for the first foe" in chips(sim)  # Nobody attacks.
    armed(sim, "guard")
    shows(sim, 1, "strike")
    done = move(sim, move="guard")
    assert (lost(done, "f1"), lost(done, "f2")) == (0, 1) and burns(done) == ["f2"]
    assert "waits" not in chips(sim)


def test_eng01_what_steps_on_it_attacks_a_quarter_less_and_it_counts_as_cast(force: Any) -> None:
    force(MISS)
    whole = hurt(ready("buried_spell", "arcane_bolt"), "heavy")
    sim = ready("buried_spell", "arcane_bolt")
    use(sim, "buried_spell", intent="guard", choice="arcane_bolt")
    assert hurt(sim, "heavy") == near(whole * 3 / 4)
    assert the(sim).own[CAST] == the(sim).exchange - 1 and not marked(sim.state, CAST)
    assert hurt(sim, "heavy") == whole


def test_eng01_only_a_common_attack_spell_can_be_buried(force: Any) -> None:
    sim = ready("buried_spell", "arcane_beam", "arcane_ward")
    assert "no Common attack spell" in refused(sim, "buried_spell")
    sim.state.skills["cinder_shot"] = 1
    assert "one of ['cinder_shot']" in refused(sim, "buried_spell", choice="arcane_ward")
    sim.state.mana_spent = sim.state.max_mana - 16
    assert "too little is left" in refused(sim, "buried_spell", choice="cinder_shot")


# Brew Poison, Imaginary Poison, Poisoned Long Ago -----------------------------------------------------------


@pytest.mark.parametrize(("choice", "n"), [("1 dose", 1), ("2 doses", 2)])
def test_eng01_brewed_doses_cost_mana_and_need_no_hit(force: Any, choice: str, n: int) -> None:
    force(MISS)
    sim = ready(*DOSE, "brew_poison", foes=TWO)
    done = use(sim, "brew_poison", intent="guard", choice=choice)
    assert marks(sim) == {"doses": n} and not marks(sim, 1)
    assert [e["amount"] for e in of(done["events"], "pool_paid")] == [12 * n]
    use(sim, "brew_poison", choice=choice, target="f2")
    assert marks(sim, 1) == {"doses": n}


def test_eng01_brewed_doses_fell_a_foe_at_once(force: Any) -> None:
    force(MISS)
    sim = kept(ready(*DOSE, "brew_poison", hits=2), "doses", 3, "f1")
    done = use(sim, "brew_poison", intent="heavy", choice="1 dose")
    assert the_fight_is_over(sim) and not damage(done["events"])


def the_fight_is_over(sim: Simulation) -> bool:
    return sim.state.fight is None


def test_eng01_a_common_foe_faints_from_poison_it_believes_in(force: Any) -> None:
    force(HIT)
    sim = ready(*DOSE, "imaginary_poison", foes=THREE[2:], hits=5)
    use(sim, "imaginary_poison", "attack")  # 1 hit and 1 real dose: 4 left, and 5 doses are worth 2.5.
    foe = the(sim).foes[0]
    assert foe.hits_left == 4 and marks(sim) == {"doses": 1, "doses it believes in": 4}
    kept(sim, "doses", 4, "f1")  # 8 in all: exactly the 4 hits it has left; alone they are worth 2.
    done = wait(sim)
    assert foe.settled and not foe.hp and of(done["events"], "foe_settled")
    assert "faints" in done["result"]["summary"]


def test_eng01_it_faints_from_what_a_turns_end_leaves_of_it(force: Any) -> None:
    force(HIT)
    sim = ready(*DOSE, *STAND, "imaginary_poison", foes=THREE[2:], hits=5)
    use(sim, "imaginary_poison", "attack")
    foe = the(sim).foes[0]
    kept(sim, "doses", 2, "f1")  # 6 in all are worth 3 hits, and it has 4 left until the sword attacks.
    every = next(t for t in DATA.own_things if t.id == "things_that_stand").params["every"]
    kept(sim, "things", f"sword:{the(sim).exchange - every}")  # It attacks at the end of this very turn.
    wait(sim)
    assert foe.settled


def test_eng01_it_stops_believing_after_three_turns_and_a_second_use_adds_nothing(force: Any) -> None:
    force(HIT)
    sim = ready(*DOSE, "imaginary_poison")
    use(sim, "imaginary_poison", "attack")
    wait(sim)
    use(sim, "imaginary_poison", "attack")
    assert marks(sim)["doses it believes in"] == 4
    wait(sim)
    assert "doses it believes in" in marks(sim)
    wait(sim)
    assert "doses it believes in" not in marks(sim)
    kept(sim, "doses", 3, "f1")
    the(sim).foes[0].hits_left = 2  # 4 more would do it.
    wait(sim)
    assert the(sim).foes[0].hp


def test_eng01_an_elite_does_not_faint_but_falls(force: Any) -> None:
    force(HIT)
    sim = ready(*DOSE, "imaginary_poison", foes=(TWO[1], TWO[0]), hits=5)
    kept(sim, "doses", 3, "f1")
    elite = the(sim).foes[0]
    use(sim, "imaginary_poison", "attack")
    assert not elite.hp and not elite.settled


def test_eng01_poisoned_long_ago_counts_the_turns_once_for_each_foe(force: Any) -> None:
    force(HIT)
    sim = ready(*DOSE, "poisoned_long_ago", foes=TWO)
    use(sim, "poisoned_long_ago", "attack")
    assert marks(sim) == {"doses": 1}  # Turn 1.
    wait(sim)
    use(sim, "poisoned_long_ago", "attack")
    assert marks(sim) == {"doses": 2}  # Once for each foe: this hit leaves 1, as others do.
    use(sim, "poisoned_long_ago", "attack", target="f2")
    assert marks(sim, 1) == {"doses": 4}
    late = ready(*DOSE, "poisoned_long_ago")
    for _ in range(7):
        wait(late)
    use(late, "poisoned_long_ago", "attack")
    assert marks(late) == {"doses": 5}


def test_eng01_without_their_path_the_poisons_leave_nothing(force: Any) -> None:
    force(HIT)
    sim = ready("brew_poison", "imaginary_poison", "poisoned_long_ago", hits=2)
    wait(sim)
    assert not of(use(sim, "brew_poison")["events"], "pool_paid")
    use(sim, "poisoned_long_ago", "attack")
    the(sim).foes[0].hits_left = 2
    use(sim, "imaginary_poison", "attack")
    assert the(sim).foes[0].hp and not marks(sim)


# Hourglass --------------------------------------------------------------------------------------------------


def test_eng01_an_hourglass_protects_for_three_turns(force: Any) -> None:
    force(MISS)
    whole = hurt(ready("hourglass"), "heavy")
    sim = ready("hourglass")
    use(sim, "hourglass", intent="guard")
    assert [hurt(sim, "heavy") for _ in range(3)] == [near(whole * 3 / 4), near(whole * 3 / 4), whole]


@pytest.mark.parametrize(("waits", "turns"), [(0, 1), (1, 2), (2, 3), (5, 3)])
def test_eng01_it_gives_back_as_many_turns_as_it_ran(force: Any, waits: int, turns: int) -> None:
    force(HIT)
    whole = ready("hourglass")
    sim = ready("hourglass")
    use(sim, "hourglass")
    for _ in range(waits):
        wait(sim)
    first = move(armed(sim, "guard"), move="guard", choice="turn it over")
    assert not lost(first, "f1") and "attacks on you do" not in chips(sim)
    hits = [1 + (turns > 1), 1 + (turns > 2), 1]
    if turns > 1:
        assert "still at work" in refused(sim, "hourglass")
    assert [struck(attack(sim)) for _ in range(3)] == hits
    assert struck(attack(whole)) == 1


def test_eng01_it_works_from_the_turn_of_the_order_and_not_before_it_ran(force: Any) -> None:
    force(HIT)
    sim = ready("hourglass")
    plain = {"move": "attack", "stat": "vigor", "target": "f1"}
    assert "nothing to choose" in no(armed(sim), "fight_move", **plain, choice="turn it over")
    use(sim, "hourglass")
    done = move(armed(sim), move="attack", target="f1", choice="turn it over")
    assert struck(done) == 2 and struck(attack(sim)) == 1


# Sand Copy --------------------------------------------------------------------------------------------------


def test_eng01_a_copied_sword_attacks_once_at_the_end_of_next_turn(force: Any) -> None:
    force(HIT)
    sim = make(ready(*STAND, "sand_copy"), "shield", "sword")
    first = lost(use(sim, "sand_copy", choice="sword"), "f1")
    assert "Made of sand, for one use: sword" in chips(sim) and up(sim) == ["shield", "sword"]
    assert (first, *(lost(wait(sim), "f1") for _ in range(2))) == (0, 1, 0)


def test_eng01_a_copied_shield_is_apart_from_the_three_and_works_once(force: Any) -> None:
    force(MISS)
    whole = hurt(ready(*STAND, "sand_copy"))
    sim = make(ready(*STAND, "sand_copy"), "shield", "net", "net")
    use(sim, "sand_copy", intent="guard", choice="shield")
    assert up(sim) == ["shield", "net", "net"]
    use(sim, "conjure_net", intent="guard")  # A fourth thing ends the oldest real one, never the copy.
    assert up(sim) == ["net", "net", "net"] and "Made of sand" in chips(sim)
    assert hurt(sim) == near(whole / 2) and "Made of sand" not in chips(sim)
    assert hurt(sim) == whole


def test_eng01_two_copies_of_a_shield_work_once_each(force: Any) -> None:
    force(MISS)
    sim = make(ready(*STAND, "sand_copy"), "shield")
    for n in (1, 2):
        use(sim, "sand_copy", intent="guard", choice="shield")
        assert chips(sim).count("shield") >= n and the(sim).own["sand_shield"] == n


def test_eng01_a_copied_net_and_the_real_one_stop_two_foes_in_one_turn(force: Any) -> None:
    force(MISS)
    sim = make(ready(*STAND, "sand_copy", foes=TWO), "net", "sword")
    use(sim, "sand_copy", intent="guard", choice="net")
    done = wait(sim, "heavy")
    assert not damage(done["events"]) and up(sim) == ["sword"] and "Made of sand" not in chips(sim)
    alone = make(ready(*STAND, "sand_copy", foes=TWO), "net", "net")
    armed(alone, "heavy")
    move(alone, move="guard")
    assert up(alone) == ["net"]  # Two real ones still fall one a turn.


def test_eng01_there_must_be_something_to_copy(force: Any) -> None:
    assert "nothing stands beside you" in refused(ready(*STAND, "sand_copy"), "sand_copy")


# Arm Your Creature, Take Its Turn ---------------------------------------------------------------------------


def test_eng01_a_sword_makes_the_next_attack_of_a_creature_harder(force: Any) -> None:
    force(HIT)
    sim = called(ready(*CALL, "arm_your_creature"))
    use(sim, "arm_your_creature", intent="guard", choice="sword")
    assert "Your creature holds a sword" in chips(sim)
    assert "one of ['shield', 'net']" in refused(sim, "arm_your_creature", choice="sword")
    hits = [lost(wait(sim, choice="attack"), "f1") for _ in range(4)]
    assert [n for n in hits if n] == [3, 1]


def test_eng01_a_shield_lets_it_protect_once_more(force: Any) -> None:
    force(MISS)
    sim = called(ready(*CALL, "arm_your_creature"))
    before = the(sim).own[summoning.USES]
    use(sim, "arm_your_creature", intent="guard", choice="shield")
    assert the(sim).own[summoning.USES] == before + 1


def test_eng01_a_net_holds_the_foe_it_protects_from_even_as_the_creature_goes_home(force: Any) -> None:
    force(MISS)
    sim = called(ready(*CALL, "arm_your_creature", foes=TWO))
    use(sim, "arm_your_creature", intent="guard", choice="net")
    kept(sim, summoning.USES, 1)
    hurt(sim)
    assert not summoning.creature(sim.state) and on(sim).get("held") == 1 and not on(sim, 1).get("held")
    assert "net" not in chips(sim)
    armed(sim, "guard")
    shows(sim, 0, "strike")
    assert not damage(move(sim, move="attack", target="f2")["events"])


def test_eng01_a_net_waits_if_the_foe_was_stopped_a_short_while_ago(force: Any) -> None:
    force(MISS)
    sim = called(ready(*CALL, "arm_your_creature"), "summon_giant")
    use(sim, "arm_your_creature", intent="guard", choice="net")
    kept(sim, "stopped", the(sim).exchange, "f1")
    hurt(sim)
    assert not on(sim).get("held") and "Your creature holds a net" in chips(sim)


def test_eng01_arms_go_with_the_creature(force: Any) -> None:
    force(MISS)
    sim = called(ready(*CALL, "arm_your_creature"))
    use(sim, "arm_your_creature", intent="guard", choice="sword")
    called(sim, "summon_giant")
    assert "holds" not in chips(sim)


@pytest.mark.parametrize("rolls", [HIT, MISS])
def test_eng01_you_move_again_while_your_creature_stands_still_for_three_turns(
    force: Any, rolls: Outcome
) -> None:
    force(rolls)
    sim = called(ready(*CALL, "take_its_turn"), "summon_giant")
    turn, times = the(sim).exchange, the(sim).own[summoning.USES]
    done = use(sim, "take_its_turn", "attack")
    assert the(sim).exchange == turn and struck(done) == (rolls is HIT) and not damage(done["events"])
    assert "Giant: stands still in time, 3 turns" in chips(sim)
    assert "second move" in refused(sim, "take_its_turn", "attack", target="f1") or "still" in chips(sim)
    assert "nothing to choose" in no(armed(sim), "fight_move", move="guard", stat="vigor", choice="attack")
    force(MISS)
    for _ in range(3):
        assert hurt(sim) and the(sim).own[summoning.USES] == times
    assert "Giant: protects you" in chips(sim)
    hurt(sim)
    assert the(sim).own[summoning.USES] == times - 1


def test_eng01_a_still_creature_neither_attacks_nor_goes_forward(force: Any) -> None:
    force(HIT)
    sim = called(ready(*CALL, "take_its_turn"))
    wait(sim, choice="attack")
    wait(sim)
    use(sim, "take_its_turn", "attack")
    assert "stands still" in refused(sim, "send_it_forward", target="f1")
    assert struck(use(sim, "fight_as_one", "attack")) == 1
    assert "stands still in time already" in refused(sim, "take_its_turn", "attack", target="f1")
    assert [lost(wait(sim), "f1") for _ in range(3)] == [0, 0, 1]


# Held Edge --------------------------------------------------------------------------------------------------


def back(done: dict[str, Any]) -> list[int]:
    return [e["mana"] for e in of(done["events"], "pools_restored") if e.get("reason") == "Held Edge"]


def held(*more: str) -> Simulation:
    """The turn after Held Edge: the blade waits."""
    sim = ready("held_edge", *more)
    done = use(sim, "held_edge")
    assert of(done["events"], "form_applied") and not struck(done) and not back(done)
    return sim


@pytest.mark.parametrize(("intent", "without"), [("strike", 1), ("guard", 0)])
def test_eng01_d309_the_first_attack_after_held_edge_does_more_and_gets_past_a_block(
    force: Any, intent: str, without: int
) -> None:
    force(HIT)
    sim = held()
    assert "Held Edge: attack now" in chips(sim)
    done = move(armed(sim, intent), move="attack", target="f1")
    assert struck(done) == 2 and back(done) == [] and "Held Edge" not in chips(sim)
    after = move(armed(sim, intent), move="attack", target="f1")
    assert struck(after) == without and back(after) == []


@pytest.mark.parametrize("roll", [MISS, Outcome.SUCCESS_AT_COST])
def test_eng01_d309_a_poor_roll_spends_the_blade_and_gives_no_mana(force: Any, roll: Outcome) -> None:
    """Nor does a Success at a cost get past a block, as with every rule that goes through one."""
    force(HIT)
    sim = held()
    force(roll)
    done = move(armed(sim, "guard"), move="attack", target="f1")
    assert struck(done) == 0 and back(done) == [] and "Held Edge" not in chips(sim)
    force(HIT)
    assert struck(move(armed(sim, "guard"), move="attack", target="f1")) == 0


def test_eng01_d309_a_turn_with_no_attack_turns_the_blade_back_into_mana_once(force: Any) -> None:
    force(HIT)
    sim = held()
    assert back(wait(sim)) == [8] and "Held Edge" not in chips(sim)
    assert back(wait(sim)) == []
    assert struck(move(armed(sim, "strike"), move="attack", target="f1")) == 1


def test_eng01_d309_the_mana_back_is_never_more_than_is_missing_nor_than_half_the_price(force: Any) -> None:
    force(HIT)
    sim = held()
    sim.state.mana_spent = 3
    assert sum(back(wait(sim))) <= 3
    sim = ready("held_edge")
    sim.state.old_prices = True  # A fight from before prices doubled (MF18.S1): all of it is half.
    use(sim, "held_edge")
    assert "up to 4 mana" in chips(sim) and back(wait(sim)) == [4]


def test_eng01_d309_only_the_first_of_two_attacks_in_a_turn_has_the_blade(force: Any) -> None:
    force(HIT)
    sim = held(*CALL, "take_its_turn")
    called(sim)  # No attack this turn, so the mana comes back.
    sim.state.cooldowns.clear()
    use(sim, "held_edge")
    first = use(sim, "take_its_turn", "attack", intent="guard")
    assert struck(first) == 2
    second = move(shows(sim, 0, "guard"), move="attack", target="f1")
    assert struck(second) == 0 and back(second) == []


def test_ui_d309_the_odds_card_shows_what_the_blade_does_to_a_block(force: Any) -> None:
    force(HIT)
    sim = armed(held(), "guard")
    with_it = shown(sim, "attack", None, target="f1")
    wait(sim)
    assert with_it != shown(armed(sim, "guard"), "attack", None, target="f1")
    assert "block" in str(skill_card(sim.state, DATA, "held_edge"))


# All of them ------------------------------------------------------------------------------------------------


def test_eng01_a_creature_is_needed_for_three_of_them(force: Any) -> None:
    sim = ready(*CALL, "arm_your_creature", "take_its_turn", "teach_a_spell")
    for skill, how in (
        ("arm_your_creature", "guard"),
        ("teach_a_spell", "guard"),
        ("take_its_turn", "attack"),
    ):
        at = {"target": "f1"} if how == "attack" else {}
        assert "you have no creature with you" in refused(sim, skill, how, **at)


def test_ui_every_card_says_its_rule_and_what_it_can_do() -> None:
    assert len(ALL) == 13
    sim = ready(*ALL)
    for skill in ALL:
        said = str(skill_card(sim.state, DATA, skill))
        assert next(s.can for s in DATA.skills if s.id == skill) in said and len(said) > 300


@pytest.mark.parametrize(
    ("skill", "how", "choice", "says"),
    [
        ("throw_what_stands", "attack", "net", "You throw the net: the foe can't attack for 2 turns"),
        ("sand_copy", "guard", "sword", "A sword of sand attacks once, at the end of next turn."),
        ("arm_your_creature", "guard", "net", "the next foe it protects you from can't attack"),
        ("buried_spell", "guard", "cinder_shot", "You bury Cinder Shot."),
        ("brew_poison", "guard", "2 doses", "This choice costs you 24 mana."),
        ("", "attack", "turn it over", "for 1 turn, this one included, your attacks do more damage."),
    ],
)
def test_ui_each_choice_says_what_it_does(force: Any, skill: str, how: str, choice: str, says: str) -> None:
    force(HIT)
    sim = called(ready(*ALL, *STAND, *CALL[:2], *DOSE, "cinder_shot"))
    make(sim, "sword", "net")
    kept(sim, "hourglass", the(sim).exchange - 1)
    sim.state.own_carried = ["things_that_stand", "your_creature"]
    if skill == "brew_poison":
        sim.state.own_carried = ["dose", "your_creature"]
    at = {"target": "f1"} if how == "attack" else {}
    assert says in shown(armed(sim), how, skill or None, choice=choice, **at)


def test_ui_the_card_of_take_its_turn_promises_no_attack_on_you(force: Any) -> None:
    sim = armed(called(ready(*CALL, "take_its_turn")))
    check = {"move": "attack", "stat": "vigor", "skill": "take_its_turn", "target": "f1"}
    assert "before any foe attacks" in str(fight_card(sim.state, sim.rules, check))
