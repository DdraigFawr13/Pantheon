"""Ways to grow that belong to one skill alone (MF22.S9, D-317): what each does in a fight.

A skill's growth stays true to what the skill is for. So a skill may have rows of its own in
`world/data/skill_growth.yaml` (`skill: <id>`), and is then offered those in place of the shared ways and
its affinity's own one (`skill_growth.fitting`). Each row's rule stands here under the row's id, and is asked
at the same moments as an affinity's own way (`ways.GrownWay`). To give another skill its own ways: five
rows or more, each built on the skill's core, and a rule here for each.

Mana Blade's core is a cut that passes through a block and siphons mana. Conjure Weapon's is making the
weapon that the moment needs, and another one right after it (MF22.S11, D-319).
"""

from __future__ import annotations

from typing import Any, ClassVar

from pantheon.engine import prices, weapon_magic
from pantheon.engine.own import conjuring
from pantheon.engine.own.parts import Act, Blow, Path, fight_of, gain_mana, note
from pantheon.engine.own.ways import GrownWay, NextTurn, _foe_of, _key, _made, _now
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill, Way


def _edge(state: GameState, data: GameData, row: OwnThing, skill: Skill | None) -> bool:
    """Whether a weapon attack with this skill, or with none, uses the edge that the row's skill left. That
    skill itself makes its own cut, and leaves a new edge."""
    by = weapon_magic.sharpener(state, data)
    mine = by is not None and by.id == row.skills[0]
    return mine and weapon_magic.is_attack(skill) and (skill is None or skill.id != row.skills[0])


class DrinkTheBlock(GrownWay):
    """A foe that blocks feeds the blade: more damage and more mana."""

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        feeds = self.mine(skill, row) and clean and foe.intent == "guard"
        return 100 + row.params["more"] if feeds else 100

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if blow is None or not blow.hits or not blow.seen.guarding:
            return []
        return [gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)]

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        foe = _foe_of(state, data, row, act)
        if foe is None or foe.intent != "guard":
            return ""
        more = prices.now(state, row.params["mana"])
        return f"{foe.name} is blocking. If you hit, you get up to {more} more mana back."


class EdgeThrough(GrownWay):
    """The edge gets through a block as the first cut does."""

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return _edge(state, data, row, skill)


class ThirstyEdge(GrownWay):
    """The edge siphons mana as the first cut does, and lasts longer (`longer`)."""

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not _edge(sim.state, sim.rules.data, row, blow.skill):
            return []
        return [gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)]

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if act.move != "attack" or not _edge(state, data, row, act.skill):
            return ""
        return f"if you hit, you get up to {prices.now(state, row.params['mana'])} mana back."


class DrainStrength(NextTurn):
    """What it siphons is missing from the foe's next attack."""

    marks: ClassVar[dict[str, str]] = {"weak": "has a weaker attack"}
    usual = "weak"
    weaker = ("weak",)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        return super().went(sim, row, skill, foe, blow) if blow is not None and blow.hits else []


