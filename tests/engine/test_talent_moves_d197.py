"""D-197, MT.S2 (docs/specs/talents-rework.md): the Talents that act in a fight."""

from typing import Any

import pytest

from pantheon.engine import talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import choose_profession
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.ui.cli.app import ledger_lines
from tests.engine import one_talent
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.
assert DATA.talents is not None
TALENTS = {t.id: t for t in DATA.talents.talents}


def _skill(affinity: str, form: str) -> str:
    return next(s.id for s in DATA.skills if (s.affinity, s.form, s.rarity) == (affinity, form, "common"))


def held(talent: str, *skills: str, seed: int = 3) -> Simulation:
    sim = made(seed)
    choose_profession(sim, "merchant")
    for skill in skills:
        rarity = next(s.rarity for s in DATA.skills if s.id == skill)
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    sim.emit("talent_offered", {"options": [talent], "draw": talent_draw.DRAW})
    talents.choose_talent(sim, talent)
    talents.name_talent(sim, "Mine")
    return sim


def refused(sim: Simulation, **args: Any) -> str:
    result = apply_tool(sim, "fight_move", {"stat": "intellect", **args})
    assert not result.accepted
    return result.reason or ""


def hurt(sim: Simulation, percent: int) -> None:
    amount = sim.state.max_hp * percent // 100
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "hazard:x", "reason": "x"})


def no_roll(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: Any) -> Any:
        raise AssertionError("this move must not roll")

    monkeypatch.setattr("pantheon.engine.tools.resolve_check", boom)


# Called on with a move --------------------------------------------------------------------------------------


