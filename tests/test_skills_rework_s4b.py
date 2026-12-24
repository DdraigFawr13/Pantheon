"""Skills rework step 4b (D-106; owner, forms storyonly2 and s4bsig): the 140 pending skills sorted."""

from dataclasses import replace
from pathlib import Path
from typing import Any

from pantheon.engine.checks import Outcome
from pantheon.world.adapted import OWN
from tests.engine.test_magic import DATA, RULES, character, damage, fight, force, move, of
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

CANON = replace(RULES, data=DATA)
SPECS = Path(__file__).resolve().parents[1] / "docs" / "specs" / "skills-rework"
APPROVED = (  # Form s4bsig: the owner approved each of these 25 signatures.
    "beast_rend",
    "beast_hide",
    "beast_pounce",
    "binding_charm",
    "blood_clot",
    "blood_rage",
    "death_dread",
    "flame_forge",
    "iron_plate",
    "life_balm",
    "life_purify",
    "life_mercy",
    "light_dawn",
    "light_judgement",
    "light_aegis",
    "mind_dread",
    "mind_lapse",
    "mind_glimpse",
    "song_dirge",
    "space_displace",
    "space_warp",
    "stone_unmoved",
    "stone_shieldwall",
    "storm_overcharge",
    "wind_gust",
)


def _skill(id_: str) -> Any:
    return next(s for s in DATA.skills if s.id == id_)


def test_s4b_the_approved_signatures_are_canon_and_used() -> None:
    used = {e for s in DATA.skills for e in s.effects}
    assert all(DATA.effect_of(i) is not None and i in used for i in APPROVED)
    own = [e for e in DATA.effects if e.id.startswith("own_") and not e.id.startswith(OWN)]
    owners = {e.id: [s.id for s in DATA.skills if e.id in s.effects] for e in own}
    # One skill each, its own; a second own effect on one skill takes the suffix _2 (D-113).
    assert all(owners[e.id] == [e.id.removeprefix("own_").removesuffix("_2")] for e in own)
    assert not (SPECS / "pending-4b.md").exists()  # Step 4b empties and removes the waiting list.


def test_s4b_sanctuary_and_revive_use_life_sustain() -> None:  # Owner, form s4bsig `sustain`.
    assert _skill("sanctuary").effects == ("life_sustain",) == _skill("x_votary_revive").effects


def test_s4b_poison_and_dirge_cut_the_blow_by_ten(force: Any) -> None:  # Owner: keep both, same numbers.
    rows = {c.id: (c.effect, c.blow_cut, c.check_bonus) for c in DATA.conditions}
    assert rows["poisoned"] == rows["dismayed"] == ("weakened", 10, 10)
    lament = fight(character("x_cantor_lament", rules=CANON), "strike", foes=(BRUTE,))
    force(Outcome.SUCCESS)
    sung = move(lament, move="cast", target="f1", skill="x_cantor_lament")  # A Bind: it holds and dismays.
    assert "dismayed" in [a["condition"] for a in of(sung["events"], "condition_applied")]
    sim = fight(character("viper_spit", rules=CANON), "strike", foes=(BRUTE,))
    done = move(sim, move="attack", target="f1", skill="viper_spit")
    assert "poisoned" in [a["condition"] for a in of(done["events"], "condition_applied")]
    force(Outcome.FAILURE)
    percent = 15 * 150 // 100 - 10  # A strike, elite: 15 % x 150 %, less the cut of 10.
    assert damage(move(armed(sim), move="guard")["events"]) == -(-sim.state.max_hp * percent // 100)
