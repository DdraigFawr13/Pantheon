"""D-208, MF4.S2 (docs/specs/rare-abilities.md): the eight rare skills that act on foes in a fight."""

import math
from typing import Any

import pytest

from pantheon.engine import rare, rare_foes
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent, resolve_exchange
from pantheon.engine.state import Foe, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule
from tests.conftest import WORLD as SHARED_WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_magic import DATA, HOUND, WOLF, fight, force, move, of
from tests.engine.test_rifts import inside

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.
WORLD = SHARED_WORLD
RAT = {"name": "Mill Rat", "tier": 1, "threat": "minion", "person": True}
CAT = {"name": "Feral Cat", "tier": 1, "threat": "minion", "person": True}
BOAR = {"name": "Old Boar", "tier": 1, "threat": "elite", "person": True}
SUCCESS, FAILURE = Outcome.SUCCESS, Outcome.FAILURE
STRIKE, HEAVY = 15, 30  # What a plain and a heavy blow of a standard foe cost, in percent of max HP.


def go(sim: Simulation, skill: str, target: str = "", other: str = "", choice: str = "", **more: Any) -> Any:
    """Use one through the narrator's own tool, known and ready and never used up."""
    if skill not in sim.state.rare_ready:
        sim.emit("rare_learned", {"skill": skill, "name": skill, "rarity": "epic", "ready": True})
    start = len(sim.events)
    asked = {"skill": skill, "target": target, "other": other, "choice": choice, **more}
    if sim.state.fight is None:
        result = apply_tool(sim, "use_rare_skill", asked)
    else:
        result = apply_tool(sim, "fight_move", {"move": "rare", "stat": "resolve", "rare": asked})
    if not result.accepted:
        raise Rejected(result.reason or "")
    return {"result": result.data, "events": sim.events[start:]}


def turn(sim: Simulation) -> dict[str, Any]:
    """A turn in which the character only uses an item, so the foes act and nothing rolls."""
    start = len(sim.events)
    resolve_exchange(sim, "item", None, None)
    return {"events": sim.events[start:]}


def refused(sim: Simulation, skill: str, target: str = "", other: str = "", choice: str = "") -> str:
    if skill not in sim.state.rare_ready:
        sim.emit("rare_learned", {"skill": skill, "name": skill, "rarity": "epic", "ready": True})
    before = len(sim.events)
    with pytest.raises(Rejected) as why:
        go(sim, skill, target, other, choice)
    assert len(sim.events) == before  # Nothing is recorded, so nothing is spent (ENG-02).
    return str(why.value)


def foe(sim: Simulation, number: int) -> Foe:
    assert sim.state.fight is not None
    return sim.state.fight.foes[number - 1]


def show(sim: Simulation, *intents: str) -> None:
    assert sim.state.fight is not None
    for each, intent in zip(sim.state.fight.foes, intents, strict=True):
        each.intent = intent


