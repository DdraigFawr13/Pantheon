"""How long a scene is told (D-260): longer where a moment matters, shorter in between. The one home of the
numbers. Code picks the length where the state shows it (a fight, a floor of a rift); elsewhere the narrator
picks, because no state says whether a talk matters.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import NamedTuple

from pantheon.engine.state import Foe, GameState
from pantheon.engine.story_foes import story_turns
from pantheon.narrator.notices import scene_words


class Length(NamedTuple):
    low: int
    high: int
    aim: int  # Below the middle: told a length, narrators write about a fifth past it or more (D-175, D-260).

    @property
    def words(self) -> str:
        return f"{self.low} to {self.high} words"


# The owner's choice of 2027-01-02: a little longer than ChatGPT's middle scene of 244 words (D-309).
# Scenes come out near the top of their range, so the top of the short one is what sets the length of most.
SHORT = Length(180, 270, 200)
LONG = Length(300, 400, 310)
OPENING = Length(180, 280, 220)  # The morning at the mill: the first page anybody reads (D-309).
EITHER = Length(SHORT.low, LONG.high, SHORT.aim)  # What a scene the narrator picked a length for may run to.
_BIG = frozenset({"fight_started", "fight_ended", "rift_entered", "rift_descended", "day_away"})
_RESTS = 3  # Scenes after a long one in which the narrator may not pick the long length again.
_THREATS = ("minion", "standard", "elite")  # Weakest first.


def _strength(foe: Foe) -> tuple[int, int, int]:
    """How strong a foe is to the player: a plan that weakened it does not make it a lesser one (D-232)."""
    return foe.tier, _THREATS.index(foe.worth) if foe.worth in _THREATS else len(_THREATS), foe.max_hp


def turned(before: GameState, after: GameState) -> bool:
    """Whether this turn turned a fight that goes on: the character fell, or the strongest foe is down and
    only weaker ones are left."""
    if before.fight is None or after.fight is None:
        return False
    if after.downed and not before.downed:
        return True
    left = after.fight.standing
    top = max(map(_strength, before.fight.standing), default=None)
    return bool(left) and top is not None and all(_strength(f) < top for f in left)


def rests(scenes: Sequence[str]) -> bool:
    """Whether a long scene stands among the last few. Given the choice, narrators took the long length for
    two scenes in three (MF21.S5b), so code says when they have it."""
    return any(scene_words(scene) >= LONG.low for scene in scenes[-_RESTS:])


def of_turn(
    before: GameState,
    after: GameState,
    types: Iterable[str],
    turn: int | None = None,
    scenes: Sequence[str] = (),
) -> Length:
    """The length asked of a scene, from the state on both sides of it, the types of its events and the
    scenes before it, oldest first."""
    types = set(types)
    if "morning_begun" in types:
        return OPENING
    if not _BIG.isdisjoint(types) or turned(before, after) or story_turns(before, turn):
        return LONG
    return SHORT if before.fight is not None or rests(scenes) else EITHER


def rule(state: GameState, turn: int | None = None, scenes: Sequence[str] = ()) -> str:
    """What the brief asks for, before anything of the turn is settled. `scenes` are the last ones, oldest
    first."""
    if turn is not None and turn <= 1:
        return f"{OPENING.words}, so aim for about {OPENING.aim}: the game's first page."
    if story_turns(state, turn):
        return (
            f"{LONG.words}, so aim for about {LONG.aim}: this turn holds a moment of the story's own (D-263)."
        )
    short = f"{SHORT.words}, so aim for about {SHORT.aim}"
    if state.fight is not None:
        return f"{short}: a turn in the middle of a fight. The game says so if this turn turns or ends it."
    if rests(scenes):
        return (
            f"{short}, also in a new place or a talk that matters, since a long scene was told a short while "
            f"ago. Only if it starts a fight, {LONG.words}."
        )
    return (
        f"{short}. Only when it starts a fight, is the first in a new place, or holds a talk that changes "
        f"what comes next (a big ask, a secret, a first meeting), {LONG.words}, so aim for about {LONG.aim}. "
        "When in doubt, the shorter."
    )


def outcome_note(before: GameState, after: GameState, types: Iterable[str], turn: int | None = None) -> str:
    """Said before the prose, once the turn's result has made a fight turn a big one."""
    if before.fight is None or of_turn(before, after, types, turn) is not LONG:
        return ""
    what = "ends the fight" if after.fight is None else "turns the fight"
    return f"[This turn {what}, so tell it longer: {LONG.words}, aim for about {LONG.aim}.]"


def line(words: int, asked: Length) -> str:
    """The saved scene's length beside what was asked, so the narrator never counts it (MF17.S1)."""
    said = "short" if words < asked.low else "long" if words > asked.high else "right"
    return f"Scene length: {words} words, {said} ({asked.words} asked)."
