"""D-113 (owner, form kit1, 2026-12-03): skill changes for nine paths, each "Yes, as proposed"."""

from tests.engine.test_magic import DATA

KIT1 = {  # Skill id: (form, effect ids).
    "x_cantor_drumbeat": ("ward", ("own_x_cantor_drumbeat",)),
    "x_gravewalker_raise": ("bolt", ("own_x_gravewalker_raise",)),
    "x_gravewalker_bone_spears": (
        "bolt",
        ("own_x_gravewalker_bone_spears", "own_x_gravewalker_bone_spears_2"),
    ),
    "x_hexer_borrowed_power": ("bolt", ("own_x_hexer_borrowed_power",)),
    "x_marshal_read_the_field": ("ward", ("own_x_marshal_read_the_field",)),
    "x_oathknight_pilgrim_s_road": (
        "move",
        ("own_x_oathknight_pilgrim_s_road", "own_x_oathknight_pilgrim_s_road_2"),
    ),
    "x_skinchanger_hunt_down": ("move", ("beast_pounce", "beast_frenzy")),
    "x_votary_exorcise": ("bolt", ("light_smite", "own_x_votary_exorcise")),
    "x_wayfinder_running_shot": ("move", ("wind_deflect",)),
    "x_wildblood_living_bolt": ("move", ("storm_shock", "storm_surge")),
}
KINDS = {  # The new own effects: (kind, affinity).
    "own_x_cantor_drumbeat": ("regrow", "song"),
    "own_x_gravewalker_raise": ("extra_hit", "death"),
    "own_x_gravewalker_bone_spears_2": ("extra_hit", "death"),
    "own_x_hexer_borrowed_power": ("extra_hit", "binding"),
    "own_x_marshal_read_the_field": ("slip", "martial"),
    "own_x_oathknight_pilgrim_s_road": ("regrow", "life"),
    "own_x_oathknight_pilgrim_s_road_2": ("slip", "life"),
    "own_x_votary_exorcise": ("extra_hit", "light"),
}


def test_d113_kit1_skills_take_the_approved_forms_and_effects() -> None:
    skills = {s.id: s for s in DATA.skills}
    assert {k: (skills[k].form, tuple(skills[k].effects)) for k in KIT1} == KIT1
    for eid, (kind, affinity) in KINDS.items():
        effect = DATA.effect_of(eid)
        assert effect is not None and (effect.kind, effect.affinity) == (kind, affinity), eid
