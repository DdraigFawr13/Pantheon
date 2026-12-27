"""Skills rework S1 (D-098, D-099; docs/specs/skills-rework.md): the approved list and paths in canon."""

import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console

from pantheon.engine.checks import MINUS
from pantheon.engine.commands import choose_class, create_character
from pantheon.engine.progression import _absorb_skill, _offer_class_skills, offer_skills
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import sheet
from pantheon.world.loader import CanonError, World, load_data
from pantheon.world.schemas import Evolution
from pantheon.world.yamlio import read_yaml
from tests.engine.test_combat import RULES
from tests.engine.test_magic import CHOICES
from tests.world.test_data import ADAPTED

SPEC = Path(__file__).resolve().parents[1] / "docs" / "specs" / "skills-rework"
EXPORT: list[dict[str, Any]] = read_yaml((SPEC / "skills.yaml").read_text(encoding="utf-8"))
PATHS: list[dict[str, Any]] = read_yaml((SPEC / "paths.yaml").read_text(encoding="utf-8"))
DATA = RULES.data


def _new(class_id: str, seed: int = 3) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 1)
    create_character(sim, CHOICES)
    choose_class(sim, class_id)
    return sim


def _text(state: GameState, world: World) -> str:
    console = Console(width=200, record=True, force_terminal=False)
    console.print(sheet(state, world))
    return console.export_text()


def _world_data(tmp_path: Path) -> Path:
    src = Path(__file__).resolve().parents[1] / "world" / "data"
    tmp_path.mkdir(parents=True, exist_ok=True)
    for f in src.glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def test_j1_renamed_and_cut(world: World) -> None:
    state = _new("cantor").state
    state.skills = {"tideward": 1, "chorus_wall": 1}
    shown = _text(state, world)
    assert "Ebb" in shown and "Chorus Wall" in shown
    ebb = next(s for s in DATA.skills if s.id == "tideward")
    assert ebb.name == "Ebb" and ebb.fx and ebb.fx in shown.replace("\n", " ")
    assert next(s for s in DATA.skills if s.id == "chorus_wall").cut is True
    for seed in range(40):  # Cantors hold the cut skill in canon: it must never be offered.
        sim = _new("cantor", seed)
        for _ in range(12):
            _offer_class_skills(sim)
            for options in sim.state.skill_offers:
                assert "chorus_wall" not in options
            sim.state.skill_offers.clear()


