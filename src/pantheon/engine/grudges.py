"""Foes with a grudge (MF.S7, D-171): a foe that beat the character, was run from or got away comes back.

The engine alone decides who holds a grudge, when they return and how much stronger they are. A grudge is
`away`, then heard of (its hook opens under Threads), then due when the foe arrives. The narrator stages it:
a fight (`start_fight` with `grudge`), or one hard check to talk, pay or trick a way out. Running from a
rematch always works, and a foe comes back twice at most, so nobody is locked into a fight.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from pantheon.engine import bestiary, gear, lead_foe, legend_people, rival, trust
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.loot import pay_settled
from pantheon.engine.rare_story_state import Beaten
from pantheon.engine.state import WON, Fight, Foe, GameState, Grudge, settled_before
from pantheon.engine.timeline import Rejected, Simulation

MAX_OPEN = 2
MAX_RETURNS = 2
AWAY_DAYS = (7, 14)
WARN_DAYS = 3  # It is heard of this long before it arrives,
LEAST_WARNING = 2  # and never less than this, however long the character was out of reach.
TRAIL_DAYS = 10  # A foe nobody meets for this long after it arrives loses the trail.
_STEPS = (("minion", 0), ("standard", 0), ("elite", 0), ("elite", 1))  # Threat and extra hits.
_CAUSES = {"reckoning": "beat", "fled": "fled", "got_away": "got_away"}
_AFTER = {"beat": "{it} beat you", "fled": "you ran from {them}", "got_away": "{it} got away from you"}
_AFTER["bottled"] = "you kept {them} in a bottle and made {them} fight"
_DEEDS = {
    "beat": "You fell to them in a fight.",
    "fled": "You fought them and ran.",
    "got_away": "You fought them, and they got away.",
    "bottled": "You kept them in a bottle and made them fight.",
}
_HARD_ENOUGH = (Difficulty.HARD, Difficulty.SEVERE, Difficulty.HEROIC)


def find(state: GameState, grudge_id: int | None) -> Grudge | None:
    return next((g for g in state.grudges if g.id == grudge_id), None)


def shown(name: str) -> str:
    return name[:1].upper() + name[1:]


def in_fight(state: GameState) -> Foe | None:
    """The foe with a grudge in the fight that is on. Running from it always works (D-171)."""
    return next((f for f in state.fight.standing if f.grudge), None) if state.fight is not None else None


def risen(threat: str, extra_hits: int) -> tuple[str, int]:
    """One step stronger, up to a tougher elite."""
    return _STEPS[min(_STEPS.index((threat, extra_hits)) + 1, len(_STEPS) - 1)]


def away_days(sim: Simulation) -> int:
    low, high = AWAY_DAYS
    return low - 1 + sim.rng.roll("grudge", high - low + 1)


# How a grudge forms, and what a rematch does to it.


def fight_over(sim: Simulation, fight: Fight, result: str) -> None:
    """After `fight_ended`. `result` is its result, or `got_away` for a story ending the foe is still sore
    over. `fight` is the fight as it ended."""
    foe = next((f for f in fight.foes if f.grudge or f.sore), None)
    grudge = find(sim.state, foe.grudge or foe.sore) if foe is not None else None
    ran = [f for f in fight.foes if f.ours and f.settled]  # Take Control: they ran, and remember (MF7).
    cause = "got_away" if foe is not None and foe in ran else _CAUSES.get(result)
    if grudge is not None:
        if cause is not None:
            _again(sim, grudge, cause)
        elif result != "death":
            felled = result in WON and foe is not None and not foe.settled
            _end(sim, grudge, "beaten" if felled else "peace")
    elif cause is not None and foe is None:
        _form(sim, fight.standing, cause)
    elif ran:
        took(sim, ran)


def took(sim: Simulation, foes: Sequence[Foe]) -> None:
    """One of these foes, carried off alive by a rare skill, holds a grudge (D-208)."""
    _form(sim, foes, "got_away")


def _form(sim: Simulation, foes: Sequence[Foe], cause: str) -> None:
    """The strongest of the foes left holds it, unless two are open or this one cannot. The one more foe a
    companion brings never does (D-170). With a written story's lead foe among them nobody does: the story
    brings him back already (D-263)."""
    if sim.state.in_story_rift or lead_foe.among(sim.state, sim.rules.data, foes):  # Nor there (D-264).
        return
    state, order = sim.state, [threat for threat, _ in _STEPS]
    standing = [f for f in foes if not f.extra]
    if len(state.grudges) >= MAX_OPEN or not standing:
        return
    foe = max(standing, key=lambda f: (f.tier, order.index(f.threat), f.hp))
    person = foe.creature is None
    if rival.named(sim.rules.data, foe.name) or held_by(state, foe.name):
        return
    known = trust.find(state, foe.name) if person else None
    if known is not None and known.disposition in ("friendly", "trusted"):
        return
    creature = state.creatures.get(foe.creature or "")
    grudge = Grudge(
        id=state.grudges_made + 1,
        name=foe.name,
        tier=foe.tier,
        threat=foe.threat,
        person=person,
        creature=creature.name if creature is not None else None,
        kind=foe.kind,
        affinity=foe.affinity,
        cause=cause,
        day=state.day,
        returns_on=state.day + away_days(sim),
        rift=state.rift.rift if state.rift is not None else None,
        floor=state.rift.floor if state.rift is not None else None,
    )
    sim.emit("grudge_formed", {"grudge": grudge.model_dump(mode="json")})
    _remembered(sim, grudge)


def held_by(state: GameState, name: str) -> Grudge | None:
    """The open grudge of whoever goes by this name."""
    return next((g for g in state.grudges if g.name.casefold() == name.strip().casefold()), None)


def _remembered(sim: Simulation, grudge: Grudge) -> None:
    """A person's side of it: they are in the People list, Hostile, with the reason."""
    if not grudge.person:
        return
    person = trust.find(sim.state, grudge.name)
    if person is None:
        canon = next(
            (n for n in sim.rules.data.regions.notables if n.name.casefold() == grudge.name.casefold()), None
        )
        npc_id = "_".join(re.findall(r"\w+", grudge.name.lower())) or f"grudge_{grudge.id}"
        taken = any(n.id == npc_id for n in sim.state.npcs)
        sim.emit(
            "npc_introduced",
            {
                "id": f"{npc_id}_{grudge.id}" if taken else npc_id,
                "name": grudge.name,
                "role": canon.role if canon is not None else "an enemy",
                "tier": grudge.tier,
                "disposition": "hostile",
                "turn": sim.turn,
                "region": sim.state.region,
            },
        )
        person = sim.state.npcs[-1]
    text = _DEEDS[grudge.cause]
    if not any(d.text == text for d in person.deeds):
        trust.remember(sim, person, "harm", text)
    if person.disposition != "hostile":
        _turn_to(sim, grudge, "hostile")


