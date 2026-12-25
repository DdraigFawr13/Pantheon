"""The narrator's voice, read from the `adventure-narration` skill (D-235, MV.S1).

The skill is the voice's one home (SRC-01): the prompt, the reminder and the gods' lines all come from its
files, so whoever narrates reads the same words. A part that is missing stops the step with an error.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

SKILL = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "adventure-narration"
_SCENE_RULES = "In every scene"
_GODS = "How the gods talk"
_LINE = re.compile(r"\A\*\*In one sentence:\*\* (.+)\n\n")
_GOD = re.compile(r"^- \*\*(.+?):\*\* (.+)$", re.MULTILINE)
# In `prompts/narrator.md`: where the voice goes, and the parts of the voice it replaces.
_SLOT = "{{voice}}\n"
_OLD = re.compile(r"^\{\{#old_voice\}\}\n(.*?)^\{\{/old_voice\}\}\n", re.MULTILINE | re.DOTALL)


class VoiceError(ValueError):
    """The voice is switched on and a part of it cannot be read."""


@dataclass(frozen=True)
class Voice:
    line: str  # The voice in one sentence, for the reminder at the end of each turn's message.
    text: str  # The voice and its samples, for the prompt.
    scene_rules: str  # What this game adds: choices, odds, the Ledger, length.
    gods: Mapping[str, str]  # How each god talks, by name.


def load_voice(folder: Path = SKILL) -> Voice:
    """The voice from the skill's files, or a `VoiceError` that names what is missing."""
    voice, game = _read(folder / "voice.md"), _read(folder / "pantheon.md")
    found = _LINE.match(voice)
    if found is None or not (text := voice[found.end() :].strip()):
        raise VoiceError("voice.md must open with its **In one sentence:** line, and the voice after it.")
    gods = dict(_GOD.findall(_section(game, _GODS)))
    if not gods:
        raise VoiceError(f"pantheon.md names no god under '{_GODS}'.")
    return Voice(found[1].strip().rstrip("."), text, _section(game, _SCENE_RULES), gods)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise VoiceError(f"The narrator's voice cannot be read: {path.name} ({exc}).") from exc


def _section(text: str, heading: str) -> str:
    found = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if found is None or not found[1].strip():
        raise VoiceError(f"pantheon.md has no '{heading}' section.")
    return found[1].strip()


def fill(template: str, voice: Voice | None) -> str:
    """The prompt with the skill's voice in it, or with today's when `voice` is None."""
    if voice is None:
        return _OLD.sub(r"\1", template.replace(_SLOT, ""))
    told = f"{voice.text}\n\nIn every scene, whatever its mood:\n\n{voice.scene_rules}\n"
    return _OLD.sub("", template).replace(_SLOT, told)


def gods_line(voice: Voice | None, material: Iterable[str]) -> str:
    """How each god named in this turn's `material` talks. Empty when none is, or with today's voice."""
    if voice is None:
        return ""
    read = "\n".join(material)
    here = [
        f"{god}: {how}"
        for god, how in voice.gods.items()
        if re.search(rf"\b(?:{re.escape(god)}|{re.escape(_id(god))})\b", read)
    ]
    return f"[How they talk, if they speak in this scene. {' '.join(here)}]" if here else ""


def _id(god: str) -> str:
    """The god's id in the data, as a Vessel's role gives it (`vessel:maru_ghen`)."""
    return god.lower().replace("-", "_")
