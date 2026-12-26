"""What the rules of several reworked skills do in the same way (MF16.S2b, D-251): a foe's next move, a foe
that gives in, and orders that name foes. Each does one thing once, so a skill's own module only says when.

The moments a rule is asked at are in `parts.py` (`Path`); harm that comes later is `effects.cancel_harm`.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

from pantheon.engine import adapted_talents, rifts, settle
from pantheon.engine.own.parts import can_stop, fight_of, note
from pantheon.engine.state import RUSHES, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData

SET = "next_set"  # On a foe: the turn in which a rule last set its next move.


def may_set_next(state: GameState, foe: Foe) -> bool:
    """Whether a rule can still set what this foe does next turn: not if it rushes a long spell or is
    insulted, as those say it already, and not twice in a turn."""
    bound = foe.own.get(RUSHES) or adapted_talents.goads(state, foe)
    return bool(foe.hp) and not bound and foe.own.get(SET) != fight_of(state).exchange


def set_next(sim: Simulation, foe: Foe, intent: str, name: str, first: bool = False) -> bool:
    """A foe's next move is this one, and the player sees it. Returns whether.

    It takes the place of what the foe had in mind, or with `first` goes before it. A guard always leads to
    its heavy blow (D-080 (4)): one that is set brings it, and one that is replaced takes it along. Call it
    before the turn is closed, so not from `drawn`."""
    if not may_set_next(sim.state, foe):
        return False
    leads = {i.id: i.then for i in sim.rules.data.combat.intents}
    owed = leads[foe.intent]
    ahead = list(foe.intent_queue) or ([owed] if owed else [])
    if ahead and not first:
        out = leads[ahead.pop(0)]
        if out and ahead[:1] == [out]:
            ahead.pop(0)
    brings = leads[intent]
    if brings and ahead and ahead[0] != brings:
        ahead.insert(0, brings)
    note(sim, SET, fight_of(sim.state).exchange, foe)
    sim.emit("intents_set", {"foe": foe.id, "name": foe.name, "intents": [intent, *ahead], "by": name})
    return True


def stop_until(sim: Simulation, foe: Foe, key: str, last: int) -> bool:
    """The rule under `key` stops this foe up to the exchange `last`, if nothing did a short while ago. It is
    noted as stopped in that turn, so no rule can stop it again too soon."""
    if not can_stop(sim, foe):
        return False
    note(sim, key, last, foe)
    note(sim, "stopped", last, foe)
    return True


def can_give_in(state: GameState, data: GameData, foe: Foe) -> bool:
    """Whether a rule may take a foe out of the fight alive: not an elite, nor a rift's last guardian, which
    must be beaten."""
    here = rifts.current(state, data)
    guardian = here is not None and here[1].n == here[0].floors[-1].n
    return bool(foe.hp) and foe.threat != "elite" and not guardian


def gives_in(sim: Simulation, foe: Foe) -> bool:
    """The foe is out of the fight, alive, if it may be. Returns whether."""
    if not can_give_in(sim.state, sim.rules.data, foe):
        return False
    settle.give_in(sim, foe)
    return True


def misses(sim: Simulation, foe: Foe, one_in: int, why: str) -> str | None:
    """Whether this blow misses the character, rolled for: the words, or None if it does not."""
    if sim.rng.roll("world", one_in) != 1:
        return None
    return astray(sim, foe, f"{foe.name} misses {why}")


def astray(sim: Simulation, foe: Foe, said: str) -> str:
    """This blow does not find the character: the Ledger's line, and the words."""
    sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": said})
    return f"{said}."


# Orders that name foes: "hold f2", or "hold f1 f3" ----------------------------------------------------------


def naming(word: str, foes: Sequence[Foe], most: int = 1) -> tuple[str, ...]:
    """The orders this word makes with these foes: one for each, then for each two of them, up to `most`."""
    ids = [f.id for f in foes]
    return tuple(" ".join((word, *some)) for n in range(1, most + 1) for some in combinations(ids, n))


def named(state: GameState, choice: str | None, word: str) -> list[Foe]:
    """The foes an order with this word names that still stand, in fight order; none for another order."""
    if choice is None or not choice.startswith(f"{word} "):
        return []
    ids, fight = choice.removeprefix(word).split(), fight_of(state)
    if not {f.id for f in fight.foes}.issuperset(ids):  # A longer word that begins with this one.
        return []
    return [f for f in fight.standing if f.id in ids]


def spoken(state: GameState, choice: str) -> str:
    """A choice as the player reads it, with the foes' names for their ids."""
    names = {f.id: f.name for f in fight_of(state).foes}
    said, at = [w for w in choice.split() if w not in names], [names[w] for w in choice.split() if w in names]
    return " ".join([*said, " and ".join(at)]).strip()
