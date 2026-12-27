"""Written stories from `world/arcs/*.yaml` (M4.S2, D-135; MF11.S2, D-236, `docs/specs/written-stories.md`).

Story files are kept from the owner like sealed canon (WLD-04, D-135 (1)), so no problem named here quotes a
word of them: ids and paths only. The loader checks each condition against the M4 precondition language and
each effect against canon, so a bad story fails at load, never in play. A start may read what the character is
and where; a step or an ending only what its own story did, a clock or a Standing. Nothing reads the day: a
story waits for the player, never for a date. A woven story (MF11.S8, D-263, `docs/specs/woven-stories.md`) has
several meetings, and may have one lead foe.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import yaml
from pydantic import ValidationError

from pantheon.world.companions import place_of
from pantheon.world.gates import GateError, Node, parse
from pantheon.world.names import name_words, same_name
from pantheon.world.loop_arcs import loop_problems, pass_problems
from pantheon.world.schemas import Arc, Beat, BeatEffects, GameData, StoryEnding, StoryFoes, StoryMeeting
from pantheon.world.yamlio import read_yaml

_START_PLAIN = ("tier", "town", "steps", "place", "region")
_STORY_FLAG = re.compile(r"^story\.[a-z][a-z0-9_.]*$")
MAX_SHEET_WORDS = 450  # With its people (R16).
MAX_PEOPLE = 7
MAX_WAIT = 10  # Turns a step may wait after another closed (`since.<step> >= N`, MF11.S6).


class ArcError(ValueError):
    """An arc file does not load or does not fit canon."""


def load_arcs(folder: Path, data: GameData, registered_flags: set[str]) -> tuple[Arc, ...]:
    """Every `*.yaml` in `folder`, one arc each, in file-name order; raise ArcError naming every problem."""
    arcs: list[Arc] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            arcs.append(Arc.model_validate(read_yaml(path.read_text(encoding="utf-8"))))
        except ValidationError as exc:  # Only where and what kind: the words are kept from the owner.
            found = "; ".join(f"{place_of(e)}: {e['type']}" for e in exc.errors())
            raise ArcError(f"{path}: {found}") from None
        except (OSError, yaml.YAMLError) as exc:
            mark = getattr(exc, "problem_mark", None)
            where = f" at line {mark.line + 1}" if mark else ""
            raise ArcError(f"{path}: cannot be read{where} ({type(exc).__name__})") from None
    problems = arc_problems(tuple(arcs), data, registered_flags)
    if problems:
        raise ArcError(f"{folder}: " + "; ".join(problems))
    return tuple(arcs)


def _twice(ids: Iterable[str]) -> list[str]:
    return sorted(i for i, n in Counter(ids).items() if n > 1)


def arc_problems(arcs: tuple[Arc, ...], data: GameData, registered_flags: set[str]) -> list[str]:
    beat_ids = [b.id for a in arcs for b in a.beats]
    others = {b.id for b in data.bounties} | ({s.id for s in data.rival.scenes} if data.rival else set())
    problems = [f"beat {i}: id used twice" for i in _twice(beat_ids)]
    problems += [f"beat {i}: id is also a bounty or rival scene" for i in sorted(set(beat_ids) & others)]
    problems += [f"arc {i}: id used twice" for i in _twice(a.id for a in arcs)]
    truths = Counter(t for a in arcs for t in {t.id for t in a.truths})
    problems += [  # While it is apart, `find_truth` has only the id to tell two stories' truths apart by.
        f"arc {a.id}: truth {t.id} is another story's too"
        for a in arcs
        if a.meetings
        for t in a.truths
        if truths[t.id] > 1
    ]
    known_beats = set(beat_ids) | others
    with_ways = {b.id for a in arcs for b in a.beats if b.ways}
    taken = _names_in_use(data)
    for arc in arcs:
        if data.regions.region_of(arc.region) is None:
            problems.append(f"arc {arc.id}: unknown region {arc.region}")
        start = _when_problems(arc.start.when, data, known_beats, with_ways, plain=_START_PLAIN)
        problems += [f"arc {arc.id} start: {p}" for p in start]
        problems += [f"arc {arc.id}: {p}" for p in _own_problems(arc, data, taken)]
        for n, meeting in enumerate(arc.meetings, 2):
            opens = _when_problems(meeting.when, data, known_beats, with_ways, plain=_START_PLAIN)
            opens += _meanwhile_problems(arc, meeting, data, registered_flags)
            problems += [f"arc {arc.id} meeting {n}: {p}" for p in opens]
        for beat in arc.beats:
            problems += _beat_problems(arc, beat, data, registered_flags)
        problems += [f"arc {arc.id} {p}" for p in _ending_problems(arc, data, registered_flags)]
    return problems


def _names_in_use(data: GameData) -> list[list[str]]:
    names = [g.name for g in data.gods] + [p.name for p in data.written_people]
    names += [data.rival.name] if data.rival is not None else []
    return [name_words(n) for n in names]


def _sheet_problems(arc: Arc, data: GameData, taken: list[list[str]]) -> list[str]:
    """The sheet's length and its people, each told by their place in the list. `taken` gains the new names,
    so no two stories make up the same person."""
    texts = [arc.sheet, *(t for p in arc.people for t in (p.name, p.role, p.knows, p.wants, p.voice))]
    texts += [t for f in arc.foes for t in (*f.called, f.who, f.fights, f.turn)]
    texts += [p.as_ for p in arc.people]
    if arc.loop is not None:
        texts += [arc.loop.rift.text, *arc.loop.hours, *(n.text for n in arc.loop.nudges)]
    words = sum(len(text.split()) for text in texts)
    problems = [f"sheet, people and foes take {words} words, over {MAX_SHEET_WORDS}"] if words > MAX_SHEET_WORDS else []
    if len(arc.people) > MAX_PEOPLE:
        problems.append(f"{len(arc.people)} people, over {MAX_PEOPLE}")
    if arc.one_evening and not any("since." in b.when for b in arc.beats):
        problems.append("one_evening is for a story with a step that waits for turns")
    notables = [n.name for n in data.regions.notables]
    seen: list[list[str]] = []
    for n, person in enumerate(arc.people, 1):
        for name in filter(None, (person.name, person.as_)):
            words_ = name_words(name)
            if not words_ or any(same_name(words_, other) for other in seen):
                problems.append(f"person {n}: a name like another's in this story")
            seen.append(words_)
            if name in notables:
                continue
            if any(same_name(words_, other) for other in (*taken, *map(name_words, notables))):
                problems.append(f"person {n}: the name is taken")
            taken.append(words_)
    return problems


def _own_problems(arc: Arc, data: GameData, taken: list[list[str]]) -> list[str]:
    problems = [*_sheet_problems(arc, data, taken), *_truth_problems(arc), *_foe_problems(arc, data)]
    played = {b.meeting for b in arc.beats}
    problems += [f"meeting {n} has no step" for n in range(1, arc.last_meeting + 1) if n not in played]
    return problems + loop_problems(arc, data)


def _meanwhile_problems(
    arc: Arc, meeting: StoryMeeting, data: GameData, registered_flags: set[str]
) -> list[str]:
    """What happens on the way to a meeting: any flag, Standing, clock or rumour, but never a hook."""
    problems = []
    for n, row in enumerate(meeting.meanwhile, 1):
        found = _own_when_problems(arc, row.when, data) if row.when else []
        if not row.when and n < len(meeting.meanwhile):
            found.append("only the last row has no condition")
        if row.effects.hook:
            found.append("no hook may open while the story is apart")
        found += _effect_problems(row.effects, data, registered_flags)
        problems += [f"meanwhile {n}: {p}" for p in found]
    return problems


def _foe_problems(arc: Arc, data: GameData) -> list[str]:
    """Its own foes, each told by their place in the list: known by their words alone, with a strength from the
    first level on, and never more than a fight holds."""
    problems = []
    seen: list[set[str]] = []
    for n, foes in enumerate(arc.foes, 1):
        mine = [set(words) for words in foes.words]
        if not all(mine) or any(m <= other or other <= m for m in mine for other in seen):
            problems.append(f"foes {n}: called like others in this story")
        seen += mine
        for table in (foes.strength, *(row.strength for row in foes.eased)):
            if min(table) != 1:
                problems.append(f"foes {n}: strength starts at level 1")
            if any(sum(group.values()) > data.combat.max_foes for group in table.values()):
                problems.append(f"foes {n}: a group is over max_foes")
        problems += [f"foes {n}: {p}" for p in _lead_problems(arc, foes, data)]
    if sum(foes.id is not None for foes in arc.foes) > 1:
        problems.append("only one lead foe")
    return problems


def _lead_problems(arc: Arc, foes: StoryFoes, data: GameData) -> list[str]:
    """The one foe a story is about: his id and his own names go together."""
    problems = []
    if foes.id is None and (foes.lead or foes.eased or foes.turn):
        problems.append("lead, eased and turn need an id")
    if foes.id is not None and not foes.lead:
        problems.append("an id needs a lead")
    if not set(foes.lead) <= set(foes.called):
        problems.append("a lead name is not in called")
    for row in foes.eased:
        problems += [f"eased: {p}" for p in _own_when_problems(arc, row.when, data)]
    return problems


def _truth_problems(arc: Arc) -> list[str]:
    known = {t.id for t in arc.truths}
    problems = [f"truth {i} used twice" for i in _twice(t.id for t in arc.truths)]
    for beat in arc.beats:
        for way in beat.ways:
            problems += [f"beat {beat.id} way {way.id}: unknown truth {t}" for t in way.needs if t not in known]
        if beat.ways and all(w.needs for w in beat.ways):
            problems.append(f"beat {beat.id}: every way needs a truth; leave one open")
    return problems


def _beat_problems(arc: Arc, beat: Beat, data: GameData, registered_flags: set[str]) -> list[str]:
    problems = _own_when_problems(arc, beat.when, data, step=True) if beat.when else []
    if beat.meeting > arc.last_meeting:
        problems.append(f"no meeting {beat.meeting}")
    ways = [w.id for w in beat.ways]
    problems += [f"way {i} used twice" for i in _twice(ways)]
    if len(ways) == 1:
        problems.append("one way is no choice; give two or more, or none")
    if beat.proof == "happens" and ways:
        problems.append("a step that happens has no ways")
    named = [("on_done", beat.on_done), ("on_failed", beat.on_failed), ("on_missed", beat.on_missed)]
    named += [(f"way {w.id}", w.effects) for w in beat.ways]
    for name, effects in named:
        if effects is not None:
            problems += [f"{name}: {p}" for p in _effect_problems(effects, data, registered_flags)]
    return [f"beat {beat.id}: {p}" for p in problems]


def _ending_problems(arc: Arc, data: GameData, registered_flags: set[str]) -> list[str]:
    problems = [f"ending {i} used twice" for i in _twice(e.id for e in arc.endings)]
    for ending in arc.endings:
        problems += [f"ending {ending.id}: {p}" for p in _one_ending(arc, ending, data, registered_flags)]
    problems += [f"left: {p}" for p in _effect_problems(arc.left.effects, data, registered_flags)]
    return problems


def _one_ending(arc: Arc, ending: StoryEnding, data: GameData, registered_flags: set[str]) -> list[str]:
    last = ending is arc.endings[-1]
    problems = _own_when_problems(arc, ending.when, data) if ending.when else []
    if last and ending.when:
        problems.append("the last ending has no condition")
    if not last and not ending.when:
        problems.append("only the last ending has no condition")
    problems += _effect_problems(ending.effects, data, registered_flags)
    if data.regions.place_of(ending.place.id) is None:
        problems.append(f"unknown place {ending.place.id}")
    if ending.pays.item is not None and data.item_of(ending.pays.item) is None:
        problems.append(f"unknown item {ending.pays.item}")
    if ending.pays.title is not None and ending.pays.title not in {t.id for t in data.titles}:
        problems.append(f"unknown title {ending.pays.title}")
    return problems


def clock_problems(data: GameData, registered_flags: set[str]) -> list[str]:
    """Each clock's `on_filled` effects against canon (M4.S4). A filled clock stays full, so its effects may
    not move the clock itself."""
    problems = []
    for clock in data.clocks:
        problems += [
            f"clock {clock.id} on_filled: {p}" for p in _effect_problems(clock.on_filled, data, registered_flags)
        ]
        if clock.id in clock.on_filled.clocks:
            problems.append(f"clock {clock.id} on_filled: moves its own clock, which stays full")
    return problems


def _own_when_problems(arc: Arc, text: str, data: GameData, *, step: bool = False) -> list[str]:
    """A step or an ending reads its own story, a clock or a Standing. Only a step may wait for turns."""
    beats, with_ways = {b.id for b in arc.beats}, {b.id for b in arc.beats if b.ways}
    truths = {t.id for t in arc.truths}
    since = beats if step else None
    beaten = {f.id for f in arc.foes if f.id is not None}
    flags = _flags_set(arc)
    passes = arc.loop.passes if arc.loop is not None else None
    return _when_problems(
        text, data, beats, with_ways, truths=truths, flags=flags, since=since, beaten=beaten, passes=passes
    )


def _waits(node: Node) -> int:
    """How many times a condition asks for turns in the one form that a wait always ends: `since.<step> >= N`,
    never under a `not`."""
    if node.kind == "cmp":
        left, right = node.children
        asks = left.kind == "path" and left.value.startswith("since.") and node.value == ">="
        return int(asks and type(right.value) is int and right.kind == "lit" and 1 <= right.value <= MAX_WAIT)
    return sum(_waits(child) for child in node.children) if node.kind in ("and", "or") else 0


def _reads_since(node: Node) -> int:
    here = node.kind == "path" and node.value.startswith("since.")
    return int(here) + sum(_reads_since(child) for child in node.children)


def _flags_set(arc: Arc) -> set[str]:
    effects = [e.effects for e in arc.endings]
    effects += [row.effects for meeting in arc.meetings for row in meeting.meanwhile]
    for beat in arc.beats:
        effects += [e for e in (beat.on_done, beat.on_failed, beat.on_missed) if e is not None]
        effects += [w.effects for w in beat.ways]
    return {key for e in effects for key in e.flags}


def _when_problems(
    text: str,
    data: GameData,
    beats: set[str],
    with_ways: set[str],
    *,
    plain: tuple[str, ...] = (),
    truths: set[str] | None = None,
    flags: set[str] | None = None,
    since: set[str] | None = None,
    beaten: set[str] | None = None,
    passes: int | None = None,
) -> list[str]:
    """What a condition reads that it may not. With `flags` None, any flag may be read."""
    try:
        node = parse(text)
    except GateError:  # Its message quotes the condition.
        return ["when does not parse"]
    problems = []
    if _reads_since(node) != _waits(node):
        problems.append(f"when waits for turns only as since.<step> >= 1 to {MAX_WAIT}, and not under a not")
    if passes is not None:
        problems += pass_problems(node, passes)
    for path in sorted(node.paths()):
        if path == "pass" and passes is not None:
            continue
        head, _, rest = path.partition(".")
        known = {
            "flags": bool(rest) if flags is None else rest in flags,
            "standing": rest in data.god_ids() or rest in data.faction_ids(),
            "clock": rest in {c.id for c in data.clocks},
            "beat": rest in beats,
            "way": rest in with_ways,
            "truth": rest in (truths or ()),
            "since": rest in (since or ()),
            "beaten": rest in (beaten or ()),
        }
        if (path in plain) or known.get(head, False):
            continue
        problems.append(f"when reads {path}, which it may not; see docs/specs/written-stories.md")
    return problems


def _effect_problems(effects: BeatEffects, data: GameData, registered_flags: set[str]) -> list[str]:
    problems = [
        f"flag {k} is neither story.<name> nor registered"
        for k in effects.flags
        if not _STORY_FLAG.match(k) and k not in registered_flags
    ]
    entities = {*data.faction_ids(), *data.god_ids()}
    for entity, change in effects.standing.items():
        if entity not in entities:
            problems.append(f"unknown Standing entity {entity}")
        if change[:1] not in ("+", "-") or change[1:] not in data.rewards.standing:
            problems.append(f"Standing change {change} is not like +notable")
    clocks = {c.id for c in data.clocks}
    problems += [f"unknown clock {c}" for c in effects.clocks if c not in clocks]
    problems += [f"clock {c} moves by 0" for c, n in effects.clocks.items() if n == 0]
    return problems
