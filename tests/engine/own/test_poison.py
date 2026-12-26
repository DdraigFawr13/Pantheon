"""Poison (MF15.S4, D-247, docs/specs/affinity-poison.md): doses that add up, the poison in you, and the
skills with a rule of their own. The rules are ENG-01's: every number here is the engine's."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.own.poison import AFTER, NEXT, OLDER
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.adapted_cards_s9 import answer_words
from pantheon.ui.cli.path_cards import both, path_card
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_joined_skills import healed, share, wound
from tests.engine.own.test_shadow import the
from tests.engine.test_adapted_s8 import use
from tests.engine.test_adapted_s9 import won
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import SEARCH, do, no
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
TICKS = ("burning", "bleeding")
CROWD = (BRUTE, HOUND, HOUND)
ALL = [s.id for s in DATA.skills if s.affinity == "poison"]


def lost(done: dict[str, Any], foe: str = "f1") -> int:
    """Hits from the attack and what it set off, without what a condition takes at the turn's end."""
    return sum(
        h["hits"] for h in of(done["events"], "foe_hit") if h["foe"] == foe and h.get("source") not in TICKS
    )


def ready(*skills: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), hits: int = 9) -> Simulation:
    sim = facing(*skills, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def doses(sim: Simulation) -> list[int]:
    return [f.own.get("doses", 0) for f in the(sim).foes]


def dosed(sim: Simulation, *each: int) -> Simulation:
    for foe, n in zip(the(sim).foes, each, strict=False):
        sim.emit("own_changed", {"key": "doses", "to": n or None, "foe": foe.id})
    return sim


def held(sim: Simulation) -> int:
    return the(sim).counts.get("venom", 0)


def drunk(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "venom", "to": n, "tag": "set by the test"})
    return sim


def ward(sim: Simulation, skill: str = "", intent: str = "strike", **more: Any) -> dict[str, Any]:
    return move(armed(sim, intent), move="guard", **({"skill": skill} if skill else {}), **more)


def refused(sim: Simulation, skill: str, how: str = "guard", **more: Any) -> str:
    return no(armed(sim), "fight_move", move=how, stat="agility", skill=skill, **more)


# Doses that add up ------------------------------------------------------------------------------------------


def test_eng01_a_good_hit_with_a_poison_skill_leaves_a_dose(force: Any) -> None:
    sim = ready("heavy_dose", "poison_dart")
    force(HIT)
    attack(sim, "poison_dart")
    assert doses(sim) == [1]
    attack(sim)  # A plain hit leaves none.
    assert doses(sim) == [1]
    attack(sim, "heavy_dose")
    assert doses(sim) == [4]
    force(MISS)
    attack(sim, "poison_dart")
    assert doses(sim) == [4] and own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"doses": 4}


def test_eng01_two_doses_count_for_a_hit_and_a_foe_with_enough_falls(force: Any) -> None:
    force(HIT)
    sim = dosed(ready("heavy_dose", "poison_dart", hits=5), 6)
    attack(sim)
    assert the(sim).foes[0].hits_left == 4  # 6 doses count for 3 hits, and it has 4 left.
    attack(sim)
    assert sim.state.fight is None
    assert of(sim.events, "foe_hit")[-1]["tag"] == "its doses of poison"


def test_eng01_the_older_poison_skills_leave_one_dose_once(force: Any) -> None:
    force(HIT)
    assert set(OLDER) <= {s.id for s in DATA.skills}
    sim = ready("heavy_dose", "puffball", foes=CROWD)
    attack(sim, "puffball")
    poisoned = [bool(f.conditions.get("poisoned")) for f in the(sim).foes]
    assert doses(sim) == [int(p) for p in poisoned] and sum(poisoned) >= 2
    sim = ready("puffball")  # Without the path they are as they were.
    attack(sim, "puffball")
    assert doses(sim) == [0]


def test_eng01_a_poisoned_weapon_adds_a_dose_to_any_good_hit(force: Any) -> None:
    force(HIT)
    sim = ready("poison_your_weapon", "poison_dart")
    ward(sim, "poison_your_weapon")
    attack(sim)
    assert doses(sim) == [1]
    attack(sim, "poison_dart")
    assert doses(sim) == [3]
    assert "poisoned already" in refused(sim, "poison_your_weapon")


