"""Play types: counts, stances, and the Frost, Water and Spirit skills (play-types.md J1, J2, J5; D-180).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import Fight, GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from pantheon.world.schemas import Condition, Count, StanceSide
from tests.conftest import WORLD
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def rack(*intents: str, foes: tuple[dict[str, Any], ...] = (BRUTE,), icicles: int = 0) -> Simulation:
    sim = fight(character("grow_a_fang", "all_teeth", rules=CANON), *(intents or ("strike",)), foes=foes)
    if icicles != 1:  # A rack starts with 1 (D-180).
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
    assert spent == {"count": "icicle", "to": 2, "tag": "Launch Icicles spends 1 icicle"}
    assert "Launch Icicles spends 1 icicle" in ledger_lines(sim.events[before:], DATA)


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
    sim = rack(icicles=2)
    force(Outcome.SUCCESS)
    throw(sim)
    assert sim.state.fight is None
    assert replay(sim.events).model_dump() == sim.state.model_dump()
    fight(sim, "strike", foes=(BRUTE,))
    assert counts(sim) == {"icicle": 1}  # The next one starts afresh.


def test_a_fight_starts_with_one_icicle_for_who_can_throw_it(force: Any) -> None:
    """The owner's answer on `questions-mp-strength-1` (D-180): both skills, or none."""
    sim = fight(character("grow_a_fang", "all_teeth", rules=CANON), "strike", foes=(BRUTE,))
    first = [{"count": "icicle", "to": 1, "tag": "Icicles: 1 of 3"}]
    assert of(sim.events, "count_changed") == first and counts(sim) == {"icicle": 1}
    assert "Icicles: 1 of 3" in ledger_lines(sim.events, DATA)
    assert _panel(sim.state)["effects"] == ["Icicles 1 of 3"]
    begun = replay(sim.events).fight
    assert begun is not None and begun.counts == {"icicle": 1}
    for skills in (("grow_a_fang",), ("all_teeth",), ("turn_the_tide", "floodmark"), ()):
        other = fight(character(*skills, rules=CANON), "strike", foes=(BRUTE,))
        assert of(other.events, "count_changed") == [] and counts(other) == {}
    with pytest.raises(ValueError, match="starts above its most"):
        Count(name="Icicles", one="icicle", max=3, start=4)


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
    assert "Launch Icicles: +35 HP for each of up to 3 icicles on a clean hit" in shown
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


# Stances (MP.S2, J2) ----------------------------------------------------------------------------------------

LOW = "Low Water: defence +10, attack \u221210, gathers water"
HIGH = "High Water: attack +5, each clean hit spends 1 gathered water for 1 more hit"
BEAR = "Bear: defence +15, attack +5, no skill that costs mana"
THIEF = "Thief: attack +10, a flight that cannot fail, no guarding"
TITAN = {"name": "Titan", "tier": 1, "threat": "elite", "person": True}


def stood(*skills: str, water: int = 0, intent: str = "strike", hits: int = 30) -> Simulation:
    """A fight with one foe that does not fall in a hit or two, unless `hits` says so."""
    sim = fight(character(*skills, rules=CANON), intent, foes=(TITAN,))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = hits
    if water:
        sim.emit("count_changed", {"count": "tide", "to": water, "tag": "set by the test"})
    return sim


def stance(sim: Simulation) -> str | None:
    now = effects.stance_of(sim.state.fight)
    return now.name if now is not None else None


def ward(sim: Simulation, skill: str) -> dict[str, Any]:
    sim.state.wounds = 0  # The blows that land are not what these tests read.
    sim.state.mana_spent = 0
    return move(armed(sim), move="guard", skill=skill)


