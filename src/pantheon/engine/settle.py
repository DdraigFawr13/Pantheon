"""Settling a foe in a fight: talked down, calmed, tricked or scared off (MF2.S2, D-189).

A settle rolls like an attack on its foe, with any stat and no skill. Each passed roll takes HP from
the foe (`foe_hp.talk`), a Triumph twice as much, so wounding it first helps and settling is never a shortcut
(MF9.S3). At 0 HP it gives in: it pays the XP of beating it and teaches as much, but leaves no body to search.
A pinned or disarmed foe is easier to settle, and so is one offered what it really wants (MF16.S18, D-251).
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from pantheon.engine import foe_hp, rifts
from pantheon.engine.checks import Outcome
from pantheon.engine.fight_tricks import check_told
from pantheon.engine.offers import plain
from pantheon.engine.state import Fight, Foe, GameState, settled_before
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

PASSES = {Outcome.TRIUMPH: 2, Outcome.SUCCESS: 1, Outcome.SUCCESS_AT_COST: 1, Outcome.FAILURE: 0}
MOVE = "settle"


class Offer(BaseModel):
    """A really good offer, as two facts. The engine checks the words and works out the odds."""

    model_config = ConfigDict(extra="ignore")

    gives: str = Field(
        description="What the character offers: 1 to 12 words copied exactly from the player's own move, or "
        "from the label of the action you suggest."
    )
    wants: str = Field(
        description="2 to 12 words copied exactly from a scene the player has read, which show that this foe "
        "wants or needs just that."
    )


def bonuses(state: GameState, data: GameData, move: str | None, target: str | None) -> list[tuple[str, int]]:
    """What the foe's state adds to a settle roll, by name: its best `settle_bonus`, once."""
    if move != MOVE or state.fight is None:
        return []
    foe = next((f for f in state.fight.standing if f.id == target), None)
    known = (
        [data.condition_of(c) for c, left in foe.conditions.items() if left > 0] if foe is not None else []
    )
    helps = [(c.settle_bonus, c.name) for c in known if c is not None and c.settle_bonus]
    if not helps:
        return []
    amount, name = max(helps)
    return [(f"{name.capitalize()} foe", amount)]


def offer_bonus(data: GameData, offer: Offer | None) -> tuple[tuple[str, int], ...]:
    """What a really good offer adds to the roll, by name."""
    amount = data.combat.offer_bonus if offer is not None else 0
    return (("Really good offer", amount),) if amount else ()


def check_offer(told: Sequence[str], said: str, offer: Offer, foe: Foe) -> None:
    """Refuse an offer that the player didn't make, or that no told scene shows the foe to want. `said` is the
    player's move, or the label of a suggested one."""
    gives = plain(offer.gives)
    if not 1 <= len(gives.split()) <= 12 or f" {gives} " not in f" {plain(said)} ":
        raise Rejected(
            "offer.gives is 1 to 12 words copied from the player's own move, or from the label of a "
            "suggested one; leave offer out if nothing is offered"
        )
    check_told(told, offer.wants, "offer.wants", foe.name)


def check(state: GameState, data: GameData, skill: str | None, trait: bool) -> None:
    """Refuse a settle that cannot be, from state alone, so the odds and the roll agree (GAME-02)."""
    if skill is not None:
        raise Rejected("settle takes no skill: the character's words or wits do it")
    if trait:
        raise Rejected("settle cannot call on the class's trait")
    if last_guardian(state, data):
        raise Rejected("the rift's last guardian cannot be settled; it must be beaten")


def last_guardian(state: GameState, data: GameData) -> bool:
    """The rift's last floor, whose guardian must be beaten (D-189). The foe of a Trial is not it, nor is
    anybody in a story's own rift (D-264)."""
    if state.in_trial_fight or state.in_story_rift:
        return False
    here = rifts.current(state, data)
    return here is not None and here[1].n == here[0].floors[-1].n


def settle(sim: Simulation, foe: Foe, outcome: Outcome) -> str:
    """Apply a settle roll to its foe. Returns the engine's line."""
    passes = PASSES[outcome]
    if not passes:
        return f"{foe.name} will not hear it."
    lost = _take(sim, foe, passes, passes * foe_hp.talk(sim.state, sim.rules.data, foe, sim.rolled))
    if foe.hp:
        return f"{foe.name} wavers, unhurt: {lost} closer to giving in, {foe.hp} to go."
    return f"{foe.name} gives in and is out of the fight, alive."


def _take(sim: Simulation, foe: Foe, hits: int, amount: int) -> int:
    amount = min(amount, foe.hp)
    left = foe.hp - amount
    again = not left and foe.creature is None and settled_before(sim.state, foe.name)
    sim.emit(
        "foe_settled",
        {
            "foe": foe.id,
            "name": foe.name,
            "hits": hits,
            "damage": amount,
            "left": left,
            **({"again": True} if again else {}),
        },
    )
    return amount


def give_in(sim: Simulation, foe: Foe) -> None:
    """The foe gives in at once, whatever it had left: a rare skill did it (D-208)."""
    _take(sim, foe, foe.hits_left, foe.hp)


def won_as(fight: Fight) -> str:
    """How a fight with nobody left standing ended. The one more foe a companion brings does not count
    (D-170), and a Trial's foe beaten either way is `trial`, which is a win for nothing but the Trial (D-233).
    """
    if fight.trial:
        return "trial"
    return "settled" if any(f.settled and not f.extra for f in fight.foes) else "victory"


def gave_in(sim: Simulation) -> bool:
    """Whether a foe gave in this turn: the engine has seen to its XP."""
    return any(t == "foe_settled" and not p["left"] for t, p in sim.events)
