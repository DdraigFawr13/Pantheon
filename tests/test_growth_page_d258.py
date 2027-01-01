"""Skills that grow (MF18.S7b, D-258), as the page and the steps in this chat play them: the offer waits
beside the move, goes along with one or alone, and a grown skill reaches the sheet and the terminal."""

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
from pantheon.world.loader import _growth_problems
from tests.engine.test_own import CANON, awake
from tests.test_session import FIGHT_SUGGEST, SUGGEST, Game, _start_a_fight
from tests.test_two_sends_d252 import feed, in_progress

SHOT = "cinder_shot"
PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def grown(game: Game, uses: int = 5) -> None:
    """The talking turn after the opening, with Cinder Shot held, used so often, and offered its first way."""
    game.aftermath()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
        sim = Simulation(db.load_state(tid), rng, CANON, db.last_turn(tid) + 1)
        assert not sim.state.old_growth
        sim.emit("skill_gained", {"skill": SHOT, "rank": 1, "rarity": "common"})
        for _ in range(uses):
            clean = {"skill": SHOT, "affinity": "flame", "form": "bolt", "clean": True}
            sim.emit("skill_resolved", clean)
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
    assert game.state()[0].skill_growth[SHOT].ways == [way.partition(":")[0]] and in_progress(game)


def test_d258_chosen_alone_it_takes_no_turn_and_unlocks_the_page(game: Game) -> None:
    grown(game)
    way = offered(game)["options"][1]["id"]
    before, turn = feed(game)["version"], game.state()[1]
    assert game("tap", f"Pantheon with: growth {way}; run: main")[0] == 0
    now = feed(game)
    assert game.state()[1] == turn and not in_progress(game) and now["version"] != before
    assert not [g for g in now["choice_groups"] if g["kind"] == "growth"]
    row = next(k for k in now["skill_list"] if k.get("grown"))
    assert row["grown"] and game.state()[0].growth_offer is None and SHOT in game.state()[0].skill_growth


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
    assert feed(game)["talent_naming"]["skill"] == SHOT
    before = feed(game)["version"]
    assert game("tap", f'Pantheon choose: skill_name "{SHOT}: Sun; 2"; run: main')[0] == 1
    assert "a skill's name is" in feed(game)["note"] and feed(game)["version"] != before
    before = feed(game)["version"]
    code, out = game("tap", f'Pantheon choose: skill_name "{SHOT}: Two Suns Rising"; run: main')
    assert code == 0, out
    assert game.state()[0].skill_growth[SHOT].name == "Two Suns Rising" and feed(game)["version"] != before


def test_eng07_what_a_way_asks_stands_on_the_page_and_changes_it_each_time(game: Game) -> None:
    """Rewrite It asks at once which way the skill has now; the answer, a wrong one too, unlocks the page."""
    grown(game)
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
    sim = awake(SHOT)
    sim.state.skill_clean_uses[SHOT] = 5
    out = Console(record=True, width=200)
    _player_choices(sim, lambda _: "1", out)
    assert len(sim.state.skill_growth[SHOT].ways) == 1
    assert "Cinder Shot grows: choose how" in out.export_text()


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
    assert nearest["Cinder Shot"] == "It grows after 1 more successful use."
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
