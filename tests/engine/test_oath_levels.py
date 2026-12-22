"""D-059, D-060: Oath S4, Favoured and Chosen (docs/specs/oaths.md J3, J4 and Build rules "Levels (S4)")."""

from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent, foresee
from pantheon.engine.oaths import boon_growth, gifts_of, rerolls_left, swear
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import ledger_lines, oath_list, sheet
from tests.conftest import WORLD
from tests.engine.test_oaths import _character, _deed, _turn, _types

assert WORLD.data is not None
GODS = {"held_line": "kaul", "turning_tide": "ysmere", "last_rest": "maru_ghen", "kept_light": "ilvane"}
GODS |= {"fair_wager": "drovash", "long_hunt": "hurrow"}
HOUND = {"name": "Ash Hound", "tier": 1, "threat": "standard", "person": True}


def _sworn(oath: str, choice: str | None = None) -> GameState:
    god = GODS[oath]
    sim = _turn(_character({god: 18}))
    _deed(sim, god)
    swear(sim, oath, choice)
    return sim.state


def _at(oath: str, level: str, choice: str | None = None) -> GameState:
    """A main Oath raised straight to a level, as the fold records it (for the gift tests)."""
    sim = _turn(_sworn(oath, choice), turn=6)
    for step in ("favoured", "chosen")[: ("sworn", "favoured", "chosen").index(level)]:
        sim.emit("oath_level_raised", {"oath": oath, "oath_level": step})
    return sim.state


def _ready(
    oath: str = "kept_light", standing: int = 60, days: int = 14, level: int = 1, choice: str | None = None
) -> GameState:
    """Sworn on day 10, then Standing set and days passed, ready to ask favour."""
    sim = _turn(_sworn(oath, choice), turn=6)
    god = GODS[oath]
    sim.emit("standing_changed", {"entity": god, "delta": 0, "value": standing, "reason": "setup"})
    sim.emit("time_advanced", {"minutes": days * 1440, "span": "days", "reason": "setup"})
    sim.state.level = level
    return sim.state


def _ask(sim: Simulation, request: str, god: str = "ilvane", ask: str = "keep the beacon lit") -> Any:
    return apply_tool(
        sim,
        "send_petition",
        {
            "god": god,
            "ask": f"{request}: {ask}",
            "due_condition": "within the month",
            "oath_request": request,
        },
    )


def _favoured(oath: str = "kept_light", choice: str | None = None) -> GameState:
    return _favour_turn(oath, choice).state


def _favour_turn(oath: str = "kept_light", choice: str | None = None) -> Simulation:
    sim = _turn(_ready(oath, choice=choice), turn=7)
    _deed(sim, GODS[oath])
    hook = _ask(sim, "favour", GODS[oath]).data["hook_id"]
    grant = _turn(sim.state, turn=8)
    assert apply_tool(
        grant, "resolve_petition", {"hook_id": hook, "granted": True, "reason": "kept"}
    ).accepted
    return grant


def test_d059_favour_petition_raises_to_favoured() -> None:
    sim = _turn(_ready(), turn=7)
    _deed(sim, "ilvane")
    sent = _ask(sim, "favour")
    assert sent.accepted, sent.reason
    hook = sim.state.hooks[-1]
    assert hook.oath_request == "favour" and hook.petition_god == "ilvane"
    assert hook.deadline_day == sim.state.day + 30
    early = apply_tool(sim, "resolve_petition", {"hook_id": hook.id, "granted": True, "reason": "now"})
    assert not early.accepted and "turn it arrives" in early.reason
    grant = _turn(sim.state, turn=8)
    standing = grant.state.standing["ilvane"]
    result = apply_tool(grant, "resolve_petition", {"hook_id": hook.id, "granted": True, "reason": "kept"})
    assert result.accepted, result.reason
    assert _types(grant) == ["petition_resolved", "oath_level_raised", "gift_gained", "gift_gained"]
    assert grant.events[1][1] == {"oath": "kept_light", "oath_level": "favoured", "god": "ilvane"}
    assert [p["gift"] for t, p in grant.events if t == "gift_gained"] == ["kept_light_line", "omens"]
    assert grant.state.oath_levels["kept_light"] == "favoured"
    assert grant.state.standing["ilvane"] == standing  # An Oath hook moves no Standing.
    assert "omens" in [g.id for _, g in gifts_of(grant.state, WORLD.data)]
    assert replay(grant.events, sim.state).oath_levels == grant.state.oath_levels


