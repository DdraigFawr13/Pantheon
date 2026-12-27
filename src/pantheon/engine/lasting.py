"""Lasting spells (MP.S3, D-180; docs/specs/play-types.md J3): a spell cast outside a fight that waits to be
used, or holds, until a full rest or a new day.

`speak` and `pass` (D-198) each help one later check, `scout` one check or one fight, and `endure` keeps one
hazard off. One is held for each purpose. Nothing here rolls: the cast does, in `engine/tools.py`.
"""

from __future__ import annotations

from typing import Literal

from pantheon.engine.checks import adds
from pantheon.engine.state import AllDay, GameState, Lasting
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

HAZARD = "hazard:"
_COUNT = {1: "one", 2: "two", 3: "three"}


def _name(data: GameData, skill: str) -> str:
    return next((s.name for s in data.skills if s.id == skill), skill)


def _held(state: GameState, purpose: str) -> Lasting:
    spell = state.lasting.get(purpose)
    if spell is None:
        raise Rejected(f"no {purpose} spell is still with the character")
    return spell


def _hazard(words: str) -> str:
    return words.strip().lower()


def settle_target(purpose: str, target: str) -> str:
    """What the spell is kept as working on: an `endure` cast may name its hazard as `hazard:cold`."""
    if purpose == "endure" and target.lower().startswith(HAZARD):
        return target[len(HAZARD) :].strip() or target
    return target


def check_unused(state: GameState, data: GameData, skill: str) -> None:
    """A skill leaves a lasting spell once until a full rest or a new day; a failed cast counts."""
    if skill in state.lasting_used:
        raise Rejected(f"{_name(data, skill)} can be used again after a full rest or on a new day")


def leave(sim: Simulation, purpose: str, skill: str, target: str) -> str:
    """The spell stays with the character; one of the same purpose ends. Returns what the narrator is told."""
    sim.emit("lasting_set", {"purpose": purpose, "skill": skill, "target": target, "day": sim.state.day})
    name = _name(sim.rules.data, skill)
    if purpose == "speak":
        return (
            f"{name} brings an answer. Give it from the facts in your brief alone; it may not know, and it "
            "never hints at a secret. One later request_check that uses what was learned takes uses: speak."
        )
    if purpose == "scout":
        return (
            f"{name} shows what is there now, from the facts in your brief alone. One later request_check "
            "there takes uses: scout, or the next start_fight takes scouted: true."
        )
    if purpose == "pass":
        return (
            f"{name} holds: {target} misses what it hides, be it who the character is, that they are there, "
            "or a thing they carry. One later request_check to get past takes uses: pass."
        )
    return f"{name} holds: apply_effect with {HAZARD}{target} does nothing until a full rest or a new day."


def check_bonus(state: GameState, data: GameData, uses: str | None, trial: bool) -> list[tuple[str, int]]:
    """The bonus of the lasting spell a check says it uses, by the skill's name."""
    if uses is None:
        return []
    if trial:
        raise Rejected("no lasting spell helps in a Trial")
    if state.fight is not None:
        raise Rejected("a lasting spell helps a check outside a fight")
    return [(_name(data, _held(state, uses).skill), data.affinity_rules.lasting.check_bonus)]


def check_scouted(state: GameState) -> None:
    _held(state, "scout")


def spend(sim: Simulation, purpose: str, on: Literal["check", "fight"]) -> None:
    skill = _held(sim.state, purpose).skill
    sim.emit("lasting_spent", {"purpose": purpose, "skill": skill, "on": on})


def check_hazard(state: GameState, data: GameData, source: str) -> None:
    """An `endure` spell keeps its one hazard from doing damage; any other still hurts."""
    spell = state.lasting.get("endure")
    if spell is None or not source.startswith(HAZARD):
        return
    if _hazard(source[len(HAZARD) :]) == _hazard(spell.target):
        raise Rejected(
            f"{_name(data, spell.skill)} keeps {spell.target} from hurting the character until a full rest "
            "or a new day"
        )


def clear(sim: Simulation, reason: Literal["rest", "day"]) -> None:
    """Every lasting spell ends, and each skill can leave one again. The one that was made to last (Last All
    Day, D-258) goes on through a new day, and ends with a full rest."""
    state, stays = sim.state, []
    if state.all_day is not None and reason == "day":
        stays = [purpose for purpose, spell in state.lasting.items() if spell.skill == state.all_day.skill]
    if state.lasting or state.lasting_used:
        ended = [spell.skill for purpose, spell in state.lasting.items() if purpose not in stays]
        kept = {"kept": stays} if stays else {}
        sim.emit("lasting_cleared", {"reason": reason, "skills": ended, **kept})
    if state.all_day is not None and reason == "rest":
        sim.emit("all_day_ended", {"skill": state.all_day.skill, "target": state.all_day.target})


