"""D-059, D-060: Oath S3, Sworn gifts in play (docs/specs/oaths.md J4, J6 and Build rules "Gifts")."""

import math
import re
from typing import Any

import pytest

from pantheon.engine.checks import final_outcome
from pantheon.engine.combat import _blow_percent, downed_exchange
from pantheon.engine.oaths import reroll, rerollable, rerolls_left, swear
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.fallback import render
from pantheon.narrator.notices import CHECK_MARKER, place_notices
from pantheon.ui.chronicle import tally
from pantheon.ui.cli.app import ledger_lines, sheet
from tests.conftest import WORLD
from tests.engine.test_oaths import _character, _deed, _sworn, _turn, _types

assert WORLD.data is not None
HOUND = {"name": "Ash Hound", "tier": 1, "threat": "standard", "person": True}
SEARCH = {
    "stat": "intellect",
    "difficulty": "hard",
    "challenge_tier": 1,
    "stakes": "the cache",
    "search": True,
}
LONG_SHOT = {"stat": "presence", "difficulty": "heroic", "challenge_tier": 1, "stakes": "the wager"}


def _fight(state: GameState, turn: int = 7, seed: int = 3) -> Simulation:
    sim = _turn(state, turn=turn, seed=seed)
    result = apply_tool(sim, "start_fight", {"foes": [HOUND], "reason": "it comes"})
    assert result.accepted, result.reason
    return sim


def _hurt(state: GameState, amount: int) -> GameState:
    sim = _turn(state, turn=6)
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "hazard:x", "reason": "setup"})
    return sim.state


def _guard(sim: Simulation) -> dict[str, Any]:
    result = apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"})
    assert result.accepted, result.reason
    return next(p for t, p in reversed(sim.events) if t == "exchange_ended")


def test_d059_forged_boon_weapon_and_shield() -> None:
    blade = _turn(_character({"kaul": 18}))
    _deed(blade, "kaul")
    swear(blade, "held_line", "weapon")
    assert blade.state.equipped["weapon"] == "kauls_blade"
    assert "Kaul's Blade" in str(sheet(blade.state, WORLD).renderable)
    fight = _fight(blade.state)
    move = {"move": "attack", "target": "f1", "stat": "vigor"}
    assert apply_tool(fight, "fight_move", move).accepted
    check = next(p for t, p in fight.events if t == "check_resolved")
    assert ["Kaul's Blade", 5] in check["bonuses"]

    shield = _turn(_character({"kaul": 18}))
    _deed(shield, "kaul")
    swear(shield, "held_line", "shield")
    plain, shielded = _fight(_character()), _fight(shield.state)
    for sim in (plain, shielded):
        sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    unarmoured = _blow_percent(plain, plain.state.fight.foes[0])  # type: ignore[union-attr]
    assert unarmoured > 10
    assert _blow_percent(shielded, shielded.state.fight.foes[0]) == unarmoured - 10  # type: ignore[union-attr]


def test_d059_turning_tide_regen() -> None:
    state = _hurt(_sworn(), 15)
    sim = _fight(state)
    ended = _guard(sim)
    wounds = state.wounds + sum(
        p["amount"] for t, p in sim.events if t == "effect_applied" and p["kind"] == "damage"
    )
    heal = min(wounds, math.ceil(state.max_hp * 5 / 100))
    assert ended["oath_regen"] == {"hp": heal, "mana": 0, "stamina": 0}
    assert sim.state.wounds == wounds - heal
    assert replay(sim.events, state) == sim.state
    unsworn = _fight(_hurt(_character(), 15))
    assert "oath_regen" not in _guard(unsworn)
    whole = _fight(_sworn())  # Nothing to heal: nothing carried.
    whole.state.fight.foes[0].intent = "guard"  # type: ignore[union-attr]
    assert "oath_regen" not in _guard(whole) and whole.state.wounds == 0


def test_d059_turning_tide_regen_stops_at_zero_hp() -> None:
    sim = _fight(_sworn())
    sim.emit(
        "effect_applied", {"kind": "damage", "amount": sim.state.max_hp, "source": "exchange", "reason": "x"}
    )
    sim.emit("downed", {"reason": "x"})
    downed_exchange(sim)  # The Downed lie at 0 HP: the tide does not mend them.
    assert "oath_regen" not in next(p for t, p in reversed(sim.events) if t == "exchange_ended")
    assert sim.state.hp == 0


def test_d059_breach_suspends_gifts() -> None:
    """J6: a Breach stops the heal at exchange end; atonement brings it back."""
    sworn = _turn(_hurt(_sworn(), 15), turn=7)
    assert apply_tool(
        sworn,
        "test_burden",
        {"oath_id": "turning_tide", "situation": "stayed a season at a good post", "kept": False},
    ).accepted
    hook = sworn.state.hooks[-1]
    assert "oath_regen" not in _guard(_fight(sworn.state, turn=8))
    atone = _turn(sworn.state, turn=8)
    assert apply_tool(
        atone, "resolve_petition", {"hook_id": hook.id, "granted": True, "reason": "atoned"}
    ).accepted
    assert _guard(_fight(atone.state, turn=9))["oath_regen"]["hp"] > 0


