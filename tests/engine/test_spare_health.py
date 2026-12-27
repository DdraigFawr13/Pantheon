"""Spare health: a shell that blows take before the character does, and the eight skills that use it
(docs/specs/play-types-2.md, Part B, rule 2; MP2.S7, D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import effects, foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, Shell, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.engine import one_talent
from tests.engine.test_companion import battle, rig
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import hit, no, stood, ward
from tests.engine.test_play_types_2 import marks, pair, taken
from tests.engine.test_play_types_2_s3 import heals, percent
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "rimecoat": "frost", "shed_ice": "frost", "layer_on": "iron", "burst_the_buckles": "iron",
    "new_bark": "growth", "overfull": "life", "gather_bones": "death", "rattle": "death",
}  # fmt: skip
THROWS = ("shed_ice", "burst_the_buckles", "rattle")


def shell(sim: Simulation) -> tuple[str, int, int] | None:
    assert sim.state.fight is not None
    up = sim.state.fight.shell
    return (up.name, up.hp, up.max) if up is not None else None


def wear(sim: Simulation, skill: str, hp: int) -> None:
    """The skill's shell, as if worn down to `hp`."""
    row = DATA.effect_of(f"own_{skill}")
    assert row is not None
    most = percent(sim, int(row.params.get("to", row.params.get("percent", 0))))  # type: ignore[arg-type]
    up = Shell(effect=row.id, name=row.name, hp=hp, max=most, params=dict(row.params))
    sim.emit("shell_changed", {"shell": up.model_dump(), "tag": "set by the test"})


def blow(intent: str = "strike") -> int:
    """What one unguarded blow of the foe in `stood` costs."""
    return damage(hit(stood(intent=intent))["events"])


# What it takes ---------------------------------------------------------------------------------------------


def test_a_shell_takes_the_blow_before_hp(force: Any) -> None:
    sim = stood("rimecoat")
    force(Outcome.SUCCESS)
    done = ward(sim, "rimecoat")
    size = percent(sim, 12)
    assert shell(sim) == ("Ice Armour", size, size) and damage(done["events"]) == 0
    assert f"Ice Armour: shell {size} of {size} HP" in ledger_lines(done["events"], DATA)
    force(Outcome.FAILURE)
    full = blow()
    assert full > size
    done = hit(armed(sim))
    assert damage(done["events"]) == full - size and shell(sim) is None
    assert f"Ice Armour: the shell takes {size} HP and breaks" in ledger_lines(done["events"], DATA)
    assert f"Blows land for {full - size} HP" in done["result"]["summary"]


def test_a_blow_the_shell_takes_whole_is_no_hp_lost(force: Any) -> None:
    """HP does not fall, so a Tether does not fire."""
    sim = stood("layer_on", "shared_skin")
    force(Outcome.SUCCESS)
    hit(sim, "shared_skin")
    assert sim.state.fight is not None
    force(Outcome.FAILURE)
    full = blow()
    wear(sim, "layer_on", full + 2)
    done = hit(armed(sim))
    assert damage(done["events"]) == 0 and sim.state.wounds == 0 and taken(done) == 0
    up = shell(sim)
    assert up is not None and up[1] == 2
    assert f"Armour Up: the shell takes {full} HP, 2 left. None of it reaches" in done["result"]["summary"]
    assert "No blow lands" not in done["result"]["summary"]
    wear(sim, "layer_on", full - 1)
    done = hit(armed(sim))
    assert damage(done["events"]) == 1 and taken(done) == 1  # One HP lost, and the Tether fires.


def test_a_shell_goes_up_before_the_blows_of_its_own_turn(force: Any) -> None:
    sim = stood("rimecoat")
    force(Outcome.FAILURE)  # The guard stops only the ward's own part.
    before = blow() * 9 // 10
    done = ward(sim, "rimecoat")
    assert abs(damage(done["events"]) - (before - percent(sim, 12))) <= 1 and shell(sim) is None


