"""Tricks in a fight: an idea with the place, a thing or a skill (MF16.S2, D-254; docs/specs/tricks.md).

The narrator names facts and the engine grades them. A trick is checked and graded once, when it is typed or
offered (`grade`, which reads the told scenes); from then on the card, the modifier and the roll read what was
stored, and `check` looks at the state alone. The sizes are in `world/data/fight_tricks.yaml`.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from pantheon.engine import new_talents
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition, has_effect
from pantheon.engine.offers import plain
from pantheon.engine.own import ways
from pantheon.engine.own.parts import note
from pantheon.engine.state import WALLED, Fight, Foe, GameState, Ground, LastCast, TrickDone
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import FightTricks, GameData, Skill, TrickFit, TrickResult

Result = Literal[
    "pinned", "down", "blinded", "unguarded", "disarmed", "cut_off", "ground", "opening", "cover"
]
Under = Literal["icy", "wet", "dark", "overgrown", "broken"]
MOVE = "trick"
GROUND = "ground"
YOURS = "you"  # `TrickDone.whose` for a thing of the character's own.
_FITS: tuple[Literal["poor", "fair", "good"], ...] = ("poor", "fair", "good")
_COMMON = {"that", "with", "from", "this", "into", "over", "their", "there"}
_ARTICLE = re.compile(r"^(?:the|a|an|my|your|his|her|its|their)\s+", re.I)
LEFT_TURNS = 6  # How many story turns a cast outside a fight may matter in one that starts there.
_MOST_SHOWN = 3  # Told sentences a refused quote is answered with.


class Graded(BaseModel):
    """How well a trick fits, and why, as it was settled when the player first saw it."""

    fit: Literal["good", "fair", "poor"]
    helps: str = ""
    against: list[str] = Field(default_factory=list)
    first: bool = False  # Another wording fitted better, but this is the fit that was shown first this turn.


class FightTrick(BaseModel):
    """What the trick does and what it is done with. State facts only: the engine judges the fit."""

    model_config = ConfigDict(extra="ignore")

    result: Result = Field(
        description="What happens if it works, the nearest to what the player wants. pinned: it can't attack "
        "or block next turn; down: knocked over; blinded; unguarded: it can't block; disarmed; cut_off: "
        "neither can reach the other next turn; ground: the ground changes; opening: the next clean attack "
        "hurts more, for a trick that would plainly hurt; cover: no attack reaches the character this turn."
    )
    ground: Under | None = Field(default=None, description="With result ground: what it becomes.")
    then: Result | None = Field(
        default=None,
        description="A second result that the player's own idea has as well; it comes on a Triumph only.",
    )
    then_ground: Under | None = Field(default=None, description="With then ground: what it becomes.")
    uses: Literal["told", "place", "ground", "foe_gear", "carried", "skill"] = Field(
        description="What it is done with. told: a thing a scene named; place: a plain part of a place that "
        "a scene named, itself not named; ground: what they stand on; foe_gear: what the target wears or "
        "carries; carried: a thing on the sheet; skill: the skill alone."
    )
    thing: str | None = Field(
        default=None, description="That thing in 1 to 6 words; leave out for uses skill or ground."
    )
    seen: str | None = Field(
        default=None,
        description="For told and place, and a creature's foe_gear: 2 to 12 words copied exactly from a "
        "scene the player has read; for told a word of `thing` is among them.",
    )
    helps: str | None = Field(
        default=None,
        description="Only if something makes it likelier: 2 to 12 words copied exactly from a scene, about "
        "another fact than seen (no word of seen in them) and not one that helped a trick before in this "
        "fight; or the name of the ground or of a condition the target has.",
    )
    against: Literal["size", "reach", "stretch"] | None = Field(
        default=None,
        description="Only if something makes it less likely. size: the target is far too big or strong for "
        "it; reach: the thing is near neither the foe nor the character; stretch: the thing or skill does "
        "not really do that. Never stretch for a use that the skill's own line names.",
    )
    graded: Annotated[Graded | None, SkipJsonSchema()] = (
        None  # The engine's; one a narrator sends is dropped.
    )


class LeftBehind(BaseModel):
    """What a clean cast from just before the fight does in it (MF16.S4)."""

    model_config = ConfigDict(extra="ignore")

    result: Literal["ground", "opening"] = Field(
        description="ground: they fight on what the cast left; opening: the first clean attack hurts more."
    )
    ground: Under | None = Field(default=None, description="With result ground: what it became.")


def rules(data: GameData) -> FightTricks:
    if data.fight_tricks is None:
        raise Rejected("no fight takes a trick in this world")
    return data.fight_tricks


# What it is done with ---------------------------------------------------------------------------------------


def called(trick: FightTrick) -> str:
    """The thing in the narrator's words, without mark-up or an article: "iron chandelier"."""
    if trick.uses == GROUND:
        return GROUND
    if trick.uses == "skill":
        return ""
    said = " ".join(re.sub(r"[*_`<>\[\]\"]", "", trick.thing or "").split()).strip(" .,;:")
    return _ARTICLE.sub("", said)