def all_day(sim: Simulation, purpose: str, skill: str, target: str) -> str:
    """Last All Day (D-258): this use holds until the next full rest, in place of the one before."""
    before = sim.state.all_day
    ends = {"ends": before.skill} if before is not None and before.skill != skill else {}
    sim.emit("all_day_set", {"skill": skill, "target": target, "purpose": purpose, **ends})
    name = _name(sim.rules.data, skill)
    said = f"{name} on {target} lasts until the character's next full rest: let the story show that it holds."
    if before is None or before.skill == skill:
        return said
    return f"{said} {_name(sim.rules.data, before.skill)} on {before.target} no longer lasts that long."


# Words --------------------------------------------------------------------------------------------------


def _moves(data: GameData) -> str:
    n = data.affinity_rules.lasting.intents
    return f"next {_COUNT.get(n, n)} moves" if n != 1 else "next move"


def _the(target: str) -> str:
    """`cold` reads as "The cold"; a target that has its own article or owner keeps it."""
    first = target.split(" ", 1)[0].lower()
    shown = target if first in ("the", "a", "an", "his", "her", "their", "my", "your") else f"the {target}"
    return shown[:1].upper() + shown[1:]


def offers(data: GameData, purpose: str) -> str:
    """What a purpose leaves behind, for a skill's words at a pick; empty if it leaves nothing."""
    bonus = adds(data.affinity_rules.lasting.check_bonus)
    return {
        "speak": f"ask, and one later roll that uses the answer gets {bonus}",
        "scout": f"look ahead, and one roll there gets {bonus}, or the next fight shows each foe's "
        f"{_moves(data)}",
        "endure": "one harm, such as the cold or a fever, can't hurt you until you rest",
        "pass": f"go by unseen, as someone else or with a thing hidden, and one roll to do it gets {bonus}",
    }.get(purpose, "")


def rows(state: GameState, data: GameData) -> list[dict[str, str]]:
    """For the Character tab and the terminal sheet: each spell still there, and what it does."""
    bonus = adds(data.affinity_rules.lasting.check_bonus)
    does = {
        "speak": "You asked {target}. One roll that uses the answer gets " + f"{bonus}.",
        "scout": "You scouted {target}. One roll there gets "
        + f"{bonus}, or the next fight shows each foe's {_moves(data)}.",
        "pass": "You can get past {target}. One roll to do it gets " + f"{bonus}.",
    }
    return [
        {
            "name": _name(data, spell.skill),
            "does": does[purpose].replace("{target}", spell.target)
            if purpose in does
            else f"{_the(spell.target)} can't hurt you.",
        }
        for purpose, spell in state.lasting.items()
    ] + [
        {
            "name": _name(data, held.skill),
            "does": f"{_the(held.target)}: it lasts until your next full rest.",
        }
        for held in _told_all_day(state)
    ]


def _told_all_day(state: GameState) -> list[AllDay]:
    """The skill made to last, unless it is one of the lasting spells, which have a line of their own."""
    held = state.all_day
    mine = held is not None and any(spell.skill == held.skill for spell in state.lasting.values())
    return [held] if held is not None and not mine else []


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's brief: one line for each lasting spell, and the exact words that use it."""
    bonus = adds(data.affinity_rules.lasting.check_bonus)
    found = []
    for purpose, spell in state.lasting.items():
        does = {
            "speak": f"one check that uses it gets {bonus} (`uses: speak`)",
            "scout": f"one check there gets {bonus} (`uses: scout`), or the next fight shows each foe's "
            f"{_moves(data)} (`scouted: true`)",
            "pass": f"one check to get past gets {bonus} (`uses: pass`)",
        }.get(purpose, f"`{HAZARD}{spell.target}` can't hurt the character; name that harm exactly so")
        found.append(f"Lasting: {_name(data, spell.skill)}, {spell.target}: {does}.")
    for held in _told_all_day(state):
        found.append(
            f"Lasting: {_name(data, held.skill)}, {held.target}: it holds until the character's next full "
            "rest. Let the story show it; it changes no roll, and stops no attack in a fight."
        )
    return found
