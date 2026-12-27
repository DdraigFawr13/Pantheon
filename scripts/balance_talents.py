"""The fight Talents' balance report (docs/specs/talents-rework.md, MT.S2; D-197).

Each fight Talent is played on a kit it works with, against the same kit with no Talent and against the fight
Talents that were there before. A level-2 character on the affinity ruleset, rank 1 skills, no armour; the
builder and the fights are `balance_kits.py`'s and `balance_sim.py`'s own. A Talent wins too much if it adds
more than `MARGIN` to the wins that the best older Talent adds.
The Talents for an affinity's own things (MP3.S13, D-199) each play on kits of `own_kits/`, against the same
kit with no Talent.
The Legendary Talents (MF3.S2, D-207) each play twice, in `LEGENDS`: as the kit does, and never guarding,
which wins more here, each against the same way of playing with no Talent. `--only legendary` plays those rows
and the older ones they are held against.
The Talents of MF7.S5 (D-216) are in `ADAPTED`, played the same two ways: `--only s5`.
Those of MF7.S11 are in `MIXED`, the same again, with two or three affinities awake: `--only s11`.
The rarer abilities (MF4, D-208) are in `RARES`, played the same two ways: `--only rare`.
Run: `uv run python scripts/balance_talents.py --runs 200 --date 2026-12-23 --jobs 4 > <report>.md`.
"""

from __future__ import annotations

import argparse
import statistics
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from typing import Any

import balance_kits as kits
import balance_sim as bench
from kit_base import first
from own_kits import KITS as OWN_KITS
from own_kits.adapted_rares import answer_asked

from pantheon.engine import (
    adapted_talents,
    affinity,
    beasts,
    legend_back,
    legend_fights,
    legend_people,
    legend_rolls,
    mix_talents,
    own_paths,
    own_talents,
    rare,
    talent_days,
    talents,
    talents_held,
)
from pantheon.engine.timeline import Rules, Simulation

Move = dict[str, object]
Policy = Callable[[Simulation, str, str], list[Move]]
FIGHTS = (
    bench.Scenario("minions", "3 minions", "minion", 3),
    bench.Scenario("elite", "1 elite", "elite", 1),
    bench.Scenario("pair", "2 standard foes", "standard", 2),
    bench.Scenario("three", "3 standard foes", "standard", 3),
)
MARGIN = 0.05
GOOD = 50  # A roll this low makes most moves work.
ATTACKS, GUARDS = ("bolt", "strike"), ("ward", "guard", "wall")


@dataclass(frozen=True)
class Row:
    talent: str | None
    kit: str
    says: str
    pair: tuple[str, str] | None = None  # Two Rivers: the two affinities awake.
    older: bool = False  # Built before D-197: what the new ones are held against.
    own: bool = False  # `kit` is one of `own_kits/`, with `other` as its attack if there is one (MP3.S13).
    other: str = ""
    bold: bool = False  # Never guards: the second way of playing (D-207).
    # Morning Gift: `attack` has every morning lend an attack skill, the most it can give. Chosen by a Beast:
    # the trick its beast knows.
    # Saved Luck: the roll put away before the fight, of 100; lower is better.
    pick: str = ""
    foes: str = ""  # The affinity every foe belongs to: Distrust Magic does nothing to the rest (D-216).
    rare: bool = False  # `talent` is a rarer ability's id (D-208), ready and unspent before every fight.


