"""Whether a skill does what it says without breaking anything.

It is used at many moments of real fights. Each use must not crash, a refusal must leave no trace, the events
must replay to the same state, and what the player reads must hold no ids or loose braces. Then each of its
effects is taken away in turn: if nothing in the fights ever changes, no rule keeps that effect's word.
"""

from __future__ import annotations

import contextlib
import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from lab import plan as plans
from lab.choice import Moment, ready, situations, staged
from lab.hand import Hand, skill_of
from lab.plan import Plan
from lab.play import moves_for, over, play
from pantheon.engine.state import EventRecord, apply_event, own_copy
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import Rejected, check_preview, tool_definitions
from pantheon.ui.cli import cards, skill_cards
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import move_rule, sheet_words
from pantheon.world.schemas import Effect

AFTER = 3  # Turns played on when an effect is taken away, so that one that lasts can show.
_LOOSE = (
    (re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b"), "an id"),
    (re.compile(r"\bf\d\b"), "a foe's id"),
    (re.compile(r"[{}]|\bNone\b(?! of)"), "an unfilled place"),
    (re.compile(r"\b1 (?:turns|hits|foes)\b|\b[2-9] (?:turn|hit|foe)\b(?! )"), "a wrong plural"),
)
_CALL = re.compile("|".join(d["name"] for d in tool_definitions()))  # Words for the narrator, not the player.
DICE = 3  # Tries of an effect at each staged turn before it is said to change nothing.
FEW = 5  # Fewer uses than this say nothing about a skill's effects.
_STYLE = re.compile(r"\[/?[a-z ]+\]")


@dataclass
class Checked:
    uses: int = 0
    prepared: int = 0
    cases: int = 0
    companion_effects: int = 0
    story: list[str] = field(default_factory=list)
    faults: dict[str, str] = field(default_factory=dict)  # What went wrong, and the first example.
    refused: dict[str, int] = field(default_factory=dict)  # The engine's words, and how often.
    idle: list[str] = field(default_factory=list)  # Effects that never changed anything.

    @property
    def crashed(self) -> bool:
        return any(what.startswith("it crashed") for what in self.faults)

    @property
    def mostly(self) -> str:
        """The engine's usual reason for refusing it."""
        return max(self.refused, key=lambda w: self.refused[w], default="")


def loose(text: str) -> str | None:
    """What a player should never read, if the text holds any."""
    clean = _STYLE.sub("", text)
    return next((f"{what}: {m.group(0)}" for rule, what in _LOOSE if (m := rule.search(clean))), None)


def _without(rules: Rules, skill_id: str, effect_id: str) -> Rules:
    """The rules with one effect of the skill saying nothing. A `story` effect does nothing in a fight; taking
    the row out instead would give an attack its element's plain condition."""
    data, mute = rules.data, "lab_says_nothing"
    row = skill_of(data, skill_id)
    changed = row.model_copy(update={"effects": tuple(mute if e == effect_id else e for e in row.effects)})
    none = Effect(id=mute, affinity=row.affinity or "iron", name="Nothing", kind="story")
    adapted = data.adapted.model_copy(
        update={"changed": tuple(changed if s.id == skill_id else s for s in data.adapted.changed)}
    )
    return replace(
        rules,
        data=data.model_copy(
            update={
                "skills": tuple(changed if s.id == skill_id else s for s in data.skills),
                "effects": (*data.effects, none),
                "adapted": adapted,
            }
        ),
    )


def _use(moment: Moment, hand: Hand, plan: Plan, skill_id: str, seed: int, rules: Rules) -> list[EventRecord]:
    """The events of one use and the turns after it, under these rules; none if it is refused."""
    sim, rnd = ready(moment.fresh(), seed), random.Random(seed)
    sim.rules = rules
    if not play(sim, moves_for(sim, hand.stat, skill_id)[0], rnd)[0]:
        return []
    for _ in range(AFTER):
        if not over(sim):
            plans.step(sim, hand.stat, plan, rnd)
    return [e for e in sim.events if e[0] != "effect_fired"]  # That one says its name, not what it did.


def _read(sim: Simulation, skill_id: str, stat: str) -> dict[str, str]:
    """Everything the player reads about the skill as it stands."""
    state, data = sim.state, sim.rules.data
    card = skill_cards.skill_card(state, data, skill_id)
    move = moves_for(sim, stat, skill_id)[0]
    return {
        "the card": cards.as_text(card) if card is not None else "",
        "the sheet": sheet_words(state, data, skill_of(data, skill_id)),
        "the move's line": move_rule(state, data, move),
    }


def check(rules: Rules, hand: Hand, plan: Plan, skill_id: str, seen: Sequence[Moment]) -> Checked:
    found = Checked()

    def fault(what: str, example: str) -> None:
        found.faults.setdefault(what, example)

    usable = []
    extra = situations(rules, hand, skill_id, FEW * 2)
    found.cases = len(extra)
    for n, moment in enumerate([*seen, *extra]):
        sim, rnd = ready(moment.fresh(), n + 1), random.Random(n + 1)
        try:
            for where, text in _read(sim, skill_id, hand.stat).items():
                if (bad := loose(text)) is not None:
                    fault(f"{where} holds {bad}", text)
            move = moves_for(sim, hand.stat, skill_id)[0]
            before = own_copy(sim.state)
            with contextlib.suppress(Rejected):
                check_preview(sim.state, rules.data, move)
            accepted, said = play(sim, move, rnd)
            if not accepted:
                if sim.events or sim.state != before:
                    fault("a refusal left a trace", said)
                if n >= len(seen):
                    fault("prepared use refused", said)
                    continue
                words = re.sub(r"\d+", "N", said)
                found.refused[words] = found.refused.get(words, 0) + 1
                continue
            if n < len(seen):
                found.uses += 1
            else:
                found.prepared += 1
                if any(t == "ally_part" for t, _ in sim.events):
                    found.companion_effects += 1
            usable.append((n + 1, moment))
            for where, text in (
                ("the summary", "" if _CALL.search(said) else said),
                *(("the Ledger", t) for t in ledger_lines(sim.events, rules.data)),
            ):
                if (bad := loose(text)) is not None:
                    fault(f"{where} holds {bad}", text)
            for type_, payload in sim.events:
                apply_event(before, type_, json.loads(json.dumps(payload)))
            if before != sim.state:
                fault("its events do not replay to the same state", said)
        except Exception as error:  # Any crash is a finding, not the end of the run.
            fault(f"it crashed: {type(error).__name__}", str(error)[:200])
    stage: list[tuple[int, Moment]] | None = None
    for effect_id in () if found.crashed else skill_of(rules.data, skill_id).effects:
        effect = rules.data.effect_of(effect_id)
        if effect and effect.kind == "story":
            found.story.append(effect_id)
            continue
        mute = _without(rules, skill_id, effect_id)

        def works(at: tuple[int, Moment], mute: Rules = mute, effect_id: str = effect_id) -> bool:
            seed, moment = at
            try:
                events = _use(moment, hand, plan, skill_id, seed, rules)
            except Exception as error:
                fault(f"it crashed during comparison: {type(error).__name__}", str(error)[:200])
                return False
            try:
                return events != _use(moment, hand, plan, skill_id, seed, mute)
            except Exception as error:
                fault(f"cannot isolate {effect_id}: {type(error).__name__}", str(error)[:200])
                return False

        if len(usable) < FEW or any(map(works, usable)):
            continue
        if stage is None:
            stage = [(k, m) for m in staged(rules, hand, skill_id) for k in range(1, DICE + 1)]
        if not any(map(works, stage)):
            found.idle.append(effect_id)
    return found
