"""D-233, MF8.S10b: a Trial can be a fight against one elite foe of the next Tier instead of a scene."""

import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import foe_hp, trial_fight, trials
from pantheon.engine.checks import Outcome
from pantheon.engine.state import WON, Fight, GameState, Vow
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.narrator.fallback import render
from pantheon.narrator.loop import scribe_prompt, trial_notes, trial_opening, turn_tools
from pantheon.ui.cli import tier_cards
from tests.conftest import WORLD
from tests.engine import test_magic
from tests.engine.test_companion import joined
from tests.engine.test_deeds import check, feat
from tests.engine.test_rest_skills_regions import DATA
from tests.test_rules_cards import check_text
from tests.test_session import SUGGEST, Game, _screen, ready_for_trial
from tests.test_trial_d233 import BAR, QUARTER, RULES, due, refused, sim_of, unwritten
from tests.trial_scene import FIGHT_ON, FOE, JUDGE, STRIKE, open_session, open_trial

force = test_magic.force
WIN, LOSE = Outcome.SUCCESS, Outcome.FAILURE


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def fought(state: GameState | None = None, **foe: Any) -> Simulation:
    """A Trial taken as a fight."""
    sim = sim_of(state or due())
    trials.begin(sim)
    if sim.trial_opens:
        told = apply_tool(sim, "set_trial", {**JUDGE, "asks": "to stand your ground", "foe": {**FOE, **foe}})
        assert told.accepted, told.reason
    trials.fight(sim)
    return sim


