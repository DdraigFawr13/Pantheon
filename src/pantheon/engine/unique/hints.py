"""The fight page's line for a unique Talent whose moment depends on this very turn (D-266).

A moment has a line only while this turn is its chance: a rule of the first turns, or something that the last
turn or the moves the foes show have set up. One that any turn can bring, or that comes by itself, has none.
What a line says must be what `moments.MOMENTS` asks when the turn is over.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from pantheon.engine.state import GameState, UniqueFight, UniqueTurn
from pantheon.engine.unique import fights, moments, parts
from pantheon.engine.unique import kept as keeps
from pantheon.world.schemas import GameData

_LATER = "After the first turn of a fight it can't."
_DO = {
    "attack": "attack",
    "guard": "block",
    "cast": "use a skill that isn't an attack",
    "trick": "try a trick",
    "settle": "talk to a foe",
    "study": "study a foe",
}  # In the player's words, for each move that Promised can name.


@dataclass(frozen=True)
class Coming:
    """The turn that is about to be played, as it begins, and those before it."""

    kept: UniqueFight
    now: UniqueTurn
    before: Sequence[UniqueTurn]
    names: dict[str, str]
    near: Sequence[str]  # The foes that can be attacked.
    full_hp: bool

    @property
    def last(self) -> UniqueTurn | None:
        return self.before[-1] if self.before else None

    @property
    def heavy(self) -> list[str]:
        """The foes that show a heavy attack."""
        return [foe for foe, shown in self.now.shown.items() if shown == moments.HEAVY]

    def one_of(self, foes: Iterable[str], *, near: bool = True) -> str:
        """These foes by name, "A, B or C", or "any of them" for a whole group; nothing if there is none, or
        none that can be attacked."""
        found = [self.names[f] for f in foes if f in self.names and (f in self.near or not near)]
        if len(found) > 2 and len(found) == len(self.names):
            return "any of them"
        return " or ".join([", ".join(found[:-1]), *found[-1:]] if len(found) > 1 else found)


def _eager(t: Coming) -> str:
    if not t.before:
        return "It works if you attack this turn and the next. Later in a fight it can't."
    if len(t.before) == 1 and any(m.move == "attack" for m in t.before[0].moves):
        return "It works if you attack this turn too. Later in a fight it can't."
    return ""


def _promised(t: Coming) -> str:
    made = {t.kept.nums.get(f"{k}_made"): t.kept.words.get(k, "") for k in ("last_plan", "plan")}
    turn = len(t.before) + 1
    first, _, second = made.get(turn - 2, "").partition(":")
    if second and any(m.move == first for m in t.before[-1].moves):
        return f"It works if you keep your promise this turn: {_DO[second]}."
    first, _, second = made.get(turn - 1, "").partition(":")
    if second:
        return f"Keep your promise this turn: {_DO[first]}. Then {_DO[second]} next turn, and it works."
    return ""


def _varied(t: Coming) -> str:
    two = [moments.did(turn)[-1:] for turn in t.before[-2:]]
    if len(two) < 2 or two[0] == two[1] or len(t.before) + 1 - t.kept.nums.get("varied", 0) < 3:
        return ""
    return "It works if you do something else this turn than on the last two."


def _of(foes: str, says: str) -> str:
    """The line with the foes it is about at its end, or none without them."""
    return f"It works if {says}: {foes}." if foes else ""


def _attacking(t: Coming, foes: Iterable[str]) -> str:
    """Those of them that will attack this turn, by name, within reach or not."""
    return t.one_of((f for f in foes if f not in t.now.idle), near=False)


def _vengeful(t: Coming) -> str:
    foes = t.last.came if t.last is not None and t.last.lost else {}
    return _of(t.one_of(foes), "you hit a foe this turn that hurt you last turn")


LINES: dict[str, Callable[[Coming], str]] = {
    "measured": lambda t: "" if t.before else f"It works if you don't attack this turn. {_LATER}",
    "sudden": lambda t: (
        "" if t.before or not t.near else f"It works if your attack succeeds this turn. {_LATER}"
    ),
    "eager": lambda t: _eager(t) if t.near else "",
    "coiled": lambda t: (
        "It works if you attack this turn, right after your block."
        if t.near and moments.guarded(t.last)
        else ""
    ),
    "still": lambda t: "It works if you block this turn too." if moments.guarded(t.last) else "",
    "flowing": lambda t: (
        "It works if you use a skill this turn too, the third turn in a row."
        if moments.in_a_row(t.before) % 3 == 2
        else ""
    ),
    "varied": _varied,
    "promised": _promised,
    "vengeful": _vengeful,
    "headlong": lambda t: _of(t.one_of(t.heavy), "you hit a foe this turn during its heavy attack"),
    "unbroken": lambda t: _of(_attacking(t, t.heavy), "your block stops a heavy attack this turn"),
    "steadfast": lambda t: _of(
        _attacking(t, t.heavy), "a heavy attack hurts you this turn and you are still standing"
    ),
    "loud": lambda t: _of(
        _attacking(t, (f for f, row in t.kept.foes.items() if row.get("dare"))),
        "a foe that you dared attacks you this turn",
    ),
    "sly": lambda t: _of(t.one_of(t.now.idle), "you attack a foe this turn that isn't attacking anybody"),
    "spotless": lambda t: (
        "It works if you hit a foe this turn, while you have all your HP." if t.full_hp and t.near else ""
    ),
    "festering": lambda t: _of(t.one_of(t.now.marks), "you hit a foe this turn that has a mark on it"),
    "layered": lambda t: _of(t.one_of(t.now.marks), "you put a second mark this turn on a foe that has one"),
}


def this_turn(state: GameState, data: GameData) -> tuple[str, str] | None:
    """The Talent's name and what it asks of the turn that begins now, if that is its chance."""
    held, kept, fight = parts.held(state, data), keeps.of(state), state.fight
    if held is None or kept is None or fight is None or not state.hp:
        return None
    line = LINES.get(str(held.params["moment"]))
    if line is None or kept.now is not None or (held.params["once"] and kept.fired):
        return None
    now = fights.begun(state, data)
    near = [f.id for f in fight.reachable]
    says = line(Coming(kept, now, kept.turns, keeps.who(state), near, now.hp >= state.max_hp))
    return (held.label, says) if says else None
