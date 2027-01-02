"""What each evolution does in a fight (MF23.S6, D-327; docs/specs/evolutions.md).

An evolution is a row of `world/data/skill_evolutions.yaml` and a rule here under its id, in the shape of a
way of a skill's own (`skill_ways.py`) and asked at the same moments, after the skill's own rule and its ways.
A joined one has its words, and what it keeps, under the first of its two skills. Who has which is in
`engine/evolutions.py`. What one does outside fights is told by the narrator, as its row says.
"""

from __future__ import annotations

from pantheon.engine import evolutions, prices, weapon_magic
from pantheon.engine.checks import Outcome
from pantheon.engine.own import conjuring
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Path,
    Turn,
    fight_of,
    gain_mana,
    gain_stamina,
    may_stop,
    note,
    remember,
)
from pantheon.engine.own.ways import (
    HEAVY,
    STOPPED,
    GrownWay,
    Ruled,
    _cut,
    _foe_of,
    _heard,
    _key,
    _made,
    _now,
    _target,
    _word,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill, SkillEvolution

GUARD = "guard"


def _hit(sim: Simulation, foe: Foe) -> bool:
    """Whether the attack just made took HP from this foe."""
    for kind, p in reversed(sim.events):
        if kind == "foe_hit" and p["foe"] == foe.id and p["hits"] and "source" not in p:
            return True
        if kind == "check_resolved":
            return False
    return False


class StealingBlade(GrownWay):
    """Mana Blade keeps what the foe was doing: a heavy attack, or a block."""

    later = ("block",)

    def _kept(self, state: GameState, row: OwnThing) -> str:
        return fight_of(state).own_words.get(_key(row, "kept"), "")

    def _thrown(self, state: GameState, row: OwnThing, skill: Skill | None) -> bool:
        return self._kept(state, row) == HEAVY and weapon_magic.is_attack(skill)

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        return 100 + row.params["more"] if self._thrown(state, row, skill) else 100

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any hit counts, one at a cost too, as only then does that foe still attack. What was kept goes
        first, so that the same hit can take another."""
        foe = next((f for f in fight_of(sim.state).foes if f.id == act.target), None)
        if act.move != "attack" or foe is None or not _hit(sim, foe):
            return []
        if self._thrown(sim.state, row, act.skill):
            note(sim, _key(row, "kept"), None)
        return self._takes(sim, row, foe) if self.mine(act.skill, row) else []

    def _takes(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        if foe.intent not in (HEAVY, GUARD):
            return []
        if foe.intent == HEAVY:
            note(sim, _key(row, "weak"), _now(sim.state), foe)
        what = "heavy attack" if foe.intent == HEAVY else "block"
        note(sim, _key(row, "kept"), foe.intent, tag=f"{row.name}: the blade keeps {foe.name}'s {what}")
        return [f"{row.name}: the blade keeps {foe.name}'s {what}."]

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if self._kept(state, row) == GUARD else "the blade keeps no block now"

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        if _word(sim.state, row, "block") is None or self._kept(sim.state, row) != GUARD or _heard(sim, row):
            return []
        note(sim, _key(row, "kept"), None)
        less = row.params["block"]
        note(sim, _key(row, "up"), _now(sim.state), tag=f"{row.name}: attacks do {less} % less damage")
        return [f"{row.name}: the block it stole stops part of what comes this turn."]

    def _up(self, state: GameState, row: OwnThing) -> bool:
        """Whether the stolen block is up this turn: once it is used, and on a card before that."""
        said = _word(state, row, "block") is not None and self._kept(state, row) == GUARD
        return said or fight_of(state).own.get(_key(row, "up")) == _now(state)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if foe.own.get(_key(row, "weak")) == _now(state):
            percent = _cut(percent, row.params["less"])
        return _cut(percent, row.params["block"]) if self._up(state, row) else percent

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        foe = _foe_of(state, data, row, act)
        if foe is None or foe.intent not in (HEAVY, GUARD):
            return ""
        if foe.intent == GUARD:
            return f"if you hit, the blade keeps {foe.name}'s block for you."
        more = row.params["more"]
        return f"if you hit, your next weapon attack that hits does {more} % more damage."

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "block") is not None:
            return f"the block it stole is used up, and attacks do {row.params['block']} % less damage."
        if act.move == "attack" and self._thrown(state, row, act.skill):
            return f"{row.params['more']} % more damage is counted already."
        return ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        kept = self._kept(state, row)
        if kept == HEAVY:
            more = row.params["more"]
            return [f"{row.name}: your next weapon attack that hits does {more} % more damage"]
        return [f"{row.name}: it keeps a block for you"] if kept == GUARD else []


class BloodlessBlade(GrownWay):
    """Mana Blade passes through the foe itself: no wound, and all that the foe had is siphoned."""

    optional = ("through",)

    def _past(self, foe: Foe, row: OwnThing) -> bool:
        return _key(row, "through") in foe.own

    def not_at(self, state: GameState, data: GameData, row: OwnThing, word: str, foe: Foe) -> str | None:
        if self._past(foe, row):
            return f"the blade has been through {foe.name} already"
        return None if may_stop(state, data, foe) else f"{foe.name} was stopped a short while ago"

    def most_hits(self, state: GameState, row: OwnThing, skill: Skill | None) -> int | None:
        return 0 if self.mine(skill, row) and _word(state, row, "through") is not None else None

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """It works at a cost too, as the foe's attack this turn is a part of what it stops."""
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        said = act.move == "attack" and self.mine(act.skill, row) and _word(sim.state, row, "through")
        if not said or foe is None or act.outcome in (None, Outcome.FAILURE):
            return []
        last = _now(sim.state) + row.params["turns"]
        tag = f"{row.name}: {foe.name} can't attack {self._when(row)}"
        note(sim, _key(row, "through"), last, foe, tag=tag)
        note(sim, STOPPED, last, foe)
        back = gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)
        return [f"{row.name}: the blade passes through {foe.name} without a wound.", back]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(_key(row, "through"), 0) >= _now(state) else percent

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _target(state, check) if check.move == "settle" else None
        return row.params["chances"] if foe is not None and self._past(foe, row) else 0

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "through") is None:
            return ""
        foe = _foe_of(state, data, row, act)
        if foe is None:
            return ""
        return f"if you hit, {foe.name} loses no HP, and can't attack {self._when(row)}."

    def _when(self, row: OwnThing) -> str:
        return f"this turn or in the {row.params['turns']} turns after it"

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = foe.own.get(_key(row, "through"), 0) - _now(state) + 1
        easier = {"easier to talk to": 1} if self._past(foe, row) else {}
        return {**({"can't attack": left} if left > 0 else {}), **easier}


