"""Effect kinds, part 1 (skills rework S3; docs/specs/skills-rework.md, Effect kinds; D-102).

One test per kind. Fixture skills carry a canon signature from `world/data/effects.yaml`, and each check's
outcome is forced, so the tests pin the rule, not the dice or the numbers' tuning.
"""

from dataclasses import replace
from typing import Any

from pantheon.engine import magic
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Rules
from pantheon.world.schemas import Skill
from tests.engine.test_magic import DATA, HOUND, RULES, WOLF, character, damage, fight, force, move, of

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

BRUTE = {"name": "Brute", "tier": 1, "threat": "elite"}  # 3 hits, so a bonus hit shows.


def _skill(id_: str, affinity: str, form: str, effects: tuple[str, ...], rarity: str = "common") -> Skill:
    return Skill.model_validate(
        {
            "id": id_,
            "name": id_.replace("_", " ").title(),
            "affinity": affinity,
            "form": form,
            "rarity": rarity,
            "pool": "mana",
            "cost": 5 if rarity == "common" else 8,
            "effects": effects,
        }
    )


def rules_with(*skills: Skill) -> Rules:
    return replace(RULES, data=DATA.model_copy(update={"skills": (*DATA.skills, *skills)}))


def armed(sim: Any, intent: str = "strike") -> Any:
    """Every standing foe shows `intent` again (the exchange's end redraws them)."""
    for foe in sim.state.fight.standing:
        foe.intent = intent
    return sim


# condition ------------------------------------------------------------------------------------------------


def test_s3_condition_a_bolt_burns_its_target_and_a_ward_burns_who_strikes(force: Any) -> None:
    bolt = _skill("t_cinder", "flame", "bolt", ("flame_burn",))
    ward = _skill("t_mantle", "flame", "ward", ("flame_burn",))
    rules = rules_with(bolt, ward)
    sim = fight(character("t_cinder", "t_mantle", rules=rules), "strike", "strike", foes=(BRUTE, HOUND))
    force(Outcome.SUCCESS)
    hit = move(sim, move="attack", target="f1", skill="t_cinder")
    applied = of(hit["events"], "condition_applied")
    assert [(a["foe"], a["condition"], a["exchanges"], a["tag"]) for a in applied] == [
        ("f1", "burning", 1, "Burn (1)")
    ]
    armed(sim)
    cast = move(sim, move="guard", skill="t_mantle")  # Not a block: whoever strikes you burns.
    assert [(a["foe"], a["tag"]) for a in of(cast["events"], "condition_applied")] == [
        ("f1", "Burn (1)"),
        ("f2", "Burn (1)"),
    ]


# extra_hit ------------------------------------------------------------------------------------------------


def test_s3_extra_hit_adds_a_hit_only_when_its_test_holds(force: Any) -> None:
    crush = _skill("t_crush", "stone", "strike", ("stone_crush",))  # +1 hit if the target is guarding.
    sim = fight(character("t_crush", rules=rules_with(crush)), "guard", "strike", foes=(BRUTE, BRUTE))
    force(Outcome.SUCCESS)
    on_guard = move(sim, move="attack", target="f1", skill="t_crush")
    assert [h["hits"] for h in of(on_guard["events"], "foe_hit")] == [2]
    assert of(on_guard["events"], "foe_hit")[0]["tag"] == "Crush: +1 hit"
    armed(sim, "strike")
    sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    plain = move(sim, move="attack", target="f2", skill="t_crush")
    assert [h["hits"] for h in of(plain["events"], "foe_hit")] == [1]  # f2 was not guarding.


# ignore_guard ---------------------------------------------------------------------------------------------


def test_s3_ignore_guard_a_bolt_goes_through_a_guard(force: Any) -> None:
    melt = _skill("t_melt", "flame", "bolt", ("flame_melt",))
    plain = _skill("t_plain", "flame", "bolt", ())
    sim = fight(
        character("t_melt", "t_plain", rules=rules_with(melt, plain)), "guard", "guard", foes=(BRUTE, BRUTE)
    )
    force(Outcome.SUCCESS)
    through = move(sim, move="attack", target="f1", skill="t_melt")
    assert [h["hits"] for h in of(through["events"], "foe_hit")] == [1]
    assert of(through["events"], "effect_fired")[0]["tag"] == "Melt: ignores its guard"
    stopped = move(armed(sim, "guard"), move="attack", target="f2", skill="t_plain")  # No Melt.
    assert [h for h in of(stopped["events"], "foe_hit") if "source" not in h] == []


# slip -----------------------------------------------------------------------------------------------------


def test_s3_slip_blocks_the_next_blows_in_full(force: Any) -> None:
    ebb = _skill("t_ebb", "tide", "move", ("tide_slip",))
    sim = fight(character("t_ebb", rules=rules_with(ebb)), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)  # The escape fails; the Slip is up anyway.
    first = move(sim, move="flee", skill="t_ebb")
    assert damage(first["events"]) == 0 and "Slip: 2 blows" in [
        e["tag"] for e in of(first["events"], "self_effect_applied")
    ]
    assert [(e.effect, e.left) for e in sim.state.fight.self_effects] == [("tide_slip", 1)]  # type: ignore[union-attr]
    second = move(armed(sim), move="guard")
    assert damage(second["events"]) == 0 and not sim.state.fight.self_effects  # type: ignore[union-attr]
    third = move(armed(sim), move="guard")
    assert damage(third["events"]) > 0


