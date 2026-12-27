"""MF18.S10b (D-259): the player reads their own modifier. The d20 sum they see is the roll the engine makes,
the number shown is the number rolled with, and no chance or grade of difficulty stands before a roll."""

import json
import re
from collections.abc import Callable, Container, Iterator
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import preview
from pantheon.engine.checks import (
    MINUS,
    ODDS_BANDS,
    STEP,
    Approach,
    CheckRequest,
    Difficulty,
    Outcome,
    OvercomeClaim,
    OvercomeKind,
    adds,
    check_odds,
    face,
    outcome_for,
)
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_terms
from pantheon.narrator.notices import NOTICE
from pantheon.ui.cli import cards
from pantheon.ui.cli.phone import shown_odds
from pantheon.ui.novel import prose
from tests.engine.test_fight_tricks import call as trick_call
from tests.engine.test_fight_tricks import offer
from tests.engine.test_fight_tricks import ready as trick_ready
from tests.engine.test_odds_reasons import cast_case, fight_case, lead_case, woven_case
from tests.engine.test_rest_skills_regions import DATA, make
from tests.test_session import CLIMB, SUGGEST, Game, _screen, _start_a_fight, ready_for_trial
from tests.test_trial_d233 import due, sim_of
from tests.trial_scene import open_session, open_trial, step_check, tell

NEEDED = {"routine": 9, "hard": 13, "severe": 17, "heroic": 21}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


# 1. The sum -------------------------------------------------------------------------------------------------


def by_the_d20(die: int, modifier: int, needed: int) -> Outcome:
    """The rule as the player is told it, worked out with nothing of the engine's."""
    total = die + modifier
    if die == 20 or total >= needed + 6:
        return Outcome.TRIUMPH
    if total >= needed:
        return Outcome.SUCCESS
    return Outcome.SUCCESS_AT_COST if total >= needed - 2 else Outcome.FAILURE


@pytest.mark.parametrize("hard", list(Difficulty))
def test_eng04_the_d20_sum_and_the_engine_agree_on_every_roll(hard: Difficulty) -> None:
    seen = set()
    for actor in range(1, 6):
        for thing in range(max(0, actor - 2), actor + 4):
            overcome = OvercomeClaim(OvercomeKind.TERRAIN) if thing - actor >= 3 else None
            for bonus in range(-60, 121, 3):
                odds = check_odds(
                    CheckRequest(hard, 20 + 15 * actor, 0, actor, thing, Approach.FORCE, overcome, bonus)
                )
                assert odds.chance is not None and odds.modifier is not None and odds.needed is not None
                assert odds.needed == NEEDED[hard.value] + 4 * min(thing, actor + 2)
                assert abs(5 * (odds.modifier - 4 * actor) - bonus) <= 2  # Rounded once, on the total.
                if (row := (odds.chance, odds.modifier, odds.needed)) in seen:
                    continue
                seen.add(row)
                for roll in range(1, 101):
                    told = by_the_d20(face(roll), odds.modifier, odds.needed)
                    assert told is outcome_for(odds.chance, roll), (row, roll)
    assert len(seen) > 300


# 2. What is shown is what is rolled -------------------------------------------------------------------------


def plain_case() -> tuple[Simulation, dict[str, Any]]:
    return make(), {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "x"}


def trick_case() -> tuple[Simulation, dict[str, Any]]:
    sim = trick_ready()
    return sim, offer(sim, trick_call())


def trial_case() -> tuple[Simulation, dict[str, Any]]:
    sim = sim_of(due())
    open_trial(sim)
    return sim, step_check(sim)


CASES: list[tuple[str, Callable[[], tuple[Simulation, dict[str, Any]]]]] = [
    ("request_check", plain_case),
    ("cast", cast_case),
    ("fight_move", woven_case),
    ("fight_move", trick_case),
    ("fight_move", fight_case),
    ("request_check", trial_case),
    ("request_check", lead_case),
]


@pytest.mark.parametrize(("tool", "case"), CASES, ids=lambda c: getattr(c, "__name__", None))
def test_d259_the_modifier_shown_is_the_one_rolled_with(tool: str, case: Any) -> None:
    sim, check = case()
    shown = preview.modifier(sim.state, sim.rules.data, check)
    assert shown.total is not None and shown.total == sum(n for _, n in shown.parts)
    done = apply_tool(sim, tool, {**check, **({"confirmed": True} if check.get("weave") else {})})
    assert done.accepted, done.reason
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    assert rolled["modifier"] == shown.total
    assert rolled["outcome"] == by_the_d20(face(rolled["roll"]), rolled["modifier"], rolled["needed"]).value


