"""The Ascension Trial and the Unwritten's Crossing, as a scene in steps or as a fight (MF8.S10, D-233,
`docs/specs/played-trial.md`).

The player opens it (`begin`), and the narrator names who judges, what is asked and who can be fought
(`open_as`, or `filled` when it cannot). The first roll or the fight settles the way.

The scene: each approach the player picks is one Routine check a Tier up. Two passed steps of three pass the
Trial and two failed ones end it (`trial.yaml`). A step settles at its roll, before any prose.

The fight (`fight`): one elite foe a Tier up, alone. Beating it passes the Trial, and falling ends it at once
(`settle_fight`): a near miss with the foe at half its HP or less, a failure above that.

It can be left until its way is settled, and yielded while the next end could be a failure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pantheon.engine import (
    affinity,
    companion,
    gear,
    grudges,
    offers,
    rare_field,
    rare_story,
    rival,
    trust,
    written,
)
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.combat import injure_stat, leave_fight, start_fight
from pantheon.engine.progression import cross, evolution_options, level_up
from pantheon.engine.state import STATS, GameState, TrialFoe
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import RARITIES, GameData

MAX_WORDS = 25  # For the Witness, the place and what is asked, each.
LEAST_ACTIONS, MOST_ACTIONS = 2, 3
ASKS = "to show that you can stand at the next Tier"
CHAMPION = TrialFoe(name="the champion")  # Who is fought when the narrator named nobody (NAR-07).
# While a Trial is on, the only narrator calls that neither roll, rest, travel, pay nor pass real time.
OPEN_TOOLS = frozenset(
    {
        "request_check",
        "suggest_actions",
        "register_hook",
        "introduce_npc",
        "introduce_location",
        "remember_deed",
        "adjust_standing",
        "set_flag",
        "advance_time",
        "summarize_scene",
        "summarize_chapter",
    }
)
# And while it is fought: moves, and what a skill does on top of one, but no step.
FIGHT_TOOLS = (OPEN_TOOLS - {"request_check"}) | {"fight_move", "cast", "weapon_in_hand"}
# What else a check can be for: a step of a Trial is for the Trial alone.
_OTHER_PURPOSES = (
    "plan",
    "without_plan",
    "added",
    "job",
    "vow",
    "grudge",
    "study",
    "follows",
    "asks",
    "uses",
    "overcome",
    "find_companion",
    "trial_hook",
)
_IN_PLAIN_WORDS = {
    "vigor": "Meet it with your strength and your staying power",
    "agility": "Meet it with quick feet and quick hands",
    "intellect": "Think it through and find how it works",
    "resolve": "Hold on and do not give way",
    "presence": "Face them and speak for yourself",
}
_COUNT = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
_DIGIT = re.compile(r"\d")


def name(state: GameState) -> str:
    return "Crossing" if state.unwritten else "Trial"


def long_name(state: GameState) -> str:
    return "Crossing" if state.unwritten else "Ascension Trial"


def count(n: int) -> str:
    return _COUNT.get(n, str(n))


# Opening, leaving and yielding: the player's own commands.


def check_trial(state: GameState, data: GameData) -> None:
    """Refuse a Trial that can't be faced now."""
    if state.fight is not None:
        raise Rejected(f"a {name(state)} cannot start in a fight")
    if state.in_trial:
        raise Rejected(f"the {name(state)} is on already")
    if state.trial_recovery:
        raise Rejected("the character must recover before trying again")
    if not state.trial_ready:
        raise Rejected(f"no {long_name(state)} is due")
    if not (state.unwritten or affinity.on(state) or data.class_of(state.class_id)):
        raise Rejected("a character needs a class to attempt a Trial")


def begin(sim: Simulation) -> None:
    """The player goes ahead: one they left goes on as it was, a new one waits for its Witness."""
    check_trial(sim.state, sim.rules.data)
    if (left := sim.state.trial) is not None:
        named = {"foe": CHAMPION.model_dump()} if left.foe is None else {}
        sim.emit("trial_opened", {"again": True, **named})
    else:
        sim.trial_opens = True


def _said(what: str, text: str) -> str:
    told = " ".join(text.split()).rstrip(".")
    if not told:
        raise Rejected(f"say the {what}")
    if len(told.split()) > MAX_WORDS:
        raise Rejected(f"keep the {what} to {MAX_WORDS} words")
    if _DIGIT.search(told):
        raise Rejected(f"write the {what} without digits; the engine owns the numbers")
    return told


