"""Take the last turn back in a save (Take It Back, D-207): the one step both ways of playing call."""

from __future__ import annotations

from pantheon.engine import legend_back
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import PLAYER_SETTINGS, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.storage.db import Database


def take_back(db: Database, tid: str, rules: Rules) -> Simulation:
    """Undo the last turn and all that was chosen since it began, and save that. Raises `Rejected`, with
    nothing changed, when it can't be."""
    turn, after = db.last_turn(tid), db.load_state(tid)
    events = db.events(tid)
    said = "".join(row[1] for row in db.turn_rows(tid, turn, turn))
    began = legend_back.find(after, rules.data, events, turn, said)
    before = replay((e["type"], e["payload"]) for e in events if e["seq"] < began)
    rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))  # The dice fall anew.
    sim = Simulation(before, rng, rules, turn + 1)
    legend_back.take_back(sim, turn, began, after.day)
    for key in PLAYER_SETTINGS:  # The player's wish, not part of the story (ENG-14).
        if (wish := getattr(after, key)) != getattr(sim.state, key):
            sim.emit("settings_set", {key: wish})
    db.take_back(tid, turn, sim.turn, sim.events, rng.state())
    return sim