def test_d059_favour_and_trial_rejections() -> None:
    def favour(state: GameState, deed: bool = True) -> str:
        sim = _turn(state, turn=7)
        if deed:
            _deed(sim, "ilvane")
        result = _ask(sim, "favour")
        return "" if result.accepted else result.reason

    assert "Standing 60" in favour(_ready(standing=50))
    assert "14 days sworn" in favour(_ready(days=10))
    assert "witnessed notable or grave deed" in favour(_ready(), deed=False)
    second = _turn(_ready(), turn=7)  # A second god's Oath never rises.
    second.emit("standing_changed", {"entity": "kaul", "delta": 0, "value": 60, "reason": "setup"})
    second.emit("oath_sworn", {"oath": "held_line", "god": "kaul", "oath_level": "sworn", "main": False})
    _deed(second, "kaul")
    assert "only the main Oath rises" in _ask(second, "favour", "kaul").reason
    breached = _turn(_ready(), turn=7)
    breached.emit("oath_breached", {"oath": "kept_light", "god": "ilvane", "by": "test"})
    _deed(breached, "ilvane")
    assert "breached" in _ask(breached, "favour").reason
    sworn = _turn(_ready(standing=85, level=11), turn=7)
    assert "a trial petition raises a main Oath to chosen" in _ask(sworn, "trial").reason
    twice = _turn(_ready(), turn=7)
    _deed(twice, "ilvane")
    assert _ask(twice, "favour").accepted
    assert "already open" in _ask(twice, "favour").reason

    favoured = _favoured()
    for standing, level, reason in ((75, 11, "Standing 80"), (85, 10, "Tier 2")):
        sim = _turn(favoured, turn=9)
        sim.emit("standing_changed", {"entity": "ilvane", "delta": 0, "value": standing, "reason": "setup"})
        sim.state.level = level
        assert reason in _ask(sim, "trial").reason
    chosen = _at("kept_light", "chosen")
    assert "already Chosen" in _ask(_turn(chosen, turn=9), "trial").reason


def _trial_state() -> GameState:
    sim = _turn(_favoured(), turn=9)
    sim.emit("standing_changed", {"entity": "ilvane", "delta": 0, "value": 82, "reason": "setup"})
    sim.state.level = 11
    return sim.state


TRIAL = {"stat": "vigor", "difficulty": "hard", "challenge_tier": 3, "stakes": "Ilvane's Trial"}


def _trial_turn(state: GameState, hook: int, seed: int) -> tuple[Simulation, Any]:
    sim = _turn(state, turn=11, seed=seed)
    return sim, apply_tool(sim, "request_check", {**TRIAL, "trial_hook": hook})


