"""What the loader asks of a loop story (MF11.S9b, D-264), beside what `world/arcs.py` asks of every story.

As there, no problem quotes a word of the file: people and foes are told by their place in the list.
"""

from __future__ import annotations

from collections.abc import Iterator

from pantheon.world.gates import GateError, Node, parse
from pantheon.world.schemas import Arc, GameData, Loop


def pass_problems(node: Node, passes: int) -> list[str]:
    """`pass` is read in two forms only, so that a condition on it comes to hold, or ends, for good."""
    if _reads(node) == _plain(node, passes):
        return []
    return [f"when reads pass only as pass >= N or pass <= N, N from 1 to {passes}, and not under a not"]


def _reads(node: Node) -> int:
    here = node.kind == "path" and node.value == "pass"
    return int(here) + sum(_reads(child) for child in node.children)


def _plain(node: Node, passes: int) -> int:
    """How many times it is read in one of those forms."""
    if node.kind == "cmp":
        left, right = node.children
        reads = left.kind == "path" and left.value == "pass" and node.value in (">=", "<=")
        return int(reads and right.kind == "lit" and type(right.value) is int and 1 <= right.value <= passes)
    return sum(_plain(child, passes) for child in node.children) if node.kind in ("and", "or") else 0


def loop_problems(arc: Arc, data: GameData) -> list[str]:
    loop = arc.loop
    if loop is None:
        return [f"{what} needs a loop" for what in _loop_only(arc)]
    problems = []
    if arc.meetings:
        problems.append("a loop story has no meetings")
    if len(loop.hours) != loop.turns:
        problems.append(f"loop: {len(loop.hours)} hours for {loop.turns} turns")
    if arc.id in {r.id for r in data.rifts}:
        problems.append("loop: a rift of canon has this id")
    if data.regions.place_of(loop.place) is None:
        problems.append(f"loop: unknown place {loop.place}")
    if loop.place not in {e.place.id for e in arc.endings}:
        problems.append("loop: no ending changes its place")
    problems += [f"beat {b.id}: no step of a loop story expires" for b in arc.beats if b.expires is not None]
    return [
        *problems,
        *_condition_problems(arc, loop),
        *_people_problems(arc),
        *_fate_problems(arc),
        *_evening_problems(arc, loop),
    ]


def _loop_only(arc: Arc) -> Iterator[str]:
    """What only a loop story may write."""
    for n, person in enumerate(arc.people, 1):
        if person.remembers or person.as_ or person.until:
            yield f"person {n}: remembers, as or until"
    for n, foes in enumerate(arc.foes, 1):
        if foes.key or foes.at:
            yield f"foes {n}: key or at"
    for beat in arc.beats:
        if beat.can_fail:
            yield f"beat {beat.id}: can_fail"
        for way in beat.ways:
            if way.at or way.fell:
                yield f"beat {beat.id} way {way.id}: at or fell"
    for name, fates in (*((f"ending {e.id}", e) for e in arc.endings), ("left", arc.left)):
        if fates.guests or fates.but:
            yield f"{name}: guests or but"


def _condition_problems(arc: Arc, loop: Loop) -> list[str]:
    problems = [f"done_when: {p}" for p in _own_only(arc, loop.done_when, loop.passes)]
    if loop.last_when:
        problems += [f"last_when: {p}" for p in _own_only(arc, loop.last_when, loop.passes)]
    for n, nudge in enumerate(loop.nudges, 1):
        found = _own_only(arc, nudge.when, loop.passes) if nudge.when else []
        if not nudge.when and n < len(loop.nudges):
            found.append("only the last one has no condition")
        problems += [f"nudge {n}: {p}" for p in found]
    return problems


def _own_only(arc: Arc, text: str, passes: int) -> list[str]:
    """What it reads besides the story's own steps, ways, truths, flags and `pass`."""
    try:
        node = parse(text)
    except GateError:  # Its message quotes the condition.
        return ["does not parse"]
    beats, truths = {b.id for b in arc.beats}, {t.id for t in arc.truths}
    known = {f"beat.{b}" for b in beats} | {f"truth.{t}" for t in truths} | {"pass"}
    known |= {f"way.{b.id}" for b in arc.beats if b.ways} | {f"flags.{key}" for key in _flags(arc)}
    problems = [f"reads {path}, which it may not" for path in sorted(node.paths() - known)]
    return problems + pass_problems(node, passes)


def _flags(arc: Arc) -> set[str]:
    """The flags its steps set."""
    effects = [e for b in arc.beats for e in (b.on_done, b.on_failed, b.on_missed) if e is not None]
    effects += [w.effects for b in arc.beats for w in b.ways]
    return {key for e in effects for key in e.flags}


def _people_problems(arc: Arc) -> list[str]:
    problems, truths = [], {t.id for t in arc.truths}
    if sum(p.remembers for p in arc.people) != 1:
        problems.append("exactly one person remembers")
    for n, person in enumerate(arc.people, 1):
        if person.as_ and not person.remembers:
            problems.append(f"person {n}: as is only for the one who remembers")
        if bool(person.as_) != (person.until is not None):
            problems.append(f"person {n}: as and until go together")
        if person.until is not None and person.until not in truths:
            problems.append(f"person {n}: until names no truth")
    return problems


def _fate_problems(arc: Arc) -> list[str]:
    problems, names = [], {p.name for p in arc.people}
    for where, fates in (*((f"ending {e.id}", e) for e in arc.endings), ("left", arc.left)):
        if fates.guests is None:
            problems.append(f"{where}: guests is missing")
        if set(fates.but) - names:
            problems.append(f"{where}: but names somebody who is not in people")
    return problems


def _evening_problems(arc: Arc, loop: Loop) -> list[str]:
    """Its foes are known by a key, and only what ends the passes asks for the evening or for a death."""
    problems, keys = [], [f.key for f in arc.foes if f.key is not None]
    for n, foes in enumerate(arc.foes, 1):
        if foes.key is None:
            problems.append(f"foes {n}: a loop story's foes need a key")
        if foes.id is not None or foes.lead or foes.eased or foes.turn:
            problems.append(f"foes {n}: a loop story has no lead foe")
    if len(keys) != len(set(keys)):
        problems.append("foes: a key used twice")
    try:
        read = {path.partition(".")[2] for path in parse(loop.done_when).paths()}
    except GateError:  # Said already.
        return problems
    for beat in arc.beats:
        asks = [w for w in beat.ways if w.at or w.fell]
        if asks and (beat.proof != "choice" or beat.id not in read):
            problems.append(f"beat {beat.id}: at and fell are for a choice that done_when reads")
        for way in asks:
            if way.fell is not None and way.fell not in keys:
                problems.append(f"beat {beat.id} way {way.id}: fell names no foe of the story")
            if way.fell is not None and way.needs:
                problems.append(f"beat {beat.id} way {way.id}: a way with fell needs no truth")
        if len({w.fell for w in asks if w.fell}) < sum(w.fell is not None for w in asks):
            problems.append(f"beat {beat.id}: two ways with the same fell")
    return problems
