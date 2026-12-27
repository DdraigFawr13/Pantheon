"""Take It Back (MF3.S2.5, D-207): the last turn is undone, whatever it changed, and the dice fall anew."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import legend_back
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import EventRecord, GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.llm.mock import MockClient
from pantheon.memory import scenes
from pantheon.narrator.assemble import due_material
from pantheon.storage.db import SNAPSHOT_EVERY, Database, Summary, TurnRecord
from pantheon.storage.undo import take_back
from pantheon.ui import chronicle, novel
from pantheon.ui.cli.app import main, rules_for
from tests.conftest import WORLD
from tests.engine import one_talent
from tests.engine.test_talent_moves_d197 import held
from tests.test_play import narration, play, scripted, started_game, talk
from tests.test_session import SUGGEST, Game, _given

RULES = rules_for(WORLD)
SKILLS = ("rime_dart", "frost_shell")
WOLF = {
    "name": "marsh wolf",
    "tier": 1,
    "threat": "standard",
    "affinity": "beast",
    "person": False,
    "creature": "wolf",
}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


@pytest.fixture
def db(tmp_path: Path) -> Any:
    with Database.open(tmp_path / "p.db") as opened:
        yield opened


class Run:
    """A save played by events: each turn is one commit, as both ways of playing make it."""

    def __init__(self, db: Database, *skills: str, talent: str = "take_it_back") -> None:
        sim = held(talent, *skills)
        self.db, self.tid = db, db.create_timeline(1, sim.rng.state(), sim.events)

    @property
    def state(self) -> GameState:
        return self.db.load_state(self.tid)

    def sim(self) -> Simulation:
        rng = RngStreams.from_state(self.db.rng_state(self.tid), 1)
        return Simulation(self.state, rng, RULES, self.db.last_turn(self.tid) + 1)

    def turn(self, *events: EventRecord, said: str = "I go on.", calls: Any = ()) -> int:
        sim = self.sim()
        legend_back.begin(sim)
        for name, args in calls:
            result = apply_tool(sim, name, args)
            assert result.accepted, result.reason
        for type_, payload in events:
            sim.emit(type_, payload)
        record = TurnRecord(sim.turn, said, f"Prose of turn {sim.turn}.")
        self.db.commit_turn(self.tid, record, sim.events, sim.rng.state(), sim.state)
        return sim.turn

    def command(self, *events: EventRecord) -> None:
        sim = self.sim()
        for type_, payload in events:
            sim.emit(type_, payload)
        self.db.commit_events(self.tid, sim.turn, sim.events, sim.rng.state())

    def back(self) -> Simulation:
        return take_back(self.db, self.tid, RULES)

    def is_as(self, before: GameState, turn: int) -> None:
        """All but the use itself is what it was, read with or without a snapshot."""
        (mine,) = before.model_dump()["talents"]
        used = {"talents": [mine | {"spent_on": before.day}], "taken_back": turn}
        assert self.state.model_dump() == before.model_dump() | used
        events = self.db.events(self.tid)
        assert replay((e["type"], e["payload"]) for e in events) == self.state


def rest(days: int = 1) -> EventRecord:
    return ("time_advanced", {"minutes": 1440 * days, "span": "rest", "reason": "sleep"})


# What every other Legendary Talent, and some older ones, keep between turns or in a fight.
KEPT: list[EventRecord] = [
    ("talent_marked", {"set": {"owed": 7, "used:rime_dart": 1}}),  # Late Wounds, Never Twice and the like.
    ("sworn_off", {"to": "guard"}),
    ("friend_made", {"name": "Tam", "talent": "x"}),
    ("friend_joined", {"name": "Tam", "blows": 2}),
    ("truth_told", {"npc": "tam", "name": "Tam", "question": "a?", "answer": "b", "asks": "c?", "turn": 2}),
    ("lesson_offered", {"affinity": "beast", "options": ["rime_dart"], "name": "x"}),
    ("rare_noted", {"skill": "tree_road", "set": {"trees": ["cinder_ford"]}}),
    ("rare_learned", {"skill": "tree_road", "name": "x", "rarity": "epic", "ready": True}),
    ("rare_used", {"skill": "tree_road", "name": "x"}),
    ("rare_marked", {"set": {"x": 1}}),
    ("talent_silenced", {"talent": "take_it_back", "name": "x", "days": 30, "until": 30}),
    ("skill_lent", {"skill": "grave_chill", "name": "x"}),
    ("guest_arrived", {"affinity": "death", "skills": ["grave_chill"], "name": "x"}),
    ("spell_held", {"skill": "rime_dart", "name": "x"}),
    ("hurt_noted", {"affinities": ["beast"]}),
    ("effect_applied", {"kind": "damage", "amount": 3, "source": "hazard:x", "reason": "x"}),
    ("skill_forgotten", {"skill": "frost_shell", "heal": 1, "name": "x"}),
]


def test_d207_a_turn_taken_back_leaves_nothing_the_other_talents_keep(db: Database) -> None:
    run = Run(db, *SKILLS)
    run.turn(calls=[("start_fight", {"foes": [WOLF], "reason": "it was hungry"})])
    before = run.state
    assert before.fight is not None and before.skills["frost_shell"] == 1
    for event in KEPT:  # Each alone changes the state, so none is in the list for nothing.
        assert replay([event], before) != before, event[0]
    turn = run.turn(*KEPT, calls=[("fight_move", {"move": "attack", "stat": "vigor", "target": "f1"})])
    after = run.state
    assert "frost_shell" not in after.skills and after.forgotten and after.sworn_off
    assert after.fight is not None and after.fight.friend == "Tam" and after.truth_owed
    with pytest.raises(Rejected, match="silent for 30 days"):
        run.back()
    db.conn.execute("DELETE FROM event WHERE type = 'talent_silenced'")
    db.conn.commit()
    run.back()
    run.is_as(before, turn)
    assert run.state.skill_rarity["frost_shell"] == before.skill_rarity["frost_shell"]


def test_d207_a_kept_roll_and_a_deal_go_back_too(db: Database) -> None:
    """Whole turns through the engine's own tools, not events made by hand."""
    run = Run(db, *SKILLS)
    run.turn(
        calls=[("introduce_npc", {"name": "Tam", "role": "smith", "tier": 1, "disposition": "friendly"})]
    )
    before = run.state
    sim = run.sim()
    legend_back.begin(sim)
    one_talent.hold(sim.state, "unbreakable_deal")
    deal = {"npc": "Tam", "theirs": "mend the boat", "yours": "bring him the iron"}
    made = apply_tool(sim, "make_deal", deal)
    assert made.accepted, made.reason
    one_talent.hold(sim.state, "take_it_back")
    others = ("talent_spent", "talent_gift_given")  # Those were the other Talent's.
    sim.events[:] = [e for e in sim.events if e[0] not in others]
    kept = {"check_id": "c", "stat": "vigor", "outcome": "failure", "roll": 9, "complication": False}
    sim.emit("check_resolved", {**kept, "put_away": "x", "difficulty": "hard", "chance": 50})
    record = TurnRecord(sim.turn, "I deal.", "They dealt.")
    db.commit_turn(run.tid, record, sim.events, sim.rng.state(), sim.state)
    assert run.state.kept_roll == 9 and len(run.state.hooks) == len(before.hooks) + 2
    run.back()
    run.is_as(before, 2)


