"""MF17.S1 (D-252): `session tap` plays a message of the Table page, whole, in one command."""

import json
import re
import shutil
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from pantheon.narrator import lengths
from pantheon.storage.db import Database
from pantheon.ui.cli import tap
from pantheon.ui.cli.session import Session, SessionError
from tests.test_finish_d160 import SUGGESTED, finish
from tests.test_home_commands import with_a_guest
from tests.test_remake_d244 import FATED
from tests.test_session import CLIMB, Game, _affinity_fight, _story, ready_for_trial
from tests.test_table_page import TABLE_PAGE
from tests.test_week_commands import pad

SCENE = "The ferryman held out his hand for the rope and waited."
CREATE = (
    "Pantheon create: name=Wren | age=22 | people=saltborn | origin=toll_ferry_orphan | stats=a p v i r"
    " | flaw=Talks too much | debt=A coat | a boat | permadeath=on | violence=low"
)


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def feed(game: Game) -> dict[str, Any]:
    """What the steps wrote for the page."""
    screen: dict[str, Any] = json.loads(game.db.with_name("screen.json").read_text(encoding="utf-8"))
    return screen


def saved(game: Game) -> tuple[Any, Any, Any]:
    """The state, the dice and the turn in progress: what two ways to play the same turn must share."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        turn = game.db.with_name("game.turn.json")
        held = json.loads(turn.read_text(encoding="utf-8")) if turn.exists() else {}
        held.pop("timeline", None)
        return db.load_state(tid).model_dump(), db.rng_state(tid), held


# Every message the page sends, and the steps it stands for -------------------------------------------------

FORMS: dict[str, list[list[str]]] = {
    "move: 3. Climb the broken stair": [["begin", "--option", "3"]],
    "move: 1. Ask the voice what it wants; companion: strike; ally trait: off": [
        ["begin", "--ally-trait", "off", "--companion", "strike", "--option", "1"]
    ],
    "move: 1. Ask the voice what it wants; ally trait: on; talent: mask:f2 guess:f1:strike": [
        ["begin", "--talent", "mask:f2 guess:f1:strike", "--ally-trait", "on", "--option", "1"],
    ],
    "move: I wait; talent: door": [["begin", "--talent", "door", "--", "I wait"]],
    "move: weave 2": [["begin", "--", "weave 2"]],
    "move: 1. Ask the voice what it wants; companion: strike; turn: 1": [
        ["begin", "--companion", "strike", "--option", "1"]
    ],
    "move: 2. I wait; companion: cover; ally trait: on; with: point vigor, point agility, skill s_1": [
        ["choose", "--", "point", "vigor"],
        ["choose", "--", "point", "agility"],
        ["choose", "--", "skill", "s_1"],
        ["begin", "--ally-trait", "on", "--companion", "cover", "--", "2. I wait"],
    ],
    "move: I go; with: him": [["begin", "--", "I go; with: him"]],
    "with: paths hidden momentum, ready tree_road": [
        ["carry", "--", "hidden", "momentum"],
        ["ready", "--", "tree_road"],
    ],
    "move: --I run; then I hide": [["begin", "--", "--I run; then I hide"]],
    "move: I wait; companion: cover": [["begin", "--companion", "cover", "--", "I wait"]],
    "move: I wait; companion: cover; companion: strike@2": [
        ["begin", "--companion", "strike@2", "--companion", "cover", "--", "I wait"]
    ],
    "move: 1. I light the lamp 2. I read": [["begin", "--", "1. I light the lamp 2. I read"]],
    "go": [["go"]],
    "back off": [["abandon"]],
    "trial": [["trial"]],
    "trial fight": [["trial", "fight"]],
    "trial leave": [["trial", "leave"]],
    "trial yield": [["trial", "yield"]],
    "foresee f1": [["foresee", "f1"]],
    "choose: talent salt_luck; profession hunter": [
        ["choose", "--", "talent", "salt_luck"],
        ["choose", "--", "profession", "hunter"],
    ],
    'choose: talent_name "Salt; and Luck"': [["choose", "--", "talent_name", "Salt; and Luck"]],
    "choose: clash ilyr": [["choose", "--", "clash", "ilyr"]],
    "choose: vow swear": [["choose", "--", "vow", "swear"]],
    "choose: offer story:yes": [["choose", "--", "offer", "story:yes"]],
    "choose: offer story:yes; with: talent wide_awake, point vigor": [
        ["choose", "--", "talent", "wide_awake"],
        ["choose", "--", "point", "vigor"],
        ["choose", "--", "offer", "story:yes"],
    ],
    "remake: 7 of abcd1234": [["remake", "7", "abcd1234"]],
    "remake: 7 of abcd1234; talents 2": [["remake", "7", "abcd1234", "--talents", "2"]],
    "remake: 7 of abcd1234; talents 2; choose talent salt_luck; skill s_1": [
        ["remake", "7", "abcd1234", "--talents", "2"],
        ["choose", "--", "talent", "salt_luck"],
        ["choose", "--", "skill", "s_1"],
    ],
    "week: train lore; work": [["week", "--go", "--", "train lore; work"]],
    "paths: hidden momentum": [["carry", "--", "hidden", "momentum"]],
    "learn: clear_mind": [["learn", "--", "clear_mind"]],
    "ready: tree_road": [["ready", "--", "tree_road"]],
    'beast: name "Old Bracken"': [["beast", "name", "--", "Old Bracken"]],
    "beast: wait": [["beast", "--", "wait"]],
    "home: build workshop": [["home", "--", "build", "workshop"]],
    "home: welcome yes": [["home", "--", "welcome", "yes"]],
    "home: buy": [["home", "--", "buy"]],
    "home: repair": [["home", "--", "repair"]],
    "gear: unequip weapon": [["unequip", "weapon"]],
    "set violence: low": [["set", "violence", "low"]],
    "retire yes": [["retire", "yes"]],
    "retire undo": [["retire", "undo"]],
    "create: quick=vigor | name=Old Tam": [["create", "--quick=vigor", "--name=Old Tam"]],
    "create: name=-x | people_stat=vigor | debt=a | b=c | ruleset=affinity | fate=fated | rite=twin"
    " | second=spirit | affinity=random | past=old_1": [
        [
            *("create", "--name=-x", "--people-stat=vigor", "--debt=a | b=c", "--ruleset=affinity"),
            *("--fate=fated", "--rite=twin", "--second=spirit", "--affinity=random", "--past=old_1"),
        ]
    ],
}


def test_d252_every_message_becomes_steps_the_session_takes(
    game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each runs through the real parser, so a flag or a word it would refuse fails here."""
    game.started()
    ran: list[list[str]] = []
    real = tap.run_step

    def run_step(session: Session, words: list[str]) -> str:
        ran.append(words)
        return real(session, words)

    monkeypatch.setattr(tap, "run_step", run_step)
    monkeypatch.setattr(tap, "dispatch", lambda session, args: "")  # Only what is read counts here.
    for message, steps in FORMS.items():
        ran.clear()
        code, out = game("tap", f"Pantheon {message}; run: main")
        assert (code, ran) == (0, steps), f"{message}: {out}"
        assert "screen.json is ready to send to game/main." in out


