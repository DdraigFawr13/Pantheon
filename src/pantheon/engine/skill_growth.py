"""Skills that grow the way they are used (MF18.S7b, D-258; docs/specs/skill-growth.md).

A skill's successful uses bring it a growth, and the player picks one of up to three ways it can grow. Two of
them come from what they did with the skill (`note`), and one is drawn. A way is a row of
`world/data/skill_growth.yaml`. A skill is offered only ways written for it alone (`skill`, D-325,
docs/specs/true-growth.md; rules in `engine/own/skill_ways.py`), and waits while it has none. This module
makes the offers and takes the answers. What a way does in a fight is asked here by the code that prices,
sizes and lands a move:

- `row` changes the skill itself: its name, its wait and its price. `traits.skill_data` goes through it.
- `check` and `used` take what the player says with the move (`FightMove.grown`); it stands on the fight as
  `Fight.way_use` until the exchange ends, so previews and the commit read the same.
- `percent` is the size of its attack, and `has` asks for the ways that work by themselves.

The ways that many skills shared, and the one of each affinity (MF18.S7e, rules in `engine/own/ways.py`), are
offered no more. They still work for a skill that has one, until the player trades it, and Rewrite It still
gives the shared ones to a skill that has none of its own (`shared`).
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from pantheon.engine import own_paths, techniques
from pantheon.engine.checks import adds
from pantheon.engine.state import STRONGER, GameState, GrownSkill, GrowthOffer, WayUse, apply_event, own_copy
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, SkillGrowth, Way

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

SPLIT, AFTER_BLOCK, CARRY, SPARE = "split", "after_block", "carry", "spare"
HALF, STRIKE_BACK, MIX, SOONER = "half", "strike_back", "mix", "sooner"
TWO, UNSEEN, QUICK, BIGGER, ALL_DAY = "two", "unseen", "quick", "bigger", "all_day"  # Outside fights too.
BREATH, RESERVE, FIELD = "catch_breath", "reserve", "fieldwork"  # The last growth's, until D-325.
TIE = "tie_two_skills"  # Binding's own way: an option names the other skill, `tie_two_skills:<id>`.
REWRITE, FORGET = "rewrite", "forget"  # `GrowthOffer.ask`: what an affinity's own way asks (MF18.S7e).
KEEP = "keep"  # The answer that leaves things as they are: a level of Insight, or what a way asks.
ATTACKS, BLOCKS = ("bolt", "strike"), ("ward", "guard", "wall")
HEAVY = "heavy"
# What a small attack still does besides its damage: its marks, and what its damage is made of.
SMALL_KEEPS = frozenset({"condition", "extra_hit", "ignore_guard", "chain", "spread", "story"})
STREAM = "growth"
PLACES = ("scout", "cross")  # A cast for one of these is always used on a place.
# What the rows of a skill's own ways may count besides what the shared ones do (`Way.deed`, D-325).
HEAVY_NEAR, BLOCKING_NEAR, AGAIN = "heavy_near", "blocking_near", "again"
UNHURT, FULL_POOL, OUTSIDE = "unhurt", "full_pool", "outside"
PERSON, ENDURE = "person", "endure"  # A cast outside a fight on somebody known, and one for this purpose.

TEXT = (
    "Your skills now grow the way you use them. After {first} successful uses of a skill, and again after "
    "{second}, you choose one of up to three ways for it to grow. This takes the place of Insight. Every use "
    "you have made counts.{kept}"
)
KEPT = (
    " The Insight you have stays, as a growth called Stronger. You can trade each level once for another "
    "way: {skills}."
)


class GrownUse(BaseModel):
    """How a skill that has grown is used this time. Each part needs the way of growing named beside it."""

    model_config = ConfigDict(extra="ignore")

    split: str | None = Field(
        default=None, description="Split It: the id of the second foe the skill is aimed at."
    )
    small: bool = Field(
        default=False,
        description="Half Price: true for the small version, at half the price. A small block also needs "
        "target, the one foe whose attack it stops.",
    )
    spare: bool = Field(
        default=False, description="Stop Short: true to leave the target alive if this would beat it."
    )
    counts_as: str | None = Field(
        default=None, description="Mix In: which of the skill's two affinities it counts as this time."
    )
    quick: bool = Field(
        default=False,
        description="Quick Trick: true with move trick, once a fight for each skill: the player still makes "
        "their move this turn, and the foes attack after it.",
    )
    says: dict[str, str] = Field(
        default_factory=dict,
        description="For the skills that `grown_skills` lists with `says`: the skill's id, and one of the "
        "words listed there. A foe's id may stand after the word, or alone, to say which foe. Words of a "
        "skill go with the move that uses it; those listed under `any_move` go with any move.",
    )


# What a skill is --------------------------------------------------------------------------------------------


def grown(state: GameState, skill_id: str) -> GrownSkill:
    """How this skill has grown, to read."""
    return state.skill_growth.get(skill_id) or GrownSkill()


def has(state: GameState, skill: Skill | None, way: str) -> bool:
    return skill is not None and skill.id in state.skill_growth and way in state.skill_growth[skill.id].now


_ROWS: dict[tuple[str, str | None, int], tuple[Skill, Skill]] = {}


def row(state: GameState, data: GameData, skill: Skill) -> Skill:
    """The skill's row as it has grown: the player's name for it, and Sooner's wait and price."""
    mine = state.skill_growth.get(skill.id)
    if mine is None or data.skill_growth is None:
        return skill
    more = data.skill_growth.way(SOONER).percent if SOONER in mine.now else 100
    if mine.name is None and more == 100:
        return skill
    key = (skill.id, mine.name, more)
    kept = _ROWS.get(key)
    if kept is None or kept[0] is not skill:
        changed: dict[str, Any] = {"name": mine.name or skill.name}
        if more != 100:
            changed |= {"cooldown": max(1, skill.cooldown - 1), "cost": math.ceil(skill.cost * more / 100)}
        if len(_ROWS) > 256:
            _ROWS.clear()
        kept = _ROWS[key] = (skill, skill.model_copy(update=changed))
    return kept[1]


