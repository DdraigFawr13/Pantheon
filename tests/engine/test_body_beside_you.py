"""A body beside you: the eight skills of MP2.S11 (docs/specs/play-types-2.md, Part B, rule 7; D-198), and
the shade of a Talent (D-197), which goes before it.

The canon skills are used as they are; each check's outcome is forced, so the tests pin the rule, not
the dice.
"""

from typing import Any

import pytest

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange
from pantheon.engine.state import Body, GameState, Shell, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.engine import one_talent
from tests.engine.test_answers_and_ties import foes, left, lines, ward_as_shown
from tests.engine.test_companion import WOLF, battle, rig
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import hit, no, stood, ward
from tests.engine.test_play_types_2 import pair, put, taken
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held as talented
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "lightning_rod": "storm", "blow_up_the_rod": "storm", "stone_golem": "stone", "repair_golem": "stone",
    "call_a_wolf": "beast", "hunt_together": "beast", "raise_the_dead": "death", "corpse_burst": "death",
}  # fmt: skip
RAISED = {"lightning_rod": ("rod", 2, 2), "stone_golem": ("golem", 3, 0), "call_a_wolf": ("wolf", 2, 3),
          "raise_the_dead": ("risen corpse", 2, 2)}  # fmt: skip


def body(sim: Simulation) -> Body | None:
    assert sim.state.fight is not None
    return sim.state.fight.body


def blows(sim: Simulation) -> int:
    up = body(sim)
    return up.blows if up is not None else 0


def beside(sim: Simulation, skill: str, blows: int | None = None) -> Simulation:
    """The skill's body stands, as if raised in this exchange, with that many blows left."""
    name, most, every = RAISED[skill]
    assert sim.state.fight is not None
    up = Body(effect=f"own_{skill}", name=name, blows=most, max=most, every=every)
    up.blows, up.since = most if blows is None else blows, sim.state.fight.exchange
    sim.emit("body_changed", {"body": up.model_dump(), "tag": "set by the test"})
    return sim


def fallen(sim: Simulation) -> Simulation:
    """A foe that has fallen lies in the fight."""
    assert sim.state.fight is not None
    first = sim.state.fight.foes[0]
    down = first.model_copy(update={"id": "f9", "name": "Fallen", "hp": 0}, deep=True)
    sim.state.fight.foes.append(down)
    return sim


def bites(done: dict[str, Any]) -> list[tuple[str, int]]:
    return [(p["foe"], p["hits"]) for p in of(done["events"], "foe_hit") if p.get("source") == effects.BODY]


def swing(sim: Simulation, intent: str = "strike") -> dict[str, Any]:
    """An exchange in which the character's own attack misses."""
    sim.state.wounds = 0
    return move(armed(sim, intent), move="attack", target="f1")


# Taking blows ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("skill", "name", "most"), [(s, n, b) for s, (n, b, _) in RAISED.items()])
def test_a_body_takes_the_first_blow_each_turn_until_it_falls(
    skill: str, name: str, most: int, force: Any
) -> None:
    force(Outcome.FAILURE)
    sim = fallen(stood(skill))
    done = ward(sim, skill)  # It is there for the blow of the turn it is raised in.
    assert damage(done["events"]) == 0 and blows(sim) == most - 1
    for n in range(most - 2, -1, -1):
        done = swing(sim, "heavy")  # A heavy blow is one blow.
        assert damage(done["events"]) == 0 and blows(sim) == n
    assert body(sim) is None
    assert (
        f"Your {name} takes Titan's blow and falls. No blow lands on the character."
        in done["result"]["summary"]
    )
    assert f"Your {name} takes Titan's blow and falls" in lines(done)
    assert damage(swing(sim)["events"]) > 0


def test_it_takes_one_blow_a_turn_the_first_in_order(force: Any) -> None:
    force(Outcome.FAILURE)
    alone = damage(swing(foes(pair("stone_golem"), 30))["events"])
    sim = beside(foes(pair("stone_golem"), 30, 30, 30, intents=("guard", "strike", "strike")), "stone_golem")
    sim.state.wounds = 0
    done = move(sim, move="attack", target="f1")
    assert damage(done["events"]) == alone and blows(sim) == 2
    assert "Your golem takes Birch's blow and can take 2 more blows." in done["result"]["summary"]


