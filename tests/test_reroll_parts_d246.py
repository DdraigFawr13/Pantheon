"""D-246: a new character's affinities and Talents are rerolled apart, and each leaves the other alone."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import rerolls, talent_draw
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
    kept = screen["rerolls"][roll - 1]["hands"] if roll else {}
    return list(kept.get(str(hand), screen["talent_hands"]["hands"][hand]))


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


def test_d246_a_hand_is_drawn_by_the_rules_of_the_first_offer(game: Game, tmp_path: Path) -> None:
    for extra in (FATED, ("--fresh", "--ruleset", "affinity", "--second", "space")):
        hands = _create(game, tmp_path, *extra)["talent_hands"]["hands"]
        fits = talent_draw.workable(game.state()[0], DATA)
        assert all(len(set(h)) == 3 and set(h) <= fits for h in hands)
        if game.state()[0].fated:
            assert all(talent_draw.rare_count(DATA, h) for h in hands)


def test_eng_03_new_affinities_keep_the_talents_in_view(game: Game, tmp_path: Path) -> None:
    first, before = _create(game, tmp_path, *FATED), game.state()[0]
    rows = first["rerolls"]
    clean = next((r, h) for r in range(1, 21) for h in range(1, 21) if str(h) not in rows[r - 1]["hands"])
    mixed = next((r, int(h)) for r in range(1, 21) for h in rows[r - 1]["hands"])
    for roll, hand in (clean, mixed):
        shown = _hand(first, roll, hand)
        code, out = game("remake", str(roll), first["timeline"], "--talents", str(hand))
        assert code == 0, out
        after = game.state()[0]
        assert after.talent_offers == shown
        assert set(shown) <= talent_draw.workable(after, DATA)  # Each does something for it.
        assert after.stats == before.stats
        assert _screen(game, tmp_path)["rolled"]["affinities"] == rows[roll - 1]["affinities"]
        first = _create(game, tmp_path, "--fresh", *FATED)  # The same seed: the same character again.
        rows = first["rerolls"]
    assert _hand(first, *clean) == first["talent_hands"]["hands"][clean[1]]


def test_d246_a_talent_gives_way_only_where_it_would_do_nothing(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    hands = first["talent_hands"]["hands"]
    for row in first["rerolls"]:
        cards = first["talent_hands"]["cards"] | row["cards"]
        for number, now in row["hands"].items():
            was = hands[int(number)]
            assert len(set(now)) == 3 and set(now) <= set(cards)
            assert [a for a, b in zip(was, now, strict=True) if a == b] == [t for t in was if t in now]
            assert talent_draw.rare_count(DATA, now)  # A fated offer still holds a Rare one.
    state = game.state()[0]
    fits = talent_draw.workable(state, DATA)
    assert DATA.talents is not None
    misfit = next(t.id for t in DATA.talents.talents if t.id not in fits)
    kept = next(t for t in sorted(fits) if t not in state.talent_offers)
    [now] = rerolls.keep_talents(state, DATA, [[kept, misfit]])
    assert now[0] == kept and now[1] in state.talent_offers


def test_d246_a_wrong_hand_changes_nothing(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    for wrong in ("-1", "21"):
        assert game("remake", "1", first["timeline"], f"--talents={wrong}")[0] == 1
    assert _screen(game, tmp_path)["timeline"] == first["timeline"]


def test_d246_no_talent_rerolls_once_the_opening_begins(game: Game, tmp_path: Path) -> None:
    _create(game, tmp_path)
    game.choose_start()
    assert game("begin")[0] == 0
    assert _screen(game, tmp_path)["talent_hands"] == {"hands": [], "cards": {}}


def test_d246_the_page_turns_talents_itself_and_sends_the_ones_in_view() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "send(" not in _page_function(page, "talentsAt") + _page_function(page, "handRow")
    assert "talentsAt(s, rollAt.n)" in _page_function(page, "handOf")