def test_d252_the_page_sends_no_message_this_does_not_know() -> None:
    """A button added to the page needs its line above."""
    html = TABLE_PAGE.read_text(encoding="utf-8")
    sent = {m.group(1).strip() for m in re.finditer(r"[\"`]Pantheon ([a-z][a-z ]*:?)", html)}
    known = {re.split(r":", form)[0] for form in FORMS}
    known |= {"feedback", "story note"}  # Story notes, which are no step: tests/test_story_notes_d291.py.
    runs = {"run", "new run", "delete run", "bring back run"}
    kinds = {kind.rstrip(":") for kind in sent} - {"trial", "foresee"}
    assert {"move", "go", "create", "week", "run"} <= kinds
    assert not kinds - known - runs - {"new", "delete", "bring back"}


@pytest.mark.parametrize(
    "message", ["dance", "move:", "gear: sell rope", "retire", "choose: talent", "create: x=1", "remake: 1"]
)
def test_d252_a_message_it_does_not_know_plays_nothing_and_unlocks_the_page(game: Game, message: str) -> None:
    game.started()
    before, version = saved(game), feed(game)["version"]
    code, _ = game("tap", f"Pantheon {message}")
    assert code == 1 and saved(game) == before
    assert feed(game)["note"] == tap.LOST and feed(game)["version"] != version


def test_d252_plain_words_are_left_to_the_narrator(game: Game) -> None:
    game.started()
    before = feed(game)
    code, out = game("tap", "I climb the stair")
    assert code == tap.ANSWER and "session begin" in out and feed(game) == before


# The same turn as the steps one by one ----------------------------------------------------------------------


def both(tmp_path: Path, capsys: Any, by_steps: Any, by_tap: Any) -> Game:
    games = []
    for way, play in (("steps", by_steps), ("tap", by_tap)):
        (tmp_path / way).mkdir()
        games.append(Game(tmp_path / way, capsys))
        play(games[-1])
    assert saved(games[0]) == saved(games[1])
    return games[1]


