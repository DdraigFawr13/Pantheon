"""Effects that wait, and foes sent out of the world: the ten skills of MP2.S9 (docs/specs/play-types-2.md,
Part B, rule 5; D-198).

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
from tests.engine.test_answers_and_ties import foes, left, lines, marked
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_own import facing
from tests.engine.test_play_types import TITAN, hit, no, stood, ward
from tests.engine.test_play_types_2 import marks, pair, taken
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held as talented
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "delayed_blast": "flame", "detonate": "flame", "start_a_rockslide": "stone", "avalanche": "stone",
    "healing_seed": "growth", "early_harvest": "growth", "borrow_strength": "binding",
    "pass_the_debt": "binding", "exile": "space", "strike_the_fallen": "space",
}  # fmt: skip


def quiet(sim: Simulation) -> dict[str, Any]:
    """An exchange in which the character only swings, and the swing misses."""
    return hit(armed(sim, "guard"))


def waits(sim: Simulation) -> list[tuple[str, int]]:
    return [(e.name, e.left) for e in effects.waiting(sim.state.fight)]


def exile(sim: Simulation, target: str = "f1") -> dict[str, Any]:
    sim.state.wounds = sim.state.mana_spent = 0
    return move(sim, move="cast", target=target, skill="exile")


def healed(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal")


def part(sim: Simulation, percent: int) -> int:
    return math.ceil(sim.state.max_hp * percent / 100)


# What waits ------------------------------------------------------------------------------------------------


def test_a_blast_lands_at_the_end_of_the_second_turn_after(force: Any) -> None:
    sim = foes(pair("delayed_blast"), 30, 30)
    force(Outcome.FAILURE)  # It is set whatever the roll, as a ward's part is.
    ward(sim, "delayed_blast")
    seen = []
    for _ in range(2):
        seen.append(waits(sim))
        done = quiet(sim)
    assert seen == [[("Delayed Blast", n)] for n in (2, 1)] and waits(sim) == []
    assert left(sim) == [27, 30]
    assert (
        "Delayed Blast lands. Ash loses 105 HP from Delayed Blast and has 945 left."
        in (done["result"]["summary"])
    )
    assert [n for n in lines(done) if "Blast" in n] == [
        "[bold]Delayed Blast lands[/bold]", "Ash loses 105 HP (Delayed Blast), 945 left"
    ]  # fmt: skip


def test_an_avalanche_reaches_every_foe_past_its_guard(force: Any) -> None:
    sim = foes(pair("avalanche"), 30, 1, 30)
    force(Outcome.FAILURE)
    ward(sim, "avalanche")
    for _ in range(3):
        quiet(sim)
    assert left(sim) == [28, 0, 28]


@pytest.mark.parametrize(("guards", "hits"), [(0, 1), (1, 2), (2, 3), (3, 4)])
def test_a_rockslide_grows_with_each_guard_after_it(guards: int, hits: int, force: Any) -> None:
    sim = stood("start_a_rockslide")
    force(Outcome.FAILURE)
    ward(sim, "start_a_rockslide")
    for n in range(3):
        done = move(armed(sim), move="guard") if n < guards else quiet(sim)
        if n < guards:
            assert f"Rockslide grows to {n + 2} hits." in done["result"]["summary"]
    assert left(sim) == [30 - hits]


def test_a_rockslide_stops_at_its_most(force: Any) -> None:
    sim = stood("start_a_rockslide")
    force(Outcome.FAILURE)
    ward(sim, "start_a_rockslide")
    for amount in (2, 3, 4, 4):
        effects.grow_waiting(sim)
        assert effects.waiting(sim.state.fight)[0].params["amount"] == amount
    assert "more for each guard" not in " ".join(_panel(sim.state)["effects"])


def test_a_seed_heals_and_never_past_full(force: Any) -> None:
    for wounds, back in ((40, None), (3, 3), (0, 0)):
        sim = stood("healing_seed", intent="guard")
        force(Outcome.FAILURE)
        ward(sim, "healing_seed")
        quiet(sim)
        quiet(sim)
        sim.state.wounds = wounds
        done = move(armed(sim, "guard"), move="attack", target="f1")
        want = part(sim, 15) if back is None else back
        assert healed(done) == want and sim.state.wounds == wounds - want and waits(sim) == []
        said = f"Healing Seed heals {want} HP." if want else "Healing Seed lands, with nothing to heal."
        assert said in done["result"]["summary"]


def test_a_seed_does_not_raise_the_downed_and_a_blast_goes_on(force: Any) -> None:
    sim = stood("healing_seed", "delayed_blast", intent="guard")
    force(Outcome.FAILURE)
    ward(sim, "healing_seed")
    quiet(sim)
    ward(sim, "delayed_blast")
    sim.state.wounds = sim.state.max_hp
    sim.emit("downed", {"reason": "a test"})
    downed_exchange(armed(sim, "guard"))
    assert sim.state.downed and waits(sim) == [("Delayed Blast", 1)]
    assert "Delayed Blast lands." in downed_exchange(armed(sim, "guard"))["summary"]
    assert left(sim) == [27]


def test_one_waits_for_each_skill_and_another_beside_it(force: Any) -> None:
    sim = stood("delayed_blast", "healing_seed")
    force(Outcome.FAILURE)
    ward(sim, "delayed_blast")
    assert no(sim, move="guard", skill="delayed_blast") == (
        "Delayed Blast is still waiting: in 2 turns the first foe loses 3 hits"
    )
    ward(sim, "healing_seed")
    assert waits(sim) == [("Delayed Blast", 1), ("Healing Seed", 3)]


def test_a_blast_can_win_the_fight_and_what_waits_is_lost_with_it(force: Any) -> None:
    sim = stood("delayed_blast", "healing_seed", intent="guard", hits=2)
    force(Outcome.FAILURE)
    ward(sim, "delayed_blast")
    ward(sim, "healing_seed")
    done = quiet(sim)
    assert [p["result"] for p in of(done["events"], "fight_ended")] == ["victory"]
    assert healed(done) == 0 and sim.state.fight is None
    fight(sim, "strike", foes=(HOUND,))
    assert waits(sim) == []


def test_a_blast_wakes_a_sleeper(force: Any) -> None:
    sim = stood("delayed_blast")
    force(Outcome.FAILURE)
    ward(sim, "delayed_blast")
    quiet(sim)
    marked(sim, "f1", "lulled", 5)
    assert [p["condition"] for p in of(quiet(sim)["events"], "condition_ended")] == ["lulled"]


# Now -------------------------------------------------------------------------------------------------------


def test_detonate_lands_it_after_its_own_hit(force: Any) -> None:
    sim = foes(pair("delayed_blast", "detonate", "avalanche"), 30, 30)
    force(Outcome.FAILURE)
    ward(sim, "avalanche")
    ward(sim, "delayed_blast")
    assert hit(sim, "detonate")["events"] and len(waits(sim)) == 2  # A miss leaves them where they are.
    armed(sim)
    force(Outcome.SUCCESS)
    done = hit(sim, "detonate")
    assert waits(sim) == [] and (taken(done), taken(done, "f2")) == (6, 2)
    assert done["result"]["foe_hp_left"] == left(sim)[0] * 35


def test_a_detonated_blast_goes_to_the_next_foe_and_wins(force: Any) -> None:
    sim = foes(pair("delayed_blast", "detonate"), 1, 3)
    force(Outcome.FAILURE)
    ward(sim, "delayed_blast")
    armed(sim)
    force(Outcome.SUCCESS)
    done = hit(sim, "detonate")
    assert (taken(done), taken(done, "f2")) == (1, 3)
    assert [p["result"] for p in of(done["events"], "fight_ended")] == ["victory"]


def test_a_detonated_hit_goes_through_no_tie(force: Any) -> None:
    """Only the character's own clean hit goes through one, once: 1 of its own and 3 of the blast here."""
    sim = foes(pair("delayed_blast", "detonate", "tie_together"), 30, 30)
    force(Outcome.SUCCESS)
    ward(sim, "delayed_blast")
    hit(armed(sim), "tie_together")
    done = hit(armed(sim), "detonate")
    assert (taken(done), taken(done, "f2")) == (4, 1)


