"""Magic S1: forms and sizes in fights, with `held` (docs/specs/magic.md J1, J2, J4; D-056, D-058).

Fixture skills stand in for canon (the spec's "Journeys and checks"), so these tests pin the rules, not the
starter batch's numbers. Each check's outcome is forced, so the rule is tested, not the dice.
"""

import re
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import tools
from pantheon.engine.checks import CheckResult, Outcome
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.magic import hit_length
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, check_preview, resolve_offer
from pantheon.ui.cli.skill_cards import span
from pantheon.world.schemas import Skill
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data


def _skill(id_: str, affinity: str | None, form: str, rarity: str = "common", **extra: Any) -> Skill:
    return Skill.model_validate(
        {
            "id": id_,
            "name": id_.replace("_", " ").title(),
            "affinity": affinity,
            "form": form,
            "rarity": rarity,
        }
        | ({"pool": "mana", "cost": 5} if affinity else {"pool": "stamina", "cost": 5})
        | extra
    )


FIXTURES = (
    _skill("chain_lightning", "storm", "bolt", "uncommon", cost=8),
    _skill("spark_bolt", "storm", "bolt"),
    _skill("ember_bolt", "flame", "bolt"),
    _skill("tide_bolt", "tide", "bolt"),
    _skill("frost_bolt", "frost", "bolt"),
    _skill("light_bolt", "light", "bolt"),
    _skill("mind_bolt", "mind", "bolt"),
    _skill("tideward", "tide", "ward"),
    _skill("cordon", "storm", "wall"),
    _skill("mending_tide", "tide", "mend"),
    _skill("quiet_word", "mind", "sense"),
    _skill("binding_thread", "binding", "bind"),
    _skill("iron_strike", None, "strike", "uncommon"),
    _skill("tidal_step", "tide", "move"),
    _skill("stone_shape", "stone", "shape"),
)
RULES = replace(
    Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()}),
    data=DATA.model_copy(update={"skills": FIXTURES}),
)
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 24, "agility": 27, "intellect": 30, "resolve": 20, "presence": 18},
)
HIT_HELD = hit_length(DATA, "held")  # A clean hit's hold: `hit_exchanges` in conditions.yaml (magic S3).
HOUND = {"name": "Ash Hound", "tier": 1, "threat": "standard", "person": True}
WOLF = {"name": "Grey Wolf", "tier": 1, "threat": "standard", "person": True}


def character(*skills: str, rules: Rules = RULES) -> Simulation:
    """A Warden (no fight trait, so no class bonus muddies the numbers) holding the fixture skills."""
    sim = Simulation(GameState(), RngStreams.from_seed(3), rules, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "warden")
    choose_profession(sim, "merchant")
    for skill in skills:
        rarity = next(s.rarity for s in rules.data.skills if s.id == skill)
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    return sim


def fight(sim: Simulation, *intents: str, foes: tuple[dict[str, Any], ...] = (HOUND, WOLF)) -> Simulation:
    result = apply_tool(sim, "start_fight", {"foes": list(foes), "reason": "they come"})
    assert result.accepted, result.reason
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.foes, intents, strict=False):
        foe.intent = intent
    return sim


