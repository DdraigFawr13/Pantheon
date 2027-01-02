"""The unique Talent through a fight, in the order of a turn (D-261).

`starts` with the fight; `opens` as a turn's first move begins; `begins` with what the player says for it;
`moves` once the move has rolled; `on_top` after it and before the foes' attacks; `turned`, `takes` and `sand`
as those come; `ends` once they have; and `closes` when the turn is over, which asks for the moment. `over`
comes last.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import foe_hp, weapon_magic
from pantheon.engine.checks import Outcome, outcome_for
from pantheon.engine.magic import guarding
from pantheon.engine.state import (
    WON,
    Foe,
    GameState,
    UniqueCut,
    UniqueDue,
    UniqueFight,
    UniqueMove,
    UniqueTurn,
)
from pantheon.engine.talents_held import Held
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.engine.unique import changes, moments, parts
from pantheon.engine.unique import kept as keeps
from pantheon.world.schemas import GameData, Skill

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

_FALLBACK = 65  # The chance of an attack that goes on, after a move that never rolled.


def _parts(sim: Simulation) -> tuple[Held, UniqueFight, str, str] | None:
    """The Talent at work, what the fight keeps for it, its moment and its change."""
    held, kept = parts.held(sim.state, sim.rules.data), keeps.of(sim.state)
    if held is None or kept is None:
        return None
    return held, kept, str(held.params["moment"]), str(held.params["change"])


def _title(sim: Simulation, change: str) -> str:
    return changes.title(sim.rules.data, change)


# The fight and the turn begin -------------------------------------------------------------------------------


def starts(sim: Simulation) -> None:
    """The fight has started: what waited for it, the embers in hand and the skill the spirits name."""
    state, data = sim.state, sim.rules.data
    held = parts.held(state, data)
    if held is None or state.fight is None:
        return
    keeps.save(sim, fired=0)
    if held.params["moment"] == "called" and (skill := _named_by_spirits(sim)) is not None:
        keeps.set_word(sim, "named", skill.id, f"Called: the spirits name {skill.name}")
    before = held.own.kept
    if embers := int(before.get(keeps.EMBERS, 0)):
        keeps.set_num(sim, "ember", embers)
    waited = str(before.get(keeps.CHANGE, ""))
    if before:
        sim.emit("talent_kept", {"talent": held.id, "keeps": {}})
    if waited and held.row.pair is None:
        _comes(sim, held, waited)


def over(sim: Simulation) -> None:
    """The fight is about to be gone: the embers in hand and a change that has had no fight to work in are
    kept for the next one."""
    state = sim.state
    held, kept = parts.held(state, sim.rules.data), keeps.of(state)
    if held is None or kept is None:
        return
    waits: dict[str, Any] = {keeps.CHANGE: kept.words[keeps.CHANGE]} if keeps.CHANGE in kept.words else {}
    if embers := kept.nums.get("ember", 0):
        waits[keeps.EMBERS] = embers
    if waits:
        sim.emit("talent_kept", {"talent": held.id, "keeps": waits})


def _named_by_spirits(sim: Simulation) -> Skill | None:
    state, data = sim.state, sim.rules.data
    rows = [skill_data(state, data, i) for i in sorted(state.usable_skills)]
    known = [s for s in rows if s is not None and s.pool is not None]
    return known[sim.rng.roll("unique", len(known)) - 1] if known else None


def opens(sim: Simulation) -> None:
    """The turn as it is before anything is paid or rolled."""
    found = _parts(sim)
    if found is not None and found[1].now is None:
        keeps.save(sim, now=begun(sim.state, sim.rules.data))


def begun(state: GameState, data: GameData) -> UniqueTurn:
    """The turn that begins now, as the moments will read it."""
    from pantheon.engine import combat  # It reads this package.

    assert state.fight is not None
    foes = state.fight.standing
    return UniqueTurn(
        hp=state.hp,
        shown={f.id: f.intent for f in foes},
        idle=[f.id for f in foes if not combat.blow_percent(state, data, f)],
        marks={f.id: _marks(f) for f in foes if _marks(f)},
        waits=sorted(state.cooldowns),
    )


def _marks(foe: Foe) -> list[str]:
    return sorted(c for c, left in foe.conditions.items() if left > 0)


# What the player says ---------------------------------------------------------------------------------------


def options(state: GameState, data: GameData, held: Held) -> dict[str, str]:
    """Every word that can be said now, each with what it does."""
    kept = keeps.of(state)
    if kept is None or state.fight is None:
        return {}
    if held.row.pair:
        if kept.fired:
            return {}
        from pantheon.engine.own import conjuring  # It reads this package.

        words: dict[str, str] = {}
        for s in changes.seconds(state, data):
            price = f"({s.pool} {skill_cost(state, data, s)})"
            if weapon_magic.makes(s):  # Only beside itself: two weapons with one move (D-319).
                also = f"only with {s.name}, to make two things at once: also"
                words |= {
                    f"formula:{s.id}:{shape}": f"{also} {weapon_magic.called(shape)} {price}"
                    for shape in conjuring.free_shapes(state, data, s)
                }
            elif s.affinity:
                words[f"formula:{s.id}"] = f"combine with {s.name} {price}"
        return words
    found: dict[str, str] = {}
    for change in kept.ready:
        found |= changes.choice_words(state, data, change)
    found |= changes.later_words(state, data)
    if not (held.params["once"] and kept.fired):
        found |= moments.words(state, data, str(held.params["moment"]))
    return found


_MANY = 12


def told(state: GameState, data: GameData, words: dict[str, str]) -> dict[str, str]:
    """The same for the narrator: what waits for a choice goes by its name, and a long list of one kind is put
    on one line."""
    kept, kinds = keeps.of(state), dict[str, list[str]]()
    for change in kept.ready if kept is not None else ():
        named = {w: f"{changes.title(data, change)}: {does}" for w, does in words.items()}
        words = words | {w: does for w, does in named.items() if w.partition(":")[0] == change}
    for word in words:
        kinds.setdefault(word.partition(":")[0], []).append(word)
    found: dict[str, str] = {}
    for kind, row in kinds.items():
        if len(row) <= _MANY:
            found |= {w: words[w] for w in row}
        else:
            found[f"{kind}:..."] = f"{words[row[0]]}, and so on: {', '.join(row)}"
    return found


def check(held: Held, said: Sequence[str]) -> None:
    """Refuse two words for one part, which only one of them could answer."""
    kinds = [w.partition(":")[0] for w in said]
    if len(set(kinds)) < len(kinds):
        raise Rejected(f"{held.label} takes one word for each of its parts")


def begins(sim: Simulation, args: FightMove, said: Sequence[str]) -> None:
    """The move begins: a change that waited does its work as the player chose, and what they use is used."""
    kept = keeps.of(sim.state)
    if kept is None:
        return
    opens(sim)
    waited, now = kept.ready, keeps.turn(sim.state)
    if waited:
        keeps.save(sim, ready=[])
    by_kind = {w.partition(":")[0]: w.partition(":")[2].split(":") for w in said}
    holder = parts.held(sim.state, sim.rules.data)
    if "formula" in by_kind and holder and holder.row.pair:
        if args.move not in ("attack", "cast", "guard", "study") or not args.skill:
            raise Rejected(f"{holder.label} needs a spell as the move itself")
        from pantheon.engine import limits, own

        second = skill_data(sim.state, sim.rules.data, by_kind["formula"][0])
        if second is not None and weapon_magic.makes(second):
            if args.skill.lower() != second.id:
                raise Rejected(f"Choose {second.name} first, so you can pick what it makes")
            if (args.choice or "").lower() == by_kind["formula"][1]:
                raise Rejected(f"{holder.label} makes two different weapons: choose two shapes")
        first = skill_data(sim.state, sim.rules.data, args.skill)
        if not first or not first.affinity or not second or not second.affinity:
            raise Rejected(f"{holder.label} takes two affinity spells")
        if reason := own.forbidden(sim.state, sim.rules.data, second):
            raise Rejected(reason)
        limits.check(sim.state, second, args.target)
        limits.use(sim, second, args.target)
        keeps.save(sim, fired=1)
    for change in waited:
        words = by_kind.pop(change, [])
        if change == "wall" and not words and args.target is not None:
            words = [args.target]  # Whoever the move is for is on the character's side.
        changes.chosen(sim, change, words)
    for kind, words in by_kind.items():
        match kind:
            case "guess":
                keeps.set_word(sim, "next_guess", ":".join(words))
            case "plan":
                old = keeps.of(sim.state)
                assert old is not None
                keeps.set_word(sim, "last_plan", old.words.get("plan", ""))
                keeps.set_num(sim, "last_plan_made", old.nums.get("plan_made", 0))
                keeps.set_word(sim, "plan", ":".join(words), f"Promised: {words[0]}, then {words[1]}")
                keeps.set_num(sim, "plan_made", now)
            case "dare":
                foe = (
                    next(f for f in sim.state.fight.standing if f.id == words[0]) if sim.state.fight else None
                )
                if foe is not None:
                    keeps.on_foe(sim, foe, next_dare=1)
            case "feign":
                changes.pretends(sim, words[0])
            case "tool" if args.move != "trick":
                raise Rejected("tool goes with move trick, which is done with it")
            case _:
                changes.uses(sim, kind, words, (args.skill or "").lower() or None)


def refuses(state: GameState, args: FightMove) -> None:
    """Gust gives another move, and not the same one again."""
    kept = keeps.of(state)
    if kept is None or kept.now is None or not kept.now.moves or not keeps.this_turn(state, "gusted"):
        return
    last, skill = kept.now.moves[-1], (args.skill or "").lower() or None
    if (last.move, last.skill, last.target) == (args.move, skill, args.target):
        raise Rejected("Gust gives a different move than the one that failed")


def bargains(state: GameState) -> bool:
    """Whether the skill of this move is paid for with HP (Bargain)."""
    return keeps.this_turn(state, "bargain_pays")


def spent(sim: Simulation, skill: str, pool: str | None, cost: int) -> None:
    """A skill has been paid for: a free use is used up, and what Bargain cost is noted."""
    kept = keeps.of(sim.state)
    if kept is None:
        return
    if pool == "hp" and bargains(sim.state):
        keeps.set_num(sim, "bargained", cost)
    if kept.words.get("keepsake") == skill:
        keeps.set_word(sim, "keepsake", "")
    if kept.words.get("memory") == skill:
        keeps.set_num(sim, "memory_used", 1)  # The move still needs it: it goes at the end of the turn.


def gives_back(sim: Simulation, skill: Skill | None, pool: str | None, cost: int, outcome: Outcome) -> str:
    """Gust: the move that failed costs nothing."""
    if outcome is not Outcome.FAILURE or not keeps.this_turn(sim.state, "gust"):
        return ""
    if skill is None or not cost or pool not in ("mana", "stamina"):
        return ""
    name = _title(sim, "gust")
    sim.emit("skill_refunded", {"skill": skill.id, "pool": pool, "amount": cost, "name": name})
    return f"{name}: the {cost} {pool} spent on {skill.name} comes back."


# The roll ---------------------------------------------------------------------------------------------------


def rolled(sim: Simulation, roll: int | None, *, doubled: bool, again: bool, saved: bool) -> None:
    """A roll of the fight has been made: what it used is used up, and its number may be wanted again."""
    kept = keeps.of(sim.state)
    if kept is None:
        return
    nums = dict(kept.nums)
    if doubled:
        nums["double"] = nums["double"] - 1
    if again:
        nums |= {"die": 0, "die_called": 0, "die_used": 1}
    if saved:
        nums["favour"] = 0
    nums["rolled"] = roll or 0
    nums = {k: n for k, n in nums.items() if n}
    if nums != kept.nums:
        keeps.save(sim, nums=nums)


def moves(sim: Simulation, move: str, target: str | None, outcome: str | None, skill: str | None) -> None:
    """The move is made, and what comes of it follows. `still` is none: the turn is played out."""
    opens(sim)
    kept = keeps.of(sim.state)
    if kept is None or kept.now is None or move == "still":
        return
    row = UniqueMove(move=move, skill=skill, target=target, outcome=outcome)
    keeps.save(sim, now=kept.now.model_copy(update={"moves": [*kept.now.moves, row]}))
    if move == "guard":
        keeps.set_num(sim, "shield", 0)


# After the move ---------------------------------------------------------------------------------------------


def _goal(sim: Simulation, foe_id: str | None) -> Foe | None:
    """The foe it was for, or the weakest one once that has fallen."""
    fight = sim.state.fight
    if fight is None:
        return None
    return next((f for f in fight.standing if f.id == foe_id), None) or changes.weakest(fight.reachable)


def _paired_spell(sim: Simulation, word: str, target: str | None, outcome: Outcome) -> list[str]:
    """Resolve the other spell with the same outcome, including its normal form and affinity effects. With a
    second weapon (`conjure_weapon:spear`) it is made first, and its attack has what that shape does."""
    from pantheon.engine.own import conjuring

    second, _, shape = word.partition(":")
    if not shape:
        return _resolved(sim, second, target, outcome)
    row = skill_data(sim.state, sim.rules.data, second)
    assert row is not None
    with conjuring.second_weapon(sim, row, shape, _goal(sim, target)) as words:
        if outcome is not Outcome.FAILURE:
            words += _resolved(sim, second, target, outcome)
    return [*words, f"{weapon_magic.describe(sim.state, sim.rules.data)}."]


def _resolved(sim: Simulation, second: str, target: str | None, outcome: Outcome) -> list[str]:
    from pantheon.engine import affinity, combat

    row = skill_data(sim.state, sim.rules.data, second)
    assert row is not None
    with sim.done_by(second if affinity.on(sim.state) else None):
        if row.form in parts.GUARDS:
            base = sim.rules.data.combat.block_percent[outcome.value]
            block, _ = combat._guard_form(sim, row, outcome, base)
            keeps.cut(sim, block)
            return [f"{row.name} blocks {block}% of incoming damage."]
        if row.form == "mend":
            return combat._cast(sim, None, outcome, row)
        goal = _goal(sim, target)
        words = []
        if goal:
            if target and goal.id != target:
                words.append(f"The first target fell. {row.name} follows through to {goal.name}.")
            else:
                words.append(
                    f"{row.name} targets {goal.name} too." if target else f"{row.name} targets {goal.name}."
                )
            if row.form in ("bolt", "strike"):
                with weapon_magic.attacking(sim, row):
                    said, hits, *_ = combat._attack(sim, goal.id, outcome, row)
                words += said
                weapon_magic.finish_attack(sim, row, hits > 0)
                if weapon_magic.sharpens(row) and hits > 0 and weapon_magic.armed(sim.state):
                    words.append(f"{weapon_magic.describe(sim.state, sim.rules.data)}.")
            else:
                words += combat._cast(sim, goal.id, outcome, row)
        else:
            words.append(f"No foe remains in reach for {row.name}.")
        return words


def on_top(sim: Simulation, opened: int, target: str | None, skill: Skill | None) -> tuple[list[str], int]:
    """All that comes on top of the move, before the foes attack. Returns the words, and the foes felled."""
    found, fight = _parts(sim), sim.state.fight
    if found is None or fight is None or found[1].now is None or not found[1].now.moves:
        return [], 0
    stood, words = len(fight.standing), []
    move = found[1].now.moves[-1]
    if move.move == "attack" and move.outcome is not None:
        words += _attacked(sim, opened, move, target, skill)
    if moments.worked(move) and (second := keeps.word(sim.state, "formula")):
        if found[0].row.pair:
            assert move.outcome is not None
            words += _paired_spell(sim, second, target, Outcome(move.outcome))
        else:
            words += changes.goes_off(sim, second, _goal(sim, target), _title(sim, "formula"))
    elif ":" in (
        second := keeps.word(sim.state, "formula") or ""
    ):  # A miss: both weapons are made all the same.
        words += _paired_spell(sim, second, target, Outcome.FAILURE)
    keeps.set_word(sim, "formula", "")
    if keeps.this_turn(sim.state, "ghost"):
        words += _ghost(sim, move, target)
    words += _falls_due(sim)
    if keeps.num(sim.state, "visitor") and not keeps.this_turn(sim.state, "bitten"):
        keeps.set_num(sim, "bitten", keeps.turn(sim.state))
        at = _goal(sim, keeps.word(sim.state, "visitor"))
        words += changes.hurt(sim, at, changes.plain(sim) * changes.BITE / 100, _title(sim, "visitor"))
    return words, stood - len(fight.standing)


def _usual(sim: Simulation, skill: Skill | None) -> int:
    """What the character's attack with this skill usually takes: one hit of it."""
    from pantheon.engine import skill_growth

    state, data = sim.state, sim.rules.data
    percent = skill_growth.percent(state, data, skill, True)
    return skill_growth.part(foe_hp.hit(state, data, sim.rolled), percent)


