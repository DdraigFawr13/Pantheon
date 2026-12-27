"""MF11.S5b (D-236): what the slow mystery's playtest found about spells and small words. A spell rolls its
affinity's stat, a plan helps it, a blocking foe is named before it is wasted, a friend turned on is no help,
and lines that read like code are words."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import arcs, offers, preview, threads, trust
from pantheon.engine.checks import PLAN_ADDS, Outcome
from pantheon.engine.preview import ask_first, fix_terms, preview_text, reasons, stamp_odds
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Action, Hook
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview, check_terms
from pantheon.engine.traits import rolled_stat
from pantheon.engine.wasted import waits, warning
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.storage.db import Database
from pantheon.ui.cli import foe_lines, skill_cards
from pantheon.ui.cli.app import ledger_lines, main
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.world.schemas import BeatEffects, BeatWay
from tests.engine import test_magic
from tests.engine.test_magic import of
from tests.engine.test_trust import deed, meet, next_day, who
from tests.test_play import narration, scripted
from tests.test_rules_cards import DATA, somebody
from tests.test_session_tricks import GUARD, PLAIN, TALK, Table, scene
from tests.test_session_tricks import table as table  # A fixture.
from tests.test_skill_cards import CANON, facing, foe

force = test_magic.force  # Fixes the next checks' outcomes.

FALSE_BLADE, BOTH, DOUSE = "false_blade", "see_and_believe", "y_douse"  # Illusion; Illusion and Mind; Water.
DOOR = {"skill": FALSE_BLADE, "purpose": "open", "target": "the cellar door", "challenge_tier": 1}
ROPE = "the rope around the beam"


def outside(*skills: str, **more: Any) -> Simulation:
    """Somebody with Intellect 33 and Presence 18, out of any fight."""
    state = somebody(skills=dict.fromkeys(skills or (FALSE_BLADE,), 1), created=True, awakened=True, **more)
    return Simulation(state, RngStreams.from_seed(1), CANON, 1)


def cast(**more: Any) -> dict[str, Any]:
    return {**DOOR, "stat": "intellect", "stakes": "the watch hears it", **more}


# A spell rolls the stat its card names ----------------------------------------------------------------------


def test_d236_a_cast_rolls_its_affinitys_stat_whatever_the_call_names() -> None:
    sim = outside()
    done = apply_tool(sim, "cast", cast())
    assert done.accepted, done.reason
    rolled = of(sim.events, "check_resolved")[0]
    assert (rolled["stat"], rolled["stat_value"]) == ("presence", 18)


def test_d236_a_spell_in_a_fight_and_its_damage_use_that_stat(force: Any) -> None:
    sim = facing(FALSE_BLADE)
    move = {"move": "attack", "stat": "intellect", "target": "f1", "skill": FALSE_BLADE}
    shown = check_preview(sim.state, DATA, move).percent
    assert shown == check_preview(sim.state, DATA, {**move, "stat": "presence"}).percent
    promised = foe_lines.promise(sim.state, sim.rules, move)
    assert "Presence 18" in promised.full
    card = fight_card(sim.state, sim.rules, move)
    force(Outcome.SUCCESS)
    done = apply_tool(sim, "fight_move", move)
    assert done.accepted, done.reason
    assert of(sim.events, "check_resolved")[0]["stat"] == "presence"
    lost = sum(p["damage"] for p in of(sim.events, "foe_hit") if p["foe"] == "f1" and not p.get("source"))
    assert lost and f"{lost} damage" in promised.short
    assert card is not None and f"loses {lost} " in str(card)


def test_d236_a_plain_check_with_a_spell_and_a_trick_use_it_too() -> None:
    sim = outside()
    asked = {"stat": "intellect", "difficulty": "hard", "challenge_tier": 1, "stakes": "time"}
    done = apply_tool(sim, "request_check", {**asked, "skill": FALSE_BLADE})
    assert done.accepted and of(sim.events, "check_resolved")[0]["stat"] == "presence"
    assert rolled_stat(sim.state, DATA, None, "intellect") == "intellect"  # No spell: the stat named.


def test_d236_a_joined_spell_rolls_the_better_of_its_two_stats() -> None:
    sim = outside(BOTH)
    assert rolled_stat(sim.state, DATA, BOTH, "vigor") == "intellect"  # Illusion and Mind.
    sim.state.stats["presence"] = 50
    assert rolled_stat(sim.state, DATA, BOTH, "vigor") == "presence"


def test_d236_the_class_rules_roll_the_stat_named_as_before() -> None:
    sim = outside(ruleset="classes")
    assert rolled_stat(sim.state, DATA, FALSE_BLADE, "intellect") == "intellect"


def test_d236_an_approach_an_older_save_holds_reads_and_rolls_its_true_stat() -> None:
    sim = outside()
    old = cast(difficulty="hard")
    sim.state.suggested = [Action(label="Trick the door open", check=old, tag=FALSE_BLADE)]
    text, _, _ = stamp_odds("Try it <<ODDS 1>>.", sim.state, DATA)
    assert "(Presence " in text and "Intellect" not in text
    sim.state.odds_shown, sim.state.odds_seen = [1], {1: check_preview(sim.state, DATA, old).percent}
    fixed = fix_terms(sim.state, DATA, {}, old, "Trick the door open")
    assert fixed["stat"] == "presence" and preview_text(sim.state, DATA, fixed).startswith("Presence check")


def test_d236_what_is_offered_stores_the_stat_and_the_plan_it_rolls_with() -> None:
    sim = outside()
    check = {"stat": "intellect", "difficulty": "hard", "challenge_tier": 1, "stakes": "time"}
    check |= {"skill": FALSE_BLADE, "plan": ROPE, "without_plan": "severe"}
    actions = [
        {"label": "Trick the door open", "check": check, "purpose": "open", "target": "the door"},
        {"label": "Wait for the watch to pass", "cost": "time"},
        {"label": "Go home"},
    ]
    done = apply_tool(sim, "suggest_actions", {"actions": actions})
    assert done.accepted, done.reason
    kept = sim.state.suggested[0].check
    assert kept is not None and (kept["stat"], kept["difficulty"], kept["plan"]) == ("presence", "hard", ROPE)


def test_d236_the_card_of_a_spell_sizes_its_damage_by_its_own_stat() -> None:
    state = outside(FALSE_BLADE, DOUSE).state
    row = next(s for s in DATA.skills if s.id == FALSE_BLADE)
    assert skill_cards.in_use(state, DATA, row).stat == "presence"


# A plan helps a spell ---------------------------------------------------------------------------------------


def test_d236_a_plan_adds_to_a_cast_and_is_credited_once() -> None:
    sim = outside()
    bare, planned = cast(), cast(plan=ROPE)
    odds = check_preview(sim.state, DATA, planned)
    assert odds.percent == check_preview(sim.state, DATA, bare).percent + PLAN_ADDS
    locked = fix_terms(sim.state, DATA, {}, planned, "I use the rope and the trick")
    assert locked["plan"] == ROPE and locked["difficulty"] == "hard"
    why = reasons(sim.state, DATA, locked).for_you
    assert why.startswith(f"{ROPE} (your plan helps)") and why.count("rope") == 1
    found = check_terms(sim.state, DATA, locked)
    assert sum(n for _, n in preview.parts(sim.state, DATA, found)) + 40 == found.odds.chance
    assert apply_tool(sim, "cast", locked).accepted
    rolled = of(sim.events, "check_resolved")[0]
    assert (rolled["chance"], rolled["plan"], rolled["plan_adds"]) == (odds.percent, ROPE, PLAN_ADDS)


def test_d236_a_plan_named_after_the_odds_were_seen_adds_nothing_and_says_so() -> None:
    sim = outside()
    seen: dict[str, dict[str, Any]] = {}
    fix_terms(sim.state, DATA, seen, cast(), "I trick the door")
    late = fix_terms(sim.state, DATA, seen, cast(plan=ROPE), "I trick the door with the rope")
    assert "plan" not in late
    assert "a new plan adds nothing this turn" in preview_text(sim.state, DATA, late)
    assert check_preview(sim.state, DATA, late) == check_preview(sim.state, DATA, cast())


def test_d236_an_offered_spell_keeps_the_plan_it_was_offered_with() -> None:
    sim = outside()
    sim.state.suggested = [Action(label="Trick the door", check=cast(plan=ROPE, difficulty="hard"))]
    sim.state.odds_shown = [1]
    sim.state.odds_seen = {1: check_preview(sim.state, DATA, cast(plan=ROPE)).percent}
    said = "Trick the door"
    kept = fix_terms(sim.state, DATA, {}, cast(), said)
    assert kept["plan"] == ROPE
    asked = ask_first(sim.state, DATA, kept, said)
    assert asked is not None and offers.SEEN not in asked  # The odds are the ones the scene showed.


def test_d236_a_plan_has_no_digits_for_a_cast_either() -> None:
    done = apply_tool(outside(), "cast", cast(plan="10 feet of rope"))
    assert not done.accepted and "digits" in str(done.reason)


# A warning before a spell is wasted -------------------------------------------------------------------------

ATTACK = {"move": "attack", "stat": "vigor", "target": "f1", "skill": DOUSE}


def blocked(intent: str = "guard") -> Simulation:
    return facing(DOUSE, foe(1, intent), foe(2))


def test_d236_a_typed_spell_at_a_blocking_foe_waits_with_its_price() -> None:
    sim = blocked()
    before, had = sim.state.model_copy(deep=True), len(sim.events)
    held = waits(sim, ATTACK, first=True)
    assert held is not None
    text = preview_text(sim.state, DATA, held)
    assert text.startswith("Foe 1 is blocking, so a Success does nothing. Only a Triumph gets through.")
    assert "It costs 10 mana either way." in text and "Intellect check" in text
    assert sim.state == before and len(sim.events) == had
    assert waits(sim, ATTACK, first=False) is None


@pytest.mark.parametrize(
    ("intent", "change"),
    [
        ("strike", {}),  # Nothing is blocked.
        ("guard", {"target": "f2"}),  # Another foe is.
        ("guard", {"skill": None}),  # Nothing is paid.
        ("guard", {"move": "guard", "target": None, "skill": None}),
        ("guard", {"skill": "no_such_skill"}),  # Its own refusal says why.
        ("guard", {"stat": 7}),
    ],
)
def test_d236_any_other_move_is_made_at_once(intent: str, change: dict[str, Any]) -> None:
    assert waits(blocked(intent), {**ATTACK, **change}, first=True) is None


def test_d236_a_move_picked_as_it_was_listed_was_warned_of_already() -> None:
    sim = blocked()
    sim.state.suggested = [Action(label="Douse it", check={**ATTACK})]
    assert warning(sim.state, sim.rules, ATTACK, "douse it!") == ""
    assert warning(sim.state, sim.rules, ATTACK, "I drench it") != ""


def test_d236_the_session_shows_the_warning_and_rolls_on_go(table: Table) -> None:
    before = table.saved()
    table("begin", "I douse the hound")
    versions = [table.screen()["version"]]
    said = table("tool", "fight_move", json.dumps(ATTACK))
    assert "Preview: Ash Hound is blocking" in said and "Engine check" not in said, said
    shown = table.screen()
    versions.append(shown["version"])
    assert "a Success does nothing" in shown["preview"]["text"] and shown["preview"]["about"]
    assert table.saved() == before
    assert "Engine fight" in table("go")
    versions.append(table.screen()["version"])
    assert len(set(versions)) == 3
    table("abandon")
    assert table.saved() == before


def test_d236_play_in_the_terminal_asks_too(table: Table, tmp_path: Path) -> None:
    move = LLMReply(tool_calls=(ToolCall("t", "fight_move", ATTACK),))
    prose = LLMReply(text=scene("Water breaks over the hound, and it shakes its hide dry."))
    acts = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": [GUARD, TALK, PLAIN]}),))
    argv = ["play", "--db", str(table.db), "--config", str(tmp_path / "none.toml")]
    client = MockClient([move, move, prose, acts, *narration()])
    table.turn(scene())
    with Database.open(table.db) as db:  # The first hound means to block next.
        tid = db.latest_timeline() or ""
        block = [("foe_turns", {"foe": "f1", "intent": "guard"})]
        db.commit_events(tid, db.last_turn(tid), block, db.rng_state(tid))
    lines = ["I douse the hound", "n", "I douse the hound", "y", "/quit"]
    table.capsys.readouterr()
    assert main(argv, ask=scripted(lines), client=client) == 0
    out = " ".join(table.capsys.readouterr().out.split())
    assert out.count("so a Success does nothing") == 2 and "You back off" in out
    assert "Water breaks over the hound" in out


# A friend turned on -----------------------------------------------------------------------------------------


def test_d236_somebody_turned_on_does_not_help_as_a_friend() -> None:
    sim = meet("friendly")
    assert trust.ask_bonus(sim.state, "Tam") == [("Tam is friendly", 5)]
    ask = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "time", "asks": "Tam"}
    data = sim.rules.data
    odds = [check_preview(sim.state, data, {**ask, **m}).percent for m in ({}, {"turned_on": True})]
    assert odds[0] - odds[1] == 5
    deed(sim, "slight", "You called them a liar before the whole inn")
    assert who(sim).disposition == "friendly" and trust.ask_bonus(sim.state, "Tam") == []
    sim = next_day(sim)
    deed(sim, "help", "You pulled them out of the river")
    assert trust.ask_bonus(sim.state, "Tam") != []


def test_d236_a_person_who_is_wary_stays_so_when_turned_on() -> None:
    sim = meet("wary")
    assert trust.ask_bonus(sim.state, "Tam", turned=True) == [("Tam is wary", -5)]


# Small words ------------------------------------------------------------------------------------------------


def test_d236_calming_a_foe_does_not_read_as_hurting_it(force: Any) -> None:
    sim = facing(None, foe(1), foe(2))
    fight = sim.state.fight
    assert fight is not None
    had = fight.foes[0].hp
    force(Outcome.SUCCESS)
    done = apply_tool(sim, "fight_move", {"move": "settle", "target": "f1", "stat": "presence"})
    told = next(line for line in ledger_lines(sim.events) if "wavers" in line)
    row = of(sim.events, "foe_settled")[0]
    assert told == f"Foe 1 wavers: {row['damage']} of the {had} it takes to calm it"
    assert "unhurt" in done.data["summary"] and "loses" not in told


def test_d236_a_storys_standing_says_what_the_character_did(monkeypatch: pytest.MonkeyPatch) -> None:
    said: list[str] = []
    monkeypatch.setattr(arcs, "run_effects", lambda sim, e, cause, reason, **_: said.append(reason))
    ways = tuple(
        BeatWay(id=i, text="x", after=after, effects=BeatEffects())
        for i, after in (("a", "You spared the ferryman, and the town woke."), ("b", "The bell rang."))
    )
    sim = meet()
    story = type("Story", (), {"id": "s", "name": "The Ferry"})()
    step = type("Step", (), {"id": "b", "on_done": BeatEffects(), "ways": ways})()
    for way in "ab":
        arcs.close(sim, story, step, "done", "x", way)
    assert said[1::2] == ["you spared the ferryman", "The bell rang"]


def test_d236_a_thread_is_named_in_whole_sentences() -> None:
    def named(text: str) -> str:
        return threads._name(Hook(id=1, description=text, due_condition="soon", turn=1))

    long = "You said you would carry the letter to the miller's sister before the first snow of the winter."
    assert named(f"{long} She waits.") == long[:-1]
    assert named("Ann waits at the ferry") == "Ann waits at the ferry"
    assert named("Ann waits. The ferry is late.") == "Ann waits. The ferry is late"


def test_d236_a_rest_with_nothing_to_heal_has_no_zero() -> None:
    rest = {"kind": "heal", "amount": 0, "source": "rest", "reason": "and all night"}
    assert ledger_lines([("effect_applied", rest)]) == ["You rested. You had no HP to get back."]
    assert ledger_lines([("effect_applied", {**rest, "amount": 9})]) == ["+9 HP (and all night)"]


def test_d236_a_spell_that_only_fools_people_forces_no_door() -> None:
    for skill, fools in ((BOTH, True), (DOUSE, False)):
        said = str(skill_cards.skill_card(outside(skill).state, DATA, skill))
        assert ("to force open a door" in said) is not fools and ("trick someone" in said) is fools


def test_d236_what_was_sent_reads_as_the_choice_does() -> None:
    page = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
    assert "send(message, go, o.label)" in page
