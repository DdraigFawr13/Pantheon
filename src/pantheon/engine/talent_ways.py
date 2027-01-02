"""What the player says about a grown Talent with a move (MF18.S3b, D-257).

Most ways a Talent grows work by themselves; some leave the player a choice, such as which foe a mark jumps
to. `world/data/talent_growth.yaml` lists the words of each (`says`), `FightMove.talent_says` brings them, and
they stand on the fight (`Fight.says`) until the turn ends, so a preview and the move read the same (GAME-02).
A rule asks `said` or `named`. A way that works once a fight is counted by `spend` and read by `spent`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pantheon.engine import skill_growth, weapon_magic
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Foe, GameState, apply_event, own_copy
from pantheon.engine.talents_held import Held, every, one, working
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.unique import kept as unique_kept
from pantheon.world.schemas import GameData, TalentWay

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

# In `says`: a foe's id, one of a foe's moves, or a mark on a foe, such as `f1:burning`.
FOE, INTENT, MARK = "foe", "intent", "mark"


def grew(state: GameState, data: GameData, kind: str, number: int) -> Held | None:
    """The first Talent at work of this kind that has grown in this way."""
    return next((t for t in working(state, data, kind) if t.way(number)), None)


def _ways(data: GameData, held: Held) -> dict[int, TalentWay]:
    """The ways this Talent has grown in, by number."""
    rows = data.talent_growth.ways.get(held.row.rule_key, ()) if data.talent_growth is not None else ()
    return {n: way for n, way in enumerate(rows, 1) if held.way(n)}


def _friend_near(state: GameState, held: Held) -> bool:
    """Friend in Need, way 1 (D-257): on a fight's first turn, if someone would come and has not this week."""
    from pantheon.engine import outside_feats, talent_limits  # They read this module.

    first = state.fight is not None and state.fight.exchange == 1 and not state.fight.trial
    return first and talent_limits.refusal(state, held) is None and bool(outside_feats.friends(state))


def options(state: GameState, data: GameData, held: Held) -> dict[str, str]:
    """The words that can be said about it now, each with what it does."""
    fight = state.fight
    if held.kind == unique_kept.KIND:  # D-261.
        from pantheon.engine.unique import fights  # It reads rules that read this module.

        return fights.options(state, data, held)
    found: dict[str, str] = {}
    for number, way in _ways(data, held).items():
        for word, does in way.says.items():
            if word == FOE:
                foes = fight.reachable if fight is not None else []
                if held.kind == "friend" and not _friend_near(state, held):
                    foes = []
                if held.kind == "turncoat":  # Once a fight, and only from a foe that has one.
                    foes = [f for f in foes if f.affinity and not spent(state, held, number)]
                found |= {f.id: f"{f.name}: {does}" for f in foes}
            elif word == INTENT:
                found |= {i.id: f"{i.label}: {does}" for i in data.combat.intents}
            elif word == MARK:
                up = fight.standing if fight is not None else []
                marks = {
                    f"{f.id}:{c}": f"{f.name}, {c}" for f in up for c, n in f.conditions.items() if n > 0
                }
                found |= {i: f"{of}: {does}" for i, of in marks.items()}
            else:
                found[word] = does
    return found


