"""The pacing estimate's Oath line (D-059, docs/specs/oaths.md "Pacing check")."""

from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path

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