# 3. Nothing gives the difficulty away -----------------------------------------------------------------------

_WORDS = "|".join(word for _, word in ODDS_BANDS)
GIVES_AWAY = re.compile(
    rf"\bin 100\b|\bodds\b|\bchances?\b|\b(?:{_WORDS}) \d+%|\bno chance\b|\bFor you:|\bAgainst you:|"
    r"\b(?:routine|hard|severe|heroic)\b|harder than|easier than|\bneeded \d",
    re.IGNORECASE,
)
PERCENT = re.compile(r"\d+\s?%(?! (?:of|HP|mana|less|more))")
# A card about a skill, an item or a word may say a real chance ("misses 1 time in 4", "20 % less damage").
CARDS = {"about", "words", "bag", "gear", "skills", "talents", "talent", "known", "choice_groups", "codex"}
# A bonus in hundredths, in words or in figures. "+20 defence" is HP kept, not a roll.
IN_HUNDREDTHS = re.compile(
    rf"\bchances? in 100\b|\b(?:more|fewer) chances?\b|"
    rf"(?<![\d(])[+{MINUS}-](?!1[0-2] attack)\d\d\b(?! to hit|%| (?:on )?defence| HP| mana| stamina)"
)
BEFORE = ("prose", "odds", "options", "known_weaves", "preview", "trial_row", "trial_now", "foes", "fight")


def every_text(value: Any, path: str = "", skip: Container[str] = ()) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, inner in value.items():
            if key not in skip:
                yield from every_text(inner, f"{path}.{key}", skip)
    elif isinstance(value, list | tuple):
        for n, inner in enumerate(value):
            yield from every_text(inner, f"{path}[{n}]", skip)


def texts(value: Any, path: str) -> Iterator[tuple[str, str]]:
    return every_text(value, path, CARDS)


def nothing_given_away(screen: dict[str, Any]) -> int:
    for where, text in every_text({k: v for k, v in screen.items() if k not in ("ledger", "chronicle")}):
        assert not IN_HUNDREDTHS.search(text), (where, text)
    read = [(where, text) for key in BEFORE for where, text in texts(screen.get(key), key)]
    for where, text in read:
        text = NOTICE.sub("", text)  # What was needed shows after a roll.
        found = GIVES_AWAY.search(text) or PERCENT.search(text)
        assert found is None, (where, found, text)
    return len(read)


