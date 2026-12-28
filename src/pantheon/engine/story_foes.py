"""Who fights in a written story, and how strong they are for this character (MF11.S5d, D-236).

A story's own foes have the strength it gives them, so that they are a danger: `start_fight` takes them no
weaker and no stronger, and the narrator's brief says it first. A lead foe (MF11.S8, D-263) may be easier to
beat for what the character did before, and those with him can be met without him.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import NamedTuple

from pantheon.engine import lead_foe
from pantheon.engine.due import own_paths, precondition_view
from pantheon.engine.state import Fight, Foe, GameState, StoryPast, StoryRun
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.turns_up import foes_in, from_level, words_of
from pantheon.world.gates import evaluate, parse
from pantheon.world.names import foe_words
from pantheon.world.schemas import Arc, FoeGroup, GameData, StoryFoes


class Comer(NamedTuple):
    """A foe `start_fight` asks for, with its threat before any plan. `kind`: one of the game's own kinds,
    which has a strength of its own."""

    name: str
    creature: str
    tier: int
    threat: str
    kind: bool = False


def _run(state: GameState, arc: Arc) -> StoryRun | StoryPast | None:
    return state.story_run(arc.id) or state.stories.get(arc.id)


def _group(state: GameState, data: GameData, arc: Arc, own: StoryFoes, *, led: bool = True) -> FoeGroup:
    """All that come together at this level. Without the lead foe (`led` False), those the ordinary table
    leaves once its first foe, who is he, is taken out (W14)."""
    level = max(state.steps, 1)
    if own.id is None:
        return from_level(own.strength, level)
    if not led:
        group = from_level(own.strength, level)
        first = next(iter(group))
        return {role: n - (role == first) for role, n in group.items() if n - (role == first)}
    view = {**precondition_view(state, data), **own_paths(_run(state, arc))}
    table = next((r.strength for r in own.eased if evaluate(parse(r.when), view)), own.strength)
    return from_level(table, level)


def is_one(own: StoryFoes, foe: Comer) -> bool:
    """Whether a foe is one of these: its name or its creature holds the words they go by."""
    said = [set(foe_words(s)) for s in (foe.name, foe.creature)]
    return not foe.kind and any(set(words) <= s for words in own.words for s in said)


def strongest_first(state: GameState, data: GameData, arc: Arc, own: StoryFoes) -> list[tuple[str, int]]:
    """The threat and tier of each sort of them, in the order the story writes."""
    return [(threat, tier) for threat, tier, _ in foes_in(_group(state, data, arc, own), state.tier)]


def check(state: GameState, data: GameData, foes: Sequence[Comer]) -> None:
    """`start_fight`: a foe of the story's own has the strength its story gives it."""
    lead_foe.check_there(state, data, [f.name for f in foes])
    for arc, _ in lead_foe.held(state, data):
        for own in arc.foes:
            _check_row(state, data, arc, own, foes)


def _check_row(state: GameState, data: GameData, arc: Arc, own: StoryFoes, foes: Sequence[Comer]) -> None:
    lead = next((f for f in foes if own.leads(f.name)), None)
    come = Counter((f.threat, f.tier) for f in foes if f is lead or is_one(own, f))
    group = _group(state, data, arc, own, led=lead is not None)
    if not come or not group:
        return
    due = foes_in(group, state.tier)
    strongest = (due[0][0], due[0][1])  # As the story writes them: one alone is no weakling either.
    first = lead is None or (lead.threat, lead.tier) == strongest
    if not first or strongest not in come or come - Counter({(t, tier): n for t, tier, n in due}):
        named = lead.name if lead is not None else own.called[0]
        whose = f", and {named} is the first of these" if lead is not None else ""
        raise Rejected(
            f"the story sets how strong its own foes are ({named}): {words_of(group, state.tier)}{whose}. "
            "When fewer come, the first of these is among them"
        )


