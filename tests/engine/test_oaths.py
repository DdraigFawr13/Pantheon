"""D-059, D-060: Oaths as earned blessings (docs/specs/oaths.md). S1: the new opening."""

from pathlib import Path

import pytest
from rich.console import Console

from pantheon.config import load_config
from pantheon.engine.calendar import pass_time
from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.oaths import apply_breaking_choice, breaking_price, gifts_of, refuse, swear
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Fight, GameState, replay
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.narrator.assemble import assemble, due_material, prompt_lore_ids, state_view
from pantheon.narrator.opening import OPENING_INPUT
from pantheon.storage.db import Database
from pantheon.ui.cli.app import (
    create_timeline,
    ledger_lines,
    menu_price,
    oath_list,
    offer_choices,
    offer_terms,
    settle_offer,
    sheet,
)
from tests.conftest import WORLD

assert WORLD.data is not None
RULES = Rules(WORLD.data, {k: f.set_by for k, f in WORLD.flags.items()})
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)


def test_d059_new_character_starts_level_one_without_an_oath(tmp_path: Path) -> None:
    config = load_config(tmp_path / "none.toml")
    with Database.open(tmp_path / "g.db") as db:
        tid = create_timeline(db, WORLD, config, 7, Console(quiet=True))
        assert db.load_state(tid) == GameState()
        assert db.events(tid) == []
    sim = Simulation(GameState(), RngStreams.from_seed(7), RULES, 0)
    create_character(sim, CHOICES)
    types = [t for t, _ in sim.events]
    assert "opening_gods_drawn" not in types and "oath_offered" not in types
    assert types[:2] == ["character_created", "awakened"]
    assert sim.events[1][1] == {"level": 1}
    state = sim.state
    assert state.level == 1 and state.oaths == [] and state.offers == []
    assert state.awakened and state.offer_resolved
    assert state.needs_class
    assert "unwritten_path" not in state.flags
    assert replay(sim.events) == state
    with pytest.raises(Rejected, match=r"^there is no Dual Offer$"):
        resolve_offer(Simulation(state, sim.rng, RULES, 1), "refuse")
    system, messages = assemble(state, WORLD, [], OPENING_INPUT)
    prompt = "".join(b["text"] for b in system) + str(messages)
    assert "Dual Offer" not in prompt
    later = Simulation(state, sim.rng, RULES, 1)
    pass_time(later, 30 * 1440, "days", "a month with no Oath")
    assert "unwritten_path" not in later.state.flags and later.state.oaths == []


def test_d059_a_config_that_still_names_opening_gods_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[gameplay]\nopening_gods = ["kaul", "hurrow"]\n', encoding="utf-8")
    config = load_config(path)
    assert not hasattr(config, "opening_gods")
    with Database.open(tmp_path / "g.db") as db:
        tid = create_timeline(db, WORLD, config, 7, Console(quiet=True))
        assert db.events(tid) == []


def test_d059_the_opening_lore_stays_until_the_first_scene_and_the_sheet_is_the_ledger() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(7), RULES, 0)
    create_character(sim, CHOICES)
    assert "protagonist_seed" in prompt_lore_ids(sim.state)
    assert sheet(sim.state, WORLD).title == "The Ledger"
    sim.emit("actions_suggested", {"actions": [{"label": "Climb out"}]})
    assert "protagonist_seed" not in prompt_lore_ids(sim.state)


# --- S2: notice, offers, swearing, Burdens and Breaches -------------------------------------------------


def _setup(standing: dict[str, int] | None = None, day: int = 10) -> Simulation:
    """A new Level 1 Sellsword on day `day`, with the Standing given (set as the engine records it)."""
    sim = Simulation(GameState(), RngStreams.from_seed(7), RULES, 0)
    create_character(sim, CHOICES)
    sim.emit("class_chosen", {"class_id": "sellsword"})
    sim.emit("time_advanced", {"minutes": day * 1440, "span": "days", "reason": "setup"})
    for entity, value in (standing or {}).items():
        sim.emit("standing_changed", {"entity": entity, "delta": value, "value": value, "reason": "setup"})
    return sim


