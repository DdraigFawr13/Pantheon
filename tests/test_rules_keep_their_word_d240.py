"""MF13.S3 (D-240): rules that keep their word, from the ordinary fighter's playtest. No foe strikes in the
first exchange after an ambush, the player names every foe a skill goes on to, a spell with no roll leaves the
turn's check open, and nobody new has the first name of somebody known."""

import json
import re
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import combat, effects, first_names, own, written
from pantheon.engine.checks import Outcome
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, Hook, Npc
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, tool_definitions
from pantheon.llm.client import LLMReply
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import OPEN_CHECK_PROMPT, take_turn
from pantheon.storage.db import Database
from pantheon.ui.cli.fight_cards import NONE_ATTACKS, fight_card
from tests.conftest import WORLD
from tests.engine.own.test_iron import magnetise
from tests.engine.test_casting import SKILLS, fight, held, refused, shows
from tests.engine.test_magic import DATA, HOUND, WOLF, force, move, of
from tests.engine.test_own import CANON, awake, facing
from tests.engine.test_talent_days_d197 import held as knowing
from tests.engine.test_talent_days_d197 import hold
from tests.narrator.test_loop import PROSE, SUGGEST, MockClient, call, tools
from tests.test_session import SUGGEST as SUGGESTED
from tests.test_session import Game
from tests.test_use_with_no_roll import CLIMB, EDGE, RUNE, game, pending

__all__ = ["force", "game"]  # Fixtures.

S, TRIUMPH, FAIL = Outcome.SUCCESS, Outcome.TRIUMPH, Outcome.FAILURE
THREE = (HOUND, WOLF, {**HOUND, "name": "Third Hound"})
GALE = "burning_gale"
EASY = {**CLIMB, "difficulty": "routine"}


def struck(done: dict[str, Any]) -> list[str]:
    """The foes a move hit, without what burning does as the exchange ends."""
    return [p["foe"] for p in of(done["events"], "foe_hit") if p.get("source") != "burning"]


def card_text(sim: Simulation, **check: Any) -> str:
    card = fight_card(sim.state, CANON, {"stat": "intellect", **check})
    assert card is not None
    return json.dumps(card)


def field(tool: str, name: str) -> str:
    """What the narrator reads of one field of a tool."""
    schema = next(d["input_schema"] for d in tool_definitions(DATA) if d["name"] == tool)
    return str(schema["properties"][name]["description"])


# An ambush --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("args", [{"move": "attack", "target": "f1"}, {"move": "guard"}, {"move": "flee"}])
def test_d240_no_foe_strikes_in_the_first_exchange_after_an_ambush(force: Any, args: dict[str, Any]) -> None:
    force(FAIL)
    seen = fight(held(), "strike", "strike")
    assert move(seen, **args)["result"]["damage"] > 0  # The same move in a fight that is no ambush.
    sim = fight(held(), "strike", "strike", ambush=True)
    first = move(sim, **args)["result"]
    assert first["damage"] == 0 and "none strikes back" in first["summary"]
    shows(sim, "strike", "strike")
    second = move(sim, **args)["result"]
    assert second["damage"] > 0 and "none strikes back" not in second["summary"]


def test_d240_an_ambush_is_told_before_the_move_and_on_its_card() -> None:
    sim = fight(held(), "strike", "strike", ambush=True)
    assert "no foe strikes in the first exchange" in field("start_fight", "ambush")
    assert combat.CAUGHT in due_material(sim.state, WORLD)
    blow = {"move": "attack", "target": "f1"}
    text = card_text(sim, **blow)
    assert text.count(NONE_ATTACKS) == 3 and "still attack" not in text  # In each row.
    assert "does no damage" not in text and "can't attack you" not in text
    move(sim, move="guard")
    shows(sim, "strike", "strike")
    assert combat.CAUGHT not in due_material(sim.state, WORLD) and "still attack" in card_text(sim, **blow)


def test_d240_start_fight_answers_that_the_ambush_is_free_of_blows() -> None:
    args = {"foes": [HOUND], "reason": "unseen"}
    assert "none strikes" in apply_tool(held(), "start_fight", {**args, "ambush": True}).data["note"]
    assert "note" not in apply_tool(held(), "start_fight", args).data


# The second target ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("also", [[], ["f3"]])
def test_d240_a_bolt_goes_on_to_the_foe_the_player_named(force: Any, also: list[str]) -> None:
    sim = fight(held(GALE), "strike", "strike", "strike", foes=THREE)
    text = card_text(sim, move="attack", target="f1", skill=GALE, also=also)
    force(S)
    done = move(sim, move="attack", target="f1", skill=GALE, also=also)
    assert struck(done) == ["f1", *(also or ["f2"])]
    other, missed = ("Third Hound", WOLF["name"]) if also else (WOLF["name"], "Third Hound")
    assert re.search(f"{other} loses [0-9]", text)  # The card says the same foes.
    assert not re.search(f"{missed} loses [0-9]", text)


