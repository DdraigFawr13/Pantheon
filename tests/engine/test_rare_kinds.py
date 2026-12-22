"""Rare-and-above effect kinds (D-128): detonate, execute, steal, trigger, field, summon, overdrive.

Fixture signatures and skills are added to the real data with `DATA.model_copy`, so each test pins one rule
with numbers it chose, not the tuning of any canon row. Outcomes are forced, never rolled.
"""

import math
from dataclasses import replace
from typing import Any

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import Effect, Skill
from tests.engine.test_magic import DATA, HOUND, RULES, character, damage, fight, force, move, of
from tests.test_effects import BRUTE, _skill, _wound, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def _fx(id_: str, kind: str, **params: Any) -> Effect:
    return Effect.model_validate(
        {"id": id_, "affinity": "flame", "name": id_.title(), "kind": kind, "params": params}
    )


def _world(*pairs: tuple[Skill, tuple[Effect, ...]]) -> Rules:
    """The real data plus fixture skills, each with its fixture signatures."""
    skills = tuple(s.model_copy(update={"effects": tuple(e.id for e in es)}) for s, es in pairs)
    made = tuple(e for _, es in pairs for e in es)
    data = DATA.model_copy(update={"skills": (*DATA.skills, *skills), "effects": (*DATA.effects, *made)})
    return replace(RULES, data=data)


def _one(form: str, effect: Effect, rarity: str = "rare", **extra: Any) -> tuple[Rules, Skill]:
    skill = _skill(f"t_{effect.id}", "flame", form, (), rarity)
    rules = _world((skill, (effect,)))
    return rules, next(s for s in rules.data.skills if s.id == skill.id)


def _burn(sim: Simulation, foe: str, left: int, condition: str = "burning") -> None:
    sim.emit("condition_applied", {"foe": foe, "name": "x", "condition": condition, "exchanges": left})


def _hits(events: list[Any], source: str | None = None) -> list[int]:
    return [h["hits"] for h in of(events, "foe_hit") if h.get("source") == source]


def _same_on_replay(sim: Simulation) -> None:
    assert replay(sim.events).model_dump() == sim.state.model_dump()


# detonate -------------------------------------------------------------------------------------------------


def test_d128_detonate_adds_a_hit_per_turn_left_up_to_max_and_uses_the_condition_up(force: Any) -> None:
    fx = _fx("blast", "detonate", condition="burning", hits_per=1, max=2)
    rules, skill = _one("bolt", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=({**BRUTE, "tier": 1}, HOUND))
    sim.state.fight.foes[0].hits_left = 6  # type: ignore[union-attr]
    _burn(sim, "f1", 3)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill.id)
    assert _hits(done["events"], None)[0] == 1 + 2  # 3 turns left, capped at max 2.
    assert [e["condition"] for e in of(done["events"], "condition_ended") if e["foe"] == "f1"] == ["burning"]
    assert of(done["events"], "foe_hit")[0]["tag"] == "Blast: uses up burning, +1 hit per turn left"
    assert "burning" not in sim.state.fight.foes[0].conditions  # type: ignore[union-attr]
    again = move(armed(sim), move="attack", target="f1", skill=skill.id)  # Nothing left to detonate.
    assert _hits(again["events"], None)[0] == 1
    assert not [e for e in of(again["events"], "condition_ended") if e["foe"] == "f1"]


def test_d128_detonate_counts_turns_left_below_the_cap(force: Any) -> None:
    fx = _fx("blast", "detonate", condition="burning", hits_per=2, max=9)
    rules, skill = _one("strike", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(HOUND,))
    sim.state.fight.foes[0].hits_left = 9  # type: ignore[union-attr]
    _burn(sim, "f1", 2)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill.id)
    assert _hits(done["events"], None)[0] == 1 + 1 + 4  # A rare Strike's own extra hit, then 2 x 2.


# execute --------------------------------------------------------------------------------------------------


def test_d128_execute_finishes_a_foe_left_at_or_below_its_threshold(force: Any) -> None:
    fx = _fx("coup", "execute", at_most=2)
    rules, skill = _one("bolt", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(BRUTE, HOUND))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill.id)  # 3 hits, 1 taken, 2 left: finished.
    finished = [h for h in of(done["events"], "foe_hit") if h.get("source") == "execute"]
    assert [(h["foe"], h["hits"], h["tag"]) for h in finished] == [
        ("f1", 2, "Coup: finishes a foe at 2 hits or fewer")
    ]
    assert [f.id for f in sim.state.fight.standing] == ["f2"]  # type: ignore[union-attr]
    assert sim.state.fight.foes[0].hits_left == 0  # type: ignore[union-attr]
    assert "Coup finishes Brute." in done["result"]["summary"]
    assert [f.hits_left for f in replay(sim.events).fight.foes] == [0, 1]  # type: ignore[union-attr]


