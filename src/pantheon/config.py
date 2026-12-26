"""Settings from config.toml and the environment (OPS-02). No model identifier lives in code."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pantheon.engine.state import VIOLENCE_LEVELS

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(ValueError):
    """A setting in config.toml that the game does not know."""


@dataclass(frozen=True)
class Config:
    world_dir: Path = ROOT / "world"
    data_dir: Path = ROOT / "data"
    seed: int = 0
    narrator_model: str = ""
    base_url: str = ""
    think: bool = True
    recent_turns: int = 6
    max_tool_rounds: int = 6
    max_tool_retries: int = 2
    scenes_per_chapter: int = 10  # M3 (D-086): a chapter summary every this many scenes.
    max_input_tokens_per_turn: int = 20_000  # MEM-04; S3 trims to it.
    violence: str = "moderate"
    permadeath: bool = False
    adventure_voice: bool = False  # The narration skill's voice; a run's own choice beats it (D-235).
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "pantheon.db"


def load_env_file(path: Path) -> None:
    """Copy KEY=value lines from a .env file into the environment. A real environment variable wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and not key.lstrip().startswith("#") and value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_config(path: Path | None = None) -> Config:
    """Read config.toml (or the given file); fall back to defaults when it is absent."""
    load_env_file(ROOT / ".env")
    path = path or Path(os.environ.get("PANTHEON_CONFIG", ROOT / "config.toml"))
    raw: dict[str, Any] = {}
    if path.exists():
        with path.open("rb") as f:
            raw = tomllib.load(f)
    paths = raw.get("paths", {})
    gameplay = raw.get("gameplay", {})
    models = raw.get("models", {})
    violence = str(gameplay.get("violence", "moderate"))
    if violence not in VIOLENCE_LEVELS:
        raise ConfigError(
            f"violence in {path.name} is {violence!r}; use one of {', '.join(VIOLENCE_LEVELS)}."
        )
    adventure_voice = gameplay.get("adventure_voice", False)
    if not isinstance(adventure_voice, bool):
        raise ConfigError(f"adventure_voice in {path.name} is {adventure_voice!r}; use true or false.")
    budget = raw.get("budget", {})
    return Config(
        world_dir=ROOT / paths.get("world_dir", "world"),
        data_dir=ROOT / paths.get("data_dir", "data"),
        seed=int(gameplay.get("seed", 0)),
        narrator_model=str(models.get("narrator", "")),
        base_url=str(models.get("base_url", "")),
        think=bool(models.get("think", True)),
        recent_turns=int(budget.get("recent_turns_verbatim", 6)),
        max_tool_rounds=int(budget.get("max_tool_rounds", 6)),
        max_tool_retries=int(budget.get("max_tool_retries", 2)),
        scenes_per_chapter=int(budget.get("scenes_per_chapter", 10)),
        max_input_tokens_per_turn=int(budget.get("max_input_tokens_per_turn", 20_000)),
        violence=violence,
        permadeath=bool(gameplay.get("permadeath", False)),
        adventure_voice=adventure_voice,
        raw=raw,
    )
