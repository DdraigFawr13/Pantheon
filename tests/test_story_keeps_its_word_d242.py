"""D-242, MF14.S7: the story promises what the game can give, and the save remembers the moment and the
things the story handed over. No number changes."""

import io
import json
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.engine.leftoff import HERE_MOST, left_off
from pantheon.engine.loot import format_cp, scaled
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import MAX_THINGS, apply_tool, tool_definitions
from pantheon.narrator import loop
from pantheon.narrator.assemble import due_material, state_view
from pantheon.narrator.voice import fill, load_voice
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.ui.cli.phone import left_off_card
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA
from tests.engine.test_tools import sworn
from tests.test_session import SUGGEST, Game, _screen, game

__all__ = ["game"]  # A fixture, imported so pytest finds it here.

WAYS = json.loads(SUGGEST)
NOW = "Tam has hold of the rope, and the ferry is pulling away."


def told(sim: Simulation, now: str = NOW, here: tuple[str, ...] = ()) -> Any:
    return apply_tool(sim, "suggest_actions", {**WAYS, "now": now, "here": list(here)})


def thing(
    sim: Simulation, name: str = "Pella's spare key", what: str = "Opens the loft.", **more: Any
) -> Any:
    return apply_tool(sim, "carry_thing", {"name": name, "what": what, **more})


def pella(sim: Simulation) -> None:
    card = {"name": "Pella Marsh", "role": "miller", "tier": 0, "disposition": "friendly"}
    assert apply_tool(sim, "introduce_npc", card).accepted


# The moment ---------------------------------------------------------------------------------------


def test_d242_the_save_keeps_the_moment_and_who_is_there() -> None:
    sim = sworn()
    pella(sim)
    assert told(sim, here=("pella marsh", "Osk, the miller's boy", "A dog")).accepted
    left = left_off(sim.state, DATA, sim.turn)
    known = next(n for n in sim.state.npcs if n.name == "Pella Marsh")
    assert left.now == NOW
    assert [(p.name, p.role) for p in left.here] == [
        ("Pella Marsh", known.role),  # Their role stands on their card, whatever the narrator wrote.
        ("Osk", "the miller's boy"),
        ("A dog", ""),
    ]
    card = left_off_card(left, "Wait")
    assert card["now"] == NOW and card["here"][1] == {"name": "Osk", "role": "the miller's boy"}


def test_d242_the_moment_belongs_to_its_own_turn() -> None:
    sim = sworn()
    told(sim, here=("Osk, the miller's boy",))
    later = left_off(sim.state, DATA, sim.turn + 1)  # The engine wrote the next turn, or it told none.
    assert (later.now, later.here) == ("", ())
    old = left_off(GameState(), DATA, 1)  # A save from before has none.
    assert (old.now, old.here) == ("", ())


def test_d242_a_turn_that_tells_no_moment_still_commits() -> None:
    sim = sworn()
    assert apply_tool(sim, "suggest_actions", WAYS).accepted
    assert [t for t, _ in sim.events if t != "npc_introduced"][-1] == "actions_suggested"
    assert "moment_told" not in [t for t, _ in sim.events]


def test_d242_somebody_gone_and_the_character_are_not_there() -> None:
    sim = sworn()
    pella(sim)
    next(n for n in sim.state.npcs if n.name == "Pella Marsh").gone = True
    told(sim, here=("Pella Marsh", sim.state.name, "Osk, the miller's boy", "Osk"))
    assert [p.name for p in left_off(sim.state, DATA, sim.turn).here] == ["Osk"]


def test_d242_a_vessel_is_named_in_words() -> None:
    sim = sworn()
    god = DATA.gods[0]
    args = {"name": "Ansel", "role": f"vessel:{god.id}", "tier": 1, "disposition": "neutral"}
    assert apply_tool(sim, "introduce_npc", args).accepted
    told(sim, here=("Ansel",))
    assert left_off(sim.state, DATA, sim.turn).here[0].role == f"Vessel of {god.name}"


@pytest.mark.parametrize(
    ("now", "here", "why"),
    [
        ("The bell strikes 3 and Tam runs.", (), "digits"),
        (NOW, tuple(f"P{c}, a guard" for c in "abcdefg"), "at most"),
    ],
)
def test_d242_a_moment_is_words_and_a_few_people(now: str, here: tuple[str, ...], why: str) -> None:
    sim = sworn()
    before = len(sim.events)
    refused = told(sim, now, here)
    assert not refused.accepted and why in refused.reason and len(sim.events) == before
    assert HERE_MOST < 7


# Things the story gave ----------------------------------------------------------------------------