def test_d240_the_held_spell_of_turn_139_hits_both_foes_named(force: Any) -> None:
    sim = knowing("spell_in_hand", GALE)
    assert apply_tool(sim, "cast", hold(sim, GALE)).accepted
    sim = fight(sim, "strike", "strike", "strike", foes=THREE)
    force(S)
    done = move(sim, move="attack", target="f2", also=["f3"], skill=GALE, talent=True)
    assert struck(done) == ["f2", "f3"]


@pytest.mark.parametrize(
    ("skill", "ready"),
    [("jumping_spark", "burning"), ("tie_together", ""), ("clash_together", ""), ("knock_together", "")],
)
def test_d240_what_spreads_ties_jumps_or_throws_goes_to_the_named_foe(
    force: Any, skill: str, ready: str
) -> None:
    def marks(also: list[str]) -> tuple[bool, bool]:
        """Whether f2 and f3 are changed by the skill, their extra Bolt hit aside."""
        sim = fight(held(skill), "strike", "strike", "strike", foes=THREE)
        up = sim.state.fight
        assert up is not None
        up.foes[0].conditions = {ready: 2} if ready else {}
        if skill == "clash_together":  # A chain jumps to a foe with a condition.
            up.foes[1].conditions, up.foes[2].conditions = {"slowed": 3}, {"slowed": 3}
        was = [f.model_copy(deep=True) for f in up.foes]
        force(S)
        done = move(sim, move="attack", target="f1", skill=skill, also=also)
        tie = [i for p in of(done["events"], "tie_changed") for i in (p["tie"] or {"foes": []})["foes"]]
        now = sim.state.fight.foes if sim.state.fight is not None else up.foes
        changed = [
            f.hp < w.hp or f.id in tie or set(f.conditions) > set(w.conditions)
            for f, w in zip(now, was, strict=True)
        ]
        return changed[1], changed[2]

    assert marks([])[0] and marks(["f3"])[1]
    if combat.further_targets(held(skill).state, DATA, SKILLS[skill]) == 1:
        assert marks([]) == (True, False) and marks(["f3"]) == (False, True)


@pytest.mark.parametrize("also", [[], ["f3"]])
def test_d240_a_paths_own_rule_goes_on_to_the_named_foe(force: Any, also: list[str]) -> None:
    named = also or ["f2"]
    cleaving = facing("cleave", foes=THREE)
    assert cleaving.state.fight is not None
    cleaving.state.fight.foes[0].hp = 1
    pulling = magnetise(facing("pull_in", foes=THREE), "f1", "f2", "f3")
    missing = fight(knowing("second_target", "water_lash"), "strike", "strike", "strike", foes=THREE)
    force(S)
    for sim, skill in ((cleaving, "cleave"), (pulling, "pull_in")):
        done = move(sim, move="attack", target="f1", skill=skill, also=also)
        assert [f for f in struck(done) if f != "f1"] == named, skill
    force(FAIL)
    assert struck(move(missing, move="attack", target="f1", skill="water_lash", also=also)) == named
    assert "goes on to no foe" in refused(
        missing, move="attack", target="f1", skill="water_lash", also=["f3"]
    )


def test_d240_a_chain_jumps_to_the_named_foe_first() -> None:
    sim = fight(held("clash_together"), "strike", "strike", "strike", foes=THREE)
    up = sim.state.fight
    assert up is not None
    for foe in up.foes:
        foe.conditions = {"slowed": 3}
    chain = next(a for a in effects.active(sim.state, DATA, SKILLS["clash_together"]) if a.kind == "chain")
    acts = [replace(chain, params={"foes": 1})]
    for named, jumps in (((), "f2"), (("f3",), "f3")):
        assert [f.id for f, _ in effects.chain_targets(up, up.foes[0], acts, named)] == [jumps]


def test_d240_a_bind_that_reaches_more_holds_the_named_foe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(combat, "extra_count", lambda *_: 1)
    skill = next(s for s in DATA.skills if s.form == "bind" and not s.effects)
    sim = fight(held(skill.id), "strike", "strike", "strike", foes=THREE)
    assert combat.further_targets(sim.state, DATA, skill) == 1
    sim.also = ("f3",)
    before = len(sim.events)
    combat._cast(sim, "f1", S, skill)
    assert [p["foe"] for k, p in sim.events[before:] if k == "condition_applied"] == ["f1", "f3"]