class CopyWeapon(GrownWay):
    """Conjure Weapon makes what the foe uses: one more shape (`conjuring.free_shapes`, `_leaves`)."""

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        answers = clean and foe.intent == HEAVY and conjuring.uses(state, skill, conjuring.COPY)
        return 100 + row.params["more"] if answers else 100

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        met = foe.own.get(conjuring.COPIED) == _now(state)
        return _cut(percent, row.params["less"]) if met else percent


class WeaponEater(GrownWay):
    """Mana Blade swallows the weapon in hand, and does a part of what that weapon did."""

    optional = ("swallow",)

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if state.conjured else "you hold no weapon that you made"

    def _eats(self, state: GameState, row: OwnThing) -> str | None:
        """The weapon this very attack swallows, if it hits."""
        return state.conjured if _word(state, row, "swallow") is not None else None

    def _shape(self, state: GameState, row: OwnThing) -> str:
        """Whose work the blade does in this attack."""
        return self._eats(state, row) or str(state.skill_notes.get(row.id, {}).get("shape", ""))

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        if not clean or not self.mine(skill, row):
            return 100
        shape = self._shape(state, row)
        fits = {
            conjuring.AXE: True,
            conjuring.HAMMER: foe.intent == GUARD,
            conjuring.COPY: foe.intent == HEAVY,
        }
        return 100 + row.params[shape] if fits.get(shape) else 100

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if blow is None or not blow.hits:
            return []
        if (eaten := self._eats(sim.state, row)) is None:
            return []
        what = weapon_magic.called(eaten)
        tag = f"{row.name}: the blade swallows the {what}, and its edge waits for your next weapon"
        remember(sim, row, tag=tag, shape=eaten, edge=1)
        weapon_magic.breaks(sim)
        back = gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)
        return [f"{row.name}: the blade swallows the {what}.", *([back] if back else [])]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """What a spear, a thin sword and a staff do hit or miss (`conjuring._leaves`)."""
        if act.move != "attack" or not self.mine(act.skill, row):
            return []
        shape = sim.state.skill_notes.get(row.id, {}).get("shape")
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if shape == conjuring.SPEAR and foe is not None:
            note(sim, _key(row, "off"), _now(sim.state), foe)
        if shape == conjuring.SWORD:
            note(sim, _key(row, "answers"), _now(sim.state))
        if shape == conjuring.STAFF:
            back = gain_stamina(sim, prices.now(sim.state, row.params["staff"]), row.name)
            return [back] if back else []
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        off = foe.own.get(_key(row, "off")) == _now(state)
        return _cut(percent, row.params["spear"]) if off else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if fight_of(sim.state).own.get(_key(row, "answers")) == _now(sim.state):
            self.takes(sim, row, next((f for f in turn.hitters if f.hp), None), row.params["sword"], None)

    def edge(self, sim: Simulation, row: OwnThing) -> bool:
        """Whether its edge waits for the weapon that is made now; it waits no more then."""
        if not sim.state.skill_notes.get(row.id, {}).get("edge"):
            return False
        remember(sim, row, edge=None)
        return True

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if (eaten := self._eats(state, row)) is not None:
            return f"if you hit, the blade swallows the {weapon_magic.called(eaten)}."
        shape = self._shape(state, row)
        return f"the blade does a part of what the {weapon_magic.called(shape)} did." if shape else ""

    def lasts(self, state: GameState, row: OwnThing) -> str:
        kept = state.skill_notes.get(row.id, {})
        if not (shape := str(kept.get("shape", ""))):
            return ""
        edge = ", and its edge waits for the next weapon you make" if kept.get("edge") else ""
        return f"the blade has swallowed a weapon: the {weapon_magic.called(shape)}{edge}"