def _character(standing: dict[str, int] | None = None, day: int = 10) -> GameState:
    return _setup(standing, day).state


def _turn(state: GameState, turn: int = 5, seed: int = 3) -> Simulation:
    return Simulation(state, RngStreams.from_seed(seed), RULES, turn)


def _deed(sim: Simulation, entity: str, kind: str = "notable", witness: str = "npc:Captain Orrin") -> None:
    result = apply_tool(
        sim,
        "adjust_standing",
        {"entity": entity, "kind": kind, "direction": "+", "witness": witness, "reason": "held the gate"},
    )
    assert result.accepted, result.reason


def _types(sim: Simulation) -> list[str]:
    return [t for t, _ in sim.events]


def test_d059_notice_offer_and_swear() -> None:
    setup = _setup({"kaul": 18})
    sim = _turn(setup.state)
    _deed(sim, "kaul")
    assert _types(sim) == ["standing_changed", "god_noticed", "oath_offered"]
    assert sim.events[1][1] == {"god": "kaul", "day": 10}
    assert sim.events[2][1] == {"god": "kaul", "oath": "held_line", "day": 10}
    assert sim.state.standing["kaul"] == 23 and sim.state.offered_on == {"held_line": 10}
    assert ledger_lines(sim.events)[-1] == "[bold]kaul has noticed you. kaul offers the held_line[/bold]"
    assert (
        ledger_lines(sim.events, WORLD.data)[-1]
        == "[bold]Kaul has noticed you. Kaul offers the Held Line[/bold]"
    )
    level, affinities = sim.state.level, dict(sim.state.affinities)

    swearing = _turn(sim.state, turn=6)
    with pytest.raises(Rejected, match="needs a choice: weapon or shield"):
        swear(swearing, "held_line")
    with pytest.raises(Rejected, match="no god offers turning_tide"):
        swear(swearing, "turning_tide")
    fighting = _turn(sim.state, turn=6)
    fighting.state.fight = Fight(foes=[])
    with pytest.raises(Rejected, match="cannot be sworn in a fight"):
        swear(fighting, "held_line", "weapon")
    assert swearing.events == []
    swear(swearing, "held_line", "weapon")
    assert swearing.events[0] == (
        "oath_sworn",
        {"oath": "held_line", "god": "kaul", "oath_level": "sworn", "main": True, "choice": "weapon"},
    )
    assert ("gift_gained", {"oath": "held_line", "gift": "forged_boon"}) in swearing.events
    state = swearing.state
    assert state.level == level and state.affinities == affinities  # No rank and no level (D-059).
    assert state.oaths == ["held_line"] and state.main_oath == "held_line" and state.offered_on == {}
    assert state.equipped["weapon"] == "kauls_blade" and state.inventory["kauls_blade"] == 1
    rival = [h for h in state.hooks if h.description.startswith("A rival who survived the fall")]
    assert len(rival) == 1 and rival[0].description.endswith(" (11 Seedtide 1,140 AS)")
    assert [(g.id, o.id) for o, g in gifts_of(state, WORLD.data)] == [("forged_boon", "held_line")]
    assert replay([*setup.events, *sim.events, *swearing.events]) == state


@pytest.mark.parametrize(
    ("standing", "kind", "witness", "why"),
    [
        (18, "slight", "npc:Captain Orrin", "a slight gain is no deed"),
        (18, "notable", "none", "an unseen deed is a rumour"),
        (10, "notable", "npc:Captain Orrin", "Standing stays below 20"),
    ],
)
def test_d059_no_notice_without_a_witnessed_deed_past_twenty(
    standing: int, kind: str, witness: str, why: str
) -> None:
    sim = _turn(_character({"kaul": standing}))
    _deed(sim, "kaul", kind, witness)
    assert "god_noticed" not in _types(sim) and "oath_offered" not in _types(sim), why