def test_eng01_paralyse_spends_two_doses_to_stop_a_foe(force: Any) -> None:
    force(MISS)  # It never depends on the roll.
    sim = dosed(ready("paralyse", "poison_dart", hits=20), 1)
    assert "2 doses or more" in refused(sim, "paralyse", target="f1")
    dosed(sim, 5)
    ward(sim, "paralyse", target="f1")
    assert doses(sim) == [3] and the(sim).foes[0].conditions["held"] == 2
    assert "stopped again" in refused(sim, "paralyse", target="f1")
    for _ in range(3):
        ward(sim)
    assert "stopped again" not in str(ward(sim, "paralyse", target="f1")) and doses(sim) == [1]


# The poison in you ------------------------------------------------------------------------------------------


def test_eng01_poison_in_you_helps_attacks_and_costs_hp(force: Any) -> None:
    force(HIT)
    sim = ready("drink_poison", "poison_dart")
    done = ward(sim, "drink_poison")
    assert held(sim) == 2
    paid = [e["amount"] for e in of(done["events"], "effect_applied") if e["source"] == own.SOURCE]
    assert paid == [share(sim, 4)]
    ward(sim, "drink_poison")
    assert held(sim) == 3 and "as much poison" in refused(sim, "drink_poison")
    for n, more in ((0, None), (3, 24)):
        rolled = of(attack(drunk(sim, n))["events"], "check_resolved")[0]
        assert dict(rolled["bonuses"]).get("The Poison in You") == more


def test_eng01_it_never_takes_the_last_hp(force: Any) -> None:
    force(HIT)
    sim = drunk(ready("drink_poison"), 3)
    sim.state.wounds = sim.state.max_hp - 1
    ward(sim)
    assert sim.state.hp == 1


def test_eng01_pass_it_on_and_bitter_medicine_use_it_up(force: Any) -> None:
    sim = drunk(ready("pass_it_on", "bitter_medicine", "drink_poison"), 2)
    force(MISS)
    attack(sim, "pass_it_on")
    assert held(sim) == 2  # Only a good hit gives it away.
    force(HIT)
    assert struck(attack(sim, "pass_it_on")) == 3 and held(sim) == 0
    assert "no poison" in refused(sim, "bitter_medicine")
    drunk(sim, 3)
    wound(sim, 30)
    assert healed(ward(sim, "bitter_medicine")) == share(sim, 18) and held(sim) == 0


def test_eng01_with_both_paths_whoever_attacks_you_takes_a_dose(force: Any) -> None:
    force(HIT)
    sim = drunk(ready("drink_poison", "heavy_dose", foes=CROWD), 1)
    ward(sim)
    assert doses(sim) == [1, 1, 1]
    drunk(sim, 0)
    ward(sim)
    assert doses(sim) == [1, 1, 1]
    for path in ("drink_poison", "heavy_dose"):
        sim = drunk(ready(path), 1)
        ward(sim)
        assert doses(sim) == [0]


# Skills with a rule of their own ----------------------------------------------------------------------------


@pytest.mark.parametrize(("choice", "waits"), [(NEXT, 1), (AFTER, 2)])
def test_eng01_delayed_poison_asks_when_it_works(force: Any, choice: str, waits: int) -> None:
    force(HIT)
    sim = ready("delayed_poison")
    done = attack(sim, "delayed_poison")
    assert done["result"]["choose"] == [NEXT, AFTER]  # The page shows it, and it waits for the answer.
    assert answer_words(sim.state, the(sim).foes[0], choice).startswith("It can't attack")
    move(sim, move="attack", skill="delayed_poison", target="f1", choice=choice)
    stopped = []
    for _ in range(3):
        stopped.append(the(sim).foes[0].conditions.get("held", 0) > 0)
        ward(sim)
    assert stopped.index(True) == waits - 1 and stopped.count(True) == 1


