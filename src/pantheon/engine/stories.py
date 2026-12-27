"""How a written story starts, holds its place and ends (MF11.S2, D-236, `docs/specs/written-stories.md`).

A story is **near** when its start condition holds, and presses nobody. The narrator lets somebody bring it up
and calls `offer_story`; a card asks the player, and only their yes makes it **run**. One runs at a time, and
while it does not rest no other written thread opens (`GameState.story_holds`). Its steps open as their
conditions come to hold and close by `arcs.record`. When none is open it **ends**, with the first ending
whose condition holds, so no story can get stuck; the scene after that tells the end, and the pay and the
end card come with it (MF11.S5a). Left alone it asks whether to go on, and never ends behind
the player's back. The truths found on the way stand in the Journal (`find_truth`), and an ending pays once
and changes a place for good (MF11.S3). Numbers are in `world/data/stories.yaml`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from pantheon.engine import arcs, gear
from pantheon.engine.due import precondition_view
from pantheon.engine.loot import scaled_xp
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import START_SHRINE, GameState, StoryNear, StoryPast
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.turns_up import foes_in, from_level, words_of
from pantheon.world.arcs import MAX_WAIT
from pantheon.world.gates import evaluate, parse
from pantheon.world.names import foe_words
from pantheon.world.schemas import Arc, Beat, BeatWay, GameData, StoryEnding, StoryFoes

_RESTS = " (resting)"
_TRUTHS_A_TURN = 2  # R19.
_CHANGES_TOLD = 3  # R15: the newest a place is described with.


def _ready(state: GameState, arc: Arc, view: dict[str, Any]) -> list[Beat]:
    """The steps not closed that a yes would open: their condition holds, or an old save had them due."""
    return [
        b
        for b in arc.beats
        if b.id not in state.beats
        and (b.id in state.beats_due or not b.when or evaluate(parse(b.when), view))
    ]


def _since(state: GameState, turn: int) -> dict[str, Any]:
    """`since.<step>`: how many turns ago each step of the running story closed (MF11.S6)."""
    closed = state.story.closed if state.story is not None else {}
    return {"since": {beat: turn - was for beat, was in closed.items()}}


def to_come(state: GameState, data: GameData, turn: int) -> list[tuple[Beat, int]]:
    """The running story's steps that only wait for turns to pass, the soonest first, each with how many
    turns after this one it opens. While there is one, the story does not end."""
    arc = data.arc_of(state.story.id) if state.story is not None else None
    if arc is None or state.story is None:
        return []
    view, found, known = precondition_view(state, data), [], set(state.story.opened)
    for later in range(MAX_WAIT + 1):
        for beat in _ready(state, arc, {**view, **_since(state, turn + later)}):
            if beat.id not in known:
                known.add(beat.id)
                found.append((beat, later))
    return found


def _other_offer(state: GameState) -> bool:
    """Whether something else waits for the player's own answer."""
    people = state.companion_offer or state.beast_offer or state.housemate_offer
    waits = people or state.vow_offer or state.clash or state.offered_on
    return bool(waits) or not state.offer_resolved


def ending_of(data: GameData, story: str, ending: str) -> StoryEnding | None:
    arc = data.arc_of(story)
    return next((e for e in arc.endings if e.id == ending), None) if arc is not None else None


def in_its_place(state: GameState, data: GameData, arc: Arc) -> bool:
    """Whether the character is where the story plays: a place its endings change, or inside one. The town
    where it is asked for does not count, since a character is there for many other reasons (MF11.S5a)."""
    if not {e.place.id for e in arc.endings} & set(_here(state)):
        return False
    view, start = precondition_view(state, data), parse(arc.start.when)
    return not evaluate(start, view) or evaluate(start, {**view, "place": "", "town": None})


def _here(state: GameState) -> list[str]:
    """The place the character is in, then the one around it."""
    here = state.place or START_SHRINE
    around = next((loc.within for loc in state.locations if loc.id == here), None)
    return list(dict.fromkeys(p for p in (here, around) if p))


# The narrator's calls, and the player's answer.


