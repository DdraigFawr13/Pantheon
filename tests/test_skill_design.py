"""The skill design tool catches a bad design and writes the owner's form (docs/specs/skill-design.md)."""

from __future__ import annotations

import copy
import importlib
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from pantheon.world.loader import load_world
from pantheon.world.schemas import GameData, OwnThing, Skill

ROOT = Path(__file__).resolve().parents[1]
WORDS = [
    "Amber",
    "Birch",
    "Cedar",
    "Dune",
    "Elm",
    "Fern",
    "Gorse",
    "Heath",
    "Iris",
    "Juniper",
    "Kelp",
    "Larch",
    "Maple",
    "Nettle",
    "Oak",
    "Pine",
    "Quince",
    "Reed",
]


@pytest.fixture(scope="module")
def tool() -> Any:
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(ROOT / "scripts"))
        importlib.import_module("skill_design")
        yield {name: sys.modules[f"designing.{name}"] for name in ("brief", "check", "draft", "page")}


@pytest.fixture(scope="module")
def data() -> GameData:
    found = load_world(ROOT / "world").data
    assert found is not None
    return found


def _skill(word: str, **more: Any) -> dict[str, Any]:
    return (
        dict(name=f"{word} Zzyx", form="bolt", text=f"A hit, and {word} grows.", clever="Hide behind it.")
        | more
    )


@pytest.fixture
def design(data: GameData) -> dict[str, Any]:
    """The smallest design that passes: two paths and 20 skills, with names nobody has."""
    paths = [
        dict(
            id=f"p{n}",
            name=f"{w} Qworl",
            rule="A foe you hit is slower.",
            exact="One mark.",
            choice="Now or later.",
        )
        | dict(skills=[_skill(WORDS[n])])
        for n, w in enumerate(("Umber", "Violet"))
    ]
    gets = [dict(get="free"), dict(get="free"), dict(get="cheap"), dict(get="cheap")]
    others = [*data.affinities.basic, *data.affinities.rare]
    return dict(
        id="zzyx",
        name="Zzyx",
        slice="MF0.S0a",
        round="review-zzyx-1",
        status="Proposed",
        intro="Here is Zzyx.",
        heart="It is a test.",
        apart=[["Stone", "Stone is real."]],
        paths=paths,
        fight=[_skill(w) for w in WORDS[2:13]],
        outside=[_skill(w, form="sense", **get) for w, get in zip(WORDS[13:17], gets, strict=True)]
        + [_skill(WORDS[17], form="shape"), _skill("Sorrel", form="shape")],
        joined=[_skill("Thistle", **{"with": "stone"})],
        epic=dict(name="Yarrow Zzyx", limit="once a day", text="The hill moves.", clever="Ride it."),
        mixes={a: f"Vwyx {chr(97 + n) * 7}" for n, a in enumerate(others)},
    )


def errors(tool: Any, design: dict[str, Any], data: GameData) -> list[str]:
    return [line for line in tool["check"].check(design, data) if line.startswith("ERROR")]


def test_a_whole_design_passes(tool: Any, design: dict[str, Any], data: GameData) -> None:
    assert errors(tool, design, data) == []


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda d, taken: d["fight"][0].update(name=taken), "the name is taken"),
        (lambda d, taken: d["fight"][0].update(name=d["fight"][1]["name"]), "used twice"),
        (lambda d, taken: d["fight"][0].update(text="A hit past the foe's guard."), "writing standard"),
        (lambda d, taken: d["fight"][0].update(form="kick"), "no form"),
        (lambda d, taken: d["joined"][0].update({"with": "cheese"}), "no affinity"),
        (lambda d, taken: d["fight"].pop(), "an affinity needs 20"),
        (lambda d, taken: d["outside"][0].pop("get"), "`get: free`, not 2"),
        (lambda d, taken: d["mixes"].pop("stone"), "no name with stone"),
        (lambda d, taken: d.pop("heart"), "heart: missing"),
    ],
)
def test_the_check_names_what_is_wrong(
    tool: Any, design: dict[str, Any], data: GameData, change: Any, says: str
) -> None:
    change(design, data.skills[0].name)
    assert any(says in line for line in errors(tool, design, data))


def test_a_name_kept_from_the_owner_is_taken_but_not_shown(
    tool: Any, design: dict[str, Any], data: GameData
) -> None:
    taken = tool["check"].names_in_use(data)
    kept = next(name for name, where in taken.items() if where == "kept from the owner")
    design["fight"][0]["name"] = kept
    [line] = [e for e in errors(tool, design, data) if "taken" in e]
    assert line.endswith("(kept from the owner)")


