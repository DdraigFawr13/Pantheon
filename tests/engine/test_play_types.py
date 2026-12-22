"""Play types: a count built and spent in a fight, and the Frost skills (play-types.md J1, J5; D-180).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.state import Fight, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON, _panel

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def rack(*intents: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), icicles: int = 0) -> Simulation:
    sim = fight(character("grow_a_fang", "all_teeth", rules=CANON), *(intents or ("strike",)), foes=foes)
    if icicles:
        sim.emit("count_changed", {"count": "icicle", "to": icicles, "tag": "set by the test"})
    return sim


def counts(sim: Simulation) -> dict[str, int]:
    assert sim.state.fight is not None
    return sim.state.fight.counts


def grow(sim: Simulation) -> dict[str, Any]:
    return move(armed(sim), move="guard", skill="grow_a_fang")


def throw(sim: Simulation, target: str = "f1") -> dict[str, Any]:
    return move(sim, move="attack", target=target, skill="all_teeth")


def test_charge_adds_one_to_three(force: Any) -> None:
    sim = rack()
    for number, outcome in enumerate((Outcome.SUCCESS, Outcome.FAILURE, Outcome.SUCCESS_AT_COST), 1):
        force(outcome)  # It rises whatever the roll.
        done = grow(sim)
        said = f"Icicles: {number} of 3"
        assert of(done["events"], "count_changed") == [{"count": "icicle", "to": number, "tag": said}]
        assert said in ledger_lines(done["events"], DATA) and f"{said}." in done["result"]["summary"]
    force(Outcome.SUCCESS)
    full = grow(sim)
    assert of(full["events"], "count_changed") == [] and counts(sim) == {"icicle": 3}
    assert "Icicles stay at 3." in full["result"]["summary"]


def test_a_bigger_charge_still_stops_at_the_most(force: Any) -> None:
    rows = tuple(
        e.model_copy(update={"params": {**e.params, "add": 2}}) if e.id == "own_grow_a_fang" else e
        for e in DATA.effects
    )
    rules = replace(CANON, data=DATA.model_copy(update={"effects": rows}))
    sim = fight(character("grow_a_fang", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    assert [e["to"] for _ in range(2) for e in of(grow(sim)["events"], "count_changed")] == [2, 3]


@pytest.mark.parametrize(
    ("held", "hits", "left"), [(3, 3, 1), (2, 3, 0), (1, 2, 0), (0, 1, 0)], ids=["3", "2", "1", "0"]
)
def test_release_spends_only_what_it_needs(force: Any, held: int, hits: int, left: int) -> None:
    sim = rack(icicles=held)  # An elite has 3 hits; a success does 1.
    force(Outcome.SUCCESS)
    before = len(sim.events)
    if held == 3:  # Read before the fight ends with its last foe.
        sim = rack("strike", "strike", foes=(BRUTE, HOUND), icicles=held)
        before = len(sim.events)
    throw(sim)
    events = sim.events[before:]
    assert of(events, "foe_hit")[0]["hits"] == hits
    assert [e["to"] for e in of(events, "count_changed")] == ([left] if held else [])


def test_release_counts_a_triumph_before_it_spends(force: Any) -> None:
    sim = rack(icicles=3)
    force(Outcome.TRIUMPH)
    before = len(sim.events)
    throw(sim)  # A Triumph does 2 of the elite's 3 hits, so 1 icicle is enough.
    (spent,) = of(sim.events[before:], "count_changed")
    assert spent == {"count": "icicle", "to": 2, "tag": "All Teeth spends 1 icicle"}
    assert "All Teeth spends 1 icicle" in ledger_lines(sim.events[before:], DATA)


@pytest.mark.parametrize(
    ("outcome", "intent"),
    [(Outcome.FAILURE, "strike"), (Outcome.SUCCESS_AT_COST, "strike"), (Outcome.SUCCESS, "guard")],
    ids=["miss", "at a cost", "guard stops it"],
)
def test_release_spends_nothing_without_a_hit(force: Any, outcome: Outcome, intent: str) -> None:
    sim = rack(intent, icicles=3)
    force(outcome)
    done = throw(sim)
    assert of(done["events"], "count_changed") == [] and counts(sim) == {"icicle": 3}


def test_count_ends_with_the_fight(force: Any) -> None:
    sim = rack(icicles=3)
    force(Outcome.SUCCESS)
    throw(sim)
    assert sim.state.fight is None
    assert replay(sim.events).model_dump() == sim.state.model_dump()
    fight(sim, "strike", foes=(BRUTE,))
    assert counts(sim) == {}


def test_the_usual_fight_of_the_spec(force: Any) -> None:
    man = {"name": "Man", "tier": 1, "threat": "standard", "person": True}  # 2 hits each.
    sim = rack("strike", "strike", foes=(man, man))
    force(Outcome.SUCCESS)
    grow(sim)
    throw(armed(sim), "f1")
    assert sim.state.fight is not None
    assert [f.id for f in sim.state.fight.standing] == ["f2"] and counts(sim) == {"icicle": 0}
    assert _panel(sim.state)["effects"] == []  # None held: no chip.
    grow(sim)
    throw(armed(sim), "f2")
    assert of(sim.events, "fight_ended") == [{"result": "victory"}]


def test_count_chip(force: Any) -> None:
    sim = rack()
    force(Outcome.SUCCESS)
    grow(sim)
    assert _panel(sim.state)["effects"] == ["Icicles 1 of 3"]


def test_the_preview_says_what_the_commit_does(force: Any) -> None:
    grows = {"move": "guard", "skill": "grow_a_fang"}
    throws = {"move": "attack", "skill": "all_teeth", "target": "f1"}
    sim = rack("strike", icicles=2)
    assert "Icicles +1 on you when cast" in move_rule(sim.state, DATA, grows)
    shown = move_rule(sim.state, DATA, throws)
    assert "All Teeth: +1 hit for each of up to 3 icicles on a clean hit" in shown
    assert "A success now spends 2 icicles." in shown
    assert "Icicles +1" in skill_words(sim.state, DATA, "grow_a_fang")
    for held, intent, words in (
        (3, "guard", "no icicles"),
        (0, "strike", "no icicles"),
        (1, "strike", "1 icicle"),
    ):
        other = rack(intent, icicles=held)
        assert f"A success now spends {words}." in move_rule(other.state, DATA, throws)
    assert "Icicles stay at 3 on you when cast" in move_rule(rack(icicles=3).state, DATA, grows)
    outside = character("grow_a_fang", "all_teeth", rules=CANON).state
    assert "up to 3 icicles" in skill_words(outside, DATA, "all_teeth")  # A pick, with no fight on.


# The other Frost skills ------------------------------------------------------------------------------------


def _on(events: list[Any], condition: str) -> list[tuple[str, int]]:
    return [
        (a["foe"], a["exchanges"]) for a in of(events, "condition_applied") if a["condition"] == condition
    ]


def test_numbing_air_chills_every_foe(force: Any) -> None:
    sim = fight(
        character("numbing_air", rules=CANON), "strike", "strike", "strike", foes=(BRUTE, BRUTE, BRUTE)
    )
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f2", skill="numbing_air")
    assert sorted(_on(done["events"], "chilled")) == [("f1", 3), ("f2", 3), ("f3", 3)]


def test_locked_joints_freezes_only_a_chilled_foe_and_hairline_breaks_it(force: Any) -> None:
    sim = fight(character("locked_joints", "hairline", rules=CANON), "strike", foes=({**BRUTE, "tier": 1},))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 9
    force(Outcome.SUCCESS)
    plain = move(sim, move="attack", target="f1", skill="locked_joints")
    assert _on(plain["events"], "held") == []
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "chilled", "exchanges": 3})
    unbroken = move(armed(sim), move="attack", target="f1", skill="hairline")
    frozen = move(armed(sim), move="attack", target="f1", skill="locked_joints")
    assert _on(frozen["events"], "held") == [("f1", 2)]
    broken = move(armed(sim), move="attack", target="f1", skill="hairline")
    assert [of(d["events"], "foe_hit")[0]["hits"] for d in (unbroken, broken)] == [1, 2]


# Saved games and canon -------------------------------------------------------------------------------------


def test_old_payloads_have_none(force: Any) -> None:
    sim = rack()
    force(Outcome.SUCCESS)
    move(sim, move="guard")
    assert sim.state.fight is not None
    old = sim.state.model_dump()
    del old["fight"]["counts"]  # A fight saved before MP.S1.
    loaded = GameState.model_validate(old)
    assert isinstance(loaded.fight, Fight) and loaded.fight.counts == {}
    assert not any(t == "count_changed" for t, _ in sim.events)  # Without the skills nothing new is written.
    assert replay(sim.events).model_dump() == sim.state.model_dump()


def test_the_loader_rejects_a_bad_count() -> None:
    def problems(effect: str, **params: Any) -> list[str]:
        rows = tuple(
            e.model_copy(update={"params": {**e.params, **params}}) if e.id == effect else e
            for e in DATA.effects
        )
        known = set(DATA.affinities.all_named())
        return _effect_problems(DATA.model_copy(update={"effects": rows}), known)

    assert problems("own_all_teeth") == []
    assert problems("own_all_teeth", count="hail") == ["effect own_all_teeth: unknown count hail"]
    assert problems("own_grow_a_fang", add=0) == ["effect own_grow_a_fang: a charge adds 1 or more"]


def test_the_skills_belong_to_no_class_and_a_shard_can_teach_them() -> None:
    new = {"numbing_air", "locked_joints", "hairline", "grow_a_fang", "all_teeth"}
    assert all(s.classes == () for s in DATA.skills if s.id in new)
    drawn = {*DATA.shard_skills("frost", "common"), *DATA.shard_skills("frost", "uncommon")}
    assert new <= drawn
