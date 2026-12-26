"""The rarer abilities about time and ground (docs/specs/rare-abilities.md, MF4.S3, D-208).

`engine/rare.py` settles whether one can be used and counts the use; what each does is here. What one keeps
during a fight is in `Fight.rare`, which one event, `rare_marked`, sets: most marks hold the exchange the
ability began in, so its stage is read from the clock. `combat` and `tools` call these where the
moment comes. What one leaves on the world is a `WorldMark`. The numbers are the skill's params.
"""

from __future__ import annotations

import difflib
import math
from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine import affinity, effects, foe_hp, rare, talent_moves
from pantheon.engine.checks import Outcome
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.magic import HELD, apply_condition, wake
from pantheon.engine.rare import Handler, RareUse, params
from pantheon.engine.state import Fight, Foe, GameState, Ground, TiedSpell, WorldMark
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, Skill, WeatherRow

STORM, UPWARD, STAR, NIGHT, STILL, GIANT = (
    "gathering_storm",
    "fall_upward",
    "falling_star",
    "longest_night",
    "stop_time",
    "wake_the_giant",
)
LATER_SELF = "your_later_self"
TRIGGER, WISH, WEATHER = "spell_trigger", "small_wish", "choose_the_weather"
MANA = "boundless_mana"
DUE, SPENDING = 1, 2  # What `FROZEN` holds: the turn to lose is the next one, or this one.
FROZEN, _DID, ME = (
    "longest_night:frozen",
    "longest_night:did:",
    "me",
)  # Longest Night: who did what last turn, and the character's turn.
MOVED = "stop_time:moved"  # The exchange in which a move was taken while time stood still.
AWAY = "your_later_self:away"  # The same two stages, for the turn spent as the one who came to help.
FROZEN_MOVE = "frozen"  # The move of a turn the character spends frozen.
_ACTS = ("attack", "guard", "step", "run", "still")  # What `own.act_of` may say.
LET_GO = "let_go"  # The choice that says a Spell Trigger's story event has come true.
HURT, LAST_HIT, STORY = "hurt", "last_hit", "story"  # What a Spell Trigger may wait for.
WHEN = {HURT: "the first blow that hurts the character", LAST_HIT: "a foe at its last hit"}
HITS, CASTS = ("bolt", "strike"), ("bind", "sense", "mend")
_BARRED = {
    "attack": "an attack",
    "settle": "talking a foe down",
    "rare": "another rarer ability",
    "trick": "a trick",
}  # What Stop Time bars.


def name_of(data: GameData, ability: str) -> str:
    row = rare.row(data, ability)
    return row.name if row is not None else ability


def _on(fight: Fight | None, ability: str) -> bool:
    return fight is not None and ability in fight.rare


def _turn(fight: Fight, ability: str) -> int:
    """Which of its turns this is, from 1; 0 when it is not on."""
    begun = fight.rare.get(ability)
    return fight.exchange - begun + 1 if begun is not None else 0


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _begin(sim: Simulation, ability: str, said: str) -> dict[str, Any]:
    fight, name = sim.state.fight, name_of(sim.rules.data, ability)
    if fight is None:
        raise Rejected(f"{name} is for a fight")
    if fight.extra_move or still(sim.state):
        raise Rejected(f"{name} comes before a turn's first move")
    if _on(fight, ability):
        raise Rejected(f"{name} is at work already")
    said = f"{name}: {said}"
    rare.mark(sim, {ability: fight.exchange}, said)
    return {"summary": f"{said}. The character still has this turn's move."}


# Begun in a fight -------------------------------------------------------------------------------------------


def storm(sim: Simulation, _: RareUse) -> dict[str, Any]:
    done = _begin(sim, STORM, "rain now, then wind, then thunder, then lightning")
    _lay(sim, "wet", "Rain: wet ground")
    return done


def upward(sim: Simulation, _: RareUse) -> dict[str, Any]:
    turns = int(params(sim.rules.data, UPWARD)["turns"])
    return _begin(sim, UPWARD, f"for {turns} turns up is down, and nobody can reach anybody")


def star(sim: Simulation, _: RareUse) -> dict[str, Any]:
    turns = int(params(sim.rules.data, STAR)["turns"])
    return _begin(sim, STAR, f"a star comes down in {turns} turns, and nothing calls it back")


def night(sim: Simulation, _: RareUse) -> dict[str, Any]:
    return _begin(sim, NIGHT, "the light and the heat go out; whoever does the same thing twice freezes")


