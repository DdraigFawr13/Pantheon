"""What was made quicker for the test run still does what it did (D-241)."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pytest

import tests.test_session as sessions
from pantheon.engine import mix_talents, own_paths, own_talents, rerolls, talent_draw, talents_on_talents
from pantheon.engine import progression as offers
from pantheon.engine.state import GameState
from pantheon.engine.unique import parts
from pantheon.storage.db import Database
from pantheon.world import yamlio
from tests import conftest
from tests.engine.test_affinity_rite import made
from tests.test_balance_kits import kits  # noqa: F401  # The fixture.
from tests.test_session import Game, game  # noqa: F401  # The fixture.

assert conftest.WORLD.data is not None
DATA = conftest.WORLD.data


def _states() -> list[GameState]:
    """Characters of both rulesets, some with a class or a trade, some with their first skill picked."""
    found = [made(seed, fate=fate).state for seed in range(1, 9) for fate in ("ordinary", "fated")]
    for state in found[::3]:
        state.skills[state.skill_offers.pop()[0]] = 1
        state.profession = "merchant"
    for row in DATA.classes[:4]:
        found.append(GameState(class_id=row.id, level=1, affinities=dict.fromkeys(["flame", "tide"], 1)))
        found[-1].skills = dict.fromkeys([s.id for s in DATA.skills if row.id in s.classes][:5], 1)
    return found


def test_every_reader_of_canon_takes_the_kept_one() -> None:
    """A module that read `world/` by itself parsed it again in each test that loads it."""
    found = {
        n: m.read_yaml for n, m in sys.modules.items() if n.startswith("pantheon") and hasattr(m, "read_yaml")
    }
    assert {"pantheon.world.loader", "pantheon.world.adapted", "pantheon.world.hunts"} <= set(found)
    assert [n for n, read in found.items() if read is not yamlio.read_yaml] == []
    assert yamlio.read_yaml is conftest._read_yaml
    one = yamlio.read_yaml("a: [1]")
    one["a"].append(2)
    assert yamlio.read_yaml("a: [1]") == {"a": [1]}  # Each reader has its own.


def test_an_offer_may_hold_what_each_rule_by_itself_allows() -> None:
    assert DATA.talents is not None
    sizes = set()
    for state in _states():
        skills = talent_draw.in_reach(state, DATA)
        closed = DATA.adapted.closed_talents if state.ruleset == "affinity" else {}
        slow = [
            t.id
            for t in sorted(DATA.talents.talents, key=lambda t: t.id)
            if t.offered
            and t.id not in closed
            and (t.excludes_trait is None or t.excludes_trait != talent_draw.base_class(state, DATA))
            and talent_draw.fits(state, DATA, t)
            and (skills is None or talent_draw.works(DATA, t, skills))
            and own_talents.fits(state, DATA, t, skills or [])
            and mix_talents.fits(state, DATA, t, skills or [])
            and (
                t.kind not in talents_on_talents.KINDS
                or talents_on_talents.goes_with(state, DATA, t) is not None
            )
            and not (
                t.kind == "choose_find"
                and state.profession
                and not DATA.crafts.gathering_of(state.profession)
            )
        ]
        assert [t.id for t in talent_draw._can_hold(state, DATA)] == slow
        sizes.add(len(slow))
    assert len(sizes) > 5  # They differ, so the rules were asked.


def test_skills_in_reach_keep_the_order_of_the_data() -> None:
    for state in _states():
        state.invented["made_up"] = DATA.skills[0].model_copy(update={"id": "made_up"})
        state.skills["made_up"] = 1
        ids = {*state.skills, *(s for offer in state.skill_offers for s in offer)}
        rows = DATA.skills_on(state.ruleset == "affinity")
        found = talent_draw.in_reach(state, DATA)
        assert found is not None
        assert [s.id for s in found] == [*(s.id for s in rows if s.id in ids), "made_up"]


def test_lists_made_once_hold_what_a_search_finds() -> None:
    by_class = offers._by_class(DATA.skills)
    for cls in DATA.classes:
        assert by_class[cls.id] == [s for s in DATA.skills if cls.id in s.classes and not s.cut]
    lists = (*DATA.affinity_basics.values(), *DATA.affinity_kits.values())
    assert DATA.everyday_magic() == {i for ids in lists for i in ids}
    for state in _states():
        both = any(all(a in state.affinities for a in s.affinities) for s in own_paths.joined_skills(DATA))
        assert own_paths.may_join(state, DATA) == both


def test_kits_share_a_character_and_never_what_happens_to_it(kits: Any) -> None:  # noqa: F811
    rules = kits.bench.load_rules()
    one, other = [k for k in kits.KITS if k.stat == "agility"][:2]
    first = kits.build(rules, one, 1)
    alone = kits._made(rules, one.stat, 1, kits.LEVEL)
    kept = kits._character(rules, one.stat, 1, kits.LEVEL)
    assert (kept.state, kept.events, kept.rng.state()) == (alone.state, alone.events, alone.rng.state())
    first.state.wounds = 5
    first.rng.roll("world", 6)
    first.events.append(("x", {}))
    second = kits.build(rules, other, 1)
    assert second.state.wounds == 0 and set(second.state.skills) >= set(other.skills)
    assert not set(second.state.skills) & (set(one.skills) - set(other.skills))
    assert ("x", {}) not in second.events and second.rng.state() == alone.rng.state()
    assert kits.build(rules, one, 1).state.wounds == 0
    other_seed = kits.build(rules, one, 2)
    assert other_seed.state.affinity_values != second.state.affinity_values


def _plain(folder: Path) -> str:
    """The screen a start leaves, without the timeline's id, which is drawn anew."""
    return re.sub(r"(?<![0-9a-f])[0-9a-f]{8}(?![0-9a-f])", "ID", (folder / "screen.json").read_text("utf-8"))


