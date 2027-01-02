"""The changes of a unique Talent: what each does once its moment has come (D-261).

A change begins at the end of the turn, unless the player has something to choose (`CHOSEN`): then it waits
for their next move, whose `talent_says` brings the choice as `<change>:<what>`, and without one the engine
takes the plainest. Some leave a thing to use later (`later_words`). What a change does to the attacks, the
sizes and the rolls of the turns that follow is read from `kept.py`; what it does by itself is in `fights.py`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from pantheon.engine import affinity, foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.state import Foe, GameState, UniqueDue
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.engine.unique import kept as keeps
from pantheon.engine.unique import parts
from pantheon.world.schemas import GameData, Skill

EMBERS = 3  # The most that can be held.
EMBER, THROW, VENOM, BITE = 75, 25, 15, 15  # Percent of what a plain attack does.
FALLS = {1: 50, 2: 95, 3: 145}  # Arrival, by the turns until it lands.
DAWN = 6  # One part in so many of all their HP.
SAND, LEAST_BACK = 8, 10  # Dune's share; and the least part of their HP for which HP comes back (Rewind).
STRIKE, HEAVY, GUARD = "strike", "heavy", "guard"
_WHOLE, _HALF, _DOOR = 100, 50, 67  # Percent less damage.
_FOREVER = 99


def hurt(sim: Simulation, foe: Foe | None, amount: float, name: str) -> list[str]:
    """The foe loses this much HP to the Talent. Returns the words."""
    if foe is None or not foe.hp or amount <= 0:
        return []
    got = foe_hp.cut(sim, foe, math.ceil(amount), source=keeps.SOURCE, tag=name)
    if not got.damage:
        return []
    left = f"has {foe.hp} left" if foe.hp else "is down"
    return [f"{name}: {foe.name} loses {got.damage} HP and {left}."]


def heal(sim: Simulation, amount: float, name: str) -> list[str]:
    """The character gets back up to this much HP. Returns the words."""
    more = min(math.ceil(amount), sim.state.mendable)
    if more <= 0:
        return []
    sim.emit("effect_applied", {"kind": "heal", "amount": more, "source": keeps.SOURCE, "reason": name})
    return [f"{name}: {more} HP comes back."]


def plain(sim: Simulation) -> int:
    """The HP a plain attack takes."""
    return foe_hp.hit(sim.state, sim.rules.data)


# Whom it is for ---------------------------------------------------------------------------------------------


def _danger(state: GameState, data: GameData, foe: Foe) -> int:
    from pantheon.engine import combat  # It reads this package.

    return combat.blow_percent(state, data, foe)


def worst(sim: Simulation, foes: Sequence[Foe]) -> Foe | None:
    """The foe whose attack would cost the most; of equals, the one with the most HP."""
    return max(foes, key=lambda f: (_danger(sim.state, sim.rules.data, f), f.hp), default=None)


def weakest(foes: Sequence[Foe]) -> Foe | None:
    return min(foes, key=lambda f: f.hp, default=None)


def strongest(foes: Sequence[Foe]) -> Foe | None:
    return max(foes, key=lambda f: f.hp, default=None)


def _foes(sim: Simulation) -> list[Foe]:
    fight = sim.state.fight
    return fight.standing if fight is not None else []


def _named(sim: Simulation, said: Sequence[str]) -> list[Foe]:
    """The foes these words name, in the order they were said."""
    return [f for i in said for f in _foes(sim) if f.id == i]


def _open(foe: Foe, turns: int) -> dict[str, int]:
    """It can't block for so many turns, this one counted."""
    return {keeps.OPEN: max(turns, foe.own.get(keeps.OPEN, 0))}


def stop(sim: Simulation, foe: Foe, name: str, *, half: bool, turns: int = 1) -> None:
    """It can't attack this turn; `half`: it does, for half the damage."""
    keeps.cut(sim, _HALF if half else _WHOLE, foe, turns)
    how = "does half damage" if half else "can't attack"
    keeps.note(sim, f"{name}: {foe.name} {how} this turn")


# Those that begin by themselves -----------------------------------------------------------------------------


