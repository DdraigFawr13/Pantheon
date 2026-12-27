"""The Legendary Talents that act in a fight (docs/specs/legendary-talents.md, MF3.S2.2, D-207).

What they keep during a fight is in `Fight.talent_marks`, which one event, `talent_marked`, sets. All or
Nothing and Two at Once are called on with a move, so `talent_moves` settles whether they can be; the rest
run by themselves, but for A Skill for a Life, which asks the player (`Simulation.forget`). The numbers are
the Talent's params. `combat`, `tools` and `talent_moves` call these where the moment comes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import affinity, foe_hp, talent_draw, talent_limits, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN
from pantheon.engine.state import Fight, Foe, GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import known_skills
from pantheon.world.schemas import GameData, Skill

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

ALL, TWO = "all", "two"  # The acts called on with an attack (`talents.CALLED`).
# Keys of `Fight.talent_marks`; those that end in ":" go before a foe, a skill or a move.
_OWED, _OWED_AT, _USED, _STORED = "owed:", "owed_at", "used:", "stored"
_SECOND, _FIRST, _STOPPED = "second", "first:", "stopped:"
OFF_MOVES = {"guard": "guarding", "mend": "mending", "flee": "running away"}  # What Swear It Off may name.


def _held(state: GameState, data: GameData, kind: str) -> Held | None:
    """The Talent of this kind, while a fight is on."""
    return one(state, data, kind) if state.fight is not None else None


def _mark(sim: Simulation, marks: dict[str, int], tag: str = "") -> None:
    """Set marks (0 takes one off). `tag` is the Ledger's line."""
    sim.emit("talent_marked", {"set": marks, **({"tag": tag} if tag else {})})


# On a check -------------------------------------------------------------------------------------------------


def check_bonus(
    state: GameState, data: GameData, move: str | None, skill: str | None
) -> list[tuple[str, int]]:
    """Never Twice: more for a skill or move new to this fight, less for one that is not. Two at Once: less
    for the second attack. Swear It Off: a bonus on every roll of a fight while something is given up."""
    if move is None:
        return []
    found = []
    if (new := _held(state, data, "never_twice")) is not None:
        found.append((new.label, int(new.params["used" if is_used(state, move, skill) else "new"])))
    if (two := _held(state, data, "two_at_once")) is not None:
        assert state.fight is not None
        found += [(two.label, int(two.params["second"]))] if _second_due(state.fight) else []
    if state.sworn_off and (off := _held(state, data, "swear_off")) is not None:
        found.append((off.label, int(off.params["bonus"])))
    return found


def _way(move: str, skill: str | None) -> str:
    return _USED + (skill or move).strip().lower()


def is_used(state: GameState, move: str, skill: str | None) -> bool:
    """Never Twice: whether this skill, or this move with none, has been used in the fight."""
    return state.fight is not None and _way(move, skill) in state.fight.talent_marks


def note_used(sim: Simulation, args: FightMove) -> None:
    """Never Twice: this skill or move has been used in the fight, whether it rolled or not."""
    held = _held(sim.state, sim.rules.data, "never_twice")
    if held is not None and not is_used(sim.state, args.move, args.skill):
        _mark(sim, {_way(args.move, args.skill): 1})


# An attack --------------------------------------------------------------------------------------------------


def check_call(state: GameState, act: str | None, foe: Foe | None, name: str) -> None:
    """Refuse a call on All or Nothing or Two at Once that cannot be."""
    assert state.fight is not None
    if act == ALL and foe is not None and foe.hits_left < 2:
        raise Rejected(f"{name} needs a foe with more than {foe.hit_hp} HP left")
    if act == TWO and state.fight.extra_move:
        raise Rejected(f"{name} is called on with a turn's first move")


