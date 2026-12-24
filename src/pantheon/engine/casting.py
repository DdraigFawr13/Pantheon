"""Spells cast over two turns (docs/specs/casting-times.md, D-210, MF5.S1).

A skill with a `long` version may be begun on one turn and finished on a later one. `Fight.casting` holds the
spell that is building; `casting_begun`, `casting_held`, `casting_turned` and `casting_ended` move it.
`tools` decides what a move does to it, `combat` calls in where a moment comes, and `combat.land_long` is the
turn it lands. This module holds the rules and never rolls.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import affinity, companion, effects, own_paths, settle
from pantheon.engine.magic import apply_condition, has_effect
from pantheon.engine.own.parts import note
from pantheon.engine.state import BLOWN, RUSHES, Casting, Foe, GameState, Ground
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Long, LongPart, Skill

HOLDS = 2  # The turns a finished spell can be held, a failed finish counted.
HEAVY = "heavy"
_WHY = {  # What the Ledger says after the spell's name.
    "landed": "lands",
    "broken": "broken by a heavy blow",
    "dropped": "dropped",
    "faded": "held too long, and gone",
    "downed": "lost as you fall",
    "forgotten": "gone with the skill",
    "over": "the fight ended first",
    "cut": "cut short",
}
_NO_REFUND = ("landed", "cut")
_POOLS = {"mana": "mana", "stamina": "stamina", "hp": "HP"}  # What half of comes back, and its name.


def building(state: GameState) -> Casting | None:
    """The spell the character is casting, if any."""
    return state.fight.casting if state.fight is not None else None


def unseen(state: GameState) -> bool:
    """The first turn of an ambush: a long version lands at once, and uses the ambush up."""
    fight = state.fight
    return fight is not None and fight.ambush and not fight.opened and fight.exchange == 1


def ready(state: GameState, skill: Skill) -> bool:
    """Whether the skill has a long version that this fight has not used."""
    fight = state.fight
    learned = skill.long is not None and skill.id in state.skills
    return learned and (fight is None or skill.id not in fight.long_used)


def leaves_a_wall(data: GameData, skill: Skill) -> bool:
    """A long Wall stands one more turn, as a short one does, unless it answers blows: then they must come."""
    if skill.form != "wall" or skill.long is None:
        return False
    kinds = {e.kind for e in data.effects if e.id in skill.long.lands.effects}
    return not kinds & {"retaliate", "deflect"}


def comes_back(spell: Casting) -> str:
    """What giving it up gives back, or empty."""
    return f"{spell.cost // 2} {_POOLS[spell.pool]}" if spell.cost // 2 and spell.pool in _POOLS else ""


def holds_left(state: GameState) -> int:
    spell = building(state)
    return HOLDS - spell.held if spell is not None else 0


def cuts(state: GameState, skill: str | None, long: str | None) -> bool:
    """Whether a move is the short version of the spell that is building."""
    spell = building(state)
    return spell is not None and long is None and (skill or "").lower() == spell.skill


def check(state: GameState, skill: Skill | None, long: str) -> Long:
    """Refuse a `begin` or a `finish` that cannot be, from state alone (GAME-02)."""
    fight, spell = state.fight, building(state)
    assert fight is not None
    if skill is None or skill.long is None:
        raise Rejected("only a skill with a long version can be cast over two turns")
    if not fight.reachable:
        raise Rejected("no foe is within reach of it; hold the spell, cut it short, or do something else")
    if long == "begin":
        if skill.id in fight.long_used:
            raise Rejected(f"the long {skill.name} is spent; it works once a fight")
        if skill.id not in state.skills:
            raise Rejected(f"{skill.name} is only lent, so it has no long version")
        return skill.long
    if spell is None or spell.skill != skill.id:
        raise Rejected(f"the character is not casting {skill.name}; begin it first")
    if spell.begun == fight.exchange:
        raise Rejected(f"{skill.name} was begun this turn; it can land next turn at the earliest")
    return skill.long


# What a move does to it -------------------------------------------------------------------------------------


def on_move(sim: Simulation, move: str, skill: str | None) -> str:
    """A move other than casting: a guard holds the spell, its short version cuts it short, anything else
    drops it. Returns the words."""
    spell = building(sim.state)
    if spell is None:
        return ""
    assert sim.state.fight is not None
    if cuts(sim.state, skill, None):
        over(sim, "cut")
        return f"{spell.name} is cut short: only its short version comes."
    same_turn = spell.begun == sim.state.fight.exchange  # A second move this turn uses up no holding.
    if move == "guard" and (same_turn or spell.held < HOLDS):
        _hold(sim, spell, 0 if same_turn else 1, guarded=True)
        return f"{spell.name} is held behind the guard, and no blow can break it this turn."
    return over(sim, "dropped" if move != "guard" else "faded")


def _hold(sim: Simulation, spell: Casting, turns: int, guarded: bool) -> None:
    held = spell.held + turns
    left = HOLDS - held
    tag = f"{spell.name} held: {left} more turn{'' if left == 1 else 's'} to hold it"
    sim.emit("casting_held", {"skill": spell.skill, "held": held, "guarded": guarded, "tag": tag})


def begin(sim: Simulation, skill: Skill, pool: str | None, cost: int) -> dict[str, Any]:
    """Turn 1: the spell starts to build, a foe rushes, and its first part acts. Returns the turn's `done`."""
    state = sim.state
    assert state.fight is not None and skill.long is not None
    part = skill.long.casting
    spell = Casting(
        skill=skill.id,
        name=skill.name,
        begun=state.fight.exchange,
        pool=pool,
        cost=cost,
        eases=part.eases,
        aside=part.aside,
    )
    sim.emit("casting_begun", {"casting": spell.model_dump(), "tag": f"{skill.name} begins: {part.says}"})
    rusher = _rush(sim)
    words = [f"{skill.name} begins to build. {part.says}"]
    if rusher is not None:
        words.append(f"{rusher.name} rushes the character, and its next blow will be heavy.")
        if part.rusher is not None:
            words.append(apply_condition(sim, rusher, part.rusher, 1, exact=True) or "")
    words += _apply(sim, skill, part, short=0)
    return {"summary": " ".join(w for w in words if w)}


