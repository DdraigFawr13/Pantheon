"""MF22.S14 (D-322, ENG-12): anyone can fight beside the character for one fight, with turns of their own."""

import json
from typing import Any

import pytest

from pantheon.engine import allies, companion
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.state import Ally, GameState
from pantheon.engine.timeline import Simulation
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_companion import (
    ELITE,
    VALUES,
    WOLF,
    go_down,
    intents,
    joined,
    now,
    rig,
    solo_fight,
    someone,
    types,
)
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, refused, turn
from tests.engine.test_rival_companion_d309 import RIVAL, known
from tests.engine.test_trust import meet, next_day, who

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

assert DATA.companions is not None and DATA.companions.allies is not None
RULES = DATA.companions.allies


def there(sim: Simulation, *names: str) -> Simulation:
    """The last scene's note put these people with the character."""
    here = [{"name": n, "role": ""} for n in names]
    sim.emit("moment_told", {"turn": sim.turn, "now": "A road.", "here": here})
    return turn(sim)


def more(sim: Simulation, name: str, role: str = "rifter", word: str = "friendly") -> Simulation:
    sim = turn(sim)
    call(sim, "introduce_npc", name=name, role=role, tier=1, disposition=word)
    return turn(sim)


def fight(sim: Simulation, *foes: dict[str, Any], **args: Any) -> Simulation:
    call(sim, "start_fight", foes=list(foes or (WOLF, WOLF)), reason="they come", **args)
    return sim


def beside(sim: Simulation) -> list[Ally]:
    return now(sim).beside


# Somebody who is no companion has turns.


def test_eng_12_someone_who_is_no_companion_strikes_and_draws_blows() -> None:
    sim = fight(someone("neutral"), beside=[{"name": "Tam", "style": "blade"}])
    ally = now(sim).ally
    assert ally is not None and ally.guest and (ally.name, ally.hits_left, ally.act) == ("Tam", 3, "strike")
    assert sim.state.companion is None and sim.state.companion_offer is None  # No card, and no companion.
    assert len(now(sim).foes) == 3 and now(sim).foes[-1].extra  # One more foe, as for a companion.
    assert any("Tam fights beside you, so there is one more foe" in x for x in ledger_lines(sim.events))
    intents(sim, "strike", "guard", "guard")
    rig(sim, 1)
    hp = sim.state.hp
    result = resolve_exchange(sim, "attack", "f2", Outcome.FAILURE)
    assert "Tam hits the scarred wolf for 35 HP" in result["summary"]
    assert "blow lands on Tam instead, who has 2 hits left" in result["summary"] and sim.state.hp == hp
    assert_replays(sim)


def test_eng_12_the_rival_fights_with_their_two_affinities_before_they_are_a_companion() -> None:
    sim = known("stone_life", "friendly")
    fight(sim, WOLF, beside=[{"name": RIVAL.name, "style": "blade"}])
    ally = now(sim).ally
    assert ally is not None and ally.style == "stone_life" and ally.guest
    companion.order(sim, "cover")
    assert ally.act == "cover"
    assert "both at once" not in due_material(sim.state, WORLD)  # Only for someone Trusted (D-297).


def test_eng_12_someone_the_game_knows_little_of_fights_by_their_work() -> None:
    sim = meet("friendly")
    for name, role in (("Osk", "town guard"), ("Mara", "shrine healer"), ("Corwen", "ferryman")):
        sim = more(sim, name, role)
    styles = [allies.style_for(sim.state, DATA, who(sim, n)) for n in ("Osk", "Mara", "Corwen")]
    assert styles == ["shield", "mender", "blade"]
    fight(sim, beside=[{"name": "Corwen", "style": "mender"}])
    call(sim, "end_fight", reason="they run")
    assert (
        allies.style_for(sim.state, DATA, who(sim, "Corwen"), "blade") == "mender"
    )  # As they fought before.
    assert_replays(sim)


# A companion and others, and several.


