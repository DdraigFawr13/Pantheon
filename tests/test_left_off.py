"""MF.S2 (D-164): the Where you left off card, who is waiting on the player and why."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.leftoff import LeftOff, Waiting, dated, left_off
from pantheon.engine.state import GameState, Hook
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import hook_lines
from pantheon.ui.cli.phone import left_off_card
from pantheon.world.loader import World
from tests.conftest import WORLD
from tests.engine.test_tools import sworn
from tests.test_session import SUGGEST, Game
from tests.test_table_page import TABLE_PAGE, _page_function


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _state(*hooks: dict[str, Any]) -> GameState:
    base = {"turn": 1, "due_condition": "SECRET-WHEN"}
    return GameState(hooks=[Hook(**{**base, "id": n, **h}) for n, h in enumerate(hooks, 1)])


def _named(who: str, **extra: Any) -> dict[str, Any]:
    return {"description": f"{who} waits.", "who": who, "wants": f"Wants a word, says {who}.", **extra}


def test_mf_s2_due_then_deadline_then_newest_and_three_at_most(world: World) -> None:
    state = _state(
        _named("Ann"),
        _named("Late", deadline_day=9),
        _named("Soon", deadline_day=6),
        _named("Due", due_day=2),
        _named("Bea"),
    )
    left = left_off(state, world.data)  # type: ignore[arg-type]
    assert [w.who for w in left.waiting] == ["Due", "Soon", "Late"]
    assert left.waiting[1].when == "by 7 Seedtide"  # Day 0 is 1 Seedtide.
    assert left.waiting[0].when == "" and left.more == 2


def test_mf_s2_each_person_shows_once_with_their_newest_thread(world: World) -> None:
    left = left_off(
        _state(_named("Senna Brask", wants="Old."), _named("Hobb"), _named("senna brask", wants="New.")),
        world.data,  # type: ignore[arg-type]
    )
    assert [(w.who, w.why) for w in left.waiting] == [
        ("senna brask", "New."),
        ("Hobb", "Wants a word, says Hobb."),
    ]
    assert left.more == 1


def test_mf_s2_an_old_save_shows_only_its_newest_nameless_thread(world: World) -> None:
    """Run main at turn 22 held 20 open threads, many long settled; only the newest is sure to be live."""
    state = _state(
        {"description": "Debt: A favour owed", "source_choice": "character creation"},
        {"description": "Settled long ago", "source_choice": "Opened the knot"},
        {"description": "Closed", "resolved": True},
        {"description": "Senna is waiting in the common room", "source_choice": "Sleep"},
    )
    left = left_off(state, world.data)  # type: ignore[arg-type]
    assert left == LeftOff((Waiting("", "Senna is waiting in the common room", "", "Sleep"),), 2)


def test_mf_s2_a_new_character_has_nobody_waiting(world: World) -> None:
    state = _state({"description": "Debt: A favour owed", "source_choice": "character creation"})
    assert left_off(state, world.data) == LeftOff((), 1)  # type: ignore[arg-type]


def test_mf_s2_hidden_story_never_reaches_the_card(world: World) -> None:
    """Arc and clock threads stay out, even due; no due condition or engine cause shows."""
    state = _state(
        {"description": "ARC", "source_choice": "beat:some_beat", "due_day": 1},
        {"description": "CLOCK", "source_choice": "clock:rift_tide", "deadline_day": 3},
        {"description": "Rival", "source_choice": "Dual Offer: ysmere", "due_day": 1, "due": "day >= 1"},
        _named("Hobb", source_choice="Dug him out", due="flags.story.x"),
    )
    left = left_off(state, world.data)  # type: ignore[arg-type]
    assert [(w.why, w.after) for w in left.waiting] == [
        ("Rival", ""),
        ("Wants a word, says Hobb.", "Dug him out"),
    ]
    text = json.dumps(left_off_card(left, "Rest"))
    for hidden in ("ARC", "CLOCK", "SECRET-WHEN", "day >=", "flags.", "beat:", "clock:", "Dual Offer"):
        assert hidden not in text
    assert left.more == 2  # The Journal's Threads list still counts them, as it always has.


def test_mf_s2_gods_and_bounties_name_who_waits(world: World) -> None:
    data = world.data
    assert data is not None
    bounty = data.bounties[0]
    god = next(g for g in data.gods if g.id == "ysmere")
    oath = data.oaths[0]
    tester = next(g for g in data.gods if g.id == oath.god)
    other = god if god.id != tester.id else next(g for g in data.gods if g.id != tester.id)
    state = _state(
        {
            "description": f"Bounty: {bounty.name}. {bounty.task}",
            "source_choice": "took a Tallyhouse bounty",
            "bounty": bounty.id,
            "deadline_day": 4,
        },
        {
            "description": f"{other.name} asks: Leave a coin.",
            "source_choice": f"petition from {other.name}",
            "petition_god": other.id,
            "deadline_day": 5,
        },
        {"description": "A test", "source_choice": "x", "burden_test": oath.id, "deadline_day": 6},
    )
    rows = left_off(state, data).waiting
    assert [w.who for w in rows] == ["The Tallyhouse", other.name, tester.name]
    assert rows[0].why == f"{bounty.name}. {bounty.task}" and rows[1].why == "Leave a coin."
    assert [w.after for w in rows] == ["", "", ""]


def test_mf_s2_the_card_drops_a_choice_that_is_the_last_move() -> None:
    left = LeftOff((Waiting("", "Senna waits", "", "Sleep"),), 0)
    assert left_off_card(left, "Sleep") == {
        "now": "",
        "here": [],
        "last": "Sleep",
        "waiting": [{"who": "", "why": "Senna waits", "when": "", "after": ""}],
        "more": 0,
    }
    directed = left_off_card(left, "[The narrator plays the opening.]")
    assert directed["last"] == "" and directed["waiting"][0]["after"] == "Sleep"


def test_mf_s2_register_hook_takes_who_and_wants_together() -> None:
    sim = sworn()
    call = {"description": "Senna wants the truth", "due_condition": "soon"}
    for half in ({"who": "Senna"}, {"wants": "Wants the truth."}):
        refused = apply_tool(sim, "register_hook", {**call, **half})
        assert not refused.accepted and "go together" in refused.reason
    before = len(sim.state.hooks)
    apply_tool(sim, "register_hook", {**call, "who": " Senna ", "wants": "Wants the truth."})
    hook = sim.state.hooks[-1]
    assert (hook.who, hook.wants) == ("Senna", "Wants the truth.") and len(sim.state.hooks) == before + 1
    apply_tool(sim, "register_hook", {"description": "A plain one", "due_condition": "later"})
    assert "who" not in sim.events[-1][1]  # Hooks without them are stored as before.


def test_mf_s2_the_screen_carries_the_card(game: Game, tmp_path: Path) -> None:
    game.create()
    game.choose_start()
    game("begin")
    game.narrate("The Stair gave way. The dark took her.")
    hook = {
        "description": "Hobb is pinned under the beam",
        "due_condition": "when she digs",
        "source_choice": "Stayed to dig",
        "who": "Hobb",
        "wants": "Wants you to find Maud.",
    }
    code, out = game("tool", "register_hook", json.dumps(hook))
    assert code == 0, out
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    card = json.loads(page.read_text(encoding="utf-8"))["left_off"]
    assert card["waiting"] == [
        {"who": "Hobb", "why": "Wants you to find Maud.", "when": "", "after": "Stayed to dig"}
    ]
    assert card["last"] == ""  # The opening is the narrator's.


def test_mf_s2_the_page_shows_the_card_after_a_break_and_first_on_the_journal() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "BREAK_MS = 4 * 60 * 60 * 1000" in html
    assert html.index('id="leftoff"') < html.index('id="earlier"')
    journal = html[html.index("function renderJournal(s)") :]
    assert journal.index('card("Where you left off"') < journal.index('card("Story so far"')
    watch = html[html.index("function watchScreen(path)") :]
    assert watch.index("clearCharacter();") < watch.index("onSnapshot")  # A run switch clears it (D-191).
    clear = html[html.index("function clearCharacter()") : html.index("function clearCreate()")]
    boxes = clear[clear.index('["leftoff"') :]
    assert "const box = $(id); box.hidden = true;" in boxes and "box.replaceChildren()" in boxes


def test_d242_after_a_break_the_card_always_shows_and_is_one_line_over_a_wait() -> None:
    """MF14.S8, amends D-164 (4): a fight, an odds card, a pick and an Oath clash no longer hide it."""
    card = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "renderLeftOff")
    hide = card[card.index("box.hidden = ") :].split(";", 1)[0]
    assert "!returning()" in hide and "rolling" in hide
    for wait in ("s.fight", "s.downed", "s.preview", "s.choice_groups", "s.offers", "s.oath_clash"):
        assert wait not in hide
    short = card[card.index("const short = ") :].split(";", 1)[0]
    for wait in ("s.fight", "s.preview", "s.oath_clash", "!g.waits"):  # Not a point that can wait.
        assert wait in short
    assert 'if (s.preview) $("preview").before(box)' in card  # Where the page opens.


def test_d242_the_card_shows_the_moment_who_is_there_and_an_old_save_without_them() -> None:
    card = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "renderLeftOff")
    assert "s.left_off || {}" in card and "l.waiting || []" in card and "l.here || []" in card
    assert "if (l.now)" in card and "if (here.length)" in card and "if (w.role)" in card
    for plain in ("in the middle of a fight.", "with this question waiting.", "with a choice to make."):
        assert plain in card  # An old save's line in words.
    order = ["isNew(s)) box", "if (l.now) box", "Here with you", "lastMove(box, l)", "Waiting on you"]
    places = [card.index(part) for part in [*order, "Also waiting on you"]]
    assert places == sorted(places)


def test_d242_a_turn_this_device_has_not_shown_says_it_is_new() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "turn: screen ? turnOf(screen)" in _page_function(html, "keepLeft")
    back = _page_function(html, "comeBack")
    assert "fresh = unseen(s)" in back and "cameBack = away || fresh" in back
    assert "Date.now() - wokeAt < WAKE_MS" in _page_function(html, "showScreen")  # A phone that just woke.
    assert "!box.hidden || !isNew(s)" in _page_function(html, "renderLeftOff")  # The label or the card.
    opens = _page_function(html, "openTurn")
    assert '"newturn"' in opens and opens.index("fitBar();") < opens.index("scrollIntoView")


def test_d242_things_the_story_gave_stand_first_under_carried() -> None:
    gear = _page_function(TABLE_PAGE.read_text(encoding="utf-8"), "renderGear")
    assert "(s.given || []).length" in gear  # A screen from before has none.
    assert gear.index('"From the story"') < gear.index("add no numbers") < gear.index("(s.gear || []).map(")


def test_a_thread_with_a_deadline_shows_its_date() -> None:
    """A ship left "at the end of the week" and no screen gave the date (F79, D-223)."""
    sim = sworn()
    sim.emit("time_advanced", {"minutes": 3 * 1440, "span": "days", "reason": "the road"})
    ship = {"description": "Hask sells her", "due_condition": "when the week ends"}
    known = {"known": "A ship takes your mother away."}
    assert apply_tool(sim, "register_hook", {**ship, **known, "days": 4}).accepted
    hook = sim.state.hooks[-1]
    line = "A ship takes your mother away. (by 8 Seedtide)"
    assert hook.deadline_day == 7 and dated(hook) == line
    assert line in hook_lines(sim.state)[-1]
    assert "Due: when the week ends, by 8 Seedtide." in due_material(sim.state, WORLD, sim.turn)
    assert dated(hook.model_copy(update={"known": "It sails on 8 Seedtide"})) == "It sails on 8 Seedtide"
    assert dated(hook.model_copy(update={"deadline_day": 0})) == hook.shown
    assert dated(hook.model_copy(update={"known": ""})) == ""  # Nothing known, so no date gives it away.
    for refused in (ship, {**ship, **known, "tests_vow": 1}):
        result = apply_tool(sim, "register_hook", {**refused, "description": "Other", "days": 2})
        assert not result.accepted
    surprise = {**ship, **known, "description": "An ambush", "due": "day >= 5"}
    assert apply_tool(sim, "register_hook", surprise).accepted
    assert dated(sim.state.hooks[-1]) == known["known"]  # The engine's own day is never told.


def test_journal_deadlines_include_repeat_contacts_and_only_public_words() -> None:
    from pantheon.engine.leftoff import deadlines

    state = _state(
        _named("Tam", deadline_day=9, known="Mend the sail"),
        _named("Tam", deadline_day=2, known="Return the skiff"),
        _named("Tam", deadline_day=1, known=""),
        _named("Lost", deadline_day=3, resolved=True),
        _named("Hidden", deadline_day=4, source_choice="beat:hidden"),
        _named("Secret", due_day=1),
    )
    assert deadlines(state) == ["Return the skiff (by 3 Seedtide)", "Mend the sail (by 10 Seedtide)"]


def test_companion_commitments_are_current_and_known() -> None:
    from pantheon.engine.leftoff import commitments

    state = _state(
        _named("Tam", deadline_day=2, known="Return the skiff", promise="private"),
        _named("Tam", companion_step=1, known="Meet on the docks"),
        _named("Tam", companion_step=2, known=""),
        _named("Tam", promise="past", resolved=True),
        _named("Other", promise="someone else"),
    )
    assert commitments(state, "Tam") == ["Return the skiff (by 3 Seedtide)", "Meet on the docks"]
