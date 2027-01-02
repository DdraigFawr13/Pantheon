"""The card under each fight choice: only what the move does now (D-211 S2, docs/specs/ability-text.md).

An attack's results come from the commit's own code, run on a copy of the fight for each of the four results
(`combat.foretell`, GAME-02), so they name these foes and count everything that applies. The other moves use
the lines of the skill's own card (`skill_cards.py`). A move it can't word yet gives None, and the choice
keeps its old line (`words.move_rule`) until S3.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import (
    ally_parts,
    answers,
    casting,
    effects,
    fight_tricks,
    foe_hp,
    grudges,
    in_hand,
    own,
    rare,
    rare_field,
    rare_foes,
    settle,
    skill_growth,
    talent_moves,
    talent_ways,
    talents,
    way_out,
    weapon_magic,
)
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent, foretell, foretell_long, hear_orders, would_answer
from pantheon.engine.companion import full_hits
from pantheon.engine.magic import CLEAN as CLEAN_ROLLS
from pantheon.engine.magic import guarding, size_of
from pantheon.engine.preview import chance
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Action, Foe, GameState
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import FightMove, check_terms, own_stat
from pantheon.engine.traits import known_skills, skill_data
from pantheon.ui.cli import (
    growth_cards,
    new_cards,
    own_lines,
    varied_cards_s8,
    varied_cards_s12,
    varied_cards_s13,
    varied_cards_s14,
)
from pantheon.ui.cli.adapted_cards_s8 import after_choice, snowed
from pantheon.ui.cli.adapted_cards_s9 import ancestor_words, answer_words
from pantheon.ui.cli.cards import OUTCOME_NAMES, Card, adds, card, count, listed, once, plain
from pantheon.ui.cli.promise_cards import LEAVES
from pantheon.ui.cli.rare_cards import rare_card
from pantheon.ui.cli.skill_cards import (
    BLOCKS,
    LINES,
    RUSH,
    Use,
    block_results,
    by_hand,
    companion_hits,
    condition_word,
    in_own_hp,
    in_use,
    lines,
    rule_card,
    span,
    written,
)
from pantheon.ui.cli.trick_cards import is_trick, trick_card
from pantheon.ui.cli.words import weakness
from pantheon.world.schemas import GameData, Skill

CLEAN = "On a Triumph or a Success, "
SAY = "Your [[roll|roll]] decides what happens:"
# What else a move may call on: such a move does more than its skill, so its old line stays.
CALLS = ("weave", "talent", "trait", "pay_with_hp", "pay_with_stamina", "pay_with_coin")
# An attack's effects that outlast it: its results, worked out for this turn, don't show them.
LASTING = ("bonus", "tether", "tie")
# What a path leaves on a foe (`own.foe_marks`), in the words of its card: when there is more of it, and when
# it is gone. `{n}` is how much there is after the move.
MARKS = {
    "cold": ("has {n} [[path_cold|cold]]", "has no cold any more"),
    "frozen, extra hits": ("is [[path_cold|frozen]]", "is no longer frozen"),
    "your vine": ("has your [[path_vine|vine]] on it, of strength {n}", "has no vine on it any more"),
    "embers": ("has {n} [[path_embers|embers]]", "has no embers any more"),
    "magnetised": ("is [[path_magnet|magnetised]]", "is no longer magnetised"),
    "weak spot": ("shows its [[path_weak_spot|weak spot]]", "no longer shows its weak spot"),
    "thought, turns left": ("has your [[path_thought|thought]] in it", "has no thought in it any more"),
    "glowing": ("glows", "no longer glows"),
    "boiling": ("now loses HP when it attacks", "no longer loses HP when it attacks"),
    "can't see you": ("can't see you", "can see you again"),
    "under water, out of reach": ("is pulled under water", "comes up out of the water"),
    "can't breathe": ("can't breathe", "can breathe again"),
    "turning to stone, can't run": ("starts to turn to stone", "is no longer turning to stone"),
    "in a cage of thorns": ("is in a cage of thorns", "is out of the cage"),
    "fights its worst fear, not you": ("fights its worst fear", "no longer fights its worst fear"),
    "on your side": ("is on your side", "is no longer on your side"),
    "branded": ("has your brand on it", "has no brand any more"),
    "red-hot weapon": ("holds a red-hot weapon", "no longer holds a red-hot weapon"),
    "frostbite, extra hits": ("has frostbite", "has no frostbite any more"),
    "in front of you": ("is in front of you, where another foe's attack hits it", ""),
    "heavy attack next turn": ("makes its heavy attack next turn instead", ""),
    "touched by your hand": ("is readier to give in", ""),
    "grave cold, % less damage": ("does {n} % less damage with its attacks", ""),
    "withered for good": ("will not stop being withered in this fight", ""),
    "grave dust": ("has grave dust on it", "has no grave dust on it any more"),
    "holds your borrowed breath": ("must be out of the fight within {n} turns, or you lose the HP again", ""),
    "bond, % healed when it falls": ("is tied to you", "is no longer tied to you"),
    "fair duel, no blocks": ("is in a fair duel with you: neither of you can block", "is out of the duel"),
    "shaken spirit, readier to give in": ("is readier to give in", ""),
    "you know its plain attack": ("has no secrets in its plain attack any more", ""),
    "you know its heavy attack": ("has no secrets in its heavy attack any more", ""),
    "takes another for you": ("takes another foe for you", "no longer takes another foe for you"),
    "rings": ("rings", "no longer rings"),
    "dark in its eyes": ("has dark in its eyes", "has no dark in its eyes any more"),
    "has lost sight of you": ("has lost sight of you", "can see you again"),
    "hexed if it attacks": ("pays for attacking", "no longer pays for attacking"),
    "hexed if it blocks": ("pays for blocking", "no longer pays for blocking"),
    "chained": ("is chained to you", "is no longer chained to you"),
    "on your seal": ("is on your seal", "is no longer on your seal"),
    "you are behind it": ("has you behind it", "no longer has you behind it"),
    "chases you": ("runs after you", ""),
    "robbed": ("has nothing left to take", ""),
    "pressure point": ("has a pressure point you can use later", "has no pressure point any more"),
    "its hour": ("has {n} turns until its [[path_hour|hour]]", "has no hour any more"),
    "stone feet": ("can attack only every second turn", "can attack every turn again"),
    "rusting": ("starts to rust", ""),
    "rusted through": ("is rusted through: its attacks do less damage and it can't block", ""),
    "you hold its weapon": ("has lost its weapon to you", "has its weapon back"),
    "thorns in it": ("has your thorns in it", "has no thorns in it any more"),
    "thrown far back": ("is thrown far back, and can't attack next turn", "is back in reach"),
    "fears a turn, turns to its end": ("fears the turn you name", "no longer fears a turn"),
    "stilled by your song": ("stands still while you sing", "is no longer stilled"),
    "in another foe's way": ("is in another foe's way", "is no longer in another foe's way"),
    "held by its own shadow": ("can't move while you hold its shadow", "is free of its shadow"),
    "your cut, not open yet": ("has a cut that you can open later", "has no cut any more"),
    "your knot, % less damage": ("does {n} % less damage with its next attack", "is free of your knot"),
    "tied up by your knot": ("is tied up by your knot", "is free of your knot"),
    "a foe will fall on it": ("will have the other foe fall on it", ""),
    "has its back to you": ("has its back to you", "no longer has its back to you"),
    "you stay behind it": ("does less damage while you stay behind it", "turns round to face you"),
    "you know its plan": ("has no secrets from you any more", ""),
    "on the left side of the bank": ("is on the left side of the bank", ""),
    "on the right side of the bank": ("is on the right side of the bank", ""),
    "squeezed in a row, times": ("loses more if you squeeze it again next turn", ""),
    "in the jaws of a wolf": ("has a wolf's teeth in it", "is out of the wolf's jaws"),
    "your teeth are in it": ("can't block next turn, and is torn at the end of it", "is torn loose"),
    "deeds to judge": ("has {n} deeds to judge", ""),
    "accused, easier to talk down": ("is readier to give in", ""),
    "censured, times": ("has been told {n} times", ""),
    "can't attack": ("can't attack", "can attack again"),
    "fallen, can't attack or block": ("falls, and can't attack or block next turn", "is up again"),
    "lame": ("is lame, and falls after its heavy attacks", ""),
    "cut by your Hew": ("has a deep cut from your Hew", ""),
    "warned": ("loses HP the next time it attacks you", "is no longer warned"),
    "pinned under you": ("stays down for as long as you attack it", "gets up"),
    "dented, skills it still helps": ("has a dent in it", "has no use of its dent left for you"),
    "your hook in it": ("has your hook in it", "has no hook in it any more"),
    "arrow in the leg": ("has an arrow in the leg", "has no arrow in the leg any more"),
    "attacked your line": ("pays for its attack when you stop holding the line", ""),
    "molten metal on it": ("has molten metal on it", "has no molten metal on it any more"),
    "kept off by your fire": ("doesn't dare to cross your fire", "dares to come through again"),
    "covered in oil": ("is covered in oil", "has no oil on it any more"),
    "soft metal": ("has soft metal for armour", "has hard metal for armour again"),
    "stuck in its set armour": ("is stuck in its set armour", "can move in its armour again"),
    "on your live wire": ("is on your live wire", "is off your live wire"),
    "carries your current": ("carries your current", "carries no current any more"),
    "wound in your cord": ("can't attack in your cord", "is free of your cord"),
    "caught by a weight": ("does less damage with a weight on it", "is free of the weight"),
    "chained to the spot": ("is chained to the spot", "is free of its chain"),
    "forbidden to attack": ("can't attack under your rune", "can attack again"),
    "forbidden heavy attacks": ("can't make heavy attacks any more", "can make heavy attacks again"),
    "weapon locked with yours": ("has its weapon locked with yours", "has its weapon free again"),
    "notch in its weapon": ("has a notch in its weapon", "has no notch in its weapon any more"),
    "doses it believes in": (
        "believes that it has {n} more [[path_dose|doses]] in it",
        "no longer believes in them",
    ),
    **{mark: said for words in new_cards.ALL for mark, said in words.marks.items()},
}
# For a card written whole, whose damage the results count already.
ALL_OF_IT = "everything below here happens. The results already count this HP."
COUNTED = "The results already count this HP:"  # One whose results differ only in HP.
THE_REST = "everything below here happens too."
NONE_ATTACKS = "No foe attacks you this turn."
# While every foe does what the character does (`rare_foes.in_step`).
IN_STEP = "Every foe does what you do, so none of them attacks you this turn."
ALL_ATTACK = "Every foe does what you do, so all of them attack and none of them blocks."
FIRST_IT = "It always works. You don't [[roll|roll]] for it, and it costs nothing now."
FINDS_NOBODY = "That puts the foe you chose out of the fight, so your own move finds nobody."
NO_MARKS = "Nothing else happens: an attack used this way loses the skill's other effects."
AS_WELL = "You make your own move this turn as well, before any foe attacks."
ON_TOP = "You make your own move this turn as well. The number is for that move."


def option_card(state: GameState, rules: Rules, action: Action) -> Card | None:
    """The card under a fight choice: a rarer ability's own when that is the whole move, else the move's."""
    state = foe_hp.current(state, rules.data)  # As the next turn begins with it.
    if action.rare is not None:
        return _rarer(state, rules.data, action.rare)
    return fight_card(state, rules, action.check)


def _on_top(state: GameState, data: GameData, check: dict[str, Any]) -> bool:
    """Whether the Talent this move calls on lets a skill go on top of it."""
    named, able = check.get("which_talent"), talents.callable_now(state, data)
    if named is None and len(able) > 1:
        able = [t for t in able if check["move"] in talent_moves.RIDES[str(talents.act_of(t))]]
    return any(talents.act_of(t) in talent_moves.ON_TOP for t in able if named in (None, t.id))


def fight_card(state: GameState, rules: Rules, check: dict[str, Any] | None) -> Card | None:
    """What a suggested fight move does now, or None when its old line must stand."""
    if state.fight is None or not check or "move" not in check:
        return None
    check = own_stat(state, rules.data, check)
    if check.get("talent") and _on_top(state, rules.data, check):
        return _let_go(state, rules, check)
    if any(check.get(c) for c in CALLS):
        return None
    state = foe_hp.current(state, rules.data)
    assert state.fight is not None
    if check.get("grown"):  # As the player says it is used: every line below reads it so (D-258).
        try:
            state = talent_ways.using(state, rules.data, FightMove.model_validate(check))
        except (Rejected, ValueError):
            return None  # It has not grown that way, or the second foe is gone.
        assert state.fight is not None
    data, move = rules.data, str(check["move"])
    if is_trick(check):
        return _trick(state, rules, check)
    if check.get("rare"):
        return _rarer(state, data, str(check["rare"]["skill"]))
    skill = skill_data(state, data, check.get("skill"))
    if skill is None and check.get("skill"):
        return None
    assert state.fight is not None
    if own.another(state, data, move, skill, check.get("target"), check.get("choice")) is not None:
        fight = state.fight.model_copy(update={"free_move": True})  # A card reads it as Second Wind's (MF16).
        state = state.model_copy(update={"fight": fight})
    if skill is not None and check.get("long"):
        long = _long(state, rules, skill, check)
        weak = weakness(state, data, check, skill)
        return long and _with(long, [*_heeds(state, data, check, skill), *([weak] if weak else [])])
    if skill is not None and by_hand(state, data, skill):
        return None
    if answers.asked(state) is not None:
        return _answer(state, rules, skill, check)
    chosen: list[str] = []
    if check.get("choice"):
        sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
        choice = str(check["choice"])
        said = own.choice_words(state, data, skill, choice) or None  # A rule's own come first.
        if said is not None:  # An order is carried out before the move, so the rest of the card knows of it.
            said = [*said, *_carried_out(sim, state, skill, choice)]
            up = sim.state.fight.standing if sim.state.fight is not None else []
            if check.get("target") and not any(f.id == check["target"] for f in up):
                return card("", [*said, FINDS_NOBODY])
        said = (
            said or ancestor_words(sim, skill, choice) or _ordered(sim, choice) or after_choice(sim, choice)
        )
        if said is None:
            return None
        if (due := own.choice_price(state, data, skill, choice)) is not None:
            said = [*said, f"This choice costs you {due.amount} {due.pool}."]
        idle = own.idles(state, data, choice)
        chosen, state = said, sim.state
        if idle:
            heeds = _heeds(state, data, check, skill)
            return card("", [*heeds, *chosen, _still(_attackers(state, data), state)])
    assert state.fight is not None
    use, heeds = state.fight.way_use, _heeds(state, data, check, skill)
    if use is not None and use.says and not check.get("choice"):  # What a word on a grown skill does first.
        sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
        chosen = _carried_out(sim, state, skill, None)
        state, up = sim.state, sim.state.fight.standing if sim.state.fight is not None else []
        if check.get("target") and not any(f.id == check["target"] for f in up):
            return card("", [*chosen, FINDS_NOBODY])
    assert state.fight is not None
    foe = next((f for f in state.fight.standing if f.id == check.get("target")), None)
    made: Card | None = None
    stat = check.get("stat")
    if move == "attack" and foe is not None:
        made = _attack(state, rules, foe, skill, stat, check.get("also") or (), check.get("choice"))
    elif move == "guard":
        made = _block(state, data, skill, stat, foe)
        if take := check.get("take_up"):
            chosen = [*chosen, in_hand.take_words(state, data, str(take))]
    elif move == "flee":
        made = _run(state, data, skill, stat, check.get("choice"))
    elif move == "cast" and skill is not None:
        made = _cast(state, data, skill, foe, stat, check.get("choice"))
    elif move in ("study", "settle") and foe is not None:
        made = (
            _study(state, data, foe)
            if move == "study"
            else _settle(state, data, foe, stat, check.get("offer"))
        )
    if made is None:
        return None
    first = [
        *heeds,
        *snowed(state),
        *_while_casting(state, move, skill),
        *growth_cards.use_lines(state, data, skill, foe, stat),
    ]
    if move == "attack" and not snowed(state) and (weak := weakness(state, data, check, skill)):
        first.append(weak)
    return _with(made, first, chosen)


def _carried_out(sim: Simulation, state: GameState, skill: Skill | None, choice: str | None) -> list[str]:
    """What an order does to the foes, with `sim` (a copy) changed by it."""
    before = {f.id: f for f in state.fight.standing} if state.fight is not None else {}
    hear_orders(sim, choice, skill)
    now = {f.id: f for f in sim.state.fight.foes} if sim.state.fight is not None else {}
    does = [(f.name, _befalls(sim.rules.data, f, now[i])) for i, f in before.items()]
    return [f"{name} {listed(what)}." for name, what in does if what]


def _ordered(sim: Simulation, choice: str) -> list[str] | None:
    """What an order of one of MF15's affinities does, in the words of its own file."""
    orders = (w.chosen(sim, choice) for w in new_cards.ALL if w.chosen is not None)
    return next((list(said) for said in orders if said is not None), None)