def test_early_harvest_brings_the_seed_now_and_heals_on(force: Any) -> None:
    sim = stood("healing_seed", "early_harvest", intent="guard")
    force(Outcome.FAILURE)
    ward(sim, "healing_seed")
    sim.state.wounds = 40
    done = move(armed(sim, "guard"), move="guard", skill="early_harvest")
    assert healed(done) == part(sim, 15) + part(sim, 3) and waits(sim) == []
    assert [healed(quiet_at(sim, 40)) for _ in range(3)] == [part(sim, 3), part(sim, 3), 0]


def quiet_at(sim: Simulation, wounds: int) -> dict[str, Any]:
    sim.state.wounds = wounds
    return move(armed(sim, "guard"), move="attack", target="f1")


# Debts -----------------------------------------------------------------------------------------------------


def test_borrowed_strength_is_paid_back(force: Any) -> None:
    sim = stood("borrow_strength", intent="guard")
    force(Outcome.FAILURE)
    ward(sim, "borrow_strength")
    boosts, said = [], []
    for _ in range(4):
        assert sim.state.fight is not None
        boosts.append(sum(n for _, n in effects.bonus_of(sim.state.fight, "attack")))
        done = quiet(sim)
        said.append(
            (damage(done["events"]), "Borrow Strength costs the character" in done["result"]["summary"])
        )
    assert boosts == [25, 25, 25, 0]
    assert said == [(0, False), (0, False), (part(sim, 10), True), (0, False)]
    assert waits(sim) == []


