"""The growth script of MF9 (docs/specs/growth.md J6, D-222): it plays, and it names a row that is off."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.
SEEDS = 40  # The full report uses 400 (docs/playtests/growth-*.md).


@pytest.fixture
def growth(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in (
        "balance_sim",
        "balance_kits",
        "balance_growth",
    ):  # Another test may have loaded one by its path.
        monkeypatch.delitem(sys.modules, name, raising=False)
    found = importlib.import_module("balance_growth")
    monkeypatch.setitem(sys.modules, "balance_growth", found)
    return found


def test_a_level_ten_character_is_felt_to_be_stronger(growth: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    group = "Standard and 2 minions"
    monkeypatch.setattr(growth, "ROWS", {(group, 1, 1): None, (group, 1, 10): None})
    low, high = growth.measure(growth.bench.load_rules(), SEEDS).values()
    assert high["wins"] >= 90 and high["wins"] - low["wins"] >= 20  # 9.7 points apart before D-222.
    assert high["left"] > low["left"]


def test_a_row_off_the_spec_is_named(growth: Any) -> None:
    rows = {
        growth.key(row): {"wins": wanted or 50.0, "turns": 2.0, "left": 50.0}
        for row, wanted in growth.ROWS.items()
    }
    assert growth.problems(rows, rows) == []
    assert "All as asked" in growth.report(rows, rows, 1, "2026-12-25")
    late, early = growth.key(("Elite", 1, 5)), growth.key(("Elite", 1, 1))
    now = rows | {late: rows[late] | {"wins": 80.0}, early: rows[early] | {"wins": 70.0}}
    first, second = growth.problems(now, rows)
    assert first.startswith(early) and second.startswith(late)
    assert f"- {second}" in growth.report(now, rows, 1, "2026-12-25")
    long = growth.key(("Elite", 1, 10))
    (slow,) = growth.problems(rows | {long: rows[long] | {"turns": 5.5}}, rows)
    assert slow == f"{long}: 5.5 turns, the spec allows 4.3."  # What it took before MF9.S3.


def test_it_writes_and_reads_its_rows(growth: Any, monkeypatch: Any, tmp_path: Path, capsys: Any) -> None:
    monkeypatch.setattr(growth, "ROWS", {("One standard", 1, 1): None})
    kept = tmp_path / "rows.json"
    growth.main(["--runs", "2", "--date", "2026-12-25", "--save", str(kept)])
    growth.main(["--runs", "2", "--date", "2026-12-25", "--before", str(kept)])
    (row,) = json.loads(kept.read_text(encoding="utf-8")).values()
    assert f"| {row['wins']:.1f} % | {row['wins']:.1f} % |" in capsys.readouterr().out


def test_found_gear_is_the_engines_own_and_wins_more(growth: Any, monkeypatch: Any, capsys: Any) -> None:
    rules = growth.bench.load_rules()
    worn = growth.ready(rules, 11, 1, True).state.equipped
    assert worn == {"weapon": "longsword", "armour": "chain_shirt"}  # The spec's walk: Levels 2, 5, 8, 11.
    row = ("Standard and 2 minions", 2, 11)
    plain, geared = (growth.measure(rules, SEEDS, 1, [row], found) for found in (False, True))
    assert geared[growth.key(row)]["wins"] - plain[growth.key(row)]["wins"] >= 10  # 26 points at 400 seeds.
    monkeypatch.setattr(growth, "ROWS", {row: None})
    monkeypatch.setattr(growth, "STEPS", [])
    growth.main(["--runs", "2", "--date", "2026-12-25", "--gear"])
    assert f"| {growth.key(row)} | 5 | 14 |" in capsys.readouterr().out


def test_every_third_level_takes_a_hit_off_a_foe(growth: Any) -> None:
    """D-222 S5: `hit_hp` and `hit_per_level` are a pair. Change one alone and a level here stops counting."""
    rules = growth.bench.load_rules()

    def needs(level: int, tier: int) -> list[int]:
        size = growth.foe_hp.hit(growth.ready(rules, level, 1, True).state, rules.data, growth.STAT)
        return [-(-hits * rules.data.combat.hit_hp_at(tier) // size) for hits in (1, 2, 3)]

    for level in growth.FELT_AT:
        if level == 13:
            continue  # The new tier's better odds shorten that one, not the size of a hit.
        tier = 1 + (level > 10)
        assert sum(needs(level, tier)) < sum(needs(level - 3, tier)), level


def test_the_steps_report_says_which_levels_are_felt(growth: Any, monkeypatch: Any, capsys: Any) -> None:
    monkeypatch.setattr(growth, "FELT_AT", (4,))
    turns = {4: 3.0, 1: 5.0}
    monkeypatch.setattr(
        growth, "measure", lambda *a: {growth.key(r): {"turns": turns[r[2]]} for r in growth.felt_rows()}
    )
    growth.main(["--date", "2026-12-25", "--steps"])
    assert (
        "| 4 | Tier 1 | 42 to 61 HP | 5.0 to 3.0 | 5.0 to 3.0 | 5.0 to 3.0 | yes |" in capsys.readouterr().out
    )
    turns[4] = 4.8
    growth.main(["--date", "2026-12-25", "--steps"])
    assert "| yes |" not in capsys.readouterr().out


def test_a_crafter_is_held_against_a_finder(growth: Any, monkeypatch: Any, capsys: Any) -> None:
    """D-238: the smith's gear is the engine's own parts and ladders, and a lead past the limit is named."""
    rules = growth.bench.load_rules()

    def worn(level: int, plan: str) -> dict[str, str]:
        found: dict[str, str] = growth.made_by(growth.ready(rules, level, 1), level, growth.PLANS[plan])
        return found

    assert worn(4, "Crafter") == {"armour": "padded_jerkin", "weapon": "sword"}
    assert worn(4, "Armour first") == {"armour": "chain_shirt"}
    assert worn(13, "Weapon first") == {"armour": "chain_shirt", "weapon": "rune_sword"}
    monkeypatch.setattr(growth, "CRAFTER_AT", (13,))
    monkeypatch.setattr(growth, "CRAFTER_FIGHTS", ("Elite",))
    for lead, said in ((100.0, ": as asked."), (-101.0, ": NOT as asked.")):
        monkeypatch.setattr(growth, "LEAD", lead)
        monkeypatch.setattr(growth, "ProcessPoolExecutor", _OneAfterAnother)
        growth.main(["--runs", "2", "--date", "2026-12-25", "--crafter"])
        assert said in capsys.readouterr().out


class _OneAfterAnother:
    def __init__(self, jobs: int) -> None: ...

    def __enter__(self) -> _OneAfterAnother:
        return self

    def __exit__(self, *_: object) -> None: ...

    map = staticmethod(map)
