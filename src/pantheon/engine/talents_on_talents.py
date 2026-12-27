"""The three Talents that build on another one (MF18.S3c, D-257; docs/specs/new-talents.md).

Talent and Spell pays for a skill on a turn when another Talent is called on, Save a Talent gives one that was
not needed a second use in the next fight, and Borrowed Talent brings back one that was turned down, for a
day. `talents` asks this module; what they remember is in `TalentInFight` and `HeldTalent.kept`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import talent_ways
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import Held, every, one, working
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, Talent

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

SPELL, SAVE, BORROW = KINDS = ("talent_and_spell", "save_talent", "borrowed_talent")
# Why each works with a Talent held, for the third place of an offer (`talent_growth.partner`).
WHY = {
    SPELL: "on the turn you call on it, the skill you use costs nothing.",
    SAVE: "if you win a fight without it, you may call on it twice in the next one.",
    BORROW: "for a day, it goes with one you turned down.",
}
MEDIC = "medic"  # `session talent medic`: the saved use of Battle Medic, outside a fight.
_OWN_PRICE = ("release", "pet", "all_mana")  # Acts whose skill is paid for another way.
# Never borrowed: a choice that is for good, one that comes with the rest itself, and one that borrows.
_NOT_LENT = ("useful_curse", "guest", "morning_gift", BORROW)
# The events of a Talent that goes off by itself, and those `talent_used` acts that are no call.
_BY_ITSELF = ("last_stand", "wind_caught", "shade_raised", "wild_rolled")
_ACTS_BY_ITSELF = ("row", "second", "turn", "spread")


def _acts(state: GameState, data: GameData) -> dict[str, tuple[Held, str]]:
    """The Talents at work that are called on in a fight, by id, each with its act."""
    from pantheon.engine import talents  # It imports this module.

    found = {t.id: (t, talents.act_of(t)) for t in working(state, data)}
    return {i: (t, act or "look") for i, (t, act) in found.items() if act or t.kind == "know_outcome"}


# Talent and Spell -------------------------------------------------------------------------------------------


def pays(state: GameState, data: GameData, skill: Skill | None, args: FightMove | None = None) -> Held | None:
    """The Talent, if it pays for this skill: another was called on this turn, or is with this move."""
    held = one(state, data, SPELL) if skill is not None and skill.pool is not None else None
    if held is None or state.fight is None:
        return None
    mark = held.in_fight(state)
    if mark.free_used >= int(held.params["uses"]):
        return None
    if args is not None and args.talent:
        from pantheon.engine import talents

        other = talents.called(state, data, args)
        act = talents.act_of(other) if other is not None else None
        return held if act is not None and act not in _OWN_PRICE else None
    return held if mark.at == state.fight.exchange else None


def called(sim: Simulation) -> None:
    """A Talent has been called on: the skill of a move still to come this turn may be the free one."""
    _ready(sim, one(sim.state, sim.rules.data, SPELL))


def went_off(sim: Simulation, since: int) -> None:
    """Way 1: a Talent went off by itself in these events, so the skill of the next move is free."""
    held = talent_ways.grew(sim.state, sim.rules.data, SPELL, 1)
    fired = any(
        t in _BY_ITSELF or (t == "talent_used" and p["act"] in _ACTS_BY_ITSELF) for t, p in sim.events[since:]
    )
    if fired:
        _ready(sim, held)


def _ready(sim: Simulation, held: Held | None) -> None:
    fight = sim.state.fight
    if held is None or fight is None or held.in_fight(sim.state).free_used >= int(held.params["uses"]):
        return
    if held.in_fight(sim.state).at != fight.exchange:
        sim.emit("talent_marks_set", {"talent": held.id, "marks": {"at": fight.exchange}})


# Save a Talent ----------------------------------------------------------------------------------------------


def extra(state: GameState, data: GameData, held: Held) -> int:
    """One more use of a saved Talent in this fight. Of several that were saved, one gets it."""
    save = one(state, data, SAVE)
    if save is None or held.id not in (saved := save.in_fight(state).saved):
        return 0
    return int(not any(o.id != held.id for o in _over(state, data, saved)))


def _over(state: GameState, data: GameData, saved: Sequence[str]) -> list[Held]:
    """The saved Talents that have been used once more than a fight allows."""
    return [
        t for t in working(state, data) if t.id in saved and t.in_fight(state).uses > int(t.params["uses"])
    ]


def _once(state: GameState, data: GameData) -> list[Held]:
    return [t for t, _ in _acts(state, data).values() if t.params.get("uses") == 1]


def fight_begins(sim: Simulation) -> None:
    state = sim.state
    held = one(state, sim.rules.data, SAVE)
    if held is not None and (saved := held.own.kept.get("saved")):
        sim.emit("talent_marks_set", {"talent": held.id, "marks": {"saved": list(saved)}})


def fight_ends(sim: Simulation, won: bool) -> None:
    """Read before the fight is gone: which Talents it was won without. One that has grown so also keeps what
    was saved before and not used, until a full rest."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, SAVE)
    if held is None:
        return
    before = held.in_fight(state).saved
    left = before if held.way(1) and not _over(state, data, before) else []
    fresh = [t.id for t in _once(state, data) if not t.in_fight(state).uses] if won else []
    saved = list(dict.fromkeys([*fresh, *left]))
    if saved or held.own.kept:
        keeps = {"saved": saved, "fresh": fresh} if saved else {}
        sim.emit("talent_kept", {"talent": held.id, "keeps": keeps})


