"""Binding's two paths (MP3.S9, D-199).

A knot that tightens: each turn a hit passes through one of your ties the knot gets tighter, which weakens the
tied foes, until it is snapped.
An oath: a rule kept for the fight makes you stronger each turn, and costs you when it is broken.
"""

from __future__ import annotations

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import FIGHT, Active, Spend
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Path,
    Turn,
    burn,
    doing,
    fight_of,
    mark,
    marked,
    met,
    move_stock,
    note,
    put,
    running,
)
from pantheon.engine.state import Fight, Foe, GameState, SelfEffect
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

TETHER = "own_shared_skin"  # Shared Pain's: what Tighten the Knot ties a foe to you with.
PULLED = "pulled"  # Marked by the first of two moves, if a tie cost a foe a hit in it.
SWORN = "sworn"  # The oath, in `Fight.own_words`.
ONLY = "sworn_foe"  # The one foe an oath lets you strike, by id.
SWORE = "swore"  # Marked by the turn the oath is sworn in, which is a guard.
NEVER_GUARD, ONE_FOE, NO_MANA = "never_guard", "one_foe", "no_mana"
OATHS = {NEVER_GUARD: "never guard", ONE_FOE: "strike only one foe", NO_MANA: "use no mana"}


def _is_ours(data: GameData, effect: str, row: OwnThing) -> bool:
    found = data.effect_of(effect)
    return found is not None and found.affinity == row.affinity


def _tethers(fight: Fight, data: GameData, row: OwnThing) -> list[SelfEffect]:
    """What ties a foe to the character, such as Shared Pain."""
    up = [e for e in fight.self_effects if e.kind == "tether" and e.left > 0]
    return [e for e in up if _is_ours(data, e.effect, row)]


def tied(state: GameState, data: GameData, row: OwnThing) -> list[Foe]:
    """The standing foes that one of Binding's ties holds, to each other or to the character."""
    fight = fight_of(state)
    ours = fight.tie is not None and _is_ours(data, fight.tie.effect, row)
    held = {f.id for f in effects.tied(fight)} if ours else set()
    held |= {str(e.params.get("foe")) for e in _tethers(fight, data, row)}
    return [f for f in fight.standing if f.id in held]


def tied_before(state: GameState, data: GameData, row: OwnThing, blow: Blow) -> set[str]:
    """The ids of those tied when this hit landed, if it landed on one of them. A tie of two is none once
    the hit has felled one, so it is read as it was."""
    fight = fight_of(state)
    tie = fight.tie if fight.tie is not None and _is_ours(data, fight.tie.effect, row) else None
    ids = {str(e.params["foe"]) for e in _tethers(fight, data, row)}
    ids |= set(tie.foes) if tie is not None and (blow.seen.tied or effects.tied(fight)) else set()
    return ids if blow.foe.id in ids else set()


def knot_row(data: GameData) -> OwnThing:
    """Binding's first path, for a skill that is not Binding's alone: ties count whether or not it runs."""
    return next(t for t in data.own_things if t.id == "knot")


def tied_foes(state: GameState, data: GameData) -> list[Foe]:
    return tied(state, data, knot_row(data))


def tethered_to(state: GameState, data: GameData) -> set[str]:
    """The ids of the foes tied to the character, not to each other."""
    return {str(e.params.get("foe")) for e in _tethers(fight_of(state), data, knot_row(data))}


def tie_to_you(sim: Simulation, skill: Skill, foe: Foe) -> list[str]:
    """Ties this foe to the character as Shared Pain does."""
    tether = sim.rules.data.effect_of(TETHER)
    if tether is None:
        return []
    params = {**tether.params, "foe": foe.id}
    said = {"effect": tether.id, "name": tether.name, "kind": tether.kind, "left": FIGHT}
    tag = f"{skill.name} ties {foe.name} to you: when you are hurt, it loses {params['hits']}"
    sim.emit("self_effect_applied", {**said, "params": params, "skill": skill.id, "tag": tag})
    return [f"{skill.name} ties {foe.name} to the character."]


def tighten(sim: Simulation, row: OwnThing, by: int) -> None:
    """The knot gets tighter by this much; it is loose again once no tied foe stands."""
    held = fight_of(sim.state).counts.get(row.stock or "", 0)
    move_stock(sim, row, held + by if tied(sim.state, sim.rules.data, row) else 0)