def test_an_affinity_not_built_yet_holds_its_mix_names(
    tool: Any, design: dict[str, Any], data: GameData
) -> None:
    design["mixes"]["stone"] = "Fossil Mage"
    assert any("the mix of stone and time" in e for e in errors(tool, design, data))
    design["id"] = "time"
    pairs = {a: {b: n for b, n in row.items() if b != "time"} for a, row in data.mixes.pairs.items()}
    before = data.model_copy(update={"mixes": data.mixes.model_copy(update={"pairs": pairs})})
    assert errors(tool, design, before) == []  # As it was before Time opened, the last of MF15's eight.


def test_the_draft_rows_are_rows_the_game_takes(tool: Any, design: dict[str, Any]) -> None:
    rows = tool["draft"].rows(design)
    assert len([Skill.model_validate(r) for r in rows["skills"]]) == 20  # The Epic has rows of another shape.
    assert [OwnThing.model_validate(r).skills for r in rows["own_things"]] == [
        ("amber_zzyx",),
        ("birch_zzyx",),
    ]


def test_the_form_asks_about_every_skill_and_both_paths(tool: Any, design: dict[str, Any]) -> None:
    config = tool["page"].form(design, {}, now=0)["config"]
    asked = [i for s in config["sections"] for i in s["items"]]
    assert len([i for i in asked if i["type"] == "keep"]) == 21
    assert [i["title"] for i in asked if i["type"] == "reply"] == [
        "Path 1: Umber Qworl",
        "Path 2: Violet Qworl",
    ]


def test_a_batch_of_old_skills_shows_what_each_does_today(
    tool: Any, design: dict[str, Any], data: GameData
) -> None:
    old = data.skills[0]
    batch = {k: copy.copy(design[k]) for k in ("id", "name", "slice", "round", "intro", "heart")} | dict(
        rework=True, fight=[_skill("Amber", name=old.name, replaces=old.id, affinity="stone")]
    )
    assert errors(tool, batch, data) == []
    assert tool["draft"].rows(batch)["skills"][0]["id"] == old.id
    [keep] = [
        i
        for s in tool["page"].form(batch, {old.id: "Old words."}, now=0)["config"]["sections"]
        for i in s["items"]
        if i["type"] == "keep"
    ]
    assert "Today: Old words." in keep["desc"]


def test_the_brief_holds_what_a_designer_needs(tool: Any, data: GameData) -> None:
    text = tool["brief"].brief(data, "stone", "Stone", ["wind"])
    heads = [line[2:] for line in text.splitlines() if line.startswith("# ")]
    assert "Near it: wind" in heads
    assert any("Rules more than one skill has" in h for h in heads)
    empty = [
        part.splitlines()[0] for part in text.split("\n# ") if not "".join(part.splitlines()[1:]).strip()
    ]
    assert empty == []


@pytest.fixture
def fighting(tool: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    # Loaded afresh together: another test may have swapped `balance_sim` under a `balance_kits`
    # already loaded, and `_one` would then change one copy and fight with the other.
    for name in ("balance_sim", "balance_kits", "designing.fight"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    fight = importlib.import_module("designing.fight")
    assert fight.balance_kits.bench is fight.balance_sim
    monkeypatch.setattr(fight.balance_kits, "FIGHTS", fight.balance_kits.FIGHTS)  # `_one` changes both of
    monkeypatch.setattr(fight.balance_sim, "scenarios_for", fight.balance_sim.scenarios_for)  # these.
    return fight


@pytest.mark.usefixtures("uncounted")
def test_the_paths_of_a_design_fight_with_their_own_rules(
    fighting: Any, design: dict[str, Any], data: GameData, tmp_path: Path
) -> None:
    """The first path's rule fells whoever stands at a turn's end, so it wins what no path does not."""
    file = tmp_path / "zzyx.yaml"
    file.write_text(yaml.safe_dump(design | {"rules": "zzyx_rules.py"}), encoding="utf-8")
    (tmp_path / "zzyx_rules.py").write_text(
        "from pantheon.engine.own.parts import Path, fight_of, lose\n"
        "class Fell(Path):\n"
        "    def end(self, sim, row, turn):\n"
        "        for foe in list(fight_of(sim.state).standing):\n"
        "            lose(sim, foe, 99, 'the test')\n"
        "RULES = {'p0': Fell()}\n",
        encoding="utf-8",
    )
    (tmp_path / "zzyx_kits.py").write_text(
        "from kit_base import Kit, plain\n"
        "KITS = (Kit('First', 'zzyx', ('amber_zzyx',), plain('amber_zzyx'), ''),)\n",
        encoding="utf-8",
    )
    near = fighting.near_of(design, data)
    assert near == ["stone"]
    played = fighting.kits(file, near)
    assert [k.name for k in played[:2]] == ["No path", "First"] and played[2].affinity == "stone"
    made = fighting.paths_file(file, tmp_path / "out")
    bare, first = (fighting._one((file, made, near, i, 3)) for i in (0, 1))
    assert first["two"] == 1 and bare["two"] < 1
