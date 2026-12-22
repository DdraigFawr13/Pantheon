"""D-159: the five audit choices the owner approved (F17, F18, F19, F21; F22 is in test_saves_script.py)."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import _trial_result
from pantheon.storage.db import Database
from tests.engine.test_backlash import fixed_roll, overspent
from tests.engine.test_magic import DATA, HOUND, character, fight, force, move, of
from tests.engine.test_rare_kinds import _fx, _one, _same_on_replay
from tests.test_effects import BRUTE, _skill, armed, rules_with
from tests.test_session import CLIMB, SUGGEST, Game, game

__all__ = ["force", "game"]  # The fixtures are imported so pytest finds them here.

SCENE = "Wren set her fingers to the stone.\n\n<<CHECK>>\n\nShe looked down."


# F17: extra hits on a skill with no element.


def test_f17_eng02_extra_hits_land_on_a_skill_with_no_element(force: Any) -> None:
    rows = [e for e in DATA.effects if e.kind == "extra_hit"]
    plain = [s for s in DATA.skills if s.affinity is None and any(e.id in s.effects for e in rows)]
    assert plain  # Canon has skills of this kind.
    given = _skill("t_plain", "flame", "strike", ("own_x_marshal_charge",))
    plus = given.model_copy(update={"affinity": None, "pool": "stamina"})
    bare = plus.model_copy(update={"id": "t_bare", "effects": ()})
    landed = {}
    for skill in (plus, bare):
        sim = fight(character(skill.id, rules=rules_with(skill)), "strike", foes=(BRUTE,))
        force(Outcome.SUCCESS)
        hit = move(sim, move="attack", target="f1", skill=skill.id)
        landed[skill.id] = of(hit["events"], "foe_hit")[0]["hits"]
    assert landed["t_plain"] == landed["t_bare"] + 1


def test_f17_a_guard_that_stops_the_hit_stops_the_extra_hits_too(force: Any) -> None:
    skill = _skill("t_plain", "flame", "bolt", ("own_x_marshal_charge",))
    skill = skill.model_copy(update={"affinity": None, "pool": "stamina"})
    sim = fight(character("t_plain", rules=rules_with(skill)), "guard", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    assert of(move(sim, move="attack", target="f1", skill="t_plain")["events"], "foe_hit") == []


# F18: a one-exchange boost to the next attack or check.


@pytest.mark.parametrize("stat", ["attack", "check"])
def test_f18_eng02_a_one_exchange_boost_is_up_for_the_next_exchange_only(force: Any, stat: str) -> None:
    rules, skill = _one("ward", _fx("edge", "bonus", stat=stat, amount=20, exchanges=1))
    sim = fight(character(skill.id, rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill=skill.id)
    assert sim.state.fight is not None
    assert effects.bonus_of(sim.state.fight, stat) == [("Edge", 20)]
    move(armed(sim), move="guard", stat="vigor")
    assert effects.bonus_of(sim.state.fight, stat) == []
    _same_on_replay(sim)


def test_f18_other_spans_and_a_defence_boost_keep_their_length(force: Any) -> None:
    for params, after in (
        ({"stat": "defence", "amount": 20, "exchanges": 1}, 0),  # It already cut this exchange's blows.
        ({"stat": "attack", "amount": 20, "exchanges": 2}, 1),
    ):
        rules, skill = _one("ward", _fx("edge", "bonus", **params))
        sim = fight(character(skill.id, rules=rules), "strike", foes=(BRUTE,))
        force(Outcome.SUCCESS)
        move(sim, move="guard", skill=skill.id)
        assert sim.state.fight is not None
        assert sum(e.left for e in sim.state.fight.self_effects) == after


# F19: a Vigor Injury never takes the last HP.


def _hurt_to(sim: Simulation, hp: int) -> None:
    amount = sim.state.hp - hp
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "test", "reason": "x"})


def _breaking(sim: Simulation, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sim.rng, "choose_distinct", lambda *_: ("vigor",))
    _trial_result(sim, "breaking", {})


@pytest.mark.parametrize(("before", "after"), [(1, 1), (20, 1), (21, 1), (22, 2)])
def test_f19_eng02_a_vigor_injury_leaves_at_least_1_hp(
    monkeypatch: pytest.MonkeyPatch, before: int, after: int
) -> None:
    sim = character()
    _hurt_to(sim, before)
    _breaking(sim, monkeypatch)
    assert sim.state.hp == after and sim.state.injuries[-1].amount == 10
    assert not sim.state.downed
    _same_on_replay(sim)


def test_f19_an_overspent_skills_injury_in_a_fight_leaves_1_hp(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim = fight(character("spark_bolt"), "guard", foes=(HOUND,))
    _hurt_to(sim, 5)
    overspent(sim, "mana", 5, 20)
    fixed_roll(monkeypatch, sim, 30)
    monkeypatch.setattr(sim.rng, "choose_distinct", lambda *_: ("vigor",))
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1", skill="spark_bolt", overspend=True)
    assert of(done["events"], "injury_gained")[0]["stat"] == "vigor"
    assert sim.state.hp == 1 and not sim.state.downed


def test_f19_the_downed_stay_at_0_and_an_older_save_folds_as_it_did(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = character()
    _hurt_to(sim, 0)
    _breaking(sim, monkeypatch)
    assert sim.state.hp == 0 and "hp_floor" not in sim.events[-2][1]
    old = character()
    _hurt_to(old, 5)
    old.emit("injury_gained", {"stat": "vigor", "amount": 10, "reason": "an old save"})
    assert replay(old.events).hp == 0


def test_f19_the_last_vigor_with_no_level_keeps_room_for_1_hp(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = character()
    sim.state.level = sim.state.renown = 0
    sim.state.stats["vigor"] = 8
    _hurt_to(sim, 5)
    _breaking(sim, monkeypatch)
    assert (sim.state.stats["vigor"], sim.state.max_hp, sim.state.hp) == (1, 2, 1)


# F21: a roll the player has seen stands.


def _roll(text: str) -> dict[str, Any]:
    return dict(json.loads(text.split("Engine check: ")[1].split("\n")[0]))


def _logged(game: Game) -> list[dict[str, Any]]:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        return [e["payload"] for e in db.events(tid) if e["type"] == "check_resolved"]


def test_f21_nar08_backing_off_after_the_roll_keeps_the_roll(game: Game) -> None:
    game.started()
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    seen = _roll(game("go")[1])
    code, out = game("abandon")
    assert code == 0 and "The roll stands" in out and _roll(out) == seen
    code, out = game("begin", "I look for a ladder instead")
    assert code == 1 and "in progress" in out  # No second try with new words.
    assert game.narrate(SCENE)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert [c["outcome"] for c in _logged(game)] == [seen["outcome"]]


def test_f21_a_broken_turn_starts_again_from_its_roll(game: Game) -> None:
    """The way out: the prose, the scribe's calls and the refusals go; the dice do not."""
    game.started()
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    seen = _roll(game("go")[1])
    assert game.narrate(SCENE)[0] == 0
    assert game("tool", "grant_xp", json.dumps({"kind": "minor", "reason": "the climb"}))[0] == 0
    for _ in range(3):
        game("tool", "suggest_actions", "{not json")
    assert "is dropped for this turn" in game("tool", "suggest_actions", SUGGEST)[1]
    assert _roll(game("abandon")[1]) == seen
    pending = json.loads(game.db.with_name("game.turn.json").read_text(encoding="utf-8"))
    assert (pending["narration"], pending["calls"], pending["dropped"]) == (None, [], [])
    assert game.narrate(SCENE)[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    assert game("commit")[0] == 0
    assert len(_logged(game)) == 1


def test_f21_a_preview_a_talking_turn_and_a_lost_turn_can_be_dropped(game: Game) -> None:
    game.started()
    turn_file: Path = game.db.with_name("game.turn.json")
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    assert "dropped" in game("abandon")[1] and not turn_file.exists()  # Seen, not rolled.
    game("begin", "I wave to the ferryman")
    assert game.narrate("The ferryman waved back.")[0] == 0
    assert "dropped" in game("abandon")[1] and not turn_file.exists()
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    game("go")
    pending = json.loads(turn_file.read_text(encoding="utf-8"))
    turn_file.write_text(json.dumps({**pending, "turn": 9}), encoding="utf-8")  # The save moved on.
    assert "dropped" in game("abandon")[1] and not turn_file.exists()
    turn_file.write_text("{half", encoding="utf-8")
    assert "dropped" in game("abandon")[1] and not turn_file.exists()


def test_f21_a_refused_finish_keeps_the_roll_too(game: Game, tmp_path: Path) -> None:
    """`session finish` (D-160) leaves the turn open when it refuses; backing off still keeps the dice."""
    game.started()
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    seen = _roll(game("go")[1])
    game.prose.write_text(SCENE, encoding="utf-8")
    calls = tmp_path / "calls.json"
    calls.write_text(json.dumps([{"name": "suggest_actions", "args": {"actions": []}}]), encoding="utf-8")
    assert "Nothing was committed" in game("finish", str(game.prose), str(calls))[1]
    assert _roll(game("abandon")[1]) == seen
    calls.write_text(json.dumps([{"name": "suggest_actions", "args": json.loads(SUGGEST)}]), encoding="utf-8")
    assert game("finish", str(game.prose), str(calls))[0] == 0
    assert [c["outcome"] for c in _logged(game)] == [seen["outcome"]]
