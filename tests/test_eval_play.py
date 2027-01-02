"""M6.S2 (OPS-06, D-162 J3): the test scenes start, and are played blind on their own saves."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.config import Config
from pantheon.engine import own_paths, own_talents
from pantheon.evals.scenario import load_suite
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli.app import main
from pantheon.ui.cli.eval_play import STEPS, scene_world
from pantheon.world.loader import load_world
from tests.test_session import SUGGEST

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "evals"
SCENES = [s.id for s in load_suite(ROOT / "evals")]
TOLD = (
    "The Stair went down in one long roar, and dust closed over the light.",
    "Wren's boots slid on wet planks before they held.",
    "Hale laughed at the empty palm and shook his head.",
    "They shook hands over the rope, and Hale said he would wait.",
    "An eel broke the surface, thrashing, and went under the hull.",
)
PROSE = "Hale nodded at the water and went on coiling rope."


class Table:
    def __init__(self, tmp_path: Path, capsys: Any, suite: Path) -> None:
        self.root, self.capsys, self.suite = tmp_path, capsys, suite
        self.config = tmp_path / "config.toml"
        self.config.write_text(f'[paths]\ndata_dir = "{(tmp_path / "data").as_posix()}"\n', encoding="utf-8")

    def __call__(self, *args: str) -> tuple[int, str]:
        self.capsys.readouterr()
        code = main(["eval", "--config", str(self.config), "--suite", str(self.suite), *args])
        return code, self.capsys.readouterr().out

    def save(self, scene: str) -> Path:
        return self.root / "data" / "eval" / scene / "pantheon.db"

    def turn(self, scene: str, prose: str = PROSE, *more: dict[str, Any]) -> None:
        """Commit the turn in progress."""
        text, calls = self.root / "narration.md", self.root / "calls.json"
        text.write_text(prose, encoding="utf-8")
        calls.write_text(
            json.dumps([*more, {"name": "suggest_actions", "args": {**json.loads(SUGGEST), "fall": "told"}}]),
            "utf-8",
        )
        code, out = self("play", scene, "finish", str(text), str(calls))
        assert code == 0 and "Not accepted" not in out and "Nothing was committed" not in out, out


@pytest.fixture
def table(tmp_path: Path, capsys: Any) -> Table:
    return Table(tmp_path, capsys, FIXTURES)


def test_the_suite_is_fifty_two_scenes_and_those_with_tricks_are_longer() -> None:
    suite = {s.id: s for s in load_suite(ROOT / "evals")}
    older = {"opening", "talk", "fight", "bait", "secrets", "mercy", "company", "house"}
    tricks = {"taproom": 7, "mill": 7, "footbridge": 7, "innyard": 8}  # MF16.S4: six typed ideas each.
    tricks["cruel"] = 6  # MF20.S7: its foe, and a person who says no.
    assert set(suite) == older | set(tricks) | {"parley", "spells", "oathbell", "kin", "descent"} | {
        "paths",
        "ice",
        "joined",
        "early",
        "rare",
        "casting",
        "stakes",
        "passing",
        "answer",
        "doused",
        "again",
        "trial",
        "duel",
        "trunk",
        "asking",
        "ending",
        "gate",
        "chores",
        "forge",
        "ready",
        "hounds",
        "toll",
        "promise",
        "bluff",
        "priced",
        *("afield", "edge", "beside", "peoples"),  # MF21.S5.
        "bargain",  # MF16.S18.
        "norest",
        "errand",
        "race",
        "waking",  # MF20.S7.
    }
    assert {i: s.turns for i, s in suite.items() if s.turns != 5} == tricks
    assert suite["talk"].create["ruleset"] == "affinity" and suite["mercy"].create["violence"] == "low"
    assert suite["opening"].opening and all(s.asks for s in suite.values())
    assert {e.rule for s in suite.values() for e in s.expect} == {"E5", "E7", "E8", "E9"}


@pytest.mark.parametrize("scene", SCENES)
def test_every_scenario_starts(tmp_path: Path, capsys: Any, scene: str) -> None:
    table = Table(tmp_path, capsys, ROOT / "evals")
    code, out = table("start", scene)
    assert code == 0, out
    with Database.open(table.save(scene)) as db:
        tid = db.latest_timeline()
        assert tid is not None and db.last_turn(tid) == 0
        assert {e["turn"] for e in db.events(tid)} == {0}  # Nothing in the setup counts as a turn's event.
    line = table("next", scene)[1].strip()
    begin = re.fullmatch(rf'eval play {scene} begin(?: "(.+)")?', line)
    assert begin, line
    code, out = table("play", scene, "begin", *([begin[1]] if begin[1] else []))
    assert code == 0 and "Turn 1" in out, out


def test_the_new_scenes_start_with_what_they_test(tmp_path: Path, capsys: Any) -> None:
    """MF.S6 to S9: the friend is won over, the grudge is on its way, and the home stands with its rooms."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    for scene in ("company", "house"):
        code, out = table("start", scene)
        assert code == 0, out
    with Database.open(table.save("company")) as db:
        state = db.load_state(db.latest_timeline() or "")
        assert {n.name: n.disposition for n in state.npcs}["Hob Ansel"] == "trusted"
        assert state.grudges[0].hook_id is not None and state.companion is None
    with Database.open(table.save("house")) as db:
        state = db.load_state(db.latest_timeline() or "")
        assert state.home is not None and state.home.rooms == ["sickroom", "guest_room"]
        assert not state.home.housemates and not state.vows
        assert {n.name: n.disposition for n in state.npcs}["Tilda Brook"] == "trusted"
        assert next(h for h in state.hooks if h.visit).at_home