def _turn_to(sim: Simulation, grudge: Grudge, word: str) -> None:
    person = trust.find(sim.state, grudge.name) if grudge.person else None
    if person is not None and person.disposition != word:
        sim.emit(
            "disposition_changed",
            {"npc": person.name, "id": person.id, "from": person.disposition, "to": word},
        )


def _close_hook(sim: Simulation, grudge: Grudge, reason: str) -> None:
    if grudge.hook_id is not None:
        sim.emit("hook_closed", {"hook_id": grudge.hook_id, "reason": reason})


def _again(sim: Simulation, grudge: Grudge, cause: str) -> None:
    """The foe came back and the score is not settled: it goes away again, or has had its fill."""
    if grudge.returns >= MAX_RETURNS:
        _end(sim, grudge, "sated")
        return
    _close_hook(sim, grudge, "it will be back")
    day = sim.state.day
    sim.emit(
        "grudge_deferred",
        {
            "grudge": grudge.id,
            "name": grudge.name,
            "cause": cause,
            "day": day,
            "returns_on": day + away_days(sim),
        },
    )
    if cause != "lost":
        _remembered(sim, grudge)


def _end(sim: Simulation, grudge: Grudge, how: str, **more: bool) -> None:
    _close_hook(sim, grudge, f"the grudge ended: {how}")
    if how == "peace" and grudge.person:
        _turn_to(sim, grudge, "wary")
    sim.emit("grudge_ended", {"grudge": grudge.id, "name": grudge.name, "how": how, **more})


def lose_trail(sim: Simulation) -> None:
    """Every foe on its way stops: they think the character dead, or a god stands between (D-208)."""
    for grudge in [g for g in sim.state.grudges if g.hook_id is not None and g.rift is None]:
        _close_hook(sim, grudge, "it lost the trail")
        day = sim.state.day
        sim.emit(
            "grudge_deferred",
            {
                "grudge": grudge.id,
                "name": grudge.name,
                "cause": "lost",
                "day": day,
                "returns_on": day + away_days(sim),
            },
        )


