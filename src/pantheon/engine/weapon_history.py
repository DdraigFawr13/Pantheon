"""What a weapon has been through (MF19.S2b, D-265): how the character got it, how they improved it, and the
three best foes their own attacks brought down with it.

`state.py` folds the events that were always saved through here, so an old save has its history too. This
changes no roll and no reward, and the narrator is not told. The words are in `ui/cli/weapon_cards.py`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from pantheon.engine.state import Foe, GameState
    from pantheon.engine.timeline import Simulation

BEST = 3  # How many foes a weapon keeps.
START = "Origin kit"  # The reason on what a character starts with.
# A foe's HP lost to these was not the character's doing: their companion's blows, and those of other foes.
NOT_THEIRS = ("companion", "stray", "deflect")


class Spot(BaseModel):
    """When and where something happened, as the state had it."""

    minutes: int
    place: str | None = None  # None before any travel: the first town.
    rift: str | None = None


class Came(BaseModel):
    """How a piece came to the character."""

    item: str  # What it was then.
    reason: str
    made: bool = False
    found: bool = False  # Better gear that turned up (`gear.find`): the reason is who or what had it.
    spot: Spot


class Step(BaseModel):
    """One improvement: what the piece gave before and after (`gear.gives`)."""

    minutes: int
    was: dict[str, int]
    now: dict[str, int]


class Felled(BaseModel):
    """A foe a weapon brought down. Of each kind it keeps one: the best, and the newest of equals."""

    kind: str
    name: str
    tier: int
    elite: bool
    spot: Spot
    since: int  # The minute its kind joined the best at this rank.


class WeaponHistory(BaseModel):
    named: int | None = None  # The minute the player gave it the name it has.
    steps: list[Step] = Field(default_factory=list)
    best: list[Felled] = Field(default_factory=list)  # Best first.


# The fold ---------------------------------------------------------------------------------------------------


def spot_of(state: GameState) -> Spot:
    return Spot(minutes=state.minutes, place=state.place, rift=state.rift.rift if state.rift else None)


def _arrives(state: GameState, came: Came) -> None:
    """The first copy held and the latest are kept: the first is the one that gets improved and named."""
    state.came[came.item] = [*state.came.get(came.item, [])[:1], came]


def item_changed(state: GameState, payload: dict[str, Any]) -> None:
    """After the pack has changed. An event does not say what kind of item it is, so every kind is noted."""
    item, left = payload["item"], state.inventory.get(payload["item"], 0)
    if payload["quantity"] > 0:
        reason = payload.get("reason", "")
        made = reason.startswith("crafted (")
        _arrives(
            state, Came(item=item, reason=reason, made=made, found="gives" in payload, spot=spot_of(state))
        )
    elif not left:
        state.came.pop(item, None)
        state.weapons.pop(item, None)
    elif left == 1 and item in state.came:
        del state.came[item][1:]


def improved(state: GameState, payload: dict[str, Any]) -> None:
    """The piece has become the next step's item, and takes its history along."""
    old, new = payload["from"], payload["to"]
    if old is None:
        _arrives(state, Came(item=new, reason=payload["reason"], made=True, spot=spot_of(state)))
    elif came := state.came.pop(old, []):
        state.came[new] = came[:1]
        if state.inventory.get(old):  # Another copy stays as it was.
            state.came[old] = came[-1:]
    if payload["slot"] != "weapon":
        return
    history = state.weapons.pop(old, None) if old is not None else None
    history = history or WeaponHistory()
    if payload["own_name"] is None:
        history.named = None
    elif payload["name"] != payload["piece"]:
        history.named = state.minutes
    if payload["was"] is not None:
        history.steps.append(Step(minutes=state.minutes, was=payload["was"], now=payload["now"]))
    state.weapons[new] = history


def foe_fell(state: GameState, foe: Foe, source: str | None) -> None:
    """A loss of HP has brought this foe down. It counts for the weapon in use if the character did it."""
    weapon = state.equipped.get("weapon")
    if state.conjured or weapon is None or source in NOT_THEIRS:
        return
    history = state.weapons.setdefault(weapon, WeaponHistory())
    kind, elite = foe.creature or foe.name.casefold(), foe.worth == "elite"
    old = next((f for f in history.best if f.kind == kind), None)
    if old is not None and (old.tier, old.elite) > (foe.tier, elite):
        return
    same = old is not None and (old.tier, old.elite) == (foe.tier, elite)
    since = old.since if old is not None and same else state.minutes
    new = Felled(kind=kind, name=foe.name, tier=foe.tier, elite=elite, spot=spot_of(state), since=since)
    others = [f for f in history.best if f.kind != kind]
    ranked = sorted([new, *others], key=lambda f: (f.tier, f.elite, f.spot.minutes), reverse=True)
    history.best = ranked[:BEST]


# The one line in the Ledger ---------------------------------------------------------------------------------


def elites(state: GameState) -> frozenset[tuple[str, int]]:
    """The elites that weapons remember. An improvement changes a weapon's item, so none is named here."""
    return frozenset((f.kind, f.since) for h in state.weapons.values() for f in h.best if f.elite)


def settle(sim: Simulation) -> None:
    """At a turn's end: a line for each elite that joined the best of a weapon in it."""
    from pantheon.engine import gear  # It reads the timeline, which reads this module.

    for item, history in sim.state.weapons.items():
        row = sim.rules.data.item_of(item)
        for foe in history.best:
            if row is not None and foe.elite and (foe.kind, foe.since) not in sim.remembered:
                sim.emit("weapon_remembers", {"weapon": gear.called(sim.state, row), "foe": foe.name})
