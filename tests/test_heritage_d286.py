"""Optional heritage training shares the ordinary clock and the single speciality slot."""

import pytest

from pantheon.engine import tools, weeks
from pantheon.engine.state import replay
from pantheon.narrator.assemble import state_view
from tests.engine.test_affinity_rite import DATA, _made
from tests.engine.test_rest_skills_regions import assert_replays, call, refused, turn
from tests.engine.test_weeks import pick, ready, says

CHECK = dict(stat="intellect", difficulty="hard", challenge_tier=1, stakes="lost time")
DAYS = DATA.rewards.training.points_per_rank


@pytest.mark.parametrize("people", [p.id for p in DATA.peoples])
def test_earned_once_and_named_on_both_checks(people: str) -> None:
    row = next(p for p in DATA.peoples if p.id == people)
    first = "wind" if people in {"humans", "riftborn"} else row.innate_affinity[0]
    sim = _made(9, people=people, people_stat="resolve", innate_affinity=first, rite="twin")
    feat = row.feat
    ask = dict(skill=feat.id, reason="practise together")
    assert "train" in refused(
        sim, "request_check", **CHECK, category=next(iter(feat.uses)), speciality=feat.id
    )
    call(sim, "train", days=1, **ask)
    assert feat.id not in sim.state.specialities
    assert state_view(sim.state, DATA)["heritage"]["progress"] == 1
    sim = turn(sim)
    result = call(sim, "train", days=DAYS - 1, **ask)
    assert result["rank"] == 1 and result["next_rank_at"] is None
    sim = turn(sim)
    assert "cap" in refused(sim, "train", days=1, **ask)
    for category in feat.uses:
        args = dict(**CHECK, category=category)
        plain = tools.check_preview(sim.state, DATA, args)
        args["speciality"] = feat.id
        before = tools.check_preview(sim.state, DATA, args)
        call(sim, "request_check", **args)
        event = sim.events[-1][1]
        assert event["chance"] == before.chance == plain.chance + 5
        assert [feat.name, 5] in event["bonuses"]
        assert before.modifier == plain.modifier + 1
    other = next(c for c in DATA.everyday_ids() if c not in feat.uses)
    assert refused(sim, "request_check", **CHECK, category=other, speciality=feat.id)
    assert refused(
        sim, "request_check", **CHECK, category=next(iter(feat.uses)), skill=other, speciality=feat.id
    )
    assert_replays(sim)


def test_week_is_optional_and_does_not_unlock_other_peoples_feats() -> None:
    sim = ready()
    row = next(p for p in DATA.peoples if p.id == sim.state.people)
    targets = {t["id"] for t in pick(sim, "train")["targets"]}
    assert {row.feat.id, row.feat.alternative} <= targets
    for other in DATA.peoples:
        if other != row:
            assert other.feat.id not in targets
            assert says(sim, f"train {other.feat.id}; work")
    old = replay(sim.events)
    assert old == sim.state and not old.specialities
    weeks.spend(sim, f"train {row.feat.id}; work")
    assert sim.state.specialities == {row.feat.id: 1}
    assert row.feat.id not in sim.state.skill_progress
    assert_replays(sim)


@pytest.mark.parametrize("row", DATA.peoples, ids=lambda p: p.id)
def test_general_speciality_can_outgrow_heritage_without_stacking(row) -> None:
    from pantheon.engine.timeline import Rejected
    from pantheon.ui.cli.app import ledger_lines

    feat = row.feat
    sim = _made(8, people=row.id, people_stat="resolve", innate_affinity="random", rite="twin")
    call(sim, "train", skill=feat.id, days=DAYS, reason="field practice")
    assert any(feat.name in line for line in ledger_lines(sim.events, DATA))
    view = state_view(sim.state, DATA)
    assert view["heritage"]["speciality"] == feat.id and "specialities" not in view
    assert view["heritage"]["d20_bonus"] == 1
    general = DATA.speciality_of(feat.alternative)
    assert general is not None
    # Compare the same trained character with each option, including the broader skill.
    sim.state.skills[general.category] = 1
    sim.state.specialities[general.id] = 2
    args = dict(**CHECK, skill=general.category)
    base = tools.check_preview(sim.state, DATA, args)
    assert base.chance is not None
    for name, bonus in [(general.id, 10), (feat.id, 5)]:
        assert (
            tools.check_preview(sim.state, DATA, dict(**args, speciality=name)).chance == base.chance + bonus
        )
    call(
        sim,
        "start_fight",
        foes=[{"name": "Guard", "person": True, "tier": 1, "threat": "standard"}],
        reason="test",
    )
    with pytest.raises(Rejected, match="outside combat"):
        tools.check_preview(sim.state, DATA, dict(**args, speciality=feat.id))


def test_short_week_costs_both_choices_and_preserves_only_the_practice_earned() -> None:
    from tests.engine.test_weeks import grudge

    sim = ready()
    feat = next(p.feat for p in DATA.peoples if p.id == sim.state.people)
    grudge(sim, 2)
    targets = {t["id"]: t["name"] for t in pick(sim, "train")["targets"]}
    assert "2/3" in targets[feat.id]
    assert says(sim, f"train {feat.id}; train {feat.alternative}")
    assert says(sim, f"train {feat.id}; work; trade")
    weeks.spend(sim, f"train {feat.id}; work")
    assert sim.state.skill_progress[feat.id] == 2
    assert feat.id not in sim.state.specialities
    assert_replays(sim)


def test_unwritten_riftborn_can_train_and_still_choose_appraisal() -> None:
    sim = _made(5, people="riftborn", ruleset="classes", unwritten=True, innate_affinity="wind")
    assert sim.state.unwritten
    feat = next(p.feat for p in DATA.peoples if p.id == "riftborn")
    call(sim, "train", skill=feat.id, days=DAYS, reason="time the current")
    sim = turn(sim)
    call(sim, "train", skill=feat.alternative, days=DAYS, reason="appraise goods")
    assert sim.state.specialities == {feat.id: 1, feat.alternative: 1}
    assert state_view(sim.state, DATA)["specialities"] == {"appraisal": {"category": "perception", "rank": 1}}
    assert_replays(sim)


def test_gifted_riftborn_training_keeps_twin_affinities_and_skill_offers() -> None:
    from pantheon.engine.state import own_copy

    sim = _made(
        11,
        people="riftborn",
        age=18,
        ruleset="affinity",
        fate="fated",
        rite="twin",
        innate_affinity="conjuring",
        second_affinity="arcane",
    )
    before = own_copy(sim.state)
    assert set(before.affinities) == {"conjuring", "arcane"}
    assert "heritage_rift_echo" not in before.specialities
    call(sim, "train", skill="heritage_rift_echo", days=DAYS, reason="listen for repeating rift pulses")
    assert sim.state.affinities == before.affinities
    assert sim.state.skill_offers == before.skill_offers
    assert sim.state.specialities == {"heritage_rift_echo": 1}
    assert_replays(sim)