def test_a_blow_that_would_not_land_does_not_wear_it(force: Any) -> None:
    """A guard that stops everything, a dodge, a parry, a held foe and a foe that shows no blow."""
    sim = beside(stood("stone_golem", "heavy_parry", "unseen"), "stone_golem")
    force(Outcome.SUCCESS)
    swung = move(armed(sim), move="guard", skill="heavy_parry")
    assert swung["result"]["block_percent"] >= 100 and blows(sim) == 3
    sim.state.cooldowns.clear()
    force(Outcome.FAILURE)
    ward_as_shown(armed(sim, "heavy"), "heavy_parry")
    assert blows(sim) == 3
    assert effects.slipping(sim.state.fight) is None  # type: ignore[arg-type]
    slip = {"effect": "wind_slip", "name": "Slip", "kind": "slip", "left": 1, "params": {"blows": 1}}
    sim.emit("self_effect_applied", {**slip, "tag": ""})
    assert "the blows slide off" in swing(sim)["result"]["summary"] and blows(sim) == 3
    put(sim, "held", 1)
    swing(sim)
    swing(sim, "guard")
    assert blows(sim) == 3


def test_a_guard_whose_body_took_the_blow_did_not_stop_it(force: Any) -> None:
    """A `riposte` Talent waits for a guard that stops every blow."""
    ready = []
    for outcome in (Outcome.SUCCESS, Outcome.FAILURE):
        sim = fight(talented("turned_edge", "stone_golem"), "strike", foes=(HOUND,))
        force(outcome)
        assert damage(move(sim, move="guard", skill="stone_golem")["events"]) == 0
        assert sim.state.fight is not None
        ready.append(one_talent.mark(sim.state).riposte)
    assert ready == [True, False]


# Before it, and after it -----------------------------------------------------------------------------------


def test_a_shade_goes_first_then_the_body_then_the_companion(force: Any) -> None:
    sim = beside(battle("shield", WOLF, WOLF), "stone_golem")
    rig(sim, 1)  # Every blow that reaches Tam is drawn.
    sim.emit("shade_raised", {"name": "Mine"})
    force(Outcome.FAILURE)
    done = swing(sim)  # Three wolves: one more foe comes with a companion.
    order = [t for t, _ in done["events"] if t in ("shade_struck", "body_changed", "companion_hit")]
    assert order == ["shade_struck", "body_changed", "companion_hit"]
    assert blows(sim) == 2 and damage(done["events"]) == 0


def test_a_shade_takes_the_next_blow_before_a_companion_can(force: Any) -> None:
    """D-197: the shade takes the next blow. It used to wait behind the companion, who was hurt for it."""
    sim = battle("shield", WOLF)
    rig(sim, 1)
    assert sim.state.fight is not None
    sim.state.fight.foes[1:] = []
    sim.emit("shade_raised", {"name": "Mine"})
    force(Outcome.FAILURE)
    done = swing(sim)
    assert of(done["events"], "companion_hit") == [] and len(of(done["events"], "shade_struck")) == 1
    assert sim.state.fight.shades == 0
    assert of(swing(sim)["events"], "companion_hit")  # The one after is the companion's again.


def test_it_is_no_companion(force: Any) -> None:
    sim = beside(stood("call_a_wolf"), "call_a_wolf")
    assert sim.state.fight is not None and sim.state.fight.ally is None
    assert not apply_tool(sim, "companion_order", {"act": "strike"}).accepted
    assert "you have no" not in skill_words(sim.state, DATA, "hunt_together")


# Striking --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", ["lightning_rod", "call_a_wolf", "raise_the_dead"])
def test_it_strikes_every_second_or_third_turn(skill: str, force: Any) -> None:
    force(Outcome.FAILURE)
    sim = fallen(foes(pair(skill), 9, 9))
    move(sim, move="guard", skill=skill)  # Its first turn is the one it is raised in.
    found = [bites(swing(sim, "guard")) for _ in range(5)]
    every = RAISED[skill][2]
    assert found == [[("f1", 1)] if turn % every == 0 else [] for turn in range(2, 7)]
    up = body(sim)
    assert up is not None and up.blows == up.max  # Nothing struck, so nothing wore it.


def test_a_golem_never_strikes(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("stone_golem"), "stone_golem")
    assert [bites(swing(sim, "guard")) for _ in range(4)] == [[]] * 4