def _answered(state: GameState, foe: Foe, choice: str) -> str:
    """What is chosen after a roll, in words."""
    said = (w.asked(state, foe, choice) for w in new_cards.ALL if w.asked is not None)
    found = next((s for s in said if s is not None), None)
    for rows in (varied_cards_s8, varied_cards_s12, varied_cards_s13):
        found = found or rows.answered(state, choice)
    found = found or varied_cards_s14.answered(choice)
    return found or answer_words(state, foe, choice)


def _trick(state: GameState, rules: Rules, check: dict[str, Any]) -> Card | None:
    """What a trick does (D-254). A skill in it has no part in the fight but its price."""
    first = [*_heeds(state, rules.data, {"move": fight_tricks.MOVE}, None)]
    first += _while_casting(state, fight_tricks.MOVE, None)
    try:
        return trick_card(state, rules, check, lambda s: _attackers(s, rules.data), first)
    except (Rejected, ValueError):
        return None  # Something since it was offered closed it: the thing is used, or the price too high.


def trick_lines(state: GameState, rules: Rules, check: dict[str, Any] | None) -> list[str]:
    """A trick's card as plain lines for a terminal; its modifier stands above them."""
    made = fight_card(state, rules, check) if is_trick(check) else None
    return [plain(line) for line in made["does"]] if made is not None else []


