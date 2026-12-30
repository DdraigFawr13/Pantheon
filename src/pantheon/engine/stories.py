"""How a written story starts, holds its place and ends (MF11.S2, D-236, `docs/specs/written-stories.md`).

A story is **near** when its start condition holds, and presses nobody. The narrator lets somebody bring it up
and calls `offer_story`; a card asks the player, and only their yes makes it **run**. One runs at a time, and
while it does not rest no other written thread opens (`GameState.story_holds`). Its steps open as their
conditions come to hold and close by `arcs.record`. When none is open it **ends**, with the first ending
whose condition holds, so no story can get stuck; the scene after that tells the end, and the pay and the
end card come with it (MF11.S5a). Left alone it asks whether to go on, and never ends behind
the player's back. The truths found on the way stand in the Journal (`find_truth`), and an ending pays once
and changes a place for good (MF11.S3). Numbers are in `world/data/stories.yaml`.

A **woven** story has several meetings (MF11.S8, D-263, `docs/specs/woven-stories.md`). After one it steps
aside (`GameState.story_apart`): under way, but holding nothing back, so other stories may run. It comes back
by itself after some turns, where its next meeting plays. Who fights in a story is in `engine/story_foes.py`,
its lead foe in `engine/lead_foe.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import arcs, gear, story_foes, story_loop, story_where
from pantheon.engine.due import own_paths, precondition_view
from pantheon.engine.loot import scaled_xp
from pantheon.engine.progression import gain_xp
from pantheon.engine.state import START_SHRINE, GameState, Npc, StoryNear, StoryPast, StoryRun
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.arcs import MAX_WAIT
from pantheon.world.gates import evaluate, parse
from pantheon.world.names import name_words
from pantheon.world.schemas import Arc, Beat, BeatWay, GameData, StoryEnding, Truth

_RESTS = " (resting)"
_TRUTHS_A_TURN = 2  # R19.
_NIGHTS = ("rest", "day", "days")
_SCENE_TURNS = 3  # After so many turns the scene in which a meeting ended is over, whatever happened.
_CHANGES_TOLD = 3  # R15: the newest a place is described with.


def _ready(state: GameState, arc: Arc, view: dict[str, Any]) -> list[Beat]:
    """The steps not closed that a yes would open: their condition holds, or an old save had them due. Of a
    woven story none from a later meeting; one that an earlier meeting never opened may open yet (D-263)."""
    run = state.story_run(arc.id)
    if run is not None and run.loop is not None and run.loop.shut:  # Its last hours went by (D-264).
        return []
    now = run.meeting if run is not None else 1
    return [
        b
        for b in arc.beats
        if b.id not in state.beats
        and b.meeting <= now
        and (b.id in state.beats_due or not b.when or evaluate(parse(b.when), view))
    ]


def _since(run: StoryRun | None, turn: int) -> dict[str, Any]:
    """`since.<step>`: how many turns ago each step of this story closed (MF11.S6)."""
    closed = run.closed if run is not None else {}
    return {"since": {beat: turn - was for beat, was in closed.items()}}


def _view(sim: Simulation, run: StoryRun | None) -> dict[str, Any]:
    """What this story's conditions read now."""
    view = precondition_view(sim.state, sim.rules.data)
    return {**view, **(own_paths(run) if run is not None else {}), **_since(run, sim.turn)}


def to_come(state: GameState, data: GameData, turn: int) -> list[tuple[Beat, int]]:
    """The running story's steps that only wait for turns to pass, the soonest first, each with how many
    turns after this one it opens. While there is one, the story does not end."""
    arc = data.arc_of(state.story.id) if state.story is not None else None
    if arc is None or state.story is None:
        return []
    view, found, known = precondition_view(state, data), [], set(state.story.opened)
    for later in range(MAX_WAIT + 1):
        for beat in _ready(state, arc, {**view, **_since(state.story, turn + later)}):
            if beat.id not in known:
                known.add(beat.id)
                found.append((beat, later))
    return found


def _night_block(state: GameState, data: GameData, turn: int) -> tuple[Beat, int | None] | None:
    """A beat already awaiting narration (None) or due after a delay. Safe to preview."""
    arc = data.arc_of(state.story.id) if state.story is not None else None
    if arc is None or not arc.one_evening or state.downed or not in_its_place(state, data, arc):
        return None  # On the way there, or gone from it, the character sleeps as they like.
    opened = [b for _, b in arcs.due_beats(state, data) if b.proof == "happens"]
    if opened:
        return opened[0], None
    coming = to_come(state, data, turn)
    return coming[0] if coming else None


