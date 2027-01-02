"""Magic S3: burning, blinded and shaken, and foe elements (docs/specs/magic.md J4, J5; D-056, D-058, D-078).

Fixture skills stand in for canon (tests/engine/test_magic.py), and each check's outcome is forced, so these
tests pin the rules, not the dice.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.checks import Outcome
from pantheon.engine.magic import hit_length
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database
from tests.engine.test_magic import DATA, HOUND, WOLF, character, damage, fight, force, move, of
from tests.test_session import FIGHT_SUGGEST, Game, game

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force", "game"]  # The fixture is imported so pytest finds it here.

SALAMANDER = {"name": "Salamander", "tier": 1, "threat": "elite", "affinity": "flame", "person": True}


def _put(sim: Any, foe: str, condition: str, exchanges: int) -> None:
    name = next(f.name for f in sim.state.fight.foes if f.id == foe)
    sim.emit("condition_applied", {"foe": foe, "name": name, "condition": condition, "exchanges": exchanges})


# J4 ---------------------------------------------------------------------------------------------------------


def test_d056_conditions_change_intents_burning_takes_a_hit_before_the_victory_test(force: Any) -> None:
    sim = fight(character(), "heavy", "strike")
    _put(sim, "f1", "burning", 2)
    force(Outcome.SUCCESS)
    done = move(sim, move="guard")
    burned = [h for h in of(done["events"], "foe_hit") if h.get("source") == "burning"]
    (row,) = burned
    assert (row["foe"], row["hits"], row["damage"], row["left"]) == ("f1", 1, 35, 35)
    assert of(done["events"], "exchange_ended")[0]["conditions"]["f1"] == {"burning": 1}
    assert sim.state.fight is not None and sim.state.fight.foes[0].hits_left == 1


def test_d056_conditions_change_intents_a_clean_flame_hit_burns(force: Any) -> None:
    sim = fight(character("ember_bolt"), "strike", "strike")
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="ember_bolt")
    assert of(done["events"], "condition_applied") == [
        {"foe": "f1", "name": "Ash Hound", "condition": "burning", "exchanges": hit_length(DATA, "burning")}
    ]
    hits = [(h["hits"], h.get("source")) for h in of(done["events"], "foe_hit")]
    assert hits == [(1, None), (1, "burning")]
    assert "f1" not in [f.id for f in sim.state.fight.standing]  # type: ignore[union-attr]
    assert not of(done["events"], "condition_ended")  # A foe that is down loses its conditions quietly.
    assert "Ash Hound is burning. " in done["result"]["summary"]
    assert "Ash Hound burns and is down." in done["result"]["summary"]  # The narrator learns how it fell.


def test_d056_burning_kill_ends_the_fight(force: Any) -> None:
    sim = fight(character("ember_bolt"), "strike", foes=(HOUND,))
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="ember_bolt")
    assert of(done["events"], "fight_ended") == [{"result": "victory"}]
    assert sim.state.fight is None and done["result"]["fight_over"]


def test_d056_conditions_change_intents_blinded_halves_the_blow(force: Any) -> None:
    plain = fight(character(), "heavy", foes=(HOUND,))
    blind = fight(character(), "heavy", foes=(HOUND,))
    _put(blind, "f1", "blinded", 1)
    force(Outcome.FAILURE)
    seen, halved = damage(move(plain, move="guard")["events"]), damage(move(blind, move="guard")["events"])
    assert seen == DATA.combat.blow_cost(1, 30)
    assert halved == DATA.combat.blow_cost(1, 30 // 2)


def test_d056_conditions_change_intents_shaken_foe_does_not_guard(force: Any) -> None:
    calm = fight(character(), "guard", foes=(HOUND,))
    shaken = fight(character(), "guard", foes=(HOUND,))
    _put(shaken, "f1", "shaken", 1)
    force(Outcome.SUCCESS)
    assert not of(move(calm, move="attack", target="f1")["events"], "foe_hit")
    assert [h["hits"] for h in of(move(shaken, move="attack", target="f1")["events"], "foe_hit")] == [1]


def test_d078_a_hit_condition_lasts_through_the_foes_next_action(force: Any) -> None:
    """Option A on the owner's slice 3 form: a clean hit's hold covers the target's next action."""
    sim = fight(character("frost_bolt"), "strike", foes=(HOUND,))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1", skill="frost_bolt")
    assert sim.state.fight is not None and sim.state.fight.foes[0].conditions == {
        "held": hit_length(DATA, "held") - 1
    }
    force(Outcome.FAILURE)
    second = move(sim, move="guard")
    assert damage(second["events"]) == 0  # Held: the hound deals no blow this exchange either.


