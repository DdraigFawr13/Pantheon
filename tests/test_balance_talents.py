"""The fight Talents' balance report plays every Talent it judges (MT.S2, D-197)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def found(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in (
        "balance_sim",
        "balance_kits",
        "balance_talents",
    ):  # Another test may have loaded one by its path.
        monkeypatch.delitem(sys.modules, name, raising=False)
    return importlib.import_module("balance_talents")


def test_d197_the_report_covers_every_fight_talent_and_calls_on_each(found: Any, monkeypatch: Any) -> None:
    rules = found.bench.load_rules()
    judged = {r.talent: r for r in found.ROWS if r.talent and not r.older and not r.rare}
    kinds = {"once", "jump", "shade", "second_wind", "foresight", "wild", "held_spell", "two_rivers"}
    kinds |= {t.kind for t in rules.data.talents.talents if t.kind.startswith(("own_", "join_"))}  # MP3.S13.
    listed = {t.id: t for t in rules.data.talents.talents if t.kind in kinds}
    legends = {r.talent for r in found.LEGENDS}
    assert set(listed) - set(judged) == {"open_hand", "quiet_exit"}
    assert set(judged) - set(listed) == legends | {r.talent for r in (*found.ADAPTED, *found.MIXED)}

    used: set[str] = set()
    play = found.bench.fight_once

    def watched(sim: Any, *args: Any) -> Any:
        got = play(sim, *args)
        used.update(e[1]["talent"] for e in sim.events if e[0] == "talent_used")
        return got

    monkeypatch.setattr(found.bench, "fight_once", watched)
    monkeypatch.setattr(found, "FIGHTS", found.FIGHTS[1:2])
    called = {
        i: r
        for i, r in judged.items()
        if i in listed and listed[i].kind in ("once", "held_spell", "own_heal", "join_again")
    }
    for row in called.values():
        found.measure(rules, row, 5)
    assert used == set(called)


def test_d197_a_talent_that_wins_too_much_is_named(found: Any) -> None:
    assert found.verdict(0.13, 0.07) == "wins too much" and found.verdict(0.11, 0.07) == "ok"


def test_d216_the_report_plays_each_adapted_talent_and_calls_on_it(found: Any, monkeypatch: Any) -> None:
    rules, used = found.bench.load_rules(), set()
    play = found.bench.fight_once

    def watched(sim: Any, *args: Any) -> Any:
        got = play(sim, *args)
        used.update(e[1]["talent"] for e in sim.events if e[0] == "talent_used")
        return got

    monkeypatch.setattr(found.bench, "fight_once", watched)
    monkeypatch.setattr(found, "FIGHTS", found.FIGHTS[2:3])
    rows = {r.talent: r for r in found.ADAPTED}
    for row in rows.values():
        found.measure(rules, row, 5)
    assert set(rows) - used == {"distrust_magic", "a_useful_curse"}  # These run by themselves.
    assert {r.talent for r in found.chosen("s5") if r.talent and not r.older} == set(rows)


def test_d216_the_report_plays_each_talent_for_a_mix_and_calls_on_it(found: Any) -> None:
    rules, used = found.bench.load_rules(), set()
    foes = {"moving_spark": found.FIGHTS[0], "three_in_a_row": found.FIGHTS[1]}
    for row in dict.fromkeys(found.MIXED):
        if row.kit == "Paying off":  # Its foes fall before the spark is worth it: the report says so.
            continue
        kit = found.kits.Kit(row.kit, "mind", found.SKILLS[row.kit], found.policy_of(row), "")
        for seed in range(1, 6):
            sim = found.kits.build(rules, kit, seed)
            found.wake(sim, row.kit)
            sim.emit("talent_offered", {"options": [row.talent]})
            found.talents.choose_talent(sim, row.talent)
            found.bench.fight_once(sim, foes[row.talent], kit.stat, kit.policy)
            used |= {p["talent"] for t, p in sim.events if t == "talent_used"}
    assert used == set(foes) == {r.talent for r in found.chosen("s11") if r.talent and not r.older}


def test_d207_a_legendary_plays_both_ways_against_the_same_way(found: Any) -> None:
    rules = found.bench.load_rules()
    for row in found.LEGENDS:
        ways = [r for r in found.ROWS if (r.talent, r.kit, r.pick) == (row.talent, row.kit, row.pick)]
        assert [r.bold for r in ways] == [False, True]
        assert {r.bold for r in found.ROWS if r.talent is None and r.kit == row.kit} == {False, True}
    rows = found.chosen("legendary")
    assert {r.talent for r in rows if r.talent and not r.older} == {r.talent for r in found.LEGENDS}
    assert not any(r.own for r in rows) and any(r.older for r in rows)

    used = set()
    for row in (r for r in found.LEGENDS if r.talent in ("all_or_nothing", "two_at_once")):
        kit = found.kits.Kit(row.kit, "mind", found.SKILLS[row.kit], found.policy_of(row), "")
        sim = found.kits.build(rules, kit, 1)
        sim.emit("talent_offered", {"options": [row.talent]})
        found.talents.choose_talent(sim, row.talent)
        found.bench.fight_once(sim, found.FIGHTS[1], kit.stat, kit.policy)
        used |= {p["talent"] for t, p in sim.events if t == "talent_used"}
    assert used == {"all_or_nothing", "two_at_once"}

    undo = next(r for r in found.LEGENDS if r.talent == "take_it_back")
    undone = []
    for seed in range(1, 6):
        kit = found.kits.Kit(
            "Mind", "mind", found.SKILLS["Mind"], found._taking_back(found.policy_of(undo)), ""
        )
        sim = found.kits.build(rules, kit, seed)
        sim.emit("talent_offered", {"options": [undo.talent]})
        found.talents.choose_talent(sim, undo.talent)
        found.bench.fight_once(sim, found.FIGHTS[3], kit.stat, kit.policy)
        undone.append(sum(t == "turn_taken_back" for t, _ in sim.events))
    assert max(undone) == 1  # Once a fight at most.

    gift = next(r for r in found.LEGENDS if r.pick == "attack")
    guards = {False: 0, True: 0}
    for bold in guards:
        row = found.replace(gift, bold=bold)
        policy = found.policy_of(row)

        def watched(*args: Any, bold: bool = bold, policy: Any = policy) -> Any:
            moves = policy(*args)
            guards[bold] += any(m["move"] == "guard" for m in moves)
            return moves

        kit = found.kits.Kit("Mind", "mind", found.SKILLS["Mind"], watched, "")
        for seed in range(6, 11):  # In seed 5 the fight ends before the loan is used.
            sim = found.kits.build(rules, kit, seed)
            sim.emit("talent_offered", {"options": ["morning_gift"]})
            found.talents.choose_talent(sim, "morning_gift")
            found._a_night(sim, "attack")
            (lent,) = sim.state.lent_skills
            found.bench.fight_once(sim, found.FIGHTS[1], kit.stat, kit.policy)
            assert lent in {p["skill"] for t, p in sim.events if t == "skill_spent"}
    assert guards[False] and not guards[True]
