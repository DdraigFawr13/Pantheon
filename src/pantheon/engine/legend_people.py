"""Legendary Talents about people and beasts (docs/specs/legendary-talents.md MF3.S2.4, D-207).

`deal` strikes a deal the other side cannot break, `truth` trades one honest answer for another, `befriend`
brings a foe that gave in to the character's next fight, and `beast_bond` entitles anyone to a bonded beast
(`engine/beasts.py`), one that guards.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from pantheon.engine import talents, trust
from pantheon.engine.calendar import day_and_month
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import Fight, Foe, GameState, Hook, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Talent

# The tools only a holder is offered, and the Talent each belongs to: `turn_tools` has no game data.
TOOLS = {"make_deal": "unbreakable_deal", "ask_truth": "a_truth_for_a_truth"}
_TRUTHS_SHOWN = 5
_DIGIT = re.compile(r"\d")


def shut_tools(state: GameState) -> frozenset[str]:
    """The tools of a Talent this character does not hold."""
    return frozenset(tool for tool, talent in TOOLS.items() if state.talent != talent)


def fits(state: GameState, data: GameData, chosen: Talent) -> bool:
    """Chosen by a Beast is not for someone a beast bonds with anyway, nor for someone whose class, still to
    be picked, may bring one."""
    if chosen.kind != "beast_bond":
        return True
    from pantheon.engine import affinity, beasts  # Here: beasts imports us.

    if state.class_id is None and not affinity.on(state) and not state.unwritten:
        return False
    return data.companions is not None and not beasts.entitled(state, data)


def _plain(words: str, what: str) -> str:
    told = " ".join(words.split()).rstrip(".")
    if not told:
        raise Rejected(f"say {what}")
    if _DIGIT.search(told):
        raise Rejected(f"no digits in {what}; write them in words")
    return told


def _quiet(state: GameState) -> None:
    if state.fight is not None or state.downed:
        raise Rejected("not in a fight or while the character is Downed")


# Unbreakable Deal --------------------------------------------------------------------------------------------


def deal_ready_on(state: GameState, data: GameData) -> int:
    """The first day another deal can be struck: a week after the last, or once the silence ends."""
    last = state.deal_day
    again = last + int(talents.params(state, data)["days"]) if last is not None else 0
    return max(again, state.deal_silent_until)


def make_deal(sim: Simulation, npc: str, theirs: str, yours: str, days: int | None) -> dict[str, Any]:
    """Both sides become threads: theirs can only be closed as done, and breaking the character's own is a
    betrayal."""
    state, data = sim.state, sim.rules.data
    if talents.kind(state, data) != "deal":
        raise Rejected("no Talent of the character's makes a deal unbreakable")
    _quiet(state)
    ready = deal_ready_on(state, data)
    if state.day < ready:
        raise Rejected(f"{talents.label(state, data)} is silent until {day_and_month(ready)}")
    person = trust.known(state, npc)
    if person.role.strip().lower().startswith("vessel"):
        raise Rejected(f"{person.name} speaks for a god, and a god's word is an Oath, not a deal")
    theirs = _plain(theirs, "what they will do")
    yours = _plain(yours, "what the character will do")
    name = talents.label(state, data)
    deal = len(state.hooks) + 1
    add_engine_hook(
        sim,
        f"By a deal nobody can break, {person.name} will {theirs}",
        "as the deal says",
        name,
        known=f"By your deal, {person.name} will {theirs}",
        deal=deal,
    )
    mine = add_engine_hook(
        sim,
        f"By their deal, the character owes {person.name} this: {yours}",
        "as the deal says",
        name,
        known=f"By your deal with {person.name}, you will {yours}",
        who=person.name,
        wants=f"Holds you to your deal: {yours}.",
        promise=yours,
        day=state.day,
        deal=deal,
        **({"deadline_day": state.day + days} if days else {}),
    )
    sim.emit("deal_struck", {"npc": person.id, "name": person.name, "deal": deal, "day": state.day})
    return {"npc": person.name, "their_side": deal, "character_side": mine}


def their_side(hook: Hook) -> bool:
    """Whether this thread is what the other person owes by an unbreakable deal."""
    return hook.deal is not None and hook.deal == hook.id


def _partner(state: GameState, hook: Hook) -> Npc | None:
    """The other person in a deal, from either of its two threads."""
    who = next((h.who for h in state.hooks if h.deal == hook.deal and h.who), "")
    return trust.find(state, who)


def deal_broken(sim: Simulation, hook: Hook) -> None:
    """The character broke their side: the Talent goes silent and the other person is free."""
    state = sim.state
    chosen = talents.talent(state, sim.rules.data)
    if chosen is not None and chosen.kind == "deal":
        until = state.day + int(talents.params(state, sim.rules.data)["silent"])
        name = talents.label(state, sim.rules.data)
        sim.emit("deal_silenced", {"until": until, "name": name})
    for other in [h for h in state.hooks if h.deal == hook.deal and their_side(h) and not h.resolved]:
        sim.emit("hook_closed", {"hook_id": other.id, "reason": "the character broke the deal"})


def _deal_lines(state: GameState, data: GameData) -> list[str]:
    lines = []
    for hook in state.hooks:
        person = _partner(state, hook) if hook.deal is not None and not hook.resolved else None
        if person is None:
            continue
        if their_side(hook):
            lines.append(
                f"- Hook {hook.id}, unbreakable deal: {hook.description}. They do exactly that and no more, "
                "whatever they feel or anyone does to stop them. Once it is done, resolve_hook."
            )
        else:
            by = f", by {day_and_month(hook.deadline_day)}" if hook.deadline_day else ""
            lines.append(
                f"- Hook {hook.id}, unbreakable deal: {hook.description}{by}. resolve_hook with kept once it "
                "is settled; broken, it is a betrayal."
            )
    if talents.kind(state, data) == "deal" and state.fight is None:
        ready, name = deal_ready_on(state, data), talents.label(state, data)
        if state.day < ready:
            lines.append(f"{name} is silent until {day_and_month(ready)}: a deal now is an ordinary one.")
        else:
            lines.append(
                f"{name} is ready: when the player calls on it and a known person has agreed to a deal, "
                "make_deal with both sides. It binds what was agreed and never makes anyone agree."
            )
    return lines


# A Truth for a Truth -----------------------------------------------------------------------------------------


def truths_left(state: GameState, data: GameData) -> int:
    if talents.kind(state, data) != "truth":
        return 0
    used = state.truths_asked if state.truth_day == state.day else 0
    return max(0, int(talents.params(state, data)["uses"]) - used)


def ask_truth(
    sim: Simulation, npc: str, question: str, answered: bool, answer: str, asks: str
) -> dict[str, Any]:
    """Someone answered the character's question truly, or said they will not, and may ask one back."""
    state, data = sim.state, sim.rules.data
    if talents.kind(state, data) != "truth":
        raise Rejected("no Talent of the character's draws out a truth")
    _quiet(state)
    if not truths_left(state, data):
        raise Rejected(f"{talents.label(state, data)} has been used today")
    person = trust.known(state, npc)
    question = _plain(question, "what the character asked")
    if answered:
        answer = _plain(answer, "the true answer")
    elif answer.strip():
        raise Rejected("someone who will not answer gives no answer; leave answer out")
    asks = _plain(asks, "what they ask back") if asks.strip() else ""
    sim.emit(
        "truth_told",
        {
            "npc": person.id,
            "name": person.name,
            "question": question,
            "answer": answer if answered else "",
            "asks": asks,
            "day": state.day,
            "turn": sim.turn,
        },
    )
    note = "The player answers their question; never write that answer." if asks else ""
    return {"npc": person.name, "answered": answered, **({"note": note} if note else {})}


