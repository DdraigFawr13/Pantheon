"""The whole game through the CLI, with scripted input and MockClient (D-029): the owner's path."""

import io
import itertools
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.config import load_env_file
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS, Action, EventRecord, GameState, Injury, Shard, xp_to_next
from pantheon.engine.timeline import Rules, Simulation
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.storage.db import Database
from pantheon.ui.cli.app import (
    FATED_RITES,
    _create_character,
    _player_choices,
    element_id,
    inspect_option,
    ledger_lines,
    main,
    odds_text,
    sheet,
    spoken_choice,
)
from pantheon.world.schemas import Evolution, Skill
from tests.conftest import WORLD as SHARED_WORLD
from tests.trial_scene import FIGHT_ON, FOE, approaches

WORLD = SHARED_WORLD
PROSE = "The dark presses close."
ACTIONS = [
    {"label": "Ask what it wants"},
    {"label": "Bargain", "cost": "it may remember"},
    {"label": "Lash out", "violent": True},
]


def scripted(lines: list[str]) -> Callable[[str], str]:
    remaining = list(lines)

    def ask(_: str) -> str:
        if not remaining:
            raise EOFError
        return remaining.pop(0)

    return ask


_WORDS = itertools.cycle(("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"))


def narration(*calls: ToolCall, check: ToolCall | None = None) -> list[LLMReply | None]:
    """A turn after the Dual Offer: referee, prose, scribe."""
    suggest = ToolCall("s", "suggest_actions", {"actions": ACTIONS})
    referee = LLMReply(tool_calls=(check,)) if check else LLMReply(text="NONE")
    prose = f"{PROSE} The {next(_WORDS)} stair groans under you, and the dust has not yet settled."
    return [referee, LLMReply(text=prose), LLMReply(tool_calls=(*calls, suggest))]


def talk() -> list[LLMReply | None]:
    """A turn before the Dual Offer is answered: prose, then actions."""
    return narration()[1:]


def play(
    tmp_path: Path, lines: list[str], script: list[LLMReply | None], *flags: str
) -> tuple[int, GameState, str]:
    db_path = tmp_path / "game.db"
    code = main(
        ["play", "--seed", "42", "--db", str(db_path), "--config", str(tmp_path / "none.toml"), *flags],
        ask=scripted(lines),
        client=MockClient(script),
    )
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return code, db.load_state(tid), tid


# Humans ask two extra questions; Saltborn (4) have one fixed affinity and stat.
# A new timeline then asks Read the Ledger (1) or close it (2) (D-119); a timeline from before D-059 does not.
OLD_GAME = ["Wren", "21", "4", "2", "a p v i r", "Cannot refuse a dare", "Forty silver"]
NEW_GAME = [*OLD_GAME, "1"]


def test_new_game_creates_a_character_and_plays_the_opening(tmp_path: Path, capsys: Any) -> None:
    code, state, _ = play(tmp_path, [*started_game(), "/sheet", "/hooks", "/help", "/quit"], talk())
    assert code == 0
    assert state.name == "Wren" and state.people == "saltborn" and state.origin == "toll_ferry_orphan"
    assert state.stats["agility"] == 32 and state.stats["presence"] == 30
    assert state.level == 1 and state.oaths == [] and state.offer_resolved and state.opening_gods == []
    assert state.class_id == "sellsword"
    assert state.profession == "herbalist"
    out = capsys.readouterr().out
    assert PROSE[:20] in out
    assert "Swear the" not in out and "Refuse both gods" not in out
    assert "The Ledger" in out
    assert "Commands:" in out


def test_swearing_from_the_menu_then_choosing_class_and_profession(
    old_save: None, tmp_path: Path, capsys: Any
) -> None:
    """Old save (before D-059): the Dual Offer."""
    lines = [*OLD_GAME, "1", "1", "1", "1", "1", "", "/sheet", "/hooks", "/help", "/quit"]
    _code, state, _ = play(tmp_path, lines, [*talk(), *narration()])
    assert state.level == 1 and len(state.oaths) == 1
    assert state.class_id == "sellsword"
    assert state.profession == "herbalist"
    out = capsys.readouterr().out
    assert "The Ledger" in out
    assert "Commands:" in out


def test_refusing_from_the_menu_stays_unwritten(old_save: None, tmp_path: Path) -> None:
    """Old save (before D-059): the Dual Offer."""
    _code, state, _ = play(tmp_path, [*OLD_GAME, "3", "/quit"], [*talk(), *narration()])
    assert state.level == 0 and state.flags["unwritten_path"] is True


