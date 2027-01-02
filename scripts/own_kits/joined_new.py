"""The joined skills between MF15's own affinities (MF15.S10, D-247; Held Edge: MF21.S7d, D-309), each added
to a kit that already stands: it is held to that affinity's band, and beats the kit it was added to (`without`)
in something."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from kit_base import Kit, Move, first, guard, heavy, hit

from own_kits import conjuring, force, illusion, poison, sand, summoning
from pantheon.engine.own.conjuring import NET, SHIELD, SWORD, kinds_up
from pantheon.engine.own.illusion import BURSTING, doubles_up
from pantheon.engine.own.joined_new import BURIED, GLASS, LONG_AGO, SWINGS, TURN_IT, TURNED, TWO_DOSES
from pantheon.engine.own.summoning import ATTACK, HAS_SWORD, PROTECT, SPELL, creature
from pantheon.engine.state import Fight
from pantheon.engine.timeline import Simulation

type Policy = Callable[[Simulation, str, str], list[Move]]


def _fight(sim: Simulation) -> Fight:
    assert sim.state.fight is not None
    return sim.state.fight


def _left(sim: Simulation) -> int:
    return sum(f.hits_left for f in _fight(sim).reachable)


def _danger(sim: Simulation, mode: str) -> bool:
    return mode == "defend" or (mode == "fight" and heavy(sim))


def _pendulum(then: Policy) -> Policy:
    """Swing it while a fight will last, and block in the turn in which it comes back."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, back = then(sim, stat, mode), _fight(sim).own.get(SWINGS)
        if back == _fight(sim).exchange:
            return [guard(stat, "soften_the_blow"), {"move": "guard", "stat": stat}, *found]
        swing = back is None and not _danger(sim, mode) and _left(sim) > 1
        return [*([hit(sim, stat, "pendulum")] if swing else []), *found]

    return moves