MA_S3 = {s.id for s in DATA.skills if s.affinity and s.pool == "stamina" and not s.classes and s.blurb}
# MP.S1 and MP.S2 (D-180): the Frost, Water and Spirit play types, from no class.
MP = {
    "numbing_air", "locked_joints", "hairline", "grow_a_fang", "all_teeth",
    "lungful", "clear_spring", "backwash", "round_again", "turn_the_tide", "floodmark",
    "name_the_guest", "aunts_warning", "thin", "cold_hand", "let_the_bear_in", "let_the_thief_in",
    "hold_the_hour", "what_the_river_saw", "leave_the_chair",
    "crashing_winds",  # MP3.S1 (D-199).
    "slip_away", "unseen_strike", "wake_your_shadow", "shadow_swap", "wind_catch", "wind_drop",  # MP3.S2.
    # MP3.S3 (D-199): Storm and Frost.
    "spark_dodge", "call_thunder", "rolling_thunder", "deep_chill", "cold_wave", "keep_on_ice", "thaw",
    "plant_a_seed", "harvest_growth", "feeding_vine", "strangle", "recall_the_tide",  # MP3.S4.
    "heat_burst", "scatter_embers", "wake_the_embers", "forge_blade", "forge_armour", "pull_in",  # MP3.S5.
    "push_away",
    # MP3.S6 (D-199): Stone, Beast and Life.
    "hold_firm", "waiting_strike", "build_frenzy", "release_frenzy", "devour", "savage_bite",
    "steady_heartbeat", "surging_heartbeat", "fill_to_the_brim", "spill_over",
    "reveal_weakness", "reveal_attack", "every_colour", "white_light", "plant_thought", "spread_thought",
    "predict_a_blow", "predict_a_guard",  # MP3.S7.
    # MP3.S8 (D-199): Death and Blood.
    "dying_breath", "inhale", "exhale", "set_the_hour", "hasten_the_hour",
    "blood_debt", "collect_debt", "cut_deep", "hold_the_edge",
    # MP3.S9 (D-199): Binding and Song.
    "tighten_the_knot", "snap_the_knot", "swear_an_oath", "call_in_the_oath",
    "resounding_chorus", "hold_the_note", "let_it_ring",
    # MP3.S10 (D-199): Spirit and Space.
    "spirit_circle", "grant_every_wish", "leave_your_body", "snap_back",
    "open_a_portal", "step_through", "push_far", "pull_near",
    # MP3.S12 (D-199): joined skills, the second 20.
    "burning_gale", "water_the_seed", "frozen_shadow", "draw_the_lightning", "mudslide", "ice_lens",
    "life_for_life", "waking_nightmare", "storm_song", "wake_the_fallen", "overgrown_beast", "iron_mountain",
    "rise_from_the_ashes", "war_howl", "iron_in_the_blood", "sworn_truth", "swear_in_blood",
    "everywhere_at_once", "bright_spirits", "endless_hallway",
    # MP2.S1 (D-198): Shadow and Wind.
    "unseen", "one_clean_cut", "something_behind_you", "scared_stiff", "lights_going_out", "lift_the_nerve",
    "borrow_a_face", "door_in_the_dark", "in_and_out", "lee_side", "return_post", "winded", "stolen_breath",
    "leave_the_ground", "stoop", "word_on_the_wind",
    # MP2.S2 (D-198): Storm, Stone, Iron and Growth.
    "jumping_spark", "grounding_strike", "static_coat", "discharge_all", "eyeblink", "before_the_thunder",
    "turn_the_weather", "dig_in", "not_today", "heavy_feet", "last_expression", "open_the_seam",
    "shear_the_rivets", "finders_keepers", "change_arms", "hanging_knife", "send_them_all",
    "drag_by_the_mail", "clash_together", "true_ring", "bristle", "deep_bark", "puffball", "dream_cap",
    "ask_the_oldest_tree", "set_a_table",
    # MP2.S3 (D-198): Beast, Light, Life and Death.
    "blood_scent", "run_it_down", "change_skin", "no_leash", "taste_of_it", "errand_crow", "low_voices",
    "harsh_noon", "sentence", "split_beam", "bright_shield", "first_light", "noonfall", "plain_speech",
    "steady_pulse", "clean_hands", "give_and_take", "bright_blow", "one_more", "back_on_your_feet",
    "name_the_sickness", "strong_stomach", "gleaning", "call_time", "grey_touch", "years_at_once",
    "three_questions", "still_watch",
    # MP2.S4 (D-198): Flame, Mind and Song.
    "tinderline", "last_match", "bank_the_fire", "vent", "glowing_hilt", "slagged_plate",
    "what_the_ashes_saw", "wrong_friend", "idle_hands", "three_of_me", "crowded_room", "plant_a_doubt",
    "wake_screaming", "surface_thoughts", "pick_a_verse", "bring_it_home", "hush_now", "everybody_down",
    "strike_the_bell", "right_note", "everyone_listen", "catchy_tune",
    # MP2.S5 (D-198): Binding, Space and Blood.
    "crossed_stars", "everything_at_once", "shared_skin", "pull_the_knot", "sealed_step", "written_ring",
    "fair_terms", "half_a_step_out", "behind_you", "bad_door", "maze_of_doors", "familiar_door",
    "deep_pocket", "paper_cuts", "pull_the_thread", "pay_up_front", "drink_deep", "fresh_vigour",
    "follow_the_drop",
    # MP2.S6 (D-198): stances that do more.
    "wickskin", "gutter", "raise_the_lamp", "hold_your_breath", "strike_up", "go_light",
    # MP2.S7 (D-198): spare health.
    "rimecoat", "shed_ice", "layer_on", "burst_the_buckles", "new_bark", "overfull", "gather_bones", "rattle",
    # MP2.S8 (D-198): answering a move, and ties.
    "interrupt", "counter_shock", "heavy_parry", "perfect_parry", "read_the_guard", "think_ahead",
    "tie_together", "tie_them_all", "link_minds", "link_all_minds", "blood_link", "strike_the_link",
    # MP2.S9 (D-198): now or later.
    "delayed_blast", "detonate", "start_a_rockslide", "avalanche", "healing_seed", "early_harvest",
    "borrow_strength", "pass_the_debt", "exile", "strike_the_fallen",
    # MP2.S10 (D-198): holding harm.
    "spread_the_pain", "turn_back_time", "take_their_pain", "ease_the_pain", "gather_scars", "avenge_scars",
    # MP2.S11 (D-198): a body beside you.
    "lightning_rod", "blow_up_the_rod", "stone_golem", "repair_golem", "call_a_wolf", "hunt_together",
    "raise_the_dead", "corpse_burst",
    # MP2.S12 (D-198): the ground changes.
    "sheet_ice", "through_the_ice", "soak_the_ground", "sweep_their_feet", "break_the_ground", "open_a_pit",
    "tangled_ground", "strangling_vines", "put_out_the_lights", "strike_in_the_dark", "slam_to_the_ground",
    "knock_together",
}  # fmt: skip

