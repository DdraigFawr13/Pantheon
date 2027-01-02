"""Skills that grow (MF18.S7b, D-258), as the page and the steps in this chat play them: the offer waits
beside the move, goes along with one or alone, and a grown skill reaches the sheet and the terminal."""

import importlib
import json
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.engine import skill_growth
from pantheon.engine.legend_people import shut_tools
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from pantheon.ui.cli import compass
from pantheon.ui.cli.app import _player_choices
from pantheon.ui.cli.session import Session
from pantheon.world.loader import _growth_problems
from tests.engine.test_own import CANON, awake
from tests.test_session import FIGHT_SUGGEST, SUGGEST, Game, _start_a_fight
from tests.test_two_sends_d252 import feed, in_progress

SHOT = "cinder_shot"
BLADE = "mana_blade"  # It has ways to grow of its own (D-317).
PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _awake_start(game: Game) -> None:
    """`Game.aftermath` by the affinity rules, where the skills' own ways work."""
    who = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "3")
    assert game("create", *who, "--ruleset", "affinity")[0] == 0
    assert game("choose", "profession", "hunter")[0] == 0
    game.pick_class_skill()
    game.settle_talent()
    game.opening(create=False)
    assert game("begin", "[Narrate the aftermath.]")[0] == 0
    assert game.narrate("The stair was there to climb <<ODDS 3>>.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0


def grown(game: Game, uses: int = 5, skill: str = BLADE, *, offer: bool = True) -> None:
    """The talking turn after the opening, with this skill held, used so often, and offered its first way."""
    game._start("awake_start", 3, lambda: _awake_start(game))
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        assert not sim.state.old_growth
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
        for _ in range(uses):
            clean = {"skill": skill, "affinity": "arcane", "form": "strike", "clean": True}
            sim.emit("skill_resolved", clean)
        if offer:
            skill_growth.offer(sim)
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())


def offered(game: Game) -> dict[str, Any]:
    code, out = game("screen", str(game.db.with_name("screen.json")))
    assert code == 0, out
    return next(g for g in feed(game)["choice_groups"] if g["kind"] == "growth")


def test_d258_the_offer_waits_and_goes_along_with_a_move(game: Game) -> None:
    grown(game)
    code, out = game("start")
    assert code == 0 and "session choose growth" in out, out
    group = offered(game)
    assert group["waits"] and len(group["options"]) >= 3 and all(o["about"]["lead"] for o in group["options"])
    way = group["options"][0]["id"]
    code, out = game("tap", f"Pantheon move: I look around; with: growth {way}; run: main")
    assert code == 0, out
    assert game.state()[0].skill_growth[BLADE].ways == [way.partition(":")[0]] and in_progress(game)


def test_d258_chosen_alone_it_takes_no_turn_and_unlocks_the_page(game: Game) -> None:
    grown(game)
    way = offered(game)["options"][1]["id"]
    before, turn = feed(game)["version"], game.state()[1]
    assert game("tap", f"Pantheon with: growth {way}; run: main")[0] == 0
    now = feed(game)
    assert game.state()[1] == turn and not in_progress(game) and now["version"] != before
    assert not [g for g in now["choice_groups"] if g["kind"] == "growth"]
    row = next(k for k in now["skill_list"] if k.get("grown"))
    assert row["grown"] and game.state()[0].growth_offer is None and BLADE in game.state()[0].skill_growth


def test_d258_a_way_not_offered_is_refused_and_unlocks_the_page(game: Game) -> None:
    grown(game)
    before = (offered(game), feed(game)["version"])[1]
    assert game("tap", "Pantheon with: growth strike_back; run: main")[0] == 1
    assert feed(game)["note"] and feed(game)["version"] != before


def test_d258_a_skill_that_grew_twice_is_named_from_the_page(game: Game) -> None:
    grown(game, 15)
    for _ in range(2):
        way = offered(game)["options"][0]["id"]
        assert game("tap", f"Pantheon choose: growth {way}; run: main")[0] == 0
    assert feed(game)["talent_naming"]["skill"] == BLADE
    before = feed(game)["version"]
    assert game("tap", f'Pantheon choose: skill_name "{BLADE}: Sun; 2"; run: main')[0] == 1
    assert "a skill's name is" in feed(game)["note"] and feed(game)["version"] != before
    before = feed(game)["version"]
    code, out = game("tap", f'Pantheon choose: skill_name "{BLADE}: Two Suns Rising"; run: main')
    assert code == 0, out
    assert game.state()[0].skill_growth[BLADE].name == "Two Suns Rising" and feed(game)["version"] != before