def _let_go(state: GameState, rules: Rules, check: dict[str, Any]) -> Card | None:
    """A stored spell let go, or an animal's skill: no roll, and the turn's own move follows (D-240).
    An attack is told from the commit's own code; any other skill does what its choice says for a Success."""
    state = foe_hp.current(state, rules.data)
    skill, move = skill_data(state, rules.data, check.get("skill")), str(check["move"])
    if skill is None or state.fight is None:
        return None
    if move != "attack" or skill.form not in talent_moves.HITS:
        made = fight_card(state, rules, {**check, "talent": False})
        if made is None:
            return None
        good = (
            [t for k, t in made["rolls"]["rows"] if "Success" in k.split(" or ")] if "rolls" in made else []
        )
        # No roll, and a wall's second turn is spent by the move that follows, so neither is said.
        rolled = ("on any roll", "Unless you roll a Failure")
        said = [
            line
            for line in made["does"]
            if line not in (LEAVES, NONE_ATTACKS) and not any(words in line for words in rolled)
        ]
        said += [f"{t.rstrip('.')}." for t in good if not t.startswith("All of it")]
        return card("", [*said, FIRST_IT, AS_WELL])
    foe = next((f for f in state.fight.standing if f.id == check.get("target")), None)
    if foe is None:
        return None
    first, left = (
        [*_heeds(state, rules.data, {"move": move}, None), *_while_casting(state, move, skill)],
        [foe],
    )
    if snowed(state) and len(state.fight.reachable) > 1:
        size = (
            foe_hp.hit(state, rules.data, check.get("stat"), weapon_magic.is_attack(skill))
            * rules.data.combat.attack_hits["success"]
        )
        names = listed([f.name for f in state.fight.reachable], "or")
        hit = [f"It goes at {names}, at random, whichever you choose. That foe loses about {_hp(size)}."]
        left = _attackers(state, rules.data)
    else:
        plain = talent_moves.let_go(skill)
        also = check.get("also") or ()
        after, _ = foretell(state, rules, foe.id, Outcome.SUCCESS, plain, check.get("stat"), also)
        shut = _blocks(state, rules.data, foe) and skill.form != "strike"
        hit = [f"{foe.name} is [[blocking|blocking]] this turn."] if shut else []
        hit += [*_falls(state, after, rules.data, foe), NO_MARKS]
        left = _attackers(after, rules.data)
        if after.fight is not None and not after.fight.standing:
            return card("", [*first, *hit, "No foe is left.", FIRST_IT])
    still = (
        [f"It doesn't stop an attack: {listed([f.name for f in left])} can still attack you."] if left else []
    )
    return card("", [*first, *hit, *still, FIRST_IT, AS_WELL])


