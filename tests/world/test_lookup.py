"""Canon lookups answer as a search of the whole list would, for the very tuple asked about (D-204)."""

from collections import Counter
from dataclasses import dataclass

import pytest

from pantheon.world import lookup
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data


@dataclass(frozen=True)
class Row:
    id: str
    value: int = 0


def test_every_canon_row_is_found_by_its_id() -> None:
    assert DATA.talents is not None
    tables = (DATA.skills, DATA.effects, DATA.conditions, DATA.items, DATA.foes, DATA.talents.talents)
    for rows in tables:
        for wanted in [*(r.id for r in rows), "no_such_row", "", None]:
            assert lookup.row_of(rows, wanted) is next((r for r in rows if r.id == wanted), None)
    for cls in (*DATA.classes, *DATA.evolutions):
        assert DATA.class_of(cls.id) is cls
    assert DATA.class_of(None) is None and DATA.class_of("no_such_class") is None


def test_the_first_row_of_an_id_wins() -> None:
    first, second = Row("a", 1), Row("a", 2)
    assert lookup.row_of((first, second), "a") is first


def test_a_changed_table_gets_its_own_answers() -> None:
    """A test, or a new build of canon, changes a table by making another tuple: the old answer must not
    stand for it, nor the new one for the old."""
    skill = DATA.skills[0]
    renamed = skill.model_copy(update={"name": "Another Name"})
    changed = DATA.model_copy(update={"skills": (renamed, *DATA.skills[1:])})
    assert lookup.row_of(DATA.skills, skill.id) is skill
    assert lookup.row_of(changed.skills, skill.id) is renamed
    assert lookup.row_of(DATA.skills, skill.id) is skill


def test_answers_stay_right_when_old_tables_are_let_go() -> None:
    """Tuples made and dropped one after another take each other's place in memory; no answer may outlive
    its own."""
    for n in range(500):
        assert lookup.row_of((Row("a", n),), "a") == Row("a", n)


def test_the_work_is_done_once_for_each_tuple_and_few_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lookup, "_MOST", 3)
    done: Counter[tuple[int, ...]] = Counter()

    def work(rows: tuple[int, ...]) -> int:
        done[rows] += 1
        return sum(rows)

    total = lookup.once(work)
    tables = [(n, n + 1) for n in range(4)]
    assert [total(tables[0]), total(tables[0])] == [1, 1] and done[tables[0]] == 1
    assert [total(t) for t in tables] == [1, 3, 5, 7]  # The fourth clears the three before it.
    assert total(tables[0]) == 1 and done[tables[0]] == 2