def _named_foe(sim: Simulation, foe: TrialFoe) -> TrialFoe:
    """The one foe of the fight way, held to what any fight's foes are."""
    state, data = sim.state, sim.rules.data
    named = foe.model_copy(update={"name": _said("foe", foe.name)})
    if foe.creature is not None:
        named.creature = _said("foe's creature", foe.creature)
    if foe.affinity is not None and foe.affinity not in (known := data.affinities.all_named()):
        raise Rejected(f"a foe's affinity must be one of {list(known)}")
    rival.protect(state, data, [named.name])
    rare_story.check_fight(sim, [named.name])
    if named.creature is None:
        grudges.protect(state, [named.name])
        companion.protect(state, [named.name])
        written.protect(state, data, [named.name])
    return named


def open_as(sim: Simulation, witness: str, kind: str, place: str, asks: str, foe: TrialFoe) -> dict[str, Any]:
    """Who judges, where, what they ask, and who can be fought for it. It stands for the whole try, and the
    Witness until one is won."""
    state = sim.state
    if not sim.trial_opens:
        raise Rejected("no Trial is opening now")
    if state.unwritten and kind != "people":
        raise Rejected("people judge a Crossing, never a god, a Sovereign or a rift: witness_kind is people")
    if not state.unwritten and kind == "people":
        raise Rejected("a god, a Sovereign or the rift itself judges a Trial, never people")
    who = _said("witness", witness)
    gods = [g.name for g in sim.rules.data.gods]
    if kind == "god" and not any(re.search(rf"\b{re.escape(g)}\b", who, re.I) for g in gods):
        raise Rejected(f"name the god who judges: {', '.join(gods)}")
    same = state.trial_witness
    if same is not None and (same.name.casefold(), same.kind) != (who.casefold(), kind):
        raise Rejected(f"the same Witness judges again: {same.name}, witness_kind {same.kind}")
    sim.emit(
        "trial_opened",
        {
            "witness": same.name if same is not None else who,
            "witness_kind": kind,
            "place": _said("place", place),
            "asks": _said("asks", asks),
            "foe": _named_foe(sim, foe).model_dump(),
            "kept": state.trial_kept,
        },
    )
    sim.trial_opens = False
    return {"open": True, "standing": standing(state, sim.rules.data)}


def _here(state: GameState, data: GameData) -> str:
    place = data.regions.place_of(state.place or "")
    met = next((p.name for p in state.locations if p.id == state.place), None)
    region = next((r.name for r in data.regions.regions if r.id == state.region), "")
    return (place.name if place is not None else met) or region or "where you stand"


def filled(state: GameState, data: GameData) -> dict[str, Any]:
    """What the engine opens it with when the narrator cannot (NAR-07)."""
    same = state.trial_witness
    if same is not None:
        witness, kind = same.name, str(same.kind)
    elif state.unwritten:
        witness, kind = "the people who came to watch", "people"
    else:
        witness, kind = "the rift itself", "rift"
    place = _DIGIT.sub("", " ".join(_here(state, data).split()[:MAX_WORDS]))
    foe = {"name": CHAMPION.name, "person": True}
    return {"witness": witness, "witness_kind": kind, "place": place, "asks": ASKS, "foe": foe}


def can_leave(state: GameState) -> bool:
    """Leaving is free, and open only until the first roll or the fight. So is the fight itself."""
    return state.trial is not None and state.in_trial and not state.trial.way


def can_yield(state: GameState, data: GameData) -> bool:
    """Only while the next end could be a Breaking: a step failed and none passed in this try, or in the fight
    while its foe is above half its HP."""
    if state.fight is not None and state.fight.trial:
        return state.fight.trial_left > data.trial.near_percent
    run = state.trial
    return run is not None and state.in_trial and run.failed > 0 and run.won_now == 0


def leave(sim: Simulation) -> None:
    if not sim.state.in_trial:
        raise Rejected(f"no {name(sim.state)} is on")
    if not can_leave(sim.state):
        begun = "the fight is on" if sim.state.in_trial_fight else "the first roll is made"
        raise Rejected(f"{begun}, so the {name(sim.state)} can't be left any more")
    sim.emit("trial_left", {"turn": sim.turn})