def _whose(trick: FightTrick, target: str | None) -> str:
    return {"foe_gear": target or "", "carried": YOURS}.get(trick.uses, "")


def _same_thing(thing: str, other: str) -> bool:
    mine, theirs = plain(thing).split(), plain(other).split()
    return bool(mine and theirs) and mine[-1] == theirs[-1]


def _small(state: GameState, data: GameData) -> list[str]:
    return [thing for thing, _ in ways.in_hand(state, data)]


def carried(state: GameState, data: GameData, thing: str) -> tuple[str | None, bool]:
    """The thing on the character's sheet that these words mean: its item id, None for one the story gave
    them, and whether it is used up. Rejected when they carry none."""
    items = [(i, item) for i, n in state.inventory.items() if n > 0 and (item := data.item_of(i)) is not None]
    names = [(i, item.name, item.kind == "consumable") for i, item in items]
    names += [(i, state.own_names[i], False) for i, _ in items if i in state.own_names]
    names += [(i, i.replace("_", " "), item.kind == "consumable") for i, item in items]
    told = [(None, name, False) for name in (*(g.name for g in state.given), *_small(state, data))]
    rows: list[tuple[str | None, str, bool]] = [*names, *told]
    exact = [r for r in rows if plain(r[1]) == plain(thing)]
    found = exact or [r for r in rows if _same_thing(r[1], thing)]
    if not found:
        raise Rejected(f"the character carries no {thing}")
    return found[0][0], found[0][2]


def _check_thing(state: GameState, data: GameData, trick: FightTrick, target: str | None) -> None:
    fight, thing = _fight(state), called(trick)
    if trick.uses != "skill" and not 1 <= len(thing.split()) <= 6:
        raise Rejected("a trick names its thing in 1 to 6 words")
    if trick.uses == "carried":
        carried(state, data, thing)
    whose = _whose(trick, target)
    if thing and any(t.whose == whose and _same_thing(t.thing, thing) for t in fight.tricks):
        raise Rejected(
            f"the {plain(thing).split()[-1]} has served one trick in this fight; use another thing"
        )


# What it does -----------------------------------------------------------------------------------------------


def _fight(state: GameState) -> Fight:
    assert state.fight is not None
    return state.fight


def parts(trick: FightTrick) -> Iterator[tuple[str, str | None]]:
    """What it does and which ground it lays: the result, then the one for a Triumph."""
    yield trick.result, trick.ground if trick.result == GROUND else None
    if trick.then is not None:
        yield trick.then, trick.then_ground if trick.then == GROUND else None


def spent(fight: Fight) -> set[str]:
    """The results that have worked in this fight."""
    return {r for t in fight.tricks for r in (t.result, t.then) if r is not None}


def left(state: GameState, data: GameData) -> list[str]:
    return [r for r in rules(data).results if r not in spent(_fight(state))]


def needs_target(data: GameData, trick: FightTrick) -> bool:
    return trick.uses == "foe_gear" or any(rules(data).results[r].on_foe for r, _ in parts(trick))


