"""A foe's HP as the player reads it (MF9.S3, D-222): the lines when it loses some, its row on the fight page,
and the damage beside a choice's modifier. Every number is the engine's: `foe_hp`, or `combat.foretell` on
a copy.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, NamedTuple

from pantheon.engine import foe_hp, gear, own, settle, skill_growth, talent_ways
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent, final_death, foretell
from pantheon.engine.own.adapted_s8 import snowing
from pantheon.engine.own_paths import no_hit
from pantheon.engine.state import EventRecord, Fight, Foe, GameState, own_copy
from pantheon.engine.timeline import Rejected, Rules
from pantheon.engine.tools import FightMove, own_stat, skill_price
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import blow_hp
from pantheon.world.schemas import GameData

# What a check may call on that changes the hits of its attack, or whom it lands on.
ASKS = ("weave", "talent", "trait", "choice")
OUT, GAVE_UP, SPARED = "Out of the fight", "Gave up", "Beaten, alive"


# When it loses HP -------------------------------------------------------------------------------------------


def hit_line(p: dict[str, Any], why: str = "") -> str:
    """The Ledger line of a `foe_hit`. One from before foes had HP keeps its count of hits."""
    if "damage" not in p:
        return f"{p['name']} takes {p['hits']} hit{'s' if p['hits'] > 1 else ''}{why}"
    if p["left"] <= 0:
        return f"{p['name']} loses {p['damage']} HP{why} and is out of the fight"
    return f"{p['name']} loses {p['damage']} HP{why}, {p['left']} left"


def heal_line(p: dict[str, Any]) -> str:
    """The Ledger line of a `foe_healed`."""
    return f"{p['tag']}: {p['name']} gets {p['hp']} HP back, {p['left']} left"


def settle_line(p: dict[str, Any]) -> str:
    """The Ledger line of a `foe_settled` that did not finish it."""
    if "damage" not in p:
        return f"{p['name']} wavers ({p['left']} to go)"
    return f"{p['name']} wavers: {p['damage']} of the {p['damage'] + p['left']} needed to give in"


# Its row on the page ----------------------------------------------------------------------------------------


def last_losses(fight: Fight, events: Sequence[EventRecord]) -> dict[str, int]:
    """The HP each foe lost in the last turn, whose events these are."""
    lost: dict[str, int] = {}
    sizes = {f.id: f.hit_hp for f in fight.foes}
    for kind, p in events:
        if kind == "fight_started":
            lost = {}
        elif kind in ("foe_hit", "foe_settled") and p["foe"] in sizes:
            was = p.get("damage", p["hits"] * sizes[p["foe"]])  # A turn from before foes had HP.
            lost[p["foe"]] = lost.get(p["foe"], 0) + was
        elif kind == "foe_healed" and p["foe"] in lost:
            lost[p["foe"]] = max(0, lost[p["foe"]] - p["hp"])
    return lost


def last_talks(fight: Fight, events: Sequence[EventRecord]) -> dict[str, int]:
    """How much of `last_losses` was talk, which hurts nobody (MF11.S13)."""
    return last_losses(fight, [e for e in events if e[0] != "foe_hit"])


def fell_now(events: Sequence[EventRecord], foe: Foe) -> bool:
    """Whether this foe, now at 0 HP, went down in the last turn: its row stays on the page for one turn."""
    return any(
        (kind in ("foe_hit", "foe_settled") and p["foe"] == foe.id)
        or (kind == "foes_swept" and foe.id in p["foes"])
        for kind, p in events
    )


def hp_row(state: GameState, data: GameData, foe: Foe, lost: int, talked: int = 0) -> dict[str, Any]:
    """The foe's HP for its bar, and the HP its shown attack would take from the character. `lost` is what
    the bar went down by; `lost_says` tells it when some of that was talk, which nobody would call lost."""
    talked = min(talked, lost)
    row: dict[str, Any] = {"hp": foe.hp, "max_hp": foe.max_hp, "lost": lost}
    if talked:
        hurt = f"lost {lost - talked} HP, " if lost > talked else ""
        row["lost_says"] = f"{hurt}{talked} closer to giving in"
    if foe.hp <= 0:
        return {**row, "down": GAVE_UP if foe.settled and not foe.swept else SPARED if foe.spared else OUT}
    return {**row, "blow": blow_hp(state, data, blow_percent(state, data, foe))}


# Beside a choice's modifier ---------------------------------------------------------------------------------


class Promise(NamedTuple):
    """What a choice's roll would take from its foe: beside the modifier, and in full behind the `?`."""

    short: str = ""
    full: str = ""


def _parts(state: GameState, data: GameData, stat: str, armed: bool) -> str:
    """What one hit is the sum of, in the character's own numbers."""
    worn = data.item_of(state.equipped.get("weapon", ""))
    said = [f"{stat.capitalize()} {state.stats.get(stat, 0)}"]
    if armed and (state.conjured or worn is not None):
        from pantheon.engine import weapon_magic

        if state.conjured:
            said.append(f"{weapon_magic.name(state.conjured)} {weapon_magic.damage(state)}")
        elif worn and (base := gear.number(state, data, worn)):
            said.append(f"{gear.called(state, worn)} {base}")
        if state.edge_attacks:
            said.append(f"Mana Blade {weapon_magic.edge(state)}")
    step = f"Level {state.level}" if state.level else f"Renown {state.renown}"
    if grown := foe_hp.for_level(state, data):
        said.append(f"{grown} for {step}")
    return " + ".join(said)