def _last_skill(sim: Simulation, forms: Sequence[str]) -> Skill | None:
    """The last skill the character used in the fight that has one of these forms."""
    state, kept = sim.state, keeps.of(sim.state)
    turns = kept.turns if kept is not None else []
    for turn in reversed(turns):
        for move in reversed(turn.moves):
            row = skill_data(state, sim.rules.data, move.skill) if move.skill else None
            if row is not None and row.form in forms:
                return row
    return None


def _seed(sim: Simulation, name: str) -> bool:
    row = _last_skill(sim, (*parts.CASTS, *parts.GUARDS))
    if row is None:
        return False
    keeps.due(sim, UniqueDue(turn=keeps.turn(sim.state) + 1, what="seed", skill=row.id))
    keeps.note(sim, f"{name}: a copy of {row.name} goes off by itself in two turns")
    return True


def _echo(sim: Simulation, name: str) -> bool:
    """Every foe does again what it did, and the move comes back at half strength."""
    state, kept = sim.state, keeps.of(sim.state)
    if kept is None or not kept.turns:
        return False
    turn = kept.turns[-1]
    again = {f.id: turn.shown[f.id] for f in _foes(sim) if f.id in turn.shown}
    dealt = kept.nums.get("dealt", 0)
    move = turn.moves[-1] if turn.moves else None
    now = keeps.turn(state)
    if move is not None and move.move == "attack" and dealt:
        keeps.due(sim, UniqueDue(turn=now, what="echo", foe=move.target or "", amount=math.ceil(dealt / 2)))
    elif move is not None and move.move == "guard" and move.outcome != Outcome.FAILURE.value:
        keeps.cut(sim, _HALF)
    elif turn.healed:
        keeps.due(sim, UniqueDue(turn=now, what="echo_heal", amount=math.ceil(turn.healed / 2)))
    keeps.save(sim, f"{name}: the next turn repeats this one", intents=again)
    return True


def _keepsake(sim: Simulation, name: str) -> bool:
    row = _last_skill(sim, [f.id for f in sim.rules.data.forms])
    if row is None or row.pool is None:
        return False
    keeps.set_word(sim, "keepsake", row.id, f"{name}: {row.name} once more, with no price and no wait")
    return True


def _shadow(sim: Simulation, name: str) -> bool:
    foes = _foes(sim)
    if len(foes) == 1:
        keeps.cut(sim, _HALF, foes[0], 2)
        keeps.note(sim, f"{name}: {foes[0].name} does half damage for two turns")
    else:
        keeps.cut(sim, _WHOLE)
        keeps.note(sim, f"{name}: the foes lose sight of you, and none attacks you next turn")
    return True


def _shade(sim: Simulation, name: str) -> bool:
    sim.emit("shade_raised", {"name": name})
    return True


def _ember(sim: Simulation, name: str) -> bool:
    held = keeps.num(sim.state, "ember")
    if held >= EMBERS:
        return False
    keeps.set_num(sim, "ember", held + 1, f"{name}: you hold {held + 1}")
    return True


def _mountain(sim: Simulation, name: str) -> bool:
    tag = f"{name}: for two turns no attack takes more than a tenth of your HP"
    keeps.set_num(sim, "mountain", keeps.turn(sim.state) + 1, tag)
    return True


def _howl(sim: Simulation, name: str) -> bool:
    for foe in _foes(sim):
        stop(sim, foe, name, half=foe.hp * 2 >= foe.max_hp)
    return True


def _dawn(sim: Simulation, name: str) -> bool:
    state = sim.state
    harmed = [*state.strains, *([None] if state.exhausted else [])]
    if not (state.cooldowns or harmed or state.wounds):
        return False
    for stat in harmed:
        sim.emit("backlash_cleansed", {"stat": stat, "name": name})
    heal(sim, state.max_hp / DAWN, name)
    if state.fight is not None:
        keeps.save(sim, f"{name}: every skill is ready again", rested=list(state.cooldowns))
    return True


def _glare(sim: Simulation, name: str) -> bool:
    keeps.cut(sim, _HALF)
    keeps.set_num(sim, "glare", keeps.turn(sim.state), f"{name}: attacks on you do half damage next turn")
    return True


