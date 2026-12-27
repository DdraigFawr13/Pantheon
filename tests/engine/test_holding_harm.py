"""Harm held for later, a turn taken back, and scars: the six skills of MP2.S10 (docs/specs/play-types-2.md,
Part B, rule 6; D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the rule, not
the dice.
"""

import math
from typing import Any

import pytest

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import downed_exchange
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.engine import one_talent
from tests.engine.test_answers_and_ties import foes, lines
from tests.engine.test_companion import WOLF, battle, rig
from tests.engine.test_companion import now as ally_fight
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_own import facing
from tests.engine.test_play_types import hit, stood, ward
from tests.engine.test_play_types_2 import pair, taken
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held as talented
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "spread_the_pain": "space", "turn_back_time": "space", "take_their_pain": "life",
    "ease_the_pain": "life", "gather_scars": "blood", "avenge_scars": "blood",
}  # fmt: skip


def held(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return sim.state.fight.harm


def hold(sim: Simulation, *parts: int) -> None:
    """Harm held as if by earlier turns: the first part is due as this one ends."""
    sim.emit("harm_changed", {"parts": list(parts), "tag": "set by the test"})


def scars(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get("scar", 0)


def came_off(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["source"] == effects.HARM)


def still(sim: Simulation) -> dict[str, Any]:
    """An exchange in which no foe strikes and the character's own swing misses."""
    return move(armed(sim, "guard"), move="attack", target="f1")


# Holding ---------------------------------------------------------------------------------------------------


def test_harm_is_held_and_comes_off_over_three_turns(force: Any) -> None:
    force(Outcome.FAILURE)  # A clean guard stops the blow, so there is nothing to hold.
    sim = stood("gather_scars")  # A Common ward too, so it guards as much.
    taken_whole = damage(ward(sim, "gather_scars")["events"])
    assert taken_whole > 6
    sim = stood("spread_the_pain")
    first = ward(sim, "spread_the_pain")
    assert damage(first["events"]) == 0 and sim.state.wounds == 0
    assert sum(held(sim)) == taken_whole and len(held(sim)) == 3
    said = f"Spread the Pain: {taken_whole} HP of harm is held, to come off over the next 3 turns"
    assert f"{said}. None of it reaches the character." in first["result"]["summary"]
    assert said in lines(first)
    each = math.ceil(taken_whole / 3)
    parts = [each, each, taken_whole - 2 * each]
    for part in parts:
        done = still(sim)
        assert came_off(done) == part == damage(done["events"])
        assert f"Held harm costs the character {part} HP." in done["result"]["summary"]
        assert lines(done).count(f"-{part} HP (held harm)") == 1
        assert not any(line == "" for line in lines(done))
    assert held(sim) == [] and sim.state.wounds == taken_whole
    assert came_off(still(sim)) == 0


@pytest.mark.parametrize(
    ("amount", "parts"), [(20, [0, 7, 7, 6]), (9, [0, 3, 3, 3]), (4, [0, 2, 2, 0]), (1, [0, 1, 0, 0])]
)
def test_each_part_is_rounded_up_and_none_is_added(amount: int, parts: list[int]) -> None:
    sim = stood("spread_the_pain")
    up = {"effect": "own_spread_the_pain", "name": "Spread the Pain", "kind": "hold", "left": 1}
    sim.emit("self_effect_applied", {**up, "params": {"turns": 3}, "tag": ""})
    assert effects.withhold(sim, amount)[0] == 0
    assert held(sim) == parts


def test_a_second_hold_adds_to_the_first(force: Any) -> None:
    sim = stood("take_their_pain", "spread_the_pain")
    force(Outcome.FAILURE)
    hold(sim, 0, 5, 4)
    ward(sim, "spread_the_pain")
    alone = stood("spread_the_pain")
    ward(alone, "spread_the_pain")
    a, b, c = held(alone)
    assert held(sim) == [a + 5, b + 4, c]


def test_held_harm_is_no_blow(force: Any) -> None:
    """It fires no Tether, leaves no scar, slows no Wind, and a shell does not take it."""
    force(Outcome.FAILURE)
    sim = stood("gather_scars", "rimecoat")
    ward(sim, "rimecoat")
    ward(sim, "gather_scars")
    assert sim.state.fight is not None
    shell, had = sim.state.fight.shell, scars(sim)
    tie = {"effect": "blood_tether", "name": "Tether", "kind": "tether", "left": 9}
    sim.emit("self_effect_applied", {**tie, "params": {"hits": 1, "foe": "f1"}, "tag": ""})
    hold(sim, 6)
    done = still(sim)
    assert came_off(done) == 6 and taken(done) == 0
    assert sim.state.fight.shell == shell and scars(sim) == had
    wind = facing("hard_gust", "stoop", "leave_the_ground", speed=2)
    force(Outcome.SUCCESS)
    hold(wind, 6)
    hit(armed(wind, "guard"), "hard_gust")
    assert wind.state.fight is not None and wind.state.fight.counts["momentum"] == 3


def test_a_blow_is_held_before_a_shell_meets_it(force: Any) -> None:
    sim = stood("spread_the_pain", "rimecoat")
    force(Outcome.FAILURE)
    ward(sim, "rimecoat")
    assert sim.state.fight is not None
    shell = sim.state.fight.shell
    ward(sim, "spread_the_pain")
    assert held(sim) and sim.state.fight.shell == shell


def test_a_guard_whose_harm_is_held_did_not_stop_the_blow(force: Any) -> None:
    """A `riposte` Talent waits for a guard that stops every blow."""
    ready = []
    for outcome in (Outcome.SUCCESS, Outcome.FAILURE):
        sim = fight(talented("turned_edge", "spread_the_pain"), "strike", foes=(HOUND,))
        force(outcome)
        assert damage(move(sim, move="guard", skill="spread_the_pain")["events"]) == 0
        assert sim.state.fight is not None
        ready.append(one_talent.mark(sim.state).riposte)
    assert ready == [True, False]


def test_held_harm_can_bring_the_character_down_and_a_save_still_works(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = stood("one_more")
    hold(sim, 9, 9)
    sim.state.wounds = sim.state.max_hp - 5
    done = still(sim)
    assert came_off(done) == 5 and sim.state.downed and held(sim) == [9]
    assert "The character falls Downed." in done["result"]["summary"]
    downed_exchange(armed(sim, "guard"))
    assert sim.state.hp == 0 and held(sim) == []
    sim = stood("one_more")
    ward(sim, "one_more")
    hold(sim, 9)
    sim.state.wounds = sim.state.max_hp - 5
    done = still(sim)
    assert came_off(done) == 4 and sim.state.hp == 1 and not sim.state.downed
    assert "keeps the held harm from bringing the character down" in done["result"]["summary"]


def test_a_trigger_saves_from_held_harm_too(force: Any) -> None:
    sim = stood()
    row = DATA.effect_of("own_t2_votary_rekindle")
    assert row is not None
    up = {"effect": row.id, "name": row.name, "kind": "trigger", "left": 3, "params": dict(row.params)}
    sim.emit("self_effect_applied", {**up, "tag": ""})
    force(Outcome.FAILURE)
    hold(sim, 9)
    sim.state.wounds = sim.state.max_hp - 5
    said = still(sim)["result"]["summary"]
    assert not sim.state.downed and "Rekindle keeps the held harm from bringing" in said


def test_a_mender_counts_from_the_hp_that_held_harm_left(force: Any) -> None:
    sim = battle("mender", WOLF)
    rig(sim, 1)
    force(Outcome.FAILURE)
    hold(sim, 6)
    sim.state.wounds = 40
    done = still(sim)
    assert came_off(done) == 6 and f"HP, to {sim.state.hp}." in done["result"]["summary"]


@pytest.mark.parametrize("way", ["win", "last blast", "flee", "story"])
def test_what_is_held_as_the_fight_ends_never_takes_the_last_hp(way: str, force: Any) -> None:
    """Also when a part of it would have Downed the character on the turn the last foe falls."""
    for hp, lost in ((60, 20), (5, 4), (1, 0)):
        sim = stood("delayed_blast", hits=1 if way == "win" else 3)
        force(Outcome.FAILURE if way == "last blast" else Outcome.SUCCESS)
        if way == "last blast":
            ward(sim, "delayed_blast")
            still(sim)
        hold(sim, 9, 9, 2)
        sim.state.wounds = sim.state.max_hp - hp
        since = len(sim.events)
        if way == "story":
            ended = apply_tool(sim, "end_fight", {"reason": "they break off"})
            said = ended.data.get("summary", "")
        elif way == "flee":
            said = move(armed(sim, "guard"), move="flee")["result"]["summary"]
        else:
            said = move(armed(sim, "strike" if way == "win" else "guard"), move="attack", target="f1")[
                "result"
            ]["summary"]
        assert sim.state.fight is None and not sim.state.downed
        assert came_off({"events": sim.events[since:]}) == lost
        assert way in ("win", "last blast") or sim.state.hp == hp - lost  # A win may bring a level.
        assert (f"Held harm costs the character {lost} HP." in said) == bool(lost)


# The companion ---------------------------------------------------------------------------------------------


def beside(force: Any, skill: str) -> tuple[Simulation, dict[str, Any]]:
    """Wolves whose every blow is drawn to Tam, and the skill cast at a failure."""
    sim = battle("shield", WOLF, WOLF)
    rig(sim, 1)
    sim.state.skills[skill] = 1
    sim.state.wounds = sim.state.mana_spent = 0
    force(Outcome.FAILURE)
    done = move(armed(sim), move="guard", skill=skill)
    return sim, done


def test_the_companions_harm_is_yours_and_all_of_it_is_held(force: Any) -> None:
    plain, before = beside(force, "spread_the_pain")
    assert of(before["events"], "companion_hit") and held(plain) == []  # Tam took the blows.
    sim, done = beside(force, "take_their_pain")
    assert of(done["events"], "companion_hit") == [] and damage(done["events"]) == 0
    spared = of(done["events"], "companion_spared")
    assert [(p["how"], p["percent"]) for p in spared] == [("hold", 100)] * 3  # One foe more with Tam there.
    assert sum(held(sim)) > 0
    assert "You take the scarred wolf's blow, meant for Tam" in lines(done)
    after = move(armed(sim), move="attack", target="f1")  # Only for the turn it was cast in.
    assert of(after["events"], "companion_hit") and of(after["events"], "companion_spared") == []


def test_a_companions_other_cover_is_not_spent_under_it(force: Any) -> None:
    sim = battle("shield", WOLF, WOLF)
    rig(sim, 1)
    ally = ally_fight(sim).ally
    assert ally is not None
    ally.take_blows, ally.take_percent, ally.shield = 2, 50, 1
    sim.state.skills["take_their_pain"] = 1
    force(Outcome.FAILURE)
    move(armed(sim), move="guard", skill="take_their_pain")
    ally = ally_fight(sim).ally
    assert ally is not None and (ally.take_blows, ally.shield) == (2, 1)


# Easing it, and taking it back -----------------------------------------------------------------------------


def test_ease_takes_half_of_what_is_held(force: Any) -> None:
    sim = stood("ease_the_pain")
    force(Outcome.FAILURE)
    hold(sim, 7, 7, 6)
    before = move_rule(sim.state, DATA, {"move": "guard", "skill": "ease_the_pain", "stat": "vigor"})
    done = move(armed(sim, "guard"), move="guard", skill="ease_the_pain")
    assert came_off(done) == 4 and held(sim) == [4, 3]  # Before this turn's own part comes off.
    said = "Ease the Pain: 9 of the 20 HP held is gone"
    assert said in before and said in done["result"]["summary"] and said in lines(done)
    sim = stood("ease_the_pain")
    done = move(armed(sim, "guard"), move="guard", skill="ease_the_pain")
    assert "Ease the Pain: no harm to ease." in done["result"]["summary"]
    assert of(done["events"], "harm_changed") == []


def test_the_last_turns_cost_comes_back_once_a_fight(force: Any) -> None:
    sim = stood("turn_back_time")
    force(Outcome.FAILURE)
    sim.state.wounds = 10
    hurt = damage(move(armed(sim), move="attack", target="f1")["events"])
    assert hurt > 0 and sim.state.wounds == 10 + hurt
    preview = move_rule(sim.state, DATA, {"move": "guard", "skill": "turn_back_time", "stat": "agility"})
    assert f"Turn Back Time: get back {hurt} HP, once a fight" in preview
    done = move(armed(sim, "guard"), move="guard", skill="turn_back_time")
    assert sim.state.wounds == 10  # Only the last turn's, not what was lost before it.
    assert f"Turn Back Time: the last turn's {hurt} HP comes back." in done["result"]["summary"]
    assert f"+{hurt} HP (Turn Back Time)" in lines(done)
    sim.state.cooldowns.clear()
    move(armed(sim), move="attack", target="f1")
    again = move(armed(sim, "guard"), move="guard", skill="turn_back_time")
    assert of(again["events"], "effect_applied") == []  # It still guards.
    assert "the one time it works in a fight is spent" in again["result"]["summary"]


def test_a_turn_that_cost_nothing_does_not_spend_it(force: Any) -> None:
    sim = stood("turn_back_time")
    force(Outcome.FAILURE)
    move(armed(sim), move="attack", target="f1")
    still(sim)  # The blow is two turns old by now.
    done = move(armed(sim, "guard"), move="guard", skill="turn_back_time")
    assert "Turn Back Time: nothing to get back." in done["result"]["summary"]
    assert sim.state.fight is not None and not sim.state.fight.undone


def test_what_came_off_can_be_taken_back_but_not_what_is_held(force: Any) -> None:
    sim = stood("turn_back_time")
    force(Outcome.FAILURE)
    hold(sim, 6, 6, 6)
    still(sim)
    done = move(armed(sim, "guard"), move="guard", skill="turn_back_time")
    assert sim.state.wounds == 6 and came_off(done) == 6 and held(sim) == [6]


def test_nothing_comes_back_while_the_cold_is_in_you(force: Any) -> None:
    sim = stood("turn_back_time", "hold_your_breath")
    force(Outcome.FAILURE)
    ward(sim, "hold_your_breath")
    sim.state.wounds = 0
    move(armed(sim, "heavy"), move="attack", target="f1")  # A plain strike does not get past the cold.
    lost = sim.state.wounds
    move(armed(sim, "guard"), move="guard", skill="turn_back_time")
    assert lost > 0 and sim.state.wounds == lost
    assert sim.state.fight is not None and not sim.state.fight.undone


# Scars -----------------------------------------------------------------------------------------------------


def test_each_turn_a_blow_hurts_adds_a_scar_to_three(force: Any) -> None:
    sim = stood("gather_scars")
    force(Outcome.FAILURE)
    hit(armed(sim))
    assert scars(sim) == 0  # Not before it is up.
    first = ward(sim, "gather_scars")
    assert scars(sim) == 1 and "Scars: 1 of 3." in first["result"]["summary"]
    still(sim)
    assert scars(sim) == 1
    for n in (2, 3, 3):
        hit(armed(sim))
        assert scars(sim) == n
    up = _panel(sim.state)["effects"]
    assert "Scars +1 each turn a blow hurts you" in up and "Scars 3 of 3" in up


def test_a_scar_is_not_bought_with_your_own_blood(force: Any) -> None:
    sim = stood("gather_scars", "pay_up_front")
    force(Outcome.SUCCESS)
    ward(sim, "gather_scars")
    done = hit(armed(sim, "guard"), "pay_up_front")
    assert damage(done["events"]) > 0 and scars(sim) == 0


def test_scars_are_spent_as_needed_and_one_is_there_from_the_start(force: Any) -> None:
    sim = stood("gather_scars", "avenge_scars")
    assert scars(sim) == 1 and scars(stood("avenge_scars")) == 0
    force(Outcome.SUCCESS)
    sim.emit("count_changed", {"count": "scar", "to": 3, "tag": ""})
    assert taken(hit(armed(sim, "strike"), "avenge_scars")) == 4 and scars(sim) == 0
    sim = foes(pair("gather_scars", "avenge_scars"), 2, 9)
    sim.emit("count_changed", {"count": "scar", "to": 3, "tag": ""})
    assert taken(hit(sim, "avenge_scars")) == 2 and scars(sim) == 2


# Words, saves and data -------------------------------------------------------------------------------------


def test_the_panel_says_what_is_held_and_when(force: Any) -> None:
    sim = stood()
    hold(sim, 7, 7, 6)
    assert _panel(sim.state)["effects"] == [
        "Held harm: 20 HP, 7 at the end of this turn, 7 in 1 turn and 6 in 2 turns"
    ]


def test_the_skills_read_the_same_everywhere() -> None:
    state = character(rules=CANON).state
    for skill, says in {
        "spread_the_pain": "Spread the Pain: the harm of this turn comes off over the next 3",
        "turn_back_time": "Turn Back Time: get back the HP the last turn cost you, once a fight",
        "take_their_pain": "your companion's harm this turn is yours, and all of it comes off over",
        "ease_the_pain": "Ease the Pain: 50 % of the harm still held is gone",
        "gather_scars": "Scars +1 each turn a blow hurts you",
        "avenge_scars": "Avenge Scars: +1 hit for each of up to 3 scars",
    }.items():
        assert says in skill_words(state, DATA, skill), skill_words(state, DATA, skill)


def test_a_saved_fight_replays(force: Any) -> None:
    force(Outcome.FAILURE)
    sim = pair("spread_the_pain", "gather_scars", "turn_back_time", "ease_the_pain")
    move(armed(sim), move="guard", skill="spread_the_pain")
    move(armed(sim), move="guard", skill="gather_scars")
    move(armed(sim), move="guard", skill="turn_back_time")
    folded = replay(sim.events)
    assert folded.fight is not None and sim.state.fight is not None
    assert folded.fight.harm == sim.state.fight.harm != []
    assert folded.fight.undone and folded.fight.lost_last == sim.state.fight.lost_last > 0
    assert folded.wounds == sim.state.wounds and scars(sim) == 2


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S10 holds no harm, and goes on the same."""
    sim = stood("dig_in")
    force(Outcome.FAILURE)
    saved = sim.state.model_dump()
    for key in ("harm", "lost_now", "lost_last", "undone"):
        del saved["fight"][key]
    loaded = GameState.model_validate(saved)
    assert loaded == sim.state
    done = hit(armed(sim))
    assert of(done["events"], "harm_changed") == [] and damage(done["events"]) > 0


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_spread_the_pain", {"turns": 0}, "a hold spreads its harm over 1 turn or more"),
        ("own_ease_the_pain", {"percent": 0}, "an ease takes 1 to 100 percent"),
        ("own_ease_the_pain", {"percent": 101}, "an ease takes 1 to 100 percent"),
        ("own_gather_scars", {"on": "luck"}, "a charge builds when cast, or on: hurt"),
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
    """Held harm beside a parry, a debt and a waiting heal."""
    force(Outcome.FAILURE)
    sim = stood("spread_the_pain", "heavy_parry", "borrow_strength", "healing_seed")
    ward(sim, "borrow_strength")
    ward(sim, "healing_seed")
    hold(sim, 0, 5)
    move(armed(sim, "heavy"), move="guard", skill="heavy_parry")
    assert held(sim) == [5]  # The parried blow left nothing to hold or to take.
    sim.state.wounds = 30
    owed = math.ceil(sim.state.max_hp * 0.1)
    done = still(sim)
    late = [(p["source"], p["kind"], p["amount"]) for p in of(done["events"], "effect_applied")]
    seed = math.ceil(sim.state.max_hp * 0.15)  # It opens after 2 turns (D-256), as the debt falls due.
    assert late == [
        (effects.LATER, "damage", owed),
        (effects.LATER, "heal", seed),
        (effects.HARM, "damage", 5),
    ]
    assert done["result"]["hp"] == sim.state.max_hp - 30 - owed + seed - 5