def test_eng_03_a_whole_turn_by_taps_is_the_turn_by_steps(tmp_path: Path, capsys: Any) -> None:
    """The option, its card, the roll and the scene: the same dice and the same save."""

    def steps(game: Game) -> None:
        game.started()
        assert game("begin", "--option", "3")[0] == 0
        assert game("go")[0] == 0
        assert finish(game, f"{SCENE}\n\n<<CHECK>>", [SUGGESTED])[0] == 0

    def taps(game: Game) -> None:
        game.started()
        versions = [feed(game)["version"]]
        for message in ("move: 3. Climb the broken stair", "back off", "move: 3. Climb the broken stair"):
            code, out = game("tap", f"Pantheon {message}")
            assert code == 0 and "Page: screen.json is ready to send." in out, out
            versions.append(feed(game)["version"])
        code, out = game("tap", "Pantheon go")
        assert code == 0 and "Engine check:" in out and "ready to send" not in out, out
        code, out = finish(game, f"{SCENE}\n\n<<CHECK>>", [SUGGESTED])
        assert code == 0, out
        versions.append(feed(game)["version"])
        assert all(a != b for a, b in pairwise(versions))  # Every way back to the player unlocks the page.

    both(tmp_path, capsys, steps, taps)


def test_d252_another_move_while_a_card_waits_drops_the_card(game: Game) -> None:
    game.started()
    assert game("tap", "Pantheon move: 3. Climb the broken stair")[0] == 0
    assert feed(game)["preview"]
    code, out = game("tap", "Pantheon move: I sit down instead")
    assert code == 0 and "is dropped" in out
    assert saved(game)[2]["player_input"] == "I sit down instead"


def test_d252_a_card_still_waiting_refuses_the_rest(game: Game) -> None:
    game.started()
    assert game("tap", "Pantheon move: 3. Climb the broken stair")[0] == 0
    before = saved(game)
    assert game("tap", "Pantheon set violence: low")[0] == 1
    assert saved(game) == before and feed(game)["note"] == tap.LOST and feed(game)["preview"]


def test_d252_an_option_is_only_picked_by_its_own_label(game: Game) -> None:
    """A page left open could send the number of an older scene's choice."""
    game.started()
    assert game("tap", "Pantheon move: 2. Follow the ferryman home")[0] == 0
    assert saved(game)[2]["player_input"] == "2. Follow the ferryman home"


def test_d252_in_the_middle_of_a_turn_only_the_narrator_can_say_what_a_move_answers(game: Game) -> None:
    game.started()
    assert game("begin", "I listen at the door")[0] == 0
    assert game("note", "Do you pay the toll?")[0] == 0
    before, page = saved(game), feed(game)
    code, out = game("tap", "Pantheon move: Yes")
    assert code == tap.ANSWER and "may answer something you asked" in out
    assert saved(game) == before and feed(game) == page
    assert game("tap", "Pantheon back off")[0] == 1  # A second tap must not clear the narrator's turn.
    assert saved(game) == before and feed(game)["note"] == tap.STILL_AT_IT


def test_d252_a_roll_that_stands_is_told_before_the_next_move(game: Game) -> None:
    """A second card can wait in a turn whose first dice have rolled; dropping it leaves those."""
    game.started()
    with Database.open(game.db) as db:
        from rich.console import Console

        from pantheon.config import load_config
        from tests.conftest import WORLD

        session = Session(db, game.db, WORLD, load_config(None), Console(quiet=True))
        session.load_pending = lambda: type("Waits", (), {"waiting": True})()  # type: ignore[assignment,method-assign,return-value]
        session.pending_path.write_text("{}", encoding="utf-8")
        session.abandon = lambda: None  # type: ignore[method-assign]
        with pytest.raises(SessionError, match="Your last roll stands"):
            tap.take(session, "move: I run")


# The start --------------------------------------------------------------------------------------------------


def test_d252_the_form_and_the_last_pick_open_the_story(game: Game) -> None:
    code, out = game("tap", CREATE)
    assert code == 0 and "must choose first" in " ".join(out.split()), out
    assert feed(game)["created"] and "note" not in feed(game)
    state = game.state()[0]
    assert (state.debt, state.violence, state.permadeath) == ("A coat | a boat", "low", True)
    code, out = game("tap", "Pantheon choose: class wayfinder; profession hunter")
    assert code == 0, out
    assert game("tap", f"Pantheon choose: skill {game.state()[0].skill_offers[0][0]}")[0] == 0
    assert not game.db.with_name("game.turn.json").exists()  # A Talent is still to pick.
    code, out = game("tap", f"Pantheon choose: talent {game.state()[0].talent_offers[0]}")
    assert code == 0 and "ready to send" not in out, out
    assert saved(game)[2]["turn"] == 1  # The opening is the narrator's to tell.