def giant(sim: Simulation, _: RareUse) -> dict[str, Any]:
    if sim.state.fight is None:
        if sim.state.rift is not None:
            raise Rejected("nothing that size sleeps inside a rift")
        _wanders(sim)
        return {"summary": f"Something huge gets up and walks off into {_here(sim)}. Tell what it treads on."}
    return _begin(sim, GIANT, "something huge gets up")


def stop_time(sim: Simulation, _: RareUse) -> dict[str, Any]:
    fight, data = sim.state.fight, sim.rules.data
    name, moves = name_of(data, STILL), int(params(data, STILL)["moves"])
    if fight is None:
        return {
            "summary": f"{name}: everything stands still while the character does {moves} things. Nobody "
            "sees them and nobody can stop them, but none may hurt anyone. If the player has not said "
            "which, ask; then tell them as done, with no roll for reaching a thing, taking it or leaving."
        }
    if fight.extra_move:
        raise Rejected(f"{name} comes before a turn's first move")
    said = f"{name}: {moves} moves while everything stands still"
    rare.mark(sim, {STILL: moves}, said)
    return {"summary": f"{said}, none of which may hurt anyone. Then this turn's own move."}


def later_self(sim: Simulation, _: RareUse) -> dict[str, Any]:
    turns = int(params(sim.rules.data, LATER_SELF)["turns"])
    return _begin(sim, LATER_SELF, f"for {turns} turns the character of later today fights beside them")


def _lay(sim: Simulation, to: str, tag: str) -> None:
    fight = _fight(sim)
    if fight.ground is None or fight.ground.id != to:
        up = Ground(id=to, since=fight.exchange)
        sim.emit("ground_changed", {"ground": up.model_dump(), "tag": tag})


# Stop Time --------------------------------------------------------------------------------------------------


def still(state: GameState) -> int:
    """The moves left while time stands still."""
    return state.fight.rare.get(STILL, 0) if state.fight is not None else 0


def check_move(state: GameState, data: GameData, move: str, skill: Skill | None) -> None:
    """Refuse what would hurt anyone while time stands still, from state alone (GAME-02)."""
    if not still(state):
        return
    barred = _BARRED.get(move) or ("a hold" if skill is not None and skill.form == "bind" else "")
    if barred:
        raise Rejected(
            f"{name_of(data, STILL)}: nobody can be hurt or held while time stands still, so {barred} waits; "
            f"{still(state)} still to take: guard, mend, look, use an item or run"
        )


def stood_still(sim: Simulation, block: int) -> None:
    """A move taken while time stood still is over, and what it blocks waits for the blows."""
    fight = _fight(sim)
    marks = {STILL: still(sim.state) - 1, MOVED: fight.exchange}
    sim.emit("rare_marked", {"set": marks, "block": max(block, fight.held_block)})


def move_left(state: GameState) -> bool:
    """Whether the move just made leaves another before the foes strike: a skill gave a second one, or time
    stood still for it (D-237 S4)."""
    fight = state.fight
    return fight is not None and (fight.extra_move or fight.rare.get(MOVED) == fight.exchange)


def next_move(sim: Simulation) -> str:
    """What the move just taken while time stood still leaves to do; empty for any other first move."""
    fight = sim.state.fight
    if fight is None or fight.extra_move or fight.rare.get(MOVED) != fight.exchange:
        return ""
    if left := still(sim.state):
        return f"Time stands still for {left} more move{'s' if left > 1 else ''}."
    return "Time moves again: this turn's own move comes next, before the foes strike."


# The blows --------------------------------------------------------------------------------------------------


def missed(sim: Simulation, hitters: Sequence[Foe]) -> list[Foe]:
    """Gathering Storm's wind: from its second turn a blow misses 1 time in so many."""
    fight = sim.state.fight
    if fight is None or _turn(fight, STORM) < 2:
        return []
    one_in = int(params(sim.rules.data, STORM)["miss_one_in"])
    found = [f for f in hitters if sim.rng.roll("world", one_in) == 1]
    for foe in found:
        said = f"{foe.name} is blown aside and misses"
        sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": said})
    return found


# The exchange's end -----------------------------------------------------------------------------------------


def out_of_reach(state: GameState) -> bool:
    """Up is down: no foe's blow gets to the character, nor theirs to a foe (`Fight.reachable`)."""
    return _on(state.fight, UPWARD)