def test_d240_a_triumphs_spare_hit_carries_to_the_named_foe(force: Any) -> None:
    sim = fight(held("split_beam"), "strike", "strike", "strike", foes=THREE)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 1
    sim.also = ("f3",)
    felled = sim.state.fight.foes[0]
    sim.emit("foe_hit", {"foe": "f1", "name": felled.name, "hits": 1, "damage": 1, "left": 0})
    before = len(sim.events)
    combat._carry(sim, felled, 1)
    assert struck({"events": sim.events[before:]}) == ["f3"]


def test_d240_also_is_refused_before_anything_is_spent() -> None:
    sim = fight(held(GALE, "cold_wave"), "strike", "strike", "strike", foes=THREE)
    bolt = {"move": "attack", "target": "f1", "skill": GALE}
    for ids in (["f9"], ["f1"], ["f2", "f2"]):
        assert "other foes within reach, each once: ['f2', 'f3']" in refused(sim, **bolt, also=ids)
    assert "goes on to 1 more foe: name at most 1" in refused(sim, **bolt, also=["f2", "f3"])
    assert "attack with no skill goes on to no foe" in refused(sim, move="attack", target="f1", also=["f2"])
    long = {"move": "attack", "target": "f1", "skill": "cold_wave", "long": "begin"}
    assert "reaches every foe" in refused(sim, **long, also=["f2"])
    assert "attack or a cast" in refused(sim, move="item", item="healing_tonic", also=["f2"])


def test_d240_a_choice_after_the_roll_keeps_the_foe_named_before_it(force: Any) -> None:
    from pantheon.engine import answers

    sim = fight(held(GALE), "strike", "strike", "strike", foes=THREE)
    sim.also = ("f3",)
    answers.ask(sim, SKILLS[GALE], "f1", S, None, len(sim.events), "intellect")
    kept = answers.asked(sim.state)
    assert kept is not None and kept.also == ("f3",) and kept.stat == "intellect"
    sim.state.fight.own_words[answers.ASKED] = f"{GALE}|f1|success||intellect"  # type: ignore[union-attr]
    old = answers.asked(sim.state)
    assert old is not None and old.also == ()  # A save from before.


