"""The story a companion carries (MF.S6b, D-170): one step open at a time, each closed by `resolve_hook`.

It is dealt from `world/companions/`, or comes with a person written in advance (MF.S6d, D-184), whose story
has five steps, a turning and an ending. The narrator alone reads its words: the page, the Ledger and the save
never hold them.
"""

from __future__ import annotations

from typing import NamedTuple

from pantheon.engine import trust
from pantheon.engine.hooks import add_engine_hook, told_today
from pantheon.engine.state import Companion, GameState, Hook, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import CompanionStory, GameData, LastStep, StoryStep, TurningStep


def open_step(state: GameState, person: Npc) -> Hook | None:
    """The step of their story that waits on the character now."""
    return next(
        (h for h in state.hooks if h.companion_step and not h.resolved and h.who == person.name), None
    )


class Tale(NamedTuple):
    """The steps of a story known so far, and how many it has: a written one shows its last two only once the
    turning has gone one way."""

    steps: tuple[StoryStep, ...]
    length: int


def tale_of(data: GameData, person: Npc) -> Tale | None:
    """The story they carry; None before one is dealt, or if canon no longer holds it."""
    if person.story is None:
        return None
    if person.written:
        card = next((p for p in data.written_people if p.id == person.written), None)
        if card is None:
            return None
        after = {"a": card.after.a, "b": card.after.b}.get(person.story.branch, ())
        return Tale((*card.steps, *after), len(card.steps) + len(card.after.a))
    dealt = next((s for s in data.companion_stories if s.id == person.story.id), None)
    return Tale(dealt.steps, len(dealt.steps)) if dealt is not None else None


def _deal(sim: Simulation, person: Npc, style: str) -> CompanionStory | None:
    """A story nobody in this run was dealt: one that fits how they fight and most of what they value."""
    dealt = {n.story.id for n in sim.state.npcs if n.story is not None}
    rules = sim.rules.data.companions
    pair = rules.pairs.get(style) if rules is not None else None
    fits = pair.stories_as if pair is not None else style
    free = [s for s in sim.rules.data.companion_stories if s.id not in dealt and fits in s.styles]
    if not free:
        return None

    def fit(story: CompanionStory) -> int:
        return (person.cares in story.values) + (person.cannot_stand in story.values)

    best = [s for s in free if fit(s) == max(map(fit, free))]
    return best[sim.rng.roll("companion", len(best)) - 1]


def go_on(sim: Simulation, person: Npc, held: Companion) -> None:
    """After some turns together their story is dealt; each step then waits its turns, the last for trust."""
    state, rules = sim.state, sim.rules.data.companions
    if state.fight is not None or state.downed or not person.cares:
        return
    if state.story_holds:  # A written story goes first (D-236).
        return
    assert rules is not None and held.since_turn is not None  # `companion.settle` set the clock.
    if sim.turn - held.since_turn < rules.story_after_turns:
        return
    if person.story is None:
        dealt = _deal(sim, person, held.style)
        if dealt is None:
            return
        sim.emit("companion_story_dealt", {"npc": person.id, "name": person.name, "story": dealt.id})
    story, tale = person.story, tale_of(sim.rules.data, person)
    if story is None or tale is None or open_step(state, person) is not None:
        return
    step = len(story.ended) + 1
    if step > tale.length or (step == tale.length and person.disposition != "trusted"):
        return
    if story.closed_turn is not None and sim.turn - story.closed_turn < rules.step_gap_turns:
        return
    begin_step(sim, person, tale, step)


_PARTS = ("first", "second", "third", "fourth")


def _final(tale: Tale, step: int) -> bool:
    """Whether this step can take them away for good."""
    last = tale.steps[step - 1] if step == tale.length else None
    return isinstance(last, LastStep) and not {"goes", "dies"}.isdisjoint((last.kept, last.failed))


def begin_step(sim: Simulation, person: Npc, tale: Tale, step: int) -> None:
    """Open a step. These are words the player may read: the step's own stay in `lines`."""
    part = "last" if step == tale.length else _PARTS[step - 1]
    told = f"{person.name} has something of their own to settle, the {part} part of it"
    wants = "Has something of their own on their mind."
    if _final(tale, step):
        told += f". What happens next may be final: {person.name} could be gone for good"
        wants = "Has something of their own to settle, and it may be final."
    add_engine_hook(
        sim,
        told_today(sim, told),
        "when a scene has room for it",
        "",
        who=person.name,
        wants=wants,
        day=sim.state.day,
        companion_step=step,
    )


def check_step(sim: Simulation, hook: Hook, kept: bool | None, branch: str | None) -> None:
    """Refuse to close a step of a companion's story before anything is recorded."""
    held, person = sim.state.companion, trust.known(sim.state, hook.who)
    if kept is None:
        raise Rejected(f"hook {hook.id} is {hook.who}'s own story; say with kept whether it ended well")
    if held is not None and held.npc == person.id and held.search_until is not None:
        raise Rejected(f"{hook.who} has been left behind; their story waits until they are found")
    if sim.state.fight is not None:
        raise Rejected(f"{hook.who}'s story does not end in the middle of a fight")
    turning = isinstance(_step(sim.rules.data, person, hook.companion_step), TurningStep)
    if turning and branch is None:
        raise Rejected(f"hook {hook.id} turns on a choice; say with branch, a or b, which way it went")
    if branch is not None and not turning:
        raise Rejected(f"hook {hook.id} has no branch; leave it out")