def night_warning(state: GameState, data: GameData, turn: int) -> str:
    """Public Table text. Never name a pending beat or advance the story."""
    if state.fight or state.rift or not _night_block(state, data, turn):
        return ""
    return "Going to bed here will bring on the next scene this evening. You won't get a full rest yet."


def before_the_night(sim: Simulation) -> str:
    """Why the character can't sleep or let days go by yet, or "" (MF11.S13). In a story of one evening, what
    comes by itself comes before that: the next step comes on at once, and one that only has to happen is
    played first. So sleep waits a scene for each, and never for a choice."""
    state, data = sim.state, sim.rules.data
    block = _night_block(state, data, sim.turn)
    if block is None:
        return ""
    beat, wait = block
    if wait is None:
        return (
            f"the evening isn't over: {beat.id} comes before the character can sleep. If this scene has "
            "played it, record it done first and call this again. If not, no time has passed: the next scene "
            "keeps them up or wakes them for it, the same evening"
        )
    if wait:
        assert state.story is not None
        sim.emit("story_hurried", {"story": state.story.id, "turns": wait})
    return (
        f"the evening isn't over, so no time has passed: {beat.id} comes with the next scene, which keeps "
        "the character up or wakes them for it, the same evening"
    )


def _says(role: str) -> set[str]:
    """The words of a role that say what somebody is."""
    return {w for w in name_words(role) if len(w) > 3 and w not in ("from", "with", "that", "their", "whose")}


def of_a_story(state: GameState, data: GameData, name: str, known: Npc) -> bool:
    """Whether this is a person of a story under way, by their whole name, and `known` somebody else with the
    same first name: met before the story came near, for another reason (MF11.S13)."""
    words = name_words(name)
    if len(words) < 2 or name_words(known.name) == words:
        return False
    for run in (state.story, state.story_apart, state.story_near):
        arc = data.arc_of(run.id) if run is not None else None
        person = next((p for p in arc.people if name_words(p.name) == words), None) if arc else None
        if run is None or person is None:
            continue
        first = state.story_first.get(run.id, run.turn)  # A save from before this has no first turn.
        return known.turn < first and not _says(known.role) & _says(person.role)
    return False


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
    """`offer_story`: put the card to the player, for the near story or, with `leave`, the running one or one
    that is between two meetings. A player who is done with a story is heard at any time: while the card can't
    open yet, their word is kept, and `settle` opens it (MF11.S12)."""
    state = sim.state
    if not leave:
        _may_ask(state)
    may = [state.story, state.story_apart] if leave else [state.story_near]
    known = [held.id for held in may if held is not None]
    if story not in known:
        kind = "running" if leave else "near"
        raise Rejected(
            f"{story} is not a story that is {kind}" + (f"; {' and '.join(known)} is" if known else "")
        )
    running = state.story is not None and state.story.id == story
    if leave and running and _is_over(sim):
        raise Rejected(f"{story} has no open step, so it ends with this turn anyway")
    if leave and state.story_offer is not None and state.story_offer.id == story:
        raise Rejected("its card is open already and waits for the player's answer")
    if leave and state.story_quit == story:
        raise Rejected("the game has heard it already, and asks the player as soon as it can")
    sim.count_call("offer_story", 1)
    if leave and _must_wait(state):
        sim.emit("story_quit", {"story": story, "fight": state.fight is not None, "turn": sim.turn})
        return {"story": story, "note": "Heard. The game asks the player as soon as it can; go on as it is."}
    sim.emit("story_offered", {"story": story, "leave": leave, "turn": sim.turn})
    return {"story": story, "note": "The game asks the player; never answer for them."}


def _may_ask(state: GameState) -> None:
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")
    if state.story_offer is not None or _other_offer(state):
        raise Rejected("another offer waits for the player's answer first")


def _must_wait(state: GameState) -> bool:
    """Whether the card that lets a story go can't open now."""
    busy = state.fight is not None or state.downed or state.in_trial
    return busy or state.story_offer is not None or _other_offer(state)


def _is_over(sim: Simulation) -> bool:
    """Whether the running story has nothing left to open, so that it ends with this turn (R12)."""
    state, data = sim.state, sim.rules.data
    waits = arcs.due_beats(state, data) or to_come(state, data, sim.turn)
    return not waits and not story_loop.goes_on(state)


