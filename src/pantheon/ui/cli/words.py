"""Short player-facing lines the Table page shows under a choice (D-080 (5) and (17)).

Each line is worded from the engine's data (combat.yaml, sizes.yaml, conditions.yaml, purposes.yaml), so
it cannot drift from the rule it describes; nothing here decides an outcome (GAME-02).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from pantheon.engine import (
    ally_parts,
    casting,
    effects,
    foe_hp,
    grudges,
    lasting,
    legend_fights,
    own,
    own_paths,
    prices,
    rare_foes,
    skill_growth,
    way_out,
)
from pantheon.engine.checks import adds
from pantheon.engine.combat import would_answer, would_pull, would_spend
from pantheon.engine.magic import (
    attack_affinities,
    guarding,
    hit_conditions,
    hit_length,
    size_of,
    strike_plus,
    weak_to,
)
from pantheon.engine.state import AWAY, Fight, Foe, GameState
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import plain
from pantheon.world.schemas import GameData, Skill

# What each stat does, for free-point picks (D-080 (17)). The pool lines are the formulas in
# world/power_tiers.md "Stats and pools"; the first words are assumed wording (D-082).
STAT_WORDS = {
    "vigor": "Strength and toughness. Each point adds 2 max HP.",
    "agility": "Speed and deft hands. Each point adds 2 max stamina.",
    "intellect": "Knowing things and working them out. Each point adds 2 max mana.",
    "resolve": "Will and nerve: holding firm against fear, pain and pressure.",
    "presence": "Dealing with people: getting them to trust, follow or fear you.",
}


def _hits(n: int) -> str:
    return f"{n} hit{'' if n == 1 else 's'}"


def _exchanges(n: int) -> str:
    return f"{n} exchange{'' if n == 1 else 's'}"


def _guarding(data: GameData, foe: Any) -> bool:
    """Mirrors combat's guard rule: a guard intent takes a hit off attacks unless held or shaken."""
    return guarding(data, foe)


def move_rule(state: GameState, data: GameData, check: dict[str, Any] | None) -> str:
    """One short line on what a fight move does, for its target and skill (D-080 (5))."""
    if not check or check.get("move") in (None, "trick"):  # A trick has its own card (D-254).
        return ""
    move, skill = str(check["move"]), skill_data(state, data, check.get("skill"))
    said = _move_rule(state, data, check, move, skill)
    if not check.get("long"):  # A long version always has a card, so no player reads this line of it.
        said = _in_hp(state, data, said, check.get("stat"))
    weak = plain(weakness(state, data, check, skill))
    said = " ".join(w for w in (said, weak) if w)
    return said + rare_foes.move_note(state, data, move, skill.form if skill is not None else None)


def weakness(state: GameState, data: GameData, check: dict[str, Any], skill: Skill | None) -> str:
    """That the target of an attack is weak to it (D-237), as `magic.hits_after_modifiers` counts it."""
    fight = state.fight
    foe = next((f for f in fight.standing if f.id == check.get("target")), None) if fight else None
    if foe is None or (skill is None and check.get("move") != "attack"):
        return ""
    if skill is None:
        pass  # Only a rule at work gives it an affinity (MF16).
    elif check.get("long") == "finish" and skill.long is not None:
        if not skill.long.lands.hits + skill.long.lands.aimed:
            return ""
    elif check.get("long") or skill.form not in effects.HIT_FORMS:
        return ""
    mine = skill_growth.weighs_as(state, skill, attack_affinities(state, data, skill))
    weak = [a for a in mine if a in weak_to(data, foe)]
    if not weak:
        return ""
    return (
        f"{foe.name} is [[weakness|weak to]] {data.affinities.label(weak[0])}, so this takes more HP from it."
    )


_LATER = r"(?= back\b| on the first foe each exchange| when you are hurt)"
_COMPANION = " On a clean result, "  # What `_beside` says: a companion's health still counts in hits (D-222).