def test_d259_no_screen_gives_a_chance_or_a_grade_before_a_roll(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    screen = _screen(game, tmp_path)
    assert nothing_given_away(screen) and screen["odds"][0]["sum"]
    game("begin", "I climb the slick wall")
    said = game("tool", "request_check", CLIMB)[1]
    screen = _screen(game, tmp_path)
    assert nothing_given_away(screen) and screen["preview"]["parts"]
    assert not GIVES_AWAY.search(said.split("Preview: ")[1].split("Step:")[0])
    assert game("go")[0] == 0
    line = game.narrate("She set her fingers to the stone.\n\n<<CHECK>>\n\nShe kept going.")
    assert line[0] == 0
    game("tool", "suggest_actions", SUGGEST)
    assert re.search(r"\*\*\*Agility check: \d+ \+ \d+ = \d+, needed \d+: ", game("commit")[1])


def test_d259_no_fight_screen_gives_one(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    screen = _screen(game, tmp_path)
    assert nothing_given_away(screen) and " +" in screen["options"][0]["odds"]
    assert not GIVES_AWAY.search(game("status")[1].split("Commands")[0])


def test_d259_no_trial_screen_gives_one(game: Game, tmp_path: Path) -> None:
    ready_for_trial(game)
    assert nothing_given_away(_screen(game, tmp_path))
    open_session(game, "vigor", "resolve")
    screen = _screen(game, tmp_path)
    assert nothing_given_away(screen) and len(screen["odds"]) == 2 and screen["trial_now"]["ways"]
    game("begin", "--option", "1")
    tell(game, "agility", "resolve", rolled=True)
    assert nothing_given_away(_screen(game, tmp_path))


# Cards and items (S10c) -------------------------------------------------------------------------------------

# What only the engine reads: canon's own rules in hundredths, which `class_cards` and `sheet_cards` say anew.
CANON_RULES = re.compile(r"^\.(?:classes|evolutions)\[\d+\]\.trait$|^\.crafts\.perks\.\w+\.text$")


def test_d259_no_text_in_the_data_gives_a_bonus_in_hundredths() -> None:
    read = [
        (where, text)
        for where, text in every_text(DATA.model_dump(mode="json"))
        if not CANON_RULES.match(where)
    ]
    assert len(read) > 5000
    assert [(where, text) for where, text in read if IN_HUNDREDTHS.search(text)] == []


def test_d259_every_items_bonus_is_a_whole_step() -> None:
    odd = [i.id for i in DATA.items if i.attack_bonus % STEP or i.check_bonus % STEP]
    assert odd == []


def test_d259_a_whole_step_on_an_item_kept_its_damage() -> None:
    damage = {i.id: i.damage for i in DATA.items if i.kind == "weapon"}
    was = {"keen_sword": 12, "fine_sword": 12, "fine_dagger": 7, "fine_hand_axe": 7, "fine_keen_sword": 14}
    assert {i: damage[i] for i in was} == was
    assert (damage["longsword"], damage["core_glass_sword"]) == (20, 40)


@pytest.mark.parametrize(("amount", "said"), [(5, "+1"), (10, "+2"), (7, "+1"), (8, "+2"), (0, "+0")])
def test_d259_a_bonus_reads_as_the_steps_it_adds(amount: int, said: str) -> None:
    assert adds(amount) == said
    assert adds(-amount) == (f"{MINUS}{said[1:]}" if amount else said)


def test_d259_parts_that_do_not_come_to_whole_steps_say_each_total() -> None:
    """Two of 7 are 14, which is 3 steps and not 2: the card says what the roll will get."""
    assert cards.adds_with(7, 3, "frenzy") == "+1 to hit with 1 frenzy, +3 with 2 and +4 with 3"
    assert cards.adds_with(3, 3, "water") == "+1 to hit with 1 or 2 water and +2 with 3"
    assert cards.adds_with(5, 1, "poison") == "+1 to hit with 1 poison"


# How the scene says it --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sign", "kept"),
    [
        ("The mortar was rotten", "The mortar was rotten"),
        ("“The mortar was rotten.”", "The mortar was rotten"),
        ("It looks hard to climb", ""),
        ("4 men stood there", ""),
        ("word " * 31, ""),
    ],
)
def test_d259_a_sign_with_a_number_or_a_grade_is_dropped_and_the_turn_goes_on(sign: str, kept: str) -> None:
    check = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "x", "sign": sign}
    sim = make()
    terms = check_terms(sim.state, DATA, check)
    assert terms.args is not None and getattr(terms.args, "sign", None) == kept
    assert apply_tool(sim, "request_check", check).accepted


def test_d259_a_hard_thing_the_scene_showed_rolls_at_once_and_one_it_did_not_shows_what_is_seen() -> None:
    state = make().state
    state.stats["agility"] = 60
    check = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "stakes": "a fall"}
    signed = {**check, "sign": "the stones were wet"}
    scene = "He looked up. The stones were wet, and one had gone."
    assert preview.ask_first(state, DATA, signed, "I climb", scene) is None
    card = preview.ask_first(state, DATA, signed, "I climb", "He looked up.")
    assert card is not None
    said = preview.preview_text(state, DATA, card)
    assert "the stones were wet" in said.lower() and not GIVES_AWAY.search(said)
    assert preview.ask_first(state, DATA, {**check, "difficulty": "routine"}, "I climb") is None


# 4. Old saves -----------------------------------------------------------------------------------------------


def test_d259_a_scene_from_before_keeps_its_marks_and_shows_the_modifier_behind_them() -> None:
    """An `odds_shown` event of 2026-12-26 holds the chance and no parts."""
    state: GameState = make().state
    check = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "stakes": "a fall"}
    apply_event(state, "actions_suggested", {"actions": [{"label": "Climb", "check": check}]})
    apply_event(state, "odds_shown", {"actions": [1], "seen": [[1, 38]]})
    scene = "The rope was wet. He could climb it (Agility possible 38%). Rain fell."
    [row] = shown_odds(scene, state, DATA)
    assert row["mark"] == "Agility possible 38%" and row["sum"].startswith("Agility ") and row["parts"]
    assert not GIVES_AWAY.search(json.dumps([row["sum"], row["parts"], row["text"]]))
    state.stats["agility"] = 10  # What an old scene showed is not compared: it said no modifier.
    assert preview.lower_than(state, DATA, check, "Climb") is None
    for mark in ("Agility possible 38%", "Agility likely", "Agility 38%", "Agility +3", f"Agility {MINUS}1"):
        assert prose(scene.replace("Agility possible 38%", mark)) == ["The rope was wet. Rain fell."]
