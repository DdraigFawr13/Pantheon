"""Seeded, named random streams (ENG-03, D-022).

Each stream has its own generator, so rolling loot never shifts the next check.
Stream state serialises to plain JSON types so forks can restore it (ENG-08).
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any

STREAMS: tuple[str, ...] = (
    "checks",
    "combat",
    "companion",
    "growth",
    "grudge",
    "home",
    "jobs",
    "legend",
    "loot",
    "opening",
    "rare",
    "rival",
    "tasks",
    "unique",  # The unique Talents that a new character is dealt (D-261).
    "world",
)

type StreamState = dict[str, list[Any]]


def _fresh(seed: int, name: str) -> random.Random:
    return random.Random(f"pantheon:{seed}:{name}")


def reroll_seeds(seed: int, count: int, what: str = "reroll") -> list[int]:
    """The seeds a new character's rerolls use, settled by its own seed: the same ones each time (D-244).
    `what` names a set of its own, as the Talents have (D-246)."""
    source = random.Random(f"pantheon:{seed}:{what}")
    return [source.randrange(2**62) + 1 for _ in range(count)]


def deal(seed: int, name: str, options: Sequence[str], size: int) -> list[list[str]]:
    """The options shuffled once and dealt in hands of `size`, so none comes twice (D-245)."""
    cards = sorted(options)
    random.Random(f"pantheon:{seed}:{name}").shuffle(cards)
    return [cards[i : i + size] for i in range(0, len(cards), size)]


class RngStreams:
    def __init__(self, generators: dict[str, random.Random], seed: int | None = None) -> None:
        self._generators = generators
        self._seed = seed  # What a stream not in `generators` starts from, the first time it is read.

    @classmethod
    def from_seed(cls, seed: int) -> RngStreams:
        return cls({}, seed)

    def _stream(self, name: str) -> random.Random:
        """The stream's generator, made when it is first needed: most turns roll on one or two of them."""
        if name not in self._generators and self._seed is not None and name in STREAMS:
            self._generators[name] = _fresh(self._seed, name)
        return self._generators[name]

    @classmethod
    def from_state(cls, state: StreamState, seed: int | None = None) -> RngStreams:
        """Restore saved streams. A stream the save lacks (added later) starts as `from_seed` starts it."""
        generators = {}
        for name in STREAMS:
            if name not in state and seed is not None:
                generators[name] = _fresh(seed, name)
                continue
            gen = random.Random()
            version, internal, gauss = state[name]
            gen.setstate((version, tuple(internal), gauss))
            generators[name] = gen
        return cls(generators)

    def state(self) -> StreamState:
        out: StreamState = {}
        for name in STREAMS:
            version, internal, gauss = self._stream(name).getstate()
            out[name] = [version, list(internal), gauss]
        return out

    def restore(self, state: StreamState) -> None:
        """Set these streams back to a saved state, in place."""
        self._generators = RngStreams.from_state(state)._generators

    def roll(self, stream: str, sides: int) -> int:
        """Return an integer from 1 to `sides` inclusive from the named stream."""
        if sides < 1:
            raise ValueError("sides must be at least 1")
        return self._stream(stream).randint(1, sides)

    def choose_distinct(self, stream: str, options: tuple[str, ...], count: int) -> tuple[str, ...]:
        return tuple(self._stream(stream).sample(options, count))