def test_d059_a_faction_deed_raises_its_god_and_one_offer_waits_at_a_time() -> None:
    sim = _turn(_character({"kaul": 19, "ysmere": 30, "drovash": 32}))
    _deed(sim, "ironmarch")  # A9: the Ironmarch is Kaul's; Kaul gains 2, reaches 21 and notices.
    assert sim.state.standing["ironmarch"] == 5 and sim.state.standing["kaul"] == 21
    assert sim.state.offered_on == {"held_line": 10}
    later = _turn(sim.state, turn=6)
    _deed(later, "harbors")  # Ysmere and Drovash both gain, but Kaul's offer is still open.
    assert later.state.standing["ysmere"] == 32 and later.state.standing["drovash"] == 34
    assert "oath_offered" not in _types(later)
    refuse(later, "held_line")
    tie = _turn(later.state, turn=7)
    _deed(tie, "harbors")  # Both qualify: only the higher Standing (Drovash) offers.
    assert [p["god"] for t, p in tie.events if t == "oath_offered"] == ["drovash"]


def test_d059_second_god_stops_at_sworn() -> None:
    sim = _turn(_character({"kaul": 18, "ysmere": 18, "veshra": 18}))
    _deed(sim, "kaul")
    swear(sim, "held_line", "shield")
    assert sim.state.equipped["armour"] == "kauls_shield"
    _deed(sim, "ysmere")
    with pytest.raises(Rejected, match="takes no choice"):
        swear(sim, "turning_tide", "weapon")
    swear(sim, "turning_tide")
    assert (
        "oath_sworn",
        {"oath": "turning_tide", "god": "ysmere", "oath_level": "sworn", "main": False},
    ) in sim.events
    assert sim.state.main_oath == "held_line" and sim.state.oath_levels == {
        "held_line": "sworn",
        "turning_tide": "sworn",
    }
    assert sum(h.description.startswith("A rival") for h in sim.state.hooks) == 1  # Only on the first Oath.
    third = _turn(sim.state, turn=6)
    _deed(third, "veshra")
    assert "god_noticed" not in _types(third) and third.state.offered_on == {}


def test_d059_refusal_waits_thirty_days_and_an_unanswered_offer_lapses() -> None:
    sim = _turn(_character({"kaul": 18}))
    _deed(sim, "kaul")
    refuse(sim, "held_line")
    assert sim.events[-1] == ("oath_refused", {"oath": "held_line", "god": "kaul", "reason": "refused"})
    assert sim.state.refused_on == {"kaul": 10} and sim.state.offered_on == {}
    soon = _turn(sim.state, turn=6)
    pass_time(soon, 29 * 1440, "days", "a month")
    _deed(soon, "kaul")
    assert "oath_offered" not in _types(soon)
    later = _turn(soon.state, turn=7)
    pass_time(later, 1440, "days", "a day")
    _deed(later, "kaul")  # 30 days on: offered again, and Kaul has already noticed.
    assert [t for t in _types(later) if t.startswith(("god_", "oath_"))] == ["oath_offered"]
    waiting = _turn(later.state, turn=8)
    pass_time(waiting, 30 * 1440, "days", "a month")
    assert "oath_refused" not in _types(waiting)  # Day 70 is the last day to answer (deadline passes after).
    pass_time(waiting, 1440, "days", "a day")
    assert (
        "oath_refused",
        {"oath": "held_line", "god": "kaul", "reason": "left unanswered"},
    ) in waiting.events
    assert waiting.state.offered_on == {}


def _sworn(oath: str = "turning_tide", god: str = "ysmere") -> GameState:
    sim = _turn(_character({god: 18}))
    _deed(sim, god)
    swear(sim, oath)
    return sim.state


