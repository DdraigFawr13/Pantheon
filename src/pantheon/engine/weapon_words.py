"""Which weapon a choice's own words use, and whether the character has it (D-316).

Morgan, 2027-01-02: no choice uses a weapon the character doesn't have unless it says that it casts the spell
that makes it. The engine reads the label, because wording in the prompt alone was not kept (D-311).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pantheon.engine import evolutions, gear, weapon_magic
from pantheon.engine.timeline import Rejected

if TYPE_CHECKING:
    from pantheon.engine.state import GameState
    from pantheon.world.schemas import GameData, Skill

# What a label may call each kind. Words that fit many kinds (blade, weapon, edge) are left out on purpose.
KINDS = {
    "spear": ("spear", "pike", "lance", "javelin"),
    "axe": ("axe", "hatchet"),
    "hammer": ("hammer", "warhammer", "mallet", "maul"),
    "sword": ("sword", "longsword", "shortsword", "sabre", "rapier", "cutlass"),
    "dagger": ("dagger", "knife", "dirk", "stiletto"),
    "bow": ("bow", "crossbow"),
    "mace": ("mace", "club", "flail"),
    "staff": ("staff", "quarterstaff"),
}
# A shield counts only where a label makes one (D-319): any other may be armour, a spell's or the story's.
SHIELDS = ("shield", "buckler")
_KIND_OF = {word: kind for kind, words in KINDS.items() for word in words}
_ANY = "|".join(sorted(_KIND_OF, key=len, reverse=True))
_KIND_OF |= dict.fromkeys(SHIELDS, weapon_magic.SHIELD)
_MADE = "|".join([_ANY, *SHIELDS])
# Somebody else's (his axe, the guard's axe) never fits: only these may stand before the weapon.
_ONE = (
    r"(?:(?:the|a|an|your|another|second|new|same|own|conjured|made|glowing|heavy|long|short|old|big|"
    r"small|thin|slim|round) )+"
)
_END = r"(?!['\u2019]s|[- ](?:hand|arm|man|men|wound|point)\b)\b"
_USE = (
    r"with|using|swing|thrust|stab|throw|hurl|fling|toss|drive|bring|jerk|draw|raise|ready|heft|sink|bury|plant|"
    r"aim|drop|lower|light|sharpen|whet|wield|spin|whirl|point|slam|lash"
)
_USES = re.compile(rf"\b(?:(?:{_USE}) {_ONE}|(?:your|conjured) )({_ANY}){_END}", re.I)
# The words by which a label says that the weapon is made now, by the spell.
_MAKES = re.compile(
    rf"\b(?:re)?(?:conjure|conjuring|summon|make|making|form|shape|create|call up|into) {_ONE}({_MADE})\b",
    re.I,
)
# A copy of what somebody uses, for a character whose spell can make one (Copy Weapon, D-327).
_COPIES = re.compile(rf"\b(?:re)?(?:conjure|conjuring|summon) {_ONE}copy\b", re.I)
_COPY = re.compile(r"\b(?:copy|copied)\b", re.I)
_NEW = re.compile(rf"\b(?:a|an|another|new) conjured ({_ANY})\b", re.I)


def _kinds(text: str) -> set[str]:
    return {_KIND_OF[w] for w in re.findall(r"[a-z]+", text.casefold()) if w in _KIND_OF}


def shapes_in(text: str, shapes: tuple[str, ...]) -> list[str]:
    """Which of a skill's shapes the text names, by any word for them: a rapier is the thin sword."""
    if weapon_magic.COPY in shapes and _COPY.search(
        text
    ):  # A copy of the guard's spear is no spear of yours.
        return [weapon_magic.COPY]
    named = _kinds(text)
    return [s for s in shapes if s in named]


def held(state: GameState, data: GameData) -> set[str]:
    """What the weapon in hand may be called."""
    if state.conjured == weapon_magic.COPY:  # It may be a copy of anything.
        return {*KINDS, weapon_magic.COPY}
    if state.conjured:
        return _kinds(f"{state.conjured} {state.other_hand or ''}")
    return _item(state, data, state.equipped.get("weapon", ""))


def _item(state: GameState, data: GameData, item_id: str) -> set[str]:
    item = data.item_of(item_id)
    return _kinds(f"{item_id.replace('_', ' ')} {item.name} {gear.called(state, item)}") if item else set()


def carried(state: GameState, data: GameData) -> set[str]:
    """And all that is carried, for a choice that is no blow: a smith's hammer, a knife for the rope."""
    things = [_kinds(g.name) for g in state.given] + [_item(state, data, i) for i in state.inventory]
    return set().union(*things)


def maker(state: GameState, data: GameData, kind: str) -> Skill | None:
    """The skill by which this character could make one."""
    for skill in data.skills:
        if skill.id not in state.skills or skill.weapon is None:
            continue
        copies = kind == weapon_magic.COPY and any(
            e.id == evolutions.COPY for e in evolutions.of_skill(state, data, skill.id)
        )
        if copies or kind in skill.weapon.makes:
            return skill
    return None


def check(
    state: GameState, data: GameData, label: str, skill: Skill | None, *, blow: bool, rolls: bool
) -> Skill | None:
    """Refuse a label that uses a weapon the character doesn't have, or that hides the spell that makes it.

    `skill` is the choice's own. `blow`: it strikes, or starts a fight, so only the weapon in hand will do.
    `rolls`: its roll is known already, so a weapon it makes has to come from its skill. Gives back the skill
    that a choice with no roll says it casts, whose price the engine then puts on the choice."""
    makes = {_KIND_OF[w.casefold()]: w for w in _MAKES.findall(label)}
    if _COPIES.search(label) and evolutions.has(state, evolutions.COPY):
        makes = {weapon_magic.COPY: "copy"}
    if skill is not None and weapon_magic.makes(skill):
        if not makes:
            raise Rejected(
                f'"{label}" casts {skill.name}, and its words don\'t say so: start it with the '
                "making, such as Conjure a spear and thrust"
            )
        return None
    have = held(state, data) | (set() if blow else carried(state, data))
    words = re.sub(re.escape(skill.name), " ", label, flags=re.I) if skill is not None else label
    if (new := _NEW.search(words)) and not makes and _KIND_OF[new[1].casefold()] in have:
        raise Rejected(
            f'"{label}" could mean the {new[1]} in hand or a new one: write your {new[1]}, '
            f"or Conjure another {new[1]}"
        )
    if makes and not rolls and (by := maker(state, data, next(iter(makes)))) is not None:
        return by
    for kind in [*makes, *(_KIND_OF[w.casefold()] for w in _USES.findall(words))]:
        if kind in have and kind not in makes:
            continue
        way = ""
        if (by := maker(state, data, kind)) is not None:
            way = f" To make one, say so first, such as Conjure a{'n' * (kind == 'axe')} {kind} and strike"
            way += f", with skill {by.id} and choice {kind}." if rolls else "."
        raise Rejected(
            f'"{label}" uses a weapon the character doesn\'t have. {in_hand_line(state, data)}{way}'
        )
    return None


def in_hand_line(state: GameState, data: GameData, lead: str = "In hand now") -> str:
    """One plain sentence, the same wherever it is told: to the narrator, in a refusal and by the moves."""
    item = data.item_of(state.equipped.get("weapon", ""))
    magic = weapon_magic.describe(state, data)
    if state.conjured:
        return f"{lead}: {magic}."
    name = gear.called(state, item) if item is not None else "nothing"
    more = magic.removeprefix("Equipped weapon") if state.edge_attacks or state.other_hand else ""
    return f"{lead}: {name}{more}."
