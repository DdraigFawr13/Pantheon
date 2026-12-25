"""The one call that uses a rarer ability, and the table of what each does (MF4, D-208).

To add one: set its row's numbers in `world/data/rare_skills.yaml`, write its handler in the slice's own
module, add that module to `_MODULES` here, and turn the row's `live` on once it is measured.
"""

from __future__ import annotations

from typing import Any, Protocol

from pantheon.engine import legend_fights, rare, rare_field, rare_first, rare_foes, rare_story
from pantheon.engine.rare import Handler, RareUse
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, RareSkill


class _Module(Protocol):
    """What a module of rarer abilities has."""

    HANDLERS: dict[str, Handler]

    def lines(self, state: GameState, data: GameData) -> list[str]: ...

    def rows(self, state: GameState, data: GameData) -> dict[str, str]: ...


_MODULES: tuple[_Module, ...] = (rare_first, rare_foes, rare_field, rare_story)
HANDLERS: dict[str, Handler] = {i: h for module in _MODULES for i, h in module.HANDLERS.items()}


def _goes_on(state: GameState, args: RareUse) -> bool:
    handler = HANDLERS.get(args.skill)
    return handler is not None and handler.goes_on is not None and handler.goes_on(state, args)


def check(state: GameState, data: GameData, args: RareUse) -> RareSkill:
    """The ability's row, or Rejected if it cannot be used here and now. Its handler may still refuse."""
    found = rare.row(data, args.skill)
    if found is None or not found.live or found.id not in HANDLERS or found.id not in state.rare_known:
        ready = ", ".join(state.rare_ready) or "none"
        raise Rejected(f"the character has no rarer ability {args.skill}; ready now: {ready}")
    if state.downed:
        raise Rejected("the Downed cannot act")
    legend_fights.check_second(state, "rare", None)
    if found.where != "both" and (found.where == "fight") != (state.fight is not None):
        raise Rejected(f"{found.name} works only {'in' if found.where == 'fight' else 'outside'} a fight")
    if not _goes_on(state, args) and (why := rare.refusal(state, data, found)):
        raise Rejected(why)
    return found


def check_move(state: GameState, data: GameData, move: str, args: RareUse) -> RareSkill:
    """`check`, and that the ability goes with this move: some are the whole of it (D-208)."""
    found = check(state, data, args)
    whole = found.takes == "move"
    if (move == "rare") != whole:
        how = "is the whole move: use move rare" if whole else "goes on top of a move: name one"
        raise Rejected(f"{found.name} {how}")
    return found


def use(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """Check it, do it, and count the use unless it only carried on an earlier one. The caller undoes
    everything if this raises (`Simulation.mark`)."""
    found = check(sim.state, sim.rules.data, args)
    carries_on = _goes_on(sim.state, args)
    with sim.done_by(found.id):  # On the affinity rules only, as every rarer ability is.
        done = HANDLERS[found.id].use(sim, args)
    if not carries_on:
        sim.emit("rare_used", {"skill": found.id, "name": found.name})
    return done


def lines(state: GameState, data: GameData) -> list[str]:
    """What the narrator is told: what each ready one does, how it is called, and what each module adds."""
    said = []
    for skill in (rare.row(data, i) for i in state.rare_ready):
        if skill is None:
            continue
        in_fight = "as fight_move's rare, " + (
            "with move rare: it is the whole move" if skill.takes == "move" else "on top of the move"
        )
        if state.fight is not None and skill.where != "outside":
            how = f"Called {in_fight}"
        elif state.fight is None and skill.where != "fight":
            how = "Called with use_rare_skill"
        elif state.fight is None:
            how = f"Works only in a fight, {in_fight}; offer it for nothing else"
        else:
            how = "Works only outside a fight; don't offer it now"
        said.append(f"- {skill.id}: {skill.name}. {skill.text} {rare.status(state, skill)}. {how}.")
    if said:
        said.insert(
            0,
            "The character's rarer abilities. Only the player decides to use one; the engine does the rest, "
            "so never write its effect without the call, and never state its numbers:",
        )
    return said + [line for module in _MODULES for line in module.lines(state, data)]


def rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """Every rarer ability the character knows, for the sheet and the page: the ready ones first."""
    extra = {i: text for module in _MODULES for i, text in module.rows(state, data).items()}
    known = [r for i in [*state.rare_ready, *rare.can_ready(state)] if (r := rare.row(data, i))]
    return [
        {
            "id": r.id,
            "name": r.name,
            "rarity": r.rarity,
            "affinities": list(r.affinities),
            "text": r.text,
            "limit": r.limit,
            "ready": r.id in state.rare_ready,
            "status": rare.status(state, r),
            "note": extra.get(r.id, ""),
            "can_ready": r.id not in state.rare_ready
            and (
                state.rare_swap
                or len(rare.ready_of(state, data, r.rarity)) < rare.slots(state, data, r.rarity)
            ),
        }
        for r in known
    ]
