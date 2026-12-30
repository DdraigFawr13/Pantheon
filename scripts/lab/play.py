"""A player that needs no hand-written plan: its moves, and how a fight went.

Here is what it can do in a turn and how a fight is judged. `plan.py` finds how a hand is best played and
`choice.py` when a skill is the best move. The engine plays it all (GAME-02), and every die comes from a seed
(GAME-01).
"""

from __future__ import annotations

import ast
import random
import re
from collections.abc import Sequence
from typing import Any

import balance_sim as bench

from lab.hand import GUARDS, skill_of
from pantheon.engine import answers, own
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool

Move = dict[str, Any]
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
MOST_CHOICES = 4
_LISTED = re.compile(r"one of (\[.*?\])")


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


def play(sim: Simulation, move: Move, rnd: random.Random) -> tuple[bool, str]:
    """Play one move, naming a foe or a choice where the engine asks for one. Whether it was accepted, and the
    engine's words: the turn's summary or the refusal."""
    result = apply_tool(sim, "fight_move", move)
    # A skill can require both fields in either order. Retry only a missing field.
    pending = [move]
    while not result.accepted:
        trial = pending.pop()
        if "target" not in trial and "target" in result.reason:
            pending.extend({**trial, "target": t} for t in reversed(targets(sim.state)))
        elif "choice" not in trial and (listed := _LISTED.search(result.reason)):
            options = ast.literal_eval(listed.group(1))
            picks = rnd.sample(options, min(len(options), MOST_CHOICES))
            pending.extend({**trial, "choice": pick} for pick in reversed(picks))
        if not pending:
            break
        result = apply_tool(sim, "fight_move", pending[-1])
    if not result.accepted:
        return False, result.reason
    said = [str(result.data.get("summary", ""))]
    while (held := answers.asked(sim.state)) is not None:
        row = skill_of(sim.rules.data, held.skill)
        choice = rnd.choice(list(own.asks(sim.state, sim.rules.data, row, held.target)))
        answer = {"move": "attack", "stat": move["stat"], "skill": held.skill, "target": held.target}
        result = apply_tool(sim, "fight_move", {**answer, "choice": choice})
        assert result.accepted, result.reason
        said.append(str(result.data.get("summary", "")))
    return True, " ".join(said)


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
