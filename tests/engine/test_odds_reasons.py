"""D-188 (MF2.S1): the reasons beside the odds. They are the parts of the sum the roll uses, in words; a tier
the player cannot see is never explained, and the narrator adds nothing. The owner chose the wording on the
form `questions-odds-1`."""

from typing import Any

import pytest

from pantheon.engine import magic
from pantheon.engine.checks import DIFFICULTY_VALUES, reason_words, risk_band
from pantheon.engine.preview import NOTHING_YET, Reasons, parts, reason_lines, reasons, stamp_odds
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


def why(sim: Simulation, check: dict[str, Any]) -> Reasons:
    return reasons(sim.state, sim.rules.data, check)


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
def test_d188_eng04_the_named_parts_add_up_to_the_chance(case: Any) -> None:
    """Nothing in the sum goes unnamed and nothing is named twice (GAME-02)."""
    sim, check = case()
    terms = check_terms(sim.state, sim.rules.data, check)
    assert terms.request is not None and terms.odds.chance is not None
    named = parts(sim.state, sim.rules.data, terms)
    assert named and all(label and amount for label, amount in named)
    assert DIFFICULTY_VALUES[terms.request.difficulty] + sum(n for _, n in named) == terms.odds.chance


def test_d188_a_reason_is_sized_in_words_and_only_the_three_biggest_show() -> None:
    found = [("a", 9), ("b", 10), ("c", 14), ("d", 15), ("e", 2), ("f", -3), ("g", -40), ("h", -2)]
    assert reason_words(found, helps=True) == "d (a lot), c, b"
    assert reason_words(found, helps=False) == "g (a lot), f (a little)"
    assert reason_words([("a", 9)], helps=True) == "a (a little)" and reason_words([], helps=True) == ""
    assert reason_words([("Thornhide", 10), ("Thornhide", 10)], helps=True) == "Thornhide (a lot)"


def test_d188_nothing_helping_says_nothing_yet_except_on_a_fight_move() -> None:
    sim = make()
    sim.state.stats["presence"] = 35  # Par at Tier 1: no edge either way.
    assert why(sim, PLAIN) == Reasons(NOTHING_YET, "")
    assert reason_lines(sim.state, DATA, PLAIN) == ["For you: nothing yet"]
    assert reason_lines(sim.state, DATA, PLAIN, bare=False) == []


def test_d188_nar02_an_unseen_tier_is_never_explained() -> None:
    sim = make()
    assert why(sim, {**PLAIN, "challenge_tier": 2}).against.startswith("harder than it looks (a lot)")
    assert why(sim, {**PLAIN, "challenge_tier": 0}).for_you == "easier than it looks (a lot)"
    for tier in range(6):
        shown = reason_lines(sim.state, DATA, {**PLAIN, "challenge_tier": tier})
        assert "tier" not in " ".join(shown).lower()


def test_d188_a_tier_the_player_can_see_is_named() -> None:
    sim, attack = fight_case()
    assert "above your tier (a lot)" in why(sim, attack).against
    trial = {**PLAIN, "challenge_tier": 3, "trial_hook": 1}
    assert "above your tier (a lot)" in why(make(), trial).against
    known = meet()
    who(known).tier = 2
    seen = {**ASK, "challenge_tier": 2}
    assert "above your tier (a lot)" in why(known, seen).against
    who(known).tier = 1  # The People list says Tier 1, so what makes this harder is not to be told.
    assert "harder than it looks (a lot)" in why(known, seen).against


def test_d188_a_plain_check_suggested_in_a_fight_keeps_its_tier_unseen() -> None:
    sim, _ = fight_case()
    assert "harder than it looks (a lot)" in why(sim, {**PLAIN, "challenge_tier": 2}).against


def test_d188_who_is_asked_and_a_low_stat_are_named() -> None:
    sim = meet("friendly")
    assert why(sim, ASK) == Reasons("Tam is friendly (a little)", "low Presence (a little)")
    who(sim).disposition = "hostile"
    assert why(sim, ASK) == Reasons(NOTHING_YET, "Tam is hostile, low Presence (a little)")


def test_d188_a_chilled_foe_is_a_reason() -> None:
    sim, attack = fight_case()
    assert "Chilled foe" in why(sim, attack).for_you
    assert ("Chilled foe", 10) in magic.bonuses(sim.state, DATA, None, "attack", "f1")