def _falls(state: GameState, after: GameState, data: GameData, target: Foe) -> list[str]:
    """What an attack does to each foe it touches, the one aimed at first, and to the character."""
    assert state.fight is not None and after.fight is not None
    later, said = {f.id: f for f in after.fight.foes}, []
    for foe in sorted(state.fight.standing, key=lambda f: f.id != target.id):
        does = _befalls(data, foe, later[foe.id])
        if later[foe.id].hp > 0:
            does += _marked(state, after, data, foe, later[foe.id])
        if does or foe is target:
            lost = later[foe.id].hp < foe.hp
            said.append(f"{foe.name} {listed(does if lost else ['loses no HP', *does])}.")
    return [*said, *_mine(state, after, data)]


def whose_odds(state: GameState, data: GameData, check: dict[str, Any] | None) -> str:
    """Which foe a choice's modifier is for, where it is another one against others that stand (D-240,
    D-259). Empty where it is the same for all, for a move at no foe, one that never rolls, and while nobody
    can see the foes."""
    fight = state.fight
    if fight is None or not check or len(fight.reachable) < 2 or snowed(state) or is_trick(check):
        return ""
    foe = next((f for f in fight.reachable if f.id == check.get("target")), None)
    if foe is None or check_terms(state, data, check).sure:
        return ""
    mine, others = chance(state, data, check), dict[str, list[str]]()
    for other in fight.reachable:
        try:
            odds = chance(state, data, {**check, "target": other.id, "also": []})
        except (Rejected, ValueError):
            continue  # This move can't go at that foe.
        if odds != mine:
            others.setdefault(odds, []).append(other.name)
    if not others:
        return ""
    return "; ".join([f" against {foe.name}", *(f"{o} against {listed(n)}" for o, n in others.items())])


def resting(state: GameState, data: GameData) -> list[str]:
    """The skills that can't be used yet, for the character's own row in the fight (D-237)."""
    names = {s.id: s.name for s in known_skills(state, data).values()}
    waits = sorted(state.cooldowns.items(), key=lambda kv: (kv[1], kv[0]))
    return [f"{names[k]} is resting: {count(n, 'more turn')}" for k, n in waits if k in names]


def _with(made: Card, first: Sequence[str], last: Sequence[str] = ()) -> Card:
    """The card with more lines before and after its own, none of them said twice."""
    does = [line for line in made["does"] if line != NONE_ATTACKS or IN_STEP not in first]
    return once({**made, "does": [*first, *does, *last]})


def _rarer(state: GameState, data: GameData, skill_id: str) -> Card | None:
    """A rarer ability on a choice (D-208): its own card, and whether the character's own move comes too."""
    row, made = rare.row(data, skill_id), rare_card(state, data, skill_id)
    if row is None or made is None:
        return None
    # False Death ends the fight, so no move is left to make.
    more = [ON_TOP] if row.takes == "free" and skill_id != "false_death" else []
    facts = [f for f in made["facts"] if f[0] != "When"]
    return {"lead": "", "does": [made["lead"], *made["does"], *more], "facts": facts}


