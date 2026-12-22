"""A place of your own: buying it, building its rooms, and what they give (MF.S8, D-176).

Only the player spends on a home: `buy`, `rename`, `build` and `sell` are player commands, never narrator
tools. It gives nothing in a fight. Every number is in `world/data/home.yaml`; nothing here rolls.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import jobs
from pantheon.engine.loot import format_cp
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, HomeGives, HomeRoom, HomeRules

NAME_MAX = 40


def _rules(data: GameData) -> HomeRules:
    if data.home is None:
        raise Rejected("there are no homes in this world")
    return data.home


def _town_name(data: GameData, town: str) -> str:
    place = data.regions.place_of(town)
    return place.name if place is not None else town


def title(state: GameState, data: GameData) -> str:
    """The player's name for it, or where it stands."""
    assert state.home is not None
    return state.home.name or f"Your home in {_town_name(data, state.home.town)}"


def at_home(state: GameState, data: GameData) -> bool:
    """Anywhere in the home's town counts, an inn or a street too; inside a rift does not."""
    return state.home is not None and state.rift is None and jobs.town_of(state, data) == state.home.town


# What the player does.


def _busy(state: GameState) -> str:
    """Why nothing about a home can be settled now, or nothing."""
    if state.fight is not None:
        return "Not in the middle of a fight."
    if state.rift is not None:
        return "Not inside a rift."
    return "Not while you are Downed." if state.downed else ""


def _refuse_busy(state: GameState) -> None:
    if reason := _busy(state):
        raise Rejected(reason)


def _pay(sim: Simulation, cost: int, what: str) -> None:
    if sim.state.purse_cp < cost:
        raise Rejected(f"{what} costs {format_cp(cost)}; you have {format_cp(sim.state.purse_cp)}")
    sim.emit("currency_changed", {"delta_cp": -cost, "reason": what})


def place_price(data: GameData, town: str) -> int:
    rules = _rules(data)
    return rules.place_cp * rules.place_percent.get(town, 100) // 100


def buy(sim: Simulation) -> None:
    state, data = sim.state, sim.rules.data
    if state.home is not None:
        raise Rejected("you already have a home; sell it first")
    _refuse_busy(state)
    town = jobs.town_of(state, data)
    if town is None:
        raise Rejected("a home stands in a town with a job board; go to one first")
    name, cost = _town_name(data, town), place_price(data, town)
    _pay(sim, cost, f"a place in {name}")
    sim.emit("home_bought", {"town": town, "name": name, "cost_cp": cost})


def rename(sim: Simulation, name: str) -> None:
    name = name.strip()
    if sim.state.home is None:
        raise Rejected("you have no home to name")
    if not 1 <= len(name) <= NAME_MAX or not name.isprintable():
        raise Rejected(f"a home's name is one line of 1 to {NAME_MAX} characters")
    sim.emit("home_named", {"name": name})


def build(sim: Simulation, room_id: str) -> None:
    state, data = sim.state, sim.rules.data
    if state.home is None:
        raise Rejected("you have no home to build in")
    room = _rules(data).room(room_id)
    if room is None:
        raise Rejected(f"no such room; build one of: {', '.join(r.id for r in _rules(data).rooms)}")
    if room.id in state.home.rooms:
        raise Rejected(f"your home already has a {room.name.lower()}")
    _refuse_busy(state)
    if not at_home(state, data):
        raise Rejected(f"go home to {_town_name(data, state.home.town)} to build")
    _pay(sim, room.cost_cp, f"a {room.name.lower()} at home")
    sim.emit("home_built", {"room": room.id, "name": room.name, "cost_cp": room.cost_cp})


def sale_price(state: GameState, data: GameData) -> int:
    if state.home is None:
        raise Rejected("you have no home to sell")
    return state.home.spent_cp * _rules(data).sell_percent // 100


def sell(sim: Simulation) -> None:
    back = sale_price(sim.state, sim.rules.data)
    _refuse_busy(sim.state)
    sim.emit("home_sold", {"name": title(sim.state, sim.rules.data), "back_cp": back})
    sim.emit("currency_changed", {"delta_cp": back, "reason": "the sale of your home"})


# What it gives.


def _room(state: GameState, data: GameData, gives: HomeGives) -> HomeRoom | None:
    """The built room that gives this, while the character is at home."""
    if state.home is None or data.home is None or not at_home(state, data):
        return None
    return next((r for r in data.home.rooms if r.gives == gives and r.id in state.home.rooms), None)