def hit(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    sim.state.wounds = 0
    return move(sim, move="attack", target="f1", **({"skill": skill} if skill else {}))


def no(sim: Simulation, **args: Any) -> str:
    before = len(sim.events)
    refused = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert not refused.accepted and len(sim.events) == before  # Nothing is rolled or spent.
    return refused.reason or ""


def terms(sim: Simulation, stat: str) -> list[tuple[str, int]]:
    assert sim.state.fight is not None
    return effects.bonus_of(sim.state.fight, stat)


def test_turn_the_tide_goes_round(force: Any) -> None:
    sim = stood("turn_the_tide")
    force(Outcome.FAILURE)  # It turns whatever the roll.
    first = ward(sim, "turn_the_tide")
    assert stance(sim) == "Low Water" and terms(sim, "defence") == [("Low Water", 10)]
    assert terms(sim, "attack") == [("Low Water", -10)] and counts(sim) == {"tide": 1}
    assert of(first["events"], "skill_spent")[0]["cost"] == 10
    assert any("You turn to Low Water" in line for line in ledger_lines(first["events"], DATA))
    assert "Gathered water: 1 of 3." in first["result"]["summary"]
    for held in (2, 3, 3):
        sim.state.wounds = 0
        done = move(armed(sim), move="guard")
        assert counts(sim) == {"tide": held}
    assert of(done["events"], "count_changed") == []  # A full one writes nothing.
    force(Outcome.SUCCESS)
    second = ward(sim, "turn_the_tide")
    assert stance(sim) == "High Water" and counts(sim) == {"tide": 3}  # It stays through the change.
    assert terms(sim, "attack") == [("High Water", 5)] and terms(sim, "defence") == []
    assert second["result"]["block_percent"] > 0 and of(second["events"], "skill_spent")[0]["cost"] == 10
    for left in (2, 1):
        struck = hit(sim)  # A plain attack spends it too.
        assert of(struck["events"], "foe_hit")[0]["hits"] == 2 and counts(sim) == {"tide": left}
    assert "High Water spends 1 gathered water" in ledger_lines(struck["events"], DATA)
    last = hit(sim)
    said = ledger_lines(last["events"], DATA)
    assert any("High Water falls back to Low Water" in line for line in said)
    assert stance(sim) == "Low Water" and counts(sim) == {"tide": 1}  # Low again, so it gathers at the end.
    ward(sim, "turn_the_tide")
    ward(sim, "turn_the_tide")  # Used a third time it goes back at once.
    assert stance(sim) == "Low Water"
    assert replay(sim.events).fight.self_effects == sim.state.fight.self_effects  # type: ignore[union-attr]


def test_low_water_softens_blows_and_dulls_attacks(force: Any) -> None:
    def taken(*skills: str) -> int:
        sim = stood("turn_the_tide")
        force(Outcome.SUCCESS)
        for skill in skills:
            ward(sim, skill)
        sim.state.wounds = 0
        force(Outcome.FAILURE)
        done = move(armed(sim), move="attack", target="f1")
        return sum(e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "damage")

    assert 0 < taken("turn_the_tide") < taken()
    sim = stood("turn_the_tide")
    plain = {"move": "attack", "stat": "intellect", "target": "f1"}
    even = check_preview(sim.state, DATA, plain).chance
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    assert check_preview(sim.state, DATA, plain).chance == even - 10
    ward(sim, "turn_the_tide")
    assert check_preview(sim.state, DATA, plain).chance == even + 5


@pytest.mark.parametrize(
    ("outcome", "intent", "hits"),
    [(Outcome.FAILURE, "strike", 30), (Outcome.SUCCESS_AT_COST, "strike", 30), (Outcome.SUCCESS, "guard", 30),
     (Outcome.SUCCESS, "strike", 1)],
    ids=["miss", "at a cost", "guard stops it", "falls anyway"],
)  # fmt: skip
def test_high_water_keeps_what_a_hit_does_not_need(
    force: Any, outcome: Outcome, intent: str, hits: int
) -> None:
    sim = stood("turn_the_tide", water=1)
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    ward(sim, "turn_the_tide")
    assert sim.state.fight is not None
    held = counts(sim)["tide"]
    sim.state.fight.foes[0].hits_left = hits
    armed(sim, intent)
    force(outcome)
    done = hit(sim)
    assert of(done["events"], "count_changed") == []
    assert not of(done["events"], "self_effect_applied") and held == 2


def test_high_water_with_nothing_gathered_falls_back_on_the_next_clean_hit(force: Any) -> None:
    sim = stood("turn_the_tide")
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    sim.emit("count_changed", {"count": "tide", "to": 0, "tag": "set by the test"})
    ward(sim, "turn_the_tide")
    assert stance(sim) == "High Water"
    force(Outcome.FAILURE)
    hit(armed(sim))
    assert stance(sim) == "High Water"
    force(Outcome.SUCCESS)
    done = hit(armed(sim))
    assert of(done["events"], "foe_hit")[0]["hits"] == 1 and stance(sim) == "Low Water"


def test_floodmark_spends_the_water_and_high_water_does_not_spend_it_too(force: Any) -> None:
    sim = stood("turn_the_tide", "floodmark", water=1, hits=30)
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    ward(sim, "turn_the_tide")
    assert sim.state.fight is not None and counts(sim) == {"tide": 2}
    done = hit(armed(sim), "floodmark")
    spent = [e["tag"] for e in of(done["events"], "count_changed")]
    assert spent == ["Release the Flood spends 2 gathered water", "Gathered water: 1 of 3"]
    assert of(done["events"], "foe_hit")[0]["hits"] == 3 and stance(sim) == "Low Water"
    # Icicles and water are two counts: a hit may spend both, and no more than the foe needs.
    both = stood("turn_the_tide", "all_teeth", water=2, hits=4)
    ward(both, "turn_the_tide")
    ward(both, "turn_the_tide")
    both.emit("count_changed", {"count": "icicle", "to": 2, "tag": "set by the test"})
    shown = move_rule(both.state, DATA, {"move": "attack", "skill": "all_teeth", "target": "f1"})
    assert "A success now spends 2 icicles and 1 gathered water." in shown
    before = len(both.events)
    hit(armed(both), "all_teeth")
    assert of(both.events[before:], "foe_hit")[0]["hits"] == 4
    assert of(both.events, "fight_ended") == [{"result": "victory"}]


def test_a_downed_character_gathers_nothing(force: Any) -> None:
    sim = stood("turn_the_tide")
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    sim.state.wounds = sim.state.max_hp - 1
    force(Outcome.FAILURE)
    for foe in sim.state.fight.foes:  # type: ignore[union-attr]
        foe.intent = "heavy"
    move(sim, move="attack", target="f1")
    assert sim.state.downed and counts(sim) == {"tide": 1}


def test_one_stance_at_a_time(force: Any) -> None:
    sim = stood("turn_the_tide", "let_the_bear_in")
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    bear = {"move": "guard", "skill": "let_the_bear_in"}
    shown = move_rule(sim.state, DATA, bear)
    assert "Bear (defence +15, attack +5, no skill that costs mana) on you when cast; Low Water ends" in shown
    done = ward(sim, "let_the_bear_in")
    assert _panel(sim.state)["effects"] == [BEAR, "Gathered water 1 of 3"]  # What was gathered stays.
    said = ledger_lines(done["events"], DATA)
    assert [any(w in s for s in said) for w in ("Low Water ends", "The Bear comes in")] == [True, True]
    ward(sim, "turn_the_tide")  # A stance is always allowed, so the Bear is never a trap.
    assert stance(sim) == "Low Water" and len(sim.state.fight.self_effects) == 1  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("skill", "name", "chip"), [("let_the_bear_in", "Bear", BEAR), ("let_the_thief_in", "Thief", THIEF)]
)
def test_a_second_use_ends_a_one_sided_stance(force: Any, skill: str, name: str, chip: str) -> None:
    sim = stood(skill)
    force(Outcome.SUCCESS)
    ward(sim, skill)
    assert _panel(sim.state)["effects"] == [chip]
    assert f"the {name} leaves you when cast" in move_rule(sim.state, DATA, {"move": "guard", "skill": skill})
    done = ward(sim, skill)
    assert stance(sim) is None and done["result"]["block_percent"] > 0  # It still guards, and costs its mana.
    assert of(done["events"], "skill_spent")[0]["cost"] == 10
    (line,) = [s for s in ledger_lines(done["events"], DATA) if "leaves you" in s]
    assert f"The {name} leaves you" in line and "spent" not in line