def elsewhere(state: GameState) -> bool:
    """The character is back in the turns they were helped in, and no foe's blow finds them."""
    return state.fight is not None and state.fight.rare.get(AWAY) == SPENDING


Lose = Callable[[Simulation, int, str, str], int]  # `combat._lose`: what saves from a Down is tried.


def end(sim: Simulation, act: str, lose: Lose) -> int:
    """What is due at the exchange's end. Returns the foes it brought down."""
    fight, data = _fight(sim), sim.rules.data
    dropped, harm = 0, []
    if _on(fight, UPWARD) and _turn(fight, UPWARD) >= int(params(data, UPWARD)["turns"]):
        rare.mark(sim, {UPWARD: 0}, f"{name_of(data, UPWARD)}: everyone falls")
        dropped += _strike_all(sim, UPWARD)
        for foe in fight.reachable:
            with sim.done_by(UPWARD):
                apply_condition(sim, foe, "prone", 2, tag=f"{name_of(data, UPWARD)}: prone (2)")
        harm += _self_harm(sim, UPWARD, act)
    if _on(fight, STORM) and _turn(fight, STORM) >= int(params(data, STORM)["turns"]):
        rare.mark(sim, {STORM: 0}, f"{name_of(data, STORM)}: lightning")
        dropped += _strike_all(sim, STORM)
    if _on(fight, STAR) and _turn(fight, STAR) >= int(params(data, STAR)["turns"]):
        rare.mark(sim, {STAR: 0}, f"{name_of(data, STAR)}: it comes down")
        dropped += _strike_all(sim, STAR)
        harm += _self_harm(sim, STAR, act)
        _lay(sim, "broken", "Broken ground")
        _wreck(sim)
    if _on(fight, LATER_SELF):
        near = next(iter(fight.reachable), None)
        dropped += _strike(sim, near, LATER_SELF) if near is not None else 0
        if _turn(fight, LATER_SELF) >= int(params(data, LATER_SELF)["turns"]):
            said = f"{name_of(data, LATER_SELF)}: now you go back to help"
            rare.mark(sim, {LATER_SELF: 0, AWAY: DUE}, said)
    if _on(fight, GIANT):
        felled, hurt = _giant(sim)
        dropped, harm = dropped + felled, harm + hurt
    for amount, name in harm:
        lose(sim, amount, effects.LATER, name)
    return dropped


def _strike_all(sim: Simulation, ability: str) -> int:
    return sum(_strike(sim, foe, ability) for foe in _fight(sim).reachable)


def _strike(sim: Simulation, foe: Foe, ability: str) -> int:
    """Its hits on one foe, past any guard. Returns 1 if the foe is down."""
    name, hits = name_of(sim.rules.data, ability), int(params(sim.rules.data, ability)["hits"])
    foe_hp.land(sim, foe, hits, source=effects.LATER, tag=name)
    wake(sim, foe)
    return 0 if foe.hp else 1


def _self_harm(sim: Simulation, ability: str, act: str = "") -> list[tuple[int, str]]:
    """The hit on the character, unless they are guarding."""
    if act == "guard":
        return []
    percent = int(params(sim.rules.data, ability)["self_percent"])
    return [(math.ceil(sim.state.max_hp * percent / 100), name_of(sim.rules.data, ability))]


def _giant(sim: Simulation) -> tuple[int, list[tuple[int, str]]]:
    """The giant's turn: the nearest foe, or on a bad roll the character."""
    fight, p = _fight(sim), params(sim.rules.data, GIANT)
    last = _turn(fight, GIANT) >= int(p["turns"])
    near = next(iter(fight.reachable), None)
    dropped, harm = 0, []
    if near is not None:
        if sim.rng.roll("world", int(p["self_one_in"])) == 1:
            harm = _self_harm(sim, GIANT)
        else:
            dropped = _strike(sim, near, GIANT)
    if last:
        _wanders(sim)
    return dropped, harm


