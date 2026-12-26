"""What several reworked skills share (MF16.S2b, D-251): each hook seen by a made-up rule, so the builds S6b
to S14b and the new affinities rest on it without touching the shared engine (ENG-01, ENG-02).
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import effects, own, traits, way_out
from pantheon.engine.magic import skill_affinities
from pantheon.engine.own import shared
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import OUT, RUNS, STAYS, TRIES, Act, Path, can_stop, lose, mark, marked, stop
from pantheon.engine.state import RUSHES, Foe, GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.fight_cards import fight_card
from pantheon.world.schemas import GameData, OwnThing, Skill
from tests.engine.own.test_hooks import COST, HIT, MISS, attack, one
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_adapted import with_rule
from tests.engine.test_magic import damage, fight, force, move, of
from tests.engine.test_own import awake
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

THREE = (BRUTE, {**BRUTE, "name": "Hob"}, {**BRUTE, "name": "Grub"})


def holding(monkeypatch: pytest.MonkeyPatch, rule: Joined, foes: Any = (BRUTE,), **skill: Any) -> Simulation:
    """A fight for a character with one made-up skill, `t_skill`, that has this rule."""
    sim = awake("t_skill", data=with_rule(monkeypatch, rule, **skill))
    return fight(sim, *["strike"] * len(foes), foes=foes)


def card(sim: Simulation, **check: Any) -> str:
    made = fight_card(sim.state, sim.rules, {"stat": "intellect", **check})
    assert made is not None
    return str(made)


# A foe's next move ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "seen", "to", "first", "comes"),
    [
        ("strike", [], "heavy", False, ["heavy"]),
        ("strike", ["guard", "heavy", "strike"], "strike", False, ["strike", "strike"]),  # Both go.
        ("strike", ["strike", "strike"], "guard", False, ["guard", "heavy", "strike"]),
        ("strike", ["guard", "heavy"], "heavy", True, ["heavy", "guard", "heavy"]),
        ("guard", [], "strike", False, ["strike"]),  # The heavy blow it led to is gone.
        ("guard", [], "strike", True, ["strike", "heavy"]),
        ("strike", [], "guard", False, ["guard"]),  # Its heavy blow follows by itself.
    ],
)
def test_eng01_a_rule_sets_what_a_foe_does_next(
    monkeypatch: pytest.MonkeyPatch, now: str, seen: list[str], to: str, first: bool, comes: list[str]
) -> None:
    sim = one(monkeypatch, Path())
    foe = the(sim).foes[0]
    foe.intent, foe.intent_queue = now, seen
    assert shared.set_next(sim, foe, to, "Taunt", first)
    assert foe.intent_queue == comes
    assert not shared.set_next(sim, foe, "strike", "Taunt")  # One rule a turn.
    move(sim, move="guard")
    assert [foe.intent, *foe.intent_queue] == comes and shared.may_set_next(sim.state, foe)


def test_eng01_a_foe_that_rushes_a_spell_or_is_down_is_not_told_what_to_do(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = one(monkeypatch, Path())
    foe = the(sim).foes[0]
    foe.own[RUSHES] = 1
    assert not shared.set_next(sim, foe, "guard", "Taunt") and not foe.intent_queue
    del foe.own[RUSHES]
    foe.hp = 0
    assert not shared.may_set_next(sim.state, foe)


# Harm that comes later --------------------------------------------------------------------------------------


def test_eng01_a_rule_cancels_only_its_own_part_of_held_harm(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = one(monkeypatch, Path())
    sim.emit("harm_changed", {"parts": [9, 7], "by": {"a": [5, 5], "b": [4, 2]}})
    assert effects.cancel_harm(sim, "a", "Spread") == 5 and the(sim).harm == [4, 7]
    assert effects.cancel_harm(sim, "a", "Spread") == 0  # Once.
    assert "Spread: 5 HP of held harm is gone" in str(ledger_lines(sim.events[-1:]))
    assert effects.harm_due(sim) == 4 and the(sim).harm_by == {"a": [5], "b": [2]}
    assert effects.cancel_harm(sim, "a", "Spread") == 5 and the(sim).harm == [2]
    sim.emit("harm_changed", {"parts": [6]})  # As an older save has it: nobody knows whose it is.
    assert effects.cancel_harm(sim, "a", "Spread") == 0 and the(sim).harm == [6]


def test_eng01_a_hold_says_whose_the_harm_is(force: Any) -> None:
    sim = fight(awake("spread_the_pain"), "strike", foes=(BRUTE,))
    force(MISS)
    move(sim, move="guard", stat="resolve", skill="spread_the_pain")
    ((effect, parts),) = the(sim).harm_by.items()
    assert parts == the(sim).harm and sum(parts) > 0
    assert effects.cancel_harm(sim, effect, "Spread") == parts[0]


# Another move -----------------------------------------------------------------------------------------------


class Again(Path):
    """Another move after any first one, or only when `when` says so."""

    def __init__(self, when: Any = lambda act: True) -> None:
        self.when, self.seen = when, []  # type: ignore[var-annotated]

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        return "The wind carries you" if self.when(act) else None

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        self.seen.append((act.kind, act.again, act.last))
        return []


def test_eng01_a_rule_gives_one_more_move_and_the_first_ones_block_waits(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    rule = Again()
    sim = one(monkeypatch, rule)
    assert "one more move after this one" in card(sim, move="guard")
    force(HIT)
    done = move(sim, move="guard")
    assert done["result"]["second_move"] and damage(done["events"]) == 0
    assert "The wind carries you." in done["result"]["summary"] and the(sim).exchange == 1
    assert "one more move" not in card(sim, move="guard")
    force(MISS)
    done = attack(sim)
    assert "second_move" not in done["result"] and the(sim).exchange == 2
    assert damage(done["events"]) == 0  # What the first move blocked still stops the attack.
    assert rule.seen == [("guard", "probe", False), ("attack", "", True)]
    assert replay(sim.events).fight.exchange == 2  # type: ignore[union-attr]


def test_eng01_another_move_may_hang_on_how_the_first_went(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim = one(monkeypatch, Again(lambda act: act.outcome is MISS), "in_and_out")
    force(HIT)
    assert "second_move" not in attack(sim)["result"]
    force(MISS)
    assert attack(sim)["result"]["second_move"]
    assert the(sim).opened and not the(sim).free_move  # The first attack counts, and is no Second Wind.
    move(armed(sim), move="flee", skill="in_and_out")  # Its own second move is one too many.
    assert the(sim).exchange == 3


def test_eng01_a_wall_from_the_first_move_stands_after_the_second(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    wall = next(s.id for s in awake().rules.data.skills if s.form == "wall" and s.rarity == "common")
    sim = one(monkeypatch, Again(), wall)
    force(HIT)
    move(sim, move="guard", stat="resolve", skill=wall)
    attack(sim)
    assert the(sim).wall > 0 and not the(sim).held_wall


# Leaving the fight, or not ----------------------------------------------------------------------------------


class Goes(Joined):
    def options(self, *_: Any) -> tuple[str, ...]:
        return (STAYS, TRIES, OUT, RUNS)

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return choice or ""


@pytest.mark.parametrize(
    ("choice", "rolls", "missed", "hit"),
    [
        (STAYS, False, True, True),
        (TRIES, True, True, True),
        (OUT, False, False, False),
        (RUNS, True, True, False),
    ],
)
def test_eng02_one_move_skill_leaves_or_stays_by_choice(
    monkeypatch: pytest.MonkeyPatch, force: Any, choice: str, rolls: bool, missed: bool, hit: bool
) -> None:
    for outcome, stays in ((MISS, missed), (HIT, hit)):
        sim = holding(monkeypatch, Goes(), form="move", cost=0, pool=None)
        force(outcome)
        args = {"move": "flee", "skill": "t_skill", "choice": choice}
        assert way_out.stays(sim.state, sim.rules.data, sim.rules.data.skills[-1], choice) is (
            choice in (STAYS, TRIES)
        )
        done = move(sim, **args)
        assert (sim.state.fight is not None) is stays
        assert (done["result"]["outcome"] == outcome.value) is (rolls or (choice == STAYS and outcome is HIT))


def test_eng02_a_move_that_stays_is_no_flight_from_what_was_sworn_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = holding(monkeypatch, Goes(), form="move", cost=0, pool=None)
    sim.state.sworn_off = "flee"
    assert "swore off" in no(sim, "fight_move", move="flee", stat="agility", skill="t_skill", choice=RUNS)
    move(sim, move="flee", skill="t_skill", choice=STAYS)


# Orders -----------------------------------------------------------------------------------------------------


class Hold(Path):
    """Orders that name up to two foes, at 6 mana; `fells` makes them the end of those named."""

    def __init__(self, fells: bool = False, costs: int = 6) -> None:
        self.fells, self.costs, self.heard = fells, costs, []  # type: ignore[var-annotated]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return shared.naming("hold", the_foes(state), 2)

    def order_price(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> tuple[str, int]:
        return "mana", self.costs

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You {shared.spoken(state, choice)}."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        self.heard.append(choice)
        for foe in shared.named(sim.state, choice, "hold") if self.fells else []:
            lose(sim, foe, 99, "The hold")
        return ["You hold on."] if choice else []


def the_foes(state: GameState) -> list[Foe]:
    assert state.fight is not None
    return state.fight.standing


def test_eng01_orders_name_foes_and_read_as_their_names(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = one(monkeypatch, Path(), foes=THREE)
    every = shared.naming("hold on", the_foes(sim.state), 2)
    assert every == tuple(f"hold on {ids}" for ids in ("f1", "f2", "f3", "f1 f2", "f1 f3", "f2 f3"))
    assert [f.id for f in shared.named(sim.state, "hold on f1 f3", "hold on")] == ["f1", "f3"]
    assert shared.named(sim.state, "hold on f1", "hold") == [] == shared.named(sim.state, None, "hold")
    assert shared.spoken(sim.state, "hold on f1 f3") == "hold on Brute and Grub"


def test_eng02_an_order_has_a_price_paid_before_the_move(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    rule = Hold()
    sim = one(monkeypatch, rule, "rime_dart", foes=TWO)
    shown = card(sim, move="guard", choice="hold f2")
    assert "You hold Ash Hound." in shown and "This choice costs you 6 mana." in shown
    rule.heard.clear()  # The card carries the order out on a copy.
    force(HIT)
    before = sim.state.mana
    done = attack(sim, choice="hold f2")
    (paid,) = of(done["events"], "pool_paid")
    assert paid == {"pool": "mana", "amount": 6, "reason": "Probe"} and rule.heard == ["hold f2"]
    assert "-6 mana" in str(ledger_lines(done["events"]))
    price = traits.skill_cost(sim.state, sim.rules.data, _skill(sim, "rime_dart"))
    sim.state.mana_spent += sim.state.mana - price - 5  # Enough for the skill, or for the order.
    args = {"move": "attack", "target": "f1", "stat": "intellect", "skill": "rime_dart"}
    assert "too little is left" in no(sim, "fight_move", **args, choice="hold f1")
    sim.state.mana_spent += sim.state.mana - 5
    assert "too little is left" in no(sim, "fight_move", move="guard", stat="vigor", choice="hold f1")
    assert before > sim.state.mana == 5 and move(sim, move="guard")


def _skill(sim: Simulation, skill_id: str) -> Skill:
    return next(s for s in sim.rules.data.skills if s.id == skill_id)


@pytest.mark.parametrize("args", [{"move": "attack"}, {"move": "flee"}, {"move": "guard"}])
def test_eng01_an_order_that_fells_the_last_foe_wins_the_fight(
    monkeypatch: pytest.MonkeyPatch, force: Any, args: dict[str, Any]
) -> None:
    sim = one(monkeypatch, Hold(fells=True))
    force(HIT)
    done = move(sim, **args, choice="hold f1", **({"target": "f1"} if args["move"] == "attack" else {}))
    assert of(done["events"], "fight_ended")[0]["result"] == "victory" and sim.state.fight is None


def test_eng01_a_move_at_a_foe_its_order_felled_finds_nobody(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim = one(monkeypatch, Hold(fells=True), "scared_stiff", foes=TWO)
    force(HIT)
    done = attack(sim, skill="scared_stiff", choice="hold f1")
    assert "Brute is down already, so the move finds nobody." in done["result"]["summary"]
    assert the(sim).exchange == 2 and [f.id for f in the(sim).standing] == ["f2"]
    assert len(of(done["events"], "xp_gained")) == 1


class Asks(Joined):
    def asks(self, skill: Skill) -> tuple[str, ...]:
        return ("left", "right")


def test_eng01_a_turn_hears_its_order_once_also_when_the_attack_asks(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    rule = Hold(costs=0)
    sim = one(monkeypatch, rule)
    data = with_rule(monkeypatch, Asks())
    mine = {"own_things": sim.rules.data.own_things}
    sim.rules = replace(sim.rules, data=data.model_copy(update=mine))
    sim.emit("skill_gained", {"skill": "t_skill", "rank": 1, "rarity": "common"})
    force(HIT)
    assert attack(sim, skill="t_skill", choice="hold f1")["result"]["choose"] == ["left", "right"]
    attack(sim, skill="t_skill", choice="left")
    assert rule.heard == ["hold f1"] and the(sim).exchange == 2


@pytest.mark.parametrize(
    "args", [{"move": "item", "item": "healing_tonic"}, {"move": "attack", "long": "begin"}]
)
def test_eng01_a_turn_with_no_roll_of_its_own_hears_and_pays_for_its_order_too(
    monkeypatch: pytest.MonkeyPatch, args: dict[str, Any]
) -> None:
    for fells in (False, True):
        rule = Hold(fells=fells)
        sim = one(monkeypatch, rule)
        long = next(s for s in sim.rules.data.skills if s.long is not None and s.form == "bolt")
        sim.emit("skill_gained", {"skill": long.id, "rank": 1, "rarity": long.rarity})
        sim.emit("item_changed", {"item": "healing_tonic", "quantity": 1, "reason": "a test"})
        sim.state.wounds = 5
        more = {"skill": long.id, "target": "f1"} if "long" in args else {}
        done = move(sim, **args, **more, choice="hold f1")
        assert len(of(done["events"], "pool_paid")) == 1 and rule.heard == ["hold f1"]
        assert (sim.state.fight is None) is fells


# Prices, waits, affinities, a foe that is stopped -----------------------------------------------------------


class Gives(Path):
    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        return cost // 2

    def ready(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == "scared_stiff"

    def counts_as(self, state: GameState, row: OwnThing, skill: Skill | None) -> tuple[str, ...]:
        return ("light",)


def test_eng02_a_rule_changes_what_a_skill_costs_in_a_fight(
    monkeypatch: pytest.MonkeyPatch, force: Any
) -> None:
    sim = one(monkeypatch, Gives(), "scared_stiff")
    skill = _skill(sim, "scared_stiff")
    force(HIT)
    (spent,) = of(attack(sim, skill=skill.id)["events"], "skill_spent")
    assert spent["cost"] == skill.cost // 2 == traits.skill_cost(sim.state, sim.rules.data, skill)
    sim.state.fight = None
    assert traits.skill_cost(sim.state, sim.rules.data, skill) == skill.cost


def test_eng02_a_rule_lets_a_skill_that_waits_be_used(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim = one(monkeypatch, Gives(), "scared_stiff", "laying_on")
    sim.state.cooldowns.update(scared_stiff=2, laying_on=2)
    force(HIT)
    attack(sim, skill="scared_stiff")
    sim.state.wounds = 5
    assert "cooling down" in no(sim, "fight_move", move="cast", stat="resolve", skill="laying_on")


def test_eng01_an_attack_counts_as_a_second_affinity(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim = one(monkeypatch, Gives(), "scared_stiff")
    foe, skill = the(sim).foes[0], _skill(sim, "scared_stiff")
    assert skill_affinities(sim.state, sim.rules.data, skill) == [*skill.affinities, "light"]
    foe.affinity = "death"  # Weak to Light.
    assert "weak to" in card(sim, move="attack", target="f1") and "weak to" not in card(sim, move="guard")
    force(HIT)
    (hit,) = of(attack(sim)["events"], "foe_hit")  # With no skill too.
    assert (hit["affinity"], hit["element"], hit["hits"]) == ("light", "weak", 2)


def test_eng01_a_foe_stopped_with_no_condition_cant_be_stopped_again_too_soon(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = one(monkeypatch, Path())
    foe = the(sim).foes[0]
    assert stop(sim, foe) and not can_stop(sim, foe) and not stop(sim, foe)


# At 0 HP ----------------------------------------------------------------------------------------------------


class Saves(Path):
    """Once: at 1 HP, or as if the attack never was."""

    def __init__(self, whole: bool = False) -> None:
        self.whole = whole

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        if marked(sim.state, "saved_now") or "saved_now" in the(sim).own:
            return None
        mark(sim, "saved_now")
        return sim.state.hp if self.whole else 1


@pytest.mark.parametrize("whole", [False, True])
def test_eng01_a_rule_is_asked_before_the_character_is_brought_down(
    monkeypatch: pytest.MonkeyPatch, force: Any, whole: bool
) -> None:
    sim = one(monkeypatch, Saves(whole))
    force(COST)
    sim.state.wounds = sim.state.max_hp - 3
    done = attack(sim)
    assert sim.state.hp == (3 if whole else 1) and not sim.state.downed
    assert f"{own.SAVED}: Probe." in done["result"]["summary"]
    assert "Probe: you are not brought down" in str(ledger_lines(done["events"]))
    attack(sim)
    assert sim.state.downed


def test_eng01_held_harm_asks_it_too(monkeypatch: pytest.MonkeyPatch, force: Any) -> None:
    sim = one(monkeypatch, Saves())
    sim.state.wounds = sim.state.max_hp - 3
    sim.emit("harm_changed", {"parts": [9]})
    force(HIT)
    done = move(sim, move="guard")
    assert sim.state.hp == 1 and f"{own.SAVED}: Probe." in done["result"]["summary"]


# A foe that gives in ----------------------------------------------------------------------------------------


def test_eng01_a_foe_may_be_taken_out_alive_but_no_elite(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = one(monkeypatch, Path(), foes=(BRUTE, {**BRUTE, "threat": "standard"}))
    elite, plain = the(sim).foes
    assert not shared.gives_in(sim, elite) and elite.hp
    assert shared.gives_in(sim, plain) and plain.settled and not plain.hp
