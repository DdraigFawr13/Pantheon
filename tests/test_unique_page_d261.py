"""The unique Talent on the Table page and in this chat's steps (D-261, MF18.S11d): its card, the small button
beside the moves, and the Talents that no later character is dealt."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.rng import RngStreams
from pantheon.engine.timeline import EventRecord, Simulation
from pantheon.engine.unique import changes
from pantheon.storage.db import Database
from pantheon.ui.cli import past_games, remake, unique_cards
from pantheon.ui.cli.app import ledger_lines, main
from pantheon.ui.cli.talent_cards import Held
from tests.engine.test_own import CANON
from tests.engine.unique.scene import scene
from tests.test_session import SUGGEST, Game, _affinity_fight
from tests.test_table_page import TABLE_PAGE

HELD = "unique_foreseen_mask_flame1"
PROSE = "The hounds came round the landing, low and quick.\n\n<<CHECK>>\n\nThe stair creaked under them."


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    """A character with the Talent, in a fight with two hounds."""
    chosen = {"talent": HELD, "name": "Foreseen Mask", "rarity": "rare", "settled": True}
    _affinity_fight(tmp_path, ("talent_chosen", chosen))
    made = Game(tmp_path, capsys)
    made.db = tmp_path / "g.db"
    return made


def brings(game: Game, change: str) -> None:
    """The change has come and waits for the next move."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid))
        assert changes.comes(sim, change)
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def screen(game: Game) -> dict[str, Any]:
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    found: dict[str, Any] = json.loads(game.db.with_name("screen.json").read_text(encoding="utf-8"))
    return found


def said(game: Game) -> dict[str, str]:
    """The words for the Talent in the turn that is open."""
    turn = json.loads(game.db.with_name("g.turn.json").read_text(encoding="utf-8"))
    return dict(turn["says"])


def test_d261_the_button_lists_what_can_be_said(game: Game) -> None:
    row = screen(game)["fight"]["talent"]
    assert row["name"] == "Salt Luck"  # As the player called it.
    (guess,) = row["groups"]
    assert guess["title"] == "Guess a foe's next move" and not guess["waits"]
    assert [w for w, _ in guess["rows"] if w.endswith("f2:strike")] == ["guess:f2:strike"]
    brings(game, "mask")
    mask = next(g for g in screen(game)["fight"]["talent"]["groups"] if g["waits"])
    assert mask["title"].startswith("Mask: ")
    assert mask["rows"] == [["mask:f1", "Ash Hound (1 of 2)"], ["mask:f2", "Ash Hound (2 of 2)"]]


def test_d261_the_words_go_along_with_a_move_of_the_players_own(game: Game) -> None:
    brings(game, "mask")
    before = game.state()[0].fight
    assert before is not None and before.unique is not None and before.unique.ready
    code, out = game("begin", "I set my feet and wait", "--talent", "mask:f2 guess:f2:strike")
    assert code == 0, out
    assert said(game) == {HELD: "mask:f2 guess:f2:strike"}
    guard = json.dumps({"move": "guard", "stat": "vigor"})
    code, out = game("tool", "fight_move", guard)
    assert code == 0 and "Mask: Ash Hound takes another foe for you" in out, out
    assert "Prose accepted" in game.narrate(PROSE)[1]
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    after = game.state()[0].fight
    assert after is not None and after.unique is not None and not after.unique.ready
    events = _events(game)
    assert [p["says"] for t, p in events if t == "talent_said"] == [{HELD: ["mask:f2", "guess:f2:strike"]}]


def test_d261_the_narrator_hears_what_the_talent_did_before_the_prose(game: Game) -> None:
    brings(game, "mask")
    assert game("begin", "I set my feet and wait", "--talent", "mask:f2")[0] == 0
    code, out = game("tool", "fight_move", json.dumps({"move": "guard", "stat": "vigor"}))
    out = " ".join(out.split())
    assert code == 0 and "[Their Talent, part of that result: Mask: Ash Hound takes another foe" in out, out
    assert "Prose accepted" in game.narrate(PROSE)[1]
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    code, out = game("begin", "I set my feet and wait again")
    out = " ".join(out.split())
    assert "[Their Talent, the turn before, so it may still be at work: Mask: Ash Hound takes" in out, out


def test_d261_the_gift_shows_no_dice_and_leaves_what_it_finds_to_the_narrator(game: Game) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        ended: list[EventRecord] = [("fight_ended", {"result": "fled"})]
        db.commit_events(tid, db.last_turn(tid), ended, db.rng_state(tid))
    assert game("begin", "I use my gift")[0] == 0
    gift = {"skill": "gift", "purpose": "other", "target": "the hearth", "stat": "resolve"}
    code, out = game("tool", "cast", json.dumps({**gift, "challenge_tier": 1}))
    out = " ".join(out.split())
    assert code == 0 and "Engine gift: Salt Luck: the character can" in out, out
    assert "with no dice: the gift works" in out and "yours to decide" in out and "<<CHECK>>" not in out, out
    code, out = game.narrate("The hearth took, and the room warmed.")
    assert "Prose accepted" in out, out