def test_a_kept_start_is_the_one_that_was_played(tmp_path: Path, capsys: Any) -> None:
    """The first may be played or kept, by what this process ran before; the others are played."""
    folders = [tmp_path / name for name in ("one", "two", "three")]
    games = []
    for folder in folders:
        folder.mkdir()
        games.append(Game(folder, capsys))
        games[-1].started()
    kept = sessions._KEPT[("started", sessions.SEED), frozenset({"load_world"})]
    (tmp_path / "kept").mkdir()
    for name, content in kept.items():
        (tmp_path / "kept" / name).write_bytes(content)
    assert {_plain(f) for f in (*folders, tmp_path / "kept")} == {_plain(folders[2])}
    timelines = set()
    for played in games:
        with Database.open(played.db) as db:
            timelines.add(db.latest_timeline())
    assert len(timelines) == 3  # No two games of one test are the same timeline.


def test_a_test_that_patches_anything_plays_its_own_start(
    game: Game,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert conftest.reusable() == frozenset({"load_world"})
    monkeypatch.setattr(talent_draw, "OFFER_SIZE", 3)
    assert conftest.reusable() is None


def test_a_talent_built_on_two_affinities_needs_both() -> None:
    named = frozenset(DATA.affinities.all_named())
    assert DATA.talents is not None
    built = {t.id: (t, talent_draw._tied_to(t, named)[0]) for t in DATA.talents.talents}
    both = [(t, needed) for t, needed in built.values() if len(needed) == 2]
    if not both:  # Canon has none now, so one is made.
        row = next(t for t, needed in built.values() if needed)
        t = row.model_copy(update={"params": {**row.params, "from": "flame", "target": "tide"}})
        both = [(t, talent_draw._tied_to(t, named)[0])]
    for talent, needed in both:
        assert talent_draw.fits(GameState(affinities=dict.fromkeys(needed, 1)), DATA, talent)
        assert not any(talent_draw.fits(GameState(affinities={a: 1}), DATA, talent) for a in needed)


def test_rerolled_hands_kept_are_the_ones_the_rules_deal() -> None:
    for seed in range(1, 7):
        sheet = made(seed, fate="fated" if seed % 2 else "ordinary").state
        had = {conftest._REAL_HANDS(sheet, DATA, seed, 5)[0][0]}  # It is dealt, so to have had it counts.
        for before in ((), had):
            dealt = conftest._REAL_HANDS(sheet, DATA, seed, 5, before)
            assert len(dealt) == 5
            first = rerolls.talent_hands(sheet, DATA, seed, 5, before)
            assert first == dealt
            first[0].clear()  # Each caller has its own.
            assert rerolls.talent_hands(sheet, DATA, seed, 5, before) == dealt


def test_what_a_deal_keeps_is_what_it_would_work_out() -> None:
    table = DATA.unique_talents
    assert table is not None
    shut = table.model_copy(update={"never": [" ".join(parts.pairs(table, ["flame", "tide"])[0])]})
    for of in (["flame"], ["flame", "tide"], ["tide", "flame", "mind"]):
        for rows in (table, shut, table):  # Another table is never answered from the first one's.
            for half in (False, True, False):
                assert parts._pairs(rows, of, half) == parts.pairs(rows, of, half)
    assert parts._pairs(shut, ["flame", "tide"], False) != parts._pairs(table, ["flame", "tide"], False)
    seen = set()
    for state in _states():
        skills = talent_draw.in_reach(state, DATA) or []
        works = parts._works(DATA, *skills)
        assert works == {p: parts.suits(DATA, p, skills) for p in (*table.moments, *table.changes)}
        seen.add(tuple(works.values()))
    assert len(seen) > 3  # They differ, so the skills were asked.


def test_a_character_made_once_is_the_same_at_every_asking() -> None:
    first, second, third = (made(987654) for _ in range(3))  # Made, made and copied, and copied.
    assert first.events == second.events == third.events and first.state == second.state == third.state
    assert first.rng.state() == second.rng.state() == third.rng.state()
    assert len({id(s.state) for s in (first, second, third)}) == 3
    assert third.rules is first.rules


def test_another_process_finds_the_start_this_one_played(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sessions, "STARTS_PLAYED", [tmp_path])
    files, patched = {"game.db": b"\x00save", "screen.json": b"{}"}, frozenset({"load_world", "hit"})
    monkeypatch.setattr(sessions, "_KEPT", {})
    sessions._keep_start(("one", 1), patched, files)
    monkeypatch.setattr(sessions, "_KEPT", {})  # As in a process that has played nothing.
    assert sessions._start_left(("one", 1), patched) == files
    assert sessions._start_left(("one", 2), patched) is None
    assert sessions._start_left(("one", 1), frozenset({"load_world"})) is None
