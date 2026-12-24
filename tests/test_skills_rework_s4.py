"""Skills rework S4 (D-103; docs/specs/skills-rework.md): effect kinds part 2, the other thirteen elements."""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.ui.cli.words import move_rule, skill_words
from pantheon.world.schemas import Effect
from tests.engine.test_magic import DATA, HOUND, RULES, character, damage, fight, force, move, of
from tests.test_effects import BRUTE, _skill, _wound, armed, rules_with

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

FIGHT_FORMS = ("bolt", "strike", "ward", "guard", "wall", "move", "mend", "bind")
STORY_ONLY = Path(__file__).resolve().parents[1] / "docs" / "specs" / "skills-rework" / "story-only.md"
CAP = 30  # D-099 (7): at most 30 fight-form skills may stay story-only.


def _ids(path: Path) -> list[str]:
    """The skill ids on a list file: one `- `id`` line each."""
    return re.findall(r"^- `(\w+)`", path.read_text(), re.MULTILINE)


def _listed() -> list[str]:
    return _ids(STORY_ONLY)  # Step 4b (D-106) sorted and removed pending-4b.md.


def test_s4_every_fight_form_skill_has_effects_or_is_listed() -> None:
    wanted = [s for s in DATA.skills if s.affinity and s.form in FIGHT_FORMS and not s.cut]
    listed = _listed()
    assert wanted and len(set(listed)) == len(listed)  # No skill is listed twice.
    bare = sorted(s.id for s in wanted if not s.effects)
    assert not [i for i in bare if i not in listed], "a bare fight-form skill is not on story-only.md"
    mapped = sorted(s.id for s in wanted if s.effects and s.id in listed)
    assert not mapped, f"{mapped} have effects but are still listed"
    unknown = [i for i in listed if i not in {s.id for s in wanted}]
    assert not unknown, f"{unknown} are not non-cut element skills of a fight form"
    assert len(listed) <= CAP, f"{len(listed)} skills are story-only; the cap is {CAP}"


def _named(effect: Effect, said: str) -> bool:
    """A stance is told by the name of each of its sides (MP.S2), a charge by its count's (MP.S1), anything
    else by its own."""
    if effect.kind == "charge":
        return DATA.counts[str(effect.params["count"])].name in said
    sides = effect.params["sides"] if effect.kind == "stance" else ()
    assert isinstance(sides, list | tuple)
    return all(name in said for name in ([getattr(s, "name", "") for s in sides] or [effect.name]))


def test_s4_every_effect_on_a_skill_acts_in_its_form() -> None:
    """A signature a skill's form cannot carry shows no preview line and does nothing: the data is wrong."""
    state = GameState()
    dead = [
        f"{s.id} ({s.form}): {e}"
        for s in DATA.skills
        if s.effects and s.form is not None
        for e in s.effects
        if (found := DATA.effect_of(e)) is not None
        and not _named(found, " ".join(t for t, _ in effects.preview(state, DATA, s)))
        and not (s.form in ("sense", "shape") and found.kind in ("story", "own"))  # Told by its `fx` (MF7).
    ]
    assert dead == []


def test_s4_preview_matches_commit_for_the_new_kinds(force: Any) -> None:
    drain = _skill("t_drain", "death", "bolt", ("death_drain",), "uncommon")
    price = _skill("t_price", "blood", "bolt", ("blood_bloodprice", "blood_bleed"))
    regrow = _skill("t_regrow", "growth", "ward", ("growth_regrow",), "uncommon")
    blink = _skill("t_blink", "space", "move", ("space_blink",))
    rules = rules_with(drain, price, regrow, blink)
    sim = fight(character("t_drain", "t_price", "t_regrow", "t_blink", rules=rules), "strike", foes=(BRUTE,))
    state, data = sim.state, sim.rules.data
    shown = [t for t, _ in effects.preview(state, data, drain)]
    assert shown == ["Drain: heal 7 % per hit"]  # Uncommon: 5 % plus one `grows` step of 2.
    check = {"move": "attack", "skill": "t_drain", "target": "f1"}
    assert all(t in move_rule(state, data, check) and t in skill_words(state, data, "t_drain") for t in shown)
    _wound(sim, 30)
    force(Outcome.SUCCESS)
    done = move(sim, move="attack", target="f1", skill="t_drain")
    assert [e["reason"] for e in of(done["events"], "effect_applied") if e["source"] == "drain"] == shown
    assert "5 HP" in skill_words(state, data, "t_price") and "Bloodprice" in skill_words(
        state, data, "t_price"
    )
    assert "no roll" in move_rule(state, data, {"move": "flee", "skill": "t_blink"})
    tags = [t for t, _ in effects.preview(state, data, regrow)]
    armed(sim)
    cast = move(sim, move="guard", skill="t_regrow")
    assert (
        [e["tag"] for e in of(cast["events"], "self_effect_applied")]
        == tags
        == ["Regrow: 10 % back each exchange (3)"]
    )


def test_s4_new_fight_state_replays(force: Any) -> None:
    sustain = _skill("t_sustain", "life", "ward", ("life_sustain",))
    mend = _skill("t_cleanse", "tide", "mend", ("tide_cleanse",))
    tether = _skill("t_tether", "binding", "bind", ("binding_tether",))
    sim = fight(
        character("t_sustain", "t_cleanse", "t_tether", rules=rules_with(sustain, mend, tether)),
        "strike",
        "strike",
        foes=(BRUTE, BRUTE),
    )
    sim.emit("backlash_rolled", {"skill": "x", "pool": "mana", "stat": "vigor", "percent": 5, "chance": 1,
                                 "roll": 50, "row": "strain", "amount": 0, "strain": 5})  # fmt: skip
    force(Outcome.SUCCESS)
    move(sim, move="cast", target="f1", skill="t_tether")
    _wound(sim, 10)
    move(armed(sim), move="cast", target="f1", skill="t_cleanse")
    assert sim.state.strains == {}
    _wound(sim, sim.state.max_hp - 3 - sim.state.wounds)
    force(Outcome.FAILURE)
    move(armed(sim), move="guard", skill="t_sustain")
    assert sim.state.hp == 1 and sim.state.fight is not None
    assert replay(sim.events).model_dump() == sim.state.model_dump()
    assert damage(sim.events) > 0


def test_s4_canon_maps_every_element_and_uses_the_new_kinds() -> None:
    mapped = {a: [s.id for s in DATA.skills if s.effects and s.affinity == a] for a in DATA.affinities.basic}
    assert all(mapped[a] for a in ("flame", "frost", "tide", "storm", "wind", "stone"))
    kinds = {DATA.effect_of(e).kind for s in DATA.skills for e in s.effects if DATA.effect_of(e)}  # type: ignore[union-attr]
    assert {"drain", "regrow", "sustain", "cleanse", "tether", "blood_price", "sure_flee"} <= kinds
    ids = {s.id: s for s in DATA.skills}
    assert ids["blood_lash"].effects == ("blood_bloodprice", "blood_bleed")
    assert ids["mending_tide"].effects == ("tide_cleanse",)  # S3 left it unbuilt; it now cleanses.


def test_s4_hound_flight_uses_no_roll_only_with_blink(force: Any) -> None:
    blink = next(s for s in DATA.skills if s.id == "short_fold")
    assert blink.effects == ("space_blink",) and blink.form == "move"
    rules = replace(RULES, data=DATA)
    sim = fight(character("short_fold", rules=rules), "strike", foes=(HOUND,))
    force(Outcome.FAILURE)
    gone = move(sim, move="flee", skill="short_fold")
    assert sim.state.fight is None and not of(gone["events"], "check_resolved")