def _events(game: Game) -> list[tuple[str, dict[str, Any]]]:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [(e["type"], e["payload"]) for e in db.events(tid)]


@pytest.mark.parametrize("words", ["mask:f2", "guess:f9:strike", "dance"])
def test_d261_words_the_talent_does_not_know_now_are_refused(game: Game, words: str) -> None:
    code, out = game("begin", "I wait", "--talent", words)
    assert code == 1 and "Your Talent can't do that now" in out
    assert not game.db.with_name("g.turn.json").exists()


def test_d261_a_character_without_one_has_no_button(tmp_path: Path, capsys: Any) -> None:
    base, _ = _affinity_fight(tmp_path)
    out = tmp_path / "screen.json"
    assert main([*base, "screen", str(out)]) == 0
    assert "talent" not in json.loads(out.read_text(encoding="utf-8"))["fight"]
    assert main([*base, "begin", "I wait", "--talent", "mask:f1"]) == 1


def test_d261_the_page_draws_the_button_and_sends_the_words_with_the_move() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    start = html.index("function sayRow(t)")
    row = html[start : html.index("\n  }\n", start)]
    for field in ("t.name", "t.groups", "g.title", "g.waits", "g.rows", "screen.version"):
        assert field in row
    assert '`; talent: ${own.join(" ")}`' in html and "if (f.talent) box.append(sayRow(f.talent))" in html


def test_d261_no_function_of_the_page_is_there_twice() -> None:
    """A second one of the same name stops the whole page from loading."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    names = re.findall(r"^  (?:(?:async )?function|const|let) (\w+)", html, re.M)
    assert len(names) > 100 and [n for n in {*names} if names.count(n) > 1] == []


# The card and the Ledger ------------------------------------------------------------------------------------


def test_d261_the_card_says_when_what_and_how_often() -> None:
    row = CANON.data.talent_of("unique_wayward_ember_flame1")
    assert row is not None
    card = unique_cards.UNIQUE["unique"](Held(scene("wayward", "ember").state, CANON.data, row))
    text = json.dumps(card)
    assert "When " in text and "Outside a fight" in text and "Yours alone" in text


def test_d261_the_ledger_has_a_line_for_what_comes_and_for_the_gift() -> None:
    rows: list[EventRecord] = [
        ("unique_came", {"name": "Wayward Ember", "text": "Ember"}),
        ("unique_changed", {"tag": "Ember: 20 damage"}),
        ("unique_changed", {"set": {}}),
        ("unique_gift_used", {"name": "Wayward Ember", "text": "light any fire"}),
    ]
    assert ledger_lines(rows) == [
        "[bold]Wayward Ember:[/bold] Ember comes",
        "Ember: 20 damage",
        "[bold]Wayward Ember:[/bold] you light any fire",
    ]


# The Talents nobody is dealt again --------------------------------------------------------------------------


def test_d261_the_talents_of_this_save_and_of_the_listed_runs_are_gone(game: Game) -> None:
    listed = game.db.with_name(past_games.HAD)
    with Database.open(game.db) as db:
        assert past_games.had_talents(db, listed, CANON.data) == {HELD}
        listed.write_text("unique_kind_seed_flame1\nunique_late_roots_tide2\n", encoding="utf-8")
        assert past_games.had_talents(db, listed, CANON.data) == {
            HELD,
            "unique_kind_seed_flame1",
            "unique_late_roots_tide2",
        }


def test_d261_a_new_character_and_its_rerolls_get_none_of_them(
    tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = CANON.data.unique_talents
    assert table is not None
    monkeypatch.setitem(table.__dict__, "dealt", True)
    seen: list[frozenset[str]] = []
    real = remake.talent_hands

    def hands(events: Any, data: Any, seed: int, had: Any = ()) -> Any:
        seen.append(frozenset(had))
        return real(events, data, seed, had)

    monkeypatch.setattr(remake, "talent_hands", hands)
    first = Game(tmp_path, capsys)
    first.create()
    three = first.state()[0].talent_offers
    assert len(three) == 3 and all(t.startswith("unique_") for t in three)
    first.db.unlink()
    first.db.with_name(past_games.HAD).write_text("\n".join(three), encoding="utf-8")
    first.create()
    again = first.state()[0].talent_offers
    assert len(again) == 3 and {*again}.isdisjoint(three)
    screen(first)
    assert seen and seen[-1] == {*three}