def _in_hp(state: GameState, data: GameData, text: str, stat: str | None) -> str:
    """The line with what a foe loses in HP, as the cards say it (D-222): the engine's words count hits. What
    answers a blow or comes at a turn's end has the size of the best stat, whatever the roll."""
    now, later = foe_hp.hit(state, data, stat), foe_hp.hit(state, data)
    text, beside, rest = text.partition(_COMPANION)
    its_own = data.combat.hit_hp_at(max(1, state.tier))
    left = r"at (\d+) hits? or fewer"
    text = re.sub(left, lambda m: f"with {int(m[1]) * its_own} HP or less (more for a higher Tier)", text)
    text = re.sub(rf"\b(\d+) hits?{_LATER}", lambda m: f"{int(m[1]) * later} HP", text)
    text = re.sub(r"\b(\d+) hits? more\b", lambda m: f"{int(m[1]) * now} more HP", text)
    text = re.sub(r"\b(\d+) hits?\b", lambda m: f"{int(m[1]) * now} HP", text)
    return text + beside + rest


def _move_rule(
    state: GameState, data: GameData, check: dict[str, Any], move: str, skill: Skill | None
) -> str:
    table = data.combat
    if (long := check.get("long")) and skill is not None and skill.long is not None:
        return casting.rule_words(state, skill, str(long))
    if casting.building(state) is not None:  # What this does to the spell being cast (D-210).
        plain = _move_rule(state.model_copy(update={"fight": _not_casting(state)}), data, check, move, skill)
        return f"{casting.move_words(state, move, check.get('skill'))} {plain}".strip()
    if move == "attack":
        return _attack_rule(state, data, check, skill)
    if move == "guard":
        bonus = ""
        if skill is not None and skill.form in ("ward", "guard", "wall"):
            bonus = f" {skill.name} adds {size_of(state, data, skill.id)['ward_bonus']} % more."
        cost = table.block_percent["success_at_cost"]
        met = _answer_words(state, data, skill) if skill is not None else ""
        said = f"Blocks every blow on a success, {cost} % at a cost.{bonus}"
        return f"{said}{_signatures(state, data, skill)}{met}"
    how = way_out.way(state, data, skill, check.get("choice")) if move == "flee" else ""
    if how == way_out.STAYS:  # D-112.
        return "A step: you stay in the fight, with no roll." + _signatures(state, data, skill)
    if how == way_out.TRIES:
        return "You stay in the fight." + _signatures(state, data, skill)
    if move == "flee":
        got = "Gets you out of the fight on a success, even at a cost; on a failure the blows land."
        if how == way_out.OUT or grudges.in_fight(state) is not None:
            got = "Gets you out of the fight with no roll."
        return got + _signatures(state, data, skill)
    if move == "settle":
        return (
            "Each pass takes HP from it, a Triumph twice as much, and it gives in at 0: full experience, no "
            "body to search. A clean pass stops its blow"
            + ("." if rare_foes.in_step(state) else "; the others land.")
        )
    if move == "study":
        return "Learns its ways on a success, even at a cost, toward an edge against its kind." + (
            "" if rare_foes.in_step(state) else " The blows land."
        )
    if move == "cast" and skill is not None:
        return _cast_rule(state, data, skill)
    return ""


def _not_casting(state: GameState) -> Fight | None:
    return state.fight.model_copy(update={"casting": None}) if state.fight is not None else None


def _attack_rule(state: GameState, data: GameData, check: dict[str, Any], skill: Skill | None) -> str:
    table, fight = data.combat, state.fight
    foe = next((f for f in fight.standing if f.id == check.get("target")), None) if fight else None
    form = skill.form if skill is not None else None
    sized = size_of(state, data, skill.id) if skill is not None else {}
    plus = strike_plus(state, data, skill)
    melts = effects.ignores_guard(effects.active(state, data, skill)) if form in effects.HIT_FORMS else False
    danced = rare_foes.in_step(state)  # Its guard is down before the blow (D-208).
    guarded = foe is not None and not danced and form != "strike" and not melts and _guarding(data, foe)
    minus = 1 if guarded else 0
    clean = max(0, table.attack_hits["success"] + plus - minus)
    top = max(0, table.attack_hits["triumph"] + plus - minus)
    lead = "It is guarding: " if guarded else ""
    kept = legend_fights.kept(state, data)
    clean, top = clean + kept, top + kept
    text = (
        f"{lead}a success takes {_hits(clean)} and stops its blow; "
        f"a Triumph takes {_hits(top)}, any spare carrying to the next foe."
    )
    bare = own_paths.no_hit(data, skill)
    if bare:
        text = "a success stops its blow and does no hit of its own."
        if own_paths.lets_strike(data, skill):
            text = "a success does no hit of its own and does not stop its blow."
    if skill is not None and form in ("bolt", "strike"):
        named = [data.condition_of(c) for c in hit_conditions(state, data, skill)]
        conds = [f"{c.name} for {_exchanges(hit_length(data, c.id))}" for c in named if c is not None]
        if conds:
            text += f" A clean hit leaves it {' and '.join(conds)}."
        if form == "bolt" and sized.get("extra_targets") and not bare:
            text += f" Also hits {sized['extra_targets']} more foe."
        text += _signatures(state, data, skill)
    shed, given, spends = (
        would_spend(state, data, foe, skill, stat=check.get("stat")) if foe is not None else (None, None, [])
    )
    if fight is not None and foe is not None:
        text += _shed_words(fight, effects.active(state, data, skill), shed)
        text += _body_words(fight, effects.active(state, data, skill), given)
        text += _tie_words(state, data, foe, skill, check.get("also") or ())
    text += "".join(f" {s.free}." for s in spends if s.free)  # Hits a path adds at no cost (MP3).
    if paid := [data.counts[s.kind].said(s.spent) for s in spends if s.kind]:
        text += f" A success now spends {' and '.join(paid)}."
    return text[0].upper() + text[1:]