def _damage(state: GameState, rules: Rules, target: str, outcome: Outcome, check: dict[str, Any]) -> int:
    """The damage this result does to its foe, were it to have HP enough: the commit's own code on a copy."""
    copy = own_copy(state)
    assert copy.fight is not None
    foe = next(f for f in copy.fight.foes if f.id == target)
    foe.hp = foe.max_hp = foe.max_hp * 100
    skill = skill_data(state, rules.data, check.get("skill"))
    after, _ = foretell(copy, rules, target, outcome, skill, check.get("stat"), check.get("also") or ())
    assert after.fight is not None
    return foe.hp - next(f for f in after.fight.foes if f.id == target).hp


def promise(state: GameState, rules: Rules, check: dict[str, Any] | None) -> Promise:
    """The damage of an attack, or the HP a talk takes, for a choice in a fight. Empty for any other choice,
    and for an attack whose foe or whose blow is not known yet."""
    if not check or "stat" not in check or check.get("rare") or check.get("long"):
        return Promise()
    check = own_stat(state, rules.data, check)
    state, data, stat = foe_hp.current(state, rules.data), rules.data, str(check["stat"])
    if check.get("grown"):  # A small version, or one aimed at two foes (D-258).
        try:
            state = talent_ways.using(state, data, FightMove.model_validate(check))
        except (Rejected, ValueError):
            return Promise()
    fight, target = state.fight, check.get("target")
    foe = next((f for f in fight.standing if f.id == target), None) if fight is not None else None
    if foe is None:
        return Promise()
    if check.get("move") == "settle":
        n = foe_hp.talk(state, data, foe, stat)
        whole = state.stats.get(stat, 0) + foe_hp.for_level(state, data)
        parts = f"{_parts(state, data, stat, False)} = {n}" if whole == n else f"{n}, the least it can take"
        top = n * settle.PASSES[Outcome.TRIUMPH]
        short = " gives up" if n >= foe.hp else f": {n} of the {foe.hp} needed to give in"
        return Promise(f"{foe.name}{short}", f"How much closer it gets: {parts}. A Triumph does {top}.")
    skill = skill_data(state, data, check.get("skill"))
    if check.get("move") != "attack" or no_hit(data, skill) or any(check.get(c) for c in ASKS):
        return Promise()
    if own.asks(state, data, skill, foe.id) or snowing(state):
        return Promise()
    one = foe_hp.hit(state, data, stat)
    n = _damage(state, rules, foe.id, Outcome.SUCCESS, check)
    top = _damage(state, rules, foe.id, Outcome.TRIUMPH, check)
    parts = f"Damage: {_parts(state, data, stat, True)} = {one}"
    if n != one:  # It takes more than one hit's worth, or the foe's guard takes some off.
        parts += f" for each hit. A Success does {n}" if n else ". This foe is blocking: a Success does none"
    parts += f". A Triumph does {top}."
    if (
        fight
        and n == one
        and not skill_growth.has(state, skill, skill_growth.CARRY)
        and top == 2 * n
        and 0 < foe.hp <= n
        and (others := fight.others(foe.id, check.get("also") or ()))
    ):
        parts += (
            f" If the first hit drops {foe.name}, the extra hit can reach {others[0].name}"
            " automatically at no extra cost. A guard can block it."
        )
    elif 0 < n < top:
        parts += (
            f" If {n} is enough to beat the foe, the other {top - n} goes to the next foe."
            if n == one and top == 2 * n
            else " What a Triumph has left over goes to the next foe."
        )
    return Promise(f"{n} damage" if n else f"{top} damage on a Triumph" if top else "no damage", parts)


def breath_warning(state: GameState, rules: Rules) -> str:
    """Show the stakes from the moment the character falls, including before the first mark."""
    if not state.downed or state.fight is None:
        return ""
    limit = rules.data.combat.last_breath_marks
    consequence = (
        "you die permanently"
        if final_death(state, rules)
        else f"you die and return at your last shrine for Reckoning {state.reckonings + 1}"
    )
    return (
        f"Last Breath {state.last_breath} of {limit}. Each hostile exchange while down adds a mark. "
        f"At {limit}, {consequence}."
    )


def revive_budget(state: GameState, data: GameData) -> str:
    """Show the current ordinary price before the last allied hit is lost. Never select payment."""
    ally = state.fight.ally if state.fight else None
    name = "call_them_back"
    if not ally or ally.raised or ally.hits_left > 1 or state.downed or name not in state.usable_skills:
        return ""
    skill = skill_data(state, data, name)
    if not skill:
        return ""
    move = FightMove(move="cast", stat="resolve", skill=name)
    try:
        price = skill_price(state, data, move)
    except Rejected:
        try:
            price = skill_price(state, data, move.model_copy(update={"overspend": True}))
        except Rejected as exc:
            if "past the limit" in str(exc):
                return f"{skill.name} exceeds the overspend limit."
            return ""
        return f"{skill.name} would require overspending ({price})."
    when = " if they fall" if ally.hits_left else ""
    return f"{skill.name}{when} costs {price}." if price else f"{skill.name}{when} is free."