def check(state: GameState, data: GameData, args: FightMove) -> dict[str, list[str]]:
    """What is said with this move, by Talent id, or Rejected before anything is paid."""
    if not args.talent_says:
        return {}
    asked = {i: said.lower().split() for i, said in args.talent_says.items()}
    if state.fight is None:
        raise Rejected("talent_says is for a move in a fight")
    if asked == state.fight.says:  # It stands already: the move has begun.
        return asked
    from pantheon.engine import new_talents  # It reads this module.
    from pantheon.engine.unique import fights

    known = {t.id: t for t in working(state, data)}
    found = {}
    for talent_id, words in asked.items():
        held = known.get(talent_id)
        if held is None:
            raise Rejected(f"talent_says is for a Talent at work: {', '.join(known) or 'there is none'}")
        able = options(state, data, held)
        if not able:
            if held.kind == unique_kept.KIND:
                raise Rejected(f"{held.label} has nothing to choose now")
            raise Rejected(f"{held.label} has grown in no way that takes a choice")
        if not words or not set(words) <= set(able):
            raise Rejected(f"talent_says for {talent_id} takes: {', '.join(able)}")
        if held.kind == "riposte" and not held.in_fight(state).riposte:
            raise Rejected(f"{held.label} has no bonus ready to give")
        if held.kind == "follow_trick" and new_talents.trick_given(state, args.target) is None:
            raise Rejected(f"{held.label} has no foe that was tricked")
        if held.kind == unique_kept.KIND:
            fights.check(held, words)
        found[talent_id] = words
    ally = state.fight.ally if state.fight is not None else None
    if any("companion" in words for words in found.values()) and (ally is None or not ally.hits_left):
        raise Rejected("there is no companion up to give it to")
    return found


def _follows(
    state: GameState, data: GameData, says: dict[str, list[str]], target: str | None
) -> list[tuple[str, dict[str, Any]]]:
    """The events of what is said: that it stands, then what a choice does before the move itself does
    anything, so that a price, the odds and the roll all see it."""
    from pantheon.engine import new_talents

    assert state.fight is not None
    found: list[tuple[str, dict[str, Any]]] = [("talent_said", {"says": says})]
    for held in working(state, data, "turncoat", "riposte", "follow_trick", "friend"):
        words = says.get(held.id, [])
        if held.kind == "riposte" and "companion" in words:
            assert state.fight.ally is not None
            name, amount = state.fight.ally.name, int(held.params["bonus"])
            tag = f"{name} is likelier to hit this turn"
            part = {"skill": held.id, "by": held.label, "name": name, "part": "steady", "words": tag}
            found.append(("ally_part", {**part, "amount": amount, "exchanges": 1}))
            found.append(("talent_marks_set", {"talent": held.id, "marks": {"riposte": False}}))
        if held.kind == "follow_trick" and "companion" in words:
            tricked = new_talents.trick_given(state, target)
            found += new_talents.give_trick(held, tricked) if tricked is not None else []
        lender = next((f for f in state.fight.reachable if f.id in words), None)
        if held.kind == "friend" and lender is not None:
            found += _friend_holds(state, held, lender)
        if held.kind == "turncoat" and lender is not None:
            skills = int(held.params["skills"])
            found.append(("element_lent", {"element": lender.affinity, "foe": lender.id, "skills": skills}))
            tag = f"{held.label}: your next skill takes {lender.name}'s affinity"
            found.append(("talent_way_used", {"talent": held.id, "way": 2, "name": held.label, "tag": tag}))
    return found


def _friend_holds(state: GameState, held: Held, foe: Foe) -> list[tuple[str, dict[str, Any]]]:
    from pantheon.engine import outside_feats

    comes = outside_feats.friends(state)[0].name
    tag = f"{held.label}: {comes} turns up and holds {foe.name} back this turn"
    on = {"foe": foe.id, "name": foe.name, "condition": "held", "exchanges": 1, "tag": tag}
    return [("condition_applied", on), ("talent_spent", {"talent": held.id})]


def using(state: GameState, data: GameData, args: FightMove) -> GameState:
    """The state as this move finds it: how its skill and its Talents are used stand on the fight. A copy, for
    a preview; the move itself has put it there already (`used`)."""
    state = skill_growth.using(state, data, args)
    waits = unique_kept.ready(state)
    if state.fight is None or not (args.talent_says or state.fight.says or waits):
        return state
    says = check(state, data, args)
    if says == state.fight.says and not waits:
        return state
    if not waits and one(state, data, unique_kept.KIND) is None:
        begun = _follows(state, data, says, args.target)
        state = own_copy(state)
        for type_, payload in begun:
            apply_event(state, type_, payload)
        return state
    sim = Simulation(state, RngStreams.from_seed(0), Rules(data, {}), 0)
    _begin(sim, args, says)
    return sim.state