def its(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def weak(sim: Simulation) -> None:
    """One blow from falling, and not on its guard."""
    its(sim).foes[0].hp, its(sim).foes[0].intent = 1, "strike"


def move(sim: Simulation, **more: Any) -> dict[str, Any]:
    told = apply_tool(sim, "fight_move", {**STRIKE, **more})
    assert told.accepted, told.reason
    return told.data


def fall(sim: Simulation, left: int) -> dict[str, Any]:
    """The character's last move: the foe is at `left` percent of its HP as the blow lands."""
    foe = its(sim).foes[0]
    foe.hp, foe.intent = foe.max_hp * left // 100, "strike"
    sim.state.wounds = sim.state.max_hp - 1
    return move(sim)


def ended(sim: Simulation) -> dict[str, Any]:
    return next(p for t, p in sim.events if t == "trial_resolved")


def kinds(sim: Simulation) -> set[str]:
    return {t for t, _ in sim.events}


# J6: the fight way ------------------------------------------------------------------------------------------


def test_d233_the_fight_way(force: Any) -> None:
    """One elite foe a Tier up, alone. Beaten, it ascends, and pays nothing else."""
    sim = fought()
    fight, foe = its(sim), its(sim).foes[0]
    assert (foe.name, foe.tier, foe.threat, foe.creature) == ("Edda Marsh", 2, "elite", None)
    assert fight.trial and len(fight.foes) == 1 and fight.ally is None and foe.hp == foe.max_hp
    force(WIN)
    weak(sim)
    told = move(sim)
    assert "passed" in told["summary"] and sim.state.level == 11 and sim.state.xp == 0
    assert not sim.state.in_trial and sim.state.fight is None and ended(sim)["result"] == "ascend"
    assert next(p for t, p in sim.events if t == "fight_ended")["result"] not in WON
    assert not kinds(sim) & {"xp_gained", "loot_granted", "currency_changed", "item_changed", "rare_offered"}
    assert sim.last_roll is None and not sim.checks  # Nothing may hang on its roll.


@pytest.mark.parametrize(("left", "ends"), [(50, "setback"), (51, "breaking"), (100, "breaking")])
def test_d233_a_fall_ends_the_trial_at_once(force: Any, left: int, ends: str) -> None:
    """Near when the foe has half its HP or less; never a Last Breath mark, and 1 HP left."""
    sim = fought()
    force(LOSE)
    told = fall(sim, left)["summary"]
    assert "over" in told and "now shows" not in told  # No next move from a foe whose fight just ended.
    state = sim.state
    assert ended(sim)["result"] == ends and state.xp == BAR - QUARTER and state.level == 10
    assert (len(state.injuries), state.trial_kept) == ((0, True) if ends == "setback" else (1, False))
    assert state.hp == 1 and not state.downed and not state.last_breath and state.fight is None
    assert state.trial_recovery and not state.grudges
    assert not kinds(sim) & {"last_breath", "reckoning", "grudge_formed"}


def test_d233_what_was_won_in_the_fight_counts_next_time(force: Any) -> None:
    """The foe starts with less, and near is still half of its full HP."""
    sim = fought(due(trial_kept=True))
    foe = its(sim).foes[0]
    assert foe.hp == math.ceil(foe.max_hp * DATA.trial.kept_foe_percent / 100) < foe.max_hp
    assert trials.can_yield(sim.state, DATA)
    foe.hp = foe.max_hp // 2
    assert not trials.can_yield(sim.state, DATA)
    force(LOSE)
    fall(sim, 51)
    assert ended(sim)["result"] == "breaking"


def test_d233_yielding_the_fight(force: Any) -> None:
    """Open only while a fall would be a Breaking: the same price, no Injury, nothing kept."""
    sim = fought()
    trials.give_in(sim)
    assert ended(sim)["yielded"] and sim.state.xp == BAR - QUARTER
    assert not sim.state.injuries and not sim.state.trial_kept and sim.state.fight is None
    late = fought()
    its(late).foes[0].hp //= 2
    with pytest.raises(Rejected, match="half its HP"):
        trials.give_in(late)


def test_d233_one_way_shuts_the_other(force: Any) -> None:
    sim = fought()
    with pytest.raises(Rejected, match="the fight is on"):
        trials.leave(sim)
    with pytest.raises(Rejected, match="on already"):
        trials.fight(sim)
    assert "only its own moves" in refused(sim, "request_check", {"stat": "vigor"} | _STEP)
    scene = sim_of(due())
    open_trial(scene)
    force(WIN)
    assert apply_tool(scene, "request_check", {"stat": "vigor"} | _STEP).accepted
    with pytest.raises(Rejected, match="no fight any more"):
        trials.fight(scene)
    with pytest.raises(Rejected, match="no Trial is on"):
        trials.fight(sim_of(due()))


_STEP = {"difficulty": "routine", "challenge_tier": 2, "stakes": "the Trial", "trial": True}


def test_d233_the_foe_is_the_same_after_leaving() -> None:
    sim = sim_of(due())
    trials.begin(sim)
    assert apply_tool(sim, "set_trial", {**JUDGE, "asks": "to stand"}).accepted
    trials.leave(sim)
    trials.begin(sim)
    trials.fight(sim)
    assert its(sim).foes[0].name == "Edda Marsh"


def test_d233_a_trial_opened_before_it_had_a_foe_gets_one() -> None:
    sim = sim_of(due())
    open_trial(sim)
    assert sim.state.trial is not None
    sim.state.trial.foe = None
    trials.leave(sim)
    trials.begin(sim)
    assert sim.state.trial.foe is not None and sim.state.trial.foe.name == "the champion"
    trials.fight(sim)
    assert its(sim).foes[0].name == "the champion"


def test_d233_a_crossing_is_fought_the_same(force: Any) -> None:
    sim = sim_of(unwritten())
    open_trial(sim)
    trials.fight(sim)
    assert its(sim).foes[0].tier == 1
    force(WIN)
    weak(sim)
    assert "Crossing is over and passed" in move(sim)["summary"] and sim.state.tier == 1


# What it is no part of --------------------------------------------------------------------------------------


def test_d233_the_foe_is_named_by_the_rules_of_any_foe() -> None:
    sim = sim_of(due())
    trials.begin(sim)
    ask = {**JUDGE, "asks": "to stand"}
    for foe, says in (
        ({"name": "Edda"}, "say what creature"),
        ({"name": "Edda", "person": True, "creature": "wolf"}, "say what creature"),
        ({"name": "The 3 Sisters", "person": True}, "without digits"),
        ({"name": "Ash", "creature": "wolf", "affinity": "cheese"}, "affinity must be one of"),
    ):
        assert says in refused(sim, "set_trial", {**ask, "foe": foe})
    refused(sim, "set_trial", {k: v for k, v in ask.items() if k != "foe"})
    assert apply_tool(sim, "set_trial", {**ask, "foe": {"name": "Ash", "creature": "wolf"}}).accepted


def test_d233_nobody_runs_from_it_ends_it_in_words_or_studies_it() -> None:
    sim = fought(name="Ash", person=False, creature="wolf")
    assert "yield" in refused(sim, "fight_move", {"move": "flee", "stat": "agility"})
    assert "teaches nothing" in refused(sim, "fight_move", {**STRIKE, "move": "study"})
    assert "only its own moves" in refused(sim, "end_fight", {"reason": "it bows"})
    assert "only its own moves" in refused(sim, "grant_xp", {"kind": "minor", "reason": "a push"})


@pytest.mark.parametrize("creature", [None, "wolf"])
def test_d233_the_fight_counts_for_nothing_else(force: Any, creature: str | None) -> None:
    """No Codex point, title, vow or companion. Its people are beaten, not slain."""
    vow = Vow(
        id=1, words="I will take no life", kind="rule", target="people", size="great", tier=1, need=1, turn=1
    )
    sim = fought(due(vows=[vow]), name="Ash", person=creature is None, creature=creature or "")
    force(WIN)
    weak(sim)
    move(sim)
    assert not kinds(sim) & {"vow_broken", "vow_progressed", "creature_learned"}
    assert not sim.claims and not sim.rare_claims and sim.deeds.fight is None
    assert all(not c.down and not c.settled for c in sim.state.creatures.values())


def test_d233_talking_the_foe_round_wins_it(force: Any) -> None:
    sim = fought()
    force(WIN)
    weak(sim)
    move(sim, move="settle", stat="presence")
    assert ended(sim)["result"] == "ascend" and "xp_gained" not in kinds(sim)


def test_d233_the_narrator_is_told_that_it_is_fought() -> None:
    told = due_material(fought().state, WORLD, 6)
    assert "it is fought" in told and "beat Edda Marsh to win it" in told and "request_check" not in told


# What the player reads before it, and at every turn of it ---------------------------------------------------


@pytest.mark.parametrize("state", [due(), due(trial_kept=True), unwritten()], ids=["new", "kept", "crossing"])
def test_d233_the_fight_card(state: GameState) -> None:
    """The card tells its terms in plain words, and changes nothing."""
    sim = sim_of(state)
    open_trial(sim)
    before = sim.state.model_dump()
    shown = tier_cards.before_fight(sim.state, RULES)
    check_text(shown["about"], sim.state)
    said = " ".join(shown["about"]["does"])
    for part in ("alone", "nobody dies", "no XP and no loot", "Injury", "can't run", "50\u00a0% of their HP"):
        assert part in said, part
    assert sim.state.model_dump() == before
    assert ("XP in your bar" in shown["stakes"]) == (not state.unwritten)


def test_d233_the_cards_numbers_are_the_engines(force: Any) -> None:
    """That many Successes bring the foe down, and that many of its plain strikes leave the character up."""
    ready = sim_of(due())
    open_trial(ready)
    said = trial_fight.terms(ready.state, RULES)
    assert not said.attack and said.hits > 1 and said.strikes > 1
    stat = foe_hp.best_stat(ready.state)

    sim = fought()
    force(WIN)
    for left in range(said.hits, 0, -1):
        assert sim.state.in_trial_fight, left
        its(sim).foes[0].intent, sim.state.wounds = "strike", 0
        move(sim, stat=stat)
    assert ended(sim)["result"] == "ascend"

    down = fought()
    force(LOSE)
    for left in range(said.strikes, 0, -1):
        its(down).foes[0].intent = "strike"
        move(down, stat=stat)
        assert down.state.in_trial_fight, left
    its(down).foes[0].intent = "strike"
    move(down, stat=stat)
    assert ended(down)["result"] == "breaking"


def test_d233_nothing_done_in_a_trials_fight_earns_a_title() -> None:
    sim = fought()
    rows = (feat("lucky", "check_resolved", "event.odds <= 10 and event.passed"),)
    sim.rules = replace(sim.rules, data=sim.rules.data.model_copy(update={"titles": rows}))
    sim.emit("check_resolved", check(1))
    assert sim.state.in_trial_fight and sim.claims == {}
    sim.state.fight = None
    sim.emit("check_resolved", check(2))
    assert sim.claims == {"lucky": "c2"}


def test_d233_a_head_start_saves_a_success() -> None:
    """At three quarters of its HP the foe took as many Successes as at full HP, so what was won did not
    count: 0 more wins in 400 fights."""
    ready, again = sim_of(due()), sim_of(due(trial_kept=True))
    open_trial(ready)
    open_trial(again)
    assert trial_fight.terms(again.state, RULES).hits < trial_fight.terms(ready.state, RULES).hits


def test_d233_a_stronger_attack_skill_is_the_one_named() -> None:
    state = due(skills={"water_lash": 5}, affinities={"tide": 3})
    sim = sim_of(state)
    open_trial(sim)
    plain = sim_of(due())
    open_trial(plain)
    with_skill, without = (trial_fight.terms(s.state, RULES) for s in (sim, plain))
    assert with_skill.attack == "Water Lash" and not without.attack
    assert with_skill.hits <= without.hits and with_skill.odds.chance > without.odds.chance


def test_d233_the_ways_open_now() -> None:
    sim = sim_of(due())
    open_trial(sim)
    row = _ways(sim)["fight"]
    assert (
        row["label"].startswith("Fight ")
        and row["odds"].endswith(" to hit")
        and " +" in row["odds"]
        and "plain attacks" in row["rule"]
    )
    trials.fight(sim)
    assert set(_ways(sim)) == {"yield"}
    its(sim).foes[0].hp //= 2
    now = tier_cards.trial_now(sim.state, RULES)
    assert now is not None and not now["ways"] and "you get no Injury" in now["line"]


def _ways(sim: Simulation) -> dict[str, Any]:
    now = tier_cards.trial_now(sim.state, RULES)
    assert now is not None
    return {w["id"]: w for w in now["ways"]}


def test_d233_the_page_through_a_fight(game: Game, tmp_path: Path, force: Any) -> None:
    """The card, going ahead, each move and yielding: the screen's version changes, or the page stays on
    "Sent" (LESSONS ui)."""
    ready_for_trial(game)
    open_session(game, "vigor", "resolve")
    seen = [_screen(game, tmp_path)]

    def moved() -> dict[str, Any]:
        seen.append(_screen(game, tmp_path))
        assert seen[-1]["version"] != seen[-2]["version"]
        return seen[-1]

    turn = game.state()[1]
    assert game("trial", "fight")[0] == 0
    assert "Fight Edda Marsh" in moved()["preview"]["text"]
    assert game("abandon")[0] == 0
    assert moved()["preview"] is None and game.state()[0].fight is None
    assert game("trial", "fight")[0] == 0
    moved()
    code, out = game("go")
    assert code == 0 and "as a fight against Edda Marsh" in out and "never flee" in out, out
    assert game.narrate("Edda Marsh walked out onto the salt.")[0] == 0
    assert game("tool", "suggest_actions", FIGHT_ON)[0] == 0
    code, out = game("commit")
    assert code == 0 and "You fight Edda Marsh for your Trial." in out, out
    on_now = moved()
    assert game.state()[1] == turn + 1  # A turn of the story.
    assert on_now["fight"]["foes"][0]["name"] == "Edda Marsh" and on_now["trial_row"] is None
    assert "beat Edda Marsh" in on_now["trial_now"]["line"]
    assert [w["id"] for w in on_now["trial_now"]["ways"]] == ["yield"]
    assert game("trial", "leave")[0] == 1 and game("trial", "fight")[0] == 1

    force(WIN)
    code, out = game("begin", "--option", "1")
    assert code == 0 and "<<CHECK>>" in out, out
    assert game.narrate("She came in low.\n\n<<CHECK>>\n\nHer lip split.")[0] == 0
    assert game("tool", "suggest_actions", FIGHT_ON)[0] == 0
    assert game("commit")[0] == 0
    assert moved()["trial_now"]["ways"]
    assert game("trial", "yield")[0] == 0
    moved()
    assert game("go")[0] == 0
    over = moved()
    assert over["trial_now"] is None and over["fight"] is None
    assert over["trial_end"]["label"] == "Ascension Trial: Yielded"


_BLOWS = ("Steel rang", "Boots slid", "Dust rose", "Someone shouted", "Her shadow turned", "A shield split")


def test_d233_the_page_when_the_fight_is_won(game: Game, tmp_path: Path, force: Any) -> None:
    ready_for_trial(game)
    open_session(game, "vigor", "resolve")
    for args in (["trial", "fight"], ["go"]):
        assert game(*args)[0] == 0
    assert game.narrate("Edda Marsh walked out onto the salt.")[0] == 0
    assert game("tool", "suggest_actions", FIGHT_ON)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    force(WIN)
    for _ in range(12):
        code, out = game("begin", "--option", "1")
        assert code == 0, out
        won = "The fight ended" in out
        prose = (
            f"Round {['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight'][game.state()[1] % 8]}"
        )
        assert game.narrate(f"{prose} on the salt.\n\n<<CHECK>>\n\nShe gave ground.")[0] == 0
        assert game("tool", "suggest_actions", SUGGEST if won else FIGHT_ON)[0] == 0
        code, out = game("commit")
        assert code == 0, out
        if won:
            break
    shown = _screen(game, tmp_path)
    assert game.state()[0].level == 11 and "Ascension Trial: Ascend" in out
    assert "success" in out and "Ascend," not in out  # The move keeps its own result.
    assert shown["trial_end"]["label"] == "Ascension Trial: Ascend" and shown["fight"] is None


# The narrator -----------------------------------------------------------------------------------------------


def test_d233_the_tools_of_its_turns() -> None:
    """Only a move of the fight before the prose, and nothing that pays after it."""
    state = fought().state
    assert turn_tools(state, "I swing") == ("fight_move",)
    assert not turn_tools(state, "[I take the fight.]")
    after = turn_tools(state, "I swing", narrated=True, checked=True)
    assert "suggest_actions" in after and not {"grant_xp", "end_fight", "remember_deed"} & set(after)


def test_d233_the_narrator_is_told_who_may_judge() -> None:
    """Two plays of the test scene named a friend as the Witness, twice each, and lost their own opening."""
    trial, crossing = sim_of(due()), sim_of(unwritten())
    trials.begin(trial)
    trials.begin(crossing)
    assert "never a person" in trial_opening(trial) and "witness_kind people" not in trial_opening(trial)
    assert "witness_kind people" in trial_opening(crossing)


def test_d233_what_the_narrator_is_told_at_its_start_and_end(force: Any) -> None:
    sim = fought()
    assert "Nobody has moved yet" in trial_notes(sim) and "approaches" not in trial_notes(sim)
    assert "Nobody has moved" not in trial_notes(sim_of(sim.state))
    assert "never flee" in scribe_prompt(("suggest_actions",), trial=sim.state)
    sim.events = [e for e in sim.events if e[0] != "trial_opened"]  # That was the turn before.
    assert "You fight Edda Marsh" in render(sim)
    force(WIN)
    weak(sim)
    sim.events.clear()
    move(sim)
    told = trial_notes(sim)
    assert "The fight ended" in told and "Nobody dies" in told and "goes on" not in told
    assert "nothing before the <<CHECK>> line" in told  # The dice tell it first, as in a step.
    assert "you passed" in render(sim)


def test_d233_with_no_moves_from_the_narrator_the_engine_offers_three() -> None:
    sim = fought()
    assert trial_fight.ensure(sim)
    assert [a.check["move"] for a in sim.state.suggested if a.check] == ["attack", "guard", "settle"]
    assert not trial_fight.ensure(sim) and not trial_fight.ensure(sim_of(due()))


def test_d233_no_companion_joins_it() -> None:
    sim = joined()
    sim.state.level, sim.state.xp = 10, BAR
    open_trial(sim)
    trials.fight(sim)
    assert its(sim).ally is None and len(its(sim).foes) == 1