def forgotten(sim: Simulation, name: str, deed: str) -> None:
    """Someone has forgotten a deed (Take a Memory): a grudge held over that fight goes with it."""
    grudge = held_by(sim.state, name)
    if grudge is not None and grudge.person and _DEEDS.get(grudge.cause, "").rstrip(".") == deed:
        _end(sim, grudge, "forgotten")


def hold(sim: Simulation, foe: Beaten, cause: str) -> None:
    """A foe the character used is free again and holds it against them, however many others do (D-208)."""
    state = sim.state
    if (
        state.in_story_rift
        or held_by(state, foe.name) is not None
        or lead_foe.named(state, sim.rules.data, foe.name)
    ):
        return
    grudge = Grudge(
        id=state.grudges_made + 1,
        **foe.model_dump(),
        cause=cause,
        day=state.day,
        returns_on=state.day + away_days(sim),
    )
    sim.emit("grudge_formed", {"grudge": grudge.model_dump(mode="json")})
    _remembered(sim, grudge)


# After every commit: checks counted, trails lost, and the next foe heard of.


def settle(sim: Simulation) -> None:
    """Count the turn's check once its outcome is final: a reroll replaces the first roll."""
    while sim.grudge_checks:
        check_id, grudge_id = sim.grudge_checks.popitem()
        grudge = find(sim.state, grudge_id)
        if grudge is None:
            continue
        if sim.checks[check_id] is Outcome.FAILURE:
            sim.emit("grudge_refused", {"grudge": grudge.id, "name": grudge.name})
        else:
            _talked_round(sim, grudge)


def _talked_round(sim: Simulation, grudge: Grudge) -> None:
    """It ends on one roll, so it pays half of what beating the foe pays, and a person pays once (D-189)."""
    again = grudge.person and settled_before(sim.state, grudge.name)
    _end(sim, grudge, "peace", **({"settled_person": True} if grudge.person else {}))
    if not again:
        if grudge.threat == "elite":
            gear.find(sim, grudge.name)
        pay_settled(sim, grudge.name, grudge.threat, grudge.tier)
    legend_people.talked_round(sim, grudge.name)
    if grudge.creature is not None:
        bestiary.learn_settled(sim, grudge.creature)


def talked_round(sim: Simulation) -> bool:
    """Whether a roll that stands is about to end a grudge: its XP is the engine's."""
    return any(sim.checks[c] is not Outcome.FAILURE for c in sim.grudge_checks)


def refresh(sim: Simulation) -> None:
    state = sim.state
    settle(sim)
    if state.dead or state.fight is not None or state.downed or state.wonders.dead_since is not None:
        return  # While the world thinks the character dead, nobody hunts them (False Death, D-208).
    for grudge in list(state.grudges):
        if grudge.rift in state.closed_rifts:
            _end(sim, grudge, "rift")
        elif (
            grudge.rift is None
            and grudge.comes_on is not None
            and state.day > grudge.comes_on + TRAIL_DAYS
            and state.rift is None
        ):
            _again(sim, grudge, "lost")
    if state.rift is not None:
        return
    for grudge in sorted(state.grudges, key=lambda g: (g.returns_on, g.id)):
        coming = any(g.hook_id is not None and g.rift is None for g in state.grudges)
        if (
            grudge.hook_id is None
            and state.day >= grudge.returns_on - WARN_DAYS
            and grudge.tier <= state.tier
            and (grudge.rift is not None or not coming)
        ):
            _warn(sim, grudge)


def _warn(sim: Simulation, grudge: Grudge) -> None:
    """The character hears of it: the foe is a step stronger, and its hook opens under Threads."""
    state = sim.state
    comes_on = max(grudge.returns_on, state.day + LEAST_WARNING)
    top = (grudge.threat, grudge.extra_hits) == _STEPS[-1] and grudge.tier >= state.tier
    how = "as strong as ever" if top else "stronger than before"
    place = next((p.name for p in state.locations if p.id == grudge.rift), None) or next(
        (r.name for r in sim.rules.data.rifts if r.id == grudge.rift), "the rift"
    )
    hook_id = add_engine_hook(
        sim,
        f"{shown(grudge.name)} is looking for you, {how}"
        if grudge.rift is None
        else f"{shown(grudge.name)} waits for you in {place}, {how}",
        "when it finds you" if grudge.rift is None else "when you go back down",
        _after(grudge),
        who=shown(grudge.name),
        wants="to settle the score with you",
        grudge=grudge.id,
        **({"due": f"day >= {comes_on}"} if grudge.rift is None else {}),
    )
    threat, extra = risen(grudge.threat, grudge.extra_hits)
    sim.emit(
        "grudge_warned",
        {
            "grudge": grudge.id,
            "name": grudge.name,
            "tier": max(grudge.tier, state.tier),
            "threat": threat,
            "extra_hits": extra,
            "comes_on": comes_on,
            "hook_id": hook_id,
        },
    )