def find_truth(sim: Simulation, truth: str, clue: int) -> dict[str, Any]:
    """`find_truth`: the character has seen or heard one of the truths of the story under way (R19), or of
    one between two meetings (D-263). `clue` says which one showed it, 0 for another way; it is kept only so
    that a playtest can count."""
    runs = [r for r in (sim.state.story, sim.state.story_apart) if r is not None]
    held = [(r, arc) for r in runs if (arc := sim.rules.data.arc_of(r.id)) is not None]
    if not held:
        raise Rejected("no story is under way")
    found = next(((r, arc) for r, arc in held if truth in {t.id for t in arc.truths}), None)
    if found is None:
        has = [f"{arc.id} has no truth {truth}; it has: {_ids(arc.truths)}" for _, arc in held]
        raise Rejected("; ".join(has))
    run, arc = found
    if truth in run.truths:
        raise Rejected(f"{truth} is already found")
    sim.count_call("find_truth", _TRUTHS_A_TURN)
    sim.emit("truth_found", {"story": arc.id, "truth": truth, "way": clue, "turn": sim.turn})
    story_loop.truth_found(sim, arc, truth)
    return {"truth": truth, "note": "It stands in the Journal now."}


def _ids(truths: tuple[Truth, ...]) -> str:
    return ", ".join(t.id for t in truths) or "none"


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
        if _stands(sim.state):
            _close(sim, arc, _view(sim, sim.state.story))
        else:
            _end(sim, arc, "", left=True)
            arcs.run_effects(sim, arc.left.effects, f"story:{arc.id}", arc.name, witnessed=False)
            story_loop.settle_guests(sim, arc, arc.left)
            story_loop.come_out(sim)
        return f"[I let {arc.name} go. Narrate the moment.]"
    if not yes:
        _refuse(sim, arc.id, "refused")
        return ""
    begun = {"story": arc.id, "name": arc.name, "adopted": False, "turn": sim.turn}
    sim.emit("story_begun", {**begun, **story_loop.begun(arc)})
    return f"[I take up {arc.name}. Narrate the moment.]"


def _stands(state: GameState) -> bool:
    """Whether the player has already done what a loop story asks: letting it go then ends it as it stands
    (D-264)."""
    return state.story is not None and state.story.loop is not None and state.story.loop.done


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
                "The story ends here, as things stand now."
                if _stands(state) and state.story is not None and state.story.id == arc.id
                else "The story ends here without you. It pays nothing and does not come back.",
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
        if story:
            _turn(sim)
        return
    story_loop.come_out(sim)
    if story:
        story_loop.settle(sim)
    view = _view(sim, state.story)
    _adopt(sim, view)
    if story:
        _lapse(sim)
    running = data.arc_of(state.story.id) if state.story is not None else None
    if running is not None:
        _drop_steps(sim, running, view)
        _open_steps(sim, running, view)
    if not story:
        return
    if running is not None and _is_over(sim):
        assert state.story is not None
        if state.story.meeting < running.last_meeting and not state.story.beaten:
            ahead = {"meeting": state.story.meeting + 1, "turn": sim.turn}
            sim.emit("story_parted", {"story": running.id, "name": running.name, **ahead, "quiet": True})
        else:
            _close(sim, running, view)
    _ask_heard(sim)
    _set_aside(sim)
    _meanwhile(sim)
    _come_back(sim)
    _look_near(sim, view)
    _ask_quiet(sim)


def _close(sim: Simulation, arc: Arc, view: dict[str, Any]) -> None:
    """No step is left: the first ending whose condition holds (R12)."""
    ending = next(e for e in arc.endings if not e.when or evaluate(parse(e.when), view))
    _end(sim, arc, ending.id, left=False)
    arcs.run_effects(sim, ending.effects, f"story:{arc.id}", arc.name, witnessed=True)


def _drop_steps(sim: Simulation, arc: Arc, view: dict[str, Any]) -> None:
    """Once the lead foe has fallen, the open steps that needed him are taken back, as if never opened."""
    run = sim.state.story
    if run is None or not run.beaten:
        return
    gone = []
    for _, beat in arcs.due_beats(sim.state, sim.rules.data):
        when = parse(beat.when) if beat.when else None
        reads = when is not None and any(path.startswith("beaten.") for path in when.paths())
        if when is not None and reads and not evaluate(when, view):
            gone.append(beat.id)
    if gone:
        sim.emit("story_steps_dropped", {"story": arc.id, "steps": gone})


