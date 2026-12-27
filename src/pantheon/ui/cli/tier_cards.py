"""The road to the next Tier, for the player: where it starts, what is left, and what it changes (D-223).

Every number is the engine's own, read for this character as they are and as they would be one Tier on, so a
line can't drift from the rule it tells of.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine import affinity, big_deeds, progression, rare, talents, trial_fight, trials
from pantheon.engine.branches import BRANCH_LEVEL
from pantheon.engine.checks import Difficulty, base_chance, par
from pantheon.engine.combat import INJURY_AMOUNT
from pantheon.engine.state import STATS, GameState, renown_cost, xp_to_next
from pantheon.engine.talents_held import every
from pantheon.engine.timeline import Rules
from pantheon.ui.cli.cards import Card, card, chances
from pantheon.world.schemas import GameData

LEVELS_A_TIER = 10
TOP = 7  # The highest Tier a person reaches; Tier 8 is the gods' (`world/power_tiers.md`).


def _gate(state: GameState) -> int:
    """The Level, or for the Unwritten the Renown, at which the Trial to the next Tier waits."""
    if state.unwritten:
        return state.renown_cap if state.tier else 1
    return state.tier * LEVELS_A_TIER


def starts(state: GameState) -> str:
    """Where the next Tier starts, in a few words; empty at the top."""
    if state.tier >= TOP:
        return ""
    to = f"Tier {state.tier + 1} starts"
    if state.unwritten:
        return f"{to} after a Crossing at Renown {_gate(state)}"
    return f"{to} at Level {_gate(state) + 1}"


def row(state: GameState) -> str:
    """The Tier row of the Character tab: one button that opens the whole road."""
    said = f"{state.tier} · {where}" if (where := starts(state)) else str(state.tier)
    return f"[[tier|{said}]]"


def _ahead(state: GameState, cost: Callable[[int], int], now: int, last: int) -> int:
    """XP still to earn for the bar the character has now and each one after it, to the last."""
    return state.xp_bar + sum(cost(n) for n in range(now + 1, last + 1)) - state.xp


def xp_left(state: GameState) -> int:
    """XP still to earn before the Trial to the next Tier can be faced."""
    if state.unwritten:
        if not state.tier:
            return 0 if state.renown else _ahead(state, renown_cost, state.renown, 0)
        return max(0, _ahead(state, renown_cost, state.renown, _gate(state)))
    return max(0, _ahead(state, xp_to_next, state.level, _gate(state)))


def road(state: GameState) -> list[str]:
    """The lines behind the word Tier."""
    lines = [f"Your character's rank. You are Tier {state.tier}."]
    if not state.level and not state.unwritten:
        return [*lines, f"{starts(state)}."]
    if not (where := starts(state)):
        return [*lines, "No person can rise higher."]
    name = trials.long_name(state)
    if state.unwritten:
        lines.append(f"{where}. A [[trial|Crossing]] is a test that you must pass.")
    else:
        lines.append(f"{where}. First you must pass an [[trial|{name}]] at Level {_gate(state)}.")
    if state.trial_ready:
        lines.append(
            f"You can try the {name} again after a full rest."
            if state.trial_recovery
            else f"Your {name} is ready. You choose when to face it, on the Story tab."
        )
    else:
        lines.append(f"You need {xp_left(state):,} more XP before you can face it.")
    return [*lines, f"[[next_tier|What Tier {state.tier + 1} changes]]"]


def last_bar(state: GameState) -> str:
    """What the Level 10 card adds: one bar is left, and then the Trial (Level 20 and so on alike)."""
    if not state.level or state.level % LEVELS_A_TIER or not starts(state):
        return ""
    then = "It is full already: your" if state.trial_ready else "Fill it, and your"
    return f"This is your last bar at Tier {state.tier}. {then} Ascension Trial is ready. {starts(state)}."


def past_full(state: GameState) -> str:
    """What the page says under a full XP bar: the XP past it is not lost (D-232). A Level-up takes only its
    own XP (`level_up`), so the rest waits for the Level after the Trial."""
    if not state.level or not state.trial_ready or not starts(state):
        return ""
    over, up = state.xp - state.xp_bar, state.level + 1
    more = f"The {over:,} XP past it is kept" if over else "Any XP you earn now is kept"
    called = trials.long_name(state)
    return f"Your XP bar is full. {more}, and counts once you pass your {called} and reach Level {up}."


def after_fight(state: GameState) -> str:
    """What the page says under a full XP bar in a fight: the level waits for its end (D-080, D-240)."""
    if state.fight is None or not state.level or not state.level % LEVELS_A_TIER:
        return ""
    return "Your XP bar is full. You level up after this fight." if state.xp >= state.xp_bar else ""


def trial(state: GameState, data: GameData) -> list[str]:
    """The lines behind the words Ascension Trial or Crossing, as `engine/trials.py` runs it."""
    rules = data.trial
    return [
        "The test between two Tiers. You face it when the bar of Level 10, 20 and so on is full. Someone "
        "with no Level faces a Crossing instead.",
        "You choose when to face it, but not during a fight.",
        f"It is a scene in up to {trials.count(rules.steps)} steps. In each step you choose what to do, and "
        f"you see your odds before you [[roll|roll]]. Pass {trials.count(rules.passes)} steps and you rise "
        "to the next Tier.",
        "Or you can fight one strong foe alone. Beat your foe and you rise too. Nobody dies of a Trial.",
        "If you fail, you lose some of the XP in your bar, and you may get an [[injury|Injury]]. You need a "
        "full rest before you try again.",
    ]


def _loss(state: GameState, data: GameData) -> str:
    lost = trials.price(state, data)
    return f"you lose {lost:,} XP" if lost else "you lose no XP"


_PLAIN_HELP = (
    "Once each, something of yours can make a step easier: a person who likes you, an Oath, a title, a vow "
    "you kept, good gear you wear, or a plan you type yourself."
)


GET_READY = (
    "Get ready first. Once it starts you can't rest, store a spell or draw a rune. To do one of these, back "
    "off now."
)


def _stakes(state: GameState, data: GameData) -> str:
    bar = "some of the XP in your bar, and " if trials.price(state, data) else ""
    return f"{bar}perhaps an Injury"


def before_trial(state: GameState, data: GameData) -> dict[str, Any]:
    """The card before a Trial: what it is, how long it takes and what each end costs (D-223, D-233)."""
    rules, called, back = data.trial, trials.long_name(state), state.trial is not None
    kept = state.trial.kept if state.trial is not None else state.trial_kept
    to = f"Tier {state.tier + 1}" if state.unwritten else f"Level {state.level + 1} and Tier {state.tier + 1}"
    steps, passes, fails = (trials.count(n) for n in (rules.steps, rules.passes, rules.fails))
    loss = _loss(state, data)
    hurt = f"get an [[injury|Injury]]: up to {INJURY_AMOUNT} off one of your stats, and the dice pick which"
    if kept:
        win = f"What you won last time counts. Pass {trials.count(rules.passes - 1)} step to win."
        duel = f"Or fight one strong foe alone, who starts with {rules.kept_foe_percent} % of their HP."
        ends = [f"If you fail {fails} steps, {loss} and {hurt}."]
    else:
        win = f"Pass {passes} steps of {steps} to win. You can't use the same stat twice in a row."
        duel = "Or fight one strong foe alone, and beat them to win. The fight has a card of its own."
        ends = [
            f"If you pass a step but fail {fails}, {loss}. The step you passed counts next time.",
            f"If you fail {fails} and pass none, {loss} and {hurt}.",
        ]
    scene = "It waits as you left it." if back else "First comes a scene, and nothing rolls in it."
    return {
        "text": f"{called}. A scene in up to {steps} steps, or one fight. You choose which, and see "
        "your odds first.",
        "for": "",
        "against": "",
        "why": [],
        "stakes": _stakes(state, data),
        "about": card(
            scene,
            [
                GET_READY,
                win,
                _PLAIN_HELP,
                duel,
                f"If you win, you rise to {to}.",
                *ends,
                "You can leave for free until your first roll or until the fight starts. While a loss would "
                "still bring an Injury, you can yield instead: the same XP, but no Injury.",
                "After any loss you need a [[full_rest|full rest]] and a full bar before the next try.",
            ],
        ),
    }


def _fall(state: GameState, data: GameData) -> str:
    """What falling in its fight costs, by what the foe has left."""
    near = data.trial.near_percent
    return (
        f"With your foe at {near} % of their HP or less, {_loss(state, data)} and start ahead next time. "
        "With more left, you also get an Injury and start from nothing."
    )


def _foe_words(terms: trial_fight.Terms) -> str:
    """The line under the Fight row: what the engine knows of a fight nobody can foretell."""
    times = "1 Success brings" if terms.hits == 1 else f"{terms.hits} Successes bring"
    attack = f"your {terms.attack}" if terms.attack else "your attack"
    if not terms.strikes:
        return f"One strong foe. With {attack}, {times} them down. You can't take even 1 plain attack."
    plain = "1 plain attack" if terms.strikes == 1 else f"{terms.strikes} plain attacks"
    return f"One strong foe. With {attack}, {times} them down. You can take {plain}."


def before_fight(state: GameState, rules: Rules) -> dict[str, Any]:
    """The card before the player takes the fight way (D-233, J6)."""
    terms, called = trial_fight.terms(state, rules), trials.long_name(state)
    to = f"Tier {state.tier + 1}"
    does = [
        _foe_words(terms),
        f"To hit with it is {terms.odds.words}.",
        "You fight alone, and nobody dies of it.",
        f"Beat {terms.foe} and you rise to {to}. The fight itself pays no XP and no loot.",
        f"If you fall, it is over. {_fall(state, rules.data)}",
        f"You can't run or leave. You can yield while {terms.foe} has more than "
        f"{rules.data.trial.near_percent} % of their HP: the same XP, but no Injury.",
    ]
    return {
        "text": f"Fight {terms.foe} to pass the {called}. The scene is then no longer a way to win it.",
        "stakes": _stakes(state, rules.data),
        "for": "",
        "against": "",
        "why": [],
        "about": card(f"A foe of {to}.", does),
    }


def before_step(state: GameState, data: GameData, step: str) -> dict[str, Any]:
    """The card before the player leaves or yields (D-233)."""
    called = trials.long_name(state)
    if step == "leave":
        text = f"Leave the {called}. It costs nothing, and the same one waits for you."
        return {"text": text, "stakes": "", "for": "", "against": ""}
    text = (
        f"Yield the {called}. {_loss(state, data).replace('you', 'You', 1)}, but you get no Injury. Nothing "
        "you did in it counts next time. You can try again after a full rest, once your bar is full."
    )
    return {"text": text, "stakes": "", "for": "", "against": ""}


def trial_row(state: GameState) -> dict[str, str]:
    """The button on the Story tab that opens it."""
    again = "Go back to" if state.trial is not None else "Face"
    return {"label": f"{again} the {trials.long_name(state)}", "odds": ""}


def trial_now(state: GameState, rules: Rules) -> dict[str, Any] | None:
    """A Trial that is on, for the page: where it stands, the fight if it is still open, and the ways out."""
    if not state.in_trial:
        return None
    data, ways = rules.data, []
    if trials.can_leave(state):
        terms = trial_fight.terms(state, rules)
        rule = _foe_words(terms)
        ways.append(
            {"id": "fight", "label": f"Fight {terms.foe}", "odds": f"{terms.odds.words} to hit", "rule": rule}
        )
        ways.append({"id": "leave", "label": f"Leave the {trials.long_name(state)}", "odds": "free"})
    if trials.can_yield(state, data):
        lost = trials.price(state, data)
        cost = f"costs {lost:,} XP" if lost else "costs no XP"
        ways.append({"id": "yield", "label": f"Yield the {trials.long_name(state)}", "odds": cost})
    return {"line": trials.standing(state, data), "ways": ways}


def after_trial(
    state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]
) -> dict[str, Any] | None:
    """The card below a Trial's scene: how it ended (D-223). None when these events hold no Trial."""
    ended = next((p for t, p in events if t == "trial_resolved"), None)
    if ended is None:
        return None
    called = trials.long_name(state)
    label = f"{called}: {'Yielded' if ended.get('yielded') else str(ended['result']).capitalize()}"
    if ended["result"] == "ascend":
        level = "" if ended.get("crossing") else f" You are Level {state.level}."
        return {"label": label, "say": f"You passed.{level}", **moment(state, data, events)}
    lost = next((p["amount"] for t, p in events if t == "xp_lost"), None)
    hurt = next((p for t, p in events if t == "injury_gained"), None)
    how = "You stopped it." if ended.get("yielded") else "You failed." if hurt else "You only just missed."
    said = [how, f"You lost {lost:,} XP." if lost is not None else ""]
    if hurt is not None:
        said.append(f"You have an Injury: -{hurt['amount']} {str(hurt['stat']).capitalize()}.")
    if ended.get("kept"):
        said.append(
            "What you won in the fight counts next time."
            if ended.get("fought")
            else "The step you passed counts next time."
        )
    full = "" if state.trial_ready else ", once your XP bar is full"
    said.append(f"You can try again after a full rest{full}.")
    return {"label": label, "title": f"You are still Tier {state.tier}", "say": " ".join(filter(None, said))}