@pytest.fixture
def force(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Fix the outcome of the next checks: force(Outcome.SUCCESS) or force(a, b) for successive checks."""

    def setter(*outcomes: Outcome) -> None:
        queue = list(outcomes)

        def fake(rng: RngStreams, request: Any) -> CheckResult:
            outcome = queue.pop(0) if len(queue) > 1 else queue[0]
            return CheckResult(outcome, False, 0, False, 50, 10, False)

        monkeypatch.setattr(tools, "resolve_check", fake)

    return setter


def move(sim: Simulation, **args: Any) -> dict[str, Any]:
    """One accepted move. Where only the price stands in its way, the pools are filled first: these tests are
    about what a skill does, and a fight's bars are short since the prices doubled (D-256)."""
    start = len(sim.events)
    result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    if not result.accepted and re.search(r"more \w+ than is left|too little is left", result.reason or ""):
        spent = {"mana": sim.state.mana_spent, "stamina": sim.state.stamina_spent}
        sim.emit("pools_restored", {**spent, "reason": "the test"})
        start = len(sim.events)
        result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert result.accepted, result.reason
    return {"result": result.data, "events": sim.events[start:]}


def of(events: list[tuple[str, dict[str, Any]]], kind: str) -> list[dict[str, Any]]:
    return [p for t, p in events if t == kind]


def damage(events: list[tuple[str, dict[str, Any]]]) -> int:
    return sum(p["amount"] for p in of(events, "effect_applied") if p["kind"] == "damage")


# J1 ---------------------------------------------------------------------------------------------------------


def test_d056_bolt_extra_target(force: Any) -> None:
    sim = fight(character("chain_lightning"), "strike", "strike")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="chain_lightning")
    hits = of(done["events"], "foe_hit")
    assert [(h["foe"], h["hits"], h.get("source")) for h in hits] == [("f1", 1, None), ("f2", 1, "bolt")]
    (applied,) = of(done["events"], "form_applied")
    assert applied == {
        "form": "bolt",
        "skill": "chain_lightning",
        "size": "uncommon",
        "foe": "f1",
        "extra": ["f2"],
    }
    assert of(done["events"], "condition_applied") == [
        {"foe": "f1", "name": "Ash Hound", "condition": "held", "exchanges": HIT_HELD}
    ]
    assert "Ash Hound" in done["result"]["summary"] and "Grey Wolf" in done["result"]["summary"]


def test_d056_bolt_a_common_bolt_reaches_no_second_foe(force: Any) -> None:
    sim = fight(character("spark_bolt"), "strike", "strike")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="spark_bolt")
    assert [h["foe"] for h in of(done["events"], "foe_hit")] == ["f1"]
    assert of(done["events"], "form_applied")[0]["extra"] == []


def test_d056_bolt_a_guarding_second_foe_takes_no_extra_hit(force: Any) -> None:
    sim = fight(character("chain_lightning"), "strike", "guard")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="chain_lightning")
    assert [h["foe"] for h in of(done["events"], "foe_hit")] == ["f1"]


def test_d056_bolt_no_extra_hit_or_hold_on_a_costly_hit(force: Any) -> None:
    sim = fight(character("chain_lightning"), "strike", "strike")
    force(Outcome.SUCCESS_AT_COST)
    done = move(sim, move="attack", target="f1", skill="chain_lightning")
    assert [h["foe"] for h in of(done["events"], "foe_hit")] == ["f1"]
    assert not of(done["events"], "form_applied") and not of(done["events"], "condition_applied")


def test_d056_bolt_of_an_affinity_with_no_condition_holds_nothing(force: Any) -> None:
    sim = fight(character("tide_bolt"), "strike", "strike")  # Tide applies no condition (conditions.yaml).
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="tide_bolt")
    assert not of(done["events"], "condition_applied")


# J2 ---------------------------------------------------------------------------------------------------------


def test_d056_ward_wall_mend_sense_bind_ward_blocks_on_a_failed_roll(force: Any) -> None:
    sim = fight(character("tideward"), "heavy", foes=(HOUND,))
    force(Outcome.FAILURE)
    done = move(sim, move="guard", skill="tideward")
    assert done["result"]["block_percent"] == 10
    assert of(done["events"], "form_applied")[0] == {
        "form": "ward",
        "skill": "tideward",
        "size": "common",
        "block_percent": 10,
    }


def _blow(sim: Simulation, percent: int) -> int:
    return DATA.combat.blow_cost(sim.state.tier, percent)