def test_d240_the_answer_to_a_choice_goes_on_to_the_foe_named_with_the_attack(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(combat, "extra_count", lambda *_: 1)  # As a Talent gives.
    sim = fight(awake("breathe_fire"), "strike", "strike", "strike", foes=THREE)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 1
    force(TRIUMPH)
    fire = {"move": "attack", "target": "f1", "skill": "breathe_fire"}
    asked = move(sim, **fire, also=["f3"])
    assert not struck(asked)
    sim.also = ()  # The answer is a call of its own.
    assert set(struck(move(sim, **fire, choice=asked["result"]["choose"][0]))) == {"f1", "f3"}


def test_d240_a_further_target_is_counted_as_the_rules_pick_it() -> None:
    state = held().state
    reach = {
        s: combat.further_targets(state, DATA, SKILLS[s])
        for s in (
            GALE,
            "iron_hail",
            "tie_together",
            "jumping_spark",
            "knock_together",
            "ember_dart",
            "kindle",
        )
        if s in SKILLS
    }
    assert reach[GALE] == 1 and reach["iron_hail"] == 2 and reach["tie_together"] == 1
    assert reach["jumping_spark"] == 1 and reach["knock_together"] == 1
    assert combat.further_targets(state, DATA, None) == 0


# The whole move ---------------------------------------------------------------------------------------------


def test_d240_a_spell_held_leaves_the_check_open_in_the_session(game: Game) -> None:
    assert game("abandon")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        events: list[Any] = [
            ("talent_swapped", {"from": "", "to": "spell_in_hand"}),
            ("skill_gained", {"skill": GALE, "rank": 1, "rarity": "uncommon"}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert game("begin", "I hold a Burning Gale, then climb")[0] == 0
    holding = {"skill": GALE, "purpose": "hold", "target": "self", "stat": "vigor", "challenge_tier": 0}
    code, out = game("tool", "cast", json.dumps(holding))
    assert code == 0 and "is cast and held" in out, out
    code, out = game("tool", "request_check", json.dumps(CLIMB))
    assert code == 0 and "Preview: " in out and "Agility +" in out, out
    assert game("go")[0] == 0
    assert [c["name"] for c in pending(game)["calls"]] == ["cast", "request_check"]
    assert "<<CHECK>>" in game.narrate("The fire folds into my palm. The wall waits.")[1]  # It rolled.
    assert game.narrate("The fire folds into my palm.\n\n<<CHECK>>\n\nThe wall is behind me.")[0] == 0
    assert game("tool", "suggest_actions", SUGGESTED)[0] == 0
    assert game("commit")[0] == 0
    state = game.state()[0]
    assert state.held_spell == GALE and state.checks_made == 1


def test_d240_two_named_foes_are_played_to_a_saved_turn(game: Game) -> None:
    assert game("abandon")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        sim.emit("skill_gained", {"skill": GALE, "rank": 1, "rarity": "uncommon"})
        assert apply_tool(sim, "start_fight", {"foes": list(THREE), "reason": "they come"}).accepted
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())
    code, out = game("begin", "I burn the first and the third hound")
    assert code == 0, out
    act = {"move": "attack", "stat": "intellect", "target": "f1", "skill": GALE, "also": ["f3"]}
    code, out = game("tool", "fight_move", json.dumps(act))
    assert code == 0 and "Third Hound" in out, out
    assert "<<CHECK>>" in game.narrate("The gale takes two of them.")[1]
    assert game.narrate("The gale rolls out.\n\n<<CHECK>>\n\nAsh settles.")[0] == 0
    assert game("tool", "suggest_actions", SUGGESTED)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    with Database.open(game.db) as db:
        hits = [e["payload"] for e in db.events(tid) if e["type"] == "foe_hit"]
    assert [p["foe"] for p in hits if p.get("source") != "burning"] == ["f1", "f3"]


def test_d240_a_new_weave_may_follow_a_use_with_no_roll(game: Game) -> None:
    """The weave is the turn's first check, though not its first call."""
    grow = {"affinity": "tide", "value": 30, "tenths": 0, "rank": 2, "reason": "shard", "day": 0, "grown": 0}
    assert game("abandon")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        events: list[Any] = [
            ("affinity_value_changed", grow),
            ("skill_gained", {"skill": "y_douse", "rank": 1, "rarity": "common"}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert game("begin", "I draw the rune, then douse the door and drag it down")[0] == 0
    assert game("tool", "cast", json.dumps(RUNE))[0] == 0
    weave = {"skill": "y_douse", "weave": ["tide_undertow"], "purpose": "open", "target": "the door"}
    code, out = game("tool", "cast", json.dumps({**weave, "stat": "intellect", "challenge_tier": 1}))
    assert code == 0 and "Douse + Undertow" in out and "first check" not in out, out
    assert game("go")[0] == 0
    assert [c["name"] for c in pending(game)["calls"]] == ["cast", "cast"]


def played(replies: list[LLMReply], **more: Any) -> tuple[Any, MockClient, Simulation]:
    sim, client = awake(EDGE), MockClient(replies)
    done = take_turn(
        client, WORLD, CANON, sim.state, sim.rng.state(), [], "I draw it, then climb.", 1, **more
    )
    return done, client, sim


def kinds(done: Any) -> list[str]:
    return [k for k, _ in done.events if k in ("skill_spent", "check_resolved")]


def test_d240_the_api_loop_asks_for_the_check_a_spell_with_no_roll_left_open() -> None:
    use, climb = tools(call("cast", **RUNE)), tools(call("request_check", turn=1, **EASY))
    done, client, _ = played([use, climb, LLMReply(text=PROSE), SUGGEST], locks={})
    assert kinds(done) == ["skill_spent", "check_resolved"] and not done.is_fallback
    assert OPEN_CHECK_PROMPT in str(client.calls[1]["messages"][-1]["content"])
    prose = str(client.calls[2]["messages"])
    assert "weapon" in prose and OPEN_CHECK_PROMPT not in prose
    none = LLMReply(text="NONE")
    done, client, _ = played([use, none, LLMReply(text=PROSE), SUGGEST], locks={})
    assert kinds(done) == ["skill_spent"] and len(client.calls) == 4 and not done.is_fallback


def test_d240_a_hard_check_after_the_spell_waits_and_both_run_on_a_yes() -> None:
    both = tools(call("cast", **RUNE), call("request_check", **CLIMB))
    waits, client, sim = played([both], locks={})
    assert waits.preview["difficulty"] == "hard" and waits.first == [("cast", RUNE)]
    assert waits.events == [] and len(client.calls) == 1
    assert waits.state.mana < sim.state.mana and own.lasting(waits.state, DATA)  # For the odds.
    replies = [LLMReply(text=PROSE), SUGGEST]
    more = {"locks": {}, "chosen_check": waits.preview, "previewed": True, "first": waits.first}
    done, client, _ = played(replies, **more)
    assert kinds(done) == ["skill_spent", "check_resolved"] and done.preview is None
    asked = str(client.calls[0]["messages"])
    assert "Before the check, with no dice" in asked and "weapon" in asked


# First names ------------------------------------------------------------------------------------------------


def met(sim: Simulation, name: str, role: str = "rifter") -> str:
    done = apply_tool(sim, "introduce_npc", {"name": name, "role": role, "tier": 1, "disposition": "neutral"})
    return "" if done.accepted else done.reason or ""


def known(*people: tuple[str, str]) -> GameState:
    state = held().state
    state.npcs += [
        Npc(id=f"p{n}", name=name, role=role, tier=1, disposition="neutral", turn=0, trust=0)
        for n, (name, role) in enumerate(people)
    ]
    return state


def test_d240_nobody_new_has_the_first_name_of_somebody_known() -> None:
    sim = held()
    assert not met(sim, "Wenna Orrick")
    assert "Wenna is the first name of Wenna Orrick, who is known" in met(sim, "Old Wenna Coyle")
    assert "already known" in met(sim, "Wenna Orrick")
    assert "Corwin is the first name of Corwin Lusk" in met(sim, "Corwin Tash")  # Canon keeps the name.
    assert "the player's character" in met(sim, f"{sim.state.name.split()[0]} Vane")
    assert not met(sim, "Wennard Coyle")


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (("Captain Hale", "captain"), ("Captain Dorn", "captain")),
        (("The Toll Clerk", "toll clerk"), ("Toll Guard", "toll guard")),
        (("Sister Ember", "nun"), ("Sister Ash", "nun")),
    ],
)
def test_d240_a_title_or_a_role_is_no_first_name(first: tuple[str, str], second: tuple[str, str]) -> None:
    sim = held()
    assert not met(sim, *first) and not met(sim, *second)


def test_d240_canon_and_somebody_the_story_has_named_are_still_met() -> None:
    sim = held()
    sim.state.npcs = known(("Corwin Tash", "smuggler")).npcs
    assert not met(sim, "Corwin Lusk")
    told = Hook(id=99, turn=0, description="Corwin Vey owes the ferry.", due_condition="x")
    sim.state.hooks.append(told)
    assert not met(sim, "Corwin Vey")


def test_d240_prose_gives_nobody_new_a_known_first_name() -> None:
    state = known(("Wenna Orrick", "rifter"), ("Tam", "boy"))

    def wrong(prose: str, *told: str) -> list[str]:
        return first_names.doubled(state, DATA, prose, told)

    assert "Wenna Coyle has the first name of Wenna Orrick" in wrong("Wenna Coyle eats bread.")[0]
    assert len(wrong("Wenna Coyle eats. Wenna Coyle's bread is good.")) == 1
    for fine in ("Wenna Orrick's lamp.", "Then Wenna. Bram goes.", "Wenna eats.", "Tam Weller nods."):
        assert wrong(fine) == []
    assert wrong("Wenna Coyle eats.", "You met Wenna Coyle at the stall.") == []  # A save from before.


def test_d240_the_narrator_hears_the_names_in_use_and_both_ways_of_play_refuse_one(
    game: Game,
) -> None:
    assert "Never the first name of somebody known" in field("introduce_npc", "name")
    line = first_names.line(known(("Wenna Orrick", "rifter")), DATA)
    assert "Wenna" in line and "Corwin" in line
    assert line in due_material(known(("Wenna Orrick", "rifter")), WORLD)

    rival = DATA.rival
    assert rival is not None
    bad = f"{PROSE} {rival.name.split()[0]} Coyle eats a piece of bread."
    out = game.narrate(bad)[1]
    assert "has the first name of" in out
    assert "Prose accepted" in game.narrate(PROSE)[1]
    sim = awake(EDGE)
    assert not met(sim, "Wenna Orrick")
    replies = [
        LLMReply(text="NONE"),
        LLMReply(text=f"{PROSE} Wenna Coyle waves."),
        LLMReply(text=PROSE),
        SUGGEST,
    ]
    client = MockClient(replies)
    done = take_turn(client, WORLD, CANON, sim.state, sim.rng.state(), [], "I wait.", 1, locks={})
    assert done.narration.startswith(PROSE) and "Coyle" not in done.narration


def test_d240_word_comes_only_of_people_whose_first_name_is_free() -> None:
    everyone = [first_names.first_name(p.name).capitalize() for p in DATA.written_people]
    sim = held()
    sim.state.level = 90
    assert written._next(sim) is not None
    sim.state.npcs = known(*((f"{name} Vane", "rifter") for name in everyone)).npcs
    assert written._next(sim) is None