def opening(sim: Simulation, frozen: Sequence[Foe]) -> None:
    """The exchange has closed and the fight goes on: what the next one begins with, after the conditions
    have ticked, so that it lasts through it."""
    fight, data = _fight(sim), sim.rules.data
    if _turn(fight, STORM) == 2:
        rare.mark(sim, {}, f"{name_of(data, STORM)}: the wind rises")
    if _turn(fight, STORM) == 3:
        rare.mark(sim, {}, f"{name_of(data, STORM)}: thunder, and no foe can guard")
        for foe in fight.standing:
            with sim.done_by(STORM):
                apply_condition(sim, foe, "shaken", 2, tag=f"{name_of(data, STORM)}: shaken (2)")
    for foe in frozen:  # Past the rule against holding a foe twice running: it froze by its own doing.
        if foe.hp:
            tag = f"{name_of(data, NIGHT)}: {foe.name} freezes (1)"
            found = {"foe": foe.id, "name": foe.name, "condition": HELD, "exchanges": 1, "tag": tag}
            with sim.done_by(NIGHT):
                sim.emit("condition_applied", {**found, "back": True})


# Longest Night ----------------------------------------------------------------------------------------------


def _doing(data: GameData, foe: Foe) -> int:
    """What a foe does this turn, as a number from 1; 0 for one that does nothing."""
    if not foe.hp or foe.away or foe.far or foe.walled or foe.blown or foe.conditions.get(HELD, 0):
        return 0
    return 1 + next(n for n, i in enumerate(data.combat.intents) if i.id == foe.intent)


def seen(sim: Simulation, act: str) -> list[Foe]:
    """Before the exchange closes and the foes' next moves are drawn: note what each did, and return the foes
    that did it twice running. The character's own turn is noted with theirs."""
    fight, data = _fight(sim), sim.rules.data
    if not _on(fight, NIGHT):
        return []
    lost = fight.rare.get(FROZEN) == SPENDING  # A turn spent frozen is no turn that did something.
    did = {f.id: _doing(data, f) for f in fight.foes}
    did[ME] = 0 if lost or act not in _ACTS else 1 + _ACTS.index(act)
    twice = {i for i, n in did.items() if n and fight.rare.get(_DID + i) == n}
    over = _turn(fight, NIGHT) >= int(params(data, NIGHT)["turns"])
    marks = {_DID + i: 0 if i in twice or over else n for i, n in did.items()} | {FROZEN: 0}
    said = ""
    if ME in twice:
        marks[FROZEN] = DUE
        said = f"{name_of(data, NIGHT)}: you did the same thing twice, and freeze"
    if over:
        marks[NIGHT] = 0
        said = said or f"{name_of(data, NIGHT)}: light and warmth come back"
    rare.mark(sim, marks, said)
    return [f for f in fight.standing if f.id in twice]


def thaw(sim: Simulation, resolved: dict[str, Any]) -> dict[str, Any]:
    """After a move: a character who froze loses the next turn at once, so nobody has to play it. So does one
    who goes back to be their own Later Self."""
    from pantheon.engine import combat  # It imports this module.

    if sim.state.fight is not None and not sim.state.downed and sim.state.fight.rare.get(FROZEN) == DUE:
        rare.mark(sim, {FROZEN: SPENDING})
        lost = combat.resolve_exchange(sim, FROZEN_MOVE, None, None)
        lost["summary"] = f"The next turn, frozen: {lost['summary']}"
        add_turn(resolved, lost)
    if sim.state.fight is not None and not sim.state.downed and sim.state.fight.rare.get(AWAY) == DUE:
        rare.mark(sim, {AWAY: SPENDING})
        said = "The next turn, the character is gone: they are the one who helped, and no attack finds them."
        add_turn(resolved, combat.resolve_exchange(sim, "still", None, None, done={"summary": said}))
        if sim.state.fight is not None:
            rare.mark(sim, {AWAY: 0})
    return resolved


def add_turn(resolved: dict[str, Any], lost: dict[str, Any]) -> None:
    """A turn nobody played, told with the one before it."""
    resolved |= {k: lost[k] for k in ("hp", "fight_over")}
    resolved["damage"] += lost["damage"]
    resolved["summary"] += f" {lost['summary']}"


# Spell Trigger ----------------------------------------------------------------------------------------------