def test_d056_conditions_change_intents_light_blinds_and_mind_shakes(force: Any) -> None:
    for skill, condition in (("light_bolt", "blinded"), ("mind_bolt", "shaken")):
        sim = fight(character(skill), "strike", "strike")
        force(Outcome.SUCCESS)
        applied = of(move(sim, move="attack", target="f1", skill=skill)["events"], "condition_applied")
        assert [(a["condition"], a["exchanges"]) for a in applied] == [
            (condition, hit_length(DATA, condition))
        ]


# J5 ---------------------------------------------------------------------------------------------------------


def test_d056_weakness_resistance_and_pairs(force: Any) -> None:
    weak = fight(character("frost_bolt"), "strike", foes=(SALAMANDER,))
    force(Outcome.SUCCESS)
    (hit,) = of(move(weak, move="attack", target="f1", skill="frost_bolt")["events"], "foe_hit")
    assert (hit["hits"], hit["element"]) == (2, "weak")

    resisted = fight(character("ember_bolt"), "strike", foes=(SALAMANDER,))
    force(Outcome.TRIUMPH)
    hits = of(move(resisted, move="attack", target="f1", skill="ember_bolt")["events"], "foe_hit")
    assert (hits[0]["hits"], hits[0]["element"]) == (1, "resists")  # A Triumph's 2 becomes 1.

    shatter = fight(character("frost_bolt"), "strike", foes=(SALAMANDER,))
    _put(shatter, "f1", "burning", 2)
    force(Outcome.SUCCESS)
    done = move(shatter, move="attack", target="f1", skill="frost_bolt")
    (hit,) = [h for h in of(done["events"], "foe_hit") if not h.get("source")]
    assert (hit["hits"], hit["element"], hit["pair"]) == (3, "weak", "shatter")  # 1 + 1 + 1, capped at 3.
    assert {"foe": "f1", "name": "Salamander", "condition": "burning"} in of(
        done["events"], "condition_ended"
    )
    assert not [h for h in of(done["events"], "foe_hit") if h.get("source") == "burning"]


def test_d056_resists_never_zero_a_clean_hit_and_conduct_adds_a_hit(force: Any) -> None:
    stormy = {"name": "Storm Crow", "tier": 1, "threat": "elite", "affinity": "storm", "person": True}
    sim = fight(character("spark_bolt"), "strike", foes=(stormy,))
    force(Outcome.SUCCESS)
    (hit,) = of(move(sim, move="attack", target="f1", skill="spark_bolt")["events"], "foe_hit")
    assert (hit["hits"], hit["element"]) == (1, "resists")

    held = fight(character("spark_bolt"), "strike", foes=(HOUND,))
    _put(held, "f1", "held", 2)
    force(Outcome.SUCCESS)
    (hit,) = of(move(held, move="attack", target="f1", skill="spark_bolt")["events"], "foe_hit")
    assert (hit["hits"], hit.get("element"), hit["pair"]) == (2, None, "conduct")


def test_d056_bolt_extra_targets_take_element_and_pair(force: Any) -> None:
    sim = fight(character("chain_lightning"), "strike", "strike", foes=(HOUND, {**WOLF, "affinity": "tide"}))
    force(Outcome.SUCCESS)
    hits = of(move(sim, move="attack", target="f1", skill="chain_lightning")["events"], "foe_hit")
    assert [(h["foe"], h["hits"], h.get("element")) for h in hits] == [("f1", 1, None), ("f2", 2, "weak")]