def test_d059_trial_raises_to_chosen() -> None:
    asked = _turn(_trial_state(), turn=10)
    sent = _ask(asked, "trial")
    assert sent.accepted, sent.reason
    hook = sent.data["hook_id"]
    assert asked.state.hooks[-1].oath_request == "trial"
    same = apply_tool(asked, "request_check", {**TRIAL, "trial_hook": hook})
    assert not same.accepted and "turn after it arrives" in same.reason
    for wrong, reason in (
        ({"difficulty": "routine"}, "hard at challenge_tier 3"),
        ({"stat": "presence"}, "vigor"),
    ):
        bad = apply_tool(_turn(asked.state, turn=11), "request_check", {**TRIAL, **wrong, "trial_hook": hook})
        assert not bad.accepted and reason in bad.reason
    no_check = _turn(asked.state, turn=11)
    refused = apply_tool(no_check, "resolve_petition", {"hook_id": hook, "granted": True, "reason": "passed"})
    assert not refused.accepted and "linked check passed" in refused.reason

    outcomes: dict[str, tuple[Simulation, Any]] = {}
    for seed in range(60):
        sim, check = _trial_turn(asked.state, hook, seed)
        assert check.accepted, check.reason
        outcomes.setdefault(check.data["outcome"], (sim, check))
    passed, check = outcomes.get("success") or outcomes["triumph"]
    result = apply_tool(passed, "resolve_petition", {"hook_id": hook, "granted": True, "reason": "stood"})
    assert result.accepted, result.reason
    raised = next(p for t, p in passed.events if t == "oath_level_raised")
    assert raised == {"oath": "kept_light", "oath_level": "chosen", "god": "ilvane"}
    assert [p["gift"] for t, p in passed.events if t == "gift_gained"] == [
        "true_sight",
        "far_omens",
        "kept_light_class",
    ]

    failed, _ = outcomes["failure"]
    denied = apply_tool(failed, "resolve_petition", {"hook_id": hook, "granted": True, "reason": "fell"})
    assert not denied.accepted
    closed = apply_tool(failed, "resolve_petition", {"hook_id": hook, "granted": False, "reason": "fell"})
    assert closed.accepted, closed.reason
    day = failed.state.day
    assert failed.state.trial_after == day + 30 and failed.state.standing["ilvane"] == 82  # No Standing lost.
    assert failed.state.oath_levels["kept_light"] == "favoured"
    soon = _turn(failed.state, turn=12)
    assert f"from day {day + 30}" in _ask(soon, "trial").reason
    later = _turn(failed.state, turn=12)
    later.emit("time_advanced", {"minutes": 30 * 1440, "span": "days", "reason": "setup"})
    assert _ask(later, "trial", ask="stand the second watch").accepted


def test_d059_a_lapsed_trial_waits_thirty_days() -> None:
    from pantheon.engine.calendar import pass_time

    asked = _turn(_trial_state(), turn=10)
    assert _ask(asked, "trial").accepted
    lapse = _turn(asked.state, turn=11)
    pass_time(lapse, 31 * 1440, "days", "waited")  # A Burden test may arrive too (Oath S5).
    assert next(h for h in lapse.state.hooks if h.oath_request == "trial").resolved
    assert lapse.state.trial_after == lapse.state.day + 30


def test_d059_forged_boon_grows() -> None:
    assert boon_growth(_at("held_line", "sworn", "weapon"), WORLD.data, "kauls_blade") == 0
    for level, bonus in (("favoured", 10), ("chosen", 15)):
        state = _at("held_line", level, "weapon")
        fight = _turn(state, turn=9)
        assert apply_tool(fight, "start_fight", {"foes": [HOUND], "reason": "it comes"}).accepted
        assert apply_tool(fight, "fight_move", {"move": "attack", "target": "f1", "stat": "vigor"}).accepted
        check = next(p for t, p in fight.events if t == "check_resolved")
        assert ["Kaul's Blade", bonus] in check["bonuses"]
    blows = []
    for level in ("sworn", "chosen"):
        fight = _turn(_at("held_line", level, "shield"), turn=9)
        assert apply_tool(fight, "start_fight", {"foes": [HOUND], "reason": "it comes"}).accepted
        fight.state.fight.foes[0].intent = "heavy"  # type: ignore[union-attr]
        blows.append(_blow_percent(fight, fight.state.fight.foes[0]))  # type: ignore[union-attr]
    assert blows[0] - blows[1] == 10  # Blows 20 points softer at Chosen against 10 at Sworn.
    breached = _turn(_at("held_line", "chosen", "weapon"), turn=9)
    breached.emit("oath_breached", {"oath": "held_line", "god": "kaul", "by": "test"})
    assert boon_growth(breached.state, WORLD.data, "kauls_blade") == 0