# The kits: an attack, a guard for a heavy blow, and what the Talent needs beside them.
SKILLS = {
    "Flame": ("cinder_shot", "ember_mantle", "y_candle"),
    "Iron": ("iron_hail", "iron_skin"),
    "Death": ("grave_chill", "grave_shroud"),
    "Frost": ("rime_dart", "frost_shell"),
    "Mind": ("dread_word", "y_mind_blank", "mindnote"),
    "Wide": ("dread_word", "y_mind_blank", "rime_dart", "grave_chill", "frost_shell"),  # Never Twice's best.
    # For MF7.S5: an attack that must wait, a skill that stops a foe, and a small animal's attack.
    "Waiting": ("link_all_minds", "y_mind_blank"),
    "Holding": ("dread_word", "y_mind_blank", "waking_dream"),
    # For MF7.S11: two affinities, each with an attack that leaves a mark and one that waits and uses it.
    # And two whose attacks take every foe's own attacks away for a time.
    "Whole room": ("lights_going_out", "bright_ward", "harsh_noon", "glare"),
    "Paying off": ("grave_chill", "ember_mantle", "years_at_once", "cinder_shot", "last_match"),
}
AWAKE = {  # The affinities a kit's character has, the first the strongest; else those it was made with.
    "Whole room": ("shadow", "light"),
    "Paying off": ("death", "flame"),
    "Three by turns": ("mind", "frost", "death"),
}
SKILLS["Three by turns"] = SKILLS["Wide"]
# The Wide kit tries each of its skills for the move in turn.
WIDE = {"attack": ("dread_word", "rime_dart", "grave_chill"), "guard": ("y_mind_blank", "frost_shell")}
ROWS = (
    *(Row(None, kit, "no Talent") for kit in SKILLS),
    Row("opening_spark", "Mind", "runs by itself", older=True),
    Row("stubborn_heart", "Mind", "runs by itself", older=True),
    Row("follow_through", "Mind", "runs by itself", older=True),
    Row("turned_edge", "Mind", "runs by itself", older=True),
    Row("practised_form", "Mind", "runs by itself", older=True),
    Row("hunters_read", "Mind", "runs by itself", older=True),
    Row("iron_answer", "Iron", "runs by itself", older=True),
    Row("ember_thrift", "Flame", "runs by itself"),
    Row("second_wind", "Mind", "runs by itself"),
    Row("loose_magic", "Mind", "runs by itself"),
    Row("grave_gleaner", "Death", "runs by itself"),
    Row("catching_cold", "Frost", "runs by itself"),
    Row("far_eye", "Mind", "plays as the kit does, so what it knows ahead is not counted"),
    Row("cornered_wolf", "Mind", "called on with the first attack below half HP"),
    Row("take_the_hit", "Mind", "called on when no heavy blow is shown"),
    Row("wrong_way_round", "Mind", "attacks with the guard skill when no heavy blow is shown"),
    Row("iron_thrift", "Iron", "the same, twice"),
    Row("spare_motion", "Mind", "called on with each guard until it turns a blow"),
    Row("second_thoughts", "Mind", "changes the first heavy blow shown, and attacks"),
    Row("stare_down", "Mind", "turns the first heavy blow shown into a guard, and attacks"),
    Row("spell_in_hand", "Mind", "holds the attack skill before the fight and lets it go first"),
    Row("two_rivers", "Mind", "runs by itself, with Mind and Flame awake", pair=("mind", "flame")),
    Row("two_rivers", "Mind", "runs by itself, with Mind and Frost awake", pair=("mind", "frost")),
    Row("two_rivers", "Mind", "runs by itself, with Mind and Death awake", pair=("mind", "death")),
    Row("party_tricks", "Mind", "holds the first foe that shows a heavy blow"),
)
# MP3.S13: of every kit each was tried on, the one it adds most to first, and one that shows its other side.
_OWN = (
    ("head_start", "A magnet, alone", "runs by itself"),
    ("head_start", "The hour", "runs by itself"),
    ("learn_from_misses", "Life that spills over", "runs by itself"),
    ("empty_reserves", "Verses and a held note", "runs by itself; the kit does not play around it"),
    ("empty_reserves", "Frenzy", "the same"),
    ("carry_over", "A magnet, alone", "as if a step was held at the end of every fight before"),
    ("heal_instead", "On the edge", "called on once a quarter of the HP is gone"),
    ("heal_instead", "A note you hold", "the same"),
    ("spend_early", "A moving tide", "its price: every fight starts with 1 less, and no check is counted"),
    ("free_combination", "Overgrown Beast", "runs by itself; mana does not run out in one fight"),
    ("repeat_combination", "Overgrown Beast", "called on the first time the skill is still waiting"),
    ("repeat_combination", "Blinding Gust", "the same, though the kit would do better to attack"),
)
_SHARED = ("shared_power", "A magnet, alone", "runs by itself, with Icicle for the kit's own attack")
ROWS += (
    *(Row(None, kit, "no Talent", own=True) for kit in dict.fromkeys(kit for _, kit, _ in _OWN)),
    *(Row(talent, kit, says, own=True) for talent, kit, says in _OWN),
    Row(None, _SHARED[1], "no Talent", own=True, other="rime_dart"),
    Row(*_SHARED, own=True, other="rime_dart"),
)
# The Legendary Talents: add one here, and what it does in `policy_of`. Each is played both ways.
LEGENDS = (
    Row("morning_gift", "Mind", "uses what the night lent if it is an attack or a guard"),
    Row("morning_gift", "Mind", "the same, when every night lends an attack skill", pick="attack"),
    *(
        Row(talent, kit, says)
        for talent, says in (
            ("late_wounds", "aims at a foe whose blow is still owed"),
            ("a_skill_for_a_life", "gives up its guard, then its attack, rather than go down"),
            ("all_or_nothing", "called on with every attack it can be"),
            ("no_wasted_blow", "runs by itself"),
            ("who_is_next", "runs by itself"),
            ("two_at_once", "called on with the first attack"),
            ("take_it_back", "undoes the first turn that costs a fifth of its HP, once a fight"),
            ("swear_it_off", "running away is given up; the way that never guards gives up guarding"),
        )
        for kit in ("Mind", "Death", *(["Wide"] if talent == "two_at_once" else []))
    ),
    *(
        Row("never_twice", kit, "uses what is new to the fight first, and else plays as the kit does")
        for kit in ("Mind", "Death", "Wide")
    ),
    Row("foes_become_friends", "Mind", "runs by itself, as if a foe gave in just before every fight"),
    Row("chosen_by_a_beast", "Mind", "runs by itself, with a beast that knows Quick", pick="quick"),
    Row("saved_luck", "Mind", "spends a middling good roll on the first attack below half HP", pick="20"),
)
ROWS += (
    *(Row(None, kit, "no Talent", bold=True) for kit in dict.fromkeys(r.kit for r in LEGENDS)),
    *(replace(r, bold=bold) for r in LEGENDS for bold in (False, True)),
)

