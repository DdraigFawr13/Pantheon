"""Test any skill in about a quarter of a minute, a draft included (docs/skill-testing.md).

  uv run python scripts/skill_lab.py locked_joints numbing_air these skills
  uv run python scripts/skill_lab.py --affinity frost          every fight skill of an affinity
  uv run python scripts/skill_lab.py --changed                 what this branch changed since main
  uv run python scripts/skill_lab.py --draft force.yaml        a draft's skills, with no game file changed
  ... --quick                                                  only the checks, about a second a skill

For each skill it says whether it breaks, whether each effect ever does anything, how fights go with and
without it, how often it is the best move and when, and which other skills have the same rule. It needs no
hand-written plan. It points at what to look at and changes no number. Every fight is the engine's own.
"""

from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path

import balance_kits
import balance_sim as bench
from lab import checks, choice, draft, same
from lab import plan as plans
from lab.hand import FIGHT_FORMS, Hand, hand_of, skill_of, with_help

from pantheon.engine.own import joined
from pantheon.engine.timeline import Rules
from pantheon.ui.cli import skill_cards
from pantheon.world.loader import CanonError, load_world
from pantheon.world.schemas import GameData, Skill

EACH = 6  # Moments looked at in each kind of fight.
SEEDS = range(3001, 3041)  # Whole fights with the skill and without it, on dice no search has seen.
RARELY, ALWAYS = 0.05, 0.6  # The share of its moments in which a skill is surely the best move.
ADDS = 0.03  # What a skill must add to a fight, in shares of an HP bar, to count as adding something.
TOP = balance_kits.MOST_PAIR  # The most any hand may win against two elites (MF16.S17, D-251).


@dataclass
class Result:
    skill: str
    name: str
    was: bool  # The game's present version, shown beside a draft's or a branch's.
    hand: Hand
    kind: str
    copies: list[str]
    checked: checks.Checked = field(default_factory=checks.Checked)
    plan: str = ""
    found: choice.Found | None = None
    best_when: str = ""
    with_it: dict[str, float] = field(default_factory=dict)  # Fight to its win rate.
    without: dict[str, float] = field(default_factory=dict)
    adds: float = 0.0  # What it adds to a fight (`play.worth`), over the kinds the plan was tuned on.
    error: float = 0.0  # The standard error of that.
    purposes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Job:
    skill: str
    was: bool = False
    quick: bool = False


# Each process builds its rules once: a draft's file may hold code, which cannot be sent to it.
_RULES: dict[bool, Rules] = {}
_DRAFTS: list[draft.Draft] = []


def set_up(draft_file: Path | None, old_world: Path | None) -> None:
    now = bench.load_rules()
    _RULES[True], _RULES[False] = now, now
    if draft_file is not None:
        loaded = draft.load(draft_file, now)
        _RULES[False] = loaded.rules
        _DRAFTS.append(loaded)
    if old_world is not None:
        try:
            world = load_world(old_world)
        except CanonError as error:
            raise SystemExit(
                f"that commit's world does not load with this code; name the ids: {error}"
            ) from None
        assert world.data is not None
        _RULES[True] = replace(now, data=world.data)


def _less(data: GameData, hand: Hand, skill_id: str) -> Hand:
    """The hand without the skill, and without those that need it."""
    gone = {skill_id, *(s for s in hand.skills if skill_of(data, s).needs == skill_id)}
    return Hand(tuple(s for s in hand.skills if s not in gone), hand.stat, hand.level)


def _strength(result: Result, rules: Rules, plan: plans.Plan) -> None:
    less = _less(rules.data, result.hand, result.skill)
    other = plans.tuned(rules, less)
    gaps = []
    for name in plans.TUNED_ON:
        ours = [plans.fight(rules, result.hand, plan, name, s) for s in SEEDS]
        theirs = [plans.fight(rules, less, other, name, s) for s in SEEDS]
        result.with_it[name] = statistics.fmean(w for _, w in ours)
        result.without[name] = statistics.fmean(w for _, w in theirs)
        gaps += [a - b for (a, _), (b, _) in zip(ours, theirs, strict=True)]
    result.adds, result.error = statistics.fmean(gaps), statistics.stdev(gaps) / len(gaps) ** 0.5


def _checked(rules: Rules, hand: Hand, skill_id: str) -> checks.Checked:
    start = plans.start_plan(rules, hand)
    seen = choice.moments(rules, hand, start, skill_id, EACH, choice.MOSTLY)
    return checks.check(rules, hand, start, skill_id, seen)


