"""The fights behind the peoples' traits (D-309 MF21.S6b): why none of them counts in a fight."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by its results, not by the lines it runs.


@pytest.fixture
def peoples(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in [n for n in sys.modules if n.split(".")[0] in ("balance_sim", "balance_kits", "lab")]:
        monkeypatch.delitem(sys.modules, name)  # Another test may have loaded one by its path.
    found = importlib.import_module("balance_peoples")
    monkeypatch.setitem(sys.modules, "balance_peoples", found)
    return found


def test_the_script_adds_each_trait_only_where_it_says(peoples: Any) -> None:
    rules = peoples.load_rules()
    kit = next(k for k in peoples.kits.KITS if k.name == peoples.STRONGEST[0])
    for trait, foes, move, helped in (
        ("Rift-sense", peoples.kits.PAIR, "attack", True),
        ("Kiln-hands", peoples.FLAME, "guard", True),
        ("Kiln-hands", peoples.FLAME, "attack", False),
        ("Kiln-hands", peoples.kits.PAIR, "guard", False),
    ):
        sim = peoples.kits.build(rules, kit, 1, 1)
        peoples.play.bench._start(sim, peoples.play.bench._foes(sim, (), foes))
        asked = {"move": move, "stat": "vigor", "target": "f1"}
        plain = peoples.tools.check_terms(sim.state, rules.data, asked).request.bonus
        with peoples.counting(trait):
            assert (
                peoples.tools.check_terms(sim.state, rules.data, asked).request.bonus == plain + 10 * helped
            )
        assert peoples.tools.check_terms(sim.state, rules.data, asked).request.bonus == plain


def test_the_extra_pick_is_one_skill_more_and_it_plays(peoples: Any) -> None:
    rules = peoples.load_rules()
    for seed in range(1, 4):
        few, many = (set(peoples.human(rules, seed, extra)[0].state.skills) for extra in (False, True))
        assert few < many and len(many) == len(few) + 1
        assert len(peoples.human_wins(rules, True, [seed])) == 1
