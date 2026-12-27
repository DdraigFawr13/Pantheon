"""MF19.S2b (D-265, GAME-04): a weapon's card says where it came from, how it was improved and the three best
foes the character's own attacks brought down with it."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import gear, weapon_history
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, RiftRun, replay
from pantheon.engine.timeline import Simulation
from pantheon.llm.client import ToolCall
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.item_cards import item_card
from tests.engine.test_gear_d230 import at as owns
from tests.engine.test_improve_gear_d238 import at, improves
from tests.engine.test_magic import force, of
from tests.engine.test_rest_skills_regions import DATA, call, make, turn
from tests.engine.test_settle import fight, settle
from tests.test_play import narration, play, started_game, talk
from tests.test_session import SUGGEST, Game, game
from tests.test_table_page import TABLE_PAGE

_ = (force, game)  # Fixtures, re-exported for pytest.
GOT, STEPS, FOES = "Where you got it", "How you improved it", "The best foes you brought down with it"
DAY = 24 * 60


def armed(weapon: str = "dagger") -> Simulation:
    """A character who had this weapon from the start and holds it."""
    sim = make()
    sim.state.inventory, sim.state.equipped, sim.state.came = {}, {}, {}
    sim.emit("item_changed", {"item": weapon, "quantity": 1, "reason": weapon_history.START})
    sim.emit("item_equipped", {"slot": "weapon", "item": weapon})
    return sim


def foe(name: str, tier: int = 1, threat: str = "standard", **more: Any) -> dict[str, Any]:
    return {"name": name, "tier": tier, "threat": threat, **({"creature": name.lower()} | more)}


def fells(sim: Simulation, *foes: dict[str, Any], source: str | None = None) -> None:
    """A fight in which each foe loses all it has to this."""
    fight(*foes, sim=sim)
    assert sim.state.fight is not None
    for f in list(sim.state.fight.foes):
        said = {"source": source} if source else {}
        row = {"foe": f.id, "name": f.name, "hits": 1, "damage": f.hp, "left": 0}
        sim.emit("foe_hit", {**row, **said})
    sim.emit("fight_ended", {"result": "victory"})


def later(sim: Simulation, days: int = 1) -> None:
    sim.emit("time_advanced", {"minutes": days * DAY, "span": "travel", "reason": "x"})


def rows(state: GameState, item: str = "dagger") -> dict[str, list[Any]]:
    found = DATA.item_of(item)
    assert found is not None
    return dict(item_card(state, DATA, found)["past"]["rows"])


def names(state: GameState, item: str = "dagger") -> list[str]:
    return [f[0] for f in rows(state, item)[FOES] if not isinstance(f, str)]


# Which foes count.


def test_game04_mf19_a_foe_the_characters_own_attack_brings_down_counts(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = fight(foe("Mud Boar"), sim=armed())
    while sim.state.fight is not None:
        call(sim, "fight_move", move="attack", target="f1", stat="agility")
        sim = turn(sim)
    assert rows(sim.state)[FOES] == [["Mud Boar", "Tier 1 · 1 Seedtide, Cinder Ford"]]


@pytest.mark.parametrize("source", ["burning", "summon", "retaliate"])
def test_game04_mf19_what_the_character_left_on_a_foe_counts_too(source: str) -> None:
    sim = armed()
    fells(sim, foe("Mud Boar"), source=source)
    assert names(sim.state) == ["Mud Boar"]


@pytest.mark.parametrize("source", weapon_history.NOT_THEIRS)
def test_game04_mf19_what_a_companion_or_another_foe_finishes_does_not(source: str) -> None:
    sim = armed()
    fells(sim, foe("Mud Boar"), source=source)
    assert rows(sim.state)[FOES] == ["None yet."]


def test_game04_mf19_a_foe_talked_down_does_not_count(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = fight(foe("Rat", threat="minion"), sim=armed())
    settle(sim)
    assert of(sim.events, "foe_settled") and names(sim.state) == []


def test_game04_mf19_with_no_weapon_in_use_nothing_is_kept() -> None:
    sim = armed()
    sim.emit("item_unequipped", {"slot": "weapon"})
    fells(sim, foe("Mud Boar"))
    assert sim.state.weapons == {}


# The three best.


def test_game04_mf19_the_best_are_by_tier_then_elites_then_the_newest() -> None:
    sim = armed()
    for one in (foe("Hound", 2), foe("Boar", 1, "elite"), foe("Crab"), foe("Eel"), foe("Rat")):
        fells(sim, one)
        later(sim)
    assert names(sim.state) == ["Hound", "Boar", "Rat"]
    fells(sim, foe("Bear", 2, "elite"))
    assert names(sim.state) == ["Bear", "Hound", "Boar"]


def test_game04_mf19_the_newest_of_two_in_one_fight_comes_first() -> None:
    sim = armed()
    fells(sim, foe("Crab"), foe("Eel"))
    assert names(sim.state) == ["Eel", "Crab"]


def test_game04_mf19_each_kind_stands_once_with_its_best() -> None:
    sim = armed()
    fells(sim, foe("Old Tusk", 1, "elite", creature="boar"))
    later(sim)
    fells(sim, foe("Mud Boar", creature="boar"))
    assert rows(sim.state)[FOES] == [["Old Tusk", "Tier 1, elite · 1 Seedtide, Cinder Ford"]]
    fells(sim, foe("Red Tusk", 1, "elite", creature="boar"))
    assert rows(sim.state)[FOES] == [["Red Tusk", "Tier 1, elite · 2 Seedtide, Cinder Ford"]]


def test_game04_mf19_a_foe_a_plan_weakened_is_still_an_elite() -> None:
    sim = fight(foe("Old Tusk", 1, "elite"), sim=armed())
    assert sim.state.fight is not None
    beaten = sim.state.fight.foes[0]
    beaten.was, beaten.threat = "elite", "standard"
    sim.emit("foe_hit", {"foe": "f1", "name": "Old Tusk", "hits": 1, "damage": beaten.hp, "left": 0})
    assert sim.state.weapons["dagger"].best[0].elite


def test_game04_mf19_a_person_has_a_capital_and_a_rift_its_name() -> None:
    sim = armed()
    rift = DATA.rifts[0]
    fight({"name": "mill robber", "tier": 1, "threat": "standard", "person": True}, sim=sim)
    sim.state.rift = RiftRun(rift=rift.id)
    sim.emit("foe_hit", {"foe": "f1", "name": "mill robber", "hits": 9, "damage": 999, "left": 0})
    [[name, rest]] = rows(sim.state)[FOES]
    where = rift.name.replace("The ", "the ", 1) if rift.name.startswith("The ") else rift.name
    assert name == "Mill robber" and rest.endswith(f", {where}")


# Where it came from, and what was done to it.


@pytest.mark.parametrize(
    ("reason", "said"),
    [
        (weapon_history.START, "You had it from the start."),
        ("crafted (dagger)", "You made it on 1 Seedtide."),
        ("bought at the forge.", "You got it on 1 Seedtide, Cinder Ford (bought at the forge)."),
        ("rift_floor:small_rift_1:2", "You got it on 1 Seedtide, Cinder Ford (floor 2 of the rift)."),
    ],
)
def test_game04_mf19_the_card_says_where_it_came_from(reason: str, said: str) -> None:
    sim = make()
    sim.state.inventory, sim.state.came = {}, {}
    sim.emit("item_changed", {"item": "dagger", "quantity": 1, "reason": reason})
    assert rows(sim.state) == {GOT: [said], FOES: ["None yet."]}


def test_game04_mf19_better_gear_that_turned_up_names_who_had_it() -> None:
    sim = owns(8, "dagger", "chain_shirt")
    assert gear.find(sim, "The Old Tusk")
    item = of(sim.events, "item_changed")[-1]["item"]
    said = "You got it from the Old Tusk on 1 Seedtide, Cinder Ford."
    assert item == "sword" and rows(sim.state, item)[GOT] == [said]


def test_game04_mf19_an_improved_weapon_keeps_its_history(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = at("smith", 5, dagger=1, rare_part=2, salvage=20)
    sim.emit("item_equipped", {"slot": "weapon", "item": "dagger"})
    sim.emit("item_changed", {"item": "dagger", "quantity": -1, "reason": "x"})
    sim.emit("item_changed", {"item": "dagger", "quantity": 1, "reason": weapon_history.START})
    sim.emit("item_equipped", {"slot": "weapon", "item": "dagger"})
    fells(sim, foe("Mud Boar"))
    sim.said = "I call it Late Fee."
    improves(sim, name="Late Fee")
    sim = turn(sim)
    later(sim)
    improves(sim)
    kept = rows(sim.state, "keen_sword")
    assert kept[GOT] == ["You had it from the start, as a plain dagger. You named it on 1 Seedtide."]
    assert kept[STEPS] == ["1 Seedtide: +1 to +2 to hit, damage 5 to 10", "2 Seedtide: damage 10 to 12"]
    assert names(sim.state, "keen_sword") == ["Mud Boar"]
    assert set(sim.state.weapons) == {"keen_sword"} and "dagger" not in sim.state.came


def test_game04_mf19_the_copy_left_behind_keeps_only_how_it_came(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = at("smith", 5, rare_part=1, salvage=10)
    for reason in (weapon_history.START, "bought at the forge"):
        sim.emit("item_changed", {"item": "dagger", "quantity": 1, "reason": reason})
    sim.emit("item_equipped", {"slot": "weapon", "item": "dagger"})
    fells(sim, foe("Mud Boar"))
    improves(sim)
    assert rows(sim.state, "sword")[GOT] == ["You had it from the start, as a plain dagger."]
    assert "bought at the forge" in rows(sim.state)[GOT][0] and names(sim.state) == []


def test_game04_mf19_a_weapon_made_new_with_a_rare_part_says_so(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = at("smith", 5, rare_part=1, salvage=10)
    sim.said = "I call it Late Fee."
    improves(sim, name="Late Fee")
    kept = rows(sim.state, "sword")
    assert kept[GOT] == ["You made it on 1 Seedtide. You named it on 1 Seedtide."] and STEPS not in kept


def test_game04_mf19_a_failed_try_leaves_no_note(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = at("smith", 5, dagger=1, rare_part=1, salvage=10)
    improves(sim)
    assert STEPS not in rows(sim.state)


def test_game04_mf19_a_sold_weapon_takes_its_history_with_it() -> None:
    sim = armed()
    fells(sim, foe("Mud Boar"))
    sim.emit("item_changed", {"item": "dagger", "quantity": -1, "reason": "sold"})
    assert sim.state.weapons == {} and "dagger" not in sim.state.came
    sim.emit("item_changed", {"item": "dagger", "quantity": 1, "reason": "bought back"})
    assert names(sim.state) == [] and "bought back" in rows(sim.state)[GOT][0]


def test_game04_mf19_only_a_carried_weapon_has_the_part() -> None:
    sim = armed()
    for item in ("sword", "hide_vest", "healing_draught"):
        found = DATA.item_of(item)
        assert found is None or "past" not in item_card(sim.state, DATA, found)
    dagger = DATA.item_of("dagger")
    assert dagger is not None and FOES in as_text(item_card(sim.state, DATA, dagger))


# An old save, and the Ledger.


def test_eng06_mf19_the_history_comes_from_events_older_saves_have() -> None:
    sim = make()
    events = [
        ("item_changed", {"item": "dagger", "quantity": 1, "reason": "Origin kit"}),
        ("item_equipped", {"slot": "weapon", "item": "dagger"}),
    ]
    whole = armed()
    fells(whole, foe("Mud Boar"))
    told = [*getattr(whole, "history", []), *whole.events]
    start = next(n for n, (t, _) in enumerate(told) if t == "fight_started")
    state = replay([*events, *told[start:]], sim.state.model_copy(deep=True))
    assert names(state) == ["Mud Boar"]
    # A foe from before foes had HP: the event has hits alone.
    old = [
        ("fight_started", {"foes": [{**foe("Eel"), "id": "f1", "hits_left": 1, "intent": "strike"}]}),
        ("foe_hit", {"foe": "f1", "name": "Eel", "hits": 1, "left": 0}),
    ]
    assert names(replay(old, state)) == ["Eel", "Mud Boar"]


def told(sim: Simulation) -> Sequence[str]:
    before = len(sim.events)
    weapon_history.settle(sim)
    return ledger_lines(sim.events[before:], DATA)


def ends(sim: Simulation, *foes: dict[str, Any]) -> tuple[Simulation, Sequence[str]]:
    """A turn in which these foes fall, and its lines."""
    sim = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)
    fight(*foes, sim=sim)
    assert sim.state.fight is not None
    for f in list(sim.state.fight.foes):
        sim.emit("foe_hit", {"foe": f.id, "name": f.name, "hits": 1, "damage": f.hp, "left": 0})
    sim.emit("fight_ended", {"result": "victory"})
    return sim, told(sim)


def test_game04_mf19_one_line_when_an_elite_joins_the_best() -> None:
    sim = armed()
    sim.state.own_names["dagger"] = "Late Fee"
    sim, lines = ends(sim, foe("Mud Boar"))
    assert lines == []
    tusk = foe("Old Tusk", 1, "elite")
    sim, lines = ends(sim, tusk)
    assert lines == ["Late Fee: Old Tusk is now in its history"]
    later(sim)
    sim, lines = ends(sim, tusk)
    assert lines == []  # Its kind is there already.
    for name in ("Hound", "Bear", "Wolf"):
        sim, lines = ends(sim, foe(name, 2, "elite"))
        assert len(lines) == 1
    assert ends(sim, foe("Crab", 1, "elite"))[1] == []  # Not among the best.


def test_game04_mf19_an_old_save_or_an_improvement_brings_no_line(force: Any) -> None:
    force(Outcome.TRIUMPH)
    sim = at("smith", 5, dagger=1, rare_part=1, salvage=10)
    sim.emit("item_equipped", {"slot": "weapon", "item": "dagger"})
    fells(sim, foe("Old Tusk", 1, "elite"))
    after = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)
    assert told(after) == []
    improves(after)
    assert names(after.state, "sword") == ["Old Tusk"] and told(after) == []


def _nearly_beaten(db_path: Path) -> None:
    """The save's character, dagger in hand, fights an elite with 1 HP left."""
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        sim = Simulation(db.load_state(tid), make().rng, make().rules, db.last_turn(tid) + 1)
        assert sim.state.equipped["weapon"] == "dagger"
        fight(ELITE, sim=sim)
        hp = sim.state.fight.foes[0].hp  # type: ignore[union-attr]
        sim.emit("foe_hit", {"foe": "f1", "name": "Old Tusk", "hits": 1, "damage": hp - 1, "left": 1})
        db.commit_events(tid, sim.turn, sim.events, db.rng_state(tid))