def test_d207_the_dice_fall_anew(db: Database) -> None:
    run = Run(db)
    climb = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "stakes": "a fall"}
    run.turn(calls=[("request_check", climb)])
    dice = db.rng_state(run.tid)
    run.back()
    assert db.rng_state(run.tid) == dice
    run.turn(calls=[("request_check", climb)])
    first, second = (
        e["payload"]["roll"] for e in db.events(run.tid, every=True) if e["type"] == "check_resolved"
    )
    assert first != second
    assert [e["payload"]["roll"] for e in db.events(run.tid) if e["type"] == "check_resolved"] == [second]


def test_the_page_counts_the_events_of_a_turn_taken_back_too(db: Database) -> None:
    """D-219: the page's version may only grow, or the page would take an older screen for the new one."""
    run = Run(db)
    run.turn(rest())
    before = db.count_events(run.tid)
    assert before == len(db.events(run.tid, every=True))
    run.back()
    assert db.count_events(run.tid) == len(db.events(run.tid, every=True)) >= before
    assert len(db.events(run.tid)) < before
    assert db.count_events("no such timeline") == 0


def test_d207_it_works_once_a_day_and_a_night_slept_twice_does_not_give_it_back(db: Database) -> None:
    run = Run(db)
    run.turn()
    before = run.state
    run.turn(rest())
    assert run.state.day == before.day + 1
    run.back()
    assert run.state.day == before.day
    with pytest.raises(Rejected, match="used; it can be used again in 2 days"):
        run.back()
    run.turn(rest())
    with pytest.raises(Rejected, match="again tomorrow"):
        run.back()
    run.turn(rest())
    run.back()  # The third day of waking up.
    assert db.taken_back(run.tid) == {2, 4}