# D-200: the workshop skills the owner renamed later. The export keeps the names approved on 2026-12-02.
RENAMED = {
    "rooted": "Anchored", "wind_path": "Wind Leap", "x_arcanist_marginalia": "Read Magic",
    "x_cutpurse_lift": "Steal", "x_cutpurse_patter": "Distract", "x_hexer_poppet": "Cursed Doll",
}  # fmt: skip


def test_no_two_skills_share_a_name() -> None:
    """D-200: "Rooted" was two skills, and "Worksong" stood beside "Work Song"."""
    seen: dict[str, list[str]] = {}
    for skill in DATA.skills:
        if not skill.cut:
            seen.setdefault("".join(c for c in skill.name.lower() if c.isalnum()), []).append(skill.id)
    assert {name: ids for name, ids in seen.items() if len(ids) > 1} == {}


def in_steps(fx: str) -> str:
    """The workshop's words with a bonus as the player reads it: +10 of a hundred is +2 (D-259)."""
    return re.sub(rf"([+{MINUS}])(\d*[05])\b(?!%| (?:on )?defence)", lambda m: f"{m[1]}{int(m[2]) // 5}", fx)


def test_s1_every_workshop_skill_loaded() -> None:
    assert len(MA_S3) == 11
    assert len(EXPORT) == 466
    # Tier 2 lists: D-128; MA.S3's elemental martial skills (D-140) came after the workshop, and so did MP.
    later = (
        ADAPTED | MA_S3 | MP | DATA.basic_ids() | {s.id for s in DATA.skills if s.joins is not None}
    )  # MP3.S11.
    later |= {s.id for s in DATA.skills if s.affinity in DATA.affinities.later}  # MF15.
    loaded = {s.id: s for s in DATA.skills if s.tier == 1 and s.id not in later}
    for row in EXPORT:
        skill = loaded[row["id"]]
        assert (skill.name, skill.form, skill.rarity, skill.affinity) == (
            RENAMED.get(row["id"], row["name"]),
            row["form"],
            row["rarity"],
            row["affinity"],
        )
        assert set(skill.classes) == set(row["classes"]), row["id"]
        assert (skill.path, skill.cut, skill.fx) == (
            row.get("path"),
            bool(row.get("cut")),
            in_steps(row["fx"]),
        )
    assert len(loaded) == 466