def _check_result(state: GameState, data: GameData, result: str, under: str | None, foe: Foe | None) -> None:
    fight, row = _fight(state), rules(data).results[result]
    if result in spent(fight):
        raise Rejected(
            f"{row.used} has worked once in this fight; left: {', '.join(left(state, data)) or 'none'}"
        )
    if result == GROUND:
        if under is None:
            raise Rejected(f"name the ground it becomes: one of {sorted(data.grounds)}")
        if fight.ground is not None and fight.ground.id == under:
            raise Rejected(f"they stand on {data.grounds[under].name.lower()} already")
    if foe is None or not row.on_foe:
        return
    if row.condition is not None and foe.conditions.get(row.condition, 0) > 0:
        raise Rejected(f"{foe.name} {row.now} already")
    known = data.condition_of(row.condition or "")
    if known is not None and known.effect == "no_blow" and (foe.foiled or has_effect(data, foe, "no_blow")):
        raise Rejected(f"{foe.name} can't attack as it is, so pinning it does nothing")


def check(
    state: GameState,
    data: GameData,
    trick: FightTrick,
    target: str | None,
    foe: Foe | None,
    skill: str | None,
) -> None:
    """Refuse a trick that cannot be, from state alone, before anything rolls or is spent (GAME-02)."""
    fight = _fight(state)
    if trick.uses == "skill" and skill is None:
        raise Rejected("uses skill needs the skill")
    if skill is not None and any(t.skill == skill for t in fight.tricks):
        raise Rejected(f"{skill} has served one trick in this fight; use another skill, or none")
    _check_thing(state, data, trick, target)
    if trick.then == trick.result:
        raise Rejected("then is another result than the first; leave it out if there is none")
    for result, under in parts(trick):
        _check_result(state, data, result, under, foe)
    if trick.helps and _repeats(state, data, trick.helps, fight.trick_helps):
        raise Rejected("helps has helped a trick in this fight already; name another fact, or leave it out")


# How well it fits -------------------------------------------------------------------------------------------


def _long_words(text: str) -> set[str]:
    return {w for w in plain(text).split() if len(w) >= 4} - _COMMON


def _names_it(quote: str, thing: str) -> bool:
    """Whether a quote holds a word of the thing: one of 4 letters or more, or the whole of a shorter one."""
    words = _long_words(thing)
    return bool(words & set(plain(quote).split())) if words else f" {plain(thing)} " in f" {plain(quote)} "


def check_told(told: Sequence[str], quote: str, field: str, about: str) -> None:
    """Refuse words that no told scene has, with what the scenes do say of the thing."""
    said = plain(quote)
    if not 2 <= len(said.split()) <= 12:
        raise Rejected(f"{field} is 2 to 12 words copied from a scene")
    if any(f" {said} " in f" {plain(scene)} " for scene in told):
        return
    near = [s for scene in reversed(told) for s in _sentences(scene) if about and _names_it(s, about)]
    shown = "; ".join(f'"{s}"' for s in near[:_MOST_SHOWN])
    raise Rejected(
        f"no scene the player has read has the words of {field}"
        + (f"; of the {about} they say: {shown}" if shown else "; copy them exactly, or use another thing")
    )


def _sentences(scene: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])[\"'\u201d]?\s+|\n+", scene) if s.strip()]


def _named(state: GameState, data: GameData, helps: str, foe: Foe | None) -> str:
    """The ground or a condition of the target that `helps` names exactly, in the card's words."""
    said, fight = plain(helps), _fight(state)
    row = data.grounds.get(fight.ground.id) if fight.ground is not None else None
    if row is not None and fight.ground is not None and said in (plain(fight.ground.id), plain(row.name)):
        return f"the {row.name.lower()}"
    for c, n in foe.conditions.items() if foe is not None else ():
        known = data.condition_of(c)
        if n > 0 and foe is not None and known is not None and said in (plain(c), plain(known.name)):
            return f"{foe.name} is {known.name}"
    return ""


def _is_name(data: GameData, helps: str) -> bool:
    """Whether it is the name of some ground or condition, which is compared whole."""
    rows = [(g, r.name) for g, r in data.grounds.items()] + [(c.id, c.name) for c in data.conditions]
    return plain(helps) in {plain(n) for row in rows for n in row}


def _repeats(state: GameState, data: GameData, helps: str, before: Sequence[str]) -> bool:
    if _is_name(data, helps):
        return plain(helps) in {plain(b) for b in before}
    mine = _long_words(helps)
    return any(plain(b) == plain(helps) or mine & _long_words(b) for b in before if not _is_name(data, b))