def test_d056_ward_wall_mend_sense_bind_wall_holds_and_stands_one_more_exchange(force: Any) -> None:
    sim = fight(character("cordon"), "heavy", foes=(HOUND,))
    force(Outcome.SUCCESS_AT_COST, Outcome.FAILURE, Outcome.FAILURE)
    walled = move(sim, move="guard", skill="cordon")
    assert walled["result"]["block_percent"] == 100
    assert of(walled["events"], "form_applied")[0] == {
        "form": "wall",
        "skill": "cordon",
        "size": "common",
        "block_percent": 100,
        "standing": 10,
    }
    assert sim.state.fight is not None and sim.state.fight.wall == 10
    sim.state.fight.foes[0].intent = "heavy"
    behind = move(sim, move="attack", target="f1", stat="vigor")
    assert damage(behind["events"]) == _blow(sim, 30 - 10)  # The heavy blow, cut by the standing wall.
    assert sim.state.fight is not None and sim.state.fight.wall == 0
    sim.state.fight.foes[0].intent = "heavy"
    after = move(sim, move="attack", target="f1", stat="vigor")
    assert damage(after["events"]) == _blow(sim, 30)


def test_d056_ward_wall_mend_sense_bind_mend_heals_but_the_foes_strike(force: Any) -> None:
    sim = character("mending_tide")
    sim.state.class_id = "sellsword"  # Momentum: a cast neither builds nor loses it.
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "exchange", "reason": "test"})
    fight(sim, "strike", foes=(HOUND,))
    assert sim.state.fight is not None
    sim.state.fight.ambush = True
    sim.state.fight.exchange = 2  # In the first exchange of an ambush no foe strikes (D-240).
    sim.state.fight.momentum = 5
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", skill="mending_tide")
    heals = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
    assert heals and heals[0]["amount"] == _blow(sim, 10) and heals[0]["source"] == "mend"
    assert damage(done["events"]) > 0  # f1 still strikes.
    assert sim.state.fight is not None
    assert sim.state.fight.momentum == 5 and not sim.state.fight.opened  # No Momentum, ambush not spent.


def test_d056_ward_wall_mend_sense_bind_mend_at_cost_heals_half_and_full_hp_is_refused(force: Any) -> None:
    sim = character("mending_tide")
    fight(sim, "strike", foes=(HOUND,))
    refused = apply_tool(sim, "fight_move", {"move": "cast", "stat": "intellect", "skill": "mending_tide"})
    assert not refused.accepted and "full" in (refused.reason or "")
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "exchange", "reason": "test"})
    force(Outcome.SUCCESS_AT_COST)
    done = move(sim, move="cast", skill="mending_tide")
    heals = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
    assert heals[0]["amount"] == _blow(sim, 5)


def test_d056_ward_wall_mend_sense_bind_mend_is_routine_at_own_tier() -> None:
    sim = character("mending_tide")
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "exchange", "reason": "test"})
    fight(sim, "strike", foes=({"name": "Old Bear", "tier": 2, "threat": "elite", "person": True},))
    request = tools._fight_terms(
        sim.state, sim.rules.data, tools.FightMove(move="cast", stat="intellect", skill="mending_tide")
    )
    assert request.difficulty.value == "routine" and request.challenge_tier == sim.state.tier


def test_d056_ward_wall_mend_sense_bind_sense_gives_a_lasting_bonus_on_that_foe(force: Any) -> None:
    sim = fight(character("quiet_word"), "strike", "strike")
    attack_f1 = {"move": "attack", "stat": "vigor", "target": "f1"}
    attack_f2 = {**attack_f1, "target": "f2"}
    before = (
        check_preview(sim.state, sim.rules.data, attack_f1).chance,
        check_preview(sim.state, sim.rules.data, attack_f2).chance,
    )
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", target="f1", skill="quiet_word")
    assert of(done["events"], "form_applied")[0] == {
        "form": "sense",
        "skill": "quiet_word",
        "size": "common",
        "foe": "f1",
        "name": sim.state.fight.foes[0].name,
        "sense_bonus": 5,
    }
    after = (
        check_preview(sim.state, sim.rules.data, attack_f1).chance,
        check_preview(sim.state, sim.rules.data, attack_f2).chance,
    )
    assert before[0] is not None and after[0] == before[0] + 5
    assert after[1] == before[1]


