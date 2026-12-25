"""What improving a piece of gear does and takes, in the player's words (MF12.S5c, D-238): for the Ledger and
the cards of the professions, salvage and the rare part. Every number is read from the engine."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import gear, improve, jobs, professions
from pantheon.engine.loot import format_cp
from pantheon.engine.state import GameState
from pantheon.ui.cli.cards import a, listed
from pantheon.world.schemas import GameData


def change(was: dict[str, int] | None, now: dict[str, int]) -> str:
    """What the step does beside what the piece did: damage, or HP off each attack."""
    if "damage" in now:
        return f"damage {was['damage']} to {now['damage']}" if was else f"damage {now['damage']}"
    if was == now:  # Too small a step for the rounded number: it still takes HP off some blows.
        return "some attacks on you do 1 HP less than now"
    less = f"each attack on you does {now['less_hp']} HP less"
    return f"{less}, not {was['less_hp']}" if was else less


def can(offers: Sequence[dict[str, Any]]) -> str:
    """What a rare part would do, each choice with its numbers."""
    said = []
    for o in offers:
        does = f"improve your {o['piece']}" if o["piece"] else f"make {a(o['step'].lower())}"
        said.append(f"{does} ({change(o['was'], o['now'])})")
    return listed(said, "or")


def now(state: GameState, data: GameData) -> str:
    """What the character could do with a rare part, or nothing."""
    offers = [vars(o) for o in gear.offers(state, data)]
    return can(offers) if offers else ""


def trades(data: GameData) -> list[str]:
    """The professions that improve gear."""
    return [p for p, t in data.crafts.trades.items() if t.works]


def makers(data: GameData) -> list[str]:
    """The professions whose tonics or meals salvage makes finer."""
    return list(dict.fromkeys(r.profession for r in data.crafts.recipes if improve.takes_salvage(data, r)))


def needs(state: GameState, data: GameData) -> list[str]:
    """What an improvement takes, what the pack holds of it, and what a town charges for the rest."""
    terms = data.crafts.improve
    assert terms is not None  # Only cards of what it names ask.
    tier = min(max(1, state.tier), max(terms.salvage_by_tier))
    salvage, part = professions.salvage_held(state, data), state.inventory.get(terms.part, 0)
    needed = terms.salvage_by_tier[tier]
    short, item = max(0, needed - salvage), data.item_of(terms.salvage)
    price = format_cp(item.value_cp * short) if item is not None else ""
    where = "this town" if jobs.town_of(state, data) else "a town with a job board"
    rest = f" The other {short} cost {price} in {where}." if short else ""
    lost = needed * data.rewards.profession.failure_lose_percent // 100
    return [
        f"It takes 1 rare part, {needed} salvage and {terms.hours} hours. You have {part} rare "
        f"{'part' if part == 1 else 'parts'} and {salvage} salvage.{rest}",
        f"If it fails, you lose {lost} salvage. You never lose the rare part or your gear.",
    ]
