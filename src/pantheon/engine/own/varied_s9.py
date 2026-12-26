"""The Common skills of Mind, Song, Shadow, Binding and Space that were copies (MF16.S9b, D-251;
docs/specs/varied-skills/s9.md). Their numbers are in `world/data/adapted/mf16_s9.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A foe that a rule here stops
on a later turn is noted as stopped in that turn (`_stop_until`), so no rule can stop it again too soon."""

from __future__ import annotations

from pantheon.engine import adapted_talents, effects, foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active
from pantheon.engine.magic import CLEAN, HELD, guarding, weak_to
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    OUT,
    RUNS,
    STAYS,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    can_stop,
    fight_of,
    heal,
    lose,
    lose_hp,
    mark,
    marked,
    may_stop,
    note,
    put,
    remember,
    stops,
    turns_left,
    turns_word,
)
from pantheon.engine.own.promises import Clean
from pantheon.engine.own.shared import named, naming, set_next
from pantheon.engine.state import AWAY, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

DISARMED = "disarmed"
ATTACK, BLOCK = "attack", "block"  # What Suggestion and Hex name.
STRIKE, GUARD = "strike", "guard"  # The foe's plain attack and its block, as `combat.yaml` calls them.
ON = "on"  # What a skill keeps between fights is there.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _others(state: GameState, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(state).reachable if f is not foe]


def _stop_until(sim: Simulation, foe: Foe, key: str, last: int) -> bool:
    """The rule under `key` stops this foe up to the exchange `last`, if nothing did a short while ago."""
    if not can_stop(sim, foe):
        return False
    note(sim, key, last, foe)
    note(sim, "stopped", last, foe)
    return True


def _is_on(state: GameState, row: OwnThing) -> bool:
    return bool(state.skill_notes.get(row.id, {}).get(ON))


# Mind -------------------------------------------------------------------------------------------------------

CUT = "cut the thread"
THREAD = "fates_thread"  # On the fight: the roll that is seen is this skill's to throw away.
PARRIED = "mindsight"  # Marked by a clean block.
LEARNED = "learned_"  # Before a move's id, on a foe: the character knows that attack of it.
FOOL, FOOLED = "fool", "fooled"  # The order, and on a foe the last exchange in which it is.
LASHED = "lashed"  # On a foe: the exchange in which its heavy attack goes at the other one.


