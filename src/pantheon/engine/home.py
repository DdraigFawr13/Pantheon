"""A place of your own: buying it, building its rooms, what they give, who lives there and what trouble at the
door does to it (MF.S8, D-176).

Only the player spends on a home or says who moves in: `buy`, `rename`, `build`, `repair`, `sell`, `answer`
and `part` are player commands, never narrator tools. It gives nothing in a fight. Every number is in
`world/data/home.yaml`; the one roll, which room trouble shuts, is on the `home` stream.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import grudges, jobs, past, trust
from pantheon.engine.checks import adds
from pantheon.engine.loot import format_cp
from pantheon.engine.state import GameState, Hook, Housemate, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, HomeGives, HomeRoom, HomeRules

NAME_MAX = 40
MAX_TIERS_ABOVE = 1  # Nobody further above the character moves in with them.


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
    assert sim.state.home is not None
    _decline(sim, "lapsed")
    for mate in list(sim.state.home.housemates):
        _leave(sim, mate, "sold")
    sim.emit("home_sold", {"name": title(sim.state, sim.rules.data), "back_cp": back})
    sim.emit("currency_changed", {"delta_cp": back, "reason": "the sale of your home"})


def repair_price(data: GameData, room_id: str) -> int:
    """A share of the room's price, rounded up to the copper."""
    room = _rules(data).room(room_id)
    assert room is not None
    return -(-room.cost_cp * _rules(data).repair_percent // 100)


def repair(sim: Simulation) -> None:
    state, data = sim.state, sim.rules.data
    if state.home is None or state.home.shut is None:
        raise Rejected("nothing at home needs a repair")
    _refuse_busy(state)
    if not at_home(state, data):
        raise Rejected(f"go home to {_town_name(data, state.home.town)} to repair it")
    name, cost = _room_name(data, state.home.shut), repair_price(data, state.home.shut)
    _pay(sim, cost, f"repairing your {name.lower()}")
    sim.emit("home_repaired", {"room": state.home.shut, "name": name, "cost_cp": cost})


def _room_name(data: GameData, room_id: str) -> str:
    room = _rules(data).room(room_id)
    return room.name if room is not None else room_id


# Who lives there: the narrator may offer, and only the player says yes.


def _person(state: GameState, npc: str) -> Npc:
    return next(n for n in state.npcs if n.id == npc)


def _guest_room_open(state: GameState, data: GameData) -> bool:
    return state.home is not None and any(
        r.gives == "housemate" and r.id in state.home.rooms and r.id != state.home.shut
        for r in _rules(data).rooms
    )


def _left_behind(state: GameState, npc: str) -> bool:
    held = state.companion
    return held is not None and held.npc == npc and held.search_until is not None


def _check_housemate(sim: Simulation, person: Npc, room_id: str) -> None:
    """Everything that keeps this person from moving in now. Read again when the player answers."""
    state, data = sim.state, sim.rules.data
    if state.home is None:
        raise Rejected("the character has no home")
    _refuse_busy(state)
    if len(state.home.housemates) >= _rules(data).max_housemates:
        raise Rejected("someone already lives there; there is no room for another")
    if not _guest_room_open(state, data):
        raise Rejected("nobody moves in without a guest room, or while it is shut")
    room = _rules(data).room(room_id)
    if room is None or room.id not in state.home.rooms:
        raise Rejected(f"{room_id} is not built; name a built room for them to run")
    if room.gives == "housemate":
        raise Rejected("they sleep in the guest room; name another built room for them to run")
    if person.away:
        raise Rejected(trust.out_of_reach(person))
    if _left_behind(state, person.id):
        raise Rejected(f"{person.name} has been left behind; find them first")
    if data.rival is not None and person.id == data.rival.id:
        raise Rejected(f"{person.name} is the rival and walks their own road")
    past.refuse_joining(state, person)
    if person.betrayed:
        raise Rejected(f"{person.name} holds a betrayal not made right")
    if grudges.held_by(state, person.name) is not None:
        raise Rejected(f"{person.name} holds a grudge that is not settled")
    if person.disposition not in ("friendly", "trusted"):
        raise Rejected(f"{person.name} is {person.disposition}; only someone Friendly or Trusted moves in")
    if person.tier > state.tier + MAX_TIERS_ABOVE:
        raise Rejected(f"{person.name} is too far above the character to move in")


def offer(sim: Simulation, name: str, room_id: str) -> dict[str, Any]:
    person, room_id = trust.known(sim.state, name), room_id.strip().lower()
    if sim.state.housemate_offer is not None:
        raise Rejected("an offer to move in is already open")
    if sim.state.beast_offer is not None:
        raise Rejected("a beast's offer waits for the player's answer first")
    if sim.state.story_offer is not None:
        raise Rejected("a story's card waits for the player's answer first")
    _check_housemate(sim, person, room_id)
    room = _room_name(sim.rules.data, room_id)
    sim.emit(
        "housemate_offered",
        {"npc": person.id, "name": person.name, "room": room_id, "room_name": room, "turn": sim.turn},
    )
    return {"npc": person.name, "room": room, "note": "The game asks the player; never answer for them."}


def answer(sim: Simulation, yes: bool) -> str:
    """The player's own yes or no. Returns the line the narrator is told."""
    waiting = sim.state.housemate_offer
    if waiting is None:
        raise Rejected("nobody is waiting to move in")
    person = _person(sim.state, waiting.npc)
    if not yes:
        _decline(sim, "refused")
        return f"[I tell {person.name} not to move in. Narrate the moment.]"
    _check_housemate(sim, person, waiting.room)
    room = _room_name(sim.rules.data, waiting.room)
    sim.emit(
        "housemate_joined",
        {"npc": person.id, "name": person.name, "room": waiting.room, "room_name": room},
    )
    return f"[{person.name} moves into my home and runs the {room.lower()}. Narrate the moment.]"


def _decline(sim: Simulation, reason: str) -> None:
    waiting = sim.state.housemate_offer
    if waiting is not None:
        name = _person(sim.state, waiting.npc).name
        sim.emit("housemate_declined", {"npc": waiting.npc, "name": name, "reason": reason})


def _leave(sim: Simulation, mate: Housemate, reason: str) -> None:
    name = _person(sim.state, mate.npc).name
    sim.emit("housemate_left", {"npc": mate.npc, "name": name, "reason": reason})


def part(sim: Simulation) -> str:
    """The player asks whoever lives there to move out."""
    if sim.state.home is None or not sim.state.home.housemates:
        raise Rejected("nobody lives with you")
    _refuse_busy(sim.state)
    mate = sim.state.home.housemates[-1]
    _leave(sim, mate, "choice")
    return f"[I ask {_person(sim.state, mate.npc).name} to move out. Narrate the moment.]"


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit: an old offer lapses, and a housemate who turned against the character moves out.
    `story` is False for a player command, which is no turn."""
    state = sim.state
    if state.dead:
        return
    waiting = state.housemate_offer
    if story and waiting is not None and waiting.turn < sim.turn:
        _decline(sim, "lapsed")
    for mate in list(state.home.housemates) if state.home is not None else ():
        person = _person(state, mate.npc)
        if person.away:
            _leave(sim, mate, person.fate)
        elif person.betrayed:
            _leave(sim, mate, "betrayal")
        elif person.disposition in ("wary", "hostile"):
            _leave(sim, mate, "trust")


def offer_choices(state: GameState, data: GameData) -> list[tuple[str, str, str]]:
    """The open offer as the player's choices: (id, label, terms)."""
    waiting = state.housemate_offer
    room = _rules(data).room(waiting.room) if waiting is not None else None
    if waiting is None or room is None:
        return []
    name = _person(state, waiting.npc).name
    when = "Once repaired" if state.home is not None and state.home.shut == room.id else "Then"
    terms = (
        f"They take the guest room and run your {room.name.lower()}. {when} it gives: "
        f"{_room_text(room, data, name)} The offer lapses after your next turn."
    )
    return [
        ("housemate:yes", f"Let {name} move in", terms),
        ("housemate:no", f"Don't let {name} move in", "No harm done. You can ask them again."),
    ]


# Trouble at the door.


def _open_rooms(state: GameState) -> list[str]:
    return [r for r in state.home.rooms if r != state.home.shut] if state.home is not None else []


def check_harm(sim: Simulation, hook: Hook) -> None:
    """Refuse harm to the home that the story has not earned."""
    if hook.visit != "trouble":
        raise Rejected("only trouble that came to the door harms the home")
    if not hook.at_home or sim.state.home is None:
        raise Rejected("that trouble did not find the character at home, so it harms nothing there")
    if sim.state.home.shut is not None:
        raise Rejected("a room is already shut; nothing more is harmed until it is repaired")
    if not _open_rooms(sim.state):
        raise Rejected("the home has no open room to harm")
    if not sim.failed_plainly():
        raise Rejected("the home is harmed only in a turn where a request_check or a cast failed")


def harm(sim: Simulation) -> str:
    """Shut one open room, picked by the `home` stream. Returns its name."""
    data, rooms = sim.rules.data, _open_rooms(sim.state)
    room = rooms[sim.rng.roll("home", len(rooms)) - 1]
    name = _room_name(data, room)
    sim.emit("home_harmed", {"room": room, "name": name, "cost_cp": repair_price(data, room)})
    return name


# What it gives.


def _keeper(state: GameState, data: GameData, room: HomeRoom) -> str | None:
    """Who runs this room now. Nobody does while the guest room is shut or they are left behind."""
    if state.home is None or not _guest_room_open(state, data):
        return None
    mate = next((h for h in state.home.housemates if h.room == room.id), None)
    return None if mate is None or _left_behind(state, mate.npc) else _person(state, mate.npc).name


def _size(state: GameState, data: GameData, gives: HomeGives) -> tuple[str, int] | None:
    """The open room that gives this and how much, while the character is at home."""
    if state.home is None or data.home is None or not at_home(state, data):
        return None
    room = next((r for r in data.home.rooms if r.gives == gives and r.id in _open_rooms(state)), None)
    if room is None:
        return None
    return room.name, room.kept if _keeper(state, data, room) else room.value


def after_rest(sim: Simulation) -> None:
    """A full rest that ends at home: the day's Rested bonus, and the herb bed's tonic."""
    state, data = sim.state, sim.rules.data
    if state.home is None or data.home is None or not at_home(state, data):
        return
    if state.home.rested_day != state.day:
        sim.emit("home_rested", {"day": state.day})
    bed, item = _size(state, data, "tonics"), data.home.tonic_item
    if bed is None or state.home.tonic_day == state.day:
        return
    count = min(bed[1], data.home.tonic_hold - state.inventory.get(item, 0))
    if count > 0:
        sim.emit("item_changed", {"item": item, "quantity": count, "reason": "your herb bed"})
        sim.emit("home_tonic", {"day": state.day})


def rested_bonus(state: GameState, data: GameData, trial_hook: int | None) -> tuple[tuple[str, int], ...]:
    """What a night at home adds to the next plain check: never a fight's, and never a Trial's."""
    if not state.rested or data.home is None or state.fight is not None or trial_hook is not None:
        return ()
    return (("Rested at home", data.home.rested_bonus),)


def work_bonus(state: GameState, data: GameData) -> list[tuple[str, int]]:
    room = _size(state, data, "work_bonus")
    return [room] if room is not None else []


def yard_points(state: GameState, data: GameData, days: int) -> int:
    """Training points on top of one a day."""
    room = _size(state, data, "training_days")
    return days // room[1] if room is not None else 0


def cure_cost(state: GameState, data: GameData) -> int | None:
    """What a healer who comes to the sickroom asks, or None where none comes."""
    room = _size(state, data, "cure_cost_cp")
    return room[1] if room is not None else None


# What the narrator and the player read.


def _bed_text(rules: HomeRules) -> str:
    return (
        f"The first full rest here each day gives {adds(rules.rested_bonus)} on your next plain check. "
        "Fights, spells, crafting, gathering and Trials don't count."
    )


def _room_text(room: HomeRoom, data: GameData, keeper: str | None = None) -> str:
    """What the room gives, and what it gives without the housemate who runs it."""
    size = room.kept if keeper else room.value

    def less(alone: str) -> str:
        return f" ({alone} without {keeper})" if keeper else ""

    match room.gives:
        case "housemate":
            return "Someone Friendly or Trusted can live here and run another room, which then gives more."
        case "work_bonus":
            return f"{adds(size)} on crafting and gathering here{less(adds(room.value))}."
        case "tonics":
            item = data.item_of(_rules(data).tonic_item)
            assert item is not None  # The loader checks it.
            hold, many = _rules(data).tonic_hold, "s" if size > 1 else ""
            return (
                f"{size} {item.name.lower()}{many} when you rest here, once a day, up to {hold} carried"
                f"{less(str(room.value))}."
            )
        case "training_days":
            return (
                f"1 extra training point for every {size} days you train here in one go"
                f"{less(f'every {room.value} days')}."
            )
        case "cure_cost_cp":
            cure = data.rewards.healer_cure
            return (
                f"A healer comes to you: curing an Injury costs {format_cp(size)} instead of "
                f"{format_cp(cure.cost_cp)}{less(format_cp(room.value))}. It still takes {cure.days} days."
            )


def _shown(state: GameState, data: GameData, room: HomeRoom) -> tuple[str, str]:
    """A built room's pill and what it gives now."""
    assert state.home is not None
    if room.id == state.home.shut:
        return "shut", f"Gives nothing until repaired. Then: {_room_text(room, data)}"
    if room.gives == "housemate" and state.home.housemates:
        mate = state.home.housemates[-1]
        does = f"runs the {_room_name(data, mate.room).lower()}"
        if _left_behind(state, mate.npc):
            does = "has been left behind, so nobody runs a room"
        return "", f"{_person(state, mate.npc).name} lives here and {does}."
    keeper = _keeper(state, data, room)
    return f"{keeper} runs it" if keeper else "", _room_text(room, data, keeper)


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's line about the home, when there is one."""
    if state.home is None or data.home is None:
        return []
    where = "is there now" if at_home(state, data) else "is away"
    stands = f", in {_town_name(data, state.home.town)}" if state.home.name else ""
    rooms = [
        f"{r.name} [{r.id}] ("
        + (
            f"shut, gives nothing until the player repairs it for {format_cp(repair_price(data, r.id))}"
            if r.id == state.home.shut
            else _shown(state, data, r)[1].rstrip(".")
        )
        + ")"
        for r in data.home.rooms
        if r.id in state.home.rooms
    ]
    lives = "".join(f" {_person(state, h.npc).name} lives there." for h in state.home.housemates)
    out = [
        f"Home: {title(state, data)}{stands}; the character {where}. Rooms: {'; '.join(['a bed', *rooms])}."
        f"{lives}"
    ]
    if state.housemate_offer is not None:
        out.append(
            f"{_person(state, state.housemate_offer.npc).name} would move into the character's home, and the "
            "game asks the player: never answer it in prose or in suggest_actions."
        )
    trouble = next((h for h in state.hooks if h.at_home and h.visit == "trouble" and not h.resolved), None)
    if trouble is not None and state.home.shut is None and _open_rooms(state):
        out.append(
            f"The trouble {trouble.who} brought (hook {trouble.id}) came to the character's home. If a "
            "check fails in the turn you close it, resolve_hook may set home_harmed; the engine then shuts "
            "one room."
        )
    return out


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
            "could": [
                {"name": r.name, "gives": _room_text(r, data), "price": format_cp(r.cost_cp)}
                for r in rules.rooms
            ],
        }
    here, town_name = at_home(state, data), _town_name(data, state.home.town)
    where = "" if here else f"You build when you are in {town_name}."
    bed = f"{adds(rules.rested_bonus)} ready" if state.rested else ""
    rooms = [{"name": "Your bed", "pill": bed, "gives": _bed_text(rules), "repair": "", "off": ""}]
    for room in (r for r in rules.rooms if r.id in state.home.rooms):
        pill, gives = _shown(state, data, room)
        row = {"name": room.name, "pill": pill, "gives": gives, "repair": "", "off": ""}
        if room.id == state.home.shut:
            cost = repair_price(data, room.id)
            row["repair"] = f"Repair · {format_cp(cost)}"
            row["off"] = _off(state, cost, "" if here else f"You repair when you are in {town_name}.")
        rooms.append(row)
    lives = "".join(f" · {_person(state, h.npc).name} lives with you" for h in state.home.housemates)
    return {
        "name": title(state, data),
        "sub": ("You are here" if here else f"You are away · it stands in {town_name}") + lives,
        "rooms": rooms,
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