def test_eng01_offer_the_antidote_makes_the_next_talk_easier(force: Any) -> None:
    force(HIT)
    sim = ready("offer_the_antidote", foes=({**BRUTE, "person": True},))
    assert "poisoned foe" in refused(sim, "offer_the_antidote", target="f1")
    apply_condition(sim, the(sim).foes[0], "poisoned", 5)
    ward(sim, "offer_the_antidote", target="f1")
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"offered the cure": 1}
    done = move(armed(sim), move="settle", target="f1", approach="offers the cure")
    assert "Offer the Antidote" in str(of(done["events"], "check_resolved")[0])


def test_eng01_offer_the_antidote_outside_a_fight() -> None:
    sim = awake("offer_the_antidote")
    use(sim, "offer_the_antidote", "Rusk")
    assert "still on offer" in no(
        sim, "cast", skill="offer_the_antidote", purpose="use", target="Osk", stat="resolve", challenge_tier=1
    )
    done = do(sim, "request_check", **{**SEARCH, "category": "persuasion", "description": "talk to Rusk"})
    assert "Offer the Antidote" in str(of(done["events"], "check_resolved")[0])
    assert "waits" not in sim.state.skill_notes["offer_the_antidote"]


def test_eng01_bad_reaction_depends_on_what_the_foe_has(force: Any) -> None:
    force(HIT)
    sim = ready("bad_reaction", foes=CROWD)
    assert [struck(attack(sim, "bad_reaction"), f) for f in ("f1",)] == [1]
    for had, first, others in (("burning", 2, 1), ("bleeding", 2, 0), ("chilled", 1, 0)):
        sim = ready("bad_reaction", foes=CROWD)
        foe = the(sim).foes[0]
        apply_condition(sim, foe, had, 3)
        apply_condition(sim, foe, "poisoned", 2)
        done = attack(sim, "bad_reaction")
        assert lost(done) == first, had
        assert lost(done, "f3") == others, had  # The second foe is the Bolt's own.
        left = foe.conditions["poisoned"]
        assert left > 50 if had == "bleeding" else left == {"burning": 1, "chilled": 4}[had]


def test_eng01_flame_burns_the_poison_fog(force: Any) -> None:
    force(HIT)
    sim = ready("poison_fog", "cinder_shot", "poison_dart", foes=CROWD)
    ward(sim, "poison_fog")
    assert all(f.conditions.get("poisoned") for f in the(sim).foes)
    three = ("f1", "f2", "f3")
    done = attack(sim, "poison_dart")
    assert [lost(done, f) for f in three] == [1, 0, 0]
    done = attack(sim, "cinder_shot")
    assert [lost(done, f) for f in three] == [2, 1, 1]
    sim = ready("poison_fog", "cinder_shot", foes=CROWD)
    ward(sim, "poison_fog")
    attack(sim, "cinder_shot")
    done = attack(sim, "cinder_shot")
    assert [lost(done, f) for f in three] == [1, 0, 0]  # It burns once.