def _at(state: GameState, tier: int) -> GameState:
    """The character as they are, on the first step of a Tier: only for reading what the rules allow there."""
    if state.unwritten:
        return state.model_copy(update={"renown_tier": tier})
    return state.model_copy(update={"level": (tier - 1) * LEVELS_A_TIER + 1})


def changes(state: GameState, data: GameData, tier: int) -> list[str]:
    """What rising to this Tier changes for this character, a line each. Only what the engine does."""
    was, now = _at(state, tier - 1), _at(state, tier)
    stat, easy = par(tier), Difficulty.ROUTINE
    more = base_chance(easy, stat, 0, tier, 0) - base_chance(easy, stat, 0, tier - 1, -1)
    top = max(STATS, key=lambda s: state.stats.get(s, 0))  # A tie takes the sheet's order.
    best = state.stats.get(top, 0)
    out = base_chance(easy, best, 0, tier, 0, True) - base_chance(easy, best, 0, tier - 1, -1, True)
    lines = [
        f"Your rolls in fights, against the same people and dangers, get {chances(more)}. Outside fights, "
        f"your {top.capitalize()} rolls get {out} more."
    ]
    if tier > 1:
        lines.append("Foes of a lower Tier than yours pay less XP.")
    rank_was, rank_now = (progression.skill_rank_cap(s, None) for s in (was, now))
    if rank_now > rank_was:
        lines.append(f"Your skills can reach rank {rank_now}, not {rank_was}.")
    if affinity.on(state):
        rules = data.affinity_rules
        cap_was, cap_now = (affinity.value_cap(s, rules) for s in (was, now))
        if cap_now > cap_was:
            lines.append(f"Your affinities can grow to {cap_now}, not {cap_was}.")
        awake_was, awake_now = (affinity.awake_cap(s, rules) for s in (was, now))
        if awake_now > awake_was:
            lines.append(f"You can have {awake_now} affinities awake, not {awake_was}.")
        epic_was, epic_now = (rare.slots(s, data, "epic") for s in (was, now))
        if epic_now > epic_was:
            lines.append(f"You can have {epic_now} Epic skills ready, not {epic_was}.")
    else:
        rank_was, rank_now = (progression.affinity_cap(s) for s in (was, now))
        if rank_now > rank_was:
            lines.append(f"Your affinities can reach rank {rank_now}, not {rank_was}.")
    if now.level == BRANCH_LEVEL:
        lines.append("You choose a branch of your main affinity. It makes one kind of its skills stronger.")
    held = every(state, data)
    grows = [
        t
        for t in held
        if tier in t.own.facets or (talents.next_facet(state, data, t) or "").startswith(f"At Tier {tier}:")
    ]
    if grows:
        names = " and ".join(t.label for t in grows) if len(held) > 1 else "Your Talent"
        lines.append(f"{names} {'gets' if len(grows) == 1 else 'get'} stronger.")
    return lines