def test_the_last_hp_of_a_shell_bursts_once_and_the_rest_reaches_hp(force: Any) -> None:
    sim = stood("rimecoat", intent="heavy")
    force(Outcome.FAILURE)
    full = blow("heavy")
    wear(sim, "rimecoat", 1)
    done = hit(armed(sim, "heavy"))
    assert damage(done["events"]) == full - 1 and marks(done) == [("f1", "chilled", 2)]
    assert "Ice Armour: chilled (2) on Titan" in ledger_lines(done["events"], DATA)
    assert marks(hit(armed(sim))) == []


def test_a_burst_marks_only_who_struck_and_other_shells_have_none(force: Any) -> None:
    for skill, marked in (("rimecoat", [("f2", "chilled", 2)]), ("new_bark", [])):
        sim = pair(skill)
        force(Outcome.FAILURE)
        wear(sim, skill, 1)
        assert sim.state.fight is not None
        sim.state.fight.foes[0].intent = "guard"
        assert marks(move(sim, move="attack", target="f1")) == marked and shell(sim) is None


def test_the_shell_goes_before_what_saves_from_a_down(force: Any) -> None:
    force(Outcome.FAILURE)
    full = blow()
    for spare, used, left in ((1, False, 1), (0, True, 1)):
        sim = stood("one_more", "rimecoat")
        ward(sim, "one_more")
        wear(sim, "rimecoat", 3)
        sim.state.wounds = sim.state.max_hp - (full - 3 + spare)
        move(armed(sim), move="attack", target="f1")
        assert sim.state.fight is not None
        assert (sim.state.fight.sustain_used, sim.state.hp, sim.state.downed) == (used, left, False)


def test_a_shell_takes_no_part_in_what_is_paid(force: Any) -> None:
    """HP paid for a skill, and what being Lit costs, are not blows."""
    sim = stood("rimecoat", "pay_up_front", "wickskin", intent="guard")
    force(Outcome.SUCCESS)
    wear(sim, "rimecoat", 5)
    assert damage(hit(sim, "pay_up_front")["events"]) > 0
    move(armed(sim, "guard"), move="guard", skill="wickskin")
    up = shell(sim)
    assert up is not None and up[1] == 5


def test_a_guard_whose_shell_took_a_blow_did_not_stop_it(force: Any) -> None:
    """A `riposte` Talent waits for a guard that stops every blow."""
    ready = []
    for outcome in (Outcome.SUCCESS, Outcome.SUCCESS_AT_COST):
        sim = fight(held("turned_edge", "layer_on"), "strike", foes=(HOUND,))
        wear(sim, "layer_on", 9)
        force(outcome)
        done = move(sim, move="guard")
        assert damage(done["events"]) == 0 and sim.state.fight is not None
        ready.append(one_talent.mark(sim.state).riposte)
    assert ready == [True, False]


def test_a_blow_the_companion_draws_leaves_the_shell_alone(force: Any) -> None:
    force(Outcome.FAILURE)
    left = []
    for roll in (1, 100):  # 1: they draw every blow they may; 100: none.
        sim = battle("blade")
        rig(sim, roll)
        wear(sim, "layer_on", 14)
        done = move(armed(sim), move="flee")
        up = shell(sim)
        drew = len(of(done["events"], "companion_struck"))
        left.append((up[1] if up else 0, drew > 0))
    assert left[0][0] > left[1][0]


# How it fills ----------------------------------------------------------------------------------------------


def test_the_same_skill_adds_to_its_shell_up_to_its_most(force: Any) -> None:
    sim = stood("layer_on")
    force(Outcome.SUCCESS)
    use = {"move": "guard", "skill": "layer_on"}
    sizes = []
    for _ in range(4):
        ward(sim, "layer_on")
        up = shell(sim)
        assert up is not None
        sizes.append(up[1:])
    one, most = percent(sim, 8), percent(sim, 24)
    assert sizes == [(one, most), (2 * one, most), (most, most), (most, most)]
    assert f"Armour Up: the shell stays at {most} HP on you when cast" in move_rule(sim.state, DATA, use)