def _refrain(sim: Simulation, name: str) -> bool:
    """The number of the last roll of the turn, once a fight."""
    die = keeps.num(sim.state, "rolled")
    if not die or keeps.num(sim.state, "die") or keeps.num(sim.state, "die_used"):
        return False
    from pantheon.engine import legend_rolls  # It reads rules that read this package.

    keeps.set_num(sim, "die", die, f"{name}: you may use {legend_rolls.worth(die)} again for your next roll")
    return True


def _dune(sim: Simulation, name: str) -> bool:
    more = keeps.num(sim.state, "dune") + math.ceil(sim.state.max_hp / SAND)
    keeps.set_num(sim, "dune", more, f"{name}: sand takes the next {more} HP of damage")
    return True


def _vision(sim: Simulation, name: str) -> bool:
    keeps.cut(sim, _HALF, None, 2)
    own = {f.id: _open(f, 2) for f in _foes(sim)}
    keeps.save(sim, f"{name}: for two turns their attacks do half damage and they can't block", own=own)
    return True


def _rewind(sim: Simulation, name: str) -> bool:
    """HP as it was two turns ago: at the end of the turn before the last."""
    kept, state = keeps.of(sim.state), sim.state
    turns = kept.turns if kept is not None else []
    if not turns:
        return False
    back = turns[-2 if len(turns) > 1 else -1].hp - state.hp
    if back * LEAST_BACK < state.max_hp:  # Too little to spend it on.
        return False
    return bool(heal(sim, back, name))


def _visitor(sim: Simulation, name: str) -> bool:
    keeps.set_num(sim, "visitor", 1, f"{name}: something small and strange bites for you")
    return True


def _next(key: str, words: str) -> Callable[[Simulation, str], bool]:
    """It is for the next turn alone."""

    def begins(sim: Simulation, name: str) -> bool:
        keeps.set_num(sim, key, keeps.turn(sim.state), f"{name}: {words}")
        return True

    return begins


def _waits(key: str, words: str, amount: int = 1) -> Callable[[Simulation, str], bool]:
    """It waits until it is used. One that waits already is not lost on a second."""

    def begins(sim: Simulation, name: str) -> bool:
        if keeps.num(sim.state, key):
            return False
        keeps.set_num(sim, key, amount, f"{name}: {words}")
        return True

    return begins


BEGINS: dict[str, Callable[[Simulation, str], bool]] = {
    "seed": _seed,
    "return": _next("return", "the HP you lose next turn comes back the turn after"),
    "thorns": _waits("thorns", "your next healing hurts a foe too"),
    "step": _next("step", "you get a second move next turn"),
    "spark": _waits("spark", "your next attack that hits goes on to every other foe"),
    "current": _waits("current", "you may move the marks of one foe to another"),
    "reflection": _waits("reflection", "your next skill may count as another affinity"),
    "echo": _echo,
    "keepsake": _keepsake,
    "shadow": _shadow,
    "shade": _shade,
    "bargain": _next("bargain", "next turn you may pay for a skill with HP"),
    "edge": _waits("edge", "the last attack made on you is added to your next one"),
    "shield": _waits("shield", "your next block can't fail"),
    "blaze": _waits("blaze_ready", "you may burn a skill away to double your next attack"),
    "ember": _ember,
    "gust": _next("gust", "if your move fails next turn, you get another"),
    "whirl": _next("whirl", "an attack that hits next turn goes on to another foe"),
    "mountain": _mountain,
    "howl": _howl,
    "fangs": _waits("fangs", "your next attack can't miss"),
    "dawn": _dawn,
    "glare": _glare,
    "memory": _waits("memory", "you may use a skill you never learned"),
    "refrain": _refrain,
    "pocket": _waits("pocket", "you catch the next attack that would hurt you"),
    "door": _waits("door", "a door stays open beside you"),
    "thirst": _waits("thirst", "your next attack that hits heals you"),
    "ghost": _next("ghost", "your spirit helps you next turn"),
    "favour": _waits("favour", "a move that fails succeeds at a cost, once"),
    "impact": _waits("impact", "your next attack that hits goes through a block and does more"),
    "formula": _next("formula", "next turn you may use two skills as one move"),
    "cure": _waits("cure", "the next attack that would hurt you heals you"),
    "dune": _dune,
    "vision": _vision,
    "double": _waits("double", "the next two times you roll, the better of two counts", 2),
    "tool": _waits("tool", "you make a thing, and the first trick with it works"),
    "visitor": _visitor,
    "rewind": _rewind,
}
WITH_NOBODY = ("dawn", "rewind")  # These work at once when the last foe has fallen; the others wait.