def test_d059_breach_suspends_gifts_and_atonement_restores_them() -> None:
    sim = _turn(_sworn(), turn=6)
    assert [g.id for _, g in gifts_of(sim.state, WORLD.data)] == ["tide_mend"]
    kept = apply_tool(
        sim,
        "test_burden",
        {"oath_id": "turning_tide", "situation": "a good post asks you to stay", "kept": True},
    )
    assert kept.accepted and sim.events[-1][0] == "burden_tested"
    again = apply_tool(
        sim,
        "test_burden",
        {"oath_id": "turning_tide", "situation": "the same post asks again", "kept": False},
    )
    assert not again.accepted and "already tested this turn" in again.reason
    broken = _turn(sim.state, turn=7)
    standing = broken.state.standing["ysmere"]
    result = apply_tool(
        broken,
        "test_burden",
        {"oath_id": "turning_tide", "situation": "stayed a season at a good post", "kept": False},
    )
    assert result.accepted, result.reason
    assert _types(broken) == ["burden_tested", "oath_breached", "standing_changed", "hook_registered"]
    assert broken.events[1][1] == {"oath": "turning_tide", "god": "ysmere", "by": "test"}
    assert broken.state.standing["ysmere"] == standing - 20
    hook = broken.state.hooks[-1]
    assert hook.atones == "turning_tide" and hook.petition_god == "ysmere" and hook.deadline_day == 10 + 90
    assert gifts_of(broken.state, WORLD.data) == []  # Suspended; the Burden still binds.
    assert apply_tool(
        _turn(broken.state, turn=8),
        "test_burden",
        {"oath_id": "turning_tide", "situation": "a flood cuts the road", "kept": True},
    ).accepted
    twice = apply_tool(
        _turn(broken.state, turn=8),
        "test_burden",
        {"oath_id": "turning_tide", "situation": "a flood cuts the road", "kept": False},
    )
    assert not twice.accepted and "already breached" in twice.reason
    overcome = apply_tool(
        _turn(broken.state, turn=8),
        "request_check",
        {
            "stat": "vigor",
            "difficulty": "hard",
            "challenge_tier": 1,
            "stakes": "the wall",
            "overcome": "oath",
            "reason": "climb",
        },
    )
    assert not overcome.accepted and "no unbreached Oath" in overcome.reason
    atone = _turn(broken.state, turn=8)
    granted = apply_tool(
        atone, "resolve_petition", {"hook_id": hook.id, "granted": True, "reason": "carried the ferry's sick"}
    )
    assert granted.accepted, granted.reason
    assert _types(atone) == ["petition_resolved", "oath_restored"]  # No Standing change for an Oath hook.
    assert atone.state.breached == [] and [g.id for _, g in gifts_of(atone.state, WORLD.data)] == [
        "tide_mend"
    ]


def test_d059_a_lapsed_atonement_keeps_the_breach_and_can_be_sent_again() -> None:
    sim = _turn(_sworn(), turn=6)
    assert apply_tool(
        sim,
        "test_burden",
        {"oath_id": "turning_tide", "situation": "stayed a season at a good post", "kept": False},
    ).accepted
    standing = sim.state.standing["ysmere"]
    later = _turn(sim.state, turn=7)
    pass_time(later, 91 * 1440, "days", "a season")
    assert (
        "petition_resolved",
        {"hook_id": sim.state.hooks[-1].id, "granted": False, "reason": "left too long"},
    ) in later.events
    assert later.state.standing["ysmere"] == standing and later.state.breached == ["turning_tide"]
    send = {"god": "ysmere", "ask": "carry the drowned home", "due_condition": "before the spring tides"}
    plain = apply_tool(later, "send_petition", send)
    assert plain.accepted, plain.reason
    resend = apply_tool(
        later, "send_petition", {**send, "ask": "drown the oathbreaker's boat", "atones": "turning_tide"}
    )
    assert resend.accepted, resend.reason  # An Oath hook sits beside a plain petition.
    assert later.state.hooks[-1].atones == "turning_tide"
    dup = apply_tool(_turn(later.state, turn=8), "send_petition", {**send, "atones": "turning_tide"})
    assert not dup.accepted and "already open" in dup.reason
    wrong = apply_tool(_turn(later.state, turn=8), "send_petition", {**send, "atones": "held_line"})
    assert not wrong.accepted and "not a breached Oath" in wrong.reason


