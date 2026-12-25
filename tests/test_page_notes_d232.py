"""D-232, MF10.S3: a narrator's note unlocks the page, and three small texts from the fighter's playtest."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.branches import added_condition, branch_of
from pantheon.engine.magic import size_of
from pantheon.engine.state import GameState, Shard, xp_to_next
from pantheon.engine.traits import skill_data
from pantheon.storage.db import Database, EventRecord
from pantheon.ui.cli import branch_cards, cards, shard_cards, skill_cards, tier_cards
from pantheon.world.schemas import Branch
from tests.engine.test_rest_skills_regions import DATA
from tests.test_rules_cards import check_text, somebody
from tests.test_session import Game, _screen, ready_for_trial
from tests.test_table_page import TABLE_PAGE, _page_function


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


# The note ---------------------------------------------------------------------------------------------------


def _feed(game: Game) -> dict[str, Any]:
    """What the steps themselves wrote for the page."""
    return json.loads((game.db.parent / "screen.json").read_text(encoding="utf-8"))


def test_d232_a_note_changes_the_version_each_time_and_the_next_step_ends_it(game: Game) -> None:
    """The page sat on "Sent" for 10 minutes: a note alone left the screen's version as it was."""
    game.started()
    assert game("start")[0] == 0
    before = _feed(game)
    versions = {before["version"]}
    for _ in range(2):  # The same words twice must unlock it twice.
        code, out = game("note", "Which door: the left or the right?")
        assert code == 0 and "screen.json is ready to send" in out
        after = _feed(game)
        assert after.pop("note") == "Which door: the left or the right?"
        assert after.pop("version") not in versions
        versions.add(_feed(game)["version"])
        assert after == {k: v for k, v in before.items() if k != "version"}  # No turn, no other change.
    assert game("start")[0] == 0 and _feed(game) == before
    assert game("note", "  ")[0] == 1


def test_d232_a_note_can_ask_in_the_middle_of_a_turn(game: Game) -> None:
    game.started()
    assert game("begin", "I listen at the door.")[0] == 0
    turn = _feed(game)["version"]
    assert game("note", "Do you pay the toll?")[0] == 0
    assert _feed(game)["in_progress"] and _feed(game)["version"] != turn


def test_d232_the_page_unlocks_on_a_note_and_shows_it_where_the_player_typed() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    render = _page_function(html, "render")
    assert render.index("restoreSent(s);") < render.index("heardBack(s);") < render.index("if (!s.created)")
    assert "newNote(s, sentNote)" in _page_function(html, "heardBack")
    assert "note: sentNote" in _page_function(html, "keepSent")
    assert "newNote(s, kept.note)" in _page_function(html, "restoreSent")  # Nor does a reload lock it again.
    assert "!screen.note" in _page_function(
        html, "busy"
    )  # A question in the middle of a turn can be answered.
    assert '$("sent")' in _page_function(html, "placeNote")
    assert "placeNote();" in _page_function(html, "showTab")


# Fragments --------------------------------------------------------------------------------------------------


def _held(*shards: tuple[str, str, bool], **more: Any) -> list[dict[str, Any]]:
    held = [Shard(kind=k, target=t, fragment=f) for k, t, f in shards]  # type: ignore[arg-type]
    return shard_cards.rows(somebody(shards=held, **more), DATA)


def test_d232_a_fragment_says_what_it_is_for() -> None:
    two = _held(*[("skill", "storm", True)] * 2, ("affinity", "tide", True), ("affinity", "tide", False))
    assert [r["name"] for r in two] == [
        "Storm skill fragment (common), 2 of them",
        "Water affinity fragment (common)",
        "Water affinity shard (common)",
    ]
    assert (
        two[0]["about"].startswith("3 of these make a Storm skill shard") and "You have 2" in two[0]["about"]
    )
    assert "raises your Water" in two[1]["about"] and "You have 1" in two[1]["about"]
    assert "make" not in two[2]["about"] and "raises" not in two[2]["about"]  # Only its price (D-237).
    ready = _held(*[("skill", "storm", True)] * 3)[0]["about"]
    assert "You have enough" in ready
    few = next(c for c in DATA.evolutions if c.fragments_to_fuse == 2)
    assert _held(("skill", "storm", True), ruleset="classes", class_id=few.id)[0]["about"].startswith("2 of")