def test_eng_12_a_companion_and_an_ally_each_take_a_turn() -> None:
    sim = more(joined("blade"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Osk"}])
    assert [(a.name, a.guest) for a in beside(sim)] == [("Tam", False), ("Osk", True)]
    wolf = DATA.combat.threats["standard"].hits * 35
    assert [f.max_hp for f in now(sim).foes] == [wolf * (100 + RULES.more_hp) // 100] * 3
    intents(sim, "guard", "guard", "guard")
    rig(sim, 1)
    result = resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert "Tam hits" in result["summary"] and "Osk hits" in result["summary"]
    now(sim).ally.act = "back"  # type: ignore[union-attr]  # Tam keeps out of reach, so Osk meets the blows.
    intents(sim, "strike", "heavy", "guard")
    resolve_exchange(sim, "attack", "f3", Outcome.FAILURE)
    assert [a.hits_left for a in beside(sim)] == [3, 6 - 1 - 2]


def test_eng_12_an_order_reaches_the_one_it_names() -> None:
    sim = more(joined("blade"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Osk"}])
    call(sim, "fight_move", move="guard", stat="vigor", order="strike", order_to="Osk")
    assert [a.act for a in beside(sim)] == ["strike", "strike"]
    companion.order(sim, "back", 2)
    assert [a.act for a in beside(sim)] == ["strike", "back"]
    wrong = refused(sim, "fight_move", move="guard", stat="vigor", order="strike", order_to="Nobody")
    assert "one of ['Tam', 'Osk']" in wrong
    assert_replays(sim)


def test_eng_12_at_most_three_stand_beside_the_character() -> None:
    sim = meet("friendly")
    for name in ("Osk", "Mara", "Corwen"):
        sim = more(sim, name)
    four = [{"name": n} for n in ("Tam", "Osk", "Mara", "Corwen")]
    assert "at most 3" in refused(sim, "start_fight", foes=[WOLF], reason="x", beside=four)
    fight(sim, WOLF, beside=four[:3])
    assert len(beside(sim)) == 3
    assert "3 fight beside" in refused(sim, "join_fight", name="Corwen")


# Who would not, and who is forgotten.


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"disposition": "wary", "trust": -30}, "would not fight for the character"),
        ({"betrayed": True}, "betrayal not made right"),
        ({"tier": 3}, "too far above"),
        ({"role": "vessel:drovash"}, "speaks for a god"),
        ({"hurt_until": 99}, "is hurt and can't fight until"),
        ({"gone": True}, "is lost"),
    ],
)
def test_eng_12_who_would_not_fight_is_refused(change: dict[str, Any], reason: str) -> None:
    sim = someone("friendly")
    for name, value in change.items():
        setattr(who(sim), name, value)
    asked = {"foes": [WOLF], "reason": "x", "beside": [{"name": "Tam"}]}
    assert reason in refused(sim, "start_fight", **asked)
    fight(sim, WOLF)
    assert reason in refused(sim, "join_fight", name="Tam")


def test_eng_12_a_friend_who_is_there_is_never_forgotten() -> None:
    sim = there(someone("friendly"), "Tam")
    assert "Tam is there with the character" in refused(sim, "start_fight", foes=[WOLF], reason="x")
    fight(sim, WOLF, stays_out=["Tam"])
    assert not beside(sim) and "not in the fight by the rules" not in due_material(sim.state, WORLD)
    call(sim, "join_fight", name="Tam")  # They may still change their mind.
    assert now(sim).ally is not None and not now(sim).stays_out
    assert_replays(sim)
    other = there(someone("neutral"), "Tam")  # No friend: the narrator may name them, and the brief asks.
    fight(other, WOLF)
    assert "not in the fight by the rules: Tam" in due_material(other.state, WORLD)
    old = turn(turn(turn(there(someone("friendly"), "Tam"))))
    fight(old, WOLF)  # The note is too old to hold a fight back.


def test_eng_12_nobody_fights_on_both_sides() -> None:
    sim = someone("friendly")
    tam = {"name": "Tam", "tier": 1, "threat": "standard", "person": True}
    both = refused(sim, "start_fight", foes=[tam], reason="x", beside=[{"name": "Tam"}])
    assert "one of the foes" in both
    two = refused(sim, "start_fight", foes=[WOLF], reason="x", beside=[{"name": "Tam"}], stays_out=["Tam"])
    assert "both" in two


# Into a fight under way.


def test_eng_12_someone_joins_a_fight_under_way_and_no_foe_is_added() -> None:
    sim = there(someone("neutral"), "Tam")
    fight(sim, WOLF, WOLF)
    resolve_exchange(sim, "attack", "f1", Outcome.SUCCESS)
    sim = turn(sim)
    before = [(f.id, f.hp, f.max_hp) for f in now(sim).foes]
    shown = [f.intent for f in now(sim).foes]
    call(sim, "join_fight", name="Tam", style="mender")
    after = now(sim).foes
    assert [f.id for f in after] == ["f1", "f2"] and [f.intent for f in after] == shown
    for foe, (_, hp, full) in zip(after, before, strict=True):
        assert foe.max_hp == full * (100 + RULES.more_hp) // 100
        assert abs(foe.hp / foe.max_hp - hp / full) < 0.02  # The same share of it is left.
    assert "already" in refused(sim, "join_fight", name="Tam")
    assert any("Tam joins the fight on your side" in x for x in ledger_lines(sim.events))
    intents(sim, "guard", "guard")
    rig(sim, 1)
    assert "Tam hits" in resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)["summary"]
    assert_replays(sim)


