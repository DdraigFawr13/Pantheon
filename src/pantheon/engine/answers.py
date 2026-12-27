"""A choice after the roll (MF7.S8, D-216; docs/specs/pathfinder.md): an attack skill that asks the player
something once its roll is clean (`Path.asks`).

The attack is paid for and rolled as any is. If it works, nothing happens yet: the skill, its target and its
result wait on the fight, and every other move is refused. The next `fight_move` names the same skill with
the `choice`. It costs nothing and rolls nothing, and the exchange goes on from where it stopped.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.own.parts import CHOSEN, note
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Skill

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

ASKED = "asked"  # On the fight: the skill, target, result, the Talent called on with it and the stat.
# What an answer may not bring along: it is the end of a move that is already made.
EXTRAS = (
    "rare",
    "trait",
    "talent",
    "which_talent",
    "weave",
    "order",
    "long",
    "item",
    "ally_trait",
    "also",
    "grown",
)
PRICES = ("overspend", "pay_with_hp", "pay_with_stamina", "pay_with_coin")


@dataclass(frozen=True)
class Asked:
    skill: str
    target: str
    outcome: Outcome
    act: str | None
    stat: str | None = None  # The one it rolled; a save from before foes had HP doesn't say.
    also: tuple[str, ...] = ()  # The other foes the player named (D-240).


def asked(state: GameState) -> Asked | None:
    """The attack that waits for the player's answer, if one does."""
    held = state.fight.own_words.get(ASKED) if state.fight is not None else None
    if held is None:
        return None
    skill, target, outcome, act, *stat = held.split("|")
    also = tuple(stat[1].split()) if len(stat) > 1 else ()
    return Asked(skill, target, Outcome(outcome), act or None, stat[0] if stat else None, also)


def chips(state: GameState, data: GameData) -> list[str]:
    """What waits for the player's answer, beside what else is at work on the character."""
    held = asked(state)
    if held is None:
        return []
    skill = _skill(state, data, held)
    choices = [_named(state, held, c) for c in own.asks(state, data, skill, held.target)]
    return [f"{skill.name} works: choose now ({' or '.join(choices)})"]


def _named(state: GameState, held: Asked, choice: str) -> str:
    """A choice as the player reads it: a foe by its name, the one the skill was used on as itself."""
    does, _, at = choice.partition(" ")
    foe = next((f for f in state.fight.foes if f.id == at), None) if state.fight is not None else None
    if foe is None:
        return choice
    return f"{does} {'itself' if foe.id == held.target else foe.name}"


def refuse_others(state: GameState, data: GameData) -> None:
    """Refuse whatever is not the answer while one is waited for, before anything is spent."""
    if (held := asked(state)) is not None:
        raise Rejected(_how(state, data, held))


def _how(state: GameState, data: GameData, held: Asked) -> str:
    skill = _skill(state, data, held)
    choices = list(own.asks(state, data, skill, held.target))
    return (
        f"{skill.name} has been rolled and waits for the player's choice: fight_move with move attack, skill "
        f"{held.skill}, target {held.target} and choice one of {choices}"
    )


def _skill(state: GameState, data: GameData, held: Asked) -> Skill:
    skill = skill_data(state, data, held.skill)
    assert skill is not None
    return skill


def check(state: GameState, data: GameData, args: FightMove, held: Asked) -> Skill:
    """The skill that is waiting, or Rejected if this move does not answer it (GAME-02)."""
    skill = _skill(state, data, held)
    mine = args.move == "attack" and (args.skill or "").lower() == held.skill
    answers = args.choice in own.asks(state, data, skill, held.target) and args.target in (None, held.target)
    if not (mine and answers) or any(getattr(args, x) for x in (*EXTRAS, *PRICES)):
        raise Rejected(_how(state, data, held))
    return skill


def check_offers(state: GameState, data: GameData, offers: Sequence[FightMove | None], held: Asked) -> None:
    """While an answer is waited for, the suggested actions are its choices, one action each."""
    skill = _skill(state, data, held)
    for args in offers:
        if args is None:
            raise Rejected(_how(state, data, held))
        check(state, data, args, held)
    choices = own.asks(state, data, skill, held.target)
    if sorted(str(a.choice) for a in offers if a is not None) != sorted(choices):
        raise Rejected(f"offer one action for each choice, and nothing else: {list(choices)}")


def ask(
    sim: Simulation, skill: Skill, target: str, outcome: Outcome, act: str | None, opened: int, stat: str
) -> dict[str, Any]:
    """The roll is clean: the move stops here until the player has chosen."""
    state, data = sim.state, sim.rules.data
    held = Asked(skill.id, target, outcome, act, stat, sim.also)
    named = [" ".join(held.also)] if held.also else []
    note(sim, ASKED, "|".join((held.skill, held.target, held.outcome.value, held.act or "", stat, *named)))
    own.between(sim, opened)  # Its events come before those the second half reads.
    assert state.fight is not None
    foe = next(f for f in state.fight.foes if f.id == target)
    return {
        "hits": 0,
        "foe_hp_left": foe.hp,
        "block_percent": 0,
        "damage": 0,
        "hp": state.hp,
        "max_hp": state.max_hp,
        "fight_over": False,
        "choose": list(own.asks(state, data, skill, held.target)),
        "summary": f"{skill.name} works, and nothing has happened yet: the player chooses now. Offer one "
        f"action for each choice. {_how(state, data, held)}. It rolls nothing and costs nothing.",
    }


def answer(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """The player has chosen: the rest of the exchange."""
    opened = len(sim.events)
    held = asked(sim.state)
    assert held is not None
    skill = check(sim.state, sim.rules.data, args, held)
    note(sim, ASKED, None)
    sim.also = held.also
    choose(sim, skill, str(args.choice))
    done = resolve_exchange(
        sim,
        "attack",
        held.target,
        held.outcome,
        skill,
        held.act,
        opened=opened,
        stat=held.stat,
        heard=([], 0),  # They were, before the player was asked.
    )
    if sim.state.fight is not None:
        note(sim, f"{CHOSEN}{skill.id}", None)
    return {"check_id": None, "outcome": held.outcome.value, **done}


def choose(sim: Simulation, skill: Skill, choice: str) -> None:
    """The skill's rule reads the answer with `chosen`; the fight cards call this on a copy."""
    note(sim, f"{CHOSEN}{skill.id}", choice)
