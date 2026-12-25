"""The card of a Tier 2 branch: which of the character's skills it changes, and how (D-232).

Nothing here works a rule out. Each skill's own card is written twice, as the character is and as they would
be with the branch, and what differs is shown.
"""

from __future__ import annotations

import re

from pantheon.engine.state import GameState
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import OUTCOME_NAMES, Card, card, listed, plain
from pantheon.ui.cli.skill_cards import condition_word, skill_card, unmerged
from pantheon.world.schemas import Branch, GameData

_NUMBER = re.compile(r"\d+")
_POINTS_BACK = re.compile(r"^Either way, | (?:It|One of them) can be the other foe above[^.]*\.")


def branch_card(state: GameState, data: GameData, branch: Branch) -> Card:
    with_it = state.model_copy(update={"branch": branch.id})
    kind = f"{data.affinities.label(branch.affinity)} {branch.favours.capitalize()}"
    if branch.modifier == "size_up":
        rule = "Each one works as if its [[rarity|rarity]] were one step higher."
    else:
        put = condition_word(data, str(branch.condition))
        rule = f"A Triumph or a Success with one also makes the foe {put}."
    changed: list[str] = []
    same: list[str] = []
    for skill_id in state.usable_skills:
        skill = skill_data(state, data, skill_id)
        if skill is None or skill.form != branch.favours or branch.affinity not in skill.affinities:
            continue
        was, now = skill_card(state, data, skill_id), skill_card(with_it, data, skill_id)
        said = _differs(was, now) if was and now else ["it changes too, as the line above says."]
        (changed if said else same).append(f"{skill.name}: {' '.join(said)}" if said else skill.name)
    left = [f"Nothing changes for {listed(same)} right now."] if same else []
    if not changed and not same:
        left = ["You have no skill of this kind yet."]
    return card(
        f"Your {kind} skills get stronger.", [rule, *changed, *left, "It also works on ones you learn later."]
    )


def _differs(was: Card, now: Card) -> list[str]:
    """What the second card says that the first does not: its lines, else its results, else its facts."""
    if said := _new_lines(was["does"], now["does"]):
        return said
    if "rolls" in was and "rolls" in now:
        before, after = unmerged(was["rolls"]["rows"]), unmerged(now["rolls"]["rows"])
        for outcome in ("success", *OUTCOME_NAMES):  # The usual result stands for the others.
            if said := _new_lines([before[outcome]], [after[outcome]]):
                return [f"On a {OUTCOME_NAMES[outcome]}: {said[0][0].lower()}{said[0][1:]}"]
    return _new_lines([v for _, v in was.get("facts", [])], [v for _, v in now.get("facts", [])])


def _new_lines(was: list[str], now: list[str]) -> list[str]:
    """The lines that are new, each with today's numbers where only the numbers changed."""
    before = [plain(line) for line in was]  # A word's mark moves to the line that has it first.
    today = {_NUMBER.sub("#", line): line for line in before}
    said = []
    for line in now:
        if plain(line) in before:
            continue
        text = _POINTS_BACK.sub("", line if line.endswith(".") else f"{line}.")  # Words about other lines.
        text = text[0].upper() + text[1:]
        if old := today.get(_NUMBER.sub("#", plain(line))):
            pairs = zip(_NUMBER.findall(old), _NUMBER.findall(plain(line)), strict=True)
            text += f" Today it is {listed([a for a, b in pairs if a != b])}."
        said.append(text)
    return said
