"""New origins offer a memory to the player, never a forced mission."""

from pathlib import Path

import pytest

from pantheon.engine.state import replay
from pantheon.narrator.assemble import state_view
from tests.engine.test_affinity_rite import DATA, STATS, _made
from tests.test_session import Game
from tests.test_table_page import _screen

NEW = {
    "road_mender": ("vigor", "craft"),
    "market_interpreter": ("presence", "persuasion"),
    "ward_orderly": ("intellect", "medicine"),
}


@pytest.mark.parametrize("origin", NEW)
@pytest.mark.parametrize("road", ["classes", "affinity", "unwritten"])
def test_past_stays_optional_on_every_road(origin: str, road: str) -> None:
    stat, skill = NEW[origin]
    row = next(o for o in DATA.origins.origins if o.id == origin)
    assert row.memory and row.keepsakes
    for p in DATA.peoples:
        sim = _made(
            9,
            origin=origin,
            people=p.id,
            people_stat="resolve",
            innate_affinity="random",
            ruleset="affinity" if road == "affinity" else "classes",
            unwritten=road == "unwritten",
        )
        s = sim.state
        stats = STATS.copy()
        stats["resolve" if p.stat == "any" else p.stat] += 3
        stats[stat] += 2
        assert s.stats == stats and s.skills[skill] == 1
        assert s.inventory == row.kit and s.keepsakes == list(row.keepsakes)
        assert all(s.standing[k] == v for k, v in row.standing.items())
        assert len(s.hooks) == 1 and s.hooks[0].description.startswith("Debt:")
        view = state_view(s, DATA)
        assert row.memory.experience == view["past_experience"]
        assert row.memory.connection not in str(view)
        assert replay(sim.events) == s


def test_player_sees_the_memory_and_can_leave_it_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    game = Game(tmp_path, capsys)
    options = _screen(game, tmp_path)["setup"]["origins"]
    assert [o["id"] for o in options] == ["ledger_clerk", "toll_ferry_orphan", "shrine_sweeper", *NEW]
    assert options[3]["keepsakes"] == ["a folding rule with a brass hinge"]
    assert "Healing tonic (2)" in options[5]["kit"]
    assert all(o["standing"] for o in options)
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=riftborn | affinity=conjuring"
        " | origin=road_mender | stats=a p v i r | flaw=Curious | debt=A coat | ruleset=affinity"
        " | fate=fated | rite=twin | second=arcane | permadeath=off | violence=low",
    )
    assert code == 0, out
    screen = _screen(game, tmp_path)
    assert screen["origin_memory"]["connection"] in options[3]["text"]
    state, _ = game.state()
    assert state.fated and len(state.hooks) == 2 and state.hooks[1].description.startswith("Sign:")
    assert set(state.affinities) == {"conjuring", "arcane"}
