"""How each god talks, read from `prompts/gods.md` and told in a turn with that god in it (D-235).

The voice of the telling itself is in `prompts/narrator.md`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from functools import cache
from pathlib import Path

_GODS = Path(__file__).resolve().parents[3] / "prompts" / "gods.md"
_GOD = re.compile(r"^- \*\*(.+?):\*\* (.+)$", re.MULTILINE)


@cache
def gods() -> Mapping[str, str]:
    """How each god talks, by name."""
    return dict(_GOD.findall(_GODS.read_text(encoding="utf-8")))


def gods_line(material: Iterable[str]) -> str:
    """How each god named in this turn's `material` talks. Empty when none is."""
    read = "\n".join(material)
    here = [
        f"{god}: {how}"
        for god, how in gods().items()
        if re.search(rf"\b(?:{re.escape(god)}|{re.escape(_id(god))})\b", read)
    ]
    return f"[How they talk, if they speak in this scene. {' '.join(here)}]" if here else ""


def _id(god: str) -> str:
    """The god's id in the data, as a Vessel's role gives it (`vessel:maru_ghen`)."""
    return god.lower().replace("-", "_")