class Overflow(GrownWay):
    """Mana that finds no room goes into the weapon."""

    def _ready(self, state: GameState, row: OwnThing, skill: Skill | None) -> bool:
        return weapon_magic.is_attack(skill) and bool(fight_of(state).own.get(_key(row, "full")))

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if blow is None or not blow.hits or sim.state.mana < sim.state.max_mana:
            return []
        note(sim, _key(row, "full"), _now(sim.state), tag=f"{row.name}: your next weapon attack does more")
        return [f"{row.name}: the next weapon attack does {row.params['more']} % more damage."]

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        return 100 + row.params["more"] if self._ready(state, row, skill) else 100

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any weapon attack uses it up, a miss too; one that filled it again in this turn has set it anew."""
        was = fight_of(sim.state).own.get(_key(row, "full"))
        filled = self.mine(act.skill, row) and was == _now(sim.state)
        if was and act.move == "attack" and weapon_magic.is_attack(act.skill) and not filled:
            note(sim, _key(row, "full"), None)
        return []

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        ready = act.move == "attack" and self._ready(state, row, act.skill)
        return f"{row.params['more']} % more damage is counted already." if ready else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not fight_of(state).own.get(_key(row, "full")):
            return []
        return [f"{row.name}: your next weapon attack does {row.params['more']} % more damage"]


def _made_last(state: GameState) -> str:
    """The weapon made last in this fight, before the one now in the making; never a shield."""
    said = fight_of(state).own_words
    return said.get(conjuring.OUT) or next(iter(said.get(conjuring.SHAPE, "").split()), "")


class LetItFly(GrownWay):
    """The weapon that a new one takes the place of is thrown."""

    def _flies(self, state: GameState, new: str | None) -> str:
        old = _made_last(state)
        shields = (None, weapon_magic.SHIELD)
        return old if old not in ("", *shields) and new not in shields else ""

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        now = _now(sim.state)
        old = self._flies(sim.state, fight_of(sim.state).own_words.get(conjuring.PICKED))
        if blow is None or not blow.hits or not old or fight_of(sim.state).own.get(_key(row, "flew")) == now:
            return []
        note(sim, _key(row, "flew"), now)  # Once a turn: two weapons may be made in one.
        other = next((f for f in fight_of(sim.state).reachable if f.id != blow.foe.id), None)
        return self.takes(sim, row, other, row.params["percent"], None)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        old = self._flies(state, act.choice or "axe")
        up = [f for f in fight_of(state).reachable if f.id != act.target]
        return f"if you hit, the {weapon_magic.called(old)} flies at {up[0].name}." if old and up else ""


class SameAgain(GrownWay):
    """It may make the weapon it made last (`conjuring.free_shapes`)."""


class OneMoreSwing(GrownWay):
    """The next plain attack does what the new weapon does, once more (`conjuring.RightWeapon`)."""

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        shape = fight_of(state).own_words.get(conjuring.SWING)
        if not shape or act.move != "attack" or act.skill is not None:
            return ""
        return f"this attack does once more what the {weapon_magic.called(shape)} does."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        shape = fight_of(state).own_words.get(conjuring.SWING)
        if not shape:
            return []
        does = f"does what the {weapon_magic.called(shape)} does"
        return [f"{row.name}: your next attack, if it uses no skill, {does}"]


class BreakOnThem(GrownWay):
    """A miss breaks the new weapon on the foe."""

    def failed(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if foe is None or not sim.state.conjured or act.choice == weapon_magic.SHIELD:
            return []
        words = self.takes(sim, row, foe, row.params["percent"], None)
        broke = weapon_magic.called(sim.state.conjured)
        weapon_magic.breaks(sim)
        return [*words, f"The {broke} is gone."]

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if act.choice == weapon_magic.SHIELD:
            return ""
        return "if you miss, the weapon still hurts the foe, and is gone."


class MadeToLast(GrownWay):
    """Sleep and a fall don't end it (`weapon_magic.fades`), and attacks with it do more."""

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        mine = skill is None and state.conjured is not None and state.conjured_by == row.skills[0]
        return 100 + row.params["more"] if mine else 100


RULES: dict[str, GrownWay] = {
    "drink_the_block": DrinkTheBlock(),
    "edge_through": EdgeThrough(),
    "thirsty_edge": ThirstyEdge(),
    "drain_strength": DrainStrength(),
    "overflow": Overflow(),
    "let_it_fly": LetItFly(),
    conjuring.SAME_AGAIN: SameAgain(),
    conjuring.ONE_MORE_SWING: OneMoreSwing(),
    "break_on_them": BreakOnThem(),
    weapon_magic.LASTS: MadeToLast(),
}


def of_skill(state: GameState, data: GameData, skill_id: str) -> list[Way]:
    """The ways of its own this skill has now, one that Rewrite It gives it too."""
    grown, table = state.skill_growth.get(skill_id), data.skill_growth
    if grown is None or table is None or skill_id not in state.skills:
        return []
    return [w for i in grown.now if (w := table.way(i)).skill == skill_id]


def longer(state: GameState, data: GameData, skill_id: str) -> int:
    """How many attacks more the edge lasts that this skill leaves."""
    return sum(w.params.get("attacks", 0) for w in of_skill(state, data, skill_id))


def running(state: GameState, data: GameData) -> list[tuple[Path, OwnThing]]:
    """The skills' own ways at work, each with its row."""
    taken = [(skill_id, w) for skill_id in state.skill_growth for w in of_skill(state, data, skill_id)]
    if not taken:  # Asked many times in a turn, and most skills have none.
        return []
    affinities = {s.id: s.affinity for s in data.skills if s.id in state.skill_growth}
    return [
        (RULES[w.id], _made(skill_id, w.id, w.name, str(affinities.get(skill_id)), tuple(w.params.items())))
        for skill_id, w in taken
    ]


def told(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """For the narrator's sheet, outside a fight: what the ways do there. In one the turn's result says it."""
    found = of_skill(state, data, skill_id) if state.fight is None else []
    return {"outside_fights": " ".join(f"{w.name}: {w.outside}" for w in found)} if found else {}
