"""NAR-01 to NAR-07, OPS-03: the turn loop against MockClient, and the prompt it assembles."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import tasks as tasks_
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.due import mark_due
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, Npc, xp_to_next
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.narrator import lengths
from pantheon.narrator.assemble import _PROMPT, assemble, history_window
from pantheon.narrator.loop import TurnOutcome, _give_up, take_turn
from pantheon.narrator.notices import CHECK_MARKER, check_notice
from pantheon.narrator.validators import prose_problems, strip_action_list
from pantheon.storage.db import Database, TurnRecord
from tests.conftest import WORLD as SHARED_WORLD
from tests.engine import one_talent

WORLD = SHARED_WORLD
assert WORLD.data is not None
RULES = Rules(WORLD.data, {k: f.set_by for k, f in WORLD.flags.items()})
MINOR_XP = WORLD.data.rewards.xp["minor"]
PROSE = "You haul yourself up the broken steps, and the dark gives way to grey light."
ACTIONS = [
    {"label": "Ask who else survived"},
    {"label": "Search the rubble", "cost": "the stones may shift"},
    {"label": "Draw your knife", "violent": True},
]


def sworn_state() -> tuple[GameState, dict[str, Any]]:
    rng = RngStreams.from_seed(11)
    sim = Simulation(GameState(), rng, RULES, 0)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    stats = {"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18}
    create_character(
        sim,
        CharacterChoices(
            name="Wren",
            people="saltborn",
            origin="toll_ferry_orphan",
            age=20,
            flaw="Hoards small objects",
            debt="A name owed",
            stats=stats,
        ),
    )
    resolve_offer(sim, "drovash")
    choose_class(sim, "wayfinder")
    choose_profession(sim, "merchant")
    mark_due(sim)  # As the commit of creation does, so the first board is already up (MF.S4).
    tasks_.settle(sim)  # And the Ledger's first tasks, which a first scene deals (D-256).
    return sim.state, rng.state()


def call(name: str, turn: int = 0, **args: Any) -> ToolCall:
    return ToolCall(f"call_{name}_{turn}", name, args)


def tools(*calls: ToolCall) -> LLMReply:
    return LLMReply(tool_calls=calls, tokens_in=10, tokens_cached=5, tokens_out=2)


SUGGEST = tools(call("suggest_actions", actions=ACTIONS))
WORDS = (
    "zeroth",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
)


def run(script: list[LLMReply | None], **kwargs: Any) -> tuple[TurnOutcome, MockClient]:
    state, rng = sworn_state()
    client = MockClient(script)
    return take_turn(client, WORLD, RULES, state, rng, [], "I climb.", 1, **kwargs), client


NONE = LLMReply(text="NONE")
CHECK = tools(
    call("request_check", stat="agility", difficulty="routine", challenge_tier=1, stakes="the climb")
)


def test_d031_a_turn_rolls_then_narrates_the_outcome_then_records_it() -> None:
    outcome, client = run([CHECK, LLMReply(text=PROSE), SUGGEST])
    assert outcome.narration == PROSE and not outcome.is_fallback  # D-036: no marker leaves the prose alone.
    assert [t for t, _ in outcome.events] == ["check_resolved", "actions_suggested"]
    assert outcome.state.checks_made == 1 and len(outcome.state.suggested) == 3
    assert (outcome.tokens_in, outcome.tokens_cached, outcome.tokens_out) == (20, 10, 4)
    referee, narrator, scribe = client.calls
    assert referee["fast"] and not narrator["fast"]
    assert referee["tools"] == narrator["tools"] == scribe["tools"]  # A constant list keeps the cache valid.
    assert "The engine has decided" in str(narrator["messages"][-1]["content"])
    assert scribe["fast"]


CHOSEN = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "the climb"}


def test_d036_a_chosen_option_rolls_its_own_check_and_skips_the_referee() -> None:
    outcome, client = run([LLMReply(text=PROSE), SUGGEST], chosen_check=CHOSEN)
    resolved = [p for t, p in outcome.events if t == "check_resolved"]
    assert len(resolved) == 1 and resolved[0]["stat"] == "agility"
    assert len(client.calls) == 2
    assert "Referee step" not in str(client.calls[0]["messages"])
    assert "The engine has decided" in str(client.calls[0]["messages"])


def test_d036_a_bad_chosen_check_falls_back_to_the_referee() -> None:
    bad = {**CHOSEN, "stat": "luck"}
    outcome, client = run([NONE, LLMReply(text=PROSE), SUGGEST], chosen_check=bad)
    assert outcome.state.checks_made == 0 and not outcome.is_fallback
    assert "Referee step" in str(client.calls[0]["messages"])


def test_d036_the_notice_lands_where_the_narrator_marked_the_moment() -> None:
    marked = f"She braced her foot and pulled.\n\n{CHECK_MARKER}\n\nThe leg came free, and she rolled clear."
    outcome, client = run([CHECK, LLMReply(text=marked), SUGGEST])
    roll = next(p for t, p in outcome.events if t == "check_resolved")
    assert CHECK_MARKER not in outcome.narration
    assert check_notice(roll) in outcome.narration
    before, after = outcome.narration.split(check_notice(roll))
    assert "pulled" in before and "rolled clear" in after
    assert CHECK_MARKER in str(client.calls[1]["messages"][-1]["content"])  # It was asked for.


def test_d036_stray_markers_never_reach_the_player() -> None:
    outcome, _ = run(
        [NONE, LLMReply(text=f"She waited.\n\n{CHECK_MARKER}\n\nNothing happened at all."), SUGGEST]
    )
    assert CHECK_MARKER not in outcome.narration


def test_d036_an_automatic_check_notice_says_the_character_is_far_above_it() -> None:
    roll = {"stat": "agility", "outcome": "success", "automatic": True, "complication": False}
    assert check_notice(roll) == "***Agility check: no roll, success, you are far above this***"


def test_d031_a_plain_question_rolls_nothing() -> None:
    outcome, client = run([NONE, LLMReply(text=PROSE), SUGGEST])
    assert outcome.state.checks_made == 0
    assert "The engine has decided" not in str(client.calls[1]["messages"])
    assert "Referee step" not in str(client.calls[1]["messages"])


def test_d031_the_referee_may_only_roll() -> None:
    grant = tools(call("grant_xp", kind="major", reason="x"))
    outcome, client = run([grant, NONE, LLMReply(text=PROSE), SUGGEST])
    assert outcome.state.xp == 0
    assert "not available" in str(client.calls[1]["messages"][-1]["content"])


def test_d031_the_scribe_records_consequences_with_the_turns_check() -> None:
    effects = tools(
        call("apply_effect", kind="damage", source="hazard:rocks", reason="rocks"),
        call("grant_xp", kind="minor", reason="survived"),
        call("register_hook", description="The stones remember", due_condition="later"),
    )
    outcome, _ = run([CHECK, LLMReply(text=PROSE), effects, SUGGEST])
    assert outcome.state.wounds > 0 and outcome.state.xp == MINOR_XP and outcome.state.suggested
    assert outcome.state.hooks[-1].description == "The stones remember"


def test_d030_actions_are_requested_when_the_scribe_skips_them() -> None:
    hook = tools(call("register_hook", description="h", due_condition="later"))
    outcome, client = run([NONE, LLMReply(text=PROSE), hook, LLMReply(), SUGGEST])
    assert outcome.state.suggested
    assert "suggest_actions" in str(client.calls[-1]["messages"][-1]["content"])


def test_d030_a_scribe_that_refuses_leaves_the_prose_standing_and_clears_the_old_actions() -> None:
    outcome, _ = run([NONE, LLMReply(text=PROSE), LLMReply(text="No."), LLMReply(text="No.")])
    assert outcome.narration == PROSE and not outcome.is_fallback
    assert outcome.state.suggested == []  # D-031: a turn with no actions clears the old ones.


def test_only_suggest_actions_counts_before_the_dual_offer_is_answered() -> None:
    unresolved = GameState(opening_gods=["kaul", "hurrow"], stats={"vigor": 20, "agility": 20}, created=True)
    grant = tools(call("request_check", stat="vigor", difficulty="routine", challenge_tier=0))
    client = MockClient([LLMReply(text=PROSE), grant, SUGGEST])
    outcome = take_turn(client, WORLD, RULES, unresolved, RngStreams.from_seed(1).state(), [], "Hello?", 1)
    assert "not available" in str(client.calls[2]["messages"][-1]["content"])
    assert [t for t, _ in outcome.events] == ["actions_suggested"]


def test_d031_bracketed_game_text_is_not_refereed() -> None:
    state, rng = sworn_state()
    client = MockClient([LLMReply(text=PROSE), SUGGEST])
    outcome = take_turn(client, WORLD, RULES, state, rng, [], "[I swear. Narrate the aftermath.]", 1)
    assert outcome.narration == PROSE and outcome.state.checks_made == 0


def test_d031_tool_calls_in_the_prose_step_do_not_count() -> None:
    outcome, client = run(
        [NONE, tools(call("grant_xp", kind="major", reason="x")), LLMReply(text=PROSE), SUGGEST]
    )
    assert outcome.narration == PROSE and outcome.state.xp == 0
    assert "prose only" in str(client.calls[2]["messages"][-1]["content"])


def test_nar06_rejections_retry_at_most_twice_then_drop_and_log() -> None:
    bad = tools(call("grant_xp", kind="enormous", reason="x"))
    outcome, client = run([CHECK, LLMReply(text=PROSE), bad, bad, bad, SUGGEST], max_rounds=3)
    assert outcome.narration == PROSE
    assert [p["tool"] for t, p in outcome.events if t == "tool_call_dropped"] == ["grant_xp"]
    contents = [str(c["messages"][-1]["content"]) for c in client.calls[3:]]
    assert "rejected" in contents[0] and "rejected" in contents[1]


def test_nar06_the_second_retry_is_tried_and_kept_when_valid() -> None:
    bad = tools(call("grant_xp", kind="enormous", reason="x"))
    good = tools(call("grant_xp", kind="minor", reason="x"))
    outcome, _ = run([CHECK, LLMReply(text=PROSE), bad, bad, good, SUGGEST], max_rounds=4)
    assert outcome.state.xp > 0
    assert not [t for t, _ in outcome.events if t == "tool_call_dropped"]


def test_nar06_a_rejected_check_can_be_retried() -> None:
    bad = tools(call("request_check", stat="luck", difficulty="hard", challenge_tier=1))
    outcome, _ = run([bad, CHECK, LLMReply(text=PROSE), SUGGEST])
    assert outcome.state.checks_made == 1


def test_nar04_bad_prose_is_retried_with_the_reason_and_never_recorded() -> None:
    outcome, client = run([NONE, LLMReply(text="You take 12 damage."), LLMReply(text=PROSE), SUGGEST])
    assert outcome.narration == PROSE
    assert "12" in str(client.calls[2]["messages"][-1]["content"])


def test_nar07_prose_that_keeps_failing_becomes_the_fallback_turn() -> None:
    bad = LLMReply(text="You take 12 damage.")
    outcome, _ = run([NONE, bad, bad, bad])
    assert outcome.is_fallback and "12" not in outcome.narration


def test_nar07_empty_prose_is_retried() -> None:
    outcome, _ = run([NONE, LLMReply(), LLMReply(text=PROSE), SUGGEST])
    assert outcome.narration == PROSE


def test_nar07_outage_gives_a_fallback_and_keeps_resolved_events() -> None:
    outcome, _ = run([CHECK, None])
    assert outcome.is_fallback and "the climb:" in outcome.narration
    assert [t for t, _ in outcome.events] == ["check_resolved"]


def test_nar07_outage_with_nothing_resolved_still_has_text() -> None:
    outcome, _ = run([None])
    assert outcome.is_fallback and "Nothing has changed" in outcome.narration
    assert outcome.events == []


def test_nar07_an_outage_after_the_prose_withholds_unconfirmed_rewards() -> None:
    prose = "The ferryman handed you a silver coin. You slipped it into your purse."
    outcome, _ = run([NONE, LLMReply(text=prose), None])
    assert outcome.is_fallback and "silver coin" not in outcome.narration
    assert not outcome.events and "Nothing has changed" in outcome.narration


def test_interrupted_scribe_keeps_accepted_consequences_once() -> None:
    effects = tools(
        call("apply_effect", kind="damage", source="hazard:rocks", reason="rocks"),
        call("grant_xp", kind="minor", reason="survived"),
    )
    script = [CHECK, LLMReply(text=PROSE), effects]
    outcome, _ = run([*script, None])
    clean, _ = run([*script, SUGGEST])
    assert outcome.is_fallback and PROSE not in outcome.narration and "the climb" in outcome.narration
    assert outcome.state.xp == MINOR_XP and outcome.state.wounds == clean.state.wounds > 0
    assert outcome.rng_state == clean.rng_state
    assert outcome.events == [(t, p) for t, p in clean.events if t != "actions_suggested"]


def test_interrupted_scribe_with_a_recorded_hook_does_not_deny_changes() -> None:
    hook = tools(call("register_hook", description="A porter needs a hand", due_condition="later"))
    outcome, _ = run([NONE, LLMReply(text=PROSE), hook, None])
    assert outcome.is_fallback and "Nothing has changed" not in outcome.narration
    assert outcome.state.hooks[-1].description == "A porter needs a hand"
    assert "A porter needs a hand" not in outcome.narration


def test_d031_prose_that_repeats_an_earlier_turn_is_retried() -> None:
    state, rng = sworn_state()
    earlier = (
        "You shove the beam with your shoulder until it moves. The figure watches from the wall in silence."
    )
    client = MockClient([NONE, LLMReply(text=earlier), LLMReply(text=PROSE), SUGGEST])
    outcome = take_turn(client, WORLD, RULES, state, rng, [("I shove.", earlier)], "Who are you?", 2)
    assert outcome.narration == PROSE
    assert "repeats earlier narration" in str(client.calls[2]["messages"][-1]["content"])


def test_d031_xp_counts_only_after_a_check() -> None:
    grant = call("grant_xp", kind="minor", reason="x")
    talking, _ = run([NONE, LLMReply(text=PROSE), tools(grant, *SUGGEST.tool_calls)])
    assert talking.state.xp == 0
    tested, _ = run([CHECK, LLMReply(text=PROSE), tools(grant, *SUGGEST.tool_calls)])
    assert tested.state.xp == MINOR_XP


def test_d031_history_grows_then_resets() -> None:
    assert [history_window(t, 3) for t in range(7)] == [3, 4, 5, 3, 4, 5, 3]


def test_nar04_numbers_returned_by_the_engine_are_allowed() -> None:
    outcome, _ = run([NONE, LLMReply(text="Forty silver, you think."), SUGGEST])
    assert not outcome.is_fallback
    state, _ = sworn_state()
    counted = f"The fall left her at {state.hp} hit points, and she tucked the fear away."
    assert prose_problems(counted, set())  # Without the engine's number this prose is rejected.
    outcome, _ = run([NONE, LLMReply(text=counted), SUGGEST])
    assert outcome.narration == counted and not outcome.is_fallback


@pytest.mark.parametrize(
    "text",
    [
        "You lose 12 of your strength.",
        "Roll a d20 for it.",
        "You rolled a seven.",
        "You roll a 12.",
        "She rolls a seven.",
        "You gain zero XP.",
        "You spend two more points of mana.",
        "That is a skill check.",
        "You gain ten points of renown.",
        "She calls request_check.",
    ],
)
def test_nar04_prose_problems_are_caught(text: str) -> None:
    assert prose_problems(text, set())


def test_d033_prose_may_use_numbers_the_engine_supplied_in_digits_or_words() -> None:
    text = "Her HP stood at 58, and she had ten points of Agility to spare."
    assert prose_problems(text, {58, 10}) == []
    assert prose_problems(text, {58})
    assert prose_problems(text, {10})


def test_nar04_a_roll_is_refused_even_when_the_engine_gave_its_number() -> None:
    assert prose_problems("You roll a 12.", {12}) == ["it mentions a dice roll"]
    assert prose_problems("She had two more points of mana.", {2}) == []


def test_d033_the_narrator_may_use_the_sheet_but_not_invent_numbers() -> None:
    state, _ = sworn_state()
    used = f"Wren's Vigor of {state.stats['vigor']} would not lift it. Her HP was {state.hp}."
    outcome, _ = run([LLMReply(text="NONE"), LLMReply(text=used), SUGGEST])
    assert not outcome.is_fallback
    invented = "Wren's Vigor of 999 would not lift it, and the stone above her groaned and settled again."
    outcome, _ = run([LLMReply(text="NONE"), *[LLMReply(text=invented)] * 3])
    assert outcome.is_fallback


def test_d033_the_prompt_asks_for_past_tense_in_third_person() -> None:
    state, _ = sworn_state()
    system, messages = assemble(state, WORLD, [], "Pull")
    assert "third person, past tense" in system[0]["text"].lower()
    assert "third person, past tense" in messages[-1]["content"]
    assert "second person" not in (system[0]["text"] + messages[-1]["content"]).lower()


@pytest.mark.parametrize(
    "text",
    [
        "Two voices answer in the dark.",
        "The boulder rolled down the stair.",
        "You roll a barrel to the door.",
        "She rolls one shoulder, then the other.",
        "Two more riders came, and three more behind them.",
        "Seven Hands remain, and one Seat stands empty.",
        "The chance of rain seemed small.",
    ],
)
def test_nar04_ordinary_prose_passes(text: str) -> None:
    assert prose_problems(text, set()) == []


@pytest.mark.parametrize(
    "tail",
    [
        "\n\n**Actions:**\n1. **Use the lantern** (cost: 1 stamina)\n2. **Run**",
        "\n\nChoose:\n- **Swear** the Oath\n- **Refuse** both",
        "\n\n---\n**Your next action must be:**\n- **Swear**\n- **Refuse**\n\nWhat will you do?",
        "\n1. Run\n2. Hide",
    ],
)
def test_d030_action_lists_are_cut_from_prose(tail: str) -> None:
    assert strip_action_list(PROSE + tail).startswith(PROSE)
    assert "Swear" not in strip_action_list(PROSE + tail)
    assert "Run" not in strip_action_list(PROSE + tail)


def test_d030_a_list_in_mid_prose_is_cut_and_the_prose_after_it_stays() -> None:
    text = "The voices wait.\n\nChoose:\n- **Swear**\n- **Refuse**\n\nHale's grip tightens."
    assert strip_action_list(text) == "The voices wait.\n\nHale's grip tightens."


def test_nar01_layers_are_in_fixed_order() -> None:
    state, _ = sworn_state()
    system, messages = assemble(state, WORLD, [("I run.", "You run.")], "I hide.")
    assert "Narrator system prompt" not in system[0]["text"]
    assert "The Ledger is the System" in system[0]["text"]
    assert "{{" not in system[0]["text"] + system[1]["text"]
    assert '"name":"Wren"' in messages[-1]["content"]
    assert messages[-1]["content"].index("Character sheet") < messages[-1]["content"].index("I hide.")
    assert [m["role"] for m in messages] == ["user", "assistant", "user"]


def test_d260_the_scene_lengths_have_one_home_and_reach_both_prompts() -> None:
    assert (lengths.SHORT.words, lengths.LONG.words) == ("160 to 240 words", "265 to 375 words")
    raw = _PROMPT.read_text(encoding="utf-8")  # The prompt file holds no number.
    assert all(f"{{{{{n}}}}}" in raw for n in ("short_scene", "long_scene", "short_aim", "long_aim"))
    state, _ = sworn_state()
    system, messages = assemble(state, WORLD, [], "I hide.")
    for length in (lengths.SHORT, lengths.LONG):
        for text in (system[0]["text"], messages[-1]["content"]):
            assert length.words in text and str(length.aim) in text


def test_d175_the_prompts_leave_the_character_to_the_player() -> None:
    state, _ = sworn_state()
    system, messages = assemble(state, WORLD, [], "I hide.")
    latest = messages[-1]["content"]
    assert "The character belongs to the player" in system[0]["text"]
    assert "does only what the player typed" in latest


def test_d175_the_narrator_is_told_how_long_the_last_scene_ran() -> None:
    state, _ = sworn_state()
    long = "word " * 312 + "***Vigor check: likely, success*** (no roll)"
    _, messages = assemble(state, WORLD, [("I look.", "Short."), ("I run.", long)], "I hide.")
    assert "[The last scene ran 312 words.]" in messages[-1]["content"]
    _, messages = assemble(state, WORLD, [], "I hide.")
    assert "last scene ran" not in messages[-1]["content"]


def test_ops04_the_system_prefix_is_cached_and_stable_while_the_sheet_changes() -> None:
    state, _ = sworn_state()
    system, messages = assemble(state, WORLD, [("I run.", "You run.")], "I hide.")
    assert system[0]["cache_control"] == {"type": "ephemeral"}
    # The sheet changes every turn, so it lives in the last message and not in the cached system.
    assert '"name":"Wren"' not in system[0]["text"] + system[1]["text"]
    assert '"name":"Wren"' in messages[-1]["content"]
    other, _ = assemble(state.model_copy(update={"xp": 99}), WORLD, [], "I hide.")
    assert other[0] == system[0]


def test_opening_lore_and_offer_appear_only_until_resolved() -> None:
    unresolved = GameState(opening_gods=["kaul", "hurrow"], stats={"vigor": 20})
    system, _ = assemble(unresolved, WORLD, [], "start")
    assert "The Dual Offer is unresolved" in str(assemble(unresolved, WORLD, [], "start")[1])
    assert "Burden: Shall not abandon a charge" in str(assemble(unresolved, WORLD, [], "start")[1])
    assert "Sunken Stair collapses" in system[1]["text"]
    state, _ = sworn_state()
    resolved_system, resolved_messages = assemble(state, WORLD, [], "x")
    assert "Dual Offer is unresolved" not in str(resolved_messages)
    assert "Sunken Stair collapses" not in resolved_system[1]["text"]


def test_nar02_no_secret_or_sealed_text_reaches_a_prompt() -> None:
    state, _ = sworn_state()
    unresolved = GameState(opening_gods=["kaul", "hurrow"], stats={"vigor": 20})
    prompts = [str(assemble(s, WORLD, [], "x")) for s in (state, unresolved)]
    gated = [e for e in WORLD.lore if e.visibility == "secret" or e.type == "sealed-lore"]
    assert gated
    leaks = [
        entry.id
        for entry in gated
        for line in entry.body.splitlines()
        if len(line) >= 40 and any(line in prompt for prompt in prompts)
    ]
    assert leaks == []  # Ids only: sealed text must not appear in a test report (WLD-04).


def test_nar_ten_turn_scripted_playtest_commits_and_replays(tmp_path: Path) -> None:
    """Roadmap M2 acceptance, with an outage on turn 7: no lost events, no unsupplied numbers."""
    _, rng = sworn_state()
    with Database.open(tmp_path / "play.db") as db:
        tid = db.create_timeline(seed=11, rng_state=rng)
        sim = Simulation(GameState(), RngStreams.from_seed(11), RULES, 0)
        sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
        create_character(
            sim,
            CharacterChoices(
                name="Wren",
                people="saltborn",
                origin="toll_ferry_orphan",
                age=20,
                flaw="Hoards small objects",
                debt="A name owed",
                stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
            ),
        )
        resolve_offer(sim, "drovash")
        choose_class(sim, "wayfinder")
        choose_profession(sim, "merchant")
        db.commit_events(tid, 0, sim.events, sim.rng.state())
        for turn in range(1, 11):
            check = call("request_check", turn, stat="agility", difficulty="hard", challenge_tier=1)
            turn_calls = (
                call("grant_xp", turn, kind="minor", reason="progress"),
                call("register_hook", turn, description=f"Consequence {turn}", due_condition="later"),
                call("suggest_actions", turn, actions=ACTIONS),
            )
            script: list[LLMReply | None] = (
                [None]
                if turn == 7
                else [
                    tools(check),
                    LLMReply(text=f"You climb the {WORDS[turn]} flight of the broken stair."),
                    tools(*turn_calls),
                ]
            )
            current = db.load_state(tid)
            outcome = take_turn(
                MockClient(script),
                WORLD,
                RULES,
                current,
                db.rng_state(tid),
                db.recent_turns(tid, 6),
                f"Action {turn}",
                turn,
            )
            assert outcome.is_fallback is (turn == 7)
            assert prose_problems(outcome.narration, set()) == []
            db.commit_turn(
                tid,
                TurnRecord(turn, f"Action {turn}", outcome.narration),
                outcome.events,
                outcome.rng_state,
                outcome.state,
            )
            assert 0 <= outcome.state.wounds <= outcome.state.max_hp
        final = outcome.state
        assert db.load_state(tid) == final  # From the turn-10 snapshot.
        with db.conn:
            db.conn.execute("DELETE FROM snapshot")
        assert db.load_state(tid) == final  # From the whole log (ENG-06).
        assert db.last_turn(tid) == 10
        assert len(final.hooks) >= 9
    level, xp = 1, 9 * MINOR_XP  # Nine narrated turns grant minor XP; turn 7 is the fallback.
    while xp >= xp_to_next(level):
        xp -= xp_to_next(level)
        level += 1
    assert (final.level, final.xp) == (level, xp)


HARD_CLIMB = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "stakes": "the climb"}


def test_nar08_loop_stops_at_the_preview_before_any_roll() -> None:
    locks: dict[str, dict[str, Any]] = {}
    outcome, client = run([tools(call("request_check", **HARD_CLIMB))], locks=locks)
    assert outcome.preview == HARD_CLIMB and outcome.events == [] and outcome.narration == ""
    assert outcome.state.checks_made == 0 and len(client.calls) == 1 and "agility" in locks


def test_nar08_loop_rolls_the_previewed_check_without_a_new_referee() -> None:
    outcome, client = run([LLMReply(text=PROSE), SUGGEST], locks={}, chosen_check=HARD_CLIMB, previewed=True)
    checks = [p for t, p in outcome.events if t == "check_resolved"]
    assert len(checks) == 1 and checks[0]["difficulty"] == "hard" and len(client.calls) == 2


def test_nar08_loop_rolls_a_routine_check_at_once_but_under_the_stats_lock() -> None:
    outcome, _ = run([CHECK, LLMReply(text=PROSE), SUGGEST], locks={})
    assert outcome.preview is None and outcome.state.checks_made == 1
    outcome, _ = run([CHECK], locks={"agility": HARD_CLIMB})  # A reworded Hard climb is still Hard.
    assert outcome.preview is not None and outcome.preview["difficulty"] == "hard"


def test_d050_loop_stamps_the_closing_thought_odds() -> None:
    actions = [*ACTIONS[:2], {"label": "Climb on", "cost": "a fall", "check": HARD_CLIMB}]
    prose = f"{PROSE} He could climb on <<ODDS 3>>, ask <<ODDS 1>>, or fly <<ODDS 7>>."
    outcome, _ = run([NONE, LLMReply(text=prose), tools(call("suggest_actions", actions=actions))])
    assert "(no roll)" in outcome.narration and "(Agility " in outcome.narration
    assert "<<ODDS" not in outcome.narration and "or fly." in outcome.narration
    assert any("ODDS 7" in line for line in outcome.log)


def test_nar06_a_tool_not_offered_is_refused_without_counting() -> None:
    early = tools(call("suggest_actions", actions=ACTIONS))  # Not offered in the referee step.
    outcome, _ = run([early, early, early, LLMReply(text=PROSE), SUGGEST])
    assert not [t for t, _ in outcome.events if t == "tool_call_dropped"]
    assert len(outcome.state.suggested) == len(ACTIONS)


def test_nar06_the_third_rejection_answers_dropped_and_later_calls_are_not_applied() -> None:
    bad = tools(call("grant_xp", kind="enormous", reason="x"))
    good = tools(call("grant_xp", kind="minor", reason="x"))
    outcome, client = run([CHECK, LLMReply(text=PROSE), bad, bad, bad, good, SUGGEST], max_rounds=5)
    assert '"status": "dropped"' in str(client.calls[5]["messages"][-1]["content"])
    assert outcome.state.xp == 0


def test_nar08_a_routine_check_beside_a_previewed_one_fixes_nothing() -> None:
    locks: dict[str, dict[str, Any]] = {}
    routine = {**HARD_CLIMB, "stat": "vigor", "difficulty": "routine"}  # What they are good at.
    both = LLMReply(tool_calls=(call("request_check", 1, **routine), call("request_check", 2, **HARD_CLIMB)))
    outcome, _ = run([both], locks=locks)
    assert outcome.preview is not None and set(locks) == {"agility"}


def test_nar08_a_previewed_check_refused_at_the_roll_rolls_nothing_else() -> None:
    gone = {**HARD_CLIMB, "challenge_tier": 99}
    outcome, client = run([LLMReply(text=PROSE), SUGGEST], locks={}, chosen_check=gone, previewed=True)
    assert outcome.state.checks_made == 0 and len(client.calls) == 2  # No referee ran.


def test_prompt_lists_known_people_and_places() -> None:
    state, _ = sworn_state()
    _, quiet = assemble(state, WORLD, [], "I look around")
    assert "Known places:" not in quiet[-1]["content"]
    assert "Tam" not in quiet[-1]["content"]  # Only the rival is known so far (D-124).
    sim = Simulation(state, RngStreams.from_seed(2), RULES, 3)
    tam = {"name": "Tam", "role": "rifter", "tier": 1, "disposition": "wary"}
    cellar = {"name": "The Drowned Cellar", "region": "ford_reaches", "description": "A flooded cellar."}
    assert apply_tool(sim, "introduce_npc", tam).accepted
    assert apply_tool(sim, "introduce_location", cellar).accepted
    _, messages = assemble(sim.state, WORLD, [], "I look around")
    latest = messages[-1]["content"]
    assert "\n- Tam, rifter, Tier 1, wary\n" in latest and "speak from it):\n- Sorrel Calloway" in latest
    assert "Known places:\n- The Drowned Cellar, The Ford Reaches: A flooded cellar." in latest
    assert "Reuse a known person or place" in _PROMPT.read_text(encoding="utf-8")


def test_d059_play_asks_for_a_fair_wager_reroll_before_the_prose() -> None:
    """`pantheon play`: a failed check asks the player before any prose; the reroll's outcome binds."""
    long_shot = tools(
        call("request_check", stat="presence", difficulty="heroic", challenge_tier=1, stakes="the purse")
    )
    asked: list[str] = []
    for answer in (True, False):
        asked.clear()
        outcome, client = run(
            [long_shot, LLMReply(text=f"The dice fell.\n{CHECK_MARKER}\nShe stood."), SUGGEST],
            reroll_ask=lambda text, answer=answer: asked.append(text) or answer,
        )
        types = [t for t, _ in outcome.events]
        first = next(p for t, p in outcome.events if t == "check_resolved")
        assert first["outcome"] == "failure" and asked == [
            "The check failed. Reroll it with your Oath's gift (1 left today)?"
        ]
        assert ("check_rerolled" in types) is answer
        prose_call = client.calls[1]  # The narrator hears the reroll's result before it writes.
        assert ("its result replaces the first" in str(prose_call)) is answer
        if answer:
            assert "Rerolled" in outcome.narration and outcome.state.rerolls_on == {outcome.state.day: 1}


