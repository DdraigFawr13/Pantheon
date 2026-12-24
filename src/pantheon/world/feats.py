"""Hidden titles from `world/feats/*.yaml` (MF.S1, D-163).

The files are kept from the owner like sealed canon and arcs (WLD-04, D-135 (1)): the owner learns only how
many there are. The loader holds them to the bonus ceiling and checks that each `when` reads known facts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from pathlib import Path

import yaml
from pydantic import TypeAdapter, ValidationError

from pantheon.world.gates import GateError, parse
from pantheon.world.schemas import GameData, Title
from pantheon.world.yamlio import read_yaml

# The ceiling (owner, round questions-titles-1): one hidden title at most helps any one stat or kind of check.
STAT_BONUS, CHECK_BONUS = 2, 5
RARE_STAT_BONUS, RARE_CHECK_BONUS = 4, 10

FACTS = {  # What `engine/deeds.view` offers besides `event.<field>`.
    "fight": {
        "foes", "above", "elites", "above_elites", "injuries", "ambush", "attacks", "damage", "low", "downed",
        "felled", "best_burst", "skills", "turns",
    },
    "deeds": {"offers_refused", "reckoned"},
    "state": {"tier", "hp_percent", "mana_percent", "stamina_percent", "downed", "armed"},
}  # fmt: skip
_ROWS = TypeAdapter(tuple[Title, ...])


class FeatError(ValueError):
    """A hidden titles file does not load or does not fit canon."""


def load_feats(folder: Path, data: GameData) -> tuple[Title, ...]:
    """Every `*.yaml` in `folder`, each a list of titles; raise FeatError naming every problem."""
    titles: list[Title] = []
    for path in sorted(folder.glob("*.yaml")):
        try:
            titles += _ROWS.validate_python(read_yaml(path.read_text(encoding="utf-8")))
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise FeatError(f"{path}: {exc}") from exc
    problems = feat_problems(tuple(titles), data)
    if problems:
        raise FeatError(f"{folder}: " + "; ".join(problems))
    return tuple(titles)


def feat_problems(titles: tuple[Title, ...], data: GameData) -> list[str]:
    ids = Counter([t.id for t in titles] + [t.id for t in data.titles])
    problems = [f"title {i}: id used twice" for i, n in ids.items() if n > 1]
    slots = Counter(s for t in titles for s in (t.stat, t.check_kind) if s)
    problems += [f"{s}: more than one hidden title helps it" for s, n in slots.items() if n > 1]
    kinds = {s.id for s in data.everyday_skills}
    for title in titles:
        problems += [f"title {title.id}: {p}" for p in _title_problems(title, kinds)]
    return problems


def _title_problems(title: Title, kinds: set[str]) -> list[str]:
    problems = []
    if not title.deed:
        problems.append("names no deed")
    if title.needs_witness:
        problems.append("the Ledger is the witness, so needs_witness is false")
    if title.stat is not None and title.check_kind is not None:
        problems.append("helps a stat or a kind of check, not both")
    if title.check_kind is not None and title.check_kind not in kinds:
        problems.append(f"unknown check category {title.check_kind}")
    stat, check = (RARE_STAT_BONUS, RARE_CHECK_BONUS) if title.rare else (STAT_BONUS, CHECK_BONUS)
    if title.stat_bonus != (stat if title.stat else 0) or title.check_bonus != (check if title.check_kind else 0):
        problems.append(f"a bonus is +{stat} to a stat or +{check} on a check, and needs its stat or kind")
    if title.rare and not (title.stat or title.check_kind):
        problems.append("a rare title carries a bonus")
    if not title.event or not title.when:
        return [*problems, "needs both event and when"]
    return [*problems, *when_problems(title.event, title.when)]


def when_problems(event: str, when: str, affinities: Collection[str] = ()) -> list[str]:
    """What is wrong with the condition of a hidden title or of a rarer ability's deed (D-208), which may also
    read `fight.cast.<affinity>`."""
    try:
        paths = parse(when).paths()
    except GateError as exc:
        return [f"when does not parse: {exc}"]
    problems = []
    for path in sorted(paths):
        head, _, rest = path.partition(".")
        cast = path.startswith("fight.cast.") and rest.removeprefix("cast.") in affinities
        if not (rest in FACTS.get(head, ()) or cast or (head == "event" and rest)):
            problems.append(f"when reads {path}, which no deed records")
        elif head == "fight" and event != "fight_ended":
            problems.append("only a title on fight_ended may read fight.<tally>")
    return problems
