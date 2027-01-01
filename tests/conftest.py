"""Shared test setup: pinned Hypothesis profile, one loaded world, cached world loads."""

import contextlib
import gc
import io
import json
import os
import pickle
import sqlite3
import sys
from collections.abc import Callable, Collection, Iterator
from functools import cache
from operator import is_
from pathlib import Path
from typing import Any

import coverage
import pytest
from hypothesis import given, settings
from hypothesis.strategies import just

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

from pantheon.engine import foe_hp, rerolls  # noqa: E402
from pantheon.engine.state import Foe, GameState  # noqa: E402
from pantheon.ui.cli import remake, start_picks  # noqa: E402
from pantheon.world import loader  # noqa: E402
from pantheon.world.loader import World  # noqa: E402
from pantheon.world.schemas import GameData  # noqa: E402

_REAL_CONNECT = sqlite3.connect


def _connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
    """A save that does not wait for the disk at each commit, which only a power cut could tell apart: each
    one waited about 1 ms (2027-01-01)."""
    conn = _REAL_CONNECT(*args, **kwargs)
    with contextlib.suppress(sqlite3.DatabaseError):  # A broken file fails where the game first reads it.
        conn.execute("PRAGMA synchronous=OFF")
    return conn


sqlite3.connect = _connect  # type: ignore[assignment]

settings.register_profile("pantheon", derandomize=True, deadline=None, database=None)
settings.load_profile("pantheon")


def pytest_collection_finish() -> None:
    """Once every test is known, what is loaded stays to the end, so the garbage collector need not walk
    through it again and again: 3 s less for the whole run (2026-12-27)."""
    given(just(0))(lambda _: None)()  # Hypothesis looks for its own random state among what can be collected.
    gc.collect()
    gc.freeze()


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

    def even(state: GameState, data: GameData, stat: str | None = None, edged: bool = False) -> int:
        return state.fight.foes[0].hit_hp if state.fight is not None else data.combat.hit_hp_at(state.tier)

    monkeypatch.setattr(foe_hp, "hit", even)


@pytest.fixture
def uncounted() -> Iterator[None]:
    """Run the test in full without counting the lines it runs, for simulated fights (D-204).

    Counting made each fight about three times slower on Python 3.13. From 3.14 on coverage.py hears of a line
    once and then no more, so counting a fight is nearly free, while every start of a recorder makes it hear
    of all lines again: there the test is just counted. A loop, as pytest-cov's own `no_cover` stops one
    recorder, and there may be two, one on top of the other: the lower then goes on."""
    if sys.version_info >= (3, 14):
        yield
        return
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


