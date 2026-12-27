"""New Rares, ten affinities from Light to Spirit (MF7.S9, D-216; docs/specs/pathfinder.md).

A turn that a rule lasts to is kept as the exchange it ends in, the one now played too (`parts.turns_left`).
What goes by chance is rolled on the `world` stream.
"""

from __future__ import annotations

from pantheon.engine import rare_story, settle, trust
from pantheon.engine.calendar import day_and_month
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, helped_at
from pantheon.engine.hooks import add_engine_hook, told_today
from pantheon.engine.magic import HELD, size_of
from pantheon.engine.own.joined import BLEEDING, Joined
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Later,
    Turn,
    burn,
    chosen,
    fight_of,
    heal,
    lose,
    lose_hp,
    note,
    put,
    remember,
    turns_left,
    turns_word,
)
from pantheon.engine.own.promises import Clean
from pantheon.engine.state import OURS, WALLED, Foe, GameState, Hook
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

DEAD = ("death", "spirit")  # The affinity of a foe that is one of the dead, a spirit or a summoned thing.
PRONE = "prone"
ATTACK, FALL = "attack", "fall"  # What a foe that is moved may be told to do.
SEES = "until"  # In See All's notes: the minute it ends in.
FEAR = "worst_fear"  # On a foe: the last turn in which it fights what only it can see.
DISCORD = "turned_on_each_other"  # On the fight: the last turn of the song.
HURT = "hurt_by_friends"  # On a foe: the HP that a hit of each friend that attacked it this turn takes.
SHUT = "nothing_gets_through"  # On the fight: the last turn in which nothing passes.
ANCESTOR = "ancestor"  # On the fight: who came.
CAME = "ancestor_came"  # On the fight: the turn they came in.
SOLDIER, HEALER, LIAR = "soldier", "healer", "liar"
TASK = "hook"  # In Set a Task's notes: the thread that stands for the task.


def _last_floor(sim: Simulation) -> bool:
    """A rift's last floor, whose guardian must be beaten (D-189)."""
    return settle.last_guardian(sim.state, sim.rules.data)


def _half(foe: Foe) -> int:
    """Half the HP it has left, rounded up."""
    return (foe.hp + 1) // 2


# Light ------------------------------------------------------------------------------------------------------


class SeeAll(Clean):
    def _open(self, state: GameState, row: OwnThing) -> bool:
        return state.minutes < int(state.skill_notes.get(row.id, {}).get(SEES, 0))

    def _begin(self, sim: Simulation, row: OwnThing) -> None:
        until = sim.state.minutes + row.params["minutes"]
        remember(sim, row, f"{row.name}: you see through every lie for an hour", until=until)

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        """Every other foe is read as the one it was aimed at is, and the hour begins."""
        size = size_of(sim.state, sim.rules.data, row.id)
        others = [f for f in fight_of(sim.state).standing if f is not foe]
        for other in others:
            reads = {"foe": other.id, "name": other.name, "sense_bonus": size["sense_bonus"]}
            sim.emit("form_applied", {"form": "sense", "skill": row.id, "size": size["rarity"], **reads})
        self._begin(sim, row)
        return ["The character sees through every lie and disguise in the fight."]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return "you see through everything already" if self._open(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        self._begin(sim, row)
        return (
            "For an hour the character sees through every lie, disguise, illusion and hidden door near them. "
            "Tell what is really there, with no roll. For that hour they can't tell a lie themselves."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        if not self._open(state, row):
            return ""
        return (
            "You see through every lie, disguise, illusion and hidden door near you, with no roll. You can't "
            "tell a lie."
        )


class EndAllCurses(Joined):
    def _cleanse(self, sim: Simulation, row: OwnThing) -> list[str]:
        state, words = sim.state, []
        for stat in [*([None] if state.exhausted else []), *sorted(state.strains)]:
            ended = "exhaustion" if stat is None else f"{stat} strain"
            sim.emit(
                "backlash_cleansed",
                {
                    "effect": f"own_mf7_{row.id}",
                    "skill": row.id,
                    "tag": f"{row.name}: {ended} ends",
                    "ended": ended,
                    "stat": stat,
                },
            )
            words.append(f"{row.name} ends {ended}.")
        return words

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id and bool(state.exhausted or state.strains)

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
        works = skill.id == row.id and outcome is not Outcome.FAILURE
        return self._cleanse(sim, row) if works else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        person = trust.find(state, target)
        return trust.out_of_reach(person) if person is not None and person.away else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        """On the character, on someone they know, or on anyone else the story has at hand."""
        person = trust.find(sim.state, target)
        if person is not None:
            for what in list(person.ailments):  # Move a Wound put it there.
                said = f"{row.name}: {what} leaves {person.name}"
                rare_story.tell(sim, "wound_moved", said, what=what, from_npc=person.id)
        mine = target.strip().lower() in ("self", "me", "you")
        words = self._cleanse(sim, row) if mine else []
        whom = "the character" if mine else person.name if person is not None else target
        return " ".join(
            [
                f"Every curse, spell and poison of magic on {whom} ends, and the character learns who put it "
                "there: name them, if anyone did.",
                *words,
            ]
        )


# Shadow, Life and Death -------------------------------------------------------------------------------------


class ItsWorstFear(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, FEAR, fight_of(sim.state).exchange + row.params["turns"] - 1, blow.foe)
        return [f"{blow.foe.name} fights something that only it can see."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(FEAR)) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in fight_of(sim.state).standing if turns_left(sim.state, f.own.get(FEAR))]:
            if sim.rng.roll("world", row.params["free"]) == 1:
                note(sim, FEAR, None, foe, f"{foe.name} sees that nothing is there")
            else:
                lose(sim, foe, row.params["hits"], "its worst fear")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(FEAR))
        return {"fights its worst fear, not you": left} if left else {}