# Those the player chooses for -------------------------------------------------------------------------------


def _one(sim: Simulation, said: Sequence[str], otherwise: Foe | None) -> Foe | None:
    return next(iter(_named(sim, said)), otherwise)


def _roots(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, worst(sim, _foes(sim)))
    if foe is not None:
        stop(sim, foe, name, half=foe.threat == "elite")
        keeps.save(sim, own={foe.id: _open(foe, 1)})


def _mask(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, worst(sim, _foes(sim)))
    if foe is not None:
        keeps.on_foe(sim, foe, mask=1)
        keeps.note(sim, f"{name}: {foe.name} takes another foe for you")


def _weight(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, worst(sim, _foes(sim)))
    if foe is not None:
        stop(sim, foe, name, half=False)
        keeps.on_foe(sim, foe, weight=keeps.turn(sim.state))
        keeps.save(sim, own={foe.id: _open(foe, 1)})


def _thought(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, worst(sim, _foes(sim)))
    move = said[1] if len(said) > 1 else "nothing"
    if foe is None:
        return
    if move == "nothing":
        stop(sim, foe, name, half=len(_foes(sim)) == 1)
        keeps.save(sim, own={foe.id: _open(foe, 1)})
    else:
        label = next(i.label for i in sim.rules.data.combat.intents if i.id == move)
        keeps.save(sim, f"{name}: {foe.name} will make {label}", intents={foe.id: move})


def _lullaby(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, strongest(_foes(sim)))
    if foe is None:
        return
    if len(_foes(sim)) == 1:
        keeps.on_foe(sim, foe, half=1)
        keeps.note(sim, f"{name}: {foe.name} gets sleepy, and its next attack does half damage")
        return
    keeps.on_foe(sim, foe, sleep=keeps.turn(sim.state) + 1, sleep_hp=foe.hp)
    keeps.save(sim, f"{name}: {foe.name} falls asleep for two turns", own={foe.id: _open(foe, 2)})