def grade(
    told: Sequence[str],
    state: GameState,
    data: GameData,
    trick: FightTrick,
    foe: Foe | None,
    skill: Skill | None,
) -> Graded:
    """The fit, from the facts that were named: fair, a step up for what helps, a step down for what is
    against it and for a thing that no scene named. The steps are added up first."""
    thing, seen = called(trick), None
    creature = trick.uses == "foe_gear" and foe is not None and foe.creature is not None
    if trick.uses in ("told", "place") or creature:
        if not trick.seen:
            raise Rejected(f"uses {trick.uses} needs seen: words copied from a scene the player has read")
        seen = trick.seen
        check_told(told, seen, "seen", thing)
        if trick.uses == "told" and not _names_it(seen, thing):
            raise Rejected(
                f"seen must hold a word of the thing: {thing}; if no scene named it, uses is place"
            )
    helps = ""
    if trick.helps:
        helps = _named(state, data, trick.helps, foe)
        if not helps:
            check_told(told, trick.helps, "helps", thing)
            if seen is not None and _long_words(trick.helps) & _long_words(seen):
                raise Rejected("helps shares a word with seen; name another fact, or leave it out")
            helps = f'"{" ".join(trick.helps.split()).strip(chr(34))}"'
    does = skill.name if skill is not None else f"the {thing}"
    against = {
        "size": "it is far too big for this",
        "reach": "it is out of easy reach",
        "stretch": f"{does} does not really do that",
    }
    why = [against[trick.against]] if trick.against else []
    why += [f"no scene has mentioned the {thing} itself"] if trick.uses == "place" else []
    step = 1 + bool(helps) - len(why)
    return Graded(fit=_FITS[max(0, min(2, step))], helps=helps, against=why)


def no_better(graded: Graded, first: Graded) -> Graded:
    """The same result on the same target, worded anew in the same turn, never fits better than at first."""
    better = _FITS.index(graded.fit) > _FITS.index(first.fit)
    return Graded(fit=first.fit, first=True) if better else graded


def fit_of(trick: FightTrick, data: GameData) -> TrickFit:
    if trick.graded is None:
        raise Rejected("a trick's card is shown to the player before it rolls")
    return rules(data).fits[trick.graded.fit]


def extra(trick: FightTrick | None, data: GameData, state: GameState) -> tuple[tuple[str, int], ...]:
    """What the fit adds to the roll, by name, and what a small thing in the hand does (MF18.S7e)."""
    bonus = fit_of(trick, data).bonus if trick is not None else 0
    held: list[tuple[str, int]] = []
    if trick is not None and trick.uses == "carried":
        held = [more for thing, more in ways.in_hand(state, data) if _same_thing(thing, called(trick))]
    return (*((("It fits well", bonus),) if bonus else ()), *held[:1])


# Doing it ---------------------------------------------------------------------------------------------------


def note_told(sim: Simulation) -> None:
    """The first turn that is played with a fight on tells the player, once in a save, that ideas work."""
    if sim.state.fight is not None and not sim.state.tricks_told and sim.rules.data.fight_tricks is not None:
        sim.emit("tricks_told", {})


def use_up(sim: Simulation, trick: FightTrick) -> None:
    """A consumable thing is gone once the trick rolls."""
    if trick.uses != "carried":
        return
    item, used = carried(sim.state, sim.rules.data, called(trick))
    if used and item is not None:
        sim.emit("item_changed", {"item": item, "quantity": -1, "reason": "used"})