def medic(sim: Simulation, held: Held) -> None:
    """Way 2: the saved use of Battle Medic, outside a fight."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("in a fight, Battle Medic is a move")
    healer = _saved_medic(state, data, held)
    if healer is None:
        raise Rejected("no use of Battle Medic is saved")
    if state.mendable <= 0:
        raise Rejected("HP is full; there is nothing to heal")
    size = min(state.mendable, math.ceil(state.max_hp * int(healer.params["percent"]) / 100))
    sim.emit("talent_kept", {"talent": held.id, "keeps": {}})
    sim.emit("effect_applied", {"kind": "heal", "amount": size, "source": "talent", "reason": healer.label})


def _saved_medic(state: GameState, data: GameData, held: Held) -> Held | None:
    healer = one(state, data, "battle_medic")
    return healer if healer is not None and healer.id in held.own.kept.get("saved", ()) else None


# Borrowed Talent --------------------------------------------------------------------------------------------


def options(state: GameState, data: GameData, held: Held) -> list[Talent]:
    """The Talents that can be borrowed now: turned down once, not held, and of use to the character."""
    from pantheon.engine import talent_draw  # It imports what imports this module.

    kept, able = held.own.kept, talent_draw.workable(state, data)
    last = None if held.way(1) else kept.get("last")
    rows = [data.talent_of(i) for i in state.talents_declined]
    return [
        t
        for t in rows
        if t is not None
        and t.id in able
        and t.id != last
        and t.rarity != talent_draw.LEGENDARY
        and t.kind not in _NOT_LENT
    ]


def may_borrow(state: GameState, held: Held) -> bool:
    """Whether a choice is open: once between full rests, or twice for one that has grown so."""
    kept = held.own.kept
    return "now" not in kept or (held.way(2) and not kept.get("swapped"))


def borrow(sim: Simulation, held: Held, wanted: str) -> None:
    """The player's choice, by id or name (`session talent <name>`)."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("a Talent is borrowed outside a fight")
    if not may_borrow(state, held):
        raise Rejected(f"{held.label} chooses again after a full rest")
    able = options(state, data, held)
    found = next((t for t in able if wanted in (t.id, t.name.casefold())), None)
    if found is None:
        names = ", ".join(t.id for t in able)
        raise Rejected(
            f"borrow one of: {names}" if names else "no Talent that was turned down can be borrowed"
        )
    kept = held.own.kept
    swapped = {"swapped": 1} if "now" in kept else {}
    assert data.talents is not None
    grows = {n for step in data.talents.growth.get(found.kind, ()) for n in step.tiers}
    facets = [n for n in range(2, min(state.tier, 7) + 1) if n in grows]
    _hand_back(sim, found, facets, f"{held.label}: {found.name}, until your next full rest")
    sim.emit("talent_kept", {"talent": held.id, "keeps": {**kept, "now": found.id, **swapped}})