def test_d056_ward_wall_mend_sense_bind_a_failed_sense_does_nothing(force: Any) -> None:
    sim = fight(character("quiet_word"), "strike", "strike")
    force(Outcome.FAILURE)
    done = move(sim, move="cast", target="f1", skill="quiet_word")
    assert not of(done["events"], "form_applied")
    assert sim.state.fight is not None and sim.state.fight.foes[0].sense_bonus == 0


def test_d056_ward_wall_mend_sense_bind_bind_holds_and_stops_the_blow(force: Any) -> None:
    sim = fight(character("binding_thread"), "heavy", foes=(HOUND,))
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", target="f1", skill="binding_thread")
    assert of(done["events"], "condition_applied") == [
        {"foe": "f1", "name": "Ash Hound", "condition": "held", "exchanges": 1}
    ]
    assert damage(done["events"]) == 0
    assert of(done["events"], "condition_ended") == [{"foe": "f1", "name": "Ash Hound", "condition": "held"}]


# J4 (held) and the stun-lock rule ------------------------------------------------------------


def test_d056_conditions_change_intents_held_foe_does_not_guard(force: Any) -> None:
    sim = fight(character(), "guard", foes=(HOUND,))
    sim.emit("condition_applied", {"foe": "f1", "name": "Ash Hound", "condition": "held", "exchanges": 1})
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", stat="vigor")
    assert of(done["events"], "foe_hit")[0]["hits"] == 1  # A guarding foe would have taken none.


def test_d056_conditions_change_intents_held_counts_down_and_cannot_be_chained(force: Any) -> None:
    sim = fight(character("binding_thread"), "heavy", foes=(HOUND,))
    force(Outcome.SUCCESS)
    first = move(sim, move="cast", target="f1", skill="binding_thread")
    ended = of(first["events"], "exchange_ended")[0]
    assert ended["conditions"] == {"f1": {}} and ended["held_ended"] == ["f1"]
    assert sim.state.fight is not None and sim.state.fight.held_last == ["f1"]
    sim.state.cooldowns.clear()
    sim.state.fight.foes[0].intent = "heavy"
    second = move(sim, move="cast", target="f1", skill="binding_thread")
    assert of(second["events"], "condition_resisted") == [
        {"foe": "f1", "name": "Ash Hound", "condition": "held"}
    ]
    assert not of(second["events"], "condition_applied")
    assert "shakes off the hold" in second["result"]["summary"]
    assert damage(second["events"]) == _blow(sim, 30)


def test_d056_conditions_change_intents_a_longer_hold_lasts_its_exchanges(force: Any) -> None:
    sim = fight(character(), "heavy", foes=(HOUND,))
    sim.emit("condition_applied", {"foe": "f1", "name": "Ash Hound", "condition": "held", "exchanges": 2})
    force(Outcome.FAILURE)
    first = move(sim, move="guard")
    assert damage(first["events"]) == 0
    assert of(first["events"], "exchange_ended")[0]["conditions"] == {"f1": {"held": 1}}
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "heavy"
    second = move(sim, move="guard")
    assert damage(second["events"]) == 0
    sim.state.fight.foes[0].intent = "heavy"
    third = move(sim, move="guard")
    assert damage(third["events"]) == _blow(sim, 30)


def test_d056_conditions_replay_to_the_same_state(force: Any) -> None:
    sim = fight(character("binding_thread", "quiet_word", "cordon"), "heavy", "strike")
    force(Outcome.SUCCESS)
    move(sim, move="cast", target="f2", skill="quiet_word")
    move(sim, move="guard", skill="cordon")
    move(sim, move="cast", target="f1", skill="binding_thread")
    assert replay(sim.events) == sim.state


