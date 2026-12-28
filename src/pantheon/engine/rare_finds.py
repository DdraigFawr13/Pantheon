"""Earning a rarer ability: a deed for each Epic and a hunt for each Legendary (MF4.S5, D-208).

A deed is noticed by `engine/deeds.py` as it happens and settled here at the end of the turn. A hunt has three
steps, one open at a time, each a hook the narrator closes with `resolve_hook`; the engine refuses to let a
step end well without its proof, so the story alone never hands one out (GAME-03). What the deeds and the
steps are is kept from the owner (`world/hunts/`): the page and the Ledger only say that there is a trail.
Luck, the other way to an Epic, is `rare.find`.
"""

from __future__ import annotations

from pantheon.engine import rare
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.hooks import add_engine_hook, told_today
from pantheon.engine.state import WON, GameState, Hook
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, HuntStep, RareHunt

_PARTS = ("first", "second", "last")


def settle(sim: Simulation) -> None:
    """At the end of a story turn: count the deeds done, offer what they earned, and move the hunt along."""
    state = sim.state
    if sim.rules.data.rare_skills is None or state.dead:
        return
    _count_deeds(sim)
    if state.fight is None and not state.downed:
        _offer_earned(sim)
        _hunt_on(sim)


# Deeds ------------------------------------------------------------------------------------------------------


def _count_deeds(sim: Simulation) -> None:
    """A deed counts only for a character its ability fits. One who grows into it later may do it then."""
    claims, sim.rare_claims = sim.rare_claims, {}
    fitting = {s.id for s in rare.fits(sim.state, sim.rules.data, "epic")} if claims else set()
    for skill in claims:
        if skill in fitting:
            sim.emit("rare_deed_done", {"skill": skill})


def _offer_earned(sim: Simulation) -> None:
    """What was earned longest ago: an Epic with up to two more that fit beside it, a Legendary alone. It
    waits while a find is open, and for a while after the player did not pick it from one (D-266)."""
    state, data = sim.state, sim.rules.data
    while not state.rare_offer:
        first = next((i for i in state.rare_waiting if not rare.rests(state, i, sim.turn)), None)
        if first is None:
            return
        earned = rare.row(data, first)
        options = rare.fits(state, data, earned.rarity) if earned is not None else []
        if earned in options:
            alone = earned.rarity == "legendary"
            fresh = [s for s in options if s is earned or not rare.rests(state, s.id, sim.turn)]
            rare.offer(sim, [earned] if alone else fresh, "hunt" if alone else "deed", sure=earned.id)
        else:  # Learned by luck since, or its affinity was sworn off.
            sim.emit("rare_deed_moot", {"skill": first})


# Hunts ------------------------------------------------------------------------------------------------------


def _open_to(state: GameState, data: GameData) -> list[RareHunt]:
    """The hunts this character could go on now."""
    earned = {*state.rare_waiting, *state.rare_offer}
    fitting = {s.id for s in rare.fits(state, data, "legendary")} - earned
    kept = any(o not in state.breached for o in state.oaths)
    return [h for h in data.rare_hunts if h.skill in fitting and (kept or not h.needs_oath)]


def _hunt_on(sim: Simulation) -> None:
    state, data = sim.state, sim.rules.data
    assert data.rare_skills is not None
    pace, hunt = data.rare_skills.hunts, state.hunt
    able = _open_to(state, data)
    if hunt is not None:
        _note_elites(sim)
        if all(h.skill != hunt.skill for h in able):
            _end(sim, "the trail went cold")
        elif state.story_holds:  # A written story goes first (D-236).
            return
        elif hunt.hook is None and state.rift is None and sim.turn - hunt.turn >= pace.step_gap:
            _open_step(sim)
        return
    if not able or state.rift is not None or state.story_holds or sim.turn < pace.first_turn:
        return
    if state.hunt_ended is not None and sim.turn - state.hunt_ended < pace.next_gap:
        return
    fresh = [h for h in able if h.skill not in state.hunted] or able
    chosen = fresh[sim.rng.roll("rare", len(fresh)) - 1]
    sim.emit("hunt_opened", {"skill": chosen.skill, "turn": sim.turn})
    _open_step(sim)


def _open_step(sim: Simulation) -> None:
    """Open the step. These are words the player may read: the step's own stay in `lines`."""
    hunt = sim.state.hunt
    assert hunt is not None
    told = f"There is a trail to a Legendary ability: the {_PARTS[hunt.step - 1]} of its three parts"
    hook = add_engine_hook(
        sim, told_today(sim, told), "when a scene has room for it", "", day=sim.state.day, hunt=hunt.skill
    )
    sim.emit("hunt_step_opened", {"hook_id": hook, "turn": sim.turn})


