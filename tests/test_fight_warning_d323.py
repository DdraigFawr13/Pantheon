"""MF22.S15 (D-323): before a fight they would probably lose the player hears so, with their chance, and
chooses. Ddraig (Level 5, Tier 1) walked from a floor of the Sunken Stair onto one a
Tier above with no word."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import danger, forecast, rifts
from pantheon.engine.danger import Danger
from pantheon.engine.progression import gain_xp
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.narrator.loop import scribe_prompt, take_turn
from pantheon.storage.db import Database
from pantheon.ui.cli import danger_cards
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_rest_skills_regions import DATA
from tests.narrator.test_loop import NONE, PROSE, RULES, SUGGEST, sworn_state, tools
from tests.narrator.test_loop import call as says
from tests.test_finish_d160 import SUGGESTED, finish, turn_file
from tests.test_play import narration, play, started_game, talk
from tests.test_session import CLIMB, Game, _screen

STAIR = next(r for r in DATA.rifts if r.id == "sunken_stair")
EDGE = next(f.n for f in STAIR.floors if (above := STAIR.floor(f.n + 1)) is not None and above.tier == 2)
LAST = STAIR.floors[-1].n
DOWN = {"name": "descend", "args": {"reason": "further down"}}
SCENE = "The way went on down. She put one foot below the other and listened to the dark."
OGRE = {"foes": [{"name": "Ogre", "tier": 2, "threat": "elite", "creature": "ogre"}], "reason": "it turns"}
RAT = {"foes": [{"name": "Rat", "tier": 1, "threat": "minion", "creature": "rat"}], "reason": "it bites"}


def on_the_stair(state: GameState, floor: int, turn: int) -> Simulation:
    """Level 5 and whole, on a floor whose fight is over."""
    sim = Simulation(state, RngStreams.from_seed(3), RULES, turn)
    while sim.state.level < 5:
        gain_xp(sim, xp_to_next(sim.state.level), "milestone", "a long road")
    if (hurt := sim.state.max_hp - sim.state.hp) > 0:
        sim.emit("effect_applied", {"kind": "heal", "amount": hurt, "source": "rest", "reason": "a rest"})
    sim.emit("rift_entered", {"rift": STAIR.id, "floor": 1, "name": "x", "tier": 1, "reason": "x"})
    for n in range(2, floor + 1):
        sim.emit("rift_descended", {"rift": STAIR.id, "floor": n, "name": "x", "tier": 1, "reason": "x"})
    sim.emit("rift_floor_cleared", {"rift": STAIR.id, "floor": floor, "day": sim.state.day, "reason": "x"})
    return sim


def after(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


@pytest.fixture(scope="module")
def deep() -> GameState:
    """On the floor above the last one, as Ddraig stood."""
    return on_the_stair(sworn_state()[0], LAST - 1, 1).state


def at(state: GameState) -> Simulation:
    return Simulation(state, RngStreams.from_seed(4), RULES, 2)


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    """Ddraig's place in a session, with the move that leads down begun."""
    game = Game(tmp_path, capsys)
    game.started()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        turn = db.last_turn(tid) + 1
        sim = on_the_stair(db.load_state(tid), LAST - 1, turn)
        db.commit_events(tid, turn, sim.events, db.rng_state(tid))
    settled(game)
    assert game("begin", "I go down the next steps")[0] == 0
    return game


def settled(game: Game) -> None:
    """The choices that the levels brought, each answered with the first there is."""
    for _ in range(12):  # Each pick may bring the next.
        code, out = game("begin", "I look around")
        if code == 0:
            assert game("abandon")[0] == 0
            return
        due = re.search(r"\): (\w+): ([^,\n]+)", out)
        assert due is not None, out
        assert game("choose", *due.groups())[0] == 0
    raise AssertionError(out)