def test_another_skills_shell_replaces_it_and_the_preview_says_so(force: Any) -> None:
    sim = stood("layer_on", "new_bark")
    force(Outcome.SUCCESS)
    ward(sim, "layer_on")
    shown = move_rule(sim.state, DATA, {"move": "guard", "skill": "new_bark"})
    assert "your Armour Up shell is gone when cast" in shown
    done = ward(sim, "new_bark")
    assert shell(sim) == ("Bark Shell", percent(sim, 10), percent(sim, 10))
    assert "The Armour Up shell is gone" in ledger_lines(done["events"], DATA)


def test_bark_grows_back_until_it_breaks(force: Any) -> None:
    sim = stood("new_bark", intent="guard")
    force(Outcome.SUCCESS)
    most, back = percent(sim, 10), percent(sim, 3)
    wear(sim, "new_bark", 1)
    seen = []
    for _ in range(4):
        move(armed(sim, "guard"), move="guard")
        up = shell(sim)
        assert up is not None
        seen.append(up[1])
    assert seen == [min(most, 1 + back * n) for n in (1, 2, 3, 4)] and seen[-1] == most
    assert of(move(armed(sim, "guard"), move="guard")["events"], "shell_changed") == []  # Full: no line.
    wear(sim, "new_bark", 1)
    force(Outcome.FAILURE)
    hit(armed(sim))
    assert shell(sim) is None
    move(armed(sim, "guard"), move="guard")
    assert shell(sim) is None


def fell(sim: Simulation, foe: str) -> dict[str, Any]:
    """A clean hit takes the last of `foe`, while the others only guard."""
    assert sim.state.fight is not None
    for f in sim.state.fight.standing:
        f.intent = "strike" if f.id == foe else "guard"
    done = move(sim, move="attack", target=foe)
    assert foe not in [f.id for f in sim.state.fight.standing]
    return done


def test_bones_gather_from_each_foe_that_falls_once(force: Any) -> None:
    sim = fight(character("gather_bones", rules=CANON), foes=(HOUND,) * 3)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 1
    force(Outcome.SUCCESS)
    one, most = percent(sim, 8), percent(sim, 24)
    fell(sim, "f1")  # Its fall comes before the shell.
    move(armed(sim, "guard"), move="guard", skill="gather_bones")
    assert shell(sim) == ("Gather Bones", one, most)
    done = fell(sim, "f2")
    assert shell(sim) == ("Gather Bones", 2 * one, most)
    assert f"Gather Bones grows as a foe falls: shell {2 * one} of {most} HP." in done["result"]["summary"]
    move(armed(sim, "guard"), move="guard")
    assert shell(sim) == ("Gather Bones", 2 * one, most)
    assert replay(sim.events).fight.shell == sim.state.fight.shell  # type: ignore[union-attr]
    done = move(armed(sim), move="attack", target="f3")
    assert sim.state.fight is None and of(done["events"], "shell_changed") == []  # The last fall ends it.


def test_a_foe_that_burns_down_feeds_the_bones_and_one_talked_down_does_not(force: Any) -> None:
    got = []
    for settled in (False, True):
        sim = pair("gather_bones", "wickskin")
        wear(sim, "gather_bones", 1)
        force(Outcome.SUCCESS)
        assert sim.state.fight is not None
        sim.state.fight.foes[0].hits_left = 1
        if settled:
            sim.state.fight.foes[0].hits_left = 0
            sim.state.fight.foes[0].settled = True
            move(armed(sim), move="guard")
        else:
            move(armed(sim), move="guard", skill="wickskin")  # Lit: whoever strikes burns, and one falls.
            assert len(sim.state.fight.standing) == 1
        up = shell(sim)
        assert up is not None
        got.append(up[1])
    assert got == [1 + percent(sim, 8), 1]


# Overheal --------------------------------------------------------------------------------------------------


