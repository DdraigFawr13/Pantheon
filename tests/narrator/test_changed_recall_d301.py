"""MEM-03. The last thing a person learned survives a crowded dossier and a reload."""

from pathlib import Path

import pytest

from pantheon import memory
from pantheon.engine.rng import RngStreams
from pantheon.engine.timeline import Simulation
from pantheon.engine.trust import remember
from pantheon.memory import lore, scenes
from pantheon.memory.budget import estimate
from pantheon.narrator.assemble import state_view
from pantheon.storage.db import Database, Summary, TurnRecord
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA, call, make, turn
from tests.narrator.test_memory_run import MARROW

PROMISE = "Wren promised to return the missing oar."

ASK = "I ask Marrow about the boat."


@pytest.mark.parametrize("kept", [True, False])
def test_mem03_changed_recall(tmp_path: Path, kept: bool) -> None:
    result = "and kept your word" if kept else "and did not"
    opposite = "and did not" if kept else "and kept your word"
    reason = "Wren returned the oar." if kept else "Wren refused to return the oar."
    path = tmp_path / "crossing.db"
    db = Database.open(path)
    sim = make()
    tid = db.create_timeline(7, sim.rng.state())
    db.commit_turn(tid, TurnRecord(0, "", ""), sim.events, sim.rng.state(), sim.state)
    initial = sim.state.stats["agility"]
    for t in range(1, 151):
        sim = turn(sim)
        text = f"Marrow took the ferry past the red buoy on crossing {t}."
        if t == 3:
            call(sim, "introduce_npc", **MARROW)
            hook_id = call(
                sim,
                "register_hook",
                who="Marrow",
                wants="His oar back",
                description=PROMISE,
                due_condition="on return",
                promise="return the missing oar",
            )["hook_id"]
            text = f"At the landing with Marrow, {PROMISE}"
        if t == 53:
            sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "sprained wrist"})
            remember(sim, sim.state.npcs[-1], "betrayal", "You sold the borrowed oar.")
            text = "Marrow saw Wren sell the oar. Wren sprained a wrist."
        if t == 93:
            sim.emit("injury_cured", {"stat": "agility", "index": 0, "amount": 10})
            if kept:
                remember(sim, sim.state.npcs[-1], "amends", "You bought back the oar.")
            call(sim, "resolve_hook", hook_id=hook_id, reason=reason, kept=kept)
            text = f"At Marrow's landing, {reason} Wren's wrist healed."
        summaries = [Summary("scene", t, t, text)] if t in (3, 53, 93) or t % 5 == 0 else []
        db.commit_turn(tid, TurnRecord(t, ASK, text), sim.events, sim.rng.state(), sim.state, summaries)
        if t in (43, 53, 93, 149):
            db.close()
            db = Database.open(path)
            state = db.load_state(tid)
            assert state == sim.state
            assert db.rng_state(tid) == sim.rng.state()
            sim = Simulation(state, RngStreams.from_state(db.rng_state(tid)), sim.rules, t)
            npc = state.npcs[-1]
            assert npc.betrayed == (t == 53 or (t >= 93 and not kept))
            assert next(h for h in state.hooks if h.id == hook_id).resolved == (t >= 93)
            assert state.stats["agility"] == initial - (10 if t == 53 else 0)
            sheet = state_view(state, DATA)
            assert ("sprained wrist" in str(sheet.get("injuries"))) == (t == 53)
            memory_text = memory.context(state, WORLD, db, tid, ASK)
            assert f"ferryman, Tier 1, {npc.disposition}" in memory_text
            assert opposite not in memory_text
            assert (result in memory_text) == (t >= 93)
            if t == 43:
                assert PROMISE in memory_text
            if t == 53:
                fork = db.fork(tid, t)
    earlier = db.load_state(fork)
    assert earlier.npcs[-1].betrayed and earlier.injuries
    assert not next(h for h in earlier.hooks if h.id == hook_id).resolved
    assert (sim.state.npcs[-1].trust > earlier.npcs[-1].trust) == kept
    assert result not in memory.context(earlier, WORLD, db, fork, ASK)
    index = lore.index_for(WORLD)
    cap = sum(estimate(p) + 1 for p in index.digests) + 60
    _, found = index.retrieve_parts(db.load_state(tid), db.summaries(tid), ASK, cap=cap)
    fallback = scenes.template(db.events(tid), 93, 93, scenes.SCENE_WORDS)
    db.close()
    assert result in "\n".join(found)
    assert result in fallback and opposite not in fallback
    assert "Marrow" in fallback and "recovered" in fallback


def test_mem02_crowded_fallback_keeps_the_answer() -> None:
    events = [
        {"turn": 1, "type": "hook_registered", "payload": {"description": PROMISE}},
        *[{"turn": n, "type": "arrived", "payload": {"name": f"Landing {n}"}} for n in range(2, 35)],
        {
            "turn": 35,
            "type": "deed_remembered",
            "payload": {"npc": "Marrow", "text": "You promised to return the missing oar, and did not."},
        },
    ]
    text = scenes.template(events, 1, 35, scenes.SCENE_WORDS)
    assert len(text.split()) <= scenes.SCENE_WORDS
    assert "Marrow" in text and text.endswith("and did not.")


def test_mem02_reinjury_after_recovery() -> None:
    events = [
        {"turn": n, "type": kind, "payload": {"stat": "agility"}}
        for n, kind in enumerate(("injury_gained", "injury_cured", "injury_gained"), start=1)
    ]
    assert scenes.template(events, 1, 3, 80).endswith("suffered an injury affecting agility.")


def test_mem03_partial_return_with_a_pronoun(tmp_path: Path) -> None:
    """A small act of help changes trust without automatically fulfilling a larger promise."""
    sim = make()
    db = Database.open(tmp_path / "pair.db")
    tid = db.create_timeline(7, sim.rng.state())
    db.commit_turn(tid, TurnRecord(0, "", ""), sim.events, sim.rng.state(), sim.state)
    sim = turn(sim)
    call(sim, "introduce_npc", **MARROW)
    hook = call(
        sim,
        "register_hook",
        who="Marrow",
        wants="A pair of oars",
        description="Wren borrowed a pair of oars.",
        due_condition="at the landing",
        promise="bring both oars back",
    )["hook_id"]
    db.commit_turn(
        tid,
        TurnRecord(1, "I borrow both.", "Marrow handed over the oars."),
        sim.events,
        sim.rng.state(),
        sim.state,
    )
    sim = turn(sim)
    remember(sim, sim.state.npcs[-1], "help", "You returned one of the two oars.")
    db.commit_turn(
        tid,
        TurnRecord(2, "I give one back.", "Marrow laid it across the seats."),
        sim.events,
        sim.rng.state(),
        sim.state,
    )
    db.close()
    db = Database.open(tmp_path / "pair.db")
    state = db.load_state(tid)
    text = memory.context(state, WORLD, db, tid, "I ask him what else he needs.")
    db.close()
    assert "You returned one of the two oars." in text
    assert "kept your word" not in text
    assert not next(h for h in state.hooks if h.id == hook).resolved
