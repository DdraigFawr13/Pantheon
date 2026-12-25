"""Answering the move a foe shows, and foes tied to each other: the twelve skills of MP2.S8
(docs/specs/play-types-2.md, Part B, rules 3 and 4; D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import combat, effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import TITAN, hit, stood, ward
from tests.engine.test_play_types_2 import marks, pair, taken
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held as talented
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "interrupt": "storm", "counter_shock": "storm", "heavy_parry": "light", "perfect_parry": "light",
    "read_the_guard": "mind", "think_ahead": "mind", "tie_together": "binding", "tie_them_all": "binding",
    "link_minds": "mind", "link_all_minds": "mind", "blood_link": "blood", "strike_the_link": "blood",
}  # fmt: skip


def foes(sim: Simulation, *hits: int, intents: tuple[str, ...] = ()) -> Simulation:
    """As many foes as `hits`, each with that many left, showing `intents` (else a guard)."""
    assert sim.state.fight is not None
    first = sim.state.fight.foes[0]
    names = ("Ash", "Birch", "Cedar", "Dogwood")
    sim.state.fight.foes[:] = [
        first.model_copy(
            update={
                "id": f"f{n + 1}",
                "name": names[n],
                "hp": left * 35,
                "max_hp": left * 35,
                "conditions": {},
            },
            deep=True,
        )
        for n, left in enumerate(hits)
    ]
    for n, foe in enumerate(sim.state.fight.foes):
        foe.intent = intents[n] if n < len(intents) else "guard"
    return sim


def marked(sim: Simulation, foe: str, condition: str, until: int) -> None:
    assert sim.state.fight is not None
    next(f for f in sim.state.fight.foes if f.id == foe).conditions[condition] = (
        sim.state.fight.exchange + until
    )


def left(sim: Simulation) -> list[int]:
    assert sim.state.fight is not None
    return [f.hits_left for f in sim.state.fight.foes]


def knot(sim: Simulation) -> tuple[str, ...]:
    return tuple(f.id for f in effects.tied(sim.state.fight))


def lines(done: dict[str, Any]) -> list[str]:
    return ledger_lines(done["events"], DATA)


# A foe about to land a heavy blow --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "intent", "hits", "put_on"),
    [
        ("interrupt", "heavy", 1, [("f1", "held", 2)]),
        ("interrupt", "strike", 1, []),
        ("counter_shock", "heavy", 4, []),  # An Uncommon Strike's 2, and 2.
        ("counter_shock", "strike", 2, []),
        ("counter_shock", "guard", 2, []),
    ],
)
def test_a_heavy_blow_is_answered_before_it_lands(
    skill: str, intent: str, hits: int, put_on: list[Any], force: Any
) -> None:
    sim = stood(skill, intent=intent)
    force(Outcome.SUCCESS)
    done = hit(sim, skill)
    assert taken(done) == hits and marks(done) == put_on


def test_an_interrupted_foe_misses_its_next_blow_too(force: Any) -> None:
    sim = stood("interrupt", intent="heavy")
    force(Outcome.SUCCESS)
    hit(sim, "interrupt")
    force(Outcome.FAILURE)
    assert damage(hit(armed(sim, "heavy"))["events"]) == 0
    assert damage(hit(armed(sim, "heavy"))["events"]) > 0


def test_a_held_foe_is_not_about_to_strike(force: Any) -> None:
    """Conduct already gives Storm 1 more on a held foe; the answer adds nothing to it."""
    sim = stood("counter_shock", intent="heavy")
    marked(sim, "f1", "lulled", 3)
    force(Outcome.SUCCESS)
    assert taken(hit(sim, "counter_shock")) == 2


def test_the_guard_is_read(force: Any) -> None:
    for intent, hits in (("guard", 2), ("strike", 1)):
        sim = stood("read_the_guard", intent=intent)
        force(Outcome.SUCCESS)
        assert taken(hit(sim, "read_the_guard")) == hits


# Parries ---------------------------------------------------------------------------------------------------


def test_a_parry_drops_one_blow_and_costs_that_foe(force: Any) -> None:
    sim = foes(pair("heavy_parry"), 30, 30, 30, intents=("strike", "heavy", "heavy"))
    force(Outcome.FAILURE)
    plain = damage(
        move(foes(pair("heavy_parry"), 30, 30, intents=("strike", "heavy")), move="guard")["events"]
    )
    done = ward_as_shown(foes(sim, 30, 30, 30, intents=("strike", "heavy", "heavy")), "heavy_parry")
    assert left(sim) == [30, 29, 30]  # The first heavy blow, not the first blow.
    assert 0 < damage(done["events"]) <= plain
    assert "Heavy Parry: Birch's blow lands on nothing. Birch loses 35 HP" in done["result"]["summary"]
    assert "Birch loses 35 HP (Heavy Parry), 1015 left" in lines(done)


@pytest.mark.parametrize(
    ("skill", "intent", "cost"),
    [("heavy_parry", "strike", 0), ("heavy_parry", "heavy", 1), ("perfect_parry", "strike", 2),
     ("perfect_parry", "heavy", 2), ("perfect_parry", "guard", 0)],
)  # fmt: skip
def test_which_blow_each_parry_meets(skill: str, intent: str, cost: int, force: Any) -> None:
    for outcome in (Outcome.FAILURE, Outcome.SUCCESS):  # It works whatever the roll, as a ward's part does.
        sim = stood(skill, intent=intent)
        force(outcome)
        done = ward_as_shown(sim, skill)
        assert taken(done) == cost
        lands = outcome is Outcome.FAILURE and intent != "guard" and not cost
        assert (damage(done["events"]) > 0) == lands


def ward_as_shown(sim: Simulation, skill: str) -> dict[str, Any]:
    sim.state.wounds = sim.state.mana_spent = 0
    return move(sim, move="guard", skill=skill)


def test_a_parried_foe_strikes_nothing(force: Any) -> None:
    """What waits for whoever strikes does not find it: here the burning of the stance."""
    for skill, marked in (("wickskin", [("f1", "burning", 1)]), ("perfect_parry", [])):
        sim = stood("wickskin", "perfect_parry")
        force(Outcome.FAILURE)
        ward(sim, "wickskin")
        assert marks(ward(sim, "perfect_parry") if skill == "perfect_parry" else hit(armed(sim))) == marked


def test_a_foe_that_cannot_strike_is_not_parried(force: Any) -> None:
    sim = foes(pair("perfect_parry"), 30, 30, intents=("heavy", "strike"))
    marked(sim, "f1", "frightened", 2)
    force(Outcome.FAILURE)
    ward_as_shown(sim, "perfect_parry")
    assert left(sim) == [30, 28]


def test_a_parry_can_end_the_fight_and_is_over_with_the_turn(force: Any) -> None:
    sim = foes(stood("perfect_parry"), 2, intents=("strike",))
    force(Outcome.FAILURE)
    done = ward_as_shown(sim, "perfect_parry")
    assert sim.state.fight is None and of(done["events"], "fight_ended")[0]["result"] == "victory"
    sim = stood("heavy_parry")
    ward(sim, "heavy_parry")  # Nothing heavy came.
    done = hit(armed(sim, "heavy"))
    assert taken(done) == 0 and damage(done["events"]) > 0


def test_a_parry_goes_before_a_shell(force: Any) -> None:
    sim = stood("rimecoat", "perfect_parry")
    force(Outcome.SUCCESS)
    ward(sim, "rimecoat")
    force(Outcome.FAILURE)
    done = ward(sim, "perfect_parry")
    assert of(done["events"], "shell_changed") == [] and damage(done["events"]) == 0


# Thinking ahead --------------------------------------------------------------------------------------------


def test_the_next_two_moves_show_and_come_true(force: Any) -> None:
    sim = pair("think_ahead")
    force(Outcome.SUCCESS)
    done = ward(sim, "think_ahead")
    assert sim.state.fight is not None
    seen = {p["foe"]: p["intents"] for p in of(done["events"], "intents_scouted")}
    assert set(seen) == {"f1", "f2"} and all(len(s) == 2 for s in seen.values())
    assert [[f.intent, *f.intent_queue] for f in sim.state.fight.foes] == list(seen.values())
    assert any(line.startswith("Think Ahead: Titan") for line in lines(done))
    assert "Titan will show" in done["result"]["summary"]
    move(sim, move="guard")
    assert [f.intent for f in sim.state.fight.foes] == [s[1] for s in seen.values()]


def test_moves_already_seen_are_not_drawn_again(force: Any) -> None:
    sim = stood("think_ahead")
    assert sim.state.fight is not None
    foe = sim.state.fight.foes[0]
    foe.intent_queue = ["strike", "guard"]
    force(Outcome.SUCCESS)
    assert of(ward(sim, "think_ahead")["events"], "intents_scouted") == []
    sim = stood("think_ahead")
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent_queue = ["guard"]
    (seen,) = of(ward(sim, "think_ahead")["events"], "intents_scouted")
    assert seen["intents"] == ["guard", "heavy"]  # A guard always shows a heavy blow next.


# Ties that share hits --------------------------------------------------------------------------------------


def test_a_tie_costs_the_other_foe_a_hit(force: Any) -> None:
    sim = foes(pair("tie_together"), 30, 30, 30, intents=("strike", "guard", "strike"))
    force(Outcome.SUCCESS)
    done = hit(sim, "tie_together")
    assert knot(sim) == ("f1", "f2") and left(sim) == [29, 29, 30]  # No guard helps the second.
    assert "Birch loses 35 HP (Tie Together), 1015 left" in lines(done)
    assert "Tie Together: Ash and Birch are tied; a clean hit on one costs the other 1 hit" in lines(done)
    armed(sim)
    sim.state.wounds = 0
    move(sim, move="attack", target="f2")  # Any clean hit, on either.
    assert left(sim) == [28, 28, 30]
    armed(sim)
    move(sim, move="attack", target="f3")
    assert left(sim) == [28, 28, 29]


def test_a_costly_hit_or_one_the_guard_stops_passes_nothing(force: Any) -> None:
    sim = foes(pair("tie_together"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS_AT_COST)
    hit(sim, "tie_together")
    assert knot(sim) == () and left(sim) == [29, 30]
    foes(sim, 30, 30)  # Both guard.
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    assert knot(sim) == ("f1", "f2") and left(sim) == [30, 30]


def test_a_hit_that_fells_still_passes_and_the_tie_is_done(force: Any) -> None:
    sim = foes(pair("tie_together"), 1, 5, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    done = hit(sim, "tie_together")
    assert left(sim) == [0, 4] and knot(sim) == ()
    assert "tied" not in "".join(_panel(sim.state)["effects"])
    assert "Ash is down." in done["result"]["summary"]
    hit_on = move(armed(sim), move="attack", target="f2")
    assert left(sim) == [0, 3] and taken(hit_on, "f1") == 0


def test_the_last_foe_can_fall_through_the_tie(force: Any) -> None:
    sim = foes(pair("tie_together"), 1, 1, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    done = hit(sim, "tie_together")
    assert sim.state.fight is None and of(done["events"], "fight_ended")[0]["result"] == "victory"


def test_three_are_tied_and_a_hit_goes_through_once_a_turn(force: Any) -> None:
    sim = foes(pair("tie_them_all", "static_coat"), 30, 30, 30, 30, intents=("strike",) * 4)
    force(Outcome.SUCCESS)
    done = hit(sim, "tie_them_all")
    assert knot(sim) == ("f1", "f2", "f3")
    # Its own hit, its form's second foe, and 1 through the tie for each of the others.
    assert left(sim) == [29, 28, 29, 30]
    assert [p["foe"] for p in of(done["events"], "foe_hit") if p.get("source") == "tie"] == ["f2", "f3"]
    armed(sim)
    move(sim, move="flee", skill="static_coat")  # A second move, in the same turn as the next hit.
    hit(sim)
    assert left(sim) == [28, 27, 28, 30]


def test_two_hits_in_one_turn_pass_one(force: Any) -> None:
    sim = foes(pair("tie_together"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    armed(sim)
    assert sim.state.fight is not None and sim.state.fight.tie is not None
    sim.state.fight.tie.passed = sim.state.fight.exchange  # As if a first move had gone through it.
    hit(sim)
    assert left(sim) == [28, 29]
    armed(sim)
    hit(sim)
    assert left(sim) == [27, 28]


def test_a_new_tie_replaces_the_old_and_the_same_one_stays(force: Any) -> None:
    sim = foes(pair("tie_together", "link_minds"), 30, 30, 30, intents=("strike",) * 3)
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    assert of(hit(armed(sim), "tie_together")["events"], "tie_changed") == []
    sim.state.wounds = 0
    move(armed(sim), move="attack", target="f3", skill="link_minds")
    assert sim.state.fight is not None and sim.state.fight.tie is not None
    assert sim.state.fight.tie.name == "Link Minds" and set(knot(sim)) == {"f1", "f3"}
    before = left(sim)
    sim.state.wounds = 0
    hit(armed(sim))
    assert left(sim) == [before[0] - 1, *before[1:]]  # This tie passes no hits.


def test_one_foe_is_just_hit(force: Any) -> None:
    for skill in ("tie_together", "tie_them_all", "link_minds"):
        sim = stood(skill)
        force(Outcome.SUCCESS)
        said = move_rule(sim.state, DATA, {"move": "attack", "target": "f1", "skill": skill})
        assert "there is no other foe to tie it to" in said and "A success ties" not in said
        done = hit(sim, skill)
        assert taken(done) == 1 and of(done["events"], "tie_changed") == []


# Ties that share conditions ---------------------------------------------------------------------------------


def test_what_goes_on_one_mind_goes_on_the_other(force: Any) -> None:
    sim = foes(pair("link_minds", "wrong_friend"), 30, 30, 30, intents=("strike",) * 3)
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    assert knot(sim) == ("f1", "f2") and left(sim) == [29, 30, 30]
    done = hit(armed(sim), "wrong_friend")
    assert marks(done) == [("f1", "confused", 2), ("f2", "confused", 2)]
    assert "Link Minds: confused (2) on Birch" in lines(done)
    assert left(sim) == [28, 30, 30]


def test_all_minds_are_shaken_at_once(force: Any) -> None:
    sim = foes(pair("link_all_minds"), 30, 30, 30, 30, intents=("strike",) * 4)
    force(Outcome.SUCCESS)
    done = hit(sim, "link_all_minds")
    assert sorted(marks(done)) == [(f, "shaken", 2) for f in ("f1", "f2", "f3")]
    assert left(sim) == [29, 29, 30, 30]  # Its form reaches a second foe.


def test_a_held_foes_linked_one_is_held_before_the_blows(force: Any) -> None:
    sim = foes(pair("link_minds", "interrupt"), 30, 30, intents=("heavy", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    foes_now = sim.state.fight
    assert foes_now is not None
    foes_now.foes[0].intent, foes_now.foes[1].intent = "heavy", "strike"
    done = hit(sim, "interrupt")
    assert sorted(marks(done)) == [("f1", "held", 2), ("f2", "held", 2)]
    assert damage(done["events"]) == 0


def test_a_mark_put_on_at_the_end_of_the_turn_is_shared(force: Any) -> None:
    """The stance marks whoever strikes; the linked foe only stood there."""
    sim = foes(pair("link_minds", "wickskin"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    ward(sim, "wickskin")
    force(Outcome.FAILURE)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent, sim.state.fight.foes[1].intent = "strike", "guard"
    before = left(sim)
    done = hit(sim)
    assert sorted(marks(done)) == [("f1", "burning", 1), ("f2", "burning", 1)]
    assert left(sim) == [n - 1 for n in before]
    assert "Birch is burning." in done["result"]["summary"]


def test_what_a_ward_puts_on_a_striker_is_shared(force: Any) -> None:
    sim = foes(pair("link_minds", "frost_shell"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    foes(sim, 30, 30, intents=("strike", "guard"))
    assert marks(ward_as_shown(sim, "frost_shell")) == [("f1", "chilled", 2), ("f2", "chilled", 2)]


def test_a_longer_mark_stays_and_a_lingering_one_is_lengthened_once(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = foes(pair("link_minds", "wrong_friend"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    marked(sim, "f2", "confused", 5)
    assert marks(hit(armed(sim), "wrong_friend")) == [("f1", "confused", 2)]
    monkeypatch.setattr("pantheon.engine.talents.kind", lambda state, data: "lingering")
    monkeypatch.setattr("pantheon.engine.talents.params", lambda state, data: {"exchanges": 1})
    foes(sim, 30, 30, intents=("strike", "strike"))
    assert marks(hit(sim, "wrong_friend")) == [("f1", "confused", 3), ("f2", "confused", 3)]


def test_when_one_bleeds_both_do_and_nothing_else_is_shared(force: Any) -> None:
    sim = foes(pair("blood_link", "wrong_friend"), 30, 30, 30, intents=("strike",) * 3)
    force(Outcome.SUCCESS)
    done = hit(sim, "blood_link")
    assert marks(done) == [("f1", "bleeding", 2), ("f2", "bleeding", 2)]
    assert left(sim) == [28, 29, 30]  # The hit, and what the bleeding costs each.
    assert marks(hit(armed(sim), "wrong_friend")) == [("f1", "confused", 2)]


def test_the_link_is_struck_only_while_two_stand(force: Any) -> None:
    sim = foes(pair("blood_link", "strike_the_link"), 30, 30, 30, intents=("strike",) * 3)
    force(Outcome.SUCCESS)
    assert taken(hit(sim, "strike_the_link")) == 2
    hit(armed(sim), "blood_link")
    assert sum(p["hits"] for p in of(hit(armed(sim), "strike_the_link")["events"], "foe_hit")
               if p["foe"] == "f1" and "source" not in p) == 3  # fmt: skip
    assert sim.state.fight is not None
    sim.state.fight.foes[1].hits_left = 0
    sim.state.fight.foes[0].conditions = {}
    assert taken(hit(armed(sim), "strike_the_link")) == 2


def test_what_a_companion_does_is_not_shared(force: Any) -> None:
    """Only events before the companion acts are read, so a mark that is there already is left alone."""
    sim = foes(pair("link_minds"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    marked(sim, "f1", "prone", 3)
    assert marks(hit(armed(sim))) == []


def test_a_tie_that_shares_hits_shares_no_marks(force: Any) -> None:
    sim = foes(pair("tie_together", "wrong_friend"), 30, 30, intents=("strike", "strike"))
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    assert marks(hit(armed(sim), "wrong_friend")) == [("f1", "confused", 2)]
    assert left(sim) == [28, 28]
    force(Outcome.SUCCESS_AT_COST)
    done = hit(armed(sim))
    assert taken(done) == 1 and taken(done, "f2") == 0  # A tie that is up needs a clean hit too.


# With Talents and Oaths ------------------------------------------------------------------------------------


def test_a_hit_goes_through_once_over_a_second_move(force: Any) -> None:
    sim = foes(fight(talented("second_wind", "tie_together"), *("strike",) * 2), 30, 30)
    sim.emit("wind_caught", {"name": "Mine"})
    force(Outcome.SUCCESS)
    first = hit(armed(sim), "tie_together")
    assert first["result"]["second_move"] and left(sim) == [29, 29]
    second = hit(sim)
    assert "second_move" not in second["result"] and left(sim) == [28, 29]
    hit(armed(sim))
    assert left(sim) == [27, 28]


def test_skills_used_the_wrong_way_round_keep_their_rules(force: Any) -> None:
    sim = foes(fight(talented("wrong_way_round", "tie_together"), *("strike",) * 2), 30, 30)
    force(Outcome.SUCCESS)
    move(armed(sim), move="guard", skill="tie_together", talent=True)
    assert set(knot(sim)) == {"f1", "f2"}
    sim = foes(fight(talented("wrong_way_round", "think_ahead"), *("strike",) * 2), 30, 30)
    done = move(armed(sim), move="attack", target="f1", skill="think_ahead", talent=True)
    assert len(of(done["events"], "intents_scouted")) == 2
    sim = foes(fight(talented("wrong_way_round", "perfect_parry"), *("strike",) * 2), 30, 30)
    move(armed(sim, "heavy"), move="attack", target="f2", skill="perfect_parry", talent=True)
    assert left(sim)[0] == 28


def test_a_parried_blow_counts_as_stopped(force: Any) -> None:
    """Turned Edge readies its bonus on a guard that stopped every blow, the only one here a parried one."""
    sim = foes(fight(talented("turned_edge", "perfect_parry"), "strike"), 30)
    force(Outcome.SUCCESS)
    move(armed(sim), move="guard", skill="perfect_parry")
    assert sim.state.fight is not None and sim.state.fight.riposte


def test_a_foe_felled_by_a_parry_is_not_hit_again(force: Any) -> None:
    sim = foes(fight(talented("spare_motion", "perfect_parry"), *("strike",) * 2), 2, 30)
    force(Outcome.SUCCESS)
    done = move(armed(sim), move="guard", skill="perfect_parry", talent=True)
    assert [(p["foe"], p["hits"]) for p in of(done["events"], "foe_hit")] == [("f1", 2)]


@pytest.mark.parametrize("skill", ["perfect_parry", "tie_together"])
def test_foes_felled_either_way_count_for_an_oath(skill: str, force: Any, monkeypatch: Any) -> None:
    counted: list[int] = []
    plain = combat._oath_regen

    def spy(sim: Simulation, dropped: int = 0, *more: Any) -> dict[str, int]:
        counted.append(dropped)
        return plain(sim, dropped, *more)

    monkeypatch.setattr(combat, "_oath_regen", spy)
    sim = foes(pair(skill), 2, 1)
    force(Outcome.SUCCESS)
    armed(sim)
    ward_as_shown(sim, skill) if skill == "perfect_parry" else hit(sim, skill)
    assert counted == [1] and sorted(left(sim)) == [0, 1]


# The words, saves and data ---------------------------------------------------------------------------------


def test_the_preview_says_what_the_turn_does(force: Any) -> None:
    sim = foes(pair(*NEW), 30, 30, 30, intents=("strike", "heavy", "guard"))

    def said(skill: str | None, target: str = "f1", how: str = "attack") -> str:
        return move_rule(sim.state, DATA, {"move": how, "target": target, "skill": skill})

    assert "It answers Birch now." in said("heavy_parry", how="guard")
    assert "It answers Ash now." in said("perfect_parry", how="guard")
    assert "It answers" not in said("think_ahead", how="guard")
    assert "if it is about to land a heavy blow" in said("counter_shock", "f2")
    assert "A success ties it to Birch. A success also costs Birch 35 HP." in said("tie_together")
    assert "A success ties it to Birch and Cedar. A success also costs Birch and Cedar 35 HP each." in said(
        "tie_them_all"
    )
    assert "A success ties it to Ash." in said("link_minds", "f3") and "also costs" not in said("link_minds")
    assert "also costs" not in said("tie_together", "f3")  # Its guard stops the hit.
    assert "if it is tied to another foe" in said("strike_the_link")
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    armed(sim)
    assert "A success also costs Ash 35 HP." in said(None, "f2") and "also costs" not in said(None, "f3")
    assert _panel(sim.state)["effects"] == [
        "Tie Together: Ash and Birch are tied; a clean hit on one costs the other 1 hit"
    ]
    assert "No foe shows a blow it answers now." in said("heavy_parry", how="guard")


def test_the_skills_read_the_same_everywhere() -> None:
    said = {
        "heavy_parry": "Heavy Parry: the first heavy blow lands on nothing, and that foe loses 1 hit",
        "perfect_parry": "Perfect Parry: the first blow of any kind lands on nothing, "
        "and that foe loses 2 hits",
        "think_ahead": "Think Ahead: see each foe's next 2 moves",
        "tie_together": "Tie Together: ties it to the next foe: a clean hit on one costs the other 1 hit",
        "tie_them_all": "Tie Them All: ties up to 3 foes: a clean hit on one costs each of the others 1 hit",
        "link_minds": "Link Minds: ties it to the next foe: what you put on one goes on both",
        "link_all_minds": "Link All Minds: ties up to 3 foes: what you put on one goes on all of them",
        "blood_link": "Blood Link: ties it to the next foe: when one bleeds, both bleed",
    }
    for skill, words in said.items():
        assert words in skill_words(character(skill, rules=CANON).state, DATA, skill)


def test_a_tie_ends_with_the_fight_and_a_saved_one_replays(force: Any) -> None:
    sim = fight(character("tie_together", rules=CANON), "strike", "strike", foes=(TITAN, TITAN))
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    hit(armed(sim))
    folded = replay(sim.events)
    assert folded.fight is not None and sim.state.fight is not None
    assert folded.fight.tie == sim.state.fight.tie is not None
    assert [f.hits_left for f in folded.fight.foes] == left(sim)
    force(Outcome.TRIUMPH)
    move(sim, move="flee")
    fight(sim, "strike", foes=(HOUND,))
    assert sim.state.fight.tie is None


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S8 has no tie, and goes on the same."""
    sim = pair("dig_in")
    force(Outcome.SUCCESS)
    ward(sim, "dig_in")
    saved = sim.state.model_dump()
    del saved["fight"]["tie"]
    loaded = GameState.model_validate(saved)
    assert loaded.fight is not None and loaded.fight.tie is None and loaded == sim.state
    done = hit(armed(sim))
    assert taken(done, "f2") == 0 and of(done["events"], "tie_changed") == []


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_interrupt", {"when": {"foe_intent": "guard"}}, "foe_intent is one of ['strike', 'heavy']"),
        ("own_heavy_parry", {"intent": "soft"}, "an answer meets one of ['strike', 'heavy', 'any']"),
        ("own_heavy_parry", {"hits": 0}, "an answer costs the foe 1 hit or more"),
        ("own_think_ahead", {"intents": 0}, "a foresee shows 1 move or more"),
        ("own_tie_together", {"foes": 1}, "a tie holds 2 foes or more"),
        ("own_tie_together", {"shares": "luck"}, "a tie shares one of ['hits', 'conditions', 'bleeding']"),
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
