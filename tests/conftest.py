"""Shared test setup: pinned Hypothesis profile, one loaded world, cached world loads."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hypothesis import settings

from pantheon.world import loader
from pantheon.world.loader import World

settings.register_profile("pantheon", derandomize=True, deadline=None, database=None)
settings.load_profile("pantheon")

WORLD_DIR = Path(__file__).resolve().parents[1] / "world"


WORLD = loader.load_world(WORLD_DIR)  # loaded and validated once per test session


@pytest.fixture(scope="session")
def world() -> World:
    """The canon world, shared by every test."""
    return WORLD


@pytest.fixture(autouse=True)
def _cached_load_world(monkeypatch: pytest.MonkeyPatch) -> None:
    """Memoise `load_world` where the CLI imports it (F22); production code is untouched."""
    from pantheon.ui.cli import app, evals, session

    real: Callable[[Path], World] = loader.load_world
    cache = _WORLD_CACHE

    def cached(path: Path) -> World:
        key = Path(path).resolve()
        if key not in cache:
            cache[key] = real(path)
        return cache[key]

    monkeypatch.setattr(session, "load_world", cached)
    monkeypatch.setattr(app, "load_world", cached)
    monkeypatch.setattr(evals, "load_world", cached)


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