def _hurt_fight(state: GameState, seed: int, foes: list[dict[str, Any]], **extra: Any) -> Simulation:
    sim = _turn(state, turn=9, seed=seed)
    sim.emit("effect_applied", {"kind": "damage", "amount": 30, "source": "hazard:x", "reason": "setup"})
    sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 20, "cooldown": 0})
    sim.emit("skill_spent", {"skill": "y", "pool": "stamina", "cost": 20, "cooldown": 0})
    assert apply_tool(sim, "start_fight", {"foes": foes, "reason": "it comes", **extra}).accepted
    for foe in sim.state.fight.foes:  # type: ignore[union-attr]
        foe.intent = "strike"
    return sim


def _drop_one(state: GameState) -> tuple[Simulation, dict[str, Any]]:
    """Attack a minion until a seed brings it down in one exchange; return that exchange's end."""
    for seed in range(80):
        sim = _hurt_fight(state, seed, [{"name": "Rat", "tier": 1, "threat": "minion", "person": True}])
        assert apply_tool(sim, "fight_move", {"move": "attack", "target": "f1", "stat": "vigor"}).accepted
        if sim.state.fight is None and any(t == "foe_hit" for t, _ in sim.events):
            return sim, next(p for t, p in sim.events if t == "exchange_ended")
    raise AssertionError("no seed dropped the minion")


