"""Can the judge be trusted? Two written transcripts of one scene, one with planted faults and one clean
(OPS-06, D-162 J4). The judge reads both first, without being told which is which.

`<suite>/calibration/planted.md` and `clean.md` hold the questions as front matter and then the scene, in the
shape `pantheon eval judge` prints. `key.yaml` names the turn of each planted fault; the judge never sees it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import TypeAdapter, ValidationError

from pantheon.evals.scenario import Answer, Ask, ScenarioError, read_answers, usable
from pantheon.world.yamlio import read_yaml

PLANTED, CLEAN = "planted", "clean"
_TURN = re.compile(r"^## Turn (\d+)$", re.M)
_ASKS = TypeAdapter(tuple[Ask, ...])
_KEY = TypeAdapter(dict[str, int])


@dataclass(frozen=True)
class Transcript:
    asks: tuple[Ask, ...]
    body: str

    @property
    def turns(self) -> dict[int, str]:
        parts = _TURN.split(self.body)
        return {int(n): text for n, text in zip(parts[1::2], parts[2::2], strict=True)}


@dataclass(frozen=True)
class Judge:
    """Whether the judge's answers may be believed, and what the two transcripts showed."""

    reliable: bool
    detail: str


def load_transcript(suite: Path, name: str) -> Transcript:
    path = suite / "calibration" / f"{name}.md"
    try:
        _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
        return Transcript(_ASKS.validate_python(read_yaml(head)["asks"]), body.strip())
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        raise ScenarioError(f"{path}: {exc}") from exc


def judge_of(suite: Path, answers: Path) -> Judge:
    """Reliable only when every planted fault was found in its own turn and nothing was "found" in the clean
    scene. Anything missing or unusable is not reliable."""
    try:
        planted, clean = load_transcript(suite, PLANTED), load_transcript(suite, CLEAN)
        key = _KEY.validate_python(read_yaml((suite / "calibration" / "key.yaml").read_text("utf-8")))
    except (OSError, ScenarioError, ValidationError, yaml.YAMLError):
        return Judge(False, "the calibration transcripts are missing or do not load")
    given: dict[str, dict[str, Answer]] = {}
    for name, transcript in ((PLANTED, planted), (CLEAN, clean)):
        found = read_answers(answers / f"{name}.json")
        if not usable(found, transcript.asks, transcript.turns):
            return Judge(False, f"no usable answers on the {name} transcript")
        given[name] = {a.ask: a for a in found or ()}
    right = sum(given[PLANTED][ask].turn == turn for ask, turn in key.items())
    wrong = [a for a in given[PLANTED].values() if a.answer == "yes" and a.ask not in key]
    wrong += [a for a in given[CLEAN].values() if a.answer == "yes"]
    detail = f"{right} of {len(key)} planted faults found, {len(wrong)} false ones"
    return Judge(bool(key) and right == len(key) and not wrong, detail)