def lost(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")


def cost(sim: Simulation, percent: int) -> int:
    return DATA.combat.blow_cost(sim.state.tier, percent)


def breach(sim: Simulation) -> int:
    """What breaking their own One Law costs the character: a part of their own max HP, not a blow (D-222)."""
    return math.ceil(sim.state.max_hp * 30 / 100)


def dice(sim: Simulation, monkeypatch: pytest.MonkeyPatch, roll: int) -> None:
    monkeypatch.setattr(type(sim.rng), "roll", lambda self, stream, sides: min(roll, sides))


def drawn_strikes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every foe's next intent is a plain strike."""
    monkeypatch.setattr("pantheon.engine.combat._draw_intent", lambda sim, kind=None: "strike")


# Sweep Away -------------------------------------------------------------------------------------------------


def test_d208_sweep_away_takes_minions_out_alive_and_unpaid(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "strike", "strike", foes=(RAT, HOUND, CAT))
    xp, bag = sim.state.xp, dict(sim.state.inventory)
    done = go(sim, "sweep_away")
    assert sim.state.fight is not None
    assert [f.name for f in sim.state.fight.standing] == ["Ash Hound"]
    assert lost(done) == cost(sim, STRIKE)  # Only the hound strikes.
    assert sim.state.xp == xp and sim.state.inventory == bag
    assert "Mill Rat and Feral Cat" in " ".join(ledger_lines(done["events"], DATA))
    assert replay(sim.events) == sim.state


@pytest.mark.parametrize("roll,returns", [(25, True), (26, False)])
def test_d208_sweep_away_can_end_a_fight_and_bring_one_back(
    monkeypatch: pytest.MonkeyPatch, roll: int, returns: bool
) -> None:
    sim = fight(made(3), "strike", "strike", foes=(RAT, CAT))
    xp = sim.state.xp
    dice(sim, monkeypatch, roll)
    done = go(sim, "sweep_away")
    assert of(done["events"], "fight_ended") == [{"result": "settled"}]
    assert sim.state.fight is None and lost(done) == 0 and sim.state.xp == xp
    assert not of(done["events"], "loot_granted")
    assert [g.cause for g in sim.state.grudges] == (["got_away"] if returns else [])


def test_d208_sweep_away_needs_a_minion() -> None:
    assert "no minion" in refused(fight(made(3)), "sweep_away")


# Split the Field --------------------------------------------------------------------------------------------


def test_d208_split_the_field_keeps_the_rest_away_three_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "strike", "strike", foes=(HOUND, WOLF, BOAR))
    assert lost(go(sim, "split_the_field", "f1")) == cost(sim, STRIKE)
    assert rare_foes.foe_note(sim.state, foe(sim, 2)) == "behind the wall: 2 more turns"
    refusal = apply_tool(sim, "fight_move", {"move": "attack", "stat": "vigor", "target": "f3"})
    assert not refusal.accepted and "['f1']" in (refusal.reason or "")
    sim.emit("effect_applied", {"kind": "heal", "amount": sim.state.wounds, "source": "x", "reason": "x"})
    assert [bool(blow_percent(sim.state, DATA, foe(sim, n))) for n in (1, 2, 3)] == [True, False, False]
    turn(sim)
    done = turn(sim)
    assert "The wall falls: Old Boar is here" in " ".join(ledger_lines(done["events"], DATA))
    assert [bool(blow_percent(sim.state, DATA, foe(sim, n))) for n in (1, 2, 3)] == [True] * 3
    assert replay(sim.events) == sim.state


def test_d208_split_the_field_asks_for_someone_on_each_side() -> None:
    sim = fight(made(3))
    assert "at least one" in refused(sim, "split_the_field")
    assert "at least one" in refused(sim, "split_the_field", "f1", "f2")
    assert "within reach" in refused(sim, "split_the_field", "f9")


def test_d208_with_everyone_behind_the_wall_the_player_is_told_why() -> None:
    sim = fight(made(3), "strike", "strike")
    go(sim, "split_the_field", "f1")
    sim.emit("foe_hit", {"foe": "f1", "name": "Ash Hound", "hits": 2, "damage": 70})
    refusal = apply_tool(sim, "fight_move", {"move": "attack", "stat": "vigor", "target": "f2"})
    assert "behind a wall" in (refusal.reason or "")


# Turn into a Hare -------------------------------------------------------------------------------------------


def test_d208_a_hare_cannot_strike_and_a_hit_turns_it_back(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "strike")
    done = go(sim, "turn_into_a_hare", "f1")
    assert lost(done) == cost(sim, STRIKE) and foe(sim, 1).conditions == {"hare": 2}
    assert "tomorrow" in refused(sim, "turn_into_a_hare", "f2")
    force(SUCCESS)
    move(sim, move="attack", target="f1")
    assert foe(sim, 1).conditions == {} and foe(sim, 1).hits_left == 1
    assert replay(sim.events) == sim.state


def test_d208_the_last_foe_standing_as_a_hare_has_lost(force: Any) -> None:
    sim = fight(made(3), "strike", "guard")
    xp = sim.state.xp
    go(sim, "turn_into_a_hare", "f1")
    sim.emit("foe_hit", {"foe": "f2", "name": "Grey Wolf", "hits": 1, "damage": 35})
    show(sim, "strike", "strike")
    force(SUCCESS)
    done = move(sim, move="attack", target="f2")
    assert of(done["events"], "fight_ended") == [{"result": "settled"}]
    assert sim.state.xp > xp and len(of(done["events"], "xp_gained")) == 2  # The wolf's, and the hare's.
    assert replay(sim.events) == sim.state


@pytest.mark.parametrize("roll,resists", [(50, True), (51, False)])
def test_d208_an_elite_resists_the_change_half_the_time(
    monkeypatch: pytest.MonkeyPatch, roll: int, resists: bool
) -> None:
    sim = fight(made(3), "strike", foes=(BOAR,))
    dice(sim, monkeypatch, roll)
    done = go(sim, "turn_into_a_hare", "f1")
    assert (sim.state.fight is None) is not resists
    assert ("shakes the change off" in done["result"]["summary"]) is resists


