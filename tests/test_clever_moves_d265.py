"""MF19.S3b (D-265, GAME-04): a skill's card notes the clever moves that worked in a fight: a trick, or one
skill leaving something that another skill then did more because of. No roll or reward changes."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import clever_moves
from pantheon.engine.checks import Outcome
from pantheon.engine.clever_moves import PAIR
from pantheon.engine.magic import apply_condition
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.storage.db import Database
from pantheon.ui.cli import move_cards
from pantheon.ui.cli.app import ledger_lines, main
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import list_text
from pantheon.world.schemas import Skill
from tests.engine import test_adapted_s11
from tests.engine.test_fight_tricks import WET, call, cast_first, left, ready
from tests.engine.test_fight_tricks import play as tries
from tests.engine.test_magic import DATA, HOUND, force, of
from tests.engine.test_own import facing
from tests.test_effects import BRUTE
from tests.test_play import scripted
from tests.test_session_tricks import GUARD, OFFER, PLAIN, TALK, Table, scene, table
from tests.test_table_page import TABLE_PAGE

_ = (force, table)  # Fixtures, re-exported for pytest.
HIT = Outcome.SUCCESS
SHOCK, CRACK, ICICLE, FREEZE = "jumping_spark", "hairline", "rime_dart", "locked_joints"
HERE = "1 Seedtide, Cinder Ford"
TWO = (BRUTE, {**HOUND, "threat": "elite"})


@pytest.fixture(autouse=True)
def _hits(force: Any) -> None:
    force(HIT)


def against(*skills: str, foes: Any = (BRUTE,), hp: int = 900) -> Simulation:
    """A fight with foes that last, for a character who holds these skills."""
    sim = facing(*skills, foes=foes)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hp = hp
    return sim


def use(sim: Simulation, skill: str) -> None:
    sim.state.cooldowns.clear()
    test_adapted_s11.use(sim, skill)


def uses(sim: Simulation, *skills: str) -> Simulation:
    """Each skill in a turn of its own, all in the same fight."""
    for skill in skills:
        use(sim, skill)
        sim = turn(sim)
    return sim


def turn(sim: Simulation) -> Simulation:
    after = Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)
    after.told = sim.told
    return after


def notes(state: GameState, skill: str) -> list[list[str]]:
    past = move_cards.noted(state, DATA, skill).get("past")
    return past["notes"] if past else []


def _skill(name: str) -> Skill:
    return next(s for s in DATA.skills if s.id == name)


def told(sim: Simulation) -> list[str]:
    before = len(sim.events)
    clever_moves.settle(sim)
    return list(ledger_lines(sim.events[before:], DATA))


# Two skills together.


def test_game04_mf19_both_cards_note_a_pair_that_worked() -> None:
    state = uses(against(SHOCK, CRACK), SHOCK, CRACK).state
    came = "Brute was Held, so it lost 66 HP instead of 33."
    assert notes(state, CRACK) == [["After Forked Shock", came, HERE]]
    assert notes(state, SHOCK) == [["Then Crack the Ice", came, HERE]]


def test_game04_mf19_the_card_carries_the_notes_and_reads_as_text() -> None:
    state = uses(against(SHOCK, CRACK), SHOCK, CRACK).state
    about = list_text(state, DATA, _skill(CRACK))["about"]
    assert about["past"]["title"] == "What you did with it"
    assert about["past"]["short"] == "1 clever move noted"
    assert "After Forked Shock" in as_text(about)


def test_game04_mf19_a_skill_without_a_note_says_nothing() -> None:
    state = uses(against(SHOCK, CRACK), CRACK, SHOCK).state  # The wrong way round: nothing was held yet.
    assert not state.moves
    for skill in (SHOCK, CRACK):
        assert "past" not in list_text(state, DATA, _skill(skill))["about"]


@pytest.mark.parametrize(
    ("first", "then", "came"),
    [
        (ICICLE, FREEZE, "Brute was Chilled, so it was left Held too."),
        ("heavy_dose", "set_them_off", "Brute had the mark of Heavy Dose, so it lost 66 HP instead of 33."),
        ("soak_the_ground", "sweep_their_feet", "The ground was wet, so Brute was left Prone too."),
    ],
)
def test_game04_mf19_what_a_pair_can_do(first: str, then: str, came: str) -> None:
    state = uses(against(first, then), first, then).state
    assert [n[1] for n in notes(state, then)] == [came]


def test_game04_mf19_healing_more_is_noted_too() -> None:
    did = clever_moves._Did
    more = clever_moves._more({}, did({}, 9, set()), did({}, 4, set()), set())
    assert more == {"hp": 9, "without": 4}
    sim = against(SHOCK, CRACK)
    sim.emit(PAIR, {"first": SHOCK, "skill": CRACK, "on": "Brute", "mark": "held", **more})
    assert notes(sim.state, CRACK)[0][1] == "Brute was Held, so you got back 9 HP instead of 4."


def test_game04_mf19_what_no_other_skill_left_makes_no_pair() -> None:
    sim = against(SHOCK, CRACK)
    assert sim.state.fight is not None
    apply_condition(sim, sim.state.fight.foes[0], "held", 5)  # A trick or a Talent did it.
    use(sim, CRACK)
    assert not sim.state.moves
    alone = against("deep_chill")  # Its own marks add up, which is what its card says already.
    alone = uses(alone, "deep_chill", "deep_chill")
    assert alone.state.fight is not None and alone.state.fight.foes[0].conditions.get("held")
    assert not alone.state.moves


def test_game04_mf19_a_condition_the_foe_had_already_is_no_gain() -> None:
    did, bleeding = clever_moves._Did, {("f1", "bleeding")}
    assert clever_moves._more({"f1": "Brute"}, did({}, 0, bleeding), did({}, 0, set()), bleeding) is None


@pytest.mark.parametrize(("first", "then"), [(SHOCK, CRACK), (ICICLE, FREEZE), ("soak_the_ground", SHOCK)])
def test_eng01_mf19_noting_changes_nothing_that_happens(
    first: str, then: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def plays() -> tuple[list[Any], Any, dict[str, Any]]:
        sim = against(first, then, foes=TWO)
        for skill in (first, then, first, then):
            use(sim, skill)
        kept = sim.state.model_dump(exclude={"moves"})
        return [e for e in sim.events if e[0] != PAIR], sim.rng.state(), kept

    noted = plays()
    monkeypatch.setattr(clever_moves, "watch", lambda sim, skill, target, move: move(sim))
    assert plays() == noted


def test_game04_mf19_a_pair_counts_once_a_turn() -> None:
    sim = against(SHOCK, CRACK, foes=TWO)
    for skill in (SHOCK, CRACK, SHOCK, CRACK):  # All in one turn, as a second move would be.
        use(sim, skill)
    assert len(of(sim.events, PAIR)) == 1 and sim.state.moves[0].times == 1


def test_eng01_mf19_the_second_look_draws_no_dice_of_the_turn() -> None:
    sim = uses(against(SHOCK, CRACK), SHOCK)
    plain = RngStreams.from_state(sim.rng.state())
    seen = [plain.roll("combat", 100), plain.roll("combat", 100)]

    def move(s: Simulation) -> int:
        row = {"foe": "f1", "name": "Brute", "hits": 1, "damage": 1, "left": 899}
        s.emit("foe_hit", row)  # So that there is something to compare.
        return s.rng.roll("combat", 100)

    assert [clever_moves.watch(sim, CRACK, "f1", move), move(sim)] == seen


# How the notes are kept.


def test_game04_mf19_the_same_move_again_counts_and_comes_first() -> None:
    sim = uses(against(SHOCK, CRACK, ICICLE, FREEZE), SHOCK, CRACK, ICICLE, FREEZE)
    assert [m.skills for m in sim.state.moves] == [[ICICLE, FREEZE], [SHOCK, CRACK]]
    sim.emit("time_advanced", {"minutes": 24 * 60, "span": "travel", "reason": "x"})
    sim.emit(PAIR, {"first": SHOCK, "skill": CRACK, "on": "Rat", "mark": "held", "foe": "Rat", "hp": 9})
    assert [m.skills for m in sim.state.moves] == [[SHOCK, CRACK], [ICICLE, FREEZE]]
    when = "Done 2 times, last on 2 Seedtide, Cinder Ford"
    assert notes(sim.state, CRACK) == [
        ["After Forked Shock", "Rat was Held, so it lost 9 HP instead of none.", when]
    ]


def test_game04_mf19_one_ledger_line_the_first_time_only() -> None:
    sim = uses(against(SHOCK, CRACK), SHOCK)
    use(sim, CRACK)
    assert told(sim) == ["Clever move noted on Crack the Ice and Forked Shock"]
    sim = turn(sim)
    use(sim, SHOCK)
    use(sim, CRACK)
    assert of(sim.events, PAIR) and told(sim) == []


def test_eng06_mf19_a_save_reads_back_the_same_and_an_old_one_loads() -> None:
    sim = uses(against(SHOCK, CRACK), SHOCK, CRACK)
    again = GameState.model_validate_json(sim.state.model_dump_json())
    assert again.moves == sim.state.moves and again.moves
    old = json.loads(sim.state.model_dump_json())
    del old["moves"]
    assert GameState.model_validate(old).moves == []


# Tricks.


def test_game04_mf19_a_trick_with_a_skill_is_on_its_card() -> None:
    sim = ready(ICICLE)
    tries(sim, call("down", skill=ICICLE))
    assert notes(sim.state, ICICLE) == [["Trick: the iron chandelier", "Ash Hound was knocked down.", HERE]]
    assert move_cards.loose(sim.state, DATA) == []
    assert told(sim) == ["Clever move noted on Icicle"]


def test_game04_mf19_a_trick_without_a_skill_is_in_the_short_list() -> None:
    sim = ready()
    tries(sim, call("down"))
    [[head, came, when]] = move_cards.loose(sim.state, DATA)
    assert (head, came, when) == ("Trick: the iron chandelier", "Ash Hound was knocked down.", HERE)
    assert told(sim) == ["Clever move noted: the iron chandelier"]


def test_game04_mf19_a_trick_that_failed_is_not_noted(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = ready()
    tries(sim, call("down"))
    assert not sim.state.moves


@pytest.mark.parametrize("result", ["pinned", "down", "blinded", "unguarded", "disarmed", "cut_off"])
def test_game04_mf19_every_result_on_a_foe_names_it(result: str) -> None:
    sim = ready()
    tries(sim, call(result))
    [[_, came, _when]] = move_cards.loose(sim.state, DATA)
    assert came.startswith("Ash Hound ") and came.endswith(".") and "  " not in came


def test_game04_mf19_the_ground_and_a_cast_from_before_the_fight_say_so() -> None:
    sim = ready()
    tries(sim, call("ground"))
    assert move_cards.loose(sim.state, DATA)[0][1] == "The ground turned icy."
    sim = cast_first(lambda *a: None)
    assert left(sim, WET).accepted
    assert notes(sim.state, "water_lash")[0][:2] == ["Trick: used before the fight", "The ground turned wet."]


def test_eng06_mf19_a_trick_from_an_older_save_is_filled_in() -> None:
    sim = ready()
    tries(sim, call("down"))
    old = [(t, {k: v for k, v in p.items() if k not in ("on", "grounds")}) for t, p in sim.events]
    start = next(n for n, (t, _) in enumerate(old) if t == "trick_done")
    state = replay(old[start : start + 1], sim.state.model_copy(update={"moves": []}, deep=True))
    assert move_cards.loose(state, DATA)[0][:2] == ["Trick: the iron chandelier", "A foe was knocked down."]
    after = Simulation(state, sim.rng, sim.rules, sim.turn + 1)
    assert told(after) == []  # What an old save had brings no line.


# Both ways to play, and the page.


LINE = "Clever move noted: the iron chandelier"


def test_game04_mf19_a_turn_of_a_session_brings_the_line_and_the_list(table: Table) -> None:
    table.turn(scene(), OFFER, GUARD, TALK)
    said = table("begin", "--option", "1")
    assert "Engine fight" in said and "lever move" not in said and "skills_paired" not in said, said
    (table.path / "p.md").write_text(scene("It falls with a crash of iron, and dust rolls out."), "utf-8")
    table("narrate", str(table.path / "p.md"))
    table("tool", "suggest_actions", json.dumps({"actions": [GUARD, TALK, PLAIN]}))
    assert LINE in table("commit")
    shown = table.screen()
    assert LINE in shown["ledger"]
    assert [n[0] for n in shown["loose_tricks"]] == ["Trick: the iron chandelier"]
    assert "lever move" not in table("begin", "I hold my guard")  # Nor is the narrator told a turn later.


def test_game04_mf19_a_turn_of_the_console_brings_it_too(table: Table, tmp_path: Path) -> None:
    table.turn(scene(), OFFER, GUARD, TALK)
    prose = LLMReply(text=scene("It comes down in a crash of iron links, and the floor shakes with it."))
    acts = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": [GUARD, TALK, PLAIN]}),))
    argv = ["play", "--db", str(table.db), "--config", str(tmp_path / "none.toml")]
    table.capsys.readouterr()
    assert main(argv, ask=scripted(["1", "/quit"]), client=MockClient([prose, acts])) == 0
    assert LINE in " ".join(table.capsys.readouterr().out.split())
    with Database.open(table.db) as db:
        assert len(db.load_state(db.latest_timeline() or "").moves) == 1


def test_ui_mf19_the_page_draws_the_notes() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'if (a.past) row.append(el("div", "noted", a.past.short));' in page
    assert "(s.loose_tricks || []).length" in page and "Tricks without a skill" in page
    assert page.count("const pastOpen") == 1