def give_in(sim: Simulation) -> None:
    """Yield: a Setback's price with no Injury, and nothing counts next time."""
    if not sim.state.in_trial:
        raise Rejected(f"no {name(sim.state)} is on")
    if not can_yield(sim.state, sim.rules.data):
        if sim.state.in_trial_fight:
            raise Rejected("the foe is at half its HP or less, so a fall costs no more than yielding")
        raise Rejected("yielding is open only after a failed step, with none passed in this try")
    if sim.state.in_trial_fight:
        leave_fight(sim, "the character yielded")
    _end(sim, "setback", yielded=True)


# The fight way.


def foe_of(state: GameState) -> TrialFoe:
    """Who the Trial that is on can be fought against."""
    return (state.trial.foe if state.trial is not None else None) or CHAMPION


def fight(sim: Simulation) -> None:
    """The player takes the fight way: it opens at once, and nothing else can settle the Trial any more."""
    state, rules = sim.state, sim.rules.data.trial
    if not state.in_trial:
        raise Rejected(f"no {name(state)} is on")
    if state.in_trial_fight:
        raise Rejected("the fight is on already")
    if not can_leave(state):
        raise Rejected(f"the first roll is made, so this {name(state)} is no fight any more")
    assert state.trial is not None
    foe, left = foe_of(state), rules.kept_foe_percent if state.trial.kept else 100
    sim.emit("trial_fight", {"foe": foe.name})
    start_fight(
        sim,
        [(foe.name, state.tier + 1, rules.foe_threat)],
        affinities=[foe.affinity],
        creatures=[foe.creature],
        trial=left,
    )
    rare_field.under_the_sky(sim, indoors=False)


def settle_fight(sim: Simulation) -> str | None:
    """After a move of its fight: how the Trial ended with it, or None while the fight goes on. A fall ends it
    at once, and so does anything of the character's own that stops the fight without a win."""
    state = sim.state
    if state.trial is None or state.trial.way != "fight" or not state.in_trial:
        return None
    if state.fight is not None:
        if not state.downed:
            return None
        leave_fight(sim, "the character fell")
    result = next((p["result"] for t, p in reversed(sim.events) if t == "fight_ended"), None)
    near = state.trial.foe_left <= sim.rules.data.trial.near_percent
    return _end(sim, "ascend" if result == "trial" else "setback" if near else "breaking")


# Help: one thing of the character's own can back each step, each once a Trial.


@dataclass(frozen=True, slots=True)
class Help:
    kind: str
    id: str
    name: str  # As the player reads it beside the modifier.

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.id}"

    def called(self, words: str) -> bool:
        return words.strip().casefold() in (self.id.casefold(), self.name.casefold())


def helps(state: GameState, data: GameData) -> list[Help]:
    """Everything that could back a step, used or not, but the plan the player may type."""
    found = [
        Help("person", n.id, n.name)
        for n in state.npcs
        if not n.away and n.disposition in ("friendly", "trusted") and _reached(state, n.name)
    ]
    sworn = [o for o in data.oaths if o.id in state.oaths and o.id not in state.breached]
    found += [Help("oath", o.id, o.name) for o in sworn]
    found += [Help("title", t.id, t.name) for t in data.titles if t.id in state.titles]
    found += [Help("vow", v.words, v.words) for v in state.vows_kept if v.words]
    worn = [item for i in state.equipped.values() if (item := data.item_of(i)) is not None]
    good = RARITIES.index("uncommon")
    found += [Help("item", i.id, gear.called(state, i)) for i in worn if RARITIES.index(i.rarity) >= good]
    return found


def _reached(state: GameState, person: str) -> bool:
    try:
        trust.known(state, person)
    except Rejected:
        return False
    return True


def unused(state: GameState, data: GameData) -> list[Help]:
    spent = state.trial.helped if state.trial is not None else []
    return [h for h in helps(state, data) if h.key not in spent]


