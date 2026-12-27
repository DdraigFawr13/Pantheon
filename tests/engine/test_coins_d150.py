"""D-150: the x10 coin ladder (old saves re-counted on load) and a random innate affinity."""

import json
import sqlite3
from collections import Counter
from pathlib import Path

import pytest

from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.version import SCHEMA_VERSION
from pantheon.storage.db import Database
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})
STATS = {"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18}


def _made(
    seed: int, people: str = "humans", affinity: str | None = "random", ruleset: str = "affinity"
) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
    choices = CharacterChoices(
        name="Wren",
        people=people,
        origin="ledger_clerk",
        age=20,
        flaw="Hoards small objects",
        debt="A name owed",
        stats=STATS,
        people_stat="vigor",
        innate_affinity=affinity,
        ruleset=ruleset,  # type: ignore[arg-type]
    )
    create_character(sim, choices)
    return sim


def _innate(sim: Simulation) -> str:
    woke = [payload["affinity"] for type_, payload in sim.events if type_ == "affinity_woke"]
    return woke[0]


def test_d150_random_innate_affinity_rolls_from_the_peoples_options() -> None:
    rolled = Counter(_innate(_made(seed)) for seed in range(1, 41))
    assert set(rolled) <= set(DATA.affinities.basic) and len(rolled) >= 4  # Humans: any basic one.
    assert _innate(_made(7)) == _innate(_made(7))  # Seeded: same seed, same affinity (GAME-01).
    stonekin = {_innate(_made(seed, people="stonekin")) for seed in range(1, 21)}
    assert stonekin == {"stone", "iron"}  # A people with its own options rolls only among them.
    classes = _made(3, ruleset="classes")
    assert set(classes.state.affinities) <= set(DATA.affinities.basic)  # The class rules take it too.
    with pytest.raises(Rejected, match="or random"):
        _made(1, affinity="sealed")


def _old_save(path: Path) -> str:
    """A schema 3 save: 12 silver at creation, copper deltas counted at 12 to the silver, one snapshot."""
    sim = _made(5)
    created = list(sim.events)
    with Database.open(path) as db:
        tid = db.create_timeline(5, {})
        db.commit_events(tid, 0, created, {})
        start = len(sim.events)
        sim.emit("currency_changed", {"delta_cp": 13, "reason": "wages"})
        sim.emit("currency_changed", {"delta_cp": -0, "reason": "nothing"})
        db.commit_events(tid, 1, sim.events[start:], {})
        start = len(sim.events)
        sim.emit("currency_changed", {"delta_cp": 3, "reason": "a find"})
        db.commit_events(tid, 2, sim.events[start:], {})
    old = sim.state.model_copy()
    old.coin, old.coin_cp = 13, 1  # 157 old copper after turn 1, as schema 3 kept it.
    conn = sqlite3.connect(path)
    with conn:
        conn.execute(
            "INSERT INTO snapshot (timeline_id, turn, state_json) VALUES (?, 1, ?)",
            (tid, old.model_dump_json()),
        )
        conn.execute("UPDATE meta SET value = '3' WHERE key = 'schema_version'")
    conn.close()
    return tid


def test_d150_old_save_keeps_its_worth_in_the_new_coins(tmp_path: Path) -> None:
    path = tmp_path / "pantheon.db"
    tid = _old_save(path)
    with Database.open(path) as db:
        assert db.schema_version() == SCHEMA_VERSION
        state = db.load_state(tid)  # Snapshot at turn 1, then turn 2's event.
        # 160 old copper (12 sp + 16 cp) is 13 sp 33 cp, rounded half up; the snapshot alone is 13 sp 8 cp.
        assert (state.coin, state.coin_cp) == (13, 33)
        deltas = [
            json.loads(r[0])["delta_cp"]
            for r in db.conn.execute(
                "SELECT payload_json FROM event WHERE timeline_id = ?"
                " AND type = 'currency_changed' ORDER BY seq",
                (tid,),
            )
        ]
        assert deltas == [108, 0, 25]  # Running totals: 1200 -> 1308 -> 1308 -> 1333.
        snap = json.loads(
            db.conn.execute("SELECT state_json FROM snapshot WHERE timeline_id = ?", (tid,)).fetchone()[0]
        )
        assert (snap["coin"], snap["coin_cp"]) == (13, 8)
    backup = sqlite3.connect(tmp_path / "pantheon.db.schema3.bak")
    assert backup.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0] == "3"
    backup.close()


def test_d150_talent_offers_ignore_people_and_origin() -> None:
    """D-150 (5): every Talent is as likely as any other; a shared people or origin tag adds no weight."""
    from pantheon.engine import talents

    picks = []
    for people, origin in (("stonekin", "ledger_clerk"), ("humans", "toll_ferry_orphan")):
        sim = Simulation(GameState(), RngStreams.from_seed(9), RULES, 0)
        sim.state.people, sim.state.origin, sim.state.affinities = people, origin, {"stone": 1}
        talents.offer_talents(sim)
        picks.append(sim.state.talent_offers)
    assert picks[0] == picks[1] and len(picks[0]) == 3


@pytest.mark.usefixtures("before_unique")
def test_d153_new_talents_batch_spreads_offers() -> None:
    """D-153: 22 more Talents on existing rule kinds; across 40 characters no Talent fills half the offers."""
    from pantheon.engine import talents

    assert DATA.talents is not None
    ordinary = [
        t for t in DATA.talents.talents if t.rarity != "legendary"
    ]  # Those have their own tests (D-207).
    assert len(ordinary) == 123  # 99 before the 18 of MF18.S3c and the 6 of S3d (D-257)
    batch = {"unbowed", "hard_breath", "folded_step", "storm_choir", "blood_price"}
    assert batch <= {t.id for t in DATA.talents.talents}
    seen: Counter[str] = Counter()
    for seed in range(1, 41):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
        sim.state.people, sim.state.origin, sim.state.affinities = "stonekin", "ledger_clerk", {"stone": 1}
        talents.offer_talents(sim)
        seen.update(sim.state.talent_offers)
    assert len(seen) >= 15 and max(seen.values()) < 20
    for t in DATA.talents.talents:
        assert talents.rule(t.kind, {**t.params, "check_bonus": 0})  # Every Talent reads as a rule line.
