"""MF14.S1 (D-242) and MF18.S10 (D-259): a scene keeps its word. A check is compared only with the idea it is,
a plan is credited only when it helped, a spell is offered at the modifier it will roll with, and a bad chance
alone never stops the game."""

import json
import re
from typing import Any

import pytest

from pantheon.engine import checks, offers, preview
from pantheon.engine.state import Action, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview, check_said, tool_definitions, used_already
from pantheon.llm.client import LLMReply
from pantheon.narrator.loop import take_turn
from tests.conftest import WORLD
from tests.engine.test_magic import DATA as MAGIC
from tests.engine.test_magic import character, fight
from tests.engine.test_magic_outside import meet
from tests.narrator.test_loop import PROSE, SUGGEST, MockClient, call, tools
from tests.test_rolls_keep_their_word import DATA, ROPE, RULES, fresh
from tests.test_rolls_keep_their_word import game as game  # A fixture.
from tests.test_session import Game


def check(stat: str, difficulty: str = "routine", tier: int = 1, **more: Any) -> dict[str, Any]:
    return {"stat": stat, "difficulty": difficulty, "challenge_tier": tier, "stakes": "time", **more}


CLIMB = {"label": "Climb the wall", "check": check("agility")}
TALK = {"label": "Talk the clerk round", "check": check("presence")}
BLUFF = {"label": "Bluff the sergeant", "check": check("presence", "hard")}
WAIT = {"label": "Wait for dark", "cost": "the trail goes cold"}


def scene(*ways: dict[str, Any]) -> Simulation:
    """A scene that has just printed the odds of these approaches, for somebody good at them."""
    _, sim = fresh()
    sim.state.stats |= {"agility": 50, "presence": 60}
    sim.emit("actions_suggested", {"actions": [Action(**w).model_dump() for w in ways]})
    sim.emit("odds_shown", preview.shown_event(sim.state, DATA, [*range(1, len(ways) + 1)]))
    return sim


def odds(state: GameState, asked: dict[str, Any]) -> int:
    return check_preview(state, DATA, asked).percent


def ask(sim: Simulation, asked: dict[str, Any], said: str) -> dict[str, Any] | None:
    return preview.ask_first(sim.state, DATA, asked, said)


# A lower modifier, compared with the same idea ----------------------------------------------------------


def weaker(sim: Simulation, stat: str) -> None:
    """Something since the scene made the character worse at it."""
    sim.state.stats[stat] = 20


def test_nar08_a_check_is_never_compared_with_an_unrelated_offer() -> None:
    """As twice in the long voice test (`eval-2026-12-25-m.md`): a Presence move, Agility on offer."""
    sim = scene(CLIMB, WAIT)
    weaker(sim, "agility")
    card = ask(sim, check("presence"), "I beg her to open the gate")
    assert card is None


def test_nar08_nor_with_another_idea_on_the_same_stat() -> None:
    """Turn 39 of the rule bender: 35 in 100 "worse than" what was shown for asking somebody else."""
    sim = scene(TALK, WAIT)
    weaker(sim, "presence")
    assert preview.lower_than(sim.state, DATA, check("presence"), "I ask the duke himself") is None


def test_nar08_the_idea_a_move_names_is_compared_in_the_players_words_or_the_narrators() -> None:
    sim, plain = scene(CLIMB, TALK), check("agility")
    was = checks.signed(sum(n for _, n in sim.state.mods_seen[1]))
    weaker(sim, "agility")
    now = preview.modifier(sim.state, DATA, plain)
    for asked, said in ((plain, CLIMB["label"]), ({**plain, "idea": "climb the wall."}, "Up I go")):
        card = ask(sim, asked, said)
        assert card is not None
        told = f"Your modifier was {was} when the scene offered this. It is {checks.signed(now.total or 0)} "
        assert card[offers.SEEN].startswith(f"{told}now (") and "Agility" in card[offers.SEEN]
        assert card[offers.SEEN] in preview.preview_text(sim.state, DATA, card)
    assert preview.lower_than(sim.state, DATA, plain, "Up I go") is None