def test_d207_only_the_turn_just_taken(db: Database) -> None:
    older = Run(db, talent="saved_luck")
    older.turn()
    assert not any(e["type"] == legend_back.BEGAN for e in db.events(older.tid))  # Other saves are as ever.
    with pytest.raises(Rejected, match="no Talent"):
        older.back()
    older.command(("talent_chosen", {"talent": "take_it_back", "name": "x", "rarity": "x", "settled": True}))
    with pytest.raises(Rejected, match="no turn to take back"):  # It came after that turn.
        older.back()
    run = Run(db)
    run.turn(said="[The game begins.]")
    with pytest.raises(Rejected, match="already happened"):
        run.back()


@pytest.mark.parametrize("when", ["in the turn", "still"])
def test_d207_not_once_downed(db: Database, when: str) -> None:
    run = Run(db)
    down: list[EventRecord] = [("downed", {})]
    heal: EventRecord = ("effect_applied", {"kind": "heal", "amount": 0, "source": "x", "reason": "x"})
    run.turn(*down, *([heal] if when == "in the turn" else []))
    assert run.state.downed is (when == "still")
    with pytest.raises(Rejected, match="Downed"):
        run.back()


def test_d207_choices_since_go_back_but_time_and_trials_stop_it(db: Database) -> None:
    run = Run(db)
    run.turn()
    before = run.state
    run.turn()
    run.command(("skill_gained", {"skill": "rime_dart", "rank": 1, "rarity": "common"}))
    assert "rime_dart" in run.state.skills
    run.back()
    run.is_as(before, 2)
    late = Run(db)
    late.turn()
    late.command(rest())
    with pytest.raises(Rejected, match="something has happened since"):
        late.back()


def test_d207_a_refusal_changes_nothing(db: Database) -> None:
    run = Run(db)
    run.turn(("downed", {}))
    was = list(db.conn.iterdump())
    with pytest.raises(Rejected):
        run.back()
    assert list(db.conn.iterdump()) == was


def test_d207_a_snapshot_or_a_summary_of_the_turn_goes_and_the_players_settings_stay(db: Database) -> None:
    run = Run(db)
    for _ in range(SNAPSHOT_EVERY - 1):
        run.turn()
    before = run.state
    db.add_summary(run.tid, Summary("scene", 1, 8, "Before."))
    turn = run.turn(("arrived", {"region": "ford_reaches", "place": "x"}))
    assert turn == SNAPSHOT_EVERY and db.conn.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0] == 1
    db.add_summary(run.tid, Summary("scene", 9, 10, "Of it."))
    run.command(("settings_set", {"violence": "low"}))
    run.back()
    run.is_as(before.model_copy(update={"violence": "low"}), turn)
    assert [s.text for s in db.summaries(run.tid)] == ["Before."]
    assert scenes.owed_spans(db, run.tid) == []  # The arrival never happened, so the scene is still open.
    for _ in range(SNAPSHOT_EVERY):
        run.turn()
    assert db.conn.execute("SELECT turn FROM snapshot").fetchall()[0][0] == 2 * SNAPSHOT_EVERY
    assert run.state == replay((e["type"], e["payload"]) for e in db.events(run.tid))


def test_d207_a_fork_from_either_side_of_it_holds(db: Database) -> None:
    run = Run(db)
    run.turn()
    run.turn(("sworn_off", {"to": "guard"}))
    run.back()
    run.turn()
    assert db.load_state(db.fork(run.tid, 2)).sworn_off == "guard"  # Before it was taken back.
    assert db.load_state(db.fork(run.tid, 3)).sworn_off == ""


def test_d207_the_narrator_is_told_and_the_story_leaves_it_out(db: Database) -> None:
    run = Run(db)
    run.turn(said="I wait.")
    run.turn(said="I hit Tam.")
    run.back()
    told = due_material(run.state, WORLD, 3)
    assert "Mine: the player has just taken back turn 2. It never happened." in told
    assert "taken back" not in due_material(run.state, WORLD, 4)
    recent = [said for said, _ in db.recent_turns(run.tid, 2)]
    assert recent == ["I wait.", f"{legend_back.MARK} I hit Tam."]
    assert db.turn_rows(run.tid, 2, 2)[0][1] == recent[1]  # The scene's summary is written from this.
    assert db.recent_turn_rows(run.tid, 2) == [(1, "I wait.", "Prose of turn 1.")]
    assert db.last_scene(run.tid) == "Prose of turn 1."
    run.turn(said="I greet Tam.")
    book = novel.render(novel.build(db, run.tid))
    assert "Prose of turn 1." in book and "turn 2" not in book and "Prose of turn 3." in book
    page = chronicle.render_markdown(chronicle.build(db, WORLD, run.tid))
    assert "### Turn 2 (taken back)" in page and "Mine: turn 2 never happened; only you remember it" in page