def test_d128_execute_leaves_a_healthier_foe_alone(force: Any) -> None:
    rules, skill = _one("bolt", _fx("coup", "execute", at_most=1))
    sim = fight(character(skill.id, rules=rules), "strike", foes=(BRUTE, HOUND))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill.id)  # 2 left, above 1.
    assert _hits(done["events"], "execute") == [] and sim.state.fight.foes[0].hits_left == 2  # type: ignore[union-attr]


# steal ----------------------------------------------------------------------------------------------------


def test_d128_steal_chills_the_foe_and_lends_the_character_a_bonus_on_a_hit(force: Any) -> None:
    fx = _fx("pilfer", "steal", condition="chilled", exchanges=2, stat="attack", amount=7)
    rules, skill = _one("strike", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(BRUTE, HOUND))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=skill.id)
    tag = "Pilfer: foe chilled (2), you +7 attack"
    assert [
        (c["foe"], c["condition"], c["exchanges"], c["tag"]) for c in of(done["events"], "condition_applied")
    ] == [("f1", "chilled", 2, tag)]
    assert [(e["kind"], e["left"], e["tag"]) for e in of(done["events"], "self_effect_applied")] == [
        ("bonus", 2, tag)
    ]
    assert effects.bonus_of(sim.state.fight, "attack") == [("Pilfer", 7)]  # type: ignore[arg-type]
    _same_on_replay(sim)


def test_d128_steal_a_bind_that_holds_steals_and_a_failed_one_does_not(force: Any) -> None:
    fx = _fx("pilfer", "steal", condition="chilled", exchanges=2, stat="defence", amount=4)
    rules, skill = _one("bind", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    miss = move(sim, move="cast", target="f1", skill=skill.id)
    assert of(miss["events"], "self_effect_applied") == []
    force(Outcome.SUCCESS)
    held = move(armed(sim), move="cast", target="f1", skill=skill.id)
    assert [c["condition"] for c in of(held["events"], "condition_applied")] == ["held", "chilled"]
    assert effects.bonus_of(sim.state.fight, "defence") == [("Pilfer", 4)]  # type: ignore[arg-type]


# trigger --------------------------------------------------------------------------------------------------


def test_d128_trigger_struck_hits_the_first_foe_that_strikes_then_ends(force: Any) -> None:
    fx = _fx("snare", "trigger", on="struck", window=2, hits=1, condition="chilled", exchanges=1)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "strike", "strike", foes=(HOUND, HOUND))
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    assert [(h["foe"], h["hits"]) for h in of(done["events"], "foe_hit") if h["source"] == "trigger"] == [
        ("f1", 1)
    ]
    assert [(c["foe"], c["condition"]) for c in of(done["events"], "condition_applied")] == [
        ("f1", "chilled")
    ]
    ended = of(done["events"], "self_effect_ended")
    assert [e["effect"] for e in ended] == ["snare"] and sim.state.fight.self_effects == []  # type: ignore[union-attr]
    assert "[bold]" + ended[0]["tag"] + "[/bold]: spent" in ledger_lines(done["events"], DATA)
    later = move(armed(sim), move="guard")  # Spent: no second fire.
    assert _hits(later["events"], "trigger") == []
    _same_on_replay(sim)


def test_d128_trigger_struck_waits_when_no_blow_lands_and_runs_out_after_its_window(force: Any) -> None:
    fx = _fx("snare", "trigger", on="struck", window=1, hits=1)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "guard", foes=(HOUND,))  # A guarding foe deals no blow.
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    assert _hits(done["events"], "trigger") == [] and sim.state.fight.self_effects == []  # type: ignore[union-attr]