def test_eng07_what_a_way_asks_stands_on_the_page_and_changes_it_each_time(game: Game) -> None:
    """Rewrite It asks at once which way the skill has now; the answer, a wrong one too, unlocks the page."""
    grown(game, skill=SHOT)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        # As if Cinder Shot had Arcane's way: what is tested is the page.
        had = [
            ("growth_chosen", {"skill": SHOT, "way": "rewrite_it"}),
            ("way_asks", {"skill": SHOT, "ask": "rewrite"}),
        ]
        db.commit_events(tid, db.last_turn(tid) + 1, had, db.rng_state(tid))
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        skill_growth.offer(sim)
        db.commit_events(tid, sim.turn, sim.events, sim.rng.state())
    group, before = offered(game), feed(game)["version"]
    assert "until your next full rest" in str(group) and "keep" in [o["id"] for o in group["options"]]
    assert game("tap", "Pantheon with: growth burning_ground; run: main")[0] == 1
    refused = feed(game)
    assert refused["note"] and refused["version"] != before
    code, out = game("tap", "Pantheon with: growth spare; run: main")
    assert code == 0, out
    state, now = game.state()[0], feed(game)
    assert state.skill_growth[SHOT].rewritten == "spare" and not state.way_asks
    assert now["version"] != refused["version"] and not in_progress(game)
    assert not [g for g in now["choice_groups"] if g["kind"] == "growth"]


def test_d258_the_terminal_asks_the_same_choice() -> None:
    sim = awake(BLADE)
    sim.state.skill_clean_uses[BLADE] = 5
    out = Console(record=True, width=200)
    _player_choices(sim, lambda _: "1", out)
    assert len(sim.state.skill_growth[BLADE].ways) == 1
    assert "Mana Blade grows: choose how" in out.export_text()


def test_d258_the_page_draws_what_the_engine_sends() -> None:
    for part in ('"growth"', "skill_name", "k.grown"):
        assert part in PAGE, part


def test_d258_ask_truth_opens_while_a_foe_owes_an_answer() -> None:
    state = awake().state
    assert "ask_truth" in shut_tools(state)
    owing = GameState.model_validate({**state.model_dump(), "spared": [{"name": "Tom", "day": state.day}]})
    assert "ask_truth" not in shut_tools(owing)


def test_wld02_a_way_names_a_known_affinity_and_gaps_that_are_filled() -> None:
    data = CANON.data
    assert data.skill_growth is not None and _growth_problems(data, set(data.affinities.all_named())) == []
    way = data.skill_growth.rows[0].model_copy(update={"affinity": "fudge", "text": "It does {much}."})
    broken = data.model_copy(
        update={"skill_growth": data.skill_growth.model_copy(update={"rows": (way, way)})}
    )
    assert len(_growth_problems(broken, set(data.affinities.all_named()))) == 8  # Two rows alike.


def test_d258_a_grown_use_is_offered_picked_and_saved(game: Game, tmp_path: Path) -> None:
    """The whole way: the choice on the page says what the small version does, a tap plays it, and the save
    keeps it."""
    _start_a_fight(game, tmp_path)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        held = [("skill_gained", {"skill": SHOT, "rank": 1, "rarity": "common"})]
        ways = [("growth_chosen", {"skill": SHOT, "way": way}) for way in ("half", "spare")]
        db.commit_events(tid, db.last_turn(tid) + 1, [*held, *ways], db.rng_state(tid))
    small = json.loads(FIGHT_SUGGEST)
    shot = {"move": "attack", "target": "f1", "stat": "intellect", "skill": SHOT}
    small["actions"][0]["fight"] |= shot | {"grown": {"small": True, "spare": True}}
    assert game("begin", "I raise a guard")[0] == 0
    guard = json.dumps({"move": "guard", "stat": "agility"})
    assert "Rejected" not in game("tool", "fight_move", guard)[1]
    assert game.narrate("Wren braced.\n<<CHECK>>\nThe hound circled.")[0] == 0
    code, out = game("tool", "suggest_actions", json.dumps(small))
    assert "Rejected" not in out, out
    assert game("commit")[0] == 0
    assert "Half Price" in str(feed(game)["options"][0]["about"]["does"])
    code, out = game("tap", f"Pantheon move: 1. {small['actions'][0]['label']}; run: main")
    assert code == 0, out
    assert game.narrate("Wren spat a small coal.\n<<CHECK>>\nThe hound shook itself.")[0] == 0
    over = feed(game)["fight"] is None
    assert "Rejected" not in game("tool", "suggest_actions", SUGGEST if over else FIGHT_SUGGEST)[1]
    assert game("commit")[0] == 0
    with Database.open(game.db) as db:
        used = [e["payload"] for e in db.events(tid) if e["type"] == "way_used" and e["payload"]]
        assert used == [{"skill": SHOT, "small": True, "spare": True}]
        whole = replay([(e["type"], e["payload"]) for e in db.events(tid)], GameState())
        assert whole == db.load_state(tid)