@contextmanager
def _without_later_rules(before: GameData) -> Iterator[None]:
    """The game without the rules and cards of skills with no rule in this data: they would find no row."""
    ruled = {
        s.id
        for s in before.skills_on(True)
        for e in s.effects
        if (row := before.effect_of(e)) is not None and row.params.get("does") == "rule"
    }
    kept, cards = dict(joined.RULES), skill_cards.whole_cards
    later = kept.keys() - ruled
    for skill in later:
        del joined.RULES[skill]
    skill_cards.whole_cards = lambda: {i: write for i, write in cards().items() if i not in later}
    try:
        yield
    finally:
        joined.RULES.clear()
        joined.RULES.update(kept)
        skill_cards.whole_cards = cards


def test(job: Job) -> Result:
    """One skill, with the draft's own rules in the engine unless it is the game's present version."""
    if job.was:
        with _without_later_rules(_RULES[True].data):
            return _test(job, None)
    if not _DRAFTS:
        return _test(job, None)
    with _DRAFTS[-1].running():
        return _test(job, _DRAFTS[-1].hands)


def _test(job: Job, given: Mapping[str, Sequence[str]] | None) -> Result:
    rules = _RULES[job.was]
    data, skill = rules.data, skill_of(rules.data, job.skill)
    copies = same.copies_of(data, skill)
    hand = hand_of(data, skill.id, given)
    result = Result(
        skill.id, skill.name, job.was, hand, same.kind_of(data, skill, len(copies)), [s.name for s in copies]
    )
    result.purposes = [p.id for p in data.purposes if p.serves(skill)]
    if skill.form not in FIGHT_FORMS:
        return result
    result.checked = _checked(rules, hand, skill.id)
    helped = with_help(data, hand, skill.id, result.checked.mostly)
    if result.checked.uses < checks.FEW and helped != hand:
        hand = result.hand = helped
        result.checked = _checked(rules, hand, skill.id)
    if job.quick or result.checked.crashed:
        return result
    plan = plans.tuned(rules, hand)
    result.plan = plans.said(rules, plan)
    if result.checked.uses:
        seen = choice.moments(rules, hand, plan, skill.id, EACH)
        result.found = choice.study(hand, plan, skill.id, EACH, seen)
        result.best_when = choice.best_when(result.found)
    _strength(result, rules, plan)
    return result


def look_at(result: Result) -> list[str]:
    """What to look at. These point; the owner's goal for skills (D-251) and a reader decide."""
    found = [f"{what} ({example[:90]})" for what, example in result.checked.faults.items()]
    if result.checked.uses < checks.FEW and result.checked.refused:
        found.append(f"used {result.checked.uses} times, too few to judge: {result.checked.mostly}")
    found += [f"effect `{e}` never changed anything" for e in result.checked.idle]
    if result.found is not None and result.found.allowed:
        best = result.found.better / result.found.allowed
        nothing = result.adds < max(ADDS, 2 * result.error)
        if best < RARELY and nothing:
            found.append("not worth a turn: hardly ever the best move, and fights go no better with it")
        elif best > ALWAYS:
            found.append("one button: nearly always the best move")
        before = result.without["2 elites"]
        if result.with_it["2 elites"] > TOP >= before:
            found.append(
                f"strong: wins {result.with_it['2 elites']:.0%} against two elites, {before:.0%} without"
            )
    if result.copies:
        found.append(
            f"same rule as {', '.join(result.copies[:3])}" + (" and more" * (len(result.copies) > 3))
        )
    elif result.kind == same.PLAIN:
        found.append("does nothing beyond its form")
    return found


def _row(r: Result) -> str:
    name = f"{r.name}{' (now)' if r.was else ''}"
    if r.found is None:
        uses = (
            f"{r.checked.uses} uses"
            if r.checked.uses or r.checked.refused
            else f"outside fights: {', '.join(r.purposes) or 'story only'}"
        )
        return f"| {name} | {uses} | | | | | {'; '.join(look_at(r)) or '-'} |"
    n = max(1, r.found.allowed)
    share = f"{r.found.better / n:.0%} / {r.found.even / n:.0%} / {r.found.worse / n:.0%}"
    wins = " | ".join(f"{r.without[f]:.0%} to {r.with_it[f]:.0%}" for f in choice.SHOWN)
    adds = f"{r.adds:+.2f} ± {2 * r.error:.2f}"
    return f"| {name} | {share} | {r.best_when or '-'} | {wins} | {adds} | {'; '.join(look_at(r)) or '-'} |"