def _bursting(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        due = not _fight(sim).own.get(BURSTING) and (doubles_up(sim.state) or _danger(sim, mode))
        return [*([guard(stat, "bursting_double")] if due and _left(sim) > 1 else []), *found]

    return moves


def _thrown(then: Policy) -> Policy:
    """The net at a foe with a heavy blow, the shield for one the net can't meet, the sword to finish a foe
    or to get past its block."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe, up = then(sim, stat, mode), first(sim), kinds_up(sim.state)
        want = ""
        if foe.intent == "heavy" and mode != "defend":
            want = next((k for k in (NET, SHIELD) if k in up), "")
        if SWORD in up and mode != "defend" and not _danger(sim, mode):
            want = SWORD if foe.hits_left == 3 or (foe.intent == "guard" and foe.hits_left > 1) else want
        return [*([{**hit(sim, stat, "throw_what_stands"), "choice": want}] if want else []), *found]

    return moves


def _copied(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, up = then(sim, stat, mode), kinds_up(sim.state)
        want = next((k for k in (NET, SHIELD, SWORD) if k in up), "")
        due = want and (_danger(sim, mode) or _left(sim) > 3)
        return [*([{**guard(stat, "sand_copy"), "choice": want}] if due else []), *found]

    return moves


def _taught(then: Policy) -> Policy:
    """From then on the creature only attacks: once it has protected, it goes home with the spell."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        if not creature(sim.state):
            return found
        if SPELL in _fight(sim).own_words:
            return [{**m, "choice": ATTACK} if m.get("choice") == PROTECT else m for m in found]
        due = _danger(sim, mode) or _left(sim) > 3
        return [*([{**guard(stat, "teach_a_spell"), "choice": ATTACK}] if due else []), *found]

    return moves


def _armed(then: Policy) -> Policy:
    """A shield for a heavy blow, and a sword while the foes have much left."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, choice = then(sim, stat, mode), ""
        if creature(sim.state):
            sword = _left(sim) > 3 and not _fight(sim).own.get(HAS_SWORD)
            choice = SHIELD if _danger(sim, mode) else SWORD if sword else ""
        return [*([{**guard(stat, "arm_your_creature"), "choice": choice}] if choice else []), *found]

    return moves


def _borrowed(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        due = creature(sim.state) and mode != "defend" and _left(sim) > 1
        return [*([hit(sim, stat, "take_its_turn")] if due else []), *found]

    return moves


def _buried(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        due = BURIED not in _fight(sim).own_words and (_danger(sim, mode) or first(sim).intent == "guard")
        return [*([{**guard(stat, "buried_spell"), "choice": "sand_spray"}] if due else []), *found]

    return moves


def _glass(then: Policy) -> Policy:
    """Set up for a heavy blow or a long fight, and turned over after three turns or to finish a foe."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, own, now = then(sim, stat, mode), _fight(sim).own, _fight(sim).exchange
        since = own.get(GLASS)
        if since is None:
            due = own.get(TURNED, 0) < now and (_danger(sim, mode) or _left(sim) > 3)
            return [*([guard(stat, "hourglass")] if due else []), *found]
        soon = now > since and first(sim).hits_left <= 2 and not heavy(sim)
        turn = mode != "defend" and (now - since >= 3 or soon)
        return [*([{**m, "choice": TURN_IT} for m in found] if turn else []), *found]

    return moves


def _brewed(then: Policy) -> Policy:
    """Doses in a turn in which it has to block."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe = then(sim, stat, mode), first(sim)
        due = _left(sim) > 1 and _danger(sim, mode)
        brew = {**guard(stat, "brew_poison"), "choice": TWO_DOSES, "target": foe.id}
        return [*([brew] if due else []), *found]

    return moves


def _believed(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe = then(sim, stat, mode), first(sim)
        due = not _danger(sim, mode) and 1 < foe.hits_left <= 4
        return [*([hit(sim, stat, "imaginary_poison")] if due else []), *found]

    return moves


def _long_ago(then: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found, foe, now = then(sim, stat, mode), first(sim), _fight(sim).exchange
        late = now >= 4 or foe.hits_left <= 1 + now / 2
        due = late and not foe.own.get(LONG_AGO) and not _danger(sim, mode) and foe.hits_left > 1
        return [*([hit(sim, stat, "poisoned_long_ago")] if due else []), *found]

    return moves


def _edge(then: Policy) -> Policy:
    """In a turn in which it has to block, or while a foe blocks. The next turn is played as ever: an attack
    takes the blade, a block takes the mana."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        due = _left(sim) > 1 and (_danger(sim, mode) or first(sim).intent == "guard")
        return [*([guard(stat, "held_edge")] if due else []), *found]

    return moves


def _named(kits: tuple[Kit, ...], name: str) -> Kit:
    return next(k for k in kits if k.name == name)


def _dart(then: Policy) -> Policy:
    """Poison Dart in place of Bat Swarm: a spell worth teaching."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        found = then(sim, stat, mode)
        return [{**m, "skill": "poison_dart"} if m.get("skill") == "bat_swarm" else m for m in found]

    return moves


def _to(base: Kit, name: str, skill: str, add: Callable[[Policy], Policy], says: str) -> Kit:
    """This kit with a joined skill added."""
    return replace(
        base, name=name, skills=(*base.skills, skill), policy=add(base.policy), today=False, aside=False,
        says=f"{says}, then as {base.name}", without=base.name, path=True,
    )  # fmt: skip


_FORCE, _SAND = _named(force.KITS, "Force today"), _named(sand.KITS, "Sand today")
_DOUBLES = _named(illusion.KITS, "Which One Is You, Common")
_THINGS = _named(conjuring.KITS, "Things That Stand, Common")
_CONJURE = _named(conjuring.KITS, "Conjuring today")
_HUNTER = _named(summoning.KITS, "Your Creature, hunter, Common")
_DOSES = _named(poison.KITS, poison.DOSED)
_DARTS = replace(
    _HUNTER, name="Your Creature, hunter, with Poison Dart", skills=(*_HUNTER.skills, "poison_dart"),
    policy=_dart(_HUNTER.policy), says="The same with Poison Dart in place of Bat Swarm",
)  # fmt: skip
KITS: tuple[Kit, ...] = (
    _to(_FORCE, "Pendulum", "pendulum", _pendulum, "Pendulum, and a block whenever it comes back"),
    _to(_DOUBLES, "Bursting Double", "bursting_double", _bursting, "Bursting Double once doubles stand"),
    _to(_THINGS, "Throw What Stands", "throw_what_stands", _thrown,
        "The net or the shield at a heavy blow, the sword to finish a foe or through a block"),
    _to(_THINGS, "Sand Copy", "sand_copy", _copied, "Sand Copy of the net, else the shield, else a sword"),
    _DARTS,
    _to(_DARTS, "Teach a Spell", "teach_a_spell", _taught,
        "Teach a Spell once, and the creature only attacks from then on"),
    _to(_HUNTER, "Arm Your Creature", "arm_your_creature", _armed,
        "A shield for a heavy blow, and a sword while the foes have more than 3 hits left"),
    _to(_HUNTER, "Take Its Turn", "take_its_turn", _borrowed, "Take Its Turn whenever it is ready"),
    _to(_SAND, "Buried Spell", "buried_spell", _buried, "Sand Spray buried whenever it blocks"),
    _to(_SAND, "Hourglass", "hourglass", _glass, "Hourglass early, turned over after 3 turns or to finish"),
    _to(_DOSES, "Brew Poison", "brew_poison", _brewed, "2 doses for a heavy blow"),
    _to(_DOSES, "Imaginary Poison", "imaginary_poison", _believed,
        "Imaginary Poison on a foe with 2 to 4 hits left"),
    _to(_DOSES, "Poisoned Long Ago", "poisoned_long_ago", _long_ago,
        "Poisoned Long Ago from turn 4, or once it is enough"),
    _to(_CONJURE, "Held Edge", "held_edge", _edge, "Held Edge at a heavy blow or while the foe blocks"),
)  # fmt: skip
