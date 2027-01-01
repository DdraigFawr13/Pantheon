"""The card that explains one rule of the game to the player (D-211, docs/specs/ability-text.md).

A card is plain data, drawn by the Table page: a lead, bullets, what the roll decides, and rows of facts. A
word the player may not know is written `[[id|words shown]]`; the page draws it as a button that opens its
meaning from `glossary.py`. Text is marked by whoever writes it, never searched for words afterwards.
Nothing here decides a rule (GAME-02): the writers read every number from the engine's data and state.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from pantheon.engine import foe_hp
from pantheon.engine.checks import adds as adds  # The cards say a bonus with it (D-259).
from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData

type Card = dict[str, Any]

LINK = re.compile(r"\[\[([a-z0-9_]+)\|([^\[\]|]+)\]\]")
# Words the writing standard bans, and shorthand (docs/specs/ability-text.md). A skill's kind keeps its name
# (Strike, Ward, Guard), and a stat its modifier, "Vigor +3" (D-259). The tests hold every card to it, and
# scripts/skill_design.py every new design.
BANNED = re.compile(
    r"\b(blows?|strikes?|struck|guards?|guarded|wards?|exchanges?|held|clean|lands?|triumphs?|checks?|"
    r"tide|foe's guard|felled|Downed|overspend\w*|backlash)\b|\bmax HP\b|"
    # A bonus to a roll is "+2" (D-259). Hundredths, shorthand for something else and chances are not.
    r"(?<!Vigor )(?<!Agility )(?<!Intellect )(?<!Resolve )(?<!Presence )"
    r"\+(?:\d\d\b(?! to hit)|\d+ (?:defence|damage|HP|mana))|"
    r"\b(?:more|fewer) chances?\b"
)
_HOLDERS = (dict, list, tuple)  # What screen data may keep more data in; it is what becomes JSON.
OUTCOME_NAMES = {  # Best to worst.
    "triumph": "Triumph",
    "success": "Success",
    "success_at_cost": "Success at a cost",
    "failure": "Failure",
}
MOVE_COST = "In a fight. It uses your move for the [[turn|turn]]."


def plain(text: str) -> str:
    """The text without its marks: the words as they are read."""
    return LINK.sub(r"\2", text)


def adds_with(each: int, most: int, name: str) -> str:
    """What 1, 2 and more of something add to an attack: "+2 to hit with 1 poison, +3 with 2 and +5 with 3".
    Said one by one, because each total is rounded, not each part (D-259)."""
    counts: dict[str, list[str]] = {}
    for n in range(1, most + 1):
        counts.setdefault(adds(each * n), []).append(str(n))
    first, *more = [(bonus, listed(held, "or")) for bonus, held in counts.items()]
    return listed([f"{first[0]} to hit with {first[1]} {name}", *(f"{b} with {n}" for b, n in more)])


def levels_add(data: GameData) -> str:
    """What a profession's levels add. One level is no whole step on the d20, so it says what five do."""
    return f"Every 5 levels give you {adds(5 * data.rewards.profession.check_bonus_per_level)}"


def hp(state: GameState, percent: int) -> int:
    """HP for a percent of the character's full HP, rounded up as the engine rounds it: what they heal, pay or
    are shielded by. For a foe's blow, or what cuts one, it is `blow_hp`."""
    return math.ceil(state.max_hp * percent / 100)


def blow_hp(state: GameState, data: GameData, points: int) -> int:
    """HP for the points of a foe's blow, or of what cuts one (D-222): the same at every level of a tier."""
    return data.combat.blow_cost(state.tier, points)


# What a foe loses (MF9.S4) ----------------------------------------------------------------------------------


class Sized:
    """Whoever has a character's state and the data can say what a foe loses in HP. The rules count hits, and
    `foe_hp` sizes them: by the stat rolled for what the move does, and by the best stat for what happens
    `later`, which no roll sizes. Outside a fight nothing is rolled yet, so a card shows the best stat."""

    state: GameState
    data: GameData
    stat: str | None = None

    @property
    def edged(self) -> bool:
        """Whether it is a weapon attack, to whose hits an edge on the weapon adds (D-306)."""
        return False

    def damage(self, hits: int, later: bool = False) -> int:
        return hits * foe_hp.hit(
            self.state, self.data, None if later else self.stat, self.edged and not later
        )

    def takes(self, hits: int, later: bool = False) -> str:
        return f"{self.damage(hits, later)} [[hits|HP]]"

    def more(self, hits: int, later: bool = False) -> str:
        return f"{self.damage(hits, later)} more [[hits|HP]]"

    def foes(self, hits: int) -> str:
        """These hits in the size of a foe of the character's Tier: its own attack, or what it may have left.
        `ATTACKER` or `LIMIT` says the rest."""
        return f"{hits * self.data.combat.hit_hp_at(max(1, self.state.tier))} [[hits|HP]]"


@dataclass(frozen=True)
class Fighter(Sized):
    """A character with nothing else in hand, for a card that needs only `Sized`."""

    state: GameState
    data: GameData
    stat: str | None = None


ATTACKER = (
    "That is for an attacker of your [[tier|Tier]]: one of a higher Tier does more, and one of a lower Tier "
    "does less."
)
LIMIT = (
    "That is for a foe of your [[tier|Tier]]: the number is higher for a higher Tier, and lower for a lower "
    "one."
)


