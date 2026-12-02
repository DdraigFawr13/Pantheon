"""The balance script's report (skills rework J7, D-108; docs/specs/skills-rework.md "Balance script")."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _sim():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("balance_sim", ROOT / "scripts" / "balance_sim.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["balance_sim"] = module  # Its dataclasses look the module up by name.
    spec.loader.exec_module(module)
    return module


def test_j7_report_rows(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    sim = _sim()
    args = ["--runs", "2", "--date", "2026-01-02", "--classes", "hexer", "--scenarios", "standard"]
    sim.main([*args, "--out", str(tmp_path)])
    written = (tmp_path / "balance-2026-01-02.md").read_text(encoding="utf-8")
    assert capsys.readouterr().out == written  # The same text is printed and written.
    assert "**Policy.**" in written and "2 runs per row" in written
    rows = [line.split("|")[1:-1] for line in written.splitlines() if line.startswith("| hexer")]
    assert [(r[0].strip(), r[1].strip()) for r in rows] == [
        ("hexer", "malefic"),
        ("hexer", "pactkeeper"),
        ("hexer", "threadbinder"),
    ]  # One row per path of the class, in classes.yaml order.
    for row in rows:
        win, exchanges, hp, mana, stamina = (float(c) for c in row[2:])
        assert win in (0, 50, 100) and exchanges >= 1 and hp >= 0 and mana >= 0 and stamina >= 0
    again = sim.simulate(sim.load_rules(), 2, ["hexer"], ["standard"])
    assert again == sim.simulate(sim.load_rules(), 2, ["hexer"], ["standard"])  # Seeded: same rows twice.
