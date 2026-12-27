"""The fifteen new Talents for fights (MF18.S3c, D-257; docs/specs/new-talents.md, "The Talents").

Their rows are in `world/data/adapted/mf18_s3c.yaml`, the texts of their two ways to grow in
`world/data/talent_growth.yaml`. Seven are called on with a move (`talents.CALLED`); the others work by
themselves. What one remembers in a fight is in its `TalentInFight`, or on the foe (`Foe.own`). The three that
build on another Talent are in `talents_on_talents.py`. `tools`, `combat`, `talent_moves`, `magic`, `settle`,
`fight_tricks` and `companion` call these where the moment comes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import skill_growth, talent_ways
from pantheon.engine.checks import Outcome
from pantheon.engine.state import AWAY, Foe, GameState
from pantheon.engine.talents_held import Held, one
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill, Talent

if TYPE_CHECKING:
    from pantheon.engine.tools import FightMove

# What calling on one with a move does (`talents.CALLED`).
DOUBLE, ALL_MANA, KEEP, SKIP = "double", "all_mana", "keep", "skip"
SETUP, TALK, DRINK = "setup", "talk", "drink"
ACTS = (DOUBLE, ALL_MANA, KEEP, SKIP, SETUP, TALK, DRINK)
FIRST = (SETUP, TALK, DRINK)  # The act has its own price and roll, and the turn's own move follows it.
GUARDS, HITS = skill_growth.BLOCKS, skill_growth.ATTACKS
CLEAN = (Outcome.TRIUMPH, Outcome.SUCCESS)
# On a foe: what the character knows of its heavy attack, a trick that worked on it, and one given away.
LEARNED, TRICKED, FOR_ALLY, HESITATES = "learned", "tricked", "tricked_for_ally", "hesitates"
_MARKED = "condition_applied"
# The rule of each kind, for `talents.rule`: `often` is its uses a fight, and `part` its percent in words.
RULES = {
    "pay_double": "{often}, pay a skill's price twice. It rolls twice and you keep the better result.",
    "all_mana": "{often}, one skill succeeds with no roll, and it uses up all the mana you have left. "
    "You need at least {part} your full mana.",
    "keep_guarding": "{often}, after a guard skill succeeds, you may pay its price again next turn. It "
    "guards you for that turn as well, on top of your move.",
    "skip_wait": "{often}, use a skill you would have to wait for. It costs twice its price.",
    "reclaim_power": "When your skill brings a foe to 0 HP, you get that skill's price back.",
    "mix_magic": "In a fight, a skill costs {part} if its affinity differs from that of the last skill "
    "you used.",
    "mana_from_pain": "When a foe hurts you, {part} of the HP you lose comes back as mana.",
    "magic_weapon": "Your plain attacks count as your strongest affinity. They use the foe's weakness "
    "and can leave that affinity's mark.",
    "one_for_all": "{often}, when you put a mark on a foe, every other foe in the fight gets it too.",
    "parting_sting": "When a mark you left on a foe runs out, the foe takes {part} of a plain attack's "
    "damage.",
    "set_up_first": "On the first turn of a fight, you may use one skill that does no damage on top of "
    "your move.",
    "learn_blow": "After a foe's heavy attack hurts you, that foe's next heavy attack misses you. This "
    "works once for each foe.",
    "follow_trick": "After a trick works on a foe, your next attack on that foe succeeds with no roll.",
    "talk_fight": "{often}, on top of your move, try to talk a foe into giving up. The usual roll decides.",
    "quick_drink": "{often}, use a tonic or a tool on top of your move.",
    "talent_and_spell": "{often}, on a turn when you call on another feat or your Talent, the skill "
    "you use costs nothing.",
    "save_talent": "If you win a fight without calling on a feat or Talent that works once a fight, you may "
    "call on it two times in the next fight instead of one.",
    "borrowed_talent": "At each full rest, choose one feat or Talent you were offered and turned down. "
    "You have it until the next full rest, and you can't choose the same one twice in a row.",
}
_READY, _USED = 1, 2  # `LEARNED`: its next heavy attack misses, and it has missed.
_BY_ITSELF = ("companion", "stray", "talent")  # Sources of a foe's loss that are not the skill's.


def _used(sim: Simulation, held: Held, act: str, **more: Any) -> None:
    sim.emit("talent_used", {"talent": held.id, "name": held.label, "act": act, **more})


def _on(sim: Simulation, foe: Foe, key: str, to: int, tag: str = "") -> None:
    sim.emit("own_changed", {"key": key, "to": to, "foe": foe.id, **({"tag": tag} if tag else {})})


def _keeps(sim: Simulation, held: Held, **marks: Any) -> None:
    sim.emit("talent_marks_set", {"talent": held.id, "marks": marks})


def _half(amount: int, percent: int) -> int:
    return math.ceil(amount * percent / 100)


def rule(kind: str, params: dict[str, Any], often: str) -> str:
    percent = int(params.get("percent", 0))
    return RULES.get(kind, "").format(often=often, part="half" if percent == 50 else f"{percent} %")


# Who can use one --------------------------------------------------------------------------------------------


def works(data: GameData, chosen: Talent, skills: Sequence[Skill]) -> bool:
    """Whether any of these skills, held or on offer, sets this Talent off (`talent_draw.works`)."""
    from pantheon.engine.talent_draw import in_fights, leaves_condition  # It imports this module.

    fighting = [s for s in skills if in_fights(data, s)]
    costed = [s for s in fighting if s.pool is not None]
    match chosen.kind:
        case "pay_double":
            return any(s.form not in GUARDS for s in costed)
        case "all_mana" | "mana_from_pain":
            return any(s.pool == "mana" for s in costed)
        case "keep_guarding":
            return any(s.form in GUARDS for s in costed)
        case "skip_wait":
            return any(s.cooldown for s in fighting)
        case "reclaim_power":
            return any(s.form in HITS for s in costed)
        case "mix_magic":
            return len({a for s in costed for a in s.affinities}) > 1
        case "one_for_all" | "parting_sting":
            return any(leaves_condition(data, s) for s in skills)
        case "set_up_first":
            return any(s.form not in (*HITS, "move") for s in fighting)
        case "talent_and_spell":
            return bool(costed)
    return True


# Called on with a move --------------------------------------------------------------------------------------


def check_call(
    state: GameState, data: GameData, args: FightMove, held: Held, act: str, skill: Skill | None
) -> None:
    """Refuse a call on one of these that cannot be, from state alone (GAME-02)."""
    fight, name = state.fight, held.label
    assert fight is not None
    if act in (DOUBLE, ALL_MANA, SKIP, SETUP) and skill is None:
        raise Rejected(f"{name} goes with a skill")
    if act == ALL_MANA:
        least = 25 if held.way(1) else int(held.params["percent"])
        if state.mana <= 0 or state.mana * 100 < state.max_mana * least:
            raise Rejected(
                f"{name} needs {_half(state.max_mana, least)} mana left, and there is {state.mana}"
            )
        if args.pay_with_hp or args.pay_with_stamina or args.pay_with_coin:
            raise Rejected(f"{name} is paid in mana")
    if act == SKIP and skill is not None and not state.cooldowns.get(skill.id):
        raise Rejected(f"{skill.name} is not waiting, so it needs no Talent")
    if act == KEEP:
        mark = held.in_fight(state)
        if mark.skill is None or mark.at != fight.exchange - 1:
            raise Rejected(f"{name} goes with the turn right after a guard skill that worked")
    if act == SETUP and skill is not None:
        if fight.exchange > 1 and not held.way(1):
            raise Rejected(f"{name} works on the first turn of a fight")
        if skill.form in HITS:
            raise Rejected(f"{name} is for a skill that does no damage")
    if act == DRINK:
        _drinker(state, data, args, held)


def keep_price(state: GameState, held: Held) -> tuple[str, int]:
    """Keep Guarding: (the pool, what the guard costs again)."""
    mark = held.in_fight(state)
    return str(mark.pool), _half(mark.size, 50) if held.way(1) else mark.size


def check_keep(state: GameState, held: Held, paid: tuple[str | None, int, int]) -> None:
    """Refuse it when what is left after the move's own price can't pay for the guard too."""
    pool, price = keep_price(state, held)
    left = (state.mana if pool == "mana" else state.stamina) - (paid[1] if paid[0] == pool else 0)
    if price > left:
        raise Rejected(f"{held.label} costs {price} {pool} more than the move, and {max(0, left)} is left")


def charged(state: GameState, data: GameData, act: str | None, skill: Skill, cost: int) -> int:
    """The skill's price as the Talent called on changes it."""
    if act == DOUBLE:
        return 2 * cost
    if act == "again" and talent_ways.grew(state, data, "join_again", 1) is not None:  # D-257.
        return cost - cost // 2
    held = one(state, data, "skip_wait") if act == SKIP else None
    if held is None:
        return cost
    from pantheon.engine import affinity  # Here: it reads the Talents.

    strongest = next(iter(affinity.strongest(state)), None)
    return cost if held.way(1) and strongest in skill.affinities else 2 * cost