def test_its_strike_passes_a_guard_and_can_end_the_fight(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("call_a_wolf", hits=1), "call_a_wolf")
    swing(sim, "guard")
    swing(sim, "guard")
    put(sim, "lulled", 5)
    xp = sim.state.xp
    done = swing(sim, "guard")
    assert "Titan is down." in done["result"]["summary"] and done["result"]["fight_over"]
    assert "Titan loses 35 HP (your wolf) and is out of the fight" in lines(done)
    assert sim.state.fight is None and sim.state.xp > xp


def test_a_body_that_falls_strikes_no_more(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("call_a_wolf"), "call_a_wolf")
    swing(sim, "guard")
    swing(sim)
    assert bites(swing(sim)) == [] and body(sim) is None


def test_it_has_no_one_to_strike_while_the_only_foe_is_away(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("call_a_wolf"), "call_a_wolf")
    swing(sim, "guard")
    swing(sim, "guard")
    put(sim, "away", 2)
    done = move(armed(sim), move="guard")
    assert bites(done) == [] and blows(sim) == 2


def test_it_holds_back_while_you_talk_a_foe_down(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("call_a_wolf"), "call_a_wolf")
    swing(sim, "guard")
    swing(sim, "guard")
    assert bites(move(armed(sim, "guard"), move="settle", target="f1", stat="presence")) == []


def test_it_fights_on_over_a_character_who_is_down(force: Any) -> None:
    sim = beside(stood("call_a_wolf"), "call_a_wolf")
    force(Outcome.FAILURE)
    swing(sim, "guard")
    swing(sim, "guard")
    sim.state.wounds = sim.state.max_hp
    sim.state.downed = True
    since = len(sim.events)
    said = downed_exchange(sim)["summary"]
    assert bites({"events": sim.events[since:]}) == [("f1", 1)] and "from your wolf" in said


# One at a time ---------------------------------------------------------------------------------------------


def test_another_body_takes_its_place(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("stone_golem", "lightning_rod"), "stone_golem")
    rule = move_rule(sim.state, DATA, {"move": "guard", "skill": "lightning_rod", "stat": "vigor"})
    assert "your golem is gone" in rule
    done = move(armed(sim, "guard"), move="guard", skill="lightning_rod")
    up = body(sim)
    assert up is not None and up.name == "rod"
    assert "Your golem is gone. Lightning Rod: a rod stands beside you" in done["result"]["summary"]


def test_the_same_skill_makes_it_whole_and_keeps_its_turns(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("call_a_wolf"), "call_a_wolf", blows=1)
    done = move(armed(sim, "guard"), move="guard", skill="call_a_wolf")
    assert blows(sim) == 2 and "Your wolf is whole again" in done["result"]["summary"]
    swing(sim, "guard")
    sim.state.cooldowns.clear()
    done = move(armed(sim, "guard"), move="guard", skill="call_a_wolf")
    assert bites(done) == [("f1", 1)] and "Your wolf stands as it was." in done["result"]["summary"]
    assert of(done["events"], "body_changed") == []


def test_the_dead_rise_only_once_a_foe_has_fallen(force: Any) -> None:
    sim = pair("raise_the_dead")
    assert "no foe has fallen yet" in no(sim, move="guard", skill="raise_the_dead")
    assert sim.state.fight is not None
    sim.state.fight.foes[1].hits_left, sim.state.fight.foes[1].settled = 0, True
    assert "no foe has fallen yet" in no(sim, move="guard", skill="raise_the_dead")  # Talked down, not dead.
    sim.state.fight.foes[1].settled = False
    force(Outcome.SUCCESS)
    move(sim, move="guard", skill="raise_the_dead")
    assert body(sim) is not None


# Mending it, and giving it up ------------------------------------------------------------------------------


