"""Binding's two paths: a knot that tightens, and an oath (docs/specs/affinity-own.md J4; MP3.S9, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import binding
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
KNOT = ("tighten_the_knot", "snap_the_knot", "tie_together", "shared_skin")
OATH = ("swear_an_oath", "call_in_the_oath")
THREE = (*TWO, HOUND)


def play(sim: Simulation, how: str, skill: str | None = None, **more: Any) -> dict[str, Any]:
    """An attack on foes that strike, or a guard in which no blow comes, unless another intent is given."""
    sim.state.wounds = more.pop("wounds", 30)
    intent = more.pop("intent", "strike" if how == "attack" else "guard")
    aim = {"target": more.pop("target", "f1")} if how == "attack" else {}
    return move(armed(sim, intent), move=how, **aim, **({"skill": skill} if skill else {}), **more)


def swear(sim: Simulation, oath: str) -> dict[str, Any]:
    return play(sim, "guard", "swear_an_oath", choice=oath)


def knot(sim: Simulation) -> int:
    return the(sim).counts.get("knot", 0)


def kept(sim: Simulation) -> int:
    return the(sim).counts.get("oath", 0)


def sworn(sim: Simulation) -> str | None:
    return the(sim).own_words.get("sworn")


def setting(sim: Simulation, count: str, n: int) -> Simulation:
    sim.emit("count_changed", {"count": count, "to": n, "tag": "set by the test"})
    return sim


def pair(*skills: str, hits: int = 20, foes: Any = TWO) -> Simulation:
    """Two foes tied to each other, the knot still loose after the turn that tied them."""
    sim = facing(*KNOT, *skills, hits=hits, foes=foes)
    for foe in the(sim).foes:
        foe.hits_left = hits
    play(sim, "attack", "tie_together")
    return setting(sim, "knot", 0)


def held(sim: Simulation) -> list[str]:
    return [f.id for f in the(sim).foes if f.conditions.get("held")]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# A knot that tightens ---------------------------------------------------------------------------------------


def test_knot_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*KNOT, hits=20, foes=TWO)
    done = play(sim, "attack", "tie_together")  # The hit that ties goes through it too.
    assert struck(done, "f2") == 1 and knot(sim) == 1
    assert "Knot: 1 of 3" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Knot: 1 of 3") == 1
    play(sim, "guard")
    assert knot(sim) == 1  # Nothing went through it, and it stays as tight as it was.
    for foe in the(sim).foes:
        foe.hits_left = 20
    for n in (2, 3, 3):
        play(sim, "attack", target="f2")
        assert knot(sim) == n


def test_a_miss_tightens_nothing(force: Any) -> None:
    sim = facing(*KNOT, hits=20, foes=TWO)
    force(HIT)
    play(sim, "attack", "tie_together")
    force(MISS)
    play(sim, "attack")
    assert knot(sim) == 1


def test_a_tie_to_the_character_tightens_when_it_costs_the_foe(force: Any) -> None:
    force(HIT)
    sim = facing(*KNOT, hits=20)
    play(sim, "attack", "shared_skin")
    assert knot(sim) == 0  # Not hurt yet.
    force(MISS)
    done = play(sim, "attack", intent="strike")
    assert damage(done["events"]) and struck(done) == 1 and knot(sim) == 1


def test_tied_foes_hit_softer_for_each(force: Any) -> None:
    force(HIT)
    sim = pair(foes=THREE)
    armed(sim)
    before = [blow_percent(sim.state, DATA, f) for f in the(sim).foes]
    setting(sim, "knot", 3)
    after = [blow_percent(sim.state, DATA, f) for f in the(sim).foes]
    assert [b - a for b, a in zip(before, after, strict=True)] == [15, 15, 0]


def test_a_knot_is_loose_once_no_tied_foe_stands(force: Any) -> None:
    """The worst case: the other foe of the tie falls through it."""
    force(HIT)
    sim = setting(pair(), "knot", 2)
    the(sim).foes[1].hits_left = 1
    play(sim, "attack")
    assert not the(sim).foes[1].hits_left and knot(sim) == 0


def test_a_knot_is_loose_when_a_tied_foe_burns_down(force: Any) -> None:
    force(MISS)
    sim = facing(*KNOT, hits=20, foes=TWO)
    force(HIT)
    play(sim, "attack", "tie_together")
    the(sim).foes[1].hits_left, the(sim).foes[1].conditions = 1, {"burning": 1}
    play(sim, "guard")
    assert not the(sim).foes[1].hits_left and knot(sim) == 0


def test_a_knot_tightens_once_a_turn_with_two_moves(force: Any) -> None:
    force(HIT)
    sim = setting(pair("spark_dodge"), "static", 2)
    play(sim, "flee", "spark_dodge", choice="1")
    play(sim, "attack")
    assert knot(sim) == 1


def test_a_pull_in_the_first_of_two_moves_tightens(force: Any) -> None:
    force(HIT)
    sim = pair()
    the(sim).free_move = True  # As Second Wind leaves it.
    play(sim, "attack")
    assert the(sim).extra_move and knot(sim) == 0
    play(sim, "guard")
    assert knot(sim) == 1


def test_minds_links_are_no_knot(force: Any) -> None:
    force(HIT)
    links = [e.id for e in DATA.effects if e.kind == "tie" and e.affinity != "binding"]
    skill = next(s.id for s in DATA.skills if set(s.effects) & set(links) and s.form == "bolt")
    sim = facing(*KNOT, skill, hits=20, foes=TWO)
    play(sim, "attack", skill)
    assert the(sim).tie is not None
    play(sim, "guard", "tighten_the_knot")  # So it ties one to the character.
    assert [e.params["foe"] for e in the(sim).self_effects if e.kind == "tether"] == ["f1"]


def test_knot_skills_tighten(force: Any) -> None:
    force(MISS)
    sim = facing(*KNOT, hits=20)
    done = play(sim, "guard", "tighten_the_knot")  # Whatever the roll.
    assert knot(sim) == 1
    assert "Tighten the Knot ties Brute to the character." in done["result"]["summary"]
    hurt = play(sim, "attack", intent="strike")
    assert struck(hurt) == 1 and knot(sim) == 2  # As Shared Pain does.
    ties = len(of(sim.events, "self_effect_applied"))
    play(sim, "guard", "tighten_the_knot")
    assert knot(sim) == 3 and len(of(sim.events, "self_effect_applied")) == ties


def test_snap_on_a_tied_foe(force: Any) -> None:
    force(HIT)
    sim = setting(pair(foes=THREE), "knot", 3)
    done = play(sim, "attack", "snap_the_knot")
    assert struck(done) == 1 + 3 and struck(done, "f2") == 2  # The Bolt's own, and through the tie.
    assert held(sim) == ["f1", "f2"] and knot(sim) == 0 and the(sim).tie is None
    assert "The knot snaps, and the ties end." in done["result"]["summary"]
    assert "The tie snaps" in ledger_lines(done["events"], DATA)
    assert struck(play(sim, "attack"), "f2") == 0


def test_snap_ends_a_tie_to_the_character(force: Any) -> None:
    force(HIT)
    sim = facing(*KNOT, hits=20)
    play(sim, "guard", "tighten_the_knot")
    done = play(sim, "attack", "snap_the_knot")
    assert held(sim) == ["f1"] and not [e for e in the(sim).self_effects if e.kind == "tether"]
    assert "The tie to Brute snaps" in done["result"]["summary"]


def test_snap_holds_the_other_when_its_target_falls(force: Any) -> None:
    force(HIT)
    sim = setting(pair(), "knot", 2)
    the(sim).foes[0].hits_left = 3
    play(sim, "attack", "snap_the_knot")
    assert not the(sim).foes[0].hits_left and held(sim) == ["f2"]


def test_snap_on_an_untied_foe_is_a_plain_bolt(force: Any) -> None:
    force(HIT)
    sim = setting(pair(foes=THREE), "knot", 2)
    base = struck(play(sim, "attack", "snap_the_knot", target="f3"), "f3")
    assert base == 1 and not held(sim)
    assert knot(sim) == 3 and the(sim).tie is not None  # The Bolt reached a tied foe too.


def test_a_snap_that_misses_keeps_the_knot(force: Any) -> None:
    force(HIT)
    sim = setting(pair(), "knot", 2)
    for outcome in (MISS, COST):
        force(outcome)
        play(sim, "attack", "snap_the_knot")
        assert the(sim).tie is not None and knot(sim) >= 2 and not held(sim)


def test_a_snap_cannot_hold_a_foe_stopped_lately(force: Any) -> None:
    force(HIT)
    sim = setting(pair(), "knot", 1)
    the(sim).foes[1].own["stopped"] = the(sim).exchange
    done = play(sim, "attack", "snap_the_knot")
    assert held(sim) == ["f1"] and "can't be stopped again so soon" in done["result"]["summary"]


# An oath ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("oath", binding.OATHS)
def test_oath_rule(force: Any, oath: str) -> None:
    force(HIT)
    sim = facing(*OATH, hits=30)
    done = swear(sim, oath)
    assert sworn(sim) == oath and kept(sim) == 1  # The turn it is sworn in counts, though that is a guard.
    assert f"swears an oath: {binding.OATHS[oath]}" in done["result"]["summary"]
    assert "you are under an oath already" in no(
        sim, "fight_move", move="guard", stat="resolve", skill="swear_an_oath", choice=oath
    )
    for n in (2, 3, 3):
        play(sim, "attack")
        assert kept(sim) == n
    assert own.attack_bonuses(sim.state, DATA, "attack") == [("An Oath", 12)]
    assert own.defence_bonus(sim.state, DATA) == 12


def test_an_oath_needs_a_choice(force: Any) -> None:
    sim = facing(*OATH)
    asked = {"move": "guard", "stat": "resolve", "skill": "swear_an_oath"}
    assert "needs a choice: one of ['never_guard', 'one_foe', 'no_mana']" in no(sim, "fight_move", **asked)
    assert "choice must be one of" in no(sim, "fight_move", **asked, choice="never_run")


def _broken(sim: Simulation, done: dict[str, Any]) -> bool:
    lost = [e["amount"] for e in of(done["events"], "effect_applied") if e["reason"] == "An Oath"]
    assert lost in ([], [part(sim, 8)])
    assert bool(lost) == (sworn(sim) is None) == ("Your oath is broken" in ledger_lines(done["events"], DATA))
    assert bool(lost) == (kept(sim) == 0) == ("The oath is broken" in done["result"]["summary"])
    return bool(lost)


def test_a_guard_breaks_never_guard(force: Any) -> None:
    force(HIT)
    sim = facing(*OATH, hits=30)
    swear(sim, "never_guard")
    assert not _broken(sim, play(sim, "attack"))
    assert _broken(sim, play(sim, "guard"))


def test_a_guard_and_an_attack_in_one_turn_is_no_guarding_turn(force: Any) -> None:
    force(HIT)
    sim = setting(facing(*OATH, "spark_dodge", hits=30), "static", 2)
    swear(sim, "never_guard")
    setting(sim, "static", 2)
    play(sim, "flee", "spark_dodge", choice="1")
    assert _broken(sim, play(sim, "guard"))


def test_another_foe_breaks_one_foe(force: Any) -> None:
    force(MISS)
    sim = facing(*OATH, hits=30, foes=THREE)
    swear(sim, "one_foe")
    assert not _broken(sim, play(sim, "attack", target="f2"))  # Hit or miss, it names the one.
    assert "Oath: strike only Ash Hound" in own.chips(sim.state, DATA)
    assert not _broken(sim, play(sim, "guard"))
    the(sim).foes[1].hits_left = 0  # It fell: the next one struck is the one.
    assert not _broken(sim, play(sim, "attack", target="f3"))
    assert _broken(sim, play(sim, "attack", target="f1"))


def test_mana_breaks_no_mana(force: Any) -> None:
    force(HIT)
    sim = facing(*OATH, "shared_skin", "knotted_spite", hits=30)
    swear(sim, "no_mana")
    assert not _broken(sim, play(sim, "attack", "shared_skin"))  # Stamina.
    assert not _broken(sim, play(sim, "guard"))
    assert _broken(sim, play(sim, "attack", "knotted_spite"))


def test_a_broken_oath_is_gone_before_the_blows(force: Any) -> None:
    """What it gave no longer softens the blows of that same turn, and it never takes the last HP."""
    force(MISS)
    sim, plain = facing(*OATH, hits=30), facing(*OATH, hits=30)
    swear(sim, "never_guard")
    setting(sim, "oath", 3)
    swear(plain, "one_foe")
    setting(plain, "oath", 0)
    broken = play(sim, "guard", intent="heavy")
    assert _broken(sim, broken)
    whole = play(plain, "guard", intent="heavy")
    assert broken["result"]["damage"] >= whole["result"]["damage"] > 0
    swear(sim, "never_guard")
    play(sim, "guard", wounds=sim.state.max_hp - 1)
    assert sim.state.hp == 1 and sworn(sim) is None


def test_a_broken_oath_lets_a_blow_through_that_it_stopped(force: Any) -> None:
    """An oath at its most stops a minion's plain blow whole; the turn that breaks it, the blow lands."""
    force(MISS)
    sim = facing(*OATH, hits=30, foes=THREE)
    for foe in the(sim).foes:
        foe.threat = "minion"
    swear(sim, "one_foe")
    setting(sim, "oath", 3)
    the(sim).shades = 1
    kept_turn = play(sim, "attack", target="f1")["events"]
    assert not damage(kept_turn) and not of(kept_turn, "shade_struck")
    done = play(sim, "attack", target="f2")
    assert _broken(sim, done) and damage(done["events"])
    assert len(of(done["events"], "shade_struck")) == 1  # So what meets a blow meets these.


