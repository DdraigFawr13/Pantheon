"""The whole balance report on the rarer abilities leaves none of them out (MF4.S5, D-208)."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_d208_the_report_measures_or_explains_every_rare_ability(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    report = importlib.import_module("balance_rare")
    listed = {s.id for s in report.bench.load_rules().data.rare_skills.skills}
    measured = {case.ability for case in report.CASES}
    assert measured | set(report.APART) == listed
    assert not measured & set(report.APART)