def test_s1_paths_three_per_class_two_skills_each() -> None:
    assert len(PATHS) == 25
    by_class = {c.id: c for c in DATA.classes}
    for entry in PATHS:
        paths = by_class[entry["class"]].paths
        assert [(p.id, p.name, p.style) for p in paths] == [
            (p["id"], p["name"], p["style"]) for p in entry["paths"]
        ]
        assert len(paths) == 3
        for p in paths:
            owned = [s for s in DATA.skills if s.path == p.id and s.tier == 1]
            assert len(owned) == 2 and all(s.classes == (entry["class"],) for s in owned)


def test_s1_no_path_skill_offered_before_paths() -> None:
    path_ids = {s.id for s in DATA.skills if s.path and s.tier == 1}
    assert len(path_ids) == 150
    for class_id in ("sellsword", "cantor", "elementalist"):
        for seed in range(20):
            sim = _new(class_id, seed)
            for _ in range(10):
                _offer_class_skills(sim)
                for options in sim.state.skill_offers:
                    assert not path_ids & set(options)
                sim.state.skill_offers.clear()


def test_s1_an_evolved_character_is_offered_its_base_class_skills() -> None:
    blademaster = Evolution(
        id="blademaster", name="Blademaster", from_class="sellsword", primary="vigor", secondary="agility"
    )
    rules = dataclasses.replace(
        RULES, data=DATA.model_copy(update={"evolutions": (*DATA.evolutions, blademaster)})
    )
    sim = Simulation(GameState(), RngStreams.from_seed(3), rules, 1)
    create_character(sim, CHOICES)
    choose_class(sim, "sellsword")
    sim.state.class_id = "blademaster"
    sim.state.skill_offers.clear()
    sim.state.level = 3
    offer_skills(sim)
    assert sim.state.skill_offers, "the base class's skills must still be offered after evolving"
    sellsword = {s.id for s in DATA.skills if "sellsword" in s.classes}
    assert set(sim.state.skill_offers[0]) <= sellsword


def test_s1_a_shard_does_not_teach_a_cut_skill() -> None:
    sim = _new("cantor")
    sim.state.affinities["song"] = 1
    with pytest.raises(Rejected, match="no longer taught"):
        _absorb_skill(sim, "chorus_wall", "uncommon")


def _reload(tmp_path: Path, file: str, old: str, new: str) -> str:
    folder = _world_data(tmp_path)
    target = folder / file
    text = target.read_text(encoding="utf-8")
    assert old in text
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(CanonError) as err:
        load_data(folder)
    return str(err.value)


def test_s1_the_loader_rejects_a_bad_path_and_a_cut_skill_in_discoveries(tmp_path: Path) -> None:
    skill = next(s for s in DATA.skills if s.path)
    assert f"id: {skill.id}," in (Path(__file__).resolve().parents[1] / "world/data/skills.yaml").read_text(
        encoding="utf-8"
    )
    message = _reload(tmp_path / "a", "skills.yaml", f"path: {skill.path}", "path: no_such_path")
    assert "unknown path no_such_path" in message
    other = next(s for s in DATA.skills if s.path and s.path != skill.path and s.classes != skill.classes)
    message = _reload(tmp_path / "b", "skills.yaml", f"path: {skill.path}", f"path: {other.path}")
    assert "its classes must be exactly" in message
    discovery = DATA.discoveries[0].skill
    message = _reload(
        tmp_path / "c", "skills.yaml", f"{{id: {discovery}, ", f"{{id: {discovery}, cut: true, "
    )
    assert "a cut skill cannot be discovered" in message


def test_s1_a_class_with_skills_needs_three_paths_of_two(tmp_path: Path) -> None:
    sellsword = next(e for e in PATHS if e["class"] == "sellsword")
    gone = sellsword["paths"][2]["id"]
    folder = _world_data(tmp_path)
    text = (folder / "classes.yaml").read_text(encoding="utf-8")
    assert f"id: {gone}" in text
    # Rename a path id in classes.yaml only: its two skills now point at an unknown path.
    (folder / "classes.yaml").write_text(text.replace(f"id: {gone}", "id: zz_gone", 1), encoding="utf-8")
    with pytest.raises(CanonError, match=f"unknown path {gone}"):
        load_data(folder)
