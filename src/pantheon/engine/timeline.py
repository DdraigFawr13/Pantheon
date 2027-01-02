"""One uncommitted turn of play: a copy of the state, the RNG and the events it produced (architecture 3)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from copy import copy
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from pantheon.engine import clever_moves, deeds, weapon_history
from pantheon.engine.checks import CheckRequest, Outcome
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STANDING_MAX, STANDING_MIN, EventRecord, GameState, apply_event, own_copy
from pantheon.world.gates import Node
from pantheon.world.schemas import GameData

# What a skill may leave in a fight, each noted with the skill that left it (MF7, D-216).
_LEFT = ("condition_applied", "own_changed", "self_effect_applied", "shell_changed", "ground_changed")


class Rejected(ValueError):
    """The engine refuses a request. Raised at validate, before any roll or event (D-022)."""


@dataclass(frozen=True)
class Rules:
    data: GameData
    flag_setters: dict[str, str]
    permadeath: bool = False
    flag_roles: dict[str, str] = field(default_factory=dict)  # Flag key to the NPC role that opens it.
    secret_gates: tuple[tuple[str, Node], ...] = ()  # `world/secret/` ids and gates, by id (M3 S4).
    had_talents: frozenset[str] = frozenset()  # Unique Talents of the owner's other characters (D-261).


@dataclass(frozen=True)
class SummaryDue:
    """A scene or chapter summary the save owes this turn (M3, D-086), as the scribe tools check it.

    `problems` holds the checks the engine cannot make itself (numbers from the span, hidden canon); the
    memory package builds it, since the engine reads no save and no world text.
    """

    level: str  # "scene" or "chapter"
    span_start: int
    span_end: int
    max_words: int
    problems: Callable[[str], list[str]]

    @property
    def tool(self) -> str:
        return f"summarize_{self.level}"


class _DoneBy:
    """`Simulation.done_by`: a fight opens about ten of these an exchange, so it is a plain class."""

    __slots__ = ("sim", "skill", "was")

    def __init__(self, sim: Simulation, skill: str | None) -> None:
        self.sim, self.skill = sim, skill

    def __enter__(self) -> None:
        self.was, self.sim.by = self.sim.by, self.skill

    def __exit__(self, *_: object) -> None:
        self.sim.by = self.was


def foes_grown(state: GameState, data: GameData) -> dict[str, Any] | None:
    """What gives HP to the foes of a fight begun before they had any (MF9.S3): each keeps its share of the
    hits it had. None when there is nothing to do."""
    if state.fight is None or all(f.hit_hp > 1 for f in state.fight.foes):
        return None
    table, foes = data.combat, {}
    for f in state.fight.foes:
        size = table.hit_hp_at(f.tier)
        foes[f.id] = {
            "hp": f.hp * size,
            "max_hp": max(f.hp, table.threats[f.threat].hits) * size,
            "hit_hp": size,
        }
    return {"foes": foes}


class Simulation:
    def __init__(self, state: GameState, rng: RngStreams, rules: Rules, turn: int) -> None:
        self.state = own_copy(state)
        self.rng = rng
        self.rules = rules
        self.turn = turn
        self.events: list[EventRecord] = []
        self.deeds = own_copy(state.deeds)  # Tallied as events happen; saved by `titles.settle`.
        self.claims: dict[str, str | None] = {}  # Hidden titles this turn earned, each with its check id.
        self.rare_claims: dict[str, str | None] = {}  # Epics whose deed this turn did (D-208), the same way.
        self.remembered = weapon_history.elites(state)  # Before this turn, for `weapon_history.settle`.
        self.noted = clever_moves.keys(state)  # The same, for `clever_moves.settle`.
        self.checks: dict[str, Outcome] = {}
        self.check_requests: dict[str, CheckRequest] = {}  # What each check rolled against, for a reroll.
        self.last_check: str | None = None  # The check the last accepted call rolled, if it was a check.
        self.last_roll: str | None = None  # The check it rolled, whatever the call was: a fight move, a cast.
        self.rolled: str | None = None  # The stat rolled for the move under way: its hits' size (MF9.S3).
        self.edged = False  # Whether an edge on the weapon counts: `weapon_magic.attacking`.
        self.choice: str | None = None  # What the player chose with it, for the rules it plays (MF16).
        self.also: tuple[str, ...] = ()  # The foes the player named beside the move's target (D-240).
        self.by: str | None = None  # The skill whose doing this is, on the affinity rules (MF7).
        self.put_away: set[str] = set()  # Good rolls the player put away for later (Saved Luck, D-207).
        self.rerolled = False  # One reroll a turn (D-059 Fair Wager).
        self.flagged_check = False  # One search or wilds check a turn (D-060 A10).
        self.damaged_by: set[str] = set()
        self.xp_this_turn = 0
        self.ended_threads: list[int] = []  # Hooks the character ended, for `threads.settle` (MF8.S7).
        self.prose = ""  # This turn's scene, once it is written, and whether the narrator has said what
        self.hand_told = False  # became of the weapon in it (D-316).
        self.suggested = False
        self.pressing = False  # The scene ends in danger outside a fight (`engine/quiet.py`, D-266).
        self.gains_told: list[str] = []  # This turn's brief told of what was gained (`pace.begin`).
        self.day_away: Any = None  # What a day that passes this turn holds (`day_away.begin`, D-321),
        self.lapses_told = False  # and whether this turn's brief told of what ran out.
        self.told_way: str | None = None  # The way back the brief named, "" for none (`wayback.begin`).
        self.story_told: str | None = None  # The ended story whose end this turn's scene tells (MF11.S5a).
        self.rested = False
        self.exempt_from_limits = False
        self.call_counts: Counter[str] = Counter()
        self.standing_causes: set[str] = set()  # Entities whose Standing a witnessed deed changed this turn.
        self.witnessed_gains: set[str] = set()  # Gods with a direct witnessed notable or grave gain (A8).
        self.studies: dict[str, tuple[str, int]] = {}  # Check id to the creature and tier it studies (MF.S3).
        self.job_checks: dict[
            str, str
        ] = {}  # Check id to the job it works on, until `jobs.settle` counts it.
        self.job_rolls: set[str] = set()  # Those it has counted: no roll moves a job twice (D-266).
        self.plain_checks: set[str] = set()  # The checks `request_check` and `cast` rolled (MF.S8).
        self.asked: dict[str, str] = {}  # Check id to the known person it asks for something (MF.S6).
        self.search_check: tuple[str, int] | None = None  # A search for a companion, its day (MF.S6).
        self.grudge_checks: dict[str, int] = {}  # Check id to the grudge it tries to end (MF.S7).
        # A blow would bring the character down: the player may forget one of these skills to stay up (D-207).
        self.forget: Callable[[list[str]], str | None] | None = None
        self.told: list[str] = []  # The scenes the player has read, which a trick may quote (D-254).
        self.said = ""  # What the player typed this turn: only their own words make a vow (MF.S9).
        self.vow_checks: dict[str, int] = {}  # Check id to the vow it works on (MF.S9).
        self.trial_opens = False  # The player faces a Trial and nobody has said who judges it (MF8.S10).
        self.trial_checks: dict[int, str] = {}  # Trial hook id to the check linked to it this turn (S4).
        self.beat_causes: set[str] = set()  # Clocks a failed or lapsed beat this turn lets advance.
        self.summary_due: SummaryDue | None = None  # The summary this turn's scribe step owes (M3).
        self.summaries: list[dict[str, Any]] = []  # Accepted ones; the commit stores them, never as events.
        if (grown := foes_grown(self.state, rules.data)) is not None:  # Before anything can touch a foe.
            self.emit("foes_grown", grown)

    def count_call(self, name: str, limit: int) -> None:
        """Refuse a narrator call past its per-turn limit (D-031)."""
        if self.exempt_from_limits:
            return
        if self.call_counts[name] >= limit:
            raise Rejected(f"{name} has reached its limit this turn ({limit}); leave the rest out")
        self.call_counts[name] += 1

    def failed_plainly(self) -> bool:
        """Whether something the character tried outside a fight, a craft or a gather failed this turn."""
        return any(self.checks[c] is Outcome.FAILURE for c in self.plain_checks)

    def mark(self) -> dict[str, Any]:
        """This moment of the turn, to come back to with `rewind`."""
        kept = {k: own_copy(v) if isinstance(v, BaseModel) else copy(v) for k, v in vars(self).items()}
        return {**kept, "rng": self.rng.state(), "rules": self.rules}

    def rewind(self, mark: dict[str, Any]) -> None:
        """Undo everything since the mark, the dice included, as if it had not happened."""
        self.rng.restore(mark["rng"])
        for name, value in mark.items():
            if name not in ("rng", "events"):
                setattr(self, name, value)
        self.events[:] = mark["events"]

    def emit(self, type_: str, payload: dict[str, Any]) -> None:
        if type_ == "skill_gained" and self._learned_changed(payload["skill"]):
            payload = {**payload, "changed": self.rules.data.adapted.change_key(payload["skill"])}
        if self.by is not None and type_ in _LEFT:
            payload = {"by": self.by, **payload}
        if (called := self._called(type_, payload)) is not None:
            payload = {**payload, "called": called}
        apply_event(self.state, type_, payload)
        self.events.append((type_, payload))
        deeds.note(self, type_, payload)

    @contextmanager
    def rolling(self, stat: str | None) -> Iterator[None]:
        """The character's hits in here are of this stat; with None, of their best (`foe_hp.hit`)."""
        was, self.rolled = self.rolled, stat
        try:
            yield
        finally:
            self.rolled = was

    def done_by(self, skill: str | None) -> _DoneBy:
        """What happens in here is this skill's doing; with None, no skill's."""
        return _DoneBy(self, skill)

    def _called(self, type_: str, payload: dict[str, Any]) -> str | None:
        """What the player calls a piece they improved, on a line that puts it on or gives it up (D-238)."""
        if type_ not in ("item_equipped", "item_changed"):
            return None
        item = payload["item"]
        left = self.state.inventory.get(item, 0) + payload.get("quantity", 0)
        return self.state.own_names.get(item) if type_ == "item_equipped" or left <= 0 else None

    def _learned_changed(self, skill: str) -> bool:
        """Whether this skill is new to the character and has other rules on the affinity rules (MF7)."""
        return skill not in self.state.skills and any(s.id == skill for s in self.rules.data.adapted.changed)


def change_standing(sim: Simulation, entity: str, delta: int, reason: str) -> None:
    current = sim.state.standing.get(entity, 0)
    value = max(STANDING_MIN, min(STANDING_MAX, current + delta))
    sim.emit(
        "standing_changed", {"entity": entity, "delta": value - current, "value": value, "reason": reason}
    )