# retaliate ------------------------------------------------------------------------------------------------


def test_s3_retaliate_costs_each_striking_foe_a_hit(force: Any) -> None:
    thorns = _skill("t_thorns", "growth", "ward", ("growth_thorns",))
    sim = fight(character("t_thorns", rules=rules_with(thorns)), "strike", "guard", foes=(BRUTE, BRUTE))
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="t_thorns")
    back = [h for h in of(done["events"], "foe_hit") if h.get("source") == "retaliate"]
    assert [(h["foe"], h["hits"], h["tag"]) for h in back] == [("f1", 1, "Thorns: 1 hit back (3)")]
    assert sim.state.fight.foes[0].hits_left == 2 and sim.state.fight.foes[1].hits_left == 3  # type: ignore[union-attr]


# bonus ----------------------------------------------------------------------------------------------------


def test_s3_bonus_defence_cuts_each_blow_and_attack_adds_to_checks(force: Any) -> None:
    bulwark = _skill("t_bulwark", "stone", "ward", ("stone_bulwark",))
    plain = _skill("t_wardplain", "stone", "ward", ())
    temper = _skill("t_temper", "iron", "ward", ("iron_temper",))
    rules = rules_with(bulwark, plain, temper)
    cut, control = [], []
    for skill, seen in (("t_bulwark", cut), ("t_wardplain", control)):
        sim = fight(character(skill, rules=rules), "strike", foes=(BRUTE,))
        force(Outcome.FAILURE)
        seen.append(damage(move(sim, move="guard", skill=skill)["events"]))
        seen.append(damage(move(armed(sim), move="guard")["events"]))
        seen.append(damage(move(armed(sim), move="guard")["events"]))
    assert cut[0] < control[0] and cut[1] < control[1] and cut[2] == control[2]  # Bulwark lasts 2 exchanges.
    sim = fight(character("t_temper", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill="t_temper")
    assert ("Temper", 10) in magic.bonuses(sim.state, sim.rules.data, None, "attack", "f1")


# spread ---------------------------------------------------------------------------------------------------


def test_s3_spread_carries_what_the_target_has_to_the_next_foe(force: Any) -> None:
    both = _skill("t_wildfire", "flame", "bolt", ("flame_burn", "flame_spread"))
    sim = fight(character("t_wildfire", rules=rules_with(both)), "strike", "strike", foes=(BRUTE, BRUTE))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="t_wildfire")
    assert [(a["foe"], a["condition"], a["tag"]) for a in of(done["events"], "condition_applied")] == [
        ("f1", "burning", "Burn (1)"),
        ("f2", "burning", "Spread: to 1 more foe"),
    ]


# chain ----------------------------------------------------------------------------------------------------


def test_s3_chain_jumps_to_a_foe_that_has_a_condition(force: Any) -> None:
    arc = _skill("t_arc", "storm", "bolt", ("storm_arc",))
    sim = fight(
        character("t_arc", rules=rules_with(arc)), "strike", "strike", "strike", foes=(BRUTE, BRUTE, WOLF)
    )
    fight_ = sim.state.fight
    assert fight_ is not None
    fight_.foes[2].conditions["burning"] = 2  # Only f3 has a condition.
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="t_arc")
    jumped = [h for h in of(done["events"], "foe_hit") if h.get("source") == "chain"]
    assert [(h["foe"], h["hits"], h["tag"]) for h in jumped] == [("f3", 1, "Arc: jumps to 1 more foe")]


# extra_move -----------------------------------------------------------------------------------------------


def test_s3_extra_move_holds_the_blows_for_a_second_move(force: Any) -> None:
    surge = _skill("t_surge", "storm", "move", ("storm_surge",))
    sim = fight(character("t_surge", rules=rules_with(surge)), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    first = move(sim, move="flee", skill="t_surge")
    assert first["result"]["second_move"] and damage(first["events"]) == 0
    assert not of(first["events"], "exchange_ended") and sim.state.fight.extra_move  # type: ignore[union-attr]
    assert of(first["events"], "extra_move_granted")[0]["tag"] == "Surge: a second move"
    second = move(sim, move="guard")
    assert of(second["events"], "exchange_ended") and damage(second["events"]) > 0
    assert not sim.state.fight.extra_move and sim.state.fight.exchange == 2  # type: ignore[union-attr]


# story ----------------------------------------------------------------------------------------------------


def test_s3_story_has_no_fight_rule_but_writes_its_line(force: Any) -> None:
    carried = _skill("t_carry", "wind", "ward", ("wind_carry",))
    plain = _skill("t_carryless", "wind", "ward", ())
    rules = rules_with(carried, plain)
    seen = []
    for skill in ("t_carry", "t_carryless"):
        sim = fight(character(skill, rules=rules), "strike", foes=(HOUND,))
        force(Outcome.FAILURE)
        done = move(sim, move="guard", skill=skill)
        seen.append((damage(done["events"]), sim.state.fight.model_dump()["self_effects"]))  # type: ignore[union-attr]
        fired = of(done["events"], "effect_fired")
        assert [f["tag"] for f in fired] == (["Carry: story only"] if skill == "t_carry" else [])
    assert seen[0] == seen[1]
