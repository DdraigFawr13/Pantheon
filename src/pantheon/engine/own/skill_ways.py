"""Ways to grow that belong to one skill alone (MF22.S9, D-317): what each does in a fight.

A skill's growth stays true to what the skill is for. So a skill has rows of its own in
`world/data/skill_growth.yaml` (`skill: <id>`), and is offered only those; until they are written its growth
waits (`skill_growth.fitting`, D-325). Each row's rule stands here under the row's id, and is asked at the
same moments as an affinity's own way (`ways.GrownWay`). To give another skill its own ways: five rows or
more, each built on the skill's core, and a rule here for each.

Mana Blade's core is a cut that passes through a block and siphons mana. Conjure Weapon's is making the
weapon that the moment needs, and another one right after it (MF22.S11, D-319). Feeding Vine's is a vine on a
foe that feeds you, Hearthward's a warmth that waits in you until you are hurt, and Grow Food's a meal where
there was none (MF23.S1).
"""

from __future__ import annotations

from typing import ClassVar

from pantheon.engine import prices, weapon_magic
from pantheon.engine.own import conjuring, growth
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Path,
    Turn,
    fight_of,
    gain_mana,
    mark,
    note,
    remember,
)
from pantheon.engine.own.parts import running as carried
from pantheon.engine.own.varied_s8 import HELD_BACK, MORE_WARMTH, WARMTH
from pantheon.engine.own.ways import (
    BearFruit,
    GrownWay,
    NextTurn,
    Ruled,
    _cut,
    _foe_of,
    _heard,
    _key,
    _made,
    _mend_ally,
    _named,
    _no_ally,
    _now,
    _target,
    _word,
)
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


# Feeding Vine: a vine on a foe that feeds you (MF23.S1). Its path, `growth.Vine`, feeds and moves it -------


def _most(data: GameData) -> int:
    """The vine's full strength."""
    return next(t.params["most"] for t in data.own_things if t.id == growth.VINE)


def _vined(state: GameState) -> Foe | None:
    """The standing foe the vine is on."""
    return next((f for f in fight_of(state).standing if f.own.get(growth.VINE) is not None), None)


