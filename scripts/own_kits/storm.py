"""Storm's two paths: charge, and thunder follows (MP3.S3, D-199)."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit, step

from pantheon.engine.timeline import Simulation

Policy = Callable[[Simulation, str, str], list[Move]]


def _held(sim: Simulation) -> int:
    assert sim.state.fight is not None
    return sim.state.fight.counts.get("static", 0)


def _dodge(sim: Simulation, stat: str) -> Move:
    """Spark Dodge with a charge for each foe that attacks, the elite of these fights being one (MF16.S6b)."""
    assert sim.state.fight is not None
    coming = sum(f.intent in ("strike", "heavy") for f in sim.state.fight.standing)
    return {**step(sim, stat, "spark_dodge"), "choice": str(max(1, min(_held(sim), coming, 3)))}


def _charge(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Static Dart; for a heavy blow Spark Dodge while a charge is held, else Static Skin."""
    fight = sim.state.fight
    assert fight is not None
    skin = guard(stat, "static_skin")
    if mode == "defend":
        return [skin]
    dodge = [_dodge(sim, stat)] if _held(sim) else []
    danger = mode == "fight" and heavy(sim) and not fight.extra_move  # After a dodge nothing lands: strike.
    return [*([*dodge, skin] if danger else []), hit(sim, stat, "spark_bolt")]


def _thunder(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Rolling Thunder on a foe that needs more than a hit; Call Thunder for a heavy blow."""
    wards = [guard(stat, "call_thunder"), guard(stat, "static_skin")]
    if mode == "defend":
        return wards
    found = wards if mode == "fight" and heavy(sim) else []
    roll = [hit(sim, stat, "rolling_thunder")] if first(sim).hits_left > 1 else []
    return [*found, *roll, hit(sim, stat, "spark_bolt")]


def _both(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Spark Dodge for a heavy blow while a charge is held; else as Thunder."""
    fight = sim.state.fight
    assert fight is not None
    if mode == "fight" and heavy(sim) and _held(sim) and not fight.extra_move:
        return [_dodge(sim, stat), *_thunder(sim, stat, mode)]
    return _thunder(sim, stat, "offense" if fight.extra_move and mode == "fight" else mode)


def _building(policy: Policy) -> Policy:
    """Build Charge first, whenever it is ready and no heavy blow comes; then the policy."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        busy = mode == "defend" or fight.extra_move or _held(sim) > 2 or (mode == "fight" and heavy(sim))
        return [*([] if busy else [step(sim, stat, "static_coat")]), *policy(sim, stat, mode)]

    return moves


def _with_rod(policy: Policy) -> Policy:
    """The rod whenever none stands, then the policy."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        rod = [] if fight.body or fight.extra_move else [guard(stat, "lightning_rod")]
        return [*rod, *policy(sim, stat, mode)]

    return moves


def _plain(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Storm as it was: Static Dart, and Static Skin for a heavy blow."""
    skin = guard(stat, "static_skin")
    if mode == "defend":
        return [skin]
    return [*([skin] if mode == "fight" and heavy(sim) else []), hit(sim, stat, "spark_bolt")]


_CHARGE = ("spark_bolt", "static_skin", "static_coat", "spark_dodge")
_THUNDER = ("spark_bolt", "static_skin", "call_thunder", "rolling_thunder")
_ALL = (*_CHARGE, "discharge_all", "call_thunder", "rolling_thunder")
_SAYS = (
    "Build Charge whenever it is ready, Rolling Thunder on a foe that needs more than a hit, Static Dart on "
    "the rest; for a heavy blow Spark Dodge while a charge is held, then Call Thunder or Static Skin. "
    "Release Charge is only held, so a fight starts with a charge"
)
_ROD = "Rod with Static Skin"
KITS = (
    Kit("Charge", "storm", _CHARGE, _building(_charge),
        "Build Charge whenever it is ready, Static Dart, and for a heavy blow Spark Dodge while a charge is "
        "held, else Static Skin", stat="agility", path=True),
    Kit("Thunder", "storm", _THUNDER, _thunder,
        "Rolling Thunder on a foe that needs more than a hit, Static Dart on the rest, and Call Thunder or "
        "Static Skin for a heavy blow", stat="agility", path=True),
    Kit("Charge and thunder", "storm", _ALL, _building(_both), _SAYS, stat="agility", path=True),
    Kit("Charge and thunder, apart", "storm", _ALL, _building(_both), _SAYS + "; the paths never meet",
        stat="agility", aside=True, apart="Charge and thunder"),
    # Against MP2.S11's rod: it wins every fight by itself, so what a path adds is read against it.
    Kit(_ROD, "storm", ("spark_bolt", "static_skin", "lightning_rod"), _with_rod(_plain),
        "Lightning Rod whenever none stands, then as Storm today; no path", stat="agility", aside=True),
    Kit("Charge with a rod", "storm", (*_CHARGE, "lightning_rod"), _with_rod(_building(_charge)),
        "Lightning Rod whenever none stands, then as Charge", stat="agility", path=True, against=_ROD),
    Kit("Thunder with a rod", "storm", (*_THUNDER, "lightning_rod"), _with_rod(_thunder),
        "Lightning Rod whenever none stands, then as Thunder", stat="agility", path=True, against=_ROD),
)  # fmt: skip