def fight_over(sim: Simulation, fight: Fight, result: str) -> None:
    """After `fight_ended`: a fight with a story's own foes that was won or lost, for the card at its end
    (MF11.S16). Won means that the first of them there fell, and lost a Reckoning. When both happened, the
    rest of a band won it for them, but a lead foe is still beaten and a creature still dead. One that was
    talked down, or that somebody ran from, is neither."""
    if fight.trial:
        return
    state = sim.state
    for arc, _ in lead_foe.held(state, sim.rules.data):
        for own in arc.foes:
            first = _first(own, fight)
            if first is None:
                continue
            lost = result == "reckoning"
            won = _fell(own, first) and (not lost or own.id is not None or own.creature is not None)
            if not (won or lost):
                continue
            after = sum(beat.id in state.beats for beat in arc.beats)
            sim.emit("story_fought", {"story": arc.id, "foe": own.ref, "won": won, "after": after})


def _first(own: StoryFoes, fight: Fight) -> Foe | None:
    """The strongest of these in a fight, or the lead foe himself: those with him don't stand for him."""
    if own.id is not None:
        return next((f for f in fight.foes if own.leads(f.name)), None)
    mine = [f for f in fight.foes if not f.extra and is_one(own, _comer(f))]
    return max(mine, key=lambda f: f.max_hp, default=None)


def _comer(foe: Foe) -> Comer:
    return Comer(foe.name, foe.creature or "", foe.tier, foe.threat, foe.kind is not None)


def _fell(own: StoryFoes, foe: Foe) -> bool:
    """A person brought down and spared is beaten; a creature has to be dead."""
    spared = foe.spared and own.creature is not None
    return foe.hp <= 0 and not (foe.settled or foe.swept or foe.extra or spared)


def lines(state: GameState, data: GameData, arc: Arc) -> list[str]:
    """Who fights in the story, and how strong they are for this character."""
    rows = [row for own in arc.foes if (row := _row(state, data, arc, own))]
    if not rows:
        return []
    return [
        "  Who fights here. When the player gives one of them cause, or simply dares or strikes them, they "
        "do fight: call start_fight, with no check before it. Each foe's name holds the words in front, and "
        "its tier and threat are these, never less; when fewer are there, the first of these is among them.",
        *rows,
    ]


def _row(state: GameState, data: GameData, arc: Arc, own: StoryFoes) -> str:
    sort = f"creature {own.creature}" if own.creature else "person: true"
    if own.id is None:
        strength = words_of(_group(state, data, arc, own), state.tier)
        return f"  - {own.called[0]}: {own.who}; {sort}; fights {own.fights}; {strength}"
    him, run = own.lead[0], _run(state, arc)
    rest = _group(state, data, arc, own, led=False)
    others = [c for c in own.called if c not in own.lead]
    alone = f"{others[0]} (a name of their own): {words_of(rest, state.tier)}" if rest and others else ""
    if run is not None and own.id in run.beaten:
        fallen = f"  - {him} has fallen and is out of the story for good."
        return f"{fallen} Those who were with them; {sort}; {alone}" if alone else fallen
    if state.story_apart is not None and run is state.story_apart:
        return f"  - Without {him}, who is away: {alone}; {sort}" if alone else ""
    strength = words_of(_group(state, data, arc, own), state.tier)
    return (
        f"  - {him}: {own.who}; {sort}; fights {own.fights}; {strength}, {him} the first of these. In "
        f"start_fight name them exactly {him}, and nobody else so."
        + (f" Met without {him}, {alone}." if alone else "")
    )


def turn_lines(state: GameState, arc: Arc, turn: int | None) -> list[str]:
    """What the lead foe does once he is down to half his HP, for the one scene after it (W15)."""
    lead, run = arc.lead_foe, state.story
    if lead is None or run is None or run.id != arc.id or not story_turns(state, turn):
        return []
    return [
        f"  This scene holds a moment of the story's own; show it, whatever the player's move does: "
        f"{lead.turn} It changes no number."
    ]


def story_turns(state: GameState, turn: int | None) -> bool:
    """Whether the scene of this turn holds that moment. If the fight is over by then, it is skipped."""
    run = state.story
    if turn is None or state.fight is None or run is None:
        return False
    return run.turned == turn - 1