RULES: dict[str, GrownWay] = {
    "stealing_blade": StealingBlade(),
    "bloodless_blade": BloodlessBlade(),
    evolutions.COPY: CopyWeapon(),
    "weapon_eater": WeaponEater(),
}


def _row(data: GameData, row: SkillEvolution) -> OwnThing:
    affinity = next((str(s.affinity) for s in data.skills if s.id == row.skills[0]), "")
    return _made(row.skills[0], row.id, row.name, affinity, tuple(row.params.items()))


def rules_of(state: GameState, data: GameData, skill_id: str) -> list[Ruled]:
    """The evolutions whose words go with this skill, each with its rule and the row it is given."""
    if not state.skill_evolutions:
        return []
    mine = [e for e in evolutions.held(state, data) if e.skills[0] == skill_id]
    return [(RULES[e.id], _row(data, e), e) for e in mine]


def running(state: GameState, data: GameData) -> list[tuple[Path, OwnThing]]:
    """All of them at work, each with its row."""
    if not state.skill_evolutions:  # Asked many times in a turn, and most characters have none.
        return []
    return [(RULES[e.id], _row(data, e)) for e in evolutions.held(state, data)]


def edge_waits(sim: Simulation) -> str | None:
    """The skill whose edge goes on the weapon made now (Weapon-Eater), if one waits."""
    for rule, row in running(sim.state, sim.rules.data):
        if isinstance(rule, WeaponEater) and rule.edge(sim, row):
            return row.skills[0]
    return None
