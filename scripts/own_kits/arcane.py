"""Arcane's paths: spells in a row, and mana poured into one attack (MF15.S3, D-247)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit

from pantheon.engine import answers
from pantheon.engine.own.arcane import FREE, SECOND, SHIELD, THROUGH, TWO, WAITS
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]

_KEEP = 8  # Mana held back for the next spell when more is poured into this one.


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _power(sim: Simulation) -> int:
    return _fight(sim).counts.get("power", 0)


def _calm(sim: Simulation) -> bool:
    """Whether no foe is about to attack."""
    return all(f.intent == "guard" for f in _fight(sim).reachable)


def _plain(stat: str) -> Move:
    return {"move": "guard", "stat": stat}


def _shut(sim: Simulation, mode: str) -> bool:
    return mode == "fight" and heavy(sim)


def _today(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The ward for a heavy attack, and ahead of time while no foe attacks."""
    ward, bolt = guard(stat, "arcane_ward"), hit(sim, stat, "arcane_bolt")
    if mode == "defend":
        return [ward]
    waits = _fight(sim).own.get(WAITS)
    early = _calm(sim) and mode == "fight" and not waits
    return [*([ward] if early or (_shut(sim, mode) and not waits) else []), bolt]


def _late(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """The ward only once a heavy attack shows, as any other ward."""
    ward = [guard(stat, "arcane_ward")]
    if mode == "defend":
        return ward
    return [*(ward if _shut(sim, mode) else []), hit(sim, stat, "arcane_bolt")]


def _row(release: bool = True, only: str = "arcane_bolt", draw: bool = False) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        gather, need, power = guard(stat, "gather_power"), first(sim).hits_left, _power(sim)
        low = draw and sim.state.mana * 2 < sim.state.max_mana
        block = [*([guard(stat, "draw_in_mana")] if low else []), gather, _plain(stat)]
        if mode == "defend":
            return block
        found = block if _shut(sim, mode) else [gather] if not power and need >= 3 else []
        if release and power and need >= 2 and (power + 1 >= need or power == 3):
            found = [*found, hit(sim, stat, "release_power")]
        return [*found, hit(sim, stat, only)]

    return moves


def _poured(sim: Simulation, stat: str, skill: str, blind: bool = False) -> list[Move]:
    """The attack with as much mana as the foe has hits for, or all there is."""
    want = 3 if blind else first(sim).hits_left - 1
    most = max(0, min(3, want, (sim.state.mana - _KEEP) // 6))
    bare = hit(sim, stat, skill)
    return [*({**bare, "choice": f"pour_{n}"} for n in range(most, 0, -1)), bare]


def _pour(shield: bool = True, storm: bool = True, pours: bool = True, blind: bool = False) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        up = _fight(sim).own.get(SHIELD)
        block = [*([guard(stat, "mana_shield")] if shield and not up else []), _plain(stat)]
        if mode == "defend":
            return block
        found = block if _shut(sim, mode) else []
        if storm and len(_fight(sim).reachable) > 1 and sim.state.mana >= _KEEP + 8 + 6:
            found = [*found, {**hit(sim, stat, "arcane_storm"), "choice": "pour_1"}]
        last = _poured(sim, stat, "arcane_bolt", blind) if pours else [hit(sim, stat, "arcane_bolt")]
        return [*found, *last]

    return moves


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    up, need, power = _fight(sim).own.get(SHIELD), first(sim).hits_left, _power(sim)
    block = [guard(stat, "gather_power" if up else "mana_shield"), _plain(stat)]
    if mode == "defend":
        return block
    found = block if _shut(sim, mode) else []
    if len(_fight(sim).reachable) > 1 and sim.state.mana >= _KEEP + 8 + 6:
        found = [*found, {**hit(sim, stat, "arcane_storm"), "choice": "pour_1"}]
    if power and need >= 2 and (power + 1 >= need or power == 3):
        found = [*found, hit(sim, stat, "release_power")]
    return [*found, *_poured(sim, stat, "arcane_bolt")]


def _with(skill: str, when: Callable[[Simulation], bool], rest: Policy = _today) -> Policy:
    """An attack skill whenever it is ready and has something to do, then the rest."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        held = answers.asked(sim.state)
        if held is not None:
            from pantheon.engine import own
            from pantheon.engine.traits import skill_data

            row = skill_data(sim.state, sim.rules.data, held.skill)
            choice = own.asks(sim.state, sim.rules.data, row, held.target)[0]
            move = {"move": "attack", "stat": stat, "target": held.target, "skill": held.skill}
            return [{**move, "choice": choice}]
        found = rest(sim, stat, mode)
        busy = found[0]["move"] == "guard"
        return [*([hit(sim, stat, skill)] if mode != "defend" and not busy and when(sim) else []), *found]

    return moves


def _blocking(skill: str, when: Callable[[Simulation], bool], rest: Policy = _today) -> Policy:
    """A skill that also blocks, in place of the ward."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = rest(sim, stat, mode)
        shut = found[0]["move"] == "guard"
        return [*([guard(stat, skill)] if shut and when(sim) else []), *found]

    return moves


def _shape(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """A second foe if there is one, through a block if that is what waits, or else no mana."""
    found, many = _today(sim, stat, mode), len(_fight(sim).reachable) > 1
    shape = SECOND if many else THROUGH if first(sim).intent == "guard" else FREE
    ready = found[0]["move"] == "guard" and mode != "offense"
    return [*([{**guard(stat, "shape_a_spell"), "choice": shape}] if ready else []), *found]


def _step(sim: Simulation, stat: str, mode: str) -> list[Move]:
    found = _today(sim, stat, mode)
    away: Move = {"move": "flee", "stat": stat, "skill": "mana_step"}
    return [*([away] if found[0]["move"] == "guard" else []), *found]


def _two(sim: Simulation, stat: str, mode: str) -> list[Move]:
    found = _row()(sim, stat, mode)
    if _fight(sim).own.get(TWO) == _fight(sim).exchange:
        bolt, gather = hit(sim, stat, "arcane_bolt"), guard(stat, "gather_power")
        return [gather, bolt] if _fight(sim).extra_move or mode == "defend" else [bolt, gather]
    return [*([guard(stat, "two_spells_at_once")] if found[0]["move"] == "guard" else []), *found]


def _tough(sim: Simulation) -> bool:
    return first(sim).hits_left > 1


def _dry(sim: Simulation) -> bool:
    return sim.state.mana * 3 < sim.state.max_mana * 2


def _left(sim: Simulation) -> bool:
    foe = first(sim)
    return _tough(sim) and any(foe.conditions.get(m) for m in foe.left_by)


def _one(name: str, skill: str, policy: Policy, says: str, *more: str) -> Kit:
    return Kit(name, "arcane", (*_PLAIN, skill, *more), policy, f"{says}, then as Arcane today", aside=True)


def _joined(name: str, skill: str, policy: Policy, says: str, base: tuple[str, ...], without: str) -> Kit:
    return Kit(name, "arcane", (*base, skill), policy, says, without=without, path=True)


_PLAIN = ("arcane_bolt", "arcane_ward")
_ROWS, _POURS = ("gather_power", "release_power"), ("mana_shield", "arcane_storm")
_GATHER = "Gather Power to begin on a tough foe and for a heavy attack"
_FILLS = "Arcane Bolt with as much mana as the foe has hits for"
KITS: tuple[Kit, ...] = (
    Kit("Arcane today", "arcane", _PLAIN, _today,
        "Arcane Bolt over and over, and Arcane Ward for a heavy attack or while no foe attacks", today=True),
    Kit("Arcane Ward, only when needed", "arcane", _PLAIN, _late,
        "Arcane Bolt over and over, and Arcane Ward once a heavy attack shows", aside=True),
    Kit("Spells in a row", "arcane", ("arcane_bolt", *_ROWS), _row(),
        f"{_GATHER}, Release Power when it finishes the foe or at 3 power, or else Arcane Bolt", path=True),
    Kit("Spells in a row, Common", "arcane", ("arcane_bolt", "gather_power"), _row(release=False),
        f"{_GATHER}, and Arcane Bolt", path=True),
    Kit("Mana you pour in", "arcane", ("arcane_bolt", *_POURS), _pour(),
        f"Arcane Storm with 6 mana into a crowd, {_FILLS}, and Mana Shield or a plain block for a heavy "
        "attack", path=True),
    Kit("Mana you pour in, Common", "arcane", ("arcane_bolt", "mana_shield"), _pour(storm=False),
        f"{_FILLS}, and Mana Shield or a plain block for a heavy attack", path=True),
    Kit("Mana you pour in, never", "arcane", ("arcane_bolt", *_POURS), _pour(storm=False, pours=False),
        "The same with no mana poured in", aside=True),
    Kit("Mana you pour in, all of it each time", "arcane", ("arcane_bolt", *_POURS), _pour(blind=True),
        "As much mana as there is in every Arcane Bolt", aside=True),
    Kit("Spells in a row and mana you pour in", "arcane", ("arcane_bolt", *_ROWS, *_POURS), _both,
        "Both of the above", path=True),
    Kit("Spells in a row and mana you pour in, apart", "arcane", ("arcane_bolt", *_ROWS, *_POURS), _both,
        "The same; the paths never meet", aside=True, apart="Spells in a row and mana you pour in"),
    _one("Mana Blade", "mana_blade", _with("mana_blade", _dry), "Mana Blade under two thirds of the mana"),
    _one("Draw In Mana", "draw_in_mana", _blocking("draw_in_mana", _dry), "Draw In Mana as the block"),
    _one("Mana Step", "mana_step", _step, "Mana Step as the block"),
    _one("Shape a Spell", "shape_a_spell", _shape, "Shape a Spell as the block"),
    _one("Burst Magic", "burst_magic", _with("burst_magic", _left, _with("drain_magic", _tough)),
         "Drain Magic, then Burst Magic", "drain_magic"),
    _one("Arcane Beam", "arcane_beam", _with("arcane_beam", _tough), "Arcane Beam on a tough foe"),
    _one("Drain Magic", "drain_magic", _with("drain_magic", _tough), "Drain Magic on a tough foe"),
    _one("Seeking Bolt", "seeking_bolt", _with("seeking_bolt", _tough), "Seeking Bolt on a tough foe"),
    _joined("Spells in a row with Spellfire", "spellfire", _with("spellfire", _tough, _row()),
            "Spellfire on a tough foe, then as Spells in a row", ("arcane_bolt", *_ROWS), "Spells in a row"),
    _joined("Spells in a row with Charged Blade", "charged_blade", _with("charged_blade", _tough, _row()),
            "Charged Blade on a tough foe, then as Spells in a row", ("arcane_bolt", *_ROWS),
            "Spells in a row"),
    _joined("Spells in a row with Cool Head", "cool_head", _blocking("cool_head", _tough, _row()),
            "Cool Head as the block, then as Spells in a row", ("arcane_bolt", *_ROWS), "Spells in a row"),
    _joined("Spells in a row with Two Spells at Once", "two_spells_at_once", _two,
            "Two Spells at Once as the block, then as Spells in a row", ("arcane_bolt", *_ROWS),
            "Spells in a row"),
    _joined("Mana you pour in with Blood for Mana", "blood_for_mana",
            _blocking("blood_for_mana", _dry, _pour()),
            "Blood for Mana as the block under two thirds of the mana, then as Mana you pour in",
            ("arcane_bolt", *_POURS), "Mana you pour in"),
)  # fmt: skip