def offer(sim: Simulation, story: str, leave: bool = False) -> dict[str, Any]:
    """`offer_story`: put the card to the player, for the near story or, with `leave`, the running one."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")
    if state.story_offer is not None or _other_offer(state):
        raise Rejected("another offer waits for the player's answer first")
    now = state.story if leave else state.story_near
    if now is None or now.id != story:
        kind = "running" if leave else "near"
        raise Rejected(f"{story} is not a story that is {kind}" + (f"; {now.id} is" if now else ""))
    if leave and not arcs.due_beats(state, data) and not to_come(state, data, sim.turn):
        raise Rejected(f"{story} has no open step, so it ends with this turn anyway")
    sim.count_call("offer_story", 1)
    sim.emit("story_offered", {"story": story, "leave": leave, "turn": sim.turn})
    return {"story": story, "note": "The game asks the player; never answer for them."}


def find_truth(sim: Simulation, truth: str, clue: int) -> dict[str, Any]:
    """`find_truth`: the character has seen or heard one of the running story's truths (R19). `clue` says
    which one showed it, 0 for another way; it is kept only so that a playtest can count."""
    run = sim.state.story
    arc = sim.rules.data.arc_of(run.id) if run is not None else None
    if run is None or arc is None:
        raise Rejected("no story is under way")
    known = [t.id for t in arc.truths]
    if truth not in known:
        raise Rejected(f"{arc.id} has no truth {truth}; it has: {', '.join(known) or 'none'}")
    if truth in run.truths:
        raise Rejected(f"{truth} is already found")
    sim.count_call("find_truth", _TRUTHS_A_TURN)
    sim.emit("truth_found", {"story": arc.id, "truth": truth, "way": clue, "turn": sim.turn})
    return {"truth": truth, "note": "It stands in the Journal now."}


def check_foes(state: GameState, data: GameData, foes: Sequence[tuple[str, str, int, str]]) -> None:
    """`start_fight`: a foe of the story's own has the strength its story gives it, so that it is a danger
    (MF11.S5d). Each foe is its name, what creature it is, its tier and its threat before any plan."""
    arc = data.arc_of(state.story.id if state.story is not None else state.story_closing or "")
    for own in arc.foes if arc is not None else ():
        come = Counter(
            (threat, tier)
            for name, creature, tier, threat in foes
            if any(set(words) <= set(foe_words(s)) for words in own.words for s in (name, creature))
        )
        if not come:
            continue
        group = foes_in(from_level(own.strength, max(state.steps, 1)), state.tier)
        strongest = (group[0][0], group[0][1])  # As the story writes them: one alone is no weakling either.
        if strongest not in come or come - Counter({(threat, tier): count for threat, tier, count in group}):
            raise Rejected(
                f"the story sets how strong its own foes are ({own.called[0]}): {_strength(state, own)}. "
                "When fewer come, the first of these is among them"
            )


def _strength(state: GameState, own: StoryFoes) -> str:
    return words_of(from_level(own.strength, max(state.steps, 1)), state.tier)


def _foe_lines(state: GameState, arc: Arc) -> list[str]:
    """Who fights in the story, and how strong they are for this character (MF11.S5d)."""
    if not arc.foes:
        return []
    return [
        "  Who fights here. When the player gives one of them cause, or simply dares or strikes them, they "
        "do fight: call start_fight, with no check before it. Each foe's name holds the words in front, and "
        "its tier and threat are these, never less; when fewer are there, the first of these is among them.",
        *(
            f"  - {own.called[0]}: {own.who}; "
            + (f"creature {own.creature}" if own.creature else "person: true")
            + f"; fights {own.fights}; {_strength(state, own)}"
            for own in arc.foes
        ),
    ]


def hold_end(sim: Simulation, moment: str) -> dict[str, Any]:
    """`hold_end`: the closing scene stops at a moment the player gave their word to be at, so that they play
    it themselves. The next scene tells the end and pays. Once a story (MF11.S5d)."""
    story = sim.story_told
    if story is None:
        raise Rejected("this scene tells no story's end")
    if sim.state.stories[story].held:
        raise Rejected("the end has waited once already; this scene tells it")
    if sim.state.fight is not None or sim.state.downed:
        raise Rejected("not in a fight or while the character is Downed")
    sim.emit("story_held", {"story": story, "moment": moment, "turn": sim.turn})
    sim.story_told = None  # Not told yet, so nothing is paid this turn.
    return {"story": story, "note": "The next scene plays that moment out and tells the end."}


def may_hold(state: GameState) -> bool:
    """Whether the scene of this turn tells an end that has not waited yet."""
    told = _to_tell(state)
    return told is not None and not state.stories[told].held


def answer(sim: Simulation, yes: bool) -> str:
    """The player's own yes or no. Returns the line the narrator is told, or nothing when no turn is due."""
    waiting = sim.state.story_offer
    arc = sim.rules.data.arc_of(waiting.id) if waiting is not None else None
    if waiting is None or arc is None:
        raise Rejected("no story is waiting for an answer")
    if waiting.leave:
        if yes:
            sim.emit("story_kept", {"story": arc.id, "turn": sim.turn, "reason": "chosen"})
            return ""
        _end(sim, arc, "", left=True)
        arcs.run_effects(sim, arc.left.effects, f"story:{arc.id}", arc.name, witnessed=False)
        return f"[I let {arc.name} go. Narrate the moment.]"
    if not yes:
        _refuse(sim, arc.id, "refused")
        return ""
    sim.emit("story_begun", {"story": arc.id, "name": arc.name, "adopted": False, "turn": sim.turn})
    return f"[I take up {arc.name}. Narrate the moment.]"


