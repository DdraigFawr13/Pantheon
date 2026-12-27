"""Arcane (MF15.S3, D-247, docs/specs/affinity-arcane.md): spells in a row, mana poured in, and the
skills with a rule of their own. The rules are ENG-01's: every number here is the engine's."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import FightMove, check_terms
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.ui.cli.path_cards import both, path_card
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_shadow import the
from tests.engine.test_adapted_s8 import use
from tests.engine.test_magic import DATA, HOUND, damage, fight, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import no
from tests.engine.test_rare_field_d208 import ready as learn
from tests.test_effects import BRUTE, armed
from tests.test_rules_cards import check_text, somebody
from tests.test_session_tricks import GUARD, TALK, Table

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

TRIUMPH, HIT, MISS = Outcome.TRIUMPH, Outcome.SUCCESS, Outcome.FAILURE
CROWD = (BRUTE, HOUND, HOUND)
ALL = [s.id for s in DATA.skills if s.affinity == "arcane"]
ROW, POUR = ("gather_power", "release_power"), ("mana_shield", "arcane_storm")
ASK = {"purpose": "use", "stat": "intellect", "challenge_tier": 1}


def ready(*skills: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), hits: int = 30) -> Simulation:
    sim = facing(*skills, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    return sim


def power(sim: Simulation) -> int:
    return the(sim).counts.get("power", 0)


def powered(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "power", "to": n, "tag": "set by the test"})
    return sim


def spent(sim: Simulation, amount: int) -> Simulation:
    """The character has used this much mana before."""
    sim.emit("pool_paid", {"pool": "mana", "amount": amount, "reason": "test"})
    return sim


def ward(sim: Simulation, skill: str = "", intent: str = "strike", **more: Any) -> dict[str, Any]:
    return move(armed(sim, intent), move="guard", **({"skill": skill} if skill else {}), **more)


def shot(sim: Simulation, skill: str, intent: str = "strike", **more: Any) -> dict[str, Any]:
    return move(armed(sim, intent), move="attack", target="f1", skill=skill, **more)


def cost(done: dict[str, Any]) -> int:
    return int(sum(p["cost"] for p in of(done["events"], "skill_spent")))


def given(done: dict[str, Any], name: str) -> int:
    return sum(p["mana"] for p in of(done["events"], "pools_restored") if p.get("reason") == name)


def param(effect: str, key: str) -> int:
    row = DATA.effect_of(effect)
    assert row is not None
    return int(str(row.params[key]))


def thing(path: str) -> dict[str, int]:
    return next(t.params for t in DATA.own_things if t.id == path)


def refused(sim: Simulation, skill: str, how: str = "attack", **more: Any) -> str:
    at = {"target": "f1"} if how == "attack" else {}
    return no(armed(sim), "fight_move", move=how, stat="intellect", skill=skill, **{**at, **more})


# Spells in a row --------------------------------------------------------------------------------------------


def test_eng01_a_spell_each_turn_builds_power_and_a_turn_without_loses_it(force: Any) -> None:
    force(HIT)
    sim = ready(*ROW, "arcane_bolt", "cinder_shot")
    seen = []
    for skill in ("arcane_bolt", "cinder_shot", "arcane_bolt", "arcane_bolt"):  # Of any affinity.
        attack(sim, skill)
        seen.append(power(sim))
    assert seen == [1, 2, 3, 3]
    attack(sim)
    assert power(sim) == 0
    ward(sim, "gather_power")
    assert power(sim) == 2


def test_eng01_power_makes_spells_surer_dearer_and_at_three_stronger(force: Any) -> None:
    force(HIT)
    p = thing("in_a_row")
    sim = ready(*ROW, "arcane_bolt", "mana_blade")

    def chance(skill: str | None) -> Any:
        check = {"move": "attack", "target": "f1", "stat": "intellect", "skill": skill}
        return check_terms(armed(sim).state, DATA, FightMove.model_validate(check).model_dump()).odds.chance

    plain, spell = chance(None), chance("arcane_bolt")
    powered(sim, 2)
    assert chance(None) == plain  # The modifier is whole steps of 5, rounded once (D-259).
    assert chance("arcane_bolt") == pytest.approx(spell + 2 * p["attack"], abs=2)
    done = attack(sim, "arcane_bolt")
    assert cost(done) == 10 + 2 * p["cost"] and struck(done) == 1
    assert struck(attack(sim, "arcane_bolt")) == 1 + p["full"]
    powered(sim, 3)
    assert struck(attack(sim, "mana_blade")) == 1  # It costs no mana, so it is no spell.
    assert power(sim) == 0


def test_eng01_release_power_uses_it_all_on_a_hit_and_keeps_it_on_a_miss(force: Any) -> None:
    sim = ready(*ROW)
    assert "no power" in refused(sim, "release_power")
    force(MISS)
    attack(powered(sim, 2), "release_power")
    assert power(sim) == 2
    force(HIT)
    assert struck(attack(sim, "release_power")) == 3 and power(sim) == 0


# Mana you pour in -------------------------------------------------------------------------------------------


def test_eng01_poured_mana_gives_hits_and_a_miss_loses_it(force: Any) -> None:
    each = thing("pour")["mana"]
    for n in (1, 2, 3):
        force(HIT)
        sim = ready(*POUR, "arcane_bolt")
        before = sim.state.mana_spent
        done = shot(sim, "arcane_bolt", choice=f"pour_{n}")
        assert struck(done) == 1 + n
        assert of(done["events"], "pool_paid")[0]["amount"] == n * each
        assert before < sim.state.mana_spent
        force(MISS)
        done = shot(sim, "arcane_bolt", choice="pour_1")
        assert struck(done) == 0 and of(done["events"], "pool_paid")[0]["amount"] == each
        force(HIT)
        assert struck(shot(sim, "arcane_bolt")) == 2  # The bolt that circled, and nothing poured before.


def test_eng01_mana_goes_only_into_an_arcane_attack_with_room_for_it(force: Any) -> None:
    sim = ready(*ROW, *POUR, "arcane_bolt", "cinder_shot")
    assert "Arcane skill" in refused(sim, "cinder_shot", choice="pour_1")
    assert "Arcane skill" in refused(sim, "mana_shield", "guard", choice="pour_1")
    powered(sim, 3)
    assert "pour_2 at most" in refused(sim, "arcane_bolt", choice="pour_3")
    assert "already gives" in refused(sim, "release_power", choice="pour_1")
    spent(sim, sim.state.mana - 12)
    powered(sim, 0)
    assert "too little is left" in refused(sim, "arcane_bolt", choice="pour_2")


def test_eng01_arcane_storm_hits_the_others_only_with_mana_poured_in(force: Any) -> None:
    force(HIT)
    sim = ready(*POUR, foes=CROWD)
    assert [struck(shot(sim, "arcane_storm"), f) for f in ("f2", "f3")] == [0, 0]
    done = shot(sim, "arcane_storm", choice="pour_1")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [2, 1, 1]


def test_eng01_mana_shield_pays_for_a_part_of_each_hurt_while_there_is_mana(force: Any) -> None:
    force(MISS)
    sim = ready(*POUR)
    whole = damage(attack(sim)["events"])
    ward(sim, "mana_shield", intent="guard")
    sim.state.wounds = 0
    done = attack(sim)
    paid = sum(p["amount"] for p in of(done["events"], "pool_paid"))
    assert paid == whole * param("own_mana_shield", "percent") // 100
    assert damage(done["events"]) == whole - paid and "Mana Shield takes" in done["result"]["summary"]
    spent(sim, sim.state.mana)
    sim.state.wounds = 0
    assert damage(attack(sim)["events"]) >= whole - 5  # Only the mana that came back between turns.


def test_eng01_with_both_paths_a_turn_of_pouring_gives_more_power(force: Any) -> None:
    force(HIT)
    sim = ready(*ROW, *POUR, "arcane_bolt")
    shot(sim, "arcane_bolt", choice="pour_1")
    assert power(sim) == 1 + thing("pour")["gain"]
    shot(powered(sim, 0), "arcane_bolt")
    assert power(sim) == 1


# Skills with a rule of their own ----------------------------------------------------------------------------


def test_eng01_a_missed_arcane_bolt_joins_the_next_good_hit(force: Any) -> None:
    sim = ready("arcane_bolt")
    force(MISS)
    attack(sim, "arcane_bolt")
    attack(sim, "arcane_bolt")  # Only one can circle.
    force(Outcome.SUCCESS_AT_COST)
    assert struck(attack(sim)) == 1
    force(HIT)
    assert [struck(attack(sim)), struck(attack(sim))] == [2, 1]


def test_eng01_arcane_ward_waits_for_the_first_turn_with_an_attack(force: Any) -> None:
    force(HIT)
    sim = ready("arcane_ward")
    ward(sim, "arcane_ward", intent="guard")
    force(MISS)
    armed(sim, "guard")
    move(sim, move="attack", target="f1")  # Nobody attacks: it still waits.
    assert "waits" in str(own.chips(sim.state, DATA))
    assert [damage(attack(sim)["events"]) > 0 for _ in range(2)] == [False, True]


def test_eng01_arcane_ward_does_not_wait_when_it_was_tested_or_failed(force: Any) -> None:
    force(HIT)
    sim = ready("arcane_ward")
    assert "that waited" not in ward(sim, "arcane_ward")["result"]["summary"]
    force(MISS)
    assert damage(attack(sim)["events"]) > 0
    ward(sim, "arcane_ward", intent="guard")
    assert damage(attack(sim)["events"]) > 0


def test_eng01_a_failed_new_ward_keeps_the_one_that_waits(force: Any) -> None:
    force(HIT)
    sim = ready("arcane_ward")
    ward(sim, "arcane_ward", intent="guard")
    force(MISS)
    ward(sim, "arcane_ward", intent="guard")
    assert damage(attack(sim)["events"]) == 0


def test_eng01_what_gives_mana_back(force: Any) -> None:
    force(HIT)
    sim = spent(ready("mana_blade", "draw_in_mana", "drain_magic", "blood_for_mana"), 60)
    most = sim.state.max_mana
    assert given(attack(sim, "mana_blade"), "Mana Blade") == param("own_mana_blade", "mana")
    assert given(ward(sim, "draw_in_mana"), "Draw In Mana") == -(-most * 15 // 100)
    done = attack(sim, "drain_magic")
    assert given(done, "Drain Magic") == -(-most * 10 // 100)
    assert "drained" in the(sim).foes[0].conditions
    hp = spent(sim, 40).state.hp
    done = ward(sim, "blood_for_mana", intent="guard")
    assert given(done, "Blood for Mana") == -(-most * 20 // 100) and sim.state.hp < hp
    assert "mana is full" in refused(ready("blood_for_mana"), "blood_for_mana", "guard")


def test_eng01_draw_in_mana_makes_nothing_of_a_failure_and_stops_a_thing_outside(force: Any) -> None:
    force(MISS)
    assert given(ward(spent(ready("draw_in_mana"), 60), "draw_in_mana"), "Draw In Mana") == 0
    sim = spent(awake("draw_in_mana"), 60)
    left = sim.state.mana
    use(sim, "draw_in_mana", "the lamp by the door")
    assert sim.state.mana == left
    held = {r["name"]: r["does"] for r in own.lasting(sim.state, DATA)}
    assert "the lamp by the door" in held["Draw In Mana"]
    sim.state.minutes += 24 * 60
    assert not own.lasting(sim.state, DATA)


def test_eng01_mana_step_keeps_every_attack_off_and_walks_on_air(force: Any) -> None:
    sim = ready("mana_step", foes=CROWD)
    done = move(armed(sim, "heavy"), move="flee", skill="mana_step")
    assert damage(done["events"]) == 0 and sim.state.fight is not None
    assert "5 steps" in use(awake("mana_step"), "mana_step", "over the gap")["result"]["summary"]


def test_eng01_shape_a_spell_changes_the_next_attack_spell_of_any_affinity(force: Any) -> None:
    force(HIT)
    sim = ready("shape_a_spell", "water_lash", foes=CROWD)
    ward(sim, "shape_a_spell", choice="second_foe")
    attack(sim)  # No spell: it stays.
    done = move(armed(sim), move="attack", target="f1", skill="water_lash", also=["f3"])
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 1]
    sim.state.wounds = 0
    assert [struck(attack(sim, "water_lash"), f) for f in ("f1", "f2", "f3")] == [1, 0, 0]
    for choice, hits, paid in (("through_block", 1, 10), ("no_mana", 0, 0)):
        sim.state.wounds = 0
        sim.state.cooldowns.clear()
        ward(sim, "shape_a_spell", choice=choice)
        done = shot(sim, "water_lash", intent="guard")
        assert (struck(done), cost(done)) == (hits, paid)
        assert cost(shot(sim, "water_lash")) == 10


def test_eng01_burst_magic_ends_a_condition_for_a_hit_and_asks_which(force: Any) -> None:
    force(HIT)
    sim = ready("burst_magic")
    assert struck(attack(sim, "burst_magic")) == 1
    foe = the(sim).foes[0]
    apply_condition(sim, foe, "burning", 5)  # Not by a skill of the character's.
    assert struck(attack(sim, "burst_magic")) == 1 + 1  # What burning takes at the turn's end.
    for name in ("burning", "chilled"):
        with sim.done_by("cinder_shot"):
            apply_condition(sim, foe, name, 9)
    asked = attack(sim, "burst_magic")
    assert asked["result"]["choose"] == ["burning", "chilled"] and struck(asked) == 0
    done = shot(sim, "burst_magic", choice="chilled")
    assert "chilled" not in foe.conditions and "burning" in foe.conditions
    assert struck(done) == 2 + 1


def test_eng01_arcane_beam_does_more_when_it_is_held_on_one_foe(force: Any) -> None:
    force(HIT)
    sim = ready("arcane_beam")
    seen = [struck(attack(sim, s)) for s in ("arcane_beam", "arcane_beam", None, "arcane_beam")]
    assert seen == [1, 2, 1, 1]


def test_eng01_seeking_bolt_cannot_miss_or_be_blocked(force: Any) -> None:
    force(MISS)
    sim = ready("seeking_bolt")
    done = shot(sim, "seeking_bolt", intent="guard")
    assert struck(done) == 1 and not of(done["events"], "check_resolved")
    assert "once" in refused(sim, "seeking_bolt")


def test_eng01_a_spell_in_a_bottle_is_thrown_once_for_no_mana(force: Any) -> None:
    sim = awake("spell_in_a_bottle", "cinder_shot", "arcane_beam")
    assert "name the spell" in no(sim, "cast", skill="spell_in_a_bottle", target="Arcane Beam", **ASK)
    assert "no spell in a bottle" in no(sim, "cast", skill="spell_in_a_bottle", target="throw it", **ASK)
    name = next(s.name for s in DATA.skills if s.id == "cinder_shot")
    use(sim, "spell_in_a_bottle", name)
    assert "one bottle" in no(sim, "cast", skill="spell_in_a_bottle", target=name, **ASK)
    sim = fight(sim, "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 30
    assert "the bottle holds" in refused(sim, "arcane_beam", choice="bottle")
    spent(sim, sim.state.mana)
    force(HIT)
    done = shot(sim, "cinder_shot", choice="bottle")
    assert struck(done) >= 1 and cost(done) == 0
    assert "choose" in refused(sim, "cinder_shot", choice="bottle")


def test_eng01_a_bottle_can_be_given_away_for_nothing() -> None:
    sim = awake("spell_in_a_bottle", "cinder_shot")
    use(sim, "spell_in_a_bottle", "cinder_shot")
    left = sim.state.mana
    use(sim, "spell_in_a_bottle", "give it to the guard")
    assert sim.state.mana == left and not sim.state.skill_notes["spell_in_a_bottle"].get("spell")


# Joined skills ----------------------------------------------------------------------------------------------


def test_eng01_spellfire_burns_longer_at_full_power(force: Any) -> None:
    force(HIT)
    for n, turns in ((2, 2), (3, 3)):
        sim = powered(ready(*ROW, "spellfire"), n)
        done = attack(sim, "spellfire")
        assert [c["exchanges"] for c in of(done["events"], "condition_applied")] == [turns]


def test_eng01_charged_blade_keeps_the_row_and_cool_head_its_price(force: Any) -> None:
    force(HIT)
    sim = powered(ready(*ROW, "charged_blade", "arcane_bolt", "cool_head"), 3)
    assert struck(attack(sim, "charged_blade")) == 2 and power(sim) == 3
    ward(sim, "cool_head")
    costs = [cost(attack(sim, "arcane_bolt")) for _ in range(4)]
    assert costs == [10, 10, 10, 10 + 3 * thing("in_a_row")["cost"]]


def test_eng01_two_spells_at_once_gives_one_more_common_spell(force: Any) -> None:
    force(HIT)
    sim = ready("two_spells_at_once", "arcane_bolt", "arcane_beam")
    ward(sim, "two_spells_at_once")
    done = attack(sim, "arcane_bolt")
    assert struck(done) == 1 and not of(done["events"], "exchange_ended")
    assert "Common" in refused(sim, "arcane_beam")
    done = attack(sim, "arcane_bolt")
    assert struck(done) == 1 and cost(done) == 10 and of(done["events"], "exchange_ended")
    assert of(attack(sim, "arcane_bolt")["events"], "exchange_ended")


# The Epic, words and saves ----------------------------------------------------------------------------------


def test_eng01_boundless_mana_fills_the_mana_before_the_move_is_paid(force: Any) -> None:
    force(HIT)
    sim = ready("arcane_bolt")
    learn(sim, "boundless_mana")
    assert "mana is full" in refused(sim, "arcane_bolt", rare={"skill": "boundless_mana"})
    spent(sim, sim.state.mana)
    done = shot(sim, "arcane_bolt", rare={"skill": "boundless_mana"})
    assert struck(done) == 1 and sim.state.mana >= sim.state.max_mana - 10


def test_every_card_reads_well() -> None:
    who = somebody(skills={s: 1 for s in ALL})
    for skill in ALL:
        check_text(skill_card(who, DATA, skill), who)
    for row in (t for t in DATA.own_things if t.affinity == "arcane"):
        check_text(path_card(who, DATA, row), who)
    assert "more power" in str(both(who, DATA, "arcane"))


def test_a_fight_choice_says_what_its_order_does_and_costs(force: Any) -> None:
    sim = armed(ready(*POUR, "arcane_bolt", "shape_a_spell"))

    def shown(**check: Any) -> str:
        return json.dumps(fight_card(sim.state, sim.rules, {"stat": "intellect", **check}))

    said = shown(move="attack", target="f1", skill="arcane_bolt", choice="pour_2")
    assert "that mana is lost" in said and "24 mana" in said
    assert "costs no mana" in shown(move="guard", skill="shape_a_spell", choice="no_mana")


def test_a_fight_with_arcane_in_it_is_kept_by_a_save(force: Any) -> None:
    force(HIT)
    sim = ready(*ROW, *POUR, "arcane_bolt", "arcane_ward", "shape_a_spell")
    begun, at = sim.state.model_copy(deep=True), len(sim.events)
    ward(sim, "mana_shield")
    ward(sim, "arcane_ward", intent="guard")
    ward(sim, "shape_a_spell", choice="no_mana")
    shot(sim, "arcane_bolt", choice="pour_2")
    force(MISS)
    attack(sim, "arcane_bolt")
    assert replay(sim.events[at:], begun) == sim.state
    assert GameState.model_validate(sim.state.model_dump()) == sim.state


def test_the_page_unlocks_between_two_spells(force: Any, tmp_path: Path, capsys: Any) -> None:
    """A hand-back in the middle of a turn changes the screen's version, or the page stays on "Sent"."""
    woke = {"affinity": "arcane", "value": 30, "rank": 2, "reason": "t", "day": 0, "grown": 0}
    table = Table(
        tmp_path,
        capsys,
        ("affinity_value_changed", {**woke, "tenths": 0}),
        ("affinity_woke", woke),
        ("skill_gained", {"skill": "arcane_bolt", "rank": 1, "rarity": "common"}),
        ("skill_gained", {"skill": "two_spells_at_once", "rank": 1, "rarity": "uncommon"}),
    )
    force(HIT)
    table("begin", "I speak two spells in one breath")
    table(
        "tool",
        "fight_move",
        json.dumps({"move": "guard", "stat": "intellect", "skill": "two_spells_at_once"}),
    )
    table.path.joinpath("p.md").write_text("The words settle on your tongue.\n\n<<CHECK>>", "utf-8")
    assert "Not accepted" not in table("narrate", str(tmp_path / "p.md"))
    bolt = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "arcane_bolt"}
    offers = [{"label": "Throw a bolt", "fight": bolt}, GUARD, TALK]
    assert "ejected" not in table("tool", "suggest_actions", json.dumps({"actions": offers}))
    table("commit")
    before = table.screen()["version"]
    said = table("begin", "I throw a bolt")
    if "one more Common spell" not in said:
        said = table("tool", "fight_move", json.dumps(bolt))
    assert "one more Common spell" in said, said
    assert table.screen()["version"] != before
