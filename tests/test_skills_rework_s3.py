"""Skills rework S3 (D-102; docs/specs/skills-rework.md): effect kinds part 1, the six basic elements."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import effects, magic
from pantheon.engine.checks import Outcome
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.session import Session
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.adapted import OWN
from pantheon.world.loader import _effect_problems
from tests.engine.test_magic import DATA, HOUND, RULES, character, damage, fight, force, move, of
from tests.test_effects import BRUTE, _skill, armed, rules_with
from tests.world.test_data import ADAPTED

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

CANON = replace(RULES, data=DATA)  # The real skills, not the fixtures.
AFFINITIES = {a for a in (*DATA.affinities.basic, *DATA.affinities.rare)}


def _panel(state: Any) -> dict[str, Any]:
    session = Session.__new__(Session)
    session.rules = CANON  # The fight panel also shows the current Last Breath rules.
    session.world = type("W", (), {"data": DATA})()  # type: ignore[assignment]
    found = session.fight_data(state)
    assert found is not None
    return found


def test_j3_flame_ward_vs_water_ward(force: Any) -> None:
    mantle = next(s for s in DATA.skills if s.id == "ember_mantle")
    ebb = next(s for s in DATA.skills if s.id == "tideward")
    assert (mantle.effects, ebb.effects) == (("flame_burn",), ("tide_slip",))  # Their approved `fx` say so.
    assert (mantle.form, mantle.rarity, ebb.form, ebb.rarity) == ("ward", "common", "move", "common")
    hot = fight(character("ember_mantle", rules=CANON), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)  # Same seed and the same roll result in both runs.
    burnt = move(hot, move="guard", skill="ember_mantle")
    assert damage(burnt["events"]) > 0  # The foe's blow lands...
    assert [(a["foe"], a["condition"], a["tag"]) for a in of(burnt["events"], "condition_applied")] == [
        ("f1", "burning", "Burn (1)")  # ...and it burns.
    ]
    assert "Burn (1) on Ash Hound" in ledger_lines(burnt["events"], DATA)
    cold = fight(character("tideward", rules=CANON), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    slid = move(cold, move="flee", skill="tideward")
    assert damage(slid["events"]) == 0 and "[bold]Slip: 2 blows[/bold]" in ledger_lines(slid["events"], DATA)
    assert [c for c in _panel(cold.state)["effects"]] == [
        "Slip: 2 blows, 1 left"
    ]  # The fight panel names it.
    assert damage(move(armed(cold), move="guard")["events"]) == 0  # The second blow is blocked in full.
    assert damage(move(armed(cold), move="guard")["events"]) > 0  # The Slip is spent.


def test_s3_effects_replace_applied_by(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    brand = next(s for s in DATA.skills if s.id == "ember_brand")
    assert brand.effects == ("flame_burn",)
    bare = brand.model_copy(update={"id": "ember_bare", "effects": ()})
    rules = replace(RULES, data=DATA.model_copy(update={"skills": (*DATA.skills, bare)}))
    new = fight(character("ember_brand", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    got = of(move(new, move="attack", target="f1", skill="ember_brand")["events"], "condition_applied")
    assert [(a["condition"], a["exchanges"], a["tag"]) for a in got] == [("burning", 1, "Burn (1)")]
    old = fight(character("ember_bare", rules=rules), "strike", foes=(BRUTE,))
    got = of(move(old, move="attack", target="f1", skill="ember_bare")["events"], "condition_applied")
    assert got == [
        {"foe": "f1", "name": "Brute", "condition": "burning", "exchanges": magic.hit_length(DATA, "burning")}
    ]  # No effects: the old rule, unchanged.
    sim = character("ember_brand", rules=rules)
    assert magic.hit_conditions(sim.state, DATA, brand) == []  # Its own element's condition is retired.
    assert magic.hit_conditions(sim.state, DATA, bare) == ["burning"]
    # A Two-Natured Talent's second element still counts, on top of the skill's own signatures (D-079).
    monkeypatch.setattr(magic, "skill_affinities", lambda *_: ["flame", "frost"])
    assert magic.hit_conditions(sim.state, DATA, brand) == ["held"]  # Frost's, not flame's.
    assert magic.hit_conditions(sim.state, DATA, bare) == ["held", "burning"]


def test_s3_preview_matches_commit(force: Any) -> None:
    """The preview's tags are the ones the commit writes, at the skill's rarity (GAME-02)."""
    fire = _skill("t_wildfire", "flame", "bolt", ("flame_burn", "flame_spread"), "uncommon")
    slip = _skill("t_slip", "tide", "move", ("tide_slip",), "uncommon")
    rules = rules_with(fire, slip)
    sim = fight(character("t_wildfire", "t_slip", rules=rules), "strike", "strike", foes=(BRUTE, BRUTE))
    state, data = sim.state, sim.rules.data
    shown = [t for t, _ in effects.preview(state, data, fire)]
    assert shown == ["Burn (2)", "Spread: to 2 more foes"]  # Uncommon: one rarity row above Common.
    check = {"move": "attack", "skill": "t_wildfire", "target": "f1"}
    assert all(t in move_rule(state, data, check) for t in shown)
    assert all(t in skill_words(state, data, "t_wildfire") for t in shown)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="t_wildfire")
    assert [a["tag"] for a in of(done["events"], "condition_applied")] == shown
    assert [a["exchanges"] for a in of(done["events"], "condition_applied")] == [2, 2]
    cast = [t for t, _ in effects.preview(state, data, slip)]
    other = fight(character("t_slip", rules=rules), "strike", foes=(BRUTE,))
    force(Outcome.FAILURE)
    done = move(other, move="flee", skill="t_slip")
    assert [a["tag"] for a in of(done["events"], "self_effect_applied")] == cast == ["Slip: 3 blows"]
    assert [c.split(",")[0] for c in _panel(other.state)["effects"]] == cast


def test_s3_canon_effects_load_and_the_loader_rejects_bad_ones() -> None:
    canon = [e for e in DATA.effects if not e.id.startswith(OWN)]  # Those of MF7 have files of their own.
    canon = [e for e in canon if e.affinity not in DATA.affinities.later]  # So have those of MF15.
    own = [e for e in canon if e.id.startswith("own_")]  # Step 4b (D-106): one skill's own each.
    tier_2 = [e for e in own if e.id.startswith("own_t2_")]  # Counted in test_tier2_skills (D-128).
    # 57 + 25 signatures; own effects: 58 in 4b, 26 Martial (D-112), 8 in kit1 (D-113), 7 in kit2 (D-114),
    # 3 in MP.S1 and 12 in MP.S2 (D-180), 19 in MP2.S1, 30 in MP2.S2, 31 in MP2.S3,
    # 25 in MP2.S4, 21 in MP2.S5, 7 in MP2.S6, 9 in MP2.S7, 15 in MP2.S8,
    # 12 in MP2.S9, 6 in MP2.S10 and 8 in MP2.S11 and 13 in MP2.S12 (D-198), 1 in MP3.S1, 8 in MP3.S2,
    # 8 in MP3.S3, 5 in MP3.S4, 7 in MP3.S5, 11 in MP3.S6, 8 in MP3.S7,
    # 10 in MP3.S8, 7 in MP3.S9, 9 in MP3.S10, 27 in MP3.S11
    # and 27 in MP3.S12 (D-199) and 1 and 7 for long versions (MF5.S1 and S2, D-210).
    assert len(canon) - len(own) == 90 and len(own) - len(tier_2) == 438
    assert {e.affinity for e in DATA.effects} <= AFFINITIES | {"martial"}
    assert _effect_problems(DATA, AFFINITIES) == []
    mapped = {
        a: [
            s.id for s in DATA.skills if s.effects and s.affinity == a and s.tier == 1 and s.id not in ADAPTED
        ]
        for a in DATA.affinities.basic
    }
    six = ("flame", "frost", "tide", "storm", "wind", "stone")
    # S3 mapped 11, 5, 4, 10, 4 and 3; S4 (D-103) took 2 more Tide, 2 Wind and 1 Stone from the leftovers;
    # step 4b (D-106) mapped the pending skills of these six elements; MA.S3 (D-140) added 1 Frost, 1 Storm;
    # MP.S1 (D-180) added 5 Frost, MP.S2 6 Water, MP2.S1 (D-198) 7 Wind, MP2.S2 6 Storm and 4 Stone,
    # MP2.S4 6 Flame, MP2.S8 2 Storm, MP2.S9 2 Flame and 2 Stone,
    # MP2.S11 2 Storm and 2 Stone, MP2.S12 2 each of Frost, Water, Wind and Stone, MP3.S4 1 Water,
    # MP3.S5 3 Flame, MP3.S6 2 Stone, MP3.S11 1 each of Water,
    # Storm and Wind and 2 of Stone, MP3.S12 2 Flame and 1 each of Frost, Water, Storm and Stone (a joined
    # skill is counted by its first affinity).
    assert {a: len(mapped[a]) for a in six} == {
        "flame": 30,
        "frost": 21,
        "tide": 18,
        "storm": 35,
        "wind": 25,
        "stone": 28,
    }
    ember = next(s for s in DATA.skills if s.id == "ember_brand")

    def problems(**change: Any) -> list[str]:
        skills = tuple(s if s.id != "ember_brand" else ember.model_copy(update=change) for s in DATA.skills)
        return _effect_problems(DATA.model_copy(update={"skills": skills}), AFFINITIES)

    assert problems(effects=("flame_nope",)) == ["skill ember_brand: unknown effect flame_nope"]
    assert "not its affinity" in problems(effects=("frost_chill",))[0]
    assert "0 to 2" in problems(effects=("flame_burn", "flame_melt", "flame_spread"))[0]


def test_s3_slowed_and_weakened_cut_blows_and_help_checks(force: Any) -> None:
    for condition, cut, bonus in (("chilled", 5, 10), ("cursed", 5, 5)):
        sim = fight(character(rules=CANON), "strike", foes=(BRUTE,))
        sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": condition, "exchanges": 2})
        labels = magic.bonuses(sim.state, DATA, None, "attack", "f1")
        named = (f"{condition.capitalize()} foe", bonus)  # As the reasons beside the odds say it (D-188).
        assert named in labels  # Its own line, and it ends with the condition.
        percent = 15 * 150 // 100 - cut  # A strike, elite: 15 % x 150 %, less the cut.
        force(Outcome.FAILURE)
        assert damage(move(sim, move="guard")["events"]) == DATA.combat.blow_cost(1, percent)
        sim.emit("condition_ended", {"foe": "f1", "name": "Brute", "condition": condition})
        assert named not in magic.bonuses(sim.state, DATA, None, "attack", "f1")


def test_s3_confused_loses_its_blow_one_time_in_two_and_lulled_wakes_when_hit(force: Any) -> None:
    lost = 0
    for seed in range(8):
        sim = fight(character(rules=CANON), "strike", foes=(BRUTE,))
        sim.rng = type(sim.rng).from_seed(seed)
        sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "confused", "exchanges": 2})
        force(Outcome.FAILURE)
        done = move(sim, move="guard")
        strayed = of(done["events"], "blow_strayed")
        assert bool(strayed) == (damage(done["events"]) == 0)
        lost += len(strayed)
    assert 0 < lost < 8  # Rolled on the `world` stream: some stray, some do not.
    sim = fight(character("rime_dart", rules=CANON), "strike", foes=(BRUTE,))
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "lulled", "exchanges": 3})
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="rime_dart")
    assert {"foe": "f1", "name": "Brute", "condition": "lulled"} in of(done["events"], "condition_ended")


def test_s3_new_fight_state_replays_and_old_events_still_fold(force: Any) -> None:
    from pantheon.engine.state import replay

    ebb = _skill("t_ebb", "tide", "move", ("tide_slip",))
    sim = fight(character("t_ebb", rules=rules_with(ebb)), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    move(sim, move="flee", skill="t_ebb")
    assert replay(sim.events).model_dump() == sim.state.model_dump()
    assert sim.state.fight is not None and sim.state.fight.sustain_used is False