def _rush(sim: Simulation) -> Foe | None:
    """The first foe within reach that can act comes at the caster: the next blow it shows is heavy."""
    assert sim.state.fight is not None
    foe = next((f for f in sim.state.fight.reachable if not has_effect(sim.rules.data, f, "no_blow")), None)
    if foe is not None:
        note(sim, RUSHES, 1, foe, tag=f"{foe.name} rushes you: its next blow is heavy")
    return foe


def fail(sim: Simulation) -> dict[str, Any]:
    """The finishing check failed: the spell stays, for another turn of holding, or is out of them."""
    spell = building(sim.state)
    if spell is None:  # An ambush, which had one try.
        return {"summary": "The spell comes to nothing."}
    if spell.held >= HOLDS:
        return {"summary": f"{spell.name} does not land. {over(sim, 'faded')}"}
    _hold(sim, spell, 1, guarded=False)
    return {"summary": f"{spell.name} does not land. It still builds, and can be tried again."}


def land(sim: Simulation, skill: Skill, short: int, waits: dict[str, Any]) -> list[str]:
    """Turn 2, after its hits: the marks, the ground and what stays. `short`: turns less, landed at a cost."""
    assert skill.long is not None
    words = _apply(sim, skill, skill.long.lands, short)
    sim.emit(
        "casting_ended",
        {"skill": skill.id, "why": "landed", "refund": 0, "tag": f"{skill.name} lands", **waits},
    )
    return words


def _apply(sim: Simulation, skill: Skill, part: LongPart, short: int) -> list[str]:
    """Everything a part does but its hits, and what the blows of this turn meet."""
    fight, data = sim.state.fight, sim.rules.data
    assert fight is not None
    words = []
    turns = max(1, part.turns - short)
    if part.ground is not None and (fight.ground is None or fight.ground.id != part.ground):
        name = data.grounds[part.ground].name
        up = Ground(id=part.ground, since=fight.exchange)
        sim.emit("ground_changed", {"ground": up.model_dump(), "tag": name})
        words.append(f"{name} spreads underfoot.")
    if part.routs:
        words.append(_rout(sim))
    if part.condition is not None:
        known = data.condition_of(part.condition)
        stops = known is not None and known.effect == "no_blow"
        for foe in fight.reachable:
            brief = stops and foe.threat == "elite"  # An elite shakes it off after the turn it lands.
            words.append(
                apply_condition(sim, foe, part.condition, 1 if brief else turns, exact=brief) or "",
            )
    if part.blown:
        for foe in fight.reachable:
            _blow_away(sim, foe, 1 if foe.threat == "elite" else max(1, part.blown - short))
    for effect in part.effects:
        words += effects.put_up(sim, skill, effect, short)
    return [w for w in words if w]