def _turn(game: Game, said: str, prose: str) -> None:
    assert game("begin", said)[0] == 0
    assert game.narrate(prose)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out


def test_d207_session_take_back_from_the_turn_to_the_page(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    code, out = game("take-back")
    assert code != 0 and "no Talent" in out
    _given(game, "take_it_back")
    before, _ = game.state()
    page = tmp_path / "screen.json"
    was = json.loads(page.read_text(encoding="utf-8"))
    _turn(game, "I call out to the voice.", "The voice laughed at her.")
    seen = json.loads(page.read_text(encoding="utf-8"))
    assert "Ready." in seen["talent"]["rule"] and "laughed" in json.dumps(seen["prose"])
    assert game("begin", "I run.")[0] == 0
    assert game("take-back")[0] != 0  # Not with a turn in progress.
    assert game("abandon")[0] == 0
    code, out = game("take-back")
    assert code == 0 and "Salt Luck: turn 3 never happened; only you remember it" in out, out
    assert "The Ledger opened in Wren's head." in out
    after, last = game.state()
    assert last == 3 and after.suggested == before.suggested and after.odds_shown == before.odds_shown
    now = json.loads(page.read_text(encoding="utf-8"))
    assert now["prose"] == was["prose"] and now["turn"] == 2 and now["odds"] == was["odds"]
    assert len({was["version"], seen["version"], now["version"]}) == 3
    assert "Used: ready again tomorrow." in now["talent"]["rule"]
    code, out = game("take-back")
    assert code != 0 and "has been used" in out
    code, out = game("begin", "--option", "3")  # Its odds are on the page again, so it rolls at once.
    assert code == 0 and "Engine check:" in out, out
    assert "the player has just taken back turn 3" in out and legend_back.MARK in out
    logged = main(["log", "--db", str(game.db), "--config", str(game.config), "--turn", "3"])
    assert logged == 0 and "(taken back)" in game.capsys.readouterr().out


def test_d207_a_question_asked_back_and_a_beasts_offer_lapse_in_session_play_too(game: Game) -> None:
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        asks = {"npc": "tam", "name": "Tam", "question": "a?", "answer": "", "asks": "c?", "turn": 2}
        offer = {"kind": "marsh wolf", "way": "hide", "turn": 2}
        events: list[EventRecord] = [("truth_told", asks), ("beast_offered", offer)]
        db.commit_events(tid, 3, events, db.rng_state(tid))
    assert game.state()[0].truth_owed and game.state()[0].beast_offer
    _turn(game, "I say nothing.", "Tam waited, then shrugged.")
    assert game.state()[0].truth_owed is None and game.state()[0].beast_offer is None


def test_d207_play_takes_a_turn_back(tmp_path: Path, capsys: Any) -> None:
    """`pantheon play`: `/take-back` puts the scene before the turn on the screen again."""
    _, _, tid = play(tmp_path, [*started_game(), "/take-back", "/quit"], talk())
    assert "no Talent of the character's" in capsys.readouterr().out
    pick = {"talent": "take_it_back", "name": "x", "rarity": "legendary", "settled": True}
    with Database.open(tmp_path / "game.db") as opened:
        opened.commit_events(tid, 2, [("talent_chosen", pick)], opened.rng_state(tid))
        before, opening = opened.load_state(tid), opened.last_scene(tid)
    lines = ["I wait.", "/take-back", "/take-back", "I listen.", "/quit"]
    client = MockClient([*narration(), *narration()])
    config = str(tmp_path / "none.toml")
    db_path = str(tmp_path / "game.db")
    assert main(["play", "--db", db_path, "--config", config], ask=scripted(lines), client=client) == 0
    out = capsys.readouterr().out
    assert "Take It Back: turn 2 never happened" in out and "has been used" in out
    assert out.count(" ".join(opening.split()[4:7])) >= 2
    assert "the player has just taken back turn 2" in str(client.calls[-1])
    with Database.open(tmp_path / "game.db") as opened:
        after = opened.load_state(tid)
        assert opened.last_turn(tid) == 3 and opened.taken_back(tid) == {2}
        assert (one_talent.held(after).spent_on, after.wounds) == (before.day, before.wounds)