def test_d197_cornered_wolf_lands_clean_below_half_hp_once(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = fight(held("cornered_wolf"), "strike", "strike")
    args = {"move": "attack", "target": "f1", "talent": True}
    assert "below half HP" in refused(sim, **args)
    hurt(sim, 55)
    no_roll(monkeypatch)
    odds = check_preview(sim.state, DATA, {"stat": "vigor", **args})
    assert odds.outcome is Outcome.SUCCESS and odds.chance is None
    done = move(sim, **args)
    assert done["result"]["outcome"] == "success" and of(done["events"], "foe_hit")[0]["hits"] == 1
    assert "spent for this fight" in refused(sim, **args)
    assert any("Mine" in line and "used" in line for line in ledger_lines(sim.events, DATA))
    assert replay(sim.events) == sim.state


def test_d197_take_the_hit_lets_every_blow_land(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    plain = fight(held("cornered_wolf"), "strike", "strike")
    force(Outcome.SUCCESS)
    one = move(plain, move="attack", target="f1")["result"]["damage"]  # A clean hit stops its target's blow.
    sim = fight(held("take_the_hit"), "strike", "strike")
    no_roll(monkeypatch)
    done = move(sim, move="attack", target="f1", talent=True)
    assert done["result"]["outcome"] == "success" and done["result"]["hits"] == 1  # A triumph until D-257.
    assert done["result"]["damage"] > one > 0  # The target's blow lands too, though it fell.


@pytest.mark.parametrize(
    ("talent", "affinity", "uses"), [("wrong_way_round", "flame", 1), ("iron_thrift", "iron", 2)]
)
def test_d197_a_skill_the_wrong_way_round(force: Any, talent: str, affinity: str, uses: int) -> None:
    bolt, ward = _skill(affinity, "bolt"), "iron_hide" if affinity == "iron" else ""
    ward = next(s.id for s in DATA.skills if s.affinity == affinity and s.form in ("ward", "guard", "wall"))
    sim = fight(held(talent, bolt, ward), "strike", "strike")
    force(Outcome.SUCCESS)
    assert "attack" in refused(sim, move="guard", skill=bolt)  # Not without the Talent.
    assert "attack skill to guard" in refused(sim, move="guard", skill=ward, talent=True)
    guarded = move(sim, move="guard", skill=bolt, talent=True)
    assert guarded["result"]["block_percent"] == 100
    if uses == 2:
        assert move(sim, move="attack", target="f1", skill=ward, talent=True)["result"]["hits"] >= 1
    assert "spent" in refused(sim, move="attack", target="f2", skill=ward, talent=True)
    assert replay(sim.events) == sim.state


def test_d197_iron_thrift_is_for_iron_only() -> None:
    flame = _skill("flame", "bolt")
    sim = fight(held("iron_thrift", flame), "strike", "strike")
    assert "is not for" in refused(sim, move="guard", skill=flame, talent=True)


def test_d197_spare_motion_turns_a_stopped_blow_back(force: Any) -> None:
    sim = fight(held("spare_motion"), "strike", "heavy")
    force(Outcome.FAILURE)
    failed = move(sim, move="guard", talent=True)
    assert not of(failed["events"], "talent_used")  # Nothing stopped, so it is not spent.
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.intent = "strike" if foe.id == "f1" else "heavy"
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", talent=True)
    assert [(h["foe"], h["hits"]) for h in of(done["events"], "foe_hit")] == [("f2", 1)]  # The worst blow.
    assert done["result"]["damage"] == 0 and "turns the blow back" in done["result"]["summary"]
    assert "spent" in refused(sim, move="guard", talent=True)
    assert replay(sim.events) == sim.state


def test_d197_second_thoughts_changes_the_shown_move(force: Any) -> None:
    for seed in range(1, 9):
        sim = fight(held("second_thoughts", seed=seed), "heavy", "guard")
        force(Outcome.FAILURE)
        done = move(sim, move="guard", talent=True, talent_target="f1")
        (used,) = of(done["events"], "talent_used")
        assert used["intent"] != "heavy" and "changes its mind" in done["result"]["summary"]
        assert replay(sim.events) == sim.state
    sim = fight(held("second_thoughts"), "heavy", "guard")
    assert "talent_target" in refused(sim, move="guard", talent=True)


def test_d197_stare_down_makes_one_foe_guard(force: Any) -> None:
    sim = fight(held("stare_down"), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", talent=True)
    assert done["result"]["damage"] == 0 and "thinks better of it" in done["result"]["summary"]
    assert replay(sim.events) == sim.state
    wary = fight(held("stare_down"), "guard", foes=(HOUND,))
    assert "already on its guard" in refused(wary, move="attack", target="f1", talent=True)


def test_d197_a_turned_skill_still_does_what_it_does(force: Any) -> None:
    sim = fight(held("wrong_way_round", "rime_dart"), "strike", "strike")
    force(Outcome.SUCCESS)
    done = move(sim, move="guard", skill="rime_dart", talent=True)
    assert [c["condition"] for c in of(done["events"], "condition_applied")] == ["chilled"]
    assert replay(sim.events) == sim.state


def test_d197_party_tricks_holds_a_foe_with_an_everyday_spell(force: Any) -> None:
    trick = _skill("flame", "shape")
    sim = fight(held("party_tricks", trick), "strike", foes=(HOUND,))
    assert "only outside fights" in refused(sim, move="cast", target="f1", skill=trick)
    force(Outcome.SUCCESS)
    done = move(sim, move="cast", target="f1", skill=trick, talent=True)
    assert [c["condition"] for c in of(done["events"], "condition_applied")] == ["held"]
    assert done["result"]["damage"] == 0


def test_d197_open_hand_and_quiet_exit_do_not_roll(monkeypatch: pytest.MonkeyPatch) -> None:
    no_roll(monkeypatch)
    sim = fight(held("open_hand"), "strike", foes=(HOUND,))
    done = move(sim, move="settle", target="f1", talent=True)
    assert of(done["events"], "foe_settled")[0]["hits"] == 1
    away = fight(held("quiet_exit"), "strike", foes=(HOUND,))
    assert move(away, move="flee", talent=True)["result"]["fight_over"]


def test_d197_a_talent_is_called_on_only_with_its_own_move() -> None:
    sim = fight(held("quiet_exit"), "strike", "strike")
    assert "goes with flee" in refused(sim, move="guard", talent=True)
    other = fight(held("second_wind"), "strike", "strike")
    assert "not one to call on" in refused(other, move="guard", talent=True)
    assert "talent: true" in refused(sim, move="guard", talent_target="f1")


# By themselves ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("talent", "condition"), [("ember_thrift", "burning"), ("catching_cold", "chilled")])
def test_d197_a_condition_jumps_from_the_fallen(force: Any, talent: str, condition: str) -> None:
    sim = fight(held(talent), "guard", "guard")
    assert sim.state.fight is not None
    first, second = sim.state.fight.foes
    sim.emit("condition_applied", {"foe": "f1", "name": first.name, "condition": condition, "exchanges": 3})
    first.hits_left, first.intent = 1, "strike"
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1")
    assert first.hits_left == 0 and second.conditions.get(condition, 0) >= 1
    assert f"leaps to {second.name}" in done["result"]["summary"]


def test_d197_a_shade_takes_the_next_blow(force: Any) -> None:
    grave = _skill("death", "bolt")
    sim = fight(held("grave_gleaner", grave), "strike", "strike", "strike", foes=(HOUND, HOUND, HOUND))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 1
    sim.state.fight.foes[2].intent = "heavy"
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill=grave)
    (struck,) = of(done["events"], "shade_struck")
    assert struck["foe"] == "f3" and sim.state.fight.shades == 0
    assert 0 < done["result"]["damage"] < sim.state.max_hp // 4  # Only the plain strike got through.


def test_d197_second_wind_gives_one_move_before_the_blows(force: Any) -> None:
    sim = fight(held("second_wind"), "strike", "strike")
    hurt(sim, 40)
    force(Outcome.FAILURE)
    assert "before the foes strike again" in move(sim, move="guard")["result"]["summary"]
    before = sim.state.hp
    assert before * 2 < sim.state.max_hp
    force(Outcome.SUCCESS)
    first = move(sim, move="attack", target="f1")
    assert first["result"]["second_move"] and sim.state.hp == before
    assert sim.state.fight is not None and not sim.state.fight.free_move
    second = move(sim, move="guard")
    assert "second_move" not in second["result"]
    assert not of(second["events"], "wind_caught")  # Once a fight.
    assert replay(sim.events) == sim.state


def test_d197_second_wind_that_fells_the_last_foe_ends_the_fight(force: Any) -> None:
    sim = fight(held("second_wind"), "heavy", foes=(HOUND,))
    sim.emit("wind_caught", {"name": "Mine"})
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 1
    force(Outcome.SUCCESS)
    assert move(sim, move="attack", target="f1")["result"]["fight_over"]


def test_d197_far_eye_sees_two_moves_and_they_come_true(force: Any) -> None:
    sim = held("far_eye")
    fight(sim)
    force(Outcome.FAILURE)
    for _ in range(3):
        assert sim.state.fight is not None
        shown = {f.id: list(f.intent_queue) for f in sim.state.fight.standing}
        assert all(len(q) == 1 for q in shown.values())
        sim.state.wounds = 0
        move(sim, move="guard")
        assert {f.id: f.intent for f in sim.state.fight.standing} == {k: q[0] for k, q in shown.items()}


def test_d197_loose_magic_rolls_one_of_six_and_one_is_bad(force: Any) -> None:
    assert DATA.talents is not None
    rows = DATA.talents.wild
    assert len(rows) == 6 and sum(r.bad for r in rows) == 1
    bolt = _skill("flame", "bolt")
    seen = set()
    for seed in range(1, 60):
        sim = fight(held("loose_magic", bolt, seed=seed))  # Its own intents, so the replay matches.
        hurt(sim, 30)
        force(Outcome.SUCCESS)
        done = move(sim, move="attack", target="f1", skill=bolt)
        (rolled,) = of(done["events"], "wild_rolled")
        seen.add(rolled["row"])
        assert rolled["text"] in done["result"]["summary"]
        assert replay(sim.events) == sim.state
    assert seen == {r.id for r in rows}
    sim = fight(held("loose_magic", bolt), "strike", "strike")
    force(Outcome.FAILURE)
    assert not of(move(sim, move="attack", target="f1", skill=bolt)["events"], "wild_rolled")
    force(Outcome.SUCCESS)
    assert not of(move(sim, move="attack", target="f1")["events"], "wild_rolled")  # A plain attack.


def test_d197_a_loose_magic_kick_never_downs_the_character(force: Any) -> None:
    bolt = _skill("flame", "bolt")
    kicked = 0
    for seed in range(1, 40):
        sim = fight(held("loose_magic", bolt, seed=seed), "guard", foes=(HOUND,))
        sim.state.wounds = sim.state.max_hp - 1
        force(Outcome.SUCCESS)
        done = move(sim, move="attack", target="f1", skill=bolt)
        kicked += of(done["events"], "wild_rolled")[0]["bad"]
        assert not sim.state.downed
    assert kicked


def test_d197_the_sheet_counts_the_uses_left() -> None:
    sim = held("spare_motion")
    assert "fight_uses" not in one_talent.summary(sim.state, DATA)
    fight(sim, "strike", "strike")
    assert one_talent.summary(sim.state, DATA)["fight_uses"] == 1