def free_setup(state: GameState, data: GameData, act: str | None) -> bool:
    return act == SETUP and talent_ways.grew(state, data, "set_up_first", 2) is not None


def called(sim: Simulation, held: Held, act: str) -> str:
    """What the call does as the move begins, after `talent_used`. Returns the words."""
    state, name = sim.state, held.label
    if act != KEEP:
        return "" if act in (TALK, DRINK) else f"{name}."
    pool, price = keep_price(state, held)
    mark = held.in_fight(state)
    if price:
        sim.emit("pool_paid", {"pool": pool, "amount": price, "reason": name})
    stops, skill = mark.free_used, str(mark.skill)
    sim.emit("block_held", {"percent": stops, "tag": f"{name}: {skill} still guards you this turn"})
    _keeps(sim, held, skill=None)
    return f"{name}: the guard of last turn still stands."


def guarded(sim: Simulation, skill: Skill | None, outcome: Outcome | None, block: int) -> None:
    """Keep Guarding: a guard skill has worked, so it can be kept up next turn at its price."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, "keep_guarding")
    fight = state.fight
    if held is None or fight is None or skill is None or skill.form not in GUARDS or outcome not in CLEAN:
        return
    from pantheon.engine import talents  # It imports what imports this module.

    if (
        skill.pool is None
        or fight.used_small(skill.id)
        or block <= 0
        or not talents.fight_left(state, held, data)
    ):
        return
    from pantheon.engine import prices

    paid = next((p for t, p in reversed(sim.events) if t == "skill_spent" and p["skill"] == skill.id), None)
    price = paid["cost"] if paid is not None and paid["pool"] == skill.pool else 0
    price = price or prices.now(state, skill.cost)  # A free one is kept up at its usual price.
    _keeps(
        sim, held, skill=skill.name, pool=skill.pool, size=price, at=fight.exchange, free_used=min(100, block)
    )


def ally_open(state: GameState, data: GameData) -> bool:
    """Whether the guard that stands this turn is a kept one, which guards the character alone: a companion
    is still in reach. One that has grown so (way 2) guards them both, as the first turn's guard did."""
    held, fight = one(state, data, "keep_guarding"), state.fight
    if held is None or fight is None or not fight.held_block or held.way(2):
        return False
    mark = held.in_fight(state)
    return mark.uses > 0 and mark.at == fight.exchange - 1


