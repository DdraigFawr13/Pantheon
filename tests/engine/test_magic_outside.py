"""Magic S5: magic outside fights (docs/specs/magic.md J7, A7; D-056, D-058).

The `cast` tool works in the check step outside a fight: the purpose (`purposes.yaml`) sets the check's
difficulty and the forms that serve it. Fixture skills from the S1 tests stand in for canon; each check's
outcome is forced, so the rule is tested, not the dice.
"""

import math
from typing import Any

from pantheon.engine import tools
from pantheon.engine.checks import Outcome
from pantheon.engine.preview import ask_first, settle
from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.engine import test_magic
from tests.engine.test_magic import DATA, HOUND, WORLD, character, fight, of

force = test_magic.force  # The S1 tests' fixture that fixes the next checks' outcomes.

PERSUADE_TAM = {
    "skill": "quiet_word",
    "purpose": "persuade",
    "target": "Tam",
    "stat": "presence",
    "challenge_tier": 1,
}
MEND = {"skill": "mending_tide", "purpose": "mend", "target": "self", "stat": "resolve", "challenge_tier": 3}


def meet(sim: Any, name: str = "Tam", disposition: str = "wary") -> None:
    result = apply_tool(
        sim, "introduce_npc", {"name": name, "role": "ferryman", "tier": 1, "disposition": disposition}
    )
    assert result.accepted, result.reason


def cast(sim: Any, **args: Any) -> dict[str, Any]:
    start = len(sim.events)
    result = apply_tool(sim, "cast", args)
    assert result.accepted, result.reason
    return {"result": result.data, "events": sim.events[start:]}


def refused(sim: Any, **args: Any) -> str:
    start = len(sim.events)
    result = apply_tool(sim, "cast", args)
    assert not result.accepted
    assert len(sim.events) == start  # A refused cast changes nothing (ENG-02).
    return result.reason


def next_day(sim: Any) -> None:
    assert apply_tool(sim, "advance_time", {"span": "day", "reason": "a day passes"}).accepted


def test_d056_cast_outside_fights(force: Any) -> None:
    """J7: a clean persuade spends mana, rolls Hard, moves Tam from wary to neutral, once a day."""
    sim = character("quiet_word")
    meet(sim)
    mana = sim.state.mana
    force(Outcome.SUCCESS)
    done = cast(sim, **PERSUADE_TAM)
    assert sim.state.mana == mana - 5
    spent = of(done["events"], "skill_spent")[0]
    assert spent["purpose"] == "persuade" and spent["form"] == "sense" and spent["cooldown"] == 0
    check = of(done["events"], "check_resolved")[0]
    assert check["difficulty"] == "hard" and check["stakes"] == "persuade: Tam"
    assert of(done["events"], "disposition_changed") == [
        {"npc": "Tam", "id": "tam", "from": "wary", "to": "neutral"}
    ]
    assert "Tam, ferryman, Tier 1, neutral" in due_material(sim.state, WORLD)
    assert "Tam: wary to neutral" in ledger_lines(done["events"], DATA)
    assert "once a day" in refused(sim, **PERSUADE_TAM)
    next_day(sim)
    force(Outcome.SUCCESS)
    assert of(cast(sim, **PERSUADE_TAM)["events"], "disposition_changed")[0]["to"] == "friendly"


def test_d056_cast_outside_fights_replays_to_the_same_state(force: Any) -> None:
    sim = character("quiet_word", "mending_tide")
    meet(sim)
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "hazard:fall", "reason": "test"})
    force(Outcome.SUCCESS)
    cast(sim, **PERSUADE_TAM)
    cast(sim, **MEND)
    rebuilt = replay(sim.events)
    assert rebuilt.persuaded_on == {"tam": 0} and rebuilt.mends_on == {"mending_tide": 0}
    assert rebuilt.npcs[0].disposition == "neutral" and rebuilt.wounds == sim.state.wounds


def test_d056_cast_outside_fights_a_failed_persuade_uses_the_day(force: Any) -> None:
    sim = character("binding_thread")
    meet(sim, disposition="hostile")
    force(Outcome.FAILURE)
    done = cast(sim, **{**PERSUADE_TAM, "skill": "binding_thread"})
    assert not of(done["events"], "disposition_changed")
    assert "once a day" in refused(sim, **{**PERSUADE_TAM, "skill": "binding_thread", "target": "tam"})
    next_day(sim)
    force(Outcome.TRIUMPH)
    done = cast(sim, **{**PERSUADE_TAM, "skill": "binding_thread", "target": "TAM"})
    assert of(done["events"], "disposition_changed")[0] == {
        "npc": "Tam",
        "id": "tam",
        "from": "hostile",
        "to": "wary",
    }


