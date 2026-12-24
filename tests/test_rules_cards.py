"""The cards of rules text and the meanings of their words (D-211, docs/specs/ability-text.md)."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import INJURY_AMOUNT
from pantheon.engine.professions import finish_gather
from pantheon.engine.state import STATS, GameState
from pantheon.ui.cli import cards, glossary, sheet_cards
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import make
from tests.test_session import Game

assert WORLD.data is not None
DATA = WORLD.data
JOBS = (*DATA.professions.gathering, *DATA.professions.crafting, *DATA.professions.service)
# Words the writing standard bans, and shorthand. A skill's kind keeps its name (Strike, Ward, Guard).
BANNED = re.compile(
    r"\b(blows?|strikes?|struck|guards?|guarded|wards?|exchanges?|held|clean|lands?|triumphs?|checks?|"
    r"tide|foe's guard|felled|Downed|overspend\w*|backlash)\b|\+\d|\bmax HP\b"
)


def somebody(**more: Any) -> GameState:
    stats = dict(vigor=24, agility=22, intellect=33, resolve=27, presence=18)
    return GameState(**{"ruleset": "affinity", "level": 1, "stats": stats, "affinities": {"tide": 1}, **more})


def _unnamed(text: str) -> str:
    """Without the names of items, which keep their words: a ward charm."""
    for name in sorted((i.name.lower() for i in DATA.items), key=len, reverse=True):
        text = text.replace(name, "it").replace(name.capitalize(), "It")
    return text


def check_text(card: cards.Card, state: GameState) -> None:
    """The writing standard's parts a program can check."""
    text = cards.as_text(card)
    assert not (found := BANNED.search(_unnamed(text))), (found, text)
    assert "[[" not in text and "  - " not in text
    assert card["lead"].endswith(".") and all(line.endswith((".", "?")) for line in card["does"]), text
    ids = [m[1] for m in cards.LINK.finditer(repr(card))]
    assert len(ids) == len(set(ids)), "a word is a button once on a card"
    if "rolls" in card:
        names = " ".join(k for k, _ in card["rolls"]["rows"])
        assert all(name in names for name in cards.OUTCOME_NAMES.values()), names
    for word, says in glossary.meanings(state, DATA, [card]).items():
        said = cards.plain(" ".join(says["lines"]))
        assert not (found := BANNED.search(said)), (word, found, said)


def test_d211_every_profession_and_stat_has_a_card_in_plain_words() -> None:
    state = somebody()
    for job in JOBS:
        check_text(sheet_cards.profession_card(state, DATA, job), state)
    for card in sheet_cards.stat_cards(state, DATA).values():
        check_text(card, state)


def test_d211_every_word_has_a_meaning_and_so_do_the_words_in_it() -> None:
    """Also the conditions no card uses yet: the later slices mark them."""
    state = somebody()
    every = {"lead": "", "does": [f"[[{word}|{word}]]" for word in glossary.words(DATA)]}
    found = glossary.meanings(state, DATA, [every])
    assert set(found) == set(glossary.words(DATA)) >= {c.id for c in DATA.conditions}
    assert all(says["title"] and says["lines"] for says in found.values())
    assert f"up to {INJURY_AMOUNT} " in found["injury"]["lines"][0]
    with pytest.raises(KeyError):
        glossary.meanings(state, DATA, [{"lead": "", "does": ["[[no_such_word|this]]"]}])


def test_d211_a_card_marks_a_word_once_and_shares_the_rows_of_equal_results() -> None:
    rolls = {"triumph": "All", "success": "All", "success_at_cost": "Some", "failure": "None"}
    card = cards.card("A [[hits|hit]].", ["Two [[hits|hits]], 5 %.", "[[hits|Hits]]"], ("Then:", rolls))
    assert card["lead"] == "A hit." and card["does"] == ["Two [[hits|hits]], 5\u00a0%.", "Hits"]
    rows = [["Triumph or Success", "All"], ["Success at a cost", "Some"], ["Failure", "None"]]
    assert card["rolls"]["rows"] == rows
    with pytest.raises(ValueError):
        cards.card("A.", [], ("Then:", {"success": "All"}))


def test_d211_the_screens_cards_are_found_at_any_depth_and_nothing_else_is() -> None:
    card = cards.card("A.", ["One [[turn|turn]]."])
    screen = {"prose": ["[[x|y]]"], "groups": [{"options": [{"about": card}, {"about": "a line"}]}]}
    assert cards.shown_in(screen) == [card]


def test_d211_the_page_draws_cards_with_words_that_open(tmp_path: Path, capsys: Any) -> None:
    """The feed gives every card the meanings of its words, and the page draws both."""
    game, page = Game(tmp_path, capsys), tmp_path / "screen.json"
    game.create()
    assert game("screen", str(page))[0] == 0
    shown = json.loads(page.read_text(encoding="utf-8"))
    options = next(g for g in shown["choice_groups"] if g["kind"] == "profession")["options"]
    assert [o["id"] for o in options] == list(JOBS) and all(o["about"]["lead"] for o in options)
    assert set(shown["words"]) >= set(cards.marked(cards.shown_in(shown))) != set()
    assert set(shown["stat_cards"]) == set(STATS)
    table = Path(__file__).resolve().parents[1] / "docs" / "play" / "pantheon-table.html"
    html = table.read_text(encoding="utf-8")
    for part in (
        '<dialog id="word" aria-labelledby="wordTitle">',
        'const b = el("button", "kw", m[2]); b.type = "button";',
        "e.preventDefault(); e.stopPropagation(); openWord(m[1], b);",
        "wordBox.showModal();",
        "if (back) back.focus({ preventScroll: true });",
        'el("button", "choose", many ? "Add a point" : on ? "Chosen ✓" : "Choose")',
        ".due.locked .pick:not(.on)",
        'querySelectorAll("button:not(.kw)")',
    ):
        assert part in html, part


def test_d211_a_gathering_card_says_what_the_engine_finds() -> None:
    for job in DATA.professions.gathering:
        rows = sheet_cards.profession_card(somebody(), DATA, job)["rolls"]["rows"]
        told = {name: 0 if text == "None" else int(text) for k, text in rows for name in k.split(" or ")}
        for outcome in Outcome:
            sim = make(profession=job)
            gathering = DATA.crafts.gathering_of(job)
            assert gathering is not None
            found = finish_gather(sim, gathering, outcome, "a test")["found"]
            assert len(found) == told[cards.OUTCOME_NAMES[outcome.value]], (job, outcome)


def test_d211_a_stat_card_adds_up_to_the_characters_own_pools() -> None:
    state = somebody(level=3)
    for stat, most in (
        ("vigor", state.max_hp),
        ("agility", state.max_stamina),
        ("intellect", state.max_mana),
    ):
        text = cards.as_text(sheet_cards.stat_card(state, DATA, stat))
        found = re.search(r"gives you (\d+) of your (\d+)\. The other (\d+) come", text)
        assert found is not None and int(found[2]) == most == int(found[1]) + int(found[3])
    assert set(sheet_cards.stat_cards(state, DATA)) == set(STATS)
