"""What a new character came out as, for the Table page to show before the first picks (D-213).

Plain data read from the state: the dice and the choices are already settled, and nothing here decides
anything (GAME-02). The words say what each number means; every number and limit is the engine's own.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, mixes
from pantheon.engine.state import STATS, GameState
from pantheon.engine.traits import known_skills
from pantheon.ui.cli.sheet_cards import stat_card
from pantheon.ui.cli.skill_cards import list_text
from pantheon.ui.cli.talent_cards import talent_card
from pantheon.world.schemas import GameData

# What each named affinity is for, in a few plain words. Assumed wording, from what its skills do.
AFFINITY_WORDS = {
    "flame": "Fire. Burn foes so they lose more HP, or build up heat and use it all in one attack.",
    "frost": "Ice. Slow foes or stop them from attacking, and make shields and bridges.",
    "tide": "Water. Block attacks, heal yourself, and knock foes down.",
    "storm": "Lightning. Stop foes from attacking, or build up charge and use it all in one attack.",
    "wind": "Air. Move fast, jump far, and knock foes down.",
    "stone": "Rock. Block attacks, stop foes from moving, and get past their armour.",
    "iron": "Metal. Make weapons better, break armour, and open locks and bars.",
    "growth": "Plants. Hurt foes with thorns, tie them up with vines, and heal a little at a time.",
    "beast": "Animals. Attack with claws and teeth, turn into an animal, and calm or call animals.",
    "light": "Light. Blind foes, see what is hidden, and get people to tell the truth.",
    "shadow": "Darkness. Hide, scare foes, and attack them before they see you.",
    "life": "Healing. Heal wounds, cure sickness, and sense living things.",
    "death": "The dead. Weaken foes, heal yourself when you hurt them, and ask the dead questions.",
    "mind": "Thoughts. Read minds, scare or confuse foes, and see what they will do next.",
    "song": "Music. Make yourself stronger and foes weaker, and calm or command people with your voice.",
    "binding": "Ties. Tie foes to each other or to you, seal doors, and make people keep their word.",
    "space": "Distance. Move from place to place in an instant, open portals, and store things out of sight.",
    "blood": "Blood. Make foes bleed, heal yourself from it, and pay for skills with your own HP.",
    "spirit": "Spirits. Call them, ask them questions, drive them out, and use their strength.",
}
STATS_NOTE = "Not rolled: these come from the order you chose, your people and your origin."


def _learns(data: GameData, value: int) -> str:
    """Which rarities a value opens and what opens the next, from `rarity_gate`."""
    gates = sorted(data.affinity_rules.rarity_gate.items(), key=lambda kv: kv[1])
    open_now = [rarity.capitalize() for rarity, gate in gates if value >= gate]
    text = f"Can learn {' and '.join(open_now)} skills" if open_now else "Can't learn skills yet"
    later = next(((r, gate) for r, gate in gates if value < gate), None)
    return f"{text}. {later[0].capitalize()} ones open at {later[1]}." if later else f"{text}."


def _affinity_row(state: GameState, data: GameData, name: str, rank: int) -> dict[str, Any]:
    skills = known_skills(state, data)
    kit = [skills[s] for s in data.affinity_kits.get(name, ()) if s in state.usable_skills and s in skills]
    row: dict[str, Any] = {
        "name": data.affinities.label(name),
        "about": AFFINITY_WORDS.get(name, ""),
        "came": [{"name": s.name, **list_text(state, data, s)} for s in kit] if affinity.on(state) else [],
    }
    value = affinity.awake(state).get(name) if affinity.on(state) else None
    if value is None:
        return {**row, "short": row["name"], "strength": f"Rank {rank}", "learns": ""}
    rules = data.affinity_rules
    word = (
        "strong"
        if affinity.is_strong(rules, value)
        else "steady"
        if value >= rules.rite.innate[0]
        else "faint"
    )
    return {
        **row,
        "short": f"{row['name']} {value}",
        "strength": f"{value} of 100, {word}",
        "learns": _learns(data, value),
    }


def _grows(state: GameState, data: GameData) -> str:
    if not affinity.on(state):
        return ""
    gains = " and ".join(f"{stat.capitalize()} +{n}" for stat, n in affinity.stat_gains(state, data).items())
    return f"Each new level gives {gains}, from your two strongest affinities." if gains else ""


def card(state: GameState, data: GameData, begun: bool) -> dict[str, Any] | None:
    """The card, or None once the story has begun: it belongs to the picks made before the opening."""
    if begun or not state.created:
        return None
    values = affinity.awake(state) if affinity.on(state) else state.affinities
    order = sorted(state.affinities, key=lambda a: (-values.get(a, 0), a))
    return {
        "mix": mixes.of(state, data),
        "affinities_note": (
            "The dice set how strong each one is, and woke any you did not choose yourself."
            if affinity.on(state)
            else "From your people. Your class may add to them."
        ),
        "affinities": [_affinity_row(state, data, a, state.affinities[a]) for a in order],
        "grows": _grows(state, data),
        "talents": [  # The Talents on offer, so a roll can be judged whole before any pick (D-244).
            {"name": t.name, "rarity": t.rarity.capitalize(), "lead": talent_card(state, data, t)["lead"]}
            for o in state.talent_offers
            if (t := data.talent_of(o)) is not None
        ],
        "stats_note": STATS_NOTE,
        "stats": [
            {"name": s.capitalize(), "value": state.stats[s], "about": stat_card(state, data, s)}
            for s in STATS
        ],
    }