class DreadWord(Joined):
    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, row.id, 1)
        return ["The other foes heard the word."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        heard = check.move == "settle" and state.fight is not None and row.id in state.fight.own
        return row.params["bonus"] if heard else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: the foes are easier to talk down"] if row.id in fight_of(state).own else []


class ForeseenBlow(Joined):
    """What is kept is the exchange in which the attack misses."""

    may_leave_out = True

    def _waits(self, state: GameState, row: OwnThing) -> int:
        return turns_left(state, fight_of(state).own.get(row.id))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        waits = skill.id == row.id and self._waits(state, row)
        return f"{row.name}: the turn you foresaw has not passed yet" if waits else None

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(str(n) for n in range(1, row.params["turns"] + 1)) if not self._waits(state, row) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        when = "next turn" if choice == "1" else f"{choice} turns from now"
        return [f"The first attack on you {when} misses."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + int(sim.choice or 1))
        return []

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not marked(sim.state, row.id):
            return None
        note(sim, row.id, None)
        return f"{foe.name}'s attack misses: the character saw it coming."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._waits(state, row)
        when = "this turn" if left == 1 else "next turn" if left == 2 else f"in {left - 1} turns"
        return [f"{row.name}: the first attack on you misses, {when}"] if left else []


class FatesThread(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        adapted_talents.see_roll(sim, row.name)
        note(sim, THREAD, 1)
        return []

    def _seen(self, state: GameState) -> int:
        roll = adapted_talents.next_roll(state) if state.fight is not None else None
        return roll or 0 if THREAD in fight_of(state).own else 0

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (CUT,) if self._seen(state) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["The roll you saw is thrown away, and you make a new one."]

    def before_roll(self, sim: Simulation, row: OwnThing, choice: str | None) -> None:
        if choice == CUT:
            adapted_talents.roll_used(sim)

    def rolled(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        if sim.state.fight is not None:
            note(sim, THREAD, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        roll = self._seen(state)
        return [f"{row.name}: with your next roll, {adapted_talents.worth(roll)}"] if roll else []


class Suggestion(Clean):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (ATTACK, BLOCK)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = "makes a plain attack" if choice == ATTACK else "blocks"
        return [f"On its next turn the foe {does}."]

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        move = GUARD if sim.choice == BLOCK else STRIKE
        if not set_next(sim, foe, move, row.name):
            return [f"{foe.name} has made up its mind, and doesn't listen."]
        return [f"{foe.name} takes it for an idea of its own."]


class MindBlank(Joined):
    """What is kept is the chances gained so far, 0 as it begins."""

    MINUTES = 60

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if row.id not in fight_of(sim.state).own:
            note(sim, row.id, 0)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        had = fight_of(sim.state).own.get(row.id)
        if had is None:
            return
        if turn.damage:
            note(sim, row.id, None, tag=f"{row.name}: the pain breaks your calm")
        else:
            note(sim, row.id, min(row.params["most"], had + row.params["bonus"]))

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return state.fight.own.get(row.id, 0) if state.fight is not None else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        had = fight_of(state).own.get(row.id)
        return [f"{row.name}: {had} more chances in 100 on every roll"] if had else []

    def _open(self, state: GameState, row: OwnThing) -> bool:
        return state.minutes < int(state.skill_notes.get(row.id, {}).get("until", 0))

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return "your mind is empty already" if self._open(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        until = sim.state.minutes + self.MINUTES
        remember(sim, row, f"{row.name}: nobody can read your mind for an hour", until=until)
        return "For an hour nobody can read the character's mind, or tell that they are lying."

    def lasts(self, state: GameState, row: OwnThing) -> str:
        return "Nobody can read your mind, or tell that you are lying." if self._open(state, row) else ""


class MindsightParry(Joined):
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
        if skill.id == row.id and outcome in CLEAN:
            mark(sim, PARRIED)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if marked(sim.state, PARRIED) else ():
            note(sim, LEARNED + foe.intent, 1, foe)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * row.params["percent"] // 100 if foe.own.get(LEARNED + foe.intent) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        kinds = {STRIKE: "you know its plain attack", HEAVY: "you know its heavy attack"}
        return {said: 1 for kind, said in kinds.items() if foe.own.get(LEARNED + kind)}


class ConfusingAura(Joined):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        two = naming(FOOL, fight_of(state).reachable, 2)
        return tuple(o for o in two if len(o.split()) == 3)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        two = " and ".join(f.name for f in named(state, choice, FOOL))
        return [f"{two} take each other for you, this turn and the next."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        up = fight_of(sim.state).reachable
        pair = named(sim.state, sim.choice, FOOL) or up[:2]
        if len(up) < 2:
            return []
        now, words = _now(sim.state), []
        for foe in pair:
            strikes = effects.facts(sim.rules.data, foe, fight_of(sim.state)).intent == HEAVY
            if not _stop_until(sim, foe, FOOLED, now + row.params["turns"] - 1):
                words.append(f"{foe.name} was stopped a short while ago, and isn't fooled.")
                continue
            words.append(f"{foe.name} goes for the wrong one.")
            if strikes:
                note(sim, LASHED, now, foe)
        return words

    def _fooled(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(FOOLED))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._fooled(state, foe) else percent

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or blow.felled or not self._fooled(sim.state, blow.foe):
            return []
        note(sim, FOOLED, None, blow.foe)
        return [f"{blow.foe.name} sees clearly again."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        now = _now(sim.state)
        two = [f for f in fight_of(sim.state).standing if self._fooled(sim.state, f)]
        for by in [f for f in two if f.own.get(LASHED) == now]:
            for foe in [f for f in two if f is not by and f.hp]:
                lose(sim, foe, row.params["hits"], f"{by.name}'s own attack", by.hit_hp)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._fooled(state, foe)
        return {"takes another for you": left} if left else {}


# Song -------------------------------------------------------------------------------------------------------

HALT, DROP, SPEAK = "halt", "drop", "speak"
SAID = "said_"  # Before a word, on a foe: it has been said to it.
RINGS = "rings"  # On a foe: the last exchange in which it does.
SONG = "song"


class Lullaby(Lasting):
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
        if skill.id == row.id and outcome is not Outcome.FAILURE:
            self.lasts_to(sim, row, row.params["exchanges"])
        return []

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state, row) and not turn.hitters:
            heal(sim, row.params["percent"], row.name, skill=True)


class CommandVoice(Clean):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        up = fight_of(state).reachable
        return tuple(w for w in (HALT, DROP, SPEAK) if any(not f.own.get(SAID + w) for f in up))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        spent = skill.id == row.id and not self.options(state, data, row, skill)
        return f"{row.name}: every foe has heard every word" if spent else None

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        foe = next((f for f in fight_of(state).foes if f.id == target), None)
        heard = foe is not None and foe.own.get(SAID + choice)
        return f"{foe.name} has heard {choice} already" if foe is not None and heard else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            HALT: "The foe can't attack this turn.",
            DROP: "The foe lets go of what it holds.",
            SPEAK: "The foe says what it is weak to, and what it will do.",
        }
        return [does[choice]]

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        return choice not in (DROP, SPEAK)

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        word = sim.choice or HALT
        note(sim, SAID + word, 1, foe)
        if word == DROP:
            return [_put(sim, row, foe, DISARMED, row.params["turns"])]
        if word == SPEAK:
            from pantheon.engine import combat  # It draws the foes' moves, and is built on this package.

            label = sim.rules.data.affinities.label
            weak = " and ".join(label(a) for a in weak_to(sim.rules.data, foe))
            said = f"{foe.name} is weak to {weak}." if weak else f"{foe.name} is weak to no affinity."
            return [said, *combat.show_moves(sim, foe, row.params["ahead"], row.name)]
        return []


class BellsongBlow(Joined):
    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return skill is not None and skill.id == row.id

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.seen.guarding:
            return []
        for foe in _others(sim.state, blow.foe):
            lose(sim, foe, row.params["hits"], row.name)
        return [f"{blow.foe.name}'s shield rings like a bell."]


class StrikeTheBell(BellsongBlow):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.foe.hp:
            note(sim, RINGS, _now(sim.state) + row.params["exchanges"] - 1, blow.foe)
        return []

    def _rings(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(RINGS))

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words = super().after_hit(sim, row, blow)
        if blow.skill is None or SONG not in blow.skill.affinities or not blow.hits:
            return words
        for foe in [f for f in _others(sim.state, blow.foe) if self._rings(sim.state, f)]:
            note(sim, RINGS, None, foe)
            lose(sim, foe, row.params["hits"], row.name)
            words.append(f"{foe.name} rings with the song.")
        return words

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._rings(state, foe)
        return {"rings": left} if left else {}


# Shadow -----------------------------------------------------------------------------------------------------

DUSK = "dusk"  # On a foe: its next attack is weaker.
LOST = "lost_sight"  # On a foe: the exchange in which it can't find the character.
UNHEARD = "unheard"  # On the fight: the exchange in which no foe has noticed the character.


class FistfulOfDusk(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep the dark out."""
        if blow.foe.hp:
            note(sim, DUSK, 1, blow.foe)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["percent"]) // 100 if foe.own.get(DUSK) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            note(sim, DUSK, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"dark in its eyes": 1} if foe.own.get(DUSK) else {}


class SmokeVeil(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not marked(sim.state, row.id):
            return
        for foe in [f for f in fight_of(sim.state).reachable if f not in turn.hitters]:
            _stop_until(sim, foe, LOST, _now(sim.state) + row.params["turns"])

    def _lost(self, state: GameState, foe: Foe) -> bool:
        return turns_left(state, foe.own.get(LOST)) > 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._lost(state, foe) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"has lost sight of you": 1} if self._lost(state, foe) else {}


class SilentSteps(Joined):
    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return RUNS

    def got_away(self, sim: Simulation, row: OwnThing) -> None:
        remember(sim, row, f"{row.name}: nobody heard you go", on=1)

    def started(self, sim: Simulation, row: OwnThing) -> None:
        if _is_on(sim.state, row):
            remember(sim, row, on=None)
            note(sim, UNHEARD, _now(sim.state), tag=f"{row.name}: no foe has noticed you yet")

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if marked(state, UNHEARD) else percent

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if _is_on(sim.state, row):
            remember(sim, row, on=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        on = _is_on(state, row)
        return "In your next fight before a full rest, no foe attacks you on the first turn." if on else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: no foe attacks you this turn"] if marked(state, UNHEARD) else []


# Binding ----------------------------------------------------------------------------------------------------

FROM = "from"
HEXED = {ATTACK: "hex_attack", BLOCK: "hex_block"}  # On a foe: the times it still pays for it.
CHAINED, HOLDS = "chained", "chain_holds"  # On a foe, its last exchange; marked in a turn with no attack.
SEAL, ON_SEAL = "seal", "on_seal"  # The exchange it was drawn in; on a foe that has stepped on it.
CLOSE = "close the seal"


class ReturnedInKind(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        from pantheon.engine import combat  # It is built on this package.

        if not marked(sim.state, row.id) or not (by := [f for f in turn.hitters if f.hp]):
            return
        state, data = sim.state, sim.rules.data
        hard = {f.id: combat.blow_percent(state, data, f) for f in by}
        foe = max(by, key=lambda f: hard[f.id])
        most = row.params["most"] * foe_hp.hit(state, data)
        lose_hp(sim, foe, min(most, data.combat.blow_cost(state.tier, hard[foe.id])), row.name)


class LoosenAndTie(Joined):
    def _loose(self, state: GameState, data: GameData) -> list[tuple[str, Foe]]:
        """What can be moved: not what only one skill of its own puts on a foe, nor what stops a foe while no
        other foe may be stopped."""
        up = fight_of(state).reachable
        free = [f for f in up if may_stop(state, data, f)]
        return [
            (name, foe)
            for foe in up
            for name, left in foe.conditions.items()
            if left > 0
            and name in SPREADABLE
            and len(up) > 1
            and (not stops(data, name) or any(f is not foe for f in free))
        ]

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(f"{name} {FROM} {foe.id}" for name, foe in self._loose(state, data))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        empty = skill.id == row.id and not self._loose(state, data)
        return "no foe has a condition that you can move to another foe" if empty else None

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        same = choice.split()[-1] == target
        return "aim it at another foe than the one that has the condition" if same else None

    def aims(self, skill: Skill) -> bool:
        return True

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        name, _, foe_id = choice.split()
        foe = next(f for f in fight_of(state).foes if f.id == foe_id)
        return [f"{foe.name} has it for {turns_word(foe.conditions.get(name, 0))} more."]

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return STAYS

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        assert sim.choice is not None
        name, _, foe_id = sim.choice.split()
        foes = {f.id: f for f in fight_of(sim.state).foes}
        foe, to = foes[foe_id], foes[target or ""]
        left = foe.conditions.get(name, 0)
        if not left:
            return []
        if stops(sim.rules.data, name) and not can_stop(sim, to):
            return [f"{to.name} can't be stopped again so soon, so it stays on {foe.name}."]
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": name})
        return [_put(sim, row, to, name, left)]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return "One knot or rope that the character can see comes undone."


class Hex(Clean):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (ATTACK, BLOCK)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = "attacks you" if choice == ATTACK else "blocks"
        return [f"The foe pays for each of the next {row.params['times']} times it {does}."]

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        named_thing = sim.choice or ATTACK
        note(sim, HEXED[named_thing], row.params["times"], foe)
        return [f"{foe.name} is hexed: to {named_thing} will hurt it."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            did = {ATTACK: foe in turn.hitters, BLOCK: guarding(sim.rules.data, foe)}
            for thing, key in HEXED.items():
                if did[thing] and (left := foe.own.get(key, 0)) and foe.hp:
                    note(sim, key, left - 1 or None, foe)
                    lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {f"hexed if it {t}s": foe.own[key] for t, key in HEXED.items() if foe.own.get(key)}


class LuckyCharm(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if not _is_on(sim.state, row):
            remember(sim, row, f"{row.name}: tied", on=1)
        return []

    def near(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return row.params["near"] if _is_on(state, row) else 0

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        remember(sim, row, f"{row.name}: it saved your roll, and breaks", on=None)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return "you have a charm tied already" if _is_on(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        self.cast(sim, row, [], None)
        return "The character ties a charm. It saves the next roll that fails by a little."

    def lasts(self, state: GameState, row: OwnThing) -> str:
        near = "Your next roll that fails by a little is a Success at a cost instead, and the charm breaks."
        return near if _is_on(state, row) else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: tied"] if _is_on(state, row) else []


class ChainboundParry(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def _left(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(CHAINED))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not marked(sim.state, row.id):
            return
        for foe in turn.hitters:
            long = row.params["elite" if foe.threat == "elite" else "turns"]
            if foe.hp and _stop_until(sim, foe, CHAINED, _now(sim.state) + long):
                return

    def _chained(self, state: GameState) -> list[Foe]:
        """Not in the turn the chain goes on, when the foe has attacked already."""
        return [f for f in fight_of(state).reachable if self._left(state, f)]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        held = self._chained(sim.state)
        if not act.last or "attack" in (act.kind, act.first) or not held:
            return []
        mark(sim, HOLDS)
        return [f"The chain holds {f.name} back." for f in held]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if marked(state, HOLDS) and self._left(state, foe) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._left(state, foe) > 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, foe)
        return {"chained": left} if left else {}


class BindingSeal(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        for foe in fight_of(sim.state).foes:
            note(sim, ON_SEAL, None, foe)
        note(sim, SEAL, _now(sim.state))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if SEAL in fight_of(sim.state).own:
            for foe in turn.hitters:
                note(sim, ON_SEAL, 1, foe)

    def _on_it(self, state: GameState) -> list[Foe]:
        fight = fight_of(state)
        drawn = 0 < fight.own.get(SEAL, 0) < fight.exchange
        return [f for f in fight.reachable if f.own.get(ON_SEAL)] if drawn else []

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (CLOSE,) if self._on_it(state) else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != CLOSE:
            return []
        held = self._on_it(sim.state)
        note(sim, SEAL, None)
        for foe in fight_of(sim.state).foes:
            note(sim, ON_SEAL, None, foe)
        return ["The seal closes.", *(_put(sim, row, f, HELD, row.params["exchanges"]) for f in held)]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        held = " and ".join(f.name for f in self._on_it(state))
        return [f"First the seal closes on {held}, and is then gone."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if SEAL not in fight_of(state).own:
            return []
        return [f"{row.name}: you can close it with any move" if self._on_it(state) else f"{row.name}: drawn"]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"on your seal": 1} if foe.own.get(ON_SEAL) else {}


# Space ------------------------------------------------------------------------------------------------------

LEAVE, BEHIND = "out", "behind"  # What Blink does; the second also on a foe: the last turn it holds.
REACHES, SHARE = "block_reaches", "block_share"  # The exchange it reaches into, and the percent it stops.
UNWOVEN, KEPT = "unwoven", "kept_magic"  # On a foe: its attack is undone; on the fight: its affinity.
SHUT, HOLD = "shut", "hold"
DOOR, DOOR_HOLDS = "door", "door_holds"  # Marked by the block, with the choice; the foe that is stuck.
PAIN = "own_spread_the_pain"  # The effect that spreads the harm.


class Blink(Joined):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (LEAVE, *naming(BEHIND, fight_of(state).reachable))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == LEAVE:
            return ["You leave the fight."]
        return ["Its attack misses you this turn, and it can't block your next attack on it."]

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return OUT if choice in (None, LEAVE) else STAYS

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        there = named(sim.state, sim.choice, BEHIND)
        for foe in there:
            note(sim, row.id, _now(sim.state), foe)
            note(sim, BEHIND, _now(sim.state) + row.params["turns"], foe)
        return [f"The character stands behind {f.name}." for f in there]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        there = foe.own.get(row.id) == _now(sim.state)
        return f"{foe.name} attacks where the character stood." if there else None

    def _behind(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(BEHIND))

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._behind(state, foe) > 0

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, BEHIND, None, blow.foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._behind(state, foe)
        return {"you are behind it": left} if left else {}


def _blocked(sim: Simulation, row: OwnThing) -> int:
    """The percent that this skill's own block stops, this turn."""
    mine = (p for t, p in reversed(sim.events) if t == "form_applied" and p.get("skill") == row.id)
    return int(next(mine, {}).get("block_percent", 0))


class CrookedSpace(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, REACHES, _now(sim.state) + 1)
        note(sim, SHARE, _blocked(sim, row) * row.params["half"] // 100)
        return []

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not marked(state, REACHES):
            return percent, ""
        share = fight_of(state).own.get(SHARE, 0)
        return percent * (100 - share) // 100, f"{row.name} still takes {share} percent off the attacks."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        share = fight_of(state).own.get(SHARE, 0) if marked(state, REACHES) else 0
        return [f"{row.name}: attacks on you do {share} % less damage this turn"] if share else []


class FoldedEdge(Joined):
    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return skill is not None and skill.id == row.id

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is not None and act.skill.id == row.id:
            mark(sim, row.id)
        return []

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not marked(state, row.id):
            return percent, ""
        less = row.params["percent"]
        return percent * (100 - less) // 100, f"Only the character's arm is there: {less} percent less."


class Counterspell(Joined):
    def aims(self, skill: Skill) -> bool:
        return True

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if foe.affinity else f"{foe.name} has no affinity, so there is no magic to undo"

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
        foe = next((f for f in fight_of(sim.state).standing if f.id == target), None)
        if skill.id != row.id or foe is None:
            return []
        if outcome is Outcome.FAILURE:
            return [f"The magic of {foe.name} slips away."]
        note(sim, UNWOVEN, _now(sim.state), foe)
        if outcome not in CLEAN or foe.affinity is None:
            return [f"{foe.name}'s attack comes to nothing."]
        note(sim, KEPT, foe.affinity)
        return [f"{foe.name}'s attack comes to nothing, and the character keeps its magic."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(UNWOVEN) == _now(state) else percent

    def counts_as(self, state: GameState, row: OwnThing, skill: Skill | None) -> tuple[str, ...]:
        kept = fight_of(state).own_words.get(KEPT)
        attacks = skill is None or skill.form in ("strike", "bolt")
        return (kept,) if kept and attacks else ()

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, KEPT, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        kept = fight_of(state).own_words.get(KEPT)
        return [f"{row.name}: your next attack is also {data.affinities.label(kept)}"] if kept else []


class PortalGuard(Joined):
    may_leave_out = True

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (SHUT, HOLD)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = "loses HP" if choice == SHUT else "can't attack next turn"
        return [f"The first foe that attacks you {does}."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        note(sim, DOOR, sim.choice or SHUT)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        first = next((f for f in turn.hitters if f.hp), None)
        if not marked(sim.state, row.id) or first is None:
            return
        if fight_of(sim.state).own_words.get(DOOR) == HOLD:
            note(sim, DOOR_HOLDS, first.id)
        else:
            lose(sim, first, row.params["hits"], row.name)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight, turns = fight_of(sim.state), row.params["exchanges"]
        foe = next((f for f in fight.standing if f.id == fight.own_words.get(DOOR_HOLDS)), None)
        note(sim, DOOR_HOLDS, None)
        if foe is None or not can_stop(sim, foe):
            return []
        return [Later(foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]


class SpreadThePain(Joined):
    """The harm itself is a shared `hold`; this is what an attack that hits does to it."""

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        gone = effects.cancel_harm(sim, PAIN, row.name)
        return [f"{gone} HP of the pain never comes."] if gone else []


# The conditions that Loosen and Tie can move: the shared ones, not what one skill turns its own foe into.
SPREADABLE = (
    HELD, "burning", "blinded", "shaken", "chilled", "prone", "bleeding", "frightened", "confused", "cursed",
    "withered", "lulled", "sundered", DISARMED, "poisoned", "dismayed", "drowning", "winded", "pinned",
    "off_guard",
)  # fmt: skip
assert AWAY not in SPREADABLE

RULES: dict[str, Joined] = {
    "dread_word": DreadWord(),
    "foreseen_blow": ForeseenBlow(),
    "x_seer_fate_s_thread": FatesThread(),
    "y_suggestion": Suggestion(),
    "y_mind_blank": MindBlank(),
    "mindsight_parry": MindsightParry(),
    "crowded_room": ConfusingAura(),
    "mending_hum": Lullaby(),
    "x_cantor_command_voice": CommandVoice(),
    "bellsong_blow": BellsongBlow(),
    "strike_the_bell": StrikeTheBell(),
    "pinch_of_night": FistfulOfDusk(),
    "veil_of_soot": SmokeVeil(),
    "y_silent_steps": SilentSteps(),
    "debt_ward": ReturnedInKind(),
    "slip_the_knot": LoosenAndTie(),
    "x_hexer_hex": Hex(),
    "y_lucky_charm": LuckyCharm(),
    "chainbound_parry": ChainboundParry(),
    "sealed_step": BindingSeal(),
    "short_fold": Blink(),
    "bent_path": CrookedSpace(),
    "edge_of_the_fold": FoldedEdge(),
    "x_arcanist_counterspell": Counterspell(),
    "bad_door": PortalGuard(),
    "spread_the_pain": SpreadThePain(),
}