def test_nar08_an_idea_made_harder_by_what_the_player_added_asks_and_says_so() -> None:
    sim = scene(CLIMB, TALK)
    card = ask(sim, check("agility", "hard"), "Climb the wall, but blindfold")
    assert card is not None and offers.SEEN not in card
    assert "What you added makes this something else than the scene offered." in preview.preview_text(
        sim.state, DATA, card
    )


def test_nar08_of_two_ideas_that_begin_alike_the_longer_one_is_meant() -> None:
    longer = {"label": "Climb the wall with the rope", "check": check("agility", "hard")}
    state = scene(CLIMB, longer).state
    for said, n in (("Climb the wall with the rope, now", 2), ("Climb the wall", 1), ("Climb", None)):
        idea = offers.idea_of(state, longer["check"], said)
        assert (idea.n if idea else None) == n


def test_eng02_an_idea_nobody_showed_is_refused() -> None:
    sim = scene(CLIMB, WAIT)
    with pytest.raises(Rejected, match="word for word: Climb the wall; or leave it out"):
        check_said(sim.state, DATA, "I dig", {**check("agility"), "idea": "Wait for dark"})
    with pytest.raises(Rejected, match="marked nothing that rolls"):
        check_said(fresh()[0], DATA, "I dig", {**check("agility"), "idea": "Climb the wall"})
    check_said(sim.state, DATA, "I go up", {**check("agility"), "idea": "Climb the wall"})


# After a back off -------------------------------------------------------------------------------------------


def test_d050_an_idea_the_scene_showed_keeps_its_odds_after_another_was_tried() -> None:
    """Turn 47 of the rule bender: an idea shown at 60 came back at 20, on another person's Tier."""
    sim, seen = scene(TALK, WAIT), {}
    haggle = preview.fix_terms(sim.state, DATA, seen, check("presence", "severe", 3), "I haggle with Pell")
    assert haggle["difficulty"] == "severe"
    mine = {**check("presence"), "idea": TALK["label"]}
    kept = preview.fix_terms(sim.state, DATA, seen, mine, "I have a word with the clerk")
    assert odds(sim.state, kept) == sim.state.odds_seen[1] and not offers.same_try(kept)
    # A move that is no idea of the scene still can't shop for odds.
    again = preview.fix_terms(sim.state, DATA, seen, check("presence"), "I beg Pell")
    assert (again["difficulty"], again["challenge_tier"]) == ("severe", 3)


def test_d050_an_idea_cannot_be_shopped_for_either() -> None:
    sim = scene(BLUFF, WAIT)
    easier = {**check("presence", **ROPE), "idea": BLUFF["label"]}
    seen: dict[str, dict[str, Any]] = {}
    preview.fix_terms(sim.state, DATA, seen, check("presence", "severe"), "I threaten him")
    kept = preview.fix_terms(sim.state, DATA, seen, easier, "I bluff")
    assert kept["difficulty"] == "hard" and "plan" not in kept
    assert offers.same_try(kept) == "Rewording it doesn't make it easier."
    # Its own first preview this turn stands too, with the plan it had.
    seen = {}
    first = preview.fix_terms(sim.state, DATA, seen, easier, "I bluff")
    assert first["difficulty"] == "routine" and first["plan"] == ROPE["plan"]
    again = {**check("presence", "hard", 2), "idea": BLUFF["label"]}
    assert preview.fix_terms(sim.state, DATA, seen, again, "I bluff")["difficulty"] == "routine"


def test_nar08_the_session_keeps_an_ideas_odds_after_a_back_off(game: Game) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("She could talk to him <<ODDS 1>>, climb <<ODDS 2>>, or wait <<ODDS 3>>.")
    assert game("tool", "suggest_actions", json.dumps({"actions": [TALK, CLIMB, WAIT]}))[0] == 0
    assert game("commit")[0] == 0
    seen = game.state()[0].odds_seen[1]
    game("begin", "I threaten the reeve")
    _, out = game("tool", "request_check", json.dumps(check("presence", "severe", 3)))
    assert "Preview: " in out and "severe" not in out.split("Preview: ")[1].lower()
    assert game("abandon")[0] == 0
    game("begin", "Talk the clerk round, gently")
    _, out = game("tool", "request_check", json.dumps(TALK["check"]))
    assert "Engine check" in out and "Preview" not in out  # Its own odds, so it rolls at once.
    assert f'"chance": {seen}' in out


