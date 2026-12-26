"""The skill design tool catches a bad design and writes the owner's form (docs/specs/skill-design.md)."""

from __future__ import annotations

import copy
import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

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
    design["mixes"]["stone"] = "Sandstone Mage"
    assert any("the mix of stone and sand" in e for e in errors(tool, design, data))
    design["id"] = "sand"
    assert errors(tool, design, data) == []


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