def test_a_debt_never_takes_the_last_hp(force: Any) -> None:
    for hp, paid in ((3, 2), (1, 0)):
        sim = stood("borrow_strength", intent="guard")
        force(Outcome.FAILURE)
        ward(sim, "borrow_strength")
        quiet(sim)
        quiet(sim)
        sim.state.wounds = sim.state.max_hp - hp
        done = move(armed(sim, "guard"), move="attack", target="f1")
        assert damage(done["events"]) == paid and sim.state.hp == 1 and not sim.state.downed


@pytest.mark.parametrize("way", ["win", "flee", "story"])
def test_a_debt_is_called_in_as_the_fight_ends(way: str, force: Any) -> None:
    sim = stood("borrow_strength", hits=1)
    force(Outcome.SUCCESS)
    ward(sim, "borrow_strength")
    sim.state.wounds = 0
    owed = part(sim, 10)
    if way == "story":
        ended = apply_tool(sim, "end_fight", {"reason": "they break off"})
        assert ended.accepted and ended.data["summary"].endswith(f"costs the character {owed} HP.")
    else:
        done = hit(armed(sim)) if way == "win" else move(armed(sim), move="flee")
        assert f"Borrow Strength costs the character {owed} HP." in done["result"]["summary"]
    assert sim.state.fight is None and sim.state.wounds == owed


def test_a_fight_that_ends_with_no_debt_says_nothing(force: Any) -> None:
    sim = stood("borrow_strength")
    assert apply_tool(sim, "end_fight", {"reason": "they break off"}).data == {"fight_over": True}


def test_the_debt_is_passed_on(force: Any) -> None:
    sim = stood("borrow_strength", "pass_the_debt")
    force(Outcome.SUCCESS)
    assert taken(hit(sim, "pass_the_debt")) == 1  # Nothing owed, a plain hit.
    ward(sim, "borrow_strength")
    done = hit(armed(sim), "pass_the_debt")
    assert taken(done) == 3 and waits(sim) == []
    for _ in range(3):
        done = quiet(sim)
        assert not [p for p in of(done["events"], "effect_applied") if p["source"] == effects.LATER]


