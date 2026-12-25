"""Shared test setup: pinned Hypothesis profile, one loaded world, cached world loads."""

import os
import pickle
from collections.abc import Callable, Iterator
from functools import cache
from pathlib import Path
from typing import Any

import coverage
import pytest
from hypothesis import settings

if "PYTEST_XDIST_WORKER" in os.environ and (_spare := coverage.Coverage.current()) is not None:
    # pytest-cov starts a recorder in each process of `-n auto` before it knows it is one, and never reads
    # it (D-229). The one that counts starts after this file.
    _spare.stop()

from pantheon.world import yamlio


@cache
def _parsed(text: str) -> bytes:
    return pickle.dumps(_REAL_READ(text))


def _read_yaml(text: str) -> Any:
    """`read_yaml`, parsing each text once: a test that spoils one canon file reloads all the others,
    and many load every test scene.

    Every call builds new objects, so no test can change what the next one reads."""
    return pickle.loads(_parsed(text))


_REAL_READ = yamlio.read_yaml
yamlio.read_yaml = _read_yaml  # Before any module takes it by name below, so that none can be missed.

from pantheon.engine import foe_hp  # noqa: E402
from pantheon.engine.state import Foe, GameState  # noqa: E402
from pantheon.world import loader  # noqa: E402
from pantheon.world.loader import World  # noqa: E402
from pantheon.world.schemas import GameData  # noqa: E402

settings.register_profile("pantheon", derandomize=True, deadline=None, database=None)
settings.load_profile("pantheon")

WORLD_DIR = Path(__file__).resolve().parents[1] / "world"


def _set_hits(foe: Foe, hits: int) -> None:
    foe.hp = hits * foe.hit_hp
    foe.max_hp = max(foe.max_hp, foe.hp)


# A test may say how tough a foe is in hits, as the rules' texts do; in the game only damage moves its HP.
Foe.hits_left = Foe.hits_left.setter(_set_hits)  # type: ignore[assignment, method-assign, attr-defined]

WORLD = loader.load_world(WORLD_DIR)  # loaded and validated once per test session


@pytest.fixture(scope="session")
def world() -> World:
    """The canon world, shared by every test."""
    return WORLD


@pytest.fixture
def even_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    """The character's hit takes just what a hit was before foes had HP (MF9.S3), whatever their stats.

    For tests of a rule counted in hits (a guard takes one off, a Triumph does two, a count is spent for each
    one the foe still needs): there `hits_left` goes down by the hits the rule gives. How big a hit really is
    has its own tests, in `tests/engine/test_foe_hp_d222.py`."""

    def even(state: GameState, data: GameData, stat: str | None = None) -> int:
        return state.fight.foes[0].hit_hp if state.fight is not None else data.combat.hit_hp_at(state.tier)

    monkeypatch.setattr(foe_hp, "hit", even)


@pytest.fixture
def uncounted() -> Iterator[None]:
    """Run the test in full without counting the lines it runs, for simulated fights (D-204).

    Counting made each fight about three times slower on Python 3.13. A loop, as pytest-cov's own
    `no_cover` stops one recorder, and there may be two, one on top of the other: the lower then goes on."""
    stopped = []
    while (recorder := coverage.Coverage.current()) is not None:
        recorder.stop()
        stopped.append(recorder)
    yield
    for recorder in reversed(stopped):
        recorder.start()


@pytest.fixture(autouse=True)
def _cached_load_world(monkeypatch: pytest.MonkeyPatch) -> None:
    """Memoise `load_world` where the CLI and the scripts import it (F22); production code is untouched.

    The scripts run inside a test, so they pick it up from `loader`; `loader`'s own tests hold the real one.
    """
    from pantheon.ui.cli import app, eval_play, evals, session

    _RUNNING["patches"], _RUNNING["started"] = monkeypatch, False
    real: Callable[[Path], World] = _REAL_LOAD
    cache = _WORLD_CACHE

    def cached(path: Path) -> World:
        key = Path(path).resolve()
        if key not in cache:
            cache[key] = real(path)
        return cache[key]

    monkeypatch.setattr(session, "load_world", cached)
    monkeypatch.setattr(app, "load_world", cached)
    monkeypatch.setattr(evals, "load_world", cached)
    monkeypatch.setattr(eval_play, "load_world", cached)
    monkeypatch.setattr(loader, "load_world", cached)


_RUNNING: dict[str, Any] = {}  # The running test's patches, and whether it has had a start.
_KNOWN = {"load_world", "hit"}  # What this file patches: the same world for all, and `even_hits`.


def reusable() -> frozenset[str] | None:
    """Under which patches this test may take a start that an earlier one played (D-241), or None if it may
    not: it has patched something of its own, which could change how a start goes, or it has had one
    already, since two copies are one and the same timeline. A patch made in a `monkeypatch.context()` or by
    hand is not seen here: a test that does so plays its start before it."""
    patches = _RUNNING["patches"]
    names = frozenset(name for _, name, _ in patches._setattr)
    return None if _RUNNING["started"] or patches._setitem or not names <= _KNOWN else names


def had_a_start() -> None:
    _RUNNING["started"] = True


_REAL_LOAD = loader.load_world
_WORLD_CACHE: dict[Path, World] = {WORLD_DIR.resolve(): WORLD}


@pytest.fixture
def old_save(monkeypatch: pytest.MonkeyPatch) -> None:
    """New timelines start as they did before D-059: two drawn opening gods and the Dual Offer.

    For tests whose subject is an old save's Dual Offer (swearing, refusing, the Unwritten path).
    """
    from pantheon.config import Config
    from pantheon.engine.opening import draw_opening_gods
    from pantheon.engine.rng import RngStreams
    from pantheon.storage.db import Database
    from pantheon.ui.cli import app, session

    def create_old_timeline(db: Database, world: World, config: Config, seed_arg: int, console: Any) -> str:
        assert world.data is not None
        seed = seed_arg or config.seed or 1
        rng = RngStreams.from_seed(seed)
        gods = draw_opening_gods(rng, world.data.god_ids())
        tid = db.create_timeline(
            seed=seed, rng_state=rng.state(), events=[("opening_gods_drawn", {"gods": list(gods)})]
        )
        console.print(f"New timeline {tid[:8]} · seed {seed}")
        return tid

    monkeypatch.setattr(app, "create_timeline", create_old_timeline)
    monkeypatch.setattr(session, "create_timeline", create_old_timeline)
