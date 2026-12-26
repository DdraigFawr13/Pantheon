"""D-227: a skill used outside a fight with no roll runs at once, where its preview used to crash, and a
weave's rule says what must be true of the foe."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.effects import rule_words
from pantheon.engine.preview import never_rolls
from pantheon.engine.talent_days import HOLD
from pantheon.engine.tools import USE
from pantheon.narrator.loop import take_turn
from pantheon.storage.db import Database, EventRecord
from tests.conftest import WORLD
from tests.engine.test_own import CANON, awake
from tests.narrator.test_loop import MockClient, call, tools
from tests.test_session import SUGGEST as SUGGESTED
from tests.test_session import Game, played_once

assert WORLD.data is not None
DATA = WORLD.data
EDGE = "x_runesmith_rune_of_edge"
RUNE = {"skill": EDGE, "purpose": "use", "target": "self", "stat": "resolve", "challenge_tier": 1}
CLIMB = {"stat": "agility", "difficulty": "hard", "challenge_tier": 1, "stakes": "the climb"}


def _begun(game: Game) -> None:
    made = ["--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan", "--seed", "1"]
    assert game("create", *made, "--ruleset", "affinity")[0] == 0
    assert game("choose", "profession", "hunter")[0] == 0
    while offers := game.state()[0].skill_offers:
        assert game("choose", "skill", offers[0][0])[0] == 0
    assert game("choose", "talent", game.state()[0].talent_offers[0])[0] == 0
    assert game("choose", "talent_name", "Salt Luck")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        gained: EventRecord = ("skill_gained", {"skill": EDGE, "rank": 1, "rarity": "common"})
        db.commit_events(tid, db.last_turn(tid) + 1, [gained], db.rng_state(tid))
    assert game("begin", "I draw the rune on my blade, then climb")[0] == 0


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    """Someone on the affinity rules who holds Edge Rune, with a turn begun."""
    game = Game(tmp_path, capsys)
    played_once(tmp_path, "edge rune", lambda: _begun(game))
    return game


def pending(game: Game) -> dict[str, Any]:
    found: dict[str, Any] = json.loads(game.db.with_name(f"{game.db.stem}.turn.json").read_text("utf-8"))
    return found


def test_a_use_with_no_roll_runs_at_once_and_the_turn_is_saved(game: Game, tmp_path: Path) -> None:
    code, out = game("tool", "cast", json.dumps(RUNE))
    assert code == 0 and "Preview:" not in out and '"status": "accepted"' in out
    assert pending(game)["preview"] is None
    assert game("screen", str(tmp_path / "screen.json"))[0] == 0
    assert game.narrate("The rune takes the light. The wall waits.")[0] == 0
    assert game("tool", "suggest_actions", SUGGESTED)[0] == 0
    assert game("commit")[0] == 0
    state = game.state()[0]
    assert [r["name"] for r in own.lasting(state, DATA)] == ["Edge Rune"] and state.checks_made == 0


def test_a_hard_check_after_a_use_still_waits_and_rolls_after_it(game: Game, tmp_path: Path) -> None:
    assert game("tool", "cast", json.dumps(RUNE))[0] == 0
    code, out = game("tool", "request_check", json.dumps(CLIMB))
    assert code == 0 and "Preview: Agility check, hard" in out and "check_resolved" not in out
    assert game("screen", str(tmp_path / "screen.json"))[0] == 0
    assert game("go")[0] == 0
    turn = pending(game)
    assert [c["name"] for c in turn["calls"]] == ["cast", "request_check"] and turn["chosen_check"] is None


def test_every_skill_used_with_no_roll_skips_the_preview_and_no_check_does() -> None:
    assert never_rolls(DATA, RUNE) and never_rolls(DATA, {**RUNE, "purpose": HOLD.capitalize()})
    assert not never_rolls(DATA, CLIMB) and USE not in {p.id for p in DATA.purposes}
    assert not any(never_rolls(DATA, {**RUNE, "purpose": p.id}) for p in DATA.purposes)


def test_the_api_loop_uses_it_and_the_hard_check_beside_it_waits() -> None:
    """The check used to be dropped unasked beside a spell with no roll; since D-240 it is previewed."""
    sim = awake(EDGE)
    both = tools(call("cast", **RUNE), call("request_check", **CLIMB))
    client = MockClient([both])
    done = take_turn(client, WORLD, CANON, sim.state, sim.rng.state(), [], "I draw it.", 1, locks={})
    assert done.preview is not None and done.preview["difficulty"] == "hard" and done.events == []
    assert done.first == [("cast", RUNE)] and done.state.mana < sim.state.mana


def test_a_weaves_rule_says_what_must_be_true_of_the_foe() -> None:
    said = {e.id: rule_words(e) for e in DATA.effects if e.affinity and not e.id.startswith("own_")}
    assert said["blood_feed"] == "Feed: heal 5 % per hit, if the foe is bleeding"
    assert said["light_smite"] == "Smite: +1 hit, if the foe's affinity is shadow or death"
    assert said["death_drain"] == "Drain: heal 5 % per hit"
    needs = {e.id for e in DATA.effects if e.id in said and e.params.get("when")}
    assert (
        said["storm_arc"] == "Arc: jumps to 1 more foe, if another foe has a condition"
    )  # As it runs (F32).
    assert said["flame_spread"] == "Spread: to 1 more foe, if the foe is burning"
    needs |= {"flame_spread"}
    assert len(needs) == 9 and needs == {i for i, words in said.items() if ", if the foe" in words}