# Pay Double and All My Mana ---------------------------------------------------------------------------------


def paid_back(sim: Simulation, held: Held, skill: Skill, paid: tuple[str | None, int, int]) -> str:
    """Pay Double, way 2: both rolls worked, so the second payment comes back."""
    pool, cost, _ = paid
    rolled = next((p for t, p in reversed(sim.events) if t == "check_resolved"), None)
    if not held.way(2) or pool not in ("mana", "stamina") or cost < 2 or rolled is None:
        return ""
    if not rolled.get("both"):
        return ""
    sim.emit("skill_refunded", {"skill": skill.id, "pool": pool, "amount": cost // 2, "name": held.label})
    return f"{held.label}: both rolls worked, so {cost // 2} {pool} comes back."


# What a price in HP is called on its event, never the harm of a spell that went wrong.
_PRICES = ("surge", "blood_price", "overdrive", "talent", "own")

# Prices, and what comes back --------------------------------------------------------------------------------


def _differs(held: Held, skill: Skill, last: Sequence[str]) -> bool:
    if not skill.affinities or not last:
        return False
    joined = len(skill.affinities) > 1 or len(last) > 1
    return (held.way(1) and joined) or not set(last) & set(skill.affinities)


def mixed(state: GameState, data: GameData, skill: Skill, cost: int) -> int:
    """Mix Your Magic: half the price when the last skill was of another affinity, never below 1."""
    if not cost or (held := one(state, data, "mix_magic")) is None:
        return cost
    if state.fight is not None:
        last = held.in_fight(state).last
    else:
        last = str(state.skill_notes.get(held.kind, {}).get("last", "")).split() if held.way(2) else []
    return max(1, cost * int(held.params["percent"]) // 100) if _differs(held, skill, last) else cost


def spent(sim: Simulation, skill: Skill | None) -> None:
    """A skill has been used: what Mix Your Magic goes by next time."""
    state = sim.state
    held = one(state, sim.rules.data, "mix_magic")
    if held is None or skill is None or not skill.affinities:
        return
    if state.fight is not None:
        _keeps(sim, held, last=list(skill.affinities))
    elif held.way(2):
        sim.emit("skill_noted", {"skill": held.kind, "set": {"last": " ".join(skill.affinities)}})


def reclaim(
    sim: Simulation, opened: int, skill: Skill | None, pool: str | None, paid: int, was_full: bool
) -> str:
    """Reclaim Power: a skill that brought a foe down in these events gives its price back. `was_full`: its
    pool was full before it was paid. Read once the turn is over, and the fight may be too."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, "reclaim_power")
    if held is None or skill is None or not paid or pool not in ("mana", "stamina"):
        return ""
    events = sim.events[opened:]
    put = {(p["foe"], p["condition"]) for t, p in events if t == _MARKED}  # Its own mark finishes for it.
    by_itself = {*_BY_ITSELF, *(c.id for c in data.conditions)}
    fell = [(p["foe"], p.get("source")) for t, p in events if t == "foe_hit" and not p["left"]]
    works = any(source not in by_itself or (foe, source) in put for foe, source in fell)
    works = works or (held.way(1) and any(t == "foe_settled" and not p["left"] for t, p in events))
    works = works or (held.way(1) and any(p.get("condition") == AWAY for t, p in events if t == _MARKED))
    if not works:
        return ""
    if held.way(2) and was_full and (heal := min(paid, state.mendable)) and not state.downed:
        said = {"kind": "heal", "amount": heal, "source": "talent", "reason": held.label}
        sim.emit("effect_applied", said)
        return f"{held.label}: the {paid} {pool} comes back as {heal} HP."
    back = min(paid, max(0, state.mana_spent if pool == "mana" else state.stamina_spent))
    if not back:
        return ""
    sim.emit("skill_refunded", {"skill": skill.id, "pool": pool, "amount": back, "name": held.label})
    return f"{held.label}: {back} {pool} comes back."


def hurt(sim: Simulation, lost: int) -> None:
    """Mana from Pain: part of the HP lost comes back as mana. With full mana the companion may get it."""
    state, data = sim.state, sim.rules.data
    held = one(state, data, "mana_from_pain")
    if held is None or lost <= 0 or state.downed:
        return
    back = _half(lost, int(held.params["percent"]))
    if state.mana_spent > 0:
        mana = min(back, state.mana_spent)
        sim.emit("pools_restored", {"mana": mana, "stamina": 0, "reason": held.label})
        return
    ally = state.fight.ally if state.fight is not None else None
    if not held.way(2) or ally is None or not ally.hits_left:
        return
    from pantheon.engine import companion  # It imports what imports this module.

    # They count in hits: what is too little for one waits for the next blow.
    full = companion.full_hits(data, ally)
    gathered = held.in_fight(state).size + back
    hits = min(gathered * full // state.max_hp, full - ally.hits_left)
    _keeps(sim, held, size=0 if hits else gathered)
    if hits > 0:
        words = f"{ally.name} gets back {hits} hit{'' if hits == 1 else 's'}"
        part = {"skill": held.id, "by": held.label, "name": ally.name, "part": "mend", "hits": hits}
        sim.emit("ally_part", {**part, "words": words})


def paid_hp(sim: Simulation, since: int) -> None:
    """Mana from Pain, way 1: HP paid as a price since that event counts too."""
    if talent_ways.grew(sim.state, sim.rules.data, "mana_from_pain", 1) is None:
        return
    paid = [p for t, p in sim.events[since:] if t == "effect_applied" and p["kind"] == "damage"]
    hurt(sim, sum(p["amount"] for p in paid if p["source"] in _PRICES))


# Marks ------------------------------------------------------------------------------------------------------


def weapon_of(state: GameState, data: GameData) -> str | None:
    """Magic Weapon: the affinity plain attacks count as, the strongest or the one chosen."""
    held = one(state, data, "magic_weapon")
    if held is None:
        return None
    from pantheon.engine import affinity

    if not affinity.on(state):
        return max(
            (a for a, n in state.affinities.items() if n), key=lambda a: state.affinities[a], default=None
        )
    at = state.skill_notes.get(held.kind, {}).get("at") if held.way(1) else None
    return str(at) if at in affinity.awake(state) else next(iter(affinity.strongest(state)), None)


def weapon_marks(state: GameState, data: GameData) -> list[str]:
    """What a plain attack that works leaves on its foe."""
    mine = weapon_of(state, data)
    if mine is None:
        return []
    found = [c.id for c in data.conditions if mine in c.applied_by]
    known = data.talent_growth.marks.get(mine) if data.talent_growth is not None else None
    return found or ([known] if known is not None else [])


def works_own(state: GameState, data: GameData) -> tuple[str, ...]:
    """Magic Weapon, way 2: the affinity whose own resource a plain attack works."""
    held = talent_ways.grew(state, data, "magic_weapon", 2)
    mine = weapon_of(state, data) if held is not None else None
    return (mine,) if mine is not None else ()


def spreads(sim: Simulation, foe: Foe, condition: str, turns: int) -> None:
    """One for All: the first mark of the fight that can goes on the other foes too. One that has grown so
    waits until the player says which mark it is, and may be told which foes."""
    from pantheon.engine import magic, talents  # They import what imports this module.

    state, data = sim.state, sim.rules.data
    held = one(state, data, "one_for_all")
    if held is None or state.fight is None or condition == AWAY or not talents.fight_left(state, held):
        return
    others = [f for f in state.fight.reachable if f is not foe and f.conditions.get(condition, 0) < turns]
    if held.way(1):
        words = state.fight.says.get(held.id, [])
        named = [f for f in others if f.id in words]
        others = named or (others if "spread" in words else [])
    if not others:
        return
    known = data.condition_of(condition)
    tag = f"{held.label}: {known.name if known else condition}"
    _used(sim, held, "spread")
    for other in others:
        magic.apply_condition(sim, other, condition, turns + held.way(2), tag=tag, tied=True)


def _sting(sim: Simulation, held: Held, foe: Foe, condition: str) -> tuple[int, str]:
    from pantheon.engine import foe_hp

    data = sim.rules.data
    whole = foe_hp.hit(sim.state, data) * data.combat.attack_hits[Outcome.SUCCESS.value]
    size = _half(whole, int(held.params["percent"]))
    lost = foe_hp.cut(sim, foe, size, source="talent", tag=held.label).damage
    known = data.condition_of(condition)
    left = "and is down" if not foe.hp else f"and has {foe.hp} left"
    word = known.name if known else condition
    return int(not foe.hp), f"{held.label}: as {word} ends, {foe.name} loses {lost} HP {left}."


def _heir(sim: Simulation, held: Held, fallen: Foe, condition: str) -> tuple[Foe, str] | None:
    """Parting Sting, way 2: who gets the mark of a foe that its damage brought down."""
    fight = sim.state.fight
    if fight is None or not held.way(2):
        return None
    chosen = talent_ways.named(sim.state, held)
    others = [f for f in fight.reachable if f is not fallen and f.hp]
    heir = chosen if chosen in others else next(iter(others), None)
    return (heir, condition) if heir is not None else None


def hand_on(sim: Simulation, heirs: Sequence[tuple[Foe, str]]) -> None:
    """The marks go to them once the turn is over, so that they count from the next one."""
    from pantheon.engine import magic

    held = one(sim.state, sim.rules.data, "parting_sting")
    for foe, condition in heirs:
        if held is not None and foe.hp:
            known = sim.rules.data.condition_of(condition)
            turns = max(foe.conditions.get(condition, 0), magic.hit_length(sim.rules.data, condition))
            tag = f"{held.label}: {known.name if known else condition}"
            magic.apply_condition(sim, foe, condition, turns, tag=tag)


def stings(sim: Simulation, ran_out: Sequence[tuple[str, str]]) -> tuple[int, list[tuple[Foe, str]]]:
    """Parting Sting: each foe a mark has just run out on loses HP, once a turn. Returns how many fell, and
    where their marks go."""
    fight, held = sim.state.fight, one(sim.state, sim.rules.data, "parting_sting")
    if held is None or fight is None:
        return 0, []
    felled, heirs, stung = 0, [], set()
    for foe_id, condition in ran_out:
        foe = next((f for f in fight.standing if f.id == foe_id), None)
        if foe is None or foe_id in stung or condition == AWAY:
            continue
        stung.add(foe_id)
        fell, _ = _sting(sim, held, foe, condition)
        if fell and (heir := _heir(sim, held, foe, condition)) is not None:
            heirs.append(heir)
        felled += fell
    return felled, heirs


def _early(state: GameState, held: Held) -> tuple[Foe, str] | None:
    """Parting Sting, way 1: the mark the player ends now."""
    fight = state.fight
    for foe in fight.standing if fight is not None and held.way(1) else []:
        for condition, left in foe.conditions.items():
            if left > 0 and talent_ways.said(state, held, f"{foe.id}:{condition}"):
                return foe, condition
    return None


def ends_early(sim: Simulation) -> tuple[list[str], int]:
    """The mark that the player ends, once the move is done and before the foes strike. Returns the words, and
    how many foes fell."""
    held = one(sim.state, sim.rules.data, "parting_sting")
    found = _early(sim.state, held) if held is not None else None
    if held is None or found is None:
        return [], 0
    foe, condition = found
    sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition, "early": True})
    fell, words = _sting(sim, held, foe, condition)
    heir = _heir(sim, held, foe, condition) if fell else None
    hand_on(sim, [heir] if heir is not None else [])
    return [words], fell


# Learn the Blow ---------------------------------------------------------------------------------------------


def misses(state: GameState, data: GameData, foe: Foe) -> bool:
    """Whether its heavy attack this turn is one the character has learned."""
    known = foe.own.get(LEARNED) == _READY and foe.intent == "heavy"
    return known and one(state, data, "learn_blow") is not None


def misses_all(state: GameState, data: GameData, foe: Foe) -> bool:
    """Whether it hits nobody then: there is no companion it could go for, or it misses them too."""
    if not misses(state, data, foe):
        return False
    ally = state.fight.ally if state.fight is not None else None
    return ally is None or not ally.hits_left or talent_ways.grew(state, data, "learn_blow", 1) is not None


def dodged(sim: Simulation, foes: Sequence[Foe]) -> list[str]:
    """These foes' heavy attacks were learned, and miss. Returns the words."""
    held, words = one(sim.state, sim.rules.data, "learn_blow"), []
    for foe in foes if held is not None else ():
        assert held is not None
        _on(sim, foe, LEARNED, _USED, f"{held.label}: {foe.name}'s heavy attack misses")
        words.append(f"{held.label}: {foe.name}'s heavy attack misses.")
    return words


def learned(sim: Simulation, foes: Sequence[Foe]) -> list[str]:
    """These foes' heavy attacks have just hurt someone who learns from it, once for each foe."""
    state = sim.state
    held, words = one(state, sim.rules.data, "learn_blow"), []
    if held is None or state.downed:
        return []
    for foe in foes:
        if foe.intent != "heavy" or not foe.hp or foe.own.get(LEARNED):
            continue
        _on(sim, foe, LEARNED, _READY, f"{held.label}: {foe.name}'s next heavy attack will miss")
        words.append(f"{held.label}: {foe.name}'s next heavy attack will miss.")
        kind = talent_ways.kind_of(foe)
        if held.way(2) and kind not in state.skill_notes.get(held.kind, {}):
            sim.emit("skill_noted", {"skill": held.kind, "set": {kind: 1}})
    return words


def fight_begins(sim: Simulation) -> None:
    """Learn the Blow, way 2: the first heavy attack of a kind of foe that is known misses."""
    state = sim.state
    held = talent_ways.grew(state, sim.rules.data, "learn_blow", 2)
    if held is None or state.fight is None:
        return
    known = state.skill_notes.get(held.kind, {})
    for foe in state.fight.standing:
        if talent_ways.kind_of(foe) in known and not foe.own.get(LEARNED):
            _on(sim, foe, LEARNED, _READY, f"{held.label}: {foe.name}'s first heavy attack will miss")


# Follow the Trick, Talk While You Fight, Quick Drink --------------------------------------------------------


# Calling on these tricks a foe too: Party Tricks, Cutting Words, Second Thoughts.
_TRICKS = ("trick", "insult", "change")


def called_trick(sim: Simulation, act: str | None, target: str | None) -> str:
    """Follow the Trick: another Talent has just tricked this foe, on top of the move."""
    fight = sim.state.fight
    if act not in _TRICKS or fight is None:
        return ""
    return tricked(sim, next((f for f in fight.standing if f.id == target), None))


def tricked(sim: Simulation, foe: Foe | None, talked: bool = False) -> str:
    """Follow the Trick: a trick has worked on this foe, or it has listened."""
    held = one(sim.state, sim.rules.data, "follow_trick")
    if held is None or foe is None or not foe.hp or (talked and not held.way(2)):
        return ""
    said = f"{held.label}: your next attack on {foe.name} needs no roll"
    _on(sim, foe, TRICKED, 1, said)
    return f"{held.label}: the next attack on {foe.name} succeeds with no roll."


def follows(state: GameState, data: GameData, args: FightMove) -> Held | None:
    """The Talent, if this attack succeeds with no roll because its foe has just been tricked."""
    if args.move != "attack" or args.long is not None or state.fight is None:
        return None
    foe = next((f for f in state.fight.standing if f.id == args.target), None)
    return one(state, data, "follow_trick") if foe is not None and foe.own.get(TRICKED) else None


def followed(sim: Simulation, target: str | None) -> None:
    """The sure attack is under way, and uses that up."""
    foes = sim.state.fight.foes if sim.state.fight is not None else []
    for foe in [f for f in foes if f.id == target]:
        _on(sim, foe, TRICKED, 0)


def trick_given(state: GameState, target: str | None) -> Foe | None:
    """The tricked foe whose sure hit would go to the companion: the one aimed at, else the first."""
    up = [f for f in state.fight.standing if f.own.get(TRICKED)] if state.fight is not None else []
    return next((f for f in up if f.id == target), next(iter(up), None))


def give_trick(held: Held, foe: Foe) -> list[tuple[str, dict[str, Any]]]:
    """Way 1: the events by which the sure hit goes to the companion."""
    tag = f"{held.label}: your companion's next attack on {foe.name} can't miss"
    return [
        ("own_changed", {"key": TRICKED, "to": 0, "foe": foe.id}),
        ("own_changed", {"key": FOR_ALLY, "to": 1, "foe": foe.id, "tag": tag}),
    ]


def ally_sure(sim: Simulation, foe: Foe) -> bool:
    """Whether the companion's attack on this foe works without a roll, which uses that up."""
    if not foe.own.get(FOR_ALLY):
        return False
    _on(sim, foe, FOR_ALLY, 0)
    return True


def to_all(state: GameState, data: GameData, act: str | None) -> bool:
    """Talk While You Fight, way 2: the terms are for every foe, at the odds of the hardest one."""
    held = talent_ways.grew(state, data, "talk_fight", 2) if act == TALK else None
    return talent_ways.said(state, held, "all")


def talked(sim: Simulation, act: str | None, foe: Foe, outcome: Outcome) -> list[str]:
    """After a try to talk a foe round: what one that failed still does, and one that worked opens."""
    state, data = sim.state, sim.rules.data
    assert state.fight is not None
    if outcome is not Outcome.FAILURE:
        return [tricked(sim, foe, talked=True)]
    held = talent_ways.grew(state, data, "talk_fight", 1) if act == TALK else None
    if held is None:
        return []
    heard = state.fight.reachable if to_all(state, data, act) else [foe]
    for one_foe in heard:
        said = f"{held.label}: {one_foe.name} hesitates, and guards next turn"
        _on(sim, one_foe, HESITATES, state.fight.exchange, said)
    return [f"{f.name} hesitates, and will guard next turn." for f in heard]


def hesitates(state: GameState, foe: Foe) -> bool:
    return state.fight is not None and foe.own.get(HESITATES) == state.fight.exchange


def _drinker(state: GameState, data: GameData, args: FightMove, held: Held) -> str:
    """Quick Drink: `self`, `companion`, or the id of the foe it is thrown at; Rejected if it can't be."""
    from pantheon.engine import companion

    assert state.fight is not None
    ally, whom = state.fight.ally, (args.talent_target or "self").strip().casefold()
    if whom in ("self", "me"):
        return "self"
    item = data.item_of(args.item or "")
    if item is None or not item.heal_percent:
        raise Rejected("only a tonic that heals goes to somebody else")
    if held.way(1) and ally is not None and whom in ("companion", ally.name.casefold()):
        if not ally.hits_left:
            raise Rejected(f"{ally.name} is down")
        if ally.hits_left >= companion.full_hits(data, ally):
            raise Rejected(f"{ally.name} is not hurt")
        return "companion"
    if held.way(2) and (foe := next((f for f in state.fight.reachable if f.id == whom), None)):
        return foe.id
    able = ["self", *["companion"] * held.way(1), *[f.id for f in state.fight.reachable] * held.way(2)]
    raise Rejected(f"talent_target must be one of {', '.join(able)}")


def drinks(state: GameState, data: GameData, args: FightMove) -> str:
    """Who gets the tonic of a move with Quick Drink, and `self` for any other."""
    held = one(state, data, "quick_drink")
    return _drinker(state, data, args, held) if args.talent and held is not None else "self"


def give_tonic(sim: Simulation, item_name: str, heals: int, whom: str) -> str:
    """The tonic goes to the companion, or breaks over a foe. Returns the words."""
    from pantheon.engine import companion, foe_hp

    state, data = sim.state, sim.rules.data
    held = one(state, data, "quick_drink")
    assert state.fight is not None and held is not None
    if whom == "companion":
        ally = state.fight.ally
        assert ally is not None
        full = companion.full_hits(data, ally)
        hits = min(_half(full, heals), full - ally.hits_left)
        words = f"{ally.name} gets back {hits} hit{'' if hits == 1 else 's'}"
        part = {"skill": held.id, "by": held.label, "name": ally.name, "part": "mend", "hits": hits}
        sim.emit("ally_part", {**part, "words": words})
        return f"{words} from {item_name}."
    foe = next(f for f in state.fight.foes if f.id == whom)
    lost = foe_hp.cut(sim, foe, _half(state.max_hp, heals), source="talent", tag=held.label).damage
    return f"{item_name} breaks over {foe.name}, who loses {lost} HP{'.' if foe.hp else ' and is down.'}"


# For the sheet ----------------------------------------------------------------------------------------------


def now(state: GameState, data: GameData, held: Held) -> str:
    """What the Talent holds at this moment, after its rule on the sheet, with a space in front."""
    fight, mark = state.fight, held.in_fight(state)
    label = data.affinities.label
    match held.kind:
        case "magic_weapon" if (at := weapon_of(state, data)) is not None:
            return f" Your plain attacks are {label(at)} now."
        case "mix_magic" if fight is not None and mark.last:
            return f" Your last skill was {' and '.join(label(a) for a in mark.last)}."
        case "keep_guarding" if fight is not None and mark.skill and mark.at == fight.exchange - 1:
            pool, price = keep_price(state, held)
            return f" Now: {mark.skill} guards you this turn too for {price} {pool}."
        case "one_for_all" if fight is not None and mark.uses:
            return " Spent for this fight."
        case "set_up_first" if fight is not None and fight.exchange > 1 and not held.way(1):
            return " Its turn is over in this fight."
        case "follow_trick" | "learn_blow" if fight is not None:
            key = TRICKED if held.kind == "follow_trick" else LEARNED
            names = [f.name for f in fight.standing if f.own.get(key) == 1]
            return f" Ready against {' and '.join(names)}." if names else ""
    return ""