def test_a_golem_is_repaired_before_the_blow(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = beside(stood("repair_golem"), "stone_golem", blows=1)
    done = move(armed(sim), move="guard", skill="repair_golem")
    assert blows(sim) == 1 and "Repair Golem: your golem takes 2 more blows." in done["result"]["summary"]
    move(armed(sim, "guard"), move="guard", skill="repair_golem")
    move(armed(sim, "guard"), move="guard", skill="repair_golem")
    assert blows(sim) == 3
    done = move(armed(sim, "guard"), move="guard", skill="repair_golem")
    assert blows(sim) == 3 and "your golem is whole" in done["result"]["summary"]
    (row,) = (e for e in DATA.effects if e.id == "own_repair_golem")
    twice = effects.Active(row, {**row.params, "blows": 2, "noun": "golem"})  # As an Overdrive makes it.
    effects._mend_body(beside(sim, "stone_golem", blows=2), twice)
    assert blows(sim) == 3
    bare = beside(stood("repair_golem"), "call_a_wolf", blows=1)
    done = move(armed(bare, "guard"), move="guard", skill="repair_golem")  # A wolf is no golem.
    assert blows(bare) == 1 and "you have no golem to mend" in done["result"]["summary"]


@pytest.mark.parametrize(
    ("hits", "intent", "outcome", "took", "kept"),
    [
        (30, "strike", Outcome.SUCCESS, 3, False),
        (1, "strike", Outcome.SUCCESS, 1, True),  # The hit alone fells it.
        (30, "guard", Outcome.SUCCESS, 0, True),  # Its guard stopped the hit.
        (30, "strike", Outcome.FAILURE, 0, True),
    ],
    ids=["blown up", "not needed", "guarded", "missed"],
)
def test_the_rod_blows_up_for_two_more(
    hits: int, intent: str, outcome: Outcome, took: int, kept: bool, force: Any
) -> None:
    sim = beside(foes(pair("blow_up_the_rod"), 30, 9), "lightning_rod")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = hits
    armed(sim, intent)
    sim.state.fight.foes[1].intent = "guard"
    rule = move_rule(
        sim.state, DATA, {"move": "attack", "skill": "blow_up_the_rod", "stat": "agility", "target": "f1"}
    )
    force(outcome)
    done = hit(sim, "blow_up_the_rod")
    gone = "gives up your rod" in done["result"]["summary"]
    assert taken(done) == took and gone != kept
    if outcome is Outcome.SUCCESS:
        assert (
            "A success now keeps your rod." if kept else "A success now gives up your rod: 70 more HP."
        ) in (rule)


def test_only_its_own_body_is_given_up(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = beside(stood("blow_up_the_rod"), "call_a_wolf")
    rule = move_rule(
        sim.state, DATA, {"move": "attack", "skill": "blow_up_the_rod", "stat": "agility", "target": "f1"}
    )
    assert "You have no rod to give up." in rule
    assert taken(hit(sim, "blow_up_the_rod")) == 1 and blows(sim) == 2


def test_a_burst_corpse_costs_every_other_foe(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = beside(foes(pair("corpse_burst"), 30, 30, 1, 30), "raise_the_dead")
    put(sim, "away", 2, "f4")
    armed(sim, "strike")
    done = hit(sim, "corpse_burst")  # An Uncommon Bolt reaches Birch too.
    assert left(sim) == [29, 28, 0, 30] and body(sim) is None
    assert "Cedar is down." in done["result"]["summary"]
    assert "Cedar loses 35 HP (Corpse Burst) and is out of the fight" in lines(done)
    alone = beside(stood("corpse_burst"), "raise_the_dead")
    assert taken(hit(armed(alone, "strike"), "corpse_burst")) == 1 and body(alone) is not None


def test_a_burst_goes_through_no_tie(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = foes(pair("tie_together", "corpse_burst"), 30, 30, 30)
    move(armed(sim, "strike"), move="attack", target="f2", skill="tie_together")
    assert effects.tied(sim.state.fight)
    beside(sim, "raise_the_dead")
    fight_now = sim.state.fight
    assert fight_now is not None
    knot, before = [f.id for f in effects.tied(fight_now)], left(sim)
    (free,) = {"f1", "f2", "f3"} - set(knot)
    armed(sim, "strike")
    for foe in fight_now.standing:
        foe.intent = "strike" if foe.id == free else "guard"  # So the bolt itself reaches no tied foe.
    done = move(sim, move="attack", target=free, skill="corpse_burst")
    assert [p for p in of(done["events"], "foe_hit") if p.get("source") == "tie"] == []
    assert [b - a for b, a in zip(before, left(sim), strict=True)] == [1, 1, 1]


def test_the_pack_hunts_together_only_with_its_wolf(force: Any) -> None:
    force(Outcome.SUCCESS)
    assert taken(hit(stood("hunt_together"), "hunt_together")) == 2  # An Uncommon Strike's 2.
    sim = beside(stood("hunt_together"), "call_a_wolf")
    assert taken(hit(armed(sim, "strike"), "hunt_together")) == 3
    assert taken(hit(beside(stood("hunt_together"), "stone_golem"), "hunt_together")) == 2


# Words, saves and data -------------------------------------------------------------------------------------


def test_the_panel_and_the_skills_say_what_it_does() -> None:
    sim = beside(stood(), "call_a_wolf", blows=1)
    assert _panel(sim.state)["effects"] == ["Your wolf: takes 1 more blow"]
    state = character(rules=CANON).state
    for skill, says in {
        "lightning_rod": "Lightning Rod: a rod takes the first blow each turn, 2 in all, and strikes every "
        "second turn on you when cast",
        "blow_up_the_rod": "Blow Up the Rod: +2 hits if you give up your rod on a clean hit",
        "stone_golem": "Stone Golem: a golem takes the first blow each turn, 3 in all on you",
        "repair_golem": "Repair Golem: your golem can take 1 more blow, to 3",
        "hunt_together": "Hunt Together: +1 hit on a clean hit, if your wolf stands",
        "corpse_burst": "Corpse Burst: every other foe loses 1 hit if you give up your risen corpse",
    }.items():
        assert says in skill_words(state, DATA, skill), skill_words(state, DATA, skill)


def test_a_saved_fight_replays_and_the_body_ends_with_it(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = pair("lightning_rod")
    move(armed(sim), move="guard", skill="lightning_rod")
    folded = replay(sim.events)
    assert folded.fight is not None and folded.fight.body == body(sim) is not None
    apply_tool(sim, "end_fight", {"reason": "they break off"})
    fight(sim, "strike", foes=(HOUND,))
    assert body(sim) is None


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S11 has no body in it, and goes on the same."""
    sim = stood("dig_in")
    force(Outcome.FAILURE)
    saved = sim.state.model_dump()
    del saved["fight"]["body"]
    assert GameState.model_validate(saved) == sim.state
    done = hit(armed(sim))
    assert of(done["events"], "body_changed") == [] and damage(done["events"]) > 0


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_stone_golem", {"blows": 0}, "a body has a name, takes 1 blow or more and may strike"),
        ("own_stone_golem", {"every": -1}, "a body has a name, takes 1 blow or more and may strike"),
        ("own_repair_golem", {"of": "own_glare"}, "unknown body own_glare"),
        ("own_repair_golem", {"blows": 0}, "a mend_body gives back 1 blow or more"),
        ("own_corpse_burst", {"hits": 0}, "a spend_body does 1 hit or more"),
        ("own_hunt_together", {"when": {"body_stands": "wolf"}}, "unknown body wolf"),
    ],
)
def test_the_loader_rejects_a_bad_row(row: str, change: dict[str, Any], why: str) -> None:
    rows = tuple(
        e.model_copy(update={"params": {**e.params, **change}}) if e.id == row else e for e in DATA.effects
    )
    found = _effect_problems(DATA.model_copy(update={"effects": rows}), set(DATA.affinities.all_named()))
    assert found == [f"effect {row}: {why}"]


def test_the_skills_belong_to_no_class_and_wait_for_the_second_offer() -> None:
    rows = {s.id: s for s in DATA.skills if s.id in NEW}
    assert {i: s.affinity for i, s in rows.items()} == NEW and all(s.classes == () for s in rows.values())
    for i, s in rows.items():
        assert s.affinity is not None and i in set(DATA.shard_skills(s.affinity, s.rarity))
        assert i not in ROWS.get(s.affinity, ())  # Part B's last slice builds that offer.
        assert all(effects.carries(s, e.kind) for e in DATA.effects if e.id in s.effects)


def test_with_the_other_rules_of_part_b(force: Any) -> None:
    """A body stands before a shell and held harm, and beside a parry."""
    force(Outcome.FAILURE)
    sim = beside(foes(stood("spread_the_pain"), 30, 30), "stone_golem")
    shell = Shell(effect="own_rimecoat", name="Ice Armour", hp=500, max=500)
    sim.emit("shell_changed", {"shell": shell.model_dump(), "tag": "set by the test"})
    swing(sim)
    assert sim.state.fight is not None and sim.state.fight.shell is not None
    one = 500 - sim.state.fight.shell.hp
    assert blows(sim) == 2 and one > 0  # The golem takes the first blow, the shell the second.
    move(armed(sim, "strike"), move="guard", skill="spread_the_pain")
    assert blows(sim) == 1 and 0 < sum(sim.state.fight.harm) <= one  # Only the second blow is held.
    sim = beside(foes(stood("heavy_parry"), 30, 30), "stone_golem")
    move(armed(sim, "heavy"), move="guard", skill="heavy_parry")
    assert blows(sim) == 2 and left(sim) == [29, 30] and sim.state.wounds == 0