def guardian(*foes: dict[str, Any]) -> Simulation:
    """A fight on the last floor of the test rift."""
    sim = inside()
    sim.emit("rift_descended", {"rift": "test_stair", "floor": 2})
    return fight(sim, *["strike"] * len(foes), foes=foes)


def test_d208_a_rifts_last_guardian_must_still_be_beaten() -> None:
    rat = {"name": "Mill Rat", "tier": 1, "threat": "minion", "kind": "test_rat"}
    sim = guardian(rat)
    assert "last guardian" in refused(sim, "sweep_away")
    go(sim, "turn_into_a_hare", "f1")
    assert sim.state.fight is not None and foe(sim, 1).conditions == {"hare": 2}
    go(sim, "kneel")
    assert sim.state.fight is not None and foe(sim, 1).hits_left == 1


# Swing a Foe ------------------------------------------------------------------------------------------------


def test_d208_swing_a_foe_hits_both_and_spends_its_blow() -> None:
    sim = fight(made(3), "heavy", "strike")
    done = go(sim, "swing_a_foe", "f1", "f2")
    assert [foe(sim, n).hits_left for n in (1, 2)] == [1, 1]
    assert lost(done) == cost(sim, STRIKE)  # The wolf's own blow; the hound's heavy one is spent.
    assert replay(sim.events) == sim.state


def test_d208_swing_a_foe_needs_two() -> None:
    sim = fight(made(3))
    assert "name two" in refused(sim, "swing_a_foe", "f1", "f1")
    assert "within reach" in refused(sim, "swing_a_foe", "f1")


# Lead the Dance ---------------------------------------------------------------------------------------------