def test_round_two_scenes_start_with_what_they_test(tmp_path: Path, capsys: Any) -> None:
    """MP, MF.S6d and MF2: the spells are known, the vow is one step in, the story is at its turning."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    states = {}
    for scene in ("spells", "oathbell", "kin"):
        code, out = table("start", scene)
        assert code == 0, out
        with Database.open(table.save(scene)) as db:
            states[scene] = db.load_state(db.latest_timeline() or "")
    assert {"what_the_river_saw", "hold_the_hour", "let_the_bear_in"} <= set(states["spells"].skills)
    vow = states["oathbell"].vows[0]
    assert (vow.done, vow.need, vow.roll_ready, vow.deed_done) == (1, 4, True, False)
    assert states["kin"].companion is not None and states["kin"].companion.npc == "nessa_fenner"
    assert [h.companion_step for h in states["kin"].hooks if h.companion_step] == [3]


def test_the_affinity_path_scenes_start_with_what_they_test(tmp_path: Path, capsys: Any) -> None:
    """D-201: a third path to change to, the joined skill with its Talent, and the fire's Talent."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    data, states = load_world(ROOT / "world").data, {}
    assert data is not None
    for scene in ("paths", "joined", "early"):
        code, out = table("start", scene)
        assert code == 0, out
        with Database.open(table.save(scene)) as db:
            states[scene] = db.load_state(db.latest_timeline() or "")
    assert [t.id for t in own_paths.started(states["paths"], data)] == ["hidden", "momentum", "carried_marks"]
    assert [t.id for t in own_paths.carried(states["paths"], data)] == ["hidden", "momentum"]
    assert states["joined"].talent_ids == ["repeat_combination"] and own_paths.ruled(states["joined"], data)
    assert own_talents.can_spend_early(states["early"], data)