def _truth_lines(state: GameState, data: GameData) -> list[str]:
    lines = []
    if state.truths:
        lines.append("Truths told to the character. They hold: never contradict one.")
        lines += [f"- {t.name}, asked {t.question}: {t.answer}." for t in state.truths[-_TRUTHS_SHOWN:]]
    if (back := state.truth_owed) is not None:
        lines.append(
            f"{back.name} asked in return: {back.question}. The character may answer or say they will not, "
            "and cannot lie: words the story shows to be false will not leave their mouth. Never answer for "
            "the player."
        )
    if truths_left(state, data) and state.fight is None:
        lines.append(
            f"{talents.label(state, data)} is ready: when the player calls on it to ask a known person a "
            "question, that person answers truly or says they will not, and cannot lie. If the true answer "
            "is a secret, or about the gods, the Ledger or how the world was made and not told to you here, "
            "they will not say. Then they may ask one question back. Record it with ask_truth."
        )
    return lines


# Foes Become Friends -----------------------------------------------------------------------------------------


def _befriend(sim: Simulation, name: str) -> None:
    sim.emit("friend_made", {"name": name, "talent": talents.label(sim.state, sim.rules.data)})


def fight_ending(sim: Simulation, result: str = "") -> None:
    """Just before a fight ends: the last foe in it that gave in will stand with the character in the next.
    The one more foe a companion brings counts for nothing here either (D-170)."""
    state = sim.state
    if state.fight is None or result == "reckoning" or talents.kind(state, sim.rules.data) != "befriend":
        return
    spared = [f for f in state.fight.foes if f.settled and not f.extra]
    if spared:
        _befriend(sim, spared[-1].name)