def struck(state: GameState, data: GameData, outcome: Outcome, hits: int, act: str | None) -> int:
    """An attack's hits on its target: All or Nothing doubles a clean one's and takes any other's; No Wasted
    Blow adds what missed attacks left to a clean one."""
    if act == ALL:
        return hits * int(_all(state, data)["times"]) if outcome in CLEAN else 0
    if outcome in CLEAN and _held(state, data, "no_wasted_blow") is not None:
        return hits + kept(state, data)
    return hits


def _all(state: GameState, data: GameData) -> dict[str, Any]:
    """All or Nothing's params, once it is called on."""
    held = one(state, data, "all_or_nothing")
    assert held is not None
    return held.params


def kept(state: GameState, data: GameData) -> int:
    """No Wasted Blow: the hits missed attacks left for the next clean one."""
    if _held(state, data, "no_wasted_blow") is None:
        return 0
    assert state.fight is not None
    return state.fight.talent_marks.get(_STORED, 0)


def after_attack(sim: Simulation, outcome: Outcome) -> list[str]:
    """No Wasted Blow: a miss is kept, and a clean attack has used up what was."""
    state = sim.state
    held = _held(state, sim.rules.data, "no_wasted_blow")
    if held is None:
        return []
    assert state.fight is not None
    stored, name = kept(state, sim.rules.data), held.label
    if outcome in CLEAN and stored:
        said = f"{name}: {_hits(stored)} from the blows that missed"
        _mark(sim, {_STORED: 0}, said)
        return [f"{said}."]
    if outcome is Outcome.FAILURE and stored < int(held.params["most"]):
        said = f"{name}: the next clean attack takes {_hits(stored + 1)} more"
        _mark(sim, {_STORED: stored + 1}, said)
        return [f"{said}."]
    return []


def _hits(n: int) -> str:
    return f"{n} hit{'' if n == 1 else 's'}"


def holds_back(sim: Simulation, dropped: int) -> list[str]:
    """Who Is Next: an attack that felled a foe stops every blow of the turn. Empty when it does not."""
    state = sim.state
    held = _held(state, sim.rules.data, "who_is_next")
    if not dropped or held is None:
        return []
    assert state.fight is not None
    if not state.fight.standing:
        return []
    said = f"{held.label}: the others hold back this turn"
    _mark(sim, {}, said)
    return [f"{said}."]


def first_of_two(sim: Simulation, outcome: Outcome, target: str | None, skill: Skill | None) -> None:
    """Two at Once: the second attack is owed, and a clean first one has stopped its target's blow."""
    fight = sim.state.fight
    assert fight is not None
    stopped = {_STOPPED + str(target): fight.exchange} if outcome in CLEAN else {}
    spent = {_FIRST + skill.id: fight.exchange} if skill is not None else {}
    _mark(sim, {_SECOND: fight.exchange, **spent, **stopped})


def check_second(state: GameState, move: str, skill: Skill | None) -> None:
    """The second of the two is an attack with a skill of its own. A plain one is always open, so the turn
    can always be finished."""
    fight = state.fight
    if fight is None or not _second_due(fight):
        return
    if move != "attack":
        raise Rejected("the second of the two attacks comes first, before the foes strike")
    if skill is not None and fight.talent_marks.get(_FIRST + skill.id) == fight.exchange:
        raise Rejected("each of the two attacks has its own skill: use another, or a plain attack")


def _second_due(fight: Fight) -> bool:
    return fight.extra_move and fight.talent_marks.get(_SECOND) == fight.exchange


def still_strikes(fight: Fight, foe: Foe) -> bool:
    """Whether the first of two attacks left this foe its blow."""
    return fight.talent_marks.get(_STOPPED + foe.id) != fight.exchange


# The blows --------------------------------------------------------------------------------------------------


def worsened(state: GameState, data: GameData, act: str | None, outcome: Outcome | None, percent: int) -> int:
    """All or Nothing: called and not clean, so what lands this turn hurts more."""
    if act != ALL or outcome in CLEAN:
        return percent
    return math.ceil(percent * (100 + int(_all(state, data)["worse"])) / 100)