def count(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def listed(items: Sequence[str], word: str = "and") -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {word} {items[-1]}"


def found_on(source: str) -> str:
    """Where loot came from, in the player's words. A turn saved before MF8.S6 holds a rift's id, or calls
    everyone who fell "remains", also one who lives."""
    if source.startswith("rift_floor:"):
        return f"floor {source.rsplit(':', 1)[1]} of the rift"
    if source.startswith("cache:"):  # What the narrator said was searched (D-240).
        return source.removeprefix("cache:").replace("-", " ").replace("_", " ").strip()
    if source.startswith("bounty:"):
        return f'the bounty "{source.removeprefix("bounty:")}"'
    return "the rift's core" if source.startswith("rift_core:") else source.removesuffix("'s remains")


def a(words: str) -> str:
    """The words with "a" or "an" in front."""
    return f"{'an' if plain(words)[0].lower() in 'aeiou' else 'a'} {words}"


def card(
    lead: str,
    does: Sequence[str] = (),
    rolls: tuple[str, Mapping[str, str]] | None = None,
    facts: Sequence[tuple[str, str]] = (),
) -> Card:
    """Build a card. `rolls` is a line and what each of the four results does. The lead is also shown alone,
    so it has no marks. A word is marked once on a card, the first time it is read."""
    made: Card = {"lead": plain(lead), "does": list(does)}
    if rolls is not None:
        made["rolls"] = {"say": rolls[0], "rows": _merged(rolls[1])}
    if facts:
        made["facts"] = facts
    return once(made)


def once(made: Card) -> Card:
    """The card with each word marked only where it is first read, as after lines were added to it."""
    seen: set[str] = set()

    def first(text: str) -> str:
        def mark(found: re.Match[str]) -> str:
            if found[1] in seen:
                return found[2]
            seen.add(found[1])
            return found[0]

        return LINK.sub(mark, text).replace(" %", "\u00a0%")

    new: Card = {"lead": first(made["lead"]), "does": [first(line) for line in made["does"]]}
    if "rolls" in made:
        rows = [[k, first(v)] for k, v in made["rolls"]["rows"]]
        new["rolls"] = {"say": first(made["rolls"]["say"]), "rows": rows}
    if "facts" in made:
        new["facts"] = [[name, first(text)] for name, text in made["facts"]]
    return new


def also(made: Card, words: str) -> Card:
    """The card with one more use outside a fight."""
    facts = dict(made.get("facts", []))
    facts["Also"] = " ".join(w for w in (facts.get("Also", ""), words) if w)
    return {**made, "facts": [[name, text] for name, text in facts.items()]}


def _merged(results: Mapping[str, str]) -> list[tuple[str, str]]:
    """The four results from best to worst; neighbours that do the same share a row."""
    if set(results) != set(OUTCOME_NAMES):
        raise ValueError(f"a card that rolls says all of {', '.join(OUTCOME_NAMES)}")
    rows: list[tuple[list[str], str]] = []
    for outcome in OUTCOME_NAMES:
        if rows and rows[-1][1] == results[outcome]:
            rows[-1][0].append(OUTCOME_NAMES[outcome])
        else:
            rows.append(([OUTCOME_NAMES[outcome]], results[outcome]))
    return [(listed(names, "or"), text) for names, text in rows]


def marked(made: Any) -> list[str]:
    """The ids of the words marked in a card, or in any part of one, in the order they are met."""
    if isinstance(made, str):
        return [m[1] for m in LINK.finditer(made)]
    met: dict[str, None] = {}
    _mark_words(made, met)
    return list(met)


def _mark_words(made: Any, met: dict[str, None]) -> None:
    """Adds the ids of the words marked in some part of a card to `met`, each where it is first met."""
    for part in made.values() if isinstance(made, Mapping) else made:
        if not isinstance(part, str):
            _mark_words(part, met)
        elif "[" in part:  # Every mark has one, and most lines have none.
            met.update(dict.fromkeys(m[1] for m in LINK.finditer(part)))


def shown_in(screen: Any) -> list[Card]:
    """Every card in some screen data: what is kept under `about`, at any depth."""
    found: list[Card] = []
    _gather(screen, found)
    return found


def _gather(screen: Any, found: list[Card]) -> None:
    if isinstance(screen, dict):
        if isinstance(about := screen.get("about"), dict):
            found.append(about)
        for key, value in screen.items():
            if key != "about" and isinstance(value, _HOLDERS):
                _gather(value, found)
    elif isinstance(screen, list | tuple):
        for value in screen:
            if isinstance(value, _HOLDERS):
                _gather(value, found)


def as_text(made: Card) -> str:
    """The card as plain lines, for a terminal or a reader who has only the words."""
    lines = [made["lead"], *(f"- {line}" for line in made["does"])]
    if "rolls" in made:
        lines += [made["rolls"]["say"], *(f"    {k}: {v}" for k, v in made["rolls"]["rows"])]
    lines += [f"{k}: {v}" for k, v in made.get("facts", [])]
    past = made.get("past", {})  # A weapon's history, or the clever moves of a skill (D-265).
    for label, said in [
        *past.get("rows", []),
        *([(past["title"], past["notes"])] if "notes" in past else []),
    ]:
        lines += [f"{label}:", *(f"- {x if isinstance(x, str) else ', '.join(x)}" for x in said)]
    return plain("\n".join(line for line in lines if line))