def _note_elites(sim: Simulation) -> None:
    """An elite beaten this turn, outside a rift, is proof for the step that is open."""
    hunt = sim.state.hunt
    if hunt is None or hunt.hook is None or hunt.elite or not elite_beaten(sim):
        return
    sim.emit("hunt_elite_beaten", {"hook_id": hunt.hook})


def elite_beaten(sim: Simulation) -> bool:
    won = any(t == "fight_ended" and p["result"] in WON for t, p in sim.events)
    return (
        won
        and sim.state.rift is None
        and any((b.was or b.threat) == "elite" for b in sim.state.wonders.beaten)
    )


def _step(data: GameData, state: GameState) -> HuntStep | None:
    hunt = state.hunt
    found = next((h for h in data.rare_hunts if hunt is not None and h.skill == hunt.skill), None)
    return found.steps[hunt.step - 1] if found is not None and hunt is not None else None


def _passed(sim: Simulation) -> bool:
    """Whether a check this turn went well that was harder than routine and no easier than the character's own
    tier."""
    return any(
        outcome is not Outcome.FAILURE
        and (asked := sim.check_requests.get(check)) is not None
        and asked.difficulty is not Difficulty.ROUTINE
        and asked.challenge_tier >= sim.state.tier
        for check, outcome in sim.checks.items()
        if check in sim.plain_checks
    )


def check_step(sim: Simulation, hook: Hook, kept: bool | None) -> None:
    """Refuse to close a step before anything is recorded."""
    state, step = sim.state, _step(sim.rules.data, sim.state)
    if kept is None:
        raise Rejected(f"hook {hook.id} is a step of a hunt; say with kept whether it ended well")
    if state.fight is not None:
        raise Rejected("a hunt's step does not end in the middle of a fight")
    if state.hunt is None or state.hunt.hook != hook.id or step is None or not kept:
        return
    if step.proof == "elite" and not (state.hunt.elite or elite_beaten(sim)):
        raise Rejected("this step ends well only once an elite foe has been beaten since it began")
    if step.proof == "check" and not _passed(sim):
        raise Rejected(
            "this step ends well only on a check this turn that did not fail, hard or worse, at the "
            "character's own tier or above"
        )


def close_step(sim: Simulation, hook: Hook, kept: bool) -> None:
    """Count the step. After the last one the ability is offered at the end of the turn."""
    hunt = sim.state.hunt
    if hunt is None or hunt.hook != hook.id:
        return
    sim.emit("hunt_step_closed", {"skill": hunt.skill, "step": hunt.step, "kept": kept, "turn": sim.turn})
    if hunt.step > len(_PARTS):
        _end(sim, "found")


def _end(sim: Simulation, how: str) -> None:
    hunt = sim.state.hunt
    assert hunt is not None
    if hunt.hook is not None:
        sim.emit("hook_closed", {"hook_id": hunt.hook, "reason": how})
    sim.emit("hunt_ended", {"skill": hunt.skill, "turn": sim.turn, "found": how == "found"})


_PROOF = {
    "check": "the engine lets it end well only in a turn with a check that did not fail, hard or worse, at "
    "the character's own tier or above",
    "elite": "the engine lets it end well only once an elite foe has been beaten since the step began, "
    "outside a rift, by force or by talk",
}


def lines(state: GameState, data: GameData) -> list[str]:
    """The open step, for the narrator alone."""
    hunt, step = state.hunt, _step(data, state)
    if hunt is None or hunt.hook is None or step is None or state.fight is not None or state.rift is not None:
        return []
    again = " It was lost once, so let the trail turn up again another way." if hunt.lost else ""
    found = next(h for h in data.rare_hunts if h.skill == hunt.skill)
    proof = _PROOF[step.proof]
    if step.proof == "elite" and hunt.elite:
        proof = "an elite foe has been beaten since it began, so the engine lets it end well now"
    before = "".join(f" Before this: {past.hook}" for past in found.steps[: hunt.step - 1])
    return [
        f"A hunt, step {hunt.step} of {len(_PARTS)}, hook {hunt.hook}. The player knows only that there is a "
        "trail to a Legendary ability. Bring it into play when a scene has room, bending small details to "
        "where the character is; never name the ability or say what the steps are, and let the player ignore "
        f"it. {step.hook} It ends well if: {step.way} Once that is settled, resolve_hook with kept; "
        f"{proof}. If it ends badly, kept false: the trail comes back later.{again}{before}"
    ]