def _rout(sim: Simulation) -> str:
    """The foe with the fewest hits left that is no elite runs for good: it gives in (D-189). A rift's last
    guardian stays."""
    fight = sim.state.fight
    assert fight is not None
    able = [f for f in fight.reachable if f.threat != "elite"]
    if not able or settle.last_guardian(sim.state, sim.rules.data):
        return ""
    foe = min(able, key=lambda f: f.hits_left)
    settle.give_in(sim, foe)
    return f"{foe.name} runs, and does not come back to this fight."


def _blow_away(sim: Simulation, foe: Foe, turns: int) -> None:
    """A foe is thrown far off, this turn counted: it neither strikes nor can be reached until it is back."""
    assert sim.state.fight is not None
    note(sim, BLOWN, turns, foe, tag=f"{foe.name} is blown far off")
    if affinity.on(sim.state) and own_paths.stops_foes(sim.state, sim.rules.data):
        note(sim, "stopped", sim.state.fight.exchange, foe)  # So no path stops it again too soon.


# While blows land -------------------------------------------------------------------------------------------


def eases(state: GameState) -> int:
    """The percent of every blow that the spell stops on the turn it begins."""
    spell = building(state)
    began = spell is not None and state.fight is not None and spell.begun == state.fight.exchange
    return spell.eases if spell is not None and began else 0


def turn_aside(sim: Simulation, aimed: Sequence[Foe]) -> Foe | None:
    """The first blow of the turn the spell begins, if it turns one aside."""
    spell = building(sim.state)
    if spell is None or not aimed or not spell.aside or spell.begun != _exchange(sim):
        return None
    tag = f"{spell.name} turns {aimed[0].name}'s blow aside"
    sim.emit("casting_turned", {"foe": aimed[0].id, "tag": tag})
    return aimed[0]


def struck(sim: Simulation, hitters: Sequence[Foe]) -> str:
    """The blows have landed: a heavy one that cost HP breaks the spell, unless the character guarded."""
    spell = building(sim.state)
    if spell is None or spell.guarded == _exchange(sim):
        return ""
    return over(sim, "broken") if any(f.intent == HEAVY for f in hitters) else ""