class CallThemBack(Joined):
    """In a fight the companion gets up by the skill's part in `ally_skills.yaml`; what it costs is here."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        ally = fight_of(state).ally
        if ally is None or ally.hits_left:
            return "nobody at your side is down"
        return f"{ally.name} was called back in this fight already" if ally.raised else None

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def _tire(self, sim: Simulation, row: OwnThing) -> None:
        if not sim.state.exhausted:
            rare_story.tell(sim, "tired_out", f"{row.name}: you are Exhausted until your next full rest")

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self._tire(sim, row)
        return ["The character is Exhausted."]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        person = trust.find(state, target)
        if person is None or not person.away:
            return None  # Someone the story has just seen die; it alone knows.
        if person.fate != "dies":
            return f"{trust.out_of_reach(person)}, not dead"
        return f"{person.name} died too long ago" if person.dead else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        person = trust.find(sim.state, target)
        if person is not None:
            until = sim.state.day + row.params["hurt"]
            said = f"{row.name}: {person.name} lives, and is hurt"
            rare_story.tell(sim, "called_back", said, npc=person.id, until=until)
        self._tire(sim, row)
        return (
            f"{person.name if person is not None else target}, who died less than a minute ago, lives, with "
            "hardly any strength and an injury that takes days to heal. The character is Exhausted until "
            "their next full rest."
        )


class TouchOfTheGrave(Joined):
    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        """Refused where it would leave a foe no weaker than it is."""
        low = f"{foe.name} is at {foe.hp} HP, and this works only on a foe with more than {foe.hit_hp}"
        return low if foe.hits_left < 2 else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        lost = _half(foe) if foe.threat == "elite" else foe.hp - foe.hit_hp
        lose_hp(sim, foe, max(0, min(lost, foe.hp - 1)), row.name)
        return []


# Mind, Song and Binding -------------------------------------------------------------------------------------


def _told(sim: Simulation, foe: Foe, choice: str | None) -> Foe:
    """Whom a foe that is moved attacks: the one chosen, else the first other one, else itself."""
    within = fight_of(sim.state).reachable
    at = (choice or "").partition(" ")[2]
    others = [f for f in within if f is not foe]
    return next((f for f in within if f.id == at), others[0] if others else foe)


def _made_to_attack(sim: Simulation, foe: Foe, choice: str | None, hits: int) -> str:
    at = _told(sim, foe, choice)
    lose(sim, at, hits, f"{foe.name}'s attack", foe.hit_hp)
    return f"{foe.name} attacks {'itself' if at is foe else at.name}."


def _each(state: GameState) -> tuple[str, ...]:
    return tuple(f"{ATTACK} {f.id}" for f in fight_of(state).reachable)


class TakeControl(Joined):
    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        """An elite is told whom to attack; alone, it can only attack itself."""
        every = _each(state) if foe.threat == "elite" else ()
        return every if len(every) > 1 else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        if foe.threat == "elite":
            return [_made_to_attack(sim, foe, chosen(sim.state, row.id), row.params["elite"])]
        note(sim, OURS, 1, foe)
        return [f"{foe.name} fights on the character's side now."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        for foe in [f for f in fight.standing if f.ours]:
            if (at := helped_at(fight)) is not None:
                lose(sim, at, row.params["hits"], f"{foe.name}'s attack", foe.hit_hp)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """With none but its own kind of helper left, it runs. A rift's last guardian never gets away so."""
        standing = fight_of(sim.state).standing
        if all(f.ours for f in standing):
            for foe in standing:
                if _last_floor(sim):
                    note(sim, OURS, None, foe, f"{foe.name} is free again")
                else:
                    settle.give_in(sim, foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"on your side": 1} if foe.ours else {}


