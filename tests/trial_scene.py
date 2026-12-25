"""Facing a Trial from its opening to its end, for the tests that need one (MF8.S10)."""

import json
from typing import Any

from pantheon.engine import trials
from pantheon.engine.state import STATS
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool


def open_trial(sim: Simulation) -> None:
    """The player goes ahead, and the engine says who judges."""
    trials.begin(sim)
    if sim.trial_opens:
        words = trials.filled(sim.state, sim.rules.data)
        assert (told := apply_tool(sim, "set_trial", words)).accepted, told.reason


def step_check(sim: Simulation, **more: Any) -> dict[str, Any]:
    """The next step, on the best stat the rules leave open."""
    assert sim.state.trial is not None
    left = [s for s in STATS if s != sim.state.trial.last_stat]
    stat = max(left, key=lambda s: sim.state.stats.get(s, 0))
    tier = sim.state.tier + 1
    asked = {"stat": stat, "difficulty": "routine", "challenge_tier": tier, "stakes": "the Trial"}
    return {**asked, "trial": True, **more}


def step(sim: Simulation, **more: Any) -> dict[str, Any]:
    """One step, as a turn of its own."""
    before, sim.events = sim.events, []
    try:
        told = apply_tool(sim, "request_check", step_check(sim, **more))
    finally:
        sim.events = before + sim.events
    assert told.accepted, told.reason
    return told.data


def face(sim: Simulation) -> str:
    """The whole Trial on the dice of the simulation: ascend, setback or breaking."""
    open_trial(sim)
    while sim.state.in_trial:
        step(sim)
    return str(next(p["result"] for t, p in reversed(sim.events) if t == "trial_resolved"))


SCENE = "The bell rang over the salt and the crowd fell quiet.\n\nWren lifted her chin."
FOE = {"name": "Edda Marsh", "person": True}
JUDGE = {"witness": "the rift itself", "witness_kind": "rift", "place": "the salt gate", "foe": FOE}
STRIKE = {"move": "attack", "target": "f1", "stat": "vigor"}
FIGHT_ON = json.dumps(
    {
        "actions": [
            {"label": "Go for the ribs", "fight": {**STRIKE}, "violent": True, "cost": "it can strike back"},
            {"label": "Hold your ground", "fight": {"move": "guard", "stat": "vigor"}},
            {"label": "Tell her it is over", "fight": {"move": "settle", "target": "f1", "stat": "presence"}},
        ]
    }
)


def approaches(*stats: str, tier: int = 2, **more: Any) -> str:
    """What a scene in a Trial ends on: one approach a stat, as `suggest_actions` takes it."""
    asked = {"difficulty": "routine", "challenge_tier": tier, "stakes": "the Trial", "trial": True, **more}
    actions = [{"label": f"Answer the bell with {s}", "check": {"stat": s, **asked}} for s in stats]
    return json.dumps({"actions": actions})


_SCENES = (
    SCENE,
    "Nobody in the yard spoke.\n\nA rope creaked somewhere above the gate.",
    "Rain came in off the flats.\n\nThe old stones drank it and gave nothing back.",
    "Someone lit a lamp.\n\nIts light made the water look nearer than before.",
)


def tell(game: Any, *stats: str, rolled: bool = False) -> str:
    """The prose of a turn that stays in the Trial, its approaches and the commit."""
    scene = _SCENES[game.state()[1] % len(_SCENES)] + ("\n\n<<CHECK>>" if rolled else "")
    code, out = game.narrate(f"{scene}\n\nStep up <<ODDS 1>>, or stand still <<ODDS 2>>.")
    assert code == 0 and "Not accepted" not in out, out
    code, out = game("tool", "suggest_actions", approaches(*stats))
    assert code == 0, out
    code, out = game("commit")
    assert code == 0, out
    return str(out)


def open_session(game: Any, *stats: str) -> str:
    """`session trial`, `go` and the opening's scene, which ends on these approaches."""
    for args in (
        ["trial"],
        ["go"],
        ["tool", "set_trial", json.dumps({**JUDGE, "asks": "to stand your ground"})],
    ):
        code, out = game(*args)
        assert code == 0, out
    return tell(game, *stats)
