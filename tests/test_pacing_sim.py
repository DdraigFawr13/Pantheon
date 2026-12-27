"""The pacing estimate's Oath line (D-059, docs/specs/oaths.md "Pacing check")."""

from __future__ import annotations

import importlib.util
import random
import statistics
import sys
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.state import plain_xp, xp_to_next
from pantheon.world.loader import load_data

ROOT = Path(__file__).resolve().parents[1]


def _sim():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("pacing_sim", ROOT / "scripts" / "pacing_sim.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["pacing_sim"] = module  # Its dataclasses look the module up by name.
    spec.loader.exec_module(module)
    return module


def test_d059_pacing_sim_first_oath_comes_before_tier_two() -> None:
    sim = _sim()
    args = sim.parse_args(["--runs", "200"])
    data = load_data(ROOT / "world" / "data")
    rng = random.Random(args.seed)
    runs = [sim.play(data, args, rng) for _ in range(args.runs)]
    first, gate, share = sim.oath_days(runs, args.days_per_turn)
    assert 0 < first < gate
    assert share > 0.5  # Most players earn one in Tier 1 (A1).


def test_d134_pacing_sim_tier_two_takes_one_and_a_half_times_tier_one_with_no_early_rush() -> None:
    sim = _sim()
    args = sim.parse_args(["--runs", "200"])
    data = load_data(ROOT / "world" / "data")
    rng, later = random.Random(args.seed), random.Random(args.seed + 2)
    runs = [sim.play(data, args, rng, later=later) for _ in range(args.runs)]
    ratio = sum(r.turns_to_tier_three for r in runs) / sum(r.turns_to_gate for r in runs)
    before = sum(plain_xp(n) for n in range(1, 11)) / sum(xp_to_next(n) for n in range(1, 11))
    assert 1.3 < ratio / before < 1.7  # D-014: 1.5 times Tier 1 as it was before D-256 slowed it alone.
    late = sum(r.level_turns[-1] - r.level_turns[-4] for r in runs) / 3
    first = sum(r.tier_two_level_turns[0] for r in runs)
    assert first > 0.8 * late  # Level 11 no longer comes about twice as fast as Levels 8 to 10 (D-134).


def _trial_sim(monkeypatch: pytest.MonkeyPatch) -> Any:
    """It imports the other scripts by name."""
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("trial_sim", ROOT / "scripts" / "trial_sim.py")
    assert spec is not None and spec.loader is not None
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    return sim


@pytest.mark.usefixtures("uncounted")
def test_d233_trial_sim_plays_the_fight_way(monkeypatch: pytest.MonkeyPatch) -> None:
    """J9: every fight ends the Trial, in few turns. Its odds are measured by the script, at 400 fights."""
    sim = _trial_sim(monkeypatch)
    ends = sim.fought(True, False, range(1, 25))
    assert len(ends) == 24 and {e for e, _ in ends} <= {"ascend", "setback", "breaking"}
    assert "ascend" in {e for e, _ in ends} and 3 <= statistics.fmean(t for _, t in ends) <= 9


def test_d233_trial_sim_keeps_the_scene_way_in_its_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    """J9: no help passes 50 to 60 in 100, and help on two steps 60 to 70."""
    pacing, sim = _sim(), _trial_sim(monkeypatch)
    rules = load_data(ROOT / "world" / "data").trial
    for two in sim.BEST.values():
        plain = pacing.trial_ends(rules, sim.chances(two, 0, 0, 0))
        helped = pacing.trial_ends(rules, sim.chances(two, rules.help, rules.help, 0))
        assert 0.5 <= plain[0] <= 0.6 <= helped[0] <= 0.7
        assert abs(sum(plain) - 1) < 1e-9


def test_d166_jobs_and_small_rifts_keep_the_pace_and_a_modest_purse() -> None:
    _sim()  # jobs_sim imports pacing_sim by name.
    spec = importlib.util.spec_from_file_location("jobs_sim", ROOT / "scripts" / "jobs_sim.py")
    assert spec is not None and spec.loader is not None
    sim = importlib.util.module_from_spec(spec)
    sys.modules["jobs_sim"] = sim
    spec.loader.exec_module(sim)
    data, pattern = load_data(ROOT / "world" / "data"), sys.modules["pacing_sim"].parse_args([])

    def median(*flags: str) -> tuple[float, float]:
        args, rng = sim.parse_args(list(flags)), random.Random(1)
        runs = [sim.play(data, args, pattern, rng) for _ in range(300)]
        coin = [r.run.coin_cp / 100 / (r.turns / sim.TURNS_A_SESSION) for r in runs]
        return statistics.median(r.turns for r in runs), statistics.median(coin)

    plain, _ = median("--job-every", "0", "--rift-every", "0")
    both, coin = median()
    grind, grind_coin = median("--job-every", "0", "--only-rifts")
    assert abs(both - plain) <= plain * 0.1  # Tier 1 takes as long as it did (D-014).
    assert grind >= plain * 0.9  # Running nothing but small rifts is no shortcut.
    assert coin < 25 and grind_coin < 25  # Silver a session; the Stair's prize in each would give 44.


def test_d236_written_stories_hardly_move_the_end_of_level_ten() -> None:
    """J13: a long story every 100 turns moves it by less than 5 %, and one
    closed on choices alone pays less a turn than fights do."""
    sim, data = _sim(), load_data(ROOT / "world" / "data")
    plain = sim.parse_args(["--no-tier-two"])
    often = sim.parse_args(["--no-tier-two", "--story-every", "100", "--story-pay", "milestone"])
    gates = []
    for args in (plain, often):
        rng = random.Random(args.seed)
        gates.append(statistics.mean(sim.play(data, args, rng).turns_to_gate for _ in range(600)))
    assert 0.95 < gates[1] / gates[0] < 1
    assert data.rewards.xp["major"] / plain.story_turns < sim.fight_rate(data, plain, 500)