def _heeds(state: GameState, data: GameData, check: dict[str, Any], skill: Skill | None) -> list[str]:
    """What is on in the fight that changes this move, whatever it is."""
    fight, said, move = state.fight, [], str(check["move"])
    assert fight is not None
    if lost := rare_foes.breach_cost(state, data, move, skill.form if skill is not None else None):
        said.append(f"This is forbidden now, so it costs you {lost} HP.")
    if rare_foes.in_step(state):
        said.append(ALL_ATTACK if move == "attack" else IN_STEP)
    if rare_field.still(state):
        said.append("Time stands still, so no foe attacks you after this move.")
    elif fight.free_move:
        said.append("You get one more move after this one. Foes attack only after that.")
    if move == "attack" and weapon_magic.is_attack(skill) and (sharp := weapon_magic.sharpener(state, data)):
        if weapon_magic.makes(skill):
            said.append(f"If you make a new weapon, the edge from {sharp.name} is gone.")
        else:
            said.append(
                f"{sharp.name} adds {weapon_magic.edge(state, data)} damage to each hit. The damage shown "
                f"has it already. Attacks left before this one: {state.edge_attacks}."
            )
    return said + own.warnings(state, data, move, skill, check.get("target"))


def _unanswered(state: GameState) -> bool:
    """No foe attacks after this move, whatever it is: another one follows it first."""
    return state.fight is not None and (state.fight.free_move or rare_field.still(state) > 0)


def _answer(state: GameState, rules: Rules, skill: Skill | None, check: dict[str, Any]) -> Card | None:
    """The choice after a roll (`engine/answers.py`): the roll is known, so there is one result."""
    held, choice = answers.asked(state), str(check.get("choice"))
    fight = state.fight
    assert held is not None and fight is not None
    asks = own.asks(state, rules.data, skill, held.target)
    if skill is None or skill.id != held.skill or choice not in asks:
        return None
    foe = next(f for f in fight.foes if f.id == held.target)
    rolled = f"You have rolled already: {OUTCOME_NAMES[held.outcome.value]}. This costs nothing more."
    return card("", [rolled, _chosen(state, rules, foe, held.outcome, skill, choice, held.stat, held.also)])


def _chosen(
    state: GameState,
    rules: Rules,
    foe: Foe,
    outcome: Outcome,
    skill: Skill,
    choice: str,
    stat: str | None,
    also: Sequence[str] = (),
) -> str:
    """What the attack does with this answer."""
    sim = Simulation(state, RngStreams.from_seed(0), rules, 0)
    answers.choose(sim, skill, choice)
    return _after(state, rules, foe, outcome, skill, stat, also, sim.state)


# A spell cast over two turns (D-210) ------------------------------------------------------------------------


def _long(state: GameState, rules: Rules, skill: Skill, check: dict[str, Any]) -> Card | None:
    """Beginning a long version, which never rolls, or finishing it, with what each result does now."""
    fight, now = state.fight, casting.unseen(state)
    assert fight is not None and skill.long is not None
    if check["long"] == "begin" and not now:
        return card(
            "",
            [
                f"This turn, you don't roll. {in_own_hp(state, rules.data, skill.long.casting.says)}",
                RUSH,
                "Next turn you can finish it with a roll. On a Triumph or a Success: "
                f"{in_own_hp(state, rules.data, skill.long.lands.says, check.get('stat'))}",
            ],
        )
    foe = next((f for f in fight.reachable if f.id == check.get("target")), None)
    if foe is None:
        return None
    rolls = {
        o.value: _result(
            state, rules.data, foe, *foretell_long(state, rules, foe.id, o, skill, check.get("stat"))
        )
        for o in Outcome
    }
    spell = casting.building(state)
    if spell is None:
        rolls["failure"] += " The long version is used up for this fight."
        does = ["No foe has seen you yet, so the long version happens this turn."]
    else:
        again = casting.holds_left(state) > 0
        rolls["failure"] += " You can try again next turn." if again else f" You lose {spell.name}."
        does = []
    if skill.long.lands.effects:  # What stays shows on later turns, so the four results don't say it.
        does.append(
            f"On a Triumph or a Success: "
            f"{in_own_hp(state, rules.data, skill.long.lands.says, check.get('stat'))}"
        )
    return card("", does, (SAY, rolls))


def _while_casting(state: GameState, move: str, skill: Skill | None) -> list[str]:
    """What another move does to the spell that is being cast."""
    spell = casting.building(state)
    if spell is None:
        return []
    if casting.cuts(state, skill.id if skill is not None else None, None):
        return [f"This is the short version of {spell.name}. You have paid for it already."]
    if move == "guard" and casting.holds_left(state):
        return [f"You keep casting {spell.name}. No attack can end it this turn."]
    given = casting.comes_back(spell)
    back = f" You get {given} back." if given else ""
    return [f"You give up {spell.name}.{back}"]


# Who does what ----------------------------------------------------------------------------------------------


def _attackers(state: GameState, data: GameData) -> list[Foe]:
    """The foes that attack after a move that is no attack."""
    if state.fight is None or _unanswered(state) or rare_foes.in_step(state):
        return []
    return _able(state, data)


def _able(state: GameState, data: GameData) -> list[Foe]:
    """The foes whose shown move is an attack that can reach the character."""
    assert state.fight is not None
    able = [f for f in state.fight.standing if blow_percent(state, data, f) > 0]
    return effects.reaching(state.fight, able)


def _blocks(state: GameState, data: GameData, foe: Foe) -> bool:
    """Whether the foe is on its guard as an attack comes."""
    return guarding(data, foe) and not rare_foes.in_step(state)


def _still(foes: Sequence[Foe], state: GameState) -> str:
    if not foes:
        return "No foe attacks you after this move." if _unanswered(state) else NONE_ATTACKS
    return f"{listed([f.name for f in foes])} still attack{'s' if len(foes) == 1 else ''} you."


