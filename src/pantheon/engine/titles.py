"""Awarding hidden titles at the end of a turn (MF.S1, D-163), and how a title reads to the player."""

from __future__ import annotations

from pantheon.engine.checks import adds
from pantheon.engine.progression import grant_title
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData


def settle(sim: Simulation, award: bool = True) -> None:
    """Before a commit: queue this turn's claims, announce at most one title, and save the tally.

    A player command (`award=False`) shows no Ledger, so a title it earns waits for the next turn."""
    known = {t.id for t in sim.rules.data.titles}
    waiting = [t for t in sim.deeds.waiting if t in known and t not in sim.state.titles]
    waiting += [t for t in sim.claims if t not in waiting]
    sim.claims = {}
    if award and waiting and not sim.state.dead:
        grant_title(sim, waiting.pop(0), "ledger")  # The Ledger itself is the witness.
    sim.deeds.waiting = waiting
    if sim.deeds != sim.state.deeds:
        sim.emit("deeds_noted", sim.deeds.model_dump(mode="json"))


def label(data: GameData | None, title_id: str) -> str:
    """The title, its bonus and the deed that earned it: "Name (+1 on Stealth checks), for <deed>"."""
    title = next((t for t in data.titles if t.id == title_id), None) if data is not None else None
    if data is None or title is None:
        return title_id
    bonus = ""
    if title.stat is not None:
        bonus = f" (+{title.stat_bonus} {title.stat.capitalize()})"
    elif title.check_kind is not None:
        kind = next(s.name for s in data.everyday_skills if s.id == title.check_kind)
        bonus = f" ({adds(title.check_bonus)} on {kind} checks)"
    return f"{title.name}{bonus}" + (f", for {title.deed}" if title.deed else "")