def _turn(sim: Simulation) -> None:
    """The first turn of the last meeting that leaves the lead foe at half his HP or less: the next scene
    shows the moment the story wrote for it (W15)."""
    run, data = sim.state.story, sim.rules.data
    arc = data.arc_of(run.id) if run is not None else None
    lead = arc.lead_foe if arc is not None else None
    if run is None or arc is None or lead is None or not lead.turn or run.turned is not None:
        return
    if run.meeting < arc.last_meeting or sim.state.fight is None or sim.state.fight.trial:
        return
    if any(lead.leads(f.name) and not f.extra and 2 * f.hp <= f.max_hp for f in sim.state.fight.standing):
        sim.emit("story_turned", {"story": arc.id, "turn": sim.turn})


# Between two meetings (MF11.S8, D-263).


def _apart(state: GameState, data: GameData) -> tuple[StoryRun, Arc, int] | None:
    """The story that is between two meetings, and the turn it stepped aside."""
    run = state.story_apart
    arc = data.arc_of(run.id) if run is not None else None
    if run is None or arc is None or run.apart is None:
        return None
    return run, arc, run.apart


def _set_aside(sim: Simulation) -> None:
    """The Ledger's word that the story goes on later, once the scene its last step closed in is over: the
    character has gone somewhere else or slept, or a few more scenes have passed (MF11.S16)."""
    found = _apart(sim.state, sim.rules.data)
    if found is None or found[0].aside or sim.turn <= found[2]:
        return
    run, arc, since = found
    over = any(t == "arrived" or (t == "time_advanced" and p["span"] in _NIGHTS) for t, p in sim.events)
    if over or sim.turn - since >= _SCENE_TURNS:
        where = story_where.name(sim.rules.data, arc, run)
        sim.emit("story_set_aside", {"story": arc.id, "name": arc.name, "where": where, "turn": sim.turn})


def _call(sim: Simulation, arc: Arc, run: StoryRun) -> None:
    """The wait is over and only the character is missing: said once, with the place (MF11.S16)."""
    where = story_where.name(sim.rules.data, arc, run)
    there = {sim.state.place or START_SHRINE, precondition_view(sim.state, sim.rules.data)["town"]}
    if run.called or not where or there & set(story_where.places(arc, run)):
        return
    sim.emit("story_called", {"story": arc.id, "name": arc.name, "where": where, "turn": sim.turn})


def _meanwhile(sim: Simulation) -> None:
    """Halfway to the next meeting, the first thing written for it whose condition holds takes place, unseen
    by the character (W8). Each gap has one, or none."""
    rules, found = sim.rules.data.stories, _apart(sim.state, sim.rules.data)
    assert rules is not None
    if found is None or found[0].meanwhile or sim.turn - found[2] < rules.apart_turns // 2:
        return
    if sim.state.in_story_rift:  # Out there it waits until the character is back (D-264).
        return
    run, arc, _ = found
    rows = arc.meetings[run.meeting - 2].meanwhile if run.meeting <= arc.last_meeting else ()
    view = _view(sim, run)
    row = next((n for n, r in enumerate(rows) if not r.when or evaluate(parse(r.when), view)), None)
    sim.emit("story_meanwhile", {"story": arc.id, "row": row, "turn": sim.turn})
    if row is not None:
        arcs.run_effects(sim, rows[row].effects, f"story:{arc.id}", arc.name, witnessed=False)


def _come_back(sim: Simulation) -> None:
    """The next meeting opens by itself, once enough turns have passed and the character is where it plays
    (W2). One in which nothing could open is passed over; when none is left, the story ends. A story that was
    only near steps back, unrefused, and its turns are kept (W3)."""
    state, rules, found = sim.state, sim.rules.data.stories, _apart(sim.state, sim.rules.data)
    assert rules is not None
    if found is None or sim.turn - found[2] < rules.apart_turns:
        return
    if state.story is not None or state.story_closing is not None or state.story_offer is not None:
        return
    if _other_offer(state) or state.rift is not None or state.in_trial:
        return
    ended = _last_over(state)
    if ended is not None and sim.turn - ended < rules.back_turns:
        return
    run, arc, _ = found
    while run.meeting <= arc.last_meeting:
        view = _view(sim, run)
        if not evaluate(parse(arc.meetings[run.meeting - 2].when), view):
            _call(sim, arc, run)
            return
        if _ready(state, arc, view):
            _step_back(sim)
            told = {"story": arc.id, "name": arc.name, "meeting": run.meeting, "turn": sim.turn}
            sim.emit("story_returned", told)
            _open_steps(sim, arc, view)
            return
        sim.emit("story_meeting_passed", {"story": arc.id, "meeting": run.meeting + 1, "turn": sim.turn})
    _step_back(sim)
    _close(sim, arc, _view(sim, run))