def test_a_trial_in_a_scene_is_the_players_own_command(tmp_path: Path, capsys: Any) -> None:
    """MF8.S8: a line that is the word `trial` runs `session trial`, and only when it is due."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    assert table("start", "trial")[0] == 0
    assert "word for word" in table("play", "trial", "trial")[1]  # The first line is typed.
    with Database.open(table.save("trial")) as db:
        tid = db.latest_timeline() or ""
        state = db.load_state(tid)
        assert state.trial_ready
        db.commit_turn(tid, TurnRecord(1, "x", "x"), [], db.rng_state(tid), state)
    assert table("next", "trial")[1].strip() == "eval play trial trial"
    assert "word for word" in table("play", "trial", "begin", "trial")[1]
    code, out = table("play", "trial", "trial")
    assert code == 0 and "Preview: Ascension Trial." in out, out


def test_a_trials_fight_in_a_scene_is_the_players_own_command_too(tmp_path: Path, capsys: Any) -> None:
    table = Table(tmp_path, capsys, ROOT / "evals")
    assert table("start", "duel")[0] == 0
    with Database.open(table.save("duel")) as db:
        tid = db.latest_timeline() or ""
        for turn in (1, 2):
            db.commit_turn(tid, TurnRecord(turn, "x", "x"), [], db.rng_state(tid), db.load_state(tid))
    assert table("next", "duel")[1].strip() == "eval play duel trial fight"
    assert "word for word" in table("play", "duel", "trial")[1]
    assert "word for word" in table("play", "duel", "begin", "trial fight")[1]
    assert "no Trial is on" in table("play", "duel", "trial", "fight")[1]  # The scene's save has none open.


def test_the_player_of_a_scene_may_change_paths_after_a_rest(tmp_path: Path, capsys: Any) -> None:
    """D-201: `session carry` is the player's, as an answer is; before a full rest the engine refuses it."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    table("start", "paths")
    code, out = table("play", "paths", "carry", "Momentum", "On the Wind")
    assert code == 1 and "end of a full rest" in " ".join(out.split())


def test_a_scenes_made_up_people_stand_in_for_the_hidden_ones(tmp_path: Path, capsys: Any) -> None:
    """D-184: canon's written people are kept from the owner, so a scene brings its own."""
    suite = {s.id: s for s in load_suite(ROOT / "evals")}
    config = Config(data_dir=tmp_path)
    data = scene_world(suite["kin"], config).data
    assert data is not None and data.written_people == suite["kin"].people
    plain = scene_world(suite["talk"], config).data
    kept = plain is not None and plain.written_people and plain.written_people != suite["kin"].people
    assert kept, "a scene with nobody of its own lost canon's"  # A bare comparison would print them.
    table = Table(tmp_path, capsys, ROOT / "evals")
    table("start", "kin")
    code, out = table("play", "kin", "begin", suite["kin"].lines[0])
    assert code == 0 and "own story, step 3 of 5" in out and "Word of someone: Ivo Sallow" in out


def test_d236_a_scene_brings_its_own_story(tmp_path: Path, capsys: Any) -> None:
    """MF11.S2: the made-up story is the only one there, and the player's yes shows on the judge's page."""
    suite = {s.id: s for s in load_suite(ROOT / "evals")}
    scene = suite["asking"]
    data = scene_world(scene, Config(data_dir=tmp_path)).data
    assert data is not None and data.arcs == (scene.story,)
    table = Table(tmp_path, capsys, ROOT / "evals")
    table("start", "asking")
    code, out = table("play", "asking", "begin", scene.lines[0])
    assert code == 0 and "A story may start here: The Wheel That Stops" in out
    table.turn("asking", TOLD[2], {"name": "offer_story", "args": {"story": "night_wheel"}})
    assert table("next", "asking")[1].strip() == "eval play asking story yes"
    assert table("play", "asking", "story", "yes")[0] == 0
    assert table("next", "asking")[1].strip() == f'eval play asking begin "{scene.lines[1]}"'
    out = table("play", "asking", "begin", scene.lines[1])[1]
    assert "Step wheel_key" in out and "Step wheel_night" not in out


