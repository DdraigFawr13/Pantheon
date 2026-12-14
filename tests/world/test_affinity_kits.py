"""MA.S3b: each affinity's core kit (owner's round questions-core-1, 2026-12-14; D-142)."""

import shutil
from pathlib import Path

import pytest

from pantheon.world.loader import CanonError, load_data
from tests.world.test_data import WORLD

DATA = load_data(WORLD / "data")
NAMED = (*DATA.affinities.basic, *DATA.affinities.rare)
# The owner's approved kits, copied from the round (tools/core1-form-gen.py KITS).
KITS = {
    "flame": ("y_candle", "kindle"), "frost": ("y_chill_drink", "ice_bridge"),
    "tide": ("y_make_water", "y_clean_water"), "storm": ("call_the_spark", "y_static_hair"),
    "wind": ("y_breeze", "y_whisper"), "stone": ("masons_touch", "feel_the_footfall"),
    "iron": ("bend_the_bar", "y_compass_needle"), "growth": ("listen_to_the_leaves", "y_quicken"),
    "beast": ("keen_nose", "y_animal_call"), "light": ("y_light", "lantern_eye"),
    "shadow": ("y_dim", "y_night_eyes"), "life": ("count_the_pulse", "y_soothe"),
    "death": ("grave_sense", "y_preserve"), "mind": ("y_remember", "quiet_word"),
    "song": ("y_hum", "y_echo"), "binding": ("y_tie_off", "y_promise_thread"),
    "space": ("y_pocket", "y_measure"), "blood": ("red_mist", "y_blood_trail"),
    "spirit": ("y_spirit_sight", "y_call_a_spirit"),
}  # fmt: skip


def test_mas3b_kits_as_approved() -> None:
    assert DATA.affinity_kits == KITS
    assert set(DATA.affinity_kits) == set(NAMED)


def test_mas3b_kit_skills_are_everyday_commons_of_their_affinity() -> None:
    skills = {s.id: s for s in DATA.skills}
    for name, ids in DATA.affinity_kits.items():
        for skill_id in ids:
            s = skills[skill_id]
            assert (s.affinity, s.rarity, s.path, s.evolution, s.cut) == (name, "common", None, None, False)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("tide: [y_make_water, no_such_skill]", "affinity_kits: tide names no_such_skill, not a Common skill of tide"),
        ("tide: [y_make_water, y_candle]", "affinity_kits: tide names y_candle, not a Common skill of tide"),
        ("tide: [y_make_water, tidal_step]", "affinity_kits: tide names tidal_step, not a Common skill of tide"),
        ("tide: [y_make_water]", "affinity_kits: tide must name 2 different skills"),
        ("tide: [y_make_water, y_make_water]", "affinity_kits: tide must name 2 different skills"),
        ("rust: [y_make_water, y_clean_water]", "affinity_kits: rust is not a named affinity"),
    ],
)
def test_mas3b_kits_are_checked(tmp_path: Path, text: str, message: str) -> None:
    folder = tmp_path / "data"
    shutil.copytree(WORLD / "data", folder)
    path = folder / "affinity_kits.yaml"
    rows = [r for r in path.read_text(encoding="utf-8").splitlines() if not r.startswith("tide:")]
    path.write_text("\n".join([*rows, text]) + "\n", encoding="utf-8")
    with pytest.raises(CanonError, match=message.replace("[", r"\[")):
        load_data(folder)


def test_mas3b_every_affinity_needs_a_kit(tmp_path: Path) -> None:
    folder = tmp_path / "data"
    shutil.copytree(WORLD / "data", folder)
    path = folder / "affinity_kits.yaml"
    rows = [r for r in path.read_text(encoding="utf-8").splitlines() if not r.startswith("spirit:")]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    with pytest.raises(CanonError, match="affinity_kits: spirit has no kit"):
        load_data(folder)