# A plan's credit --------------------------------------------------------------------------------------------


def credited(sim: Simulation, asked: dict[str, Any], said: str) -> bool:
    """Whether the plan is credited with having made the check easier (`without_plan` harder)."""
    fixed = preview.fix_terms(sim.state, DATA, {}, asked, said)
    more = checks.PLAN_ADDS if offers.adds(fixed) else 0  # MF14.S2: what it adds when it did not.
    assert odds(sim.state, fixed) == odds(sim.state, asked) + more
    return "plan" in fixed and not offers.adds(fixed)


def test_nar08_a_plan_that_left_the_shown_odds_alone_gets_no_credit() -> None:
    """Ten of the rule bender's seventeen: routine on offer, and "routine instead of hard" on the card. Since
    MF14.S2 it adds to the odds instead (`test_plan_and_price_d242.py`)."""
    sim, plan = scene(TALK, WAIT), check("presence", **ROPE)
    assert not credited(sim, plan, "Talk the clerk round, with the rope")
    assert not credited(sim, {**plan, "idea": TALK["label"]}, "I show him the rope")
    assert not credited(sim, plan, "I show him the rope")  # The narrator did not say which idea it is.


def test_nar08_a_plan_that_moved_the_odds_keeps_its_credit() -> None:
    plan = check("presence", **ROPE)
    assert credited(scene(BLUFF, WAIT), {**plan, "idea": BLUFF["label"]}, "I show him the rope")
    assert credited(scene(CLIMB, WAIT), plan, "I show him the rope")  # Nothing on this stat was shown.
    offered = {"label": "Use the rope", "check": plan}
    assert credited(scene(offered, WAIT), plan, "Use the rope")  # Offered with this very credit.


def test_nar08_a_plan_that_changes_nothing_in_the_sum_gets_no_credit() -> None:
    sim = scene(WAIT)
    hopeless = check("presence", tier=8, approach="force", **ROPE)
    assert odds(sim.state, hopeless) == 0
    assert not credited(sim, hopeless, "I shout at the god")


# When a bad chance stops the game: never by itself ---------------------------------------------------


def test_nar08_a_bad_chance_alone_never_stops_an_idea_the_scene_offered() -> None:
    """The card would give the odds away (D-259)."""
    cliff = {"label": "Jump the gap", "check": check("agility", "heroic", 2)}
    sim = scene(cliff, WAIT)
    assert odds(sim.state, cliff["check"]) < 20
    assert ask(sim, cliff["check"], "Jump the gap") is None


def test_nar08_a_typed_step_of_a_trial_always_shows_its_card() -> None:
    sim = scene(WAIT)
    assert ask(sim, check("agility"), "I jump") is None
    step = {**check("agility"), "trial": True}
    sim.state.stats["agility"] = 200
    with pytest.raises(Rejected):  # Only inside a Trial, where tests/test_trial_d233.py plays it.
        ask(sim, step, "I jump")


@pytest.mark.parametrize("tier", [1, 2])
def test_nar08_an_idea_picked_at_low_odds_rolls_at_once(game: Game, tier: int) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("She could jump <<ODDS 1>>, wait <<ODDS 2>>, or call out <<ODDS 3>>.")
    jump = {"label": "Jump the gap", "check": check("agility", tier=tier)}
    ways = [jump, WAIT, {"label": "Call out"}]
    assert game("tool", "suggest_actions", json.dumps({"actions": ways}))[0] == 0
    assert game("commit")[0] == 0
    code, out = game("begin", "--option", "1")
    assert code == 0 and "Preview" not in out and "Engine check" in out


