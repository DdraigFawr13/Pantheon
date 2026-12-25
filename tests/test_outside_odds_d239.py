"""MF12.S6 (D-239, docs/specs/outside-odds.md): a high stat counts for more outside fights, and nobody fails a
basic task."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine.checks import (
    DIFFICULTY_VALUES,
    Approach,
    CheckRequest,
    Difficulty,
    Outcome,
    base_chance,
    check_odds,
    outside_edge,
    par,
    resolve_check,
    second_adds,
    stat_edge,
)
from pantheon.engine.preview import parts, reasons
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import RequestCheck, _basic, apply_tool, check_terms, roll_check, work_check
from pantheon.narrator import loop
from pantheon.ui.cli import app, cards, sheet_cards, tier_cards
from tests.engine.test_checks import FixedRolls
from tests.engine.test_magic import character
from tests.engine.test_rest_skills_regions import DATA, call, make
from tests.test_eval_play import ROOT
from tests.test_trial_d233 import due, sim_of
from tests.trial_scene import open_trial

HARD = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1, "stakes": "the gate"}
EASY = {"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "the bucket"}


def strong(vigor: int = 67, **stats: int) -> Simulation:
    sim = make()
    sim.state.stats.update(vigor=vigor, **stats)
    return sim


# J1 and J6: the edge ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stat", "edge"), [(18, -4), (34, -1), (35, 0), (36, 0), (37, 1), (67, 16), (94, 29), (95, 30), (200, 33)]
)
def test_eng04_outside_a_fight_every_two_points_above_par_count(stat: int, edge: int) -> None:
    assert outside_edge(stat, 1) == edge


def test_eng04_the_outside_edge_is_never_less_than_a_fights() -> None:
    assert all(outside_edge(s, t) >= stat_edge(s, t) for s in range(300) for t in range(9))


@pytest.mark.parametrize("tier", range(2, 8))
def test_eng04_a_new_tier_still_makes_the_same_thing_easier(tier: int) -> None:
    def chance(stat: int, own: int) -> int:
        return base_chance(Difficulty.HARD, stat, 0, own, own - (tier - 1), outside=True)

    assert min(chance(s, tier) - chance(s, tier - 1) for s in range(300)) >= 12


# J2 and J3: what counts it, and the reasons beside it -------------------------------------------------------


def of_stat(sim: Simulation, check: dict[str, Any]) -> int:
    """What the stat adds, read from the reasons, which must sum to the chance."""
    terms = check_terms(sim.state, sim.rules.data, check)
    assert terms.request is not None
    named = parts(sim.state, sim.rules.data, terms)
    assert DIFFICULTY_VALUES[terms.request.difficulty] + sum(n for _, n in named) == terms.odds.chance
    return dict(named).get(f"high {check['stat'].capitalize()}", 0)


def test_eng04_a_plain_check_shows_and_rolls_the_new_number() -> None:
    sim = strong()
    assert of_stat(sim, HARD) == 16
    assert check_terms(sim.state, DATA, HARD).odds.shown == 56
    call(sim, "request_check", **HARD)
    assert sim.events[-1][1]["chance"] == 56


def test_eng04_a_smiths_ordinary_task_at_level_10_is_about_76() -> None:
    """The acceptance number: Vigor 67 is the smith's own at Level 10."""
    assert check_terms(strong().state, DATA, {**HARD, "difficulty": "routine"}).odds.shown == 76


def test_eng04_a_fight_move_keeps_its_number_and_a_plain_approach_seen_mid_fight_does_not() -> None:
    sim = strong()
    call(sim, "start_fight", foes=[{"name": "Wolf", "tier": 1, "threat": "standard", "creature": "wolf"}],
         reason="x")  # fmt: skip
    move = {"move": "attack", "stat": "vigor", "target": "f1"}
    assert of_stat(sim, move) == 6 and of_stat(sim, HARD) == 16
    shown = check_terms(sim.state, DATA, move).odds.chance
    call(sim, "fight_move", **move)
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    assert rolled["chance"] == shown


def test_eng04_trials_keep_their_numbers() -> None:
    sim = strong()
    assert of_stat(sim, {**HARD, "challenge_tier": 2, "trial_hook": 1}) == 6
    ready = sim_of(due())
    open_trial(ready)
    ready.state.stats["vigor"] = 67
    step = {**HARD, "difficulty": "routine", "challenge_tier": 2, "trial": True}
    assert of_stat(ready, step) == 6