def _shed_words(fight: Fight, acts: list[effects.Active], shed: effects.Active | None) -> str:
    """What a success now does with the shell, for a skill that may throw it off (MP2.S7)."""
    if not any(a.kind == "shed" for a in acts):
        return ""
    if fight.shell is None:
        return " You have no shell to throw off."
    if shed is None:
        return f" A success now keeps your {fight.shell.name} shell."
    more = _hits(int(shed.params["hits"]))
    return f" A success now throws off your {fight.shell.name} shell for {more} more."


def _body_words(fight: Fight, acts: list[effects.Active], given: effects.Active | None) -> str:
    """What a success now does with the body beside you, for a skill that may give it up (MP2.S11)."""
    a = next((a for a in acts if a.kind == "spend_body"), None)
    if a is None:
        return ""
    noun, hits = a.params["noun"], _hits(int(a.params["hits"]))
    if fight.body is None or fight.body.effect != a.params["of"]:
        return f" You have no {noun} to give up."
    if given is None:
        return f" A success now keeps your {noun}."
    gain = f"every other foe takes {hits}" if a.params.get("others") else f"{hits} more"
    return f" A success now gives up your {noun}: {gain}."


def _tie_words(state: GameState, data: GameData, foe: Foe, skill: Skill | None, also: Sequence[str]) -> str:
    """What a success now does through a tie that is up, and whom a skill that ties would tie (MP2.S8)."""
    assert state.fight is not None
    pulls, tie = would_pull(state, data, foe, skill, also)
    others = [f.name for f in state.fight.standing if tie is not None and f.id in tie.foes and f.id != foe.id]
    said = f" A success ties it to {effects.listed(others)}." if others else ""
    if pulls:
        each = " each" if len(pulls) > 1 else ""
        said += f" A success also costs {effects.listed([f.name for f in pulls])} 1 hit{each}."
    return said


def _answer_words(state: GameState, data: GameData, skill: Skill) -> str:
    """Whose blow a skill that answers one would meet now (MP2.S8)."""
    answers, foe = would_answer(state, data, skill)
    if not answers:
        return ""
    return f" It answers {foe.name} now." if foe is not None else " No foe shows a blow it answers now."


def _cast_rule(state: GameState, data: GameData, skill: Skill) -> str:
    size = size_of(state, data, skill.id)
    tail = " Every foe still strikes."
    if skill.form == "mend":
        gives = f"Heals you {size['mend_percent']} % of max HP, half at a cost."
        return gives + _beside(state, data, skill) + tail
    if skill.form == "sense":
        gives = f"On a success, {adds(size['sense_bonus'])} on every check against that foe this fight."
        return gives + _beside(state, data, skill) + tail
    if skill.form == "bind":
        hold = _hold_words(state, data, skill)
        return f"On a success, {hold.replace('a foe', 'that foe')}.{_signatures(state, data, skill)}"
    return ""