def test_a_debt_stays_when_the_guard_stops_the_hit_and_goes_with_a_felling_one(force: Any) -> None:
    sim = stood("borrow_strength", "pass_the_debt")
    force(Outcome.SUCCESS)
    ward(sim, "borrow_strength")
    assert taken(hit(armed(sim, "guard"), "pass_the_debt")) == 0 and len(waits(sim)) == 1
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 1
    done = hit(armed(sim), "pass_the_debt")
    assert sim.state.fight is None and sim.state.wounds == 0 and damage(done["events"]) == 0


def test_detonate_never_hurries_a_debt(force: Any) -> None:
    sim = stood("borrow_strength", "delayed_blast", "detonate")
    force(Outcome.SUCCESS)
    ward(sim, "borrow_strength")
    ward(sim, "delayed_blast")
    done = hit(armed(sim), "detonate")
    assert taken(done) == 4 and waits(sim) == [("Borrow Strength", 1)]


# Exile -----------------------------------------------------------------------------------------------------


def test_an_exiled_foe_is_gone_two_turns_and_comes_back_down(force: Any) -> None:
    sim = foes(pair("exile", "strike_the_fallen"), 30, 30, intents=("heavy", "guard"))
    force(Outcome.SUCCESS)
    first = exile(sim)
    assert damage(first["events"]) == 0 and marks(first) == [("f1", "away", 2)]  # Its blow never comes.
    assert "Ash is away." in first["result"]["summary"] and "held" not in first["result"]["summary"]
    foes_show(sim, "heavy", "guard")
    assert no(sim, move="attack", target="f1") == "target must be one of ['f2']"
    second = move(sim, move="attack", target="f2")
    assert damage(second["events"]) == 0 and marks(second) == [("f1", "prone", 2)]
    assert "Ash is back, and prone." in second["result"]["summary"]
    assert "Ash is back, and prone" in lines(second)
    foes_show(sim, "strike", "guard")
    force(Outcome.FAILURE)
    halved = damage(hit(sim)["events"])
    foes_show(sim, "strike", "guard")
    assert halved == damage(hit(sim)["events"])
    foes_show(sim, "strike", "guard")
    assert 0 < halved < damage(hit(sim)["events"])  # Prone for two turns, then up.


def foes_show(sim: Simulation, *intents: str) -> None:
    assert sim.state.fight is not None
    for foe, intent in zip(sim.state.fight.foes, intents, strict=True):
        foe.intent = intent


def test_the_fallen_are_struck_harder(force: Any) -> None:
    sim = stood("strike_the_fallen")
    force(Outcome.SUCCESS)
    assert taken(hit(sim, "strike_the_fallen")) == 1
    marked(sim, "f1", "prone", 3)
    assert taken(hit(sim, "strike_the_fallen")) == 2


def test_with_every_foe_away_the_turn_still_runs(force: Any) -> None:
    sim = stood("exile", "delayed_blast", "tie_together")
    force(Outcome.SUCCESS)
    exile(sim)
    before = sim.state.fight.exchange if sim.state.fight else 0
    assert no(sim, move="attack", target="f1") == (
        "every foe is out of the world this turn; guard, cast on yourself or flee"
    )
    done = move(armed(sim, "heavy"), move="guard")
    assert sim.state.fight is not None and sim.state.fight.exchange == before + 1
    assert damage(done["events"]) == 0 and "Titan is out of the world" in done["result"]["summary"]


