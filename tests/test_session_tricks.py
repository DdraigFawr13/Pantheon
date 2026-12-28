"""Tricks through session play and `pantheon play` (docs/specs/tricks.md, J1, J8, J9; D-254, MF16.S2)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.preview import offer_trick
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import EventRecord, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.llm.client import LLMReply, ToolCall
from pantheon.llm.mock import MockClient
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli.app import main, rules_for
from tests.test_play import PROSE, narration, scripted
from tests.test_session import WORLD, _affinity_fight

TOLD = (
    "The hounds circle in from the dark. An iron chandelier sways on a chain above them, and the links are "
    "rusted through. Dust drifts down on the flagstones as you set your back to the wall."
)
TRICK = {
    "result": "down",
    "uses": "told",
    "thing": "iron chandelier",
    "seen": "an iron chandelier sways on a chain",
    "helps": "the links are rusted through",
}
MOVE = {"move": "trick", "stat": "agility", "target": "f1", "trick": TRICK}
GUARD = {"label": "Raise your guard", "cost": "time", "fight": {"move": "guard", "stat": "vigor"}}
TALK = {"label": "Talk it down", "fight": {"move": "settle", "stat": "presence", "target": "f1"}}


class Table:
    """A saved fight, played through the session's commands."""

    def __init__(self, tmp_path: Path, capsys: Any, *before: EventRecord) -> None:
        self.base, self.db = _affinity_fight(tmp_path, *before)
        self.path, self.capsys = tmp_path, capsys

    def __call__(self, *args: str, code: int = 0) -> str:
        self.capsys.readouterr()
        got = main([*self.base, *args])
        said = str(self.capsys.readouterr().out)
        assert got == code, said
        return " ".join(said.split())

    def trick(self, code: int = 0, **changed: Any) -> str:
        return self("tool", "fight_move", json.dumps({**MOVE, "trick": {**TRICK, **changed}}), code=code)

    def turn(
        self, prose: str, *actions: dict[str, Any], begin: tuple[str, ...] = ("I hold my guard",)
    ) -> str:
        said = self("begin", *begin)
        if "Engine fight" not in said:
            self("tool", "fight_move", json.dumps(GUARD["fight"]))
        (self.path / "p.md").write_text(prose, encoding="utf-8")
        said += self("narrate", str(self.path / "p.md"))
        assert "Not accepted" not in said, said
        offered = self("tool", "suggest_actions", json.dumps({"actions": actions or [GUARD, TALK, PLAIN]}))
        assert "ejected" not in offered and "not accepted" not in offered.lower(), offered
        return said + self("commit")

    def screen(self) -> dict[str, Any]:
        self("screen", str(self.path / "s.json"))
        shown: dict[str, Any] = json.loads((self.path / "s.json").read_text(encoding="utf-8"))
        return shown

    def saved(self) -> Any:
        with Database.open(self.db) as db:
            return db.load_state(db.latest_timeline() or "")


PLAIN = {"label": "Strike at the first hound", "fight": {"move": "attack", "stat": "vigor", "target": "f1"}}
OFFER = {"label": "Bring the chandelier down on it", "fight": MOVE}


@pytest.fixture
def table(tmp_path: Path, capsys: Any) -> Table:
    return Table(tmp_path, capsys)


def scene(words: str = TOLD) -> str:
    return f"{words}\n\n<<CHECK>>"


def test_d254_j1_a_typed_trick_shows_its_card_and_waits_for_go(table: Table) -> None:
    table.turn(scene())
    before = table.saved()
    table("begin", "I cut the chain of the chandelier over it")
    versions = [table.screen()["version"]]
    said = table.trick()
    assert "Trick: the iron chandelier. Agility +6" in said
    assert 'It fits well +2 "the links are rusted through" helps.' in said and "Engine fight" not in said, (
        said
    )
    shown = table.screen()
    versions.append(shown["version"])
    assert "Trick" in shown["preview"]["text"]
    does = " ".join(shown["preview"]["about"]["does"])
    assert "If it works: Ash Hound" in does and "If it fails: nothing happens" in does
    assert table.saved() == before
    said = table("go")
    assert "Engine fight" in said and '"It fits well", 10' in said, said
    versions.append(table.screen()["version"])
    assert len(set(versions)) == 3
    table("abandon")
    assert table.saved() == before


def test_d254_j1_backing_off_costs_nothing_and_rewording_wins_nothing(table: Table) -> None:
    table.turn(scene())
    before = table.saved()
    table("begin", "I drop the chandelier on it")
    plain = table.trick(helps=None)
    assert "Agility +4" in plain and "fits" not in plain
    was = table.screen()["version"]
    table("abandon")
    assert table.saved() == before and table.screen()["version"] != was
    table("begin", "I drop the chandelier with its rusted chain on it")
    assert "Agility +4" in table.trick()  # As they were shown first this turn.
    table("abandon")


def test_d254_j1_a_refused_trick_says_why_and_leaves_the_move_open(table: Table) -> None:
    table.turn(scene())
    table("begin", "I drop the grand piano on it")
    was = table.screen()["version"]
    said = table.trick(thing="grand piano", seen="a grand piano hangs above")
    assert "no scene the player has read" in said and "Trick:" not in said
    shown = table.screen()
    assert not shown.get("preview")
    said = table("tool", "fight_move", json.dumps({**MOVE, "confirmed": True}))
    assert "without confirmed" in said and "Engine fight" not in said
    assert "It fits well +2" in table.trick()  # The same turn still takes a sound one.
    assert table.screen()["version"] != was
    table("abandon")


