"""Opening decisions for an early affinity duel, with the same dice and damage as other fights."""

from collections import Counter
from typing import Any

import pytest

from pantheon.engine import combat, turns_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from tests.engine.test_affinity_rite import DATA, RULES, made

FOE = ("Outrider", 1, "standard")
# One seed per face of the opening intent die. No change to which die is drawn or what comes after.
SEEDS = {RngStreams.from_seed(n).roll("combat", 9): n for n in range(100)}


def new() -> GameState:
    return made(
        37,
        people="riftborn",
        innate_affinity="conjuring",
        second_affinity="arcane",
        rite="twin",
        fate="fated",
    ).state


def start(state: GameState, face: int, *foes: tuple[str, int, str], **kwargs: Any) -> Simulation:
    sim = Simulation(state, RngStreams.from_seed(SEEDS[face]), RULES, 2)
    combat.start_fight(sim, foes or [FOE], **kwargs)
    return sim


def test_eng12_openers_vary_and_the_shown_guard_leads_to_a_heavy_blow() -> None:
    state = new()
    seen: Counter[str] = Counter()
    for face in SEEDS:
        sim = start(state, face)
        assert sim.state.fight is not None
        foe = sim.state.fight.foes[0]
        seen[foe.intent] += 1
        assert foe.hp == 70
        assert replay(sim.events, state) == sim.state
        expected = RngStreams.from_seed(SEEDS[face])
        expected.roll("combat", 9)
        assert sim.rng.roll("combat", 100) == expected.roll("combat", 100)
        if foe.intent == "guard":
            result = apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
            assert result.accepted and sim.state.fight.foes[0].intent == "heavy"
    assert seen == {"guard": 6, "strike": 1, "heavy": 2}


@pytest.mark.parametrize(
    "options", [{"ambush": True}, {"tracked": True}, {"was": ["elite"]}, {"prepared": True}, {"trial": 100}]
)
def test_eng12_a_setup_or_trial_keeps_its_opening(options: dict[str, Any]) -> None:
    sim = start(new(), 1, **options)
    assert sim.state.fight and sim.state.fight.foes[0].intent == "strike"


def test_eng12_only_an_early_even_duel_changes() -> None:
    state = new()
    for foes in [(FOE, FOE), (("Rat", 1, "minion"),), (("Guard", 1, "elite"),), (("Boar", 0, "standard"),)]:
        sim = start(state, 1, *foes)
        assert sim.state.fight and sim.state.fight.foes[0].intent == "strike"
    state.level = 4
    later = start(state, 1)
    assert later.state.fight and later.state.fight.foes[0].intent == "strike"


def test_nar05_prompt_has_early_advice_only_before_the_fight() -> None:
    state = new()
    for level in (1, 2, 3):
        state.level = level
        assert "minion" in turns_up.lines(state, DATA)[0]
    assert not turns_up.lines(start(state, 1).state, DATA)