def after_rest(sim: Simulation) -> None:
    """A full rest that ends at home: the day's Rested bonus, and the herb bed's tonic."""
    state, data = sim.state, sim.rules.data
    if state.home is None or data.home is None or not at_home(state, data):
        return
    if state.home.rested_day != state.day:
        sim.emit("home_rested", {"day": state.day})
    bed, item = _room(state, data, "tonics"), data.home.tonic_item
    if bed is None or state.home.tonic_day == state.day:
        return
    count = min(bed.value, data.home.tonic_hold - state.inventory.get(item, 0))
    if count > 0:
        sim.emit("item_changed", {"item": item, "quantity": count, "reason": "your herb bed"})
        sim.emit("home_tonic", {"day": state.day})


def rested_bonus(state: GameState, data: GameData, trial_hook: int | None) -> tuple[tuple[str, int], ...]:
    """What a night at home adds to the next plain check: never a fight's, and never a Trial's."""
    if not state.rested or data.home is None or state.fight is not None or trial_hook is not None:
        return ()
    return (("Rested at home", data.home.rested_bonus),)


def work_bonus(state: GameState, data: GameData) -> list[tuple[str, int]]:
    room = _room(state, data, "work_bonus")
    return [(room.name, room.value)] if room is not None else []


def yard_points(state: GameState, data: GameData, days: int) -> int:
    """Training points on top of one a day."""
    room = _room(state, data, "training_days")
    return days // room.value if room is not None else 0


def cure_cost(state: GameState, data: GameData) -> int | None:
    """What a healer who comes to the sickroom asks, or None where none comes."""
    room = _room(state, data, "cure_cost_cp")
    return room.value if room is not None else None


# What the narrator and the player read.


def _bed_text(rules: HomeRules) -> str:
    return (
        f"The first full rest here each day gives +{rules.rested_bonus} on your next plain check. "
        "Fights, spells, crafting, gathering and Trials don't count."
    )


def _room_text(room: HomeRoom, data: GameData) -> str:
    match room.gives:
        case "work_bonus":
            return f"+{room.value} on crafting and gathering here."
        case "tonics":
            item = data.item_of(_rules(data).tonic_item)
            assert item is not None  # The loader checks it.
            hold = _rules(data).tonic_hold
            return f"{room.value} {item.name.lower()} when you rest here, once a day, up to {hold} carried."
        case "training_days":
            return f"1 extra training point for every {room.value} days you train here in one go."
        case "cure_cost_cp":
            cure = data.rewards.healer_cure
            return (
                f"A healer comes to you: curing an Injury costs {format_cp(room.value)} instead of "
                f"{format_cp(cure.cost_cp)}. It still takes {cure.days} days."
            )


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's line about the home, when there is one."""
    if state.home is None or data.home is None:
        return []
    where = "is there now" if at_home(state, data) else "is away"
    stands = f", in {_town_name(data, state.home.town)}" if state.home.name else ""
    rooms = [
        f"{r.name} ({_room_text(r, data).rstrip('.')})" for r in data.home.rooms if r.id in state.home.rooms
    ]
    return [
        f"Home: {title(state, data)}{stands}; the character {where}. Rooms: {'; '.join(['a bed', *rooms])}."
    ]


def _off(state: GameState, cost: int, where: str = "") -> str:
    """Why a button is off: a reason to wait, the wrong place, or too little coin."""
    short = cost - state.purse_cp
    return _busy(state) or where or (f"You are {format_cp(short)} short." if short > 0 else "")


def screen(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The home card, ready to show: what is owned and what could be added, or a place to buy here."""
    rules = data.home
    if rules is None:
        return None
    if state.home is None:
        town = jobs.town_of(state, data)
        if town is None:
            return None
        cost = place_price(data, town)
        return {
            "pitch": f"For {format_cp(cost)} you can own a place here in {_town_name(data, town)} and add "
            "rooms to it as you earn.",
            "buy": f"Buy a place · {format_cp(cost)}",
            "off": _off(state, cost),
        }
    here, town_name = at_home(state, data), _town_name(data, state.home.town)
    where = "" if here else f"You build when you are in {town_name}."
    owned = [("Your bed", f"+{rules.rested_bonus} ready" if state.rested else "", _bed_text(rules))]
    owned += [(r.name, "", _room_text(r, data)) for r in rules.rooms if r.id in state.home.rooms]
    return {
        "name": title(state, data),
        "sub": "You are here" if here else f"You are away · it stands in {town_name}",
        "rooms": [{"name": n, "pill": p, "gives": g, "repair": "", "off": ""} for n, p, g in owned],
        "next": [
            {
                "id": r.id,
                "name": r.name,
                "gives": _room_text(r, data),
                "price": format_cp(r.cost_cp),
                "off": _off(state, r.cost_cp, where),
            }
            for r in rules.rooms
            if r.id not in state.home.rooms
        ],
    }