def test_eng01_a_vial_keeps_what_was_in_a_beaten_foe(force: Any) -> None:
    force(HIT)
    sim = won(facing("collect_poison", foes=({**BRUTE, "affinity": "flame"},)))
    ask = {"skill": "collect_poison", "purpose": "use", "stat": "agility", "challenge_tier": 1}
    assert "only a foe you beat" in no(sim, "cast", **ask, target="A Stranger")
    use(sim, "collect_poison", BRUTE["name"])
    assert "since the last fight" in no(sim, "cast", **ask, target=BRUTE["name"])
    sim = fight(sim, "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 9
    done = move(armed(sim), move="attack", target="f1", choice="burning vial")
    assert [c["condition"] for c in of(done["events"], "condition_applied")] == ["burning"]
    assert not sim.state.skill_notes["collect_poison"].get("vials")
    why = no(armed(sim), "fight_move", move="attack", stat="agility", target="f1", choice="burning vial")
    assert "choose" in why


def test_eng01_a_vial_on_an_attack_that_fails_is_empty_too(force: Any) -> None:
    sim = ready("collect_poison")
    vial = {"mark": "chilled", "turns": 2, "of": "Rusk"}
    sim.emit("skill_noted", {"skill": "collect_poison", "set": {"vials": [vial, vial]}})
    force(MISS)
    done = move(armed(sim), move="attack", target="f1", choice="chilled vial")
    assert "did nothing" in done["result"]["summary"]
    assert len(sim.state.skill_notes["collect_poison"]["vials"]) == 1
    assert not the(sim).foes[0].conditions.get("chilled")


@pytest.mark.parametrize("path", ["", "heavy_dose"])
def test_eng01_whoever_touched_it_starts_the_fight_poisoned(path: str) -> None:
    sim = awake("contact_poison", *([path] if path else []))
    ask = {"skill": "contact_poison", "purpose": "use", "stat": "agility", "challenge_tier": 1}
    assert "asleep or sick" in no(sim, "cast", **ask, target="a cup")
    use(sim, "contact_poison", f"the cup of {BRUTE['name']}, sick")
    sim = fight(sim, "strike", foes=(BRUTE,))
    assert the(sim).foes[0].conditions["poisoned"] and doses(sim) == [3 if path else 0]
    assert not sim.state.skill_notes.get("contact_poison")


def test_eng01_a_poison_drawn_out_goes_into_the_next_foe(force: Any) -> None:
    sim = awake("draw_out_poison")
    use(sim, "draw_out_poison", "a bitten child")
    ask = {"skill": "draw_out_poison", "purpose": "use", "stat": "agility", "challenge_tier": 1}
    assert "still hold" in no(sim, "cast", **ask, target="Osk")
    sim = fight(sim, "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 9
    force(MISS)
    attack(sim)
    assert not the(sim).foes[0].conditions.get("poisoned")
    force(HIT)
    attack(sim)
    assert the(sim).foes[0].conditions["poisoned"] and not sim.state.skill_notes.get("draw_out_poison")


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_joined_skills_do_more_with_doses(force: Any) -> None:
    force(HIT)
    sim = ready("heavy_dose", "venomous_bite", "poison_dart", hits=20)
    wound(sim, 50)
    assert healed(attack(sim, "venomous_bite")) == share(sim, 3) and doses(sim) == [1]
    sim.state.cooldowns.clear()
    attack(sim, "venomous_bite")  # 2 once there is one in the foe.
    assert doses(sim) == [3]
    sim = ready("heavy_dose", "poison_thorns", foes=CROWD, hits=20)
    ward(sim, "poison_thorns")
    assert doses(sim) == [2, 2, 2]
    sim = dosed(ready("heavy_dose", "toxic_wind", foes=CROWD, hits=20), 3, 6, 0)
    attack(sim, "toxic_wind")
    assert doses(sim)[0] == 4 and doses(sim)[1] >= 6 and doses(sim)[2] == 4
    sim = dosed(ready("heavy_dose", "kill_or_cure", foes=CROWD, hits=20), 1, 1, 0)
    wound(sim, 40)
    assert healed(ward(sim, "kill_or_cure")) == share(sim, 20) and doses(sim) == [1, 1, 0]


def test_eng01_bad_blood_pays_hp_for_a_hit_and_poison(force: Any) -> None:
    force(HIT)
    sim = ready("drink_poison", "bad_blood")
    assert struck(attack(sim, "bad_blood")) == 3 and held(sim) == 1
    sim = ready("bad_blood")
    attack(sim, "bad_blood")
    assert held(sim) == 0


# Words and saves --------------------------------------------------------------------------------------------


def test_every_card_reads_well() -> None:
    who = somebody(skills={s: 1 for s in ALL})
    for skill in ALL:
        check_text(skill_card(who, DATA, skill), who)
    for row in (t for t in DATA.own_things if t.affinity == "poison"):
        check_text(path_card(who, DATA, row), who)
    assert "1 dose" in str(both(who, DATA, "poison"))


def test_a_fight_with_poison_in_it_is_kept_by_a_save(force: Any) -> None:
    force(HIT)
    sim = ready("heavy_dose", "drink_poison", "delayed_poison")
    begun = sim.state.model_copy(deep=True)
    at = len(sim.events)
    ward(sim, "drink_poison")
    attack(sim, "delayed_poison")
    move(sim, move="attack", skill="delayed_poison", target="f1", choice=AFTER)
    ward(sim)
    assert replay(sim.events[at:], begun) == sim.state
    assert GameState.model_validate(sim.state.model_dump()) == sim.state