def test_oath_skills_call_in(force: Any) -> None:
    force(HIT)
    sim = facing(*OATH, hits=30)
    why = no(sim, "fight_move", move="attack", target="f1", stat="resolve", skill="call_in_the_oath")
    assert "you have kept no oath yet" in why
    the(sim).own_words["sworn"] = "no_mana"  # Sworn as the first of two moves: no turn of it is kept yet.
    why = no(sim, "fight_move", move="attack", target="f1", stat="resolve", skill="call_in_the_oath")
    assert "you have kept no oath yet" in why
    the(sim).own_words.clear()
    swear(sim, "no_mana")
    setting(sim, "oath", 3)
    force(MISS)
    assert not _broken(sim, play(sim, "attack", "call_in_the_oath"))  # Its own mana breaks nothing.
    force(HIT)
    done = play(sim, "attack", "call_in_the_oath")
    assert struck(done) == 1 + 3 and sworn(sim) is None and kept(sim) == 0
    assert "Your oath ends, unbroken" in ledger_lines(done["events"], DATA)
    assert not [e for e in of(done["events"], "effect_applied") if e["reason"] == "An Oath"]
    swear(sim, "one_foe")  # Another may be sworn.
    assert kept(sim) == 1


# Together, and off ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("together", "tight"), [(True, 2), (False, 1)])
def test_binding_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch, together: bool, tight: int) -> None:
    """An oath kept tightens the knot too, on top of what went through a tie."""
    force(HIT)
    if not together:
        monkeypatch.setattr(binding, "met", lambda state, data, affinity: False)
    sim = pair(*OATH)
    swear(sim, "one_foe")
    assert knot(sim) == (1 if together else 0)
    setting(sim, "knot", 0)
    play(sim, "attack")
    assert knot(sim) == tight