def _help_of(state: GameState, data: GameData, args: Any) -> Help | None:
    """The help a step names, if it exists and is not spent."""
    if args.helped_by is None:
        return None
    kind, words = args.helped_by.kind, args.helped_by.name
    if kind == "plan":
        found: Help | None = Help("plan", "", " ".join(words.split()))
    else:
        found = next((h for h in helps(state, data) if h.kind == kind and h.called(words)), None)
    if found is None:
        raise Rejected(f"the character has no {kind} called {words!r} that can help")
    if state.trial is not None and found.key in state.trial.helped:
        what = "a plan" if kind == "plan" else found.name
        raise Rejected(f"{what} has helped once in this Trial already")
    return found


def help_bonus(state: GameState, data: GameData, args: Any) -> list[tuple[str, int]]:
    found = _help_of(state, data, args)
    return [(found.name, data.trial.help)] if found is not None else []


def check_plan(state: GameState, said: str, args: Any) -> None:
    """A plan is the player's own: a piece of the move they typed, beyond the approach they were offered."""
    if args.helped_by is None or args.helped_by.kind != "plan":
        return
    words, typed = offers.plain(args.helped_by.name), "" if said.startswith("[") else offers.plain(said)
    for action in state.suggested:
        if offers.says(action.label, said):
            typed = typed.removeprefix(offers.plain(action.label)).strip()
    if len(words.split()) < 2 or f" {words} " not in f" {typed} ":
        raise Rejected("a plan that helps is a piece of the player's own typed move, word for word")
    if len(words.split()) > offers.MAX_SAID_WORDS:
        raise Rejected(f"name the plan in at most {offers.MAX_SAID_WORDS} of the player's words")


# A step: the check, the modifier beside it and what its roll settles.


def check_step(state: GameState, data: GameData, args: Any) -> None:
    """Refuse a check that does not go with where the Trial stands. Every plain check passes here."""
    if not args.trial:
        if args.helped_by is not None:
            raise Rejected("helped_by is only for a step of a Trial; leave it out")
        if state.in_trial and not state.in_trial_fight:
            raise Rejected(f"a {name(state)} is on, so a check is a step of it: set trial")
        return
    if state.trial is None or state.trial.away:
        raise Rejected("no Trial is on, so no check takes trial")
    if sent := [f for f in _OTHER_PURPOSES if getattr(args, f)]:
        raise Rejected(f"a step of a Trial goes with no {', '.join(sent)}")
    if args.grave:
        raise Rejected("a Trial can be tried again, so a step of it is never grave")
    if args.difficulty is not Difficulty.ROUTINE or args.challenge_tier != state.tier + 1:
        raise Rejected(f"a step of a Trial is routine at challenge_tier {state.tier + 1}")
    if args.stat == state.trial.last_stat:
        raise Rejected(
            f"the last step was on {args.stat}, so this one needs another stat, and a skill with it"
        )


def settle(sim: Simulation, args: Any, checked: dict[str, Any]) -> dict[str, Any]:
    """What a step's roll does, at once: nothing else in the turn may hang on it, so no harm, XP or reroll
    can cite it."""
    data = sim.rules.data
    found = _help_of(sim.state, data, args)
    passed = Outcome(checked["outcome"]) is not Outcome.FAILURE
    del sim.checks[checked["check_id"]]
    sim.emit(
        "trial_step",
        {
            "check_id": checked["check_id"],
            "stat": args.stat,
            "help": found.key if found is not None else None,
            "passed": passed,
        },
    )
    run = sim.state.trial
    assert run is not None
    said = f"This step is {'passed' if passed else 'failed'}."
    if run.passed >= data.trial.passes:
        return {**checked, "summary": f"{said} {_end(sim, 'ascend')}"}
    if run.failed >= data.trial.fails:
        return {**checked, "summary": f"{said} {_end(sim, 'setback' if run.won_now else 'breaking')}"}
    return {**checked, "summary": f"{said} {standing(sim.state, data)}"}