# The Talents of MF7.S5 (D-216).
ADAPTED = (
    Row("battle_medic", "Mind", "heals when no foe is about to attack, or below a third of its HP"),
    Row("battle_medic", "Death", "the same"),
    Row("cutting_words", "Mind", "insults the first foe that guards, or else its target on the second turn"),
    Row("second_target", "Mind", "runs by itself"),
    Row("second_target", "Death", "runs by itself"),
    Row("push_your_luck", "Waiting", "attacks with the skill every turn until it burns out"),
    Row("push_your_luck", "Holding", "stops a foe that shows a heavy blow, every turn if need be"),
    Row("push_your_luck", "Death", "guards with the skill each time a heavy blow is shown"),
    Row(
        "know_the_outcome",
        "Mind",
        "looks on the first turn; a good roll goes on an attack, whatever is shown",
    ),
    Row("know_the_outcome", "Waiting", "the same"),
    Row("make_a_weakness", "Mind", "makes its first target weak to its attack skill, on the first turn"),
    Row("make_a_weakness", "Death", "the same"),
    Row("distrust_magic", "Mind", "runs by itself, against fire creatures", foes="flame"),
    Row("a_useful_curse", "Mind", "Loud blood: runs by itself"),
    Row("a_useful_curse", "Death", "the same"),
    Row("small_companion", "Mind", "the animal uses the attack skill on the first turn"),
    Row("small_companion", "Death", "the same"),
)
# The Talents of MF7.S11 for a mix of affinities.
MIXED = (
    Row("moving_spark", "Whole room", "called on to frighten or blind every foe again at once"),
    Row("moving_spark", "Paying off", "called on to use the attack that needs a mark again at once"),
    Row(
        "three_in_a_row", "Three by turns", "runs by itself; attacks and guards with a new affinity each turn"
    ),
)
_PLAIN = {(r.kit, r.bold, r.foes) for r in ROWS if r.talent is None and not r.own}
_NEW = (*ADAPTED, *MIXED)
ROWS += (
    *(
        Row(None, kit, "no Talent", bold=bold, foes=foes)
        for kit, foes in dict.fromkeys((r.kit, r.foes) for r in _NEW)
        for bold in (False, True)
        if (kit, bold, foes) not in _PLAIN
    ),
    *(replace(r, bold=bold) for r in _NEW for bold in (False, True)),
)


# The rarer abilities: add one here, and how it is used in `rare_moves`. Each is played both ways.
RARES = (Row("pocket_embers", "Mind", "throws one as the first move of the fight", rare=True),)
ROWS += (
    *(
        Row(None, kit, "no Talent", bold=True)
        for kit in dict.fromkeys(r.kit for r in RARES)
        if kit not in {r.kit for r in (*LEGENDS, *_NEW)}
    ),
    *(replace(r, bold=bold) for r in RARES for bold in (False, True)),
)