def _begin(sim: Simulation, args: FightMove, says: dict[str, list[str]]) -> None:
    """What is said stands, and does what it does before the move itself does anything."""
    from pantheon.engine.unique import fights

    assert sim.state.fight is not None
    before = sim.state.fight.says
    if says != before:
        for type_, payload in _follows(sim.state, sim.rules.data, says, args.target):
            sim.emit(type_, payload)
    held = one(sim.state, sim.rules.data, unique_kept.KIND)
    if held is not None:
        fresh = [w for w in says.get(held.id, []) if w not in before.get(held.id, ())]
        fights.begins(sim, args, fresh)


def used(sim: Simulation, args: FightMove) -> None:
    """The move begins: what the player said holds until the turn ends."""
    skill_growth.used(sim, args)
    fight = sim.state.fight
    ours = unique_kept.of(sim.state) is not None and (args.trick is None or args.confirmed)
    if fight is None or not (args.talent_says or fight.says or ours):
        return  # A trick whose odds the player has not seen spends nothing yet.
    _begin(sim, args, check(sim.state, sim.rules.data, args))


def said(state: GameState, held: Held | None, word: str) -> bool:
    return held is not None and state.fight is not None and word in state.fight.says.get(held.id, ())


def named(state: GameState, held: Held | None) -> Foe | None:
    """The foe the player named for it, while it stands."""
    if held is None or state.fight is None:
        return None
    words = state.fight.says.get(held.id, ())
    return next((f for f in state.fight.standing if f.id in words), None)


def spent(state: GameState, held: Held, number: int) -> bool:
    """Whether a way that works once a fight is used up."""
    return number in held.in_fight(state).ways


def spend(sim: Simulation, held: Held, number: int, tag: str = "") -> None:
    more: dict[str, Any] = {"tag": f"{held.label}: {tag}"} if tag else {}
    sim.emit("talent_way_used", {"talent": held.id, "way": number, "name": held.label, **more})


def rivers(state: GameState, data: GameData) -> tuple[str, ...]:
    """The pair of a `two_rivers` Talent: the two strongest affinities, or the two the player chose."""
    from pantheon.engine import affinity  # Here: so this module stays below the rules that read it.

    chosen = state.skill_notes.get("two_rivers", {})
    pair = (chosen.get("one"), chosen.get("two"))
    if grew(state, data, "two_rivers", 1) is not None and all(a in affinity.awake(state) for a in pair):
        return (str(pair[0]), str(pair[1]))
    return tuple(affinity.strongest(state))


# From one fight to the next ---------------------------------------------------------------------------------


def kind_of(foe: Foe) -> str:
    """What a weakness is remembered by: the creature, else the foe kind, else its name."""
    return foe.creature or foe.kind or foe.name.casefold()


def remember(sim: Simulation, foes: list[Foe]) -> None:
    """Lingers, way 1: these foes get away with the marks they have on them."""
    state = sim.state
    if grew(state, sim.rules.data, "lingering", 1) is None:
        return
    more = {f.name.casefold(): dict(f.conditions) for f in foes if f.conditions}
    if more:
        sim.emit("foes_remembered", {"marks": {**state.foe_marks, **more}, "weak": state.foe_weak})


def stays_weak(sim: Simulation, held: Held, foe: Foe, weak: str) -> list[Foe]:
    """Make a Weakness, way 1: it is known of the foe's whole kind until a full rest. Returns the others of
    that kind here."""
    state = sim.state
    if not held.way(1) or state.fight is None:
        return []
    kind = kind_of(foe)
    known = list(dict.fromkeys([*state.foe_weak.get(kind, []), weak]))
    sim.emit("foes_remembered", {"marks": state.foe_marks, "weak": {**state.foe_weak, kind: known}})
    return [f for f in state.fight.standing if f is not foe and kind_of(f) == kind]