def test_d059_an_oath_item_is_never_traded() -> None:
    sim = _turn(_character({"kaul": 18}))
    _deed(sim, "kaul")
    swear(sim, "held_line", "weapon")
    for quantity in (-1, 1):
        result = apply_tool(
            sim, "adjust_inventory", {"item": "kauls_blade", "quantity": quantity, "reason": "sold"}
        )
        assert not result.accepted and result.reason == "Kaul's Blade is bound to your Oath"


def test_d059_offer_menu_terms_and_sheet() -> None:
    sim = _turn(_character({"kaul": 18}))
    _deed(sim, "kaul")
    state = sim.state
    choices = offer_choices(state, WORLD)
    assert [c for c, _ in choices] == ["held_line:weapon", "held_line:shield", "refuse:held_line"]
    terms = offer_terms(state, WORLD)
    assert terms["held_line:weapon"].startswith("Kaul's Blade: +1 on attacks, bound to your Oath")
    assert "Favoured" not in " ".join(terms.values())  # Later gifts stay hidden (owner, Oath S2 form).
    text = settle_offer(sim, "held_line:shield")
    assert (
        text
        == "[I swear the Held Line to Kaul, and take Kaul's shield. Narrate the swearing and what changes.]"
    )
    [oath] = oath_list(sim.state, WORLD)
    assert oath["level"] == "Sworn" and oath["main"] and not oath["suspended"]
    assert oath["gifts"] == [
        "Kaul's Shield: blows 10 points softer, bound to your Oath, never sold or dropped"
    ]
    assert "Held Line (Kaul, Sworn, main): Kaul's Shield" in str(sheet(sim.state, WORLD).renderable)
    view = state_view(sim.state, WORLD.data)["oaths"]
    assert view[0]["oath"] == "Held Line" and view[0]["level"] == "sworn"


# S5: Burden tests and breaking options (J5).

_DAY = 1440
_TEMPTED = {
    "actions": [
        {"label": "Hold the gate as ordered"},
        {"label": "Ask the sergeant for news", "cost": "he may lie"},
        {"label": "Leave the gate to find Tam", "cost": "the gate stands open", "breaks": "held_line"},
    ]
}


def _held_line() -> GameState:
    sim = _turn(_character({"kaul": 18}))
    _deed(sim, "kaul")
    swear(sim, "held_line", "weapon")
    return sim.state


def test_d059_burden_test_scheduled_and_price_shown() -> None:
    state = _held_line()
    assert state.day == 10
    early = _turn(state, turn=6)
    pass_time(early, 29 * _DAY, "days", "a quiet month")
    assert not any(h.burden_test for h in early.state.hooks)  # Day 39: not yet due.
    sim = _turn(state, turn=6)
    pass_time(sim, 30 * _DAY, "days", "a month on the wall")
    assert sim.state.day == 40
    [hook] = [h for h in sim.state.hooks if h.burden_test]
    held_line = next(o for o in WORLD.data.oaths if o.id == "held_line")
    assert hook.description.startswith("Kaul tests your Held Line: ")
    assert any(s in hook.description for s in held_line.tests)
    assert hook.burden_test == "held_line" and hook.deadline_day == 40 + 30 and hook.oath_hook
    due = due_material(sim.state, WORLD)
    assert f"Hook {hook.id}" in due and "Kaul tests your Held Line" in due
    assert replay(sim.events, state) == sim.state

    # One open test at a time; the next comes 90 days after this one arrived.
    later = _turn(sim.state, turn=7)
    pass_time(later, 25 * _DAY, "days", "more weeks on the wall")
    assert [h.id for h in later.state.hooks if h.burden_test] == [hook.id]
    answered = _turn(later.state, turn=8)
    kept = apply_tool(
        answered,
        "test_burden",
        {"oath_id": "held_line", "situation": "held the gate while Tam called", "kept": True},
    )
    assert kept.accepted, kept.reason
    assert _types(answered) == ["burden_tested", "hook_closed"]
    assert answered.events[1][1] == {"hook_id": hook.id, "reason": "tested"}
    assert next(h for h in answered.state.hooks if h.id == hook.id).resolved
    quiet = _turn(answered.state, turn=9)
    pass_time(quiet, 64 * _DAY, "days", "a season")  # Day 129: one day short of 40 + 90.
    assert len([h for h in quiet.state.hooks if h.burden_test]) == 1
    pass_time(quiet, _DAY, "days", "one more day")
    assert len([h for h in quiet.state.hooks if h.burden_test]) == 2

    # The breaking option shows its price.
    tempted = _turn(sim.state, turn=7)
    result = apply_tool(tempted, "suggest_actions", _TEMPTED)
    assert result.accepted, result.reason
    assert tempted.state.suggested[2].breaks == "held_line"
    assert breaking_price(WORLD.data, "held_line") == (
        "Breaks the Held Line: gifts suspended, Standing with Kaul -20"
    )
    assert "Breaks the Held Line" in menu_price(WORLD, tempted.state.suggested[2])  # The fight menu's line.
    assert menu_price(WORLD, tempted.state.suggested[0]) == ""
    lines = ledger_lines(tempted.events, WORLD.data)
    assert (
        "Option 3, Leave the gate to find Tam: Breaks the Held Line: gifts suspended, Standing with Kaul "
        "-20" in lines
    )


