"""D-114 (owner, form kit2, 2026-12-03): skill changes for the last 11 paths, all as recommended."""

from tests.engine.test_magic import DATA

KIT2 = {  # Skill id: (form, effect ids).
    "x_fistsworn_redirect": ("guard", ("own_x_fistsworn_redirect", "own_x_fistsworn_redirect_2")),
    "x_fistsworn_hundred_blows": ("strike", ("own_x_fistsworn_hundred_blows",)),
    "x_inquisitor_holy_terror": ("bolt", ("light_blind", "own_x_inquisitor_holy_terror")),
    "x_gearwright_shock_jar": ("bolt", ("storm_shock", "own_x_gearwright_shock_jar")),
    "x_riftwalker_rift_bolt": ("bolt", ("own_x_riftwalker_rift_bolt",)),
    "x_arcanist_collapse": ("bolt", ("space_fold", "own_x_arcanist_collapse")),
    "x_hexer_poppet": ("bind", ("own_x_hexer_poppet",)),
    "x_greenwarden_briar_armour": ("ward", ("growth_thorns", "own_x_greenwarden_briar_armour")),
    "x_skinchanger_thick_fur": ("ward", ("beast_hide", "own_x_skinchanger_thick_fur")),
    "x_runesmith_field_repair": ("ward", ("iron_plate",)),
}
EFFECTS = {  # Effect id: (kind, params).
    "own_x_fistsworn_redirect_2": ("slip", {"blows": 1}),
    "own_x_fistsworn_hundred_blows": ("extra_hit", {"hits": 1}),  # Every foe, not only a prone one.
    "own_x_inquisitor_holy_terror": ("extra_hit", {"hits": 1}),
    "own_x_gearwright_shock_jar": ("extra_hit", {"hits": 1}),
    "own_x_riftwalker_rift_bolt": ("condition", {"condition": "prone", "exchanges": 2}),
    "own_x_arcanist_collapse": ("condition", {"condition": "prone", "exchanges": 1}),
    "own_x_hexer_poppet": ("tether", {"hits": 1}),
    "own_x_greenwarden_briar_armour": ("bonus", {"stat": "defence", "amount": 10, "exchanges": 3}),
    "own_x_skinchanger_thick_fur": ("bonus", {"stat": "defence", "amount": 5, "exchanges": 3}),
}


def test_d114_kit2_skills_take_the_approved_forms_and_effects() -> None:
    skills = {s.id: s for s in DATA.skills}
    assert {k: (skills[k].form, tuple(skills[k].effects)) for k in KIT2} == KIT2
    assert skills["x_hexer_poppet"].cooldown == 2 and skills["x_runesmith_field_repair"].cooldown in (None, 0)
    for eid, (kind, params) in EFFECTS.items():
        effect = DATA.effect_of(eid)
        assert effect is not None and (effect.kind, dict(effect.params)) == (kind, params), eid
