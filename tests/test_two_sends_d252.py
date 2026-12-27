"""MF17.S2 (D-252): a new character's picks go to the narrator in one message, with their reroll."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database, EventRecord
from pantheon.ui.cli import start_picks
from tests.test_remake_d244 import FATED
from tests.test_session import SUGGEST, Game, played_once
from tests.test_table_page import _create as created
from tests.test_table_page import _screen

WILD = ("--ruleset", "affinity", "--rite", "wild", "--fate", "fated")  # The most offers a start has.


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _create(game: Game, tmp_path: Path, *start: str) -> dict[str, Any]:
    if start != WILD:
        return created(game, tmp_path, *start)
    who = ("--name", "Wren", "--people", "humans", "--people-stat", "vigor", "--origin", "toll_ferry_orphan")

    def play() -> None:
        code, out = game("create", *who, "--seed", "3", *start)
        assert code == 0, out
        _screen(game, tmp_path)

    played_once(tmp_path, ("wild", start), play)
    return feed(game)


def feed(game: Game) -> dict[str, Any]:
    return dict(json.loads(game.db.with_name("screen.json").read_text(encoding="utf-8")))


def groups_at(screen: dict[str, Any], roll: int, hand: int = 0) -> list[tuple[str, list[str]]]:
    """Every pick the page shows beside affinity roll `roll`, as its scripts put them together."""
    found = []
    for g in screen["choice_groups"]:
        if g["kind"] == "talent":
            hands, cards = screen["talent_hands"]["hands"], screen["talent_hands"]["cards"]
            if roll:  # Each roll has Talents of its own (D-261).
                own = start_picks.unpacked(screen["starts"])["talents"]
                hands, cards = own["rows"][roll - 1], own["cards"]
            found.append(("talent", [cards[key]["id"] for key in hands[hand]]))
        elif g["kind"] != "skill" or not roll:
            found.append((g["kind"], [o["id"] for o in g["options"]]))
    if roll:
        rows = start_picks.unpacked(screen["starts"])["rows"][roll - 1]
        found += [("skill", g["hands"][0]) for g in rows]
    return found


def said(groups: list[tuple[str, list[str]]], place: int = 0) -> str:
    return "; ".join(f"{kind} {ids[place]}" for kind, ids in groups)


def in_progress(game: Game) -> bool:
    return game.db.with_name("game.turn.json").exists()


@pytest.mark.parametrize("start", [FATED, WILD])
def test_d252_every_pick_stands_on_one_screen_and_one_message_opens_the_story(
    game: Game, tmp_path: Path, start: tuple[str, ...]
) -> None:
    screen, offers = _create(game, tmp_path, *start), game.state()[0].skill_offers
    skills = [g for g in screen["choice_groups"] if g["kind"] == "skill"]
    assert len(skills) == len(offers) > 1
    assert [g.get("slot") for g in skills] == [None, *(f"skill#{n}" for n in range(2, len(skills) + 1))]
    assert len({g["title"] for g in skills}) == len(skills)
    picks = groups_at(screen, 0)
    code, out = game("tap", f"Pantheon choose: {said(picks, 1)}; run: main")
    assert code == 0, out
    assert in_progress(game) and feed(game)["choice_groups"] == []
    after = game.state()[0]
    assert {ids[1] for kind, ids in picks if kind == "skill"} <= set(after.skills)
    assert not after.skill_offers and not after.talent_offers and not after.needs_profession


@pytest.mark.parametrize("start", [FATED, WILD])
def test_eng_03_a_reroll_and_its_picks_in_one_message_are_what_the_page_showed(
    game: Game, tmp_path: Path, start: tuple[str, ...]
) -> None:
    first = _create(game, tmp_path, *start)
    packed = start_picks.unpacked(first["starts"])
    assert len(packed["rows"]) == len(first["rerolls"])
    picks, shown = groups_at(first, 7, hand=2), first["rerolls"][6]
    message = f"Pantheon remake: 7 of {first['timeline']}; talents 2; choose {said(picks)}; run: main"
    code, out = game("tap", message)
    assert code == 0, out
    now, screen = game.state()[0], feed(game)
    assert screen["timeline"] != first["timeline"] and in_progress(game)
    for a in shown["affinities"]:
        assert screen["affinity_values"][a["name"]] == int(a["strength"].split()[0])
    assert {ids[0] for kind, ids in picks if kind == "skill"} <= set(now.skills)
    # The same message read twice changes nothing.
    code, out = game("tap", message)
    assert code == 1 and game.state()[0] == now


def test_eng_03_the_skills_sent_ahead_are_those_each_reroll_brings(game: Game, tmp_path: Path) -> None:
    """Every hand of every offer, and each card, against the character `remake` really makes."""
    first = _create(game, tmp_path, *WILD)
    packed = start_picks.unpacked(first["starts"])
    for roll in (1, 20):
        (tmp_path / str(roll)).mkdir()
        other = Game(tmp_path / str(roll), game.capsys)
        made = _create(other, tmp_path / str(roll), *WILD)
        assert other("remake", str(roll), made["timeline"])[0] == 0
        skills = [g for g in _screen(other, tmp_path)["choice_groups"] if g["kind"] == "skill"]
        assert [g["title"] for g in packed["rows"][roll - 1]] == [g["title"] for g in skills]
        for sent, real in zip(packed["rows"][roll - 1], skills, strict=True):
            hands = [real["options"], *real.get("more", [])]
            assert sent["hands"] == [[o if isinstance(o, str) else o["id"] for o in hand] for hand in hands]
            assert [packed["cards"][i] for i in sent["hands"][0]] == real["options"]
    own = [g for g in first["choice_groups"] if "slot" in g]
    assert own and all(i in packed["cards"] for g in own for hand in g.get("more", []) for i in hand)


def test_d252_the_screen_fits_the_page_or_leaves_the_packed_skills_out(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = _create(game, tmp_path, *WILD)
    assert len((tmp_path / "screen.json").read_bytes()) <= start_picks.PAGE_BYTES < 256 * 1024
    monkeypatch.setattr(start_picks, "PAGE_BYTES", 1000)
    bare = _screen(game, tmp_path)
    assert "starts" in whole and "starts" not in bare
    # Then a roll is taken on its own: every card has to be whole.
    assert all(isinstance(o, dict) for g in bare["choice_groups"] for hand in g.get("more", []) for o in hand)


def test_d252_a_character_with_a_pick_made_goes_on_as_before(game: Game, tmp_path: Path) -> None:
    """A run left in the middle of its picks: no roll with picks for it, and the rest still open the story."""
    first = _create(game, tmp_path, *FATED)
    assert (
        game("choose", "skill", first["choice_groups"][-1]["options"][0]["id"])[0] == 1
    )  # Not its turn yet.
    skill = next(g for g in first["choice_groups"] if g["kind"] == "skill")["options"][0]["id"]
    assert game("choose", "skill", skill)[0] == 0
    screen = _screen(game, tmp_path)
    assert "starts" not in screen and screen["rerolls"]
    left = groups_at(screen, 0)
    assert len(left) == len(first["choice_groups"]) - 1
    assert game("tap", f"Pantheon choose: {said(left[:1])}")[0] == 0 and not in_progress(game)
    assert game("tap", f"Pantheon choose: {said(left[1:])}")[0] == 0 and in_progress(game)


def test_d252_a_wrong_pick_in_the_message_says_so_on_the_page(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    code, _ = game("tap", f"Pantheon remake: 3 of {first['timeline']}; talents 0; choose talent no_such")
    assert code == 1 and feed(game)["note"] and not in_progress(game)
    assert feed(game)["version"] != first["version"]


def test_d252_no_lessons_card_before_the_story_begins(game: Game, tmp_path: Path) -> None:
    screen = _create(game, tmp_path, *FATED)
    assert screen["lessons"] is None
    assert game("tap", f"Pantheon choose: {said(groups_at(screen, 0))}")[0] == 0
    assert game.narrate("The Stair gave way. The dark took her.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert _screen(game, tmp_path)["lessons"] is not None


# Small choices that go along with a move -------------------------------------------------------------------


def with_points(game: Game, points: int) -> None:
    """The talking turn after the opening, with free points in hand."""
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        level: EventRecord = ("level_up", {"level": 2, "xp_spent": 0, "gains": {}, "free_points": points})
        db.commit_events(tid, db.last_turn(tid) + 1, [level], db.rng_state(tid))
    assert game.state()[0].free_points == points


def test_d252_points_go_along_with_the_option_picked(game: Game) -> None:
    with_points(game, 2)
    before, option = game.state()[0], game.state()[0].suggested[2].label
    code, out = game("tap", f"Pantheon move: 3. {option}; with: point vigor, point agility; run: main")
    assert code == 0, out
    after = game.state()[0]
    assert after.free_points == 0
    assert after.stats == before.stats | {k: before.stats[k] + 1 for k in ("vigor", "agility")}
    assert feed(game)["preview"] or in_progress(game)  # The option itself was played, not only its words.


def test_d252_points_sent_alone_take_no_turn(game: Game) -> None:
    with_points(game, 1)
    turn = game.state()[1]
    assert game("tap", "Pantheon with: point vigor; run: main")[0] == 0
    assert game.state()[0].free_points == 0 and game.state()[1] == turn and not in_progress(game)


def test_d252_a_small_choice_refused_keeps_the_move_from_playing(game: Game) -> None:
    """The point was not there to place, so the player hears why before anything is rolled."""
    game.aftermath()
    version = feed(game)["version"]
    assert game("tap", "Pantheon move: I wait; with: point vigor; run: main")[0] == 1
    assert not in_progress(game) and feed(game)["note"] and feed(game)["version"] != version
