"""Branches: a sub-affinity of the main affinity, picked once at Tier 2 (docs/specs/magic.md S7, J9, A9).

`branches.yaml` holds the content. The engine offers the main affinity's branches when `level_up` reaches
level 11 (which only a passed Ascension Trial does), the player picks one, and its modifier then reads into a
form's size (`size_up`) or adds a condition to clean hits (`adds_condition`). The narrator names nothing here.
"""

from __future__ import annotations

from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import RARITIES, Branch, GameData, Skill

BRANCH_LEVEL = 11  # The first level of Tier 2.


def _uses(state: GameState, affinity: str, form: str | None = None) -> int:
    """Clean uses of one affinity, of one form or summed over all its forms (magic S6's `skill_uses`)."""
    total = 0
    for key, count in state.skill_uses.items():
        used_affinity, used_form = key.split(":")
        if used_affinity == affinity and form in (None, used_form):
            total += count
    return total


def affinity_order(state: GameState) -> list[str]:
    """Named affinities in A9's order: highest rank, then most clean uses, then id."""
    named = [a for a, rank in state.affinities.items() if rank > 0]
    return sorted(named, key=lambda a: (-state.affinities[a], -_uses(state, a), a))


def offer_branches(sim: Simulation) -> None:
    """At level 11, offer the main affinity's branches, or the next affinity's that has any (third-pass
    rules), ordered by clean uses of each branch's favoured form, ties by id. No branches: no offer."""
    state, data = sim.state, sim.rules.data
    if state.level != BRANCH_LEVEL or state.branch is not None or state.branch_offers:
        return
    for affinity in affinity_order(state):
        found = [b for b in data.branches if b.affinity == affinity]
        if found:
            found.sort(key=lambda b: (-_uses(state, affinity, b.favours), b.id))
            sim.emit("branch_offered", {"affinity": affinity, "options": [b.id for b in found]})
            return


def choose_branch(sim: Simulation, choice: str) -> None:
    """A player command: take one of the offered branches. A branch is for life; there is no decline."""
    offers = sim.state.branch_offers
    if not offers:
        raise Rejected("no branch is on offer")
    choice = choice.strip().lower().replace("-", "_")
    if choice not in offers:
        raise Rejected(f"choose {' or '.join(offers)}")
    branch = branch_of(sim.rules.data, choice)
    assert branch is not None
    sim.emit("branch_chosen", {"branch": branch.id, "affinity": branch.affinity})


def branch_of(data: GameData, branch_id: str | None) -> Branch | None:
    return next((b for b in data.branches if b.id == branch_id), None)


def branch_rule(branch: Branch, data: GameData) -> str:
    """The branch's rule in words, for offers and the Ledger."""
    form, element = branch.favours.capitalize(), data.affinities.label(branch.affinity)
    if branch.modifier == "size_up":
        return f"{element} {form} skills work as if their rarity were one step higher"
    return f"clean {element} {form} hits leave the foe {branch.condition}"


def _favoured(state: GameState, data: GameData, skill: Skill, modifier: str) -> Branch | None:
    branch = branch_of(data, state.branch)
    if branch is None or branch.modifier != modifier:
        return None
    return branch if branch.affinity in skill.affinities and skill.form == branch.favours else None


def sized_rarity(state: GameState, data: GameData, skill: Skill, rarity: str) -> str:
    """A `size_up` branch reads its favoured form's skills one rarity row up; Divine stays Divine."""
    if _favoured(state, data, skill, "size_up") is None:
        return rarity
    return RARITIES[min(RARITIES.index(rarity) + 1, len(RARITIES) - 1)]


def added_condition(state: GameState, data: GameData, skill: Skill) -> str | None:
    """The condition an `adds_condition` branch puts on a clean hit of its favoured form, if canon has that
    condition yet (S3 adds `shaken` and `blinded`; until then Quake and Squall add nothing, D-077)."""
    branch = _favoured(state, data, skill, "adds_condition")
    if branch is None or branch.condition is None or data.condition_of(branch.condition) is None:
        return None
    return branch.condition