def tie(sim: Simulation, args: RareUse) -> dict[str, Any]:
    """Tie a skill (`choice`) to an event (`target`; the story's own in `words`), at a full rest. With choice
    `let_go`, the story's event has come true."""
    if _comes_true(sim.state, args):
        return come_true(sim)
    state, data = sim.state, sim.rules.data
    name = name_of(data, TRIGGER)
    if state.tied_spell is not None:
        raise Rejected(f"{name} holds a skill already, for {state.tied_spell.words}")
    if state.fight is not None or not state.rare_swap:
        raise Rejected(f"{name} ties a skill only right after a full rest")
    skill = skill_data(state, data, args.choice.strip().lower())
    if skill is None or skill.id not in state.skills or not _tieable(skill):
        raise Rejected("choice is one of the character's own skills that costs something, and no Move")
    event = args.target.strip().lower()
    if event not in (HURT, LAST_HIT, STORY):
        raise Rejected(f"target is {HURT}, {LAST_HIT}, or {STORY} with the event in words")
    if event == STORY and not args.words:
        raise Rejected("words is what sets it off, as the player says it")
    if event == LAST_HIT and skill.form not in HITS:
        raise Rejected("only an attack skill can answer a foe at its last hit")
    if event == HURT and skill.form not in (*HITS, *CASTS, *talent_moves.GUARDS):
        raise Rejected(f"{skill.name} has no use in a fight; tie it to an event of the story")
    when = WHEN.get(event) or args.words.strip()
    tied = TiedSpell(skill=skill.id, event=event, words=when)
    sim.emit("spell_tied", {"tied": tied.model_dump(), "tag": f"{name}: {skill.name}, tied to {when}"})
    return {"summary": f"{name}: {skill.name} casts itself, for free, on this: {when}."}


def _tieable(skill: Skill) -> bool:
    return skill.form is not None and skill.pool is not None and skill.form != "move"


def _let_go(sim: Simulation) -> Skill:
    """The tied skill, and the tie is over."""
    tied = sim.state.tied_spell
    assert tied is not None
    skill = skill_data(sim.state, sim.rules.data, tied.skill)
    assert skill is not None
    name = name_of(sim.rules.data, TRIGGER)
    sim.emit("spell_tied", {"tied": None, "tag": f"{name}: {skill.name} casts itself"})
    return skill


def _comes_true(state: GameState, args: RareUse) -> bool:
    return args.skill == TRIGGER and args.choice.strip().lower() == LET_GO


def come_true(sim: Simulation) -> dict[str, Any]:
    """The story's event has happened: the tied skill casts itself. It costs no use."""
    state = sim.state
    tied = state.tied_spell
    if tied is None:
        raise Rejected("no skill is tied")
    if tied.event != STORY:
        raise Rejected(f"the engine lets it go by itself, on {tied.words}")
    skill = skill_data(state, sim.rules.data, tied.skill)
    if state.fight is not None and skill is not None and skill.form in (*HITS, *CASTS):
        if not state.fight.reachable:
            raise Rejected("no foe is within reach of it")
        words, _dropped = cast_itself(sim, state.fight.reachable[0])
        return {"summary": " ".join(words)}
    skill = _let_go(sim)
    return {
        "summary": f"{skill.name} casts itself, for free and as a clean success, on this: {tied.words}. Tell "
        "what it does here, with no roll."
    }


def due(state: GameState, event: str) -> bool:
    tied = state.tied_spell
    return tied is not None and tied.event == event and tied.skill in state.skills


def ward(sim: Simulation, percent: int, hitters: list[Foe]) -> tuple[int, list[str]]:
    """The first blow that would hurt, with a guard skill tied to it: the guard goes up before it lands."""
    state, data = sim.state, sim.rules.data
    skill = skill_data(state, data, state.tied_spell.skill) if state.tied_spell is not None else None
    if not percent or not due(state, HURT) or skill is None or skill.form not in talent_moves.GUARDS:
        return percent, []
    skill = _let_go(sim)
    block = min(100, data.combat.block_percent[Outcome.SUCCESS.value])
    acts = effects.active(state, data, skill)
    said, _ = effects.on_cast(sim, skill, Outcome.SUCCESS, acts, hitters, True)
    words = [f"{skill.name} casts itself and stops {block} percent of what comes.", *said]
    return percent * (100 - block) // 100, words


def struck_back(sim: Simulation, damage: int, hitters: Sequence[Foe]) -> tuple[list[str], int]:
    """The first blow that hurt, with any other skill tied to it. Returns the words, and the foes felled."""
    if not damage or sim.state.downed or not due(sim.state, HURT):
        return [], 0
    foe = next((f for f in hitters if f in _fight(sim).reachable), None)
    return cast_itself(sim, foe) if foe is not None else ([], 0)