def _hold_words(state: GameState, data: GameData, skill: Skill) -> str:
    """What a Bind does to its foe: a hold, or what takes its place (MP2.S9)."""
    exile = effects.exiling(effects.active(state, data, skill))
    if exile is None:
        held = size_of(state, data, skill.id)["condition_exchanges"]
        return f"holds a foe for {_exchanges(held)}: it cannot strike"
    back = data.condition_of(AWAY)
    after = data.condition_of(back.then) if back is not None and back.then else None
    returns = (
        f", and it comes back {after.name} for {_exchanges(back.then_exchanges)}" if back and after else ""
    )
    return f"sends a foe out of the world for {_exchanges(int(exile.params['exchanges']))}{returns}"


def _signatures(state: GameState, data: GameData, skill: Skill | None) -> str:
    """The skill's element signatures, worded by `effects.preview`, which the commit's Ledger tags match
    (GAME-02)."""
    line = effects.preview_line(state, data, skill)
    return (f" Signature: {line}." if line else "") + _beside(state, data, skill)


def _beside(state: GameState, data: GameData, skill: Skill | None) -> str:
    """What a clean use does for the companion in the fight (MF.S6c); empty with nobody there."""
    does = ally_parts.preview(state, data, skill)
    return f" On a clean result, {does}." if does else ""


def skill_words(state: GameState, data: GameData, skill_id: str) -> str:
    """A spell or skill as a pick shows it: form, element and cost, then what it does (D-080 (17))."""
    skill = skill_data(state, data, skill_id)
    if skill is None or skill.form is None:
        return ""
    size = size_of(state, data, skill.id)
    head = [
        skill.form.capitalize(),
        *([" and ".join(map(data.affinities.label, skill.affinities))] if skill.affinity else []),
    ]
    if skill.pool:
        paid = "HP" if effects.blood_price(state, data, skill) else skill.pool  # Bloodprice pays in HP.
        head.append(f"{prices.now(state, skill.cost)} {paid}")
    if skill.cooldown:
        head.append(f"rests {_exchanges(skill.cooldown)} after use")
    if skill.limit:
        head.append(limit_words(skill).lower())
    does = {
        "bolt": "In a fight, an attack",
        "strike": "In a fight, an attack that goes through a foe's guard"
        + (", one hit more" if size["rarity"] != "common" else ""),
        "ward": f"In a fight, a guard that blocks {size['ward_bonus']} % more",
        "guard": f"In a fight, a guard that blocks {size['ward_bonus']} % more",
        "wall": f"In a fight, a guard that blocks {size['ward_bonus']} % more and holds a second exchange",
        "move": f"In a fight, {adds(size['move_bonus'])} to get away",
        "sense": f"In a fight, {adds(size['sense_bonus'])} on every check against one foe",
        "mend": f"Heals you {size['mend_percent']} % of max HP",
        "bind": f"In a fight, {_hold_words(state, data, skill)}",
        "shape": "Works only outside fights",
    }[skill.form]
    if skill.form in ("bolt", "strike"):
        named = [data.condition_of(c) for c in hit_conditions(state, data, skill)]
        conds = [c.name for c in named if c is not None]
        if conds:
            does += f"; a clean hit leaves the foe {' and '.join(conds)}"
        if skill.form == "bolt" and size["extra_targets"] and not own_paths.no_hit(data, skill):
            does += f" and reaches {size['extra_targets']} more foe"
    does += _signatures(state, data, skill).rstrip(".").replace(" Signature:", "; signature:")
    uses = [
        p.id + (f" ({gives})" if (gives := lasting.offers(data, p.id)) else "")
        for p in data.purposes
        if p.serves(skill)
    ]
    outside = f" Outside fights: {', '.join(uses)}." if uses else ""
    rule = (
        f" {said}" if (said := own.rule_words(state, data, skill)) else ""
    )  # Its affinity's own thing (MP3).
    flavour = f" {skill.blurb}" if skill.blurb else ""
    return f"{' · '.join(head)}. {does}.{outside}{rule}{flavour}"


def limit_words(skill: Skill) -> str:
    """How often a skill with a `limit` can be used (`engine/limits.py`)."""
    return "Once on each foe" if skill.limit == "foe" else f"Once a {skill.limit}"


def sheet_words(state: GameState, data: GameData, skill: Skill) -> str:
    """A held skill's effect text on the sheet. An own thing's first skill held says its rule (MP3)."""
    limit = f"{limit_words(skill)}." if skill.limit else ""
    more = [p for p in (limit, own.held_rule_words(state, data, skill), casting.sheet_words(skill)) if p]
    return " ".join([f"{skill.fx.rstrip('.')}.", *more]) if more else skill.fx