def test_d275_the_compass_counts_uses_and_puts_a_waiting_choice_first(game: Game) -> None:
    grown(game, uses=4)
    assert game("screen", str(game.db.with_name("screen.json")))[0] == 0
    way = feed(game)["compass"]
    nearest = {row["name"]: row["next"] for row in way["skills"]}
    assert nearest["Mana Blade"] == "It grows after 1 more successful use."
    assert way["gate"] and len(nearest) <= 3


def test_d275_the_compass_shows_a_waiting_choice_first(game: Game) -> None:
    grown(game)
    choice = offered(game)
    assert feed(game)["compass"]["skills"][0]["next"] == choice["title"]


def test_d275_the_compass_fits_the_path_and_ends_with_the_story() -> None:
    sim = awake("mana_blade")
    data, state = sim.rules.data, sim.state

    def gate() -> str:
        shown = compass.page(state, data, trial_open=False)
        assert shown
        return " ".join(shown["gate"])

    assert "Ascension Trial" in gate() and "more XP" in gate() and "next_tier" not in gate()
    state.level, state.xp = 10, 10**6
    assert gate() == "Your Ascension Trial is ready. Finish this fight or turn first."
    state.level, state.flags["unwritten_path"] = 0, True
    assert "Crossing" in gate() and "Trial" not in gate()
    for over in ("retired", "dead"):
        setattr(state, over, True)
        assert compass.page(state, data, trial_open=False) is None
        setattr(state, over, False)


def test_d325_the_script_lists_held_skills_without_ways(
    game: Game, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    script = importlib.import_module("waiting_ways")
    grown(game, 3, SHOT)
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        both = [("skill_gained", {"skill": BLADE, "rank": 1, "rarity": "common"})]
        db.commit_events(tid, db.last_turn(tid) + 1, both, db.rng_state(tid))
    capsys.readouterr()
    assert script.main([str(game.db)]) == 0
    said = capsys.readouterr().out
    assert "Cinder Shot: grows after 2 more uses" in said and "Mana Blade" not in said


def test_d325_a_growth_that_an_update_opened_is_dealt_between_turns(game: Game) -> None:
    """Its ways were written after the use that made it due."""
    grown(game, offer=False)
    code, out = game("status")
    assert code == 0 and "An offer was dealt" in out
    assert "An offer was dealt" not in game("status")[1]


@pytest.mark.parametrize(("skill", "named"), [(SHOT, "Cinder Shot"), (BLADE, "")])
def test_d325_a_finished_turn_says_which_new_skill_has_no_ways(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, skill: str, named: str
) -> None:
    game._start("awake_start", 3, lambda: _awake_start(game))
    assert game("begin", "I look around")[0] == 0

    def learns(self: Session, pending: Any, run: Any) -> None:
        run.sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})

    monkeypatch.setattr(Session, "day_first", learns)  # As if a call of this turn had taught it.
    prose, calls = tmp_path / "prose.md", tmp_path / "calls.json"
    prose.write_text("The stair was there to climb <<ODDS 3>>.", encoding="utf-8")
    calls.write_text(json.dumps([{"name": "suggest_actions", "args": json.loads(SUGGEST)}]), encoding="utf-8")
    code, out = game("finish", str(prose), str(calls))
    assert code == 0, out
    assert ("coordinator" in out) is bool(named) and named in out