def test_eng_12_one_foe_left_is_twice_as_tough_for_a_late_ally() -> None:
    sim = fight(someone("friendly"), ELITE)
    full = now(sim).foes[0].max_hp
    call(sim, "join_fight", name="Tam")
    assert now(sim).foes[0].max_hp == 2 * full


def test_eng_12_joining_needs_a_fight_and_the_tool_is_offered_only_in_one() -> None:
    sim = someone("friendly")
    assert "no fight" in refused(sim, "join_fight", name="Tam")
    assert "join_fight" not in turn_tools(sim.state, "I go", narrated=True)
    fight(sim, WOLF)
    assert "join_fight" in turn_tools(sim.state, "I go", narrated=True)


def test_eng_12_a_fight_from_an_older_save_goes_on_and_takes_an_ally() -> None:
    sim = fight(joined("blade"), WOLF, WOLF)
    saved = json.loads(sim.state.model_dump_json())
    for name in ("more_allies", "stays_out"):
        del saved["fight"][name]
    del saved["fight"]["ally"]["guest"]
    for person in saved["npcs"]:
        del person["fights_as"]
    old = GameState.model_validate(saved)
    assert old == sim.state
    sim.state = old
    sim = more(sim, "Osk", "town guard")
    call(sim, "join_fight", name="Osk")
    assert [a.name for a in beside(sim)] == ["Tam", "Osk"]
    resolve_exchange(sim, "guard", None, Outcome.SUCCESS)


def test_eng_12_a_fight_with_nobody_beside_keeps_its_shape() -> None:
    started = next(p for t, p in solo_fight().events if t == "fight_started")
    assert not {"ally", "more_allies", "stays_out"} & set(started)


# Down, away and turned.


def test_eng_12_an_ally_who_goes_down_is_hurt_and_never_lost() -> None:
    sim = fight(someone("friendly"), beside=[{"name": "Tam"}])
    now(sim).ally.hits_left = 1  # type: ignore[union-attr]
    intents(sim, "strike", "strike", "strike")
    rig(sim, 1)
    done = resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert "Tam instead, who goes down, hurt." in done["summary"]
    assert who(sim).hurt_until == sim.state.day + 3
    assert "won't die of it" in due_material(sim.state, WORLD)
    done = resolve_exchange(sim, "attack", "f1", Outcome.FAILURE)
    assert "Tam hits" not in done["summary"]
    resolve_exchange(sim, "flee", None, Outcome.SUCCESS)
    assert sim.state.fight is None and "companion_left_behind" not in types(sim)
    assert not who(sim).gone
    assert "is hurt" in refused(
        turn(sim), "start_fight", foes=[WOLF], reason="x", beside=[{"name": "Tam", "style": "blade"}]
    )
    fight(next_day(sim, 3), WOLF, beside=[{"name": "Tam"}])