def test_d254_j8_a_picked_trick_rolls_at_once_at_the_odds_shown(table: Table) -> None:
    table.turn(scene(), OFFER, GUARD, TALK)
    row = table.screen()["options"][0]
    assert row["label"] == OFFER["label"] and ["It fits well", 2] in [list(p) for p in row["parts"]]
    shown = int(row["odds"].split("+")[1])
    said = table("begin", "--option", "1")
    assert "Engine fight" in said and "Preview" not in said, said
    assert f'"modifier": {shown}' in said, said


def test_d254_j8_a_trick_quotes_scenes_from_the_whole_fight(table: Table) -> None:
    table.turn(scene())
    with Database.open(table.db) as db:
        tid = db.latest_timeline() or ""
        for n in range(12):  # More scenes than the narrator is shown.
            turn = db.last_turn(tid) + 1
            record = TurnRecord(turn=turn, player_input="I wait", narration=f"Nothing moves, once more {n}.")
            db.commit_turn(tid, record, [], db.rng_state(tid), db.load_state(tid))  # The tenth is a snapshot.
        told = db.told_scenes(tid, 2, fighting=True)
        assert any("chandelier" in t for t in told)
        assert not any("chandelier" in t for t in db.told_scenes(tid, 2, fighting=False))
    table("begin", "I drop the chandelier on it")
    assert "It fits well +2" in table.trick()


def test_d254_j9_the_player_is_told_once_that_ideas_work(table: Table) -> None:
    assert not table.saved().tricks_told  # The save is from before, in the middle of a fight.
    assert "you can use the place, an object or a skill in your own way" in table.turn(scene())
    assert table.saved().tricks_told
    assert "in your own way" not in table.turn(scene("The hounds pace, and the chain creaks above you."))


def test_d254_j9_a_save_replays_to_the_same_state(table: Table) -> None:
    table.turn(scene(), OFFER, GUARD, TALK)
    table.turn(scene("It falls with a crash of iron, and dust rolls out."), begin=("--option", "1"))
    with Database.open(table.db) as db:
        tid = db.latest_timeline() or ""
        assert db.load_state(tid) == replay((e["type"], e["payload"]) for e in db.events(tid))
        kinds = [r[0] for r in db.conn.execute("SELECT type FROM event")]
        (rolled,) = db.conn.execute(
            "SELECT payload_json FROM event WHERE type = 'check_resolved' ORDER BY seq DESC LIMIT 1"
        ).fetchone()
    assert "tricks_told" in kinds
    assert json.loads(rolled)["stakes"] == "a trick in the fight"


def test_d254_play_in_the_terminal_shows_the_card_and_asks(table: Table, tmp_path: Path) -> None:
    table.turn(scene())
    call = LLMReply(tool_calls=(ToolCall("t", "fight_move", MOVE),))
    prose = LLMReply(text=scene("It comes down in a crash of iron links, and the floor shakes with it."))
    acts = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": [GUARD, TALK, PLAIN]}),))
    argv = ["play", "--db", str(table.db), "--config", str(tmp_path / "none.toml")]
    lines = ["I drop the chandelier", "n", "I drop the chandelier", "y", "/quit"]
    table.capsys.readouterr()
    client = MockClient([call, call, prose, acts, *narration()])
    assert main(argv, ask=scripted(lines), client=client) == 0
    out = " ".join(table.capsys.readouterr().out.split())
    assert out.count("It fits well +2") == 3  # On the card, both times, and on the roll's line (D-266).
    assert "You back off" in out and "If it works: Ash Hound" in out
    assert "Used up for this fight's tricks:" in out or "The trick fails" in out or "(Agility" in out
    assert PROSE  # The scripts share one scene.


def test_d254_an_offered_trick_is_graded_when_it_is_offered(table: Table) -> None:
    """What the narrator says of the fit is dropped, and a quote no scene has is refused with the choices."""
    table.turn(scene())
    with Database.open(table.db) as db:
        tid = db.latest_timeline() or ""
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, rules_for(WORLD), db.last_turn(tid) + 1)
        sim.told = db.told_scenes(tid, 4, fighting=True)
    lied = {**TRICK, "helps": None, "graded": {"fit": "good"}}
    offered = {"label": "Drop it", "fight": {**MOVE, "confirmed": True, "trick": lied}}
    done = apply_tool(sim, "suggest_actions", {"actions": [offered, GUARD, TALK]})
    assert done.accepted, done.reason
    check = sim.state.suggested[0].check
    assert check is not None and check["trick"]["graded"]["fit"] == "fair" and not check["confirmed"]
    assert offer_trick(sim, {}, MOVE, first=True)["trick"]["graded"]["fit"] == "good"
    wrong = {"label": "Drop it", "fight": {**MOVE, "trick": {**TRICK, "seen": "a crystal chandelier"}}}
    done = apply_tool(sim, "suggest_actions", {"actions": [wrong, GUARD, TALK]})
    assert not done.accepted and "no scene the player has read" in str(done.reason)


def test_d254_j8_a_trick_picked_in_the_terminal_rolls_at_once(table: Table, tmp_path: Path) -> None:
    table.turn(scene(), OFFER, GUARD, TALK)
    prose = LLMReply(text=scene("It comes down in a crash of iron links, and the floor shakes with it."))
    acts = LLMReply(tool_calls=(ToolCall("s", "suggest_actions", {"actions": [GUARD, TALK, PLAIN]}),))
    argv = ["play", "--db", str(table.db), "--config", str(tmp_path / "none.toml")]
    table.capsys.readouterr()
    client = MockClient([prose, acts])
    assert main(argv, ask=scripted(["1", "/quit"]), client=client) == 0
    out = " ".join(table.capsys.readouterr().out.split())
    assert "It comes down in a crash" in out and "Preview" not in out
    with Database.open(table.db) as db:
        assert "trick_done" in [e["type"] for e in db.events(db.latest_timeline() or "")]