def test_a_suggested_action_becomes_the_players_turn_and_the_ledger_shows_results(
    tmp_path: Path, capsys: Any
) -> None:
    check = ToolCall(
        "c",
        "request_check",
        {"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "x"},
    )
    calls = (
        ToolCall(
            "h", "apply_effect", {"kind": "damage", "source": "hazard:rocks", "reason": "falling rocks"}
        ),
        ToolCall(
            "g",
            "adjust_standing",
            {"entity": "kaul", "kind": "slight", "direction": "+", "witness": "npc:a", "reason": "seen"},
        ),
        ToolCall(
            "r", "adjust_standing", {"entity": "kaul", "kind": "slight", "direction": "+", "reason": "unseen"}
        ),
        ToolCall(
            "k",
            "register_hook",
            {"description": "A giant wakes", "known": "The stones remember", "due_condition": "later"},
        ),
    )
    lines = [*started_game(), "Ask what it wants", "/quit"]
    _code, state, tid = play(tmp_path, lines, [*talk(), *narration(*calls, check=check)])
    with Database.open(tmp_path / "game.db") as db:
        assert db.recent_turns(tid, 1)[0][0] == "Ask what it wants"
    assert state.wounds > 0
    out = capsys.readouterr().out
    for expected in ("Agility check", "falling rocks", "Standing with Kaul", "Rumour", "The stones remember"):
        assert expected in out
    assert "A giant wakes" not in out  # The narrator's own note stays with it (D-183).


def test_d033_the_oath_menu_states_its_terms_plainly(old_save: None, tmp_path: Path, capsys: Any) -> None:
    """Old save (before D-059): the Dual Offer."""
    code, state, _ = play(tmp_path, [*OLD_GAME, "/quit"], talk())
    assert code == 0
    out = " ".join(capsys.readouterr().out.split())
    oaths = {o.id: o for o in WORLD.data.oaths} if WORLD.data else {}
    gods = {g.id: g for g in WORLD.data.gods} if WORLD.data else {}
    for god in state.opening_gods:
        oath = oaths[gods[god].first_oath]
        assert oath.perk in out and oath.burden in out
    assert "No class or level" in out


ROLL = {"stat": "presence", "difficulty": "routine", "challenge_tier": 0, "stakes": "its patience"}
TAGGED = [
    {"label": "Ask what it wants", "check": ROLL, "cost": "it may remember"},
    {"label": "Speak the Oath", "tag": "Held Line"},
    {"label": "Back away"},
]


def tagged_turn(actions: list[dict[str, Any]]) -> list[LLMReply | None]:
    reply = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": actions}),))
    return [LLMReply(text=f"{PROSE} The stair shifts under you."), reply]


def started_game() -> list[str]:
    """Creation, then the class and profession the opening turn leads to (D-059: no Oath is sworn)."""
    return [
        *NEW_GAME,
        "1",
        "1",
        "1",
        "1",
        "",
    ]  # Class, profession, offered skill (D-072), Talent and its name.


def test_d050_play_stamps_closing_thought_odds_and_shows_no_menu(tmp_path: Path, capsys: Any) -> None:
    closing = f"{PROSE} She could ask what it wants <<ODDS 1>>, or back away <<ODDS 3>>."
    suggest = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": PLAIN}),))
    script = [LLMReply(text=closing), suggest]
    _code, _state, tid = play(tmp_path, [*started_game(), "1", "inspect 1", "/quit"], script)
    with Database.open(tmp_path / "game.db") as db:
        saved = db.recent_turns(tid, 1)[0][1]
        assert db.last_turn(tid) == 1  # The bare number and inspect used no turn.
    # Level 1 means Tier 1: routine 60, (30 - 35) // 5 for Presence 30, and +20 against a Tier 0 obstacle.
    assert "ask what it wants (Presence +4), or back away (no roll)." in saved
    out = capsys.readouterr().out
    assert "1. Ask what it wants" not in out and "[Presence" not in out  # No list outside a fight.
    assert "Type what you do" in out and "There is no list outside a fight" in out
    assert "inspect works on fight moves" in out and "it may remember" not in out


def test_d050_play_numbers_the_dual_offer_from_one(old_save: None, tmp_path: Path, capsys: Any) -> None:
    """Old save (before D-059): the Dual Offer."""
    play(tmp_path, [*OLD_GAME, "/quit"], talk())
    out = capsys.readouterr().out
    assert "  1. Swear the" in out and "  2. Swear the" in out and "  3. Refuse both gods" in out


PLAIN = [TAGGED[0], {"label": "Wait"}, TAGGED[2]]
HARD = {"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"}


def referee(check: dict[str, Any]) -> LLMReply:
    return LLMReply(tool_calls=(ToolCall("c", "request_check", check),))


def checks_in(tmp_path: Path, tid: str) -> list[dict[str, Any]]:
    with Database.open(tmp_path / "game.db") as db:
        return [e["payload"] for e in db.events(tid) if e["type"] == "check_resolved"]


def test_nar08_play_previews_a_hard_check_and_rolls_it_on_yes(tmp_path: Path, capsys: Any) -> None:
    script = [*talk(), referee(HARD), *narration()[1:]]
    _code, _state, tid = play(tmp_path, [*started_game(), "I climb the wall", "y", "/quit"], script)
    out = capsys.readouterr().out
    assert "Preview: " in out and "Agility +" in out and "At stake: a fall" in out
    rolled = checks_in(tmp_path, tid)
    assert len(rolled) == 1 and rolled[0]["difficulty"] == "hard" and rolled[0]["stat"] == "agility"
    with Database.open(tmp_path / "game.db") as db:
        assert db.recent_turns(tid, 1)[0][0] == "I climb the wall" and db.last_turn(tid) == 2


def test_nar08_play_backing_off_saves_nothing(tmp_path: Path, capsys: Any) -> None:
    script = [*talk(), referee(HARD)]
    _code, _state, tid = play(tmp_path, [*started_game(), "I climb the wall", "n", "/quit"], script)
    assert "You back off" in capsys.readouterr().out
    assert checks_in(tmp_path, tid) == []
    with Database.open(tmp_path / "game.db") as db:
        assert db.last_turn(tid) == 1


def test_nar08_play_rolls_a_routine_check_at_once(tmp_path: Path, capsys: Any) -> None:
    routine = {**HARD, "difficulty": "routine"}
    _code, _state, tid = play(
        tmp_path,
        [*started_game(), "I climb the wall", "/quit"],
        [*talk(), *narration(check=ToolCall("c", "request_check", routine))],
    )
    out = capsys.readouterr().out
    assert "Go ahead?" not in out and "Agility check" in out
    assert len(checks_in(tmp_path, tid)) == 1


def test_nar08_play_locks_a_stats_first_preview_for_the_turn(tmp_path: Path, capsys: Any) -> None:
    routine = {**HARD, "difficulty": "routine", "stakes": "a slip"}
    script = [*talk(), referee(HARD), referee(routine)]
    lines = [*started_game(), "I climb the wall", "n", "I just hop up, it is easy", "n", "/quit"]
    _code, _state, tid = play(tmp_path, lines, script)
    out = capsys.readouterr().out
    assert out.count("Preview: ") == 2  # The rewording kept the first terms.
    assert checks_in(tmp_path, tid) == []


def test_d036_a_check_shown_in_the_story_does_not_print_again(tmp_path: Path, capsys: Any) -> None:
    marked = f"{PROSE} She tried it.\n\n<<CHECK>>\n\nThe stair held under her, and the dust settled."
    reply = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": ACTIONS}),))
    script = [*tagged_turn(PLAIN), referee(ROLL), LLMReply(text=marked), reply]
    play(tmp_path, [*started_game(), "I ask what it wants", "/quit"], script)
    out = capsys.readouterr().out
    assert out.count("Presence check") == 1
    assert "<<CHECK>>" not in out


def test_d035_commands_work_without_a_slash_and_are_on_screen(tmp_path: Path, capsys: Any) -> None:
    code, state, _ = play(tmp_path, [*started_game(), "sheet", "hooks", "help", "?", "QUIT"], talk())
    assert code == 0 and state.name == "Wren"
    out = capsys.readouterr().out
    assert "Unwritten" not in out and "The Ledger" in out  # A Level 1 sheet, with no Oath.
    assert "Debt:" in out  # A hook from character creation.
    assert "sheet" in out and "quit" in out
    assert out.count("Commands:") >= 2


def test_mf_s6_play_companion_command_says_why_not(tmp_path: Path, capsys: Any) -> None:
    """D-170: `/companion` in `pantheon play` answers through the engine, and a refusal takes no turn."""
    lines = [*started_game(), "/companion part", "/companion yes", "/quit"]
    _code, state, _ = play(tmp_path, lines, talk())
    out = capsys.readouterr().out
    assert "nobody is with the character" in out and "nobody is waiting to come along" in out
    assert state.companion is None


def test_d035_a_word_inside_a_sentence_is_still_an_action(tmp_path: Path) -> None:
    lines = [*started_game(), "help the dying man", "/quit"]
    _code, _state, tid = play(tmp_path, lines, [*talk(), *narration()])
    with Database.open(tmp_path / "game.db") as db:
        assert db.recent_turns(tid, 1)[0][0] == "help the dying man"


def test_d035_swear_with_no_god_lists_the_choices(old_save: None, tmp_path: Path, capsys: Any) -> None:
    """Old save (before D-059): the Dual Offer."""
    _code, state, _ = play(tmp_path, [*OLD_GAME, "/swear", "/quit"], talk())
    assert state.level == 0
    assert "Use the numbers" in capsys.readouterr().out


# The Sellsword's Iron opens at class choice (D-087), so a Level 10 save is first offered the class skill
# picks it missed on the way (D-080 (13)): four with seed 42.
# A save past level 5 with no path is also offered one (skills rework S2, D-101), asked before the skills.
# Levels 3, 6 and 9 also bring a Talent each, asked first; Levels 4 and 7 a way to grow, asked last (D-257).
MISSED_PICKS = [*["1"] * 3, "1", *["1"] * 4, *["1"] * 2]


def ready_for_trial(tmp_path: Path) -> str:
    """A game at level 10 with full XP, committed to the save as the engine would."""
    _code, _state, tid = play(tmp_path, [*started_game(), "/quit"], talk())
    events: list[EventRecord] = [
        ("level_up", {"level": 10, "xp_spent": 0, "gains": {}, "free_points": 0}),
        ("xp_gained", {"amount": xp_to_next(10), "kind": "milestone", "reason": "a long road"}),
    ]
    with Database.open(tmp_path / "game.db") as db:
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    return tid


def trial_turn(*stats: str, opens: bool = False, rolls: str | None = None) -> list[LLMReply | None]:
    """A turn in a Trial that ends on these approaches: who judges it, or a step's roll, comes first."""
    first: list[LLMReply | None] = []
    if opens:
        judge = {
            "witness": "the rift itself",
            "witness_kind": "rift",
            "place": "the gate",
            "asks": "to stand",
            "foe": FOE,
        }
        first = [LLMReply(tool_calls=(ToolCall("t", "set_trial", judge),))]
    if rolls is not None:
        check = json.loads(approaches(rolls))["actions"][0]["check"]
        first = [LLMReply(tool_calls=(ToolCall("c", "request_check", check),))]
    told = narration()[1]
    calls = ToolCall("s", "suggest_actions", json.loads(approaches(*stats)))
    return [*first, told, LLMReply(tool_calls=(calls,))]


def test_d037_the_game_says_when_a_trial_is_ready_and_trial_runs_it(tmp_path: Path, capsys: Any) -> None:
    ready_for_trial(tmp_path)
    capsys.readouterr()
    last = narration(
        check=ToolCall("c", "request_check", json.loads(approaches("agility"))["actions"][0]["check"])
    )
    script = [
        *trial_turn("vigor", "agility", opens=True),
        *trial_turn("agility", "resolve", rolls="vigor"),
        *last,
    ]
    lines = [*MISSED_PICKS, "trial", "y", "1", "I lift the bar", "y", "I run", "y", *["1"] * 5, "/quit"]
    _code, state, _ = play(tmp_path, lines, script)
    out = capsys.readouterr().out
    assert "Ascension Trial is ready" in out
    assert "Ascension Trial: Ascend" in out
    asked, told, ended = (
        out.rindex(t) for t in ("If you win, you rise", "groans", "Ascension Trial: Ascend")
    )
    assert asked < told < ended  # The card, then the scene, then the result (D-223).
    assert "Your Trial: pass two steps" in out and "Trial step passed" in out
    assert state.checks_made == 2 and state.level == 11 and state.free_points == 0
    assert "Your affinity branches" in out and state.branch == "current"  # Tide; no uses, so by id.


def test_d037_closing_the_game_at_a_prompt_cannot_undo_a_trial(tmp_path: Path) -> None:
    ready_for_trial(tmp_path)
    script = [*trial_turn("vigor", "agility", opens=True), *trial_turn("agility", "resolve", rolls="vigor")]
    lines = [*MISSED_PICKS, "trial", "y", "1", "I lift the bar", "y"]  # The input ends after the roll.
    _code, state, _ = play(tmp_path, lines, script)
    assert state.checks_made == 1 and state.trial is not None and state.trial.passed + state.trial.failed == 1


def test_d233_leave_and_yield_are_commands_of_the_game(tmp_path: Path, capsys: Any) -> None:
    ready_for_trial(tmp_path)
    script = trial_turn("vigor", "agility", opens=True)
    lines = [*MISSED_PICKS, "trial", "y", "1", "trial yield", "trial leave", "n", "trial leave", "y", "/quit"]
    _code, state, _ = play(tmp_path, lines, script)
    out = capsys.readouterr().out
    assert "only after a failed step" in out and "Nothing changed." in out and "Nothing is lost" in out
    assert state.trial is not None and state.trial.away and state.trial_ready


def test_d233_the_fight_is_a_command_of_the_game(tmp_path: Path, capsys: Any) -> None:
    """`trial fight` shows its terms and asks; then the narrator tells the start, and nothing has rolled."""
    ready_for_trial(tmp_path)
    offers = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", json.loads(FIGHT_ON)),))
    script = [*trial_turn("vigor", "agility", opens=True), LLMReply("Edda Marsh salutes you."), offers]
    lines = [*MISSED_PICKS, "trial fight", "trial", "y", "1", "trial fight", "n", "trial fight", "y", "/quit"]
    _code, state, _ = play(tmp_path, lines, script)
    out = capsys.readouterr().out
    assert "no Trial is on" in out
    assert "You fight alone, and nobody dies of it." in out and "You back off." in out
    assert "You fight Edda Marsh for your Trial." in out and "salutes you" in out
    assert state.in_trial_fight and state.checks_made == 0 and state.suggested[0].label == "Go for the ribs"


def test_d037_no_trial_is_available_early(tmp_path: Path, capsys: Any) -> None:
    _code, state, _ = play(tmp_path, [*started_game(), "trial", "/quit"], talk())
    assert "No Ascension Trial is due" in capsys.readouterr().out.replace("no Ascension", "No Ascension")
    assert state.checks_made == 0


def test_d037_the_ledger_names_progress_and_the_sheet_lists_it(capsys: Any) -> None:
    events: list[EventRecord] = [
        ("skill_gained", {"skill": "ember", "rank": 1, "rarity": "common"}),
        ("affinity_raised", {"affinity": "flame", "rank": 2}),
        ("title_earned", {"title": "survivor", "stat": "vigor", "bonus": 2}),
        ("injury_gained", {"stat": "vigor", "amount": 10, "reason": "a Breaking"}),
        ("xp_lost", {"amount": 50, "reason": "a Setback"}),
        ("trial_resolved", {"result": "setback", "evolution_due": False}),
        ("class_evolved", {"class_id": "ember_blade", "stat": "vigor", "bonus": 5}),
        ("shard_gained", {"kind": "affinity", "target": "flame", "rarity": "common", "fragment": False}),
    ]
    text = " ".join(ledger_lines(events))
    for expected in (
        "ember",
        "flame rank 2",
        "survivor",
        "Injury",
        "-50 XP",
        "Setback",
        "ember_blade",
        "Shard",
    ):
        assert expected in text
    state = GameState(
        stats=dict.fromkeys(STATS, 20),
        titles=["survivor"],
        injuries=[Injury(stat="vigor", amount=10)],
        shards=[Shard(kind="affinity", target="flame")],
    )
    assert WORLD.data is not None
    Console(width=120).print(sheet(state, WORLD))
    out = capsys.readouterr().out
    assert (
        "Titles: survivor" in out and "Injuries: vigor -10" in out and "Shards: Flame affinity shard" in out
    )


def test_d088_shards_and_fragments_show_the_names_players_read(capsys: Any) -> None:
    """The Tier 2 playtest: the sheet listed `tide fragment` for both kinds of fragment and skill shards by
    id, and fusing or absorbing spoke of `tide`, which players know as Water (D-088)."""
    assert WORLD.data is not None
    held = [
        Shard(kind="skill", target="tide", fragment=True),
        Shard(kind="affinity", target="tide", fragment=True),
        Shard(kind="skill", target="y_water_walk"),
    ]
    state = GameState(stats=dict.fromkeys(STATS, 20), shards=held)
    Console(width=200).print(sheet(state, WORLD))
    out = capsys.readouterr().out
    assert "Shards: Water skill fragment, Water affinity fragment, Water Walk skill shard" in out
    lines = ledger_lines(
        [
            ("shard_gained", {"kind": "skill", "target": "tide", "rarity": "common", "fragment": True}),
            ("shard_offered", {"element": "tide", "rarity": "common", "skills": ["y_water_walk"]}),
        ],
        WORLD.data,
    )
    assert "Shard: Water skill fragment (common)" in lines[0] and "common Water skill: Water Walk" in lines[1]
    assert element_id(WORLD.data, "Water") == "tide" and element_id(WORLD.data, "flame") == "flame"


def test_d037_skill_offers_and_evolutions_are_the_players_choice(capsys: Any) -> None:
    assert WORLD.data is not None
    data = WORLD.data.model_copy(
        update={
            "skills": (Skill(id="ember", name="Ember", rarity="common", classes=("wayfinder",)),),
            "evolutions": (
                Evolution(
                    id="tide_walker",
                    name="Tide Walker",
                    from_class="wayfinder",
                    primary="agility",
                    secondary="presence",
                ),
            ),
        }
    )
    sim = Simulation(GameState(stats=dict.fromkeys(STATS, 20)), RngStreams.from_seed(1), Rules(data, {}), 1)
    sim.emit("level_up", {"level": 1, "xp_spent": 0, "gains": {}, "free_points": 0})
    sim.emit("class_chosen", {"class_id": "wayfinder"})
    sim.emit("profession_chosen", {"profession": "alchemist"})
    sim.emit("skill_offered", {"level": 1, "options": ["ember"]})
    sim.emit("trial_resolved", {"result": "ascend", "evolution_due": True})
    _player_choices(sim, scripted(["1", "1"]), Console())
    assert sim.state.skills == {"ember": 1} and sim.state.class_id == "tide_walker"
    out = capsys.readouterr().out
    assert "Ember" in out and "Tide Walker" in out


def test_typed_oath_asks_first_and_a_no_keeps_the_turn(old_save: None, tmp_path: Path) -> None:
    """Old save (before D-059): the Dual Offer."""
    lines = [*OLD_GAME, "I swear to no one", "/quit"]
    _code, state, _ = play(tmp_path, lines, [*talk(), *narration()])
    assert state.level == 0 and not state.offer_resolved


def test_d033_swearing_and_levelling_show_the_full_sheet_and_prompt_for_the_free_point(
    old_save: None, tmp_path: Path, capsys: Any
) -> None:
    """Old save (before D-059): the Dual Offer."""
    grant = ToolCall("g", "grant_xp", {"kind": "milestone", "reason": "a great deed"})  # One level (D-256).
    lines = [*OLD_GAME, "1", "1", "1", "1", "1", "", "Do the deed", "2", "/quit"]
    check = ToolCall("c", "request_check", {"stat": "agility", "difficulty": "routine", "challenge_tier": 0})
    _code, state, _ = play(tmp_path, lines, [*talk(), *narration(), *narration(grant, check=check)])
    assert state.level == 2 and state.free_points == 0
    out = capsys.readouterr().out
    assert "Level 2!" in out and "Place your free point" in out
    assert out.count("The Ledger") >= 2
    assert "█" in out


def test_resume_shows_the_last_turn_and_a_downed_character(tmp_path: Path, capsys: Any) -> None:
    play(tmp_path, [*started_game(), "/quit"], talk())
    capsys.readouterr()
    code, state, _ = play(tmp_path, ["/quit"], [])
    assert code == 0 and state.name == "Wren"
    assert PROSE[:20] in capsys.readouterr().out


def test_end_of_input_saves_and_exits(tmp_path: Path, capsys: Any) -> None:
    code, _state, _ = play(tmp_path, NEW_GAME, talk())
    assert code == 0
    assert "Saved" in capsys.readouterr().out


def test_no_model_configured_says_what_to_do(tmp_path: Path, capsys: Any) -> None:
    code = main(
        ["play", "--db", str(tmp_path / "x.db"), "--config", str(tmp_path / "none.toml")], ask=scripted([])
    )
    assert code == 1
    assert "config.toml" in capsys.readouterr().out


def test_fresh_starts_a_new_timeline(tmp_path: Path) -> None:
    _c, _s, first = play(tmp_path, [*started_game(), "/quit"], talk())
    _c, _s, second = play(tmp_path, [*started_game(), "/quit"], talk(), "--fresh")
    assert first != second


def test_humans_choose_their_stat_and_affinity(tmp_path: Path) -> None:
    lines = ["Ana", "", "1", "1", "1", "nonsense", "a p v i r", "", "", "1", "1", "/quit"]
    _code, state, _ = play(tmp_path, lines, talk())
    assert state.age == 22
    assert state.stats["vigor"] == 24 + 3 + 0
    assert state.affinities == {"flame": 1}
    assert state.flaw and state.debt


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("I swear to Veshra", "veshra"),
        ("I accept the Open Hand", "veshra"),
        ("I refuse you both", "refuse"),
        ("Should I swear to Veshra?", None),
        ("I swear to no one", None),
        ("I swear to Kaul", None),
        ("I swear to Veshra and Ilvane", None),
        ("I walk away", None),
    ],
)
def test_spoken_choice_is_only_ever_a_clear_one(line: str, expected: str | None) -> None:
    state = GameState(opening_gods=["veshra", "ilvane"])
    assert spoken_choice(line, state, WORLD) == expected