def test_overfull_turns_what_is_past_full_into_a_shell(force: Any) -> None:
    worth, most = 15, 20  # An Uncommon Mend heals 15 %.
    cast = {"move": "cast", "skill": "overfull"}
    for wounds in (0, 2, 99):
        sim = stood("overfull", intent="guard")
        force(Outcome.SUCCESS)
        heal, cap = percent(sim, worth), percent(sim, most)
        wounds = min(wounds, sim.state.max_hp - 1)
        sim.state.wounds = wounds
        done = move(sim, **cast)
        assert heals(done, "mend") == ([min(heal, wounds)] if wounds else [])
        spare = heal - min(heal, wounds)
        assert shell(sim) == (("Overheal", spare, cap) if spare else None)
        assert sim.state.cooldowns == {"overfull": 2} and sim.state.mana_spent > 0
        assert "gives nothing" not in done["result"]["summary"]


def test_overfull_at_a_cost_is_half_and_a_failure_is_nothing(force: Any) -> None:
    for outcome, share in ((Outcome.SUCCESS_AT_COST, 7), (Outcome.FAILURE, 0)):
        sim = stood("overfull", intent="guard")
        force(outcome)
        done = move(sim, move="cast", skill="overfull")
        up = shell(sim)
        assert (up[1] if up else 0) == percent(sim, share)
        assert ("gives nothing" in done["result"]["summary"]) == (not share)


def test_overfull_is_refused_when_it_would_do_nothing(force: Any) -> None:
    sim = stood("overfull", "clean_hands", "hold_your_breath", intent="guard")
    force(Outcome.SUCCESS)
    wear(sim, "overfull", percent(sim, 20))
    assert no(sim, move="cast", skill="overfull") == "HP is full; there is nothing to mend"
    wear(sim, "overfull", 1)
    assert no(sim, move="cast", skill="clean_hands") == "HP is full; there is nothing to mend"
    move(sim, move="cast", skill="overfull")
    ward(sim, "hold_your_breath")
    sim.state.cooldowns.clear()
    assert "nothing heals the character" in no(sim, move="cast", skill="overfull")


# Throwing it off -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("skill", THROWS)
def test_a_throw_ends_the_shell_for_two_hits(force: Any, skill: str) -> None:
    sim = stood(skill, "layer_on")
    use = {"move": "attack", "skill": skill, "target": "f1"}
    force(Outcome.SUCCESS)
    assert "You have no shell to throw off." in move_rule(sim.state, DATA, use)
    assert taken(hit(sim, skill)) == 1  # A plain hit without one.
    wear(sim, "layer_on", 4)
    two = 2 * foe_hp.hit(sim.state, DATA)
    assert f"A success now throws off your Armour Up shell for {two} more HP." in move_rule(
        sim.state, DATA, use
    )
    done = hit(armed(sim), skill)
    assert taken(done) == 3 and shell(sim) is None
    assert "throws off the Armour Up shell for 2 hits more." in done["result"]["summary"]
    assert (("f1", "chilled", 2) in marks(done)) == (skill == "shed_ice")
    assert "if you throw off your shell" in skill_words(character(skill, rules=CANON).state, DATA, skill)


@pytest.mark.parametrize(
    ("outcome", "intent", "left"),
    [
        (Outcome.SUCCESS, "guard", 30),  # The guard stopped the hit.
        (Outcome.SUCCESS, "guard", 1),
        (Outcome.TRIUMPH, "strike", 2),  # The hit alone fells it.
        (Outcome.SUCCESS_AT_COST, "strike", 30),
        (Outcome.FAILURE, "strike", 30),
    ],
)
def test_a_throw_with_nothing_to_gain_keeps_the_shell(
    force: Any, outcome: Outcome, intent: str, left: int
) -> None:
    sim = pair("rattle")
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    foe.hits_left, foe.intent = left, intent
    sim.state.fight.foes[1].intent = "guard"
    wear(sim, "layer_on", 14)
    if outcome is Outcome.SUCCESS:
        shown = move_rule(sim.state, DATA, {"move": "attack", "skill": "rattle", "target": "f1"})
        assert "A success now keeps your Armour Up shell." in shown
    force(outcome)
    done = move(sim, move="attack", target="f1", skill="rattle")
    assert not any("throws off" in line for line in ledger_lines(done["events"], DATA))