def test_d188_odds_the_tier_settles_say_so_and_no_more() -> None:
    sim = make()
    beyond = {**PLAIN, "challenge_tier": 4, "approach": "force"}
    assert why(sim, beyond) == Reasons("", "harder than it looks (a lot), too much to force")
    sim.state.level = 31  # Tier 4 against Tier 1.
    assert sim.state.tier == 4 and check_terms(sim.state, DATA, PLAIN).odds.chance is None
    assert parts(sim.state, DATA, check_terms(sim.state, DATA, PLAIN))[0][1] < 0  # A low stat, but no say.
    assert why(sim, PLAIN) == Reasons("easier than it looks (a lot)", "")


@pytest.mark.parametrize(("claim", "words"), [("terrain", "the ground"), ("oath", "your Oath")])
def test_d188_eng05_what_overcomes_the_gap_is_named(claim: str, words: str) -> None:
    sim, check = oath_case()
    if claim == "oath":
        sim.emit("oath_sworn", {"oath": "held_line", "god": "hurrow"})
    assert f"{words} (a lot)" in why(sim, {**check, "overcome": claim}).for_you


def test_d188_what_never_rolls_says_why() -> None:
    assert why(rematch(arrived()), FLEE) == Reasons("you can always run from an old enemy", "")
    step = start_fight(character("tideward", rules=CANON), "strike")
    assert why(step, {**FLEE, "skill": "tideward"}) == Reasons("this move never needs a roll", "")
    blink = start_fight(character("x_wayfinder_windborne", rules=CANON), "strike")
    assert why(blink, {**FLEE, "skill": "x_wayfinder_windborne"}).for_you == "this escape cannot fail"
    gift = given(talented("warden"), "drowned_voices", "Drowned Voices")
    find = {
        "skill": "gift",
        "purpose": "find",
        "target": "the pool",
        "stat": "intellect",
        "challenge_tier": 2,
    }
    assert why(gift, {**find, "difficulty": "hard"}) == Reasons("your Odd Gift never fails", "")


def test_d188_a_risk_is_never_called_fair() -> None:
    assert [risk_band(n) for n in (34, 35, 50, 64, 65, 95)] == [
        "unlikely", "possible", "possible", "possible", "likely", "certain",
    ]  # fmt: skip


def test_d188_nar04_the_line_after_a_roll_gives_the_reasons_in_words() -> None:
    rolled = {"stat": "agility", "outcome": "success", "chance": 62, "roll": 8}
    line = check_notice({**rolled, "bonuses": [["Quick Hands", 10], ["Tam is wary", -5], ["Rested", 20]]})
    helped = "for you: Rested (a lot), Quick Hands; against you: Tam is wary (a little)"
    assert line == f"***Agility check: fair 62%, success ({helped})***"
    assert [c for c in line if c.isdigit()] == ["6", "2"]  # The chance alone, never the roll (D-237).


# The odds a scene printed, for the page --------------------------------------------------------------------


def scene() -> tuple[Simulation, str]:
    sim = meet("friendly")
    climb = {**PLAIN, "stat": "agility"}
    actions = [Action(label="Wait"), Action(label="Climb", check=climb), Action(label="Ask Tam", check=ASK)]
    sim.emit("actions_suggested", {"actions": [a.model_dump() for a in actions]})
    text = "Ask <<ODDS 3>>, wait <<ODDS 1>>, climb <<ODDS 2>>, or ask again <<ODDS 3>>."
    prose, shown, _ = stamp_odds(text, sim.state, DATA)
    assert shown == [3, 1, 2, 3]  # The order they stand in, so each mark finds its own reasons.
    sim.emit("odds_shown", {"actions": shown})
    return sim, prose


def test_d188_each_printed_mark_carries_its_own_reasons() -> None:
    sim, prose = scene()
    rows = shown_odds(prose, sim.state, DATA)
    assert [(r["n"], r["label"]) for r in rows] == [(3, "Ask Tam"), (1, "Wait"), (2, "Climb"), (3, "Ask Tam")]
    assert rows[0]["for"] == rows[3]["for"] == "Tam is friendly (a little)"
    assert (rows[1]["for"], rows[1]["text"]) == ("", "No roll needed") and "Tam" not in rows[2]["for"]
    assert all(f"({r['mark']})" in prose for r in rows)
    assert rows[2]["text"].startswith("Agility check, hard: ")


def test_d188_old_scenes_and_mismatched_marks_show_no_reasons() -> None:
    sim, prose = scene()
    assert shown_odds("An engine-written turn with no odds.", sim.state, DATA) == []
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
    rows = shown_odds("(Presence fair), (Agility fair), (Presence fair)", sim.state, DATA)
    assert rows[0] == {
        "mark": "Presence fair", "label": "Ask Tam", "text": "No longer open to you",
        "for": "", "against": "",
    }  # fmt: skip
    assert rows[1]["text"] != "No longer open to you"
