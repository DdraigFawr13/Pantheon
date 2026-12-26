"""Shadow's two paths: hidden, and your shadow follows (docs/specs/affinity-own.md J4; MP3.S2, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.effects import chips
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
TWO = (BRUTE, {**HOUND, "threat": "elite"})


def the(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def hidden(sim: Simulation) -> bool:
    return "Hidden" in own.chips(sim.state, DATA)


def percent(sim: Simulation) -> int:
    """What a heavy blow from the first foe would cost now."""
    armed(sim, "heavy")
    return _blow_percent(sim, the(sim).foes[0])


def cast(sim: Simulation, skill: str, how: str = "guard") -> dict[str, Any]:
    sim.state.cooldowns.clear()
    return move(armed(sim), move=how, skill=skill)


def copied(sim: Simulation) -> str | None:
    return the(sim).own_words.get("copies")


# Hidden -----------------------------------------------------------------------------------------------------


def test_hidden_rule(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "unseen")
    seen = percent(sim)
    done = cast(sim, "unseen", "flee")  # An older move hides too, from the exchange's end.
    assert hidden(sim) and "You are hidden" in ledger_lines(done["events"], DATA)
    assert percent(sim) == seen - 8
    done = attack(sim)  # A plain attack: 1 hit and 1 more, and then seen.
    assert struck(done) == 2 and not hidden(sim) and "You are seen" in ledger_lines(done["events"], DATA)
    assert "From hiding: 1 hit more." in done["result"]["summary"]
    assert percent(sim) == seen  # The defence is gone from the next exchange on.
    assert struck(attack(sim)) == 1


def test_only_a_shadow_ward_guard_or_move_hides(force: Any) -> None:
    force(HIT)
    for skill, how, hides in (
        ("unseen", "flee", True),
        ("slip_away", "flee", True),
        ("lift_the_nerve", "guard", True),
        ("lee_side", "guard", False),  # Wind's.
        (None, "guard", False),
    ):
        sim = facing("slip_away", "unseen", "lift_the_nerve", "lee_side")
        move(armed(sim), move=how, **({"skill": skill} if skill else {}))
        assert hidden(sim) == hides, skill
    sim = facing("slip_away", "t2_hexer_dusk_chains")  # A Bind is no ward, guard or move.
    move(armed(sim), move="cast", target="f1", skill="t2_hexer_dusk_chains")
    assert not hidden(sim)


def test_a_miss_a_blow_or_a_guard_keeps_you_hidden_and_a_kill_does_too(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", foes=TWO)
    cast(sim, "slip_away", "flee")
    force(MISS)
    done = attack(sim)
    assert hidden(sim) and struck(done) == 0  # A miss gives nobody away, and the blow that came does not.
    force(HIT)
    done = move(armed(sim, "guard"), move="attack", target="f1")
    assert hidden(sim) and struck(done) == 0  # A guard took it all: nothing is added and nothing is spent.
    the(sim).foes[0].hits_left = 2
    done = attack(sim)
    assert struck(done) == 2 and hidden(sim) and len(the(sim).standing) == 1


def test_the_turn_that_gives_you_away_keeps_the_defence(force: Any) -> None:
    def paid(hide: bool) -> int:
        force(HIT)
        sim = facing("slip_away", foes=TWO)
        if hide:
            cast(sim, "slip_away", "flee")
        return damage(move(armed(sim), move="attack", target="f1")["events"])  # The other one strikes.

    assert paid(True) < paid(False)


def test_hidden_skills(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "unseen_strike", "gutter_step")
    whole = attack(sim, "unseen_strike")
    assert struck(whole) == 2  # A plain Uncommon Strike.
    assert no(sim, "fight_move", move="attack", target="f1", stat="agility", skill="unseen_strike").endswith(
        "cooling down"
    )
    done = move(armed(sim), move="flee", skill="slip_away")
    assert damage(done["events"]) == 0 and hidden(sim)
    sim.state.cooldowns.pop("unseen_strike")
    assert struck(attack(sim, "unseen_strike")) == 4 and not hidden(sim)
    assert no(sim, "fight_move", move="flee", stat="agility", skill="slip_away").endswith("cooling down")


# Your shadow follows ----------------------------------------------------------------------------------------


def awake(**more: Any) -> Simulation:
    """A fight whose shadow has just been woken, by a guard."""
    sim = facing("wake_your_shadow", "shadow_swap", **more)
    done = cast(sim, "wake_your_shadow")
    assert of(done["events"], "foe_hit") == []
    return sim


def test_shadow_self_rule(force: Any) -> None:
    force(HIT)
    sim = awake()
    assert copied(sim) == "guard"  # It copies the guard that woke it first.
    assert own.chips(sim.state, DATA)[-1] == "Your shadow: guards next"
    force(MISS)
    alone = attack(facing("wake_your_shadow"))
    done = attack(sim)
    assert damage(done["events"]) < damage(alone["events"])  # 40 more block.
    assert copied(sim) is None and struck(done) == 0  # A miss is nothing to copy.
    force(HIT)
    assert struck(attack(sim)) == 1 and copied(sim) == "strike"
    done = attack(sim)
    assert [h.get("source") for h in of(done["events"], "foe_hit")] == [None, own.SOURCE]
    assert "Your shadow: strikes next" in own.chips(sim.state, DATA)
    done = move(armed(sim), move="guard")
    assert struck(done) == 1 and copied(sim) == "guard"  # It strikes on a turn you guard, one turn late.


def test_its_block_stops_at_100_and_the_first_foe_standing_takes_its_strike(force: Any) -> None:
    force(HIT)
    sim = awake(foes=TWO)
    move(armed(sim), move="guard")
    assert own.block(sim, 90)[0] == 100
    move(armed(sim), move="attack", target="f2")
    done = move(armed(sim), move="attack", target="f2")
    assert [(h["foe"], h["hits"]) for h in of(done["events"], "foe_hit")] == [("f2", 1), ("f1", 1)]


def test_shadow_self_skills(force: Any) -> None:
    force(HIT)
    sim = facing("wake_your_shadow", "shadow_swap")
    attack(sim)
    assert copied(sim) is None  # Asleep, it copies nothing.
    cast(sim, "wake_your_shadow")
    why = no(sim, "fight_move", move="guard", stat="resolve", skill="wake_your_shadow")
    assert why == "your shadow is awake already"
    attack(sim)
    done = cast(sim, "shadow_swap", "flee")
    assert struck(done) == 2 and damage(done["events"]) == 0  # It costs 2, and no blow lands.
    assert copied(sim) is None
    move(armed(sim), move="guard")
    done = cast(sim, "shadow_swap", "flee")
    assert struck(done) == 0  # A guard it copies does nothing more.


def test_of_two_moves_it_copies_the_clean_hit(force: Any) -> None:
    force(HIT)
    sim = facing("wake_your_shadow", "in_and_out")
    cast(sim, "wake_your_shadow")
    move(armed(sim), move="flee", skill="in_and_out")
    attack(sim)
    assert copied(sim) == "strike"
    cast(sim, "in_and_out", "flee")
    the(sim).first_act = "guard"  # No canon skill gives a second move after a guard yet.
    attack(sim)
    assert copied(sim) == "strike"


def test_the_shadow_felling_the_last_foe_wins_in_that_exchange(force: Any) -> None:
    """The worst case at the exchange's end: nobody is left, so no path runs after it and no blow follows."""
    force(HIT)
    sim = awake(hits=9)
    attack(sim)
    the(sim).foes[0].hits_left = 1
    force(MISS)
    done = attack(sim)
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]
    assert sim.state.fight is None