def _step(data: GameData, person: Npc, step: int | None) -> StoryStep | None:
    tale = tale_of(data, person)
    return tale.steps[step - 1] if tale is not None and step and step <= len(tale.steps) else None


def close_step(sim: Simulation, hook: Hook, kept: bool, branch: str | None) -> None:
    """Count a step the story settled; `count_ends` counts what its end does to their trust."""
    person = trust.known(sim.state, hook.who)
    step = _step(sim.rules.data, person, hook.companion_step)
    ending = (step.kept if kept else step.failed) if isinstance(step, LastStep) else None
    sim.emit(
        "companion_step_closed",
        {
            "npc": person.id,
            "name": person.name,
            "step": hook.companion_step or 1,
            "kept": kept,
            "day": sim.state.day,
            "turn": sim.turn,
            **({"written": True} if person.written else {}),
            **({"branch": branch} if branch else {}),
            **({"ending": ending} if ending else {}),
        },
    )


_LET_DOWN = (
    "You let {name} down the first time their own trouble came up.",
    "You let {name} down halfway through a trouble of their own.",
    "You let {name} down at the end, when it mattered most to them.",
)
_LET_DOWN_WRITTEN = (
    _LET_DOWN[0],
    "You let {name} down when their own trouble came back.",
    "You let {name} down when they had to choose.",
    "You let {name} down with the end in sight.",
    _LET_DOWN[2],
)
_STOOD_BY = (
    "You stood by {name} the first time their own trouble came up.",
    "You stood by {name} when their own trouble came back.",
    "You stood by {name} when they had to choose.",
    "You stood by {name} with the end in sight.",
    "You stood by {name} at the end, when it mattered most to them.",
)


def count_ends(sim: Simulation) -> None:
    """A step that ended badly this turn is a slight, and a written person's that ended well a help beyond the
    day's one warming, unless the turn holds a deed of theirs of the same kind already. Read at the commit, so
    the narrator's own deed may come before or after the step's end."""
    for type_, payload in list(sim.events):
        kept = payload.get("kept")
        if type_ != "companion_step_closed" or (kept and not payload.get("written")):
            continue
        person = next(n for n in sim.state.npcs if n.id == payload["npc"])
        if person.away:  # Their story took them: nothing more is remembered.
            continue
        if any(
            t == "deed_remembered" and p["id"] == person.id and (p["size"] > 0) is kept for t, p in sim.events
        ):
            continue
        place = payload["step"] - 1
        if kept:
            trust.remember(sim, person, "help", _STOOD_BY[place].format(name=person.name), beyond_day=True)
        else:
            told = _LET_DOWN_WRITTEN if payload.get("written") else _LET_DOWN
            trust.remember(sim, person, "slight", told[place].format(name=person.name))


def unfinished(state: GameState, hook: Hook) -> bool:
    """A step of a story that closed only because they parted: nothing was settled."""
    person = trust.find(state, hook.who) if hook.companion_step else None
    if person is None or person.story is None or not hook.companion_step:
        return False
    return hook.companion_step > len(person.story.ended)


_ENDS = {
    "stays": "they stay with the character",
    "goes": "they go their own way for good, alive, and never travel with the character again",
    "dies": "it costs them their life",
}


def lines(state: GameState, data: GameData, person: Npc) -> list[str]:
    """The open step, for the narrator alone."""
    waiting, tale = open_step(state, person), tale_of(data, person)
    if waiting is None or tale is None or person.story is None:
        return []
    step = _step(data, person, waiting.companion_step)
    if step is None:
        return []

    def words(text: str) -> str:
        return text if person.written else text.format(name=person.name)

    before = "".join(
        f" Before this ({'ended well' if well else 'ended badly'}): {words(past.hook)}"
        + (f" The choice: {past.branches[person.story.branch]}" if isinstance(past, TurningStep) else "")  # type: ignore[index]
        for past, well in zip(tale.steps, person.story.ended, strict=False)
    )
    also = ""
    if isinstance(step, TurningStep):
        ways = "; ".join(f"{name} if {text}" for name, text in step.branches.items())
        also = f" It turns on what the character chooses, so resolve_hook takes branch as well: {ways}."
    if isinstance(step, LastStep):
        also = f" If it ends well, {_ENDS[step.kept]}; if not, {_ENDS[step.failed]}."
        if _final(tale, tale.length):
            also += (
                " The game has told the player this may be final: let the scene show that too, before the "
                "choice that settles it."
            )
    return [
        f"{person.name}'s own story, step {waiting.companion_step} of {tale.length}, hook {waiting.id}. "
        "Bring it into play when a scene has room, bending small details to who they are; the player sees "
        f"only what the prose shows. {words(step.hook)} It ends well if: {words(step.way)} "
        f"Never tell the player that. Once the character's choices have settled it, "
        f"resolve_hook with kept.{also}" + before
    ]