def test_nar08_the_api_loop_asks_for_what_no_scene_showed_too() -> None:
    sim = scene(WAIT)
    hard = check("agility", "hard", sign="the far edge was wet")
    client = MockClient([tools(call("request_check", **hard))])
    done = take_turn(client, WORLD, RULES, sim.state, sim.rng.state(), [], "I jump", 3, locks={})
    assert done.preview is not None and done.events == []
    client = MockClient([LLMReply(text=PROSE), SUGGEST])
    more: dict[str, Any] = {"locks": {}, "chosen_check": done.preview, "previewed": True}
    done = take_turn(client, WORLD, RULES, sim.state, sim.rng.state(), [], "I jump", 3, **more)
    assert done.preview is None and any(kind == "check_resolved" for kind, _ in done.events)
    client = MockClient([tools(call("request_check", **hard)), LLMReply(text=PROSE), SUGGEST])
    told = {"told": ["She stopped. The far edge was wet."]}
    done = take_turn(client, WORLD, RULES, sim.state, sim.rng.state(), [], "I jump", 3, locks={}, **told)
    assert done.preview is None and any(kind == "check_resolved" for kind, _ in done.events)


# Spells -----------------------------------------------------------------------------------------------------


def offer(sim: Simulation, **first: Any) -> str:
    """Offer this action beside two plain ones; why it was refused, or nothing."""
    ways = [first, {"label": "Wait", "cost": "time"}, {"label": "Walk away"}]
    return apply_tool(sim, "suggest_actions", {"actions": ways}).reason


QUIET = {"label": "Calm the ferryman with Quiet Word", "check": check("presence", skill="quiet_word")}


def test_nar08_a_spell_is_offered_at_the_odds_its_cast_rolls() -> None:
    """Turn 2 of the phone player: 64 in 100 in the scene, 44 on the card."""
    sim = character("quiet_word")
    meet(sim)
    assert "is cast at its own difficulty for:" in offer(sim, **QUIET)
    assert offer(sim, **QUIET, purpose="persuade", target="Tam") == ""
    stored = sim.state.suggested[0].check
    assert stored is not None and (stored["purpose"], stored["difficulty"]) == ("persuade", "hard")
    cast = {k: stored[k] for k in ("skill", "purpose", "target", "stat", "challenge_tier")}
    shown = check_preview(sim.state, MAGIC, stored)
    assert shown == check_preview(sim.state, MAGIC, cast)
    mana = sim.state.mana
    assert apply_tool(sim, "cast", stored).accepted  # Picked, it is the cast itself.
    rolled = next(p for kind, p in sim.events if kind == "check_resolved")
    assert rolled["chance"] == shown.chance and sim.state.mana == mana - 5


def test_nar08_a_spell_that_does_something_else_says_so() -> None:
    sim = character("quiet_word")
    assert offer(sim, **QUIET, purpose="other") == ""
    stored = sim.state.suggested[0].check
    assert stored is not None and "purpose" not in stored and stored["difficulty"] == "routine"


@pytest.mark.parametrize(
    ("more", "reason"),
    [
        ({"purpose": "persuade"}, "give target"),
        ({"purpose": "open", "target": "a door"}, "cannot serve open"),
        ({"purpose": "persuade", "target": "Nobody"}, "not someone the character knows"),
    ],
)
def test_eng02_an_offered_cast_that_could_not_be_made_is_refused(more: dict[str, Any], reason: str) -> None:
    assert reason in offer(character("quiet_word"), **QUIET, **more)


def test_eng02_purpose_needs_a_skill_and_a_check() -> None:
    sim = character("quiet_word")
    assert "names the skill" in offer(sim, label="Climb", purpose="cross", target="the wall")
    assert "name the skill" in offer(
        sim, label="Climb", check=check("agility"), purpose="cross", target="the wall"
    )


def test_nar08_a_plain_check_offered_in_a_fight_needs_no_purpose() -> None:
    sim = character("quiet_word")
    fight(sim)
    assert offer(sim, **QUIET) == ""


