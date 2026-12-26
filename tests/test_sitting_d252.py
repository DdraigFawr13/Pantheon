"""MF17.S3 (D-252): after `session prompt`, a turn's brief tells only what is new, and lessons go packed."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.narrator.loop import STEP_RULES
from pantheon.storage.db import Database, EventRecord
from pantheon.ui.cli import tap
from pantheon.ui.cli.start_picks import unpacked
from tests.test_remake_d244 import FATED
from tests.test_session import SUGGEST, WORLD, Game, _affinity_fight
from tests.test_table_page import _create as created
from tests.test_two_sends_d252 import groups_at, said

ONE_READ = 30_000  # Characters. A chat's shell cuts a longer output, and the rest costs a second read.
LONG = "It stood where the old road bends, and no one who slept there would say what they had heard. "


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def happened(game: Game, *events: EventRecord) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        db.commit_events(tid, db.last_turn(tid) + 1, list(events), db.rng_state(tid))


def person(n: int, name: str, role: str = "Keeps the tolls") -> EventRecord:
    row = {"id": f"npc_{n}", "name": name, "role": role, "tier": 1, "disposition": "friendly"}
    return "npc_introduced", {**row, "turn": 1, "trust": 2}


def place(n: int, name: str) -> EventRecord:
    row = {"id": f"loc_{n}", "name": name, "region": "carth", "region_name": "Carth", "turn": 1}
    return "location_introduced", {**row, "description": LONG * 2}


def thread(n: int) -> EventRecord:
    row = {"id": 100 + n, "turn": 1, "description": f"Thread {n}. {LONG}", "due_condition": LONG}
    return "hook_registered", row


def brief(game: Game, said: str = "I look around") -> str:
    code, out = game("begin", said)
    assert code == 0, out
    assert game("abandon")[0] == 0
    return out


def test_d252_without_the_prompt_step_every_brief_is_whole(game: Game) -> None:
    game.aftermath()
    happened(game, person(1, "Odo"), place(1, "The Bent Mile"))
    first, second = brief(game), brief(game)
    assert first == second and "Odo" in first and LONG in first and "The Ledger opened" in first
    assert "As you read it this sitting" not in first


def test_d252_after_the_prompt_a_brief_names_what_was_read(game: Game) -> None:
    game.aftermath()
    happened(game, person(1, "Odo"), place(1, "The Bent Mile"))
    whole = brief(game)
    code, read = game("prompt")
    assert code == 0 and LONG in read and "The Ledger opened" in read  # All that lasts, and the last scenes.
    short = brief(game)
    assert len(short) < len(whole) / 2
    assert LONG not in short and "The Ledger opened" not in short
    left = " ".join(x for x in short.splitlines() if x.startswith("[As you read it this sitting"))
    assert re.search(r"known people: [^;]*Odo", left) and "known places: The Bent Mile" in left
    assert "session prompt" in left  # The way back for a narrator who has lost it.
    for rules, pointer in STEP_RULES.values():
        assert rules not in short and (rules not in whole or pointer in short)


def test_d252_what_changed_or_is_new_is_told_again(game: Game) -> None:
    game.aftermath()
    happened(game, person(1, "Odo"), person(2, "Sela"))
    game("prompt")
    happened(
        game,
        ("disposition_changed", {"id": "npc_1", "npc": "Odo", "from": "friendly", "to": "hostile"}),
        place(2, "The Low Door"),
    )
    out = brief(game)
    assert "- Odo" in out and "hostile" in out and "The Low Door, Carth" in out and "- Sela" not in out
    again = brief(game)
    assert "- Odo" not in again and "The Low Door, Carth" not in again


def test_d252_a_new_skill_comes_with_what_it_can_do(tmp_path: Path, capsys: Any) -> None:
    assert WORLD.data is not None
    game = Game(tmp_path, capsys)
    _, game.db = _affinity_fight(tmp_path)
    game("prompt")
    held = game.state()[0].skills
    skill = next(
        s
        for s in WORLD.data.skills
        if s.can and s.id not in held and s.affinity == "tide" and s.form == "bolt"
    )
    happened(game, ("skill_gained", {"skill": skill.id, "rank": 1, "rarity": "common"}))
    row = next(line for line in brief(game).splitlines() if line.startswith(f"- {skill.id} is {skill.name}"))
    assert str(skill.can).split()[0] in row
    assert f"- {skill.id} is" not in brief(game)


def test_d252_the_scene_just_written_is_not_read_back(game: Game) -> None:
    game.aftermath()
    game("prompt")
    assert game("begin", "I wait for the ferry")[0] == 0
    assert game.narrate("The ferry came out of the fog with nobody at the pole.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert "nobody at the pole" not in brief(game)
    assert game("prompt")[1].count("nobody at the pole") == 1  # A fresh narrator reads it once.


def test_d252_the_brief_of_a_full_game_is_one_read(tmp_path: Path, capsys: Any) -> None:
    """A long run in the middle of a fight: 40 people, 40 places and 30 open threads."""
    game = Game(tmp_path, capsys)
    many = [person(n, f"Person {n}", LONG) for n in range(40)] + [place(n, f"Place {n}") for n in range(40)]
    _, game.db = _affinity_fight(tmp_path, *many, *(thread(n) for n in range(30)))
    assert len(brief(game)) > ONE_READ  # Or this proves nothing.
    game("prompt")
    out = brief(game, "I throw Douse at the nearest hound and look for a way round")
    assert len(out) < ONE_READ and "Ash Hound" in out


def test_d252_the_same_game_with_a_short_brief(tmp_path: Path, capsys: Any) -> None:
    ends = []
    for name in ("whole", "short"):
        (tmp_path / name).mkdir()
        game = Game(tmp_path / name, capsys)
        _, game.db = _affinity_fight(tmp_path / name)
        if name == "short":
            game("prompt")
        assert game("begin", "I throw Douse at the hound")[0] == 0
        move = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "y_douse"}
        assert game("tool", "fight_move", json.dumps(move))[0] == 0
        with Database.open(game.db) as db:
            tid = db.latest_timeline() or ""
            held = json.loads(game.db.with_name("g.turn.json").read_text(encoding="utf-8"))
            held.pop("timeline")
            ends.append((db.load_state(tid).model_dump(), db.rng_state(tid), held))
    assert ends[0] == ends[1]


def test_d252_another_run_is_told_whole_once(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    happened(game, person(1, "Odo"))
    other = Game(tmp_path, game.capsys)
    other.db = tmp_path / "other.db"
    other.started(seed=8)
    happened(other, person(1, "Sela"))
    game("prompt")
    code, out = other("recap")
    assert code == 0 and "- Sela" in out and "The dark took her" in out
    assert "- Sela" not in brief(other) and "- Odo" not in brief(game)
    assert "- Sela" not in other("recap")[1]


def test_d252_an_unreadable_mark_file_tells_everything(game: Game) -> None:
    game.aftermath()
    happened(game, person(1, "Odo"))
    game("prompt")
    game.db.with_name("sitting.json").write_text("{", encoding="utf-8")
    assert "- Odo" in brief(game)


def test_d252_a_switch_of_runs_says_to_read_the_other_run(game: Game, monkeypatch: Any) -> None:
    monkeypatch.setattr(tap, "saves", lambda *_: None)
    monkeypatch.setattr(tap, "loaded_run", lambda _: "main")
    game.aftermath()
    assert "session recap" not in game("tap", "Pantheon run: other")[1]
    game("prompt")
    assert "Then run `session recap`" in game("tap", "Pantheon run: other")[1]


def test_d252_lessons_go_packed(game: Game, tmp_path: Path) -> None:
    """The page lists them by affinity and count, and unpacks the cards when a list is opened."""
    first = created(game, tmp_path, *FATED)
    assert first["lessons"] is None
    assert game("tap", f"Pantheon choose: {said(groups_at(first, 0))}")[0] == 0
    assert game.narrate("The Stair gave way. The dark took her.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    shown = json.loads(game.db.with_name("screen.json").read_text(encoding="utf-8"))
    lessons, inside = shown["lessons"], unpacked(shown["lessons"])
    assert lessons["groups"] and lessons["groups"] == [
        {"affinity": g["affinity"], "count": len(g["skills"])} for g in inside["groups"]
    ]
    assert len(json.dumps(lessons)) < len(json.dumps(inside)) / 3
    marked = set(re.findall(r"\[\[([a-z_ ]+)\|", json.dumps(inside)))
    assert marked <= {*shown["words"], *inside["words"]}  # Every marked word opens.