def test_d128_trigger_downed_leaves_the_floor_instead_of_a_downing_blow(force: Any) -> None:
    fx = _fx("last_light", "trigger", on="downed", window=3, heal_percent=10)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(HOUND,))
    floor = math.ceil(sim.state.max_hp * 10 / 100)
    _wound(sim, sim.state.max_hp - floor - 1)  # One HP above the floor: any blow would Down.
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    assert sim.state.hp == floor and not sim.state.downed
    assert damage(done["events"]) == 1
    assert [e["effect"] for e in of(done["events"], "self_effect_ended")] == ["last_light"]
    assert "a trigger keeps them standing" in done["result"]["summary"]
    _same_on_replay(sim)


def test_d128_trigger_downed_takes_no_damage_when_hp_is_already_under_its_floor(force: Any) -> None:
    fx = _fx("last_light", "trigger", on="downed", window=3, heal_percent=50)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(HOUND,))
    _wound(sim, sim.state.max_hp - 2)
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    assert sim.state.hp == 2 and damage(done["events"]) == 0 and not sim.state.downed


# field ----------------------------------------------------------------------------------------------------


def test_d128_field_puts_its_condition_on_every_foe_each_exchange_and_boosts_a_stat(force: Any) -> None:
    fx = _fx("frostfield", "field", exchanges=2, condition="chilled", stat="attack", amount=6)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "guard", "guard", foes=(HOUND, HOUND))
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    tag = "Frostfield: every foe chilled each exchange, +6 attack (2)"
    put = of(done["events"], "condition_applied")
    assert [(c["foe"], c["condition"], c["exchanges"], c["tag"]) for c in put] == [
        ("f1", "chilled", 1, tag),
        ("f2", "chilled", 1, tag),
    ]
    assert effects.bonus_of(sim.state.fight, "attack") == [("Frostfield", 6)]  # type: ignore[arg-type]
    assert [f.conditions for f in sim.state.fight.foes] == [{"chilled": 1}, {"chilled": 1}]  # type: ignore[union-attr]
    second = move(armed(sim, "guard"), move="guard")  # The condition ran out; the field puts it back.
    assert [c["foe"] for c in of(second["events"], "condition_applied")] == ["f1", "f2"]
    third = move(armed(sim, "guard"), move="guard")  # The field's 2 exchanges are over.
    assert (
        of(third["events"], "condition_applied") == [] and effects.bonus_of(sim.state.fight, "attack") == []
    )  # type: ignore[arg-type]
    _same_on_replay(sim)


def test_d128_field_skips_a_foe_that_already_has_the_condition_and_a_fight_long_field_lasts(
    force: Any,
) -> None:
    fx = _fx("frostfield", "field", exchanges="fight", condition="chilled")
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "guard", "guard", foes=(HOUND, HOUND))
    _burn(sim, "f1", 5, "chilled")
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill=skill.id)
    assert [c["foe"] for c in of(done["events"], "condition_applied")] == ["f2"]  # f1 already had it.
    assert [e.left for e in sim.state.fight.self_effects] == [effects.FIGHT - 1]  # type: ignore[union-attr]


# summon ---------------------------------------------------------------------------------------------------


def test_d128_summon_strikes_the_first_standing_foe_each_exchange_for_its_span(force: Any) -> None:
    fx = _fx("familiar", "summon", hits=1, exchanges=2)
    rules, skill = _one("ward", fx)
    sim = fight(character(skill.id, rules=rules), "guard", "guard", foes=(BRUTE, HOUND))
    force(Outcome.FAILURE)
    first = move(sim, move="guard", skill=skill.id)
    assert [(h["foe"], h["hits"]) for h in of(first["events"], "foe_hit") if h["source"] == "summon"] == [
        ("f1", 1)
    ]
    second = move(armed(sim, "guard"), move="guard")
    assert _hits(second["events"], "summon") == [1] and sim.state.fight.foes[0].hits_left == 1  # type: ignore[union-attr]
    third = move(armed(sim, "guard"), move="guard")  # Gone after 2 exchanges.
    assert _hits(third["events"], "summon") == []
    _same_on_replay(sim)


def test_d128_summon_on_a_mend_can_bring_a_foe_down(force: Any) -> None:
    fx = _fx("familiar", "summon", hits=2, exchanges=1)
    rules, skill = _one("mend", fx)
    sim = fight(character(skill.id, rules=rules), "guard", foes=(HOUND, WOLF_FOE))
    _wound(sim, 10)
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", target="f1", skill=skill.id)
    assert _hits(done["events"], "summon") == [2] and [f.id for f in sim.state.fight.standing] == ["f2"]  # type: ignore[union-attr]


WOLF_FOE = {"name": "Grey Wolf", "tier": 1, "threat": "standard", "person": True}


