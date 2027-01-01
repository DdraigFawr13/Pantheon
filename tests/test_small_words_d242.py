"""D-242, MF14.S5: words a player could not read right. No roll changes."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories, trust, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.oaths import add_engine_hook
from pantheon.engine.state import GameState, Location
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material
from pantheon.narrator.notices import check_notice
from pantheon.ui.cli import foe_lines
from pantheon.ui.cli.app import _week_text, ledger_lines
from tests.conftest import WORLD
from tests.engine.test_adapted_s5 import MIND
from tests.engine.test_magic import force
from tests.engine.test_rest_skills_regions import DATA, call
from tests.engine.test_talent_moves_d197 import held
from tests.engine.test_trust import deed, meet, next_day, who
from tests.engine.test_weeks import ready, thread
from tests.test_home_commands import record
from tests.test_rules_cards import DATA as CANON
from tests.test_session import Game, _screen, game
from tests.test_skill_cards import facing, foe
from tests.test_stories_d236 import DATA as TALES
from tests.test_stories_d236 import later, near, of, sim_of

__all__ = ["force", "game"]  # Fixtures, imported so pytest finds them here.


def plain(lines: list[str]) -> list[str]:
    return [re.sub(r"\[/?bold\]", "", line) for line in lines]


# words --------------------------------------------------------------------------------------------


def test_d242_a_talk_in_a_fight_says_who_loses_the_hp() -> None:
    sim = facing("rime_dart", foe(1, "strike"))
    assert sim.state.fight is not None
    name = sim.state.fight.foes[0].name
    said = foe_lines.promise(
        sim.state, sim.rules, {"move": "settle", "target": "f1", "stat": "presence"}
    ).short
    assert re.fullmatch(rf"{name}: \d+ of the \d+ needed to give in", said)


def test_d242_the_false_thing_is_told_with_both_things(force: Any) -> None:
    sim = held("half_right")
    force(Outcome.FAILURE)
    call(sim, "request_check", category="lore", **MIND)
    assert "half_right_due" in [t for t, _ in sim.events]
    assert not [x for x in ledger_lines(sim.events) if "false" in x]  # Nothing to look for yet.
    call(sim, "record_half_truth", first="The door is iron", second="The door is locked")
    name = next(p["name"] for t, p in sim.events if t == "half_right_due")
    assert plain(ledger_lines(sim.events))[-1] == (
        f"{name}: you learn two things. One is true and one is false: The door is iron. The door is locked."
    )


def test_d242_a_save_from_before_tells_the_two_things_without_the_name() -> None:
    old = {"first": "The door is iron", "second": "The door is locked", "true_first": True}
    line = ledger_lines([("half_truth_told", old)])[0]
    assert line.startswith("You learn two things. One is true and one is false: The door is iron.")


@pytest.mark.parametrize(
    ("outcome", "says"),
    [("success", "no roll, success, you are far above this"), ("failure", "far beyond you, failure")],
)
def test_d242_a_settled_roll_says_who_is_far_above_whom(outcome: str, says: str) -> None:
    line = check_notice({"stat": "presence", "outcome": outcome, "automatic": True})
    assert says in line and "tier gap" not in line


def test_d242_the_ledger_writes_coin_in_words() -> None:
    lines = ledger_lines([("currency_changed", {"delta_cp": 2500, "reason": "a heavy purse"})])
    assert lines == ["+2 large silver and 5 silver (a heavy purse)"]


def test_d242_somebody_only_spoken_of_is_heard_of_not_met() -> None:
    sim = meet()
    sim.events.clear()
    who_is = {"role": "copyist", "tier": 1, "disposition": "neutral"}
    call(sim, "introduce_npc", name="Ansa Reed", heard_of=True, **who_is)
    canon = next(n for n in DATA.regions.notables)
    call(sim, "introduce_npc", name=canon.name, heard_of=True, **who_is)
    lines = ledger_lines(sim.events)
    assert lines[0] == "Heard of: Ansa Reed, copyist (Tier 1, neutral)"
    assert lines[1].startswith(f"Heard of: {canon.name}, ")
    assert ledger_lines([("npc_introduced", {"name": "Tam", **who_is})])[0].startswith("Met: Tam")


# The start form -----------------------------------------------------------------------------------


def test_d242_the_start_form_says_what_each_affinity_does(game: Game, tmp_path: Path) -> None:
    path = tmp_path / "setup.json"
    assert game("screen", str(path))[0] == 0
    setup = json.loads(path.read_text(encoding="utf-8"))["setup"]
    words = setup["affinity_words"]
    offered = {a for p in setup["peoples"] for a in p["affinities"]}
    offered |= {a for a, _ in setup["second_affinities"] if a}
    assert offered <= set(words) and all(label and does for label, does in words.values())
    assert words["tide"][0] == "Water"
    page = (Path(__file__).parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert "setup.affinity_words || {}" in page  # An older feed has none.
    for coin in ("(cp)", "(lcp)", "(sp)", "(lsp)", "(gp)", "(lgp)"):
        assert coin in page


# warmed -------------------------------------------------------------------------------------------


def test_d242_a_person_says_that_they_have_warmed_today() -> None:
    sim = meet()
    assert trust.warmed_row(sim.state, who(sim)) == []
    deed(sim, "kindness", "You shared your bread")
    assert trust.warmed_row(sim.state, who(sim)) == [["Today", "warmed to you a little"]]
    later_on = sim
    later_on.events.clear()
    call(later_on, "remember_deed", npc="Tam", kind="help", deed="You carried their pack", how="saw")
    assert trust.warmed_row(sim.state, who(sim)) == [["Today", "warmed to you, as much as one day allows"]]
    assert "warmed to the character today" in due_material(sim.state, WORLD)
    after = next_day(sim)
    assert trust.warmed_row(after.state, who(after)) == []
    assert "warmed to the character today" not in due_material(after.state, WORLD)


def test_d242_the_people_list_shows_who_has_warmed_today(game: Game, tmp_path: Path) -> None:
    game.started()
    person = {"id": "tam", "name": "Tam", "role": "rifter", "tier": 1, "disposition": "neutral", "turn": 1}
    warm = {"id": "tam", "npc": "Tam", "kind": "help", "size": 10, "text": "You found him.", "day": 0,
            "turn": 1, "delta": 10, "trust": 10, "from": "neutral", "to": "neutral",
            "betrayed": False}  # fmt: skip
    record(game.db, ("npc_introduced", person), ("deed_remembered", warm))
    shown = next(n for n in _screen(game, tmp_path)["cast"] if n["name"] == "Tam")
    assert shown["rows"] == [["Today", "warmed to you, as much as one day allows"]]


def test_d242_a_good_deed_that_moves_nothing_says_why() -> None:
    sim = meet()
    deed(sim, "help", "You carried their pack")
    assert "another day counts again" not in ledger_lines(sim.events)[-1]
    sim.events.clear()
    deed(sim, "help", "You found their knife")
    assert ledger_lines(sim.events)[-1] == (
        "Tam will remember: you found their knife. They have already warmed to you today; another day counts "
        "again."
    )


def test_d242_nobody_betrayed_is_said_to_have_warmed() -> None:
    sim = meet()
    deed(sim, "betrayal", "You sold them out")
    sim.events.clear()
    deed(sim, "help", "You carried their pack")
    assert trust.warmed_row(sim.state, who(sim)) == []


# story-later --------------------------------------------------------------------------------------


def test_d242_a_story_talked_past_says_not_now() -> None:
    sim = near(sim_of())
    stories.offer(sim, "test_ferry")
    stories.settle(sim)
    sim = later(sim)
    stories.settle(sim)
    arc = next(a for a in TALES.arcs if a.id == "test_ferry")
    said = plain(ledger_lines(sim.events, sim.rules.data))
    assert f"Not now: {arc.name}. It may come back later." in said


def test_d242_a_story_the_player_was_never_asked_about_says_nothing() -> None:
    sim = near(sim_of())
    sim.state.way_rests["story:test_ferry"] = sim.state.region
    stories.settle(sim)
    assert [p["reason"] for p in of(sim, "story_refused")] == ["lapsed"]
    assert not [x for x in ledger_lines(sim.events, sim.rules.data) if "Not now" in x]


# Spend a week -------------------------------------------------------------------------------------


def test_d242_no_week_is_held_out_while_a_thread_has_just_opened() -> None:
    sim = ready()
    turn = sim.turn + 1  # The page asks for the turn after the last.
    assert weeks.offer(sim.state, DATA, turn) is not None
    hook = thread(sim, "Somebody is screaming at the well")
    assert weeks.offer(sim.state, DATA, turn) is None
    assert weeks.offer(sim.state, DATA, turn + weeks.SCENE_TURNS) is None
    assert weeks.offer(sim.state, DATA, turn + weeks.SCENE_TURNS + 1) is not None
    sim.emit("hook_closed", {"hook_id": hook, "reason": "they are out"})
    assert weeks.offer(sim.state, DATA, turn) is None  # The scene it opened in is still on (MF11.S17).
    assert weeks.offer(sim.state, DATA, turn + weeks.SCENE_TURNS + 1) is not None


def test_d242_no_week_is_held_out_while_a_thread_is_due_until_it_rests() -> None:
    sim = ready()
    hook = thread(sim)
    calm = sim.turn + weeks.SCENE_TURNS + 2
    assert weeks.offer(sim.state, DATA, calm) is not None
    sim.emit("hook_due", {"hook_id": hook, "day": sim.state.day})
    assert weeks.offer(sim.state, DATA, calm) is None
    sim.state.way_rests[f"hook:{hook}"] = sim.state.region
    assert weeks.offer(sim.state, DATA, calm) is not None


def test_d242_a_week_can_still_be_asked_for_in_a_busy_scene() -> None:
    sim = ready()
    thread(sim)
    assert weeks.offer(sim.state, DATA, sim.turn) is None
    assert _week_text(sim)[0].startswith("A week in ")
    weeks.spend(sim, "work; train lore")
    assert "week_spent" in [t for t, _ in sim.events]


# The people to introduce --------------------------------------------------------------------------


def waits(sim: Simulation, name: str) -> None:
    add_engine_hook(sim, f"{name} waits", "later", "x", who=name)


def listed(state: GameState) -> str:
    return next((x for x in due_material(state, WORLD).splitlines() if "Not in the known people" in x), "")


def test_d242_a_known_thing_is_not_listed_among_the_people_to_introduce() -> None:
    sim = meet(name="Osric Tane")
    place = Location(id="willow", name="The Leaning Willow", region="cinder_ford", region_name="x",
                     description="x", turn=1)  # fmt: skip
    sim.state.locations.append(place)
    for name in ("the leaning willow", CANON.items[0].name, CANON.factions[0].name, "Tane"):
        waits(sim, name)
    assert listed(sim.state) == ""  # "Tane" is Osric Tane, and the engine would refuse him as known.
    waits(sim, "Senna Brask")
    assert listed(sim.state).endswith(": Senna Brask.")