class TurnThemOnEachOther(Joined):
    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(DISCORD))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, DISCORD, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return ["The foes no longer know who is on their side."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self._left(sim.state) or sim.rng.roll("world", row.params["chance"]) != 1:
            return None
        near = fight_of(sim.state).reachable
        others = [f for f in near if f is not foe]
        said = f"{foe.name} holds its head and does nothing"
        if others:
            hit = near[(near.index(foe) + 1) % len(near)] if foe in near else others[0]
            said = f"{foe.name} attacks {hit.name}"
            note(sim, HURT, hit.own.get(HURT, 0) + foe.hit_hp, hit)
        sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": said})
        return f"{said}."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """They lose their hits once every attack has been counted."""
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(HURT)]:
            size = foe.own[HURT]
            note(sim, HURT, None, foe)
            lose(sim, foe, row.params["hits"], "its friends", size)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: {turns_word(left)}"] if left else []


class SetATask(Joined):
    """In a fight it is a plain Bind."""

    def _open(self, state: GameState, row: OwnThing) -> Hook | None:
        held = state.skill_notes.get(row.id, {}).get(TASK)
        task = next((h for h in state.hooks if h.id == held), None)
        return task if task is not None and not task.resolved and state.day <= task.deadline_day else None

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if (task := self._open(state, row)) is not None:
            return f"{task.who} still has a task from you, and you can set one at a time"
        name, _, what = (part.strip() for part in target.partition(":"))
        if not name or not what:
            return "target must be who, a colon and the one thing they must do: Osk: bring back the bell"
        if state.nothing_lasts:  # A story's own rift (D-264).
            return "whoever is asked in here will have forgotten it at the next beginning"
        person = trust.find(state, name)
        if person is not None and person.away:
            return trust.out_of_reach(person)
        if rare_story.beaten(state, name) is not None:
            return None
        if person is None or person.disposition == "hostile":
            return f"{name} must be someone you have beaten today, or someone you know who agrees to it"
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        state = sim.state
        name, _, what = (part.strip() for part in target.partition(":"))
        person, foe = trust.find(state, name), rare_story.beaten(state, name)
        who = person.name if person is not None else foe.name if foe is not None else name
        by = state.day + row.params["days"]
        task = add_engine_hook(
            sim,
            told_today(sim, f"{who} must do what you named: {what}"),
            f"when {who} has done it, or the week is over",
            row.name,
            who=who,
            wants=f"to be free of the task you set: {what}",
            deadline_day=by,
        )
        remember(sim, row, f"{row.name}: {who} must do it by {day_and_month(by)}", **{TASK: task})
        deed = "You set a task on them that they could not refuse."
        if person is not None and foe is not None and all(d.text != deed for d in person.deeds):
            trust.remember(sim, person, "harm", deed)
        return (
            f"{who} must do this by {day_and_month(by)}: {what}. On each day they put it off they grow "
            f"weaker, and they know who did this to them. The thread is hook {task}; resolve it once it is "
            "done or the time is up."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        task = self._open(state, row)
        if task is None:
            return ""
        by = day_and_month(task.deadline_day)
        return f"{task.who} must do the task you set by {by}, and grows weak while they put it off."


# Space, Blood and Spirit ------------------------------------------------------------------------------------


class NothingGetsThrough(Joined):
    """The foes are behind a wall as Split the Field's are, all of them, but they can hear the character."""

    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(SHUT)) if state.fight is not None else 0

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        fight, turns = fight_of(sim.state), row.params["turns"]
        note(sim, SHUT, fight.exchange + turns - 1)
        for foe in fight.standing:
            note(sim, WALLED, turns, foe)
        return ["Nothing passes between the character and the foes."]

    def heard(self, state: GameState, row: OwnThing) -> bool:
        return self._left(state) > 0

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "flee" and self._left(state) > 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: {turns_word(left)}; you can leave with no roll"] if left else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"For one minute nothing at all can pass here, from either side: {target}."


