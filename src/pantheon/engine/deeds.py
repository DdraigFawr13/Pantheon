"""The tally of deeds, and which hidden titles they earn (MF.S1, D-163).

`Simulation.emit` passes every event here after folding it, so the tally sees HP, purse and pools as they
were at that moment. A hidden title (`world/feats/`) names one event type (`event`) and a condition (`when`)
in the reveal-gate language, read against `view`. Only events count: the narrator has no call that earns one.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from pantheon.engine import weapon_magic
from pantheon.engine.checks import shown_chance
from pantheon.engine.state import FightDeeds
from pantheon.world.gates import compiled, parse
from pantheon.world.lookup import once
from pantheon.world.schemas import RareDeed, Skill, Title

if TYPE_CHECKING:
    from pantheon.engine.timeline import Simulation

_PASSED = ("success", "triumph")


@lru_cache(maxsize=256)
def _test(when: str) -> Callable[[dict[str, Any]], bool]:
    return compiled(parse(when))


@once
def _hidden(titles: tuple[Title, ...]) -> dict[str, list[Title]]:
    """The hidden titles by the event that can earn them, each list in the order of the data."""
    found: dict[str, list[Title]] = {}
    for title in titles:
        if title.event is not None:
            found.setdefault(title.event, []).append(title)
    return found


@once
def _rare(deeds: tuple[RareDeed, ...]) -> dict[str, list[RareDeed]]:
    """The deeds that earn a rarer ability, by the event that can do them (MF4.S5, D-208)."""
    found: dict[str, list[RareDeed]] = {}
    for deed in deeds:
        found.setdefault(deed.event, []).append(deed)
    return found


def _percent(part: int, whole: int) -> int:
    return part * 100 // whole if whole else 0


def note(sim: Simulation, type_: str, payload: dict[str, Any]) -> None:
    """Tally one event just folded into `sim.state`, then claim each hidden title and rarer ability it earns
    (`engine/rare_finds.py` settles the second kind)."""
    hidden, rare = _hidden(sim.rules.data.titles), _rare(sim.rules.data.rare_deeds)
    if not hidden and not rare:
        return
    if type_ == "check_rerolled":  # A Fair Wager reroll replaces the check, and what it claimed (D-059).
        type_, payload = "check_resolved", _rerolled(sim, payload)
        sim.claims = {t: c for t, c in sim.claims.items() if c != payload["check_id"]}
        sim.rare_claims = {s: c for s, c in sim.rare_claims.items() if c != payload["check_id"]}
    _tally(sim, type_, payload)
    asked, deeds = hidden.get(type_, ()), rare.get(type_, ())
    if (asked or deeds) and not _unseen(sim, type_):
        known = {*sim.state.titles, *sim.deeds.waiting, *sim.claims}
        candidates = [t for t in asked if t.id not in known]
        done = {*sim.state.rare_known, *sim.state.rare_deeds, *sim.rare_claims}
        able = [d for d in deeds if d.skill not in done]
        facts = view(sim, type_, payload) if candidates or able else {}
        for title in candidates:
            if _test(title.when or "false")(facts):
                sim.claims[title.id] = payload.get("check_id")
        for deed in able:
            if _test(deed.when)(facts):
                sim.rare_claims[deed.skill] = payload.get("check_id")
    if type_ == "fight_ended":
        sim.deeds.fight = None
        if payload["result"] != "reckoning":  # The fight the Reckoning itself ended is not the next one.
            sim.deeds.reckoned = False


def _unseen(sim: Simulation, type_: str) -> bool:
    """Whether this event earns nothing: it ends a fight that was under way when the tally began, so only half
    of it was seen, or it is in a Trial's fight (D-233)."""
    return (type_ == "fight_ended" and sim.deeds.fight is None) or sim.state.in_trial_fight


def _rerolled(sim: Simulation, payload: dict[str, Any]) -> dict[str, Any]:
    first = next(
        (p for t, p in sim.events if t == "check_resolved" and p["check_id"] == payload["check_id"]), {}
    )
    return {**first, **payload}


