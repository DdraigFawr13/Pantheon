"""D-286. A single optional speciality with two narrow uses and a fixed rank."""

from typing import Any

from pantheon.engine.checks import whole
from pantheon.engine.state import GameState
from pantheon.world.schemas import GameData, HeritageFeat

SPECIALITY_BONUS = 5  # One ordinary speciality rank (D-105).


def available(state: GameState, data: GameData) -> HeritageFeat | None:
    feat = next((p.feat for p in data.peoples if p.id == state.people), None)
    # A player could already have invented a skill with this exact id in an older campaign.
    return feat if feat and feat.id not in state.invented else None


def matches(state: GameState, data: GameData, skill: str) -> bool:
    if not skill.startswith("heritage_"):
        return False
    feat = available(state, data)
    return feat is not None and skill == feat.id


def view(state: GameState, data: GameData) -> dict[str, Any] | None:
    feat = available(state, data)
    if not feat:
        return None
    alternative = data.speciality_of(feat.alternative)
    assert alternative is not None
    return {
        "id": feat.id,
        "name": feat.name,
        "uses": feat.uses,
        "earned": bool(state.specialities.get(feat.id)),
        "progress": state.skill_progress.get(feat.id, 0),
        "required": data.rewards.training.points_per_rank,
        "d20_bonus": whole(SPECIALITY_BONUS),
        "alternative": alternative.name,
        "alternative_use": alternative.covers,
        "alternative_category": alternative.category,
        "alternative_id": alternative.id,
    }


def preview(feat: HeritageFeat) -> str:
    """Public creation and Codex text. No character or earned benefit is assumed."""
    return f"{feat.name} · optional training. " + " ".join(feat.uses.values())
