"""Build 8. The synthetic route must stay replayable and keep its forks independent."""

from scripts.tier_playtest import journey, trial_sample


def test_eng01_first_gate_and_recovery() -> None:
    rows, gate = journey()
    assert [r["result"] for r in rows if r["stage"] == "fight"] == ["fled", "settled", "reckoning"]
    assert [r["result"] for r in rows if r["stage"] == "trial"] == ["setback", "ascend"]
    assert gate.state.level == 10 and gate.state.trial_ready
    assert rows[-1]["level"] == 11 and rows[-1]["tier"] == 2
    assert all(r["balance"] >= 0 for r in rows)


def test_eng02_same_gate_both_routes() -> None:
    _, gate = journey()
    before = gate.state.model_copy(deep=True)
    results = trial_sample(gate, 4)
    assert all(sum(row.values()) == 4 for row in results.values())
    assert gate.state == before


def test_eng01_teacher_fee_boundary() -> None:
    from scripts.tier_playtest import teacher

    assert teacher(1399) == {"accepted": False, "balance": 1399}
    assert teacher(1400) == {"accepted": True, "balance": 0}


def test_eng02_field_copy_keeps_the_earned_loadout() -> None:
    from pantheon.engine.timeline import Simulation
    from scripts.tier_playtest import field_sample

    snapshots: dict[int, Simulation] = {}
    journey(snapshots=snapshots)
    assert set(snapshots) == {9, 11} and snapshots[11].state.tier == 2
    before = snapshots[9].state.model_copy(deep=True)
    results = field_sample(snapshots[9], 3)
    assert set(results) == {"8-plain", "8-trained", "9-plain", "9-trained"}
    assert all(0 <= value <= 3 for value in results.values())
    assert before == snapshots[9].state


def test_eng04_recovery_comparisons_leave_the_source_untouched(capsys) -> None:
    from scripts.road_trials import sample
    from scripts.tabletop_audit import opening

    start = opening()
    state = start.state.model_copy(deep=True)
    dice = start.rng.state()
    sample(start, ("attack", "settle", "flee"), seeds=2)
    lines = capsys.readouterr().out.splitlines()
    assert len([line for line in lines if line.startswith("short_rest ")]) == 3
    assert start.state == state and start.rng.state() == dice