def land(
    sim: Simulation,
    trick: FightTrick,
    target: str | None,
    skill: str | None,
    outcome: Outcome,
    quick: bool = False,
) -> tuple[list[str], int]:
    """What a trick that has rolled does. Returns the words, and the percent of every blow it stops. A `quick`
    one takes no turn, so a good result stops only what the trick's own row does (D-258)."""
    if outcome is Outcome.FAILURE:
        return ["The trick fails: nothing comes of it."], 0
    fight, data = _fight(sim.state), sim.rules.data
    foe = next((f for f in fight.foes if f.id == target), None)
    done = list(parts(trick))[: 2 if outcome is Outcome.TRIUMPH else 1]
    rows = [rules(data).results[r] for r, _ in done]
    kept = TrickDone(
        result=trick.result,
        thing=called(trick),
        whose=_whose(trick, target),
        skill=skill,
        then=done[1][0] if len(done) > 1 else None,
    )
    cover = any(r.next_roll for r in rows)
    sim.emit(
        "trick_done",
        {
            "trick": kept.model_dump(),
            "helps": [trick.helps] if trick.helps else [],
            "used": [r.used for r in rows],
            **({"opening": True} if any(r.extra_hit for r in rows) else {}),
            **({"cover": fight.exchange + 1} if cover else {}),
            **({"on": foe.name} if foe is not None and any(r.on_foe for r in rows) else {}),
            **({"grounds": grounds} if (grounds := [g for _, g in done if g is not None]) else {}),
        },
    )
    words = [_do(sim, row, under, foe) for row, (_, under) in zip(rows, done, strict=True)]
    clean = outcome in (Outcome.TRIUMPH, Outcome.SUCCESS) and not quick
    words.append(new_talents.tricked(sim, foe))  # Follow the Trick (D-257).
    return ["The trick works.", *words], 100 if clean else max(r.stops for r in rows)


def last_cast(state: GameState, turn: int) -> LastCast | None:
    """The clean cast outside a fight that one starting now may still build on."""
    cast = state.last_cast
    near = cast is not None and cast.place == state.place and turn - cast.turn <= LEFT_TURNS
    return cast if near else None


def left_note(state: GameState, data: GameData, turn: int | None) -> str:
    """For the narrator's brief, while a cast could still matter in a fight."""
    cast = last_cast(state, turn) if turn is not None and state.fight is None else None
    if cast is None or data.fight_tricks is None:
        return ""
    name = next((s.name for s in data.skills if s.id == cast.skill), cast.skill)
    return (
        f"{name} worked here on {cast.target}: if a fight starts here by turn {cast.turn + LEFT_TURNS} and "
        "that matters in it, start_fight takes left, which says what it did."
    )


def check_left(state: GameState, left_: LeftBehind, turn: int) -> None:
    if last_cast(state, turn) is None:
        raise Rejected(
            f"no clean cast was made here in the last {LEFT_TURNS} turns, so nothing is left of it"
        )
    if left_.result == GROUND and left_.ground is None:
        raise Rejected("name the ground it became")


def take_left(sim: Simulation, left_: LeftBehind) -> str:
    """The cast's result as the fight begins, with no roll. It uses up that result and that skill."""
    cast, row = sim.state.last_cast, rules(sim.rules.data).results[left_.result]
    assert cast is not None
    done = TrickDone(result=left_.result, skill=cast.skill)
    under = left_.ground if left_.result == GROUND else None
    said = {"trick": done.model_dump(), "helps": [], "used": [row.used], "left": True}
    said |= {"opening": True} if row.extra_hit else {}
    said |= {"grounds": [under]} if under is not None else {}
    sim.emit("trick_done", said)
    return _do(sim, row, under, None)


def _do(sim: Simulation, row: TrickResult, under: str | None, foe: Foe | None) -> str:
    fight, data = _fight(sim.state), sim.rules.data
    if under is not None:
        ground = Ground(id=under, since=fight.exchange, trick=True)
        name = data.grounds[under].name
        sim.emit("ground_changed", {"ground": ground.model_dump(), "tag": name})
        return f"They stand on {name.lower()} now: {data.grounds[under].says}."
    if foe is None or not row.on_foe:
        return f"{row.now[0].upper()}{row.now[1:]}: {row.says}."
    turns = row.lasts[foe.threat]  # type: ignore[index]  # A threat of `combat.yaml`.
    said = f"{foe.name} {row.now}"
    if row.condition is not None:
        apply_condition(sim, foe, row.condition, turns, exact=True)
    else:
        note(sim, WALLED, turns, foe, tag=said)
    return f"{said}: {row.says}."


def used_line(state: GameState) -> str:
    """For the narrator's brief: the things and results that this fight's tricks have used up."""
    fight = state.fight
    if fight is None or not fight.tricks:
        return ""
    rows = []
    for t in fight.tricks:
        with_ = " and ".join(w for w in (t.thing, t.skill or "") if w)
        rows.append(f"{with_}: {' and '.join(r for r in (t.result, t.then) if r)}")
    return f"Tricks that worked in this fight, whose thing, skill and result are used up: {'; '.join(rows)}."