# XP past the full bar ---------------------------------------------------------------------------------------


def test_d232_a_full_bar_says_the_rest_is_kept(game: Game, tmp_path: Path) -> None:
    full = xp_to_next(10)
    assert tier_cards.past_full(somebody(level=10, xp=full - 1)) == ""
    assert tier_cards.past_full(somebody(level=9, xp=full)) == ""  # It levels up instead.
    assert "Level 11" in tier_cards.past_full(somebody(level=10, xp=full))
    assert "923" in tier_cards.past_full(somebody(level=10, xp=full + 923))
    assert tier_cards.past_full(somebody(level=70, xp=10 * xp_to_next(70))) == ""  # No Level comes after it.
    ready_for_trial(game)
    assert _screen(game, tmp_path)["xp_full"].startswith("Your XP bar is full.")


# Branches ---------------------------------------------------------------------------------------------------


def _with(branch: Branch, **more: Any) -> tuple[GameState, list[str]]:
    """Someone who knows every skill the branch works on, and those skills."""
    mine = [s.id for s in DATA.skills if branch.affinity in s.affinities and s.form == branch.favours]
    known = {s: 1 for s in mine if not next(x for x in DATA.skills if x.id == s).cut}
    return somebody(affinities={branch.affinity: 1}, skills=known, **more), list(known)


@pytest.mark.parametrize("branch", DATA.branches, ids=lambda b: b.id)
@pytest.mark.parametrize("ruleset", ["affinity", "classes"])
def test_d232_a_branch_names_each_skill_it_changes(branch: Branch, ruleset: str) -> None:
    state, known = _with(branch, ruleset=ruleset, level=11)
    card = branch_cards.branch_card(state, DATA, branch)
    check_text(card, state)
    after = state.model_copy(update={"branch": branch.id})
    for skill_id in known:
        skill = skill_data(state, DATA, skill_id)
        assert skill is not None
        line = next((t for t in card["does"] if cards.plain(t).startswith(f"{skill.name}: ")), None)
        was, now = (skill_cards.skill_card(s, DATA, skill_id) for s in (state, after))
        changed = was is None or now is None or cards.as_text(was) != cards.as_text(now)
        assert (line is not None) == changed, (skill_id, line)
        if now is not None and (added := added_condition(after, DATA, skill)) is not None:
            assert added.capitalize() in cards.as_text(now), (skill_id, line)
    assert branch_of(DATA, branch.id) is branch


def test_d232_a_branch_says_the_new_number_beside_todays() -> None:
    current = branch_of(DATA, "current")
    assert current is not None
    mend = next(s for s in DATA.skills if s.name == "Mending Water")
    state = somebody(level=11, skills={mend.id: 1})
    after = state.model_copy(update={"branch": "current"})
    was, now = (skill_cards.hp(s, size_of(s, DATA, mend.id)["mend_percent"]) for s in (state, after))
    assert was < now
    said = [cards.plain(t) for t in branch_cards.branch_card(state, DATA, current)["does"]]
    assert any(t.startswith(f"{mend.name}: You heal {now} HP. Today it is {was}.") for t in said)
    none = branch_cards.branch_card(somebody(level=11), DATA, current)
    assert "You have no skill of this kind yet." in cards.plain(" ".join(none["does"]))


def test_d232_the_page_gets_a_card_for_each_branch(game: Game, tmp_path: Path) -> None:
    game.started()
    events: list[EventRecord] = [("branch_offered", {"affinity": "storm", "options": ["thunder", "static"]})]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    shown = _screen(game, tmp_path)
    group = next(g for g in shown["choice_groups"] if g["kind"] == "branch")
    assert [o["about"]["lead"] for o in group["options"]] == [
        "Your Storm Bolt skills get stronger.",
        "Your Storm Wall skills get stronger.",
    ]
    assert set(cards.marked([o["about"] for o in group["options"]])) <= set(shown["words"])