def test_d056_cast_outside_fights_a_costly_persuade_moves_nobody(force: Any) -> None:
    sim = character("quiet_word")
    meet(sim)
    force(Outcome.SUCCESS_AT_COST)
    assert not of(cast(sim, **PERSUADE_TAM)["events"], "disposition_changed")


def test_d056_cast_outside_fights_mend_heals_once_per_skill_a_day(force: Any) -> None:
    sim = character("mending_tide")
    assert "full" in refused(sim, **MEND)
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "hazard:fall", "reason": "test"})
    assert "self" in refused(sim, **{**MEND, "target": "Tam"})
    force(Outcome.SUCCESS)
    done = cast(sim, **MEND)
    heal = [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]
    percent = tools.magic.size_of(sim.state, DATA, "mending_tide")["mend_percent"]
    assert heal == [
        {
            "kind": "heal",
            "amount": math.ceil(sim.state.max_hp * percent / 100),
            "source": "mend",
            "reason": "Mending Tide",
        }
    ]
    mended = of(done["events"], "check_resolved")[0]
    assert (mended["difficulty"], mended["challenge_tier"]) == ("routine", sim.state.tier)  # At own tier.
    assert "once a day" in refused(sim, **MEND)
    next_day(sim)
    force(Outcome.FAILURE)
    failed = cast(sim, **MEND)
    assert not [p for p in of(failed["events"], "effect_applied") if p["kind"] == "heal"]
    assert "once a day" in refused(sim, **MEND)  # A failed Mend still uses the day's attempt.


def test_d056_cast_outside_fights_open_find_cross_record_the_spell(force: Any) -> None:
    sim = character("stone_shape", "quiet_word", "tidal_step")
    for skill, purpose, target in (
        ("stone_shape", "open", "the sealed cellar door"),
        ("quiet_word", "find", "the hidden ledger"),
        ("tidal_step", "cross", "the flooded ford"),
    ):
        force(Outcome.FAILURE)
        done = cast(sim, skill=skill, purpose=purpose, target=target, stat="intellect", challenge_tier=1)
        assert of(done["events"], "spell_worked") == [
            {"purpose": purpose, "target": target, "outcome": "failure"}
        ]
        assert of(done["events"], "check_resolved")[0]["difficulty"] == "hard"
        assert f"{purpose.capitalize()}: {target} (failure)" in ledger_lines(done["events"], DATA)


def test_d056_cast_outside_fights_refusals() -> None:
    sim = character("quiet_word", "spark_bolt", "iron_strike")
    meet(sim)
    meet(sim, "Old Bess", "friendly")
    base = {**PERSUADE_TAM}
    assert "serve" in refused(sim, **{**base, "skill": "spark_bolt"})  # A Bolt cannot persuade.
    assert "purpose" in refused(sim, **{**base, "purpose": "charm"})
    assert "not someone" in refused(sim, **{**base, "target": "Nobody Here"})
    assert "already friendly" in refused(sim, **{**base, "target": "Old Bess"})
    assert "not on the sheet" in refused(sim, **{**base, "skill": "binding_thread"})
    sim.state.mana_spent = sim.state.max_mana - 1
    assert "overspend" in refused(sim, **base)
    sim.state.mana_spent = 0
    fight(sim, "strike", foes=(HOUND,))
    assert "fight_move" in refused(sim, **base)


def test_d056_cast_outside_fights_preview_and_step() -> None:
    """The purpose sets the difficulty: persuading is Hard, so it waits for its sign; Mend rolls."""
    sim = character("quiet_word", "mending_tide")
    meet(sim)
    shown = settle(DATA, {**PERSUADE_TAM, "difficulty": "routine"})
    assert shown["difficulty"] == "hard"
    assert ask_first(sim.state, DATA, shown, "I calm Tam") is not None
    shown = {**shown, "sign": "Tam had not sat down once"}
    assert ask_first(sim.state, DATA, shown, "I calm Tam", "Tam had not sat down once.") is None
    sim.state.wounds = 5
    assert ask_first(sim.state, DATA, settle(DATA, MEND), "I mend it") is None
    odds = check_preview(sim.state, DATA, shown)
    assert odds == check_preview(sim.state, DATA, {**shown, "difficulty": "hard", "purpose": "persuade"})
    plain = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "skill": "quiet_word"}
    hard = check_preview(sim.state, DATA, plain)
    assert odds.chance == hard.chance
    assert "cast" in turn_tools(sim.state, "I talk Tam round")
    fight(sim, "strike", foes=(HOUND,))
    assert "cast" not in turn_tools(sim.state, "I talk the hound down")


def test_d056_cast_outside_fights_old_state_folds_to_defaults() -> None:
    old = GameState.model_validate({"name": "Wren"})
    assert old.persuaded_on == {} and old.mends_on == {}