@pytest.fixture(scope="session", autouse=True)
def _shared_starts(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Where the processes of one `-n auto` run leave the starts they played for each other."""
    if "PYTEST_XDIST_WORKER" in os.environ:
        STARTS_PLAYED.append(tmp_path_factory.getbasetemp().parent / "starts")
        STARTS_PLAYED[0].mkdir(exist_ok=True)


STARTS_PLAYED: list[Path] = []  # The folder, or nothing in a run of one process.


_RUNNING: dict[str, Any] = {}  # The running test's patches, and whether it has had a start.
_KNOWN = {"load_world", "hit"}  # What this file patches: the same world for all, and `even_hits`.


def reusable() -> frozenset[str] | None:
    """Under which patches this test may take a start that an earlier one played (D-241), or None if it may
    not: it has patched something of its own, which could change how a start goes, or it has had one
    already, since two copies are one and the same timeline. A patch made in a `monkeypatch.context()` or by
    hand is not seen here: a test that does so plays its start before it."""
    return None if _RUNNING["started"] else _only_known()


def _only_known() -> frozenset[str] | None:
    """The patches of the running test, or None if one of them is its own."""
    patches = _RUNNING["patches"]
    names = frozenset(name for _, name, _ in patches._setattr)
    return None if patches._setitem or not names <= _KNOWN else names


def had_a_start() -> None:
    _RUNNING["started"] = True


_MADE: dict[Any, bytes | None] = {}  # None: asked for once so far.


def made_once(key: Any, rules: Any, make: Callable[[], Any]) -> Any:
    """A character `make` gives, made once for each key and then copied (MF16.S16): thousands of tests start
    from the same one. Each caller gets a copy of its own. A test that patches a rule makes its own; a forced
    roll (`resolve_check`) is no such patch, as making a character rolls no check."""
    if (patches := _RUNNING.get("patches")) is None:  # A test file makes it as it is read, before any test.
        return make()
    names = frozenset(name for _, name, _ in patches._setattr) - {"resolve_check"}
    if patches._setitem or not names <= _KNOWN:
        return make()
    if (key := (key, names)) not in _MADE:  # Most are never asked for again, so the first is not copied.
        _MADE[key] = None
        return make()
    if (kept := _MADE[key]) is None:
        out = io.BytesIO()
        _WithoutRules(out, rules).dump(make())
        kept = _MADE[key] = out.getvalue()
    return _WithRules(io.BytesIO(kept), rules).load()


class _WithoutRules(pickle.Pickler):
    def __init__(self, out: io.BytesIO, rules: Any) -> None:
        super().__init__(out, pickle.HIGHEST_PROTOCOL)
        self.rules = rules

    def persistent_id(self, obj: Any) -> str | None:
        return "rules" if obj is self.rules else None  # The one part that is shared.


class _WithRules(pickle.Unpickler):
    def __init__(self, kept: io.BytesIO, rules: Any) -> None:
        super().__init__(kept)
        self.rules = rules

    def persistent_load(self, _: str) -> Any:
        return self.rules


_AHEAD: dict[Any, tuple[GameData, list[tuple[int, GameState]]]] = {}
_ROWS: dict[Any, list[dict[str, Any]]] = {}
_STARTS: dict[Any, dict[str, dict[str, Any]]] = {}
_HANDS: dict[Any, tuple[GameData, list[list[str]]]] = {}
_REAL_AHEAD, _REAL_ROWS, _REAL_STARTS = remake.ahead, remake.rows, start_picks.cards
_REAL_HANDS = rerolls.talent_hands


def _ahead(choices: Any, rules: Any, seed: int) -> list[tuple[int, GameState]]:
    """`remake.ahead`, worked out once for each new character (MF16.S16). Every step before the opening writes
    20 of them to the page, and in the game each step is a process of its own; here the same few characters
    were rolled again some 250 times in each. A test that patches something works out its own."""
    if (patched := _only_known()) is None:
        return _REAL_AHEAD(choices, rules, seed)
    key = (choices.model_dump_json(), id(rules.data), seed, patched)
    if key not in _AHEAD:  # The data is kept with it, so that no other can take its place in memory.
        _AHEAD[key] = (rules.data, _REAL_AHEAD(choices, rules, seed))
    return _AHEAD[key][1]


def _kept_ahead(made: Any) -> bool:
    return any(made is kept for _, kept in _AHEAD.values())


def _rows(made: Any, data: GameData, talents: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """`remake.rows`, once for each of those and the Talents on offer beside them."""
    patched = _only_known()
    if patched is None or not _kept_ahead(made):
        return _REAL_ROWS(made, data, talents)
    key = (id(made), id(data), json.dumps(talents), patched)
    if key not in _ROWS:
        _ROWS[key] = _REAL_ROWS(made, data, talents)
    return _ROWS[key]


def _start_cards(made: Any, data: GameData) -> dict[str, dict[str, Any]]:
    """`start_picks.cards`, once for each character and its 20 rolls ahead."""
    (seed, state), ahead, patched = made[0], made[1:], _only_known()
    kept = next((k for _, k in _AHEAD.values() if len(k) == len(ahead) and all(map(is_, k, ahead))), None)
    if patched is None or kept is None:
        return _REAL_STARTS(made, data)
    key = (seed, state.model_dump_json(), id(kept), id(data), patched)
    if key not in _STARTS:
        _STARTS[key] = _REAL_STARTS(made, data)
    return _STARTS[key]


def _talent_hands(
    sheet: GameState, data: GameData, seed: int, count: int, had: Collection[str] = ()
) -> list[list[str]]:
    """`rerolls.talent_hands`, once for each character, seed and Talents had before (2027-01-01). Every step
    before the opening dealt the same 20 hands for the character and for each of the 20 rolls ahead."""
    if not _RUNNING or (patched := _only_known()) is None:  # Not in a test, or in one with rules of its own.
        return _REAL_HANDS(sheet, data, seed, count, had)
    key = (sheet.model_dump_json(), id(data), seed, count, frozenset(had), patched)
    if key not in _HANDS:  # The data is kept with it, as in `_ahead`.
        _HANDS[key] = (data, _REAL_HANDS(sheet, data, seed, count, had))
    return [[*hand] for hand in _HANDS[key][1]]


remake.ahead, remake.rows, start_picks.cards = _ahead, _rows, _start_cards
rerolls.talent_hands = _talent_hands

_REAL_LOAD = loader.load_world
_WORLD_CACHE: dict[Path, World] = {WORLD_DIR.resolve(): WORLD}


@pytest.fixture
def before_unique(monkeypatch: pytest.MonkeyPatch) -> None:
    """The game as it was before the unique Talents were dealt (D-261, MF18.S11e): first offers hold what only
    feats are now. For tests of that draw, of the feats alone, and of runs recorded back then."""
    assert WORLD.data is not None and WORLD.data.unique_talents is not None
    monkeypatch.setitem(WORLD.data.unique_talents.__dict__, "dealt", False)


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
