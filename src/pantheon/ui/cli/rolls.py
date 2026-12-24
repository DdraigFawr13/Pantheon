"""What a new character came out as, for the Table page to show before the first picks (D-213).

Plain data read from the state: the dice and the choices are already settled, and nothing here decides
anything (GAME-02). The words say what each number means; every number and limit is the engine's own.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, mixes
from pantheon.engine.state import STATS, GameState
from pantheon.engine.traits import known_skills
from pantheon.ui.cli.words import STAT_WORDS, sheet_words
from pantheon.world.schemas import GameData

# What each named affinity is for, in a few plain words. Assumed wording, from what its skills do.
AFFINITY_WORDS = {
    "flame": "Fire: burn foes, and build up heat to let go at once.",
    "frost": "Ice: chill and freeze foes, and make shields and bridges.",
    "tide": "Water: guard, heal, and pull foes off their feet.",
    "storm": "Lightning: shock foes, and build up a charge to let go at once.",
    "wind": "Air: move fast, leap far, and knock foes down.",
    "stone": "Rock: stand firm, hold foes in place, and hit through armour.",
    "iron": "Metal: sharpen weapons, break armour, and work locks and bars.",
    "growth": "Plants: thorns, tangling vines and slow healing.",
    "beast": "Animals: fight with claw and bite, take a beast's shape, and calm or call creatures.",
    "light": "Light: blind foes, show what is hidden, and bring out the truth.",
    "shadow": "Darkness: hide, frighten, and strike unseen.",
    "life": "Healing: mend wounds, end sickness, and sense the living.",
    "death": "The dead: weaken foes, heal from hurting them, and question corpses.",
    "mind": "Thoughts: read minds, frighten and confuse, and see a move ahead.",
    "song": "Music: strengthen yourself, shake foes, and calm or command with your voice.",
    "binding": "Ties: link foes to each other or to you, seal doors, and hold people to their word.",
    "space": "Distance: jump from place to place, open doors between places, and store things out of sight.",
    "blood": "Blood: make foes bleed, heal from it, and pay with your own.",
    "spirit": "Spirits: call them, ask them, drive them out, and borrow their strength.",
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
        "came": [{"name": s.name, "does": sheet_words(state, data, s)} for s in kit]
        if affinity.on(state)
        else [],
    }
    value = affinity.awake(state).get(name) if affinity.on(state) else None
    if value is None:
        return {**row, "short": row["name"], "strength": f"Rank {rank}", "learns": ""}
    word = "strong" if value >= data.affinity_rules.rite.innate[0] else "faint"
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
        "stats_note": STATS_NOTE,
        "stats": [{"name": s.capitalize(), "value": state.stats[s], "does": STAT_WORDS[s]} for s in STATS],
    }
