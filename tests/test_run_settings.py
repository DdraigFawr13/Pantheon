"""M6.S4 (ENG-14, D-162): each run keeps its own death rule and violence level in its save."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.config import ConfigError, load_config
from pantheon.engine.state import VIOLENCE_LEVELS, GameState, replay
from pantheon.narrator.assemble import VIOLENCE, assemble, latest_rest
from pantheon.storage.db import Database
from pantheon.ui.cli.app import main
from tests.conftest import WORLD
from tests.engine.test_combat import RULES, die, fighting
from tests.test_play import play, started_game, talk
from tests.test_session import Game, game  # noqa: F401 (the fixture)

WREN = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "42")


def write_config(path: Path, **gameplay: object) -> None:
    lines = [f"{key} = {json.dumps(value)}" for key, value in gameplay.items()]
    path.write_text("\n".join(["[gameplay]", *lines, ""]), encoding="utf-8")


def settings_events(db_path: Path) -> list[tuple[int, dict[str, Any]]]:
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [(e["turn"], e["payload"]) for e in db.events(tid) if e["type"] == "settings_set"]


@pytest.mark.parametrize(("own", "config", "final"), [(True, False, True), (False, True, False)])
def test_eng12_run_permadeath_beats_config(own: bool, config: bool, final: bool) -> None:
    sim = fighting(rules=replace(RULES, permadeath=config))
    sim.emit("settings_set", {"permadeath": own})
    die(sim)
    assert sim.state.dead is final
    assert sim.state.reckonings == (0 if final else 1)
    assert replay(sim.events).permadeath is own


@pytest.mark.parametrize("config", [True, False])
def test_old_save_uses_config_settings(config: bool) -> None:
    sim = die(fighting(rules=replace(RULES, permadeath=config)))
    assert sim.state.permadeath is None and sim.state.violence is None
    assert sim.state.dead is config
    assert f"[Violence: graphic. {VIOLENCE['graphic']}]" in latest_rest(GameState(), WORLD, "Hi.", "graphic")


def test_eng14_create_writes_the_players_settings(game: Game) -> None:  # noqa: F811
    code, out = game("create", *WREN, "--permadeath", "on", "--violence", "low")
    assert code == 0, out
    assert "Death: final" in out
    state, _ = game.state()
    assert state.permadeath is True and state.violence == "low"
    ((turn, saved),) = settings_events(game.db)
    asked = saved.pop("asked")  # The form's own choices, for a reroll (D-244).
    assert (turn, saved) == (0, {"permadeath": True, "violence": "low"})
    assert asked["name"] == state.name and asked["people"] == state.people


def test_eng14_create_writes_the_configs_values_when_none_are_given(game: Game) -> None:  # noqa: F811
    write_config(game.config, permadeath=True, violence="graphic")
    game.create()
    write_config(game.config)  # The file is gone with the container; the run keeps what it began with.
    state, _ = game.state()
    assert state.permadeath is True and state.violence == "graphic"


def test_eng14_play_writes_the_configs_values(tmp_path: Path) -> None:
    write_config(tmp_path / "none.toml", permadeath=True, violence="low")
    _, state, _ = play(tmp_path, [*started_game(), "/quit"], talk())
    assert state.permadeath is True and state.violence == "low"


def test_session_begin_prints_the_violence_level(game: Game) -> None:  # noqa: F811
    assert game("create", *WREN, "--violence", "low")[0] == 0
    game.choose_start()
    code, out = game("begin")
    assert code == 0
    assert f"[Violence: low. {VIOLENCE['low']}]" in out
    assert out.count("[Violence:") == 1


def test_run_violence_in_latest_message() -> None:
    state = GameState(violence="low")
    system, messages = assemble(state, WORLD, [], "I wait.", "graphic")
    assert f"[Violence: low. {VIOLENCE['low']}]" in messages[-1]["content"]
    assert (
        system == assemble(GameState(), WORLD, [], "I wait.", "moderate")[0]
    )  # The cached part holds still.
    assert "config.gameplay" not in str(system)


def test_eng14_violence_changes_between_turns_only(game: Game) -> None:  # noqa: F811
    game.opening()
    code, out = game("set", "violence", "low")
    assert code == 0 and "low" in out and VIOLENCE["low"] in out, out
    assert game("set", "violence", "low")[0] == 0  # Nothing new to record.
    assert settings_events(game.db)[1:] == [(2, {"violence": "low"})]
    code, out = game("begin", "I look around.")
    assert code == 0 and "[Violence: low." in out
    code, out = game("set", "violence", "graphic")
    assert code == 1 and "in progress" in out
    assert game.state()[0].violence == "low"


def test_eng14_permadeath_cannot_change_and_levels_are_known(game: Game) -> None:  # noqa: F811
    game.create()
    for wrong in (("permadeath", "on"), ("violence", "gory")):
        with pytest.raises(SystemExit):
            game("set", *wrong)
    assert len(settings_events(game.db)) == 1


def test_fork_keeps_settings(game: Game) -> None:  # noqa: F811
    assert game("create", *WREN, "--permadeath", "on", "--violence", "graphic")[0] == 0
    game.choose_start()
    game.opening(create=False)
    assert game("set", "violence", "low")[0] == 0
    assert game("fork", "1")[0] == 0  # Back to before the change: the level is the player's, not the story's.
    state, last = game.state()
    assert last == 1
    assert state.permadeath is True and state.violence == "low"
    assert game("fork", "0")[0] == 0
    assert game.state()[0].violence == "low"


def test_eng14_the_screen_shows_the_settings_in_force(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.create()
    out = tmp_path / "out.json"
    assert game("set", "violence", "low")[0] == 0
    assert "Page: screen.json is ready" in game("set", "violence", "graphic")[1]
    assert game("screen", str(out))[0] == 0
    assert json.loads(out.read_text(encoding="utf-8"))["settings"] == {
        "permadeath": False,
        "violence": "graphic",
    }


def test_config_refuses_an_unknown_level(tmp_path: Path, capsys: Any) -> None:
    path = tmp_path / "config.toml"
    write_config(path, violence="gory")
    with pytest.raises(ConfigError, match="low, moderate, graphic") as caught:
        load_config(path)
    assert isinstance(caught.value, ValueError)
    assert main(["sheet", "--config", str(path)]) == 1
    assert "low, moderate, graphic" in " ".join(capsys.readouterr().out.split())


def test_every_level_tells_the_narrator_something() -> None:
    assert tuple(VIOLENCE) == VIOLENCE_LEVELS and all(VIOLENCE.values())
