"""The files of `world/data/adapted/` (MF7.S1, D-216): how their rows join the tables, and their switches."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.own import joined, joined_new, promises, varied_s6, varied_s7, varied_s8, varied_s9, varied_s10, varied_s11, varied_s12, varied_s13, varied_s14
from pantheon.world import adapted
from pantheon.world.adapted import AdaptedError, AdaptedFile, merge
from pantheon.world.loader import CanonError, load_data
from pantheon.world.schemas import GameData
from tests.conftest import WORLD as CANON
from tests.world.test_data import WORLD

assert CANON.data is not None
DATA = CANON.data
FILES = adapted.read(WORLD / "data" / "adapted")
NEW = {
    "id": "t_new", "name": "New", "affinity": "storm", "form": "bolt", "rarity": "common", "pool": "mana",
    "cost": 5, "affinity_only": True, "fx": "1 hit.",
}  # fmt: skip
RAW: dict[str, Any] = {
    "effects": [], "skills": [{"id": "old", "name": "Old", "cost": 5}, {"id": "kept", "name": "Kept"}],
    "conditions": [], "purposes": [{"id": "speak", "skills": ["kept"]}, {"id": "open", "forms": ["bolt"]}],
    "talents": {"talents": [{"id": "luck"}], "growth": {}},
}  # fmt: skip


def file(name: str = "a", **rows: Any) -> AdaptedFile:
    return AdaptedFile.model_validate({"slice": name, **rows})


def world(tmp_path: Path, text: str) -> GameData:
    """The canon tables with one more adapted file."""
    folder = tmp_path / "data"
    for source in (WORLD / "data").glob("**/*.yaml"):
        copy = folder / source.relative_to(WORLD / "data")
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(source.read_bytes())
    (folder / "adapted" / "t.yaml").write_text(text, encoding="utf-8")
    return load_data(folder)


def test_no_file_changes_nothing() -> None:
    assert merge(RAW, []) is RAW
    assert GameData.model_fields["adapted"].get_default(call_default_factory=True).changed == ()


def test_rows_join_the_tables() -> None:
    rows = {"skills": [NEW], "counts": {"c": {"name": "C"}}, "talents": [{"id": "wit"}]}
    raw = merge(RAW, [file(**rows, purposes={"speak": ["t_new"]}, martial_affinities={"kept": ["iron"]})])
    assert [s["id"] for s in raw["skills"]] == ["old", "kept", "t_new"]
    assert [t["id"] for t in raw["talents"]["talents"]] == ["luck", "wit"] and "growth" in raw["talents"]
    assert raw["counts"] == {"c": {"name": "C"}} and raw["martial_affinities"] == {"kept": ("iron",)}
    assert [p.get("skills") for p in raw["purposes"]] == [["kept", "t_new"], None]
    assert len(RAW["skills"]) == 2  # What was read is left as it was.


@pytest.mark.parametrize("on", [True, False])
def test_each_swap_has_its_own_switch(on: bool) -> None:
    swaps = [{"old": "old", "new": "t_new", "why": "the same", "on": on}, {"old": "luck", "why": "a copy"}]
    done = merge(RAW, [file(skills=[NEW], swaps=swaps)])["adapted"]
    assert done["closed"] == ({"old": "the same"} if on else {"t_new": "it is switched off"})
    assert done["closed_talents"] == {"luck": "a copy"}


def test_a_new_one_for_two_old_ones_goes_only_with_both_switches() -> None:
    swaps = [{"old": i, "new": "t_new", "why": "the same", "on": i == "kept"} for i in ("old", "kept")]
    assert merge(RAW, [file(skills=[NEW], swaps=swaps)])["adapted"]["closed"] == {"kept": "the same"}


@pytest.mark.parametrize("on", [True, False])
def test_each_change_has_its_own_switch(on: bool) -> None:
    done = merge(RAW, [file(changes=[{"id": "old", "to": {"cost": 8}, "on": on}])])
    assert done["adapted"]["changed"] == ([{"id": "old", "name": "Old", "cost": 8}] if on else [])
    assert done["skills"][0]["cost"] == 5  # The class rules' row.


@pytest.mark.parametrize(
    ("files", "why"),
    [
        ([file(changes=[{"id": "no", "to": {"cost": 1}}])], "change no: no such skill"),
        ([file(changes=[{"id": "old", "to": {"rarity": "rare"}}])], "change old: cannot set rarity"),
        ([file(swaps=[{"old": "no", "why": "x"}])], "swap no: no such skill or Talent"),
        ([file(swaps=[{"old": "old", "new": "no", "why": "x"}])], "swap no: no such skill or Talent"),
        ([file(n, swaps=[{"old": "old", "why": "x"}]) for n in "ab"], "swap old: twice"),
        ([file(n, changes=[{"id": "old", "to": {"cost": 1}}]) for n in "ab"], "change old: twice"),
        ([file(), file()], "slice a: twice"),
    ],
)
def test_a_file_that_does_not_fit_is_refused(files: list[AdaptedFile], why: str) -> None:
    with pytest.raises(AdaptedError, match=why):
        merge(RAW, files)


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("{slice: t, nonsense: 1}", "nonsense"),
        ("{slice: t, swaps: [{old: y_quicken, why: x}]}", "swap y_quicken: no longer offered, but in the kit of growth"),
        ("{slice: t, swaps: [{old: stoop, why: x}]}", "swap stoop: no longer offered, but in the path momentum"),
        ("{slice: t, swaps: [{old: spark_bolt, why: x}]}", "skill spark_bolt: changed and no longer offered"),
        ("{slice: t, changes: [{id: rime_dart, to: {effects: [storm_arc]}}]}", "storm_arc is storm, not its affinity"),
        (
            "{slice: t, effects: [{id: own_x, affinity: storm, name: X, kind: story, params: {}, grows: {}}]}",
            "own_x: an adapted effect's id begins with own_mf7_",
        ),
        (
            "{slice: t, skills: [{id: t_x, name: X, affinity: storm, form: bolt, rarity: common, pool: mana, cost: 5}]}",
            "t_x: an adapted skill is affinity_only",
        ),
    ],
)  # fmt: skip
def test_the_loader_refuses(tmp_path: Path, text: str, why: str) -> None:
    with pytest.raises(CanonError, match=why):
        world(tmp_path, text)


def test_canon_swaps_and_changes() -> None:
    """Every rule in the data has its code, every code its data, and what closed is still in the tables."""
    rows = {s.id: s for s in DATA.skills}
    assert set(DATA.adapted.closed) <= set(rows)
    ruled = {
        s.id
        for s in DATA.skills_on(True)
        for e in s.effects
        if (row := DATA.effect_of(e)) is not None and row.params.get("does") == "rule"
    }
    slices = [*(getattr(own, f"adapted_s{n}").RULES for n in (*range(1, 10), 11, 12)), promises.RULES]
    slices.append({**varied_s6.RULES, "spark_dodge": own.storm})  # Its rule is Charge's own.
    slices.append({**varied_s7.RULES, "push_away": own.iron})  # Its rule is the magnet's own.
    slices.append(varied_s8.RULES)
    slices.append(varied_s9.RULES)
    slices.append(varied_s10.RULES)
    slices.append(varied_s11.RULES)
    slices.append(varied_s12.RULES)
    slices.append(varied_s13.RULES)
    slices.append(varied_s14.RULES)
    slices.append(joined_new.RULES)  # Joined skills between two of them.
    slices += [p.SKILLS for p in own.NEW]  # The affinities of MF15 (D-247).
    coded = [i for rules in slices for i in rules]
    assert len(coded) == len(set(coded)) and set(coded) == ruled <= {*joined.RULES, "spark_dodge", "push_away"}
    for skill in DATA.adapted.changed:
        old = rows[skill.id]
        assert skill != old and (skill.affinity, skill.rarity) == (old.affinity, old.rarity)
        assert skill.fx != old.fx  # The holder is told the new words.
