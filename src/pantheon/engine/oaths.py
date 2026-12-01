"""Oaths as earned gifts (D-059, docs/specs/oaths.md). A god notices a witnessed deed and offers its Oath;
only the player swears or refuses. Gifts are derived from the Oath's level, never stored."""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import Outcome, resolve_check
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.schemas import OATH_LEVELS, GameData, Gift, God, Oath

BOON_CHOICES = ("weapon", "shield")
_BOON_SLOT = {"weapon": "weapon", "shield": "armour"}


def god_of(data: GameData, god_id: str) -> God:
    return next(g for g in data.gods if g.id == god_id)


def oath_of(data: GameData, oath_id: str) -> Oath | None:
    return next((o for o in data.oaths if o.id == oath_id), None)


def gods_of_entity(data: GameData, entity: str) -> list[str]:
    """The gods a Standing entity speaks for: the god itself, or every god listing the faction (A9)."""
    if entity in data.god_ids():
        return [entity]
    return [g.id for g in data.gods if entity in g.factions]


def open_offer(state: GameState) -> str | None:
    return next(iter(state.offered_on), None)


def can_notice(state: GameState, data: GameData, god_id: str) -> bool:
    """Whether a qualifying deed this turn makes the god offer its Oath (Build rules, Notice and offers)."""
    terms = data.rewards.oath
    sworn_gods = {o.god for o in data.oaths if o.id in state.oaths}
    refused = state.refused_on.get(god_id)
    return (
        state.standing.get(god_id, 0) >= terms.notice_standing
        and len(state.oaths) < terms.max_oaths
        and not state.offered_on
        and god_id not in sworn_gods
        and (refused is None or state.day - refused >= terms.refusal_days)
    )


def after_standing_gain(sim: Simulation, entity: str, kind: str, direction: str, witness: str) -> None:
    """A witnessed notable or grave gain: a faction's gods gain a little (A9), then a god may notice."""
    if direction != "+" or kind not in ("notable", "grave") or witness == "none":
        return
    data, state = sim.rules.data, sim.state
    gods = gods_of_entity(data, entity)
    if entity not in data.god_ids():
        slight = data.rewards.standing["slight"]
        for god_id in gods:
            change_standing(sim, god_id, slight, f"a deed for {entity}, one of its peoples")
    ready = [g for g in gods if can_notice(state, data, g)]
    if ready:  # One offer at most: the higher Standing, then the first id (Notice ties).
        notice(sim, min(ready, key=lambda g: (-state.standing.get(g, 0), g)))


def notice(sim: Simulation, god_id: str) -> None:
    data, state = sim.rules.data, sim.state
    god = god_of(data, god_id)
    if god_id not in state.noticed:
        sim.emit("god_noticed", {"god": god_id, "day": state.day})
    sim.emit("oath_offered", {"god": god_id, "oath": god.first_oath, "day": state.day})


def swear(sim: Simulation, oath_id: str, choice: str | None = None) -> dict[str, Any]:
    """The player swears an offered Oath. Held Line asks weapon or shield for Kaul's forged boon."""
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, oath_id)
    if oath is None or oath_id not in state.offered_on:
        offered = ", ".join(state.offered_on) or "none"
        raise Rejected(f"no god offers {oath_id}; open offers: {offered}")
    if state.fight is not None:
        raise Rejected("an Oath cannot be sworn in a fight; end it first")
    boon = next((g for g in oath.gifts.sworn if g.kind == "item"), None)
    if boon is not None and choice not in BOON_CHOICES:
        raise Rejected(f"swearing the {oath.name} needs a choice: weapon or shield")
    if boon is None and choice is not None:
        raise Rejected(f"the {oath.name} takes no choice")
    first = not state.oaths
    payload: dict[str, Any] = {
        "oath": oath.id,
        "god": oath.god,
        "oath_level": "sworn",
        "main": state.main_oath is None,
    }
    if boon is not None:
        payload["choice"] = choice
    sim.emit("oath_sworn", payload)
    for gift in oath.gifts.sworn:
        sim.emit("gift_gained", {"oath": oath.id, "gift": gift.id})
    if boon is not None and choice is not None:
        item = str(boon.params["weapon" if choice == "weapon" else "shield"])
        sim.emit("item_changed", {"item": item, "quantity": 1, "reason": f"Kaul's forged boon ({oath.name})"})
        sim.emit("item_equipped", {"slot": _BOON_SLOT[choice], "item": item})
    if first:
        _rival_hook(sim, oath.god)
    return {"sworn": oath.id, "main": payload["main"]}


def _rival_hook(sim: Simulation, sworn_god: str) -> None:
    data = sim.rules.data
    others = sorted(g.id for g in data.gods if g.id != sworn_god)
    rival = god_of(data, others[sim.rng.roll("rival", len(others)) - 1])
    add_engine_hook(
        sim,
        f"A rival who survived the fall has caught {rival.name}'s eye",
        "when the player next deals with Rifters or that god's people",
        "first Oath sworn",
    )