def test_eng02_a_spells_rank_helps_only_its_own_roll() -> None:
    """Turns 11 and 13 of the rule bender: a swap that had worked added 5 to the talking after it."""
    sim = character("quiet_word")
    meet(sim)
    spell = check("presence", skill="quiet_word")
    check_said(sim.state, MAGIC, "I hum at the lock", spell)
    with pytest.raises(Rejected, match="asking someone is not Quiet Word's own roll"):
        check_said(sim.state, MAGIC, "I ask Tam", {**spell, "asks": "Tam"})
    assert "own roll" in offer(sim, label="Ask Tam", check={**spell, "asks": "Tam"}, purpose="other")
    used = used_already([("skill_spent", {"skill": "quiet_word", "purpose": "use"}), ("other", {})])
    with pytest.raises(Rejected, match="has worked already"):
        check_said(sim.state, MAGIC, "I climb through", spell, used)
    cast = {**spell, "purpose": "persuade", "target": "Tam"}
    check_said(sim.state, MAGIC, "I calm Tam", cast, used)  # A cast is always the spell's own roll.


def test_eng02_an_everyday_skill_still_helps_with_asking() -> None:
    sim = character("quiet_word")
    meet(sim)
    sim.state.skills["streetwise"] = 1
    check_said(sim.state, MAGIC, "I ask Tam", check("presence", skill="streetwise", asks="Tam"))


# An offer that leaves something out -------------------------------------------------------------------------


def test_nar08_an_offer_counts_how_the_person_it_names_sees_the_character() -> None:
    """In the long voice test odds fell from 36 to 31 because the offer had left out whom it asks."""
    sim = character("quiet_word")
    meet(sim, "Tam Orrey")
    way = {"label": "Talk Orrey into waiting", "check": check("presence")}
    assert "how Tam Orrey sees the character changes this roll" in offer(sim, **way)
    assert offer(sim, **way, asks_nobody=True) == ""
    assert offer(sim, label=way["label"], check=check("presence", asks="Tam Orrey")) == ""
    assert offer(sim, label="Talk the clerk into waiting", check=check("presence")) == ""
    meet(sim, "Hild Varga", "neutral")  # Somebody neutral changes no odds.
    assert offer(sim, label="Ask Hild to wait", check=check("presence")) == ""


# Odds printed once ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "prose",
    [
        "She could climb <<ODDS 1>>, or wait <<ODDS 2>>.",
        "She could climb (<<ODDS 1>>), or wait (<<ODDS 2>>).",  # Printed "((no roll))" (F9, F14).
        "She could climb ((<<ODDS 1>>)), or wait <<ODDS 2>>.",
        "She could climb [<<ODDS 1>>], or wait ( <<ODDS 2>> ).",
        "She could climb (Agility <<ODDS 1>>), or wait <<ODDS 2>>.",
        "She could climb (Agility likely 72%) <<ODDS 1>>, or wait <<ODDS 2>> (no roll).",
        "She could climb (Agility +4) <<ODDS 1>>, or wait <<ODDS 2>>.",
        "She could climb <<ODDS 1>> (agility 58%), or wait (no roll) <<ODDS 2>>.",
    ],
)
def test_nar04_only_the_engine_prints_odds_and_only_once(prose: str) -> None:
    state = scene(CLIMB, WAIT).state
    text, shown, missing = preview.stamp_odds(prose, state, DATA)
    chance = preview.chance(state, DATA, CLIMB["check"])
    assert text == f"She could climb (Agility {chance}), or wait (no roll)."
    assert (shown, missing) == ([1, 2], [])


def test_nar04_brackets_that_are_the_storys_own_stay() -> None:
    state = scene(CLIMB, WAIT).state
    told = "He nodded (no more than that), then she could (perhaps) climb (or fall <<ODDS 1>>)."
    text, _, _ = preview.stamp_odds(told, state, DATA)
    assert text.startswith("He nodded (no more than that), then she could (perhaps) climb (or fall (Agility")
    text, _, _ = preview.stamp_odds("(She could climb (<<ODDS 1>>)) and rest.", state, DATA)
    assert re.fullmatch(r"\(She could climb \(Agility \+\d+\)\) and rest\.", text)
    assert preview.strip_markers("Wait (no roll), or run (<<ODDS 2>>).") == "Wait, or run."


def test_nar08_the_tools_say_all_this() -> None:
    schemas = {d["name"]: json.dumps(d["input_schema"]) for d in tool_definitions(DATA)}
    assert "word for word as the brief lists it" in schemas["request_check"]
    assert "word for word as the brief lists it" in schemas["cast"]
    assert "one of cast's purposes" in schemas["suggest_actions"]