def test_a_stance_bars_moves(force: Any) -> None:
    sim = stood("let_the_bear_in", "cold_hand", "lungful", "grow_a_fang")
    force(Outcome.SUCCESS)
    ward(sim, "let_the_bear_in")
    armed(sim)
    cold = {"move": "attack", "target": "f1", "skill": "cold_hand"}
    assert no(sim, **cold) == "no skill that costs mana while the Bear is in you"
    assert "the Bear" in no(sim, move="guard", skill="grow_a_fang")
    with pytest.raises(Rejected, match="the Bear"):  # The odds refuse it too, so it is never offered.
        check_preview(sim.state, DATA, {"stat": "intellect", **cold})
    hit(sim, "lungful")  # Stamina is allowed, and so is a guard with no skill.
    move(armed(sim), move="guard")
    thief = stood("let_the_thief_in", "cold_hand", "round_again")
    ward(thief, "let_the_thief_in")
    armed(thief)
    assert no(thief, move="guard") == "no guarding while the Thief is in you"
    assert "the Thief" in no(thief, move="guard", skill="round_again")
    hit(thief, "cold_hand")
    assert "The character's stance: Thief" in due_material(thief.state, WORLD)


def test_the_thief_always_gets_away(force: Any) -> None:
    sim = stood("let_the_thief_in", "thin")
    force(Outcome.FAILURE)  # A roll would fail.
    run = {"move": "flee", "stat": "agility"}
    assert "with no roll" not in move_rule(sim.state, DATA, run)
    ward(sim, "let_the_thief_in")
    assert check_preview(sim.state, DATA, run).outcome is Outcome.TRIUMPH
    assert "Gets you out of the fight with no roll." in move_rule(sim.state, DATA, run)
    step = move(armed(sim), move="flee", skill="thin")  # A step stays a step.
    assert sim.state.fight is not None and "stays in the fight" in step["result"]["summary"]
    assert "you stay in the fight" in move_rule(sim.state, DATA, {**run, "skill": "thin"})
    gone = move(armed(sim), move="flee")
    assert sim.state.fight is None and gone["result"]["check_id"] is None
    (fired,) = of(gone["events"], "effect_fired")
    assert fired == {
        "effect": "own_let_the_thief_in", "name": "Thief", "skill": "",
        "tag": "Thief: a flight that cannot fail",
    }  # fmt: skip