def test_d032_a_missing_api_key_says_what_to_do(tmp_path: Path, capsys: Any, monkeypatch: Any) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("pantheon.config.load_env_file", lambda _: None)  # A real .env must not change this.
    config = tmp_path / "c.toml"
    config.write_text('[models]\nnarrator = "a-model"\n', encoding="utf-8")
    code = main(["play", "--db", str(tmp_path / "x.db"), "--config", str(config)], ask=scripted([]))
    assert code == 1
    assert ".env" in capsys.readouterr().out


def test_d032_env_file_supplies_settings_but_a_real_variable_wins(tmp_path: Path, monkeypatch: Any) -> None:
    env = tmp_path / ".env"
    env.write_text(
        '# note\nPANTHEON_A="from file"\nPANTHEON_B=from file\nPANTHEON_EMPTY=\nno separator\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("PANTHEON_B", "real")
    monkeypatch.delenv("PANTHEON_A", raising=False)
    monkeypatch.delenv("PANTHEON_EMPTY", raising=False)
    load_env_file(env)
    assert os.environ["PANTHEON_A"] == "from file"
    assert os.environ["PANTHEON_B"] == "real"
    assert "PANTHEON_EMPTY" not in os.environ
    monkeypatch.delenv("PANTHEON_A")
    load_env_file(tmp_path / "missing")


def opening_god_name(tmp_path: Path) -> tuple[str, str]:
    """The first god the seed-42 opening offers: its id and the name the player would type."""
    (tmp_path / "probe").mkdir()
    _code, probe, _ = play(tmp_path / "probe", [*NEW_GAME, "/quit"], talk())
    assert WORLD.data is not None
    god = probe.opening_gods[0]
    return god, next(g.name for g in WORLD.data.gods if g.id == god)


def test_typed_oath_answered_yes_swears_it(old_save: None, tmp_path: Path) -> None:
    """Old save (before D-059): the Dual Offer."""
    _god, name = opening_god_name(tmp_path)
    lines = [*OLD_GAME, f"I swear to {name}", "y", "1", "1", "1", "/quit"]
    _code, state, _ = play(tmp_path, lines, [*talk(), *narration()])
    assert state.level == 1 and len(state.oaths) == 1 and state.offer_resolved
    assert state.flags.get("unwritten_path") is not True


def test_refuse_command_leaves_the_character_unwritten(old_save: None, tmp_path: Path) -> None:
    """Old save (before D-059): the Dual Offer."""
    _code, state, _ = play(tmp_path, [*OLD_GAME, "/refuse", "/quit"], [*talk(), *narration()])
    assert state.level == 0 and state.offer_resolved and state.flags["unwritten_path"] is True


def test_swear_command_with_a_god_swears_that_gods_oath(old_save: None, tmp_path: Path) -> None:
    """Old save (before D-059): the Dual Offer."""
    god, _name = opening_god_name(tmp_path)
    lines = [*OLD_GAME, f"/swear {god}", "1", "1", "1", "/quit"]
    _code, state, _ = play(tmp_path, lines, [*talk(), *narration()])
    assert state.level == 1 and len(state.oaths) == 1


def test_a_rejected_offer_says_why_and_keeps_the_turn(old_save: None, tmp_path: Path, capsys: Any) -> None:
    """Old save (before D-059): the Dual Offer."""
    lines = [*OLD_GAME, "/swear nobody", "/quit"]
    _code, state, tid = play(tmp_path, lines, talk())
    assert "choice must be refuse or one of" in " ".join(capsys.readouterr().out.split())
    assert state.level == 0 and not state.offer_resolved
    with Database.open(tmp_path / "game.db") as db:
        assert db.last_turn(tid) == 1


def test_a_blank_line_asks_again_and_spends_no_turn(tmp_path: Path) -> None:
    _code, state, tid = play(tmp_path, [*started_game(), "", "   ", "/quit"], talk())
    assert state.level == 1
    with Database.open(tmp_path / "game.db") as db:
        assert db.last_turn(tid) == 1


def odds_state(level: int) -> GameState:
    return GameState(
        stats=dict.fromkeys(STATS, 30),
        level=level,
        created=True,
        flags={"opening.dual_offer_resolved": True},
    )


def test_d036_a_settled_check_shows_sure_and_an_impossible_one_shows_no_chance() -> None:
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "x"}
    sure = Action(label="Walk the plank", check=check)
    assert odds_text(odds_state(31), WORLD, sure) == " no roll"
    hopeless = Action(label="Lift the gate", check={**check, "challenge_tier": 5, "approach": "force"})
    assert odds_text(odds_state(1), WORLD, hopeless) == " Agility far beyond you"
    plain = Action(label="Wait")
    assert odds_text(odds_state(1), WORLD, plain) == ""