def _attacked(
    sim: Simulation, opened: int, move: UniqueMove, target: str | None, skill: Skill | None
) -> list[str]:
    """What is for the next attack: some of it for one that hits alone, which else it waits for."""
    state, fight = sim.state, sim.state.fight
    assert fight is not None
    kept = keeps.of(state)
    assert kept is not None
    nums, usual, words = kept.nums, _usual(sim, skill), []
    foe = next((f for f in fight.foes if f.id == target), None)
    if not moments.worked(move):
        if nums.get("fangs"):
            words = changes.hurt(sim, _goal(sim, target), usual * 3 / 4, _title(sim, "fangs"))
            keeps.set_num(sim, "fangs", 0)
        return words
    hits = sim.rules.data.combat.attack_hits[str(move.outcome)]
    size = keeps.size(state)
    whole = hits * usual * size // 100
    took = sum(
        p["damage"]
        for t, p in sim.events[opened:]
        if t == "foe_hit" and p["foe"] == target and p.get("source") != keeps.SOURCE
    )
    gone = {k: 0 for k in ("fangs", "edge", "spark", "thirst", "impact", "blaze") if nums.get(k)}
    keeps.save(sim, nums={k: n for k, n in {**nums, **gone, "dealt": took}.items() if n and k != "bargained"})
    others = [f for f in fight.reachable if f.id != target]
    if nums.get("edge") and (worth := _last_worth(kept)):
        words += changes.hurt(sim, _goal(sim, target), min(worth, usual), _title(sim, "edge"))
    if nums.get("bargained"):
        words += changes.hurt(sim, foe, 2 * nums["bargained"], _title(sim, "bargain"))
    if nums.get("impact") and foe is not None and not foe.hp and whole > took and others:
        words += changes.hurt(sim, others[0], whole - took, _title(sim, "impact"))
    if nums.get("spark"):
        for other in others:
            words += changes.hurt(sim, other, whole, _title(sim, "spark"))
    if nums.get("thirst"):
        most = math.ceil(state.max_hp / 4)
        words += changes.heal(sim, min(took, most), _title(sim, "thirst"))
    if (aff := keeps.word(state, "reflects")) and foe is not None:
        words += changes.reflected(sim, foe, aff, _title(sim, "reflection"))
    if keeps.this_turn(state, "whirl"):
        keeps.set_num(sim, "whirl", 0)
        words += _whirl(sim, foe, others)
    return words


