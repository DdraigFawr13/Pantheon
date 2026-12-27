"""MA.S3b: each affinity's core kit (owner's round questions-core-1, 2026-12-14; D-142)."""

import shutil
from pathlib import Path

import pytest

from pantheon.world.loader import CanonError, load_data
from tests.conftest import WORLD as CANON
from tests.world.test_data import WORLD

assert CANON.data is not None
DATA = CANON.data
NAMED = (*DATA.affinities.basic, *DATA.affinities.rare)
# The owner's approved kits, copied from the round (tools/core1-form-gen.py KITS).
# D-216: Ask a Tree for Speak with Plants and Track by Blood for Blood Trail, which are no longer offered.
KITS = {
    "flame": ("y_candle", "kindle"), "frost": ("y_chill_drink", "ice_bridge"),
    "tide": ("y_make_water", "y_clean_water"), "storm": ("call_the_spark", "y_static_hair"),
    "wind": ("y_breeze", "y_whisper"), "stone": ("masons_touch", "feel_the_footfall"),
    "iron": ("bend_the_bar", "y_compass_needle"), "growth": ("ask_the_oldest_tree", "y_quicken"),
    "beast": ("keen_nose", "y_animal_call"), "light": ("y_light", "lantern_eye"),
    "shadow": ("y_dim", "y_night_eyes"), "life": ("count_the_pulse", "y_soothe"),
    "death": ("grave_sense", "y_preserve"), "mind": ("y_remember", "quiet_word"),
    "song": ("y_hum", "y_echo"), "binding": ("y_tie_off", "y_promise_thread"),
    "space": ("y_pocket", "y_measure"), "blood": ("red_mist", "follow_the_drop"),
    "spirit": ("y_spirit_sight", "y_call_a_spirit"),
}  # fmt: skip


def test_mas3b_kits_as_approved() -> None:
    later = DATA.affinities.later  # Each of these has its kit in its own file (MF15, D-247).
    assert {a: kit for a, kit in DATA.affinity_kits.items() if a not in later} == KITS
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


# The cheap learnable basics (owner's rounds questions-core-2 and -3, 2026-12-14: two per affinity, 3 mana, half fee).
BASICS = {
    "flame": ("ember_keep", "Ember Keep", "shape"), "frost": ("rime_sign", "Frost Mark", "shape"),
    "tide": ("dowse", "Find Water", "sense"), "storm": ("weather_eye", "Weatherwise", "sense"),
    "wind": ("gust", "Gust", "shape"), "stone": ("stone_flick", "Stone Flick", "shape"),
    "iron": ("assayers_touch", "Test Metal", "sense"), "growth": ("greenfind", "Forage", "sense"),
    "beast": ("wolfs_ear", "Wolf's Ear", "sense"), "light": ("sun_clock", "Sun Clock", "sense"),
    "shadow": ("shadecloak", "Shadecloak", "shape"), "life": ("freshen", "Freshen", "shape"),
    "death": ("deaths_tale", "Death's Tale", "sense"), "mind": ("clear_mind", "Clear Mind", "shape"),
    "song": ("bellcall", "Bellcall", "shape"), "binding": ("thread_seal", "Thread Seal", "shape"),
    "space": ("waymark", "Waymark", "sense"), "blood": ("bloodread", "Bloodread", "sense"),
    "spirit": ("spiritward", "Quiet Camp", "shape"), "force": ("soft_landing", "Soft Landing", "shape"),
    "arcane": ("magic_trail", "Magic Trail", "sense"), "poison": ("kill_pests", "Kill Pests", "shape"),
    "sand": ("hide_tracks", "Hide Tracks", "shape"), "illusion": ("spot_a_fake", "Spot a Fake", "sense"),
    "conjuring": ("floating_lamp", "Floating Lamp", "shape"),
    "summoning": ("know_the_creature", "Know the Creature", "sense"), "time": ("how_old", "How Old", "sense"),
}  # fmt: skip


SECOND = {
    "flame": ("smoulder", "Smoulder", "shape"), "frost": ("snowstride", "Snowstride", "shape"),
    "tide": ("fish_call", "Fish Call", "shape"), "storm": ("charged_grip", "Charged Grip", "shape"),
    "wind": ("scentscatter", "Scentscatter", "shape"), "stone": ("firm_ground", "Firm Ground", "shape"),
    "iron": ("lockfeel", "Lockfeel", "sense"), "growth": ("green_remedy", "Green Remedy", "shape"),
    "beast": ("beastcalm", "Beastcalm", "shape"), "light": ("glimmer", "Glimmer", "shape"),
    "shadow": ("shutter_shade", "Shutter Shade", "shape"), "life": ("small_mending", "Small Mending", "shape"),
    "death": ("gravecalm", "Gravecalm", "shape"), "mind": ("mindnote", "Mindnote", "shape"),
    "song": ("worksong", "Labour Song", "shape"), "binding": ("knotread", "Knotread", "sense"),
    "space": ("lightpack", "Lightpack", "shape"), "blood": ("blood_bar", "Blood Bar", "shape"),
    "spirit": ("spirit_offering", "Spirit Offering", "shape"),
    "force": ("stop_the_shaking", "Stop the Shaking", "shape"),
    "arcane": ("feed_magic", "Feed Magic", "shape"),
    "poison": ("spoil_food", "Spoil Food", "shape"),
    "sand": ("smother_flames", "Smother Flames", "shape"),
    "illusion": ("show_what_i_saw", "Show What I Saw", "shape"),
    "conjuring": ("pen_and_paper", "Pen and Paper", "shape"),
    "summoning": ("night_watcher", "Night Watcher", "shape"), "time": ("quick_work", "Quick Work", "shape"),
}  # fmt: skip


def test_mas3b_basics_as_approved() -> None:
    skills = {s.id: s for s in DATA.skills}
    assert {a: ids[0] for a, ids in DATA.affinity_basics.items()} == {a: b[0] for a, b in BASICS.items()}
    assert {a: ids[1] for a, ids in DATA.affinity_basics.items()} == {a: b[0] for a, b in SECOND.items()}
    for name, (skill_id, label, form) in [*BASICS.items(), *SECOND.items()]:
        s = skills[skill_id]
        assert (s.name, s.affinity, s.form, s.rarity, s.pool, s.cost, s.classes) == (
            label, name, form, "common", "mana", 6, ()
        )
        assert s.effects == () and s.fx
        assert skill_id not in DATA.shard_skills(name, "common")  # Class loot and shard draws are unchanged.
        assert skill_id not in DATA.affinity_kits[name]


def test_mas3b_basics_are_checked(tmp_path: Path) -> None:
    folder = tmp_path / "data"
    shutil.copytree(WORLD / "data", folder)
    path = folder / "affinity_basics.yaml"
    rows = [r for r in path.read_text(encoding="utf-8").splitlines() if not r.startswith("tide:")]
    path.write_text("\n".join([*rows, "tide: [y_make_water]"]) + "\n", encoding="utf-8")
    with pytest.raises(CanonError, match="affinity_basics: tide names y_make_water, not a cheap basic of tide"):
        load_data(folder)