def refuse(sim: Simulation, oath_id: str, reason: str = "refused") -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, oath_id)
    if oath is None or oath_id not in state.offered_on:
        raise Rejected(f"no god offers {oath_id}")
    sim.emit("oath_refused", {"oath": oath.id, "god": oath.god, "reason": reason})
    return {"refused": oath.id}


def lapse_offers(sim: Simulation) -> None:
    """An offer left unanswered past its days lapses (A6), like a refusal."""
    days = sim.rules.data.rewards.oath.offer_days
    for oath_id, day in list(sim.state.offered_on.items()):
        if sim.state.day > day + days:
            refuse(sim, oath_id, "left unanswered")


def breach(sim: Simulation, oath_id: str, by: str, reason: str) -> int:
    """A broken Burden: gifts suspended, Standing with the god down, and an atonement petition (D-059 (6))."""
    data = sim.rules.data
    oath = oath_of(data, oath_id)
    assert oath is not None
    terms = data.rewards.oath
    god = god_of(data, oath.god)
    sim.emit("oath_breached", {"oath": oath.id, "god": god.id, "by": by})
    change_standing(sim, god.id, -terms.breach_standing, reason)
    return add_engine_hook(
        sim,
        f"Atone to {god.name} for the {oath.name}",
        f"a task {god.name} sets, before the deadline",
        f"breach of the {oath.name}",
        petition_god=god.id,
        atones=oath.id,
        deadline_day=sim.state.day + terms.atonement_days,
    )


def gifts_of(state: GameState, data: GameData) -> list[tuple[Oath, Gift]]:
    """Active gifts: every sworn, unbreached Oath's gifts up to its level (Second-pass rules)."""
    active = []
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        if oath is None or oath_id in state.breached:
            continue
        level = state.oath_levels.get(oath_id, "sworn")
        for step in OATH_LEVELS[: OATH_LEVELS.index(level) + 1]:
            active += [(oath, g) for g in oath.gifts.at(step)]
    return active


def reached_gifts(state: GameState, data: GameData, oath: Oath) -> list[Gift]:
    """The gifts of an Oath up to the level reached, whether or not suspended: what the Journal lists."""
    level = state.oath_levels.get(oath.id, "sworn")
    return [g for step in OATH_LEVELS[: OATH_LEVELS.index(level) + 1] for g in oath.gifts.at(step)]


def oath_view(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The sworn Oaths as the narrator sees them: level, gifts reached, Burden, and any Breach."""
    view = []
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        if oath is None:
            continue
        view.append(
            {
                "oath": oath.name,
                "god": god_of(data, oath.god).name,
                "level": state.oath_levels.get(oath_id, "sworn"),
                "main": oath_id == state.main_oath,
                "gifts": [g.text for g in reached_gifts(state, data, oath)],
                "burden": oath.burden,
                **({"breached": "gifts suspended until atoned"} if oath_id in state.breached else {}),
            }
        )
    return view


def rerolls_left(state: GameState, data: GameData) -> int:
    """Fair Wager rerolls left today: the active `reroll` gifts' count less those used (D-059)."""
    count = sum(int(g.params["count"]) for _, g in gifts_of(state, data) if g.kind == "reroll")
    return max(0, count - state.rerolls_on.get(state.day, 0))


def rerollable(sim: Simulation) -> str | None:
    """The check a reroll would replace now, or None: the last call rolled it, it failed by the dice, out of
    a fight, nothing rerolled this turn, and a reroll is left today (Build rules, Reroll)."""
    check_id = sim.last_check
    if check_id is None or sim.rerolled or sim.state.fight is not None:
        return None
    if sim.checks.get(check_id) is not Outcome.FAILURE or not rerolls_left(sim.state, sim.rules.data):
        return None
    return check_id


def reroll(sim: Simulation, check_id: str) -> dict[str, Any]:
    """Roll a failed check again on the `checks` stream against the same terms; the new outcome binds."""
    if rerollable(sim) != check_id:
        if not rerolls_left(sim.state, sim.rules.data):
            raise Rejected("no reroll is left today")
        raise Rejected(
            "a reroll needs a failed check, out of a fight, with nothing else done since it rolled "
            "and no reroll yet this turn"
        )
    result = resolve_check(sim.rng, sim.check_requests[check_id])
    if result.automatic:
        raise Rejected("the tier gap decided that check, so a reroll cannot change it")
    sim.checks[check_id] = result.outcome
    sim.rerolled = True
    sim.emit(
        "check_rerolled",
        {
            "check_id": check_id,
            "outcome": result.outcome.value,
            "roll": result.roll,
            "chance": result.chance,
            "complication": result.complication,
        },
    )
    return {"check_id": check_id, "outcome": result.outcome.value, "complication": result.complication}