def _step_back(sim: Simulation) -> None:
    near = sim.state.story_near
    if near is not None:
        _pass(sim, near)


def _pass(sim: Simulation, near: StoryNear) -> None:
    """No longer near, and not refused: its turns go on when it comes near again."""
    waited = near.waited + sim.turn - near.turn
    sim.emit("story_passed", {"story": near.id, "waited": waited})


def _last_over(state: GameState) -> int | None:
    """The turn the last story ended or was let go."""
    return max((p.turn for p in state.stories.values() if p.result != "refused"), default=None)


def _adopt(sim: Simulation, view: dict[str, Any]) -> None:
    """A story an older save was in the middle of: it goes on, or is over when no step could open."""
    state = sim.state
    for arc in sim.rules.data.arcs:
        steps = {b.id for b in arc.beats}
        if state.story is not None or arc.id in state.stories or state.story_run(arc.id) is not None:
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
    story_loop.settle_guests(sim, arc, ending)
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
    opens = arc.loop is not None or _ready(state, arc, view)  # The first may be opened in there (D-264).
    return evaluate(parse(arc.start.when), view) and bool(opens)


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
            _pass(sim, near)
        else:
            _press(sim, near)
            return
    if state.story_offer is not None:  # The card of a story between two meetings.
        return
    if sim.turn < rules.first_turn or state.rift is not None or state.in_trial or _other_offer(state):
        return
    ended, apart = _last_over(state), state.story_apart
    if ended is not None and sim.turn - ended < rules.gap_turns:
        return
    if apart is not None and apart.apart is not None and sim.turn - apart.apart < rules.back_turns:
        return
    fitting = [a for a in data.arcs if _may_come(state.stories.get(a.id), sim.turn, rules.again_turns)]
    if apart is not None:  # Neither the story itself nor a second woven one (W5).
        fitting = [a for a in fitting if a.id != apart.id and not a.meetings]
    fitting = [a for a in fitting if _fits(state, a, view)]
    # The one never refused, a woven one before the others (W7); then the one refused longest ago.
    if fitting:
        turns = {a.id: state.stories[a.id].turn if a.id in state.stories else -1 for a in fitting}
        first = min(fitting, key=lambda a: (turns[a.id], turns[a.id] < 0 and not a.meetings))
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


def _ask_heard(sim: Simulation) -> None:
    """The player said they were done with a story when the game could not ask: now it can (MF11.S12). A story
    that has ended since took the word with it."""
    story = sim.state.story_quit
    if story is None or sim.state.story_run(story) is None or sim.rules.data.arc_of(story) is None:
        return
    if not _must_wait(sim.state):
        sim.emit("story_offered", {"story": story, "leave": True, "turn": sim.turn})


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
    """What the narrator is told of written stories: the near or the running one, one that has just ended, and
    one between two of its meetings."""
    return [*_own_lines(state, data, turn), *_apart_lines(state, data)]


def _apart_lines(state: GameState, data: GameData) -> list[str]:
    """The story between two of its meetings (W10): whole while no other is there, else in short, so that the
    narrator never has two sheets side by side."""
    found = _apart(state, data)
    if found is None or state.dead:
        return []
    run, arc, _ = found
    away = arc.lead_foe.lead[0] if arc.lead_foe is not None and arc.lead_foe.lead else ""
    who = (
        f" {away} is away, so never bring them into a scene; they can't be fought or found now."
        if away
        else ""
    )
    place = story_where.name(data, arc, run)
    since = "; the wait is over, so it only needs them there" if run.called else ""
    where = (
        f" It goes on in {place}, once the character is there{since}. The player's Journal says where, so "
        "tell them if they ask, and never press them to go."
        if place
        else ""
    )
    rest = (
        f"{arc.name} ({arc.id}) goes on later, by itself; no step of it is open, and nothing leads back to "
        f"it.{where}{who} A player who looks for traces or asks people about it does find them: let them."
    )
    if state.story is not None or state.story_near is not None or state.story_closing is not None:
        people = f" Its people: {', '.join(p.name for p in arc.people)}." if arc.people else ""
        missing = [t for t in arc.truths if t.id not in run.truths]
        heard = [f"  {_quit_line(state, arc)}"] if state.story_quit == arc.id else []
        return [f"Beside it, {rest}{people}", *_truth_lines(missing, run.truths), *heard]
    closed = [b for b in arc.beats if b.id in state.beats]
    so_far = "; ".join(f"{b.id} {_how(state, b)}" for b in closed)
    return [
        rest,
        *sheet_lines(state, arc),
        *story_foes.lines(state, data, arc),
        *([f"  So far: {so_far}."] if so_far else []),
        *_truth_lines(arc.truths, run.truths),
        f"  {_quit_line(state, arc)}",
    ]


