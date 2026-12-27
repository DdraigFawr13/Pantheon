"""The eight rarer abilities that act on foes in a fight (docs/specs/rare-abilities.md, MF4.S2, D-208).

Sweep Away, Split the Field, Turn into a Hare, Swing a Foe, Lead the Dance, One Law, Borrow a Body and Kneel.
None of them rolls. Each is the character's whole move: it does what it does, then the turn runs on as any
other, foes' blows, XP and the end of the fight included. What lasts is kept in `Fight.own`, `Fight.own_words`
and `Foe.own`, moved by `own_changed`, or is a condition on the foe. The numbers are the skill's `params` in
`rare_skills.yaml`.
`combat` calls `begin`, `acting` and `end` where the moment comes.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pantheon.engine import grudges, rare, trust
from pantheon.engine.hooks import add_engine_hook, told_today
from pantheon.engine.magic import apply_condition, guarding, wake
from pantheon.engine.own.parts import lose, note
from pantheon.engine.rare import Handler, RareUse
from pantheon.engine.settle import give_in, last_guardian
from pantheon.engine.state import APART, BANK, WALLED, WON, WORN, Fight, Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

SWEEP, SPLIT, HARE, SWING = "sweep_away", "split_the_field", "turn_into_a_hare", "swing_a_foe"
DANCE, LAW, BORROW, KNEEL = "lead_the_dance", "one_law", "borrow_a_body", "kneel"
STOP = "stop_anything"
UNCOVER = "uncover_the_past"
FORBIDDEN = {"striking": "strikes", "guarding": "guards", "running": "runs"}  # What One Law may forbid.
TEMPERS = ("awe", "resentment")  # How someone in a crowd made to kneel remembers it.
HARE_FORM, KNEELING, STILLED = "hare", "kneeling", "stilled"  # Rows of the conditions.
# Keys of `Fight.own`: the turns left. `_BANNED`, in `Fight.own_words`, is what the law forbids.
_DANCING, _LAW, _BANNED = "rare_dance", "rare_law", "rare_law_on"
_MINE = "rare_mine"  # Of `Foe.own`: the exchange in which the character may still move in its body.


Params = Mapping[str, Any]


# Using one --------------------------------------------------------------------------------------------------


def _check(state: GameState, data: GameData, fight: Fight, wanted: RareUse) -> None:
    """Refuse a use that cannot be or would do nothing."""
    near = fight.reachable
    if not near:
        raise Rejected("no foe is within reach")
    match wanted.skill:
        case "sweep_away":
            minions = _minions(near)
            if not minions:
                raise Rejected("no minion is within reach of the wave")
            if len(minions) == len(fight.standing) and last_guardian(state, data):
                raise Rejected("the rift's last guardian must be beaten, so the wave can't take everyone")
        case "split_the_field":
            stay = [_foe(fight, i).id for i in _named(wanted)]
            if not stay or len(set(stay)) == len(near):
                raise Rejected(
                    "name the foes that stay on the character's side of the wall: at least one, and leave at "
                    f"least one behind it; within reach are {[f.id for f in near]}"
                )
        case "turn_into_a_hare":
            if _foe(fight, wanted.target).conditions.get(HARE_FORM, 0) > 0:
                raise Rejected("that foe is a hare already")
        case "stop_anything":
            if _foe(fight, wanted.target).conditions.get(STILLED, 0) > 0:
                raise Rejected("that foe is stopped already")
        case "swing_a_foe":
            if _foe(fight, wanted.target) is _foe(fight, wanted.other):
                raise Rejected("swing one foe at another: name two")
        case "one_law":
            if wanted.choice not in FORBIDDEN:
                raise Rejected(f"choice must be what the law forbids: one of {list(FORBIDDEN)}")
        case "borrow_a_body":
            foe = _borrowed(fight) or _foe(fight, wanted.target)
            struck = _foe(fight, wanted.other or (wanted.target if _borrowed(fight) else None) or foe.id)
            if struck is foe and len(near) > 1:
                raise Rejected("name the foe that the borrowed body strikes")


def goes_on(state: GameState, wanted: RareUse) -> bool:
    """Whether a use of Borrow a Body carries on one already begun, so it is not counted again."""
    return state.fight is not None and _borrowed(state.fight) is not None


def _use(sim: Simulation, wanted: RareUse) -> dict[str, Any]:
    wanted = wanted.model_copy(update={"choice": wanted.choice.strip().lower()})
    fight, skill = sim.state.fight, wanted.skill
    if fight is None:
        return {"summary": " ".join(_OUTSIDE[skill](sim, wanted))}
    _check(sim.state, sim.rules.data, fight, wanted)
    return {"summary": " ".join(_IN_FIGHT[skill](sim, fight, rare.params(sim.rules.data, skill), wanted))}


def _sweep(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    taken = _minions(fight.reachable)
    sim.emit("foes_swept", {"foes": [f.id for f in taken], "tag": f"The wave carries off {_names(taken)}"})
    return [f"The wave carries {_names(taken)} out of the fight, alive."]


def _split(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    stay = {_foe(fight, i).id for i in _named(wanted)}
    behind = [f for f in fight.reachable if f.id not in stay]
    for foe in behind:
        note(sim, WALLED, int(params["turns"]), foe, tag=f"{foe.name} is behind the wall")
    return [f"A wall cuts the fight in two: {_names(behind)} can't strike or be reached until it falls."]


def _hare(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    foe = _foe(fight, wanted.target)
    if _resists(sim, foe, params):
        return [f"{foe.name} shakes the change off."]
    apply_condition(sim, foe, HARE_FORM, int(params["turns"]), tag="Turned into a hare")
    return [f"{foe.name} is a small, harmless animal. Any hit turns it back."]


def _stop(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    foe = _foe(fight, wanted.target)
    apply_condition(sim, foe, STILLED, int(params["turns"]), tag="Stopped where it stands")
    return [f"{foe.name} stops where it stands, whatever its size, and can do nothing until it is let go."]


def _swing(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    held, struck = _foe(fight, wanted.target), _foe(fight, wanted.other)
    note(sim, WORN, fight.exchange, held)  # The blow it was about to land goes into its friend.
    words = [f"{held.name} is swung at {struck.name}, blow and all."]
    return words + _hit(sim, held, int(params["hits"]), SWING) + _hit(sim, struck, int(params["hits"]), SWING)


def _dance(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    note(sim, _DANCING, int(params["turns"]), tag="Every foe does what you do")
    return ["Every foe takes up the character's step, and none of them strikes."]


def _law(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    note(sim, _BANNED, wanted.choice)
    note(sim, _LAW, int(params["turns"]), tag=f"The law forbids {wanted.choice}")
    return [f"{wanted.choice.capitalize()} is forbidden here. Whoever does it is hurt, the character too."]


def _borrow(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    worn, words = _borrowed(fight), []
    foe = worn or _foe(fight, wanted.target)
    struck = _foe(fight, wanted.other or (wanted.target if worn else None) or foe.id)
    if worn is None:
        if _resists(sim, foe, params):
            return [f"{foe.name} throws the character out of its body."]
        words.append(f"The character is in {foe.name}'s body. Their own stands open.")
    note(sim, WORN, fight.exchange, foe, tag=f"You move in {foe.name}'s body")
    note(sim, _MINE, fight.exchange + 1 if worn is None else None, foe)
    hits = int(params["elite_hits" if foe.threat == "elite" else "hits"])
    if struck is not foe and guarding(sim.rules.data, struck):
        hits -= 1
    words.append(f"{foe.name} strikes {'itself' if struck is foe else struck.name}.")
    if worn is None:
        note(sim, WORN, fight.exchange, struck)  # Struck, it lands no blow, as with the character's own hit.
    return words + _hit(sim, struck, hits, BORROW, foe.hit_hp)


def _kneel(sim: Simulation, fight: Fight, params: Params, wanted: RareUse) -> list[str]:
    near, minions = fight.reachable, _minions(fight.reachable)
    if len(minions) == len(fight.standing) and last_guardian(sim.state, sim.rules.data):
        minions = []  # The rift's last guardian must be beaten.
    for foe in minions:
        give_in(sim, foe)
    words = [f"{_names(minions)} kneel and stay down, out of the fight."] if minions else []
    for foe in [f for f in near if f not in minions]:
        apply_condition(sim, foe, KNEELING, int(params["turns"]), tag="On its knees")
        words.append(f"{foe.name} is forced to its knees.")
    return words


_IN_FIGHT: dict[str, Callable[[Simulation, Fight, Params, RareUse], list[str]]] = {
    SWEEP: _sweep, SPLIT: _split, HARE: _hare, SWING: _swing,
    DANCE: _dance, LAW: _law, BORROW: _borrow, KNEEL: _kneel, STOP: _stop,
}  # fmt: skip


# While it lasts --------------------------------------------------------------------------------------------


def begin(sim: Simulation, move: str) -> None:
    """Lead the Dance: the character attacks, so every foe strikes too, and none is on its guard."""
    fight = sim.state.fight
    assert fight is not None
    if not fight.own.get(_DANCING) or move != "attack":
        return
    strike = next(i.id for i in sim.rules.data.combat.intents if i.damage_percent and not i.guards)
    turned = {f.id: strike for f in fight.reachable if f.intent != strike}
    if turned:
        sim.emit("foes_turned", {"intents": turned, "tag": "They strike as you do, with their guard down"})


def in_step(state: GameState) -> bool:
    """Lead the Dance: every foe strikes as the character does, even the one a clean attack has just hit."""
    return state.fight is not None and bool(state.fight.own.get(_DANCING))


def acting(sim: Simulation, move: str, foes: list[Foe]) -> list[Foe]:
    """The foes that act for themselves this turn: none that dances to a move other than an attack, and none
    whose body was borrowed or swung."""
    fight = sim.state.fight
    if fight is None:
        return foes
    if fight.own.get(_DANCING) and move != "attack":
        return []
    return [f for f in foes if f.own.get(WORN) != fight.exchange]


def end(sim: Simulation, act: str, hitters: Sequence[Foe]) -> tuple[int, int]:
    """The turn's end, before the victory test: One Law hurts whoever broke it, the wall and the rest run
    down, and hares alone are no fight. Returns (the foes it brought down, the percent of max HP the
    character's own breach costs)."""
    state = sim.state
    fight = state.fight
    assert fight is not None
    up, breach = len(fight.standing), 0
    if fight.own.get(_LAW):
        params, law = rare.params(sim.rules.data, LAW), fight.own_words[_BANNED]
        guards = [f for f in fight.reachable if guarding(sim.rules.data, f)]
        broke = {"striking": hitters, "guarding": guards}.get(law, [])
        for foe in [f for f in broke if f.hp][:1]:
            lose(sim, foe, int(params["hits"]), "the law it broke")
        mine = {"attack": "striking", "guard": "guarding", "run": "running"}.get(act)
        breach = int(params["self_percent"]) if mine == law else 0
        _run_down(sim, _LAW, "The law is lifted")
    if fight.own.get(_DANCING):
        _run_down(sim, _DANCING, "The dance is over")
    for foe in [f for f in fight.standing if f.own.get(WALLED)]:
        left = foe.own[WALLED] - 1
        back = "is within reach again" if no_wall(fight, foe) else ""
        gone = f"{foe.name} {back}" if back else f"The wall falls: {foe.name} is here"
        note(sim, WALLED, left or None, foe, tag="" if left else gone)
    felled = up - len(fight.standing)
    hares = [f for f in fight.standing if f.conditions.get(HARE_FORM, 0) > 0]
    if hares and len(hares) == len(fight.standing) and not last_guardian(state, sim.rules.data):
        for foe in hares:
            give_in(sim, foe)
    return felled, breach


def _run_down(sim: Simulation, key: str, over: str) -> None:
    fight = sim.state.fight
    assert fight is not None
    left = fight.own[key] - 1
    note(sim, key, left or None, tag="" if left else over)


def holds(state: GameState) -> bool:
    """One Law forbids running, so no foe breaks off either."""
    fight = state.fight
    return fight is not None and bool(fight.own.get(_LAW)) and fight.own_words.get(_BANNED) == "running"


def fight_over(sim: Simulation, fight: Fight, result: str) -> None:
    """Whoever a wave carried off is alive: now and then one of them comes back with a grudge."""
    swept = [f for f in fight.foes if f.swept and not f.extra]
    if (
        swept
        and result in WON
        and sim.rng.roll("grudge", 100) <= int(rare.params(sim.rules.data, SWEEP)["grudge_percent"])
    ):
        grudges.took(sim, swept)


# Outside a fight --------------------------------------------------------------------------------------------


_KNELT = "You made a whole crowd kneel, and they were in it."


def _walk_as(sim: Simulation, wanted: RareUse) -> list[str]:
    state, person = sim.state, trust.known(sim.state, wanted.target)
    if person.role.strip().lower().startswith("vessel"):
        raise Rejected(f"{person.name} speaks for a god; there is no room in that body")
    if person.tier > state.tier:
        raise Rejected(f"{person.name} is too strong to step into")
    if state.companion is not None and state.companion.npc == person.id:
        raise Rejected(f"{person.name} travels with the character and would know at once")
    tag = f"For an hour you walk as {person.name}, who will recall it as a dream"
    sim.emit("body_walked", {"id": person.id, "npc": person.name, "tag": tag})
    return [
        f"For an hour the character walks in {person.name}'s body, with their face and voice and none of "
        "their memories. Their own body lies still and unguarded. Afterwards "
        f"{person.name} recalls it only as a dream."
    ]


def _crowd_kneels(sim: Simulation, wanted: RareUse) -> list[str]:
    person = trust.known(sim.state, wanted.target) if wanted.target else None
    if person is None and wanted.choice:
        raise Rejected("choice is how a known person in the crowd takes it; name them as the target")
    if person is not None:
        if wanted.choice not in TEMPERS:
            raise Rejected(f"choice must be how {person.name} remembers it: one of {list(TEMPERS)}")
        trust.check_deed(person, "kindness", _KNELT)
    told = told_today(sim, "A crowd you made kneel has not forgotten it")
    hook = add_engine_hook(
        sim, told, "when word of it spreads, or someone who knelt meets the character again", "Kneel"
    )
    words = ["Everyone within hearing kneels, and rises when the character lets them. They won't forget it."]
    if person is not None:
        kind = "kindness" if wanted.choice == "awe" else "slight"
        words.append(f"{person.name} is now {trust.remember(sim, person, kind, _KNELT)}.")
    return [*words, f"The thread is hook {hook}."]


def _stands_still(sim: Simulation, wanted: RareUse) -> list[str]:
    return [
        "One moving thing the character can see stops at once, whatever its size, and hangs or stands still "
        "for a few breaths. Then it moves on as it would have."
    ]


_FOUND = 80  # Letters that may name what Uncover the Past lays bare.


def _uncovers(sim: Simulation, wanted: RareUse) -> list[str]:
    """What it lays bare stays in the story as a thread of its own."""
    found = " ".join((wanted.target or "").split())
    if not found or len(found) > _FOUND:
        raise Rejected(f"target must say what the ground gives up, in {_FOUND} letters at most")
    told = told_today(sim, f"The ground gave up what it had covered: {found}")
    hook = add_engine_hook(sim, told, "when the character goes in, or comes back here", "Uncover the Past")
    return [
        f"The ground pours away from what it has covered: {found}. The character learns what was here "
        "before, and the way in is open. It stays open.",
        f"The thread is hook {hook}.",
    ]


_OUTSIDE: dict[str, Callable[[Simulation, RareUse], list[str]]] = {
    BORROW: _walk_as,
    KNEEL: _crowd_kneels,
    STOP: _stands_still,
    UNCOVER: _uncovers,
}


# What the player and the narrator see -----------------------------------------------------------------------


def chips(state: GameState) -> list[str]:
    """What is on in the fight, in the player's words."""
    fight, found = state.fight, []
    if fight is None:
        return []
    if left := fight.own.get(_LAW):
        found.append(f"{fight.own_words[_BANNED].capitalize()} is forbidden: {_turns(left)}")
    if left := fight.own.get(_DANCING):
        found.append(f"Every foe does what you do: {_turns(left)}")
    if (foe := _borrowed(fight)) is not None:
        found.append(f"You are in {foe.name}'s body for 1 more turn")
    return found


def cut_by_trick(fight: Fight) -> bool:
    """Whether a trick cut a foe off in this fight, so that no wall is spoken of (D-254)."""
    return any("cut_off" in (t.result, t.then) for t in fight.tricks)


def no_wall(fight: Fight, foe: Foe) -> bool:
    """Whether what keeps this foe apart is no wall: a trick, a bank of earth, or that the character has
    dragged another foe off (MF16)."""
    return cut_by_trick(fight) or bool(foe.own.get(BANK) or foe.own.get(APART))


def foe_note(state: GameState, foe: Foe) -> str:
    """What stops a foe's shown move, beside it."""
    fight = state.fight
    if foe.walled:
        where = "cut off from you" if fight is not None and no_wall(fight, foe) else "behind the wall"
        return f"{where}: {_turns(foe.wall_left)}"
    if fight is not None and foe is _borrowed(fight):
        return "you are in its body"
    return ""


_ASKS_IN_FIGHT = {
    SPLIT: "foes are the ids that stay on the character's side; the others are walled off.",
    HARE: "target is the foe.",
    STOP: "target is the foe.",
    SWING: "target is the foe swung, other the foe it hits.",
    LAW: "choice is striking, guarding or running.",
    BORROW: "target is the foe stepped into, other the foe it strikes; on the second turn only other.",
}
_ASKS_OUTSIDE = {
    BORROW: "target is a known person.",
    KNEEL: "it takes a crowd. If a known person is in it, target is that person and choice is awe or "
    "resentment, as fits how they are.",
    UNCOVER: "target is what lay under the ground here, in a few words, such as a cellar door or a lost "
    "house: something old that fits the place.",
}


def lines(state: GameState, data: GameData) -> list[str]:
    """For the narrator: what each ready one asks for, and what is on, which suggestions must heed."""
    fight, asked = state.fight, _ASKS_IN_FIGHT if state.fight is not None else _ASKS_OUTSIDE
    calls = [f"{row.name}: {asked[i]}" for i in state.rare_ready if i in asked and (row := rare.row(data, i))]
    if fight is None:
        return calls
    found = calls + [f"{c}." for c in chips(state)]
    if fight.own.get(_DANCING):
        found.append(
            "While it lasts a foe's shown move does not hold: if the character attacks, all of them strike "
            "unguarded; on any other move none of them strikes."
        )
    if fight.own.get(_LAW):
        found.append("Whoever does it, the character too, is hurt for it.")
    if (foe := _borrowed(fight)) is not None:
        found.append(
            f"Using Borrow a Body again now moves {foe.name} once more, at no use spent; any other move "
            "brings the character back to their own body."
        )
    for foe in [f for f in fight.standing if f.walled]:
        where = "cut off from the character" if no_wall(fight, foe) else "behind a wall"
        found.append(f"{foe.name} is {where} for {_turns(foe.wall_left)}.")
    return found


def breach_cost(state: GameState, data: GameData, move: str, skill_form: str | None = None) -> int:
    """The HP a fight move costs because One Law forbids it, or 0."""
    fight = state.fight
    if fight is None or not fight.own.get(_LAW) or (move == "flee" and skill_form == "move"):
        return 0
    act = {"attack": "striking", "guard": "guarding", "flee": "running"}.get(move)
    if act is None or act != fight.own_words.get(_BANNED):
        return 0
    return math.ceil(state.max_hp * int(rare.params(data, LAW)["self_percent"]) / 100)


def move_note(state: GameState, data: GameData, move: str, skill_form: str | None = None) -> str:
    """What a fight move costs or gains by what is on, for the line under it; empty when nothing is."""
    fight = state.fight
    if fight is None:
        return ""
    if lost := breach_cost(state, data, move, skill_form):
        return f" The law forbids it: it costs you {lost} HP."
    if fight.own.get(_DANCING):
        if move == "attack":
            return " Every foe strikes as you do, the one you hit too, with its guard down."
        return " Every foe does as you do, so none strikes."
    return ""


# Parts ------------------------------------------------------------------------------------------------------


def _turns(n: int) -> str:
    return f"{n} more turn{'' if n == 1 else 's'}"


def _names(foes: Sequence[Foe]) -> str:
    names = [f.name for f in foes]
    return " and ".join(p for p in (", ".join(names[:-1]), names[-1]) if p)


def _minions(foes: Sequence[Foe]) -> list[Foe]:
    return [f for f in foes if f.threat == "minion"]


def _named(wanted: RareUse) -> list[str]:
    return [i for i in (wanted.target, wanted.other, *wanted.foes) if i]


def _foe(fight: Fight, foe_id: str) -> Foe:
    found = next((f for f in fight.reachable if f.id == foe_id), None)
    if found is None:
        raise Rejected(f"name a foe within reach: one of {[f.id for f in fight.reachable]}")
    return found


def _borrowed(fight: Fight) -> Foe | None:
    """The foe whose body the character may still move this turn."""
    return next((f for f in fight.reachable if f.own.get(_MINE) == fight.exchange), None)


def _resists(sim: Simulation, foe: Foe, params: Params) -> bool:
    return foe.threat == "elite" and sim.rng.roll("world", 100) <= int(params["elite_resists"])


def _hit(sim: Simulation, foe: Foe, hits: int, skill: str, size: int | None = None) -> list[str]:
    if hits <= 0:
        return [f"{foe.name}'s guard turns it."]
    row = rare.row(sim.rules.data, skill)
    assert row is not None
    told = rare.taken(foe, rare.hit(sim, foe, hits, row, size))
    wake(sim, foe)
    return [f"{told}."]


def rows(state: GameState, data: GameData) -> dict[str, str]:
    """What the page adds under an ability: nothing, since what is on shows in the fight."""
    return {}


HANDLERS = {i: Handler(_use, goes_on=goes_on if i == BORROW else None) for i in (*_IN_FIGHT, UNCOVER)}