def test_shadow_paths_meet(force: Any) -> None:
    """Its strike gives nobody away, and gets nothing from hiding."""
    force(HIT)
    sim = facing("slip_away", "wake_your_shadow", foes=TWO)
    cast(sim, "wake_your_shadow")
    assert hidden(sim)
    attack(sim)  # Seen by this one, and it is copied.
    done = cast(sim, "slip_away", "flee")
    assert struck(done) == 1 and hidden(sim)
    force(MISS)
    attack(sim)
    assert hidden(sim)


def test_a_path_that_is_not_carried_does_nothing(force: Any) -> None:
    force(HIT)
    sim = facing("lift_the_nerve")  # Shadow, but no path is started.
    cast(sim, "lift_the_nerve")
    assert not hidden(sim) and the(sim).own == {}
    assert own.chips(sim.state, DATA) == chips(DATA, the(sim))


def test_the_specs_trace_garin_against_one_elite(force: Any) -> None:
    """The spec's Trace: two carried paths from two affinities, turn by turn, and then its worst case."""
    elite = ({**HOUND, "threat": "elite"},)
    sim = facing("slip_away", "unseen_strike", "stoop", foes=elite, hits=3)
    assert set(own.running(sim.state, DATA)) == {"hidden", "momentum"}
    force(HIT)
    done = attack(armed(sim, "strike"))
    assert struck(done) == 1 and damage(done["events"]) == 0  # A clean hit leaves a plain strike no opening.
    assert the(sim).counts["momentum"] == 1
    done = move(armed(sim, "heavy"), move="flee", skill="slip_away")
    assert damage(done["events"]) == 0 and hidden(sim) and the(sim).counts["momentum"] == 2
    done = attack(sim, "unseen_strike")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]

    sim = facing("slip_away", "unseen_strike", "stoop", foes=elite)
    cast(sim, "slip_away", "flee")
    force(MISS)
    for _ in range(2):  # Every attack misses and every blow lands.
        assert damage(attack(armed(sim, "strike"))["events"]) > 0
        assert hidden(sim) and the(sim).counts["momentum"] == 1  # 1 gained and 1 lost each turn.