def test_d036_inspect_says_what_a_tag_rests_on_and_shows_sure_odds() -> None:
    state = odds_state(31)
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "the plank"}
    state.suggested = [Action(label="Walk the plank", check=check, tag="Held Line", cost="a splinter")]
    text = inspect_option(state, WORLD, "1")
    assert "Rests on: Held Line" in text and "No roll" in text and "far below you" in text
    assert "Cost or risk: a splinter" in text


def test_d037_the_ledger_marks_a_downed_character() -> None:
    assert any("Downed" in line for line in ledger_lines([("downed", {})]))


def test_play_gear_commands_use_the_engine_and_need_no_turn_D_047(tmp_path: Path, capsys: Any) -> None:
    """`use`, `equip` and `unequip` on `pantheon play`, the same engine commands session play has."""
    _code, _state, tid = play(tmp_path, [*started_game(), "/quit"], talk())
    db_path = tmp_path / "game.db"
    with Database.open(db_path) as db:
        db.commit_events(
            tid,
            db.last_turn(tid) + 1,
            [("item_changed", {"item": "dagger", "quantity": 1, "reason": "found"})],
            db.rng_state(tid),
        )
    capsys.readouterr()
    code = main(
        ["play", "--db", str(db_path), "--config", str(tmp_path / "none.toml")],
        ask=scripted(
            ["unequip weapon", "equip dagger", "use dagger", "unequip weapon", "equip sword", "/quit"]
        ),
        client=MockClient([]),
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "Equipped: dagger" in out
    assert "not something to use up" in out
    assert "Took off the weapon" in out
    assert "sword" in out and "Equipped: sword" not in out  # Not owned: refused, nothing changes.
    with Database.open(db_path) as db:
        assert db.load_state(tid).equipped == {}
        assert db.last_turn(tid) == 1  # Gear commands take no turn.


def test_d059_play_a_breaking_option_shows_its_price_and_breaches_on_yes(
    old_save: None, tmp_path: Path, capsys: Any
) -> None:
    """Oath S5 (J5): outside a fight only the breaking option is picked by number, after its price."""
    _code, sworn, _ = play(
        tmp_path, [*OLD_GAME, "1", "1", "1", "1", "1", "", "/quit"], [*talk(), *narration()]
    )
    [oath_id] = sworn.oaths
    oath = next(o for o in WORLD.data.oaths if o.id == oath_id) if WORLD.data else None
    assert oath is not None
    god = next(g.name for g in WORLD.data.gods if g.id == oath.god) if WORLD.data else ""
    tempting = [*ACTIONS[:2], {"label": "Break faith and run", "breaks": oath_id}]
    suggest = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": tempting}),))
    script = [*narration()[:2], suggest, *narration()]
    capsys.readouterr()
    lines = ["Wait for the dust", "1", "3", "n", "3", "y", "/quit"]
    _code, state, tid = play(tmp_path, lines, script)
    out = " ".join(capsys.readouterr().out.split())  # Rich wraps long lines.
    price = f"Breaks the {oath.name}: gifts suspended, Standing with {god} -20"
    assert f"Option 3, Break faith and run: {price}" in out
    assert "There is no list outside a fight" in out  # Option 1 breaks nothing.
    assert out.count(price) >= 3 and "You back off" in out
    assert state.breached == [oath_id]
    with Database.open(tmp_path / "game.db") as db:
        breached = [e["payload"] for e in db.events(tid) if e["type"] == "oath_breached"]
        assert db.recent_turns(tid, 1)[0][0] == "Break faith and run"
    assert breached == [{"oath": oath_id, "god": oath.god, "by": "choice"}]


def test_d119_closing_the_ledger_at_creation_walks_the_unwritten_path(tmp_path: Path, capsys: Any) -> None:
    _code, state, _ = play(tmp_path, [*OLD_GAME, "2"], talk())
    assert state.unwritten and state.level == 0 and not state.awakened and state.skill_offers
    out = capsys.readouterr().out
    assert "The harder road" in out


def test_d194_a_new_game_with_a_wild_rite() -> None:
    """The terminal asks for the rite too; a wild one asks for no second affinity."""
    answers = iter([*OLD_GAME, "3", "ordinary", "wild"])
    rules = Rules(WORLD.data, {})  # type: ignore[arg-type]
    sim = Simulation(GameState(), RngStreams.from_seed(1), rules, 0)
    _create_character(sim, lambda _: next(answers), Console(quiet=True))
    assert len(sim.state.affinities) == 3 and next(answers, None) is None


def test_d206_a_new_game_with_a_fated_start() -> None:
    """The terminal asks for the fate before the rite, whose own line then tells the fated odds."""
    answers, out = iter([*OLD_GAME, "3", "fated", "usual", "space"]), io.StringIO()
    rules = Rules(WORLD.data, {})  # type: ignore[arg-type]
    sim = Simulation(GameState(), RngStreams.from_seed(1), rules, 0)
    _create_character(sim, lambda _: next(answers), Console(file=out, width=400))
    assert sim.state.fated and "space" in sim.state.affinities and next(answers, None) is None
    assert FATED_RITES["usual"] in out.getvalue() and "1 time in 4 a third" not in out.getvalue()


def test_d247_a_new_game_with_a_rare_first_and_a_common_second() -> None:
    """The affinity comes after the road, whose rules decide the list; the second leaves the first out."""
    human = ["Ana", "", "humans", "vigor", "2", "a p v i r", "", "", "affinity"]
    answers, out = iter([*human, "blood", "ordinary", "usual", "frost"]), io.StringIO()
    rules = Rules(WORLD.data, {})  # type: ignore[arg-type]
    sim = Simulation(GameState(), RngStreams.from_seed(1), rules, 0)
    _create_character(sim, lambda _: next(answers), Console(file=out, width=400))
    assert {"blood", "frost"} <= set(sim.state.affinities) and next(answers, None) is None
    first, second = out.getvalue().split("Your innate affinity")[1].split("The second affinity to wake")
    assert "blood" in first and ". Blood\n" not in second and ". Frost\n" in second


@pytest.mark.parametrize("second", ["", "spirit"])
def test_mas1_a_new_game_on_the_affinity_rules(tmp_path: Path, capsys: Any, second: str) -> None:
    """MA.S1 end to end: the third road reads the Ledger on the affinity rules (D-136): the rite, two skill
    picks, no class, then a turn. The second affinity is rolled, or Spirit when asked for (MP.S2)."""
    lines = [*OLD_GAME, "3", "ordinary", "usual", second, "1", "1", "1", "1", "", "/sheet", "/quit"]
    code, state, _ = play(tmp_path, lines, talk(), "--seed", "1")  # A seed that wakes two.
    assert code == 0
    assert state.ruleset == "affinity" and state.class_id is None and state.level == 1
    assert len(state.affinities) == 2 and not state.skill_offers and state.profession is not None
    assert ("spirit" in state.affinities) == bool(second)
    assert len(state.skills) == 3  # The Origin skill and one pick for each awake affinity (D-214).
    out = capsys.readouterr().out
    assert "The Ledger reads:" in out and out.count("Pick your one starting skill for ") == 2
    assert PROSE[:20] in out