def test_the_shell_is_thrown_before_a_stance_spends(force: Any) -> None:
    """High Water adds its hit only when the foe needs more than the throw gives."""
    for left, water in ((3, 2), (4, 1)):
        sim = stood("rattle", "turn_the_tide", water=1)
        force(Outcome.SUCCESS)
        ward(sim, "turn_the_tide")
        ward(sim, "turn_the_tide")
        assert sim.state.fight is not None
        sim.emit("count_changed", {"count": "tide", "to": 2, "tag": "set by the test"})
        wear(sim, "layer_on", 4)
        other = sim.state.fight.foes[0].model_copy(update={"id": "f2", "name": "Other"})
        sim.state.fight.foes.append(other)
        sim.state.fight.foes[0].hits_left = left
        done = hit(armed(sim), "rattle")
        assert taken(done) == left
        assert sim.state.fight.counts["tide"] == water


# With the stances of MP2.S6, and the words -----------------------------------------------------------------


def test_a_stance_marks_who_strikes_the_shell_and_the_cold_lets_it_grow(force: Any) -> None:
    sim = stood("wickskin", "hold_your_breath", "new_bark")
    force(Outcome.SUCCESS)
    ward(sim, "wickskin")
    wear(sim, "layer_on", 99)
    force(Outcome.FAILURE)
    done = hit(armed(sim))
    assert ("f1", "burning", 1) in marks(done) and "None of it reaches" in done["result"]["summary"]
    force(Outcome.SUCCESS)
    ward(sim, "hold_your_breath")
    wear(sim, "new_bark", 1)
    move(armed(sim, "guard"), move="guard")
    assert shell(sim) == ("Bark Shell", 1 + percent(sim, 3), percent(sim, 10))  # A shell is not healing.


def test_a_shell_reads_the_same_everywhere_and_ends_with_the_fight(force: Any) -> None:
    said = {
        "rimecoat": "Ice Armour: a shell of 12 % HP, whoever breaks it is chilled (2)",
        "layer_on": "Armour Up: a shell of 8 % HP, up to 24 %",
        "new_bark": "Bark Shell: a shell of 10 % HP, 3 % back each turn until it breaks",
        "gather_bones": "Gather Bones: a shell of 8 % HP, up to 24 %, 8 % more for each foe that falls",
        "overfull": "Overheal: what heals you past full becomes a shell, up to 20 % HP",
    }
    for skill, words in said.items():
        assert words in skill_words(character(skill, rules=CANON).state, DATA, skill)
    sim = stood("rimecoat")
    assert said["rimecoat"] in move_rule(sim.state, DATA, {"move": "guard", "skill": "rimecoat"})
    force(Outcome.TRIUMPH)
    ward(sim, "rimecoat")
    size = percent(sim, 12)
    assert _panel(sim.state)["effects"] == [
        f"Ice Armour: shell {size} of {size} HP",
        f"Ice Armour is resting: {sim.state.cooldowns['rimecoat']} more turns",
    ]
    move(armed(sim), move="flee")
    assert sim.state.fight is None
    fight(sim, "strike", foes=(HOUND,))
    assert shell(sim) is None


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S7 has no shell, and goes on the same."""
    sim = stood("dig_in")
    force(Outcome.SUCCESS)
    ward(sim, "dig_in")
    saved = sim.state.model_dump()
    del saved["fight"]["shell"]
    loaded = GameState.model_validate(saved)
    assert loaded.fight is not None and loaded.fight.shell is None and loaded == sim.state
    force(Outcome.FAILURE)
    done = move(armed(sim), move="attack", target="f1")
    assert of(done["events"], "shell_changed") == [] and damage(done["events"]) > 0


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_layer_on", {"to": 4}, "a shell holds 1 % HP or more, and no less than one use gives"),
        ("own_new_bark", {"percent": 0, "to": 5}, "nothing fills the shell"),
        ("own_rattle", {"hits": 0}, "a shed adds 1 hit or more"),
        (
            "own_rimecoat",
            {"burst": {"condition": "soggy", "exchanges": 2}},
            "a burst names a known condition and its exchanges",
        ),
    ],
)
def test_the_loader_rejects_a_bad_shell(row: str, change: dict[str, Any], why: str) -> None:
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