def test_d252_a_quick_start_opens_at_once(game: Game) -> None:
    code, out = game("tap", "Pantheon create: quick=vigor | name=Tam Reed")
    assert code == 0, out
    assert game.state()[0].name == "Tam Reed" and saved(game)[2]["turn"] == 1


def test_d252_a_reroll_begins_nothing(game: Game) -> None:
    assert (
        game("create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", *FATED)[0]
        == 0
    )
    first = feed(game)
    code, out = game("tap", f"Pantheon remake: 3 of {first['timeline']}; talents 0")
    assert code == 0, out
    assert feed(game)["timeline"] != first["timeline"] and saved(game)[2] == {}


def test_d252_a_move_before_a_pick_that_is_due_says_so_on_the_page(game: Game) -> None:
    game.create()
    assert game("tap", "Pantheon move: I look around")[0] == 1
    assert feed(game)["note"] == tap.CHOOSE_FIRST


# Taps that lead into a turn, or need none -------------------------------------------------------------------


def test_d252_a_week_begins_the_turn_that_tells_it(tmp_path: Path, capsys: Any) -> None:
    def steps(game: Game) -> None:
        game.started()
        pad(game.db)
        out = game("week", "train lore; work", "--go")[1]
        told = re.search(r'Next: `session begin "(.*)"`', out)
        assert told and game("begin", told[1])[0] == 0

    def taps(game: Game) -> None:
        game.started()
        pad(game.db)
        code, out = game("tap", "Pantheon week: train lore; work")
        assert code == 0 and "Next:" not in out, out

    assert saved(both(tmp_path, capsys, steps, taps))[2]["player_input"].startswith("[I spend a week")


def test_d252_an_answer_to_a_housemate_begins_its_turn(game: Game) -> None:
    game.started()
    with_a_guest(game.db)
    asked = "Tam looked round the empty room and set the lamp down on the sill."
    _story(game, "I ask Tam to move in", asked, "offer_housemate", {"npc": "Tam", "room": "workshop"})
    assert game("tap", "Pantheon home: welcome yes")[0] == 0
    assert saved(game)[2]["player_input"].startswith("[Tam moves into")


def test_d252_a_trial_waits_on_its_card(game: Game) -> None:
    ready_for_trial(game)
    version = feed(game)["version"]
    code, out = game("tap", "Pantheon trial")
    assert code == 0 and "ready to send" in out and feed(game)["preview"]
    assert feed(game)["version"] != version
    assert game("tap", "Pantheon trial")[0] == 0 and feed(game)["preview"]  # Tapped again, the same card.


def test_d252_a_known_weave_rolls_from_its_row(tmp_path: Path, capsys: Any) -> None:
    cast = {"skill": "y_douse", "effects": ["tide_undertow"], "cost": 8, "risk": 5, "roll": 90, "row": "none"}
    _, db_path = _affinity_fight(tmp_path, ("weave_cast", cast))
    game = Game(tmp_path, capsys)
    game.db = db_path
    code, out = game("tap", "Pantheon move: weave 1")
    assert code == 0 and "Engine fight" in out, out


def test_d252_a_setting_takes_no_turn_and_a_refusal_keeps_its_reason(game: Game) -> None:
    game.started()
    version, turn = feed(game)["version"], game.state()[1]
    assert game("tap", "Pantheon set violence: low")[0] == 0
    assert game.state()[0].violence == "low" and game.state()[1] == turn
    assert feed(game)["version"] != version
    code, out = game("tap", "Pantheon home: buy")
    assert code == 1 and feed(game)["note"] in " ".join(out.split()) and feed(game)["note"] != tap.LOST


# Runs -------------------------------------------------------------------------------------------------------

# Stands in for scripts/saves.sh: `pull` puts the run's name in place, `broken` cannot be reached.
FAKE_SAVES = """#!/usr/bin/env bash
echo "$*" >> data/calls.txt
name="${3:-}"
if [ "$name" = broken ]; then echo "Could not reach the saves branch; try again." >&2; exit 1; fi
if [ "$1" = pull ]; then
  mv data/pantheon.db "data/$(cat data/.run 2>/dev/null || echo main).db"
  [ ! -f "data/$name.db" ] || mv "data/$name.db" data/pantheon.db
  echo "$name" > data/.run
  echo "https://example.invalid/page" > data/page.url
fi
echo '{"current": "x"}' > data/runs.json
echo "Run: $name"
"""


