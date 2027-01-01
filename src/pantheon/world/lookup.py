"""Lookups over canon rows, worked out once for each tuple of rows (D-204).

A fight asks for the same few skills, effects and Talents thousands of times, and reading a whole list for each
answer took most of a simulated fight. Canon rows are frozen, and a changed table is always a new tuple, so
an answer about a tuple holds for as long as that very tuple is asked about.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol

_MOST = 64  # Tuples each lookup remembers. A game asks about one of each; tests build changed tables.


class _Row(Protocol):
    @property
    def id(self) -> str: ...


class _NamedRow(_Row, Protocol):
    @property
    def name(self) -> str: ...


def once[T, R](work: Callable[[tuple[T, ...]], R]) -> Callable[[tuple[T, ...]], R]:
    """`work`, done once for each tuple. The tuple is kept with its answer, so no other can take its place in
    memory while the answer stands. The answer is shared: a caller only reads it."""
    kept: dict[int, tuple[Any, R]] = {}

    def found(rows: tuple[T, ...]) -> R:
        known = kept.get(id(rows))
        if known is None:
            if len(kept) >= _MOST:
                kept.clear()
            known = kept[id(rows)] = (rows, work(rows))
        return known[1]

    return found


def once_for[R](work: Callable[..., R]) -> Callable[..., R]:
    """The same for an answer about several tuples, or other frozen canon, at a time."""
    kept: dict[tuple[int, ...], tuple[Any, R]] = {}

    def found(*tables: Any) -> R:
        key = tuple(map(id, tables))
        known = kept.get(key)
        if known is None:
            if len(kept) >= _MOST:
                kept.clear()
            known = kept[key] = (tables, work(*tables))
        return known[1]

    return found


@once
def _by_id(rows: tuple[_Row, ...]) -> Mapping[str, _Row]:
    return {row.id: row for row in reversed(rows)}  # The first row of an id wins, as a search would have it.


@once
def names_of(rows: tuple[_NamedRow, ...]) -> Mapping[str, str]:
    """Each row's name by its id, in the order of the rows. Shared: a caller that adds to it copies it first."""
    return {row.id: row.name for row in rows}


def by_id[T: _Row](rows: tuple[T, ...]) -> Mapping[str, T]:
    """Every row by its id. Shared: a caller only reads it."""
    return _by_id(rows)  # type: ignore[return-value]  # The rows it was made from.


def row_of[T: _Row](rows: tuple[T, ...], row_id: str | None) -> T | None:
    """The first row with this id; None for no id."""
    if row_id is None:
        return None
    return _by_id(rows).get(row_id)  # type: ignore[return-value]  # The rows it was made from.