def offer_choices(state: GameState, data: GameData) -> list[tuple[str, str, str]]:
    """The card's rows: id, label and terms."""
    waiting = state.story_offer
    arc = data.arc_of(waiting.id) if waiting is not None else None
    if waiting is None or arc is None:
        return []
    if waiting.leave:
        return [
            ("story:yes", f"Go on with {arc.name}", "It waits for you, as long as you like."),
            (
                "story:no",
                f"Let {arc.name} go",
                "The story ends here without you. It pays nothing and does not come back.",
            ),
        ]
    return [
        (
            "story:yes",
            f"Take up {arc.name}",
            f"{arc.offer} It takes {arc.length}. You can let it go at any time.",
        ),
        ("story:no", "Not now", "Nothing changes. It may come up again much later."),
    ]


# The engine's side.


def _to_tell(state: GameState) -> str | None:
    """The ended story whose end the next scene tells: not in a fight or a Trial, nor while Downed."""
    if state.fight is not None or state.downed or state.in_trial or state.dead:
        return None
    return state.story_closing


def begin(sim: Simulation) -> None:
    """A turn begins: whether its brief asks the scene to tell how a story ended."""
    sim.story_told = _to_tell(sim.state)


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit. Between turns (`story` False) it only adopts an old save's story and opens steps, so
    an ending always comes with a scene."""
    state, data = sim.state, sim.rules.data
    if data.stories is None or not data.arcs or state.dead:
        return
    if story:
        _pay(sim)  # First: the scene has told the end, also when a fight broke out in it.
    if state.fight is not None or state.downed:
        return
    view = {**precondition_view(state, data), **_since(state, sim.turn)}
    _adopt(sim, view)
    if story:
        _lapse(sim)
    running = data.arc_of(state.story.id) if state.story is not None else None
    if running is not None:
        _open_steps(sim, running, view)
    if not story:
        return
    if running is not None and not arcs.due_beats(state, data) and not to_come(state, data, sim.turn):
        ending = next(e for e in running.endings if not e.when or evaluate(parse(e.when), view))
        _end(sim, running, ending.id, left=False)
        arcs.run_effects(sim, ending.effects, f"story:{running.id}", running.name, witnessed=True)
    _look_near(sim, view)
    _ask_quiet(sim)


def _adopt(sim: Simulation, view: dict[str, Any]) -> None:
    """A story an older save was in the middle of: it goes on, or is over when no step could open."""
    state = sim.state
    for arc in sim.rules.data.arcs:
        steps = {b.id for b in arc.beats}
        if state.story is not None or arc.id in state.stories:
            continue
        if not steps & {*state.beats, *state.beats_due}:
            continue
        if not _ready(state, arc, view):
            _end(sim, arc, "", left=False)
        elif any(state.beats.get(b) in ("done", "failed") for b in steps):
            sim.emit("story_begun", {"story": arc.id, "name": arc.name, "adopted": True, "turn": sim.turn})


def _end(sim: Simulation, arc: Arc, ending: str, *, left: bool) -> None:
    sim.emit(
        "story_ended",
        {"story": arc.id, "name": arc.name, "ending": ending, "left": left, "turn": sim.turn},
    )


def _pay(sim: Simulation) -> None:
    """An ending pays once and changes its place (R14, R15), with the scene that told it: never in the turn
    the last step closed. The turn that ends a Trial has a card of its own, so the pay waits."""
    state, data = sim.state, sim.rules.data
    if any(type_ == "trial_resolved" for type_, _ in sim.events):
        return
    story = sim.story_told
    ending = ending_of(data, story, state.stories[story].ending) if story is not None else None
    if story is None:
        return
    if ending is None:  # The story's file no longer has it: nothing to tell or pay, and nothing waits for it.
        gone = {"story": story, "name": "", "ending": "", "left": False, "turn": sim.turn}
        sim.emit("story_ended", gone)
        return
    pays, arc = ending.pays, data.arc_of(story)
    assert arc is not None
    xp = scaled_xp(data.rewards.xp[pays.xp], state, data)
    held = {*state.titles, *sim.deeds.waiting, *sim.claims}
    title = pays.title if pays.title not in held else None
    paid = {"story": story, "ending": ending.id, "place": ending.place.id, "xp": xp}
    sim.emit("story_paid", {**paid, "item": pays.item, "title": title, "turn": sim.turn})
    gain_xp(sim, xp, "story", f"story over: {arc.name}")
    if item := data.item_of(pays.item or ""):
        told = {"item": item.id, "quantity": 1, "reason": arc.name}
        sim.emit("item_changed", {**told, **gear.counted(state, data, item)})
    if title is not None:
        sim.claims[title] = None  # `titles.settle` awards it, in its turn.


def _refuse(sim: Simulation, story: str, reason: str, asked: bool = False) -> None:
    """`asked`: its card was open and the player played on past it, so the Ledger says so (D-242)."""
    told = {"asked": True} if asked else {}
    sim.emit("story_refused", {"story": story, "reason": reason, "turn": sim.turn, **told})


def _lapse(sim: Simulation) -> None:
    """A card the player played on past: the first question means not now, the later one go on."""
    waiting = sim.state.story_offer
    if waiting is None or waiting.turn >= sim.turn:
        return
    if waiting.leave:
        sim.emit("story_kept", {"story": waiting.id, "turn": sim.turn, "reason": "lapsed"})
    else:
        _refuse(sim, waiting.id, "lapsed", asked=True)


def _open_steps(sim: Simulation, arc: Arc, view: dict[str, Any]) -> None:
    state = sim.state
    assert state.story is not None
    for beat in _ready(state, arc, view):
        if beat.id not in state.story.opened:
            sim.emit("beat_due", {"beat": beat.id, "arc": arc.id, "day": state.day, "turn": sim.turn})


def _fits(state: GameState, arc: Arc, view: dict[str, Any]) -> bool:
    return evaluate(parse(arc.start.when), view) and bool(_ready(state, arc, view))


def _look_near(sim: Simulation, view: dict[str, Any]) -> None:
    """One story at most is near: it stays while the character does, and comes up again another time."""
    state, data, rules = sim.state, sim.rules.data, sim.rules.data.stories
    assert rules is not None
    if state.story is not None or state.story_closing is not None:
        return
    near = state.story_near
    if near is not None:
        arc = data.arc_of(near.id)
        if state.story_offer is not None:
            return  # An open card stays answerable, wherever the character went.
        if f"story:{near.id}" in state.way_rests:  # Passed over on three menus (D-225).
            _refuse(sim, near.id, "lapsed")
        elif arc is None or not _fits(state, arc, view):
            waited = near.waited + sim.turn - near.turn  # It goes on when the character comes back.
            sim.emit("story_passed", {"story": near.id, "waited": waited})
        else:
            _press(sim, near)
            return
    if sim.turn < rules.first_turn or state.rift is not None or state.in_trial or _other_offer(state):
        return
    ended = [p.turn for p in state.stories.values() if p.result != "refused"]
    if ended and sim.turn - max(ended) < rules.gap_turns:
        return
    fitting = [a for a in data.arcs if _may_come(state.stories.get(a.id), sim.turn, rules.again_turns)]
    fitting = [a for a in fitting if _fits(state, a, view)]
    if fitting:
        first = min(fitting, key=lambda a: state.stories[a.id].turn if a.id in state.stories else -1)
        sim.emit("story_near", {"story": first.id, "turn": sim.turn})
        assert state.story_near is not None
        _press(sim, state.story_near)


def _press(sim: Simulation, near: StoryNear) -> None:
    """Near for long enough with no card opened, the turns before the character left counted too (R3)."""
    rules = sim.rules.data.stories
    assert rules is not None
    if not near.waits and near.waited + sim.turn + 1 - near.turn >= rules.unasked_turns:
        sim.emit("story_waits", {"story": near.id})


def _may_come(past: StoryPast | None, turn: int, again: int) -> bool:
    return past is None or (past.result == "refused" and turn - past.turn >= again)


def _ask_quiet(sim: Simulation) -> None:
    """A running story that did not move for a long while asks whether the player still wants it."""
    state, rules = sim.state, sim.rules.data.stories
    assert rules is not None
    if state.story is None or state.story_offer is not None or _other_offer(state) or state.in_trial:
        return
    if sim.turn - state.story.moved >= rules.quiet_turns:
        sim.emit("story_offered", {"story": state.story.id, "leave": True, "turn": sim.turn})


# The narrator's side.


def lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """What the narrator is told of the near or the running story, and of one that has just ended."""
    told = _ended_lines(state, data, turn) + _place_lines(state, data)
    arc = data.arc_of(state.story.id) if state.story is not None else None
    if arc is not None:
        return told + _running_lines(state, data, arc, turn)
    arc = data.arc_of(state.story_near.id) if state.story_near is not None else None
    if arc is None or state.dead:
        return told
    asked = state.story_offer is not None
    return [
        *told,
        f"A story may start here: {arc.name} ({arc.id}). {arc.start.asks} "
        + (
            "The card is open: the game asks the player, so never answer for them or press them."
            if asked
            else "Let somebody bring it up once, when the scene has room, and tell the player what is asked "
            f"and no more; then call offer_story with story {arc.id}. Never answer for the player, and "
            "don't bring it up in a fight."
        ),
        *sheet_lines(arc),
    ]


def sheet_lines(arc: Arc) -> list[str]:
    """What is true behind a story, and its people: the same for as long as it lasts."""
    lines = [
        "  What is true behind it, for you alone. The player learns it only from what the character sees, "
        "hears or works out: never put it in prose before that, nor in a summary, a hook or a person's role. "
        "What play has already told wins: bend this to fit it, never the past.",
        f"  {arc.sheet.strip()}",
    ]
    return lines + [
        f"  - {p.name}, {p.role}; knows {p.knows}; wants {p.wants}; talks {p.voice}" for p in arc.people
    ]


_PROOF = {
    "choice": "done once the player has chosen: after a check that paid off or a won fight this turn, or "
    "with chosen, their own words that settled it",
    "roll": "done only after a check that paid off or a won fight this turn",
    "happens": "done once the scene took place; it cannot fail",
}


def _running_lines(state: GameState, data: GameData, arc: Arc, turn: int | None) -> list[str]:
    assert state.story is not None
    rests = _RESTS if f"story:{arc.id}" in state.way_rests else ""
    lines = [
        f"The story under way: {arc.name} ({arc.id}){rests}.",
        *sheet_lines(arc),
        *_foe_lines(state, arc),
    ]
    closed = [b for b in arc.beats if b.id in state.beats]
    if closed:
        lines.append("  So far: " + "; ".join(f"{b.id} {_how(state, b)}" for b in closed) + ".")
    found = arcs.due_beats(state, data)
    coming = to_come(state, data, turn) if turn is not None else []
    if not found and not coming:
        note = "  No step is open any more. The scene after this one tells how it ends, so don't tell it yet."
        return [*lines, note]
    lines += _truth_lines(arc, state.story.truths)
    lines += _coming_lines(coming)
    if not found:
        note = "  No step is open right now, and the story is not over: let the player do as they like in it."
        return [*lines, note]
    lines.append(
        "  Open steps, most urgent first. Offer them, never force one. Close one with record_beat when the "
        "player has chosen, not when the scene leans that way: one a turn, with the way they took when it "
        "lists ways, or failed when it went wrong for good. If the player says they are done with the whole "
        f"story, call offer_story with story {arc.id} and leave true. Once the last step closes, the scene "
        "after it tells how the story ends."
    )
    under_way = bool(state.story.truths) or in_its_place(state, data, arc)
    for _, beat in found:
        left = arcs.days_left(state, beat)
        when = "" if left is None else {0: ", last day", 1: ", 1 day left"}.get(left, f", {left} days left")
        new = turn is not None and state.story.opened[beat.id] >= turn
        opens = ", opens this turn: it closes on a later one" if new else ""
        lines.append(f"- Step {beat.id} ({_PROOF[beat.proof]}{when}{opens}): {beat.brief.strip()}")
        if beat.proof == "happens" and under_way and not new:
            lines.append(
                "  The character is already in the middle of this story, so this scene has most likely been "
                "played. If it has, record this step done this turn: the next one opens only then."
            )
        if beat.ways:
            lines.append("  Ways through: " + "; ".join(_way(w, state.story.truths) for w in beat.ways))
    return lines


def _coming_lines(coming: list[tuple[Beat, int]]) -> list[str]:
    """The steps that come by themselves, by id: what they hold is told once they open (MF11.S6)."""
    if not coming:
        return []
    when = {0: "after this scene", 1: "after the next scene"}
    steps = "; ".join(f"{b.id} {when.get(n, f'in {n + 1} scenes')}" for b, n in coming)
    return [f"  Comes by itself later: {steps}. Don't play it or hint at it before it opens."]


def _way(way: BeatWay, found: list[str]) -> str:
    missing = ", ".join(t for t in way.needs if t not in found)
    return f"{way.id} ({way.text}" + (f"; only once {missing} is found)" if missing else ")")


def _truth_lines(arc: Arc, found: list[str]) -> list[str]:
    """The truths with their clues, and which the character has found (R19)."""
    if not arc.truths:
        return []
    lines = [
        "  What the character can find out. Call find_truth in the turn a scene shows it to them, by one of "
        "its clues or in another way; what earlier play already showed counts too. Never ask a roll for it, "
        "and give a clue to a player who looks or asks. The Journal then shows the player its line."
    ]
    for truth in arc.truths:
        if truth.id in found:
            lines.append(f"  - {truth.id}, found: {truth.shown}")
        else:
            clues = "; ".join(f"{n} {clue}" for n, clue in enumerate(truth.clues, 1))
            lines.append(f"  - {truth.id}, not found: {truth.shown} Clues: {clues}")
    return lines


def _how(state: GameState, beat: Beat) -> str:
    way = next((w for w in beat.ways if w.id == state.beat_ways.get(beat.id)), None)
    return state.beats[beat.id] + (f", {way.id} ({way.text})" if way is not None else "")


def _ended_lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """What came of a story: the scene after its last step tells the end, and only then does it pay."""
    lines = []
    for story, past in state.stories.items():
        arc = data.arc_of(story)
        if arc is None or turn is None:
            continue
        if past.result == "left" and past.turn == turn:
            lines.append(f"The player let {arc.name} go. It goes on without them; don't bring it up again.")
    told = _to_tell(state)
    ending = ending_of(data, told, state.stories[told].ending) if told is not None else None
    if told is None or ending is None:
        return lines
    arc = data.arc_of(told)
    assert arc is not None
    got = _things(state, data, ending)
    given = f" Let the character get {got} in it; the game adds it by itself, so call no tool." if got else ""
    held = state.stories[told].held
    waits = (
        f" The last scene stopped at a moment of the character's own: {held}. The player's move is what they "
        "do there, so play that first."
        if held
        else " If the character gave their word to be somewhere, or to do something, at a moment that this "
        "end passes through, and it was not played yet, never play it for them: bring the scene up to that "
        "moment, stop there, tell nothing of what comes after, leave the end untold, and call hold_end. The "
        "end waits like that once."
    )
    return [
        *lines,
        f"{arc.name} is over ({ending.id}), and this scene tells its end: {ending.shown}{waits} Take up the "
        "player's move, then show how it came to this; if that takes some days, let them pass. Nobody has "
        f"told the player yet.{given} Name no XP, and open nothing new in that story: the game's own card "
        "stands below this scene.",
        *sheet_lines(arc),
        *_foe_lines(state, arc),
    ]


def _things(state: GameState, data: GameData, ending: StoryEnding) -> str:
    """What an ending gives besides XP, for the scene that tells it."""
    item = data.item_of(ending.pays.item or "")
    title = next((t for t in data.titles if t.id == ending.pays.title and t.id not in state.titles), None)
    got = [f"{item.name} (the item)"] if item is not None else []
    return " and ".join(got + ([f"the title {title.name}"] if title is not None else []))


def _place_lines(state: GameState, data: GameData) -> list[str]:
    """What ended stories changed for good where the character is, or in the town around it (R15)."""
    lines = []
    for place in _here(state):
        for key in state.place_changes.get(place, [])[-_CHANGES_TOLD:]:
            ending = ending_of(data, *key.split(".", 1))
            if ending is not None:
                lines.append(f"Changed here for good, by a story that ended: {ending.place.text}")
    return lines