# Which ways fit it ------------------------------------------------------------------------------------------


def _attack(state: GameState, data: GameData, skill: Skill) -> bool:
    return skill.form in ATTACKS and not own_paths.no_hit(data, skill)


def _block(state: GameState, data: GameData, skill: Skill) -> bool:
    return skill.form in BLOCKS and not own_paths.no_block(data, skill)


def _hold(state: GameState, data: GameData, skill: Skill) -> bool:
    """A hold of one turn has no turn to give up for a second foe."""
    return skill.form == "bind" and hold_turns(state, data, skill) > 1


def hold_turns(state: GameState, data: GameData, skill: Skill) -> int:
    from pantheon.engine.effects import active, exiling
    from pantheon.engine.magic import size_of

    away = exiling(active(state, data, skill))
    return int(
        away.params["exchanges"]
        if away is not None
        else size_of(state, data, skill.id)["condition_exchanges"]
    )


def _waits(state: GameState, data: GameData, skill: Skill) -> bool:
    return skill.cooldown > 1 and skill.cost > 0


def _not_attack(state: GameState, data: GameData, skill: Skill) -> bool:
    """An attack that does no damage of its own may open the way for a move as well as a cast can (D-268)."""
    return not _attack(state, data, skill)


def _heard(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whatever a foe could notice: a block is met by the blow it stops, and some skills are quiet already."""
    return skill.form not in BLOCKS and not own_paths.quiet(data, skill)


def _shares(state: GameState, data: GameData, skill: Skill) -> bool:
    """It could do for a companion what it does for the character, and its text names none yet."""
    return skill.form in data.ally_skills.two and skill.id not in data.ally_skills.skills


def _outside(state: GameState, data: GameData, skill: Skill) -> bool:
    return skill.form in ("shape", "sense")


def _lasts(state: GameState, data: GameData, skill: Skill) -> bool:
    return skill.form in ("ward", "wall")


def _numbers(state: GameState, data: GameData, skill: Skill) -> bool:
    from pantheon.engine.magic import insight_counts

    return insight_counts(data, skill)


def _mixes(state: GameState, data: GameData, skill: Skill) -> bool:
    """Weakness and resistance change what an attack takes off a foe, and nothing about a hold."""
    return _attack(state, data, skill) and skill.affinity is not None and bool(others(state, data, skill))


FITS: dict[str, Callable[[GameState, GameData, Skill], bool]] = {
    "attack": _attack,
    "block": _block,
    "hold": _hold,
    "waits": _waits,
    "mix": _mixes,
    "shares": _shares,
    "not_block": _heard,
    "not_attack": _not_attack,
    "outside": _outside,
    "lasts": _lasts,
}


def others(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """The character's affinities that Mix In could add to this skill, and that change what some foe loses."""
    mine = [a for a, rank in state.affinities.items() if rank > 0 and a not in skill.affinities]
    return [a for a in mine if _tells(data, skill, a)]


def _tells(data: GameData, skill: Skill, affinity: str) -> bool:
    """Whether a foe can lose more to this affinity than to the skill's own (D-317): one that is weak to it,
    that resists the skill's own, or whose condition it sets off. A few affinities have none of these."""
    table = data.elements
    if table is None:
        return False
    rows = table.affinities.values()
    weak = any(affinity in r.weak_to and not {*skill.affinities} & {*r.weak_to} for r in rows)
    resisted = any({*skill.affinities} <= {*r.resists} and affinity not in r.resists for r in rows)
    return weak or resisted or any(p.affinity == affinity for p in table.pairs)


def _canon(state: GameState, data: GameData, skill_id: str) -> Skill | None:
    """The skill's row before anything grew on it."""
    from pantheon.engine.traits import plain_skill

    return plain_skill(state, data, skill_id)


def fitting(state: GameState, data: GameData, skill: Skill) -> list[Way]:
    """The ways this skill can still grow, in the order of the table: those written for it alone, true to what
    it is for (D-317). None: it waits until they are written (D-325)."""
    table = data.skill_growth
    if table is None or skill.pool is None or skill.form is None or waits(state, data, skill):
        return []
    mine = grown(state, skill.id).ways
    return [w for w in own_rows(table, skill) if w.id not in mine]


def shared(state: GameState, data: GameData, skill: Skill) -> list[Way]:
    """The ways that many skills once shared, as far as they fit this one and it has not grown them. Only
    Rewrite It still gives them."""
    table = data.skill_growth
    if table is None or skill.pool is None or skill.form is None:
        return []
    mine = grown(state, skill.id).ways
    rows = [w for w in table.rows if w.skill is None and w.affinity is None and not w.again and not w.late]
    return [w for w in rows if w.id not in mine and fits(state, data, skill, w)]


def own_rows(table: SkillGrowth, skill: Skill) -> list[Way]:
    """The ways that belong to this skill alone (`own/skill_ways.py`); none for most skills."""
    return [w for w in table.rows if w.skill == skill.id]


def fits(state: GameState, data: GameData, skill: Skill, way: Way) -> bool:
    """Whether a shared way does anything for this skill."""
    return any(FITS[f](state, data, skill) for f in way.fits)


# The offer --------------------------------------------------------------------------------------------------


def earned(state: GameState, table: SkillGrowth, skill_id: str) -> int:
    """How many growths its successful uses have brought it."""
    open_now = table.uses if state.tier >= table.last_from_tier else table.uses[:-1]
    return sum(state.skill_clean_uses.get(skill_id, 0) >= n for n in open_now)


def _next(state: GameState, data: GameData) -> tuple[Skill, int, list[Way], bool] | None:
    """The first skill owed a growth: which one it is, what fits, and whether it is a trade of old Insight.
    One without ways of its own waits, and its uses go on counting (D-325)."""
    table = data.skill_growth
    if table is None or state.fight is not None or state.growth_offer is not None or state.old_growth:
        return None
    if state.way_asks:  # These come first (MF18.S7e).
        return None
    for skill_id in state.skills:
        mine = grown(state, skill_id)
        trade = mine.trades > 0
        if not trade and len(mine.ways) >= earned(state, table, skill_id):
            continue
        skill = _canon(state, data, skill_id)
        ways = fitting(state, data, skill) if skill is not None else []
        if skill is not None and len(ways) >= table.least:
            growth = mine.ways.count(STRONGER) - mine.trades + 1 if trade else len(mine.ways) + 1
            return skill, growth, ways, trade
    return None


def _old_way(state: GameState, data: GameData) -> tuple[Skill, str, list[Way]] | None:
    """The first way from before D-325 that may be traded for one of the skill's own, which has them now: the
    skill, the way, and all it could be traded for. Each is asked about once."""
    table = data.skill_growth
    if table is None or state.fight is not None or state.old_growth:
        return None
    for skill_id in state.skill_growth:
        mine = grown(state, skill_id)
        old = next((w for w in mine.ways if w not in mine.kept and table.way(w).skill is None), None)
        if old is None or mine.trades > 0 or skill_id not in state.skills:  # Old Insight has its own trade.
            continue
        skill = _canon(state, data, skill_id)
        ways = fitting(state, data, skill) if skill is not None else []
        if skill is not None and ways:
            return skill, old, ways
    return None


def stale(state: GameState, data: GameData) -> bool:
    """Whether the open choice was made by older rules (D-325): it names a way that is offered no more, or it
    asks about a way that may be traded first."""
    open_, table = state.growth_offer, data.skill_growth
    if open_ is None or table is None:
        return False
    if open_.ask:
        found = _old_way(state, data)
        return found is not None and found[0].id == open_.skill
    return any(table.way(o.partition(":")[0]).skill != open_.skill for o in open_.options)


def due(state: GameState, data: GameData) -> bool:
    """Whether something is to be said or offered before the next turn."""
    told = state.old_growth and state.fight is None and data.skill_growth is not None
    if told or (state.fight is None and stale(state, data)):
        return True
    if state.growth_offer is not None:
        return False
    asks = bool(state.way_asks) and state.fight is None
    return asks or _old_way(state, data) is not None or _next(state, data) is not None


def offer(sim: Simulation) -> None:
    """The news for a game from before D-258, once, then the next choice: one at a time, never in a fight."""
    _tell(sim)
    if sim.state.growth_offer is not None and sim.state.fight is None and stale(sim.state, sim.rules.data):
        sim.emit("growth_withdrawn", {"skill": sim.state.growth_offer.skill})
    _offer_trade(sim)
    _ask(sim)
    found = _next(sim.state, sim.rules.data)
    if found is None:
        return
    skill, growth, ways, trade = found
    table = sim.rules.data.skill_growth
    assert table is not None
    done = _deeds(sim.state, skill, ways)
    by_deed = sorted((w for w in ways if done.get(w.id)), key=lambda w: -done[w.id])[: table.ways - 1]
    picked, left = list(by_deed), [w for w in ways if w not in by_deed]
    while left and len(picked) < table.ways:
        picked.append(left.pop(sim.rng.roll(STREAM, len(left)) - 1))
    did = {w.id: done[w.id] for w in by_deed}
    sim.emit(
        "growth_offered",
        {
            "skill": skill.id,
            "growth": growth,
            "options": [w.id for w in picked],
            **({"did": did} if did else {}),
            **({"trade": True} if trade else {}),
        },
    )


def _offer_trade(sim: Simulation) -> None:
    """A way from before D-325 for one of the skill's own: all of these, as nothing is drawn for it."""
    found = _old_way(sim.state, sim.rules.data) if sim.state.growth_offer is None else None
    if found is None:
        return
    skill, old, ways = found
    growth = grown(sim.state, skill.id).ways.index(old) + 1
    options = [w.id for w in ways]
    sim.emit("growth_offered", {"skill": skill.id, "growth": growth, "options": options, "old": old})


def _deeds(state: GameState, skill: Skill, ways: list[Way]) -> dict[str, int]:
    """What was done with the skill that each of these ways asks for, by way. Until D-317 a last foe brought
    down counted for Carry Through, where no other foe stood to take the damage; a skill never used with two
    foes standing has only such."""
    done = dict(state.skill_deeds.get(skill.id, {}))
    if not done.get(SPLIT):
        done.pop(CARRY, None)
    return {w.id: n for w in ways if (n := done.get(w.deed or w.id))}


def _options(state: GameState, data: GameData, skill: Skill, way: Way) -> list[str]:
    return [f"{MIX}:{a}" for a in others(state, data, skill)] if way.id == MIX else [way.id]


def _ask(sim: Simulation) -> None:
    """What an affinity's own way asks of the player, once no fight is on (MF18.S7e)."""
    state, data = sim.state, sim.rules.data
    while state.way_asks and state.fight is None and state.growth_offer is None and not state.old_growth:
        skill_id, ask = state.way_asks[0]["skill"], state.way_asks[0]["ask"]
        options = rewrites(state, data, skill_id) if ask == REWRITE else _forgets(state, data, skill_id)
        if not options:
            sim.emit("way_answered", {"skill": skill_id, "ask": ask})
            continue
        growth = len(grown(state, skill_id).ways)
        sim.emit("growth_offered", {"skill": skill_id, "growth": growth, "options": options, "ask": ask})


def standing_offer(state: GameState, data: GameData) -> GrowthOffer | None:
    """The open choice. What Rewrite It asks follows the rules of today, as one may stand open while its skill
    gains ways of its own (D-317)."""
    open_ = state.growth_offer
    if open_ is None or open_.ask != REWRITE:
        return open_
    return open_.model_copy(update={"options": rewrites(state, data, open_.skill) or open_.options})


def rewrites(state: GameState, data: GameData, skill_id: str) -> list[str]:
    """What Rewrite It can give this skill, of what it hasn't grown for good: its own ways where it has some
    (D-317), or else the shared ways that fit, until it has some (D-325)."""
    skill, table = _canon(state, data, skill_id), data.skill_growth
    if skill is None or table is None or skill_id not in state.skills:
        return []
    found = (shared if waits(state, data, skill) else fitting)(state, data, skill)
    return [o for w in found for o in _options(state, data, skill, w)]


def _forgets(state: GameState, data: GameData, skill_id: str) -> list[str]:
    from pantheon.engine.own import ways

    known, waits = ways.blood_kinds(state, data, skill_id)
    return list(known) if waits else []


def _tell(sim: Simulation) -> None:
    state, data, table = sim.state, sim.rules.data, sim.rules.data.skill_growth
    if table is None or not state.old_growth or state.fight is not None:
        return
    kept, quiet = {}, []
    for skill_id, level in state.insight.items():
        skill = _canon(state, data, skill_id)
        if skill is not None and _numbers(state, data, skill):
            kept[skill_id] = level
        else:
            quiet.append(skill_id)
    names = [skill.name for i in kept if (skill := _canon(state, data, i)) is not None]
    text = TEXT.format(
        first=table.uses[0],
        second=table.uses[1],
        kept=KEPT.format(skills=", ".join(names)) if names else "",
    )
    sim.emit("growth_told", {"text": text, "kept": kept, "quiet": quiet})


def choose(sim: Simulation, choice: str) -> None:
    """A player command: how the skill on offer grows, for good. A level of Insight, or a way from before
    D-325, may stay as it is."""
    open_ = standing_offer(sim.state, sim.rules.data)
    if open_ is None:
        raise Rejected("no skill is waiting to grow")
    if sim.state.fight is not None:
        raise Rejected("a skill grows between fights")
    if not open_.ask and stale(sim.state, sim.rules.data):
        raise Rejected("the ways this skill can grow have changed, so its choice is made again first")
    choice = choice.strip().lower()
    options = [*open_.options, *([KEEP] if open_.trade or open_.ask or open_.old else [])]
    if choice not in options:
        raise Rejected(f"choose one of {', '.join(options)}")
    if open_.ask:
        _answer(sim, open_, choice)
        offer(sim)
        return
    sim.emit(
        "growth_chosen",
        {
            "skill": open_.skill,
            "way": (open_.old or STRONGER) if choice == KEEP else choice,
            **({"trade": True} if open_.trade else {}),
            **({"kept": True} if open_.trade and choice == KEEP else {}),
            **({"old": open_.old} if open_.old else {}),
        },
    )
    offer(sim)


def _answer(sim: Simulation, asked: GrowthOffer, choice: str) -> None:
    """The player's answer to what an affinity's own way asked."""
    from pantheon.engine.own import ways

    if asked.ask == FORGET:
        ways.forget(sim, asked.skill, choice)
    rewritten = {"rewritten": choice} if asked.ask == REWRITE and choice != KEEP else {}
    sim.emit("way_answered", {"skill": asked.skill, "ask": asked.ask, **rewritten})


# Its name ---------------------------------------------------------------------------------------------------


def nameable(state: GameState, data: GameData) -> list[str]:
    """The skills held that have grown enough to carry a name of the player's, and have none."""
    table = data.skill_growth
    if table is None:
        return []
    return [
        s for s in state.skills if (g := grown(state, s)).name is None and len(g.ways) >= table.name_after
    ]


def name_skill(sim: Simulation, said: str) -> None:
    """A player command: `<skill id>: <name>`, or the name alone for the first skill that may have one."""
    from pantheon.engine.improve import checked_name
    from pantheon.engine.traits import known_skills

    state, data = sim.state, sim.rules.data
    skill_id, colon, name = said.partition(":")
    skill_id = skill_id.strip().lower() if colon else next(iter(nameable(state, data)), "")
    name = name if colon else said
    table = data.skill_growth
    if table is None or skill_id not in state.skills or len(grown(state, skill_id).ways) < table.name_after:
        raise Rejected("a skill can have a name of yours once it has grown twice")
    name = checked_name(name, name, "a skill's")
    taken = {s.name.casefold() for i, s in known_skills(state, data).items() if i != skill_id}
    if name.casefold() in taken:
        raise Rejected(f"another skill is called {name}")
    sim.emit("skill_named", {"skill": skill_id, "name": name})


# What the player sees ---------------------------------------------------------------------------------------


def way_name(data: GameData, option: str) -> str:
    """A way as an offer names it: `Mix In: Frost`."""
    assert data.skill_growth is not None
    way, _, affinity = option.partition(":")
    name = data.skill_growth.way(way).name
    if way == TIE and affinity:
        other = next((s.name for s in data.skills if s.id == affinity), affinity)
        return f"{name}: {other}"
    return f"{name}: {data.affinities.label(affinity)}" if affinity else name


def way_text(data: GameData, option: str, skill: Skill | None = None) -> str:
    """What a way does. Some say it differently for each form of skill, so `skill` is the one that grows. An
    affinity's own way has two sides, and says the one for fights only for a skill it does something for."""
    assert data.skill_growth is not None
    way, _, affinity = option.partition(":")
    found = data.skill_growth.way(way)
    text = found.by_form.get(skill.form or "", found.text) if skill is not None else found.text
    if found.affinity is not None or found.skill is not None:
        sides = [text] if skill is None or in_fights(data, skill, found) else []
        text = " ".join([*sides, f"Outside a fight: {found.outside}" if sides else found.outside])
    gaps = {
        "percent": found.percent,
        "more": found.percent - 100,
        "affinity": data.affinities.label(affinity) if affinity and way != TIE else "",
    }
    shown = {k: adds(-n if k == "fewer" else n) for k, n in found.params.items() if k in ("chances", "fewer")}
    return text.format(**{**gaps, **found.params, **shown})  # Those two add to a roll (D-259).


def in_fights(data: GameData, skill: Skill, way: Way) -> bool:
    """Whether an affinity's own way does anything for this skill in a fight: every skill can be used outside
    one, so no way is left without a side."""
    from pantheon.engine.effects import is_step

    fights = skill.form != "shape"  # The one form that works only outside fights.
    kinds = {
        "fights": fights,
        "can_fail": fights and not is_step(data, skill),  # A step always works.
        "attack": skill.form in ATTACKS and not own_paths.no_hit(data, skill),
        "block": skill.form in BLOCKS and not own_paths.no_block(data, skill),
    }
    return any(kinds[f] for f in way.fits)


def ways_of(state: GameState, skill_id: str) -> list[str]:
    """How a skill has grown, as `way_name` and `way_text` read it."""
    mine = grown(state, skill_id)
    more = {MIX: mine.mix, TIE: mine.tied}
    found = [f"{w}:{more[w]}" if more.get(w) else w for w in mine.ways]
    return [*found, *([mine.rewritten] if mine.rewritten and mine.now != mine.ways else [])]


def mixes(state: GameState, skill_id: str) -> list[str]:
    """The affinities that Mix In added to it, for good or as Rewrite It has it now."""
    mine = grown(state, skill_id)
    way, _, affinity = (mine.rewritten or "").partition(":")
    return [*([mine.mix] if mine.mix else []), *([affinity] if way == MIX and affinity != mine.mix else [])]


def why(data: GameData, offered: GrowthOffer, option: str) -> str:
    """What the player did that puts this way on offer, and how often; empty for one that was drawn."""
    assert data.skill_growth is not None
    way = option.partition(":")[0]
    times = offered.did.get(way, 0)
    said = data.skill_growth.way(way).did
    if not times or not said:
        return ""
    fights = way in (SPARE, MIX)  # Counted by the fight, not by the use.
    return f"You {said}, {times} {'fight' if fights else 'time'}{'s' if times > 1 else ''}."


def waits(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether a skill that grows has no ways of its own yet, so that its growth waits for them (D-325). Their
    rules run on the affinity rules alone, so on the class rules every skill waits."""
    from pantheon.engine import affinity

    table = data.skill_growth
    if table is None or skill.pool is None or skill.form is None:
        return False
    return not affinity.on(state) or not own_rows(table, skill)


def progress(state: GameState, data: GameData, skill: Skill) -> tuple[int, int] | None:
    """Its successful uses, and how many bring the next growth; None where none is to come now. They count
    for a skill that waits for its ways too (`waits`)."""
    table = data.skill_growth
    if table is None or skill.pool is None or skill.form is None or skill.id not in state.skills:
        return None
    open_now = table.uses if state.tier >= table.last_from_tier else table.uses[:-1]
    ways = len(grown(state, skill.id).ways)
    taken = ways if waits(state, data, skill) else max(ways, earned(state, table, skill.id))
    if taken >= len(open_now):
        return None
    return state.skill_clean_uses.get(skill.id, 0), open_now[taken]


# Used in a fight --------------------------------------------------------------------------------------------


def _asked(args: FightMove) -> WayUse | None:
    """What is said of the skill in use itself, without the words for affinities' own ways."""
    said = args.grown
    if said is None or not (said.split or said.small or said.spare or said.counts_as):
        return None
    counts_as = said.counts_as.lower() if said.counts_as else None
    return WayUse(
        skill=(args.skill or "").lower(),
        split=said.split,
        small=said.small,
        spare=said.spare,
        counts_as=counts_as,
    )


def check(state: GameState, data: GameData, args: FightMove) -> WayUse | None:
    """What the player says about a grown skill with this move, or Rejected, before anything is paid."""
    from pantheon.engine.own import ways

    if is_quick(args):
        _check_quick(state, data, args)
    says = ways.check(state, data, args)
    use = _check_use(state, data, args)
    if not says:
        return use
    skill = _canon(state, data, (args.skill or "").lower())
    use = use or WayUse(skill=skill.id if skill is not None else "")
    return use.model_copy(
        update={"says": says, "only_blocks": ways.only_blocks(state, data, skill, says) and not use.small}
    )


def _check_use(state: GameState, data: GameData, args: FightMove) -> WayUse | None:
    use = _asked(args)
    if use is None:
        return None
    skill = _canon(state, data, use.skill)
    if skill is None or use.skill not in state.skills:
        raise Rejected("grown goes with a skill on the sheet that has grown")
    if args.long is not None or args.trick is not None or args.move not in ("attack", "guard", "cast"):
        raise Rejected("grown goes with a skill's own attack, block or hold, not a trick or a two-turn spell")
    asked = ((SPLIT, use.split), (HALF, use.small), (SPARE, use.spare), (MIX, use.counts_as))
    assert data.skill_growth is not None
    if _by_talent(state, data, args):
        raise Rejected("grown goes with a skill that is paid for now, in its own form")
    for way, wanted in asked:
        if wanted and not has(state, skill, way):
            raise Rejected(f"{skill.name} has not grown that way: it needs {data.skill_growth.way(way).name}")
    fight = state.fight
    assert fight is not None
    if use.split is not None:
        near = [f.id for f in fight.others(args.target)]
        if use.split not in near:
            raise Rejected(f"grown.split names a second foe within reach: {near}")
    if use.small and args.weave:
        raise Rejected("a small version takes no weave")
    if use.small and skill.form in BLOCKS and args.target not in [f.id for f in fight.standing]:
        raise Rejected("a small block needs target: the one foe whose attack it stops")
    if use.spare:
        from pantheon.engine.settle import last_guardian

        if last_guardian(state, data):
            raise Rejected("the rift's last guardian cannot be spared; it must be beaten")
    mine = [*skill.affinities, *mixes(state, skill.id)]
    if use.counts_as is not None and use.counts_as not in mine:
        raise Rejected(f"{skill.name} counts as one of {mine}")
    return use


def is_quick(args: FightMove) -> bool:
    """Whether this is a Quick Trick. It stands on no fight, as nothing about the skill itself changes."""
    return args.grown is not None and args.grown.quick


def _check_quick(state: GameState, data: GameData, args: FightMove) -> None:
    skill, fight = _canon(state, data, (args.skill or "").lower()), state.fight
    assert data.skill_growth is not None
    name = data.skill_growth.way(QUICK).name
    if args.trick is None:
        raise Rejected("grown.quick goes with move trick alone")
    if skill is None or not has(state, skill, QUICK):
        raise Rejected(f"grown.quick needs a skill that has grown {name}")
    if fight is not None and skill.id in fight.quick_tricks:
        raise Rejected(f"{skill.name} has done its {name} this fight")
    if fight is not None and fight.extra_move:
        raise Rejected(f"this is the turn's last move already, so {name} would bring no other")


def quiet(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether no foe notices an attack with it: by the skill's own rule, or because it has grown Unseen."""
    return own_paths.quiet(data, skill) or has(state, skill, UNSEEN)


def _by_talent(state: GameState, data: GameData, args: FightMove) -> bool:
    """Whether the Talent called on lets the skill go for free, or in another form."""
    from pantheon.engine import talent_moves, talents

    held = talents.called(state, data, args)
    act = talents.act_of(held) if held is not None else None
    return act in talent_moves.ON_TOP or act == "swap"


def _said(use: WayUse | None) -> dict[str, Any]:
    return use.model_dump(exclude_defaults=True) if use is not None else {}


def using(state: GameState, data: GameData, args: FightMove) -> GameState:
    """The state as this move finds it: the way its skill is used stands on the fight. A copy, for a preview;
    the move itself has put it there already (`used`)."""
    if state.fight is None or (args.grown is None and state.fight.way_use is None):
        return state
    use = check(state, data, args)
    if use == state.fight.way_use:
        return state
    state = own_copy(state)
    apply_event(state, "way_used", _said(use))
    return state


_SAY = {SPLIT: "split", HALF: "small", SPARE: "spare", QUICK: "quick"}
_LINK = re.compile(r"\[\[[^|\]]*\|([^\]]*)\]\]")


def told(state: GameState, data: GameData) -> dict[str, dict[str, Any]]:
    """What the narrator is told of grown skills: the ways that work by the player's word, as `GrownUse` names
    them, `lasts` of a `cast`, the ones that work by themselves, and the player's own name for the skill."""
    from pantheon.engine import evolutions
    from pantheon.engine.own import ways as own_ways

    if data.skill_growth is None:
        return {}
    found: dict[str, dict[str, Any]] = {}
    for skill_id in state.skills:
        mine, skill = grown(state, skill_id), _canon(state, data, skill_id)
        evolved = [e.name for e in evolutions.of_skill(state, data, skill_id)]  # No growth (D-327).
        if skill is None or not (mine.ways or evolved):
            continue
        said = [_SAY[w] for w in mine.now if w in _SAY]
        if MIX in mine.now:
            said.append(f"counts_as: {' or '.join([*skill.affinities, *mixes(state, skill_id)])}")
        every = [data.skill_growth.way(w) for w in dict.fromkeys(mine.now)]
        ways = [w for w in every if w.affinity is None]
        itself = [
            f"{w.name}: {_LINK.sub(r'\1', way_text(data, w.id, skill))}" if w.told else w.name
            for w in ways
            if w.id not in (*_SAY, MIX, ALL_DAY)
        ]
        trick = [techniques.text(t)] if (t := techniques.ready(state, data, skill_id)) else []
        found[skill_id] = {
            **({"called": mine.name} if mine.name else {}),
            **({"evolved": evolved} if evolved else {}),
            **({"grown": said} if said else {}),
            **({"cast": ["lasts"]} if ALL_DAY in mine.now else {}),
            **({"by_itself": [*itself, *trick]} if itself or trick else {}),
            **own_ways.told(state, data, skill_id),
        }
    return found


def used(sim: Simulation, args: FightMove) -> None:
    """The move begins: how its skill is used holds until the exchange ends, or the next move of the turn."""
    fight = sim.state.fight
    if fight is None or (args.grown is None and fight.way_use is None):
        return
    use = check(sim.state, sim.rules.data, args)
    if use != fight.way_use:
        sim.emit("way_used", _said(use))


def use_of(state: GameState, skill: Skill | None) -> WayUse | None:
    """How this skill is being used now, if the player said something about it."""
    use = state.fight.way_use if state.fight is not None else None
    return use if use is not None and skill is not None and use.skill == skill.id else None


def small(state: GameState, skill: Skill | None) -> bool:
    return skill is not None and state.fight is not None and state.fight.used_small(skill.id)


def price(state: GameState, data: GameData, skill: Skill, cost: int) -> int:
    """What its ways leave of a price, rounded up: of those that count now only the best (D-269)."""
    table = data.skill_growth
    if table is None or skill.id not in state.skill_growth:
        return cost
    fight, pool = state.fight, (state.mana, state.max_mana)
    if skill.pool == "stamina":
        pool = (state.stamina, state.max_stamina)
    counts = (
        (HALF, small(state, skill)),
        (BREATH, fight is not None and fight.blocked),
        (RESERVE, pool[0] * 4 <= pool[1]),
        (FIELD, fight is None),
    )
    least = min((table.way(w).percent for w, now in counts if now and has(state, skill, w)), default=100)
    return -(-cost * least // 100)


def percent(state: GameState, data: GameData, skill: Skill | None, split: bool = False) -> int:
    """How big each hit of this attack is, in percent of a plain one. `split`: on one of the two foes it is
    aimed at."""
    table = data.skill_growth
    if table is None or skill is None or skill.id not in state.skill_growth or state.fight is None:
        return 100
    size, use = 100, use_of(state, skill)
    if use is not None and use.small:
        size = size * table.way(HALF).percent // 100
    if state.fight.blocked and has(state, skill, AFTER_BLOCK):
        size = size * table.way(AFTER_BLOCK).percent // 100
    if split and use is not None and use.split:
        size = size * table.way(SPLIT).percent // 100
    return size


def part(size: int, percent_: int) -> int:
    return size if percent_ == 100 else math.ceil(size * percent_ / 100)


def weighs_as(state: GameState, skill: Skill | None, mine: list[str]) -> list[str]:
    """The affinities it counts as for what a foe is weak to or resists: the one the player said (Mix In)."""
    use = use_of(state, skill)
    return [use.counts_as] if use is not None and use.counts_as else mine


# What was done with it --------------------------------------------------------------------------------------


def counts(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether its uses count toward a growth: not one that is lent, wished for, or that never costs."""
    known = skill is not None and skill.pool is not None and skill.form is not None
    return known and data.skill_growth is not None and skill is not None and skill.id in state.skills


def deeds(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """What using this skill now would count as, seen before it is paid for."""
    from pantheon.engine.own.shadow import HIDDEN

    fight = state.fight
    if fight is None or skill is None or not counts(state, data, skill):
        return []
    have, most = (state.mana, state.max_mana) if skill.pool == "mana" else (state.stamina, state.max_stamina)
    wants = _wanted(data, skill)
    up = fight.ally is not None and fight.ally.hits_left > 0
    intents = {f.intent for f in fight.standing}
    aims = skill.form in ATTACKS or skill.form == "bind"
    hidden = fight.caught or bool(fight.own.get(HIDDEN))
    seen = (
        (SPLIT, aims and len(fight.standing) > 1),
        (AFTER_BLOCK, (skill.form in ATTACKS or AFTER_BLOCK in wants) and fight.blocked),
        (HALF, skill.form in (*ATTACKS, *BLOCKS) and have * 2 < most),
        (SOONER, skill.id in fight.rested),
        (TWO, up and (_shares(state, data, skill) or TWO in wants)),
        (UNSEEN, hidden and _heard(state, data, skill)),
    )
    more = (
        (HEAVY_NEAR, HEAVY in intents),
        (BLOCKING_NEAR, "guard" in intents),
        (AGAIN, skill.id in fight.clean_skills),
        (UNHURT, state.wounds == 0),
        (FULL_POOL, have * 10 >= most * 9),
    )
    return [way for way, done in seen if done] + [way for way, done in more if done and way in wants]


def _wanted(data: GameData, skill: Skill) -> set[str]:
    """What this skill's own ways count. Most skills have none."""
    table = data.skill_growth
    return {w.deed for w in own_rows(table, skill) if w.deed} if table is not None else set()


def note(sim: Simulation, skill: Skill | None, did: list[str], clean: bool) -> None:
    """A skill of a fight has been rolled: what it was used for, before its blow lands and may end it all."""
    state = sim.state
    if skill is None or not clean or state.fight is None or not counts(state, sim.rules.data, skill):
        return
    if did or skill.id not in state.fight.clean_skills:
        done = {"skill": skill.id, "did": dict.fromkeys(did, 1), "of": list(skill.affinities)}
        sim.emit("skill_deeds_noted", done)


def did(sim: Simulation, skill: Skill | None, way: str, times: int) -> None:
    """The skill has just done this: brought foes down, or stopped heavy attacks."""
    if times > 0 and skill is not None and counts(sim.state, sim.rules.data, skill):
        sim.emit("skill_deeds_noted", {"skill": skill.id, "did": {way: times}})


def brought_down(sim: Simulation, skill: Skill | None, dropped: int) -> None:
    """The skill has just brought so many foes down. It counts for Carry Through only where another foe stood
    to take what was left of the damage (D-317)."""
    assert sim.state.fight is not None
    if dropped > 1 or sim.state.fight.standing:
        did(sim, skill, CARRY, dropped)


def did_trick(sim: Simulation, skill: Skill | None, on_ground: bool) -> None:
    """A trick with this skill has worked (D-254). Changing the ground is a use on a place."""
    did(sim, skill, QUICK, 1)
    did(sim, skill, BIGGER, int(on_ground and skill is not None and skill.form in ("shape", "sense")))


def did_outside(sim: Simulation, skill: Skill, purpose: str, target: str) -> None:
    """A use outside a fight went well: what it counts as, and where it was, for the next one."""
    from pantheon.engine import companion, trust
    from pantheon.engine.own import ways

    state, data = sim.state, sim.rules.data
    if not counts(state, data, skill):
        return
    side, before = companion.beside(state), state.used_outside.get(skill.id)
    wants = _wanted(data, skill)
    known = {p.casefold() for p in (*(n for x in state.locations for n in (x.id, x.name)), state.place) if p}
    seen = (
        (
            TWO,
            side is not None
            and not companion.hurt(state, side.hurt_until)
            and (_shares(state, data, skill) or TWO in wants),
        ),
        (BIGGER, _outside(state, data, skill) and (purpose in PLACES or target.casefold() in known)),
        (ALL_DAY, before is not None and (before.day, before.place) == (state.day, state.place)),
        (OUTSIDE, OUTSIDE in wants),
        (PERSON, PERSON in wants and trust.find(state, target) is not None),
        (ENDURE, ENDURE in wants and purpose == ENDURE),
    )
    done = {way: 1 for way, is_so in seen if is_so}
    sim.emit("skill_deeds_noted", {"skill": skill.id, "did": done, "outside": True})
    ways.used_outside(sim, skill, target)  # MF18.S7e.


def before_fight(sim: Simulation, skill_id: str | None) -> None:
    """A fight begins, right after this skill was used well in the same place."""
    skill = _canon(sim.state, sim.rules.data, skill_id) if skill_id is not None else None
    if skill is not None and _heard(sim.state, sim.rules.data, skill):
        did(sim, skill, UNSEEN, 1)


def check_lasts(state: GameState, data: GameData, skill: Skill, purpose: str) -> None:
    """Whether `cast` with `lasts` may make this use hold until the next full rest."""
    assert data.skill_growth is not None
    name = data.skill_growth.way(ALL_DAY).name
    if not has(state, skill, ALL_DAY):
        raise Rejected(f"lasts needs a skill that has grown {name}; leave it out")
    if purpose in ("mend", "persuade"):
        raise Rejected(f"nothing of {purpose} can last; leave lasts out")


def talked(sim: Simulation) -> None:
    fight = sim.state.fight
    if fight is not None and not fight.talked and sim.rules.data.skill_growth is not None:
        sim.emit("foe_talked_to", {})


def outside(sim: Simulation, skill: Skill) -> dict[str, bool]:
    """What `skill_resolved` says of a use outside a fight: only so many of one skill count each day."""
    state, table = sim.state, sim.rules.data.skill_growth
    if table is None:
        return {}
    today = state.counted_today.get(skill.id, 0) if state.counted_day == state.day else 0
    return {"outside": True, **({"uncounted": True} if today >= table.a_day else {})}


# After a fight, with Stop Short -----------------------------------------------------------------------------


def owing(state: GameState) -> list[str]:
    """The foes left alive today who still owe one true answer."""
    return [s.name for s in state.spared if s.day == state.day]


def owes_answer(state: GameState, name: str) -> str | None:
    """The name of the spared foe who still owes one true answer today."""
    said = name.strip().casefold()
    return next((n for n in owing(state) if n.casefold() == said), None)