def fight_begins(sim: Simulation) -> None:
    """What outlasted the last fight is back: a Talent's own mark, the marks on a foe that got away, and the
    weakness of a kind of foe."""
    from pantheon.engine import new_talents, talents_on_talents
    from pantheon.engine.magic import WEAK, apply_condition
    from pantheon.engine.unique import fights

    fights.starts(sim)
    new_talents.fight_begins(sim)
    talents_on_talents.fight_begins(sim)

    state, data = sim.state, sim.rules.data
    assert state.fight is not None
    for held in working(state, data, "momentum", "echo"):
        kept = {k: v for k, v in {"streak": held.own.kept.get("momentum")}.items() if v}
        kept |= {"echo_form": form} if (form := held.own.kept.get("echo")) else {}
        if kept:
            sim.emit("talent_marks_set", {"talent": held.id, "marks": kept})
            sim.emit("talent_kept", {"talent": held.id, "keeps": {}})
    marks = dict(state.foe_marks)
    for foe in state.fight.standing:
        for condition, left in sorted(marks.pop(foe.name.casefold(), {}).items()):
            apply_condition(sim, foe, condition, left, tag=f"{foe.name} still has your mark", exact=True)
        for weak in state.foe_weak.get(kind_of(foe), []):
            label = data.affinities.label(weak)
            tag = f"{foe.name} is still weak to {label}"
            sim.emit("own_changed", {"key": WEAK + weak, "to": 1, "foe": foe.id, "tag": tag})
    if marks != state.foe_marks:
        sim.emit("foes_remembered", {"marks": marks, "weak": state.foe_weak})


def fight_ends(sim: Simulation, won: bool = False) -> None:
    """Read before the fight is gone: what a Talent carries into the next one."""
    state = sim.state
    if state.fight is None:
        return
    from pantheon.engine import outside_feats, talents_on_talents  # They read this module.
    from pantheon.engine.unique import fights

    fights.over(sim)
    talents_on_talents.fight_ends(sim, won)
    outside_feats.fight_over(sim)
    remember(sim, state.fight.standing)
    for held in working(state, sim.rules.data, "momentum", "echo"):
        mark = held.in_fight(state)
        value = mark.streak if held.kind == "momentum" else mark.echo_form
        if held.way(2) and value:
            sim.emit("talent_kept", {"talent": held.id, "keeps": {held.kind: value}})


def told(state: GameState, data: GameData) -> dict[str, dict[str, Any]]:
    """For the narrator: how each held Talent has grown, and in a fight the words a choice of it takes."""
    from pantheon.engine.unique import fights, parts

    found: dict[str, dict[str, Any]] = {}
    for held in every(state, data):
        gift = (
            held.kind == unique_kept.KIND or held.own.gift is not None
        ) and held.row.pair is None  # A Legendary's (D-261).
        row: dict[str, Any] = {"gift": parts.gift_text(data, held)} if gift else {}
        if held.row.pair and state.fight is None:
            row["formula_minutes_left"] = max(0, held.own.formula_until - state.minutes)
            row["cast"] = (
                "Add formula={skill, purpose, target} for the second spell. Pay both, share one check."
            )
            if any(weapon_magic.makes(weapon_magic.of(data, s)) for s in state.skills):
                row["cast"] += " Conjure Weapon may be both, with two shapes: two weapons at once."
        if gift:
            row["gift_ready"] = parts.gift_ready(state, held)
        if held.kind == unique_kept.KIND:
            able = fights.told(state, data, options(state, data, held)) if state.fight is not None else {}
            found[held.id] = row | ({"talent_says": able} if able else {})
            continue
        ways = _ways(data, held)
        if row:
            found[held.id] = row
        if not ways:
            continue
        found[held.id] = {"grown": [w.text for w in ways.values()]}
        if state.fight is not None and (able := options(state, data, held)):
            found[held.id]["talent_says"] = able
    return found
