"""The card of Turn the Tide, written by hand (MF20.S5, D-266): a blind player read the one made from its data
twice and could not say when to use it. Every number is still read from the skill's effect."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from pantheon.engine import own_paths
from pantheon.ui.cli.cards import Card, adds
from pantheon.ui.cli.skill_cards import Use, block_card

GOOD = "[[good_hit|good hit]]"


def _turn_the_tide(use: Use) -> Card:
    stance = next(a for a in use.acts if a.kind == "stance")
    low, high = stance.params["sides"]
    gives: dict[str, Any] = low["gives"]
    count = use.data.counts[low["gain"]]
    water = f"[[count_{low['gain']}|{count.one}]]"
    does = [
        f"You save up water first, then use it to hit harder. Use the skill once for {low['name']}, and "
        f"again for {high['name']}. Each use after that switches between them.",
        f"{low['name']} saves water: at the end of each turn you get 1 {water}, up to {count.max}. Each "
        f"attack does about {use.blow_hp(gives['defence'])} HP less damage to you, but your attacks get "
        f"{adds(gives['attack'])} to hit.",
        f"{high['name']} uses it: each {GOOD} uses up 1 {water}, and the foe loses {use.more(1)}, if it is "
        f"still in the fight. Your attacks get {adds(high['gives']['attack'])} to hit. When you have none "
        f"left, you change back to {low['name']}.",
        "It lasts until you use another skill that changes how you fight, or the fight ends.",
    ]
    path = own_paths.path_of(use.data, use.skill)
    if path is not None and path in own_paths.carried(use.state, use.data):
        does.append(
            f"You carry the path [[path_{path.id}|{path.name}]], so this is the water of that path. What you "
            "get comes back from the foes, and what you use up goes to them."
        )
    does.append("You change on any roll, even a Failure.")
    made = block_card(use, "Block, and save up water to hit harder with later.")
    return {**made, "does": does}


WRITTEN: Mapping[str, Callable[[Use], Card]] = {"turn_the_tide": _turn_the_tide}
