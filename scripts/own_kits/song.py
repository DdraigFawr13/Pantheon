"""Song's two paths: verses that must differ, and a note you hold (MP3.S9, D-199)."""

from __future__ import annotations

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine.timeline import Simulation


def _held(sim: Simulation, count: str) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get(count, 0)


def _sings(sim: Simulation, stat: str) -> list[Move]:
    """Resounding Chorus on a crowd, Sing the Chorus where it fells the foe, else a note not sung last."""
    fight, need, verses = sim.state.fight, first(sim).hits_left, _held(sim, "verse")
    assert fight is not None
    last = fight.own_words.get("last_song")
    return [
        *([hit(sim, stat, "resounding_chorus")] if len(fight.reachable) > 1 and verses >= 2 else []),
        *([hit(sim, stat, "bring_it_home")] if 1 < need <= 1 + verses else []),
        hit(sim, stat, "right_note" if last == "cracking_note" else "cracking_note"),
    ]


def _verses(sim: Simulation, stat: str, mode: str) -> list[Move]:
    ward = guard(stat, "steady_note")
    if mode == "defend":
        return [ward]
    return [*([ward] if mode == "fight" and heavy(sim) else []), *_sings(sim, stat)]


def _holds(sim: Simulation, stat: str) -> list[Move]:
    """With a note held: Let It Ring where it fells the foe and a plain hit would not, else a plain attack."""
    fight, need = sim.state.fight, first(sim).hits_left
    assert fight is not None
    if not fight.own.get("holding"):
        return []
    plain: Move = {"move": "attack", "stat": stat, "target": first(sim).id}
    return [hit(sim, stat, "let_it_ring")] if 1 < need <= 1 + _held(sim, "note") else [plain]


def _note(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """A note is started on guard against a heavy blow, or at once; a held one is kept by a plain guard."""
    fight = sim.state.fight
    assert fight is not None
    holding = fight.own.get("holding")
    ward: Move = {"move": "guard", "stat": stat} if holding else guard(stat, "hold_the_note")
    if mode == "defend":
        return [ward]
    starts = not holding and (first(sim).hits_left > 1 or len(fight.standing) > 1)
    return [
        *([ward] if starts or (mode == "fight" and heavy(sim)) else []),
        *_holds(sim, stat),
        hit(sim, stat, "cracking_note"),
    ]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The verses' chorus once it pays, which ends the note, and the note's kit until then."""
    fight, need, verses = sim.state.fight, first(sim).hits_left, _held(sim, "verse")
    assert fight is not None
    if mode == "defend":
        return _note(sim, stat, mode)
    crowd = len(fight.reachable) > 1 and verses >= 2
    chorus = [hit(sim, stat, "resounding_chorus")] if crowd else []
    chorus += [hit(sim, stat, "bring_it_home")] if 1 < need <= 1 + verses else []
    moves = _note(sim, stat, mode)
    ward = 1 if moves[0]["move"] == "guard" else 0
    return [*moves[:ward], *chorus, *moves[ward:]]


_VERSE = ("cracking_note", "right_note", "steady_note", "bring_it_home", "resounding_chorus")
_NOTE = ("cracking_note", "hold_the_note", "let_it_ring")
_ALL = (*_NOTE, "bring_it_home", "resounding_chorus")
_SAYS = (
    "Hold the Note, plain attacks while it is held, and Resounding Chorus on a crowd at 2 verses, Sing the "
    "Chorus or Let It Ring where it fells the foe; a guard for a heavy blow"
)
# A held note heals each turn, on guard too, so its sustain passes the bar.
KITS = (
    Kit("Verses that differ", "song", _VERSE, _verses,
        "Shatter Note and Piercing Note by turns, Resounding Chorus on a crowd at 2 verses, Sing the Chorus "
        "where it fells the foe, and Steady Note for a heavy blow", stat="presence", path=True),
    Kit("A note you hold", "song", _NOTE, _note,
        "Hold the Note, then plain attacks, and plain guards for a heavy blow; Let It Ring where it fells "
        "the foe", stat="presence", path=True, point=("sustain",)),
    Kit("Verses and a held note", "song", _ALL, _both, _SAYS, stat="presence", path=True,
        point=("sustain",)),
    Kit("Verses and a held note, apart", "song", _ALL, _both, _SAYS + "; the paths never meet",
        stat="presence", aside=True, apart="Verses and a held note"),
)  # fmt: skip