def test_a_stance_shows_and_reads_the_same_everywhere(force: Any) -> None:
    turn = {"move": "guard", "skill": "turn_the_tide"}
    sim = stood("turn_the_tide")
    assert f"{LOW.replace(': ', ' (', 1)}) on you when cast" in move_rule(sim.state, DATA, turn)
    force(Outcome.SUCCESS)
    ward(sim, "turn_the_tide")
    assert _panel(sim.state)["effects"] == [LOW, "Gathered water 1 of 3"]
    assert f"{HIGH.replace(': ', ' (', 1)}) on you when cast" in move_rule(sim.state, DATA, turn)
    ward(sim, "turn_the_tide")
    assert _panel(sim.state)["effects"][0] == HIGH
    plain = {"move": "attack", "target": "f1"}
    assert "A success now spends 1 gathered water." in move_rule(armed(sim).state, DATA, plain)
    picked = skill_words(character("turn_the_tide", rules=CANON).state, DATA, "turn_the_tide")
    assert "Low Water (" in picked and "High Water (" in picked  # A pick shows both sides.


# The other Water and Spirit skills -------------------------------------------------------------------------


def test_lungful_drowns_and_the_words_say_so(force: Any) -> None:
    sim = stood("lungful", hits=3)
    force(Outcome.SUCCESS)
    done = hit(sim, "lungful")
    assert [(h["hits"], h.get("source")) for h in of(done["events"], "foe_hit")] == [
        (1, None),
        (1, "drowning"),
    ]
    assert "Titan loses 35 HP from drowning and has 35 left." in done["result"]["summary"]
    assert "Titan loses 35 HP (drowning), 35 left" in ledger_lines(done["events"], DATA)
    sim = stood("lungful", hits=2)
    assert "Titan drowns and is down." in hit(sim, "lungful")["result"]["summary"]


@pytest.mark.parametrize(("condition", "words"), [("burning", "burns"), ("bleeding", "bleeds")])
def test_a_lost_hit_is_told_by_its_condition(force: Any, condition: str, words: str) -> None:
    sim = stood(hits=1)
    sim.emit("condition_applied", {"foe": "f1", "name": "Titan", "condition": condition, "exchanges": 1})
    force(Outcome.FAILURE)
    assert f"Titan {words} and is down." in hit(sim)["result"]["summary"]