class Knot(Path):
    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        held = fight_of(state).counts.get(row.stock or "", 0)
        return row.params["cut"] * held if held and foe in tied(state, data, row) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        snap, held = doing(acts, "snap"), fight_of(state).counts.get(row.stock or "", 0)
        if snap is None or not held or foe not in tied(state, data, row):
            return []
        return [Spend(snap.effect.name, row.stock or "", held, held, as_needed=True)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Snap the Knot, on a tied foe: every tied foe is held and all the ties end. Its own hit still goes
        through the tie, as that was up when it landed."""
        state, data, snap = sim.state, sim.rules.data, doing(blow.acts, "snap")
        fight = fight_of(state)
        if snap is None or not blow.hits:
            return []
        ids = tied_before(state, data, row, blow)
        if not ids:
            return []
        held = [f for f in fight.standing if f.id in ids]
        for e in _tethers(fight, data, row):
            said = f"The tie to {next(f.name for f in fight.foes if f.id == e.params['foe'])} snaps"
            sim.emit("self_effect_ended", {"effect": e.effect, "name": e.name, "tag": said, "landed": True})
        if fight.tie is not None and _is_ours(data, fight.tie.effect, row):
            sim.emit("tie_changed", {"tie": None, "tag": "The tie snaps"})
        move_stock(sim, row, 0)
        turns = int(snap.params["exchanges"])
        tag = f"{snap.effect.name}: held ({turns})"
        return ["The knot snaps, and the ties end.", *(put(sim, f, "held", turns, tag) for f in held)]

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        pull = doing(acts, "tighten")
        if pull is None:
            return []
        state, data, words = sim.state, sim.rules.data, []
        foe = next(iter(fight_of(state).reachable), None)
        if foe is not None and not tied(state, data, row):
            move_stock(sim, row, 0)  # What an ended tie left of it is gone.
            words = tie_to_you(sim, skill, foe)
        tighten(sim, row, int(pull.params["by"]))
        return words

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if found.tied:
            mark(sim, PULLED)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        tighten(sim, row, row.params["gain"] if turn.found.tied or marked(sim.state, PULLED) else 0)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        tighten(sim, row, 0)  # A tied foe may have burned to the ground.
        return []

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """Only with a foe tied."""
        if not tied(sim.state, sim.rules.data, row):
            return []
        return super().step(sim, row, foe, start)


class Oath(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        sworn = fight_of(state).own_words.get(SWORN)
        if skill.id == "swear_an_oath":
            return "you are under an oath already" if sworn else None
        kept = fight_of(state).counts.get(row.stock or "", 0)
        return None if sworn and kept else "you have kept no oath yet"

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return tuple(OATHS) if skill.id == "swear_an_oath" else ()

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * fight_of(state).counts.get(row.stock or "", 0)

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] * fight_of(state).counts.get(row.stock or "", 0)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        call, kept = doing(acts, "call_in"), fight_of(state).counts.get(row.stock or "", 0)
        if call is None or not kept:
            return []
        return [Spend(call.effect.name, row.stock or "", kept, kept, as_needed=True)]

    def _over(self, sim: Simulation, row: OwnThing, tag: str) -> None:
        move_stock(sim, row, 0)
        note(sim, ONLY, None)
        note(sim, SWORN, None, tag=tag)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if doing(blow.acts, "call_in") is None or not blow.hits:
            return []
        self._over(sim, row, "Your oath ends, unbroken")
        return ["The oath ends, unbroken."]

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        if doing(acts, "swear") is None or choice is None:
            return []
        note(sim, SWORN, choice, tag=f"Your oath: {OATHS[choice]}")
        mark(sim, SWORE)
        return [f"The character swears an oath: {OATHS[choice]}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Whether the move broke the oath, before the foes strike. It also names the one foe to strike."""
        fight, skill = fight_of(sim.state), act.skill
        sworn = fight.own_words.get(SWORN)
        broken = False
        if sworn == NEVER_GUARD:
            broken = act.guarded and not marked(sim.state, SWORE)
        elif sworn == NO_MANA and skill is not None:
            broken = skill.pool == "mana" and skill.cost > 0 and skill.id not in row.skills
        elif sworn == ONE_FOE and act.kind == "attack" and act.target is not None:
            only = fight.own_words.get(ONLY)
            broken = only not in (None, act.target) and any(f.id == only for f in fight.standing)
            if not broken:
                note(sim, ONLY, act.target)
        if not broken:
            return []
        self._over(sim, row, "Your oath is broken")
        paid = burn(sim, row.params["broken"], row.name)
        return [f"The oath is broken: all it gave is gone, and it costs the character {paid} HP."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """One more for the turn it was kept, and with both paths the knot tightens."""
        state, data = sim.state, sim.rules.data
        if SWORN not in fight_of(state).own_words:
            return
        move_stock(sim, row, fight_of(state).counts.get(row.stock or "", 0) + 1)
        knot = running(state, data).get("knot")
        if knot is not None and met(state, data, row.affinity) and tied(state, data, knot):
            tighten(sim, knot, row.params["knot"])

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        sworn, only = fight.own_words.get(SWORN), fight.own_words.get(ONLY)
        if sworn is None:
            return []
        named = next((f.name for f in fight.standing if f.id == only), None)
        return [f"Oath: strike only {named}" if named else f"Oath: {OATHS[sworn]}"]


RULES: dict[str, Path] = {"knot": Knot(), "oath": Oath()}