def test_nothing_reaches_a_foe_that_is_away(force: Any) -> None:
    """Not a bolt that jumps on, a tie, a mark that spreads or its own burning."""
    sim = foes(pair("exile", "chain_lightning", "tie_together", "tinderline"), 30, 30, 30)
    force(Outcome.SUCCESS)
    hit(sim, "tie_together")
    marked(sim, "f2", "burning", 5)
    foes_show(sim, "strike", "strike", "strike")
    exile(sim, "f2")
    foes_show(sim, "strike", "strike", "strike")
    now = left(sim)[1]
    hit(sim, "chain_lightning")
    assert left(sim)[1] == now
    sim = foes(pair("exile", "tinderline"), 30, 30, 30, intents=("strike", "strike", "strike"))
    exile(sim, "f2")
    foes_show(sim, "strike", "strike", "strike")
    assert [m[0] for m in marks(hit(sim, "tinderline")) if m[1] == "burning"] == ["f1", "f3"]


def test_a_due_blast_waits_for_a_foe_to_come_back(force: Any) -> None:
    sim = stood("exile", "delayed_blast", intent="guard")
    force(Outcome.SUCCESS)
    ward(sim, "delayed_blast")
    sim.emit(
        "self_effect_applied", {**effects.waiting(sim.state.fight)[0].model_dump(), "left": 1, "tag": ""}
    )
    exile(sim)
    assert waits(sim) == [("Delayed Blast", 1)] and left(sim) == [30]
    move(armed(sim, "guard"), move="guard")
    assert waits(sim) == [("Delayed Blast", 1)] and left(sim) == [30]  # Still gone as that turn ends.
    force(Outcome.FAILURE)
    quiet(sim)
    assert waits(sim) == [] and left(sim) == [27]


def test_a_foe_just_let_go_cannot_be_sent_away(force: Any) -> None:
    sim = stood("exile")
    assert sim.state.fight is not None
    sim.state.fight.held_last = ["f1"]
    force(Outcome.SUCCESS)
    done = exile(sim)
    assert marks(done) == [] and "shakes off the hold" in done["result"]["summary"]


def test_a_failed_exile_does_nothing(force: Any) -> None:
    sim = stood("exile")
    force(Outcome.FAILURE)
    done = exile(sim)
    assert marks(done) == [] and damage(done["events"]) > 0


def test_linked_minds_are_exiled_together(force: Any) -> None:
    sim = foes(pair("exile", "link_minds"), 30, 30, 30)
    foes_show(sim, "strike", "strike", "strike")
    force(Outcome.SUCCESS)
    hit(sim, "link_minds")
    assert marks(exile(sim)) == [("f1", "away", 2), ("f2", "away", 2)]


# Words, saves and data -------------------------------------------------------------------------------------


def test_the_preview_says_what_the_turn_does(force: Any) -> None:
    sim = stood("delayed_blast", "detonate", "borrow_strength", "pass_the_debt")

    def said(skill: str) -> str:
        return move_rule(sim.state, DATA, {"move": "attack", "target": "f1", "skill": skill, "stat": "vigor"})

    assert "Detonate: nothing is waiting on a clean hit" in said("detonate")
    assert "Pass the Debt: you owe no debt on a clean hit" in said("pass_the_debt")
    force(Outcome.SUCCESS)
    ward(sim, "delayed_blast")
    ward(sim, "borrow_strength")
    assert "Detonate: Delayed Blast lands now on a clean hit" in said("detonate")
    assert "Pass the Debt: +70 HP if you owe a debt, and you pay nothing" in said("pass_the_debt")
    up = _panel(sim.state)["effects"]
    assert "Delayed Blast: at the end of this turn the first foe loses 3 hits" in up
    assert "Borrow Strength: in 3 turns you pay 10 % HP, never your last" in up


