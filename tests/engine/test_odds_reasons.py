"""The parts of the modifier (MF2.S1, D-188; MF18.S10, D-259). They are the parts of the sum the roll uses, as
whole numbers that add up to the modifier; what is needed is never told, and the narrator adds nothing."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import magic
from pantheon.engine.checks import DIFFICULTY_VALUES, Outcome, plan_steps, risk_band
from pantheon.engine.preview import Modifier, _in_steps, modifier, parts, stamp_odds
from pantheon.engine.state import Action, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.narrator.notices import check_notice
from pantheon.ui.cli.phone import shown_odds
from tests.engine.test_grudges import FLEE, WOLF, arrived, rematch
from tests.engine.test_home import CHECK as HOME_CHECK
from tests.engine.test_home import housed, rest
from tests.engine.test_magic import character
from tests.engine.test_magic import fight as start_fight
from tests.engine.test_magic_outside import PERSUADE_TAM
from tests.engine.test_magic_outside import meet as meet_caster
from tests.engine.test_rest_skills_regions import DATA, call, make, turn
from tests.engine.test_talents import character as talented
from tests.engine.test_talents import given
from tests.engine.test_trust import ASK, meet, who
from tests.engine.test_weaves import MOVE, _woven_sim
from tests.engine.test_weeks import ODDS as LED
from tests.engine.test_weeks import led
from tests.test_tuning_d112 import CANON

PLAIN = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}


def why(sim: Simulation, check: dict[str, Any]) -> Modifier:
    return modifier(sim.state, sim.rules.data, check)


def plain_case() -> tuple[Simulation, dict[str, Any]]:
    return make(), PLAIN


def skilled_case() -> tuple[Simulation, dict[str, Any]]:
    sim = make()
    sim.state.skills["stealth"] = 3
    return sim, {**PLAIN, "stat": "agility", "skill": "stealth", "challenge_tier": 2}


def asked_case() -> tuple[Simulation, dict[str, Any]]:
    return meet("friendly"), ASK


def rested_case() -> tuple[Simulation, dict[str, Any]]:
    sim = turn(rest(housed()))
    assert sim.state.rested
    return sim, HOME_CHECK


def lead_case() -> tuple[Simulation, dict[str, Any]]:
    sim = led()
    return sim, {**LED, "follows": sim.state.hooks[-1].id}


def cast_case() -> tuple[Simulation, dict[str, Any]]:
    sim = character("quiet_word")
    meet_caster(sim)
    return sim, {**PERSUADE_TAM, "challenge_tier": 2}


def fight_case() -> tuple[Simulation, dict[str, Any]]:
    sim = make()
    call(sim, "start_fight", foes=[{**WOLF, "tier": 2}], reason="x")
    sim.state.fight.foes[0].conditions["chilled"] = 2  # type: ignore[union-attr]
    return sim, {"move": "attack", "stat": "vigor", "target": "f1"}


def woven_case() -> tuple[Simulation, dict[str, Any]]:
    return _woven_sim(), {**MOVE, "weave": ["flame_spread"]}


def oath_case() -> tuple[Simulation, dict[str, Any]]:
    return make(), {**PLAIN, "challenge_tier": 5, "approach": "force", "overcome": "terrain"}


CASES = [
    plain_case, skilled_case, asked_case, rested_case, lead_case, cast_case, fight_case, woven_case,
    oath_case,
]  # fmt: skip


@pytest.mark.parametrize("case", CASES)
def test_d259_eng04_the_named_parts_add_up_to_the_modifier(case: Any) -> None:
    """Nothing in the sum goes unnamed and nothing is named twice (GAME-02)."""
    sim, check = case()
    terms = check_terms(sim.state, sim.rules.data, check)
    assert terms.request is not None and terms.odds.chance is not None
    named, mine = parts(sim.state, sim.rules.data, terms), why(sim, check)
    assert named and all(label and amount for label, amount in named)
    raw = DIFFICULTY_VALUES[terms.request.difficulty] + 20 * terms.odds.tier_gap + sum(n for _, n in named)
    assert abs(raw - terms.odds.chance) <= 2  # Rounded once, to a whole step on the d20.
    assert sum(n for _, n in mine.parts) == mine.total == terms.odds.modifier
    assert all(n for _, n in mine.parts) and len({label for label, _ in mine.parts}) == len(mine.parts)


def test_d259_a_plan_is_a_part_and_never_changes_what_is_needed() -> None:
    sim = make()
    bare = check_terms(sim.state, DATA, PLAIN).odds
    helped = {**PLAIN, "difficulty": "routine", "plan": "the rope round the beam", "without_plan": "hard"}
    terms = check_terms(sim.state, DATA, helped)
    assert terms.odds.needed == bare.needed and terms.odds.modifier == (bare.modifier or 0) + 4
    assert ("Your plan: the rope round the beam", 4) in why(sim, helped).parts
    small = {**helped, "without_plan": "routine"}  # Routine already: it adds a little.
    odds = check_terms(sim.state, DATA, small)
    assert odds.request is not None and 0 < plan_steps(odds.request, odds.odds) <= 2
    assert sum(n for _, n in why(sim, small).parts) == odds.odds.modifier


def test_d259_a_trait_that_adds_twice_is_one_part_and_small_ones_are_left_out() -> None:
    terms = check_terms(make().state, DATA, PLAIN)
    twice = replace(terms, found=(("Thornhide", 10), ("Thornhide", 10), ("Nothing", 0)))
    assert dict(parts(make().state, DATA, twice))["Thornhide"] == 20
    assert _in_steps([("a", 7), ("b", 6), ("c", 1), ("d", -6)]) == [("a", 2), ("b", 1), ("d", -1)]


@pytest.mark.parametrize("tier", range(6))
def test_d259_nar02_a_tier_or_a_difficulty_changes_nothing_the_player_reads(tier: int) -> None:
    """Whatever it is up against, the same character reads the same number and the same parts."""
    sim, plain = make(), why(make(), PLAIN)
    assert why(sim, {**PLAIN, "challenge_tier": tier}) == plain or tier > 5
    assert why(sim, {**PLAIN, "difficulty": "severe"}) == plain


def test_d259_who_is_asked_and_a_low_stat_are_named() -> None:
    sim = meet("friendly")
    names = [label for label, _ in why(sim, ASK).parts]
    assert names[0] == "You are Tier 1" and "Tam is friendly" in names
    who(sim).disposition = "hostile"
    assert dict(why(sim, ASK).parts)["Tam is hostile"] < 0


def test_d188_a_chilled_foe_is_a_part() -> None:
    sim, attack = fight_case()
    assert ("Chilled foe", 2) in why(sim, attack).parts
    assert ("Chilled foe", 10) in magic.bonuses(sim.state, DATA, None, "attack", "f1")


def test_d259_what_the_tier_settles_says_so_and_shows_no_number() -> None:
    sim = make()
    beyond = {**PLAIN, "challenge_tier": 4, "approach": "force"}
    mine = why(sim, beyond)
    assert mine.sum == mine.mark == "Presence far beyond you" and not mine.parts
    assert mine.says == ["This is far beyond you, too much to force."]
    sim.state.level = 31  # Tier 4 against Tier 1.
    assert sim.state.tier == 4 and check_terms(sim.state, DATA, PLAIN).odds.outcome is Outcome.SUCCESS
    assert why(sim, PLAIN) == Modifier("Presence", None, [], ["This is far below you."])
    assert why(sim, PLAIN).mark == "no roll"


@pytest.mark.parametrize(("claim", "words"), [("terrain", "The ground"), ("oath", "Your Oath")])
def test_d188_eng05_what_overcomes_the_gap_is_named(claim: str, words: str) -> None:
    sim, check = oath_case()
    if claim == "oath":
        sim.emit("oath_sworn", {"oath": "held_line", "god": "hurrow"})
    mine = why(sim, {**check, "overcome": claim})
    assert mine.says == [f"{words} makes this possible at all."]
    assert mine.total == check_terms(sim.state, DATA, {**check, "overcome": claim}).odds.modifier


def test_d188_what_never_rolls_says_why() -> None:
    assert why(rematch(arrived()), FLEE).says == ["You can always run from an old enemy."]
    step = start_fight(character("tideward", rules=CANON), "strike")
    assert why(step, {**FLEE, "skill": "tideward"}).says == ["This move never needs a roll."]
    blink = start_fight(character("x_wayfinder_windborne", rules=CANON), "strike")
    assert why(blink, {**FLEE, "skill": "x_wayfinder_windborne"}).says == ["This escape cannot fail."]
    gift = given(talented("warden"), "drowned_voices", "Drowned Voices")
    find = {
        "skill": "gift",
        "purpose": "find",
        "target": "the pool",
        "stat": "intellect",
        "challenge_tier": 2,
    }
    mine = why(gift, {**find, "difficulty": "hard"})
    assert (mine.mark, mine.sum, mine.says) == ("no roll", "No roll", ["Your Odd Gift never fails."])


def test_d188_a_risk_is_never_called_fair() -> None:
    assert [risk_band(n) for n in (34, 35, 50, 64, 65, 95)] == [
        "unlikely", "possible", "possible", "possible", "likely", "certain",
    ]  # fmt: skip


def test_d259_nar04_the_line_after_a_roll_shows_the_sum_and_the_plan_alone() -> None:
    rolled = {"stat": "agility", "outcome": "success", "chance": 62, "roll": 34, "modifier": 3, "needed": 13}
    line = check_notice({**rolled, "bonuses": [["Quick Hands", 10], ["Tam is wary", -5]]})
    assert line == "***Agility check: 14 + 3 = 17, needed 13: success***"
    planned = check_notice({**rolled, "plan": "the rope", "without_plan": "hard", "plan_steps": 4})
    assert planned == "***Agility check: 14 + 3 = 17, needed 13: success (Your plan: the rope +4)***"
    low = check_notice({**rolled, "modifier": -2, "outcome": "failure"})
    assert low == "***Agility check: 14 \u2212 2 = 12, needed 13: failure***"


# The marks a scene printed, for the page --------------------------------------------------------------------


def scene() -> tuple[Simulation, str]:
    sim = meet("friendly")
    climb = {**PLAIN, "stat": "agility"}
    actions = [Action(label="Wait"), Action(label="Climb", check=climb), Action(label="Ask Tam", check=ASK)]
    sim.emit("actions_suggested", {"actions": [a.model_dump() for a in actions]})
    text = "Ask <<ODDS 3>>, wait <<ODDS 1>>, climb <<ODDS 2>>, or ask again <<ODDS 3>>."
    prose, shown, _ = stamp_odds(text, sim.state, DATA)
    assert shown == [3, 1, 2, 3]  # The order they stand in, so each mark finds its own parts.
    sim.emit("odds_shown", {"actions": shown})
    return sim, prose


def test_d259_each_printed_mark_carries_its_own_parts() -> None:
    sim, prose = scene()
    rows = shown_odds(prose, sim.state, DATA)
    assert [(r["n"], r["label"]) for r in rows] == [(3, "Ask Tam"), (1, "Wait"), (2, "Climb"), (3, "Ask Tam")]
    assert rows[0] == rows[3] and "Tam is friendly" in dict(rows[0]["parts"])
    assert (rows[1]["parts"], rows[1]["text"]) == ([], "No roll needed")
    assert "Tam is friendly" not in dict(rows[2]["parts"])
    assert all(r["sum"] == r["mark"] for r in rows if r["parts"])
    assert all(f"({r['mark']})" in prose for r in rows)
    assert "hard" not in str(rows).lower() and "%" not in str(rows)


def test_d188_old_scenes_and_mismatched_marks_show_no_parts() -> None:
    sim, prose = scene()
    assert shown_odds("An engine-written turn with no marks.", sim.state, DATA) == []
    sim.state.odds_shown = []  # A save from before this rule.
    assert shown_odds(prose, sim.state, DATA) == []
    assert GameState().odds_shown == []


def test_d188_new_suggestions_clear_the_old_marks_and_replay_matches() -> None:
    sim, _ = scene()
    history = [*sim.history, *sim.events]  # type: ignore[attr-defined]
    assert replay(history) == sim.state and sim.state.odds_shown == [3, 1, 2, 3]
    sim.emit("actions_suggested", {"actions": []})
    assert sim.state.odds_shown == []


def test_d188_an_approach_closed_since_the_scene_says_so() -> None:
    sim, _ = scene()
    sim.state.npcs.clear()
    rows = shown_odds("(Presence +3), (Agility +4), (Presence +3)", sim.state, DATA)
    assert rows[0] == {
        "mark": "Presence +3", "label": "Ask Tam", "text": "No longer open to you",
        "sum": "", "parts": [], "says": [],
    }  # fmt: skip
    assert rows[1]["text"] != "No longer open to you"
