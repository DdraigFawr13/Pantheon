"""Effect kinds (skills rework S3 and S4; docs/specs/skills-rework.md, Effect kinds; D-102, D-103).

One test per kind. Fixture skills carry a canon signature from `world/data/effects.yaml`, and each check's
outcome is forced, so the tests pin the rule, not the dice or the numbers' tuning.
"""

from dataclasses import replace
from typing import Any

from pantheon.engine import magic
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Rules
from pantheon.engine.tools import apply_tool
from pantheon.world.schemas import Skill
from tests.engine.test_magic import DATA, HOUND, RULES, WOLF, character, damage, fight, force, move, of

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

BRUTE = {"name": "Brute", "tier": 1, "threat": "elite", "person": True}  # 3 hits, so a bonus hit shows.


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


# S4 kinds -------------------------------------------------------------------------------------------------


def _wound(sim: Any, amount: int) -> None:
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "test", "reason": "setup"})


def _heals(events: list[Any], source: str) -> list[int]:
    return [
        e["amount"] for e in of(events, "effect_applied") if e["kind"] == "heal" and e["source"] == source
    ]


def test_s4_drain_heals_a_percent_of_max_hp_for_each_hit_when_its_test_holds(force: Any) -> None:
    drain = _skill("t_drain", "death", "bolt", ("death_drain",))
    feed = _skill("t_feed", "blood", "bolt", ("blood_feed",))
    rules = rules_with(drain, feed)
    sim = fight(character("t_drain", "t_feed", rules=rules), "strike", "strike", foes=(BRUTE, BRUTE))
    _wound(sim, 30)
    force(Outcome.TRIUMPH)  # 2 hits reach the foe, so the heal is counted twice.
    drained = move(sim, move="attack", target="f1", skill="t_drain")
    each = -(-sim.state.max_hp * 5 // 100)  # 5 % of max HP, rounded up, per hit dealt.
    assert of(drained["events"], "foe_hit")[0]["hits"] == 2
    assert _heals(drained["events"], "drain") == [each * 2]
    reasons = [e["reason"] for e in of(drained["events"], "effect_applied") if e["source"] == "drain"]
    assert reasons == ["Drain: heal 5 % per hit"]
    armed(sim, "strike")
    quiet = move(sim, move="attack", target="f2", skill="t_feed")  # Feed needs a bleeding target.
    assert _heals(quiet["events"], "drain") == []
    armed(sim, "strike")
    sim.emit("condition_applied", {"foe": "f2", "name": "Brute", "condition": "bleeding", "exchanges": 2})
    fed = move(sim, move="attack", target="f2", skill="t_feed")
    assert len(_heals(fed["events"], "drain")) == 1


def test_s4_regrow_heals_at_each_exchanges_end_for_its_exchanges(force: Any) -> None:
    regrow = _skill("t_regrow", "growth", "ward", ("growth_regrow",))
    sim = fight(character("t_regrow", rules=rules_with(regrow)), "guard", foes=(BRUTE,))
    _wound(sim, 30)
    force(Outcome.SUCCESS)
    healed = []
    first = move(sim, move="guard", skill="t_regrow")
    healed.append(_heals(first["events"], "regrow"))
    for _ in range(3):
        healed.append(_heals(move(armed(sim, "guard"), move="guard")["events"], "regrow"))
    each = -(-sim.state.max_hp * 5 // 100)
    assert healed == [[each], [each], [each], []]  # Three exchanges, the cast's own included.
    assert not sim.state.fight.self_effects  # type: ignore[union-attr]


def test_s4_sustain_leaves_one_hp_once_a_fight_after_an_unfallen_save(force: Any) -> None:
    sustain = _skill("t_sustain", "life", "ward", ("life_sustain",))
    sim = fight(character("t_sustain", rules=rules_with(sustain)), "strike", foes=(BRUTE,))
    _wound(sim, sim.state.max_hp - 3)
    force(Outcome.FAILURE)  # The ward fails to block, and the blow would Down the character.
    saved = move(sim, move="guard", skill="t_sustain")
    assert sim.state.hp == 1 and not sim.state.downed
    assert len(of(saved["events"], "sustain_used")) == 1 and sim.state.fight.sustain_used  # type: ignore[union-attr]
    assert not [e for e in sim.state.fight.self_effects if e.kind == "sustain"]  # type: ignore[union-attr]
    again = move(armed(sim), move="guard")  # Once a fight.
    assert sim.state.downed and not of(again["events"], "sustain_used")


def test_s4_sustain_waits_for_the_cast(force: Any) -> None:
    sim = fight(character(rules=rules_with()), "strike", foes=(BRUTE,))
    _wound(sim, sim.state.max_hp - 3)
    force(Outcome.FAILURE)
    move(sim, move="guard")
    assert sim.state.downed  # Nothing was cast, so nothing sustained.


def test_s4_cleanse_ends_exhaustion_first_then_the_largest_strain(force: Any) -> None:
    mend = _skill("t_cleanse", "tide", "mend", ("tide_cleanse",))
    sim = fight(character("t_cleanse", rules=rules_with(mend)), "guard", foes=(BRUTE,))
    sim.emit("backlash_rolled", {"skill": "x", "pool": "mana", "stat": "vigor", "percent": 5, "chance": 1,
                                 "roll": 50, "row": "strain", "amount": 0, "strain": 5})  # fmt: skip
    sim.emit("backlash_rolled", {"skill": "x", "pool": "mana", "stat": "agility", "percent": 5, "chance": 1,
                                 "roll": 50, "row": "strain", "amount": 0, "strain": 8})  # fmt: skip
    sim.emit("backlash_rolled", {"skill": "x", "pool": "mana", "stat": "agility", "percent": 5, "chance": 1,
                                 "roll": 50, "row": "exhausted", "amount": 0})  # fmt: skip
    _wound(sim, 20)
    force(Outcome.SUCCESS)
    first = move(sim, move="cast", target="f1", skill="t_cleanse")
    assert not sim.state.exhausted and sim.state.strains == {"vigor": 5, "agility": 8}
    assert of(first["events"], "backlash_cleansed")[0]["ended"] == "exhaustion"
    second = move(armed(sim, "guard"), move="cast", target="f1", skill="t_cleanse")
    assert (
        sim.state.strains == {"vigor": 5}
        and of(second["events"], "backlash_cleansed")[0]["stat"] == "agility"
    )
    move(armed(sim, "guard"), move="cast", target="f1", skill="t_cleanse")
    assert sim.state.strains == {}


def test_s4_tether_costs_the_target_a_hit_when_you_lose_hp(force: Any) -> None:
    tether = _skill("t_tether", "binding", "bind", ("binding_tether",))
    sim = fight(character("t_tether", rules=rules_with(tether)), "strike", "strike", foes=(BRUTE, BRUTE))
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", target="f1", skill="t_tether")  # f1 is held; f2's blow lands.
    back = [h for h in of(done["events"], "foe_hit") if h.get("source") == "tether"]
    assert damage(done["events"]) > 0
    assert [(h["foe"], h["hits"], h["tag"]) for h in back] == [("f1", 1, "Tether: 1 hit when you are hurt")]
    force(Outcome.SUCCESS)
    calm = move(armed(sim, "guard"), move="guard")  # No HP lost, no tether.
    assert damage(calm["events"]) == 0 and not [h for h in of(calm["events"], "foe_hit")]


def test_s4_blood_price_pays_hp_for_mana_and_adds_hits_on_a_clean_hit(force: Any) -> None:
    lash = _skill("t_lash", "blood", "bolt", ("blood_bloodprice",))
    plain = _skill("t_plainlash", "blood", "bolt", ())
    rules = rules_with(lash, plain)
    sim = fight(character("t_lash", "t_plainlash", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    paid = move(sim, move="attack", target="f1", skill="t_lash")
    price = [e for e in of(paid["events"], "effect_applied") if e["source"] == "blood_price"]
    assert [(e["kind"], e["amount"]) for e in price] == [("damage", 5)]
    assert [(e["pool"], e["cost"]) for e in of(paid["events"], "skill_spent")] == [(None, 0)]  # No mana.
    assert [h["hits"] for h in of(paid["events"], "foe_hit")] == [2]  # 1 from the success, 1 from Bloodprice.
    control = fight(character("t_plainlash", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    plain_hit = move(control, move="attack", target="f1", skill="t_plainlash")
    assert [h["hits"] for h in of(plain_hit["events"], "foe_hit")] == [1]
    assert [(e["pool"], e["cost"]) for e in of(plain_hit["events"], "skill_spent")] == [("mana", 5)]
    low = fight(character("t_lash", rules=rules), "strike", foes=(BRUTE,))
    _wound(low, low.state.max_hp - 5)  # HP equals the cost: not above it.
    refused = apply_tool(
        low, "fight_move", {"move": "attack", "target": "f1", "skill": "t_lash", "stat": "intellect"}
    )
    assert not refused.accepted and "5 HP" in (refused.reason or "")  # fmt: skip


def test_s4_sure_flee_skips_its_roll_and_resolves_as_a_triumph(force: Any) -> None:
    blink = _skill("t_blink", "space", "move", ("space_blink",))
    sim = fight(character("t_blink", rules=rules_with(blink)), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)  # Without the signature this flight would fail.
    gone = move(sim, move="flee", skill="t_blink")
    assert gone["result"]["fight_over"] and sim.state.fight is None
    assert not of(gone["events"], "check_resolved") and damage(gone["events"]) == 0
    assert [e["tag"] for e in of(gone["events"], "effect_fired")] == ["Blink: a flight that cannot fail"]
    assert gone["result"]["outcome"] == "triumph"


def test_s4_bonus_mend_adds_to_the_mend_percent_and_check_adds_to_checks(force: Any) -> None:
    heal = _skill("t_heal", "life", "mend", ("life_heal",))
    plain = _skill("t_plainmend", "life", "mend", ())
    ancestor = _skill("t_ancestor", "spirit", "ward", ("spirit_ancestor",))
    rules = rules_with(heal, plain, ancestor)
    got = []
    for skill in ("t_heal", "t_plainmend"):
        sim = fight(character(skill, rules=rules), "guard", foes=(BRUTE,))
        _wound(sim, 40)
        force(Outcome.SUCCESS)
        got.append(_heals(move(sim, move="cast", target="f1", skill=skill)["events"], "mend")[0])
    assert got[0] > got[1]  # Heal: +10 % on the mend itself.
    sim = fight(character("t_ancestor", rules=rules), "guard", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill="t_ancestor")
    assert ("Ancestor", 10) in magic.bonuses(sim.state, sim.rules.data, None, "attack", "f1")
    assert ("Ancestor", 10) in magic.bonuses(sim.state, sim.rules.data, None, "guard", None)
