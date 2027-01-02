"""`pantheon session`: Claude Code as narrator, one step per command (D-041)."""

import hashlib
import json
import os
import pickle
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import talent_draw, talents
from pantheon.engine.checks import face, signed
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database, EventRecord
from pantheon.ui.cli import phone
from pantheon.ui.cli.app import main, rules_for
from tests.conftest import STARTS_PLAYED, WORLD, had_a_start, reusable
from tests.trial_scene import open_session, tell

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

SUGGEST = json.dumps(
    {
        "actions": [
            {"label": "Ask the voice what it wants"},
            {"label": "Bargain for time", "cost": "it may remember"},
            {
                "label": "Climb the broken stair",
                "check": {"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"},
            },
        ]
    }
)
CLIMB = json.dumps({"stat": "agility", "difficulty": "hard", "challenge_tier": 0, "stakes": "a fall"})


# A fixed seed: `--seed 0` means "draw a random one", which made these tests roll new dice every run.
SEED = 42


_KEPT: dict[Any, dict[str, bytes]] = {}  # The files each start leaves.


def played_once(folder: Path, key: Any, play: Callable[[], None]) -> None:
    """Play a start, or put back the files the same one left in an earlier test (D-241). Over 200 tests
    begin with one, and every step is some 20 ms. The processes of one run share them."""
    patched = reusable()
    if any(folder.iterdir()) or patched is None:
        play()
    elif (found := _start_left(key, patched)) is not None:
        for file, content in found.items():
            (folder / file).write_bytes(content)
    else:
        play()
        _keep_start(key, patched, {p.name: p.read_bytes() for p in folder.iterdir()})
    had_a_start()


def _shared_file(key: Any, patched: frozenset[str]) -> Path | None:
    name = hashlib.sha256(repr((key, sorted(patched))).encode()).hexdigest()
    return STARTS_PLAYED[0] / name if STARTS_PLAYED else None


def _start_left(key: Any, patched: frozenset[str]) -> dict[str, bytes] | None:
    """The files of this start, from this process or from another one of the run."""
    shared = _shared_file(key, patched)
    if (key, patched) not in _KEPT and shared is not None and shared.exists():
        _KEPT[key, patched] = pickle.loads(shared.read_bytes())
    return _KEPT.get((key, patched))


def _keep_start(key: Any, patched: frozenset[str], files: dict[str, bytes]) -> None:
    _KEPT[key, patched] = files
    if (shared := _shared_file(key, patched)) is not None:
        half = shared.with_suffix(f".{os.getpid()}")  # Whole or not there: others may look at any moment.
        half.write_bytes(pickle.dumps(files))
        half.replace(shared)


class Game:
    def __init__(self, tmp_path: Path, capsys: Any) -> None:
        self.db = tmp_path / "game.db"
        self.config = tmp_path / "none.toml"
        self.prose = tmp_path / "narration.md"
        self.capsys = capsys

    def __call__(self, *args: str) -> tuple[int, str]:
        self.capsys.readouterr()
        code = main(["session", "--db", str(self.db), "--config", str(self.config), *args])
        return code, self.capsys.readouterr().out

    def narrate(self, text: str) -> tuple[int, str]:
        self.prose.write_text(text, encoding="utf-8")
        return self("narrate", str(self.prose))

    def state(self) -> Any:
        with Database.open(self.db) as db:
            tid = db.latest_timeline()
            assert tid is not None
            return db.load_state(tid), db.last_turn(tid)

    def create(self, seed: int = SEED) -> None:
        code, out = self(
            "create",
            "--name",
            "Wren",
            "--people",
            "saltborn",
            "--origin",
            "toll_ferry_orphan",
            "--seed",
            str(seed),
        )
        assert code == 0, out
        assert "Next: `session begin`" in out

    def choose_start(self) -> None:
        """The class and profession a new character picks before the opening (D-059: no Oath first)."""
        assert self("choose", "class", "wayfinder")[0] == 0
        self.pick_class_skill()
        assert self("choose", "profession", "hunter")[0] == 0
        self.settle_talent()

    def pick_class_skill(self) -> None:
        """The Wayfinder's Level 1 skill pick (D-090 gave it skills), and a Human's extra one (D-309): the
        first of each."""
        while offers := self.state()[0].skill_offers:
            assert self("choose", "skill", offers[0][0])[0] == 0

    def settle_talent(self) -> None:
        """The next turn offers a Talent (magic S2): begin is refused until one is picked and named."""
        code, out = self("begin")
        assert code == 1 and "talent:" in out, out
        state, _ = self.state()
        assert self("choose", "talent", state.talent_offers[0])[0] == 0
        assert self("choose", "talent_name", "Salt Luck")[0] == 0

    def _start(self, name: str, seed: int, play: Callable[[], None]) -> None:
        played_once(self.db.parent, (name, seed), play)

    def opening(self, *, create: bool = True, seed: int = SEED, old: bool = False) -> None:
        if create:
            self.create(seed)
            if not old:
                self.choose_start()
        assert self("begin")[0] == 0
        assert self.narrate("The Stair gave way. The dark took her.")[0] == 0
        told = json.dumps({**json.loads(SUGGEST), "fall": "told"})  # The morning is over at once.
        assert self("tool", "suggest_actions", told)[0] == 0
        assert self("commit")[0] == 0

    def started(self, seed: int = SEED) -> None:
        """The opening, then the class and profession it leads to (D-059: no Oath is offered)."""
        self._start("started", seed, lambda: self.opening(seed=seed))

    def sworn(self, seed: int = SEED) -> None:
        """An old save (before D-059; needs `old_save`): the Dual Offer, then class and profession."""
        self.opening(seed=seed, old=True)
        state, _ = self.state()
        code, out = self("choose", "offer", state.opening_gods[0])
        assert code == 0, out
        assert "Next: `session begin" in out
        assert self("choose", "class", "wayfinder")[0] == 0
        self.pick_class_skill()
        assert self("choose", "profession", "hunter")[0] == 0
        self.settle_talent()

    def aftermath(self) -> None:
        """A talking turn after the opening, whose options can carry checks."""
        self._start("aftermath", SEED, self._aftermath)

    def _aftermath(self) -> None:
        self.started()
        assert self("begin", "[Narrate the aftermath.]")[0] == 0
        assert (
            self.narrate("The Ledger opened in Wren's head. The stair was there to climb <<ODDS 3>>.")[0] == 0
        )
        assert self("tool", "suggest_actions", SUGGEST)[0] == 0
        assert self("commit")[0] == 0


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_session_plays_the_opening_and_saves_only_on_commit(game: Game) -> None:
    game.create()
    game.choose_start()
    code, out = game("begin")
    assert code == 0
    assert "Open with The Awakening" in out and "write the prose" in out.lower()
    assert game.state()[1] == 0  # Nothing is saved before commit (OPS-03).
    assert game.narrate("The Stair fell, and the dark took her.")[0] == 0
    code, out = game("commit")
    assert code == 1 and "suggest_actions" in out  # The player always gets options (NAR-03).
    code, out = game("tool", "suggest_actions", SUGGEST)
    assert "Options recorded" in out
    code, out = game("commit")
    assert code == 0
    assert "Swear the" not in out and "session choose offer" not in out
    state, turn = game.state()
    assert turn == 1 and len(state.suggested) == 3 and state.level == 1 and state.oaths == []