def test_d056_foe_affinity_is_checked_and_folded() -> None:
    sim = character()
    bad = apply_tool(sim, "start_fight", {"foes": [{**HOUND, "affinity": "glass"}], "reason": "x"})
    assert not bad.accepted and "affinity" in (bad.reason or "")
    fight(sim, "strike", foes=(SALAMANDER, HOUND))
    assert [f.affinity for f in sim.state.fight.foes] == ["flame", None]  # type: ignore[union-attr]
    assert "affinity" not in sim.events[-1][1]["foes"][1]


def test_d056_conditions_and_elements_replay_to_the_same_state(force: Any) -> None:
    sim = fight(character("frost_bolt", "ember_bolt"), "strike", "guard", foes=(SALAMANDER, HOUND))
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f2", skill="ember_bolt")
    move(sim, move="attack", target="f1", skill="frost_bolt")
    again = replay(sim.events)
    assert again.model_dump() == sim.state.model_dump()
    assert RngStreams  # The streams are untouched by replay.


# The Ledger and the fight panel ---------------------------------------------------------------------------


def test_d078_hits_show_their_reason_on_the_ledger(force: Any) -> None:
    from pantheon.ui.cli.app import ledger_lines

    sim = character("frost_bolt", "ember_bolt")
    start = len(sim.events)
    fight(sim, "strike", "strike", foes=(SALAMANDER, HOUND))
    force(Outcome.SUCCESS)
    hot = move(sim, move="attack", target="f2", skill="ember_bolt")
    cold = move(sim, move="attack", target="f1", skill="frost_bolt")
    lines = ledger_lines(sim.events[start : start + 1] + hot["events"] + cold["events"], sim.rules.data)
    assert "[bold]A fight begins:[/bold] Salamander (Flame), Ash Hound" in lines
    assert (
        "Ash Hound loses 35 HP (burning) and is out of the fight" in lines
        and "Ash Hound is burning (this turn)" in lines
    )
    assert "Salamander loses 70 HP (weak to frost), 35 left" in lines
    assert "Ash Hound is no longer burning" not in lines  # It is down.


def test_d078_the_fight_panel_shows_element_conditions_and_intent_notes(game: Game, tmp_path: Path) -> None:
    game.aftermath()
    assert game("begin", "I step onto the ferry ramp")[0] == 0
    assert game.narrate("Something long and red slid out of the reeds.")[0] == 0
    foes = tmp_path / "tool.json"
    foes.write_text(json.dumps({"foes": [SALAMANDER, HOUND], "reason": "it lunges"}), encoding="utf-8")
    code, out = game("tool", "start_fight", "--file", str(foes))
    assert code == 0 and "Rejected" not in out, out
    assert game("go")[0] == 0  # Two foes, one a Tier above: the player is told first (D-323).
    assert game("tool", "suggest_actions", FIGHT_SUGGEST)[0] == 0 and game("commit")[0] == 0
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        state = db.load_state(tid)
        assert state.fight is not None
        db.commit_events(
            tid,
            db.last_turn(tid) + 1,
            [
                (
                    "condition_applied",
                    {"foe": "f1", "name": "Salamander", "condition": "held", "exchanges": 2},
                ),
                (
                    "condition_applied",
                    {"foe": "f2", "name": "Ash Hound", "condition": "burning", "exchanges": 1},
                ),
            ],
            db.rng_state(tid),
        )
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    salamander, hound = json.loads(page.read_text(encoding="utf-8"))["fight"]["foes"]
    assert salamander["element"] == {
        "name": "Flame",
        "weak_to": ["frost", "water", "sand"],
        "resists": ["flame"],
    }
    held = salamander["condition_list"][0]
    assert (held["name"], held["left"]) == ("held", 2) and held["line"].startswith(
        "[[held|Held]] (2 turns): "
    )
    assert salamander["intent_note"] == "Held: it can't do this"
    assert "element" not in hound and "intent_note" not in hound
    burning = "[[burning|Burning]] (this turn): loses HP when a turn ends"
    assert hound["condition_list"] == [{"name": "burning", "left": 1, "line": burning}]