def test_eng04_a_cast_and_a_craft_count_it_too() -> None:
    skill = next(s.id for s in DATA.skills if s.form == "bolt" and s.pool == "mana")
    sim = character(skill)
    stat = "presence"
    sim.state.stats[stat] = 67
    asked = {"skill": skill, "purpose": "open", "target": "the gate", "stat": stat, "challenge_tier": 1}
    assert of_stat(sim, asked) == 16
    smith = strong()
    smith.state.profession, smith.state.profession_level = "smith", 1
    trade = DATA.crafts.trades["smith"]
    smith.state.stats[trade.stat] = 67
    work_check(smith, trade, "routine", 1, "work", "craft")
    event = next(p for t, p in smith.events if t == "check_resolved")
    assert event["chance"] == 60 + 16 + sum(n for _, n in event.get("bonuses", []))


# J9: basic tasks --------------------------------------------------------------------------------------------


def plain(sim: Simulation, **more: Any) -> dict[str, Any]:
    call(sim, "request_check", **{**EASY, **more})
    return next(p for t, p in reversed(sim.events) if t == "check_resolved")


@pytest.mark.parametrize("why", ["stat", "skill", "category", "speciality"])
def test_eng05_a_basic_task_never_rolls_for_someone_good_at_it(why: str) -> None:
    sim = strong(agility=40 if why == "stat" else 22)
    more: dict[str, Any] = {}
    if why == "skill":
        sim.state.skills["athletics"] = 1
        more = {"skill": "athletics"}
    elif why == "category":  # Trained in it, though the call only names what kind of check it is.
        sim.state.skills["athletics"] = 1
        more = {"category": "athletics"}
    elif why == "speciality":
        row = DATA.specialities[0]
        sim.state.specialities[row.id] = 1
        more = {"category": row.category, "speciality": row.id}
    check = {**EASY, **more}
    assert check_terms(sim.state, DATA, check).odds.words == "certain"
    assert reasons(sim.state, DATA, check).for_you == "easier than it looks (a lot)"
    dice = sim.rng.state()
    event = plain(sim, **more)
    assert event["automatic"] and event["roll"] is None and event["outcome"] == "success"
    assert sim.rng.state() == dice


def test_eng05_someone_not_good_at_it_pays_at_worst() -> None:
    sim = strong(agility=22)
    sim.rng = FixedRolls(99)
    event = plain(sim)
    assert event["chance"] == 77 and event["roll"] == 99
    assert event["outcome"] == "success_at_cost" and event["complication"]


@pytest.mark.parametrize("change", [{"difficulty": "hard"}, {"challenge_tier": 1}])
def test_eng05_a_harder_or_an_equal_thing_can_still_fail(change: dict[str, Any]) -> None:
    sim = strong(agility=40)
    sim.rng = FixedRolls(99)
    assert plain(sim, **change)["outcome"] == "failure"


SETS_ITS_OWN = [
    {"trial": True}, {"trial_hook": 1}, {"job": "x"}, {"vow": 1}, {"grudge": 1}, {"study": "wolf"},
    {"asks": "Tam"}, {"find_companion": True},
]  # fmt: skip


@pytest.mark.parametrize("extra", SETS_ITS_OWN, ids=lambda e: next(iter(e)))
def test_eng05_what_pays_or_sets_its_own_terms_rolls_as_before(extra: dict[str, Any]) -> None:
    sim = strong(agility=40)
    assert _basic(sim.state, DATA, RequestCheck.model_validate(EASY), rolls=False) == (True, False)
    assert _basic(sim.state, DATA, RequestCheck.model_validate({**EASY, **extra}), rolls=False) == (
        False,
        False,
    )


def test_eng05_a_basic_cast_or_craft_still_rolls_and_costs_something_at_worst() -> None:
    """How well it goes decides what they give, so they keep their dice, and nobody fails them outright."""
    sim = strong(agility=40)
    sim.rng = FixedRolls(99)
    args = RequestCheck.model_validate(EASY)
    assert roll_check(sim, args, rolls=True)["outcome"] == "success_at_cost"
    sim.rng = FixedRolls(99)
    assert roll_check(sim, args, "endure")["outcome"] == "success_at_cost"


def test_eng05_a_basic_piece_of_work_is_rolled_by_someone_good_at_it_too() -> None:
    """Through the road crafts take: a sure success would skip the triumph a good roll can give."""
    smith = strong(vigor=35)
    smith.state.profession, smith.state.profession_level = "smith", 1
    smith.rng = FixedRolls(99)
    outcome, _ = work_check(smith, DATA.crafts.trades["smith"], "routine", 0, "work", "craft")
    event = next(p for t, p in smith.events if t == "check_resolved")
    assert event["roll"] == 99 and outcome is Outcome.SUCCESS_AT_COST