def next_tier(state: GameState, data: GameData) -> list[str]:
    """The lines behind "What Tier 2 changes"."""
    if state.tier >= TOP:
        return ["No person can rise higher."]
    return [f"When you reach Tier {state.tier + 1}:", *changes(state, data, state.tier + 1)]


def risen(events: list[tuple[str, dict[str, Any]]]) -> bool:
    """Whether these events took the character into a new Tier."""
    return any(
        t == "crossed" or (t == "level_up" and p["level"] > 1 and p["level"] % LEVELS_A_TIER == 1)
        for t, p in events
    )


def moment(state: GameState, data: GameData, events: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """What the page's card adds to a level-up: how max HP grew, the skill to pick, the last bar, or on a new
    Tier what it changed."""
    grown = _grown(events)
    if risen(events):
        about: Card = card("Here is what is different now.", changes(state, data, state.tier))
        return {"title": f"You are Tier {state.tier}", "about": about, **grown}
    if not any(t == "level_up" for t, _ in events):
        return {}
    said = " ".join(filter(None, (_new_skill(state, events), last_bar(state))))
    return {**grown, **({"say": said} if said else {})}


def _grown(events: list[tuple[str, dict[str, Any]]]) -> dict[str, str]:
    """The card's max HP line, over every level these events hold. None for an event from before the game
    kept it (D-222)."""
    steps = [p["max_hp"] for t, p in events if t == "level_up" and p.get("max_hp")]
    return {"grown": f"Max HP {steps[0][0]} to {steps[-1][1]}."} if steps else {}


def _new_skill(state: GameState, events: list[tuple[str, dict[str, Any]]]) -> str:
    """What the card says while a skill that came with a level is still to pick (D-223)."""
    came = sum(1 for t, p in events if t == "skill_offered" and p["level"] and not p.get("taught"))
    if not came or not state.skill_offers:
        return ""
    return "This level brings a new skill for you to pick." if came == 1 else "You have new skills to pick."


def _new_skills(state: GameState, data: GameData) -> str:
    """Where new skills come from on the affinity rules, for the Skills help (D-256)."""
    if not state.level or not affinity.on(state):
        return ""
    done, of = big_deeds.progress(state, data)
    return (
        f" Every {of} big deeds, you pick a new Common skill. To do one, "
        f"{big_deeds.how(data.affinity_rules.skill_deeds)}. You have done {min(done, of)} of {of}. Other "
        "skills come from lessons in towns, full rests and skill shards."
    )


def skills_help(state: GameState, data: GameData) -> str:
    """The Skills help: what a rank gives and how a skill gains one."""
    easy = Difficulty.ROUTINE
    more = base_chance(easy, 0, 1, 1, 0) - base_chance(easy, 0, 0, 1, 0)
    days, cap = data.rewards.training.points_per_rank * 2, progression.skill_rank_cap(state, None)
    top = f" At [[tier|Tier]] {state.tier}, the highest is rank {cap}." if state.level else ""
    return (
        "What you have learned to do. A spell is a skill that belongs to an affinity, such as Water. "
        f"Each rank gives {chances(more)}. To raise a rank, train the skill when you spend a week (rank 2 "
        f"takes {days} days), or use a skill shard of the same skill and rarity.{top} "
        f"A spell's rank can't be higher than its affinity's.{_new_skills(state, data)}"
    )