def _quit_line(state: GameState, arc: Arc) -> str:
    """What to do when the player is done with the story, or that the game has heard it (MF11.S12)."""
    if state.story_quit == arc.id:
        return (
            f"The player has said that they are done with {arc.name}. The game has heard it and asks them as "
            "soon as it can, so don't call offer_story for it again, and open nothing new in it until then."
        )
    return (
        "If the player says they are done with the whole story, in a fight too, call offer_story with story "
        f"{arc.id} and leave true."
    )


def _own_lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """The near or the running story, and one that has just ended."""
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
            "don't bring it up in a fight, nor while somebody else holds the character up or waits for "
            "their answer: finish that first, and ask in a later scene."
        ),
        *sheet_lines(state, arc),
    ]


def sheet_lines(state: GameState, arc: Arc) -> list[str]:
    """What is true behind a story, and its people: the same for as long as it lasts."""
    lines = [
        "  What is true behind it, for you alone. The player learns it only from what the character sees, "
        "hears or works out: never put it in prose before that, nor in a summary, a hook or a person's role. "
        "What play has already told wins: bend this to fit it, never the past.",
        f"  {arc.sheet.strip()}",
    ]
    return lines + [
        f"  - {story_loop.sheet_name(state, arc, p)}, {p.role}; knows {p.knows}; wants {p.wants}; "
        f"talks {p.voice}"
        for p in arc.people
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
        *sheet_lines(state, arc),
        *story_foes.lines(state, data, arc),
        *story_foes.turn_lines(state, arc, turn),
        *story_loop.lines(state, arc),
    ]
    closed = [b for b in arc.beats if b.id in state.beats]
    if closed:
        lines.append("  So far: " + "; ".join(f"{b.id} {_how(state, b)}" for b in closed) + ".")
    found = arcs.due_beats(state, data)
    coming = to_come(state, data, turn) if turn is not None else []
    if not found and not coming and not story_loop.goes_on(state):
        note = "  No step is open any more. The scene after this one tells how it ends, so don't tell it yet."
        return [*lines, note]
    lines += _truth_lines(arc.truths, state.story.truths)
    lines += _coming_lines(coming)
    if (
        arc.one_evening
        and in_its_place(state, data, arc)
        and (coming or any(b.proof == "happens" for _, b in found))
    ):
        lines.append(
            "  All this is one evening, and what comes by itself comes before the character can sleep. When "
            "the player goes to bed or lets the night go by, let them lie down or say good night, and end "
            "the scene as somebody or something keeps them up. No morning comes yet."
        )
    if not found:
        note = (
            "  No step is open right now, and the story is not over: let the player do as they like in it. "
        )
        return [*lines, note + _quit_line(state, arc)]
    lines.append(
        "  Open steps, most urgent first. Offer them, never force one. Close one with record_beat when the "
        "player has chosen, not when the scene leans that way: one a turn, with the way they took when it "
        f"lists ways, or failed when it went wrong for good. {_quit_line(state, arc)} Once the last step "
        "closes, the scene after it tells how the story ends."
    )
    # The API scribe cannot record a step during a Reckoning. Keep evidence in a fresh brief
    # until the story advances, even if the fight itself has left the recent conversation.
    fought = state.story.fought
    if (
        fought
        and not fought[-1].won
        and fought[-1].after == len(closed)
        and not (state.fight or state.dead or story_loop.goes_on(state))
        and turn is not None
        and any(b.proof != "happens" and state.story.opened[b.id] < turn for _, b in found)
    ):
        result = next((row.lost for row in arc.foes if row.ref == fought[-1].foe), "")
        lines.append(
            f"  After a loss in this story, check the open objective. Last recorded fight here — {result} "
            "Defeat alone does not prove failure. "
            "If it is permanently out of reach, use record_beat with outcome failed and the reason, "
            "without a way. If still possible, leave it open. Never fail a step that happens by itself."
        )
    under_way = in_its_place(state, data, arc)  # A truth found on the way there proves no scene (MF11.S13).
    for _, beat in found:
        left = arcs.days_left(state, beat)
        when = "" if left is None else {0: ", last day", 1: ", 1 day left"}.get(left, f", {left} days left")
        new = turn is not None and state.story.opened[beat.id] >= turn
        opens = ", opens this turn: it closes on a later one" if new else ""
        lines.append(f"- Step {beat.id} ({_PROOF[beat.proof]}{when}{opens}): {beat.brief.strip()}")
        by_itself = story_loop.goes_on(state)  # Closed once the first pass is over (D-264, L16).
        if beat.proof == "happens" and under_way and not new and not by_itself:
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
    return [f"  Comes by itself later: {steps}. Don't play it before it opens."]


