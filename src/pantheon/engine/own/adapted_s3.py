"""New plays: the other ten affinities (MF7.S3, D-216; docs/specs/pathfinder.md)."""

from __future__ import annotations

from typing import ClassVar

from pantheon.engine import companion, effects, rare_story, skill_growth
from pantheon.engine.checks import adds
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import CLEAN
from pantheon.engine.own import song
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    AGAIN,
    TWICE,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    fight_of,
    heal,
    lose,
    lose_hp,
    mark,
    marked,
    move_stock,
    note,
    put,
    remember,
    running,
)
from pantheon.engine.state import Foe, GameState, SelfEffect
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BLEEDING, DISARMED = "bleeding", "disarmed"


def _left(state: GameState, last: int | None) -> int:
    """The turns something has left, this one too, whose last exchange is `last`."""
    return max(0, last - fight_of(state).exchange + 1) if last is not None else 0


def _foe(state: GameState, foe: str | None) -> Foe | None:
    return next((f for f in state.fight.standing if f.id == foe), None) if state.fight is not None else None


# In a fight -------------------------------------------------------------------------------------------------


class MarkWithLight(Joined):
    GLOWS = "glows"  # On a foe: the last exchange in which it glows.

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, self.GLOWS, fight_of(sim.state).exchange + row.params["turns"], blow.foe)
        return [f"{blow.foe.name} glows and can't hide."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _foe(state, check.target) if check.move == "attack" else None
        return row.params["bonus"] if foe is not None and _left(state, foe.own.get(self.GLOWS)) else 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = _left(state, foe.own.get(self.GLOWS))
        return {"glowing": left} if left else {}


class UnseenByOne(Joined):
    BLIND_TO = "cant_see_you"  # On a foe: the last exchange in which it can't see the character.

    def aims(self, skill: Skill) -> bool:
        return True

    def _hidden(self, state: GameState, foe: Foe) -> int:
        return _left(state, foe.own.get(self.BLIND_TO))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._hidden(state, foe) else percent

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        up = self._hidden(state, foe) and not skill_growth.quiet(state, data, skill)
        return [Spend(row.name, "", 0, row.params["hits"])] if up else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """It starts before the foes strike, and an attack on the foe ends it, hit or miss."""
        foe = _foe(sim.state, act.target)
        if foe is None:
            return []
        if act.skill is not None and act.skill.id == row.id:
            note(sim, self.BLIND_TO, fight_of(sim.state).exchange + row.params["turns"] - 1, foe)
            return [f"{foe.name} can't see the character."]
        quiet = skill_growth.quiet(sim.state, sim.rules.data, act.skill) and act.outcome in CLEAN
        if act.kind == "attack" and self._hidden(sim.state, foe) and not quiet:
            note(sim, self.BLIND_TO, None, foe)
            return [f"{foe.name} sees the character again."]
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._hidden(state, foe)
        return {"can't see you": left} if left else {}


class DoNoHarm(Joined):
    PEACE = "do_no_harm"  # On the fight: it holds.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.PEACE, 1)
        return ["Until the character hurts a foe, half of the attacks on them miss."]

    def _hurt(self, sim: Simulation) -> bool:
        """Whether a foe lost a hit to the character since the turn began, or since this began."""
        for kind, p in reversed(sim.events):
            if kind == "exchange_ended" or (kind == "own_changed" and p["key"] == self.PEACE):
                return False
            if kind == "foe_hit" and p["hits"] and p.get("source") != companion.SOURCE:
                return True
        return False

    def _ends(self, sim: Simulation, row: OwnThing) -> list[str]:
        if not fight_of(sim.state).own.get(self.PEACE) or not self._hurt(sim):
            return []
        tag = f"{row.name} ends: a foe was hurt"
        note(sim, self.PEACE, None, tag=tag)
        return [f"{tag}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        return self._ends(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._ends(sim, row)
        return []

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not fight_of(sim.state).own.get(self.PEACE) or sim.rng.roll("world", row.params["chance"]) > 1:
            return None
        return f"{foe.name}'s attack misses: {row.name}."

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        holds = state.fight is not None and state.fight.own.get(self.PEACE)
        return row.params["settle"] if holds and check.move == "settle" else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if fight_of(state).own.get(self.PEACE) else []


class FinalMercy(Joined):
    """An elite takes a roll, as any attack does (MF7.S10)."""

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        ok = foe.hits_left <= row.params["left"]
        most = foe.hit_hp * row.params["left"]
        return None if ok else f"{row.name} works only on a foe at {most} HP or less"

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        foe = _foe(state, target)
        elite = foe is not None and foe.threat == "elite"
        return move == "attack" and skill is not None and skill.lower() == row.id and not elite

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        lose_hp(sim, blow.foe, blow.foe.hp, row.name)
        healed = heal(sim, row.params["heals"], row.name, skill=True)
        return [f"The character heals {healed} HP."] if healed else []


class MoveByThought(Joined):
    def aims(self, skill: Skill) -> bool:
        return True

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        foe, turns = _foe(sim.state, target), row.params["turns"]
        return [put(sim, foe, DISARMED, turns, f"{row.name}: {DISARMED} ({turns})")] if foe else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return (
            f"Without a touch, the character moves this: {target}. It works for one thing they can see, no "
            "heavier than a chair, and slowly enough that it hurts nobody."
        )


class MarchingSong(Joined):
    SUNG = "marching"  # Marked in the exchange it is sung in.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, self.SUNG)
        return []

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "flee" and marked(state, self.SUNG)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return f"{row.name} has been sung on the road today" if self.lasts(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: twice as fast on the road today", walked=sim.state.day)
        return (
            "Until the day ends the character and their companion walk twice as fast: a day's walk takes "
            "half the time, so pass half the time for it. Nobody is tired when they arrive."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        walked = state.skill_notes.get(row.id, {}).get("walked")
        if walked != state.day:
            return ""
        return "Until the day ends you and your companion walk twice as fast, and nobody gets tired from it."


class BigFinish(Joined):
    READY = "big_finish"  # On the fight: it waits for a failed roll.
    ENDS = "big_finish_ends"  # Marked in the exchange it was used in.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.READY, 1)
        return ["The character is ready for a big finish."]

    def _songs(self, state: GameState, data: GameData) -> list[SelfEffect]:
        found = [(e, data.effect_of(e.effect)) for e in fight_of(state).self_effects if e.left > 0]
        return [e for e, row in found if row is not None and row.affinity == "song"]

    def _runs(self, state: GameState, data: GameData) -> bool:
        fight = fight_of(state)
        return bool(self._songs(state, data) or fight.own.get(song.HOLDING) or fight.counts.get("verse"))

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        ready = state.fight is not None and state.fight.own.get(self.READY)
        return AGAIN if ready and self._runs(state, data) else ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        note(sim, self.READY, None)
        mark(sim, self.ENDS)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The song ends once the move it saved is done, so that move still has it."""
        state, data = sim.state, sim.rules.data
        if not marked(state, self.ENDS):
            return []
        note(sim, self.ENDS, None)
        up = running(state, data)
        if songs := self._songs(state, data):
            effects.ended(sim, songs[0])
            return [f"{songs[0].name} ends with the big finish."]
        if fight_of(state).own.get(song.HOLDING):
            if "note" in up:
                move_stock(sim, up["note"], 0)
            note(sim, song.HOLDING, None, tag="Your note ends")
            return ["The held note ends with the big finish."]
        if "verse" in up and fight_of(state).counts.get("verse"):
            move_stock(sim, up["verse"], 0)
            return ["The verses end with the big finish."]
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name} ready"] if fight_of(state).own.get(self.READY) else []


class LendLuck(Joined):
    LENT = "lent_luck"  # On the fight: the rolls it still helps.

    def _rolls(self, state: GameState) -> int:
        return (state.fight.own.get(self.LENT) or 0) if state.fight is not None else 0

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.LENT, row.params["rolls"])
        return [f"The character's next {row.params['rolls']} rolls are rolled twice."]

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        return TWICE if self._rolls(state) else ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        note(sim, self.LENT, self._rolls(sim.state) - 1 or None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._rolls(state)
        return [f"{row.name}: {left} roll{'s' if left > 1 else ''}"] if left else []


class BoilTheBlood(Joined):
    WILD = "boiling"  # On a foe: the last exchange in which its blood boils.

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        if _left(state, foe.own.get(self.WILD)):
            return f"{foe.name}'s blood boils already"
        return None if foe.conditions.get(BLEEDING) else f"{row.name} works only on a bleeding foe"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, self.WILD, fight_of(sim.state).exchange + row.params["turns"] - 1, blow.foe)
        return [f"{blow.foe.name} goes wild: it hits harder, and each attack it makes hurts it."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        wild = _left(state, foe.own.get(self.WILD))
        return percent * (100 + row.params["more"]) // 100 if wild else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            if foe.hp and _left(sim.state, foe.own.get(self.WILD)):
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = _left(state, foe.own.get(self.WILD))
        return {"boiling": left} if left else {}


# Outside a fight --------------------------------------------------------------------------------------------


class HiddenRoom(Joined):
    def _open(self, state: GameState, row: OwnThing) -> bool:
        return state.minutes < int(state.skill_notes.get(row.id, {}).get("until", 0))

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if state.rift is not None:
            return "no room can be opened inside a rift"
        return "your hidden room is still open" if self._open(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: open until dawn", until=rare_story.dawn(sim.state))
        return (
            f"A small room opens here, for up to {row.params['people']} people. Nobody outside can see it or "
            "find it, so nothing interrupts a short or full rest in it. It closes at dawn."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        if not self._open(state, row):
            return ""
        return "Your hidden room is open until dawn. Nobody outside can find it or interrupt a rest in it."


class SpiritHelper(Joined):
    HANDED = "spirit_handed"  # On the fight: it has handed something over.

    def _here(self, state: GameState, row: OwnThing) -> bool:
        return state.minutes < int(state.skill_notes.get(row.id, {}).get("until", 0))

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return "a spirit helps you already" if self._here(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        until = sim.state.minutes + row.params["hours"] * 60
        remember(sim, row, f"{row.name}: here for {row.params['hours']} hours", until=until)
        return (
            f"A small spirit comes, and stays {row.params['hours']} hours. It fetches, carries, opens doors "
            "that are not locked and keeps watch. It can't fight."
        )

    def hands_over(self, sim: Simulation, row: OwnThing) -> str | None:
        if not self._here(sim.state, row) or fight_of(sim.state).own.get(self.HANDED):
            return None
        note(sim, self.HANDED, 1)
        return f"{row.name}: the spirit hands it over"

    def lasts(self, state: GameState, row: OwnThing) -> str:
        if not self._here(state, row):
            return ""
        return (
            "A small spirit fetches, carries and keeps watch, so nobody can surprise you in your sleep. Once "
            "in each fight it hands you an item, and using that item does not take your move."
        )


class HostATeacher(Joined):
    EXPERTS: ClassVar = {"climber": "athletics", "healer": "medicine", "thief": "stealth", "scholar": "lore"}

    def _who(self, target: str) -> str | None:
        return next((who for who in self.EXPERTS if who in target.lower()), None)

    def _guest(self, state: GameState, row: OwnThing) -> str | None:
        return state.skill_notes.get(row.id, {}).get("guest")

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        who, notes = self._who(target), state.skill_notes.get(row.id, {})
        if self._guest(state, row):
            return "an expert sits with you already, until your next full rest"
        if who is None:
            return f"target must name one of: {', '.join(self.EXPERTS)}"
        back = notes.get(f"{who}_back", 0)
        return f"the {who} won't come again before day {back}" if state.day < back else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        who = self._who(target)
        assert who is not None  # `no_use` refused any other.
        kind = self.EXPERTS[who].capitalize()
        remember(sim, row, f"{row.name}: a {who}, until your next full rest", guest=who, seen=None)
        return (
            f"A dead {who} sits with the character until the next full rest and helps with every {kind} "
            f"roll. It asks one thing: to see its work done, with at least one {kind} roll before then."
        )

    def _helps(self, state: GameState, row: OwnThing, check: Check) -> bool:
        who = self._guest(state, row)
        return who is not None and check.category == self.EXPERTS[who]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return row.params["bonus"] if self._helps(state, row, check) else 0

    def rolled(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        if self._helps(sim.state, row, check) and not sim.state.skill_notes[row.id].get("seen"):
            remember(sim, row, seen=1)

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        who = self._guest(sim.state, row)
        if who is None:
            return
        if sim.state.skill_notes[row.id].get("seen"):
            remember(sim, row, f"The {who} leaves, content", guest=None, seen=None)
            return
        back = sim.state.day + row.params["away"]
        said = f"The {who} saw no work done, and won't come again before day {back}"
        remember(sim, row, said, guest=None, **{f"{who}_back": back})

    def lasts(self, state: GameState, row: OwnThing) -> str:
        who = self._guest(state, row)
        if who is None:
            return ""
        kind = self.EXPERTS[who].capitalize()
        seen = state.skill_notes[row.id].get("seen")
        asks = "It has seen its work done." if seen else f"It asks for at least one {kind} roll before then."
        return (
            f"A dead {who} sits with you until your next full rest: {kind} rolls get "
            f"{adds(row.params['bonus'])}. {asks}"
        )


RULES: dict[str, Joined] = {  # By skill id.
    "mark_with_light": MarkWithLight(),
    "unseen_by_one": UnseenByOne(),
    "do_no_harm": DoNoHarm(),
    "final_mercy": FinalMercy(),
    "move_by_thought": MoveByThought(),
    "marching_song": MarchingSong(),
    "big_finish": BigFinish(),
    "lend_luck": LendLuck(),
    "boil_the_blood": BoilTheBlood(),
    "hidden_room": HiddenRoom(),
    "spirit_helper": SpiritHelper(),
    "host_a_teacher": HostATeacher(),
}