def note_cast(sim: Simulation, skill: Skill | None, clean: bool) -> None:
    """Tally a clean skill of a fight before its blow lands, so that one that ends the fight counts too."""
    fight = sim.deeds.fight
    if fight is not None and clean and skill is not None and skill.affinity is not None:
        fight.cast[skill.affinity] = fight.cast.get(skill.affinity, 0) + 1


def _tally(sim: Simulation, type_: str, payload: dict[str, Any]) -> None:
    state, deeds, fight = sim.state, sim.deeds, sim.deeds.fight
    match type_:
        case "fight_started" if payload.get("trial"):
            deeds.fight = None
        case "fight_kept":  # Back Way (MF16.S10c): it goes on where it was if they come back into it.
            deeds.left = fight.model_copy(deep=True) if fight is not None else None
        case "fight_started" if payload.get("back"):
            deeds.fight, deeds.left = deeds.left, None
        case "fight_started":
            foes = [f for f in payload["foes"] if not f.get("extra")]  # As it would be alone (D-170).
            elites = [f for f in foes if f["threat"] == "elite"]
            deeds.fight = FightDeeds(
                foes=len(foes),
                above=max(f["tier"] for f in foes) - state.tier,
                elites=len(elites),
                above_elites=sum(f["tier"] > state.tier for f in elites),
                injuries=len(state.injuries),
                ambush=bool(payload.get("ambush")),
                start=_percent(state.hp, state.max_hp),
            )
        case "effect_applied" if fight is not None and payload["kind"] == "damage":
            fight.damage += payload["amount"]
            fight.low = min(fight.low, _percent(state.hp, state.max_hp))
        case "downed" if fight is not None:
            fight.downed += 1
        case "foe_hit" if fight is not None and state.fight is not None:
            foe = next(f for f in state.fight.foes if f.id == payload["foe"])
            # Neither what a companion fells nor the one more foe they bring is the character's deed (D-170).
            if foe.hp <= 0 and not foe.for_nothing and payload.get("source") != "companion":
                fight.felled += 1
                fight.burst += 1
                fight.best_burst = max(fight.best_burst, fight.burst)
        case "skill_spent" if fight is not None and payload["skill"] not in fight.skills:
            fight.skills.append(payload["skill"])
        case "exchange_ended" if fight is not None:
            fight.turns += 1
            fight.attacks += bool(payload.get("attacked"))
            fight.burst = 0
        case "oath_refused" if payload["reason"] == "refused":  # Not an offer left to lapse.
            deeds.offers_refused += 1
        case "reckoning":
            deeds.reckoned = True


def view(sim: Simulation, type_: str, payload: dict[str, Any]) -> dict[str, Any]:
    """What a `when` may read: `event.<field>` (a check also gives `odds` and `passed`), `fight.<tally>`,
    `deeds.<tally>` and `state.<fact>` (`world/feats.py` lists them)."""
    state, deeds = sim.state, sim.deeds
    event = dict(payload)
    if type_ == "check_resolved":
        event["passed"] = payload["outcome"] in _PASSED
        if payload.get("chance") is not None:  # None when the tier gap decided it.
            event["odds"] = shown_chance(payload["chance"])
    fight = deeds.fight.model_dump() if deeds.fight is not None else {}
    if deeds.fight is not None:
        fight["skills"] = len(deeds.fight.skills)
    return {
        "event": event,
        "fight": fight,
        "deeds": deeds.model_dump(include={"offers_refused", "reckoned"}),
        "state": {
            "tier": state.tier,
            "hp_percent": _percent(state.hp, state.max_hp),
            "mana_percent": _percent(state.mana, state.max_mana),
            "stamina_percent": _percent(state.stamina, state.max_stamina),
            "downed": state.downed,
            "armed": weapon_magic.armed(state),
        },
    }