def _chain(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foes = _named(sim, said)
    rest = sorted((f for f in _foes(sim) if f not in foes), key=lambda f: -f.hp)
    pair = [*foes, *rest][:2]
    if len(pair) == 1:
        keeps.on_foe(sim, pair[0], tied=keeps.turn(sim.state))
        keeps.note(sim, f"{name}: this turn {pair[0].name} loses as much HP as it takes from you")
    elif pair:
        tag = f"{name}: what {pair[0].name} or {pair[1].name} loses, the other loses too"
        keeps.set_word(sim, "chain", f"{pair[0].id}:{pair[1].id}", tag)


def _leash(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, worst(sim, _foes(sim)))
    if foe is not None:
        keeps.on_foe(sim, foe, leash=keeps.turn(sim.state))
        keeps.note(sim, f"{name}: {foe.name} can only attack this turn if you attack it")


def _bond(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, strongest(_foes(sim)))
    if foe is not None:
        keeps.on_foe(sim, foe, bond=keeps.turn(sim.state))
        keeps.note(sim, f"{name}: this turn {foe.name} loses two HP for each one you lose")


def _throw(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foes = _named(sim, said)
    rest = [f for f in _foes(sim) if f not in foes]
    pair = [*foes, *sorted(rest, key=lambda f: (f.intent != HEAVY, -f.hp))][:2]
    now = keeps.turn(sim.state)
    for foe in pair:
        keeps.due(sim, UniqueDue(turn=now, what="throw", foe=foe.id, amount=THROW))
    calm = {f.id: STRIKE for f in pair if f.intent == HEAVY}
    at = f" at {pair[1].name}" if len(pair) > 1 else " to the ground"
    keeps.save(sim, f"{name}: you throw {pair[0].name}{at}" if pair else "", intents=calm)


def _venom(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, strongest(_foes(sim)))
    if foe is not None:
        keeps.on_foe(sim, foe, venom=1)
        keeps.note(sim, f"{name}: {foe.name} is poisoned until it spends a turn on it")


DUSTS = ("weapon", "shield", "boots")


def _dust(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, strongest(_foes(sim)))
    what = next((w for w in said if w in DUSTS), DUSTS[0])
    if foe is None:
        return
    if what == "shield":
        keeps.save(sim, own={foe.id: _open(foe, _FOREVER)})
    else:
        keeps.on_foe(sim, foe, **{"dust" if what == "weapon" else "boots": 1})
    keeps.note(sim, f"{name}: the {what} of {foe.name} turns to dust")


def _wall(sim: Simulation, name: str, said: Sequence[str]) -> None:
    """The foes named stay on the character's side; with none named, the one that hits least hard."""
    foes = _foes(sim)
    if len(foes) == 1:
        stop(sim, foes[0], name, half=True)
        return
    mine = _named(sim, said) or [min(foes, key=lambda f: (_danger(sim.state, sim.rules.data, f), f.hp))]
    away = [f for f in foes if f not in mine]
    kept = " and ".join(f.name for f in mine)
    own = {f.id: {keeps.BEHIND: 2} for f in away}
    keeps.save(sim, f"{name}: for two turns only {kept} can reach you", own=own)


def _arrival(sim: Simulation, name: str, said: Sequence[str]) -> None:
    foe = _one(sim, said, strongest(_foes(sim)))
    turns = next((int(w) for w in said if w.isdigit()), 2)
    if foe is not None:
        lands = keeps.turn(sim.state) + turns - 1
        keeps.due(sim, UniqueDue(turn=lands, what="arrival", foe=foe.id, amount=FALLS[turns]))
        when = "this turn" if turns == 1 else f"in {turns} turns"
        keeps.note(sim, f"{name}: something big lands on {foe.name} {when}")


def _hourglass(sim: Simulation, name: str, said: Sequence[str]) -> None:
    waits = sim.state.cooldowns
    foe = _one(sim, said, worst(sim, _foes(sim)))
    skill = next((w for w in said if w in waits), max(waits, key=lambda s: waits[s], default=""))
    if foe is not None:
        stop(sim, foe, name, half=len(_foes(sim)) == 1)
    if skill:
        keeps.save(sim, f"{name}: {_label(sim.state, sim.rules.data, skill)} is ready", rested=[skill])


def _label(state: GameState, data: GameData, skill: str) -> str:
    row = skill_data(state, data, skill)
    return row.name if row is not None else skill


CHOSEN: dict[str, Callable[[Simulation, str, Sequence[str]], None]] = {
    "roots": _roots,
    "mask": _mask,
    "weight": _weight,
    "thought": _thought,
    "lullaby": _lullaby,
    "chain": _chain,
    "leash": _leash,
    "bond": _bond,
    "throw": _throw,
    "venom": _venom,
    "dust": _dust,
    "wall": _wall,
    "arrival": _arrival,
    "hourglass": _hourglass,
}
LATER = ("bargain", "formula")  # They need words of their own, which a move that picks them can't bring.
WONDER = "wonder"  # Two others, one of which the player takes.


def title(data: GameData, change: str) -> str:
    assert data.unique_talents is not None
    return data.unique_talents.changes[change][1].name


def useful(sim: Simulation, change: str) -> bool:
    """Whether it would do anything now."""
    if change == "hourglass":
        return bool(sim.state.cooldowns)
    return True


def comes(sim: Simulation, change: str) -> bool:
    """The change comes, at the end of a turn or as a fight begins. Returns whether it did anything: one that
    could not is not spent."""
    kept, data = keeps.of(sim.state), sim.rules.data
    assert kept is not None
    if change == WONDER:
        mine = {i for i in (*BEGINS, *CHOSEN) if parts.suits(data, i, _skills(sim))}
        rest = sorted(mine - {change})
        first = rest.pop(sim.rng.roll("unique", len(rest)) - 1)
        second = rest[sim.rng.roll("unique", len(rest)) - 1]
        both = f"{title(data, first)} or {title(data, second)}"
        keeps.set_word(sim, WONDER, f"{first}:{second}", f"{title(data, change)}: {both}")
    if change in BEGINS:
        return BEGINS[change](sim, title(data, change))
    if not useful(sim, change):
        return False
    keeps.save(sim, ready=[*kept.ready, change])
    return True


def _skills(sim: Simulation) -> list[Skill]:
    state, data = sim.state, sim.rules.data
    return [s for i in state.usable_skills if (s := skill_data(state, data, i)) is not None]


def chosen(sim: Simulation, change: str, said: Sequence[str]) -> None:
    """The player's move begins, and a change that waited for their choice does its work."""
    data = sim.rules.data
    if change == WONDER:
        two = keeps.word(sim.state, WONDER).split(":")
        keeps.set_word(sim, WONDER, "")
        pick = next((w for w in said if w in two), two[0])
        if pick in LATER:
            keeps.set_num(sim, pick, keeps.turn(sim.state) + 1, f"{title(data, pick)} is for your next turn")
        elif pick in CHOSEN:
            CHOSEN[pick](sim, title(data, pick), said)
        else:
            BEGINS[pick](sim, title(data, pick))
        return
    CHOSEN[change](sim, title(data, change), said)


# The words --------------------------------------------------------------------------------------------------


def choice_words(state: GameState, data: GameData, change: str) -> dict[str, str]:
    """What the player can say for a change that waits for their choice, each with what it does."""
    fight = state.fight
    assert fight is not None
    foes, who = fight.standing, keeps.who(state)
    if change == WONDER:
        found: dict[str, str] = {}
        for pick in keeps.word(state, WONDER).split(":"):
            assert data.unique_talents is not None
            found[f"{WONDER}:{pick}"] = data.unique_talents.changes[pick][1].text
            if pick in CHOSEN:
                more = choice_words(state, data, pick)
                found |= {f"{WONDER}:{w}": f"{title(data, pick)}, {does}" for w, does in more.items()}
        return found
    if change == "thought":
        moves = {"nothing": "does nothing and answers one question", STRIKE: "attacks", GUARD: "blocks"}
        return {f"{change}:{f.id}:{m}": f"{who[f.id]} {does}" for f in foes for m, does in moves.items()}
    if change in ("chain", "throw") and len(foes) > 1:
        return {
            f"{change}:{a.id}:{b.id}": f"{who[a.id]} and {who[b.id]}"
            for a in foes
            for b in foes
            if a is not b
        }
    if change == "dust":
        return {f"{change}:{f.id}:{w}": f"the {w} of {who[f.id]}" for f in foes for w in DUSTS}
    if change == "arrival":
        return {f"{change}:{f.id}:{n}": f"on {who[f.id]}, {n} turns from now" for f in foes for n in FALLS}
    if change == "hourglass":
        waits = {i: _label(state, data, i) for i in state.cooldowns}
        return {
            f"{change}:{f.id}:{i}": f"{s} is ready, and {who[f.id]} waits"
            for f in foes
            for i, s in waits.items()
        }
    if change == "wall" and len(foes) > 1:
        sides = [[f] for f in foes] + [[a, b] for n, a in enumerate(foes) for b in foes[n + 1 :]]
        names = {":".join(f.id for f in side): " and ".join(who[f.id] for f in side) for side in sides}
        return {f"{change}:{ids}": f"only {names} on your side" for ids, names in names.items()}
    return {f"{change}:{f.id}": who[f.id] for f in foes}


def later_words(state: GameState, data: GameData) -> dict[str, str]:
    """What the player can say to use a thing that a change has left them."""
    kept, fight = keeps.of(state), state.fight
    if kept is None or fight is None:
        return {}
    has, foes, who = kept.nums.get, fight.standing, keeps.who(state)
    found: dict[str, str] = {}
    if has("ember"):
        found |= {f"ember:{f.id}": f"throw an ember at {who[f.id]}, on top of the move" for f in foes}
    if has("caught"):
        found |= {
            f"pocket:{f.id}": f"let the caught attack out at {who[f.id]}, on top of the move" for f in foes
        }
    if has("door"):
        found["door"] = "stand in the door after the move, so attacks do a third of their damage"
    if has("die") and not has("die_called"):
        found["refrain"] = "use the number of the last roll again for this one"
    if has("thorns"):
        found |= {f"thorns:{f.id}": f"the next healing hurts {who[f.id]}" for f in foes}
    if has("visitor"):
        found |= {f"visitor:{f.id}": f"the visitor bites {who[f.id]} from now on" for f in foes}
        found["visitor:takes"] = "the visitor takes the worst attack of this turn, and goes home"
    if has("current"):
        marked = [f for f in foes if any(n > 0 for n in f.conditions.values())]
        found |= {
            f"current:{a.id}:{b.id}": f"the marks on {who[a.id]} go to {who[b.id]}"
            for a in marked
            for b in foes
            if a is not b
        }
    if has("reflection"):
        named = data.affinities.all_named()
        found |= {f"reflection:{a}": f"the skill counts as {data.affinities.label(a)}" for a in named}
    if has("blaze_ready"):
        found |= {
            f"blaze:{s}": f"burn {_label(state, data, s)} away until the fight is over"
            for s in state.usable_skills
        }
    if has("memory"):
        found |= {f"memory:{s.id}": f"use {s.name}, with no price" for s in parts.common(state, data)}
    if has("tool"):
        found["tool"] = "with a trick: the thing that was made is what it is done with, and it works"
    if has("bargain") == fight.exchange:
        found["bargain"] = "pay for the skill with HP; a foe it hits also loses twice that"
    if has("formula") == fight.exchange:
        found |= {
            f"formula:{s.id}": f"{s.name} goes off with the skill of the move" for s in seconds(state, data)
        }
    return found


def seconds(state: GameState, data: GameData) -> list[Skill]:
    """The skills that can be the second of two in one move (Formula)."""
    rows = [s for i in state.usable_skills if (s := skill_data(state, data, i)) is not None]
    return [
        s
        for s in rows
        if s.form in (*parts.CASTS, *parts.GUARDS)
        and s.pool is not None
        and not state.cooldowns.get(s.id)
        and skill_cost(state, data, s) <= (state.mana if s.pool == "mana" else state.stamina)
    ]


def uses(sim: Simulation, what: str, said: Sequence[str], skill: str | None) -> None:
    """The move begins, and the player uses a thing they were left with."""
    state, data, kept = sim.state, sim.rules.data, keeps.of(sim.state)
    assert kept is not None
    now, foe = keeps.turn(state), next(iter(_named(sim, said)), None)
    name = title(data, what)
    if what == "ember" and foe is not None:
        keeps.set_num(sim, "ember", kept.nums["ember"] - 1, f"{name}: you throw one at {foe.name}")
        keeps.due(sim, UniqueDue(turn=now, what="ember", foe=foe.id, amount=EMBER))
    elif what == "pocket" and foe is not None:
        amount = math.ceil(kept.nums["caught"] / 2)
        keeps.set_num(sim, "caught", 0, f"{name}: the caught attack goes out at {foe.name}")
        keeps.due(sim, UniqueDue(turn=now, what="pocket", foe=foe.id, amount=amount))
    elif what == "door":
        keeps.set_num(sim, "door", 0, f"{name}: you stand in it this turn")
        keeps.cut(sim, _DOOR)
    elif what == "refrain":
        keeps.set_num(sim, "die_called", 1)
    elif what == "thorns" and foe is not None:
        keeps.set_word(sim, "thorns", foe.id)
    elif what == "visitor" and foe is not None:
        keeps.set_word(sim, "visitor", foe.id)
    elif what == "visitor":
        keeps.set_num(sim, "visitor_takes", now)
    elif what == "current":
        _moves_marks(sim, name, *_named(sim, said)[:2])
    elif what == "reflection":
        if skill is None:
            raise Rejected("Reflection is for a skill")
        label = data.affinities.label(said[0])
        lent = {"element": said[0], "foe": state.fight.standing[0].id if state.fight else "", "skills": 1}
        keeps.set_num(sim, "reflection", 0, f"{name}: the skill counts as {label}")
        keeps.set_word(sim, "reflects", said[0])
        sim.emit("element_lent", lent)
    elif what == "blaze":
        if said[0] == skill:
            raise Rejected("the skill that is burned away can't be the one of this move")
        keeps.save(sim, burned=[*kept.burned, said[0]])
        keeps.set_num(sim, "blaze_ready", 0)
        keeps.set_num(
            sim, "blaze", 1, f"{name}: {_label(state, data, said[0])} is gone until the fight is over"
        )
    elif what == "memory":
        if said[0] != skill:
            raise Rejected("memory names the skill of this same move")
        keeps.set_num(sim, "memory", 0, f"{name}: a skill you never learned, once")
        keeps.set_word(sim, "memory", said[0])
    elif what == "tool":
        keeps.set_num(sim, "tool", 0)
        keeps.set_num(sim, "tool_now", now, f"{name}: the trick is done with it")
    elif what == "formula":
        _pays_second(sim, name, said, skill)
    elif what == "bargain":
        row = skill_data(state, data, skill)
        if row is None or row.pool != "mana":
            raise Rejected("Bargain is for a skill that costs mana")
        keeps.set_num(sim, "bargain_pays", now)


def _moves_marks(sim: Simulation, name: str, from_: Foe, to: Foe) -> None:
    keeps.set_num(sim, "current", 0)
    kept, moved = keeps.of(sim.state), [c for c, n in from_.conditions.items() if n > 0 and c != "away"]
    if kept is not None and kept.now is not None:  # As if they had always been there: none has run out.
        both = sorted({*kept.now.marks.get(to.id, []), *moved})
        marks = {**{i: row for i, row in kept.now.marks.items() if i != from_.id}, to.id: both}
        keeps.save(sim, now=kept.now.model_copy(update={"marks": marks}))
    for condition, left in sorted(from_.conditions.items()):
        if left <= 0 or condition == "away":
            continue
        row = {"foe": from_.id, "name": from_.name, "condition": condition, "early": True}
        sim.emit("condition_ended", row)
        turns = max(left, to.conditions.get(condition, 0))
        apply_condition(sim, to, condition, turns, tag=f"{name}: {condition} goes to {to.name}", exact=True)


def _pays_second(sim: Simulation, name: str, said: Sequence[str], skill: str | None) -> None:
    """`said`: the second skill, and what it makes if it makes something (D-319)."""
    state, data, second = sim.state, sim.rules.data, said[0]
    if skill is None or (second == skill and len(said) == 1):
        raise Rejected("Formula joins the skill of the move with another one")
    row = skill_data(state, data, second)
    assert row is not None
    spent = {"skill": second, "pool": row.pool, "cost": skill_cost(state, data, row)}
    sim.emit("skill_spent", {**spent, "cooldown": row.cooldown + 1 if row.cooldown else 0})
    keeps.set_num(sim, "formula", 0)
    keeps.set_word(sim, "formula", ":".join(said), f"{name}: {row.name} goes off with it")


def pretends(sim: Simulation, skill: str) -> None:
    """Feigned: the price of a skill is paid, and nothing else comes of it."""
    row = skill_data(sim.state, sim.rules.data, skill)
    assert row is not None
    cost = skill_cost(sim.state, sim.rules.data, row)
    sim.emit("pool_paid", {"pool": row.pool, "amount": cost, "reason": f"pretending to use {row.name}"})
    keeps.set_num(sim, "feigned", keeps.turn(sim.state))


# Going off by themselves ------------------------------------------------------------------------------------


def goes_off(sim: Simulation, skill: str, foe: Foe | None, name: str) -> list[str]:
    """A skill works by itself, for free: an attack, a Bind, a Sense or a Mend as a success; one that stops
    attacks takes half off this turn's."""
    from pantheon.engine import combat  # It reads this package.

    row = skill_data(sim.state, sim.rules.data, skill)
    if row is None:
        return []
    if row.form in parts.GUARDS:
        keeps.cut(sim, _HALF)
        return [f"{name}: {row.name} goes off, and attacks do half damage this turn."]
    if foe is None or (row.form == "mend" and not sim.state.mendable):
        return []
    with sim.rolling(None), sim.done_by(row.id if affinity.on(sim.state) else None):
        if row.form in ("bolt", "strike"):
            words = combat._attack(sim, foe.id, Outcome.SUCCESS, row)[0]
        else:
            words = combat._cast(sim, foe.id, Outcome.SUCCESS, row)
    return [f"{name}: {row.name} goes off.", *words]


def reflected(sim: Simulation, foe: Foe, aff: str, name: str) -> list[str]:
    """The mark of the affinity that the skill counted as."""
    table = sim.rules.data.talent_growth
    condition = table.marks.get(aff) if table is not None else None
    if condition is None or not foe.hp:
        return []
    known = sim.rules.data.condition_of(condition)
    turns = max(1, known.hit_exchanges) if known is not None else 1
    return [w for w in [apply_condition(sim, foe, condition, turns, tag=name)] if w]