class PullTheStrings(Joined):
    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        bleeds = foe.conditions.get(BLEEDING, 0) > 0
        return None if bleeds else f"{row.name} works only on a bleeding foe"

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return *_each(state), FALL

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        choice, turns = chosen(sim.state, row.id), row.params["exchanges"]
        words = [f"It costs the character {burn(sim, row.params['pays'], row.name, price=True)} HP."]
        if choice == FALL:
            return [*words, put(sim, blow.foe, PRONE, turns, f"{row.name}: {PRONE} ({turns})")]
        return [*words, _made_to_attack(sim, blow.foe, choice, row.params["hits"])]


class CallAnAncestor(Joined):
    def choices(self, skill: Skill) -> tuple[str, ...]:
        return SOLDIER, HEALER, LIAR

    def _here(self, state: GameState) -> str | None:
        return fight_of(state).own_words.get(ANCESTOR)

    def _waits(self, state: GameState, row: OwnThing) -> int:
        """The turns until the one in which the soldier hits: every third, counted from the first."""
        fight = fight_of(state)
        return -(fight.exchange - fight.own.get(CAME, 0) + 1) % int(row.params["every"])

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
        if skill.id != row.id or choice is None:
            return []
        note(sim, ANCESTOR, choice)
        note(sim, CAME, fight_of(sim.state).exchange)
        return [f"One of the character's dead is here: the {choice}."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if self._here(sim.state) != LIAR or sim.rng.roll("world", row.params["misses"]) != 1:
            return None
        said = f"The liar fools {foe.name}, and its attack misses"
        sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": said})
        return f"{said}."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        here = self._here(sim.state)
        if here == SOLDIER and self._waits(sim.state, row) == 0:
            if (foe := helped_at(fight_of(sim.state))) is not None:
                lose(sim, foe, row.params["hits"], "the soldier")
        elif here == HEALER:
            heal(sim, row.params["heal"], "The healer", skill=True)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        here = self._here(state)
        if here == SOLDIER:
            waits = self._waits(state, row)
            when = f"in {turns_word(waits)}" if waits else "at the end of this turn"
            return [f"{row.name}: the soldier hits {when}"]
        return [f"{row.name}: the {here}"] if here is not None else []


class SendItHome(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, turns = blow.foe, row.params["exchanges"]
        if foe.affinity not in DEAD:
            lose(sim, foe, row.params["hits"], row.name)
            said = put(sim, foe, HELD, turns, f"{row.name}: its spirit is out of its body")
            return [f"{foe.name}'s spirit steps out of its body.", said]
        if foe.threat == "elite" or _last_floor(sim):
            lose_hp(sim, foe, _half(foe), row.name)
            return []
        settle.give_in(sim, foe)
        return [f"{foe.name} goes back to where it came from."]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"A spirit, a summoned thing or one of the dead leaves this place at once: {target}."


RULES: dict[str, Joined] = {  # By skill id.
    "see_all": SeeAll(),
    "end_all_curses": EndAllCurses(),
    "its_worst_fear": ItsWorstFear(),
    "call_them_back": CallThemBack(),
    "touch_of_the_grave": TouchOfTheGrave(),
    "take_control": TakeControl(),
    "turn_them_on_each_other": TurnThemOnEachOther(),
    "set_a_task": SetATask(),
    "nothing_gets_through": NothingGetsThrough(),
    "pull_the_strings": PullTheStrings(),
    "call_an_ancestor": CallAnAncestor(),
    "send_it_home": SendItHome(),
}
