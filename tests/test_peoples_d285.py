"""Build 10. Birth, rite, replay and the Table use the same people."""

from pathlib import Path

import pytest

from pantheon.engine.state import replay
from tests.engine.test_affinity_rite import DATA, STATS, _made
from tests.engine.test_start_choices_d247 import refused
from tests.test_session import Game
from tests.test_table_page import _screen

NEW = {
    "galecrest": ("resolve", ("wind", "storm")),
    "duskkin": ("presence", ("light", "shadow")),
    "kilnborn": ("vigor", ("flame", "stone")),
}


@pytest.mark.parametrize("people", NEW)
@pytest.mark.parametrize("ruleset", ["classes", "affinity"])
def test_d285_birth_and_rite(people: str, ruleset: str) -> None:
    stat, pair = NEW[people]
    assert set(pair) <= set(DATA.affinities.basic_on(affinity_rules=False))
    for origin in DATA.origins.origins:
        expected = STATS.copy()
        expected[stat] += 3
        expected[origin.stat] += 2
        for first in pair:
            twin = ruleset == "affinity"
            sim = _made(
                7,
                people=people,
                origin=origin.id,
                innate_affinity=first,
                ruleset=ruleset,
                second_affinity="space" if twin else None,
                rite="twin" if twin else "usual",
            )
            assert sim.state.stats == expected
            assert set(sim.state.affinities) == ({first, "space"} if twin else {first})
            assert replay(sim.events) == sim.state
    assert "innate affinity" in refused(people=people, ruleset=ruleset, innate_affinity="beast")


def test_d285_creation_screen_and_tap(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    game = Game(tmp_path, capsys)
    rows = {p["id"]: p for p in _screen(game, tmp_path)["setup"]["peoples"]}
    assert len({p["custom"] for p in rows.values()}) == 8
    for people, (stat, pair) in NEW.items():
        row = rows[people]
        assert row["stat"] == stat and row["affinities"] == list(pair) and not row["rare_affinities"]
        assert row["rite"] == next(p.rite for p in DATA.peoples if p.id == people)
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=duskkin | affinity=shadow"
        " | origin=ledger_clerk | stats=a p v i r | flaw=Impatient | debt=A coat"
        " | ruleset=affinity | rite=twin | second=space | permadeath=off | violence=low",
    )
    assert code == 0, out
    state, _ = game.state()
    assert state.people == "duskkin" and set(state.affinities) == {"shadow", "space"}
    codex = _screen(game, tmp_path)["codex"]["peoples"]
    assert next(p["custom"] for p in codex if p["current"]) == rows["duskkin"]["custom"]


@pytest.mark.parametrize("people", NEW)
def test_d285_interactive_unwritten_and_narrator(people: str) -> None:
    from io import StringIO

    from rich.console import Console

    from pantheon.engine.rng import RngStreams
    from pantheon.engine.state import GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.narrator.assemble import state_view
    from pantheon.ui.cli.app import _create_character
    from tests.engine.test_affinity_rite import RULES
    from tests.test_play import scripted

    sim = Simulation(GameState(), RngStreams.from_seed(4), RULES, 0)
    first = NEW[people][1][0]
    ask = scripted(["Wren", "18", people, "1", "a p v i r", "Impatient", "A coat", "unwritten", first])
    output = StringIO()
    _create_character(sim, ask, Console(file=output, width=160))
    assert sim.state.unwritten and set(sim.state.affinities) == {first}
    local = next(p.custom for p in DATA.peoples if p.id == people)
    assert local in " ".join(output.getvalue().split())
    assert state_view(sim.state, DATA)["local_custom_if_relevant"] == local
    assert replay(sim.events) == sim.state