def test_a_kept_oath_ties_nobody(force: Any) -> None:
    force(HIT)
    sim = facing(*KNOT, *OATH, hits=30)
    swear(sim, "one_foe")
    assert kept(sim) == 1 and knot(sim) == 0


def test_binding_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("tie_together", "shared_skin", hits=20, foes=TWO)
    play(sim, "attack", "tie_together")
    play(sim, "attack", "shared_skin")
    play(sim, "attack", intent="strike")
    assert not the(sim).own and not the(sim).own_words and "knot" not in the(sim).counts


def test_a_snapped_tie_replays(force: Any) -> None:
    force(HIT)
    sim = facing(*KNOT, *OATH, foes=TWO)
    for how, skill, more in (
        ("attack", "tie_together", {}),
        ("guard", "swear_an_oath", {"choice": "one_foe"}),
        ("attack", "snap_the_knot", {}),
    ):
        play(sim, how, skill, wounds=sim.state.wounds, **more)
    again = replay(sim.events).fight
    assert again is not None and again.tie is the(sim).tie is None
    assert (again.own, again.own_words, again.counts) == (
        the(sim).own,
        the(sim).own_words,
        the(sim).counts,
    )
    assert the(sim).own_words == {"sworn": "one_foe", "sworn_foe": "f1"}