# Forms ride their moves ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        ({"move": "attack", "target": "f1", "skill": "tideward"}, "tideward is a ward; use guard"),
        ({"move": "guard", "skill": "chain_lightning"}, "chain_lightning is a bolt; use attack"),
        ({"move": "cast", "target": "f1", "skill": "spark_bolt"}, "spark_bolt is a bolt; use attack"),
        ({"move": "cast", "target": "f1", "skill": "stone_shape"}, "stone_shape works only outside fights"),
        ({"move": "cast", "target": "f1"}, "a cast needs a Sense, Mend or Bind skill"),
        ({"move": "cast", "skill": "binding_thread"}, "target must be one of"),
    ],
)
def test_d056_a_skill_rides_its_forms_move(args: dict[str, Any], reason: str) -> None:
    sim = fight(character("tideward", "chain_lightning", "spark_bolt", "stone_shape", "binding_thread"))
    result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert not result.accepted and reason in (result.reason or "")


def test_d056_a_cast_cannot_call_the_class_trait() -> None:
    sim = character("binding_thread")
    sim.state.class_id = "hexer"  # Malediction: a curse lands only with an attack.
    fight(sim)
    result = apply_tool(
        sim,
        "fight_move",
        {"move": "cast", "stat": "intellect", "target": "f1", "skill": "binding_thread", "trait": True},
    )
    assert not result.accepted


def test_d056_strike_ignores_guard_and_adds_a_hit_from_uncommon(force: Any) -> None:
    sim = fight(
        character("iron_strike"),
        "guard",
        foes=({"name": "Old Bear", "tier": 1, "threat": "elite", "person": True},),
    )
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", stat="vigor", skill="iron_strike")
    assert of(done["events"], "foe_hit")[0]["hits"] == 2  # 1, not cut by the guard, +1 at Uncommon.


def test_d056_move_skill_adds_its_bonus_to_a_flight() -> None:
    sim = fight(character("tidal_step"))
    plain = check_preview(sim.state, sim.rules.data, {"move": "flee", "stat": "agility"}).chance
    stepped = check_preview(
        sim.state, sim.rules.data, {"move": "flee", "stat": "agility", "skill": "tidal_step"}
    ).chance
    assert plain is not None and stepped == plain + 5 + 10  # Rank 1's +5, then the Move size's +10.


def test_d056_sizes_grow_a_step_per_tier_and_cap() -> None:
    from pantheon.engine.magic import size_of

    sim = character("tideward")
    assert size_of(sim.state, sim.rules.data, "tideward")["ward_bonus"] == 10
    sim.state.level = 21  # Tier 3.
    assert size_of(sim.state, sim.rules.data, "tideward")["ward_bonus"] == 20
    sim.state.skill_rarity["tideward"] = "divine"
    sim.state.level = 71
    assert size_of(sim.state, sim.rules.data, "tideward")["move_bonus"] == 30  # Capped at 30.


def test_d060_mend_boost_doubles_mending(force: Any) -> None:
    oath = next(o for o in DATA.oaths if any(g.kind == "mend_boost" for g in o.gifts.chosen))
    sim = character("mending_tide")
    sim.state.oaths.append(oath.id)
    sim.state.oath_levels[oath.id] = "chosen"
    sim.emit("effect_applied", {"kind": "damage", "amount": 40, "source": "exchange", "reason": "test"})
    fight(sim, "guard", foes=(HOUND,))
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", skill="mending_tide")
    heals = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
    assert heals[0]["amount"] == 2 * _blow(sim, 10)


def test_d056_forms_and_conditions_show_on_the_ledger(force: Any) -> None:
    from pantheon.ui.cli.app import ledger_lines

    sim = fight(character("chain_lightning", "cordon"), "strike", "strike")
    force(Outcome.SUCCESS)
    bolt = move(sim, move="attack", target="f1", skill="chain_lightning")
    wall = move(sim, move="guard", skill="cordon")
    lines = ledger_lines(bolt["events"] + wall["events"], sim.rules.data)
    assert "Chain Lightning arcs on to 1 more foe" in lines
    assert f"Ash Hound is held ({span(HIT_HELD)})" in lines and "Ash Hound is no longer held" in lines
    assert "Cordon blocks 100%; it stands 10% next exchange" in lines
