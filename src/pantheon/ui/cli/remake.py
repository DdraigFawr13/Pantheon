"""Rerolls of a new character whose story has not begun (D-244, D-246).

The page gets a batch of rolls at once, so the player looks through them with no wait. The affinities of each
one are what `create_character` makes from the same choices and a seed of its own, and the Talents on offer
have hands of their own; only what the player takes is saved.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Any

from pantheon.engine import rerolls
from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.rng import RngStreams, reroll_seeds
from pantheon.engine.state import GameState, replay
from pantheon.engine.talents import rarity_word
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.unique import parts
from pantheon.ui.cli import rolls
from pantheon.ui.cli.talent_cards import talent_card
from pantheon.world.schemas import GameData

BATCH = 20  # Assumed: about 25 KB on the page's data.


def record(choices: CharacterChoices) -> dict[str, Any]:
    """What creation saves beside the settings, so a reroll can ask for the same again. Nothing for a quick
    start, whose story begins at once."""
    return {} if choices.quick else {"asked": choices.model_dump(exclude_defaults=True)}


def asked(events: list[dict[str, Any]]) -> CharacterChoices | None:
    """What the player chose for this character. None when creation saved no record of it."""
    kept = (e["payload"]["asked"] for e in events if e["type"] == "settings_set" and "asked" in e["payload"])
    found = next(kept, None)
    return CharacterChoices(**found) if found is not None else None


def talent_hands(
    events: list[dict[str, Any]], data: GameData, seed: int, had: Collection[str] = ()
) -> list[list[str]]:
    """The Talents on offer, then each reroll of them (D-246). They are drawn for the character as creation
    left it, so what the page shows stays the same while other picks are made. Only the one offer once a
    Talent is chosen, and none for a character from before the settings were saved at creation."""
    made = next((i for i, e in enumerate(events, 1) if e["type"] == "settings_set"), None)
    offers = [e["payload"]["options"] for e in events if e["type"] == "talent_offered"]
    if made is None or not offers:
        return []
    chosen = any(e["type"] == "talent_chosen" for e in events)
    sheet = replay([(e["type"], e["payload"]) for e in events[:made]])
    return [offers[-1], *([] if chosen else rerolls.talent_hands(sheet, data, seed, BATCH, had))]


def talents_shown(state: GameState, data: GameData, hands: list[list[str]]) -> dict[str, Any]:
    """Those hands for the page: ids, and each Talent's card once."""
    listed = {t: data.talent_of(t) for hand in hands for t in hand}
    cards = {
        i: {"id": i, "name": t.name, "detail": rarity_word(t), "about": talent_card(state, data, t)}
        for i, t in listed.items()
        if t is not None
    }
    return {"hands": hands, "cards": cards}


def talent_rolls(
    made: Sequence[tuple[int, GameState]], data: GameData, had: Collection[str] = ()
) -> dict[str, Any]:
    """For each reroll of the affinities, the Talents made of them and the rerolls of those, as the character
    will have them once the roll is taken (D-261). A row names its cards; a Legendary's card says the gift it
    brings, so it has one for each gift."""
    cards: dict[str, dict[str, Any]] = {}
    rows = []
    for seed, state in made:
        named = {}
        hands = rerolls.hands_of(state, data, seed, BATCH, had)
        for talent_id in dict.fromkeys(t for hand in hands for t in hand):
            row = data.talent_of(talent_id)
            assert row is not None
            gift = parts.legend_gift(state, data, row)
            named[talent_id] = key = f"{talent_id}:{gift}" if gift else talent_id
            if key not in cards:
                cards[key] = {
                    "id": talent_id,
                    "name": row.name,
                    "detail": rarity_word(row),
                    "about": talent_card(state, data, row),
                }
        rows.append([[named[t] for t in hand] for hand in hands])
    return {"rows": rows, "cards": cards}


def ahead(choices: CharacterChoices, rules: Rules, seed: int) -> list[tuple[int, GameState]]:
    """Each reroll of the affinities, as creation would leave it, with the seed that makes it."""
    found = []
    for other in reroll_seeds(seed, BATCH):
        sim = Simulation(GameState(), RngStreams.from_seed(other), rules, 0)
        create_character(sim, choices)
        found.append((other, sim.state))
    return found


def rows(
    made: Sequence[tuple[int, GameState]], data: GameData, talents: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Each reroll of the affinities as the card shows it. The stats are left out: no dice touch them.
    `talents` is what `talents_shown` gave. A reroll keeps them, so it says only what differs: `hands` where a
    Talent had to give way, by the hand's number, and `cards` that are new or read otherwise."""
    found = []
    had = talents or {"hands": [], "cards": {}}
    for number, (_, state) in enumerate(made, 1):
        card = rolls.card(state, data, begun=False) or {}
        kept = rerolls.keep_talents(state, data, had["hands"])
        new = talents_shown(state, data, kept)["cards"]
        found.append(
            {
                "n": number,
                **{k: card[k] for k in ("mix", "affinities", "grows")},
                "hands": {
                    str(i): now
                    for i, (was, now) in enumerate(zip(had["hands"], kept, strict=True))
                    if was != now
                },
                "cards": {i: c for i, c in new.items() if c != had["cards"].get(i)},
            }
        )
    return found