def rare_moves(ability: str, sim: Simulation, usual: list[Move]) -> list[Move]:
    """The kit's moves with the ability tried first. A move the engine refuses gives way to the next."""
    fight = sim.state.fight
    row = rare.row(sim.rules.data, ability)
    assert fight is not None and row is not None
    if rare.refusal(sim.state, sim.rules.data, row):
        return usual
    call = {"rare": {"skill": ability}}
    if row.takes == "move":
        return [{"move": "rare", "stat": "vigor"} | call, *usual]
    others = [m | {"target": f.id} for m in usual if "target" in m for f in fight.standing[1:]]
    return [*(m | call for m in [*usual, *others]), *usual]


def _with_rare(ability: str, policy: Policy) -> Policy:
    return lambda sim, stat, mode: rare_moves(ability, sim, policy(sim, stat, mode))


def _held(sim: Simulation) -> talents_held.Held | None:
    """The Talent on test: a kit holds one at most."""
    return talents_held.one(sim.state, sim.rules.data)


def _kind(sim: Simulation) -> str | None:
    held = _held(sim)
    return held.kind if held is not None else None


def _act(sim: Simulation) -> str | None:
    held = _held(sim)
    return talents.act_of(held) if held is not None else None


def _uses_left(sim: Simulation) -> int:
    held = _held(sim)
    return talents.uses_left(sim.state, sim.rules.data, held) if held is not None else 0


def _with_lent(sim: Simulation, stat: str, usual: list[Move]) -> list[Move]:
    """The kit's moves with the lent skill tried first, where its form makes the same move."""
    if answer := answer_asked(sim, stat):
        return answer
    lent = [s for s in sim.rules.data.skills_on(affinity.on(sim.state)) if s.id in sim.state.lent_skills]
    found = []
    for move in usual:
        for skill in lent:
            if move["move"] == (
                "attack" if skill.form in ATTACKS else "guard" if skill.form in GUARDS else ""
            ):
                found.append(move | {"skill": skill.id})
        found.append(move)
    return found


def policy_of(row: Row) -> Policy:
    if row.bold:
        return _never_guarding(policy_of(replace(row, bold=False)))
    if row.kit == "Three by turns":
        return _by_turns()
    if row.kit == "Paying off":
        return _paying_off
    if row.kit == "Whole room":
        return _whole_room
    skills = SKILLS[row.kit]

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        assert sim.state.fight is not None
        standing = sim.state.fight.standing
        target = standing[0].id
        if _kind(sim) == "late_wounds":
            target = min(standing, key=lambda f: (not legend_fights.owes(sim.state, f), f.hits_left)).id
        heavy = next((f.id for f in standing if f.intent == "heavy"), None)
        attack: Move = {"move": "attack", "stat": stat, "target": target, "skill": skills[0]}
        guard: Move = {"move": "guard", "stat": stat, "skill": skills[1]}
        plain: Move = {"move": "attack", "stat": stat, "target": target}
        usual = [guard, attack, plain] if heavy else [attack, plain]
        if sim.state.fight.free_move:  # Second Wind's move comes before any blow: never spend it guarding.
            usual = [attack, plain]
        if _kind(sim) == "morning_gift":
            return _with_lent(sim, stat, usual)
        if row.kit == "Wide":
            usual = [
                *(m | {"skill": s} for m in usual for s in WIDE[str(m["move"])] if "skill" in m),
                *(m for m in usual if "skill" not in m),
            ]
        if _kind(sim) == "never_twice":
            new = [m for m in usual if not legend_fights.is_used(sim.state, str(m["move"]), m.get("skill"))]
            usual = [
                m for kind in ("guard", "attack") for part in (new, usual) for m in part if m["move"] == kind
            ]
        if sim.state.kept_roll and not sim.state.kept_called:
            if usual[0]["move"] == "attack" and sim.state.hp * 2 < sim.state.max_hp:
                legend_rolls.call_luck(sim)
            return usual
        if row.kit == "Holding" and heavy:
            usual = [{"move": "cast", "stat": stat, "target": heavy, "skill": skills[2]}, *usual]
        if row.talent == "know_the_outcome":
            return _knowing(sim, usual)
        act = _act(sim)
        if act is None or not _uses_left(sim):
            return usual
        called: Move = {"talent": True}
        if act in (legend_fights.ALL, legend_fights.TWO):
            return [n for m in usual for n in ([m | called, m] if m["move"] == "attack" else [m])]
        if act == "push":
            waits = sim.state.cooldowns
            return [m | (called if waits.get(str(m.get("skill"))) else {}) for m in usual] + usual
        if act == "pet" and not sim.state.fight.extra_move:
            return [attack | called, *usual]
        if act == "weaken":
            weak = {"talent_target": target, "talent_affinity": next(iter(sim.state.affinities))}
            return [m | called | weak for m in usual] + usual
        if act == "insult":
            calm = next((f.id for f in standing if f.intent == "guard"), None)
            if whom := calm or (target if sim.state.fight.exchange > 1 else None):
                return [m | called | {"talent_target": whom} for m in usual] + usual
        if act == "medic":
            quiet = all(f.intent == "guard" for f in standing) and sim.state.wounds * 10 >= sim.state.max_hp
            if quiet or sim.state.hp * 3 < sim.state.max_hp:
                return [called | {"move": "talent", "stat": stat}, *usual]
        if act == "release":
            return [attack | called, *usual]
        if act == "clean" or (act == "open" and heavy is None):
            return [attack | called, plain | called, *usual]
        if act == "turn":
            return [guard | called, *usual] if heavy else usual
        if act == "swap" and heavy is None:
            return [attack | {"skill": skills[1]} | called, *usual]
        if act in ("change", "cow") and heavy:
            return [attack | called | {"talent_target": heavy}, *usual]
        if act == "trick" and heavy:
            return [{"move": "cast", "stat": stat, "target": heavy, "skill": skills[2]} | called, *usual]
        return usual

    return moves