def last_hits(sim: Simulation) -> tuple[list[str], int]:
    """A foe is at its last hit, with a skill tied to that. One that never had more does not count."""
    if not due(sim.state, LAST_HIT):
        return [], 0
    threats = sim.rules.data.combat.threats
    foe = next((f for f in _fight(sim).reachable if f.hits_left == 1 < threats[f.threat].hits), None)
    return cast_itself(sim, foe) if foe is not None else ([], 0)


def cast_itself(sim: Simulation, foe: Foe) -> tuple[list[str], int]:
    """The tied attack, Bind, Sense or Mend as a success, for free. Returns the words, and the foes felled."""
    skill = _let_go(sim)
    with sim.rolling(None):  # Nobody rolled for it.
        words, dropped = _cast_it(sim, foe, skill)
    said = f"{name_of(sim.rules.data, TRIGGER)}: {skill.name} casts itself."
    return [said, *words], dropped


def _cast_it(sim: Simulation, foe: Foe, skill: Skill) -> tuple[list[str], int]:
    from pantheon.engine import combat  # It imports this module.

    if skill.form in HITS:
        words, _hits, _left, dropped, _ = combat._attack(sim, foe.id, Outcome.SUCCESS, skill)
        return words, dropped
    return combat._cast(sim, foe.id, Outcome.SUCCESS, skill), 0


# Small Wish -------------------------------------------------------------------------------------------------


def wishable(state: GameState, data: GameData) -> list[Skill]:
    """Every Common and Uncommon skill that works by itself: one that only does its work beside another
    skill, a path or an evolution is left out, as the Morning Gift leaves it."""
    from pantheon.engine import own_paths

    return [
        s
        for s in data.skills
        if s.rarity in ("common", "uncommon")
        and s.form is not None
        and s.pool is not None
        and s.id not in state.forgotten
        and not affinity.retired(state, data, s.id)
        and not (s.cut or s.path or s.evolution or s.rest_only or s.needs)
        and own_paths.path_of(data, s) is None
    ]


