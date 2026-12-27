"""Legendary Talents for rolls and trades (docs/specs/legendary-talents.md, MF3.S2.3, D-207).

`saved_luck` puts a good roll away and uses it later, `another_way` gets past what shut the character out,
`master_day` works one job above the trade's level, and `hurt_lesson` learns a skill of a foe's affinity.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from pantheon.engine import affinity, improve, talent_limits, talents
from pantheon.engine.checks import ODDS_BANDS, CheckResult, Outcome
from pantheon.engine.magic import CLEAN, DECLINE
from pantheon.engine.state import Foe, GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill

LESSONS = 3  # How many skills a lesson offers.
LESSON_TITLE = "What hurt you can teach you: one skill, yours for good"
WAY = "way"  # A `cast` with this skill is Always Another Way.
_WAYS = ("open", "cross")  # The purposes a shut way can have.


# Saved Luck -------------------------------------------------------------------------------------------------


def _rolled(sim: Simulation, check_id: str) -> dict[str, Any]:
    return next(p for t, p in reversed(sim.events) if t == "check_resolved" and p["check_id"] == check_id)


def keepable(sim: Simulation) -> str | None:
    """The roll that could be put away now, or None: the last call rolled it, the dice alone made it good, and
    none is kept already. A roll that came from the kept one does not go back."""
    state, check_id = sim.state, sim.last_roll
    if check_id is None or one(state, sim.rules.data, "saved_luck") is None or state.kept_roll:
        return None
    rolled = _rolled(sim, check_id)
    dice = rolled["roll"] is not None and not rolled["complication"] and not rolled.get("kept_used")
    return check_id if dice and Outcome(rolled["outcome"]) in CLEAN else None


def check_keep(sim: Simulation) -> str:
    if (check_id := keepable(sim)) is not None:
        return check_id
    if one(sim.state, sim.rules.data, "saved_luck") is None:
        raise Rejected("no Talent of the character's puts a roll away")
    if sim.state.kept_roll:
        raise Rejected("a roll is put away already")
    raise Rejected("it needs a check that just succeeded by the dice")


def roll_to_use(state: GameState) -> int | None:
    """The kept roll, when the player has called for it."""
    return state.kept_roll if state.kept_called else None


def settle_roll(
    sim: Simulation, check_id: str, result: CheckResult, kept: int | None
) -> tuple[CheckResult, dict[str, Any]]:
    """The result as it stands, and what `check_resolved` says of the kept roll. The player's choice to put a
    roll away comes before anything follows from it: the turn runs again with `sim.put_away` naming it."""
    name = talents.name_of(sim.state, sim.rules.data, "saved_luck")
    if kept is not None and not result.automatic:
        return result, {"kept_used": name}
    if check_id in sim.put_away and result.roll is not None and result.outcome in CLEAN:
        return replace(result, outcome=Outcome.FAILURE), {"put_away": name}
    return result, {}


def call_luck(sim: Simulation) -> None:
    """Use the kept roll on the next check, called before the dice fall; called again, it is taken back."""
    state = sim.state
    held = one(state, sim.rules.data, "saved_luck")
    if held is None:
        raise Rejected("no Talent of the character's keeps a roll")
    if not state.kept_roll:
        raise Rejected("no roll is put away")
    sim.emit("luck_called", {"on": not state.kept_called, "name": held.label})


def worth(roll: int) -> str:
    """What a kept roll is good for, in the words the odds use and never the number (D-080 (18))."""
    if roll <= 5:
        return "it passes any check the dice decide"
    word = next(word for floor, word in reversed(ODDS_BANDS) if roll <= floor)
    return f"it passes any check that is {word}{' or better' if word != ODDS_BANDS[0][1] else ''}"


# Always Another Way -----------------------------------------------------------------------------------------


def _bound(sim: Simulation, check_id: str) -> bool:
    """A check rolled for something other than a way past: a study, a job, a vow, a person asked."""
    searched = sim.search_check is not None and sim.search_check[0] == check_id
    asked = (sim.studies, sim.job_checks, sim.vow_checks, sim.asked, sim.grudge_checks)
    return searched or any(check_id in d for d in asked) or check_id in sim.trial_checks.values()


def passable(sim: Simulation) -> str | None:
    """The failed check another way would get past now, or None: a plain check, or a spell cast to open or
    cross, that the last call rolled outside a fight. The tier gap may have decided it: a way is a way."""
    state, check_id = sim.state, sim.last_roll
    if check_id not in sim.plain_checks or state.fight is not None or _bound(sim, str(check_id)):
        return None
    if sim.checks.get(str(check_id)) is not Outcome.FAILURE or not way_left(state, sim.rules.data):
        return None
    if sim.last_check is None:
        cast = next((p for t, p in reversed(sim.events) if t == "skill_spent"), {})
        return check_id if cast.get("purpose") in _WAYS else None
    return check_id


def way_left(state: GameState, data: GameData) -> bool:
    return talents.refusal(state, data, "another_way") is None


def _comes_out(sim: Simulation) -> str:
    table = sim.rules.data.talents
    assert table is not None
    return table.ways[sim.rng.roll("world", len(table.ways)) - 1]


def _no_way(state: GameState, data: GameData) -> Held:
    held = talents.ready(state, data, "another_way")
    if state.fight is not None:
        raise Rejected("another way in is found outside a fight")
    return held


def take_way(sim: Simulation, check_id: str) -> dict[str, Any]:
    """The failed check is a success after all, by another way. It rides `check_rerolled`, as a toll does."""
    state, data = sim.state, sim.rules.data
    held = _no_way(state, data)
    if passable(sim) != check_id:
        raise Rejected("it needs a check to get past something that has just failed")
    out, name = _comes_out(sim), held.label
    sim.checks[check_id] = Outcome.SUCCESS
    terms = {"check_id": check_id, "outcome": Outcome.SUCCESS.value, "complication": False}
    sim.emit("check_rerolled", {**terms, "roll": None, "chance": None, "way": name, "comes_out": out})
    talent_limits.spend(sim, held)
    return {**terms, "way": _way_words(name, out)}


def way_terms(state: GameState, data: GameData, purpose: str) -> Held:
    held = _no_way(state, data)
    if purpose.lower() not in _WAYS:
        raise Rejected(f"another way is for a way that is shut: {' or '.join(_WAYS)}")
    return held


def open_way(sim: Simulation, purpose: str, target: str) -> dict[str, Any]:
    """A way is shut and nothing was rolled: there is another way in."""
    held = way_terms(sim.state, sim.rules.data, purpose)
    out, name = _comes_out(sim), held.label
    sim.emit("way_found", {"target": target, "comes_out": out, "name": name})
    talent_limits.spend(sim, held)
    return {"outcome": Outcome.SUCCESS.value, "summary": _way_words(name, out)}


def _way_words(name: str, out: str) -> str:
    return f"{name}: there is another way, and it comes out {out}."


# Master for a Day -------------------------------------------------------------------------------------------


def master_level(state: GameState, data: GameData, recipe_id: str | None = None) -> int:
    """The level the character works at for one job: the recipe's, or for a gathering its highest find's.
    Refused when it would change nothing, so the week's use is not wasted."""
    talents.ready(state, data, "master_day")
    if recipe_id is not None and recipe_id.strip().lower() in improve.KINDS:
        level, gains = 0, False  # No profession level is needed, and no finer version made (D-238).
    elif recipe_id is not None:
        recipe = data.crafts.recipe_of(recipe_id.strip().lower())
        level, gains = (recipe.level, recipe.fine is not None) if recipe else (0, True)  # Refused later.
    else:
        found = data.crafts.gathering_of(state.profession)
        level, gains = max((f.level for f in found.finds), default=0) if found else 0, found is None
    if level <= state.profession_level and not gains:
        raise Rejected("the character can do that as well without it")
    return max(level, state.profession_level)