class RipeVine(BearFruit):
    """A foe that falls with the vine on it leaves a fruit."""

    later = ("eat",)

    def _fell(self, sim: Simulation, row: OwnThing) -> None:
        """Asked at each moment a foe may have fallen, before the vine moves on."""
        foe = growth.vined(sim.state)
        if foe is None or foe.hp > 0 or _key(row, "fruit") in foe.own:
            return
        note(sim, _key(row, "fruit"), 1, foe)
        now = min(row.params["most"], self.held(sim.state, row) + 1)
        if now != self.held(sim.state, row):
            remember(sim, row, tag=f"{row.name}: the vine leaves a fruit, {now} in all", fruit=now)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        return []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self._fell(sim, row)
        return []

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._fell(sim, row)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._fell(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._fell(sim, row)
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        self._fell(sim, row)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return ""


class SleepingVine(GrownWay):
    """Planted on somebody before a fight, it wakes at full strength as the fight with them starts. It lets go
    at the end of the first turn, unless Feeding Vine hits in it: for free it would save a whole turn."""

    def _on(self, state: GameState, row: OwnThing) -> str:
        return str(state.skill_notes.get(row.id, {}).get("on", ""))

    def _loose(self, state: GameState, row: OwnThing) -> bool:
        """Whether the vine that woke still lets go at the end of the turn."""
        return bool(fight_of(state).own.get(_key(row, "loose"))) and growth.vined(state) is not None

    def used_on(self, sim: Simulation, row: OwnThing, target: str) -> None:
        if target.strip():
            on = target.strip()
            remember(sim, row, tag=f"{row.name}: your vine sleeps on {on}", on=on)

    def started(self, sim: Simulation, row: OwnThing) -> None:
        on, state = self._on(sim.state, row), sim.state
        if not on or growth.VINE not in carried(state, sim.rules.data):
            return
        alike = {f.id: len(_words(f.name) & _words(on)) for f in fight_of(state).standing}
        foe = max(fight_of(state).standing, key=lambda f: alike[f.id], default=None)
        if foe is None or not alike[foe.id]:
            return
        remember(sim, row, on=None)
        growth.set_vine(sim, foe, _most(sim.rules.data), f"{row.name}: your vine wakes on {foe.name}")
        note(sim, _key(row, "loose"), 1)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if blow is None or not blow.hits or not self._loose(sim.state, row):
            return []
        note(sim, _key(row, "loose"), None)
        return [f"{row.name}: the vine stays."]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """After it has fed you once."""
        foe = growth.vined(sim.state)
        if foe is not None and self._loose(sim.state, row):
            note(sim, _key(row, "loose"), None)
            note(sim, growth.VINE, None, foe, tag=f"{row.name}: the vine lets go of {foe.name}")
        return []

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return "If you hit, the vine that woke stays." if self._loose(state, row) else ""

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not self._loose(state, row) or self.mine(act.skill, row):
            return ""
        return "your vine lets go at the end of this turn, unless Feeding Vine hits."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if self._on(sim.state, row):
            remember(sim, row, tag=f"{row.name}: the vine that slept is gone", on=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        on = self._on(state, row)
        return f"your vine sleeps on {on}, until your next full rest at most" if on else ""

    def tells(self, state: GameState, row: OwnThing) -> str:
        on = self._on(state, row)
        if on:
            return f"the vine sleeps on {on}; it wakes if start_fight gives a foe that name"
        plant = "to plant the vine on somebody: cast, purpose other, and target says who"
        return f"{plant}. If they might notice, roll that first, with no skill named"


def _words(name: str) -> set[str]:
    """What tells two names apart, for matching a foe with what the player called it."""
    found = "".join(c if c.isalnum() else " " for c in name.casefold()).split()
    return {*found} - {"the", "a", "an", "of", "and", "in", "on", "at"}


class FeedElsewhere(GrownWay):
    """This turn the vine feeds something else than your HP."""

    word: ClassVar[str] = ""

    def why_not(self, state: GameState, data: GameData, row: OwnThing) -> str | None:
        raise NotImplementedError

    def feeds(self, sim: Simulation, row: OwnThing) -> list[str]:
        raise NotImplementedError

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return self.why_not(state, data, row) if _vined(state) is not None else "your vine is on no foe"

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        if _word(sim.state, row, self.word) is not None:
            note(sim, _key(row, "feeds"), _now(sim.state))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Just before the vine feeds you."""
        if fight_of(sim.state).own.get(_key(row, "feeds")) != _now(sim.state):
            return
        growth.follow(sim)
        if self.unready(sim.state, sim.rules.data, row, self.word) is None:
            self.feeds(sim, row)
            mark(sim, growth.FED)


class FeedAFriend(FeedElsewhere):
    later = ("companion",)
    word = "companion"

    def why_not(self, state: GameState, data: GameData, row: OwnThing) -> str | None:
        return _no_ally(state, data, row)

    def feeds(self, sim: Simulation, row: OwnThing) -> list[str]:
        return _mend_ally(sim, row)

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return "the vine feeds your companion this turn." if _word(state, row, self.word) else ""


class PickYourMeal(FeedElsewhere):
    later = ("mana",)
    word = "mana"

    def why_not(self, state: GameState, data: GameData, row: OwnThing) -> str | None:
        return None if state.mana_spent > 0 else "your mana is full"

    def feeds(self, sim: Simulation, row: OwnThing) -> list[str]:
        return [gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)]

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, self.word) is None:
            return ""
        return f"the vine gives you up to {prices.now(state, row.params['mana'])} mana this turn, and no HP."


class TugTheVine(GrownWay):
    """A full-grown vine is pulled: its foe stumbles, and the vine starts again."""

    later = ("tug",)

    def _ready(self, state: GameState, data: GameData) -> Foe | None:
        foe = _vined(state)
        return foe if foe is not None and foe.own[growth.VINE] >= _most(data) else None

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if self._ready(state, data) is not None else "your vine isn't at full strength on a foe"

    def _stumbles(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> bool:
        """Once it is pulled, and on a card before that."""
        if foe.own.get(_key(row, "tugged")) == _now(state):
            return True
        return _word(state, row, "tug") is not None and self._ready(state, data) is foe

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        foe = self._ready(sim.state, sim.rules.data)
        if _word(sim.state, row, "tug") is None or foe is None or _heard(sim, row):
            return []
        note(sim, _key(row, "tugged"), _now(sim.state), foe, tag=f"{row.name}: {foe.name} stumbles")
        note(sim, growth.VINE, 0, foe)
        return [f"{row.name}: {foe.name} stumbles."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _cut(percent, row.params["less"]) if self._stumbles(state, data, row, foe) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._stumbles(state, data, row, foe)

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        foe = self._ready(state, data) if _word(state, row, "tug") is not None else None
        return f"{foe.name} stumbles first. The vine starts again from nothing." if foe is not None else ""


# Hearthward: a warmth that waits in you, and heals you once attacks hurt you (`varied_s8.Hearthward`) -------


def _warm(state: GameState) -> bool:
    """Whether the warmth waits, and has since a turn before this one."""
    since = fight_of(state).own.get(WARMTH)
    return since is not None and since < _now(state)


class Warmth(GrownWay):
    """A way that does something with the warmth, by the player's word with any move."""

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if _warm(state) else "no warmth waits in you yet"

    def _said_now(self, sim: Simulation, row: OwnThing, *of: str) -> str | None:
        """The word said with this move, if it can be done now and hasn't been this turn."""
        word = _word(sim.state, row, *of)
        if word is None or self.unready(sim.state, sim.rules.data, row, word) or _heard(sim, row):
            return None
        return word


class PassItOn(Warmth):
    later = ("companion", "foe")

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        cold = super().unready(state, data, row, word)
        return cold or (_no_ally(state, data, row) if word == "companion" else None)

    def _to(self, state: GameState, row: OwnThing) -> Foe | None:
        return _named(state, row) or next(iter(fight_of(state).standing), None)

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        word = self._said_now(sim, row, *self.later)
        if word is None:
            return []
        note(sim, WARMTH, None)
        if word == "companion":
            return _mend_ally(sim, row)
        foe = self._to(sim.state, row)
        if foe is None:
            return []
        note(sim, _key(row, "eased"), 1, foe, tag=f"{row.name}: {foe.name} is easier to talk to")
        return [f"{row.name}: {foe.name} feels the warmth, and is easier to talk into giving up."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        """The roll comes before `begins`, so the word counts as well."""
        foe = _target(state, check) if check.move == "settle" else None
        if foe is None:
            return 0
        now = _word(state, row, "foe") is not None and _warm(state) and self._to(state, row) is foe
        return row.params["chances"] if now or foe.own.get(_key(row, "eased")) else 0

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        word, foe = _word(state, row, *self.later), self._to(state, row)
        if word == "companion":
            return "the warmth goes to your companion, who gets 1 hit back."
        return f"the warmth goes to {foe.name}." if word is not None and foe is not None else ""

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"easier to talk to": 1} if foe.own.get(_key(row, "eased")) else {}


class LetItWait(Warmth):
    later = ("wait",)

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        if self._said_now(sim, row, "wait") is not None:
            note(sim, HELD_BACK, _now(sim.state))
            note(sim, MORE_WARMTH, row.params["most"])
        return []

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        said = _word(state, row, "wait") is not None
        return "the warmth doesn't heal you this turn, and goes on growing." if said else ""


class TakeItWithYou(GrownWay):
    """Warmth that is left when a fight is won goes along into the next one."""

    def won(self, sim: Simulation, row: OwnThing) -> None:
        since = fight_of(sim.state).own.get(WARMTH)
        if since is not None:
            waited = max(1, _now(sim.state) - since)
            remember(sim, row, tag=f"{row.name}: the warmth goes with you", waited=waited)

    def started(self, sim: Simulation, row: OwnThing) -> None:
        waited = sim.state.skill_notes.get(row.id, {}).get("waited")
        if waited:
            remember(sim, row, waited=None)
            note(sim, WARMTH, _now(sim.state) - waited, tag=f"{row.name}: the warmth is still with you")

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if sim.state.skill_notes.get(row.id, {}).get("waited"):
            remember(sim, row, waited=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        waits = state.skill_notes.get(row.id, {}).get("waited")
        return "a warmth waits in you for the next fight, until your next full rest" if waits else ""


class TendTheWarmth(GrownWay):
    """Blocking feeds the warmth."""

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.guarded and _warm(sim.state):  # After the warmth has healed, if it did (`own._paths`).
            note(sim, WARMTH, fight_of(sim.state).own[WARMTH] - row.params["turns"])

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return "the warmth grows faster this turn." if act.kind == "guard" and _warm(state) else ""


class TakeTheWorst(Warmth):
    later = ("shield",)

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        if self._said_now(sim, row, "shield") is None:
            return []
        note(sim, WARMTH, None)
        less = row.params["less"]
        note(sim, _key(row, "shield"), _now(sim.state), tag=f"{row.name}: attacks do {less} % less damage")
        return [f"{row.name}: the warmth takes the worst of what comes this turn."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        up = fight_of(state).own.get(_key(row, "shield")) == _now(state)
        up = up or (_word(state, row, "shield") is not None and _warm(state))
        return _cut(percent, row.params["less"]) if up else percent

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "shield") is None:
            return ""
        return f"the warmth is used up, and attacks do {row.params['less']} % less damage this turn."


class OutsideOnly(GrownWay):
    """Grow Food works only outside fights, where the narrator tells it (`Way.outside`)."""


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
    "ripe_vine": RipeVine(),
    "sleeping_vine": SleepingVine(),
    "feed_a_friend": FeedAFriend(),
    "tug_the_vine": TugTheVine(),
    "pick_your_meal": PickYourMeal(),
    "pass_it_on": PassItOn(),
    "let_it_wait": LetItWait(),
    "take_it_with_you": TakeItWithYou(),
    "tend_the_warmth": TendTheWarmth(),
    "take_the_worst": TakeTheWorst(),
    "bush_that_stays": OutsideOnly(),
    "taste_of_home": OutsideOnly(),
    "bitter_to_foes": OutsideOnly(),
    "seeds_to_go": OutsideOnly(),
    "open_table": OutsideOnly(),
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


def rules_of(state: GameState, data: GameData, skill_id: str) -> list[Ruled]:
    """The same, each with its rule and the row it is given."""
    found = of_skill(state, data, skill_id)
    if not found:
        return []
    affinity = next((str(s.affinity) for s in data.skills if s.id == skill_id), "")
    return [(RULES[w.id], _made(skill_id, w.id, w.name, affinity, tuple(w.params.items())), w) for w in found]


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