def test_d059_an_unanswered_test_lapses_and_a_breached_oath_waits() -> None:
    sim = _turn(_held_line(), turn=6)
    pass_time(sim, 30 * _DAY, "days", "a month")
    [hook] = [h for h in sim.state.hooks if h.burden_test]
    standing = sim.state.standing["kaul"]
    pass_time(sim, 31 * _DAY, "days", "another month")
    assert sim.events[-1] == ("hook_closed", {"hook_id": hook.id, "reason": "left unanswered"})
    assert sim.state.standing["kaul"] == standing  # No penalty.
    broken = _turn(sim.state, turn=7)
    apply_breaking_choice(broken, "held_line")
    assert broken.state.breached == ["held_line"]
    waiting = _turn(broken.state, turn=8)
    pass_time(waiting, 200 * _DAY, "days", "a long road")
    assert len([h for h in waiting.state.hooks if h.burden_test]) == 1  # No test while breached.


@pytest.mark.parametrize(
    ("breaks", "message"),
    [
        ("turning_tide", "not a sworn Oath"),
        ("no_such_oath", "not a sworn Oath"),
    ],
)
def test_d059_a_breaking_action_needs_a_sworn_oath(breaks: str, message: str) -> None:
    sim = _turn(_held_line(), turn=6)
    actions = [*_TEMPTED["actions"][:2], {**_TEMPTED["actions"][2], "breaks": breaks}]
    result = apply_tool(sim, "suggest_actions", {"actions": actions})
    assert not result.accepted and message in result.reason


def test_d059_one_breaking_action_a_menu_and_none_for_a_breached_oath() -> None:
    state = _held_line()
    two = [*_TEMPTED["actions"], {"label": "Open the gate to the raiders", "breaks": "held_line"}]
    result = apply_tool(_turn(state, turn=6), "suggest_actions", {"actions": two})
    assert not result.accepted and "at most one action may break an Oath" in result.reason
    broken = _turn(state, turn=6)
    hook_id = apply_breaking_choice(broken, "held_line")
    assert _types(broken) == ["oath_breached", "standing_changed", "hook_registered"]
    assert broken.events[0][1] == {"oath": "held_line", "god": "kaul", "by": "choice"}
    assert broken.events[1][1]["delta"] == -20
    assert broken.state.hooks[-1].id == hook_id and broken.state.hooks[-1].atones == "held_line"
    again = apply_tool(_turn(broken.state, turn=7), "suggest_actions", _TEMPTED)
    assert not again.accepted and "already breached" in again.reason
    with pytest.raises(Rejected, match="already breached"):
        apply_breaking_choice(_turn(broken.state, turn=7), "held_line")