def report(results: Sequence[Result]) -> str:
    kinds = Counter(r.kind for r in results if not r.was)
    lines = [
        "# Skill lab",
        "",
        f"{sum(kinds.values())} skills, rules {bench._version()}: "
        + ", ".join(f"{n} {k}" for k, n in kinds.items()),
        "",
        "| Skill | Best, close, worse | Best when | Wins, 1 elite | Wins, 2 elites | Adds | Look at |",
        "|---|---|---|---|---|---|---|",
        *(_row(r) for r in results),
        "",
        "Best, close and worse: the share of the moments it could be used in where it was surely better than "
        "every other move, too close to tell, or surely worse. Wins: without the skill, then with it. Adds: "
        "what it adds to a fight, where 1 is a whole HP bar, with its margin.",
    ]
    if cases := [r for r in results if r.checked.cases]:
        lines += ["", "Prerequisite cases, excluded from ordinary use counts and win rates", ""]
        for r in cases:
            count = r.checked.companion_effects
            part = f", {count} with a companion effect" if count else ""
            lines.append(f"- {r.name} · {r.checked.prepared}/{r.checked.cases} accepted{part}")
    if stories := [r for r in results if r.checked.story]:
        lines += ["", "Story effects need a narrative check outside the combat comparison", ""]
        lines += [f"- {r.name} · {', '.join(r.checked.story)}" for r in stories]
    if wordless := [e for d in _DRAFTS for e in d.wordless]:
        lines += ["", f"The game needs a `says` in the params of: {', '.join(wordless)}."]
    if any(r.plan for r in results):
        lines += ["", "How each was played (its hand, then the plan found):", ""]
        lines += [
            f"- {r.name}{' (now)' if r.was else ''}: {', '.join(r.hand.skills)}. {r.plan}."
            for r in results
            if r.plan
        ]
    return "\n".join(lines) + "\n"


def world_at(ref: str, folder: Path) -> Path:
    """`world/` as it stands at a commit, in a folder of its own."""
    packed = subprocess.run(["git", "archive", ref, "world"], cwd=bench.ROOT, check=True, capture_output=True)
    with tarfile.open(fileobj=BytesIO(packed.stdout)) as tar:
        tar.extractall(folder, filter="data")
    return folder / "world"


def _as_it_works(data: GameData, skill: Skill) -> tuple[object, ...]:
    """All of a skill that is a rule: its row but for the words, and its effects' rows."""
    row = skill.model_dump(exclude={"name", "blurb", "fx"})
    return row, data.ally_skills.skills.get(skill.id), *(data.effect_of(e) for e in skill.effects)


def changed(now: GameData, before: GameData) -> tuple[list[str], set[str]]:
    """The skills whose rules differ, and those of them that are not new."""
    old = {s.id: _as_it_works(before, s) for s in before.skills_on(True)}
    differ = [s.id for s in now.skills_on(True) if old.get(s.id) != _as_it_works(now, s)]
    return differ, {s for s in differ if s in old}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("skills", nargs="*", help="skill ids")
    parser.add_argument("--affinity", action="append", default=[], help="every fight skill it has (Tier 1)")
    parser.add_argument("--changed", nargs="?", const="origin/main", help="what differs from this commit")
    parser.add_argument("--draft", type=Path, help="a YAML file of rows to add or replace")
    parser.add_argument("--all", action="store_true", help="every skill a character can meet")
    parser.add_argument("--quick", action="store_true", help="only the checks; no fights are compared")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--out", type=Path, help="write the report here too")
    return parser.parse_args(argv)


def jobs_for(args: argparse.Namespace) -> list[Job]:
    data = _RULES[False].data
    ids, old = list(args.skills), set()
    if args.draft is not None:
        ids = ids or list(_DRAFTS[-1].skills)
        old = set(_DRAFTS[-1].replaced)
    if args.changed is not None:
        found, old = changed(data, _RULES[True].data)
        ids += found
    ids += [
        s.id
        for s in same.can_meet(data)
        if args.all or (s.affinity in args.affinity and s.tier == 1 and s.form in FIGHT_FORMS)
    ]
    known = {s.id for s in data.skills_on(True)}
    if missing := [s for s in ids if s not in known]:
        raise SystemExit(f"no such skill: {', '.join(missing)}")
    return [
        Job(s, was, args.quick)
        for s in dict.fromkeys(ids)
        for was in ((True, False) if s in old else (False,))
    ]


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:
        old = world_at(args.changed, Path(folder)) if args.changed is not None else None
        set_up(args.draft, old)
        todo = jobs_for(args)
        if not todo:
            print("No skill to test.")
            return
        results = []
        with ProcessPoolExecutor(
            min(args.jobs, len(todo)), initializer=set_up, initargs=(args.draft, old)
        ) as pool:
            for n, result in enumerate(pool.map(test, todo, chunksize=8 if args.quick else 1), 1):
                results.append(result)
                if not args.quick:
                    print(f"{n} of {len(todo)}: {result.name}", file=sys.stderr)
    text = report(results)
    sys.stdout.write(text)
    if args.out is not None:
        args.out.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