def price(state: GameState, data: GameData) -> int:
    """The XP any end but a pass costs: a share of the level's bar, never more than is held."""
    return min(state.xp, state.xp_bar * data.trial.xp_percent // 100)


def _end(sim: Simulation, result: str, yielded: bool = False) -> str:
    """How it ends, and the words for the narrator."""
    state, crossing, called = sim.state, sim.state.unwritten, long_name(sim.state)
    fought = state.trial is not None and state.trial.way == "fight"
    kept = result == "setback" and not yielded
    lost = 0
    if result != "ascend":
        what = "yielding" if yielded else f"a {result.capitalize()}"
        if lost := price(state, sim.rules.data):
            sim.emit("xp_lost", {"amount": lost, "reason": f"{what} in the {called}"})
    if result == "breaking":
        stat = sim.rng.choose_distinct("world", STATS, 1)[0]
        injure_stat(sim, stat, f"a Breaking in the {called}")
    due = False
    if result == "ascend" and crossing:
        cross(sim)
    elif result == "ascend":
        level_up(sim)
        due = bool(evolution_options(state, sim.rules.data))
    sim.emit(
        "trial_resolved",
        {
            "result": result,
            "evolution_due": due,
            "kept": kept,
            **({"yielded": True, "turn": sim.turn} if yielded else {}),
            **({"crossing": True} if crossing else {}),
            **({"fought": True} if fought else {}),
            **({"stands": True} if state.downed else {}),  # No Trial kills.
        },
    )
    if result == "ascend":
        level = "" if crossing else f" and Level {state.level}"
        return f"The {called} is over and passed: the character rises to Tier {state.tier}{level}."
    cost = f"{lost} XP lost" if lost else "no XP lost"
    if result == "breaking":
        hurt = next(p for t, p in reversed(sim.events) if t == "injury_gained")
        cost += f", and an Injury to {hurt['stat'].capitalize()}"
    end = "a narrow miss (a Setback)" if result == "setback" else "a failure (a Breaking)"
    stays = f"The character stays in Tier {state.tier}"
    won = "what they won in the fight" if fought else "the step they passed"
    next_time = f", and {won} counts next time" if kept else ""
    return f"The {called} is over, {end}: {cost}. {stays}{next_time}."


# The words: where it stands, for the player and the narrator alike.


def standing(state: GameState, data: GameData) -> str:
    """The one line above the scene's end (D-233); empty while no Trial is on."""
    run, rules = state.trial, data.trial
    if run is None or run.away:
        return ""
    if state.in_trial_fight:
        assert state.fight is not None
        foe = state.fight.foes[0].name
        if can_yield(state, data):
            return f"Your {name(state)}: beat {foe} to win it. If you fall now, you get an Injury."
        near = f"{foe} is at half HP or less, so if you fall now, you get no Injury and start ahead next time"
        return f"Your {name(state)}: beat {foe} to win it. {near}."
    to_win, to_lose = rules.passes - run.passed, rules.fails - run.failed
    if not run.passed and not run.failed:
        where = f"pass {count(rules.passes)} steps of {count(rules.steps)} to win it."
        return f"Your {name(state)}: {where}"
    if run.passed:
        steps = f"{run.passed} step{'s' if run.passed > 1 else ''} passed"
        steps += " last time" if run.kept and not run.won_now else ""
        steps += f", {run.failed} failed" if run.failed else ""
    else:
        steps = f"{run.failed} step{'s' if run.failed > 1 else ''} failed"
    if to_win == 1:
        rest = "One more passed step wins it."
    elif to_lose == 1:
        rest = f"Pass the next {count(to_win)} to win it."
    else:
        rest = f"{count(to_win).capitalize()} more passed steps win it."
    return f"Your {name(state)}: {steps}. {rest}"


def material(state: GameState, data: GameData) -> str:
    """The character's own history, for a new Trial to be made from."""
    lines = []
    if (same := state.trial_witness) is not None:
        lines.append(f"The same Witness judges again: {same.name} (witness_kind {same.kind})")
    if state.trial_kept:
        lines.append(
            "They only just missed last time, and that counts now; the scene, what is asked and the foe "
            "are new"
        )
    if (oath := next((o for o in data.oaths if o.id == state.main_oath), None)) is not None:
        god = next((g.name for g in data.gods if g.id == oath.god), oath.god)
        lines.append(f"Main Oath: {oath.name}, sworn to {god}")
    by_kind: dict[str, list[str]] = {}
    for found in helps(state, data):
        by_kind.setdefault(found.kind, []).append(found.name)
    for kind, told in (("person", "People who like them"), ("title", "Titles"), ("vow", "Vows they kept")):
        if kind in by_kind:
            lines.append(f"{told}: {', '.join(by_kind[kind][-4:])}")
    threads = [h for h in state.hooks if not (h.resolved or h.past or h.written or h.deal or h.hunt)][:3]
    lines += [f"Open thread: {h.shown or h.description}" for h in threads]
    if state.flaw:
        lines.append(f"Flaw: {state.flaw}")
    if (cls := data.class_of(state.class_id)) is not None:
        lines.append(f"Class: {cls.name}")
    elif state.affinities:
        lines.append(f"Affinities: {', '.join(data.affinities.label(a) for a in state.affinities)}")
    lines.append(f"They are at: {_here(state, data)}")
    return "\n".join(f"- {line.rstrip('.')}." for line in lines)


def due_lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """What the narrator's material says of a Trial that is on, or was left or yielded since last turn."""
    if state.trial_news is not None and state.trial_news.turn == turn:
        if state.trial_news.what == "left":
            return [
                f"The player has just walked away from their {name(state)} before it began. Nothing was "
                "lost, and the same Witness waits. Tell in a line how they leave, then go on with their move."
            ]
        return [
            f"The player has just yielded their {name(state)}: they stopped it themselves, unhurt, and stay "
            "in their Tier. Tell in a line how it ends, then go on with their move."
        ]
    run = state.trial
    if run is None or run.away:
        return []
    if state.in_trial_fight:
        return [
            f"A {name(state)} is on, and it is fought. Witness: {run.witness}. Place: {run.place}. What is "
            f"asked: {run.asks}.",
            f"{standing(state, data)} The character is alone in this fight. Nobody dies of it: a fall ends "
            "the fight and the Trial at once, and the engine says how.",
        ]
    ready = ", ".join(f"{h.name} ({h.kind})" for h in unused(state, data))
    not_again = f" The last step was on {run.last_stat}, so no approach uses it now." if run.last_stat else ""
    foe = f"{foe_of(state).name} stands ready, if the player fights instead. " if can_leave(state) else ""
    return [
        f"A {name(state)} is on. Witness: {run.witness}. Place: {run.place}. What is asked: {run.asks}.",
        standing(state, data) + not_again,
        f"{foe}Every step is a request_check with trial: routine, challenge_tier {state.tier + 1}. One of "
        f"these may back a step (helped_by), each once: {ready or 'nothing of theirs'}.",
    ]


# The approaches a scene ends on.


def check_offers(state: GameState, actions: list[Any]) -> None:
    """While it is on, the scene ends on two or three approaches, each a step on a stat of its own."""
    if not LEAST_ACTIONS <= len(actions) <= MOST_ACTIONS:
        raise Rejected(f"a {name(state)} is on: offer {LEAST_ACTIONS} or {MOST_ACTIONS} approaches")
    if any(a.check is None or not a.check.trial for a in actions):
        raise Rejected("each approach is a step: give it a check with trial")
    if any(a.breaks or a.leads_to for a in actions):
        raise Rejected("an approach in a Trial takes no breaks and no leads_to")
    if any(a.check.helped_by is not None and a.check.helped_by.kind == "plan" for a in actions):
        raise Rejected("a plan is the player's own to type; no approach you offer has one")
    if len({a.check.stat for a in actions}) < len(actions):
        raise Rejected("give each approach a stat of its own; a spell always rolls its affinity's")


def ensure(sim: Simulation) -> bool:
    """With no approaches from the narrator, the engine offers the character's best stats in plain words."""
    state = sim.state
    if not state.in_trial or state.in_trial_fight:
        return False
    assert state.trial is not None
    stats = [s for s in STATS if s != state.trial.last_stat]
    best = sorted(stats, key=lambda s: -state.stats.get(s, 0))[:MOST_ACTIONS]
    actions = [
        {
            "label": _IN_PLAIN_WORDS[stat],
            "tag": stat,
            "check": {
                "stat": stat,
                "difficulty": Difficulty.ROUTINE.value,
                "challenge_tier": state.tier + 1,
                "stakes": f"this step of the {long_name(state)}",
                "trial": True,
            },
        }
        for stat in best
    ]
    sim.emit("actions_suggested", {"actions": actions})
    return True


def offer_lines(state: GameState) -> str:
    """The engine's own approaches as text, each with the mark where its modifier goes."""
    rows = [f"- {a.label} <<ODDS {n}>>" for n, a in enumerate(state.suggested, 1)]
    return "\n".join(["What you could try next:", *rows])
