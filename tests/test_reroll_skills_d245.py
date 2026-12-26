"""D-245: a starting skill pick can be rerolled on its own, and everything else about the character stays."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.progression import start_pool
from tests.conftest import WORLD
from tests.test_session import Game
from tests.test_table_page import TABLE_PAGE, _create, _page_function, _screen

assert WORLD.data is not None
DATA = WORLD.data
AFFINITY = ("--ruleset", "affinity", "--second", "space")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _skills(screen: dict[str, Any]) -> dict[str, Any]:
    return dict(next(g for g in screen["choice_groups"] if g["kind"] == "skill"))


def test_eng_03_the_other_skills_come_in_threes_with_none_twice(game: Game, tmp_path: Path) -> None:
    group = _skills(_create(game, tmp_path, *AFFINITY))
    hands = [group["options"], *group["more"]]
    ids = [o["id"] for hand in hands for o in hand]
    assert len(ids) == len(set(ids)) and all(len(hand) == 3 for hand in hands[:-1])
    assert set(ids) == set(start_pool(game.state()[0], DATA))
    assert all(o["name"] and o["detail"] and ("about" in o or "blurb" in o) for h in hands for o in h)
    assert _skills(_screen(game, tmp_path))["more"] == group["more"]  # A redraw deals the same.


def test_d245_a_rerolled_skill_is_learned_and_nothing_else_changes(game: Game, tmp_path: Path) -> None:
    group = _skills(_create(game, tmp_path, *AFFINITY))
    before, wanted = game.state()[0], group["more"][-1][-1]["id"]
    assert wanted not in before.skill_offers[0]
    code, out = game("choose", "skill", wanted)
    assert code == 0, out
    after = game.state()[0]
    assert set(after.skills) - set(before.skills) == {wanted}
    assert after.skill_offers == before.skill_offers[1:]  # One pick for each affinity, as before.
    assert (after.affinity_values, after.stats) == (before.affinity_values, before.stats)
    assert after.talent_offers == before.talent_offers
    after_group = _skills(_screen(game, tmp_path))
    assert after_group["more"] and wanted not in str(after_group)


def test_d245_only_that_affinitys_starting_skills_can_be_taken(game: Game, tmp_path: Path) -> None:
    _create(game, tmp_path, *AFFINITY)
    state = game.state()[0]
    pool, second = start_pool(state, DATA), state.skill_offers[1][0]
    everyday = next(s for s in DATA.everyday_magic() if s not in pool)
    rarer = next(s.id for s in DATA.skills if s.affinity == "mind" and s.rarity != "common")
    for wrong in (second, everyday, rarer):
        assert game("choose", "skill", wrong)[0] == 1
    assert game.state()[0].skills == state.skills


def test_d245_later_offers_and_class_offers_are_not_rerolled(game: Game, tmp_path: Path) -> None:
    _create(game, tmp_path, *AFFINITY)
    state = game.state()[0]
    assert start_pool(state, DATA)
    assert start_pool(state.model_copy(update={"minutes": 5}), DATA) == []
    assert start_pool(state.model_copy(update={"rest_offers": [state.skill_offers[0]]}), DATA) == []


def test_d245_a_class_has_no_reroll(game: Game, tmp_path: Path) -> None:
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    assert "more" not in _skills(_screen(game, tmp_path))


def test_d245_the_page_turns_the_hands_itself() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "map((g) => handOf(s, g))" in page and "if (g.more) due.append(handRow(g));" in page
    assert "send(" not in _page_function(page, "handOf") + _page_function(page, "handRow")