def _failed_check(state: GameState, turn: int) -> tuple[Simulation, str]:
    """A turn whose first check fails on the dice; the seed is the first that gives one."""
    for seed in range(1, 60):
        sim = _turn(state, turn=turn, seed=seed)
        result = apply_tool(sim, "request_check", LONG_SHOT)
        assert result.accepted, result.reason
        if result.data["outcome"] == "failure":
            return sim, result.data["check_id"]
    raise AssertionError("no seed failed")  # pragma: no cover


def test_d059_fair_wager_reroll_once_a_day() -> None:
    state = _sworn("fair_wager", "drovash")
    assert rerolls_left(state, WORLD.data) == 1
    sim, check_id = _failed_check(state, 7)
    assert rerollable(sim) == check_id
    rolled = sim.events[-1][1]
    data = reroll(sim, check_id)
    assert _types(sim)[-2:] == ["check_resolved", "check_rerolled"]
    again = sim.events[-1][1]
    assert again["check_id"] == check_id and again["outcome"] == data["outcome"] == sim.checks[check_id].value
    assert again["chance"] == rolled["chance"]  # The same terms, a new roll on the checks stream.
    assert sim.state.rerolls_on == {sim.state.day: 1} and sim.state.checks_made == 1
    assert final_outcome(sim.events, check_id) == data["outcome"]
    assert replay(sim.events, state) == sim.state
    with pytest.raises(Rejected, match="no reroll is left today"):
        reroll(sim, check_id)

    same_day, second = _failed_check(sim.state, 8)
    assert rerollable(same_day) is None
    with pytest.raises(Rejected, match="no reroll is left today"):
        reroll(same_day, second)

    tomorrow = _turn(sim.state, turn=8)
    tomorrow.emit("time_advanced", {"minutes": 1440, "span": "days", "reason": "a night"})
    next_day, third = _failed_check(tomorrow.state, 9)
    assert rerollable(next_day) == third

    later, fourth = _failed_check(tomorrow.state, 9)
    assert apply_tool(later, "grant_xp", {"kind": "minor", "reason": "tried"}).accepted
    with pytest.raises(Rejected, match="nothing else done since it rolled"):
        reroll(later, fourth)  # Another call has run since the check: the prose's consequences may follow it.

    unsworn, fifth = _failed_check(_character(), 7)
    assert rerollable(unsworn) is None
    with pytest.raises(Rejected, match="no reroll is left today"):
        reroll(unsworn, fifth)


def test_d059_a_reroll_shows_where_the_check_did() -> None:
    sim, check_id = _failed_check(_sworn("fair_wager", "drovash"), 7)
    reroll(sim, check_id)
    final = sim.checks[check_id].value
    text = place_notices(f"She bet.\n{CHECK_MARKER}\nThe dice fell.", sim.events)
    assert re.search(rf"Rerolled: \d+ \+ \d+ = \d+, needed \d+: {final.replace('_', ' ')}", text)  # D-259.
    assert ledger_lines(sim.events)[-1].startswith("Rerolled")
    words = {"triumph": "a triumph", "success": "a success", "success_at_cost": "a success, at a cost"}
    assert f"the wager: {words.get(final, 'a failure')}." in render(sim)  # The fallback reads the reroll.
    events = [{"type": t, "payload": p} for t, p in sim.events]
    assert final.replace("_", " ") in str(tally(events, 1))


def test_d059_kept_light_search_bonus() -> None:
    state = _sworn("kept_light", "ilvane")
    plain = {k: v for k, v in SEARCH.items() if k != "search"}
    assert (
        check_preview(state, WORLD.data, SEARCH).chance == check_preview(state, WORLD.data, plain).chance + 10
    )
    sim = _turn(state, turn=7)
    assert apply_tool(sim, "request_check", SEARCH).accepted
    assert ["Kept Light", 10] in sim.events[-1][1]["bonuses"]
    second = apply_tool(sim, "request_check", SEARCH)
    assert not second.accepted and second.reason == "one search or wilds check a turn"
    assert apply_tool(sim, "request_check", plain).accepted
    assert "bonuses" not in sim.events[-1][1]
    other = _turn(_character(), turn=7)
    assert apply_tool(other, "request_check", SEARCH).accepted
    assert "bonuses" not in other.events[-1][1]  # The flag alone gives nothing.


def test_d059_long_hunt_wilds_bonus() -> None:
    state = _sworn("long_hunt", "hurrow")
    wilds = {**SEARCH, "search": False, "wilds": True}
    sim = _turn(state, turn=7)
    assert apply_tool(sim, "request_check", wilds).accepted
    assert ["Long Hunt", 10] in sim.events[-1][1]["bonuses"]
    assert not apply_tool(sim, "request_check", SEARCH).accepted  # One search or wilds check a turn.
    searching = _turn(state, turn=8)
    assert apply_tool(searching, "request_check", SEARCH).accepted
    assert "bonuses" not in searching.events[-1][1]  # Long Hunt's gift reads wilds only.