def told(events: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    return [p for t, p in events if t == "danger_told"]


def saved(game: Game) -> list[tuple[str, dict[str, Any]]]:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [(e["type"], e["payload"]) for e in db.events(tid)]


# What the engine finds ------------------------------------------------------------------------------------


def test_eng01_d323_the_way_down_to_a_floor_a_tier_above_is_a_danger(deep: GameState) -> None:
    assert (deep.level, deep.tier, STAIR.floors[-1].tier) == (5, 1, 2)
    sim = at(deep)
    dice, state = sim.rng.state(), sim.state.model_dump()
    found = danger.ahead(sim, "descend", DOWN["args"])
    assert found is not None and found.above and found.floor and found.chance < 35
    assert found.key == f"floor:{STAIR.id}:{LAST}"
    assert (sim.rng.state(), sim.state.model_dump(), sim.events) == (dice, state, [])  # Only looked at.
    assert danger.ahead(sim, "descend", DOWN["args"]) == found  # The same guess each time it is asked.


def test_eng01_d323_an_ordinary_fight_is_none() -> None:
    sim = at(sworn_state()[0])
    assert danger.ahead(sim, "start_fight", RAT) is None
    found = danger.ahead(sim, "start_fight", OGRE)
    assert found is not None and found.above and not found.floor


def test_eng01_d323_the_first_floor_of_the_stair_is_none() -> None:
    sim = at(sworn_state()[0].model_copy(update={"place": STAIR.place}))
    assert apply_tool(at(sim.state), "enter_rift", {"rift": STAIR.id, "reason": "x"}).accepted
    assert danger.ahead(sim, "enter_rift", {"rift": STAIR.id, "reason": "x"}) is None


def test_eng01_d323_told_once_a_day_and_not_again_for_the_floors_fight(deep: GameState) -> None:
    sim = at(deep)
    found = danger.ahead(sim, "descend", DOWN["args"])
    assert found is not None
    danger.told(sim, found)
    assert danger.ahead(sim, "descend", DOWN["args"]) is None
    assert apply_tool(sim, "descend", DOWN["args"]).accepted
    floor = rifts.floor_of(sim.state, DATA, STAIR.id, LAST)
    kind = DATA.foe_of(floor.foes[0]) if floor is not None else None
    assert kind is not None
    foe = {"name": "It", "tier": kind.tier, "threat": kind.threat, "kind": kind.id}
    assert danger.ahead(sim, "start_fight", {"foes": [foe], "reason": "x"}) is None
    sim.state.minutes += 24 * 60
    assert danger.ahead(sim, "start_fight", {"foes": [foe], "reason": "x"}) is not None


def test_eng01_d323_a_call_the_engine_refuses_and_a_clear_floor_are_none(deep: GameState) -> None:
    unclear = deep.model_copy(update={"rift_cleared": {}}, deep=True)
    assert danger.ahead(at(unclear), "descend", DOWN["args"]) is None
    clear = deep.model_copy(deep=True)
    clear.rift_cleared[STAIR.id][LAST] = clear.day
    assert danger.ahead(at(clear), "descend", DOWN["args"]) is None


def test_eng01_d323_the_words_that_began_a_fight_are_no_move_in_it() -> None:
    """A picked "(starts a fight)" line kept every move of the played fight from counting."""
    sim = at(sworn_state()[0])
    label = "Go in after the rat"
    actions = [
        {"label": "Ask Benn"},
        {"label": label, "violent": True, "opens_fight": True, "cost": "teeth"},
        {"label": "Wait for it to go"},
    ]
    assert apply_tool(sim, "suggest_actions", {"actions": actions}).accepted
    nxt = after(sim)
    nxt.said = label
    assert danger.ahead(nxt, "start_fight", RAT) is None


def test_eng01_d323_a_sure_win_and_a_sure_loss_are_told_apart() -> None:
    state = sworn_state()[0]

    def opens(args: dict[str, Any]) -> forecast.Opens:
        def start(state: GameState, seed: int) -> Simulation:
            sim = Simulation(state, RngStreams.from_seed(seed), RULES, 2)
            assert apply_tool(sim, "start_fight", args).accepted
            return sim

        return start

    assert forecast.chance(state, RULES, opens(RAT)) == 100
    assert forecast.chance(state, RULES, opens(OGRE)) < 20


def test_game05_d323_a_save_from_before_reads_as_never_told(deep: GameState) -> None:
    old = deep.model_dump()
    del old["dangers_told"]
    state = GameState.model_validate(old)
    assert state == deep and not danger.was_told(state, f"floor:{STAIR.id}:{LAST}")


# The session ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("step", ["look", "finish"])
def test_nar08_d323_the_way_down_waits_for_the_player(game: Game, tmp_path: Path, step: str) -> None:
    before, version = game.state(), _screen(game, tmp_path)["version"]
    path = game.db.with_name("calls.json")
    path.write_text(json.dumps([DOWN, SUGGESTED]), encoding="utf-8")
    game.prose.write_text(SCENE, encoding="utf-8")
    args = ("look", str(path)) if step == "look" else ("finish", str(game.prose), str(path))
    code, out = game(*args)
    words = " ".join(out.split())
    assert code == 1 and "chances in 100 to win it" in words and "a Tier above you" in words, out
    assert "no try was used" in words and game.state() == before and not turn_file(game)["rejections"]
    shown = _screen(game, tmp_path)
    assert shown["version"] != version and "lose the fight that waits there" in shown["preview"]["text"]
    assert any("What would help: a higher Level" in line for line in shown["preview"]["about"]["does"])
    told_now = json.dumps(shown["preview"])
    for kind in STAIR.floors[-1].foes:  # Nobody has been met yet.
        foe = DATA.foe_of(kind)
        assert foe is not None and foe.name.casefold() not in (out + told_now).casefold()
    assert STAIR.floors[-1].text not in out
    assert game(*args)[0] == 1 and "waiting for the player" in game(*args)[1]
    code, out = game("go")
    assert code == 0 and "goes ahead" in out, out
    assert _screen(game, tmp_path)["version"] != shown["version"]
    assert _screen(game, tmp_path)["preview"] is None
    if step == "look":
        code, out = game(*args)
        assert code == 0 and STAIR.floors[-1].text[:40] in " ".join(out.split()), out
    code, out = finish(game, SCENE, [DOWN, SUGGESTED])
    if code:  # The floor is new to this narrator: seen once, then it goes through (D-260).
        code, out = finish(game, SCENE, [DOWN, SUGGESTED])
    assert code == 0, out
    state, _ = game.state()
    assert state.rift is not None and state.rift.floor == LAST
    assert len(told(saved(game))) == 1
    assert "chances in 100" not in out  # The card has said it.


def test_nar08_d323_backing_off_leaves_everything_as_it_was(game: Game, tmp_path: Path) -> None:
    before = game.state()
    assert finish(game, SCENE, [DOWN, SUGGESTED])[0] == 1
    version = _screen(game, tmp_path)["version"]
    assert game("abandon")[0] == 0
    assert game.state() == before and _screen(game, tmp_path)["version"] != version
    assert _screen(game, tmp_path)["preview"] is None
    assert game("begin", "I go down all the same")[0] == 0  # Another try hears it again.
    assert finish(game, SCENE, [DOWN, SUGGESTED])[0] == 1


def test_d159_d323_backing_off_after_a_roll_keeps_the_roll_and_stays_out(game: Game, tmp_path: Path) -> None:
    assert game("tool", "request_check", CLIMB)[0] == 0
    if turn_file(game)["preview"]:
        assert game("go")[0] == 0
    rolled = f"{SCENE}\n\n<<CHECK>>\n\nThe stone held or it did not."
    assert finish(game, rolled, [DOWN, SUGGESTED])[0] == 1
    shown = _screen(game, tmp_path)
    assert any("last roll still stands" in line for line in shown["preview"]["about"]["does"])
    code, out = game("abandon")
    assert code == 0 and "Engine check" in out and "stays out" in out, out
    assert _screen(game, tmp_path)["version"] != shown["version"]
    code, out = finish(game, rolled, [DOWN, SUGGESTED])
    assert code == 1 and "chose to stay out" in " ".join(out.split()), out
    assert finish(game, rolled, [SUGGESTED])[0] == 0
    state, _ = game.state()
    assert state.rift is not None and state.rift.floor == LAST - 1 and not told(saved(game))


def test_nar08_d323_a_typed_attack_waits_and_go_starts_the_fight(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    assert game("begin", "I attack the ogre")[0] == 0
    version = _screen(game, tmp_path)["version"]
    code, out = game("tool", "start_fight", json.dumps(OGRE))
    assert code == 0 and "lose this fight" in out and "goes ahead" in out, out
    assert _screen(game, tmp_path)["version"] != version
    code, out = game("go")
    assert code == 0 and "fight_move" in out, out  # The fight is on, and the blow is the next step.
    assert [c["name"] for c in turn_file(game)["calls"]] == ["start_fight"]


def test_nar08_d323_foes_that_come_unasked_are_told_of_in_the_ledger(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.started()
    assert game("begin", "I sleep by the road")[0] == 0
    start = {"name": "start_fight", "args": {**OGRE, "sprung": True}}
    code, out = finish(game, "Something huge stepped over the wall and looked down.", [start, SUGGESTED])
    assert code == 0 and "You can try to run or to settle it" in " ".join(out.split()), out
    assert [p["sprung"] for p in told(saved(game))] == [True]


# `pantheon play` ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("goes", [True, False])
def test_nar08_d323_the_other_way_to_play_asks_too(deep: GameState, goes: bool) -> None:
    asked: list[Danger] = []

    def dare(state: GameState, found: Danger) -> bool:
        asked.append(found)
        return goes

    down = tools(says("descend", reason="further down"))
    script: list[LLMReply | None] = [NONE, LLMReply(text=PROSE), down, SUGGEST]
    rng = RngStreams.from_seed(4).state()
    out = take_turn(MockClient(script), WORLD, RULES, deep, rng, [], "I go down.", 2, dare=dare)
    assert len(asked) == 1 and out.backed_off is not goes
    if goes:
        assert out.state.rift is not None and out.state.rift.floor == LAST and len(told(out.events)) == 1
    else:
        assert (out.events, out.rng_state, out.state) == ([], rng, deep)


@pytest.mark.parametrize("answer", ["y", "n"])
def test_nar08_d323_pantheon_play_shows_the_card_and_waits(tmp_path: Path, capsys: Any, answer: str) -> None:
    fight = LLMReply(tool_calls=(ToolCall("c", "start_fight", OGRE),))
    script = [*talk(), fight, *([NONE, *narration()[1:]] if answer == "y" else [])]
    play(tmp_path, [*started_game(), "I attack the ogre", answer, "/quit"], script)
    out = " ".join(capsys.readouterr().out.split())
    assert "Before you go in: You" in out and "chances in 100 to win it" in out
    assert ("You back off. Nothing was saved." in out) is (answer == "n")
    with Database.open(tmp_path / "game.db") as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert bool(told([(e["type"], e["payload"]) for e in db.events(tid)])) is (answer == "y")
        assert (db.load_state(tid).fight is not None) is (answer == "y")


# A fight that goes badly ----------------------------------------------------------------------------------


def hurt(sim: Simulation, percent: int) -> None:
    lost = sim.state.max_hp * percent // 100
    sim.emit("effect_applied", {"kind": "damage", "amount": lost, "source": "x", "reason": "x"})


def fighting(hp: int, *, warned: bool = False) -> Simulation:
    sim = at(sworn_state()[0])
    assert apply_tool(sim, "start_fight", OGRE).accepted
    hurt(sim, 100 - hp)
    if warned:
        sim.state.dangers_told = {danger.key_of(sim.state): sim.state.day}
    return after(sim)


def menu(move: str) -> dict[str, Any]:
    ways = {
        "attack": {"move": "attack", "stat": "vigor", "target": "f1"},
        "flee": {"move": "flee", "stat": "agility"},
        "settle": {"move": "settle", "stat": "presence", "target": "f1"},
    }
    return {
        "actions": [
            {"label": "Hold the blade up", "fight": {"move": "guard", "stat": "resolve"}},
            {"label": "Do the other thing", "cost": "it is close", "fight": ways[move]},
            {"label": "Shout for help"},
        ]
    }


@pytest.mark.parametrize(
    ("hp", "warned", "bad"), [(100, False, False), (60, False, False), (60, True, True), (30, False, True)]
)
def test_eng01_d323_a_fight_that_goes_badly_shows_a_way_out(hp: int, warned: bool, bad: bool) -> None:
    sim = fighting(hp, warned=warned)
    assert danger.losing(sim.state) is bad
    assert bool(danger_cards.way_out(sim.state)) is bad
    asked = "a way out of it" in scribe_prompt(("suggest_actions",), trial=sim.state)
    assert asked is bad
    for move in ("attack", "settle"):
        assert apply_tool(fighting(hp, warned=warned), "suggest_actions", menu(move)).accepted is not bad
    assert apply_tool(sim, "suggest_actions", menu("flee")).accepted


def test_eng01_d323_a_foe_nearly_beaten_is_no_bad_fight() -> None:
    sim = fighting(30)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 1
    assert not danger.losing(sim.state)


def test_eng01_d323_where_nobody_can_run_the_way_out_is_words(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = fighting(30)
    with monkeypatch.context() as still:
        still.setattr(danger.rare_field, "still", lambda state: 1)
        assert danger.ways_out(sim.state) == ("flee",) and "words" not in danger_cards.way_out(sim.state)
    monkeypatch.setattr(danger.rare_foes, "holds", lambda state: True)
    assert "can't run now" in danger_cards.way_out(sim.state)
    assert "move settle" in scribe_prompt(("suggest_actions",), trial=sim.state)
    assert apply_tool(sim, "suggest_actions", menu("settle")).accepted


# The words ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("chance", "verdict", "said"),
    [
        (0, "almost surely", "fewer than 10 chances in 100"),
        (9, "almost surely", "fewer than 10 chances in 100"),
        (12, "probably", "about 10 chances in 100"),
        (28, "probably", "about 30 chances in 100"),
        (46, "could well", "about 50 chances in 100"),
    ],
)
def test_d259_d323_the_chance_is_said_in_tens(chance: int, verdict: str, said: str) -> None:
    state = sworn_state()[0]
    shown = danger_cards.card(state, Danger("k", chance, False, True))
    assert verdict in shown["text"] and said in shown["text"] and "%" not in json.dumps(shown)
    assert "Tier above" not in json.dumps(shown)


def test_d323_the_help_fits_the_character() -> None:
    state = sworn_state()[0]
    found = Danger("k", 20, True, False, ("Benn",))
    whole = " ".join(danger_cards.card(state, found)["about"]["does"])
    assert "It counts Benn at your side" in whole and "somebody who fights" not in whole
    assert "a rest first" not in whole
    sim = at(state)
    hurt(sim, 50)
    assert "a rest first" in " ".join(danger_cards.card(sim.state, found)["about"]["does"])


def test_d323_a_danger_the_card_told_has_no_line_of_its_own() -> None:
    row = {**Danger("k", 20, True, False).payload(), "day": 1}
    assert ledger_lines([("danger_told", row)], DATA) == []
    assert re.search(r"about 20 chances", ledger_lines([("danger_told", {**row, "sprung": True})], DATA)[0])