def test_eng_12_allies_fight_on_while_the_character_is_down_and_a_reckoning_loses_nobody() -> None:
    sim = more(meet("friendly"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Tam"}, {"name": "Osk"}])
    go_down(sim)
    rig(sim, 1)
    from pantheon.engine.combat import downed_exchange

    said = downed_exchange(sim)["summary"]
    assert "Tam hits" in said and "Osk hits" in said


def test_eng_12_one_who_turns_from_the_character_leaves_the_fight() -> None:
    sim = more(meet("friendly"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Tam"}, {"name": "Osk"}])
    sim.emit("disposition_changed", {"id": who(sim).id, "npc": "Tam", "from": "friendly", "to": "wary"})
    companion.settle(sim)
    assert [a.name for a in beside(sim)] == ["Osk"] and now(sim).more_allies == []
    assert "Tam no longer fights on your side" in ledger_lines(sim.events)
    assert_replays(sim)


def test_eng_12_a_companion_who_parts_leaves_the_ally_in_the_fight() -> None:
    sim = more(joined("blade"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Osk"}])
    who(sim).betrayed = True
    companion.settle(sim)
    assert sim.state.companion is None and [a.name for a in beside(sim)] == ["Osk"]


def test_eng_12_an_ally_is_there_when_the_character_comes_back_into_the_fight() -> None:
    sim = more(meet("friendly"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Tam"}, {"name": "Osk"}])
    left = now(sim).model_copy(deep=True)
    sim.emit("fight_kept", {"foes": [f.id for f in left.standing]})
    sim.emit("fight_ended", {"result": "fled"})
    call(sim, "start_fight", back=True, reason="again")
    assert [(a.name, a.guest) for a in beside(sim)] == [("Tam", True), ("Osk", True)]
    assert_replays(sim)


def test_eng_12_a_trial_is_faced_alone() -> None:
    sim = fight(someone("friendly"), WOLF)
    now(sim).trial = True
    assert "alone" in refused(sim, "join_fight", name="Tam")


# What the narrator and the page read.


def test_eng_12_the_brief_names_everyone_in_the_fight_and_what_they_do() -> None:
    sim = more(joined("blade"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Osk"}])
    told = due_material(sim.state, WORLD)
    assert "Beside the character in this fight: Tam and Osk." in told
    assert "In the fight Tam strikes the foe you aim at; 3 hits left." in told
    assert "In the fight Osk covers you" in told and "order_to" in told


def test_eng_12_outside_a_fight_the_brief_has_each_of_them_act() -> None:
    sim = there(someone("friendly"), "Tam", "A porter, a carrier of sacks")
    told = due_material(sim.state, WORLD)
    assert "Here with the character: Tam. Each has a will" in told
    assert "Here with the character" not in due_material(there(someone("wary"), "Tam").state, WORLD)
    assert "Here with the character" not in due_material(there(joined(), "Tam").state, WORLD)


def test_eng_12_a_scene_that_leaves_an_ally_out_is_found() -> None:
    sim = more(joined("blade"), "Old Osk", "town guard")
    before = sim.state.model_copy(deep=True)
    fight(sim, beside=[{"name": "Old Osk"}])
    assert allies.unnamed(before, sim.state, "Tam swings, and the wolf gives ground.") == ["Old Osk"]
    assert allies.unnamed(before, sim.state, "Tam swings. Osk\u2019s shield takes the bite.") == []
    now(sim).more_allies[0].hits_left = 0  # Down before the turn: no turn to tell.
    assert allies.unnamed(sim.state, sim.state, "Tam swings.") == []


def test_eng_12_the_page_has_a_row_for_each_ally() -> None:
    sim = more(joined("blade"), "Osk", "town guard")
    fight(sim, beside=[{"name": "Osk"}])
    (row,) = allies.cards(sim.state, DATA)
    assert (row["name"], row["place"], row["hits_left"]) == ("Osk", 2, 6)
    assert row["style"] == "shield · in this fight" and row["orders"][0]["id"] == "cover"
    assert VALUES  # The companion's own row is as it was: tests/engine/test_companion.py.


def test_eng_12_help_in_a_fight_heals_the_character_only_twice() -> None:
    sim = fight(someone("friendly"))
    heal = {"kind": "heal", "source": "aid:Tam", "reason": "Tam drags them clear"}
    for _ in range(RULES.aids):
        sim = turn(sim)
        go_down(sim)
        call(sim, "apply_effect", **heal)
        assert not sim.state.downed
    sim = turn(sim)
    go_down(sim)
    assert "healed the character 2 times in this fight" in refused(sim, "apply_effect", **heal)
    assert_replays(sim)


def test_eng_12_a_foe_a_tier_up_grows_only_by_what_a_late_ally_can_do() -> None:
    sim = fight(someone("friendly"), {**ELITE, "tier": 2})
    foe = now(sim).foes[0]
    full, hits = foe.max_hp, DATA.combat.threats["elite"].hits
    assert foe.hit_hp > DATA.combat.hit_hp_at(1)
    call(sim, "join_fight", name="Tam")
    assert now(sim).foes[0].max_hp == full + hits * DATA.combat.hit_hp_at(1)


def test_eng_12_a_foe_a_tier_up_grows_the_same_when_they_are_there_from_the_start() -> None:
    sim = fight(someone("friendly"), {**ELITE, "tier": 2}, beside=[{"name": "Tam"}])
    foe, table = now(sim).foes[0], DATA.combat
    hits = table.threats["elite"].hits
    assert foe.max_hp == hits * (table.hit_hp_at(2) + table.hit_hp_at(1))