def test_session_old_save_plays_the_opening_and_offers_the_dual_offer(old_save: None, game: Game) -> None:
    """Old save (before D-059): the commit prints the Dual Offer menu."""
    game.create()
    assert game("begin")[0] == 0
    assert game.narrate("The Stair fell. Two voices spoke out of the dark at once.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0
    assert "Swear the" in out and "session choose offer" in out and "Refuse both gods" in out


def test_session_old_save_oath_then_class_and_profession(old_save: None, game: Game) -> None:
    """Old save (before D-059): swearing opens the Ledger at Level 1."""
    game.sworn()
    state, _ = game.state()
    assert state.level == 1 and len(state.oaths) == 1 and state.class_id == "wayfinder"


def test_session_prose_with_an_invented_number_is_not_accepted_NAR_04(game: Game) -> None:
    game.create()
    game.choose_start()
    game("begin")
    code, out = game.narrate("The Stair gave way with a sound like 99 bells.")
    assert "Not accepted: the number 99 did not come from the engine" in out
    code, out = game("tool", "suggest_actions", SUGGEST)
    assert code == 1 and "not available now" in out  # Prose comes first (D-031).


def test_session_check_rolls_before_prose_and_replays_the_same_dice_ENG_04(game: Game) -> None:
    game.started()
    code, out = game("begin", "I climb the slick wall")
    assert "request_check" in out
    code, out = game("tool", "request_check", CLIMB)
    assert code == 0 and "Preview: " in out  # A typed Hard action shows its card first (D-050).
    code, out = game("go")
    assert code == 0
    first_roll = json.loads(out.split("Engine check: ")[1].split("\n")[0])
    assert "Narrate exactly that result" in out
    code, out = game.narrate("Wren climbed.")
    assert "<<CHECK>>" in out  # The dice are printed where the result lands (D-036).
    code, out = game.narrate("Wren set her fingers to the stone.\n\n<<CHECK>>\n\nShe kept going.")
    assert "Prose accepted" in out
    game("tool", "grant_xp", json.dumps({"kind": "minor", "reason": "the climb"}))
    game("tool", "suggest_actions", SUGGEST)
    code, out = game("commit")
    assert code == 0
    outcome = first_roll["outcome"].replace("_", " ") + (
        " + complication" if first_roll["complication"] else ""
    )
    assert f"{outcome}***" in out
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        checks = [e for e in db.events(tid) if e["type"] == "check_resolved"]
    assert len(checks) == 1 and checks[0]["payload"]["outcome"] == first_roll["outcome"]


def test_session_option_rolls_the_check_the_player_saw_D_036(game: Game) -> None:
    game.aftermath()
    code, out = game("begin", "--option", "3")
    assert code == 0
    assert "Engine check" in out and "Climb the broken stair" in out
    code, out = game("tool", "request_check", CLIMB)
    assert code == 1  # The chosen option already rolled; the referee step is over.
    assert game("begin", "again")[0] == 1  # One turn at a time.
    assert "The roll stands" in game("abandon")[1]  # D-159: the player saw it.


def test_session_an_option_that_is_not_there_is_refused(game: Game) -> None:
    game.aftermath()
    assert game("begin", "--option", "9")[0] == 1


def test_session_tool_rejections_change_nothing_NAR_06(game: Game) -> None:
    game.create()
    game.choose_start()
    game("begin")
    game.narrate("The Stair gave way, and the dark answered with two voices.")
    code, out = game("tool", "suggest_actions", "{not json")
    assert code == 1 and "not JSON" in out
    code, out = game("tool", "suggest_actions", json.dumps({"actions": []}))
    assert "Rejected" in out
    code, out = game.narrate("Again.")
    assert code == 0 and "Prose replaced" in out  # Prose may be rewritten until commit (D-050).
    assert game.state()[1] == 0  # Nothing was saved (NAR-06).
    assert game.state()[0].suggested == []


def test_session_waits_for_the_players_own_choices(game: Game) -> None:
    game.create()
    code, out = game("begin")
    assert code == 1 and "must choose first" in out
    assert "class:" in out and "profession:" in out
    assert game("choose", "class", "nonsense")[0] == 1
    assert game("choose", "colour", "red")[0] == 1


def test_session_status_sheet_hooks_inspect_prompt_tools_and_setup(game: Game) -> None:
    assert "No character yet" in game("status")[1]
    assert "origin toll_ferry_orphan" in game("setup")[1]
    game.create()
    due = game("status")[1]
    assert "must choose first" in due and "class:" in due  # D-059: the class comes before the opening.
    game.choose_start()
    assert "opening has not been played" in game("status")[1]
    game("begin")
    code, out = game("status")
    assert "Turn 1 is in progress" in out
    game("abandon")
    game.opening(create=False)
    assert "Swear the" not in game("status")[1]
    assert "Wren" in game("sheet")[1]
    assert "Debt" in game("hooks")[1]
    assert "Climb the broken stair" in game("inspect", "3")[1]
    code, out = game("prompt")
    assert code == 0 and "narrator" in out.lower()
    code, out = game("tools")
    assert '"request_check"' in out
    assert game("trial")[0] == 1  # No Trial is due.
    code, out = game("create", "--name", "Ash", "--people", "saltborn", "--origin", "toll_ferry_orphan")
    assert code == 1 and "--fresh" in out


def test_session_create_validates_its_arguments(game: Game) -> None:
    args = ["create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan"]
    assert game(*args, "--stats", "a a a a a")[0] == 1
    code, _out = game("create", "--name", "Wren", "--people", "humans", "--origin", "nowhere")
    assert code == 1


def test_session_turn_is_dropped_when_the_save_moves_on(game: Game) -> None:
    game.create()
    game.choose_start()
    game("begin")
    pending = game.db.with_name("game.turn.json")
    data = json.loads(pending.read_text(encoding="utf-8"))
    pending.write_text(json.dumps({**data, "turn": 5}), encoding="utf-8")
    code, out = game("commit")
    assert code == 1 and "abandon" in out


def test_session_export_and_import_keep_the_old_save_GAME_05(game: Game, tmp_path: Path) -> None:
    game.opening()
    dump = tmp_path / "save.sql"
    assert game("export", str(dump))[0] == 0
    before = game.state()
    code, out = game("import", str(dump))
    assert code == 0 and ".bak" in out
    assert game.state()[1] == before[1]
    assert list(tmp_path.glob("game.db.*.bak"))


def test_session_start_and_stop_switch_the_play_guard(game: Game) -> None:
    marker = game.db.parent / ".playing"
    assert game("start")[0] == 0
    assert marker.exists()
    assert game("stop")[0] == 0
    assert not marker.exists()


def test_session_screen_is_plain_data_for_the_game_page(game: Game, tmp_path: Path) -> None:
    game.opening()
    out = tmp_path / "screen.json"
    assert game("screen", str(out))[0] == 0
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert screen["turn"] == 1 and screen["name"] == "Wren"
    assert screen["prose"] and not screen["in_progress"]
    assert screen["options"] == []  # No option list outside a fight (D-050); the scene names the approaches.
    assert screen["offers"] == []  # No Dual Offer for a new character (D-059).
    assert screen["preview"] is None
    assert all("[" not in line for line in screen["ledger"])  # No terminal markup reaches the page.


def test_session_old_save_screen_numbers_the_dual_offer_from_one(
    old_save: None, game: Game, tmp_path: Path
) -> None:
    """Old save (before D-059)."""
    game.opening(old=True)
    out = tmp_path / "screen.json"
    assert game("screen", str(out))[0] == 0
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert [o["n"] for o in screen["offers"]] == [1, 2, 3]  # Numbered from 1 with no list (D-053).


def test_session_screen_offers_creation_and_then_a_full_sheet(game: Game, tmp_path: Path) -> None:
    out = tmp_path / "screen.json"
    game("screen", str(out))
    setup = json.loads(out.read_text(encoding="utf-8"))
    assert setup["created"] is False
    assert {p["id"] for p in setup["setup"]["peoples"]} >= {"saltborn", "humans"}
    assert setup["setup"]["stat_array"] and setup["setup"]["origins"]
    assert setup["setup"]["settings"] == {"permadeath": False, "violence": "moderate"}  # The config's values.
    game.started()
    game("screen", str(out))
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert screen["created"] is True and screen["origin_name"] == "Toll-ferry orphan"
    assert screen["oath_list"] == [] and screen["skill_list"][0]["name"] == "Streetwise"
    assert screen["class_stats"]


def test_session_old_save_screen_lists_the_sworn_oath(old_save: None, game: Game, tmp_path: Path) -> None:
    """Old save (before D-059)."""
    game.sworn()
    out = tmp_path / "screen.json"
    game("screen", str(out))
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert screen["oath_list"][0]["burden"]


def test_session_old_save_screen_ledger_names_the_oath(old_save: None, game: Game, tmp_path: Path) -> None:
    """Old save (before D-059)."""
    game.opening(old=True)
    state, _ = game.state()
    game("choose", "offer", state.opening_gods[0])
    out = tmp_path / "screen.json"
    game("screen", str(out))
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert any("Oath sworn" in line for line in screen["ledger"])


def test_session_screen_uses_names_a_player_reads(game: Game, tmp_path: Path) -> None:
    game.create()
    out = tmp_path / "screen.json"
    game("screen", str(out))
    screen = json.loads(out.read_text(encoding="utf-8"))
    kinds = [g["kind"] for g in screen["choice_groups"]]
    assert kinds == ["talent", "class", "profession"]  # All asked at once; the Talent first (D-080, D-082).
    classes = screen["choice_groups"][1]
    assert classes["options"][0]["name"][0].isupper()
    assert all(
        o["about"]["lead"] and o["about"]["facts"] for o in classes["options"]
    )  # Each on its card (D-211).
    assert not any("_" in line for line in screen["ledger"])


FIGHT_SUGGEST = json.dumps(
    {
        "actions": [
            {"label": "Drive the hound back", "fight": {"move": "attack", "stat": "vigor", "target": "f1"}},
            {
                "label": "Brace behind the rail",
                "cost": "it may circle",
                "fight": {"move": "guard", "stat": "resolve"},
            },
            {"label": "Shout for the ferryman"},
        ]
    }
)


# With 1 HP left the menu has a way out (D-323).
WAY_OUT = FIGHT_SUGGEST.replace(
    '{"label": "Shout for the ferryman"}',
    '{"label": "Run for the ferry", "fight": {"move": "flee", "stat": "agility"}}',
)


def _start_a_fight(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    assert game("begin", "I step out to meet whatever is growling")[0] == 0
    assert game.narrate("An ash hound came up the bank, low and quiet.")[0] == 0
    foes = tmp_path / "tool.json"
    foes.write_text(
        json.dumps(
            {
                "foes": [{"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}],
                "reason": "it lunges",
            }
        ),
        encoding="utf-8",
    )
    code, out = game("tool", "start_fight", "--file", str(foes))
    assert code == 0 and "Rejected" not in out, out
    code, out = game("tool", "suggest_actions", FIGHT_SUGGEST)
    assert code == 0 and "Rejected" not in out, out
    code, out = game("commit")
    assert code == 0 and "Exchange 1" in out and "Ash Hound" in out, out


def test_session_fight_option_rolls_the_exchange_before_prose_D_039(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    code, out = game("begin", "--option", "1")
    assert code == 0, out
    assert "Engine check:" in out and "Engine fight:" in out
    replayed = game("status")[1]
    assert out.split("Engine fight:")[1].split("\n")[0] in replayed  # The same dice on every step.
    offered = [json.loads(line)["name"] for line in game("tools")[1].splitlines()]
    assert "suggest_actions" in offered and not {"request_check", "fight_move"} & set(offered)
    assert game.narrate("Wren swung.\n<<CHECK>>\nThe hound reeled.")[0] == 0
    state, _ = game.state()
    over = "The fight is over." in replayed  # The pending turn's exchange, as the engine summed it up.
    code, out = game("tool", "suggest_actions", SUGGEST if over else FIGHT_SUGGEST)
    assert code == 0 and "Rejected" not in out, out
    assert game("commit")[0] == 0
    state, _ = game.state()
    assert state.checks_made >= 1 and (state.fight is None) == over


def test_session_in_a_fight_the_referee_offers_fight_move_not_request_check(
    game: Game, tmp_path: Path
) -> None:
    _start_a_fight(game, tmp_path)
    code, out = game("begin", "I kick sand in its eyes")
    assert code == 0 and "fight_move" in out, out
    code, out = game("tool", "request_check", CLIMB)
    assert code == 1 and "not available" in out
    move = tmp_path / "move.json"
    move.write_text(json.dumps({"move": "guard", "stat": "agility"}), encoding="utf-8")
    code, out = game("tool", "fight_move", "--file", str(move))
    assert code == 0 and "summary" in out, out


def test_session_downed_turn_runs_the_foes_exchange_on_its_own_D_039(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        state = db.load_state(tid)
        db.commit_events(
            tid,
            db.last_turn(tid) + 1,
            [
                (
                    "effect_applied",
                    {"kind": "damage", "amount": state.hp, "source": "exchange", "reason": "x"},
                ),
                ("downed", {"reason": "x"}),
            ],
            db.rng_state(tid),
        )
    code, out = game("begin", "I try to crawl away")
    assert code == 0, out
    assert "Last Breath 1" in out and "Downed" in out
    assert "fight_move" not in out.split("Step:")[1]


def test_session_screen_shows_the_fight_and_its_intents(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    data = json.loads(page.read_text(encoding="utf-8"))
    assert data["fight"]["exchange"] == 1
    assert data["fight"]["foes"][0]["name"] == "Ash Hound" and data["fight"]["foes"][0]["intent"]
    assert {"mana", "stamina", "trait", "attunement"} <= set(data)


def test_session_gear_commands_and_the_gear_on_screen_D_045(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        kit = db.load_state(tid).inventory  # Set the Origin kit aside, so the dagger below is the only gear.
        bare = [("item_changed", {"item": i, "quantity": -n, "reason": "test"}) for i, n in kit.items()]
        db.commit_events(
            tid,
            db.last_turn(tid) + 1,
            [*bare, ("item_changed", {"item": "dagger", "quantity": 1, "reason": "found"})],
            db.rng_state(tid),
        )
    code, out = game("equip", "dagger")
    assert code == 0 and "Equipped: dagger" in out, out
    code, out = game("use", "dagger")
    assert code == 1 and "not something to use up" in out
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    gear = json.loads(page.read_text(encoding="utf-8"))["gear"]
    about = gear[0].pop("about")
    assert gear == [
        {
            "id": "dagger",
            "name": "Dagger",
            "kind": "weapon",
            "count": 1,
            "in_use": True,
            "bound": False,
        }
    ]
    assert "gets +1 to hit" in about["does"][0] and about["facts"] == [["Worth", "3 [[copper|silver]]"]]
    assert "Dagger (in use)" in game("sheet")[1]
    assert game("unequip", "weapon")[0] == 0


def test_session_screen_codex_lists_knowledge_and_foes_met(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    codex = json.loads(page.read_text(encoding="utf-8"))["codex"]
    assert len(codex["classes"]) == 25 and sum(c["current"] for c in codex["classes"]) == 1
    assert {p["name"] for p in codex["peoples"]} >= {"Humans", "Saltborn"}
    assert len(codex["gods"]) == 7 and not any(g["sworn"] for g in codex["gods"])
    assert all(g["oaths"] for g in codex["gods"])
    # Only the Sworn gifts show before an Oath reaches the later levels (owner, Oath S2 form).
    given = [line for g in codex["gods"] for o in g["oaths"] for line in o["about"]["does"]]
    assert len(given) >= 7 and not any("A new class" in line or "New skills" in line for line in given)
    assert all(g["line"] for g in codex["gods"])  # The public Codex lines (D-064).
    assert codex["bestiary"] == [{"name": "Ash Hound", "tier": 0, "threat": "standard", "met": 1, "down": 0}]


TRIAL_SEED = 1  # A seed whose Trial roll ascends, so the free-point path runs.


def ready_for_trial(game: Game, seed: int = TRIAL_SEED) -> None:
    """Level 10 with full XP, committed to the save as the engine would (as in test_play), and the picks
    missed on the way made."""
    game.started(seed)
    events: list[EventRecord] = [
        ("level_up", {"level": 10, "xp_spent": 0, "gains": {}, "free_points": 0}),
        ("xp_gained", {"amount": xp_to_next(10), "kind": "milestone", "reason": "a long road"}),
    ]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    while (code_out := game("begin", "[Nothing yet.]"))[0]:  # Refused while a pick is open.
        kind, options = code_out[1].split("): ", 1)[1].split(": ", 1)
        assert game("choose", kind, re.split(r"[ ,;\n]", options)[0])[0] == 0, code_out[1]
    assert game("abandon")[0] == 0


def test_d223_a_trial_is_a_turn_and_then_the_point_is_placed(game: Game) -> None:
    """Was D-031: the roll was saved before any prose, so its result was read before its scene."""
    ready_for_trial(game)
    turn_before = game.state()[1]
    code, out = game("trial")
    assert code == 0 and "Preview: Ascension Trial." in out, out
    assert game("abandon")[0] == 0
    open_session(game, "vigor", "resolve")
    assert game("begin", "--option", "1")[0] == 0
    assert game.state()[0].checks_made == 0  # Not saved, so nothing can show it before the scene.
    tell(game, "agility", "resolve", rolled=True)
    assert game("begin", "--option", "1")[0] == 0
    assert game.narrate("The bell rang.\n\n<<CHECK>>\n\nWren stood.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and "Ascension Trial: Ascend" in out, out
    state, turn = game.state()
    assert state.checks_made == 2 and turn == turn_before + 3  # The opening and two steps.
    assert state.level == 11 and state.free_points > 0
    assert "Can wait: point (" in game("status")[1]  # The free point waits for the player (D-223).
    stat = "resolve"
    before = state.stats[stat]
    code, out = game("choose", "point", stat)
    assert code == 0, out
    assert game.state()[0].stats[stat] == before + 1
    assert game("choose", "point", "luck")[0] == 1


def test_d223_a_free_point_waits_while_the_player_moves(game: Game, tmp_path: Path) -> None:
    game.started()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        level: EventRecord = ("level_up", {"level": 2, "xp_spent": 0, "gains": {}, "free_points": 2})
        db.commit_events(tid, db.last_turn(tid) + 1, [level], db.rng_state(tid))
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    screen = json.loads(page.read_text(encoding="utf-8"))
    point = next(g for g in screen["choice_groups"] if g["kind"] == "point")
    assert point["waits"] is True and screen["choices_due"] == []
    code, out = game("choose", "point", "vigor")  # One placed, and the other still waits.
    assert code == 0 and "Can wait: point (1 free)" in out and "Still to choose" not in out
    code, out = game("begin", "I look around the yard.")
    assert code == 0, out
    assert game("choose", "point", "vigor")[0] == 1  # Not in the middle of a turn.
    assert game.state()[0].free_points == 1


def test_d031_session_trial_is_refused_when_none_is_due(game: Game) -> None:
    game.started()
    code, out = game("trial")
    assert code == 1 and "no Ascension Trial is due" in out
    assert game.state()[0].checks_made == 0


def _create_args(**overrides: str) -> list[str]:
    args = {"name": "Wren", "people": "saltborn", "origin": "toll_ferry_orphan", **overrides}
    return ["create", *(x for k, v in args.items() for x in (f"--{k}", v))]


def _prep_nothing(game: Game) -> None:
    pass


def _prep_bad_create(game: Game) -> None:
    assert game(*_create_args(age="15"))[0] == 1


def _prep_begun(game: Game) -> None:
    game.create()
    game.choose_start()
    assert game("begin")[0] == 0


def _prep_played_opening(game: Game) -> None:
    game.opening()


@pytest.mark.parametrize(
    ("prep", "step", "message"),
    [
        (_prep_nothing, ["commit"], "No turn is in progress"),
        (_prep_nothing, ["begin"], "There is no game yet"),
        (_prep_bad_create, ["begin"], "Run `session create` first"),
        (_prep_begun, ["commit"], "Write and `narrate` the prose before committing"),
        (_prep_played_opening, ["begin"], "Say what the player does"),
    ],
)
def test_session_step_errors_guide_the_narrator(game: Game, prep: Any, step: list[str], message: str) -> None:
    prep(game)
    code, out = game(*step)
    assert code == 1
    assert message in " ".join(out.split())


def test_session_an_invalid_create_says_why_and_saves_no_character(game: Game) -> None:
    code, out = game(*_create_args(age="15"))
    assert code == 1 and "Character not created" in " ".join(out.split())
    assert "No character yet" in game("status")[1]


def test_wld02_playing_never_writes_to_world(game: Game) -> None:
    world = Path(__file__).resolve().parents[1] / "world"
    public = [p for p in world.rglob("*") if p.is_file() and not {"secret", "sealed"} & set(p.parts)]

    def fingerprint() -> dict[str, tuple[int, bytes]]:
        return {str(p): (p.stat().st_mtime_ns, p.read_bytes()) for p in public}

    before = fingerprint()
    game.started()
    state, _ = game.state()
    assert state.class_id  # A real turn ran and its choices were saved.
    assert fingerprint() == before


# D-050: odds without an option menu. A typed action that rolls is previewed first; the scene's closing
# thought carries the odds of the approaches the narrator marks; nothing rolls at odds the player did not see.


def test_d050_a_typed_risky_action_shows_its_odds_before_it_rolls(game: Game) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    code, out = game("tool", "request_check", CLIMB)
    assert code == 0 and "Preview" in out and "hard" not in out.split("Preview")[1].lower()
    found = re.search(r"Agility (\S\d+)\n", out.split("Preview")[1])  # Their modifier (D-259).
    assert found is not None
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert not [e for e in db.events(tid) if e["type"] == "check_resolved"]  # Nothing rolled yet.
    code, out = game("go")
    assert code == 0
    engine = json.loads(out.split("Engine check: ")[1].split("\n")[0])
    assert signed(engine["modifier"]) == found[1]  # The roll uses the modifier on the card (D-036).
    assert face(engine["roll"]) + engine["modifier"] - engine["needed"] == (
        (engine["chance"] - engine["roll"]) // 5
    )


def test_d050_backing_off_rolls_nothing_and_rewording_keeps_the_odds(game: Game) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    _, first = game("tool", "request_check", CLIMB)
    assert game("abandon")[0] == 0
    game("begin", "I scale the wall, carefully this time")
    easier = json.dumps({"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "a fall"})
    _, second = game("tool", "request_check", easier)
    shown = first.split("Preview: ")[1].split("\n")  # Same stat this turn: the first preview's terms hold.
    again = second.split("Preview: ")[1].split("\n")
    assert again[0] == f"{shown[0]} Rewording it doesn't make it easier." and again[1:3] == shown[1:3]
    talk = json.dumps(
        {"stat": "presence", "difficulty": "routine", "challenge_tier": 0, "stakes": "a refusal"}
    )
    assert game("abandon")[0] == 0
    game("begin", "I talk the guard into lending me a rope")
    _, third = game("tool", "request_check", talk)
    assert "Preview" not in third and "Engine check" in third  # A different approach gets its own odds,
    # and a Routine one rolls at once (D-051).


def test_d050_the_closing_thought_carries_the_odds_and_there_is_no_menu(game: Game) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("Wren could climb the broken stair <<ODDS 3>> or ask the voice what it wanted <<ODDS 1>>.")
    game("tool", "suggest_actions", SUGGEST)
    code, out = game("commit")
    assert code == 0
    assert "<<ODDS" not in out
    assert "climb the broken stair (Agility " in out and "% )" not in out
    assert "ask the voice what it wanted (no roll)" in out
    assert "  1. " not in out and "Climb the broken stair" not in out.split("ask the voice")[1]  # No menu.
    code, out = game("begin", "--option", "3")
    assert "Engine check" in out  # Its odds were in the scene, so it rolls at once.


def test_d050_an_approach_whose_odds_were_not_shown_is_previewed_first(game: Game) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("The Ledger opened in Wren's head like a door left ajar.")  # It marks no approach.
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    code, out = game("begin", "--option", "3")
    assert code == 0
    assert "Engine check" not in out and "Preview" in out and "Agility +" in out


def test_nar08_a_routine_typed_check_rolls_at_once_with_its_odds(game: Game) -> None:
    game.started()
    game("begin", "I step over the low fence")
    easy = json.dumps({"stat": "agility", "difficulty": "routine", "challenge_tier": 0, "stakes": "a trip"})
    code, out = game("tool", "request_check", easy)
    assert code == 0
    assert "Preview" not in out  # Only Hard checks or harder wait for the player (D-051).
    engine = json.loads(out.split("Engine check: ")[1].split("\n")[0])
    assert engine["chance"] > 0 and "roll" in engine  # The notice still shows the chance and the roll.
    code, out = game("go")
    assert code == 1 and "No preview is waiting" in out


def test_nar08_a_routine_approach_whose_odds_were_not_shown_rolls_at_once(game: Game) -> None:
    routine = json.loads(SUGGEST)
    routine["actions"][2]["check"]["difficulty"] = "routine"
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("The Ledger opened in Wren's head like a door left ajar.")  # It marks no approach.
    game("tool", "suggest_actions", json.dumps(routine))
    assert game("commit")[0] == 0
    code, out = game("begin", "--option", "3")
    assert code == 0
    assert "Preview" not in out and "Engine check" in out


def test_d050_a_marker_for_a_missing_approach_is_refused_at_commit(game: Game) -> None:
    game.started()
    game("begin", "[Narrate the aftermath.]")
    game.narrate("Wren could climb <<ODDS 9>>.")
    game("tool", "suggest_actions", SUGGEST)
    code, out = game("commit")
    assert code == 1 and "<<ODDS 9>>" in out
    game.narrate("Wren could climb the broken stair <<ODDS 3>>.")  # Prose can be replaced before commit.
    assert game("commit")[0] == 0


def test_d050_the_game_page_gets_the_preview(game: Game, tmp_path: Path) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    out = tmp_path / "screen.json"
    game("screen", str(out))
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert screen["preview"]["text"].startswith("The scene hasn't shown you how this would go.")
    assert screen["preview"]["sum"].startswith("Agility +") and "hard" not in screen["preview"]["text"]
    assert screen["preview"]["stakes"] == "a fall"
    assert screen["options"] == []  # Outside a fight, no option list (D-050).


def _rolled_turn(game: Game) -> None:
    """A turn whose Hard climb has rolled, ready for prose."""
    game.started()
    assert game("begin", "I climb the slick wall")[0] == 0
    assert game("tool", "request_check", CLIMB)[0] == 0
    assert game("go")[0] == 0


def _events(game: Game, kind: str) -> list[dict[str, Any]]:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [e["payload"] for e in db.events(tid) if e["type"] == kind]


def test_nar06_session_drops_a_tool_after_its_two_retries(game: Game) -> None:
    _rolled_turn(game)
    assert "Prose accepted" in game.narrate("Wren climbed.\n\n<<CHECK>>\n\nThe wall held.")[1]
    bad = json.dumps({"kind": "enormous", "reason": "the climb"})
    assert "Rejected (2 retries left)" in game("tool", "grant_xp", bad)[1]
    assert "Rejected (1 retry left)" in game("tool", "grant_xp", bad)[1]
    assert "grant_xp is dropped for this turn" in game("tool", "grant_xp", bad)[1]
    out = game("tool", "grant_xp", json.dumps({"kind": "minor", "reason": "the climb"}))[1]
    assert "dropped for this turn" in out  # Not applied after the drop, even when valid.
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    assert [p["tool"] for p in _events(game, "tool_call_dropped")] == ["grant_xp"]
    assert game.state()[0].xp == 0  # The dropped call was never applied.


def test_nar06_session_commits_without_suggestions_when_suggest_actions_is_dropped(game: Game) -> None:
    _rolled_turn(game)
    game.narrate("Wren climbed.\n\n<<CHECK>>\n\nShe could go higher <<ODDS 3>>.")
    for _ in range(3):
        game("tool", "suggest_actions", json.dumps({"actions": []}))
    code, out = game("commit")
    assert code == 0, out
    state, turn = game.state()
    assert turn == 2 and state.suggested == []
    assert [p["tool"] for p in _events(game, "tool_call_dropped")] == ["suggest_actions"]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert "<<ODDS" not in db.recent_turns(tid, 1)[0][1]


def test_nar07_session_commits_a_fallback_turn_after_three_rejected_narrations(game: Game) -> None:
    _rolled_turn(game)
    before = game.state()[0].suggested
    for attempt in range(3):
        if attempt:
            assert game("commit")[0] == 1  # Not yet: the narrator still has a retry.
        game.narrate("Wren climbed 99 feet.\n\n<<CHECK>>")
    code, out = game("commit")
    assert code == 0, out
    state, turn = game.state()
    assert state.suggested == before  # The previous suggestions stay (NAR-07).
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        row = db.conn.execute(
            "SELECT narration, is_fallback FROM turn WHERE timeline_id = ? AND turn = ?", (tid, turn)
        ).fetchone()
    assert row[1] == 1 and "99" not in row[0] and "a fall:" in row[0]
    assert len(_events(game, "check_resolved")) == 1


def test_nar07_session_prose_accepted_after_three_refusals_still_commits_normally(game: Game) -> None:
    _rolled_turn(game)
    for _ in range(3):
        game.narrate("Wren climbed 99 feet.\n\n<<CHECK>>")
    assert "Prose accepted" in game.narrate("Wren climbed.\n\n<<CHECK>>\n\nThe wall held.")[1]
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        row = db.conn.execute(
            "SELECT is_fallback FROM turn WHERE timeline_id = ? ORDER BY turn DESC LIMIT 1", (tid,)
        ).fetchone()
    assert row[0] == 0


def test_nar08_session_a_refused_check_does_not_fix_its_stats_terms(game: Game) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    bad = json.loads(CLIMB) | {"challenge_tier": 99}
    assert "Rejected" in game("tool", "request_check", json.dumps(bad))[1]
    routine = json.loads(CLIMB) | {"difficulty": "routine"}
    code, out = game("tool", "request_check", json.dumps(routine))
    assert code == 0 and "Preview:" not in out and "Engine check" in out  # Rolled at once (D-051).


def test_nar08_session_commit_waits_for_an_unanswered_preview(game: Game) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    for _ in range(3):
        game.narrate("Wren climbed 99 feet.")
    assert "Preview:" in game("tool", "request_check", CLIMB)[1]
    code, out = game("commit")
    assert code == 1 and "session go" in out


def test_nar06_session_a_json_error_drop_keeps_the_raw_arguments(game: Game) -> None:
    _rolled_turn(game)
    game.narrate("Wren climbed.\n\n<<CHECK>>\n\nThe wall held.")
    for _ in range(3):
        game("tool", "grant_xp", "{not json")
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    assert [p["args"] for p in _events(game, "tool_call_dropped")] == [{"raw": "{not json"}]


def test_session_screen_cast_and_places(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    empty = json.loads(page.read_text(encoding="utf-8"))
    assert [c["name"] for c in empty["cast"]] == ["Sorrel Calloway"] and empty["places"] == []  # D-124
    game("begin", "I go down to the water")
    assert game.narrate("A rifter waved from the cellar door, and the stair gave onto the water.")[0] == 0
    npc = '{"name": "Tam", "role": "rifter", "tier": 1, "disposition": "wary"}'
    place = '{"name": "The Drowned Cellar", "region": "ford_reaches", "description": "A flooded cellar."}'
    code, out = game("tool", "introduce_npc", npc)
    assert code == 0, out
    assert game("tool", "introduce_location", place)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert game("screen", str(page))[0] == 0
    screen = json.loads(page.read_text(encoding="utf-8"))
    turn = screen["turn"]
    assert screen["cast"][1:] == [
        {"name": "Tam", "role": "rifter", "tier": 1, "disposition": "wary", "turn": turn, "why": []}
    ]
    assert screen["places"] == [
        {
            "name": "The Drowned Cellar",
            "region": "The Ford Reaches",
            "description": "A flooded cellar.",
            "turn": turn,
        }
    ]
    assert any(line.startswith("Met: Tam") for line in screen["ledger"])


def test_d059_session_offer_menu_swears_with_session_swear(game: Game) -> None:
    """A witnessed deed at Standing 20+ prints the offer with the swear and refuse commands (Oath S2)."""
    game.started()
    assert game("begin", "I hold the mill gate all night as Captain Orrin ordered.")[0] == 0
    assert game.narrate("She held the cracked post until dawn, and the captain saw it.")[0] == 0
    deed = {"entity": "kaul", "kind": "grave", "direction": "+", "witness": "npc:Captain Orrin"}
    for night in ("the first night", "the second night"):
        assert (
            game("tool", "adjust_standing", json.dumps({**deed, "reason": f"held the gate {night}"}))[0] == 0
        )
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert "Kaul has noticed you. Kaul offers the Held Line" in out
    assert "`session swear held_line shield`" in out and "`session refuse held_line`" in out
    assert "choose offer" not in out
    assert "equipped now; your Dagger goes to the pack" in out  # The Origin kit's dagger (D-065).
    assert "worn now. Burden" in out  # No armour is worn, so nothing moves.
    code, out = game("swear", "held_line", "shield")
    assert code == 0, out
    assert "Sworn: the Held Line to Kaul, your main Oath" in out
    state, _ = game.state()
    assert state.oaths == ["held_line"] and state.equipped["armour"] == "kauls_shield"


def test_d059_session_reroll_replaces_a_failed_check_before_the_prose(game: Game) -> None:
    """Fair Wager (Oath S3): `session reroll` after a failed check; the new outcome binds and replays."""
    game.started()
    assert game("begin", "I win the dice game at the Saltgate for the harbour master.")[0] == 0
    assert game.narrate("She won, and the harbour master paid in front of the whole hall.")[0] == 0
    deed = {"entity": "drovash", "kind": "grave", "direction": "+", "witness": "npc:the harbour master"}
    for night in ("the first night", "the second night"):
        assert game("tool", "adjust_standing", json.dumps({**deed, "reason": f"won fair {night}"}))[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    code, out = game("swear", "fair_wager")
    assert code == 0, out
    long_shot = {"stat": "presence", "difficulty": "heroic", "challenge_tier": 1, "stakes": "the purse"}
    for attempt in range(20):  # Turns until one fails on the dice; each one is committed.
        assert game("begin", f"I bet the purse on one throw, try {attempt}.")[0] == 0
        assert game("tool", "request_check", json.dumps(long_shot))[0] == 0
        code, out = game("go")  # A Heroic check waits for the player's yes (D-050).
        assert code == 0, out
        if '"outcome": "failure"' in out and '"automatic": false' in out:
            break
        code, out = game.narrate(f"Throw {attempt} went another way.\n<<CHECK>>\nShe pocketed it.")
        assert code == 0, out
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        assert game("commit")[0] == 0
    else:  # pragma: no cover
        pytest.fail("no throw failed")
    assert "`session reroll` rolls it" in out
    code, out = game("reroll")
    assert code == 0, out
    assert "Engine reroll:" in out
    assert game("reroll")[0] != 0  # One reroll a turn, and none left today.
    assert game.narrate("She threw again.\n<<CHECK>>\nThe dice settled.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert "Rerolled" in out
    state, _ = game.state()
    assert state.rerolls_on == {state.day: 1}


def test_d197_session_toll_buys_a_failed_check_before_the_prose(game: Game) -> None:
    """Pay the Toll: `session toll` after a failed check; the success binds, replays and is saved."""
    game.started()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        pick = {"talent": "pay_the_toll", "name": "Pay the Toll", "rarity": "rare", "settled": True}
        chosen: list[EventRecord] = [("talent_chosen", pick)]
        db.commit_events(tid, db.last_turn(tid) + 1, chosen, db.rng_state(tid))
    long_shot = {"stat": "presence", "difficulty": "heroic", "challenge_tier": 1, "stakes": "the purse"}
    for attempt in range(20):  # Turns until one fails on the dice; each one is committed.
        assert game("begin", f"I bet the purse on one throw, try {attempt}.")[0] == 0
        assert game("tool", "request_check", json.dumps(long_shot))[0] == 0
        code, out = game("go")
        assert code == 0, out
        if '"outcome": "failure"' in out:
            break
        assert "session toll" not in out and game("toll")[0] != 0  # Nothing failed.
        assert game.narrate(f"Throw {attempt} went another way.\n<<CHECK>>\nShe pocketed it.")[0] == 0
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        assert game("commit")[0] == 0
    else:  # pragma: no cover
        pytest.fail("no throw failed")
    assert "`session toll` pays it" in out
    before = game.state()[0].hp
    code, out = game("toll")
    assert code == 0 and "session toll" not in out, out
    assert game("toll")[0] != 0  # Once a day.
    assert game.narrate("She threw again.\n<<CHECK>>\nThe dice settled.")[0] == 0
    assert game("toll")[0] != 0  # Never after the prose.
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert "Salt Luck: success" in out  # The player's own name for it.
    state, _ = game.state()
    assert state.hp == before - -(-state.max_hp // 4) and state.rerolls_on == {}


def _gets(game: Game, *events: EventRecord) -> None:
    """Saved as an earlier turn of its own."""
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, list(events), db.rng_state(tid))


THROWS = (  # Each its own words, as a scene may not repeat an earlier one.
    "Bone rattled over wet planks.\n<<CHECK>>\nThe ferryman grunted and pushed the cup back.",
    "A gull screamed above the jetty.\n<<CHECK>>\nTwo sailors swore and dug in their pockets.",
    "Rain came through the roof.\n<<CHECK>>\nSomeone laughed, and the lamp went low.",
    "Her thumb found the chipped edge.\n<<CHECK>>\nThe old woman spat and marked the slate.",
    "Smoke hung over the table.\n<<CHECK>>\nA dog crept out from under the bench.",
    "The bell rang for the late boat.\n<<CHECK>>\nNobody at the table looked up.",
    "Mud dried on the boards.\n<<CHECK>>\nThe tall one leaned in with a new stake.",
    "Cold air came in with a stranger.\n<<CHECK>>\nThe cups were filled again.",
)


def _throws_until(game: Game, needs: str) -> str:
    """Turns until a check's step says these words; each one before it is played out."""
    throw = {"stat": "presence", "difficulty": "hard", "challenge_tier": 1, "stakes": "the purse"}
    for scene in THROWS:
        assert game("begin", "I bet the purse on one more throw.")[0] == 0
        code, out = game("tool", "request_check", json.dumps(throw))
        assert code == 0, out
        if "Engine check:" not in out:  # A hard one waits for the player's yes.
            code, out = game("go")
            assert code == 0, out
        if needs in (said := " ".join(out.split())):  # The console breaks its lines.
            return said
        assert game.narrate(scene)[0] == 0
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        assert game("commit")[0] == 0
    raise AssertionError(f"never: {needs}")  # pragma: no cover


def test_d257_session_toll_takes_mana_once_grown_so(game: Game) -> None:
    game.started()
    pick = {"talent": "pay_the_toll", "name": "Salt Luck", "rarity": "rare", "settled": True}
    _gets(
        game,
        ("talent_chosen", pick),
        ("talent_grown", {"talent": "pay_the_toll", "way": 1, "name": "Salt Luck"}),
    )
    out = _throws_until(game, "session toll mana")
    assert "HP or" in out
    before = game.state()[0]
    code, out = game("toll", "mana")
    assert code == 0 and '"outcome": "success"' in out, out
    assert game.narrate("She threw again.\n<<CHECK>>\nThe dice settled.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    state, _ = game.state()
    assert state.hp == before.hp and state.mana == before.mana - -(-state.max_mana // 4)


def test_d257_session_early_after_the_roll_or_for_the_companion(game: Game) -> None:
    who = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "3")
    assert game("create", *who, "--ruleset", "affinity")[0] == 0  # A path's first step is what it spends.
    assert game("choose", "profession", "hunter")[0] == 0
    while offers := game.state()[0].skill_offers:
        assert game("choose", "skill", offers[0][0])[0] == 0
    game.settle_talent()
    game.opening(create=False)
    pick = {"talent": "spend_early", "name": "Salt Luck", "rarity": "rare", "settled": True}
    skill = {"skill": "recall_the_tide", "rank": 1, "rarity": "common"}
    _gets(
        game,
        ("skill_gained", skill),
        ("talent_chosen", pick),
        ("talent_grown", {"talent": "spend_early", "way": 2, "name": "Salt Luck"}),
    )
    assert game("early", "companion")[0] != 0  # That is its other way.
    _throws_until(game, "spends Salt Luck on this roll")
    code, out = game("early")
    assert code == 0 and "Engine reroll:" in out, out
    assert game("early")[0] != 0  # Nothing is left to spend.
    assert game.narrate("She threw again.\n<<CHECK>>\nThe dice settled.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and "Salt Luck: " in out, out
    state, _ = game.state()
    assert state.own_early == "spent" and state.rerolls_on == {}


def test_d207_session_forget_gives_a_skill_up_before_the_prose(game: Game, tmp_path: Path) -> None:
    """A Skill for a Life: the step that brings the character down asks; `session forget` plays it again."""
    _start_a_fight(game, tmp_path)
    pick = {"talent": "a_skill_for_a_life", "name": "Salt Luck", "rarity": "legendary", "adds": True}
    wound = {"kind": "damage", "amount": game.state()[0].hp - 1, "source": "hazard:x", "reason": "x"}
    _gets(game, ("talent_chosen", pick), ("effect_applied", wound))
    out = ""
    for _ in range(12):
        code, out = game("begin", "--option", "2")
        assert code == 0, out
        if "session forget" in out:
            break
        assert game("forget", "x")[0] != 0  # Nothing to stay up from.
        assert game.narrate("Wren braced.\n<<CHECK>>\nThe hound circled.")[0] == 0
        assert game("tool", "suggest_actions", WAY_OUT)[0] == 0
        assert game("commit")[0] == 0
    else:  # pragma: no cover
        pytest.fail("no blow landed")
    options = out.split("to stay up: ")[1].split(". `")[0].split(", ")
    check = out.split("Engine check:")[1].split("\n")[0]
    assert game("forget", "no_such_skill")[0] != 0
    code, out = game("forget", options[0])
    assert code == 0 and "is forgotten for good" in out and "to stay up:" not in out, out
    assert check in out  # The same dice.
    assert game.narrate("Wren fell, and did not.\n<<CHECK>>\nSomething was gone.")[0] == 0
    assert game("forget", options[0])[0] != 0  # Never after the prose.
    assert game("tool", "suggest_actions", WAY_OUT)[0] == 0
    code, out = game("commit")
    assert code == 0 and "A Skill for a Life:" in out, out
    state, _ = game.state()
    assert state.forgotten == [options[0]] and options[0] not in state.skills and not state.downed
    assert state.hp == -(-state.max_hp * 10 // 100)


def test_d207_session_swear_off_takes_no_turn(game: Game) -> None:
    game.started()
    pick = {"talent": "swear_it_off", "name": "Salt Luck", "rarity": "legendary", "settled": True}
    _gets(game, ("talent_chosen", pick))
    assert game("swear-off", "break")[0] != 0
    code, out = game("swear-off", "guard")
    assert code == 0 and "Salt Luck: no more guarding" in out, out
    assert game.state()[0].sworn_off == "guard"
    code, out = game("swear-off", "break")
    assert code == 0 and "falls silent for 30 days" in out, out
    assert game.state()[0].sworn_off == "" and game("swear-off", "guard")[0] != 0


def test_d216_session_talent_takes_no_turn(game: Game) -> None:
    game.started()
    pick = {"talent": "a_useful_curse", "name": "Salt Luck", "rarity": "rare", "settled": True}
    _gets(game, ("talent_chosen", pick))
    assert game("talent", "wings")[0] != 0
    code, out = game("talent", "pale")
    assert code == 0 and "Salt Luck: Pale eyes, for good" in out, out
    assert game.state()[0].skill_notes["useful_curse"] == {"curse": "pale"}
    assert game("talent", "limp")[0] != 0


def test_d199_session_early_adds_to_a_roll_that_waits(game: Game) -> None:
    """Spend Early: `session early` before the roll; the odds come again with the bonus, and it is saved."""
    who = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "3")
    assert game("create", *who, "--ruleset", "affinity")[0] == 0
    assert game("choose", "profession", "hunter")[0] == 0
    while offers := game.state()[0].skill_offers:
        assert game("choose", "skill", offers[0][0])[0] == 0
    assert game("choose", "talent", game.state()[0].talent_offers[0])[0] == 0
    assert game("choose", "talent_name", "Salt Luck")[0] == 0
    game.opening(create=False)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        pick = {"talent": "spend_early", "name": "Spend Early", "rarity": "uncommon", "settled": True}
        events: list[EventRecord] = [
            ("talent_chosen", pick),
            ("skill_gained", {"skill": "recall_the_tide", "rank": 1, "rarity": "uncommon"}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert game("begin", "I bet the purse on one throw.")[0] == 0
    long_shot = {"stat": "presence", "difficulty": "heroic", "challenge_tier": 1, "stakes": "the purse"}
    code, before = game("tool", "request_check", json.dumps(long_shot))
    assert code == 0, before
    code, out = game("early")
    assert code == 0 and "+2 on the next roll" in out, out
    assert game("early")[0] != 0  # Once.
    code, out = game("go")
    assert code == 0 and "Salt Luck" in out, out  # The player's own name for it, beside the roll.
    assert game("early")[0] != 0  # Never after the dice.
    assert game.narrate("She threw.\n<<CHECK>>\nThe dice settled.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert game.state()[0].own_early == "spent"


def _given(game: Game, talent: str) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        pick: EventRecord = ("talent_chosen", {"talent": talent, "name": "x", "rarity": "x", "settled": True})
        named: EventRecord = ("talent_named", {"name": "Salt Luck"})
        db.commit_events(tid, db.last_turn(tid) + 1, [pick, named], db.rng_state(tid))


def _until(game: Game, wanted: str, check: dict[str, Any]) -> str:
    """Play turns with one check each until it has this outcome; that turn stays open."""
    for attempt in range(30):
        assert game("begin", f"I try the wall, attempt {attempt}.")[0] == 0
        code, out = game("tool", "request_check", json.dumps(check))
        assert code == 0, out
        if "session go" in out:
            code, out = game("go")
            assert code == 0, out
        if f'"outcome": "{wanted}"' in out:
            return out
        assert game.narrate("It went another way.\n<<CHECK>>\nShe let it be.")[0] == 0
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        assert game("commit")[0] == 0
    pytest.fail(f"no {wanted}")  # pragma: no cover


def _finish(game: Game) -> str:
    assert game.narrate("She tried it.\n<<CHECK>>\nThe dust settled.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    return out


def test_d207_session_luck_keeps_a_good_roll_and_uses_it_later(game: Game) -> None:
    game.started()
    _given(game, "saved_luck")
    easy = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "the wall"}
    assert game("luck", "keep")[0] != 0 and game("luck", "use")[0] != 0  # Nothing rolled, nothing kept.
    out = _until(game, "success", easy)
    assert "`session luck keep` does it" in out and "Salt Luck" in out
    code, out = game("luck", "keep")
    assert code == 0 and '"outcome": "failure"' in out and "luck keep" not in out, out
    assert game("luck", "keep")[0] != 0
    assert "put away with Salt Luck" in _finish(game)
    kept = game.state()[0].kept_roll
    assert kept
    code, out = game("luck", "use")
    assert code == 0 and "decides your next check" in out, out
    assert game("begin", "I try the wall again.")[0] == 0
    code, out = game("tool", "request_check", json.dumps(easy))
    assert code == 0 and "kept_used" in out and f'"roll": {kept}' in out, out
    assert game("luck", "use")[0] != 0  # Never after the dice.
    assert "the roll you kept with Salt Luck" in _finish(game)
    assert game.state()[0].kept_roll == 0


def test_d207_session_way_gets_past_a_failed_check(game: Game) -> None:
    game.started()
    _given(game, "always_another_way")
    wall = {"stat": "presence", "difficulty": "heroic", "challenge_tier": 1, "stakes": "the wall"}
    assert "`session way` takes another way" in _until(game, "failure", wall)
    code, out = game("way")
    assert code == 0 and "it comes out" in out and "session way" not in out, out
    assert game("way")[0] != 0  # Once a day.
    assert game.narrate("She tried it.\n<<CHECK>>\nThe dust settled.")[0] == 0
    code, out = game("way")
    assert code != 0 and "prose is written" in out
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0 and "Salt Luck: success; it comes out" in out, out


def test_d207_a_lesson_is_a_choice_that_comes_first(game: Game) -> None:
    game.started()
    _given(game, "learn_what_hurts_you")
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        offer = {"affinity": "iron", "options": ["iron_hail"], "name": "Salt Luck"}
        db.commit_events(tid, db.last_turn(tid) + 1, [("lesson_offered", offer)], db.rng_state(tid))
    assert "lesson: iron_hail, decline" in game("start")[1]
    groups = json.loads((game.db.parent / "screen.json").read_text(encoding="utf-8"))["choice_groups"]
    (group,) = [g for g in groups if g["kind"] == "lesson"]
    assert [o["id"] for o in group["options"]] == ["iron_hail", "decline"] and group["options"][0]["about"]
    code, out = game("choose", "lesson", "iron_hail")
    assert code == 0 and "Iron Hail" in out, out
    assert game.state()[0].skills["iron_hail"] == 1


def test_d208_a_find_is_a_choice_and_ready_changes_after_a_rest(game: Game) -> None:
    game.started()
    learned = {"name": "Tree Road", "rarity": "epic", "skill": "tree_road", "ready": True}
    _record(
        game, ("rare_learned", learned), ("rare_offered", {"skills": ["pocket_embers"], "source": "core"})
    )
    assert "rare: pocket_embers, decline" in game("start")[1]
    screen = game.db.parent / "screen.json"
    (group,) = json.loads(screen.read_text(encoding="utf-8"))["choice_groups"]
    assert group["kind"] == "rare" and [o["id"] for o in group["options"]] == ["pocket_embers", "decline"]
    assert "ember" in group["options"][0]["about"]["lead"] and "about" not in group["options"][1]
    code, out = game("choose", "rare", "pocket_embers")
    assert code == 0 and "Pocket Embers (known, not ready)" in out, out
    code, out = game("ready", "pocket_embers")
    assert code != 0 and "after a full rest" in out
    _record(game, ("rare_swap_opened", {"spare": True}))
    code, out = game("ready", "Pocket Embers")
    assert code == 0 and "in place of Tree Road" in out, out
    rows = json.loads(screen.read_text(encoding="utf-8"))["rare"]
    assert [(r["id"], r["ready"]) for r in rows] == [("pocket_embers", True), ("tree_road", False)]
    assert all(r["about"]["facts"] for r in rows)


def test_d059_breaking_option_breaches_on_go(game: Game) -> None:
    """Oath S5 (J5): a breaking option shows its price, always waits for `go`, and breaches on it."""
    game.started()
    assert game("begin", "I hold the mill gate all night as Captain Orrin ordered.")[0] == 0
    assert game.narrate("She held the cracked post until dawn, and the captain saw it.")[0] == 0
    deed = {"entity": "kaul", "kind": "grave", "direction": "+", "witness": "npc:Captain Orrin"}
    for night in ("the first night", "the second night"):
        held = json.dumps({**deed, "reason": f"held the gate {night}"})
        assert game("tool", "adjust_standing", held)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert game("swear", "held_line", "weapon")[0] == 0
    tempted = json.loads(SUGGEST)
    tempted["actions"][1] |= {"label": "Leave the gate to find Tam", "breaks": "held_line"}
    assert game("begin", "[Tam's voice from the river road.]")[0] == 0
    assert game.narrate("Tam was calling from the river road, and the gate was hers to hold.")[0] == 0
    assert game("tool", "suggest_actions", json.dumps(tempted))[0] == 0
    code, out = game("commit")
    assert code == 0, out
    price = "Breaks the Held Line: gifts suspended, Standing with Kaul -20"
    assert f"Option 2, Leave the gate to find Tam: {price}" in out
    before, turn = game.state()

    code, out = game("begin", "--option", "2")
    assert code == 0, out
    assert price in out and "`session go` goes ahead" in out
    assert game.narrate("She ran.")[0] != 0  # The price waits for the player.
    assert game("abandon")[0] == 0
    assert game.state() == (before, turn)  # Backing off changes nothing.

    assert game("begin", "--option", "2")[0] == 0
    code, out = game("go")
    assert code == 0, out
    assert game.narrate("She left the gate and ran for the river road.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    assert "Breach:" in out
    state, _ = game.state()
    assert state.breached == ["held_line"]
    assert state.standing["kaul"] == before.standing["kaul"] - 20
    assert state.hooks[-1].atones == "held_line"
    [breached] = _events(game, "oath_breached")
    assert breached == {"oath": "held_line", "god": "kaul", "by": "choice"}


def test_d056_session_offers_a_talent_and_the_screen_shows_it(game: Game, tmp_path: Path) -> None:
    """J3 on the session: the turn after class and profession offers three Talents, which the page shows as a
    pick list; after the pick, a naming card; after the name, the Character tab's card and the sheet line."""
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    game.pick_class_skill()
    assert game("choose", "profession", "hunter")[0] == 0
    code, out = game("begin")
    assert code == 1 and "talent:" in out
    out_file = tmp_path / "screen.json"
    game("screen", str(out_file))
    screen = json.loads(out_file.read_text(encoding="utf-8"))
    group = next(g for g in screen["choice_groups"] if g["kind"] == "talent")
    assert len(group["options"]) == 3 and all(
        o["about"]["lead"] and "Yours alone" in dict(o["about"]["facts"]) for o in group["options"]
    )  # Unique ones, which never grow (D-261).
    state, _ = game.state()
    assert game("choose", "talent", state.talent_offers[0])[0] == 0
    game("screen", str(out_file))
    screen = json.loads(out_file.read_text(encoding="utf-8"))
    assert screen["talent_naming"]["base"] == screen["talent"]["name"]
    assert screen["talent_naming"]["optional"] is True  # Naming is optional and never a gate (D-080 (11)).
    assert game("begin")[0] == 0  # Play goes on without a name...
    assert game("abandon")[0] == 0  # ...and the player may still name it later.
    assert game("choose", "talent_name", "Salt Luck")[0] == 0
    game("screen", str(out_file))
    screen = json.loads(out_file.read_text(encoding="utf-8"))
    assert screen["talent_naming"] is None
    assert screen["talent"]["name"] == "Salt Luck" and not screen["talent"]["next"]
    assert screen["talent"]["about"]["lead"]  # The Character tab shows its card (D-211).
    code, out = game("sheet")
    assert "Talent: Salt Luck" in out


def test_d207_a_fated_character_made_before_them_sees_the_swap_offer_on_the_screen(
    game: Game, tmp_path: Path
) -> None:
    """MF3.S2.6: the next screen makes the offer and shows it, no turn needed; kept, it never comes back."""
    affinity = ("--ruleset", "affinity", "--affinity", "mind", "--people-stat", "vigor", "--fate", "fated")
    made = ("--name", "Wren", "--people", "humans", "--origin", "toll_ferry_orphan", "--seed", "42")
    assert game("create", *made, *affinity)[0] == 0
    with Database.open(game.db) as db:  # As if made and picked before there were Legendaries.
        tid = db.latest_timeline()
        assert tid is not None
        events: list[EventRecord] = [
            ("talent_offered", {"options": ["far_eye"], "draw": 1}),
            ("talent_chosen", {"talent": "far_eye", "name": "Far Eye", "rarity": "common", "settled": True}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    out_file = tmp_path / "screen.json"

    def talent_group() -> list[dict[str, Any]]:
        code, out = game("screen", str(out_file))
        assert code == 0, out
        groups = json.loads(out_file.read_text(encoding="utf-8"))["choice_groups"]
        return [g for g in groups if g["kind"] == "talent"]

    (group,) = talent_group()
    assert group["title"] == "Swap your Talent for one of three, once, or keep it"
    assert [o["detail"] for o in group["options"]].count("Legendary") == 1 and len(group["options"]) == 4
    assert talent_group() == [group]
    code, out = game("begin", "I look around")
    assert code == 1 and "keep (the Talent they have)" in out  # Whoever narrates knows the way to decline.
    assert game("choose", "talent", "keep")[0] == 0
    (own,) = talent_group()  # The swap never comes back; the unique Talent they are owed now does (D-261).
    assert own["title"].startswith("Your own Talent") and own["waits"]
    assert game.state()[0].talent_ids == ["far_eye"]


def test_d207_a_legendary_is_picked_lends_a_skill_and_reads_on_the_page(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MF3.S2.1 on the session: none is drawn yet, so the offer is forced; the rest is the game's own."""
    three = ["morning_gift", "equal_strength", "far_eye"]
    monkeypatch.setattr(talents, "first_offer", lambda *_, **__: three)
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    game.pick_class_skill()
    assert game("choose", "profession", "hunter")[0] == 0
    assert game("begin")[0] == 1
    group = next(g for g in _screen(game, tmp_path)["choice_groups"] if g["kind"] == "talent")
    grows = [bool(re.search(r"from (\[\[tier\|)?Tier", json.dumps(o["about"]))) for o in group["options"]]
    assert grows == [False, False, True]  # No growth to show yet.
    assert all(o["about"]["lead"] for o in group["options"])
    assert game("choose", "talent", "morning_gift")[0] == 0
    game.opening(create=False)
    assert game("begin", "I sleep until morning.")[0] == 0
    assert game.narrate("Morning came grey over the stair.")[0] == 0
    code, out = game("tool", "advance_time", '{"span": "rest", "reason": "sleep"}')
    assert code == 0, out
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    [lent] = game.state()[0].lent_skills
    screen = _screen(game, tmp_path)
    talent = screen["talent"]
    assert "is yours until the next full rest" in json.dumps(screen)
    assert talent["rarity"] == "Legendary" and "Lent now: " in talent["rule"] and not talent["next"]
    code, out = game("sheet")
    assert "visiting" in out and lent not in game.state()[0].skills


def test_d056_cast_outside_fights_is_a_referee_tool_in_session_play(game: Game) -> None:
    """J7: `cast` is offered beside `request_check` before the prose, and goes through the same checks."""
    game.started()
    code, out = game("begin", "I talk the ferryman round")
    assert code == 0 and "`session tool cast --file data/tool.json`" in out
    persuade = json.dumps(
        {
            "skill": "quiet_word",
            "purpose": "persuade",
            "target": "Tam",
            "stat": "presence",
            "challenge_tier": 0,
        }
    )
    code, out = game("tool", "cast", persuade)
    assert "not available" not in out and "quiet_word is not on the sheet" in out


def test_d056_session_choose_discovery_asks_and_records_it(game: Game, tmp_path: Path) -> None:
    """Magic S6 (J8): `session choose discovery <id|decline>`, listed with the other due choices."""
    game.started()
    events: list[EventRecord] = [
        ("affinity_raised", {"affinity": "storm", "rank": 1}),
        ("discovery_offered", {"skill": "cordon", "tier": 1}),
    ]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert "discovery: cordon, decline" in game("status")[1]
    out = tmp_path / "screen.json"
    game("screen", str(out))
    group = next(
        g for g in json.loads(out.read_text(encoding="utf-8"))["choice_groups"] if g["kind"] == "discovery"
    )
    assert [o["id"] for o in group["options"]] == ["cordon", "decline"]
    code, text = game("choose", "discovery", "thunderclap")
    assert code != 0 and "choose cordon or decline" in text
    code, text = game("choose", "discovery", "cordon")
    assert code == 0, text
    state, _ = game.state()
    assert state.skills["cordon"] == 1 and state.discovery_offer is None


def test_d056_session_choose_branch_asks_and_records_it(game: Game, tmp_path: Path) -> None:
    """Magic S7 (J9): `session choose branch <id>`, listed with the other due choices and on the screen."""
    game.started()
    events: list[EventRecord] = [("branch_offered", {"affinity": "storm", "options": ["thunder", "static"]})]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert "branch: thunder, static" in game("status")[1]
    out = tmp_path / "screen.json"
    game("screen", str(out))
    group = next(
        g for g in json.loads(out.read_text(encoding="utf-8"))["choice_groups"] if g["kind"] == "branch"
    )
    first = group["options"][0]
    assert (first["id"], first["name"]) == ("thunder", "Thunder")
    assert first["about"]["lead"] == "Your Storm Bolt skills get stronger."  # Its card: D-232.
    code, text = game("choose", "branch", "wildfire")
    assert code != 0 and "choose thunder or static" in text
    code, text = game("choose", "branch", "thunder")
    assert code == 0, text
    state, _ = game.state()
    assert state.branch == "thunder" and state.branch_offers == []


def test_j2_session_choose_path_asks_and_records_it(game: Game, tmp_path: Path) -> None:
    """Skills rework S2 (J2): `session choose path <id>`, listed with the due choices and on the screen."""
    game.started()
    events: list[EventRecord] = [
        ("path_offered", {"class": "hexer", "options": ["malefic", "pactkeeper", "threadbinder"]})
    ]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert "path: malefic, pactkeeper, threadbinder" in game("status")[1]
    out = tmp_path / "screen.json"
    game("screen", str(out))
    group = next(
        g for g in json.loads(out.read_text(encoding="utf-8"))["choice_groups"] if g["kind"] == "path"
    )
    assert group["options"][2]["name"] == "Threadbinder" and group["options"][2]["about"]["does"]
    code, text = game("choose", "path", "reaper")
    assert code != 0 and "choose malefic or pactkeeper or threadbinder" in text
    code, text = game("choose", "path", "threadbinder")
    assert code == 0, text
    state, _ = game.state()
    assert state.path == "threadbinder" and state.path_offers == []


# M2.5 phone page S1 (docs/specs/phone-page.md, D-069): earlier turns, the roll moment, the sheet moment.


def _talk_turn(game: Game, said: str, prose: str) -> None:
    assert game("begin", said)[0] == 0
    assert game.narrate(prose)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0


def _screen(game: Game, tmp_path: Path) -> dict[str, Any]:
    out = tmp_path / "screen.json"
    assert game("screen", str(out))[0] == 0
    screen: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return screen


def test_m25_screen_earlier_turns(game: Game, tmp_path: Path) -> None:
    game.started()
    assert _screen(game, tmp_path)["earlier"] == []  # The opening has nothing before it.
    for word in ("once", "twice", "again", "harder"):
        _talk_turn(game, f"I knock {word}", f"Wren knocked {word}.\n\nThe door stayed shut.")
    screen = _screen(game, tmp_path)
    assert screen["turn"] == 5
    assert [e["turn"] for e in screen["earlier"]] == [2, 3, 4]
    assert screen["earlier"][0] == {
        "turn": 2,
        "said": "I knock once",
        "prose": ["Wren knocked once.", "The door stayed shut."],
    }
    assert screen["prose"] == ["Wren knocked harder.", "The door stayed shut."]  # The current turn as before.


def test_m25_screen_earlier_turns_hide_the_narrators_directions(game: Game, tmp_path: Path) -> None:
    game.started()
    _talk_turn(game, "I wait", "Wren waited.")
    assert _screen(game, tmp_path)["earlier"][0]["said"] == ""  # The opening's input is a direction.


def test_d259_every_roll_outside_a_fight_has_its_result_card(game: Game, tmp_path: Path) -> None:
    _rolled_turn(game)
    assert _screen(game, tmp_path)["roll"] is None  # Nothing committed yet: the reveal follows the turn.
    game.narrate("Wren set her fingers to the stone.\n\n<<CHECK>>\n\nShe kept going.")
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    check = _events(game, "check_resolved")[-1]
    roll = _screen(game, tmp_path)["roll"]
    assert roll == {
        "label": "Agility check",
        "chance": f"You rolled {face(check['roll'])}, plus your {check['modifier']} = "
        f"{face(check['roll']) + check['modifier']}. You needed {check['needed']}.",
        "result": check["outcome"].replace("_", " ") + (" + complication" if check["complication"] else ""),
        "rerolled": "",
        "in_fight": False,
    }
    game("begin", "I step over the low fence")
    easy = json.dumps({"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "stakes": "a trip"})
    assert game("tool", "request_check", easy)[0] == 0
    game.narrate("Wren stepped over.\n\n<<CHECK>>")
    game("tool", "suggest_actions", SUGGEST)
    assert game("commit")[0] == 0
    roll = _screen(game, tmp_path)["roll"]  # One card for each, or having one would mean "hard".
    assert roll is not None and roll["label"] == "Agility check"


def test_m25_roll_moment_skips_fight_moves_and_takes_the_reroll() -> None:
    dice = {"chance": 50, "roll": 88, "modifier": 3, "needed": 13}
    hard = {"check_id": "c1", "stat": "vigor", "difficulty": "hard", "outcome": "failure", **dice}
    fight: list[tuple[str, dict[str, Any]]] = [
        ("check_resolved", hard),
        ("foe_hit", {}),
        ("exchange_ended", {}),
    ]
    assert phone.roll_moment(fight, True) is None  # The move list showed its modifier already.
    again = {"check_id": "c1", "outcome": "success", **dice, "roll": 40}
    rerolled = [("check_resolved", hard), ("check_rerolled", again)]
    assert phone.roll_moment(rerolled, False) == {
        "label": "Vigor check",
        "chance": "You rolled 13, plus your 3 = 16. You needed 13.",
        "result": "success",
        "rerolled": "yes",
        "in_fight": False,
    }


def test_m25_screen_moment(game: Game, tmp_path: Path) -> None:
    game.started()
    assert _screen(game, tmp_path)["moment"] == "class"  # Chosen before the opening, shown with it.
    _talk_turn(game, "I wait", "Wren waited.")
    assert _screen(game, tmp_path)["moment"] is None
    events: list[EventRecord] = [
        ("level_up", {"level": 2, "xp_spent": 0, "gains": {}, "free_points": 0}),
    ]
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    assert _screen(game, tmp_path)["moment"] == "level"
    assert phone.big_moment([("oath_sworn", {}), ("xp_gained", {})]) == "oath"
    assert phone.big_moment([("oath_sworn", {}), ("level_up", {})]) == "level"  # Level first.


def test_d123_session_fuse_pick_and_absorb_a_skill_shard(game: Game) -> None:
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        state = db.load_state(tid)
        element = next(
            a for a, r in state.affinities.items() if r >= 1 and WORLD.data.shard_skills(a, "common")
        )  # type: ignore[union-attr]
        fragment = {"kind": "skill", "target": element, "rarity": "common", "fragment": True}
        db.commit_events(tid, db.last_turn(tid) + 1, [("shard_gained", fragment)] * 3, db.rng_state(tid))
    code, out = game("fuse", "skill", element)
    assert code == 0 and "Fused:" in out, out
    with Database.open(game.db) as db:
        offer = db.load_state(db.latest_timeline()).shard_offer
    assert offer is not None
    code, out = game("pick", "not_a_skill")
    assert code == 1 and "pick one of" in out
    code, out = game("pick", offer.skills[0])
    assert code == 0 and "skill shard" in out, out
    code, out = game("absorb", "1")
    assert code == 0, out
    code, out = game("absorb", "x")
    assert code == 1 and "number on the sheet" in out


def test_d037_after_a_breaking_the_menu_says_rest_before_another_trial(game: Game, tmp_path: Path) -> None:
    """The Tier 2 playtest: after a Breaking the menu still said the Trial was ready and the page offered its
    button, while the engine refused it until a full rest (`world/power_tiers.md`: retry after recovery)."""
    game.opening()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        events: list[EventRecord] = [
            ("level_up", {"level": 10, "xp_spent": 0, "gains": {}, "free_points": 0}),
            ("xp_gained", {"amount": xp_to_next(10), "kind": "milestone", "reason": "a long road"}),
            ("trial_resolved", {"result": "breaking", "level": 10, "evolution_due": False}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))
    code, out = game("status")
    assert code == 0 and "can be tried again after a full rest" in out and "is ready" not in out
    screen_file = tmp_path / "screen.json"
    assert game("screen", str(screen_file))[0] == 0
    assert json.loads(screen_file.read_text(encoding="utf-8"))["trial_ready"] is False
    assert game("trial")[0] == 1  # The engine still refuses it.


# MA.S4: weaves on the page (mock-up approved, round mockup-approval-weaves-1).


QUIET_TALENT = "unique_kind_thorns_life1"


def _affinity_start(base: list[str], db_path: Path) -> None:
    create = ["create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan"]
    assert main([*base, *create, "--seed", "3", "--ruleset", "affinity"]) == 0
    assert main([*base, "choose", "profession", "hunter"]) == 0
    for _ in range(3):  # One Level 1 pick for each awake affinity.
        with Database.open(db_path) as db:
            offers = db.load_state(db.latest_timeline() or "").skill_offers
        if offers:
            assert main([*base, "choose", "skill", offers[0][0]]) == 0
    with Database.open(db_path) as db:  # One that waits for a heal, so the fight's prices are plain (D-197).
        tid = db.latest_timeline()
        assert tid is not None
        offer: EventRecord = ("talent_offered", {"options": [QUIET_TALENT], "draw": talent_draw.DRAW})
        db.commit_events(tid, db.last_turn(tid) + 1, [offer], db.rng_state(tid))
    assert main([*base, "choose", "talent", QUIET_TALENT]) == 0
    assert main([*base, "choose", "talent_name", "Salt Luck"]) == 0


def _affinity_fight(
    tmp_path: Path, *before: EventRecord, during: tuple[EventRecord, ...] = ()
) -> tuple[list[str], Path]:
    """An affinity character with Water at rank 2 and Douse, in a fight with two hounds, saved; `before`
    are events from before the fight, `during` from its start."""
    db_path, cfg = tmp_path / "g.db", tmp_path / "none.toml"
    base = ["session", "--db", str(db_path), "--config", str(cfg)]
    played_once(tmp_path, "affinity", lambda: _affinity_start(base, db_path))
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        turn = db.last_turn(tid) + 1
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, rules_for(WORLD), turn)
        grow = {
            "affinity": "tide",
            "value": 30,
            "tenths": 0,
            "rank": 2,
            "reason": "shard",
            "day": 0,
            "grown": 0,
        }
        sim.emit("affinity_value_changed", grow)
        sim.emit("skill_gained", {"skill": "y_douse", "rank": 1, "rarity": "common"})
        for kind, payload in before:
            sim.emit(kind, payload)
        hound = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
        assert apply_tool(sim, "start_fight", {"foes": [hound, hound], "reason": "they come"}).accepted
        for kind, payload in during:
            sim.emit(kind, payload)
        db.commit_events(tid, turn, sim.events, sim.rng.state())
    return base, db_path


def test_mas4_known_weaves_in_screen_and_one_tap(tmp_path: Path, capsys: Any) -> None:
    base, db_path = _affinity_fight(tmp_path)
    out = tmp_path / "screen.json"
    assert main([*base, "screen", str(out)]) == 0
    screen = json.loads(out.read_text(encoding="utf-8"))
    assert screen["known_weaves"] == []
    assert "Water" in screen["weavable"] and "Cleanse" in screen["weavable"]["Water"]
    capsys.readouterr()
    # A typed weave: the narrator's unconfirmed call waits as a preview with its price; go casts it.
    assert main([*base, "begin", "I douse the hound and sweep its legs out"]) == 0
    move = {
        "move": "attack",
        "stat": "intellect",
        "target": "f1",
        "skill": "y_douse",
        "weave": ["tide_undertow"],
    }
    capsys.readouterr()
    code = main([*base, "tool", "fight_move", json.dumps(move)])
    said = capsys.readouterr().out
    assert code == 0 and "Douse + Undertow: 15 mana" in said and "backlash: unlikely" in said, said
    assert main([*base, "screen", str(out)]) == 0
    assert "Douse + Undertow" in json.loads(out.read_text(encoding="utf-8"))["preview"]["text"]
    assert main([*base, "go"]) == 0
    said = capsys.readouterr().out
    assert '"skill": "y_douse"' in said and "is prone" in said, said  # The woven Undertow landed.
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        assert [w.effects for w in db.load_state(tid).known_weaves] == []  # Nothing saved before commit.
    assert main([*base, "abandon"]) == 0


def test_mas4_a_known_weave_is_one_tap_in_a_fight(tmp_path: Path, capsys: Any) -> None:
    cast = {"skill": "y_douse", "effects": ["tide_undertow"], "cost": 8, "risk": 5, "roll": 90, "row": "none"}
    base, _ = _affinity_fight(tmp_path, ("weave_cast", cast))  # Cast in an earlier fight.
    out = tmp_path / "screen.json"
    assert main([*base, "screen", str(out)]) == 0
    (row,) = json.loads(out.read_text(encoding="utf-8"))["known_weaves"]
    assert (
        row["n"] == 1 and row["label"] == "Douse + Undertow" and row["price"] == "15 mana · backlash unlikely"
    )
    assert re.fullmatch(r"[A-Z][a-z]+ [+\u2212]\d+", row["odds"]) and row["parts"]
    capsys.readouterr()
    assert main([*base, "begin", "weave 2"]) == 1
    assert "no known weave 2" in capsys.readouterr().out
    assert main([*base, "begin", "Weave 1"]) == 0  # The row showed price and modifier: it rolls at once.
    said = capsys.readouterr().out
    assert '"skill": "y_douse"' in said and "Engine fight" in said, said


def test_mf7_a_choice_after_a_roll_is_offered_and_picked_in_play(tmp_path: Path, capsys: Any) -> None:
    """D-216 "S8 as built" end to end: the roll, the turn that asks, the page's options, and the answer."""
    held = {"skill": "breathe_fire", "rank": 1, "rarity": "rare"}
    base, db_path = _affinity_fight(tmp_path, ("skill_gained", held))
    assert main([*base, "begin", "I breathe fire at the hound"]) == 0
    move = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "breathe_fire"}
    capsys.readouterr()
    assert main([*base, "tool", "fight_move", json.dumps(move)]) == 0
    said = capsys.readouterr().out
    assert "the player chooses now" in said, said  # Seed 3 rolls clean.
    prose = tmp_path / "narration.md"
    prose.write_text("Heat fills your chest.\n\n<<CHECK>>\n\nThe hounds see it, and wait.", "utf-8")
    assert main([*base, "narrate", str(prose)]) == 0, capsys.readouterr().out
    offers = [{"label": f"Breathe on {c}", "fight": {**move, "choice": c}} for c in ("one", "every")]
    assert main([*base, "tool", "suggest_actions", json.dumps({"actions": offers})]) == 0
    assert main([*base, "commit"]) == 0, capsys.readouterr().out
    out = tmp_path / "screen.json"
    assert main([*base, "screen", str(out)]) == 0
    screen = json.loads(out.read_text(encoding="utf-8"))
    shown = [" ".join(o["about"]["does"]) for o in screen["options"]]
    assert len(shown) == 2 and all("You have rolled already" in s for s in shown)
    assert "Breathe Fire works: choose now (one or every)" in json.dumps(screen)
    capsys.readouterr()
    assert main([*base, "begin", "--option", "2"]) == 0
    assert "Ash Hound is burning" in capsys.readouterr().out
    with Database.open(db_path) as db:
        fight = db.load_state(db.latest_timeline() or "").fight
    assert fight is not None and fight.exchange == 1  # The first turn is still open until this one is saved.


def test_mf7_whom_a_foe_attacks_is_chosen_in_play(tmp_path: Path, capsys: Any) -> None:
    """D-216 "S9 as built": the choices of Pull the Strings name the foes on the page."""
    held = {"skill": "pull_the_strings", "rank": 1, "rarity": "rare"}
    bleeds = {"foe": "f1", "name": "Ash Hound", "condition": "bleeding", "exchanges": 5, "tag": "bleeding"}
    base, _ = _affinity_fight(tmp_path, ("skill_gained", held), during=(("condition_applied", bleeds),))
    assert main([*base, "begin", "I pull at its blood"]) == 0
    move = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "pull_the_strings"}
    capsys.readouterr()
    assert main([*base, "tool", "fight_move", json.dumps(move)]) == 0
    said = capsys.readouterr().out
    assert "the player chooses now" in said, said  # Seed 3 rolls clean.
    prose = tmp_path / "narration.md"
    prose.write_text("You close your hand.\n\n<<CHECK>>\n\nThe hound goes stiff.", "utf-8")
    assert main([*base, "narrate", str(prose)]) == 0, capsys.readouterr().out
    each = {"attack f2": "hit the other", "attack f1": "hit itself", "fall": "fall"}
    offers = [{"label": f"Make it {w}", "fight": {**move, "choice": c}} for c, w in each.items()]
    assert main([*base, "tool", "suggest_actions", json.dumps({"actions": offers})]) == 0
    assert main([*base, "commit"]) == 0, capsys.readouterr().out
    out = tmp_path / "screen.json"
    assert main([*base, "screen", str(out)]) == 0
    shown = out.read_text(encoding="utf-8")
    assert "Pull the Strings works: choose now (attack itself or attack Ash Hound or fall)" in shown
    capsys.readouterr()
    assert main([*base, "begin", "--option", "1"]) == 0
    assert "Ash Hound attacks Ash Hound" in capsys.readouterr().out


def test_mas5_a_clean_use_grows_the_affinity_in_play(tmp_path: Path, capsys: Any) -> None:
    """MA.S5 end to end: a clean Douse in a fight raises Water by its aptitude, and the save keeps it (J7)."""
    blocks: EventRecord = ("foe_turns", {"foe": "f1", "intent": "guard"})
    base, db_path = _affinity_fight(tmp_path, during=(blocks,))
    with Database.open(db_path) as db:
        before = db.load_state(db.latest_timeline() or "")
    start = before.affinity_start["tide"]
    assert main([*base, "begin", "I douse the hound"]) == 0
    move = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "y_douse"}
    capsys.readouterr()
    assert main([*base, "tool", "fight_move", json.dumps(move)]) == 0
    assert "Ash Hound is blocking" in capsys.readouterr().out  # So the player is asked first (MF11.S5b).
    assert main([*base, "go"]) == 0
    said = capsys.readouterr().out
    assert '"outcome": "triumph"' in said or '"outcome": "success"' in said, said  # Seed 3 rolls clean.
    prose = tmp_path / "narration.md"
    prose.write_text(
        "You call the water.\n\n<<CHECK>>\n\nThe hound staggers back, soaked and snarling.", "utf-8"
    )
    assert main([*base, "narrate", str(prose)]) == 0
    assert main([*base, "tool", "suggest_actions", FIGHT_SUGGEST]) == 0
    assert main([*base, "commit"]) == 0, capsys.readouterr().out
    with Database.open(db_path) as db:
        after = db.load_state(db.latest_timeline() or "")
    tenths = 10 * (100 + start * 2) // 100
    grown = 10 * after.affinity_values["tide"] + after.affinity_tenths["tide"]
    assert grown - 10 * before.affinity_values["tide"] == tenths
    assert after.affinity_grown == {"tide": tenths}


def test_mf_s5_a_turn_records_a_deed_and_the_page_shows_why(game: Game, tmp_path: Path) -> None:
    """D-167: tool, Ledger line, saved state and the People card, through the session commands."""
    game.aftermath()
    page = tmp_path / "screen.json"
    tam = {
        "name": "Tam",
        "role": "rifter",
        "tier": 1,
        "disposition": "wary",
        "why": "You left Tam on the stair",
    }
    lamp = {"npc": "Tam", "kind": "help", "deed": "You brought back the lamp", "how": "saw"}
    out = ""
    for move, prose, tool, args in (
        ("I go down to the water", "Tam sat on the wet step with a split lip.", "introduce_npc", tam),
        ("I carry the lamp back", "The light found a second face, and it was tired.", "remember_deed", lamp),
    ):
        game("begin", move)
        code, out = game.narrate(prose)
        assert code == 0 and "Prose accepted" in out, out
        code, out = game("tool", tool, json.dumps(args))
        assert code == 0, out
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        code, out = game("commit")
        assert code == 0, out
    assert "Tam thinks better of you: you brought back the lamp." in out
    assert game("screen", str(page))[0] == 0
    row = json.loads(page.read_text(encoding="utf-8"))["cast"][-1]
    assert row["disposition"] == "wary" and "trust" not in row  # A word, never the number.
    assert [(d["up"], d["text"]) for d in row["why"]] == [
        (True, "You brought back the lamp."),
        (False, "You left Tam on the stair."),
    ]
    assert game.state()[0].npcs[-1].trust == -20


def _with_tam(game: Game) -> None:
    """Tam is known and Trusted, saved as an earlier turn."""
    game.aftermath()
    state, _ = game.state()
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(state, rng, rules_for(WORLD), db.last_turn(tid) + 1)
        tam = {"name": "Tam", "role": "rifter", "tier": 1, "disposition": "friendly"}
        assert apply_tool(sim, "introduce_npc", tam).accepted
        sim.emit(
            "disposition_changed",
            {"id": sim.state.npcs[-1].id, "npc": "Tam", "from": "friendly", "to": "trusted"},
        )
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def _story(game: Game, said: str, prose: str, tool: str, args: dict[str, Any]) -> str:
    """One turn whose scribe makes one tool call; everything it printed."""
    code, out = game("begin", said)
    assert code == 0, out
    for step in (("tool", tool, json.dumps(args)), ("tool", "suggest_actions", SUGGEST), ("commit",)):
        if step[0] == "tool" and step[1] == tool:
            code, more = game.narrate(prose)
            assert "Prose accepted" in more, more
        code, more = game(*step)
        assert code == 0, more
        out += more
    return out


def test_mf_s6_story_text_never_on_the_page(game: Game, tmp_path: Path) -> None:
    """D-170: a companion's story step reaches the narrator's brief, and none of its words the page."""
    _with_tam(game)
    quiet = "Tam looked up from the rope and said nothing for a while."
    offer = {"npc": "Tam", "style": "shield", "cares": "the_weak", "cannot_stand": "lies"}
    _story(game, "I ask Tam to come along", quiet, "offer_companion", offer)
    assert game("companion", "yes")[0] == 0
    gone_by = {"span": "hours", "count": 1, "reason": "the road"}
    roads = (
        "The road south ran wet and empty under the alders.",
        "A heron lifted off the ditch and beat away west.",
        "Rain came in sideways, and they walked with their hoods pulled low.",
        "An old milestone leaned in the nettles with its letters worn away.",
        "Somebody had mended the footbridge with a barn door.",
        "Smoke stood over a farm on the hill, thin and straight.",
        "Tam found dry kindling under a fallen elm and grinned about it.",
        "The mud turned to gravel, and their boots began to crunch.",
        "Two sheep watched them from the middle of the track.",
        "Evening went slowly out of the sky behind the poplars.",
        "They made a small fire in the lee of a wall.",
    )
    for road in roads:  # `story_after_turns`, counted from the turn they joined.
        _story(game, "We take the road south", road, "advance_time", gone_by)
    state = game.state()[0]
    held = next(n for n in state.npcs if n.name == "Tam").story
    data = WORLD.data
    assert held is not None and data is not None
    told = next(s for s in data.companion_stories if s.id == held.id)
    screen = json.dumps(_screen(game, tmp_path), ensure_ascii=False)
    assert "Tam has something of their own to settle" in screen
    words = [t.format(name="Tam") for s in told.steps for t in (s.hook, s.way)]
    leaked = any(w in screen for w in words) or told.id in screen
    assert not leaked  # Booleans, so a failure prints no story.
    code, brief = game("begin", "I ask Tam what is wrong")
    flat = " ".join(brief.split())
    reads = (words[0] in flat, words[1] in flat, words[2] in flat)
    assert (code, reads) == (0, (True, True, False))


def test_mf_s6_a_companion_joins_fights_and_parts_through_the_session(game: Game, tmp_path: Path) -> None:
    """D-170: the offer waits for the player, the page shows them, an order rides with the next move."""
    _with_tam(game)
    asked = "Tam looked up from the rope and said nothing for a while."
    _story(
        game,
        "I ask Tam to come along",
        asked,
        "offer_companion",
        {"npc": "Tam", "style": "shield", "cares": "the_weak", "cannot_stand": "lies"},
    )
    assert [o["id"] for o in _screen(game, tmp_path)["offers"]] == ["companion:yes", "companion:no"]
    code, out = game("companion", "yes")
    assert code == 0 and "Tam travels with you" in out and "comes along with me" in out
    screen = _screen(game, tmp_path)
    assert screen["offers"] == [] and screen["cast"][0]["name"] == "Tam"
    assert screen["cast"][0]["companion"][1] == ["Shape", "Fit to fight"]
    assert game("companion", "strike")[0] == 1  # There is no fight to give an order in.
    hound = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
    brings = {"foes": [hound, hound], "reason": "they come"}
    met = "Two shapes the colour of soot came round the landing, low and quick."
    out = _story(game, "We go down the stair", met, "start_fight", brings)
    assert "Tam fights beside you, so there is one more foe" in out
    screen = _screen(game, tmp_path)
    assert [(b["name"], b["met"]) for b in screen["codex"]["bestiary"]] == [("Ash Hound", 2)]
    fight = screen["fight"]
    ally = fight["companion"]
    assert len(fight["foes"]) == 3 and (ally["name"], ally["hits_left"]) == ("Tam", 6)
    assert [(o["id"], o["on"]) for o in ally["orders"]] == [
        ("cover", True),
        ("strike", False),
        ("back", False),
    ]
    assert game("companion", "tend")[0] == 1  # A shield does not tend.
    code, out = game("begin", "I hold the stair", "--companion", "strike")
    assert code == 0, out
    held = game.state()[0].fight
    assert held is not None and held.ally is not None and held.ally.act == "strike"
    assert game("companion", "part")[0] == 1  # Not with a turn open.


def _becomes(game: Game, class_id: str) -> None:
    """The character is of another class, saved as an earlier turn."""
    state, _ = game.state()
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(state, rng, rules_for(WORLD), db.last_turn(tid) + 1)
        sim.emit("class_chosen", {"class_id": class_id})
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())
    assert (
        game("begin", "I wait")[0] == 0 and game("abandon")[0] == 0
    )  # Its skill offer comes, and waits (D-242).
    game.pick_class_skill()


def test_mf_s6c_a_beast_bonds_is_named_fights_and_waits_through_the_session(
    game: Game, tmp_path: Path
) -> None:
    """D-181: only the player answers and names it, and the page reads what the engine fills in."""
    _with_tam(game)
    _becomes(game, "wildkin")
    seen = "A lean shape sat down at the edge of the lamplight and did not leave."
    code, out = game("begin", "I look around the ferry house")
    assert code == 0 and "A beast may bond with the character" in out
    assert game("abandon")[0] == 0
    out = _story(game, "I hold out my hand", seen, "offer_beast", {"kind": "marsh wolf", "way": "hide"})
    assert "session beast yes" in out
    screen = _screen(game, tmp_path)
    assert [o["id"] for o in screen["offers"]] == ["beast:yes", "beast:no"] and screen["beast_naming"] is None
    code, out = game("beast", "yes")
    assert code == 0 and 'session begin "[The marsh wolf bonds with me' in out
    assert _screen(game, tmp_path)["beast_naming"]["kind"] == "marsh wolf"
    assert game("beast", "name", "Tam")[0] == 1
    code, out = game("beast", "name", "Old", "Bracken")
    assert code == 0 and "is now called Old Bracken" in out and "Next:" not in out
    screen = _screen(game, tmp_path)
    assert screen["beast_naming"] is None and screen["cast"][0]["name"] == "Old Bracken"
    assert screen["cast"][0]["beast"] == {"do": "wait", "label": "Let Old Bracken wait here"}
    assert game("beast", "call")[0] == 1
    assert game("beast", "wait")[0] == 0 and _screen(game, tmp_path)["cast"][0]["waiting"]
    assert game("beast", "call")[0] == 0
    assert game("beast", "trick", "quick")[0] == 1  # Nothing is earned yet.
    hound = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
    met = "Two shapes the colour of soot came round the landing, low and quick."
    _story(game, "We go down", met, "start_fight", {"foes": [hound, hound], "reason": "they come"})
    ally = _screen(game, tmp_path)["fight"]["companion"]
    assert (ally["name"], ally["hits_left"], ally["up"]) == ("Old Bracken", 4, []) and "trait" not in ally
    assert game("begin", "I hold the stair", "--ally-trait", "on")[0] == 1  # A Wildkin has none.
    assert game.state()[0].fight is not None


def test_mf_s6c_a_class_trait_goes_along_with_the_next_move(game: Game, tmp_path: Path) -> None:
    """D-181: Bulwark is a button on the companion's row, spent or refused together with a picked move."""
    _with_tam(game)
    _becomes(game, "warden")
    quiet = "Tam looked up from the rope and said nothing for a while."
    offer = {"npc": "Tam", "style": "shield", "cares": "the_weak", "cannot_stand": "lies"}
    _story(game, "I ask Tam to come along", quiet, "offer_companion", offer)
    assert game("companion", "yes")[0] == 0
    hound = {"name": "Ash Hound", "tier": 0, "threat": "standard", "person": True}
    met = "Two shapes the colour of soot came round the landing, low and quick."
    _story(game, "We go down", met, "start_fight", {"foes": [hound, hound], "reason": "they come"})
    trait = _screen(game, tmp_path)["fight"]["companion"]["trait"]
    assert (trait["label"], trait["on"]) == ("Bulwark", False)
    assert game("begin", "I look for a way past them")[0] == 0
    assert game.narrate("The stair held its breath, and so did the two shapes on it.")[0] == 0
    assert game("tool", "suggest_actions", FIGHT_SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    code, out = game("begin", "--option", "2", "--ally-trait", "on")
    held = game.state()[0].fight
    assert code == 0 and held is not None and held.ally is not None and not held.ally.guarded, out
    code, out = game.narrate("He set his weight to the rail.\n\n<<CHECK>>\n\nIt took the weight of it.")
    assert "Prose accepted" in out, out
    code, out = game("tool", "suggest_actions", SUGGEST)
    assert code == 0, out
    assert game("commit")[0] == 0
    held = game.state()[0].fight
    assert held is not None and held.ally is not None and held.ally.guarded
    code, out = game("begin", "I hold the stair", "--ally-trait", "off", "--companion", "strike")
    assert code == 0, out
    held = game.state()[0].fight
    assert held is not None and held.ally is not None
    assert not held.ally.guarded and held.ally.act == "strike"


def test_mf_s9_a_vow_is_sworn_read_and_given_up_through_the_session(game: Game, tmp_path: Path) -> None:
    """D-177: the player's typed words, the card, the Journal, and a price shown before anything changes."""
    _with_tam(game)
    said = "I vow to find who sold my sister"
    heard = "Tam looked up from the rope and said nothing for a while."
    vow = {"words": said, "kind": "rolls", "heard_by": "Tam"}
    out = _story(game, f'I put the cup down. "{said}."', heard, "propose_vow", vow)
    assert "The player's move swears something" in out and "session choose vow swear" in out
    screen = _screen(game, tmp_path)
    assert screen["vow_offer"]["vow"] == f"“{said}.”" and screen["vows"] == [] and screen["offers"] == []
    assert [c["id"] for c in screen["vow_offer"]["choices"]] == ["swear", "leave"]
    code, out = game("choose", "vow", "swear")
    assert code == 0 and "Vow sworn:" in out and "Next:" not in out, out
    screen = _screen(game, tmp_path)
    assert screen["vow_offer"] is None
    row = screen["vows"][0]
    assert (row["done"], row["of"], row["count"], row["heard"]) == (0, 4, "0 of 4", "Tam heard you swear it")
    assert game("choose", "vow", "swear")[0] == 1  # Nothing is waiting any more.
    code, out = game("begin", "I look around the ferry house")
    assert code == 0 and "The player's own vows" in out and "The player's move swears something" not in out
    assert game("abandon")[0] == 0
    code, out = game("vow", "drop", "1")
    assert code == 0 and "Tam trusts you less" in out and "Nothing has changed yet" in out
    assert len(game.state()[0].vows) == 1
    assert game("vow", "drop", "7")[0] == 1 and game("vow", "keep", "1")[0] == 1
    code, out = game("vow", "drop", "1", "yes")
    assert code == 0 and "Vow given up:" in out and "Tam thinks worse of you" in out, out
    state = game.state()[0]
    assert not state.vows and state.vow_shut and _screen(game, tmp_path)["vows"] == []


def test_mf2_s3_a_vow_is_finished_early_through_the_session(game: Game, tmp_path: Path) -> None:
    """D-190: the story does the deed, the page asks, and the player's next move makes the last roll."""
    _with_tam(game)
    said = "I vow to find who sold my sister"
    _story(game, f'"{said}."', "The rope creaked.", "propose_vow", {"words": said, "kind": "rolls"})
    assert game("choose", "vow", "swear")[0] == 0
    code, out = game("vow", "finish", "1")
    assert code == 1 and "deed is not done" in out
    end = {"vow": 1, "reason": "the seller owned to it"}
    out = _story(game, "I look over the ferry book", "The name was there.", "offer_vow_end", end)
    assert "The deed is done." in out and "vow finish" not in out  # No step passed yet, so no question.
    screen = _screen(game, tmp_path)
    assert screen["vow_offer"] is None and "Pass one step" in screen["vows"][0]["end"]
    code, out = game("vow", "finish", "1")
    assert code == 1 and "one step" in out
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        step = {"vow": 1, "words": said, "done": 1, "need": 4, "turn": db.last_turn(tid)}
        db.commit_events(tid, db.last_turn(tid) + 1, [("vow_progressed", step)], db.rng_state(tid))
    screen = _screen(game, tmp_path)
    assert screen["vow_offer"]["title"] == "Finish this vow now?" and screen["offers"] == []
    assert "session choose vow finish" in game("status")[1]
    code, out = game("choose", "vow", "carry")
    assert code == 0 and "carry on" in out, out
    code, out = game("vow", "finish", "1")
    assert code == 0 and "makes the last roll" in out, out
    code, out = game("begin", "I show the magistrate the page")
    assert code == 0 and "The player finishes it now" in out


def test_d194_create_takes_a_wild_rite(game: Any, tmp_path: Path) -> None:
    """A wild rite asks for no affinity, and one that was chosen leaves no character behind."""
    args = ["create", "--name", "Wren", "--people", "stonekin", "--origin", "toll_ferry_orphan"]
    wild = [*args, "--ruleset", "affinity", "--rite", "wild"]
    code, out = game(*wild, "--affinity", "iron")
    assert code != 0 and "a wild rite rolls every affinity" in out
    code, out = game(*wild)
    assert code == 0, out
    awake = len(re.findall(r"\(rank \d\)", out))
    assert awake == 3
    path = tmp_path / "screen.json"
    assert game("screen", str(path))[0] == 0
    room = json.loads(path.read_text(encoding="utf-8"))["affinity_room"]
    assert room == f"No other can wake until Tier {awake - 1}."


def test_mp3_s2_carry_chooses_the_two_paths_after_a_full_rest(game: Any, tmp_path: Path) -> None:
    """D-199: the step costs no turn, the sheet marks the two, and a fight's panel shows what they hold."""
    args = ["create", "--name", "Wren", "--people", "stonekin", "--origin", "toll_ferry_orphan"]
    assert game(*args, "--ruleset", "affinity", "--rite", "wild")[0] == 0
    learned = [
        ("skill_gained", {"skill": s, "rank": 1, "rarity": "common"})
        for s in ("stoop", "wind_catch", "slip_away")
    ]
    _record(game, *learned)
    code, out = game("carry", "hidden", "momentum")
    assert code == 1 and "at the end of a full rest" in out
    _record(game, ("own_swap_opened", {"turn": 0}))
    code, out = game("carry", "On the Wind", "moon")
    assert code == 1 and "no such path: moon; yours are Momentum, On the Wind, Hidden" in out
    code, out = game("carry", "On the Wind", "hidden")
    assert code == 0 and "Paths carried: On the Wind and Hidden" in out
    assert game.state()[0].own_carried == ["carried_marks", "hidden"]
    path = tmp_path / "screen.json"
    assert game("carry", "momentum", "hidden")[0] == 0  # By id, as the page sends them (D-203).
    assert game("screen", str(path))[0] == 0
    page = json.loads(path.read_text(encoding="utf-8"))["paths"]
    assert page["open"] and [r["id"] for r in page["list"] if r["carried"]] == ["momentum", "hidden"]
    assert game("carry", "On the Wind", "hidden")[0] == 0
    assert "Momentum (not carried)" in " ".join(re.sub("│", " ", game("sheet")[1]).split())


def test_d214_a_start_made_before_is_trimmed_and_a_town_teaches(game: Any, tmp_path: Path) -> None:
    """The next screen gives a character who has not begun the new start; after the opening, `learn` works."""
    args = ["create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan"]
    assert game(*args, "--ruleset", "affinity", "--seed", str(SEED))[0] == 0
    assert WORLD.data is not None
    kits = [i for a in game.state()[0].affinities for i in WORLD.data.affinity_kits[a]]
    kept = game.state()[0].skill_offers
    _record(
        game, *(("skill_gained", {"skill": s, "rank": 1, "rarity": "common", "kit": "tide"}) for s in kits)
    )
    with Database.open(game.db) as db, db.conn:  # As a save from before: its creation had no `one_start`.
        db.conn.execute("UPDATE event SET payload_json = REPLACE(payload_json, '\"one_start\"', '\"was\"')")
        db.conn.execute("DELETE FROM snapshot")
    assert not game.state()[0].one_start and set(kits) <= set(game.state()[0].skills)
    path = tmp_path / "screen.json"
    code, out = game("screen", str(path))
    assert code == 0 and "one skill for each affinity" in out, out
    state = game.state()[0]
    assert state.one_start and not set(kits) & set(state.skills) and state.skill_offers == kept
    assert "Pick your one starting skill" in path.read_text(encoding="utf-8")
    assert game("screen", str(path))[1].count("Start:") == 0  # Once.
    assert "come first" in game("learn", kits[0])[1]
    while (offers := game.state()[0].skill_offers) and offers[0]:
        assert game("choose", "skill", offers[0][0])[0] == 0
    assert game("choose", "profession", "hunter")[0] == 0
    assert game("choose", "talent", game.state()[0].talent_offers[0])[0] == 0
    assert "come first" in game("learn", kits[0])[1]  # Not before the opening.
    game.opening(create=False)
    code, out = game("learn", kits[0])
    assert code == 0 and "a lesson in Cinder Ford" in " ".join(out.split()), out
    state, turn = game.state()
    assert (state.skills[kits[0]], state.purse_cp, turn) == (1, 900, 1)
    assert "no town teaches" in " ".join(game("learn", "moon")[1].split())


def _record(game: Any, *events: Any) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid), list(events), db.rng_state(tid))


def test_session_says_what_answers_the_foes_once_their_next_moves_are_known_D_232(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _start_a_fight(game, tmp_path)
    monkeypatch.setattr(
        "pantheon.narrator.foe_moves.words", lambda state, _d: f"[Shown {state.fight.exchange}]"
    )
    assert (
        "[Shown" not in game("begin", "I set my feet")[1]
    )  # This turn's own moves are still to be answered.
    out = game("tool", "fight_move", json.dumps({"move": "guard", "stat": "agility"}))[1]
    assert "[Shown 2]" in out


def test_equipment_workshop_tap_saves_without_advancing_story(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(
            tid,
            db.last_turn(tid) + 1,
            [
                ("level_up", {"level": 2, "xp_spent": 0, "gains": {}, "free_points": 0}),  # The first star.
                *(
                    ("item_changed", {"item": key, "quantity": 1, "reason": "test"})
                    for key in ("dagger", "salvage")
                ),
            ],
            db.rng_state(tid),
        )
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    before = json.loads(page.read_text())
    star = next(a for a in before["workshop"]["dagger"][0]["actions"] if a["label"] == "Add a star")
    code, out = game("tap", f"Pantheon gear: tune {star['key']}")
    assert code == 0, out
    after = json.loads(page.read_text())
    assert after["turn"] == before["turn"] and after["version"] != before["version"]
    code, _ = game("tap", f"Pantheon gear: tune {star['key']}")  # The same button once more (F4).
    assert code and game.state()[0].finishes["dagger"][0].stars == 1
    assert after["workshop"]["dagger"][0]["stars"] == 1
    assert game.state()[0].finishes["dagger"][0].stars == 1