def test_the_skills_read_the_same_everywhere() -> None:
    state = character(rules=CANON).state
    words = {s: skill_words(state, DATA, s) for s in NEW}
    for skill, says in {
        "delayed_blast": "Delayed Blast: in 2 turns the first foe loses 3 hits on you when cast",
        "detonate": "Detonate: what you have waiting lands now on a clean hit",
        "start_a_rockslide": "loses 1 hit, and 1 more for each guard until then, to 4",
        "avalanche": "in 3 turns every foe loses 2 hits",
        "healing_seed": "in 3 turns you heal 15 % HP",
        "early_harvest": "Early Harvest: what you have waiting lands now when cast",
        "borrow_strength": "in 3 turns you pay 10 % HP, never your last",
        "pass_the_debt": "+2 hits if you owe a debt, and you pay nothing on a clean hit",
        "exile": "sends a foe out of the world for 2 exchanges, and it comes back prone for 2 exchanges",
        "strike_the_fallen": "Strike the Fallen: +1 hit on a clean hit, if it is prone",
    }.items():
        assert says in words[skill], words[skill]
    assert "holds" not in words["exile"]


def test_a_saved_fight_replays(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = pair("start_a_rockslide", "borrow_strength", "exile", "early_harvest")
    move(sim, move="guard", skill="start_a_rockslide")
    move(sim, move="guard", skill="borrow_strength")
    move(sim, move="cast", target="f1", skill="exile")
    folded = replay(sim.events)
    assert folded.fight is not None and sim.state.fight is not None
    assert folded.fight.self_effects == sim.state.fight.self_effects
    assert [f.conditions for f in folded.fight.foes] == [{"away": 1}, {}]
    assert waits(sim) == [("Rockslide", 1), ("Borrow Strength", 2)]


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved before MP2.S9 has nothing waiting and nobody away, and goes on the same."""
    sim = pair("dig_in")
    force(Outcome.SUCCESS)
    ward(sim, "dig_in")
    loaded = GameState.model_validate(sim.state.model_dump())
    assert loaded == sim.state and loaded.fight is not None
    assert effects.waiting(loaded.fight) == [] and loaded.fight.reachable == loaded.fight.standing
    done = hit(armed(sim))
    assert not any(p.get("landed") for _, p in done["events"])


@pytest.mark.parametrize(
    ("row", "change", "why"),
    [
        ("own_delayed_blast", {"does": "luck"}, "a later does one of ['hits', 'heal', 'pay']"),
        ("own_delayed_blast", {"turns": 0}, "a later waits 1 turn or more for an amount of 1 or more"),
        ("own_healing_seed", {"amount": 0}, "a later waits 1 turn or more for an amount of 1 or more"),
        ("own_start_a_rockslide", {"to": 1}, "a later that grows has a most above its amount"),
        ("own_pass_the_debt", {"hits": 0}, "a pass_debt adds 1 hit or more"),
        ("own_exile", {"exchanges": 0}, "an away lasts 1 exchange or more"),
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


def test_crashing_winds_does_not_reach_a_foe_that_is_away(force: Any) -> None:
    """With Wind's own thing (MP3.S1): the fall it brings goes only on foes within reach."""
    sim = facing("crashing_winds", "exile", foes=(TITAN,) * 3, hits=30)
    force(Outcome.SUCCESS)
    exile(sim, "f2")
    sim.emit("count_changed", {"count": "momentum", "to": 2, "tag": ""})
    foes_show(sim, "strike", "strike", "strike")
    done = hit(sim, "crashing_winds")
    assert marks(done) == [("f1", "prone", 2), ("f3", "prone", 2), ("f2", "prone", 2)]  # f2 as it comes back.
    assert [p["foe"] for p in of(done["events"], "condition_applied") if p.get("back")] == ["f2"]


def test_a_turned_skill_calls_in_what_waits_too(force: Any) -> None:
    """With the Talent that turns an attack into a guard and back (D-197)."""
    sim = foes(fight(talented("wrong_way_round", "delayed_blast", "detonate"), "strike"), 30)
    force(Outcome.SUCCESS)
    ward(sim, "delayed_blast")
    done = move(armed(sim), move="guard", skill="detonate", talent=True)
    assert taken(done) == 3 and waits(sim) == []