@pytest.fixture
def table(tmp_path: Path, capsys: Any) -> Game:
    """A game where the repo keeps it, so that `scripts/saves.sh` stands two folders up."""
    if shutil.which("bash") is None:
        pytest.skip("scripts/saves.sh needs bash")
    (tmp_path / "data").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "saves.sh").write_text(FAKE_SAVES, encoding="utf-8", newline="\n")
    game = Game(tmp_path / "data", capsys)
    game.started()
    game.db = game.db.rename(tmp_path / "data" / "pantheon.db")
    return game


def calls(table: Game) -> list[str]:
    file = table.db.with_name("calls.txt")
    return file.read_text(encoding="utf-8").splitlines() if file.exists() else []


def test_d209_a_switch_saves_loads_and_writes_the_other_runs_screen(table: Game) -> None:
    code, out = table("tap", "Pantheon new run: Fresh-1")
    assert code == 0, out
    assert calls(table) == ["push", "pull --run Fresh-1"]
    assert feed(table)["created"] is False
    sent = out.index("ready to send to game/Fresh-1."), out.index("runs.json is ready to send to game/runs")
    assert sent[0] < sent[1]  # The page unlocks when `runs` names the run, so that goes last.
    assert "https://example.invalid/page" in out
    code, out = table("tap", "Pantheon run: main")
    assert code == 0 and feed(table)["name"] == "Wren"


def test_d209_a_switch_to_the_run_already_here_only_writes_it_again(table: Game) -> None:
    assert table("tap", "Pantheon run: Fresh-1")[0] == 0
    before = calls(table)
    assert table("tap", "Pantheon run: fresh-1")[0] == 0 and calls(table) == before


def test_d209_a_failed_switch_stays_and_says_so(table: Game) -> None:
    version = feed(table)["version"]
    code, out = table("tap", "Pantheon run: broken")
    assert code == 1 and "ready to send to game/main." in out and "game/runs" not in out
    assert "Could not reach the saves branch" in feed(table)["note"] and feed(table)["name"] == "Wren"
    assert feed(table)["version"] != version


@pytest.mark.parametrize("message", ["run: other", "new run: other", "delete run: other"])
def test_d209_no_run_moves_while_a_turn_is_open(table: Game, message: str) -> None:
    assert table("begin", "I listen at the door")[0] == 0
    assert table("tap", f"Pantheon {message}")[0] == 1
    assert calls(table) == [] and feed(table)["note"] == "Finish this turn first."


def test_d192_a_run_is_put_away_and_brought_back(table: Game) -> None:
    for message, step in (("delete run", "delete"), ("bring back run", "restore")):
        code, out = table("tap", f"Pantheon {message}: Ashes")
        assert code == 0 and calls(table)[-1] == f"{step} --run Ashes"
        assert "runs.json is ready to send to game/runs." in out and "screen.json" not in out


def test_d209_a_move_for_another_run_plays_nothing(table: Game) -> None:
    before = saved_at(table)
    code, out = table("tap", "Pantheon move: 1. Ask the voice what it wants; run: Ashes")
    assert code == 1 and "ready to send to game/main." in out
    assert saved_at(table) == before
    assert feed(table)["note"] == (
        "Your last move was for Ashes and was not played. Open Ashes and send it again."
    )


def saved_at(table: Game) -> Any:
    with Database.open(table.db) as db:
        tid = db.latest_timeline() or ""
        return db.load_state(tid).model_dump(), db.last_turn(tid)


def test_d209_a_save_outside_the_repo_has_no_runs(game: Game) -> None:
    game.started()
    assert game("tap", "Pantheon run: other")[0] == 1 and feed(game)["note"] == tap.LOST


# The scene's length ----------------------------------------------------------------------------------------


def test_d252_finish_says_how_long_the_scene_is(game: Game) -> None:
    game.started()
    assert game("begin", "I climb the broken stair")[0] == 0
    assert game("tool", "request_check", CLIMB)[0] == 0
    assert game("go")[0] == 0
    code, out = finish(game, f"{SCENE}\n\n<<CHECK>>", [SUGGESTED])
    assert code == 0  # A length never costs the player a second try.
    assert f"Scene length: {len(SCENE.split())} words, short (180 to 400 words asked)." in out


def test_d252_the_length_is_measured_against_what_was_asked() -> None:
    for words, said in ((179, "short"), (180, "right"), (270, "right"), (271, "long")):
        assert f"{said} (180 to 270 words asked)" in lengths.line(words, lengths.SHORT)
