"""The second roll, the move that can't fail and the item that costs no move, for a skill with a rule of its
own (MF7.S3, D-216)."""

from typing import Any

import pytest

from pantheon.engine import own, tools
from pantheon.engine.checks import CheckResult, Outcome, odds_band, second_roll
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import AGAIN, TWICE, Check
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import check_terms
from pantheon.narrator.notices import check_notice
from pantheon.world.schemas import GameData, OwnThing
from tests.engine.test_adapted import with_rule
from tests.engine.test_magic import fight, move, of
from tests.engine.test_own import awake

ATTACK = {"move": "attack", "target": "f1", "stat": "vigor"}


class Gives(Joined):
    """Gives a second roll to attacks, or makes them sure."""

    def __init__(self, kind: str = "", sure: bool = False, hands: bool = False) -> None:
        self.kind, self.is_sure, self.hands = kind, sure, hands
        self.used: list[Check] = []
        self.seen: list[Check] = []

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        return self.kind if check.move == "attack" else ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        self.used.append(check)

    def rolled(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        self.seen.append(check)

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return self.is_sure

    def hands_over(self, sim: Simulation, row: OwnThing) -> str | None:
        done, self.hands = self.hands, False
        return "It is handed over" if done else None


def ready(monkeypatch: pytest.MonkeyPatch, rule: Gives, *rolls: Outcome) -> tuple[Simulation, list[Outcome]]:
    """A fight in which the dice fall as `rolls`, and what is left of them."""
    sim = fight(awake("t_skill", data=with_rule(monkeypatch, rule)), "strike")
    left = list(rolls)
    dice = {Outcome.TRIUMPH: 5, Outcome.SUCCESS: 40, Outcome.SUCCESS_AT_COST: 60, Outcome.FAILURE: 97}

    def fall(rng: Any, request: Any) -> CheckResult:
        got = left.pop(0)
        return CheckResult(got, False, 0, False, 55, dice[got], dice[got] >= 96)

    monkeypatch.setattr(tools, "resolve_check", fall)
    return sim, left


@pytest.mark.parametrize(
    ("kind", "rolls", "counts", "unused"),
    [
        (TWICE, (Outcome.FAILURE, Outcome.SUCCESS), Outcome.SUCCESS, 0),
        (TWICE, (Outcome.SUCCESS, Outcome.FAILURE), Outcome.SUCCESS, 0),
        (TWICE, (Outcome.FAILURE, Outcome.FAILURE), Outcome.FAILURE, 0),
        (AGAIN, (Outcome.FAILURE, Outcome.TRIUMPH), Outcome.TRIUMPH, 0),
        (AGAIN, (Outcome.SUCCESS_AT_COST, Outcome.TRIUMPH), Outcome.SUCCESS_AT_COST, 1),
        (AGAIN, (Outcome.FAILURE, Outcome.FAILURE), Outcome.FAILURE, 0),
        ("", (Outcome.FAILURE, Outcome.TRIUMPH), Outcome.FAILURE, 1),
    ],
)
def test_the_second_roll(
    monkeypatch: pytest.MonkeyPatch, kind: str, rolls: tuple[Outcome, ...], counts: Outcome, unused: int
) -> None:
    rule = Gives(kind)
    sim, left = ready(monkeypatch, rule, *rolls)
    done = move(sim, **ATTACK)
    [check] = of(done["events"], "check_resolved")
    assert (check["outcome"], len(left)) == (counts.value, unused)
    assert check["complication"] == (counts is Outcome.FAILURE)
    second = bool(kind) and not unused
    assert ("second" in check, len(rule.used), len(rule.seen)) == (second, int(second), 1)
    if second:
        assert check["second"] == {"name": "Test Skill", "kind": kind}
        assert "with Test Skill" in check_notice(check)
    else:
        assert "Test Skill" not in check_notice(check)


@pytest.mark.parametrize("kind", [TWICE, AGAIN])
def test_the_odds_shown_count_the_second_roll(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    """As many wins as the odds say, over every pair of rolls."""
    sim, _ = ready(monkeypatch, Gives(kind))
    terms = check_terms(sim.state, sim.rules.data, dict(ATTACK))
    chance = terms.odds.chance
    assert chance is not None and 5 < chance < 90
    won = sum(
        first <= chance or ((kind == TWICE or first > chance + 10) and again <= chance)
        for first in range(1, 101)
        for again in range(1, 101)
    )
    assert terms.odds.shown == won // 100
    assert terms.found[-1] == ("Test Skill", second_roll(chance, kind == TWICE))
    assert odds_band(won // 100) != odds_band(chance) or kind == AGAIN


def test_a_sure_move_never_rolls(monkeypatch: pytest.MonkeyPatch) -> None:
    sim, _ = ready(monkeypatch, Gives(sure=True))
    assert check_terms(sim.state, sim.rules.data, dict(ATTACK)).sure == "Test Skill always works"
    done = move(sim, **ATTACK)
    assert not of(done["events"], "check_resolved") and done["result"]["outcome"] == "success"
    fled = move(sim, move="flee", stat="vigor")
    assert fled["result"]["outcome"] == "triumph" and of(fled["events"], "fight_ended")


def test_an_item_handed_over_leaves_the_move(monkeypatch: pytest.MonkeyPatch) -> None:
    sim, _ = ready(monkeypatch, Gives(hands=True))
    sim.emit("item_changed", {"item": "trail_rations", "quantity": 2, "reason": "test"})
    sim.emit("effect_applied", {"kind": "damage", "amount": 20, "source": "test", "reason": "test"})
    first = move(sim, move="item", item="trail_rations")
    assert first["result"]["second_move"] and not of(first["events"], "exchange_ended")
    assert "It is handed over" in first["result"]["summary"]
    second = move(sim, move="item", item="trail_rations")
    assert of(second["events"], "exchange_ended")


def test_an_old_character_gets_none_of_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """Off the affinity rules nobody has such a skill, and nothing is asked."""
    sim, _ = ready(monkeypatch, Gives(TWICE, sure=True))
    sim.state.ruleset = "classes"
    data, check = sim.rules.data, Check("attack", None, "f1", None)
    assert own.luck(sim.state, data, check, TWICE) is None
    assert own.sure(sim.state, data, "attack", None, "f1") is None