def test_d242_a_thing_the_story_gave_is_kept_shown_and_let_go() -> None:
    sim = sworn()
    before = sim.state.inventory.copy(), sim.state.stats.copy(), sim.state.purse_cp
    assert thing(sim).accepted
    assert [(g.name, g.what) for g in sim.state.given] == [("Pella's spare key", "Opens the loft.")]
    assert state_view(sim.state, DATA)["story_things"] == [
        {"name": "Pella's spare key", "what": "Opens the loft."}
    ]
    assert ledger_lines(sim.events)[-1] == "Now with you: Pella's spare key. Opens the loft."
    thing(sim, "pella's spare key", "Opens the loft and the flour store")  # Learned more of it.
    assert [g.what for g in sim.state.given] == ["Opens the loft and the flour store."]
    assert thing(sim, "Pella's spare key", "", gone=True).accepted
    assert not sim.state.given and "story_things" not in state_view(sim.state, DATA)
    assert ledger_lines(sim.events)[-1] == "No longer with you: Pella's spare key"
    assert (sim.state.inventory, sim.state.stats, sim.state.purse_cp) == before


def test_d242_what_the_game_counts_is_no_story_thing() -> None:
    sim = sworn()
    item, before = DATA.items[0], len(sim.events)
    for args, why in (
        ({"name": item.name}, "adjust_inventory"),
        ({"name": "A purse of 12 coins"}, "digits"),
        ({"name": "A sack", "what": ""}, "what it is"),
        ({"name": "A sack", "gone": True}, "does not carry"),
    ):
        refused = thing(sim, **args)
        assert not refused.accepted and why in refused.reason
    assert len(sim.events) == before


def test_d242_only_so_many_story_things_are_carried() -> None:
    sim = sworn()
    for n in range(MAX_THINGS):
        sim.call_counts.clear()
        assert thing(sim, f"Letter {chr(65 + n)}").accepted
    sim.call_counts.clear()
    refused = thing(sim, "One more letter")
    assert not refused.accepted and "gone" in refused.reason


def test_d242_the_moment_and_the_things_reach_the_page(game: Game, tmp_path: Path) -> None:
    game.started()
    assert _screen(game, tmp_path)["given"] == []
    prose, calls = tmp_path / "p.md", tmp_path / "c.json"
    prose.write_text("Wren took the key and ran for the landing.", encoding="utf-8")
    key = {"name": "Pella's spare key", "what": "Opens the loft."}
    ways = {**WAYS, "now": NOW, "here": ["Osk, the miller's boy"]}
    steps = [{"name": "carry_thing", "args": key}, {"name": "suggest_actions", "args": ways}]
    calls.write_text(json.dumps(steps), encoding="utf-8")
    assert game("begin", "I take the key")[0] == 0
    code, out = game("finish", str(prose), str(calls))
    assert code == 0 and "Now with you: Pella's spare key" in out
    screen = _screen(game, tmp_path)
    assert screen["given"] == [key]
    assert screen["left_off"]["now"] == NOW
    assert screen["left_off"]["here"] == [{"name": "Osk", "role": "the miller's boy"}]


def test_d242_the_sheet_lists_them() -> None:
    sim = sworn()
    thing(sim)
    console = Console(width=120, record=True, file=io.StringIO())
    console.print(sheet(sim.state, WORLD))
    assert "From the story: Pella's spare key" in console.export_text()


# What the story may promise ------------------------------------------------------------------------


def test_d242_the_brief_and_the_tools_name_what_the_story_can_hand_over() -> None:
    sim = sworn()
    most = format_cp(scaled(DATA.rewards.coin_gain_cp_per_turn, sim.state, DATA))
    line = next(x for x in due_material(sim.state, WORLD).splitlines() if x.startswith("What the story can"))
    assert most in line and "home" in line and "debt" in line and "lease" in line
    schemas = {d["name"]: json.dumps(d) for d in tool_definitions(DATA)}
    assert format_cp(DATA.rewards.coin_gain_cp_per_turn) in schemas["adjust_currency"]
    assert "home" in schemas["offer_housemate"]
    refused = apply_tool(sim, "adjust_currency", {"amount_cp": 10**6, "reason": "a gold piece"})
    assert not refused.accepted and "owed" in refused.reason


def test_d242_a_failed_roll_leaves_standing_what_was_said() -> None:
    assert "said before still holds" in loop.OUTCOME_MEANINGS["failure"]
    assert "said before" not in loop.OUTCOME_MEANINGS["success"]


@pytest.mark.parametrize("new", [False, True])
def test_d242_the_prompt_says_it_in_both_voices(new: bool) -> None:
    text = fill(Path("prompts/narrator.md").read_text(encoding="utf-8"), load_voice() if new else None)
    for rule in (
        "## Keeping your word",
        "carry_thing",
        "a debt in writing, a lease",
        "never changes what was said before",
        "before the character's yes",
        "purpose `other`",
        "`without_plan` is `routine`",
        "`now`",
        "`here`",
    ):
        assert rule in text, rule


def test_d242_the_scribe_is_asked_for_the_moment_and_the_things() -> None:
    assert "carry_thing" in loop.SCRIBE_TOOLS
    for prompt in (
        loop.SCRIBE_PROMPT,
        loop.SUGGEST_PROMPT,
        loop.TRIAL_SCRIBE_PROMPT,
        loop.TRIAL_FIGHT_SCRIBE_PROMPT,
    ):
        assert "now" in prompt and "here" in prompt and "who is there" in prompt
