"""Stances that mark who strikes, cost or give back HP, let nothing heal, or climb, and the six skills
that use them (docs/specs/play-types-2.md, Part B, rule 1; MP2.S6, D-198).

The canon skills are used as they are; each check's outcome is forced, so the tests pin the
rule, not the dice.
"""

from typing import Any

import pytest

from pantheon.engine import combat, effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, check_preview
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.loader import _effect_problems
from tests.conftest import WORLD
from tests.engine.test_companion import battle, rig
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, force, move, of
from tests.engine.test_play_types import hit, no, stance, stood, terms, ward
from tests.engine.test_play_types_2 import marks, pair, taken
from tests.engine.test_play_types_2_s3 import heals, percent
from tests.engine.test_play_types_outside import ROWS
from tests.engine.test_talent_moves_d197 import held
from tests.test_effects import armed
from tests.test_skills_rework_s3 import CANON, _panel

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

NEW = {
    "wickskin": "flame", "gutter": "flame", "raise_the_lamp": "light", "hold_your_breath": "death",
    "strike_up": "song", "go_light": "space",
}  # fmt: skip

MENDING = type("Gift", (), {"kind": "regen", "name": "Mending", "params": {"percent": 10}})()


def costs(done: dict[str, Any]) -> list[int]:
    return [p["amount"] for p in of(done["events"], "effect_applied") if p["source"] == effects.STANCE]


def rest_turn(sim: Simulation, **args: Any) -> dict[str, Any]:
    """An exchange that changes no stance: a plain guard against a strike."""
    return move(armed(sim), **{"move": "guard", **args})


# Who strikes is marked --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("skill", "uses", "mark"),
    [("wickskin", 1, ("burning", 1)), ("raise_the_lamp", 2, ("blinded", 2)), ("go_light", 2, ("prone", 2))],
)
def test_strikers_are_marked_each_exchange(force: Any, skill: str, uses: int, mark: tuple[str, int]) -> None:
    sim = pair(skill)
    force(Outcome.SUCCESS)
    for _ in range(uses):
        done = ward(sim, skill)  # Its own turn counts, as other guards' marks do.
    assert marks(done) == [("f1", *mark), ("f2", *mark)]
    assert sim.state.fight is not None
    armed(sim).state.fight.foes[1].intent = "guard"
    force(Outcome.FAILURE)
    done = move(sim, move="attack", target="f1")
    assert marks(done) == [("f1", *mark)]  # Only who struck.
    now = effects.stance_of(sim.state.fight)
    assert now is not None
    assert f"{now.name}: {mark[0]} ({mark[1]}) on {sim.state.fight.foes[0].name}" in ledger_lines(
        done["events"], DATA
    )
    assert f"{sim.state.fight.foes[0].name} is {mark[0]}." in done["result"]["summary"]


def test_burning_costs_the_striker_its_hit_at_once_and_can_end_the_fight(force: Any) -> None:
    sim = stood("wickskin", hits=2)
    force(Outcome.FAILURE)
    done = ward(sim, "wickskin")
    assert taken(done) == 1 and "loses 35 HP from burning and has 35 left" in done["result"]["summary"]
    done = move(armed(sim), move="attack", target="f1")
    assert sim.state.fight is None and done["result"]["fight_over"]
    assert "burns and is down" in done["result"]["summary"]


@pytest.mark.parametrize("skill", ["raise_the_lamp", "go_light"])
def test_the_next_blow_of_a_marked_striker_is_halved(force: Any, skill: str) -> None:
    def second_blow(marked: bool) -> int:
        sim = stood(skill)
        force(Outcome.FAILURE)
        ward(sim, skill)
        ward(sim, skill)
        assert sim.state.fight is not None
        if not marked:
            sim.state.fight.foes[0].conditions.clear()
        sim.state.wounds = 0
        return damage(move(armed(sim), move="attack", target="f1")["events"])

    assert 0 < second_blow(True) <= second_blow(False) // 2 + 1


# HP lost and healed ----------------------------------------------------------------------------------------


def test_lit_costs_hp_each_exchange_but_never_the_last(force: Any) -> None:
    sim = stood("wickskin")
    force(Outcome.SUCCESS)
    first = ward(sim, "wickskin")
    price = percent(sim, 3)
    assert costs(first) == [price] and terms(sim, "attack") == [("Lit", 10)]
    assert f"-{price} HP (Lit)" in ledger_lines(first["events"], DATA)
    assert f"Lit costs the character {price} HP." in first["result"]["summary"]
    assert sim.state.fight is not None
    for left, paid in ((price, [price - 1]), (1, [])):
        sim.state.fight.foes[0].intent = "guard"  # No blow lands, so only the stance costs HP.
        sim.state.wounds = sim.state.max_hp - left
        assert costs(move(sim, move="guard")) == paid
        assert sim.state.hp == 1 and not sim.state.downed
    ward(sim, "wickskin")
    assert stance(sim) is None and costs(rest_turn(sim)) == []


