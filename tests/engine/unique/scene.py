"""A fight of somebody with a unique Talent, for the tests of its parts (D-261)."""

from collections.abc import Sequence
from typing import Any

from pantheon.engine.state import Foe
from pantheon.engine.timeline import Simulation
from pantheon.engine.unique import changes, kept
from tests.engine.test_magic import HOUND, fight, move, of
from tests.engine.test_talent_moves_d197 import _skill, held, refused
from tests.engine.test_talent_ways_d257 import now

BOLT, FROST = _skill("flame", "bolt"), _skill("frost", "bolt")
WARD, MEND = _skill("frost", "ward"), _skill("tide", "mend")
HIT_AT = {"move": "attack", "target": "f1"}
GUARD = {"move": "guard"}
TALENT = "unique_{}_{}_flame1"
SENSE = {"move": "study", "target": "f1"}


def scene(
    moment: str = "merciful",
    change: str = "ember",
    *skills: str,
    foes: int = 3,
    does: str | Sequence[str] = "strike",
    threat: str = "standard",
    hits: int = 30,
) -> Simulation:
    """So many foes with plenty of HP, each about to do this. `merciful` comes only when a foe gives up."""
    each = [does] * foes if isinstance(does, str) else does
    names = ("Ash Hound", "Grey Wolf", "Old Boar", "Red Fox")
    rows = tuple({**HOUND, "name": names[n], "threat": threat} for n in range(foes))
    sim = fight(held(TALENT.format(moment, change), *skills), *each, foes=rows)
    for foe in now(sim).foes:
        foe.hits_left = hits
    return sim


def plan(sim: Simulation, *does: str) -> None:
    """What each foe is about to do, whatever it had in mind."""
    for foe, intent in zip(now(sim).foes, does, strict=False):
        foe.intent = intent


def brings(sim: Simulation, change: str) -> bool:
    """The change comes, as after a turn whose moment came."""
    return changes.comes(sim, change)


def say(sim: Simulation, words: str, **move_: Any) -> dict[str, Any]:
    """A move with these words for the Talent."""
    return move(sim, **move_, talent_says={sim.state.talents[0].id: words})


def no(sim: Simulation, words: str, **move_: Any) -> str:
    return refused(sim, **move_, talent_says={sim.state.talents[0].id: words})


def lost(done: dict[str, Any]) -> int:
    """The HP the character lost in this move's turn."""
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "damage")


def healed(done: dict[str, Any]) -> int:
    return sum(p["amount"] for p in of(done["events"], "effect_applied") if p["kind"] == "heal")


def took(done: dict[str, Any], foe: str = "f1", *, ours: bool = False) -> int:
    """The HP this foe lost, or only what the Talent took."""
    rows = [p for p in of(done["events"], "foe_hit") if p["foe"] == foe]
    return sum(p["damage"] for p in rows if not ours or p.get("source") == kept.SOURCE)


def came(done: dict[str, Any]) -> list[str]:
    return [p["text"] for p in of(done["events"], "unique_came")]


def foe(sim: Simulation, foe_id: str = "f1") -> Foe:
    return next(f for f in now(sim).foes if f.id == foe_id)


def wound(sim: Simulation, amount: int) -> None:
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "test", "reason": "test"})


def hit(sim: Simulation) -> int:
    """What one hit takes, with `even_hits`."""
    return foe(sim).hit_hp
