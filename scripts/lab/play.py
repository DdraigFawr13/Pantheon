"""A player that needs no hand-written plan: its moves, and how a fight went.

Here is what it can do in a turn and how a fight is judged. `plan.py` finds how a hand is best played and
`choice.py` when a skill is the best move. The engine plays it all (GAME-02), and every die comes from a seed
(GAME-01).
"""

from __future__ import annotations

from collections.abc import Sequence

import balance_sim as bench

from lab.hand import GUARDS, skill_of
from pantheon.engine.forecast import Move
from pantheon.engine.forecast import play as play  # The game's own forecast plays by it too.
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation

MOVE_OF = {"bolt": "attack", "strike": "attack", **dict.fromkeys(GUARDS, "guard"), "move": "flee",
           "mend": "cast", "bind": "cast", "sense": "cast"}  # fmt: skip
PLAIN_ATTACK, PLAIN_GUARD = "a plain attack", "a plain guard"
FIGHTS: dict[str, tuple[str, ...]] = {
    "1 standard": ("standard",),
    "3 minions": ("minion",) * 3,
    "2 standard": ("standard",) * 2,
    "1 elite": ("elite",),
    "2 elites": ("elite",) * 2,
}


def targets(state: GameState) -> list[str]:
    """The first foe in reach, and the one about to strike hard if it is another."""
    assert state.fight is not None
    near = [*state.fight.reachable, *state.fight.standing]
    return list(dict.fromkeys([near[0].id, *(f.id for f in near if f.intent == "heavy")][:2]))


def moves_for(sim: Simulation, stat: str, skill_id: str) -> list[Move]:
    form = str(skill_of(sim.rules.data, skill_id).form)
    base: Move = {"move": MOVE_OF[form], "stat": stat, "skill": skill_id}
    aimed = form not in (*GUARDS, "move", "mend")
    return [{**base, "target": t} for t in targets(sim.state)] if aimed else [base]


def plain_moves(sim: Simulation, stat: str) -> list[tuple[str, Move]]:
    hits = [(PLAIN_ATTACK, {"move": "attack", "stat": stat, "target": t}) for t in targets(sim.state)]
    return [*hits, (PLAIN_GUARD, {"move": "guard", "stat": stat})]


def over(sim: Simulation) -> bool:
    return sim.state.fight is None or sim.state.downed or sim.state.dead


def start(sim: Simulation, threats: Sequence[str]) -> None:
    foes = [
        {"name": f"Foe {n}", "tier": max(1, sim.state.tier), "threat": t, "affinity": None, "person": True}
        for n, t in enumerate(threats, 1)
    ]
    bench._start(sim, foes)


def foe_hp(sim: Simulation) -> int:
    return sum(f.hp for f in sim.state.fight.foes) if sim.state.fight is not None else 0


def won(sim: Simulation) -> bool:
    ended = [p["result"] for t, p in sim.events if t == "fight_ended"]
    return sim.state.fight is None and bool(ended) and ended[-1] in bench.WON


def worth(sim: Simulation, foes_before: int) -> float:
    """How a try went: the share of the character's HP left, and the share of the foes' HP gone since the
    moment. Falling costs a whole point more, and a fight lost any other way counts the foes as untouched."""
    kept = 0.0 if sim.state.downed or sim.state.dead else sim.state.hp / sim.state.max_hp
    gone = 1 - foe_hp(sim) / foes_before if sim.state.fight is not None else 1.0 if won(sim) else 0.0
    return kept + gone - (1.0 if sim.state.downed or sim.state.dead else 0.0)
