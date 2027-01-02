"""How likely the character is to win a fight, found by playing it (MF22.S15).

The fight is played through the engine's own tools from a copy of the character as they stand, allies and
all, so nothing here repeats a rule (GAME-02). Its dice are its own: the real streams are never touched
(GAME-01). The moves are a habit, not a search for the best line: guard from a heavy blow, mend when hurt,
otherwise hit. Which attack to lead with is tried first, in a few fights each. So the chance is what somebody
who plays plainly has; docs/playtests/forecast-2027-01-02.md says how far that is from careful play.
"""

from __future__ import annotations

import ast
import random
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from pantheon.engine import answers, foe_hp, own
from pantheon.engine.state import WON, GameState
from pantheon.engine.timeline import Rules, Simulation

Move = dict[str, Any]
Opens = Callable[[GameState, int], Simulation]  # A copy with the fight begun, on the dice of a seed.
GUARDS = ("ward", "guard", "wall")
ATTACKS = ("bolt", "strike")
MOST_CHOICES = 4  # Options of a skill that asks for one which are tried before it is given up.
MOST_TURNS = 30  # A fight this long is not a win.
TRIED, AGAIN = 3, 6  # Fights to choose what to lead with, and then whether to guard.
TALK = "talk"  # To lead with: talk the foe down.
LOOK, SAFE, MORE = 10, 9, 20  # Fresh fights for the chance, the wins among them that settle it, and more.
HURT = 40  # Percent of HP under which a mend comes first.
_LISTED = re.compile(r"one of (\[.*?\])")


def play(sim: Simulation, move: Move, rnd: random.Random) -> tuple[bool, str]:
    """Play one move, naming a foe or a choice where the engine asks for one. Whether it was accepted, and the
    engine's words: the turn's summary or the refusal."""
    from pantheon.engine.tools import apply_tool  # It calls this module before a fight.

    result = apply_tool(sim, "fight_move", move)
    if not result.accepted and "target" not in move and "target" in result.reason:
        assert sim.state.fight is not None
        move = {**move, "target": [*sim.state.fight.reachable, *sim.state.fight.standing][0].id}
        result = apply_tool(sim, "fight_move", move)
    if not result.accepted and "choice" not in move and (listed := _LISTED.search(result.reason)):
        options = list(ast.literal_eval(listed.group(1)))
        for choice in rnd.sample(options, min(len(options), MOST_CHOICES)):
            result = apply_tool(sim, "fight_move", {**move, "choice": choice})
            if result.accepted:
                break
    if not result.accepted:
        return False, result.reason
    said = [str(result.data.get("summary", ""))]
    while (held := answers.asked(sim.state)) is not None:
        row = next(s for s in sim.rules.data.skills_on(True) if s.id == held.skill)
        choice = rnd.choice(list(own.asks(sim.state, sim.rules.data, row, held.target)))
        answer = {"move": "attack", "stat": move["stat"], "skill": held.skill, "target": held.target}
        result = apply_tool(sim, "fight_move", {**answer, "choice": choice})
        assert result.accepted, result.reason
        said.append(str(result.data.get("summary", "")))
    return True, " ".join(said)


@dataclass(frozen=True)
class Habit:
    """What the character leads with, and whether they guard from a heavy blow."""

    lead: str = ""  # A skill, or empty for the plain attack.
    guards: bool = True


def _moves(state: GameState, forms: dict[str, str], stat: str, habit: Habit) -> list[Move]:
    """This turn's moves by the habit, best first. The last is a plain guard, which is always allowed."""
    assert state.fight is not None
    near = [*state.fight.reachable, *state.fight.standing]
    heavy = next((f for f in state.fight.reachable if f.intent == "heavy"), None)
    foe = min(near, key=lambda f: f.hp)
    found: list[Move] = []
    if state.hp * 100 < HURT * state.max_hp:
        found += [{"move": "cast", "stat": stat, "skill": s} for s, f in forms.items() if f == "mend"]
    if heavy is not None and habit.guards and not state.fight.extra_move:
        found += [{"move": "guard", "stat": stat, "skill": s} for s, f in forms.items() if f in GUARDS]
        found.append({"move": "guard", "stat": stat})
    hit: Move = {"move": "attack", "stat": stat, "target": foe.id}
    with_skill = [s for s, f in reversed(forms.items()) if f in ATTACKS and s != habit.lead]
    if habit.lead == TALK:
        found.append({"move": "settle", "stat": "presence", "target": foe.id})
    elif habit.lead:
        with_skill.insert(0, habit.lead)
    else:
        with_skill = []
    return [*found, *({**hit, "skill": s} for s in with_skill), hit, {"move": "guard", "stat": stat}]


def _fight(state: GameState, rules: Rules, opens: Opens, habit: Habit, seed: int) -> tuple[bool, float]:
    """One fight on dice of its own. Whether it was won, and how it went: the share of the foes' HP taken and
    of the character's own kept."""
    sim, rnd = opens(state, seed), random.Random(seed)
    forms, stat, turns = _forms(sim.state, rules), foe_hp.best_stat(sim.state), 0
    left = full = sum(f.max_hp for f in sim.state.fight.foes) if sim.state.fight is not None else 0
    while sim.state.fight is not None and not sim.state.downed and not sim.state.dead and turns < MOST_TURNS:
        for move in _moves(sim.state, forms, stat, habit):
            if play(sim, move, rnd)[0]:
                break
        else:
            break
        left = sum(f.hp for f in sim.state.fight.foes) if sim.state.fight is not None else left
        turns += 1
    won = any(p["result"] in WON for kind, p in sim.events if kind == "fight_ended")
    kept = 0.0 if sim.state.downed or sim.state.dead else sim.state.hp / sim.state.max_hp
    return won, 1 + kept if won else kept + (1 - left / full if full else 0.0) - 1


def _forms(state: GameState, rules: Rules) -> dict[str, str]:
    usable = state.usable_skills
    return {s.id: str(s.form) for s in rules.data.skills_on(True) if s.id in usable}


def habits(state: GameState, rules: Rules) -> list[Habit]:
    forms = _forms(state, rules)
    leads = [TALK, "", *(s for s, f in forms.items() if f in ATTACKS)]
    return [Habit(lead) for lead in leads]


def chance(state: GameState, rules: Rules, opens: Opens) -> int:
    """How many of 100 such fights the character wins, about; 100 once it is plain that they mostly do."""

    def wins(habit: Habit, seeds: range) -> int:
        return sum(_fight(state, rules, opens, habit, s)[0] for s in seeds)

    look, known = range(1000, 1000 + LOOK), habits(state, rules)
    if wins(known[-1], look) >= SAFE:
        return 100
    tried = {h: [_fight(state, rules, opens, h, s)[1] for s in range(TRIED)] for h in known}
    two = sorted(known, key=lambda h: -sum(tried[h]))[:2]
    again = range(TRIED, TRIED + AGAIN)
    rows = [h for lead in two for h in (lead, replace(lead, guards=False))]
    best = max(rows, key=lambda h: sum(_fight(state, rules, opens, h, s)[1] for s in again))
    won = wins(best, look)
    if won >= SAFE:
        return 100
    return round(100 * (won + wins(best, range(look.stop, look.stop + MORE))) / (LOOK + MORE))