ELITE = {"name": "Old Tusk", "tier": 1, "threat": "elite", "creature": "boar"}
STRIKE = {"move": "attack", "stat": "agility", "target": "f1"}
LINE = "Dagger: Old Tusk is now in its history"


def test_game04_mf19_a_turn_of_a_session_brings_the_line(game: Game, tmp_path: Path, force: Any) -> None:
    game.aftermath()
    _nearly_beaten(game.db)
    force(Outcome.TRIUMPH)
    assert game("begin", "I strike")[0] == 0
    code, out = game("tool", "fight_move", json.dumps(STRIKE))
    assert code == 0 and "history" not in out, out  # The narrator is not told.
    assert game.narrate("<<CHECK>>\nThe boar lay down.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and LINE in out, out
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    screen = json.loads(page.read_text(encoding="utf-8"))
    past = next(g["about"]["past"] for g in screen["gear"] if g["id"] == "dagger")
    assert past["title"] == "Its history" and past["rows"][-1][1][0][0] == "Old Tusk"
    assert screen["ledger"][-1] == LINE


def test_game04_mf19_a_turn_of_the_console_brings_it_too(tmp_path: Path, capsys: Any, force: Any) -> None:
    play(tmp_path, [*started_game(), "/quit"], talk())
    _nearly_beaten(tmp_path / "game.db")
    force(Outcome.TRIUMPH)
    _, state, _ = play(tmp_path, ["I strike", "/quit"], narration(check=ToolCall("c", "fight_move", STRIKE)))
    assert state.weapons["dagger"].best[0].name == "Old Tusk"
    assert LINE in capsys.readouterr().out


def test_ui_mf19_the_page_draws_the_history() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert "if (a.past) box.append(pastBox(a.past));" in page
    assert page.count("function pastBox(") == page.count("function pastNote(") == 1
