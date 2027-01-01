"""What the paths' rules are made of (MP3, D-199): the hooks a path may fill in, and the few ways it may
change a fight. One module per affinity fills them in; `engine/own/__init__.py` calls them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pantheon.engine import foe_hp, own_paths, talents
from pantheon.engine.affinity import on as affinity_on
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Facts, Spend, spare_hp, starting_counts
from pantheon.engine.magic import apply_condition
from pantheon.engine.state import Fight, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

SOURCE = "own"  # The `source` of a hit that a path costs a foe: no attack, so nothing else answers it.
OVERFLOW = "overflow"  # Life's second path, which counts what any skill heals past full.
SPILLED = "spilled"  # Marked by a skill that did.
CHOSEN = "chosen_"  # Before a skill's id, on the fight: the answer to what it asked after its roll (MF7).
CAP = 3  # Hits all the paths together add to one attack.
LOCK = 3  # Exchanges in which a foe that was stopped can't be stopped again by a path.


@dataclass(frozen=True)
class Blow:
    """A clean attack once it has landed. `hits` is 0 when a guard took it: it builds and spends nothing."""

    foe: Foe
    skill: Skill | None
    hits: int
    acts: list[Active]
    seen: Facts  # The foe just before it.
    spends: list[Spend]
    best: bool = False  # The roll was the best result there is.
    also: tuple[str, ...] = ()  # What a rule at work makes the attack count as (`Path.counts_as`).
    spare: int = 0  # The hits the foe did not need, less the one a Triumph takes on (MF16).

    @property
    def felled(self) -> bool:
        return self.foe.hp <= 0

    def feeds(self, row: OwnThing) -> bool:
        """Whether it is a clean hit of the path's own affinity, one that did something. A joined skill is of
        both of its two."""
        own = self.skill.affinities if self.skill is not None else ()
        return self.hits > 0 and (row.affinity in own or row.affinity in self.also)


@dataclass(frozen=True)
class Found:
    """What one scan of an exchange's events saw: the conditions that came off a foe, who fell, and the skills
    used, hit or miss."""

    ended: list[tuple[Foe, str]] = field(default_factory=list)
    fell: list[Foe] = field(default_factory=list)
    used: list[str] = field(default_factory=list)
    tied: bool = False  # A tie cost a foe a hit: one between foes, or one to the character.


@dataclass(frozen=True)
class Turn:
    """An exchange as its end sees it."""

    acts: frozenset[str]  # What its moves were (`act_of`): one, or two with a second move.
    damage: int  # The HP the blows cost.
    hitters: tuple[Foe, ...]  # Who had a blow above 0 %, landed or not.
    found: Found

    @property
    def guarded(self) -> bool:
        """It counts as a guard: neither move was an attack, and one was a guard or a ward."""
        return "guard" in self.acts and "attack" not in self.acts


@dataclass(frozen=True)
class Act:
    """One move as it was played, hit or miss, before the foes strike."""

    kind: str  # `act_of`.
    skill: Skill | None
    target: str | None
    first: str = ""  # What the first of two moves was, if this is the second.
    last: bool = True  # The foes strike next; not so for the first of two.
    choice: str | None = None  # What the player chose with it.
    outcome: Outcome | None = None  # None: it has not been rolled, or never is.
    again: str = ""  # The row whose `again` gives the move after it, if one did.
    move: str = ""  # The move itself, as `fight_move` names it: `item`, `study`, `settle` and so on.

    @property
    def guarded(self) -> bool:
        """The whole turn counts as a guard (`Turn.guarded`). It is known only once its last move is."""
        kinds = {self.kind, self.first}
        return self.last and "guard" in kinds and "attack" not in kinds


@dataclass(frozen=True)
class Check:
    """A roll about to be made, in a fight or outside one."""

    move: str | None  # `attack`, `guard` and so on; a cast's purpose outside fights; None for other checks.
    skill: str | None
    target: str | None  # The foe's id, in a fight.
    category: str | None  # The everyday skill it falls under, if it does.


TWICE, AGAIN = "twice", "again"  # `Path.luck`: two rolls and the better one, or a second one after a failure.


# `Path.goes`: what a Move skill does with the fight.
STAYS, TRIES = "stays", "tries"  # The character stays in it: with no roll, or on one.
OUT, RUNS = "out", "runs"  # They leave it: with no roll, or if the roll works.


@dataclass(frozen=True)
class Later:
    """A condition a path puts on once the exchange is closed, so its own tick does not count it."""

    foe: Foe
    condition: str
    exchanges: int
    tag: str
    by: str | None = None  # The skill whose rule it is; `own.after_tick` says so.


class Path:
    """A path's rule. Each method is one moment the fight calls in at; the ones here do nothing. `row` is the
    path's own data. Only a path that is carried is asked."""

    fed = False  # A clean hit of its own affinity moves it by itself.
    any_hit = False  # Any clean hit does, or any attack.
    gives = ""  # What the `Spend` of its extra hits is called, if a hit that takes them uses it up.
    on_top = False  # A skill's `use` also works in a fight, on top of the turn's move.
    may_leave_out = False  # Its choice may be left out, which means its first option (MF16).
    waits_down = ""  # The mark on a foe (`foe_marks`) whose turns stand still while the character is Downed.
    through_walls = False  # What it `reaches` may also be behind a wall or under water (MF16).
    before = ""  # A skill's rule: the path it goes just before at an exchange's end (`own.AT_END`), if any.

    def started(self, sim: Simulation, row: OwnThing) -> None:
        """A fight begins."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        """Why one of its skills can't be used now, before anything is paid."""
        return None

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        """Why a skill with a rule of its own can't be used on this foe now, before anything is paid."""
        return None

    def skill_not_on(
        self, state: GameState, data: GameData, row: OwnThing, skill: Skill, foe: Foe
    ) -> str | None:
        """The same, for a path that asks it of one of its skills (MF15)."""
        return self.not_on(state, data, row, foe)

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        """Whether this move of a fight needs no roll, and works (MF7)."""
        return False

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        """`TWICE` or `AGAIN` if it does that for this roll, else nothing (MF7)."""
        return ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        """What it gave by `luck` has been used, before the roll's outcome counts."""

    def near(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        """How many more chances in 100 may still save this roll once it has failed: if they would have, it is
        a Success at a cost (MF16), and `lucky` says that they were used."""
        return 0

    def before_roll(self, sim: Simulation, row: OwnThing, choice: str | None) -> None:
        """A move of a fight is paid for and is about to roll. `choice` is this rule's order, if it came with
        one, which `ordered` hears only after the roll (MF16)."""

    def rolled(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        """A roll has been made, any roll, in a fight or outside one (MF7)."""

    def hands_over(self, sim: Simulation, row: OwnThing) -> str | None:
        """The words for an item being used in a fight on top of the move, once it is (MF7)."""
        return None

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        """Why this move can't be made now, with any skill or none (MF7)."""
        return None

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        """Why this skill, whichever it is, can't be used now (MF7)."""
        return None

    def choices(self, skill: Skill) -> tuple[str, ...]:
        """What a skill asks the player to choose between (`FightMove.choice`)."""
        return ()

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        """The same, for a choice that depends on what the character has seen or done (MF7)."""
        return self.choices(skill)

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        """What the player may choose with any move while this is at work, or leave out (MF7)."""
        return ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        """Why this one of its `orders` can't go with this move, before anything is paid (MF15.S2)."""
        return None

    def asks(self, skill: Skill) -> tuple[str, ...]:
        """What an attack skill asks once its roll is clean (MF7, `engine/answers.py`). The answer is
        `chosen` when its hooks run."""
        return ()

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        """The same, when what it asks depends on the foe it was used on (MF7)."""
        return self.asks(skill)

    def leads_astray(self, sim: Simulation, row: OwnThing, target: str | None) -> str | None:
        """The foe an attack goes at in place of the one it was aimed at, by id (MF7)."""
        return None

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        """Which of its `orders` came with this turn's first move, which has not been played yet; `None` when
        it came with none (MF7)."""
        return []

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        """A move of the turn is about to be played, after every order: what the player's word on a grown
        skill does first (MF18.S7e)."""
        return []

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        """How big an attack on this foe is, in percent. `clean`: its roll was a Success or a Triumph
        (MF18.S7e)."""
        return 100

    def idles(self, state: GameState, row: OwnThing, choice: str) -> str:
        """The words, if this one of its orders makes the whole turn one of doing nothing: no roll, no block,
        and the foes attack (MF15.S9)."""
        return ""

    def takes_turn(self, sim: Simulation, row: OwnThing) -> str:
        """A turn is closed and the fight goes on: the words if the character loses the next one at once
        (MF15.S9). What it notes is there for that turn."""
        return ""

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        """What one of its orders, or of its skill's choices, costs besides the skill: `mana` or `stamina`,
        and how much. The engine refuses it if it can't be paid, and takes it before the move (MF16)."""
        return None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        """What one of its orders or choices does now, for the card under a fight choice (MF16)."""
        return []

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        """What any skill costs now, after every discount (MF16)."""
        return cost

    def covers(self, state: GameState, row: OwnThing, skill: Skill, choice: str) -> bool:
        """Whether this one of its orders has paid for the move's skill already: no price, no wait (MF15)."""
        return False

    def ready(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        """Whether this skill may be used now though it still waits (MF16)."""
        return False

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        """For a Move skill's own rule: `STAYS`, `TRIES`, `OUT` or `RUNS`, by what the player chose; empty
        for what its effects say (MF16, `engine/way_out.py`)."""
        return ""

    def counts_as(self, state: GameState, row: OwnThing, skill: Skill | None) -> tuple[str, ...]:
        """The affinities this skill counts as besides its own; `None` is an attack with no skill (MF16)."""
        return ()

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        """The words for another move this turn, after this one and before any foe attacks (MF16). There is
        one such move a turn, whatever gives it. A card asks too, before the roll: `act.outcome` is None."""
        return None

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        """The HP the character is left with when an attack, or held harm, would take them to 0: 1 or more,
        and what they have now if it does nothing at all. None does not save them (MF16)."""
        return None

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        """For a Bind skill's own rule: whether it holds its foe, by what the player chose (MF16)."""
        return True

    def got_away(self, sim: Simulation, row: OwnThing) -> None:
        """A skill's rule: the character has just run from the fight with that skill (MF16)."""

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        """This choice of its own skill's comes with the move, which has not been played yet: the moment that
        `ordered` is for an order. What it notes is there for the attack's sums, on a card too (MF15.S7)."""

    def on_the_way_out(self, sim: Simulation, row: OwnThing) -> list[str]:
        """A skill's rule: the character runs from the fight with that skill, and is not gone yet. If no foe
        stands after it, the fight is won (MF16)."""
        return []

    def bars_flight(self, state: GameState, row: OwnThing) -> str | None:
        """Why the character can't run from the fight now, with any skill or none. A Move skill that stays in
        it is no flight (MF16)."""
        return None

    def longer(self, sim: Simulation, row: OwnThing) -> bool:
        """What it holds for some turns lasts 1 more, if it has turns to run and is of use to the character
        (Anchored, MF16). Returns whether it does."""
        return False

    def mend_percent(self, state: GameState, row: OwnThing, percent: int) -> int:
        """A Mend skill's own rule: what it heals in a fight now, in percent, in place of its size's
        `percent` (MF16)."""
        return percent

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        """Why this choice of its skill's can't go with this target (MF16)."""
        return None

    def choice_bonus(self, state: GameState, row: OwnThing, choice: str) -> int:
        """What this choice of its own skill's adds to the move's roll, under its name (MF16)."""
        return 0

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        """The words for the card under a move: what it does to a rule that is at work, such as ending it.
        Asked before the move, so `act.outcome` is None (MF16)."""
        return ""

    def scene(self, choice: str) -> str:
        """What a scene the player has read must have shown for this choice of its skill's, in words; empty if
        it asks for nothing (MF16, `FightMove.seen`)."""
        return ""

    def aims(self, skill: Skill) -> bool:
        """Whether a ward, guard or move of its own needs a `target`."""
        return False

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return 0

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        """What it adds to this one roll, under its name. `attack_bonus` is for every attack alike."""
        return 0

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return 0

    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        """Percent points off this foe's blow."""
        return 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        """This foe's blow, in percent, after all that is taken off it: a half, or a quarter more."""
        return percent

    def unarmoured(self, state: GameState, row: OwnThing) -> bool:
        """Whether the armour the character wears protects them from nothing now (MF16)."""
        return False

    def weak(self, state: GameState, row: OwnThing) -> int:
        """An attack of this many points or fewer does nothing: once halved and quartered, but before armour,
        walls and defence take their part (MF16)."""
        return 0

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return False

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        """How many more foes this skill's rule also hits or marks, which the player may name (D-240)."""
        return 0

    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        """Whether this attack reaches a foe that is far."""
        return False

    def steps_to(self, sim: Simulation, row: OwnThing, foe: Foe) -> None:
        """An attack is about to be made on this foe, on a card too: the character goes where it can be
        reached (MF16)."""

    def heard(self, state: GameState, row: OwnThing) -> bool:
        """Whether the character can still talk to foes behind a wall (MF7)."""
        return False

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        """Hits a clean attack adds, and what they cost. `own.spending` caps them."""
        return []

    def most_hits(self, state: GameState, row: OwnThing, skill: Skill | None) -> int | None:
        """The most hits an attack may do to its target now, whatever would add to them; None sets no limit
        (MF16). Nothing is spent for hits it doesn't let through."""
        return None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A clean attack has landed, a plain one too, also one that did nothing (`blow.hits` 0)."""
        return []

    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        """An attack with one of its own skills (`sim.by`), clean or not, took this foe's last hit."""
        return []

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        """Any skill but an attack has been used, whatever its roll."""
        return []

    def landed(
        self, sim: Simulation, row: OwnThing, skill: Skill, target: str | None, short: int
    ) -> list[str]:
        """A two-turn spell has landed on its target, whichever spell it is (D-210), and done all that its
        data says. `short`: how much smaller each number is, landed at a cost (MF15.S9)."""
        return []

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        """Whether a skill that is no attack leaves the turn's move, whatever its roll (D-218)."""
        return False

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """A move is done, any move, hit or miss, with a foe standing; the foes have not struck yet."""
        return []

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        """Percent more that this exchange's block stops, and why. `acts` is what its moves were, as in
        `Turn`."""
        return 0, ""

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        """The name of what lets every blow of this exchange slide off."""
        return None

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        """The words for this foe's blow missing the character (MF7), before a guard, a shade, a body or a
        companion meets it. Asked for each blow above 0, in fight order."""
        return None

    def dodges(self, sim: Simulation, row: OwnThing, coming: list[Foe]) -> list[Foe]:
        """Of all the blows above 0 together, those that miss the character (MF16). It is asked before
        `strays`, and is for a rule that picks among them."""
        return []

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        """The words for this foe's blow being gone, once the slip, the shades, the body and companion have
        had theirs. Asked for each blow still coming, in fight order."""
        return None

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        """The blows' percent, all together, after this path's part, and the words for it."""
        return percent, ""

    def cap(self, state: GameState, data: GameData, row: OwnThing, amount: int) -> int:
        """The most HP this exchange's blows may cost, before a shell takes its part."""
        return amount

    def pays_hp(self, sim: Simulation, row: OwnThing, amount: int) -> tuple[int, str]:
        """The HP that it pays for now, out of what blows are about to cost after a shell's part, and the
        words (MF15)."""
        return 0, ""

    def counts_down(self, state: GameState, row: OwnThing, foe: Foe, condition: str) -> bool:
        """Whether a condition loses a turn now. Nobody is asked about one that stops a foe: it does."""
        return True

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        """Whether a Mend has a use with no wounds."""
        return False

    def healed(self, sim: Simulation, row: OwnThing, skill: Skill | None, asked: int, given: int) -> None:
        """A skill healed: what it was worth, and what of it there was room for."""

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        """The first of two moves is done. Its events are not in the second one's `found`."""

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """The exchange's end, once, with the character up and a foe standing."""

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """The conditions have ticked and `found` is the whole move's; victory is not tested yet."""
        return []

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """The exchange is closed, the fight goes on, and each foe shows its next move."""

    def means(self, state: GameState, row: OwnThing, foe: Foe, intent: str) -> str:
        """The move this foe shows for the next turn, in place of the one it had in mind (MF15.S6)."""
        return intent

    def won(self, sim: Simulation, row: OwnThing) -> None:
        """The fight is won and not yet over."""

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        """Why the skill can't be used outside a fight now (`cast` with the purpose `use`)."""
        return f"{row.name} has no use of this kind outside a fight"

    def free_use(self, state: GameState, row: OwnThing, target: str) -> bool:
        """Whether this use has been paid for already (MF15)."""
        return False

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        """It is used outside a fight, with no roll. `target` is what the player said. Returns the words."""
        return ""

    def keeps_off(self, row: OwnThing, hazard: str) -> bool:
        """Whether this hazard outside a fight never hurts who holds the skill (MF7)."""
        return False

    def short_rest(self, state: GameState, row: OwnThing) -> dict[str, int]:
        """Percent points more that a short rest now gives back, of `hp`, `mana` or `stamina` (D-218)."""
        return {}

    def short_rested(self, sim: Simulation, row: OwnThing) -> None:
        """A short rest is over."""

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        """A full rest is over."""

    def starts(self, state: GameState, data: GameData, row: OwnThing) -> int:
        """How much of its stock a fight begins with."""
        return starting_counts(state, data).get(row.stock or "", 0)

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """A Talent moves it one step, never past its most (MP3.S13): a path with a `step` in its row. `foe`
        is the one to put it on, and `start` says that the fight begins now. Returns the words."""
        if row.stock is None:
            return []
        begun = len(sim.events)
        move_stock(sim, row, fight_of(sim.state).counts.get(row.stock, 0) + 1)
        return [f"{p['tag']}." for _, p in sim.events[begun:]]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        """Whether there is any of it as the fight ends, on the character or on a foe."""
        return row.stock is not None and fight_of(state).counts.get(row.stock, 0) > 0

    def used_up(self, row: OwnThing, blow: Blow) -> bool:
        """Whether this hit took what the path had to give."""
        return any((s.spent and s.kind == row.stock) or (s.by and s.by == self.gives) for s in blow.spends)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        """What the fight panel says of the character, besides the counts."""
        return []

    def lasts(self, state: GameState, row: OwnThing) -> str:
        """What the sheet says it holds from one fight to the next; for a skill's own rule, the narrator's
        brief says it too."""
        return ""

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        """What it shows on a foe's row, as a condition is shown."""
        return {}


# Reading ----------------------------------------------------------------------------------------------------


def running(state: GameState, data: GameData) -> dict[str, OwnThing]:
    """The paths whose rules run for this character, by id: the ones carried, on the affinity ruleset."""
    return {t.id: t for t in own_paths.carried(state, data)} if affinity_on(state) else {}


def met(state: GameState, data: GameData, affinity: str) -> bool:
    """Whether both paths of an affinity run."""
    return sum(t.affinity == affinity for t in running(state, data).values()) > 1


def fight_of(state: GameState) -> Fight:
    assert state.fight is not None
    return state.fight


def aimed(state: GameState, target: str | None) -> Foe | None:
    """The foe a skill is aimed at, or None if Loose Magic has just beaten it: the skill then has nobody."""
    return next((f for f in fight_of(state).reachable if f.id == target), None)


def doing(acts: list[Active], does: str) -> Active | None:
    """A skill's `own` effect that does this, if it has one."""
    return next((a for a in acts if a.kind == "own" and a.params["does"] == does), None)


def chosen(state: GameState, skill_id: str) -> str | None:
    """The answer the player gave to what this skill asked after its roll, while it is being used (MF7)."""
    return fight_of(state).own_words.get(f"{CHOSEN}{skill_id}")


def marked(state: GameState, key: str) -> bool:
    """Whether `mark` noted this key in the exchange now being played."""
    return state.fight is not None and state.fight.own.get(key) == state.fight.exchange


def turns_left(state: GameState, last: int | None) -> int:
    """The turns up to and with the exchange `last`, the one now played too; 0 once past, or for None."""
    return max(0, last - fight_of(state).exchange + 1) if last is not None else 0


def turns_word(n: int) -> str:
    return f"{n} turn{'' if n == 1 else 's'}"


# Changing ---------------------------------------------------------------------------------------------------


def note(sim: Simulation, key: str, to: int | str | None, foe: Foe | None = None, tag: str = "") -> None:
    """Set a path's own number or word, on the fight or on a foe; None takes it off. `tag` is for reading."""
    held: dict[str, Any] = foe.own if foe is not None else {**fight_of(sim.state).own}
    if foe is None:
        held |= fight_of(sim.state).own_words
    if held.get(key) == to:
        return
    where = {"foe": foe.id} if foe is not None else {}
    sim.emit("own_changed", {"key": key, "to": to, **where, **({"tag": tag} if tag else {})})


def remember(sim: Simulation, row: OwnThing, tag: str = "", **kept: Any) -> None:
    """Set what a skill keeps from one fight to the next (`GameState.skill_notes`); None takes it off. The
    Ledger says `tag`."""
    sim.emit("skill_noted", {"skill": row.id, "set": kept, **({"tag": tag} if tag else {})})


def mark(sim: Simulation, key: str) -> None:
    """Note that something happened in this exchange. It goes stale by itself (`marked`)."""
    note(sim, key, fight_of(sim.state).exchange)


def move_stock(sim: Simulation, row: OwnThing, to: int, said: str = "") -> None:
    """Set a path's count; `said` is why, before where it stands. The exchange's words read the event."""
    fight = fight_of(sim.state)
    assert row.stock is not None
    rule = sim.rules.data.counts[row.stock]
    to = max(0, min(rule.max, to))
    if to == fight.counts.get(row.stock, 0):
        return
    tag = f"{said}{rule.name}: {to} of {rule.max}"
    sim.emit("count_changed", {"count": row.stock, "to": to, "tag": tag})


def lose(sim: Simulation, foe: Foe, hits: int, tag: str, size: int | None = None) -> None:
    """A foe loses hits to a path: no attack, so it leaves no mark and builds nothing. They are the
    character's, or of a `size`: another foe's own (`Foe.hit_hp`)."""
    foe_hp.land(sim, foe, hits, size, source=SOURCE, tag=tag)


def lose_hp(sim: Simulation, foe: Foe, amount: int, tag: str) -> None:
    """A foe loses this much HP to a path, or all it has: a share, not a hit."""
    foe_hp.cut(sim, foe, amount, source=SOURCE, tag=tag)


def heal(sim: Simulation, percent: int, name: str, skill: bool = False) -> int:
    """A path heals a percent of max HP, never past full and never against a stance. Returns the HP. `skill`:
    a skill of the character's did it, not the path's rule."""
    return mend(sim, -(-sim.state.max_hp * percent // 100), name, skill)


def mend(sim: Simulation, amount: int, name: str, skill: bool = False) -> int:
    """The same for an amount of HP."""
    state = sim.state
    asked = amount if state.hp > 0 else 0
    asked = talents.part_less(state, sim.rules.data, asked, healing=True) if skill else asked
    healed = min(asked, state.mendable)
    if healed > 0:
        sim.emit("effect_applied", {"kind": "heal", "amount": healed, "source": SOURCE, "reason": name})
    if skill:
        spill(sim, asked, healed)
    return max(0, healed)


def spill(sim: Simulation, asked: int, given: int) -> None:
    """Note that a skill healed more than there were wounds, for Life's second path (MP3.S6)."""
    if asked > given and can_heal(sim.state) and OVERFLOW in running(sim.state, sim.rules.data):
        mark(sim, SPILLED)


def can_heal(state: GameState) -> bool:
    """Whether healing does anything now: not for one who is down, nor in a stance that stops it."""
    return state.hp > 0 and not state.healing_barred


def burn(sim: Simulation, percent: int, name: str, price: bool = False) -> int:
    """A path costs the character a percent of max HP, never the last of it. Returns the HP. `price`: it is
    what a skill costs, which Clot may take away (`effects.spare_hp`)."""
    state = sim.state
    if price and percent and spare_hp(sim):
        return 0
    amount = min(-(-state.max_hp * percent // 100), state.hp - 1)
    if amount > 0:
        sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": SOURCE, "reason": name})
    return max(0, amount)


def pay(sim: Simulation, pool: str, amount: int, name: str) -> bool:
    """A rule takes mana or stamina, if there is enough; else it takes none. Returns whether it did (MF16)."""
    if amount > (sim.state.mana if pool == "mana" else sim.state.stamina):
        return False
    if amount > 0:
        sim.emit("pool_paid", {"pool": pool, "amount": amount, "reason": name})
    return True


def gain_mana(sim: Simulation, amount: int, name: str) -> str:
    """A rule gives mana back, never past full. Returns the words (MF15)."""
    back = min(max(0, sim.state.mana_spent), amount)
    if back <= 0:
        return ""
    sim.emit("pools_restored", {"mana": back, "stamina": 0, "reason": name})
    return f"{name} gives back {back} mana."


def gain_stamina(sim: Simulation, amount: int, name: str) -> str:
    """The same for stamina (MF16)."""
    back = min(max(0, sim.state.stamina_spent), amount)
    if back <= 0:
        return ""
    sim.emit("pools_restored", {"mana": 0, "stamina": back, "reason": name})
    return f"{name} gives back {back} stamina."


def share_of(whole: int, percent: int) -> int:
    """A percent of a pool, rounded up."""
    return -(-whole * percent // 100)


def on_foes(state: GameState, *keys: str) -> bool:
    """Whether a path has left one of these on any foe, standing or not."""
    return any(foe.own.get(k) for foe in fight_of(state).foes for k in keys)


def stops(data: GameData, condition: str) -> bool:
    """Whether a condition keeps a foe from acting."""
    known = data.condition_of(condition)
    return known is not None and known.effect == "no_blow"


def can_stop(sim: Simulation, foe: Foe) -> bool:
    """No lock: a path or a joined skill can't stop a foe that anything stopped in the last 3 exchanges, or
    that still is."""
    return may_stop(sim.state, sim.rules.data, foe)


def may_stop(state: GameState, data: GameData, foe: Foe) -> bool:
    """`can_stop`, where a move is only looked at."""
    if (
        foe.far
        or foe.walled
        or foe.under
        or foe.ours
        or any(left > 0 and stops(data, c) for c, left in foe.conditions.items())
    ):
        return False
    last = foe.own.get("stopped")
    return last is None or fight_of(state).exchange > last + LOCK


def stop(sim: Simulation, foe: Foe) -> bool:
    """A rule is about to stop a foe's attack with no condition, for instance in `blow` or `takes_blow`.
    Returns whether it may, under the rule against locking one, and notes that it did (MF16)."""
    if not can_stop(sim, foe):
        return False
    note(sim, "stopped", fight_of(sim.state).exchange, foe)
    return True


def put(sim: Simulation, foe: Foe, condition: str, exchanges: int, tag: str) -> str:
    """A path puts a condition on a foe, under the rule against locking one. Returns the words."""
    if stops(sim.rules.data, condition) and not can_stop(sim, foe):
        return f"{foe.name} can't be stopped again so soon."
    return apply_condition(sim, foe, condition, exchanges, tag=tag) or ""


def lengthen(sim: Simulation, foe: Foe, condition: str, more: int, most: int, tag: str) -> bool:
    """A condition the foe has lasts `more` turns longer, to `most`; never one that stops it. A Talent that
    lengthens what is put on a foe has had its part, so this is not `apply_condition`. Returns whether."""
    left = foe.conditions.get(condition, 0)
    to = min(most, left + more)
    if left <= 0 or to <= left or stops(sim.rules.data, condition):
        return False
    where = {"foe": foe.id, "name": foe.name, "condition": condition, "exchanges": to}
    sim.emit("condition_applied", {**where, "tag": f"{tag}: {condition} ({to})"})
    return True