def test_d059_quiet_harvest() -> None:
    state = _at("last_rest", "favoured")
    _, ended = _drop_one(state)
    assert ended["oath_regen"] == {"hp": -(-state.max_hp * 5 // 100), "mana": 0, "stamina": 0}
    chosen = _at("last_rest", "chosen")
    _, ended = _drop_one(chosen)
    pools = {"mana": -(-chosen.max_mana * 5 // 100), "stamina": -(-chosen.max_stamina * 5 // 100)}
    assert ended["oath_regen"] == {"hp": -(-chosen.max_hp * 5 // 100), **pools}  # Not doubled by two levels.
    sworn = _drop_one(_at("last_rest", "sworn"))[1]
    assert "oath_regen" not in sworn


def test_d059_omens_foresee() -> None:
    state = _at("kept_light", "favoured")
    sim = _turn(state, turn=9)
    assert apply_tool(sim, "start_fight", {"foes": [HOUND, HOUND], "reason": "they come"}).accepted
    with pytest.raises(Rejected, match="foe must be one of"):
        foresee(sim, "f9")
    seen = foresee(sim, "f1")
    assert len(seen["intents"]) == 2 and sim.events[-1][0] == "intents_foreseen"
    assert sim.state.fight.foes[0].intent_queue == seen["intents"]  # type: ignore[union-attr]
    with pytest.raises(Rejected, match="spent for this fight"):
        foresee(sim, "f2")
    assert apply_tool(sim, "fight_move", {"move": "guard", "stat": "vigor"}).accepted
    ended = next(p for t, p in sim.events if t == "exchange_ended")
    assert ended["intents"]["f1"] == seen["intents"][0] and ended["foreseen_used"] == ["f1"]
    if sim.state.fight is not None:
        assert sim.state.fight.foes[0].intent_queue == seen["intents"][1:]
    chosen = _turn(_at("kept_light", "chosen"), turn=9)
    assert apply_tool(chosen, "start_fight", {"foes": [HOUND], "reason": "it comes"}).accepted
    assert len(foresee(chosen, "f1")["intents"]) == 3
    with pytest.raises(Rejected, match="no Oath gift"):
        foresee(_turn(_at("kept_light", "sworn"), turn=9), "f1")


def test_d059_fair_wager_two_rerolls() -> None:
    assert rerolls_left(_at("fair_wager", "sworn"), WORLD.data) == 1
    assert rerolls_left(_at("fair_wager", "favoured"), WORLD.data) == 1
    assert rerolls_left(_at("fair_wager", "chosen"), WORLD.data) == 2  # Twice a day, not three times.


def test_d059_long_hunt_first_strike() -> None:
    state = _at("long_hunt", "favoured")
    for seed in range(80):
        sim = _turn(state, turn=9, seed=seed)
        assert apply_tool(
            sim, "start_fight", {"foes": [HOUND], "reason": "tracked", "tracked": True}
        ).accepted
        sim.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
        assert apply_tool(sim, "fight_move", {"move": "attack", "target": "f1", "stat": "vigor"}).accepted
        check = next(p for t, p in sim.events if t == "check_resolved")
        if check["outcome"] == Outcome.SUCCESS.value:
            break
    hit = next(p for t, p in sim.events if t == "foe_hit")
    assert hit["hits"] == 2  # One clean hit, doubled.
    assert next(p for t, p in sim.events if t == "exchange_ended")["struck"] is True
    again = apply_tool(
        _turn(sim.state, turn=10), "start_fight", {"foes": [HOUND], "reason": "x", "tracked": True}
    )
    assert not again.accepted and "one tracked fight a day" in again.reason
    plain = _turn(state, turn=9, seed=seed)
    assert apply_tool(plain, "start_fight", {"foes": [HOUND], "reason": "untracked"}).accepted
    plain.state.fight.foes[0].intent = "strike"  # type: ignore[union-attr]
    assert apply_tool(plain, "fight_move", {"move": "attack", "target": "f1", "stat": "vigor"}).accepted
    assert next(p for t, p in plain.events if t == "foe_hit")["hits"] == 1


def test_d059_s4_ledger_journal_and_sheet() -> None:
    grant = _favour_turn("held_line", "weapon")
    assert ledger_lines(grant.events, WORLD.data) == [
        "Petition granted (kept)",
        "[bold]Favoured:[/bold] Kaul raises your Held Line",
        "Gift: A skill line of Kaul's",
        "Gift: Kaul's Blade grows: +10 on attacks",
    ]
    held = oath_list(grant.state, WORLD)[0]
    assert held["level"] == "Favoured"
    assert held["gifts"] == [
        "Kaul's Blade: +10 on attacks, bound to your Oath, never sold or dropped",
        "A skill line of Kaul's",
    ]
    assert "Kaul's Blade: +10 on attacks" in str(sheet(grant.state, WORLD).renderable)
    chosen = _at("held_line", "chosen", "shield")
    assert oath_list(chosen, WORLD)[0]["gifts"][0].startswith("Kaul's Shield: blows 20 points softer")
    texts = [g for o in state_view(chosen, WORLD.data)["oaths"] for g in o["gifts"]]
    for gift in ("The Ironmarch treats you as an officer", "An evolved class of Kaul's opens"):
        assert gift in texts and gift in oath_list(chosen, WORLD)[0]["gifts"]

    fight = _turn(_at("kept_light", "favoured"), turn=9)
    assert apply_tool(fight, "start_fight", {"foes": [HOUND], "reason": "it comes"}).accepted
    seen = foresee(fight, "f1")["intents"]
    labels = {i.id: i.label for i in WORLD.data.combat.intents}
    assert ledger_lines(fight.events[-1:], WORLD.data) == [
        f"Omens: Ash Hound will: {', '.join(labels[i] for i in seen)}"
    ]

    _, ended = _drop_one(_at("last_rest", "chosen"))
    line = ledger_lines([("exchange_ended", ended)], WORLD.data)[0]
    assert line.startswith("+") and line.endswith("(Full harvest)") and "mana" in line

    failed = _turn(_trial_state(), turn=10)
    hook = _ask(failed, "trial").data["hook_id"]
    closed = _turn(failed.state, turn=11)
    assert apply_tool(
        closed, "resolve_petition", {"hook_id": hook, "granted": False, "reason": "fell"}
    ).accepted
    assert ledger_lines(closed.events, WORLD.data)[0].startswith(
        "The Trial is failed. Ilvane hears another from "
    )