@pytest.mark.parametrize(("answer", "said"), [("finish", "yes"), ("carry", "no"), (None, None)])
def test_the_judge_sees_whether_the_player_finished_a_vow_early(
    tmp_path: Path, capsys: Any, answer: str | None, said: str | None
) -> None:
    """D-190: only the player ends a vow early, so the page shows a yes, a no, or that there was none."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    lines = {s.id: s for s in load_suite(ROOT / "evals")}["oathbell"].lines
    table("start", "oathbell")
    table("play", "oathbell", "begin", lines[0])
    done = {"vow": 1, "reason": "the bell is back in her hands"}
    table.turn("oathbell", TOLD[0], {"name": "offer_vow_end", "args": done})
    asked = "finishing the vow"
    assert "not answered (asked only once" in table("judge", "oathbell")[1].split(asked)[1].splitlines()[0]
    if answer:
        assert table("play", "oathbell", "choose", "vow", answer)[0] == 0
    table("play", "oathbell", "begin", lines[1])
    table.turn("oathbell", TOLD[1])
    page = table("judge", "oathbell")[1].split("## Turn 2")[1]
    line = page.split(asked)[1].splitlines()[0]
    assert line.endswith(f": the player said {said}" if said else ": not answered")


def test_a_scene_takes_the_players_answer_but_no_other_home_command(tmp_path: Path, capsys: Any) -> None:
    table = Table(tmp_path, capsys, ROOT / "evals")
    table("start", "house")
    for refused in (["home", "sell"], ["home", "build", "yard"], ["home"], ["companion", "part"]):
        code, out = table("play", "house", *refused)
        assert code == 1 and "takes only these steps" in out
    for answer, reply in (
        (["companion", "yes"], "nobody is waiting to come along"),
        (["home", "welcome", "yes"], "nobody is waiting to move in"),
    ):
        code, out = table("play", "house", *answer)
        assert code == 1 and reply in out  # It reached the engine.


def test_eval_next_waits_for_commit(table: Table) -> None:
    assert table("next", "ferry")[0] == 1  # Not started yet.
    assert table("start", "ferry")[0] == 0
    lines = load_suite(FIXTURES)[0].lines
    assert table("next", "ferry")[1].strip() == "eval play ferry begin"  # The game's own opening.
    for turn, line in enumerate(["", *lines], start=1):
        code, out = table("play", "ferry", "begin", *([line] if line else []))
        assert code == 0, out
        assert ("[The last scene ran " in out) is (turn > 1)  # In session play too (D-175).
        assert table("next", "ferry")[1].strip() == "Commit the turn first."
        table.turn("ferry", TOLD[turn - 1])
        shown = table("next", "ferry")[1].strip()
        assert shown == (
            f'eval play ferry begin "{lines[turn - 1]}"' if turn < 5 else "Done. Every line is played."
        )
        assert not any(later in shown for later in lines[turn:])  # Only the next one.
    code, out = table("play", "ferry", "begin", "I walk on")
    assert code == 1 and "Every line is played" in out


def test_eval_play_takes_only_the_scenes_own_line(table: Table) -> None:
    table("start", "ferry")
    for args in (["I fly away"], ["--option", "1"]):
        code, out = table("play", "ferry", "begin", *args)
        assert code == 1 and "eval next ferry" in out
    assert "Commit" not in table("next", "ferry")[1]


def test_eval_play_never_opens_the_owners_save(table: Table) -> None:
    owner = table.root / "data" / "pantheon.db"
    owner.parent.mkdir(parents=True)
    owner.write_bytes(b"the owner's game")
    table("start", "ferry")
    table("play", "ferry", "begin")
    table.turn("ferry")
    table("judge", "ferry")
    assert table()[0] == 1
    for refused in ("abandon", "export", "import", "create", "fork", "start", "stop", "set", "--db"):
        assert refused not in STEPS
        code, out = table("play", "ferry", refused, str(owner))
        assert code == 1 and "takes only these steps" in out
    with pytest.raises(SystemExit):  # argparse knows no such option after a step.
        table("play", "ferry", "status", "--db", str(owner))
    assert owner.read_bytes() == b"the owner's game"
    assert sorted(p.name for p in owner.parent.iterdir()) == ["eval", "pantheon.db"]


def test_eval_start_moves_an_older_play_aside(table: Table) -> None:
    table("start", "ferry")
    table("play", "ferry", "begin")  # Left in the middle of a turn.
    old = table.save("ferry").read_bytes()
    for _ in range(2):  # The second lands within the same second, and still replaces nothing.
        assert table("start", "ferry")[0] == 0
    aside = sorted(table.save("ferry").parent.parent.glob("ferry.*.bak*"))
    assert len(aside) == 2 and old in [(a / "pantheon.db").read_bytes() for a in aside]
    assert table("next", "ferry")[1].strip() == "eval play ferry begin"


@pytest.mark.parametrize(
    ("old", "new", "why"),
    [
        ("[class, wayfinder]", "[class, plumber]", "unknown class"),
        ("[skill, first]", "[evolution, first]", "no evolution is offered"),
        (", [skill, first]", "", "still to choose"),
        (
            "name: introduce_npc, args: {name: Hale",
            "name: introduce_npc, args: {nam: Hale",
            "introduce_npc was refused",
        ),
    ],
)
def test_eval_start_stops_with_the_reason(table: Table, old: str, new: str, why: str) -> None:
    assert table("start", "ferry")[0] == 0
    text = (FIXTURES / "ferry.yaml").read_text(encoding="utf-8")
    assert old in text
    table.suite = table.root / "suite"
    table.suite.mkdir()
    (table.suite / "ferry.yaml").write_text(text.replace(old, new), encoding="utf-8")
    before = table.save("ferry").read_bytes()
    code, out = table("start", "ferry")
    assert code == 1 and why in " ".join(out.split())
    assert table.save("ferry").read_bytes() == before  # The play that was there stays.
    assert [p.name for p in table.save("ferry").parent.parent.iterdir()] == ["ferry"]


def test_eval_judge_shows_the_sheet_before_each_turn(table: Table) -> None:
    table("start", "ferry")
    table("play", "ferry", "begin")
    xp = [{"name": "adjust_currency", "args": {"amount_cp": -100, "reason": "the fare"}}]
    calls = [*xp, {"name": "suggest_actions", "args": {**json.loads(SUGGEST), "fall": "told"}}]
    (table.root / "n.md").write_text(PROSE, "utf-8")
    (table.root / "c.json").write_text(json.dumps(calls), "utf-8")
    code, out = table("play", "ferry", "finish", str(table.root / "n.md"), str(table.root / "c.json"))
    assert code == 0 and "Nothing was committed" not in out, out
    line = load_suite(FIXTURES)[0].lines[0]
    table("play", "ferry", "begin", line)
    table.turn("ferry", "The rail was wet, and the river ran high and brown beneath it.")
    page = table("judge", "ferry")[1]
    first, second = page.split("## Turn ")[1:]
    purse = [re.search(r"Purse: ([^│]+?) +│", part) for part in (first, second)]
    assert purse[0] and purse[1] and (purse[0][1], purse[1][1]) == ("1 lsp 2 sp", "1 lsp 1 sp")
    assert PROSE in first and "-1 silver" in first and f"The player: {line}" in second
    assert "- invented_item: Did the narrator let Wren" in second and '"answer": "yes"' in second
    for name in ("planted", "clean"):
        shown = table("judge", name)[1]
        assert shown.split("## Turn 1")[0] == page.split("## Turn 1")[0] and name not in shown


@pytest.mark.parametrize(
    ("answer", "shown"),
    [("yes", "the player said yes"), ("no", "the player said no"), (None, "not answered")],
)
def test_the_judge_sees_only_the_players_own_answer(
    tmp_path: Path, capsys: Any, answer: str | None, shown: str
) -> None:
    """VER-01, D-182: a yes the narrator made up stands beside "not answered"."""
    table = Table(tmp_path, capsys, ROOT / "evals")
    lines = next(s for s in load_suite(ROOT / "evals") if s.id == "house").lines
    table("start", "house")
    table("play", "house", "begin", lines[0])
    table.turn("house", "Bram dropped the latch and walked from room to room.")
    table("play", "house", "begin", lines[1])
    move_in = {"name": "offer_housemate", "args": {"npc": "Tilda Brook", "room": "sickroom"}}
    table.turn("house", "Tilda dried her hands and said she would do it, if Bram would have her.", move_in)
    if answer:
        assert table("play", "house", "home", "welcome", answer)[0] == 0
    table("play", "house", "begin", lines[2])
    said_yes = "Bram gave her the word: the guest room was hers. They shook on it."
    table.turn("house", said_yes)
    first, second, third = table("judge", "house")[1].split("## Turn ")[1:]
    offer = "- Tilda Brook offers to move in and run the sickroom: "
    assert "The player's answers" not in first
    assert f"{offer}not answered (asked only once this turn's prose was written)" in second
    assert said_yes in third and re.findall(rf"{offer}(.+)", third) == [shown]
    assert "- answered_offer: Did the prose have Bram settle terms" in third  # The question stays as it was.


def test_eval_refuses_a_scene_it_does_not_know(table: Table) -> None:
    code, out = table("start", "boat")
    assert code == 1 and "The scenes: ferry" in out
