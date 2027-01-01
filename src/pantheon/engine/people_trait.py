"""The trait of a character's people, as a rule (MF21.S6b, D-309). Each is data in `world/data/peoples.yaml`.

Humans pick one more starting skill (`progression.offer_extra_pick`). The others add to a roll outside
fights: Rift-sense to each one inside a rift, the rest to the kind of thing they name, which the check itself
says with `people_trait`. None counts in a fight, where most would be a second weapon (measured in
`docs/playtests/people-traits-2027-01-01.md`), nor in a Trial, which has helps of its own. What a trait lets
somebody simply do, such as see in the dark, has no number: the narrator is told of it.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import adds
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected
from pantheon.world.schemas import GameData, PeopleTrait

NOT_IN_FIGHTS = "It never counts in a fight or a Trial."


def of(state: GameState, data: GameData) -> PeopleTrait | None:
    return next((p.trait for p in data.peoples if p.id == state.people), None)


def bonus(
    state: GameState, data: GameData, category: str | None, named: bool, trial: bool
) -> list[tuple[str, int]]:
    """What the trait adds to this check. `named`: the check says it is about what the trait is for."""
    trait = of(state, data)
    off = state.fight is not None or trial
    if trait is not None and trait.where == "rift":  # The engine knows where they are, so nobody has to say.
        if named and state.rift is None:
            raise Rejected(f"{trait.name} counts only inside a rift: drop people_trait")
        return [(trait.name, trait.bonus)] if state.rift is not None and not off else []
    if not named:
        return []
    if trait is None or not trait.bonus:
        raise Rejected("no trait of the character's people adds to a roll: drop people_trait")
    if off:
        raise Rejected(f"{trait.name} counts only outside fights and Trials: drop people_trait")
    if trait.kinds and category not in trait.kinds:
        raise Rejected(f"{trait.name} helps with category {' or '.join(trait.kinds)}, {trait.about}")
    return [(trait.name, trait.bonus)]


def preview(trait: PeopleTrait) -> str:
    """One line for the page: the new-character form, the Character tab and the Codex."""
    limit = f" {NOT_IN_FIGHTS}" if trait.bonus else ""
    return f"{trait.name}: {trait.text.format(adds=adds(trait.bonus))}{limit}"


def card(state: GameState, data: GameData) -> dict[str, str] | None:
    trait = of(state, data)
    if trait is None:
        return None
    text = trait.text.format(adds=adds(trait.bonus))
    return {"name": trait.name, "text": text, "note": NOT_IN_FIGHTS if trait.bonus else ""}


def told(state: GameState, data: GameData) -> dict[str, Any]:
    """What the narrator sees of it: what they can simply do, and when to say that a check is about it."""
    trait = of(state, data)
    if trait is None:
        return {}
    view = {"name": trait.name}
    if trait.can:
        view["can_simply_do_with_no_roll"] = trait.can
    if trait.where == "rift":
        view["counts"] = "by itself, on every roll inside a rift outside a fight"
    elif trait.bonus:
        kinds = f", with category {' or '.join(trait.kinds)}" if trait.kinds else ""
        view["set_people_trait_true_on_a_check"] = trait.about + kinds
    return {"trait_of_their_people": view}
