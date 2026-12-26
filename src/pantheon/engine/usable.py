"""Which skills on offer would work for a character as they stand (D-232): a full rest offers those first.
And which are for life outside fights (`outside`, D-242): each offer holds one where it can.

A skill still counts as usable when only its extra depends on the foe itself, such as its affinity: any
character may meet such a foe. It does not when it asks for something only another skill brings, and none is
known that does.
"""

from __future__ import annotations

from pantheon.engine.own_paths import needs_another, no_hit
from pantheon.engine.state import GameState
from pantheon.engine.talent_draw import leaves, leaves_condition
from pantheon.world.lookup import row_of
from pantheon.world.schemas import GameData, Skill

_ATTACKS = ("bolt", "strike")
_OUTSIDE = ("shape", "sense")  # The forms made for life outside fights; a Shape works nowhere else.
MARKS = "marks"  # What an `own` effect's `needs` says when any mark on a foe will do.
# Skills that move the marks other skills leave.
_MOVES_MARKS = ("keep_on_ice", "wind_catch")
# Skills refused in a fight until a clean hit of their affinity has set them up, and what else does that.
_AFTER_A_HIT = {"push_away": ("iron", ()), "spark_dodge": ("storm", ("static_coat",))}


def attacks(data: GameData, skill: Skill) -> bool:
    """Whether it is an attack that does a hit by itself, with nothing else known."""
    return skill.form in _ATTACKS and not no_hit(data, skill) and not needs_another(data, skill)


def outside(data: GameData, skill: Skill) -> bool:
    """Whether it is for life outside fights (D-242): its form is, or a purpose names it. A fight skill that
    can also force a door, cross a gap, heal or sway someone does not count: a talker calls it one still."""
    return skill.form in _OUTSIDE or any(skill.id in p.skills for p in data.purposes)


def _asks_for(data: GameData, skill: Skill) -> set[str]:
    """The conditions a skill's effects ask of its foe, by id, or MARKS for any."""
    found = {MARKS} if skill.id in _MOVES_MARKS else set()
    known = {MARKS, *(c.id for c in data.conditions)}
    for effect in (data.effect_of(e) for e in skill.effects):
        if effect is not None:
            when = effect.params.get("when")
            found.add(str(when.get("target_has", "")) if isinstance(when, dict) else "")
            found.add(str(effect.params.get("needs", "")))
    return found & known  # `needs` is a number on some rules, which asks for nothing.


def usable(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether the skill, once learned, has all it asks for from itself and the skills known."""
    rows = data.skills_on(True)
    known = [s for i in state.skills if (s := row_of(rows, i) or state.invented.get(i)) is not None]
    if skill.id in _AFTER_A_HIT:
        affinity, others = _AFTER_A_HIT[skill.id]
        if not any(s.id in others or (s.form in _ATTACKS and affinity in s.affinities) for s in known):
            return False
    return all(
        any(leaves_condition(data, s) if asked == MARKS else leaves(data, s, asked) for s in [skill, *known])
        for asked in _asks_for(data, skill)
    )