def test_what_lit_costs_comes_off_before_an_oaths_mending_is_told(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(combat, "gifts_of", lambda state, data: [(None, MENDING)])
    sim = stood("wickskin")
    force(Outcome.SUCCESS)
    ward(sim, "wickskin")
    sim.state.wounds = sim.state.max_hp // 2
    done = rest_turn(sim)
    mends = f"mends {percent(sim, 10)} HP, to {sim.state.hp}."
    assert costs(done) and mends in done["result"]["summary"]


def test_lit_costs_nothing_to_who_gets_away(force: Any) -> None:
    sim = stood("wickskin")
    force(Outcome.SUCCESS)
    ward(sim, "wickskin")
    assert costs(move(armed(sim), move="flee")) == [] and sim.state.fight is None


def test_the_lamp_heals_and_unblinking_does_not(force: Any) -> None:
    sim = stood("raise_the_lamp")
    force(Outcome.TRIUMPH)
    ward(sim, "raise_the_lamp")
    assert terms(sim, "defence") == [("Lamp", 10)] and terms(sim, "attack") == [("Lamp", -5)]
    sim.state.wounds = sim.state.max_hp // 2
    done = rest_turn(sim)
    assert heals(done, "regrow") == [percent(sim, 2)]
    assert f"+{percent(sim, 2)} HP (Lamp)" in ledger_lines(done["events"], DATA)
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = "guard"
    sim.state.wounds = 1
    assert heals(move(sim, move="guard"), "regrow") == [1]  # Never more than the wounds.
    ward(sim, "raise_the_lamp")
    assert terms(sim, "attack") == [("Unblinking", 10)] and terms(sim, "defence") == []
    assert no(armed(sim), move="guard") == "no guarding while you are Unblinking"
    sim.state.wounds = sim.state.max_hp // 2
    assert heals(hit(sim), "regrow") == []


# Nothing heals ---------------------------------------------------------------------------------------------


def test_nothing_heals_the_cold_one(force: Any) -> None:
    """Every way HP comes back in a fight: a heal each turn, a heal on a hit, a Mend, a drink and aid."""
    sim = stood("hold_your_breath", "steady_pulse", "give_and_take", "clean_hands")
    force(Outcome.SUCCESS)
    ward(sim, "hold_your_breath")
    assert terms(sim, "defence") == [("Cold", 25)] and terms(sim, "attack") == [("Cold", -5)]
    sim.emit("item_changed", {"item": "healing_tonic", "quantity": 1, "reason": "test"})
    half = sim.state.max_hp // 2
    sim.state.wounds = half
    done = move(armed(sim), move="guard", skill="steady_pulse")
    assert heals(done, "regrow") == [] and sim.state.wounds >= half
    sim.state.wounds = half
    assert heals(move(armed(sim), move="attack", target="f1", skill="give_and_take"), "drain") == []
    why = "nothing heals the character while the Cold is in you"
    assert no(armed(sim), move="cast", skill="clean_hands") == why  # Refused before its cost.
    assert no(sim, move="item", item="healing_tonic") == why
    aid = apply_tool(sim, "apply_effect", {"kind": "heal", "source": "aid:Bran", "reason": "a bandage"})
    assert not aid.accepted and aid.reason == why
    ward(sim, "hold_your_breath")  # It ends, and the heal still up works again.
    assert stance(sim) is None
    sim.state.wounds = half
    assert heals(rest_turn(sim), "regrow") == [percent(sim, 5)]
    move(armed(sim), move="cast", skill="clean_hands")


def test_a_meal_still_feeds_the_cold_ones_stamina(force: Any) -> None:
    sim = stood("hold_your_breath")
    force(Outcome.SUCCESS)
    ward(sim, "hold_your_breath")
    sim.emit("item_changed", {"item": "hot_stew", "quantity": 1, "reason": "test"})
    sim.state.wounds, sim.state.stamina_spent = sim.state.max_hp // 2, sim.state.max_stamina
    eaten = move(armed(sim), move="item", item="hot_stew")
    assert of(eaten["events"], "pools_restored") and heals(eaten, "item:hot_stew") == []


def test_an_oaths_mending_gives_the_cold_one_nothing(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(combat, "gifts_of", lambda state, data: [(None, MENDING)])
    got = []
    for cold in (False, True):
        sim = stood("hold_your_breath")
        force(Outcome.SUCCESS)
        if cold:
            ward(sim, "hold_your_breath")
        sim.state.wounds = sim.state.max_hp // 2
        (ended,) = of(rest_turn(sim)["events"], "exchange_ended")
        got.append(ended.get("oath_regen", {}).get("hp", 0))
    assert got == [percent(sim, 10), 0]


def test_a_companion_and_loose_magic_give_the_cold_one_nothing(force: Any) -> None:
    """The other two ways HP comes back in a fight: a companion who tends you, and Loose Magic's warmth."""
    sim = battle("mender")
    rig(sim, 100)
    sim.emit("skill_gained", {"skill": "hold_your_breath", "rank": 1, "rarity": "common"})
    force(Outcome.SUCCESS)
    healed = []
    for args in ({}, {"skill": "hold_your_breath"}, {}):
        sim.state.wounds = sim.state.max_hp // 2
        healed.append(len(heals(move(armed(sim), move="guard", **args), "companion")))
    assert healed == [1, 0, 0]
    warmth = 0
    for seed in range(1, 40):
        sim = fight(held("loose_magic", "cinder_shot", "hold_your_breath", seed=seed), "guard", foes=(HOUND,))
        move(sim, move="guard", skill="hold_your_breath")
        if sim.state.fight is None:  # What came loose felled the hound.
            continue
        sim.state.wounds = sim.state.max_hp // 2
        done = move(armed(sim, "guard"), move="attack", target="f1", skill="cinder_shot")
        warmth += sum(p["row"] == "warmth" for p in of(done["events"], "wild_rolled"))
        assert not [p for p in of(done["events"], "effect_applied") if p["kind"] == "heal"]  # A kick hurts.
    assert warmth  # It came up, and gave nothing.


def test_the_cold_leaves_who_goes_down_so_they_can_be_raised(force: Any) -> None:
    sim = stood("hold_your_breath", "wickskin", intent="heavy")
    force(Outcome.FAILURE)
    ward(sim, "hold_your_breath")
    sim.state.wounds = sim.state.max_hp - 1
    done = move(armed(sim, "heavy"), move="attack", target="f1")
    assert sim.state.downed and stance(sim) is None
    assert any("The Cold leaves you" in line for line in ledger_lines(done["events"], DATA))
    aid = apply_tool(sim, "apply_effect", {"kind": "heal", "source": "aid:Bran", "reason": "a bandage"})
    assert aid.accepted and not sim.state.downed


# A climb ---------------------------------------------------------------------------------------------------


def test_a_march_climbs_and_turning_keeps_the_climb(force: Any) -> None:
    sim = stood("strike_up", "let_the_thief_in")
    force(Outcome.SUCCESS)
    done = ward(sim, "strike_up")
    assert effects.stance_of(sim.state.fight) is not None
    assert (of(done["events"], "self_effect_applied")[0]["left"], stance(sim)) == (effects.FIGHT, "March")
    climbed = []
    for _ in range(3):
        climbed.append((terms(sim, "attack"), terms(sim, "defence")))
        rest_turn(sim)
    assert climbed == [([("March", n)], []) for n in (10, 15, 15)]  # +5 was its own turn.
    turn = {"move": "guard", "skill": "strike_up"}
    assert "up to +20 defence, now +20 defence) on you when cast" in move_rule(sim.state, DATA, turn)
    ward(sim, "strike_up")
    assert terms(sim, "defence") == [("Refrain", 20)] and terms(sim, "attack") == []
    assert _panel(sim.state)["effects"] == [
        "Refrain: +5 defence, and as much again each turn, up to +20 defence, now +20 defence"
    ]
    assert replay(sim.events).fight.self_effects == sim.state.fight.self_effects  # type: ignore[union-attr]
    ward(sim, "let_the_thief_in")
    ward(sim, "strike_up")  # Another stance ended it, so it starts again.
    assert terms(sim, "attack") == [("March", 10)]


def test_turning_early_gives_the_other_side_what_was_climbed(force: Any) -> None:
    sim = stood("strike_up")
    force(Outcome.SUCCESS)
    ward(sim, "strike_up")
    turned = "now +10 defence) on you when cast"
    assert turned in move_rule(sim.state, DATA, {"move": "guard", "skill": "strike_up"})
    ward(sim, "strike_up")
    assert terms(sim, "defence") == [("Refrain", 15)]  # The turn's own end has counted one more.


def test_the_climb_is_in_the_odds(force: Any) -> None:
    sim = stood("strike_up")
    plain = {"move": "attack", "stat": "intellect", "target": "f1"}
    even = check_preview(sim.state, DATA, plain).chance
    force(Outcome.SUCCESS)
    ward(sim, "strike_up")
    assert check_preview(sim.state, DATA, plain).chance == even + 10


# The other skills and the words ----------------------------------------------------------------------------


def test_gutter_burns_every_foe(force: Any) -> None:
    sim = fight(character("gutter", rules=CANON), *["guard"] * 3, foes=(HOUND,) * 3)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 9
    force(Outcome.SUCCESS)
    done = move(armed(sim), move="attack", target="f1", skill="gutter")
    assert marks(done) == [(f, "burning", 1) for f in ("f1", "f2", "f3")]
    assert sim.state.cooldowns == {"gutter": 2}


def test_light_is_a_sure_escape(force: Any) -> None:
    sim = stood("go_light")
    force(Outcome.FAILURE)
    ward(sim, "go_light")
    assert terms(sim, "defence") == [("Light", 15)] and terms(sim, "attack") == [("Light", -10)]
    move(armed(sim), move="flee")
    assert sim.state.fight is None


def test_a_stance_reads_the_same_everywhere(force: Any) -> None:
    sim = stood("wickskin")
    says = "+2 to hit, whoever strikes you is burning (1), you lose 3 % HP each turn"
    cast = {"move": "guard", "skill": "wickskin"}
    assert f"Lit ({says}) on you when cast" in move_rule(sim.state, DATA, cast)
    assert f"Lit ({says})" in skill_words(character("wickskin", rules=CANON).state, DATA, "wickskin")
    force(Outcome.SUCCESS)
    done = ward(sim, "wickskin")
    assert any("You are Lit" in line for line in ledger_lines(done["events"], DATA))
    assert _panel(sim.state)["effects"] == [f"Lit: {says}"]
    assert "The character's stance: Lit" in due_material(sim.state, WORLD)
    assert "you stop being Lit when cast" in move_rule(sim.state, DATA, cast)
    done = ward(sim, "wickskin")
    assert any("You stop being Lit" in line for line in ledger_lines(done["events"], DATA))
    lamp = skill_words(character("raise_the_lamp", rules=CANON).state, DATA, "raise_the_lamp")
    assert "you heal 2 % HP each turn" in lamp and "whoever strikes you is blinded (2)" in lamp
    cold = skill_words(character("hold_your_breath", rules=CANON).state, DATA, "hold_your_breath")
    assert "nothing heals you" in cold


def test_old_payloads_have_none(force: Any) -> None:
    """A fight saved in a stance before MP2.S6 has none of the new keys, and goes on the same."""
    sim = stood("let_the_bear_in")
    force(Outcome.SUCCESS)
    ward(sim, "let_the_bear_in")
    saved = sim.state.model_dump()
    (bear,) = saved["fight"]["self_effects"]
    assert set(bear["params"]) == {"side", "name", "gives", "bars", "does"}
    loaded = GameState.model_validate(saved)
    assert loaded.fight is not None and sim.state.fight is not None
    assert loaded.fight.self_effects == replay(sim.events).fight.self_effects  # type: ignore[union-attr]
    sim.state.wounds = 5
    done = rest_turn(sim)
    assert (costs(done), heals(done, "regrow"), marks(done)) == ([], [], []) and sim.state.mendable


def test_the_loader_rejects_a_stance_with_an_unknown_condition() -> None:
    row = DATA.effect_of("own_wickskin")
    assert row is not None
    (side,) = row.params["sides"]  # type: ignore[misc]
    bad = side.model_copy(update={"strikers": side.strikers.model_copy(update={"condition": "soggy"})})  # type: ignore[union-attr]
    rows = tuple(e.model_copy(update={"params": {"sides": [bad]}}) if e is row else e for e in DATA.effects)
    found = _effect_problems(DATA.model_copy(update={"effects": rows}), set(DATA.affinities.all_named()))
    assert found == ["effect own_wickskin: unknown condition soggy"]


def test_no_stance_lowers_defence() -> None:
    sides = [s for e in DATA.effects if e.kind == "stance" for s in e.params["sides"]]  # type: ignore[union-attr]
    assert sides and all(s.gives.get("defence", 0) >= 0 for s in sides)  # type: ignore[union-attr]


def test_the_skills_belong_to_no_class_and_wait_for_the_second_offer() -> None:
    rows = {s.id: s for s in DATA.skills if s.id in NEW}
    assert {i: s.affinity for i, s in rows.items()} == NEW and all(s.classes == () for s in rows.values())
    for i, s in rows.items():
        assert s.affinity is not None and i in {x for x in DATA.shard_skills(s.affinity, s.rarity)}
        assert i not in ROWS.get(s.affinity, ())  # Part B's last slice builds that offer.