def _ally(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """What a good result does for the companion now, from the same row as the commit."""
    due = ally_parts.due(state, data, skill)
    if due is None:
        return []
    rule, ally, _ = due
    name, n = ally.name, rule.blows
    back = min(rule.hits, full_hits(data, ally) - ally.hits_left)
    attacks = "the next attack" if n == 1 else f"each of the next {n} attacks"
    turns = span(rule.exchanges)
    said = {
        "mend": f"{name} gets {companion_hits(back)} back",
        "raise": f"{name} gets up again with {companion_hits(rule.hits)}, but is still hurt after the fight",
        "shield": f"{attacks} on {name} takes 1 [[companion_hits|hit]] fewer",
        "take": f"you take {rule.percent} % of the damage of {attacks} on {name}, and {name} takes none",
        "steady": f"{name}'s rolls get {adds(rule.amount)}, {turns}",
        "sharpen": f"{name}'s attacks do twice as much damage, {turns}",
        "again": f"{name} makes one more move this turn",
    }
    when = "Unless you fail, " if ally_parts.at_a_cost(state, data, skill) else CLEAN
    return [f"{when}{said[rule.part]}."] if rule.part in said else []


def _carries(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """A way out that has grown For Two, while the companion is down (D-258)."""
    ally = state.fight.ally if state.fight is not None else None
    if ally is None or ally.hits_left or ally_parts.for_two(state, data, skill) is None:
        return []
    return [f"If you get out, {ally.name} gets out with you, though they are down."]


# An attack --------------------------------------------------------------------------------------------------


def _attack(
    state: GameState,
    rules: Rules,
    foe: Foe,
    skill: Skill | None,
    stat: str | None,
    also: Sequence[str] = (),
    choice: str | None = None,
) -> Card:
    data = rules.data
    if skill is not None and written(state, skill) is not None:
        whole = rule_card(state, data, skill, stat)
        if "rolls" not in whole:  # It never rolls, so there are no results to tell apart.
            return _bare(whole, _ally(state, data, skill))
    asks = own.asks(state, data, skill, foe.id)
    if skill is not None and asks:
        rolls = {
            o.value: " ".join(
                f"{_answered(state, foe, a)}: {_chosen(state, rules, foe, o, skill, a, stat, also)}"
                for a in asks
            )
            for o in CLEAN_ROLLS
        }
        rolls |= {
            o.value: _after(state, rules, foe, o, skill, stat, also) for o in Outcome if o not in CLEAN_ROLLS
        }
        blocks = [f"{foe.name} is [[blocking|blocking]] this turn."] if _blocks(state, data, foe) else []
        return card("", [*blocks, *rule_card(state, data, skill, stat)["does"]], (SAY, rolls))
    if snowed(state) and len(state.fight.reachable) > 1:  # type: ignore[union-attr]
        return _in_the_snow(state, data, skill, stat)
    rolls = {o.value: _after(state, rules, foe, o, skill, stat, also, choice=choice) for o in Outcome}
    does: list[str] = []
    rest: list[str] = []
    if skill is not None:
        use = in_use(state, data, skill, stat)
        if written(state, skill) is not None:
            made = rule_card(state, data, skill, stat)
            all_of_it = any(text.startswith("All of it") for _, text in made["rolls"]["rows"])
            rest = [CLEAN + ALL_OF_IT if all_of_it else COUNTED, *made["does"]]
        else:
            rest = [line for a in use.acts if a.kind == "own" for line in LINES["own"](use, a)]
            shut = _blocks(state, data, foe) and skill.form != "strike" and not use.has("ignore_guard")
            when = "On a Triumph, " if shut and any(own_lines.needs_a_hit(a) for a in use.acts) else CLEAN
            rest = [when + THE_REST, *rest] if rest else []
    now = [f"{foe.name} is [[blocking|blocking]] this turn."] if _blocks(state, data, foe) else []
    does = [CLEAN + line[0].lower() + line[1:] for line in does]
    return card("", [*now, *does, *_ally(state, data, skill), *rest], (SAY, rolls))


def _in_the_snow(state: GameState, data: GameData, skill: Skill | None, stat: str | None) -> Card:
    """An attack that goes at a foe nobody knows yet, so its results name none."""
    assert state.fight is not None
    names = listed([f.name for f in state.fight.reachable], "or")
    at = f"Your attack goes at {names}, at random, whichever you choose."
    if skill is not None:
        return _bare(rule_card(state, data, skill, stat), [at])
    size, table = foe_hp.hit(state, data, stat, edged=True), data.combat.attack_hits
    rolls = {o.value: f"The foe you attack loses {_hp(size * table[o.value])}." for o in Outcome}
    shut = "If that foe is [[blocking|blocking]], it loses HP only on a Triumph."
    return card("", [at, shut], (SAY, rolls))


def _after(
    state: GameState,
    rules: Rules,
    target: Foe,
    outcome: Outcome,
    skill: Skill | None,
    stat: str | None,
    also: Sequence[str] = (),
    chosen: GameState | None = None,
    choice: str | None = None,
) -> str:
    """One result of an attack, from the difference it makes to the fight. `chosen`: the same fight, with an
    answer given; `choice`: what the player chose with the move."""
    at = chosen or state
    return _result(
        state, rules.data, target, *foretell(at, rules, target.id, outcome, skill, stat, also, choice)
    )


def _result(
    state: GameState, data: GameData, target: Foe, after: GameState, attacking: dict[str, int]
) -> str:
    """The difference between the fight now and after the move, and who still attacks."""
    was, now = state.fight, after.fight
    assert was is not None and now is not None
    unanswered = _unanswered(state)
    could = set() if unanswered else {f.id for f in _able(state, data)}
    attacking = {} if unanswered else attacking
    later = {f.id: f for f in now.foes}
    said, lost = [], [f for f in was.standing if later[f.id].hp < f.hp]
    for foe in sorted(was.standing, key=lambda f: f.id != target.id):
        does = _befalls(data, foe, later[foe.id])
        if later[foe.id].hp > 0:
            does += _marked(state, after, data, foe, later[foe.id])
        if later[foe.id].hp and foe.id in could and not attacking.get(foe.id):
            does.append(
                "does no damage with its attack" if foe.id in attacking else "can't attack you this turn"
            )
        if does:
            said.append(f"{foe.name} {listed(does if foe in lost else ['loses no HP', *does])}.")
    said = [*(said or ["No foe loses HP."]), *_mine(state, after, data)]
    if not now.standing:
        return " ".join([*said, "No foe is left."])
    if not any(attacking.values()) and (could & set(attacking) or {f.id for f in now.standing} <= could):
        return " ".join(said)  # Said above, foe by foe.
    return " ".join([*said, _still([f for f in now.standing if attacking.get(f.id)], state)])


def _hp(n: int) -> str:
    return f"{n or 'no'} [[hits|HP]]"


def _befalls(data: GameData, foe: Foe, later: Foe) -> list[str]:
    lost, left = foe.hp - later.hp, later.hp
    if left <= 0:
        return [*([f"loses {_hp(lost)}"] if lost else []), "is out of the fight"]
    does = [f"loses {_hp(lost)} ({left} left)"] if lost else []
    for name, turns in later.conditions.items():
        if turns > foe.conditions.get(name, 0):
            does.append(f"is {condition_word(data, name)} {span(turns)}")
    if later.blown > foe.blown:
        does.append(f"is blown far off {span(later.blown)}")
    return does + [
        f"is no longer {condition_word(data, name)}"
        for name, turns in foe.conditions.items()
        if turns > 0 and later.conditions.get(name, 0) <= 0
    ]


def _marked(state: GameState, after: GameState, data: GameData, foe: Foe, later: Foe) -> list[str]:
    """What the attack changes in what the character's paths left on the foe."""
    was, now = own.foe_marks(state, data, foe), own.foe_marks(after, data, later)
    return [
        MARKS[mark][0].format(n=now[mark]) if mark in now else MARKS[mark][1]
        for mark in {**was, **now}
        if mark in MARKS and was.get(mark) != now.get(mark)
    ]


def _mine(state: GameState, after: GameState, data: GameData) -> list[str]:
    """What the attack does to the character: health, a shell, a helper and what a skill builds up."""
    was, now = state.fight, after.fight
    assert was is not None and now is not None
    said, healed = [], state.wounds - after.wounds
    if healed:
        said.append(f"You {'heal' if healed > 0 else 'lose'} {abs(healed)} HP.")
    if was.shell is not None and now.shell is None:
        said.append("You lose your [[shell|shell]].")
    if was.body is not None and now.body is None:
        said.append(f"Your {was.body.name} is gone.")
    for kind in {**was.counts, **now.counts}:
        moved, row = now.counts.get(kind, 0) - was.counts.get(kind, 0), data.counts[kind]
        if moved:
            words = f"[[count_{kind}|{row.one if abs(moved) == 1 else row.name.lower()}]]"
            said.append(f"You {'get' if moved > 0 else 'use up'} {abs(moved)} {words}.")
    ground = now.ground.id if now.ground is not None else None
    if ground != (was.ground.id if was.ground is not None else None):
        named = f"[[ground_{ground}|{data.grounds[ground].name.lower()}]]" if ground else "plain ground"
        said.append(f"The fight is now on {named}.")
    return said


# The other moves --------------------------------------------------------------------------------------------


def _now(state: GameState, data: GameData, use: Use) -> list[str]:
    """What the skill would find now: what is built up, a helper, a shell, and a foe it can answer."""
    fight, said = state.fight, []
    assert fight is not None
    for a in use.acts:
        if a.kind == "charge" and a.params.get("on") != "hurt":
            said.append(f"You have {fight.counts.get(str(a.params['count']), 0)} now.")
        elif a.kind in ("mend_body", "spend_body") and (
            fight.body is None or fight.body.effect != a.params["of"]
        ):
            said.append(f"You have no {a.params['noun']} now.")
        elif a.kind == "shell" and fight.shell is not None:
            said.append(f"You have a shell of {fight.shell.hp} HP now.")
        elif a.kind == "stance":
            on = next((e for e in fight.self_effects if e.kind == "stance" and e.effect == a.effect.id), None)
            said += [f"Now: {on.name}."] if on is not None else []
        elif a.kind == "undo":
            back = 0 if fight.undone else min(fight.lost_last, state.wounds)
            said.append(f"That is {back} HP now.")
        elif a.kind == "answer":
            _, foe = would_answer(state, data, use.skill)
            said.append(
                f"{foe.name} is about to make such an attack now."
                if foe
                else "No foe is about to make such an attack now."
            )
    return said


def _small_block(state: GameState, data: GameData, skill: Skill, foe: Foe) -> Card:
    """A block for half the price (Half Price, D-258): it meets one attack, and does nothing else."""
    say = f"You block {foe.name}'s attack. Your [[roll|roll]] decides how much:"
    rows = {
        k: v.replace("You take ", f"{foe.name}'s attack does ", 1)
        for k, v in block_results(state, data, skill).items()
    }
    others = [f for f in _attackers(state, data) if f.id != foe.id]
    return card("", [_still(others, state)] if others else [], (say, rows))


def _block(
    state: GameState, data: GameData, skill: Skill | None, stat: str | None, foe: Foe | None = None
) -> Card | None:
    if skill is not None and skill.form not in BLOCKS:
        return None
    say = "You block this turn's attacks. Your [[roll|roll]] decides how much:"
    nothing = rare_foes.in_step(state) and not _unanswered(state)
    if skill is None and nothing:
        return card("", ["There is no attack to block, so your [[roll|roll]] changes nothing."])
    if skill is None:
        return card("", [], (say, block_results(state, data, None)))
    if foe is not None and state.fight is not None and state.fight.used_small(skill.id):
        small = _small_block(state, data, skill, foe)
        return {**small, "does": [*small["does"], *_ally(state, data, skill)]}
    use, made = in_use(state, data, skill, stat), rule_card(state, data, skill, stat)
    none = ["There is no attack to block this turn."] if nothing else []
    return _bare(made, [*none, *_now(state, data, use), *_ally(state, data, skill)])


def _bare(made: Card, more: Sequence[str] = ()) -> Card:
    """A skill's card without what the choice shows already: its first line, cost and times."""
    return {
        "lead": "",
        "does": [*made["does"], *more],
        **({"rolls": made["rolls"]} if "rolls" in made else {}),
    }


def _run(
    state: GameState, data: GameData, skill: Skill | None, stat: str | None, choice: str | None = None
) -> Card | None:
    attackers = _attackers(state, data)
    if skill is not None and skill.form != "move":
        return None
    how = way_out.way(state, data, skill, choice)
    if skill is not None and how in (way_out.STAYS, way_out.TRIES):
        use, made = in_use(state, data, skill, stat), rule_card(state, data, skill, stat)
        if written(state, skill) is not None:  # Its own words say which foes still attack.
            when = [t.removeprefix("In a fight.").strip() for name, t in made["facts"] if name == "When"]
            return _bare(made, [*(t for t in when if t), *_ally(state, data, skill)])
        safe = use.has("slip") or use.has("extra_move")
        still = [] if safe else [_still(attackers, state)]
        return _bare(made, [*_now(state, data, use), *_ally(state, data, skill), *still])
    whole = skill is not None and written(state, skill) is not None
    carries = _carries(state, data, skill)
    if skill is not None and whole and how == way_out.OUT:
        return _bare(rule_card(state, data, skill, stat), carries)
    if how == way_out.OUT or grudges.in_fight(state) is not None:
        does = lines(in_use(state, data, skill, stat)) if skill is not None else []
        return card(
            "", ["You get out of the fight. It always works. You don't roll for it.", *does, *carries]
        )
    stay = "You stay in the fight. " + _still(attackers, state)
    gone = "You get out of the fight."
    mine = rule_card(state, data, skill, stat)["does"] if skill is not None and whole else []
    return card(
        "", [*mine, *carries], (SAY, {o.value: stay if o is Outcome.FAILURE else gone for o in Outcome})
    )


def _cast(
    state: GameState,
    data: GameData,
    skill: Skill,
    foe: Foe | None,
    stat: str | None,
    choice: str | None = None,
) -> Card | None:
    fight, attackers = state.fight, _attackers(state, data)
    assert fight is not None
    if skill.form == "mend":
        made = rule_card(state, data, skill, stat)
        spare = [f"You are missing {state.wounds} HP now, so you can't heal more than that."]
        return _bare(made, [*spare, *_ally(state, data, skill), _still(attackers, state)])
    if foe is None:
        return None
    if skill.form == "bind":
        made = rule_card(state, data, skill, stat)
        again = foe.id in fight.held_last and own.grips(state, data, skill, choice)
        note = [f"{foe.name} stopped being Held last turn, so this can't make it Held now."] if again else []
        others = [f for f in attackers if f.id != foe.id]
        use = skill_growth.use_of(state, skill)
        if use is not None and use.split:  # Two foes, each for a turn less than the card of the skill says.
            made = _split_hold(state, data, skill, foe, use.split)
            others = [f for f in others if f.id != use.split]
        more = [_still(others, state)] if others else []
        return _bare(made, [*note, *_ally(state, data, skill), *more])
    if skill.form == "sense" and written(state, skill) is not None:  # It leaves the turn's move (D-218).
        return _bare(rule_card(state, data, skill, stat), [LEAVES, *_ally(state, data, skill)])
    if skill.form == "sense":
        bonus = size_of(state, data, skill.id)["sense_bonus"]
        good = f"For the rest of the fight, all your rolls against {foe.name} get {adds(bonus)}."
        rolls = {
            o.value: good if o in (Outcome.TRIUMPH, Outcome.SUCCESS) else "Nothing happens" for o in Outcome
        }
        return card("", [*_ally(state, data, skill), _still(attackers, state)], (SAY, rolls))
    return None


def _split_hold(state: GameState, data: GameData, skill: Skill, foe: Foe, second: str) -> Card:
    """A hold aimed at two foes (Split It, D-258)."""
    assert state.fight is not None
    turns = skill_growth.hold_turns(state, data, skill) - 1
    other = next(f.name for f in state.fight.foes if f.id == second)
    made = rule_card(state, data, skill)
    word = "Away" if effects.exiling(effects.active(state, data, skill)) is not None else "Held"
    does = [f"{foe.name} and {other} are [[{word.lower()}|{word}]] {span(turns)}."]
    rest = [line for line in made["does"] if not line.startswith("The foe you choose is ")]
    return {**made, "does": [*does, *rest]}


def _study(state: GameState, data: GameData, foe: Foe) -> Card:
    learn = f"You learn something about {foe.name}."
    rolls = {o.value: "You learn nothing" if o is Outcome.FAILURE else learn for o in Outcome}
    why = f"Once you know enough, your rolls against foes like {foe.name} get a bonus."
    return card("", [why, _still(_attackers(state, data), state)], (SAY, rolls))


def _settle(
    state: GameState, data: GameData, foe: Foe, stat: str | None, offer: dict[str, Any] | None = None
) -> Card:
    """The settle roll (`engine/settle.py`): each result but a failure takes HP (`foe_hp.talk`)."""
    attackers = _attackers(state, data)
    others = [f for f in attackers if f.id != foe.id]
    rolls, size = {}, foe_hp.talk(state, data, foe, stat)
    for o, passes in settle.PASSES.items():
        n, good = min(passes * size, foe.hp), o in (Outcome.TRIUMPH, Outcome.SUCCESS)
        out = n >= foe.hp
        does = [f"gets {n} closer to giving in" + (f" ({foe.hp - n} to go)" if n and not out else "")]
        does = ["gives up"] if out else does if n else ["isn't moved"]
        does += ["can't attack you this turn"] if good and not out and foe in attackers else []
        rolls[o.value] = f"{foe.name} {listed(does)}. {_still(others if good or out else attackers, state)}"
    # Somebody with a name is no "it" (MF11.S13).
    it, its = ("them", "their") if foe.creature is None and foe.kind is None else ("it", "its")
    pays = (  # One more foe, for a companion's sake, pays nothing (D-170).
        "This foe pays no experience and no loot. It is here only because a companion fights beside you."
        if foe.extra and not state.in_trial_fight
        else "Then you have passed. A Trial's fight pays no experience and no loot."
        if state.in_trial_fight
        else f"You get as much experience as for beating {it}, but there is no body to search."
    )
    why = (
        f"You don't fight {foe.name}. You talk to {it}, calm {it}, trick {it} or scare {it}. That doesn't "
        f"hurt {it}, but it counts against {its} {foe.hp} [[hits|HP]] as damage does. With 0 left, "
        f"{foe.name} gives up. {pays}"
    )
    wanted = []
    if offer:
        wants = " ".join(str(offer["wants"]).split()).strip('"')
        wanted = [f'{foe.name} wants what you offer ("{wants}"): {adds(data.combat.offer_bonus)}.']
    return card("", [why, *wanted], (SAY, rolls))