def test_eng05_in_a_fight_an_easy_foe_can_still_be_missed() -> None:
    sim = strong(agility=40)
    sim.rng = FixedRolls(99)
    assert roll_check(sim, RequestCheck.model_validate(EASY), "flee", in_fight=True)["outcome"] == "failure"


def test_eng05_a_second_roll_after_a_failure_adds_nothing_where_nothing_fails() -> None:
    request = CheckRequest(Difficulty.ROUTINE, 22, 0, 1, 0, Approach.OTHER, outside=True, no_failure=True)
    assert resolve_check(FixedRolls(99), request).outcome is Outcome.SUCCESS_AT_COST
    assert second_adds(request, 60, twice=False) == 0 and second_adds(request, 60, twice=True) > 0
    assert second_adds(CheckRequest(Difficulty.ROUTINE, 22, 0, 1, 0, Approach.OTHER), 60, twice=False) > 0


def test_eng05_a_night_at_home_is_not_spent_on_what_never_rolls() -> None:
    sim = strong(agility=40)
    sim.state.rested = True
    plain(sim)
    assert sim.state.rested
    plain(sim, challenge_tier=1)
    assert not sim.state.rested


def test_eng05_an_old_request_is_unchanged() -> None:
    odds = check_odds(CheckRequest(Difficulty.ROUTINE, 67, 0, 1, 0, Approach.OTHER))
    assert odds.chance == 60 + 6 + 20


# J4: what the player reads ----------------------------------------------------------------------------------


def said(vigor: int) -> str:
    sim = strong(vigor)
    return cards.as_text(sheet_cards.stat_card(sim.state, DATA, "vigor"))


@pytest.mark.parametrize(
    ("vigor", "words"),
    [
        (67, "Outside fights your 67 Vigor adds 16 chances in 100 to those rolls. Every 2 more points add 1"),
        (37, "Outside fights your 37 Vigor adds 1 chance in 100 to those rolls. Every 2 more points add 1"),
        (36, "Outside fights your 36 Vigor adds nothing to those rolls yet. Every 2 points above 35 add 1"),
        (95, "adds 30 chances in 100 to those rolls. That is the most a stat can add."),
        (
            18,
            "Outside fights your 18 Vigor takes 4 chances in 100 off those rolls. Every 5 more points",
        ),
        (34, "Outside fights your 34 Vigor takes 1 chance in 100 off those rolls."),
    ],
)
def test_d239_the_stat_card_says_what_the_stat_adds(vigor: int, words: str) -> None:
    text = said(vigor)
    assert words in text and "In fights and Trials, every 5 points give 1 chance in 100." in text


def test_d239_the_new_character_form_gives_the_rule() -> None:
    lines = " ".join(sheet_cards.setup_meanings(DATA)["vigor"]["lines"])
    assert "Outside fights, every 2 points above 35 add 1 chance in 100" in lines
    assert "In fights and Trials, every 5 points give 1 chance in 100" in lines and par(1) == 35


def test_d239_what_a_tier_changes_has_a_number_for_each() -> None:
    line = tier_cards.changes(strong().state, DATA, 2)[0]
    assert "17 more chances in 100" in line and "in fights" in line
    assert "Outside fights, your Vigor rolls get 12 more." in line


def test_d239_the_roll_command_counts_it_when_asked(capsys: pytest.CaptureFixture[str]) -> None:
    app.main(["roll", "--stat", "67"])
    assert "66%" in capsys.readouterr().out
    app.main(["roll", "--stat", "67", "--outside"])
    assert "76%" in capsys.readouterr().out


# J5: the narrator's texts -----------------------------------------------------------------------------------

TEXTS = {
    "referee step": loop.REFEREE_PROMPT,
    "prompt": (ROOT / "prompts" / "narrator.md").read_text(encoding="utf-8"),
    "play skill": (ROOT / ".claude" / "skills" / "play" / "SKILL.md").read_text(encoding="utf-8"),
}


@pytest.mark.parametrize("text", TEXTS.values(), ids=TEXTS.keys())
def test_d239_the_narrator_is_told_what_is_basic_and_how_hard_a_thing_is(text: str) -> None:
    assert "do not depend on the character's level or stats" in text
    assert "the same door is as hard at Level 9 as at Level 2" in text
    assert "A basic task never rolls" in text
    assert "An ordinary lock, gate or climb is Tier 1 anywhere" in text


def test_d239_the_scribe_step_marks_no_basic_task_for_a_roll() -> None:
    for text in (loop.SCRIBE_PROMPT, loop.SUGGEST_PROMPT):
        assert "talking, asking, looking and basic tasks have none" in text


def test_d239_apply_tool_is_the_same_road() -> None:
    sim = strong(agility=40)
    assert apply_tool(sim, "request_check", EASY).accepted