def delay(sim: Simulation, percent: int, blows: dict[str, int], over: bool) -> tuple[int, list[str]]:
    """Late Wounds: what gets through now is owed to the next turn, by each foe's share of it, and what was
    owed lands, but for the foes out of the fight by now. `blows` is what each foe's blow would cost, and
    `over` that the character has got away, so nothing owed is ever paid. Returns (the points that
    land now, the words). Marks are in hundredths of a point."""
    state = sim.state
    held = _held(state, sim.rules.data, "late_wounds")
    if held is None:
        return percent, []
    fight, name = state.fight, held.label
    assert fight is not None
    marks, up = fight.talent_marks, {f.id for f in fight.standing}
    owed = {k.removeprefix(_OWED): n for k, n in marks.items() if k.startswith(_OWED)}
    if marks.get(_OWED_AT) != fight.exchange - 1:
        owed = {}  # From before a turn spent Downed: its moment has passed.
    due = 0 if over else math.ceil(sum(n for i, n in owed.items() if i in up) / 100)
    total = sum(blows.values())
    fresh = {i: percent * 100 * n // total for i, n in blows.items() if n} if total and percent else {}
    words = [
        f"{name}: {f.name}'s last blow never hurts." for f in fight.foes if f.id in owed and f.id not in up
    ]
    if fresh and not over:
        words.append(f"{name}: what got through hurts next turn, unless whoever struck is out of it by then.")
    old = {k: 0 for k in marks if k.startswith(_OWED)}
    if old or fresh:
        new = {_OWED + i: n for i, n in fresh.items()}
        _mark(sim, {**old, **new, _OWED_AT: fight.exchange if fresh else 0}, " ".join(words).rstrip("."))
    return due, words


def owes(state: GameState, foe: Foe) -> bool:
    """Whether Late Wounds holds back a blow of this foe's."""
    return state.fight is not None and _OWED + foe.id in state.fight.talent_marks


def owed_now(state: GameState, data: GameData) -> int:
    """HP that Late Wounds holds back for the next turn, if every foe that struck is still there."""
    fight = state.fight
    if fight is None or fight.talent_marks.get(_OWED_AT) != fight.exchange - 1:
        return 0
    up = {_OWED + f.id for f in fight.standing}
    due = math.ceil(sum(n for k, n in fight.talent_marks.items() if k in up) / 100)
    return data.combat.blow_cost(state.tier, due)


# A Skill for a Life -----------------------------------------------------------------------------------------


def can_forget(state: GameState, data: GameData) -> list[str]:
    """The fight skills the character could give up to stay standing now; none once it is used this fight."""
    held = _held(state, data, "skill_for_life")
    if held is None or not talents.fight_left(state, held):
        return []
    rows = known_skills(state, data)
    return [s for s in state.skills if s in rows and talent_draw.in_fights(data, rows[s])]


def stay_up(sim: Simulation, amount: int) -> int:
    """A blow of `amount` would bring the character down: ask for a skill to forget. Returns the HP the blow
    takes after all."""
    state, data = sim.state, sim.rules.data
    options = can_forget(state, data)
    chosen = sim.forget(options) if options and sim.forget is not None else None
    held = _held(state, data, "skill_for_life")
    if chosen is None or chosen not in options or held is None:
        return amount
    keep = max(1, math.ceil(state.max_hp * int(held.params["hp_percent"]) / 100))
    row = known_skills(state, data)[chosen]
    sim.emit(
        "skill_forgotten",
        {
            "skill": chosen,
            "skill_name": row.name,
            "talent": held.id,
            "name": held.label,
            "heal": max(0, keep - state.hp),
            "hp": keep,
        },
    )
    return max(0, state.hp - keep)


def forgot_words(events: Sequence[tuple[str, dict[str, Any]]]) -> list[str]:
    return [
        f"A blow that would bring the character down does not: {p['skill_name']} is forgotten for good, and "
        f"the character stays up at {p['hp']} HP."
        for t, p in events
        if t == "skill_forgotten"
    ]


# Swear It Off -----------------------------------------------------------------------------------------------


def uses_off(
    state: GameState,
    data: GameData,
    off: str,
    move: str | None,
    skill: Skill | None,
    purpose: str = "",
    choice: str | None = None,
) -> bool:
    """Whether this move, cast or roll is what was given up. A step stays in the fight, so it is no flight."""
    if off == "mend":
        return purpose == "mend" or (skill is not None and skill.form == "mend")
    if off in OFF_MOVES:
        from pantheon.engine import way_out  # It reads the skills' rules, which read this module.

        return move == off and not (off == "flee" and way_out.stays(state, data, skill, choice))
    return skill is not None and off in skill.affinities


def check_off(
    state: GameState,
    data: GameData,
    move: str | None,
    skill: Skill | None,
    purpose: str = "",
    choice: str | None = None,
) -> None:
    """Refuse what the character swore off, so that breaking it is always the player's own choice."""
    off = state.sworn_off
    if off and uses_off(state, data, off, move, skill, purpose, choice):
        raise Rejected(
            f"the character swore off {off_words(data, off)}. Ask the player: only they may break it, with "
            "`session swear-off break`"
        )


def off_words(data: GameData, off: str) -> str:
    return OFF_MOVES.get(off) or data.affinities.label(off)


def can_swear_off(state: GameState, data: GameData) -> list[str]:
    """What the character uses and so could give up: guarding and running away, mending with a Mend on the
    sheet, and each awake affinity with a skill on the sheet."""
    rows = known_skills(state, data)
    mine = [rows[s] for s in state.skills if s in rows]
    awake = affinity.awake(state) if affinity.on(state) else state.affinities
    used = {a for s in mine if talent_draw.in_fights(data, s) for a in s.affinities}
    mends = ["mend"] if any(s.form == "mend" for s in mine) else []
    return ["guard", *mends, "flee", *sorted(a for a in awake if a in used)]


def swear_off(sim: Simulation, wanted: str) -> None:
    """A player command: give one thing up, or `break` it, which silences the Talent (D-207)."""
    state, data = sim.state, sim.rules.data
    held = talents.ready(state, data, "swear_off")
    name, wanted = held.label, wanted.strip().lower()
    if wanted == "break":
        if not state.sworn_off:
            raise Rejected("nothing has been sworn off")
        sim.emit(
            "sworn_off", {"to": "", "tag": f"{name}: {off_words(data, state.sworn_off)} is taken up again"}
        )
        talent_limits.silence(sim, held)
        return
    if state.sworn_off:
        raise Rejected(
            f"{off_words(data, state.sworn_off)} is sworn off already; it holds until it is broken"
        )
    if state.fight is not None:
        raise Rejected(f"{name} is settled outside a fight")
    named = {data.affinities.label(a).lower(): a for a in data.affinities.all_named()}
    wanted, options = named.get(wanted, wanted), can_swear_off(state, data)
    if wanted not in options:
        raise Rejected(f"the character can swear off one of: {', '.join(options)}")
    sim.emit("sworn_off", {"to": wanted, "tag": f"{name}: no more {off_words(data, wanted)}"})


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent is doing at this moment, after its rule on the sheet, with a space in front."""
    fight, kind = state.fight, held.kind
    if kind == "swear_off":
        if state.sworn_off:
            return f" Given up now: {off_words(data, state.sworn_off)}."
        return f" Nothing is given up yet; you could give up: {', '.join(can_swear_off(state, data))}."
    if fight is None:
        return ""
    if kind == "late_wounds" and (owed := owed_now(state, data)):
        return f" Due next: {owed} HP, less for each foe out of the fight by then."
    if kind == "no_wasted_blow" and (stored := kept(state, data)):
        return f" Kept now: {stored * foe_hp.hit(state, data)} more HP."
    if kind == "skill_for_life" and held.in_fight(state).uses:
        return " Used this fight."
    return ""