def _last_worth(kept: UniqueFight) -> int:
    """What the last attack made on the character was worth, in HP, blocked or not."""
    return next((max(t.came.values()) for t in reversed(kept.turns) if t.came), 0)


def _whirl(sim: Simulation, foe: Foe | None, others: list[Foe]) -> list[str]:
    """The attack goes on to each other foe until one fails, or at a foe on its own a second time. Each is a
    plain attack as likely to hit as the one that was rolled."""
    data, name = sim.rules.data, _title(sim, "whirl")
    words: list[str] = []
    chance = next((p["chance"] for t, p in reversed(sim.events) if t == "check_resolved" and p["chance"]), 0)
    for other in others or [f for f in [foe] if f is not None and f.hp]:
        outcome = outcome_for(chance or _FALLBACK, sim.rng.roll("combat", 100))
        hits = data.combat.attack_hits[outcome.value]
        if not hits:
            return [*words, f"{name}: the attack that goes on misses {other.name}."]
        hits -= int(guarding(data, other))
        words += changes.hurt(sim, other, hits * changes.plain(sim), name)
    return words


def _ghost(sim: Simulation, move: UniqueMove, target: str | None) -> list[str]:
    """The spirit blocks beside an attack, or attacks beside a block, at half strength."""
    name = _title(sim, "ghost")
    if move.move == "attack":
        keeps.set_num(sim, "ghost", 0)
        keeps.cut(sim, sim.rules.data.combat.block_percent[Outcome.SUCCESS.value] // 2)
        return [f"{name}: your spirit blocks for you, so attacks do half damage this turn."]
    if move.move == "guard":
        keeps.set_num(sim, "ghost", 0)
        return changes.hurt(sim, _goal(sim, target), changes.plain(sim) / 2, name)
    return []


def _falls_due(sim: Simulation) -> list[str]:
    kept, now = keeps.of(sim.state), keeps.turn(sim.state)
    assert kept is not None
    rows = [d for d in kept.due if d.turn <= now and d.what != "back"]
    if not rows:
        return []
    keeps.save(sim, due=[d for d in kept.due if d not in rows])
    words: list[str] = []
    for row in rows:
        name, foe = _title(sim, row.what.partition("_")[0]), _goal(sim, row.foe)
        if row.what == "seed":
            words += changes.goes_off(sim, row.skill, foe, name)
        elif row.what == "echo_heal":
            words += changes.heal(sim, row.amount, name)
        elif row.what in ("echo", "pocket"):  # In HP; the others in percent of a plain attack.
            words += changes.hurt(sim, foe, row.amount, name)
        elif row.what != "throw" or (foe is not None and foe.id == row.foe):
            words += changes.hurt(sim, foe, changes.plain(sim) * row.amount / 100, name)
    return words


def another(sim: Simulation, outcome: Outcome | None) -> str:
    """Why the character makes another move before the foes attack, or nothing."""
    state = sim.state
    if keeps.this_turn(state, "step"):
        keeps.set_num(sim, "step", 0)
        return f"{_title(sim, 'step')}: you get a second move"
    if outcome is Outcome.FAILURE and keeps.this_turn(state, "gust") and _has_another(state):
        keeps.set_num(sim, "gust", 0)
        keeps.set_num(sim, "gusted", keeps.turn(state))
        return f"{_title(sim, 'gust')}: it failed, so you may make a different move"
    return ""


def _has_another(state: GameState) -> bool:
    """Whether a different move is left: with every foe out of reach, a guard is all there is but to flee."""
    kept, fight = keeps.of(state), state.fight
    if kept is None or kept.now is None or fight is None:
        return False
    return bool(fight.reachable) or not kept.now.moves or kept.now.moves[-1].move != "guard"


# The foes attack --------------------------------------------------------------------------------------------


def _worth(sim: Simulation, foe: Foe) -> int:
    from pantheon.engine import combat

    percent = combat.blow_percent(sim.state, sim.rules.data, foe)
    return sim.rules.data.combat.blow_cost(sim.state.tier, percent)


def turned(sim: Simulation, acting: list[Foe]) -> list[Foe]:
    """Mask: a foe that takes another for the character attacks that one. Returns who still acts."""
    fight = sim.state.fight
    if fight is None or keeps.of(sim.state) is None:
        return acting
    for foe in [f for f in acting if keeps.masked(sim.state, f)]:
        other = next((f for f in fight.standing if f is not foe), None)
        if other is None or not foe.hp:
            continue
        keeps.on_foe(sim, foe, mask=0)
        if not _worth(sim, foe):  # It attacks nobody this turn, so the mask stays on.
            keeps.on_foe(sim, foe, mask=1)
            continue
        tag = f"{_title(sim, 'mask')}, {foe.name}'s attack"
        foe_hp.land(sim, other, 1, foe.hit_hp, source="stray", tag=tag)
        acting = [f for f in acting if f is not foe]
    return acting


def takes(sim: Simulation, aimed: Sequence[Foe], block: int) -> tuple[list[Foe], list[str]]:
    """The attacks that never reach the character, the worst first: one for the visitor, one that heals, one
    that is caught. Returns whose they were, and the words."""
    kept, state = keeps.of(sim.state), sim.state
    if kept is None or block >= 100:
        return [], []
    coming, gone, words = [f for f in aimed if _worth(sim, f)], [], []

    def next_one() -> Foe | None:
        left = [f for f in coming if f not in gone]
        return max(left, key=lambda f: _worth(sim, f), default=None)

    if keeps.this_turn(state, "visitor_takes") and (foe := next_one()) is not None:
        gone.append(foe)
        keeps.set_num(sim, "visitor", 0)
        words.append(f"{_title(sim, 'visitor')}: it takes {foe.name}'s attack and goes home.")
    if kept.nums.get("cure") and (foe := next_one()) is not None:
        gone.append(foe)
        keeps.set_num(sim, "cure", 0)
        words.append(f"{_title(sim, 'cure')}: {foe.name}'s attack does no harm.")
        words += changes.heal(sim, _worth(sim, foe) / 4, _title(sim, "cure"))
    if kept.nums.get("pocket") and (foe := next_one()) is not None:
        gone.append(foe)
        keeps.set_num(sim, "pocket", 0)
        keeps.set_num(sim, "caught", keeps.num(state, "caught") + _worth(sim, foe))
        words.append(f"{_title(sim, 'pocket')}: you catch {foe.name}'s attack and keep it.")
    return gone, words


def sand(sim: Simulation, amount: int) -> tuple[int, str]:
    """Dune takes the damage first. Returns what is left of it, and the words."""
    pile = min(amount, keeps.num(sim.state, "dune"))
    if pile <= 0:
        return amount, ""
    left = keeps.num(sim.state, "dune") - pile
    keeps.set_num(sim, "dune", left)
    rest = f"{left} HP of it is left" if left else "it is used up"
    return amount - pile, f"{_title(sim, 'dune')}: the sand takes {pile} HP, and {rest}."


# The turn ends ----------------------------------------------------------------------------------------------


def _kept(sim: Simulation) -> UniqueFight:
    kept = keeps.of(sim.state)
    assert kept is not None
    return kept


def _now(sim: Simulation) -> UniqueTurn:
    row = _kept(sim).now
    assert row is not None
    return row


def between(sim: Simulation, opened: int) -> None:
    """One of the turn's moves is done: what it healed and marked is noted, and the chain pulls."""
    opens(sim)
    if keeps.of(sim.state) is None:
        return
    row = _now(sim)
    more = sum(
        p["amount"]
        for t, p in sim.events[opened:]
        if t == "effect_applied" and p["kind"] == "heal" and p.get("source") != keeps.SOURCE
    )
    facts = sorted({*row.facts, *_marked(sim, row, opened)})
    keeps.save(sim, now=row.model_copy(update={"healed": row.healed + more, "facts": facts}))
    _mirrors(sim, opened)


def _marked(sim: Simulation, row: UniqueTurn, opened: int) -> set[str]:
    """Whether the character has put a mark on a foe, and whether it had one already. One that Current
    moves is not new."""
    fight, moved = sim.state.fight, _title(sim, "current")
    assert fight is not None
    new = {
        (p["foe"], p["condition"])
        for t, p in sim.events[opened:]
        if t == "condition_applied" and not str(p.get("tag") or "").startswith(moved)
    }
    new |= {(f.id, c) for f in fight.foes for c in _marks(f) if c not in row.marks.get(f.id, [])}
    found = {"marked"} if new else set()
    for foe in fight.foes:
        had, more = set(row.marks.get(foe.id, [])), {c for i, c in new if i == foe.id}
        if more and len(had | more) > 1:
            found.add("second_mark")
    return found


def ends(sim: Simulation, opened: int, hitters: Sequence[Foe], hurt: int) -> int:
    """The foes have attacked: what answers it, and the turn is written down. Returns the foes it felled."""
    kept, fight = keeps.of(sim.state), sim.state.fight
    if kept is None or fight is None:
        return 0
    stood, now, state = len(fight.standing), keeps.turn(sim.state), sim.state
    came = {f.id: _worth(sim, f) for f in hitters}
    between(sim, opened)
    row = _now(sim).model_copy(update={"came": came, "lost": hurt})
    healed = row.healed
    keeps.save(sim, now=row.model_copy(update={"facts": sorted({*row.facts, *_facts(sim, row)})}))
    if healed and keeps.num(state, "thorns"):
        keeps.set_num(sim, "thorns", 0)
        changes.hurt(sim, _goal(sim, keeps.word(state, "thorns")), 2 * healed, _title(sim, "thorns"))
    for foe in list(fight.standing):
        if keeps.foe_num(state, foe, "bond") == now:
            changes.hurt(sim, foe, 2 * hurt, _title(sim, "bond"))
        if keeps.foe_num(state, foe, "tied") == now and foe.id in came:
            changes.hurt(sim, foe, hurt, _title(sim, "chain"))
        if keeps.foe_num(state, foe, "venom"):
            _venom(sim, foe)
        if foe.id in came:
            keeps.on_foe(sim, foe, half=0, mask=0)  # Its next attack was this one.
    if keeps.this_turn(state, "glare"):
        _dazzles(sim, [f for f in hitters if f.hp])
    if keeps.this_turn(state, "return") and hurt:
        keeps.due(sim, UniqueDue(turn=now + 1, what="back", amount=hurt))
    if state.hp:
        for due in [d for d in keeps.of(state).due if d.what == "back" and d.turn <= now]:  # type: ignore[union-attr]
            changes.heal(sim, due.amount, _title(sim, "return"))
    return stood - len(fight.standing)


def _facts(sim: Simulation, row: UniqueTurn) -> set[str]:
    """What the turn's moments ask of the pools, before they fill up again."""
    state = sim.state
    found = set()
    if state.mana * 4 < state.max_mana:
        found.add("low_mana")
    if state.hp * 2 < state.max_hp:
        found.add("half_hp")
    if row.came and any(m.move == "guard" and moments.worked(m) for m in row.moves):
        found.add("met")
    if keeps.this_turn(state, "feigned"):
        found.add("feigned")
    if any(i in row.came and r.get("dare") for i, r in _kept(sim).foes.items()):
        found.add("dared")
    foe, _, move = keeps.word(state, "guess").partition(":")
    if move and row.shown.get(foe) == move:
        found.add("guessed")
    return found


def ticked(sim: Simulation, since: int) -> int:
    """Burning and the like have taken their share: the chain passes it on. Returns the foes it felled."""
    fight = sim.state.fight
    if fight is None or not keeps.word(sim.state, "chain"):
        return 0
    stood = len(fight.standing)
    _mirrors(sim, since)
    return stood - len(fight.standing)


def _mirrors(sim: Simulation, opened: int) -> None:
    """Chain: what one of the two has lost this turn, the other loses too, until one falls."""
    fight, two = sim.state.fight, keeps.word(sim.state, "chain").split(":")
    if fight is None or len(two) != 2:
        return
    lost = dict.fromkeys(two, 0)
    name = _title(sim, "chain")
    for type_, p in sim.events[opened:]:
        if type_ == "foe_hit" and p["foe"] in lost and p.get("tag") != name:
            lost[p["foe"]] += p["damage"]
    pair = {f.id: f for f in fight.foes if f.id in two}
    for one, other in (two, two[::-1]):
        changes.hurt(sim, pair[other], lost[one], name)
    if not all(f.hp for f in pair.values()):
        keeps.set_word(sim, "chain", "")


def _venom(sim: Simulation, foe: Foe) -> None:
    """The poison bites, unless the foe spent the turn on a block: that stops it."""
    name = _title(sim, "venom")
    intent = next(i for i in sim.rules.data.combat.intents if i.id == foe.intent)
    if intent.guards:
        keeps.on_foe(sim, foe, venom=0)
        keeps.note(sim, f"{name}: {foe.name} spends its turn on stopping the poison")
    else:
        changes.hurt(sim, foe, changes.plain(sim) * changes.VENOM / 100, name)


def _dazzles(sim: Simulation, foes: Sequence[Foe]) -> None:
    kept, now, fight = keeps.of(sim.state), keeps.turn(sim.state), sim.state.fight
    assert kept is not None and fight is not None
    percent = 50 if len(fight.standing) == 1 else 100
    rows = [UniqueCut(foe=f.id, first=now + 1, last=now + 1, percent=percent) for f in foes]
    if rows:
        keeps.save(
            sim, f"{_title(sim, 'glare')}: those who attacked you are blinded", cuts=[*kept.cuts, *rows]
        )


def closes(sim: Simulation, result: str | None) -> None:
    """The turn is over, and the next one has begun or the fight is about to end: did the moment come?"""
    found, state, fight = _parts(sim), sim.state, sim.state.fight
    kept = keeps.of(state)
    if kept is None or fight is None:
        return
    opens(sim)
    kept = keeps.of(state)
    assert kept is not None and kept.now is not None
    row = kept.now.model_copy(update={"facts": sorted({*kept.now.facts, *_after(sim, kept.now)})})
    before = list(kept.turns)
    keeps.save(sim, now=row, closed=True, **_cleaned(kept, fight.exchange, fight.foes))
    if fight.standing and all(f.own.get(keeps.BEHIND) for f in fight.standing):
        own = {f.id: {keeps.BEHIND: 0} for f in fight.standing}
        keeps.save(sim, "The wall falls: nobody is left on your side of it", own=own)
    if found is None:
        return
    held, _, moment, change = found
    if held.row.pair is None and state.hp and result in (None, *WON):
        now_kept = keeps.of(state)
        assert now_kept is not None
        turn = moments.Turn(state, sim.rules.data, now_kept, row, before)
        spent = held.params["once"] and now_kept.fired
        if not spent and moments.MOMENTS[moment](turn):
            if result is None or change in (*changes.WITH_NOBODY, "ember"):
                _comes(sim, held, change)
            else:
                said = f"{held.label}: {_title(sim, change)} waits for the next fight"
                keeps.set_word(sim, keeps.CHANGE, change, said)
            if moment in ("varied", "called"):
                keeps.set_num(sim, moment, len(before) + 1)


def _comes(sim: Simulation, held: Held, change: str) -> None:
    if changes.comes(sim, change):
        kept = keeps.of(sim.state)
        assert kept is not None
        keeps.save(sim, fired=kept.fired + 1)
        sim.emit("unique_came", {"talent": held.id, "name": held.label, "text": _title(sim, change)})


def _after(sim: Simulation, row: UniqueTurn) -> set[str]:
    """What can be told only once burning and the like are over."""
    state, fight = sim.state, sim.state.fight
    assert fight is not None
    here = [f for f in fight.foes if f.id in row.shown]
    found = set()
    if any(not f.hp and not f.settled for f in here):
        found.add("fell")
    if any(f.settled for f in here):
        found.add("gave_up")
    ran_out = any(set(row.marks.get(f.id, [])) - set(_marks(f)) for f in here if not f.settled)
    if ran_out or any(not f.hp and (_marks(f) or row.marks.get(f.id)) for f in here):
        found.add("mark_ended")
    if any(f.hp * 2 < f.max_hp and not keeps.foe_num(state, f, "worn") for f in here):
        found.add("worn")
    used = {m.skill for m in row.moves}
    if any(s not in state.cooldowns and s not in used for s in row.waits):
        found.add("rested")
    if len(fight.standing) == 1:
        found.add("one_left")
    return found


_TURNS = ("die_called", "visitor_takes", "bargained", "memory_used")  # Gone with the turn, used or not.


def _cleaned(kept: UniqueFight, now: int, foes: Sequence[Foe]) -> dict[str, Any]:
    """The record as the next turn finds it: what was for the turn that is over goes."""
    nums = {k: n for k, n in kept.nums.items() if k not in _TURNS}
    words = {k: w for k, w in kept.words.items() if k not in ("reflects", "formula")}
    if kept.nums.get("memory_used"):
        words.pop("memory", None)
    if said := words.pop("next_guess", ""):  # What was said for the next turn is for the one that begins.
        words["guess"] = said
    else:
        words.pop("guess", None)
    rows = {}
    for foe in foes:
        row = {k: n for k, n in kept.foes.get(foe.id, {}).items() if k not in ("dare", "next_dare")}
        row |= {"worn": 1} if foe.hp * 2 < foe.max_hp else {}
        row |= {"dare": 1} if kept.foes.get(foe.id, {}).get("next_dare") else {}
        if row:
            rows[foe.id] = row
    own = {
        f.id: {k: f.own[k] - 1 for k in (keeps.OPEN, keeps.BEHIND) if f.own.get(k)}
        for f in foes
        if f.own.get(keeps.OPEN) or f.own.get(keeps.BEHIND)
    }
    return {
        "nums": nums,
        "words": words,
        "foes": rows,
        "cuts": [c for c in kept.cuts if c.last >= now],
        "due": [d for d in kept.due if d.what != "back" or d.turn >= now],
        **({"own": own} if own else {}),
    }
