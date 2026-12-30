"""Tier 2 techniques earned by practising a skill. No new save fields."""

from pantheon.engine.state import GameState

STAFF = 5
RESERVE = 4
RECALL = 4
TECHNIQUES = {
    "arcane_bolt": (
        "Crossfire",
        "While a bolt circles you, a successful plain attack gets past a block and spends the bolt.",
    ),
    "falling_anvil": (
        "Aftershock",
        "Finish a foe preparing a heavy attack to knock down the first other enemy within reach.",
    ),
    "conjure_weapon": (
        "Walking Staff",
        f"Choose a staff to regain up to {STAFF} stamina as you swing, even on a miss.",
    ),
    "mana_blade": (
        "Deep Draw",
        f"Deal damage at a quarter of your mana or less to draw up to {RESERVE} extra mana.",
    ),
    "held_edge": ("Recall", f"If the attack with the blade fails, recover up to {RECALL} mana as it breaks."),
}


def ready(state: GameState, skill: str) -> bool:
    growth = state.skill_growth.get(skill)
    return state.tier >= 2 and growth is not None and len(growth.ways) >= 2 and skill in TECHNIQUES


def description(state: GameState, skill: str) -> list[str]:
    if skill not in TECHNIQUES:
        return []
    name, rule = TECHNIQUES[skill]
    when = "Active" if ready(state, skill) else "Unlocks at Tier 2 with two growths"
    return [f"{name} · {when}. {rule}"]