def _way(way: BeatWay, found: list[str]) -> str:
    missing = ", ".join(t for t in way.needs if t not in found)
    return f"{way.id} ({way.text}" + (f"; only once {missing} is found)" if missing else ")")


def _truth_lines(truths: Sequence[Truth], found: list[str]) -> list[str]:
    """The truths with their clues, and which the character has found (R19)."""
    if not truths:
        return []
    lines = [
        "  What the character can find out. Call find_truth in the turn a scene shows it to them, by one of "
        "its clues or in another way; what earlier play already showed counts too. Never ask a roll for it, "
        "and give a clue to a player who looks or asks. The Journal then shows the player its line."
    ]
    for truth in truths:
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
            gone = f"The player let {arc.name} go. It goes on without them; don't bring it up again."
            lines.append(gone + _card(state, arc))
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
        f"told the player yet.{given} Name no XP, and open nothing new in that story."
        f"{_card(state, arc, ending.shown, f'{place_name(data, ending)}: {ending.place.text}')}",
        *story_loop.end_lines(state),
        *sheet_lines(state, arc),
        *story_foes.lines(state, data, arc),
    ]


def done_lines(state: GameState, arc: Arc) -> list[str]:
    """What the player did in it, step by step, and the fights with its own foes that were won or lost, each
    where it came, as the card at its end says it. A step that a fight closed may say the same: once."""
    after = {b.id: {w.id: w.after for w in b.ways} for b in arc.beats}
    fights = _fight_lines(state, arc)
    closed = [beat for beat in state.beats if beat in after]
    lines = [line for n, line in fights if n == 0]
    for number, beat in enumerate(closed, 1):
        lines.append(after[beat].get(state.beat_ways.get(beat, ""), ""))
        lines += [line for n, line in fights if n == number]
    return list(dict.fromkeys(filter(None, lines)))


def _fight_lines(state: GameState, arc: Arc) -> list[tuple[int, str]]:
    """Each with the number of steps that had closed before it."""
    run = state.story_run(arc.id) or state.stories.get(arc.id)
    if run is None:
        return []
    rows = {own.ref: own for own in arc.foes}
    told = [(f.after, rows[f.foe], f.won) for f in run.fought if f.foe in rows]
    lead = arc.lead_foe
    if lead is not None and lead.id in run.beaten and not any(own is lead and won for _, own, won in told):
        told.append((sum(b.id in state.beats for b in arc.beats), lead, True))  # In a save from before.
    return [(n, own.won if won else own.lost) for n, own, won in told]


def place_name(data: GameData, ending: StoryEnding) -> str:
    place = data.regions.place_of(ending.place.id)
    return place.name if place is not None else ending.place.id


def _card(state: GameState, arc: Arc, *said: str) -> str:
    """The card's own lines, for the scene above it: the player reads both, one after the other (MF11.S12)."""
    rows = [*done_lines(state, arc), *said]
    if not rows:
        return " The game's own card stands below this scene."
    return (
        " The game's own card stands below this scene, and the player reads it next. It says: "
        f"{' / '.join(rows)} Let nothing in the scene speak against a line of it. What it says of a place "
        "may come true days later, so don't force it into the scene, and don't repeat the card. A "
        "roll that fails here costs something on the way; the end stays."
    )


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