def _hand_back(sim: Simulation, comes: Talent | None, facets: list[int], tag: str) -> None:
    """The one that is borrowed goes, with a spell it was holding, and another may come."""
    state, data = sim.state, sim.rules.data
    went = data.talent_of(state.borrowed.id) if state.borrowed is not None else None
    drops: dict[str, Any] = {"drops_spell": True} if went is not None and went.kind == "held_spell" else {}
    came = comes.id if comes is not None else None
    sim.emit("talent_borrowed", {"borrowed": came, "facets": facets, "tag": tag, **drops})


def after_rest(sim: Simulation) -> None:
    """A full rest is over: what was borrowed goes back, and what was saved for long is lost."""
    state, data = sim.state, sim.rules.data
    if state.borrowed is not None:
        went = data.talent_of(state.borrowed.id)
        _hand_back(sim, None, [], f"{went.name if went else 'The Talent'} was borrowed, and goes back")
    for held in every(state, data):
        kept = held.own.kept
        if held.kind == BORROW and kept:
            last = kept.get("now", kept.get("last"))
            keeps = {"last": last} if last else {}
        elif held.kind == SAVE and kept.get("saved") != kept.get("fresh"):
            keeps = {"saved": kept["fresh"], "fresh": kept["fresh"]} if kept["fresh"] else {}
        else:
            continue
        sim.emit("talent_kept", {"talent": held.id, "keeps": keeps})


# Offers, commands and the sheet -----------------------------------------------------------------------------


def goes_with(state: GameState, data: GameData, chosen: Talent) -> Held | None:
    """The first held Talent that one of these three works with."""
    if chosen.kind == BORROW:
        return next(iter(every(state, data)), None)
    if chosen.kind == SPELL:
        return next((t for t, act in _acts(state, data).values() if act not in _OWN_PRICE), None)
    return next(iter(_once(state, data)), None) if chosen.kind == SAVE else None


def takes(state: GameState, data: GameData, wanted: str) -> Held | None:
    """The one of these that the player's words are for (`session talent <what>`)."""
    save = talent_ways.grew(state, data, SAVE, 2)
    if save is not None and wanted == MEDIC:
        return save
    held = one(state, data, BORROW)
    names = {n for t in options(state, data, held) for n in (t.id, t.name.casefold())} if held else set()
    return held if wanted in names else None


def command(sim: Simulation, held: Held, wanted: str) -> None:
    if held.kind == SAVE:
        medic(sim, held)
    else:
        borrow(sim, held, wanted)


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent holds at this moment, after its rule on the sheet, with a space in front."""
    if held.kind == SPELL and state.fight is not None:
        mark = held.in_fight(state)
        if mark.free_used >= int(held.params["uses"]):
            return " Spent for this fight."
        return " Your next skill this turn costs nothing." if mark.at == state.fight.exchange else ""
    if held.kind == SAVE:
        in_fight = state.fight is not None
        ids = held.in_fight(state).saved if in_fight else held.own.kept.get("saved", [])
        if in_fight and _over(state, data, ids):
            return " The saved use is spent."
        names = [t.label for t in every(state, data) if t.id in ids]
        return f" Saved: one more use of {' or '.join(names)}." if names else ""
    if held.kind == BORROW:
        row = data.talent_of(state.borrowed.id) if state.borrowed is not None else None
        said = f" Borrowed now: {row.name}." if row is not None else ""
        if state.fight is None and may_borrow(state, held) and (able := options(state, data, held)):
            said += f" You may choose: {', '.join(t.name for t in able)}."
        return said
    return ""