# overdrive ------------------------------------------------------------------------------------------------


def test_d128_overdrive_costs_hp_and_multiplies_the_other_effects(force: Any) -> None:
    extra = _fx("sting", "extra_hit", hits=1)
    drive = _fx("redline", "overdrive", hp_percent=10, multiplier=3)
    skill = _skill("t_redline", "flame", "bolt", (), "rare")
    rules = _world((skill, (drive, extra)))
    skill = next(s for s in rules.data.skills if s.id == "t_redline")
    sim = fight(
        character("t_redline", rules=rules),
        "strike",
        foes=({"name": "Titan", "tier": 1, "threat": "elite", "person": True},),
    )
    sim.state.fight.foes[0].hits_left = 9  # type: ignore[union-attr]
    shown = [t for t, _ in effects.preview(sim.state, sim.rules.data, skill)]
    assert shown == ["Redline: pay 10 % HP, effects x3", "Sting: +3 hits"]
    cost = math.ceil(sim.state.max_hp * 10 / 100)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="t_redline")
    paid = [e for e in of(done["events"], "effect_applied") if e["source"] == "overdrive"]
    assert [(e["kind"], e["amount"]) for e in paid] == [("damage", cost)]
    assert _hits(done["events"], None)[0] == 1 + 3  # The bolt's hit and Sting's 1 hit x 3.


def test_d128_overdrive_leaves_a_fight_long_span_alone() -> None:
    field = _fx("zone", "field", exchanges="fight", condition="chilled", amount=5, stat="attack")
    drive = _fx("redline", "overdrive", hp_percent=10, multiplier=2)
    skill = _skill("t_zone", "flame", "ward", (), "rare")
    rules = _world((skill, (drive, field)))
    skill = next(s for s in rules.data.skills if s.id == "t_zone")
    sim = character("t_zone", rules=rules)
    found = {a.kind: a.params for a in effects.active(sim.state, rules.data, skill)}
    assert found["field"]["exchanges"] == effects.FIGHT and found["field"]["amount"] == 10
    assert found["overdrive"]["multiplier"] == 2 and found["overdrive"]["hp_percent"] == 10


def test_d128_overdrive_is_rejected_when_it_would_leave_no_hp() -> None:
    drive = _fx("redline", "overdrive", hp_percent=10, multiplier=2)
    rules, skill = _one("bolt", drive)
    sim = fight(character(skill.id, rules=rules), "strike", foes=(HOUND,))
    _wound(sim, sim.state.max_hp - math.ceil(sim.state.max_hp * 10 / 100))  # HP equals the cost.
    before = len(sim.events)
    result = apply_tool(
        sim, "fight_move", {"stat": "intellect", "move": "attack", "target": "f1", "skill": skill.id}
    )
    assert not result.accepted and "would drop the character" in (result.reason or "")
    assert len(sim.events) == before


# every kind: preview and replay ---------------------------------------------------------------------------


def test_d128_preview_lists_each_new_kind_on_the_forms_that_carry_it() -> None:
    cases = {
        "detonate": (("bolt", "strike"), {"condition": "burning", "hits_per": 1, "max": 3}),
        "execute": (("bolt", "strike"), {"at_most": 2}),
        "steal": (
            ("bolt", "strike", "bind"),
            {"condition": "chilled", "exchanges": 2, "stat": "attack", "amount": 5},
        ),
        "trigger": (("ward", "guard", "wall", "move", "mend"), {"on": "struck", "window": 2, "hits": 1}),
        "field": (("ward", "guard", "wall", "move"), {"exchanges": 2, "condition": "chilled"}),
        "summon": (("ward", "guard", "wall", "move", "mend"), {"hits": 1, "exchanges": 2}),
        "overdrive": (
            ("bolt", "strike", "ward", "guard", "wall", "move", "mend", "bind", "sense"),
            {"hp_percent": 5, "multiplier": 2},
        ),
    }
    state = GameState()
    for kind, (forms, params) in cases.items():
        for form in forms:
            rules, skill = _one(form, _fx(f"x_{kind}", kind, **params))
            assert [t for t, _ in effects.preview(state, rules.data, skill)] != [], f"{kind} on {form}"
    # And a form that does not carry it shows nothing.
    rules, skill = _one("sense", _fx("x_summon", "summon", hits=1, exchanges=1))
    assert effects.preview(state, rules.data, skill) == []
