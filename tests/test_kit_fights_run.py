"""The simulated kit fights have a run of their own, and no test falls between the two (MF16.S16, D-251)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

import tests.test_balance_kits as kit_tests

ROOT = Path(__file__).resolve().parents[1]
MARK = "kit_fights"
# Only these left the every-push run. Another one needs the owner's yes, as these had (D-251).
MOVED = {
    "test_frost_kits_hold",
    "test_water_and_spirit_kits_hold",
    "test_one_kit_for_each_affinity",
    "test_a_kit_that_needs_a_fallen_foe_is_held_in_a_crowd",
    "test_a_paths_kit_wins_enough",
}
BEGUN_THERE = {  # Never in it: the fights of MF16.S17's line, and those in worked gear (MF21.S3).
    "test_what_was_turned_down_stays_under_the_line",
    "test_worked_gear_leads_plain_gear_by_little",
}


def _workflow(name: str) -> Any:
    # BaseLoader keeps `on` a word; PyYAML's other loaders read it as "yes".
    return yaml.load((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"), yaml.BaseLoader)


def _commands(job: Any) -> list[str]:
    return [step["run"] for step in job["steps"] if "pytest" in step.get("run", "")]


def test_only_the_kit_fights_left_the_every_push_run() -> None:
    marked = {
        name
        for name, found in vars(kit_tests).items()
        if any(m.name == MARK for m in getattr(found, "pytestmark", []) if name.startswith("test_"))
    }
    assert marked == MOVED | BEGUN_THERE
    naming = {
        file.name
        for file in (ROOT / "tests").rglob("*.py")
        if f"mark.{MARK}\n" in file.read_text(encoding="utf-8")
    }
    assert naming == {"test_balance_kits.py"}


def test_the_two_runs_together_hold_every_test() -> None:
    options = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.findall(r"-m '([^']*)'", options) == [f"not {MARK}"]
    ci = _workflow("ci.yml")["jobs"]
    (command,) = _commands(ci["tests"])  # All but the marked ones, in two halves (MF16.S20).
    assert command == "uv run pytest -n auto --cov --cov-report= ${{ matrix.paths }}"
    first, second = (half["paths"].split() for half in ci["tests"]["strategy"]["matrix"]["include"])
    assert first == [f"--ignore={path}" for path in second]  # What one half leaves out, the other runs.
    assert all(path.startswith("tests/") and (ROOT / path).exists() for path in second)
    assert [c.split("#")[0].strip() for c in _commands(ci["windows"])] == ['uv run pytest -n auto -m ""']
    fights = _workflow("kit-fights.yml")["jobs"]["kit-fights"]
    assert _commands(fights) == [f"uv run pytest -n auto -m {MARK}"]
    assert "continue-on-error" not in json.dumps(fights)  # A failure turns the run red.


def test_the_gate_of_ci_needs_every_other_job() -> None:
    ci = _workflow("ci.yml")["jobs"]
    gate = ci["check"]
    assert set(gate["needs"]) == set(ci) - {"check", "windows"}
    assert gate["if"].startswith("always()")  # A skipped gate could be read as a pass.
    assert gate["steps"][0]["run"] == 'test "$LINT $TESTS" = "success success"'
    assert gate["steps"][0]["env"] == {
        name.upper(): f"${{{{ needs.{name}.result }}}}" for name in gate["needs"]
    }
    assert "uv run coverage report --fail-under=90" in [step.get("run") for step in gate["steps"]]
    assert "continue-on-error" not in json.dumps(ci)


def test_the_kit_fights_start_when_a_file_they_load_changes() -> None:
    starts = _workflow("kit-fights.yml")["on"]
    listed = starts["pull_request"]["paths"]
    assert starts["push"] == {"branches": ["main"], "paths": listed} and "workflow_dispatch" in starts

    def covered(path: str) -> bool:
        return any(path == p or (p.endswith("/**") and path.startswith(p[:-2])) for p in listed)

    for one in listed:
        assert (ROOT / one.removesuffix("/**")).exists(), one
    ask = (
        "import json, sys, balance_kits\n"
        "print(json.dumps([getattr(m, '__file__', None) for m in sys.modules.values()]))"
    )
    done = subprocess.run(
        [sys.executable, "-c", ask], cwd=ROOT / "scripts", capture_output=True, text=True, check=True
    )
    loaded = [Path(f).resolve() for f in json.loads(done.stdout) if f]
    ours = {
        f.relative_to(ROOT).as_posix()
        for f in loaded
        if f.is_relative_to(ROOT) and "site-packages" not in f.parts
    }
    assert "scripts/balance_kits.py" in ours and "src/pantheon/engine/combat.py" in ours
    assert sorted(f for f in ours if not covered(f)) == []


def test_d262_a_change_of_the_table_page_alone_starts_ci() -> None:
    """The page lives in docs/ but is code: a change of it alone once ran no test at all."""
    starts = _workflow("ci.yml")["on"]
    listed = starts["pull_request"]["paths"]
    assert starts["push"] == {"branches": ["main"], "paths": listed}

    def starts_it(path: str) -> bool:
        """GitHub reads the patterns in order, and the last one that fits decides."""
        found = False
        for pattern in listed:
            wanted = pattern.removeprefix("!")
            if wanted in ("**", path) or (wanted.endswith("/**") and path.startswith(wanted[:-2])):
                found = not pattern.startswith("!")
        return found

    page = "docs/play/pantheon-table.html"
    assert (ROOT / page).exists() and starts_it(page)
    assert starts_it("src/pantheon/config.py") and starts_it("world/gods.md") and starts_it("tests/a.py")
    assert not starts_it("docs/HANDOFF.md") and not starts_it("README.md")
