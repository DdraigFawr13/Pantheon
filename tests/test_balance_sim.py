"""The balance script's report (skills rework J7, D-108; docs/specs/skills-rework.md "Balance script")."""

from __future__ import annotations

import importlib.util
import json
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


def test_path_first_policy_uses_the_path_skills(tmp_path: Path) -> None:  # Owner's round 2 (D-108).
    sim = _sim()
    rules = sim.load_rules()
    loadout = next(lo for lo in sim.loadouts_for(rules.data, ["sellsword"]) if lo.path == "duelist")
    built = sim.build(rules, loadout, 1)
    foe = {"name": "Foe 1", "tier": 1, "threat": "standard", "affinity": None}
    assert sim.apply_tool(built, "start_fight", {"foes": [foe], "reason": "test"}).accepted
    path_skills = {s.id for s in rules.data.skills if s.path == "duelist" and s.id in loadout.skills}
    first = [m.get("skill") for m in sim.choose_move(built, "vigor", "path-first") if m.get("skill")]
    plain = [m.get("skill") for m in sim.choose_move(built, "vigor") if m.get("skill")]
    assert first and first[0] in path_skills  # Path first: a path skill leads.
    assert plain and plain[0] not in path_skills  # Id order: the class's own skill leads (round 1).
    sim.main(["--runs", "1", "--date", "2026-01-02", "--classes", "sellsword", "--scenarios", "standard",
              "--policy", "path-first", "--out", str(tmp_path)])  # fmt: skip
    assert "Path first" in (tmp_path / "balance-2026-01-02-path-first.md").read_text(encoding="utf-8")


def test_role_grading_columns(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    """D-110: `--grade` writes the five role scores, percentiles and proposed roles as Markdown and JSON."""
    sim = _sim()
    sim.main(["--grade", "--runs", "2", "--date", "2026-01-02", "--classes", "hexer", "--out", str(tmp_path)])
    text = (tmp_path / "roles-2026-01-02.md").read_text(encoding="utf-8")
    assert capsys.readouterr().out == text
    data = json.loads((tmp_path / "roles-2026-01-02.json").read_text(encoding="utf-8"))
    assert data["runs"] == 2 and data["policy"] == "path-first"
    assert [r["path"] for r in data["loadouts"]] == ["malefic", "pactkeeper", "threadbinder"]
    for row in data["loadouts"]:
        assert set(row["scores"]) == set(row["percentiles"]) == set(sim.ROLES)
        assert row["proposed"]["primary"] in sim.ROLES and row["proposed"]["secondary"] in sim.ROLES
        assert (
            row["proposed"]["primary"] != row["proposed"]["secondary"] and row["measured_best"] in sim.ROLES
        )
        assert isinstance(row["balanced"], bool) and 0 <= row["win_rate"] <= 1
    by_path = {r["path"]: r["scores"] for r in data["loadouts"]}
    assert all(s["offense"] > 0 and 1 <= s["defense"] <= sim.DEFENSE_CAP for s in by_path.values())
    assert (
        by_path["threadbinder"]["control"] > 0
    )  # Its Bind holds the foe: blows stopped, counted from events.
    assert [c["class"] for c in data["classes"]] == ["hexer"] and "win_floor_ok" in data["classes"][0]
    assert "## Flags" in text and "Proposed" in text
    again = sim.grade(sim.load_rules(), 2, ["hexer"], "path-first")
    assert again == sim.grade(sim.load_rules(), 2, ["hexer"], "path-first")  # Seeded: same scores twice.


def test_role_proposals_cover_every_class_and_path() -> None:
    sim = _sim()
    rules = sim.load_rules()
    proposals = sim.load_proposals()
    for lo in sim.loadouts_for(rules.data):
        primary, secondary = proposals[lo.class_id][lo.path]
        assert primary in sim.ROLES and secondary in sim.ROLES and primary != secondary
        assert proposals[lo.class_id]["class"][0] in sim.ROLES


def test_percentile_ranks_ties_at_mid_rank() -> None:
    sim = _sim()
    assert sim.percentile(3, [1, 2, 3, 4]) == 62.5 and sim.percentile(0, [0, 0, 0, 0]) == 50.0
    assert sim.percentile(9, [1, 2, 9]) > 66.7 > sim.percentile(2, [1, 2, 9])