def wish(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    wanted, name = args.choice.strip().lower(), name_of(data, WISH)
    found = next((s for s in wishable(state, data) if wanted in (s.id, s.name.lower())), None)
    if found is None:
        near = difflib.get_close_matches(wanted, [s.id for s in wishable(state, data)], 5, 0.5)
        raise Rejected(
            "choice is a Common or Uncommon skill of the game that works by itself"
            + (f"; near that: {', '.join(near)}" if near else "")
        )
    said = f"{name}: {found.name}, once, for free"
    sim.emit("wish_made", {"skill": found.id, "tag": said})
    how = "fight_move" if state.fight is not None else "cast, or fight_move in a fight"
    return {"summary": f"{said}. It is used with {how}, skill {found.id}."}


def wished(state: GameState, skill: str | None) -> bool:
    return state.wish is not None and (skill or "").lower() == state.wish


def wish_over(sim: Simulation, skill: str | None) -> None:
    """The wished skill has been used, and is gone again."""
    if wished(sim.state, skill):
        sim.emit("wish_made", {"skill": None})


# Boundless Mana ---------------------------------------------------------------------------------------------


def fill_mana(sim: Simulation, _: RareUse) -> dict[str, Any]:
    """All the mana that was spent is back, in a fight or outside one (MF15.S3)."""
    spent, name = sim.state.mana_spent, name_of(sim.rules.data, MANA)
    if spent <= 0:
        raise Rejected("the character's mana is full")
    sim.emit("pools_restored", {"mana": spent, "stamina": 0, "reason": name})
    return {"summary": f"{name}: {spent} mana comes back, and the character's mana is full."}


# What stays on the world ------------------------------------------------------------------------------------


def _place(state: GameState, data: GameData) -> tuple[str, str]:
    """The place's id and name, or the region's when the character is at none."""
    here = data.regions.place_of(state.place) if state.place else None
    own = next((loc for loc in state.locations if loc.id == state.place), None)
    name = here.name if here is not None else own.name if own is not None else region_name(state, data)
    return state.place or state.region, name


def _here(sim: Simulation) -> str:
    return region_name(sim.state, sim.rules.data)


def region_name(state: GameState, data: GameData) -> str:
    region = data.regions.region_of(state.region)
    return region.name if region is not None else state.region


def _leave(
    sim: Simulation, kind: str, words: str, place: str = "", until: int | None = None, row: str = ""
) -> None:
    mark = WorldMark(
        kind=kind, region=sim.state.region, place=place, words=words, row=row, day=sim.state.day, until=until
    )
    sim.emit("world_marked", {"mark": mark.model_dump(), "tag": words})


def _wreck(sim: Simulation) -> None:
    place, name = _place(sim.state, sim.rules.data)
    _leave(sim, "wreck", f"A star fell on {name}: what stood there is wrecked", place)


def _wanders(sim: Simulation) -> None:
    """The giant leaves the fight, and the region has it from now on."""
    if sim.state.fight is not None:
        rare.mark(sim, {GIANT: 0}, "The giant wanders off")
    where = region_name(sim.state, sim.rules.data)
    if any(m.kind == "giant" and m.region == sim.state.region for m in sim.state.world_marks):
        return
    _leave(sim, "giant", f"A giant is awake in {where}")
    add_engine_hook(
        sim,
        f"The giant the character woke is loose in {where}",
        "when the character is in that region again, or hears news of it",
        "the character woke it",
        known=f"The giant you woke is loose in {where}",
    )


def fight_over(sim: Simulation) -> None:
    """The fight is about to end: a star already called still falls, and a giant still wanders off."""
    fight = sim.state.fight
    if _on(fight, STAR):
        rare.mark(sim, {STAR: 0}, f"{name_of(sim.rules.data, STAR)}: it comes down on what is left")
        _wreck(sim)
    if _on(fight, GIANT):
        _wanders(sim)


def weather(state: GameState, data: GameData) -> WeatherRow | None:
    """The weather a character chose for this region, while it holds."""
    up = [m for m in marks(state) if m.kind == "weather" and m.region == state.region]
    return data.weathers.get(up[-1].row) if up else None


def marks(state: GameState) -> list[WorldMark]:
    """What still holds, wherever it is."""
    return [m for m in state.world_marks if m.until is None or state.day < m.until]


def choose_weather(sim: Simulation, args: RareUse) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    name, chosen = name_of(data, WEATHER), args.choice.strip().lower()
    row = data.weathers.get(chosen)
    if row is None:
        raise Rejected(f"choice is one of: {', '.join(data.weathers)}")
    if state.fight is not None:
        raise Rejected(f"{name} takes the sky a while to answer; it is not for a fight")
    words = f"{row.name} over all of {region_name(state, data)}"
    until = state.day + int(params(data, WEATHER)["days"])
    _leave(sim, "weather", words, until=until, row=chosen)
    return {"summary": f"{name}: {words} until the day is out. {row.says} People notice."}


def under_the_sky(sim: Simulation, indoors: bool) -> None:
    """A fight begins outdoors: it stands on the ground the chosen weather makes."""
    row = weather(sim.state, sim.rules.data)
    if row is None or row.ground is None or indoors or sim.state.rift is not None:
        return
    _lay(sim, row.ground, f"{row.name}: {sim.rules.data.grounds[row.ground].name.lower()}")


def check_roads(state: GameState, data: GameData) -> None:
    row = weather(state, data)
    if row is not None and row.roads_closed:
        raise Rejected(f"{row.name} has closed the roads of {region_name(state, data)} until it passes")


def told(events: Sequence[tuple[str, dict[str, Any]]]) -> list[str]:
    """What the abilities did in these events, for the exchange's summary."""
    return [f"{p['tag']}." for t, p in events if t in ("rare_marked", "world_marked") and p.get("tag")]


# Words ------------------------------------------------------------------------------------------------------


def falls_now(state: GameState, data: GameData) -> str | None:
    """What hits the character too at the end of this turn, unless they guard."""
    fight = state.fight
    ends = (
        a
        for a in (UPWARD, STAR)
        if fight and _on(fight, a) and _turn(fight, a) >= int(params(data, a)["turns"])
    )
    return next(ends, None) if fight is not None else None


def last_act(state: GameState) -> str | None:
    """What the character did last turn while a Longest Night watches: one of `_ACTS`."""
    mine = state.fight.rare.get(_DID + ME, 0) if state.fight is not None else 0
    return _ACTS[mine - 1] if mine else None


def chips(state: GameState, data: GameData) -> list[str]:
    """What is at work in this fight, for its panel and the narrator."""
    fight, found = state.fight, []
    if fight is None:
        return []
    if turn := _turn(fight, STORM):
        now = ("rain; next, wind", "wind; next, thunder", "thunder; next, lightning", "lightning at its end")
        found.append(f"{name_of(data, STORM)}: {now[min(turn, 4) - 1]}")
    for ability, does in (
        (UPWARD, "nobody can reach anybody; everyone falls"),
        (STAR, "it comes down"),
    ):
        if turn := _turn(fight, ability):
            left = int(params(data, ability)["turns"]) - turn
            when = "at the end of this turn" if not left else f"in {left + 1} turns"
            found.append(f"{name_of(data, ability)}: {does} {when}; guard then, or it hits you too")
    if turn := _turn(fight, NIGHT):
        left = int(params(data, NIGHT)["turns"]) - turn + 1
        last = {
            "attack": "attacked",
            "guard": "guarded",
            "step": "stepped",
            "run": "ran",
            "still": "did neither",
        }.get(last_act(state) or "")
        warns = f"; last turn you {last}, so do something else" if last else ""
        found.append(f"{name_of(data, NIGHT)}: {left} turn{'s' if left > 1 else ''} left{warns}")
    if turn := _turn(fight, GIANT):
        left = int(params(data, GIANT)["turns"]) - turn + 1
        found.append(f"{name_of(data, GIANT)}: {left} turn{'s' if left > 1 else ''} left")
    if turn := _turn(fight, LATER_SELF):
        left = int(params(data, LATER_SELF)["turns"]) - turn + 1
        last = f"{left} turns left" if left > 1 else "this is the last turn"
        found.append(f"{name_of(data, LATER_SELF)}: {last}; the turn after, you are gone and do nothing")
    if n := still(state):
        found.append(f"{name_of(data, STILL)}: {n} move{'s' if n > 1 else ''} left; none may hurt anyone")
    return found


def _skill_name(data: GameData, skill: str) -> str:
    return next((s.name for s in data.skills if s.id == skill), skill)


_HOW = {  # What its call needs, beyond the rule.
    TRIGGER: f"choice is the skill's id; target is {HURT} (the first blow that hurts), {LAST_HIT} (a foe at "
    f"its last hit) or {STORY}, with the event in words. Tied only right after a full rest.",
    WISH: "choice is the wished skill, by name or id. It then waits for one free use.",
    STILL: "outside a fight, ask which three things the character does if the player has not said.",
}


def lines(state: GameState, data: GameData) -> list[str]:
    """What the narrator must know: what is tied or wished for, and what this region still shows."""
    found = [f"- {name_of(data, a)}: {how}" for a, how in _HOW.items() if a in state.rare_ready]
    if WEATHER in state.rare_ready:
        found.append(f"- {name_of(data, WEATHER)}: choice is {', '.join(data.weathers)}.")
    found += [f"- In this fight: {c}." for c in chips(state, data)]
    if (tied := state.tied_spell) is not None:
        name = _skill_name(data, tied.skill)
        asks = (
            f" When that happens, use {TRIGGER} again with choice {LET_GO}; it costs no use."
            if tied.event == STORY
            else ""
        )
        found.append(f"- {name_of(data, TRIGGER)}: {name} casts itself on {tied.words}.{asks}")
    if state.wish is not None:
        name = _skill_name(data, state.wish)
        found.append(f"- {name_of(data, WISH)}: {name} ({state.wish}) can be used once, for free.")
    for m in marks(state):
        if m.region != state.region:
            continue
        row = data.weathers.get(m.row)
        more = f" {row.says} People notice." if row is not None else ""
        found.append(f"- {m.words}.{more}")
    return found


def rows(state: GameState, data: GameData) -> dict[str, str]:
    """What the page adds under an ability."""
    found = {}
    if (tied := state.tied_spell) is not None:
        found[TRIGGER] = f"Holds {_skill_name(data, tied.skill)}, for {tied.words}"
    if state.wish is not None:
        found[WISH] = f"Wished for: {_skill_name(data, state.wish)}, not used yet"
    if (up := weather(state, data)) is not None:
        found[WEATHER] = f"{up.name} over {region_name(state, data)} today"
    return found


HANDLERS = {
    STORM: Handler(storm),
    UPWARD: Handler(upward),
    STAR: Handler(star),
    NIGHT: Handler(night),
    STILL: Handler(stop_time),
    GIANT: Handler(giant),
    LATER_SELF: Handler(later_self),
    TRIGGER: Handler(tie, goes_on=_comes_true),
    WISH: Handler(wish),
    WEATHER: Handler(choose_weather),
    MANA: Handler(fill_mana),
}