def talked_round(sim: Simulation, name: str) -> None:
    """A foe with a grudge was talked round without a fight."""
    if talents.kind(sim.state, sim.rules.data) == "befriend":
        _befriend(sim, name)


def started(sim: Simulation) -> None:
    """A fight has begun: the foe who became a friend steps in, unless they are who it is against."""
    state, data = sim.state, sim.rules.data
    if state.friend is None or state.fight is None:
        return
    name, against = state.friend, {f.name.casefold() for f in state.fight.foes if f.creature is None}
    if talents.kind(state, data) != "befriend" or name.casefold() in against:
        sim.emit("friend_lost", {"name": name})
        return
    sim.emit("friend_joined", {"name": name, "blows": int(talents.params(state, data)["blows"])})


def step_in(
    sim: Simulation, strikers: Sequence[Foe], reaches: dict[str, int], block: int
) -> tuple[dict[str, int], list[str]]:
    """The friend takes its share of each blow that gets past the guard, in fight order, until it has met
    its number. Returns what each blow still costs, in percent, and the words."""
    fight = sim.state.fight
    if fight is None or fight.friend is None:
        return reaches, []
    share = int(talents.params(sim.state, sim.rules.data)["percent"])
    left, words = dict(reaches), []
    for foe in strikers:
        if not fight.friend_blows:
            break
        if reaches[foe.id] * (100 - block) // 100 <= 0:
            continue
        left[foe.id] = reaches[foe.id] * (100 - share) // 100
        sim.emit("friend_took", {"name": fight.friend, "foe": foe.id, "by": foe.name})
        gone = "" if fight.friend_blows else ", then goes its way"
        words.append(f"{fight.friend} takes {_part(share)} of {foe.name}'s blow{gone}.")
    return left, words


def _part(percent: int) -> str:
    return "half" if percent == 50 else f"{percent} percent"


def _friend_lines(state: GameState) -> list[str]:
    fight = state.fight
    if fight is not None and fight.friend is not None:
        if not fight.friend_blows:
            return []
        return [
            f"{fight.friend}, a foe the character spared, stands with them in this fight and takes part of "
            "the next blows that get through. It strikes nobody and leaves after that."
        ]
    if state.friend is None or fight is not None:
        return []
    return [
        f"{state.friend}, a foe the character spared, will stand with them in their next fight. Until then "
        "it keeps out of the scene."
    ]


# Chosen by a Beast -------------------------------------------------------------------------------------------


def beast_way(state: GameState, data: GameData) -> str | None:
    """How the beast a `beast_bond` Talent brings fights; None without the Talent."""
    if talents.kind(state, data) != "beast_bond":
        return None
    return str(talents.params(state, data)["way"])


# What the sheet, the page and the narrator read --------------------------------------------------------------


def now(state: GameState, data: GameData) -> str:
    """What the Talent is doing at this moment, after its rule on the sheet."""
    match talents.kind(state, data):
        case "deal":
            ready = deal_ready_on(state, data)
            return " Ready." if state.day >= ready else f" Silent until {day_and_month(ready)}."
        case "truth":
            return " Ready." if truths_left(state, data) else " Used today."
        case "befriend":
            fight: Fight | None = state.fight
            if fight is not None and fight.friend is not None and fight.friend_blows:
                return f" With you now: {fight.friend}."
            return f" In your next fight: {state.friend}." if state.friend else ""
    return ""


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material for these Talents."""
    return [*_deal_lines(state, data), *_truth_lines(state, data), *_friend_lines(state)]


def settle(sim: Simulation) -> None:
    """Before a commit: a question asked back is open for one turn, and nobody who is gone still owes."""
    state = sim.state
    if state.truth_owed is not None and state.truth_owed.turn < sim.turn:
        sim.emit("truth_closed", {"name": state.truth_owed.name})
    for hook in [h for h in state.hooks if their_side(h) and not h.resolved]:
        person = _partner(state, hook)
        if person is not None and person.gone:
            sim.emit("hook_closed", {"hook_id": hook.id, "reason": trust.out_of_reach(person)})