def _exchange(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.exchange


def _tend_ally(sim: Simulation) -> None:
    """A long Sanctuary's ground gives the companion hits back too, while they are up."""
    fight = sim.state.fight
    assert fight is not None
    for e in [e for e in fight.self_effects if e.kind == "regrow" and e.left > 0 and e.params.get("ally")]:
        ally = fight.ally
        if ally is None or not ally.hits_left:
            continue
        hits = min(int(e.params["ally"]), companion.full_hits(sim.rules.data, ally) - ally.hits_left)
        if hits > 0:
            words = f"{ally.name} gets back {hits} hit{'' if hits == 1 else 's'}"
            given = {"skill": e.effect, "by": e.name, "name": ally.name, "part": "mend"}
            sim.emit("ally_part", {**given, "hits": hits, "words": words})


def end(sim: Simulation, ended: bool = False) -> None:
    """The turn's end: foes blown away come nearer, and a character who fell or forgot the skill loses it."""
    if not ended:
        _tend_ally(sim)
    state, spell = sim.state, building(sim.state)
    assert state.fight is not None
    for foe in [f for f in state.fight.standing if f.blown]:
        left = foe.own[BLOWN] - 1
        note(sim, BLOWN, left or None, foe, tag="" if left else f"{foe.name} is near again")
    if spell is not None and state.downed:
        over(sim, "downed")
    elif spell is not None and spell.skill not in state.skills:
        over(sim, "forgotten")


def over(sim: Simulation, why: str) -> str:
    """The spell ends without landing: half its cost comes back, but not when cut short."""
    spell = building(sim.state)
    if spell is None:
        return ""
    paid = spell.cost if spell.pool in _POOLS and why not in _NO_REFUND else 0
    refund = paid // 2
    if spell.pool == "hp":  # A blood price: never past full, and nothing for one who fell.
        refund = min(refund, sim.state.mendable) if sim.state.hp > 0 else 0
    back = f"{refund} {_POOLS[spell.pool or '']} comes back" if refund else ""
    tag = f"{spell.name}: {_WHY[why]}" + (f"; {back}" if back else "")
    payload = {"skill": spell.skill, "why": why, "pool": spell.pool, "refund": refund, "tag": tag}
    sim.emit("casting_ended", payload)
    if refund and spell.pool == "hp":
        given = {"kind": "heal", "amount": refund, "source": "casting", "reason": spell.name}
        sim.emit("effect_applied", given)
    return f"{tag}."


# What the player and the narrator see -----------------------------------------------------------------------


def chips(state: GameState) -> list[str]:
    """The fight card's line: the spell, when it lands and what breaks it."""
    spell = building(state)
    if spell is None:
        return []
    left = HOLDS - spell.held
    waits = f"or hold it {left} more turn{'' if left == 1 else 's'}" if left else "no turns left to hold it"
    return [
        f"Casting {spell.name}: finish it now, {waits}. "
        "A heavy blow that costs you HP breaks it, unless you guard"
    ]


def foe_note(foe: Foe) -> str:
    return "blown far off" if foe.blown else ""


def finish_move(data: GameData, skill: Skill) -> str:
    rule = data.form_rule(skill.form)
    return rule.move if rule is not None else "attack"


def lines(state: GameState, data: GameData) -> list[str]:
    """For the narrator in a fight: the spell that is building and the moves it leaves, or what may begin."""
    fight, spell = state.fight, building(state)
    if fight is None:
        return []
    if spell is not None:
        skill = next(s for s in data.skills if s.id == spell.skill)
        move = finish_move(data, skill)
        hold = "a guard of any kind holds it and keeps it safe" if spell.held < HOLDS else "it can't be held"
        return [
            f"The character is casting {spell.name}, not landed yet; keep it building in the prose. "
            f"Next they may finish it (move {move}, skill {spell.skill}, long finish), "
            f"cut it short (move {move}, skill {spell.skill}, no long: its short version, already paid for), "
            f"or drop it with any other move; {hold}. A heavy blow that hurts them while they are not "
            "guarding breaks it. suggest_actions offers each of finish, hold and cut short that is possible, "
            "and one other move, whose cost field says that the spell is lost."
        ]
    found = [s for i in state.skills for s in data.skills if s.id == i and ready(state, s)]
    if not found:
        return []
    named = "; ".join(f"{s.id} (move {finish_move(data, s)})" for s in found)
    how = "lands at once, as nobody has seen them yet" if unseen(state) else "lands next turn"
    return [
        f"These skills also have a long version, once a fight, at the same cost: {named}. With long begin it "
        f"{how}; a foe rushes a caster it can see. When you suggest one of them, offer both ways and say in "
        "the label which is the long one."
    ]


def rule_words(state: GameState, skill: Skill, long: str) -> str:
    """The line under a `begin` or a `finish` (D-080 (5))."""
    assert skill.long is not None
    lands = skill.long.lands.says
    if long == "finish" or unseen(state):
        early = "They have not seen you, so it lands this turn. " if long == "begin" else ""
        return f"{early}On a success: {lands} {_AT_A_COST} {_ON_A_MISS[long]}"
    rush = "A foe rushes you: its next blow is heavy."
    return f"This turn: {skill.long.casting.says} Next turn at the earliest: {lands} {rush}"


def move_words(state: GameState, move: str, skill: str | None) -> str:
    """What any other move does to the spell being cast: told before the tap."""
    spell = building(state)
    if spell is None:
        return ""
    if cuts(state, skill, None):
        return f"Cuts {spell.name} short: its short version, already paid for."
    if move == "guard" and spell.held < HOLDS:
        return f"Holds {spell.name}, and no blow can break it this turn."
    back = f", and half its {_POOLS.get(spell.pool or '')} comes back" if spell.cost // 2 else ""
    return f"Gives up {spell.name}: it is lost{back}."


_AT_A_COST = "At a cost, each number of hits and of turns is 1 smaller, never under 1."
_ON_A_MISS = {
    "begin": "On a failure nothing lands, and it is spent for this fight.",
    "finish": "On a failure you may try again next turn, if you can still hold it.",
}


def sheet_words(skill: Skill) -> str:
    """What the sheet adds to a skill with a long version."""
    if skill.long is None:
        return ""
    return f"Long version, once a fight. Turn 1: {skill.long.casting.says} Turn 2: {skill.long.lands.says}"


def missing(state: GameState, offered: Sequence[dict[str, Any]], can: Sequence[str]) -> str:
    """The first of the spell's own choices in `can` that no suggested fight move is, or ""."""
    spell = building(state)
    if spell is None:
        return ""
    mine = [m for m in offered if (m.get("skill") or "").lower() == spell.skill]
    there = {
        "finish": any(m.get("long") == "finish" for m in mine),
        "hold": any(m["move"] == "guard" and m not in mine for m in offered),
        "cut": any(m.get("long") is None for m in mine),
    }
    asks = {
        "finish": f"finishing {spell.name} (long finish)",
        "hold": f"holding {spell.name} (a guard)",
        "cut": f"cutting {spell.name} short (its skill, with no long)",
    }
    return next((asks[k] for k in can if not there[k]), "")