def _by_turns() -> Policy:
    """Three attacks and two guards of three affinities, one that the last two turns had not each turn. The
    kit's skills need no wait and cost little, so the first choice is what it does."""
    did: dict[int, str] = {}  # By turn of this fight; the first turn begins it again.

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        now, of = fight.exchange, {s.id: str(s.affinity) for s in sim.rules.data.skills}
        if now <= 1:
            did.clear()
        had = {did.get(now - n) for n in (1, 2)}
        heavy = any(f.intent == "heavy" for f in fight.standing)
        found: list[Move] = [
            {"move": kind, "stat": stat, "skill": s, "target": fight.standing[0].id}
            for kind in (("guard", "attack") if heavy else ("attack",))
            for s in sorted(WIDE[kind], key=lambda s: of[s] in had)
        ]
        did[now] = of[str(found[0]["skill"])]
        return [*found, {"move": "attack", "stat": stat, "target": fight.standing[0].id}]  # Out of mana.

    return moves


def _whole_room(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """Fear, which stops every foe's attack, while no foe is afraid; then blindness, which halves them; then
    a plain attack skill. With Moving Spark, one that waits is used again if the spark is in it."""
    fight = sim.state.fight
    assert fight is not None
    waits, at = sim.state.cooldowns, mix_talents.sits(sim.state, sim.rules.data)
    spark = at is not None and _uses_left(sim) > 0
    blow: Move = {"move": "attack", "stat": stat, "target": fight.standing[0].id}
    found: list[Move] = []
    of = {"shadow": ("lights_going_out", "frightened"), "light": ("harsh_noon", "blinded")}
    for name, (skill, mark) in of.items():
        if any(f.conditions.get("frightened", 0) or f.conditions.get(mark, 0) for f in fight.standing):
            continue
        if not waits.get(skill):
            found.append(blow | {"skill": skill})
        elif spark and at == name:
            found.append(blow | {"skill": skill, "talent": True})
    heavy = any(f.intent == "heavy" and not f.conditions.get("frightened", 0) for f in fight.standing)
    guards: list[Move] = [{"move": "guard", "stat": stat, "skill": "bright_ward"}] if heavy else []
    return [*found, *guards, blow | {"skill": "glare"}, blow]


def _paying_off(sim: Simulation, stat: str, mode: str) -> list[Move]:
    """An attack that leaves a mark, then the one that does 2 more hits to a foe that has it. With Moving
    Spark, that one again at once, for whichever affinity the spark is in."""
    fight = sim.state.fight
    assert fight is not None
    target, waits = fight.standing[0], sim.state.cooldowns
    at = mix_talents.sits(sim.state, sim.rules.data)
    spark = at is not None and _uses_left(sim) > 0
    guards = any(f.intent == "heavy" for f in fight.standing)
    found: list[Move] = [{"move": "guard", "stat": stat, "skill": "ember_mantle"}] if guards else []
    blow: Move = {"move": "attack", "stat": stat, "target": target.id}
    of = {
        "death": ("grave_chill", "years_at_once", "withered"),
        "flame": ("cinder_shot", "last_match", "burning"),
    }
    for name, (_, big, mark) in of.items():
        if target.conditions.get(mark, 0):
            if not waits.get(big):
                found.append(blow | {"skill": big})
            elif spark and at == name and target.hits_left > 1:
                found.append(blow | {"skill": big, "talent": True})
    usable = [n for n in of if not waits.get(of[n][1]) or (spark and at == n)]
    order = dict.fromkeys((*usable, *of))
    return [*found, *(blow | {"skill": of[n][0]} for n in order), blow]  # A plain one when no mana is left.


def _knowing(sim: Simulation, usual: list[Move]) -> list[Move]:
    """Know the Outcome: a good roll goes on an attack, even when a heavy blow is shown."""
    fight = sim.state.fight
    assert fight is not None
    if not fight.of_talent("know_the_outcome").uses:
        adapted_talents.command(sim, "look")
    roll = adapted_talents.next_roll(sim.state)
    if roll is None or roll > GOOD:
        return usual
    return sorted(usual, key=lambda m: m["move"] != "attack")


def _never_guarding(policy: Policy) -> Policy:
    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        return [m for m in policy(sim, stat, mode) if m["move"] != "guard"]

    return moves


def own_policy(kit: kits.Kit, other: str) -> Policy:
    """The kit's own moves, with `other` for its plain attack skill if there is one. The Talent is called on
    with the first of them it can ride: Heal Instead once wounded, Repeat Combination for a joined skill."""
    usual = kit.skills[0]

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        last = {"move": "attack", "stat": stat, "target": first(sim).id}
        found: list[Move] = [*kit.policy(sim, stat, mode), last, {"move": "guard", "stat": stat}]
        if other:
            found = [m | {"skill": other} if m.get("skill") == usual else m for m in found]
        state, data = sim.state, sim.rules.data
        act, joined = _act(sim), {s.id for s in own_paths.joined_skills(data)}

        def rides(m: Move) -> bool:
            if act == "heal":
                return m["move"] == "attack" and state.wounds * 4 >= state.max_hp
            return act == "again" and m.get("skill") in joined and _uses_left(sim) > 0

        return [n for m in found for n in ([m | {"talent": True}, m] if rides(m) else [m])]

    return moves


def _taking_back(policy: Policy) -> Policy:
    """Take It Back: before the next move, undo the turn just taken if it cost a fifth of the HP. In play the
    save does this; here the turn is wound back and the dice go on. Once only, since a fight fits in a day."""
    mark: dict[str, Any] | None = None
    spent = False

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        nonlocal mark, spent
        if spent or (sim.state.fight is not None and sim.state.fight.extra_move):
            return policy(sim, stat, mode)
        if mark is not None and (sim.state.wounds - mark["state"].wounds) * 5 >= sim.state.max_hp:
            dice = sim.rng.state()
            sim.rewind(mark)
            sim.rng.restore(dice)
            legend_back.take_back(sim, sim.turn, 0, sim.state.day)
            spent = True
        mark = sim.mark()
        return policy(sim, stat, mode)

    return moves


def _own_kit(row: Row) -> kits.Kit:
    kit = next(k for k in OWN_KITS if k.name == row.kit)
    more = (row.other,) if row.other else ()
    return replace(kit, skills=(*kit.skills, *more), policy=own_policy(kit, row.other))


def _answering(policy: Policy) -> Policy:
    """A lent skill may ask something once its roll is in, or leave no foe to hit for a turn (Pull Them
    Under); the kit's own moves do neither, so this answers the one and guards in the other."""
    guard = lambda stat: {"move": "guard", "stat": stat}  # noqa: E731
    return lambda sim, stat, mode: answer_asked(sim, stat) or [*policy(sim, stat, mode), guard(stat)]


def _a_night(sim: Simulation, pick: str) -> None:
    """What a full rest lends; with `attack`, night after night until it is an attack skill."""
    forms = {s.id: s.form for s in sim.rules.data.skills_on(affinity.on(sim.state))}
    talent_days.after_rest(sim)
    while pick == "attack" and forms[sim.state.lent_skills[0]] not in ATTACKS:
        talent_days.after_rest(sim)


def _awake(sim: Simulation, skill: str) -> None:
    """The kits' characters have an affinity of their own; this one has the skill's alone."""
    mine = next(s.affinity for s in sim.rules.data.skills if s.id == skill)
    assert mine is not None
    sim.state.affinities, sim.state.affinity_values = {mine: 1}, {mine: 25}


def wake(sim: Simulation, kit: str) -> None:
    """The affinities a kit of several needs, and no others."""
    if names := AWAKE.get(kit):
        sim.state.affinities = dict.fromkeys(names, 1)
        sim.state.affinity_values = {a: 30 - n for n, a in enumerate(names)}


def _gives_up(skills: tuple[str, ...]) -> Callable[[list[str]], str | None]:
    """The guard first, then the attack, and only then anything else."""
    return lambda held: next((s for s in (skills[1], skills[0], *held) if s in held), None)


def _a_beast(sim: Simulation, trick: str) -> None:
    """The beast the Talent brings, bonded and taught its one trick."""
    beasts.offer(sim, "marsh wolf", "hide")
    beasts.answer(sim, yes=True)
    if beasts.picks_left(sim.state, sim.rules.data):  # Its first comes at Level 3.
        beasts.teach(sim, trick)


def verdict(added: float, best: float) -> str:
    return "wins too much" if added > best + MARGIN else "ok"


def measure(rules: Rules, row: Row, runs: int) -> dict[str, float]:
    if row.own:
        kit = _own_kit(row)
    else:
        kit = kits.Kit(row.kit, row.kit.lower(), SKILLS[row.kit], policy_of(row), row.says)
    found: dict[str, float] = {}
    left: list[float] = []
    for each in FIGHTS:
        scenario = replace(each, affinity=row.foes or None)
        wins = 0
        for seed in range(1, runs + 1):
            sim = kits.build(rules, kit, seed)
            if row.rare and row.talent is not None:
                rare.learn(sim, row.talent)
            elif row.talent is not None:
                sim.emit("talent_offered", {"options": [row.talent]})
                talents.choose_talent(sim, row.talent)
            if row.pair is not None:
                sim.state.affinities = dict.fromkeys(row.pair, 1)
                sim.state.affinity_values = dict.fromkeys(row.pair, 25)
            wake(sim, row.kit)
            if row.talent == "carry_over":  # As if a step was held when the last fight ended.
                path = own_paths.stepped(sim.state, rules.data, start=True)
                sim.emit("own_kept", {"path": path.id if path is not None else None})
            if row.talent == "spend_early":  # As if it was spent on a check since the last fight.
                sim.emit("own_early", {"to": own_talents.SPENT})
            if row.talent == "make_a_weakness":  # Its attack skill's own, as the player would name.
                _awake(sim, SKILLS[row.kit][0])
            if row.talent == "a_useful_curse":
                adapted_talents.command(sim, "loud")
            if row.talent == "small_companion":
                adapted_talents.command(sim, SKILLS[row.kit][0])
            if row.talent == "morning_gift":
                _a_night(sim, row.pick)
            if row.talent == "a_skill_for_a_life":
                sim.forget = _gives_up(SKILLS[row.kit])
            if row.talent == "swear_it_off":
                legend_fights.swear_off(sim, "guard" if row.bold else "flee")
            if row.talent == "foes_become_friends":
                legend_people.talked_round(sim, "the foe that gave in")
            if row.talent == "chosen_by_a_beast":
                _a_beast(sim, row.pick)
            if row.talent == "saved_luck":  # Put away before the fight; that failed check is its price.
                sim.state.kept_roll = int(row.pick)
            if row.talent == "spell_in_hand":
                talent_days.hold(sim, SKILLS[row.kit][0])
            policy = _taking_back(kit.policy) if row.talent == "take_it_back" else kit.policy
            if row.talent == "morning_gift":
                policy = _answering(policy)
            if row.rare and row.talent is not None:
                policy = _with_rare(row.talent, kit.policy)
            got = bench.fight_once(sim, scenario, kit.stat, policy)
            wins += got["win"] and not sim.state.downed  # Take the Hit can win and go down in one blow.
            left.append(got["hp"] / sim.state.max_hp)
        found[scenario.id] = wins / runs
    return {**found, "all": statistics.fmean(found.values()), "hp": statistics.fmean(left)}


def _measure(args: tuple[Rules, Row, int]) -> dict[str, float]:
    return measure(*args)


def _name(names: dict[str, str], row: Row) -> str:
    if row.talent is None:
        return "None"
    note = " and ".join(a.capitalize() for a in row.pair) if row.pair else row.pick
    return names[row.talent] + (f" ({note})" if note else "")


def _played(skills: dict[str, str], row: Row) -> str:
    more = (f", {skills[row.other]}" if row.other else "") + (", fire foes" if row.foes else "")
    return row.kit + more + (", never guards" if row.bold else "")


def chosen(only: str) -> tuple[Row, ...]:
    """The rows to play: all, or with `s5` those of `ADAPTED`, `s11` those of `MIXED` and with
    `legendary` those of `LEGENDS`, with their kits alone and the older ones."""
    if only == "rare":
        used = {r.kit for r in ROWS if r.rare or r.older}
        return tuple(
            r for r in ROWS if r.rare or r.older or (r.talent is None and not r.own and r.kit in used)
        )
    if only in ("s5", "s11"):
        mine_ = {(r.kit, r.talent) for r in (ADAPTED if only == "s5" else MIXED)}
        used = {(r.kit, r.foes) for r in ROWS if (r.kit, r.talent) in mine_ or r.older}
        return tuple(
            r
            for r in ROWS
            if not (r.own or r.rare)
            and (r.older or (r.kit, r.talent) in mine_ or (r.talent is None and (r.kit, r.foes) in used))
        )
    if only != "legendary":
        return ROWS
    mine = {(r.kit, r.pick, r.talent) for r in LEGENDS}
    kits_ = {r.kit for r in LEGENDS} | {r.kit for r in ROWS if r.older}
    return tuple(
        r
        for r in ROWS
        if not (r.own or r.rare)
        and (r.older or (r.kit, r.pick, r.talent) in mine or (r.talent is None and r.kit in kits_))
    )


def _alone(row: Row) -> tuple[str, str, bool, str]:
    """What a row shares with the one that has no Talent."""
    return (row.kit, row.other, row.bold, row.foes)


def report(rules: Rules, runs: int, date: str, jobs: int = 1, only: str = "") -> str:
    rows = chosen(only)
    work = [(rules, row, runs) for row in rows]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            got = list(pool.map(_measure, work))
    else:
        got = [_measure(w) for w in work]
    base = {_alone(row): g for row, g in zip(rows, got, strict=True) if row.talent is None}
    gain = [g["all"] - base[_alone(row)]["all"] for row, g in zip(rows, got, strict=True)]
    best = max(n for row, n in zip(rows, gain, strict=True) if row.older)
    assert rules.data.talents is not None
    names = {t.id: t.name for t in rules.data.talents.talents}
    if rules.data.rare_skills is not None:
        names |= {s.id: s.name for s in rules.data.rare_skills.skills}
    skills = {s.id: s.name for s in rules.data.skills}
    lines = [
        f"# {'Rarer abilities' if only == 'rare' else 'Fight Talents'}, {date}",
        "",
        f"Written by `scripts/balance_talents.py` (MT.S2, D-197), rules {bench._version()}: {runs} seeds a "
        f"fight, a level-{kits.LEVEL} character on the affinity ruleset, no armour, rank 1 "
        "skills. The best older Talent "
        f"adds {best:+.1%} wins; a new one wins too much past {best + MARGIN:+.1%}. A win that leaves the "
        "character Downed is not counted. A kit that wins nearly every fight cannot show "
        "a gain, so most rows use the weakest kit.",
        "",
        "| Talent | Kit | "
        + " | ".join(s.label for s in FIGHTS)
        + " | All | Wins added | HP left | Verdict |",
        "|---|---|" + "---|" * (len(FIGHTS) + 4),
    ]
    for row, g, n in zip(rows, got, gain, strict=True):
        says = verdict(n, best) if row.talent and not row.older else ""
        lines.append(
            f"| {_name(names, row)}{' (older)' if row.older else ''} | {_played(skills, row)} | "
            + " | ".join(f"{g[s.id]:.0%}" for s in FIGHTS)
            + f" | {g['all']:.1%} | {n:+.1%} | {g['hp']:.0%} | {says} |"
        )
    lines += [
        "",
        "Open Hand and Quiet Exit are not here: one settles a foe instead of beating it, the other leaves. "
        "Nor are Paid in Silver and Red Ink: mana does not run out in one fight, so they change nothing. "
        "Equal Strength changes what may be learned, not a fight; "
        "Always Another Way, Master for a Day and Learn What Hurts You act outside one.",
        "",
        "**Policies.** The kit's attack, and its guard for a heavy blow; then:",
        "",
        *dict.fromkeys(
            f"- {_name(names, row)}{f' ({row.kit})' if row.own else ''}: {row.says}."
            for row in rows
            if row.talent and not row.older and not row.bold
        ),
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--date", required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--only", choices=["legendary", "rare", "s5", "s11"], default="")
    args = parser.parse_args(argv)
    print(report(bench.load_rules(), args.runs, args.date, args.jobs, args.only), end="")


if __name__ == "__main__":
    main()
