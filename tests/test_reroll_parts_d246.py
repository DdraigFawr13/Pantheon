"""D-246: a new character's affinities and Talents are rerolled apart, and each leaves the other alone."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import rerolls, talent_draw
from pantheon.engine.unique import parts
from pantheon.ui.cli import start_picks
from tests.conftest import WORLD
from tests.test_remake_d244 import FATED
from tests.test_session import Game
from tests.test_table_page import TABLE_PAGE, _create, _page_function, _screen

assert WORLD.data is not None
DATA = WORLD.data


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _hand(screen: dict[str, Any], roll: int, hand: int) -> list[str]:
    """The Talents the page has in view beside affinity roll `roll`, 0 being the character's own."""
    if not roll:
        return list(screen["talent_hands"]["hands"][hand])
    talents = start_picks.unpacked(screen["starts"])["talents"]  # Each roll has its own (D-261).
    return [talents["cards"][key]["id"] for key in talents["rows"][roll - 1][hand]]


def test_eng_03_a_rerolled_talent_is_taken_and_nothing_else_changes(game: Game, tmp_path: Path) -> None:
    first, before = _create(game, tmp_path, *FATED), game.state()[0]
    hands = first["talent_hands"]["hands"]
    assert hands[0] == before.talent_offers and len(hands) == 21
    number, wanted = next((i, t) for i, h in enumerate(hands) for t in h if t not in hands[0])
    # Picks made first, in whatever order the page sends them, change none of the hands.
    assert game("choose", "profession", "miner")[0] == 0
    assert game("choose", "skill", before.skill_offers[0][0])[0] == 0
    assert _screen(game, tmp_path)["talent_hands"]["hands"] == hands
    code, out = game("choose", "talent", wanted)
    assert code == 0, out
    after = game.state()[0]
    assert after.talent_ids == [wanted]
    assert (after.affinity_values, after.stats) == (before.affinity_values, before.stats)
    assert after.skill_offers == before.skill_offers[1:]
    assert _screen(game, tmp_path)["talent_hands"]["hands"] == [hands[number]]  # What it was chosen from.


def test_d246_only_a_talent_of_a_hand_can_be_taken(game: Game, tmp_path: Path) -> None:
    screen, state = _create(game, tmp_path, *FATED), game.state()[0]
    assert DATA.talents is not None
    other = next(t.id for t in DATA.talents.talents if t.id not in screen["talent_hands"]["cards"])
    assert game("choose", "talent", other)[0] == 1
    assert game.state()[0].talent_offers == state.talent_offers


def test_d261_a_hand_is_dealt_by_the_rules_of_the_first_offer(game: Game, tmp_path: Path) -> None:
    for extra in (FATED, ("--fresh", "--ruleset", "affinity", "--second", "space")):
        hands = _create(game, tmp_path, *extra)["talent_hands"]["hands"]
        state = game.state()[0]
        legends = {t.id for t in talent_draw.legends(state, DATA)}
        skills = talent_draw.in_reach(state, DATA)
        for hand in hands:
            assert len(set(hand)) == 3 and all(t.startswith("unique_") for t in hand[:2])
            assert hand[2] in legends or hand[2].startswith("unique_")
            made = [t.split("_")[1:3] for t in hand if t.startswith("unique_")]
            assert all(parts.suits(DATA, part, skills) for pair in made for part in pair)


def test_eng_03_each_roll_of_the_affinities_has_talents_of_its_own(game: Game, tmp_path: Path) -> None:
    """D-261: what the page shows beside a roll is what the character it makes is offered."""
    first, before = _create(game, tmp_path, *FATED), game.state()[0]
    assert first["talent_hands"]["per_roll"] and not any(r["hands"] or r["cards"] for r in first["rerolls"])
    seen = []
    for roll, hand in ((1, 0), (4, 3), (20, 2)):
        shown = _hand(first, roll, hand)
        code, out = game("remake", str(roll), first["timeline"], "--talents", str(hand))
        assert code == 0, out
        after, screen = game.state()[0], _screen(game, tmp_path)
        assert after.talent_offers == shown and after.stats == before.stats
        assert screen["rolled"]["affinities"] == first["rerolls"][roll - 1]["affinities"]
        assert shown == screen["talent_hands"]["hands"][0]  # Rerolling goes on from the hand taken.
        seen.append(tuple(shown))
        first = _create(game, tmp_path, "--fresh", *FATED)  # The same seed: the same character again.
    assert len({*seen, tuple(before.talent_offers)}) == 4


def test_d261_a_page_with_no_room_brings_fewer_talents_for_each_roll(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = _create(game, tmp_path, *FATED)
    size, talents = len(start_picks.page_text(whole)), start_picks.unpacked(whole["starts"])["talents"]
    assert {len(hands) for hands in talents["rows"]} == {21}
    monkeypatch.setattr(start_picks, "PAGE_BYTES", size - 10)
    less = _screen(game, tmp_path)
    fewer = start_picks.unpacked(less["starts"])["talents"]
    assert [hands[: len(fewer["rows"][0])] for hands in talents["rows"]] == fewer["rows"]
    assert {len(hands) for hands in fewer["rows"]} == {11} and len(start_picks.page_text(less)) < size


@pytest.mark.usefixtures("before_unique")
def test_d246_a_talent_gives_way_only_where_it_would_do_nothing(game: Game, tmp_path: Path) -> None:
    """For a character whose first offer was drawn before the unique ones."""
    _create(game, tmp_path, *FATED)
    state = game.state()[0]
    fits = talent_draw.workable(state, DATA)
    assert DATA.talents is not None
    misfit = next(t.id for t in DATA.talents.talents if t.id not in fits)
    kept = next(t for t in sorted(fits) if t not in state.talent_offers)
    [now] = rerolls.keep_talents(state, DATA, [[kept, misfit]])
    assert now[0] == kept and now[1] in state.talent_offers


def test_d261_an_offer_from_before_the_unique_ones_stays_as_it_was_dealt(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new character left unpicked over the change: their three and every reroll they were shown."""
    assert DATA.unique_talents is not None
    monkeypatch.setitem(DATA.unique_talents.__dict__, "dealt", False)
    was = _create(game, tmp_path, *FATED)
    monkeypatch.setitem(DATA.unique_talents.__dict__, "dealt", True)
    now = _screen(game, tmp_path)
    assert now["talent_hands"]["hands"] == was["talent_hands"]["hands"]
    assert not any(t.startswith("unique_") for hand in now["talent_hands"]["hands"] for t in hand)
    assert all(t.startswith("unique_") for t in _hand(now, 3, 0)[:2])  # A new roll is a new character.


def test_d246_a_wrong_hand_changes_nothing(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    for wrong in ("-1", "21"):
        assert game("remake", "1", first["timeline"], f"--talents={wrong}")[0] == 1
    assert _screen(game, tmp_path)["timeline"] == first["timeline"]


def test_d246_no_talent_rerolls_once_the_opening_begins(game: Game, tmp_path: Path) -> None:
    _create(game, tmp_path)
    game.choose_start()
    assert game("begin")[0] == 0
    assert _screen(game, tmp_path)["talent_hands"] == {
        **{"hands": [], "cards": {}},
        "per_roll": False,
    }


def test_d246_the_page_turns_talents_itself_and_sends_the_ones_in_view() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "send(" not in _page_function(page, "talentsAt") + _page_function(page, "handRow")
    assert "talentsAt(s, rollAt.n)" in _page_function(page, "handOf")
