"""The balance script's report (skills rework J7, D-108; docs/specs/skills-rework.md "Balance script")."""

from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.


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
    foe = {"name": "Foe 1", "tier": 1, "threat": "standard", "affinity": None, "person": True}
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
    assert data["runs"] == 2 and data["policy"] == "graded"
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


def test_d111_defense_replaces_a_foe_that_falls() -> None:
    """D-111: Thorns killed the defence fight's foe and ended the measure at 2 exchanges; a fallen foe is now
    replaced, so the measure runs until Downed or the cap."""
    sim = _sim()
    rules = sim.load_rules()
    loadout = next(lo for lo in sim.loadouts_for(rules.data, ["greenwarden"]) if lo.path == "thornguard")
    built = sim.build(rules, loadout, 1)
    got = sim.defense_fight(built, "resolve", "path-first")
    fallen = [p for t, p in built.events if t == "fight_ended" and p["result"] == "victory"]
    assert fallen and got["survived"] > 2  # A foe fell to Thorns, and the measure went on.
    assert built.state.downed or got["survived"] == sim.DEFENSE_CAP


def test_d111_full_kit_casts_a_held_bind() -> None:
    """D-111: path-first never casts a Bind, so a Bind path scored no Control; full kit casts it first."""
    sim = _sim()
    rules = sim.load_rules()
    loadout = next(lo for lo in sim.loadouts_for(rules.data, ["cantor"]) if lo.path == "dirgekeeper")
    built = sim.build(rules, loadout, 1)
    foe = {"name": "Foe 1", "tier": 1, "threat": "standard", "affinity": None, "person": True}
    assert sim.apply_tool(built, "start_fight", {"foes": [foe], "reason": "test"}).accepted
    kit = sim.choose_move(built, "presence", "full-kit")
    assert kit[0] == {"stat": "presence", "move": "cast", "target": "f1", "skill": "x_cantor_lament"}
    assert all(m["move"] != "cast" for m in sim.choose_move(built, "presence", "path-first"))


