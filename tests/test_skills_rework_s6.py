"""Skills rework S6 (D-105; docs/specs/skills-rework.md, J5 and Specialities): everyday specialities."""

from pantheon.engine.state import GameState, replay
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

CHECK = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 1}


def test_j5_speciality_bonus() -> None:
    sim = make()
    sim.state.specialities["fishing"] = 1
    sim.state.skills["survival"] = 1
    call(sim, "request_check", **CHECK, skill="survival")
    plain = sim.events[-1][1]
    call(sim, "request_check", **CHECK, skill="survival", speciality="fishing")
    named = sim.events[-1][1]
    assert named["chance"] - plain["chance"] == 5  # Survival's own rank counts either way.
    assert named["speciality"] == "fishing" and "speciality" not in plain
    assert ["Fishing", 5] in named["bonuses"]
    sim.state.specialities["fishing"] = 2
    call(sim, "request_check", **CHECK, skill="survival", speciality="fishing")
    assert sim.events[-1][1]["chance"] - plain["chance"] == 10  # 5 a rank.


def test_s6_speciality_wrong_category_rejected() -> None:
    sim = make()
    sim.state.specialities["fishing"] = 1
    assert "survival" in refused(sim, "request_check", **CHECK, category="athletics", speciality="fishing")
    assert "category" in refused(sim, "request_check", **CHECK, speciality="fishing")  # No category at all.
    assert "unknown speciality" in refused(sim, "request_check", **CHECK, category="survival", speciality="x")
    call(
        sim, "request_check", **CHECK, category="survival", speciality="fishing"
    )  # Rank 0 in the category is fine.


def test_s6_train_speciality() -> None:
    sim = make()
    points = DATA.rewards.training.points_per_rank
    result = call(sim, "train", skill="fishing", days=points, reason="a week on the ferry lines")
    assert result["rank"] == 1 and sim.state.specialities == {"fishing": 1}
    assert "fishing" not in sim.state.skills  # It is no Skill row.
    assert sim.state.skill_progress.get("fishing", 0) == 0
    assert_replays(sim)
    sim = turn(sim)
    call(
        sim, "train", skill="fishing", days=points, reason="more"
    )  # D-065 costs: rank 2 needs twice the days.
    assert sim.state.specialities["fishing"] == 1 and sim.state.skill_progress["fishing"] == points
    sim = turn(sim)
    call(sim, "train", skill="fishing", days=points, reason="more")
    assert sim.state.specialities["fishing"] == 2
    sim = turn(sim)
    assert "cap" in refused(sim, "train", skill="fishing", days=1, reason="past the Tier 1 cap")
    assert_replays(sim)


def test_s6_old_save_still_loads() -> None:
    old = GameState().model_dump()
    del old["specialities"]
    assert GameState.model_validate(old).specialities == {}
    sim = make()
    call(sim, "train", skill="athletics", days=DATA.rewards.training.points_per_rank, reason="drills")
    assert replay(sim.events, GameState()).specialities == {}


def test_s6_canon_specialities_load_and_the_loader_rejects_bad_ones() -> None:
    from pantheon.world.loader import _speciality_problems

    assert len(DATA.specialities) == 48
    everyday = set(DATA.everyday_ids())
    assert _speciality_problems(DATA, everyday) == []
    bad = DATA.specialities[0].model_copy(update={"category": "juggling"})
    twin = DATA.specialities[1].model_copy(update={"id": "athletics"})
    problems = _speciality_problems(DATA.model_copy(update={"specialities": (bad, twin, twin)}), everyday)
    assert any("unknown category juggling" in p for p in problems)
    assert any("also a skill or category" in p for p in problems)
    assert any("used twice" in p for p in problems)


def test_s6_sheet_and_narrator_group_specialities_by_category() -> None:
    from pantheon.narrator.assemble import state_view
    from pantheon.ui.cli.app import _skill_lines
    from tests.conftest import WORLD

    sim = make()
    sim.state.specialities.update({"fishing": 1, "carpentry": 2})
    lines = _skill_lines(sim.state, WORLD)
    assert "Specialities:" in lines
    assert "  Craft: Carpentry 2" in lines and "  Survival: Fishing 1" in lines
    view = state_view(sim.state, DATA)["specialities"]
    assert view == {
        "fishing": {"rank": 1, "category": "survival"},
        "carpentry": {"rank": 2, "category": "craft"},
    }
    assert "specialities" not in state_view(make().state, DATA)