def begin_mastery(sim: Simulation) -> None:
    held = talents.ready(sim.state, sim.rules.data, "master_day")
    sim.emit("mastery_called", {"name": held.label})
    talent_limits.spend(sim, held)


# Learn What Hurts You ---------------------------------------------------------------------------------------


def felt(sim: Simulation, hitters: Sequence[Foe], hurt: int) -> None:
    """Remember the affinities of the foes whose blows just cost HP, until the fight ends."""
    fight = sim.state.fight
    if not hurt or fight is None or one(sim.state, sim.rules.data, "hurt_lesson") is None:
        return
    new = sorted({f.affinity for f in hitters if f.affinity} - set(fight.hurt_by))
    if new:
        sim.emit("hurt_noted", {"affinities": new})


def lessons(state: GameState, data: GameData, name: str) -> list[Skill]:
    """The Common skills of an affinity the character could learn from being hurt by it. Joined, evolved and
    path skills are not lessons, nor is one that needs another skill first."""
    return [
        s
        for s in sorted(data.skills, key=lambda s: s.id)
        if s.affinity == name
        and s.rarity == "common"
        and s.tier <= max(1, state.tier)
        and s.joins is None
        and s.path is None
        and s.evolution is None
        and not s.cut
        and s.id not in state.skills
        and affinity.closed_to(state, data, s) is None
    ]


def teach(sim: Simulation) -> None:
    """The fight is won: one affinity that hurt offers three of its Common skills."""
    state, data = sim.state, sim.rules.data
    if state.fight is None or state.lesson_offer or talents.refusal(state, data, "hurt_lesson"):
        return
    known = [(a, [s.id for s in lessons(state, data, a)]) for a in state.fight.hurt_by]
    known = [(a, ids) for a, ids in known if ids]
    if not known:
        return
    name, ids = known[sim.rng.roll("world", len(known)) - 1]
    picks = sim.rng.choose_distinct("world", tuple(ids), min(LESSONS, len(ids)))
    label = talents.ready(state, data, "hurt_lesson").label
    sim.emit("lesson_offered", {"affinity": name, "options": sorted(picks), "name": label})


def choose_lesson(sim: Simulation, choice: str) -> None:
    """A player command: learn one for good at rank 1, or none. Only a skill learned uses up the week."""
    offered, choice = sim.state.lesson_offer, choice.strip().lower().replace("-", "_")
    if not offered:
        raise Rejected("no lesson is on offer")
    if choice == DECLINE:
        sim.emit("lesson_declined", {})
        return
    if choice not in offered:
        raise Rejected(f"choose {', '.join(offered)} or {DECLINE}")
    skill = next(s for s in sim.rules.data.skills if s.id == choice)
    if choice in sim.state.skills:
        raise Rejected(f"{skill.name} is on the sheet already")
    sim.emit("skill_gained", {"skill": choice, "rank": 1, "rarity": skill.rarity, "lesson": True})
    if (held := one(sim.state, sim.rules.data, "hurt_lesson")) is not None:
        talent_limits.spend(sim, held)


# On the sheet -----------------------------------------------------------------------------------------------


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent holds at this moment, after its rule on the sheet."""
    if held.kind != "saved_luck" or not state.kept_roll:
        return ""
    called = " It decides your next check." if state.kept_called else ""
    return f" Put away now: {worth(state.kept_roll)}.{called}"
