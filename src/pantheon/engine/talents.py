"""Talents: one rule of the character's own that changes how their skills work (magic S2; D-056, D-058).

The engine offers three (A3), the player picks one and names it (A11), and it gains a facet at each tier from
Tier 2 (A10). Every amount comes from `world/data/talents.yaml`; the narrator only suggests a name in prose.
This module holds no fight rules: `traits.skill_cost`, `magic.bonuses` and `combat` read `params` from here.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine import talent_draw, talent_limits
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.lookup import row_of
from pantheon.world.schemas import ANY_PURPOSE, GIFT_PURPOSES, GameData, Skill, Talent

_NAME = re.compile(r"^(?:[^\W\d_]|[' -])+$")  # Letters (any script), spaces, apostrophes, hyphens (A11).


def talent(state: GameState, data: GameData) -> Talent | None:
    return data.talent_of(state.talent)


def params(state: GameState, data: GameData) -> dict[str, Any]:
    """The Talent's params after every facet gained: the base params plus each growth step's adds."""
    chosen = talent(state, data)
    if chosen is None or data.talents is None:
        return {}
    found: dict[str, Any] = {"check_bonus": 0, **chosen.params}
    for tier in state.talent_facets:
        for step in data.talents.growth.get(chosen.kind, ()):
            if tier in step.tiers:
                for key, amount in step.add.items():
                    found[key] = int(found.get(key, 0)) + amount
    return found


def free_cast(state: GameState, data: GameData, skill: Skill) -> bool:
    """`first_cast_free` and `join_free`: the first `casts` uses of each fight cost 0. Costless use none."""
    fight = state.fight
    if fight is None or skill.pool is None or kind(state, data) not in ("first_cast_free", "join_free"):
        return False
    if kind(state, data) == "join_free" and skill.joins is None:
        return False  # Free Combination: joined skills only (MP3.S13).
    return fight.free_used < int(params(state, data)["casts"])


def discount_percent(state: GameState, data: GameData, skill: Skill) -> int:
    """`discount`: a percent off skills of the target form or affinity (A5 caps it with the class's)."""
    if kind(state, data) != "discount":
        return 0
    p = params(state, data)
    return int(p["percent"]) if p["target"] in (skill.form, *skill.affinities) else 0


def counts(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """A new-kind Talent's skill filter (D-156): any skill, or with `affinities`, only a skill of one of them.
    No skill (a plain attack or guard) counts only for a Talent with no affinities."""
    wanted = params(state, data).get("affinities") or []
    if not wanted:
        return True
    return skill is not None and any(a in wanted for a in skill.affinities)


def echo_cost(state: GameState, data: GameData, skill: Skill, cost: int) -> int:
    """`echo` (D-156): a skill of the last clean skill's form costs `percent` less in this fight, rounded
    down, never below 1; it comes after every other discount."""
    fight = state.fight
    if fight is None or not cost or kind(state, data) != "echo" or fight.echo_form != skill.form:
        return cost
    return max(1, cost * (100 - int(params(state, data)["percent"])) // 100)


def fight_marks(
    state: GameState,
    data: GameData,
    move: str,
    skill: Skill | None,
    clean: bool,
    stopped: bool,
    felled: bool,
) -> dict[str, Any]:
    """What an exchange leaves for the new kinds (D-156), as `exchange_ended`'s `talent` payload.

    `momentum`: a clean hit that counts adds `per`, up to `cap`; any attack that is not clean resets it.
    `riposte`: a guard that counts and stopped every blow readies the bonus; any attack spends it.
    `echo`: a costed skill sets the form a clean one that counts leaves, or clears it.
    `windfall`: a felling attack with a skill that counts marks the fight for a tied Talent."""
    fight, chosen = state.fight, kind(state, data)
    if fight is None or chosen is None:
        return {}
    p = params(state, data)
    if chosen == "momentum" and move == "attack":
        if not clean:
            return {"streak": 0}
        if counts(state, data, skill):
            return {"streak": min(int(p["cap"]), fight.streak + int(p["per"]))}
    if chosen == "riposte":
        if move == "attack" and fight.riposte:
            return {"riposte": False}
        if move == "guard" and stopped and counts(state, data, skill):
            return {"riposte": True}
    if chosen == "echo" and skill is not None and skill.pool is not None:
        return {"echo_form": skill.form if clean and counts(state, data, skill) else None}
    if chosen == "windfall" and felled and p.get("affinities") and counts(state, data, skill):
        return {"gleaned": True}
    return {}


def extra_loot_rolls(state: GameState, data: GameData) -> int:
    """`windfall` (D-156): more loot rolls after a won fight; a tied Talent only when one of its affinities'
    skills felled a foe."""
    fight = state.fight
    if fight is None or kind(state, data) != "windfall":
        return 0
    p = params(state, data)
    return int(p["rolls"]) if not p.get("affinities") or fight.gleaned else 0


def refund(state: GameState, data: GameData, skill: Skill) -> bool:
    """`refund` (D-197): a failed skill of the Talent's affinity gives its cost back."""
    return kind(state, data) == "refund" and params(state, data)["target"] in skill.affinities


def cure_ready(state: GameState, data: GameData) -> bool:
    """`cure` (D-197): an Injury to lift, and enough days since the last one the Talent lifted."""
    if kind(state, data) != "cure" or not state.injuries:
        return False
    last = state.talent_cured_on
    return last is None or state.day - last >= int(params(state, data)["days"])


def finds_chosen(state: GameState, data: GameData) -> int:
    """`choose_find` (D-197): how many of a gathering's finds the character picks."""
    return int(params(state, data)["picks"]) if kind(state, data) == "choose_find" else 0


def no_waste(state: GameState, data: GameData) -> bool:
    """`no_waste` (D-197): a failed craft keeps its materials, a failed gathering still brings one find."""
    return kind(state, data) == "no_waste"


def gift_serves(p: dict[str, Any], purpose: str) -> bool:
    """Whether an Odd Gift with these params serves a purpose."""
    return purpose in GIFT_PURPOSES if p.get("purpose") == ANY_PURPOSE else purpose == p.get("purpose")


def work_bonus(state: GameState, data: GameData, work: str) -> tuple[str, int] | None:
    """`tradecraft` (D-156): a bonus on the profession's `works` (craft, gather). `choose_find` and `no_waste`
    add only what their facets have grown (D-197)."""
    if state.profession is None:
        return None
    p, chosen = params(state, data), kind(state, data)
    grown = int(p.get("check_bonus", 0))
    if grown and (chosen == "no_waste" or (chosen == "choose_find" and work == "gather")):
        return (label(state, data), grown)
    if chosen != "tradecraft":
        return None
    return (label(state, data), int(p["bonus"])) if work in p["works"] else None


PARTS = {2: "half", 3: "a third", 4: "a quarter", 5: "a fifth"}  # Of `distrust_magic`, in words.


def part_less(state: GameState, data: GameData, amount: int) -> int:
    """`distrust_magic` (D-216): what a blow by magic or a healing skill comes to, less its `part` rounded
    down; anything else as it is."""
    if kind(state, data) != "distrust_magic":
        return amount
    return amount - amount // int(params(state, data)["part"])


def label(state: GameState, data: GameData) -> str:
    """The Talent as a bonus is labelled: the player's name for it, else its own."""
    chosen = talent(state, data)
    return state.talent_name or (chosen.name if chosen else "Talent")


def kind(state: GameState, data: GameData) -> str | None:
    """The kind of the Talent at work: None with no Talent, or while it is silent (D-207)."""
    chosen = talent_limits.acting(state, data)
    return chosen.kind if chosen else None


def refusal(state: GameState, data: GameData, wanted: str) -> str | None:
    """Why a Talent of this kind cannot be used now, or None: another is held, it was used too lately, or it
    is silent (D-207)."""
    chosen = talent(state, data)
    if chosen is None or chosen.kind != wanted:
        return "no Talent of the character's does this"
    return talent_limits.refusal(state, params(state, data), label(state, data))


def offer_talents(sim: Simulation, swap: bool = False, legend: bool | None = None) -> None:
    """Offer three Talents that work for the character (`talent_draw`, D-197). `legend` settles beforehand
    whether one is Legendary (`fate.start`)."""
    state, data = sim.state, sim.rules.data
    if data.talents is None:
        return
    owed = talent_draw.from_before(state)
    picks = talent_draw.draw(state, data, sim.rng, swap, legend)
    if picks:
        extra: dict[str, Any] = {"swap": True} if swap else {}
        if owed or not swap:
            extra["draw"] = talent_draw.DRAW
        sim.emit("talent_offered", {"options": picks, **extra})


def stale(state: GameState) -> bool:
    """An open first offer made by an older draw: nobody has picked, so it is drawn again (D-197)."""
    return state.talent is None and bool(state.talent_offers) and state.talent_draw < talent_draw.DRAW


def legend_swap_due(state: GameState) -> bool:
    """The one swap offer of a fated character who chose a Talent before the Legendaries (D-207 (4)). It waits
    for a fight to end."""
    chose = state.talent is not None and not state.talent_offers
    return chose and state.fight is None and talent_draw.from_before(state)


def swap_due(state: GameState, data: GameData) -> bool:
    """One swap offer: for a fated character who chose before the Legendaries, or for a Talent chosen before
    the rule kinds (D-079): named, unsettled, no open offer."""
    if legend_swap_due(state):
        return data.talents is not None
    if data.talents is None or not data.talents.featured_kinds or state.talent_swap_done:
        return False
    return state.talent is not None and state.talent_name is not None and not state.talent_offers


def due(state: GameState) -> bool:
    """A Talent is the first thing a new character picks, before class (D-080 (17), amending D-076's timing):
    offered once the character is created, has none and has no open offer, or only a stale one. A timeline
    from before D-059 (opening gods drawn) keeps the old order: once it has a class or walks the Unwritten
    path."""
    started = not state.opening_gods or state.class_id is not None or bool(state.flags.get("unwritten_path"))
    return state.created and started and state.talent is None and (not state.talent_offers or stale(state))


def unnamed(state: GameState) -> bool:
    """A chosen Talent the player has not named. It keeps its base name, and naming it never blocks a turn
    (D-080 (11))."""
    return state.talent is not None and state.talent_name is None


def ensure_talent_offer(sim: Simulation) -> None:
    """Runs at the start of each `session turn` and `pantheon play` turn; old saves get their offer here, and
    whoever is owed the one swap offer gets it."""
    if due(sim.state):
        offer_talents(sim)
    elif swap_due(sim.state, sim.rules.data):
        offer_talents(sim, swap=True)


def swap_open(state: GameState) -> bool:
    return state.talent is not None and bool(state.talent_offers)


def choose_talent(sim: Simulation, talent_id: str) -> None:
    """Pick from the open offer. With a Talent already held, the offer is the one swap: a pick swaps it and
    asks for a new name (facets stay by tier), and `keep` declines (D-079)."""
    state = sim.state
    if talent_id == "keep":
        if not swap_open(state):
            raise Rejected("there is no swap offer to decline")
        sim.emit("talent_swap_declined", {"talent": state.talent})
        return
    if state.talent is not None and not swap_open(state):
        raise Rejected("the character already has a Talent")
    if talent_id not in state.talent_offers:
        raise Rejected(f"{talent_id} is not on offer")
    chosen = sim.rules.data.talent_of(talent_id)
    assert chosen is not None
    if state.talent is not None:
        sim.emit("talent_swapped", {"from": state.talent, "to": talent_id})
        return
    sim.emit(
        "talent_chosen", {"talent": talent_id, "name": chosen.name, "rarity": chosen.rarity, "settled": True}
    )
    gain_facets(sim, 1)  # A save already past Tier 1 gets the facets of the tiers it has reached (A10).


def name_talent(sim: Simulation, name: str) -> None:
    """A11: 2 to 40 characters of letters, spaces, apostrophes and hyphens; names need not be unique."""
    name = " ".join(name.split())
    if sim.state.talent is None:
        raise Rejected("choose a Talent before naming it")
    if not 2 <= len(name) <= 40 or not _NAME.match(name) or not any(c.isalpha() for c in name):
        raise Rejected("a Talent's name is 2 to 40 letters, with spaces, apostrophes or hyphens")
    sim.emit("talent_named", {"name": name})


def gain_facets(sim: Simulation, old_tier: int) -> None:
    """A facet per tier entered, Tier 2 to 7 (A10); the Unwritten enter tiers by Crossings (D-119)."""
    state, data = sim.state, sim.rules.data
    if not _grows(state, data):
        return
    for tier in range(max(2, old_tier + 1), min(state.tier, 7) + 1):
        if tier in state.talent_facets:
            continue
        payload = {"tier": tier, "params": _after(state, data, tier), "talent": state.talent}
        sim.emit("talent_facet_gained", {**payload, "name": label(state, data)})


def _grows(state: GameState, data: GameData) -> bool:
    """Whether the Talent held has growth steps. A Legendary has none until the growth round (D-207 (5))."""
    chosen = talent(state, data)
    return chosen is not None and data.talents is not None and bool(data.talents.growth.get(chosen.kind))


def _after(state: GameState, data: GameData, tier: int) -> dict[str, Any]:
    state.talent_facets.append(tier)
    try:
        return {k: v for k, v in params(state, data).items() if k != "check_bonus" or v}
    finally:
        state.talent_facets.remove(tier)


# Words for each kind's rule, filled from the current params. The page, the sheet and the Ledger use these.
def rule(kind_: str, p: dict[str, Any]) -> str:
    match kind_:
        case "discount":
            target = str(p["target"])
            noun = "skills" if target in _FORM_WORDS else "spells"
            return f"Your {_player_word(target)} {noun} cost {p['percent']} % less."
        case "extra_target":
            forms = " or ".join(str(f).capitalize() for f in p["forms"])
            more = f"{p['count']} more foe{'s' if int(p['count']) > 1 else ''}"
            return f"A clean {forms} reaches {more}." + _plus(p, f"on {forms} checks")
        case "lingering":
            n = int(p["exchanges"])
            longer = f"{n} exchange{'s' if n > 1 else ''} longer"
            return f"Every condition you put on a foe lasts {longer}." + _plus(p, "on Bind checks")
        case "wounded_power":
            return f"Below half HP: +{p['bonus']} on every check that uses a skill."
        case "first_cast_free":
            n = int(p["casts"])
            first = "The first skill" if n == 1 else f"The first {n} skills"
            costs = "costs" if n == 1 else "cost"
            return f"{first} you use in each fight {costs} nothing and cannot overspend." + _plus(
                p, "on those checks"
            )
        case "purpose_bonus":
            return f"+{p['bonus']} on spells cast to {p['purpose']}, outside fights."
        case "second_element":
            one, two = _player_word(str(p["from"])), _player_word(str(p["also"]))
            back = f" Your {two} skills count as {one} too." if p.get("both_ways") else ""
            return (
                f"Your {one} skills also count as {two}: both elements' conditions, the better weakness."
                + back
                + _plus(p, f"on {one} and {two} skills")
            )
        case "rider":
            rides = [str(f) for f in p["forms"]]
            which = "spell" if rides == ["spell"] else " or ".join(f.capitalize() for f in rides)
            size = ("Common", "Uncommon", "Rare", "Epic", "Legendary")[min(int(p.get("size_step", 0)), 4)]
            a = "an" if size[0] in "UE" else "a"
            return f"Every clean {which} also does {a} {size} {str(p['adds']).capitalize()}." + _plus(
                p, "on those checks"
            )
        case "innate":
            n = int(p["uses"])
            times = "Once a day" if n == 1 else f"{n} times a day"
            to = _and(list(GIFT_PURPOSES), "or") if p["purpose"] == ANY_PURPOSE else p["purpose"]
            return f"{times}, outside fights: {p['words']} ({to}). No roll, no cost." + _plus(
                p, f"on other spells cast to {to}"
            )
        case "turncoat":
            n = int(p["skills"])
            nxt = "your next skill takes" if n == 1 else f"your next {n} skills take"
            return f"When a foe with an element hurts you, {nxt} its element." + _plus(p, "on those skills")
        case "last_stand":
            n = int(p["saves"])
            times = "Once a fight" if n == 1 else ("Twice a fight" if n == 2 else f"{n} times a fight")
            return f"{times}, a blow that would Down you leaves you at 1 HP." + _plus(
                p, "on guard and flee checks"
            )
        case "pool_swap":
            safe = " Overspending it never brings backlash." if p.get("no_backlash") else ""
            return (
                f"You may pay any mana cost from {p['pays_from']} instead, one for one, chosen each use."
                + safe
                + _plus(p, "on mana skills")
            )
        case "momentum":
            per, cap = p["per"], p["cap"]
            return (
                f"Each clean hit in a row{_with(p)} adds +{per} to your checks in that fight, up to +{cap}."
                + (" A miss resets it.")
            )
        case "riposte":
            guard = f"{_or(p)} guard" if p["affinities"] else "guard"
            return f"When your {guard} stops every blow, your next attack gets +{p['bonus']}."
        case "echo":
            what = f"{_or(p)} skill" if p["affinities"] else "skill"
            cut = "half" if int(p["percent"]) == 50 else f"{p['percent']} % less"
            return (
                f"After a clean {what}, the next skill of the same form in that fight costs {cut}."
                + _plus(p, "on that skill")
            )
        case "windfall":
            n = int(p["rolls"])
            more = "one extra loot roll" if n == 1 else f"{n} extra loot rolls"
            if p["affinities"]:
                return f"When a {_or(p)} skill fells a foe, {more} after the fight is won."
            return f"After a won fight, {more}."
        case "tradecraft":
            works = " and ".join({"craft": "crafting", "gather": "gathering"}[str(w)] for w in p["works"])
            return f"+{p['bonus']} on your profession's {works} checks."
        case "refund":
            what = _player_word(str(p["target"]))
            return f"When a {what} skill fails, you get its cost back." + _plus(p, f"on {what} skills")
        case "cure":
            n = int(p["days"])
            often = "Once a week" if n == 7 else f"Once every {n} days"
            rule_ = f"{often}, a clean Mend outside a fight also cures one Injury."
            return rule_ + _plus(p, "on Mend checks")
        case "choose_find":
            n = int(p["picks"])
            which = "one" if n == 1 else str(n)
            rule_ = (
                f"When you gather, you choose {which} of the things you find, even above your trade's level."
            )
            return rule_ + _plus(p, "on gathering checks")
        case "once":
            n = int(p["uses"])
            times = {1: "Once a fight", 2: "Twice a fight"}.get(n, f"{n} times a fight")
            an, a = _named(p["affinities"]), _named(p["affinities"], "a ")
            on = {
                "attack": "attacks",
                "guard": "guards",
                "cast": "casts",
                "settle": "settling",
                "flee": "flights",
            }
            moves = _and([on[m] for m in _BONUS_WORDS[str(p["act"])]])
            return f"{times}, {_ACT_WORDS[str(p['act'])].format(an=an, a=a)}." + _plus(p, f"on {moves}")
        case "jump":
            what = {"burning": "fire", "chilled": "chill"}.get(str(p["condition"]), "mark")
            rule_ = f"When a {p['condition']} foe falls, the {what} jumps to another foe."
            return rule_ + _plus(p, "on attacks")
        case "shade":
            rule_ = f"When {_named(p['affinities'])}skill fells a foe, its shade takes the next blow."
            return rule_ + _plus(p, "on attacks")
        case "second_wind":
            rule_ = (
                "The first time a fight takes you below half HP, you get an extra move before they strike."
            )
            return rule_ + _plus(p, "on fight moves below half HP")
        case "foresight":
            n = int(p["ahead"]) + 1
            return f"In a fight you see each foe's next {'two' if n == 2 else n} moves." + _plus(
                p, "on guards"
            )
        case "wild":
            rule_ = "Every clean spell in a fight also does something unasked. One result in six is bad."
            return rule_ + _plus(p, "on spells in fights")
        case "two_rivers":
            return (
                "Your two strongest affinities count as each other: the better weakness applies, and once a "
                "fight a clean hit leaves both marks." + _plus(p, "on their skills")
            )
        case "guest":
            return (
                "After each full rest, an affinity you don't have visits you. Its two everyday spells are "
                "yours until the next one." + _plus(p, "on its spells")
            )
        case "toll":
            n, cost = int(p["uses"]), int(p["hp_percent"])
            times = "Once a day" if n == 1 else "Twice a day" if n == 2 else f"{n} times a day"
            price = "a quarter" if cost == 25 else f"{cost} %"
            return (
                f"{times}, when a check outside a fight fails, pay {price} of your full HP and it succeeds."
            )
        case "price_swap":
            price = "HP" if p["pays"] == "hp" else "coin"
            each = "one for one" if p["rate"] == 1 else f"{p['rate']} copper a point"
            return f"You may pay any mana cost in {price} instead, {each}, chosen each use." + _plus(
                p, "on mana skills"
            )
        case "held_spell":
            n = int(p["spells"])
            many = "One until you rest." if n == 1 else f"One at a time, {n} between full rests."
            return (
                "Cast a fight spell ahead of time and hold it. In a fight, let it go on top of your normal "
                f"move, with no roll; an attack leaves no mark. {many}" + _plus(p, "on the move after it")
            )
        case "no_waste":
            rule_ = "A failed craft wastes no materials, and a failed gathering still brings one thing home."
            return rule_ + _plus(p, "on crafting and gathering checks")
        case "own_start":
            how = "one step" if int(p["steps"]) == 1 else f"{p['steps']} steps"
            rule_ = f"You start every fight {how} in: a portal open, a seed planted, or already hidden."
            return rule_ + _plus(p, "on attacks")
        case "join_free":
            n = int(p["casts"])
            first = "first joined skill" if n == 1 else f"first {n} joined skills"
            rule_ = f"Your {first} each fight cost{'s' if n == 1 else ''} nothing."
            return rule_ + _plus(p, "on joined skills")
        case "own_on_miss":
            return "A failed attack still moves your own thing one step." + _plus(p, "on attacks")
        case "own_empty":
            gain = f"gain {p['attack']}"
            if p["attack"] == p["defence"]:
                gains = f"your attacks and defence {gain}"
            else:
                gains = f"your attacks {gain} and your defence {p['defence']}"
            return f"While you hold none of your own thing, {gains}. Spending everything is now a plan."
        case "join_again":
            n = int(p["uses"])
            times = {1: "Once a fight", 2: "Twice a fight"}.get(n, f"{n} times a fight")
            return f"{times}, use a joined skill again without waiting." + _plus(p, "on joined skills")
        case "own_from_any":
            return (
                "Clean hits from your other affinities work your own thing too, "
                "so a Frost dart can feed your fire." + _plus(p, "on attacks")
            )
        case "own_heal":
            return (
                "When your own thing would add damage to an attack, you may heal instead: "
                f"{p['percent']} % for each plain attack's worth." + _plus(p, "on attacks")
            )
        case "own_early":
            return (
                "Outside a fight, use up the step you would start the next one with, for "
                f"+{p['bonus']} on one roll."
            )
        case "own_carry":
            rule_ = "One step of what you still hold when a fight ends carries into the next."
            return rule_ + _plus(p, "on attacks")
        case "saved_luck":
            return (
                "After a good roll you may put it away: this time you fail, and later you use that roll in "
                "place of one you choose before the dice fall. One at a time, kept until used."
            )
        case "another_way":
            return (
                f"{talent_limits.often(p)}, when a way is shut to you or a check to get past fails, there is "
                "another way in. It always works, but it comes out somewhere you did not expect."
            )
        case "take_back":
            return (
                f"{talent_limits.often(p)}, undo the turn you just took. You remember it; the dice fall "
                "anew. Not once you are Downed."
            )
        case "master_day":
            return (
                f"{talent_limits.often(p)}, work one job in your own trade as if your level were high enough "
                "for anything in it. A clean result is the fine version, if there is one."
            )
        case "hurt_lesson":
            return (
                f"{talent_limits.often(p)}, when a foe with an affinity has hurt you and you win, you may "
                "learn one of three Common skills of that affinity for good, awake or not."
            )
        case "equal_strength":
            return (
                "Every affinity you have awake counts as strong as your strongest, for what you may learn "
                "and how high a skill may rise."
            )
        case "morning_gift":
            return (
                "Each full rest lends you one skill you never learned, from any affinity, awake or not. "
                "It is gone at the next full rest."
            )
        case "late_wounds":
            return (
                "A blow that gets through hurts you one turn late. If the foe that struck it is out of the "
                "fight by then, it never hurts you."
            )
        case "never_twice":
            return (
                f"In a fight, a skill or move you have not used yet in it gets +{p['new']}. One you have "
                f"used gets {p['used']}."
            )
        case "skill_for_life":
            return (
                "Once a fight, when a blow would Down you, you may forget one fight skill for good. You stay "
                f"up at {p['hp_percent']} % HP and can never learn it again."
            )
        case "all_or_nothing":
            more = "half again as much" if p["worse"] == 50 else f"{p['worse']} % more"
            return (
                "Before an attack, you may call it, unless a plain one would finish the foe. A success or a "
                "triumph does double damage. Anything less does none, and the blows that land on you "
                f"this turn hurt {more}."
            )
        case "no_wasted_blow":
            return (
                "Each attack that misses adds a plain attack's damage to your next clean one, up to "
                f"{p['most']} times that. "
                "It is gone when the fight ends."
            )
        case "who_is_next":
            return (
                "When your attack brings a foe down, the others hold back: none of their blows land "
                "this turn."
            )
        case "two_at_once":
            return (
                "Once a fight, take two attacks in one turn, each with its own skill and its own cost, the "
                f"second at {p['second']}."
            )
        case "swear_off":
            return (
                "Give up one thing you use: guarding, mending, running away, or one awake affinity. While "
                f"you hold to it, every other roll in a fight gets +{p['bonus']}. Break it and the Talent is "
                f"silent for {p['silent_days']} days, then you choose again."
            )
        case "deal":
            return (
                f"{talent_limits.often(p)}, make a deal nobody can break. The other person does exactly "
                "what was said, no more. If you break your side, it counts as a betrayal and this Talent is "
                f"silent for {p['silent_days']} days."
            )
        case "truth":
            return (
                f"{talent_limits.often(p)}, ask someone a question. They answer truthfully or say "
                "they will not, but cannot lie. Then they may ask you one, on the same terms."
            )
        case "befriend":
            n, share = int(p["blows"]), int(p["percent"])
            part = "half" if share == 50 else f"{share} %"
            count = {1: "blow", 2: "two blows"}.get(n, f"{n} blows")
            return (
                "A foe you talk down, calm or scare off and let live stands with you in your next fight. It "
                f"takes {part} of each of the first {count} that hurt you, then goes its way."
            )
        case "beast_bond":
            return (
                "A beast bonds with you from the start, whatever your affinities. It guards you. It takes "
                "the companion's place."
            )
        case "half_right":
            return (
                "When you fail a roll to know or find out something, you still learn two things: one is true "
                "and one is false. You are not told which."
            )
        case "win_room":
            return (
                f"{talent_limits.often(p)}, when you persuade one person, everyone else in the room who was "
                "listening takes it the same way."
            )
        case "knows_someone":
            return (
                f"{talent_limits.often(p)}, in any town, you know someone. Say who they are and how you met: "
                "they can get you one meeting, one piece of news or one hiding place."
            )
        case "battle_medic":
            return (
                f"{_often(p)}, heal yourself or your companion for {p['percent']} % of full HP as your move, "
                "with no roll and no mana."
            )
        case "cutting_words":
            return (
                f"{_often(p)}, on top of your move, insult a foe that understands you. On the next turn it "
                "can't guard, and it attacks you and nobody else."
            )
        case "second_target":
            return (
                f"{_often(p)}, when an attack skill fails on its foe, it does a plain attack's "
                "damage to another foe instead."
            )
        case "push_luck":
            return (
                f"Use a skill you would have to wait for. 1 time in {p['one_in']} it burns out: you can't "
                "use it again until a full rest."
            )
        case "know_outcome":
            return (
                f"{_often(p)}, before you choose your move, see what your next roll will be. Then choose "
                "what to use it on."
            )
        case "make_weakness":
            return (
                f"{_often(p)}, on top of your move, name one of your affinities and a foe. For this fight "
                "the foe is weak to it."
            )
        case "distrust_magic":
            part = PARTS[int(p["part"])]
            return (
                f"Attacks made with an affinity do {part} less damage to you. Healing skills heal you {part} "
                "less, your own too."
            )
        case "useful_curse":
            return (
                "Choose one flaw for good, and get what comes with it. Limp: running away is harder by "
                f"{p['flee']} in 100, and the ground can never knock you over or hold you. Pale eyes: you "
                "can't read in daylight, and nothing hides from you in the dark. Loud blood: you can't "
                "sneak, and every fight starts with your foes frightened for a turn."
            )
        case "small_companion":
            return (
                "A small animal goes with you. It carries one message or looks at one place a day, and it "
                "holds one of your Common skills: it can use that skill once a fight on top of your move."
            )
        case "moving_spark":
            return (
                f"{_often(p)}, use a skill you would have to wait for, if it is of the affinity the spark "
                "sits in. Then the spark goes to another of your affinities, and you choose which."
            )
        case "three_in_row":
            return (
                f"{_often(p)}, when you use a skill of a different affinity on each of three turns in a row, "
                "the third one gets its best result, with no roll."
            )
    return ""


def _often(p: dict[str, Any]) -> str:
    n = int(p["uses"])
    return {1: "Once a fight", 2: "Twice a fight"}.get(n, f"{n} times a fight")


def _or(p: dict[str, Any]) -> str:
    return " or ".join(_player_word(str(a)) for a in p["affinities"])


def _with(p: dict[str, Any]) -> str:
    return f" with a {_or(p)} skill" if p["affinities"] else ""


_FORM_WORDS = ("bolt", "ward", "wall", "sense", "mend", "bind", "shape", "strike", "guard", "move")


def _plus(p: dict[str, Any], where: str) -> str:
    return f" +{p['check_bonus']} {where}." if p.get("check_bonus") else ""


def growth_words(kind_: str, data: GameData) -> str:
    """How a kind grows, for the offer: from the growth table; empty for one that does not grow yet."""
    assert data.talents is not None
    parts = []
    for step in data.talents.growth.get(kind_, ()):  # type: ignore[call-overload]
        tiers = list(step.tiers)
        when = "at each tier from Tier 2" if tiers == [2, 3, 4, 5, 6, 7] else "at Tiers " + _and(tiers)
        for key, amount in step.add.items():
            parts.append(f"{_STEP_WORDS[key](amount)} {when}")
    return "Grows: " + "; ".join(parts) + "." if parts else ""


# What each act of a `once` Talent does, after "Once a fight, " (D-197).
_ACT_WORDS = {
    "clean": "while below half HP, your attack lands clean with no roll",
    "open": "let every blow land on you, and your attack lands as a triumph with no roll",
    "swap": "guard with {an}attack skill, or attack with {a}guard skill, and it still does what it does",
    "turn": "when your guard stops a blow, turn it back: the foe takes the hit",
    "change": "make a foe pick a different next move",
    "cow": "stare a foe down: it guards instead of striking",
    "trick": "hold a foe with an everyday spell that has no fight use, no roll",
    "settle": "a try at settling a foe works with no roll",
    "flee": "get out of the fight with no roll",
}
_BONUS_WORDS = {
    "clean": ["attack"],
    "open": ["attack"],
    "swap": ["attack", "guard"],
    "turn": ["guard"],
    "change": ["settle"],
    "cow": ["settle"],
    "trick": ["cast"],
    "settle": ["settle"],
    "flee": ["flee"],
}


def _player_word(affinity: str) -> str:
    """An affinity or form as players read it: `tide` is Water to them."""
    return "Water" if affinity == "tide" else affinity.capitalize()


def _named(affinities: list[str], bare: str = "an ") -> str:
    """ "an Iron ", "a Death or Spirit ", or `bare` for any."""
    if not affinities:
        return bare
    words = _and([_player_word(a) for a in affinities], "or")
    return f"{'an' if words[0] in 'AEIOU' else 'a'} {words} "


_STEP_WORDS: dict[str, Callable[[int], str]] = {
    "percent": lambda n: f"{n} % more off",
    "bonus": lambda n: f"+{n} more",
    "attack": lambda n: f"+{n} more on attacks",
    "count": lambda n: f"{n} more foe",
    "exchanges": lambda n: f"{n} more exchange",
    "casts": lambda n: "one more free skill" if n == 1 else f"{n} more free skills",
    "check_bonus": lambda n: f"+{n} on its checks",
    "both_ways": lambda n: "works both ways",
    "size_step": lambda n: "a size larger",
    "uses": lambda n: "one more use",
    "skills": lambda n: "one more skill",
    "saves": lambda n: "one more save a fight",
    "no_backlash": lambda n: "no backlash from overspending it",
    "cap": lambda n: f"+{n} higher cap",
    "days": lambda n: f"{'a day' if n == -1 else f'{-n} days'} sooner",
    "picks": lambda n: "one more find to choose" if n == 1 else f"{n} more finds to choose",
    "hp_percent": lambda n: f"{-n} % of full HP less to pay",
    "spells": lambda n: "one more spell between full rests",
    "rolls": lambda n: "one more loot roll" if n == 1 else f"{n} more loot rolls",
}


def stands_left(state: GameState, data: GameData) -> int:
    """Unfallen saves left in this fight (D-084); 0 without a `last_stand` Talent or outside a fight."""
    if kind(state, data) != "last_stand" or state.fight is None:
        return 0
    return max(0, int(params(state, data)["saves"]) - state.fight.stands_used)


def pays_from(state: GameState, data: GameData) -> str | None:
    """The pool an Iron Breath Talent may pay a mana cost from (D-084), else None."""
    if kind(state, data) != "pool_swap":
        return None
    return str(params(state, data)["pays_from"])


def pays_in(state: GameState, data: GameData) -> str | None:
    """What a `price_swap` Talent pays a mana cost in, `hp` or `coin` (D-197), else None."""
    return str(params(state, data)["pays"]) if kind(state, data) == "price_swap" else None


def tolls_left(state: GameState, data: GameData) -> int:
    """Failed checks a `toll` Talent can still turn today (D-197)."""
    if kind(state, data) != "toll":
        return 0
    used = state.toll_used if state.toll_day == state.day else 0
    return max(0, int(params(state, data)["uses"]) - used)


def holds_left(state: GameState, data: GameData) -> int:
    """Spells a `held_spell` Talent can still hold before a full rest (D-197)."""
    if kind(state, data) != "held_spell":
        return 0
    return max(0, int(params(state, data)["spells"]) - state.spells_held)


def gift_left(state: GameState, data: GameData) -> int:
    """Odd Gift uses left today (D-079); 0 without an `innate` Talent."""
    if kind(state, data) != "innate":
        return 0
    used = state.gift_used if state.gift_day == state.day else 0
    return max(0, int(params(state, data)["uses"]) - used)


def _and(items: Sequence[int | str], word: str = "and") -> str:
    words = [str(i) for i in items]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + f" {word} " + words[-1]


def next_facet(state: GameState, data: GameData) -> str | None:
    """The next growth step, for the Character tab: "At Tier 2: ..."."""
    chosen = talent(state, data)
    if chosen is None or not _grows(state, data):
        return None
    if state.level == 0 and not state.unwritten:  # Crossings bring facets (D-119).
        return None
    upcoming = [t for t in range(max(2, state.tier + 1), 8) if t not in state.talent_facets]
    if not upcoming:
        return None
    tier = upcoming[0]
    state.talent_facets.append(tier)
    try:
        return f"At Tier {tier}: {rule(chosen.kind, params(state, data))}"
    finally:
        state.talent_facets.remove(tier)


# Kinds called on with a move, and their act (MP3.S13, D-207).
CALLED = {
    "join_again": "again",
    "own_heal": "heal",
    "all_or_nothing": "all",
    "two_at_once": "two",
    "battle_medic": "medic",  # These five: `engine/adapted_talents.py` (D-216).
    "cutting_words": "insult",
    "push_luck": "push",
    "make_weakness": "weaken",
    "small_companion": "pet",
    "moving_spark": "spark",  # `engine/mix_talents.py`.
}


def act_of(state: GameState, data: GameData) -> str | None:
    now = kind(state, data)
    if now is None:
        return None
    if now == "held_spell":
        return "release"  # Called on like a `once`, while a spell is held.
    if now in CALLED:
        return CALLED[now]
    return str(params(state, data)["act"]) if now == "once" else None


def uses_left(state: GameState, data: GameData) -> int:
    """How often the Talent can still be called on in this fight."""
    if state.fight is None or act_of(state, data) is None:
        return 0
    if kind(state, data) == "held_spell":
        return int(state.held_spell is not None)
    if kind(state, data) in ("own_heal", "all_or_nothing", "push_luck"):
        return 1  # On any attack it can ride.
    return max(0, int(params(state, data)["uses"]) - state.fight.talent_uses)


def _called_now(state: GameState, chosen: Talent) -> bool:
    return chosen.kind in ("once", "held_spell", *CALLED) and state.fight is not None


def _now(state: GameState, data: GameData) -> str:
    """What the Talent is doing at this moment, after its rule on the sheet."""
    if state.guest is not None:
        names = [s.name for s in data.skills if s.id in state.guest_skills]
        spells = f" ({_and(names)})" if names else ""
        return f" Visiting now: {data.affinities.label(state.guest)}{spells}."
    if state.guest_skills and kind(state, data) == "morning_gift":
        return f" Lent now: {_and([s.name for s in data.skills if s.id in state.guest_skills])}."
    if kind(state, data) == "befriend":
        return _friend_now(state)
    kept = next((t.name for t in data.own_things if t.id == state.own_kept), None)
    if kept is not None and kind(state, data) == "own_carry":
        return f" Kept for the next fight: {kept}."
    if state.own_early and kind(state, data) == "own_early":
        return " Ready for your next roll." if state.own_early == "armed" else " Used until your next fight."
    from pantheon.engine import adapted_talents, legend_fights, mix_talents  # They import this module.

    if noted := adapted_talents.now(state, data) or mix_talents.now(state, data):
        return noted

    if said := legend_fights.now(state, data):
        return said
    spell = row_of(data.skills, state.held_spell)
    held = state.held_spell if spell is None else spell.name
    from pantheon.engine import legend_rolls  # It reads the skills' rules, which read this module.

    if kept_luck := legend_rolls.now(state, data):
        return kept_luck
    return f" Held now: {held}." if held else talent_limits.now(state, params(state, data))


def _friend_now(state: GameState) -> str:
    """Foes Become Friends (D-207): who stands with the character now, or will in the next fight."""
    fight = state.fight
    if fight is not None and fight.friend is not None and fight.friend_blows:
        return f" With you now: {fight.friend}."
    return f" In your next fight: {state.friend}." if state.friend else ""


def summary(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The screen's `talent`: name, rarity, rule, the Talent it came from and the next growth step."""
    chosen = talent(state, data)
    if chosen is None:
        return None
    now = _now(state, data)
    return {
        "id": chosen.id,
        "name": state.talent_name or chosen.name,
        "named": state.talent_name is not None,
        "base": chosen.name,
        "rarity": chosen.rarity.capitalize(),
        "rule": rule(chosen.kind, params(state, data)) + now,
        "now": now.strip(),
        "next": next_facet(state, data),
        **({"fight_uses": uses_left(state, data)} if _called_now(state, chosen) else {}),
    }