def test_clear_spring_guards_and_heals_three_exchanges(force: Any) -> None:
    sim = stood("clear_spring")
    sim.state.wounds = sim.state.max_hp // 2
    force(Outcome.SUCCESS)
    healed = []
    for number in range(4):
        spring = {"skill": "clear_spring"} if number == 0 else {}
        done = move(armed(sim), move="guard", **spring)
        healed.append([e["source"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"])
    assert healed == [["regrow"]] * 3 + [[]] and sim.state.wounds < sim.state.max_hp // 2


def test_backwash_and_round_again_answer_who_strikes(force: Any) -> None:
    sim = fight(character("backwash", "round_again", rules=CANON), "strike", "guard", foes=(BRUTE, BRUTE))
    force(Outcome.SUCCESS)
    washed = move(sim, move="guard", skill="backwash")
    assert _on(washed["events"], "prone") == [("f1", 2)]
    sim = fight(character("round_again", rules=CANON), "strike", "guard", foes=(BRUTE, BRUTE))
    back = move(sim, move="guard", skill="round_again")
    assert [(h["foe"], h["hits"]) for h in of(back["events"], "foe_hit")] == [("f1", 1)]


def test_name_the_guest_and_cold_hand_go_through_a_guard(force: Any) -> None:
    sim = stood("name_the_guest", "cold_hand", intent="guard")
    force(Outcome.SUCCESS)
    assert of(hit(sim, "cold_hand")["events"], "foe_hit")[0]["hits"] == 1
    named = hit(armed(sim, "guard"), "name_the_guest")
    assert of(named["events"], "foe_hit")[0]["hits"] == 1 and _on(named["events"], "sundered") == [("f1", 2)]
    assert of(hit(armed(sim, "guard"))["events"], "foe_hit")[0]["hits"] == 1  # Its guard is no help now.


@pytest.mark.parametrize(("skill", "blows", "how"), [("aunts_warning", 1, "guard"), ("thin", 2, "flee")])
def test_a_spirit_keeps_blows_off(force: Any, skill: str, blows: int, how: str) -> None:
    sim = stood(skill)
    force(Outcome.FAILURE)
    hurt = []
    for number in range(blows + 1):
        done = move(
            armed(sim), move=how if number == 0 else "guard", **({"skill": skill} if not number else {})
        )
        hurt.append(done["result"]["damage"] > 0)
    assert hurt == [False] * blows + [True]
    assert "cooling down" in no(sim, move=how, skill=skill) or sim.state.cooldowns.get(skill) is None


# Saved games and canon -------------------------------------------------------------------------------------


def test_old_payloads_have_none(force: Any) -> None:
    sim = fight(character("rime_dart", rules=CANON), "strike", foes=(BRUTE,))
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
    side = StanceSide(name="Test")
    bad = ["effect own_turn_the_tide: a stance has 1 or 2 sides"]
    assert problems("own_turn_the_tide", sides=[]) == bad == problems("own_turn_the_tide", sides=[side] * 3)
    assert problems("own_turn_the_tide", sides=[side.model_copy(update={"gain": "ice"})]) == [
        "effect own_turn_the_tide: unknown count ice"
    ]
    assert problems("own_turn_the_tide", sides=[side.model_copy(update={"gain": "icicle"})]) == [
        "effect own_turn_the_tide: count icicle has no gains words"
    ]
    with pytest.raises(ValueError, match="needs a verb"):
        Condition(id="scalded", name="scalded", effect="lose_hit")


def test_the_skills_belong_to_no_class_and_a_shard_can_teach_them() -> None:
    new = {"numbing_air", "locked_joints", "hairline", "grow_a_fang", "all_teeth"}
    assert all(s.classes == () for s in DATA.skills if s.id in new)
    new |= {
        "lungful", "clear_spring", "backwash", "round_again", "turn_the_tide", "floodmark", "name_the_guest",
        "aunts_warning", "thin", "cold_hand", "let_the_bear_in", "let_the_thief_in",
    }  # fmt: skip
    assert all(s.classes == () for s in DATA.skills if s.id in new)
    drawn = {
        s
        for a in ("frost", "tide", "spirit")
        for r in ("common", "uncommon")
        for s in DATA.shard_skills(a, r)
    }
    assert new <= drawn
