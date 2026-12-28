"""One home for D-050 and D-259: the stop rule, the stat lock and the closing thought's modifiers."""

import pytest

from pantheon.engine.checks import signed
from pantheon.engine.preview import NOT_SEEN, ask_first, chance, lock, modifier, preview_text, stamp_odds
from pantheon.engine.state import Action, GameState
from pantheon.engine.tools import check_preview
from tests.conftest import WORLD
from tests.narrator.test_loop import sworn_state

assert WORLD.data is not None
DATA = WORLD.data
HARD = {"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"}


SCENE = "The top stones were small. The big ones had locked together under them. It was cold."
SIGN = "the big ones had locked together under them"


@pytest.mark.parametrize(
    ("check", "scene", "stops"),
    [
        ({**HARD, "sign": SIGN}, SCENE, False),  # The scene showed why it is hard.
        ({**HARD, "sign": "the wall leans out"}, SCENE, True),
        (HARD, SCENE, True),
        ({**HARD, "sign": SIGN}, "", True),
        ({**HARD, "difficulty": "routine"}, "", False),
        ({**HARD, "difficulty": "heroic", "sign": SIGN}, SCENE, False),  # A bad chance alone never stops it.
        ({**HARD, "sign": SIGN, "grave": True}, SCENE, True),
        ({**HARD, "sign": SIGN, "added": "a jump at the end"}, SCENE, True),
    ],
)
def test_nar08_a_typed_idea_stops_when_the_scene_has_not_shown_why(
    check: dict, scene: str, stops: bool
) -> None:
    state, _ = sworn_state()
    assert (chance_of(state, check) or 0) >= 4 * state.tier
    assert (ask_first(state, DATA, check, "I climb", scene) is not None) is stops


def chance_of(state: GameState, check: dict) -> int | None:
    return check_preview(state, DATA, check).modifier


def test_nar08_a_typed_idea_the_character_is_bad_at_stops_and_says_so() -> None:
    state, _ = sworn_state()
    weak = {**HARD, "difficulty": "routine"}
    state.stats["agility"] = 5
    assert (chance_of(state, weak) or 0) < 4 * state.tier
    card = ask_first(state, DATA, weak, "I climb")
    assert card is not None and "You are not good at this." in preview_text(state, DATA, card)


@pytest.mark.parametrize("more", [{"grave": True}, {"added": "a kind word"}])
def test_nar08_what_cannot_fail_never_stops_for_a_card(more: dict) -> None:
    state, _ = sworn_state()
    risky = {**HARD, "stakes": "her freedom", **more}
    sure = {**risky, "difficulty": "routine"}
    state.stats["agility"] = 60
    assert modifier(state, DATA, sure).mark == "no roll"
    assert ask_first(state, DATA, risky, "I climb") is not None
    assert ask_first(state, DATA, sure, "I climb") is None
    warned = ("If this fails", "needs one")
    assert any(w in preview_text(state, DATA, risky) for w in warned)
    assert not any(w in preview_text(state, DATA, sure, asks=False) for w in warned)


def test_nar08_a_stats_first_preview_fixes_its_difficulty_and_tier_for_the_turn() -> None:
    seen: dict[str, dict] = {}
    assert lock(seen, HARD) == HARD
    reworded = {**HARD, "difficulty": "routine", "challenge_tier": 2, "stakes": "a slip"}
    kept = lock(seen, reworded)
    assert kept == {**reworded, "difficulty": "hard", "challenge_tier": 0, "same_try": True}  # D-224.
    other = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0}
    assert lock(seen, other) == other and set(seen) == {"agility", "presence"}


def test_d036_the_modifier_comes_from_the_roll_and_the_card_gives_no_difficulty() -> None:
    state, _ = sworn_state()
    odds = check_preview(state, DATA, HARD)
    assert odds.modifier is not None
    assert chance(state, DATA, HARD) == signed(odds.modifier)
    assert modifier(state, DATA, HARD).sum == f"Agility {signed(odds.modifier)}"
    assert preview_text(state, DATA, HARD) == NOT_SEEN
    assert preview_text(state, DATA, {**HARD, "sign": "the wall leans out"}) == "The wall leans out."


def test_d050_stamp_odds_prints_each_marked_approach_and_removes_strays() -> None:
    state, _ = sworn_state()
    state.suggested = [Action(label="Ask"), Action(label="Climb", check=HARD)]
    text, shown, missing = stamp_odds("Ask <<ODDS 1>>, climb <<ODDS 2>>, or fly <<ODDS 5>>.", state, DATA)
    assert text == f"Ask (no roll), climb (Agility {chance(state, DATA, HARD)}), or fly."
    assert shown == [1, 2] and missing == [5]