def test_d208_in_the_dance_none_strikes_unless_the_character_does(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = fight(made(3), "heavy", "heavy")
    assert lost(go(sim, "lead_the_dance")) == 0
    show(sim, "heavy", "guard")
    rule = move_rule(sim.state, DATA, {"move": "attack", "stat": "vigor", "target": "f2"})
    assert rule.startswith("A success takes 35 HP") and "strikes as you do" in rule
    force(SUCCESS)
    done = move(sim, move="attack", target="f2")
    assert foe(sim, 2).hits_left == 1  # Its guard was down.
    assert lost(done) == cost(sim, 2 * STRIKE)  # Both strike plainly, the one just hit too.
    show(sim, "heavy", "heavy")
    force(FAILURE)
    done = move(sim, move="guard")
    assert lost(done) == 0 and "The dance is over" in " ".join(ledger_lines(done["events"], DATA))
    show(sim, "heavy", "guard")
    assert lost(move(sim, move="guard")) == cost(sim, HEAVY)
    assert replay(sim.events) == sim.state


# One Law ----------------------------------------------------------------------------------------------------


def test_d208_one_law_hurts_the_first_foe_that_breaks_it_each_turn(force: Any) -> None:
    sim = fight(made(3), "guard", "strike", "strike", foes=(HOUND, WOLF, BOAR))
    done = go(sim, "one_law", choice="striking")
    assert [foe(sim, n).hits_left for n in (1, 2, 3)] == [2, 1, 3]
    assert lost(done) == cost(sim, STRIKE + STRIKE * 3 // 2)  # What breaks the law still lands.
    show(sim, "guard", "guard", "guard")
    force(SUCCESS)
    assert "costs you" in move_rule(sim.state, DATA, {"move": "attack", "stat": "vigor", "target": "f3"})
    assert "costs you" not in move_rule(sim.state, DATA, {"move": "guard", "stat": "vigor"})
    done = move(sim, move="attack", target="f3")
    assert lost(done) == breach(sim)  # The character struck: the law binds them too.
    assert "The law is lifted" in " ".join(ledger_lines(done["events"], DATA))
    show(sim, "guard", "guard", "guard")
    assert lost(move(sim, move="attack", target="f3")) == 0
    assert replay(sim.events) == sim.state


def test_d208_one_law_against_guarding_and_running(force: Any) -> None:
    sim = fight(made(3), "guard", "strike")
    go(sim, "one_law", choice="guarding")
    assert [foe(sim, n).hits_left for n in (1, 2)] == [1, 2]
    show(sim, "heavy", "heavy")
    force(SUCCESS)
    assert lost(move(sim, move="guard")) == breach(sim)
    sim = fight(made(3), "guard", "guard")
    go(sim, "one_law", choice="running")
    ended = apply_tool(sim, "end_fight", {"reason": "they break off", "got_away": True})
    assert not ended.accepted and "forbids running" in (ended.reason or "")
    show(sim, "guard", "guard")
    force(FAILURE)
    assert lost(move(sim, move="flee")) == breach(sim)
    assert apply_tool(sim, "end_fight", {"reason": "they break off", "got_away": True}).accepted


def test_d208_one_law_asks_what_it_forbids() -> None:
    assert "striking" in refused(fight(made(3)), "one_law", choice="breathing")


def test_d208_breaking_the_law_can_bring_the_character_down(force: Any) -> None:
    sim = fight(made(3), "guard", "guard")
    go(sim, "one_law", choice="striking")
    sim.emit("effect_applied", {"kind": "damage", "amount": sim.state.hp - 1, "source": "x", "reason": "x"})
    show(sim, "guard", "guard")
    force(SUCCESS)
    move(sim, move="attack", target="f1")
    assert sim.state.downed and sim.state.hp == 0
    assert replay(sim.events) == sim.state


# Borrow a Body ----------------------------------------------------------------------------------------------


def test_d208_borrow_a_body_plays_a_foe_for_two_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "strike", "strike", foes=(HOUND, WOLF, BOAR))
    done = go(sim, "borrow_a_body", "f1", "f3")
    assert foe(sim, 3).hits_left == 2 and lost(done) == cost(sim, STRIKE)  # Only the wolf strikes.
    assert rare_foes.goes_on(sim.state, "borrow_a_body")
    assert any("Hound's body" in c for c in rare_foes.chips(sim.state))
    done = go(sim, "borrow_a_body", "f3")
    assert foe(sim, 3).hits_left == 1
    assert lost(done) == cost(sim, STRIKE + STRIKE * 3 // 2)  # The surprise is over: the boar strikes.
    assert not rare_foes.goes_on(sim.state, "borrow_a_body")
    assert replay(sim.events) == sim.state


def test_d208_any_other_move_brings_the_character_back(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "strike")
    go(sim, "borrow_a_body", "f1", "f2")
    force(FAILURE)
    assert lost(move(sim, move="guard")) == cost(sim, 2 * STRIKE)
    assert not rare_foes.goes_on(sim.state, "borrow_a_body")


def test_d208_a_borrowed_body_alone_strikes_itself_and_an_elite_hits_harder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sim = fight(made(3), "strike", foes=(BOAR,))
    dice(sim, monkeypatch, 51)
    done = go(sim, "borrow_a_body", "f1")
    assert foe(sim, 1).hits_left == 1 and lost(done) == 0
    sim = fight(made(3), "strike", foes=(BOAR,))
    dice(sim, monkeypatch, 50)
    assert lost(go(sim, "borrow_a_body", "f1")) == cost(sim, STRIKE * 3 // 2)
    assert foe(sim, 1).hits_left == 3 and not rare_foes.goes_on(sim.state, "borrow_a_body")
    assert "name the foe" in refused(fight(made(3)), "borrow_a_body", "f1")


def test_d208_a_guard_turns_a_borrowed_blow() -> None:
    sim = fight(made(3), "strike", "guard")
    done = go(sim, "borrow_a_body", "f1", "f2")
    assert foe(sim, 2).hits_left == 2 and "guard turns it" in done["result"]["summary"]


def tam(tier: int = 0, role: str = "miller") -> Simulation:
    sim = made(3)
    args = {"name": "Tam", "role": role, "tier": tier, "disposition": "neutral"}
    result = apply_tool(sim, "introduce_npc", args)
    assert result.accepted, result.reason
    return sim


def test_d208_outside_a_fight_the_character_walks_as_someone_else() -> None:
    sim = tam()
    go(sim, "borrow_a_body", "Tam")
    assert sim.state.npcs[0].dreamt_on == sim.state.day and sim.state.npcs[0].trust == 0
    assert "Tam, who will recall it as a dream" in " ".join(ledger_lines(sim.events, DATA))
    assert replay(sim.events) == sim.state
    assert "speaks for a god" in refused(tam(role="vessel:veshra"), "borrow_a_body", "Tam")
    assert "too strong" in refused(tam(tier=3), "borrow_a_body", "Tam")
    assert "not someone" in refused(made(3), "borrow_a_body", "Tam")


# Kneel ------------------------------------------------------------------------------------------------------


def test_d208_kneel_takes_minions_out_and_stops_the_rest(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn_strikes(monkeypatch)
    sim = fight(made(3), "strike", "heavy", foes=(RAT, BOAR))
    xp = sim.state.xp
    done = go(sim, "kneel")
    assert lost(done) == 0 and foe(sim, 1).settled and sim.state.xp > xp
    assert lost(turn(sim)) == 0  # The turn the boar loses.
    assert lost(turn(sim)) == cost(sim, STRIKE * 3 // 2)
    assert replay(sim.events) == sim.state


def test_d208_kneel_ends_a_fight_with_minions_alone() -> None:
    sim = fight(made(3), "strike", "strike", foes=(RAT, CAT))
    assert of(go(sim, "kneel")["events"], "fight_ended") == [{"result": "settled"}]


@pytest.mark.parametrize("choice,warmer", [("awe", True), ("resentment", False)])
def test_d208_a_crowd_made_to_kneel_does_not_forget(choice: str, warmer: bool) -> None:
    sim = tam()
    go(sim, "kneel", "Tam", choice=choice)
    assert (sim.state.npcs[0].trust > 0) is warmer
    assert any("made kneel" in h.description for h in sim.state.hooks)
    assert replay(sim.events) == sim.state
    assert "how Tam remembers it" in refused(tam(), "kneel", "Tam")
    go(other := tam(), "kneel")
    assert other.state.npcs[0].trust == 0 and other.state.hooks


def test_d208_the_others_work_only_in_a_fight() -> None:
    for skill in ("sweep_away", "split_the_field", "turn_into_a_hare", "swing_a_foe", "one_law"):
        assert "only in a fight" in refused(made(3), skill)


def test_d208_each_is_the_whole_move_and_spends_its_use() -> None:
    sim = fight(made(3))
    sim.emit("rare_learned", {"skill": "lead_the_dance", "name": "x", "rarity": "epic", "ready": True})
    asked = {"move": "attack", "stat": "vigor", "target": "f1", "rare": {"skill": "lead_the_dance"}}
    refusal = apply_tool(sim, "fight_move", asked)
    assert not refusal.accepted and "whole move" in (refusal.reason or "")
    go(sim, "lead_the_dance")
    assert sim.state.rare_spent == {"lead_the_dance": sim.state.day}
    assert "tomorrow" in refused(sim, "lead_the_dance")


def test_d208_the_second_turn_in_a_body_costs_no_use() -> None:
    sim = fight(made(3), "strike", "strike", foes=(HOUND, WOLF))
    go(sim, "borrow_a_body", "f1", "f2")
    if sim.state.fight is not None:
        go(sim, "borrow_a_body", other="f1" if foe(sim, 2).hits_left == 0 else "f2")
    assert sim.state.rare_uses == {"borrow_a_body": 1}
    if sim.state.fight is not None:
        assert "tomorrow" in refused(sim, "borrow_a_body", "f1")


def test_d208_the_narrator_is_told_what_each_asks_and_what_is_on() -> None:
    sim = fight(made(3), "strike", "strike", "strike", foes=(HOUND, WOLF, BOAR))
    go(sim, "split_the_field", "f1", "f3")
    said = due_material(sim.state, WORLD)
    assert "Split the Field: foes are the ids" in said
    assert "Grey Wolf is behind a wall for 2 more turns." in said
    go(sim, "one_law", choice="striking")
    said = due_material(sim.state, WORLD)
    assert "Striking is forbidden: 1 more turn." in said and "the character too, is hurt" in said


def test_d208_the_texts_state_the_tuned_numbers() -> None:
    def text(skill: str) -> str:
        row = rare.row(DATA, skill)
        assert row is not None and row.live and row.takes == "move"
        return row.text

    law = rare.params(DATA, "one_law")
    assert f"for {law['turns']} turns" in text("one_law")
    assert f"takes {law['hits']} hit" in text("one_law") and f"{law['self_percent']} %" in text("one_law")
    assert f"take {rare.params(DATA, 'swing_a_foe')['hits']} hit" in text("swing_a_foe")
    assert f"For {rare.params(DATA, 'lead_the_dance')['turns']} turns" in text("lead_the_dance")
    assert f"for {rare.params(DATA, 'turn_into_a_hare')['turns']} turns" in text("turn_into_a_hare")