def _after(grudge: Grudge) -> str:
    said = _AFTER.get(grudge.cause, "{it} lost your trail")
    return said.format(it="they", them="them") if grudge.person else said.format(it="it", them="it")


# What the narrator may do about it.


def heard_of(state: GameState, grudge_id: int) -> Grudge:
    """A grudge the character has heard is coming; before that it is not there to meet."""
    grudge = find(state, grudge_id)
    if grudge is None or grudge.hook_id is None:
        raise Rejected(f"no foe with grudge {grudge_id} is near; the due material says when one is")
    return grudge


def check_talk(state: GameState, grudge_id: int, difficulty: Difficulty, tier: int) -> None:
    """Validate a way out without a fight, from state alone, so the odds and the roll agree (GAME-02)."""
    grudge = heard_of(state, grudge_id)
    _at_hand(state, grudge)
    if grudge.refused:
        raise Rejected(f"{grudge.name} will hear no more talk this time")
    if difficulty not in _HARD_ENOUGH or tier < grudge.tier:
        raise Rejected(f"a way out with {grudge.name} is at least hard at challenge_tier {grudge.tier}")


def _at_hand(state: GameState, grudge: Grudge) -> None:
    here = (state.rift.rift, state.rift.floor) if state.rift is not None else (None, None)
    if grudge.rift is not None and here != (grudge.rift, grudge.floor):
        raise Rejected(f"{grudge.name} waits in {grudge.rift}, floor {grudge.floor}")
    if grudge.rift is None and state.rift is not None:
        raise Rejected(f"{grudge.name} does not follow the character into a rift")


def rematch(sim: Simulation, grudge_id: int, others: int) -> Grudge:
    """Validate a rematch; the engine sets the foe's name, tier and threat."""
    grudge = heard_of(sim.state, grudge_id)
    _at_hand(sim.state, grudge)
    if others:
        raise Rejected(f"{grudge.name} comes alone; leave foes out")
    if any(g == grudge.id and sim.checks[c] is not Outcome.FAILURE for c, g in sim.grudge_checks.items()):
        raise Rejected(f"{grudge.name} was just settled without a fight")
    return grudge


def protect(state: GameState, people: list[str]) -> None:
    """A person with an open grudge is fought as the engine made them, never as a fresh foe."""
    for name in people:
        grudge = held_by(state, name)
        if grudge is not None and grudge.person:
            raise Rejected(
                f"{name} holds a grudge: "
                + (
                    f"start_fight with grudge {grudge.id} and no foes"
                    if grudge.hook_id is not None
                    else "they return in their own time; give this foe another name"
                )
            )


def lines(state: GameState) -> list[str]:
    """The foe on its way or here, for the narrator."""
    if state.fight is not None:
        foe = in_fight(state)
        return [f"{foe.name} came over a grudge; running always works in this fight."] if foe else []
    found = []
    for grudge in state.grudges:
        hook = next((h for h in state.hooks if h.id == grudge.hook_id), None)
        if hook is None:
            continue
        sort = "a person" if grudge.person else grudge.creature or "a creature"
        about = f"Grudge {grudge.id}: {grudge.name} ({sort}), {hook.source_choice}."
        if grudge.rift is not None:
            where = f"It waits in {grudge.rift}, floor {grudge.floor}, and never leaves it."
        elif hook.due_day is None:
            where = (
                "It is looking for the character and has not found the character yet: let word of it reach "
                "them. They may prepare, hide, or go to it first."
            )
        else:
            where = "It has found the character: bring it in when the scene allows, never mid-rest."
        ways = "To fight it, call start_fight with grudge " + f"{grudge.id} and no foes; it comes alone."
        talk = (
            " It will hear no more talk this time."
            if grudge.refused
            else f" To talk, pay or trick a way out, one request_check with grudge {grudge.id}, at least "
            f"hard at challenge_tier {grudge.tier}: any result but a failure ends the grudge, at a price "
            "when the result says at a cost."
        )
        found.append(f"{about} {where} {ways}{talk}")
    return found