def test_d197_play_asks_for_the_toll_before_the_prose() -> None:
    """`pantheon play`: a failed check may be bought with HP; the success binds and costs what was shown."""
    long_shot = tools(
        call("request_check", stat="presence", difficulty="heroic", challenge_tier=1, stakes="the purse")
    )
    for answer in (True, False):
        state, rng = sworn_state()
        one_talent.hold(state, "pay_the_toll")
        state.oaths = []  # No Oath reroll comes first.
        hp, price = state.hp, -(-state.max_hp // 4)
        client = MockClient(
            [long_shot, LLMReply(text=f"The dice fell.\n{CHECK_MARKER}\nShe stood."), SUGGEST]
        )
        asked: list[str] = []
        outcome = take_turn(
            client, WORLD, RULES, state, rng, [], "I climb.", 1,
            reroll_ask=lambda text, answer=answer, asked=asked: asked.append(text) or answer,
        )  # fmt: skip
        assert asked == [f"The check failed. Pay {price} HP with Pay the Toll to make it succeed?"]
        turned = [p for t, p in outcome.events if t == "check_rerolled"]
        assert [p["outcome"] for p in turned] == (["success"] if answer else [])
        assert outcome.state.hp == (hp - price if answer else hp)
        assert ("paid with HP to turn the check" in str(client.calls[1])) is answer
        assert ("Pay the Toll" in outcome.narration) is answer


def test_d207_play_asks_which_skill_to_give_up_to_stay_standing() -> None:
    """`pantheon play`: A Skill for a Life asks once whether, then which, at the blow itself."""
    skills = ["quiet_word", "cinder_shot"]
    for says, gives in (([False], None), ([True, False, True], "cinder_shot"), ([True, False, False], None)):
        state, _ = sworn_state()
        one_talent.hold(state, "a_skill_for_a_life")
        answers, asked = list(says), list[str]()

        def ask(text: str, answers: list[bool] = answers, asked: list[str] = asked) -> bool:
            asked.append(text)
            return answers.pop(0)

        assert _give_up(state, RULES, ask, skills) == gives and not answers
        assert "Forget a skill for good with A Skill for a Life to stay up?" in asked[0]


LUCKY = next(n for n in range(50) if 5 < RngStreams.from_seed(n).roll("checks", 100) < 30)


def test_d207_play_puts_a_good_roll_away_before_the_prose() -> None:
    """`pantheon play`: the call is made again from where it stood, so the turn holds one check, failed."""
    easy = tools(
        call("request_check", stat="presence", difficulty="routine", challenge_tier=0, stakes="the purse")
    )
    for answer in (True, False):
        state, _ = sworn_state()
        rng = RngStreams.from_seed(LUCKY).state()
        one_talent.hold(state, "saved_luck")
        state.oaths = []
        client = MockClient([easy, LLMReply(text=f"The dice fell.\n{CHECK_MARKER}\nShe stood."), SUGGEST])
        asked: list[str] = []
        outcome = take_turn(
            client, WORLD, RULES, state, rng, [], "I climb.", 1,
            reroll_ask=lambda text, answer=answer, asked=asked: asked.append(text) or answer,
        )  # fmt: skip
        assert asked == ["A good roll. Put it away with Saved Luck, so that this check fails?"]
        (rolled,) = [p for t, p in outcome.events if t == "check_resolved"]
        assert (rolled["outcome"] == "failure") is answer and bool(outcome.state.kept_roll) is answer
        assert ("put the roll away" in str(client.calls[1])) is answer


def test_d207_play_asks_for_another_way_before_the_prose() -> None:
    long_shot = tools(
        call("request_check", stat="presence", difficulty="heroic", challenge_tier=1, stakes="the wall")
    )
    for answer in (True, False):
        state, rng = sworn_state()
        one_talent.hold(state, "always_another_way")
        state.oaths = []
        client = MockClient(
            [long_shot, LLMReply(text=f"The dice fell.\n{CHECK_MARKER}\nShe stood."), SUGGEST]
        )
        outcome = take_turn(
            client, WORLD, RULES, state, rng, [], "I climb.", 1,
            reroll_ask=lambda _, answer=answer: answer,
        )  # fmt: skip
        turned = [p for t, p in outcome.events if t == "check_rerolled"]
        assert [p["outcome"] for p in turned] == (["success"] if answer else [])
        assert ("The player found another way" in str(client.calls[1])) is answer
        assert ("Always Another Way" in outcome.narration) is answer


def _caster() -> tuple[GameState, dict[str, Any]]:
    """A sworn character holding canon Quiet Word, who knows a wary Tam (magic S5)."""
    state, rng = sworn_state()
    state.skills["quiet_word"] = 1
    state.skill_rarity["quiet_word"] = "common"
    state.npcs.append(Npc(id="tam", name="Tam", role="ferryman", tier=1, disposition="wary", turn=0))
    return state, rng


PERSUADE = {
    "skill": "quiet_word",
    "purpose": "persuade",
    "target": "Tam",
    "stat": "presence",
    "challenge_tier": 1,
}


def test_d056_cast_outside_fights_is_previewed_at_its_purposes_difficulty() -> None:
    """J7: a cast is a referee tool, and D-051's preview shows the purpose's difficulty, not the call's."""
    state, rng = _caster()
    client = MockClient([tools(call("cast", **PERSUADE, difficulty="routine"))])
    outcome = take_turn(client, WORLD, RULES, state, rng, [], "I talk Tam round.", 1, locks={})
    assert outcome.preview is not None and outcome.preview["difficulty"] == "hard"
    assert outcome.events == [] and outcome.state.checks_made == 0
    client = MockClient([LLMReply(text=PROSE), SUGGEST])
    outcome = take_turn(
        client,
        WORLD,
        RULES,
        state,
        rng,
        [],
        "I talk Tam round.",
        1,
        locks={},
        chosen_check=outcome.preview,
        previewed=True,
    )
    kinds = [t for t, _ in outcome.events]
    assert kinds[:2] == ["skill_spent", "check_resolved"] and outcome.state.persuaded_on == {"tam": 0}
