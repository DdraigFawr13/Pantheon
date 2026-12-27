"""D-233, MF8.S10a: a Trial is a scene in up to three steps, each one the player's choice."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import preview, trials
from pantheon.engine.checks import Outcome
from pantheon.engine.legend_back import find
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import EventRecord, GameState, KeptVow, Npc, apply_event, renown_cost, xp_to_next
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_terms
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli import tier_cards
from tests.conftest import WORLD
from tests.engine import test_magic
from tests.engine.test_rest_skills_regions import DATA, rules
from tests.test_rules_cards import check_text, somebody
from tests.test_session import SUGGEST, Game, _screen, ready_for_trial
from tests.trial_scene import JUDGE, SCENE, approaches, open_session, open_trial, step, step_check, tell

force = test_magic.force
RULES = rules(DATA)
BAR = xp_to_next(10)
QUARTER = BAR // 4
PASS, FAIL = Outcome.SUCCESS, Outcome.FAILURE
FRIEND = Npc(id="hale", name="Hale", role="smith", disposition="friendly", tier=1, turn=1)


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def due(**more: Any) -> GameState:
    return somebody(**{"awakened": True, "level": 10, "xp": BAR, "affinity_values": {"tide": 20}, **more})


def unwritten(**more: Any) -> GameState:
    stats = somebody().stats
    return GameState(**{"flags": {"unwritten_path": True}, "stats": stats, "renown": 1, **more})


def sim_of(state: GameState, seed: int = 3) -> Simulation:
    return Simulation(state, RngStreams.from_seed(seed), RULES, 5)


def on(**more: Any) -> Simulation:
    sim = sim_of(due(**more))
    open_trial(sim)
    return sim


def played(force: Any, *outcomes: Outcome, state: GameState | None = None) -> Simulation:
    sim = sim_of(state or due())
    open_trial(sim)
    for outcome in outcomes:
        force(outcome)
        step(sim)
    return sim


def refused(sim: Simulation, tool: str, args: dict[str, Any]) -> str:
    told = apply_tool(sim, tool, args)
    assert not told.accepted, tool
    return told.reason


# J1: the steps ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rolls", "ends"),
    [
        ((PASS, PASS), "ascend"),
        ((Outcome.SUCCESS_AT_COST, FAIL, Outcome.TRIUMPH), "ascend"),
        ((FAIL, PASS, PASS), "ascend"),
        ((PASS, FAIL, FAIL), "setback"),
        ((FAIL, PASS, FAIL), "setback"),
        ((FAIL, FAIL), "breaking"),
    ],
)
def test_d233_two_passed_steps_ascend(force: Any, rolls: tuple[Outcome, ...], ends: str) -> None:
    sim = played(force, *rolls[:-1])
    assert sim.state.in_trial  # Not over a step early.
    force(rolls[-1])
    told = step(sim)
    result = next(p["result"] for t, p in sim.events if t == "trial_resolved")
    assert result == ends and sim.state.trial is None and not sim.checks
    assert ("Tier 2" in told["summary"]) == (ends == "ascend")
    assert sim.state.level == (11 if ends == "ascend" else 10)
    assert not any(t == "xp_gained" for t, _ in sim.events)


def test_d233_a_step_is_one_a_turn_and_nothing_hangs_on_its_roll(force: Any) -> None:
    sim = on()
    force(FAIL)
    told = apply_tool(sim, "request_check", step_check(sim))
    assert told.accepted and "One step" not in told.data["summary"]
    assert "one step" in refused(sim, "request_check", step_check(sim))
    hurt = {"kind": "damage", "source": told.data["check_id"], "reason": "the Trial"}
    refused(sim, "apply_effect", hurt)
    refused(sim, "grant_xp", {"kind": "minor", "reason": "the step", "check_id": told.data["check_id"]})
    assert sim.last_check is None and sim.last_roll is None  # No reroll turns it either.


def test_d233_a_crossing_is_the_same_scene_judged_by_people(force: Any) -> None:
    sim = sim_of(unwritten())
    trials.begin(sim)
    judge = {**JUDGE, "asks": "to stand your ground"}
    assert "people judge a Crossing" in refused(sim, "set_trial", judge)
    assert apply_tool(
        sim, "set_trial", {**judge, "witness": "the ferry folk", "witness_kind": "people"}
    ).accepted
    force(PASS)
    step(sim)
    step(sim)
    assert sim.state.tier == 1 and sim.state.level == 0 and sim.state.trial_witness is None

    late = unwritten(renown=10, renown_tier=1, xp=renown_cost(10))
    lost = played(force, FAIL, FAIL, state=late)
    assert lost.state.xp == renown_cost(10) - renown_cost(10) // 4
    first = played(force, FAIL, FAIL, state=unwritten())  # Its first asks for no bar, so nothing goes.
    assert first.state.xp == 0 and first.state.injuries and first.state.trial_recovery


# J2: stats and help -----------------------------------------------------------------------------------------


def test_d233_no_stat_twice_in_a_row_and_each_help_once(force: Any) -> None:
    sim = on(npcs=[FRIEND])
    friend = {"kind": "person", "name": "Hale"}
    force(PASS)
    assert step(sim, stat="vigor", helped_by=friend)["check_id"]
    sim.events = []
    assert "another stat" in refused(sim, "request_check", step_check(sim, stat="vigor"))
    assert "helped once" in refused(sim, "request_check", step_check(sim, stat="agility", helped_by=friend))
    nobody = {"kind": "person", "name": "Mara"}
    assert "no person called" in refused(sim, "request_check", step_check(sim, helped_by=nobody))
    force(FAIL)
    step(sim, stat="agility")
    step(sim, stat="vigor")  # Two apart is fine.
    assert not sim.state.in_trial


def test_d233_only_what_is_the_characters_own_helps() -> None:
    title, oath = DATA.titles[0], DATA.oaths[0]
    gear = next(i for i in DATA.items if i.kind == "armour" and i.rarity == "uncommon")
    plain = next(i for i in DATA.items if i.kind == "weapon" and i.rarity == "common")
    mine = due(
        npcs=[FRIEND, Npc(id="osk", name="Osk", role="guard", disposition="neutral", tier=1, turn=1)],
        titles=[title.id],
        oaths=[oath.id],
        vows_kept=[KeptVow(kind="jobs", step=1, words="Bring the bell home"), KeptVow(kind="jobs", step=1)],
        equipped={"armour": gear.id, "weapon": plain.id},
    )
    names = {h.name for h in trials.helps(mine, DATA)}
    assert names == {"Hale", oath.name, title.name, "Bring the bell home", gear.name}
    assert oath.name not in {
        h.name for h in trials.helps(mine.model_copy(update={"breached": [oath.id]}), DATA)
    }


def test_d233_a_plan_is_a_piece_of_the_players_own_move() -> None:
    sim = on()
    sim.said = "I ring the bell backwards so it cracks"
    offered = {"kind": "plan", "name": "ask the crowd to sing"}
    assert "player's own typed move" in refused(sim, "request_check", step_check(sim, helped_by=offered))
    typed = {"kind": "plan", "name": "ring the bell backwards"}
    step(sim, helped_by=typed)
    assert sim.state.trial is not None and sim.state.trial.helped == ["plan:"]
    sim.events = []
    assert "a plan has helped once" in refused(sim, "request_check", step_check(sim, helped_by=typed))


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"difficulty": "hard"}, "routine at challenge_tier 2"),
        ({"challenge_tier": 1}, "routine at challenge_tier 2"),
        ({"trial": False}, "set trial"),
        ({"grave": True, "warning": "it may kill"}, "never grave"),
        ({"study": "crab"}, "goes with no study"),
    ],
)
def test_d233_a_step_is_routine_a_tier_up_and_for_the_trial_alone(more: dict[str, Any], says: str) -> None:
    assert says in refused(on(), "request_check", step_check(on(), **more))


def test_d233_the_scene_ends_on_two_or_three_approaches() -> None:
    sim = on()
    sim.emit("trial_step", {"check_id": "c1", "stat": "vigor", "help": None, "passed": True})

    def says(text: str) -> str:
        return refused(sim, "suggest_actions", json.loads(text))

    assert "2 or 3 approaches" in says(approaches("agility"))
    assert "2 or 3 approaches" in says(approaches("agility", "resolve", "presence", "intellect"))
    assert "a stat of its own" in says(approaches("agility", "agility"))
    assert "another stat" in says(approaches("agility", "vigor"))
    assert "check with trial" in says(SUGGEST)
    plan = {"kind": "plan", "name": "sing along"}
    assert "player's own to type" in says(approaches("agility", "resolve", helped_by=plan))
    assert apply_tool(sim, "suggest_actions", json.loads(approaches("agility", "resolve"))).accepted


# J3: odds ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("helped", [False, True])
@pytest.mark.parametrize("state", [due(npcs=[FRIEND], rested=True), unwritten(npcs=[FRIEND])], ids=["l", "u"])
def test_d233_the_step_rolls_at_the_odds_shown(state: GameState, helped: bool) -> None:
    sim = sim_of(state.model_copy(deep=True))  # A night at home never helps a Trial, so nor do its odds.
    open_trial(sim)
    check = step_check(sim, **({"helped_by": {"kind": "person", "name": "Hale"}} if helped else {}))
    seen = check_terms(sim.state, DATA, check).odds
    mine = preview.modifier(sim.state, DATA, check)
    assert ("Hale" in str(mine.parts)) is helped and mine.total == seen.modifier
    step(sim, **check)
    rolled = next(p for t, p in sim.events if t == "check_resolved")
    assert (seen.modifier, seen.needed) == (rolled["modifier"], rolled["needed"])


# J4: what each end costs ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rolls", "kept", "hurt"), [((PASS, FAIL, FAIL), True, 0), ((FAIL, FAIL), False, 1)], ids=["near", "far"]
)
def test_d233_what_each_end_costs(force: Any, rolls: tuple[Outcome, ...], kept: bool, hurt: int) -> None:
    state = due(xp=BAR + 923)  # XP past the bar counts.
    sim = played(force, *rolls, state=state)
    now = sim.state
    assert now.xp == BAR + 923 - QUARTER and len(now.injuries) == hurt
    assert now.trial_recovery and now.trial_kept is kept and now.trial_ready
    card = tier_cards.after_trial(now, DATA, sim.events)
    assert card is not None and f"You lost {QUARTER:,} XP." in card["say"]
    assert ("counts next time" in card["say"]) is kept and ("Injury" in card["say"]) is bool(hurt)

    now.trial_recovery = False
    again = sim_of(now)
    trials.begin(again)
    other = {**JUDGE, "witness": "the deep water", "asks": "to stand"}
    assert "same Witness judges again" in refused(again, "set_trial", other)
    assert apply_tool(again, "set_trial", trials.filled(again.state, DATA)).accepted
    assert again.state.trial is not None and again.state.trial.passed == int(kept)
    assert not again.state.trial_kept  # It counts for one try only.
    if kept:
        force(FAIL)
        step(again)
        step(again)
        assert again.state.injuries and not again.state.trial_kept  # Nothing was passed in this try.


def test_d233_the_price_is_never_more_than_the_xp_held() -> None:
    assert trials.price(due(xp=100), DATA) == 100


# J5: leaving and yielding -----------------------------------------------------------------------------------


def test_d233_leaving_is_free_until_the_first_roll(force: Any) -> None:
    sim = on()
    before = sim.state.model_copy(deep=True)
    trials.leave(sim)
    assert not sim.state.in_trial and sim.state.trial_ready and not sim.state.trial_recovery
    assert sim.state.xp == before.xp
    assert "walked away" in due_material(sim.state, WORLD, sim.turn)
    assert apply_tool(sim, "advance_time", {"span": "days", "count": 1, "reason": "a walk"}).accepted
    trials.begin(sim)
    assert sim.state.trial == before.trial and not sim.trial_opens  # The same one waited.
    force(FAIL)
    step(sim)
    with pytest.raises(Rejected, match="can't be left"):
        trials.leave(sim)


def test_d233_yielding_costs_a_quarter_and_no_injury(force: Any) -> None:
    sim = on()
    with pytest.raises(Rejected, match="only after a failed step"):
        trials.give_in(sim)
    force(FAIL)
    step(sim)
    assert trials.can_yield(sim.state, DATA)
    trials.give_in(sim)
    now = sim.state
    assert now.xp == BAR - QUARTER and not now.injuries and not now.trial_kept and now.trial_recovery
    card = tier_cards.after_trial(now, DATA, sim.events)
    assert card is not None and "Yielded" in card["label"]
    assert not trials.can_yield(played(force, PASS, FAIL).state, DATA)  # Never once a step is passed.


# While it is on ---------------------------------------------------------------------------------------------


def test_d233_only_its_own_steps_go_ahead_while_it_is_on() -> None:
    sim = on()
    foes = [{"name": "Salt Crab", "tier": 1, "threat": "standard", "creature": "crab"}]
    for tool, args in (
        ("start_fight", {"foes": foes, "reason": "it comes"}),
        ("apply_effect", {"kind": "heal", "source": "rest", "reason": "a nap"}),
        ("advance_time", {"span": "days", "count": 1, "reason": "a wait"}),
        ("grant_xp", {"kind": "minor", "reason": "a push"}),
        ("train", {"skill": "athletics", "days": 3, "reason": "ropes"}),
    ):
        assert "only its own steps go ahead" in refused(sim, tool, args)
    assert apply_tool(sim, "advance_time", {"span": "minutes", "count": 2, "reason": "a word"}).accepted
    with pytest.raises(Rejected, match="is on already"):
        trials.begin(sim)


def test_d233_no_prose_or_other_tool_comes_before_the_witness() -> None:
    sim = sim_of(due())
    trials.begin(sim)
    refused(sim, "suggest_actions", json.loads(approaches("vigor", "resolve")))
    judge = {**JUDGE, "asks": "to stand your ground"}
    assert "never people" in refused(sim, "set_trial", {**judge, "witness_kind": "people"})
    assert "name the god" in refused(sim, "set_trial", {**judge, "witness_kind": "god"})
    assert "25 words" in refused(sim, "set_trial", {**judge, "asks": "and " * 26})
    assert "without digits" in refused(sim, "set_trial", {**judge, "asks": "to pass 2 steps"})
    assert apply_tool(sim, "set_trial", judge).accepted
    assert "no Trial is opening" in refused(sim, "set_trial", judge)


def test_d233_the_narrator_is_told_where_it_stands_and_what_may_help(force: Any) -> None:
    sim = played(force, FAIL, state=due(npcs=[FRIEND]))
    told = due_material(sim.state, WORLD, sim.turn + 1)
    for part in ("the rift itself", "1 step failed", "Hale (person)", "last step was on"):
        assert part in told, part
    assert "A Trial is on" not in due_material(due(), WORLD, 5)


@pytest.mark.parametrize("kind", ["trial_opened", "trial_step", "trial_fight", "trial_resolved"])
def test_d233_a_turn_of_a_trial_cant_be_taken_back(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    monkeypatch.setattr("pantheon.engine.legend_back.talents.refusal", lambda *_: None)
    kinds: list[EventRecord] = [("turn_began", {"turn": 5}), (kind, {})]
    events = [{"seq": n, "turn": 5, "type": t, "payload": p} for n, (t, p) in enumerate(kinds)]
    with pytest.raises(Rejected, match="stands"):
        find(due(), DATA, events, 5, "I answer the bell")


# J7: saves from before --------------------------------------------------------------------------------------


def test_d233_old_saves(force: Any) -> None:
    old = due().model_dump(mode="json")
    for field in ("trial", "trial_kept", "trial_witness", "trial_news"):
        del old[field]
    sim = played(force, PASS, PASS, state=GameState.model_validate(old))
    assert sim.state.level == 11
    one_roll: list[EventRecord] = [
        ("xp_lost", {"amount": BAR, "reason": "a Setback in the Ascension Trial"}),
        ("trial_resolved", {"result": "setback", "evolution_due": False}),
    ]
    late = due()
    for type_, payload in one_roll:
        apply_event(late, type_, payload)
    assert late.xp == 0 and late.trial_recovery and not late.trial_kept and late.trial is None


# The table --------------------------------------------------------------------------------------------------


def test_d233_the_page_moves_on_at_every_hand_back(game: Game, tmp_path: Path, force: Any) -> None:
    """The card, going ahead, each scene, leaving and yielding: the screen's version changes, or the page
    stays on "Sent" (LESSONS ui)."""
    ready_for_trial(game)
    seen = [_screen(game, tmp_path)]

    def moved() -> dict[str, Any]:
        seen.append(_screen(game, tmp_path))
        assert seen[-1]["version"] != seen[-2]["version"]
        return seen[-1]

    assert seen[0]["trial_row"] == {"label": "Face the Ascension Trial", "odds": ""}
    assert game("trial")[0] == 0
    assert moved()["preview"]["about"]["does"]
    code, out = game("go")
    assert code == 0 and "set_trial" in out
    assert game.narrate(SCENE)[0] == 1  # Who judges it comes first.
    for _ in range(2):  # Refused twice, the engine says it.
        code, out = game("tool", "set_trial", json.dumps({**JUDGE, "witness_kind": "people", "asks": "x"}))
    assert "The engine opened the Trial itself" in out and "left)" not in out
    tell(game, "vigor", "resolve")
    on_now = moved()
    assert on_now["trial_now"]["line"] == "Your Trial: pass two steps of three to win it."
    assert [w["id"] for w in on_now["trial_now"]["ways"]] == ["fight", "leave"]
    assert on_now["trial_row"] is None and not on_now["trial_ready"]
    assert len(on_now["odds"]) == 2  # Both approaches, with their modifiers.
    assert game("trial")[0] == 1 and game("trial", "yield")[0] == 1

    assert game("trial", "leave")[0] == 0
    assert "costs nothing" in moved()["preview"]["text"]
    assert game("abandon")[0] == 0
    assert moved()["trial_now"] is not None
    assert game("trial", "leave")[0] == 0
    moved()
    assert game("go")[0] == 0
    left = moved()
    assert left["trial_now"] is None and left["trial_row"]["label"] == "Go back to the Ascension Trial"
    assert left["preview"] is None and not left["in_progress"]

    assert game("trial")[0] == 0 and "waits as you left it" in str(moved()["preview"])
    assert game("go")[0] == 0  # The same Witness, so nothing to set.
    tell(game, "vigor", "resolve")
    moved()
    force(FAIL)
    code, out = game("begin", "--option", "1")
    assert code == 0 and "Engine Trial" in out, out
    tell(game, "agility", "resolve", rolled=True)
    failed = moved()
    assert "One" not in failed["trial_now"]["line"] and "1 step failed" in failed["trial_now"]["line"]
    assert [w["id"] for w in failed["trial_now"]["ways"]] == ["yield"]
    assert game("trial", "yield")[0] == 0
    assert f"{QUARTER:,} XP" in moved()["preview"]["text"]
    assert game("go")[0] == 0
    ended = moved()
    assert ended["trial_now"] is None and ended["trial_end"]["label"] == "Ascension Trial: Yielded"
    assert game.state()[0].xp == BAR - QUARTER


def test_d233_with_no_approaches_the_engine_offers_three_with_their_odds(game: Game, tmp_path: Path) -> None:
    ready_for_trial(game)
    for args in (["trial"], ["go"]):
        assert game(*args)[0] == 0
    assert game("tool", "set_trial", json.dumps({**JUDGE, "asks": "to stand"}))[0] == 0
    assert game.narrate(SCENE)[0] == 0
    for _ in range(3):
        game("tool", "suggest_actions", SUGGEST)
    game("commit")
    shown = _screen(game, tmp_path)
    assert len(shown["odds"]) == 3 and "What you could try next:" in "\n".join(shown["prose"])
    state = game.state()[0]
    best = sorted(state.stats, key=lambda s: -state.stats[s])[:3]
    assert [a.check["stat"] for a in state.suggested if a.check is not None] == best


@pytest.mark.parametrize("state", [due(), due(trial_kept=True), unwritten()], ids=["new", "kept", "crossing"])
def test_d233_the_cards_keep_the_writing_standard(state: GameState) -> None:
    card = tier_cards.before_trial(state, DATA)
    assert trials.long_name(state) in card["text"]
    check_text(card["about"], state)
    said = " ".join(card["about"]["does"]) + " ".join(tier_cards.trial(state, DATA))
    assert "fight one strong foe alone" in said  # Its other way (S10b).
    for way in ("leave", "yield"):
        assert trials.long_name(state) in tier_cards.before_step(state, DATA, way)["text"]


def test_d233_the_page_draws_the_line_and_the_ways_out() -> None:
    html = (Path(__file__).resolve().parents[1] / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    for part in ("s.trial_now.line", "s.trial_now.ways", "rule: w.rule", "`Pantheon trial ${w.id}`"):
        assert part in html, part


def test_d233_open_session_reads_as_a_scene(game: Game) -> None:
    ready_for_trial(game)
    assert "Your Trial: pass two steps" in open_session(game, "vigor", "resolve")
