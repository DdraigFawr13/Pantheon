"""What a fight's move did, on the page before its story is written (MF17.S4, D-252)."""

from typing import Any

from pantheon.engine import answers
from pantheon.engine.legend_rolls import keepable, passable
from pantheon.engine.oaths import rerollable
from pantheon.engine.state import GameState
from pantheon.engine.talent_days import tollable
from pantheon.engine.timeline import Simulation


def final(sim: Simulation) -> bool:
    """Whether nothing the player may still say can change what the dice did, such as a reroll."""
    open_still = (rerollable(sim), tollable(sim), passable(sim), keepable(sim), answers.asked(sim.state))
    return all(o is None for o in open_still)


def card(turn: int, before: GameState, after: GameState, lines: list[str]) -> dict[str, Any]:
    """The page's card, and the bars as the move left them. The story's own screen replaces it all."""
    lost = before.hp - after.hp
    change = f"{lost} lost" if lost > 0 else f"{-lost} gained" if lost < 0 else "none lost"
    bars = ("hp", "max_hp", "mana", "max_mana", "stamina", "max_stamina")
    return {
        "blows": {"turn": turn, "lines": lines, "you": f"Your HP: {after.hp} of {after.max_hp} ({change})"},
        **{bar: getattr(after, bar) for bar in bars},
    }