def test_d111_a_surge_plays_its_second_move_in_the_same_exchange(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """D-111: a Surge's second move belongs to the same exchange, so `exchange` plays it through `again`."""
    sim = _sim()
    rules = sim.load_rules()
    loadout = next(lo for lo in sim.loadouts_for(rules.data, ["sellsword"]) if lo.path == "duelist")
    built = sim.build(rules, loadout, 1)
    foe = {"name": "Foe 1", "tier": 1, "threat": "standard", "affinity": None, "person": True}
    assert sim.apply_tool(built, "start_fight", {"foes": [foe], "reason": "test"}).accepted
    real = sim.apply_tool
    played: list[str] = []

    def surging(s, tool, args):  # type: ignore[no-untyped-def]
        result = real(s, tool, args)
        played.append(args["move"])
        if len(played) == 1 and s.state.fight is not None:
            s.state.fight.extra_move = True  # As a Surge leaves it.
        return result

    monkeypatch.setattr(sim, "apply_tool", surging)
    sim.exchange(built, [{"stat": "vigor", "move": "guard"}], lambda: [{"stat": "vigor", "move": "flee"}])
    assert played == ["guard", "flee"]  # The second move came in the same call.


def test_d112_every_loadout_holds_an_attack_skill_if_its_class_has_one() -> None:
    sim = _sim()
    rules = sim.load_rules()
    forms = {s.id: s.form for s in rules.data.skills}
    healer = next(lo for lo in sim.loadouts_for(rules.data, ["votary"]) if lo.path == "healer")
    assert any(forms[s] in sim.ATTACK_FORMS for s in healer.skills[:2])  # It held two Mends and a Ward.
    for lo in sim.loadouts_for(rules.data):
        assert len(lo.skills) == 4


def test_d112_offense_counts_hits_past_a_foes_last(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    sim = _sim()
    rules = sim.load_rules()
    loadout = next(lo for lo in sim.loadouts_for(rules.data, ["sellsword"]) if lo.path == "duelist")
    built = sim.build(rules, loadout, 1)
    foe = {"name": "Foe 1", "tier": 1, "threat": "standard", "affinity": None, "person": True}
    assert sim.apply_tool(built, "start_fight", {"foes": [foe], "reason": "test"}).accepted
    real = sim.apply_tool

    def blow(s, tool, args):  # type: ignore[no-untyped-def]
        result = real(s, tool, args)
        s.events.append(("foe_hit", {"foe": "f1", "name": "Foe 1", "hits": 1, "overkill": 2}))
        return result

    monkeypatch.setattr(sim, "apply_tool", blow)
    got = sim.exchange(built, [{"stat": "vigor", "move": "guard"}])
    assert got["hits"] == 3  # 1 hit removed and 2 past the foe's last.


def test_d112_graded_policy_flags_no_utility_first_path() -> None:
    sim = _sim()
    result = sim.grade(sim.load_rules(), 1, ["hearthwright"])
    assert result["policy"] == "graded"
    by_path = {r["path"]: r for r in result["loadouts"]}
    assert by_path["brewer"]["in_play"]  # Utility first: judged in play (one class alone leads every role).
    assert not by_path["hearthkeeper"]["in_play"]
    assert not any("brewer" in f for f in result["flags"])


def test_d113_a_fixed_bar_per_role_decides_balance(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Owner, form kit1: a fixed bar per role, not a rank. MF9.S5 set them again, where as many
    builds reach each as reached the old one on the old rules (D-222)."""
    sim = _sim()
    bars = sim.load_bars()
    assert set(bars) == set(sim.ROLES)
    report = json.loads((ROOT / "docs" / "playtests" / "roles-2026-12-25.json").read_text(encoding="utf-8"))
    reach = {"offense": 36, "defense": 32, "control": 30, "sustain": 34}
    for role, count in reach.items():
        passed = [r["scores"][role] for r in report["loadouts"] if r["scores"][role] >= bars[role]]
        assert len(passed) == count and min(passed) < bars[role] + 0.01  # The lowest of them, rounded down.
    result = sim.grade(sim.load_rules(), 1, ["hexer", "marshal"])
    assert result["bars"] == bars and not result["sweep"]
    verdicts = set()
    for row in result["loadouts"]:
        primary = row["proposed"]["primary"]
        verdicts.add(row["balanced"])
        assert row["balanced"] == (row["in_play"] or row["scores"][primary] >= bars[primary])
    assert verdicts == {True, False}
    monkeypatch.setattr(sim, "load_bars", lambda: dict.fromkeys(sim.ROLES, 1e9))  # Out of reach: all fail.
    high = sim.grade(sim.load_rules(), 1, ["hexer", "marshal"])
    assert not any(r["balanced"] for r in high["loadouts"] + high["classes"] if not r["in_play"])


def test_d114_defending_guards_with_the_skill_that_defends_best() -> None:
    """Ironhide holds Old Wounds (an attack bonus) and Shrug It Off (a Slip): it guards with the Slip."""
    sim = _sim()
    rules = sim.load_rules()
    lo = next(lo for lo in sim.loadouts_for(rules.data, ["reaver"]) if lo.path == "ironhide")
    game = sim.build(rules, lo, 1)
    sim._start(game, sim._foes(game, sim.DEFENSE_FOES))
    moves = sim.choose_move(game, "vigor", "path-first", "defend")
    assert moves[0] == {"stat": "vigor", "move": "guard", "skill": "x_reaver_shrug_it_off"}
    assert sim._held(game, sim.GUARD_FORMS, "path-first")[0] == "x_reaver_scar_tissue"  # Name order, before.


def test_d114_a_class_passes_when_one_path_reaches_its_main_role_bar() -> None:
    sim = _sim()
    result = sim.grade(sim.load_rules(), 1, ["wayfinder", "marshal"])
    assert not result["sweep"]
    for c in result["classes"]:
        primary = c["proposed"]["primary"]
        best = max(r["scores"][primary] for r in result["loadouts"] if r["class"] == c["class"])
        assert c["balanced"] == (c["in_play"] or best >= c["bar"])
    one = next(c for c in result["classes"] if c["class"] == "wayfinder")
    assert one["balanced"] and one["scores"][one["proposed"]["primary"]] < one["bar"]  # The mean alone fails.


def test_mf_s6_companion_sim_plays_every_fight_beside_every_style(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """D-170: the check behind the companion's numbers still runs. Its band needs all 8 seeds, by hand."""
    monkeypatch.syspath_prepend(ROOT / "scripts")
    solo = _sim()
    sim = importlib.import_module("companion_sim")
    rules = solo.load_rules()
    rows = sim.run_loadout((rules, solo.loadouts_for(rules.data)[0], 1, sim.WHO))
    assert {(r[0], r[1]) for r in rows} == {(who, name) for who in sim.WHO for name in sim.FIGHTS}
    assert not any(r[5] for r in rows if r[0] == sim.ALONE)
    won, lost = ("3 minions", True, 3, 50.0, False, False), ("3 minions", False, 3, 0.0, True, False)
    found = sim.problems([(sim.ALONE, *won), ("blade", *lost), ("shield", *won), ("mender", *won)])
    assert found == ["blade: -100.0 points from alone, outside 0 to 15"]


def test_d309_companion_sim_gives_each_order_and_counts_kits_past_the_line(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """MF21.S4: an order row really gives its order, one too strong is named, and the line counts a kit."""
    monkeypatch.syspath_prepend(ROOT / "scripts")
    solo = _sim()
    sim = importlib.import_module("companion_sim")
    rules = solo.load_rules()
    given = []
    monkeypatch.setattr(sim.companion, "order", lambda _, act: given.append(act))
    sim.run_loadout((rules, solo.loadouts_for(rules.data)[0], 1, (sim.ALONE, sim.PAIRS[0], sim.ORDERED[0])))
    assert given == ["cover"] * len(sim.FIGHTS)
    won, lost = ("3 minions", True, 3, 50.0, False, False), ("3 minions", False, 3, 0.0, True, False)
    found = sim.problems([(sim.ALONE, *lost), (sim.ORDERED[0], *won)])
    assert found == ["stone_life, cover: +100.0 points from alone, over 15"]
    assert all(0 <= sim.line_wins((rules, 0, who, 1)) <= 1 for who in (sim.ALONE, sim.LINED[-1]))
    assert set(given) == {"cover", "combine"}
