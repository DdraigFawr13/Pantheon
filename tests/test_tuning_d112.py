"""Tuning slice (D-112, owner form tune1): Martial path skills' own effects, and Move skills as steps."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.tools import check_preview
from pantheon.world.loader import _effect_problems
from tests.engine.test_magic import DATA, HOUND, RULES, character, damage, fight, force, move, of
from tests.test_effects import BRUTE

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]

CANON = replace(RULES, data=DATA)
AFFINITIES = {a for a in (*DATA.affinities.basic, *DATA.affinities.rare)}
MARTIAL_PATH = [
    s
    for s in DATA.skills
    if s.path and s.affinity is None and s.form not in ("sense", "shape") and not s.cut and s.tier == 1
]  # Tier 2 path skills (D-128) are checked in test_tier2_skills.


def test_d112_every_martial_path_fight_skill_has_its_own_effect() -> None:
    assert len(MARTIAL_PATH) == 27  # D-113 (kit1) made Read the Field a Ward.
    for skill in MARTIAL_PATH:
        assert skill.effects[0] == f"own_{skill.id}" and set(skill.effects[1:]) <= {
            f"own_{skill.id}_2"
        }  # D-114.
        assert DATA.effect_of(skill.effects[0]).affinity == "martial"  # type: ignore[union-attr]
    assert _effect_problems(DATA, AFFINITIES) == []
    brand = next(
        s for s in DATA.skills if s.id == "ember_brand"
    )  # An element skill can't take a Martial one.
    wrong = brand.model_copy(update={"effects": ("own_x_fistsworn_throw",)})
    bad = DATA.model_copy(update={"skills": (*DATA.skills, wrong.model_copy(update={"id": "t_wrong"}))})
    assert any("is martial, not its affinity" in p for p in _effect_problems(bad, AFFINITIES))


def test_d112_a_martial_own_effect_fires(force: Any) -> None:
    sim = fight(character("x_fistsworn_throw", rules=CANON), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="x_fistsworn_throw", stat="vigor")
    assert [(a["condition"], a["exchanges"]) for a in of(done["events"], "condition_applied")] == [
        ("prone", 2)
    ]


def test_d112_a_move_with_a_fight_effect_is_a_step(force: Any) -> None:
    """Ebb (Slip) used to flee on a success and fire only on a failed flee; now it never rolls, the fight
    goes on, and the blows slide off."""
    sim = fight(character("tideward", rules=CANON), "strike", foes=(HOUND,))
    ebb = next(s for s in DATA.skills if s.id == "tideward")
    assert effects.is_step(DATA, ebb)
    check = {"stat": "agility", "move": "flee", "skill": "tideward"}
    assert check_preview(sim.state, DATA, check).outcome is Outcome.SUCCESS  # The preview shows no roll.
    force(Outcome.FAILURE)  # Not used: a step does not roll.
    done = move(sim, **check)
    assert done["result"]["check_id"] is None and sim.state.fight is not None
    assert of(done["events"], "fight_ended") == [] and damage(done["events"]) == 0
    assert [a["tag"] for a in of(done["events"], "self_effect_applied")] == ["Slip: 2 blows"]


def test_d112_a_sure_flee_move_still_flees() -> None:
    windborne = next(s for s in DATA.skills if s.id == "x_wayfinder_windborne")
    assert not effects.is_step(DATA, windborne)
    sim = fight(character("x_wayfinder_windborne", rules=CANON), "strike", foes=(HOUND,))
    done = move(sim, stat="agility", move="flee", skill="x_wayfinder_windborne")
    assert [p["result"] for p in of(done["events"], "fight_ended")] == ["fled"]
    plain = next(s for s in DATA.skills if s.id == "sidestep")  # No effects: a plain flight, as before.
    assert not effects.is_step(DATA, plain)


def test_d112_a_foe_hit_reports_hits_past_its_last(force: Any) -> None:
    """The balance sim's Offense counts overkill (D-112): `foe_hit` says how many hits the clamp dropped."""
    sim = fight(character("x_fistsworn_throw", rules=CANON), "strike", foes=(HOUND,))
    force(Outcome.TRIUMPH)
    done = move(sim, move="attack", target="f1", skill="x_fistsworn_throw", stat="vigor")
    hit = of(done["events"], "foe_hit")[0]
    assert hit["hits"] == 2 and hit["overkill"] >= 1  # A Hound has 2 hits.
