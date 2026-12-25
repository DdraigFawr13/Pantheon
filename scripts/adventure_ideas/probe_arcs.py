"""What a written adventure can and cannot do on the arc engine of 2026-12-25.

For docs/research/2026-12-25-adventure-ideas.md; not in the test suite. From the repo root:
`uv run python -m pytest -s -p no:cacheprovider scripts/adventure_ideas/probe_arcs.py`
"""

from pathlib import Path

import pytest
import yaml

from pantheon.engine import arcs
from pantheon.engine.due import mark_due
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.world.arcs import load_arcs
from pantheon.world.schemas import Arc
from tests.engine.test_tools import sworn
from tests.test_m4_arcs import RULES, WORLD, _next

ARCS = Path(__file__).parent / "arcs"


def _arrived() -> Simulation:
    """A sworn character at Level 3 on the Rooks' Road, with the first step of the probe story due."""
    built = sworn()
    data = WORLD.data.model_copy(update={"arcs": load_arcs(ARCS, WORLD.data, set(WORLD.flags))})
    sim = Simulation(built.state, built.rng, Rules(data, RULES.flag_setters), built.turn + 1)
    mark_due(sim)
    assert "pm_arrive" not in sim.state.beats_due
    sim.state.level, sim.state.place = 3, "rooks_road"
    sim = _next(sim)
    mark_due(sim)
    return sim


def test_a_story_runs_from_a_place_with_no_day_passing() -> None:
    sim = _arrived()
    assert "pm_arrive" in sim.state.beats_due
    arcs.record(sim, "pm_arrive", "done", "yes", "stay")
    sim = _next(sim)
    mark_due(sim)
    arcs.record(sim, "pm_truth", "done", "found out", "one")
    with pytest.raises(Exception, match="already"):
        arcs.record(sim, "pm_truth", "done", "found out more", "two")
    sim = _next(sim)
    mark_due(sim)
    arcs.record(sim, "pm_end", "done", "ended", "left")
    assert sim.state.day == 0


def test_the_narrators_tool_refuses_a_step_with_no_passed_roll() -> None:
    sim = _arrived()
    args = {"beat_id": "pm_arrive", "outcome": "done", "reason": "says yes", "way": "stay"}
    result = apply_tool(sim, "record_beat", args)
    print(result)
    assert "only after a check that paid off" in str(result)


@pytest.mark.parametrize("extra", [{"xp": "major"}, {"items": ["core_glass"]}, {"title": "stairbreaker"}])
def test_a_step_cannot_pay(extra: dict[str, object]) -> None:
    raw = yaml.safe_load((ARCS / "mystery.yaml").read_text(encoding="utf-8"))
    raw["beats"][2]["ways"][0]["effects"] = extra
    with pytest.raises(ValueError, match="Extra inputs"):
        Arc.model_validate(raw)
