"""What people remember of the character, and how far they trust them (MF.S5, D-167).

Trust is the Standing with a notable person that canon describes (`world/power_tiers.md`, Standing), shown as
one of five words and never as a number. It moves when someone learns of a deed: the narrator names the deed
and its kind, and the engine sets its size. A person warms by one deed's worth a day at most; harm always
counts. After a betrayal nobody returns to Trusted until the character makes that betrayal right.
"""

from __future__ import annotations

import re

from pantheon.engine import rare_story_state
from pantheon.engine.state import (
    DISPOSITIONS,
    FULL_WARMTH,
    TRUST_FLOORS,
    GameState,
    Npc,
    disposition_of,
)
from pantheon.engine.timeline import Rejected, Simulation

SIZES = {
    "kindness": 5,
    "help": FULL_WARMTH,
    "amends": FULL_WARMTH,
    "slight": -5,
    "harm": -10,
    "betrayal": -30,
}
ASK_BONUS = {"hostile": -10, "wary": -5, "neutral": 0, "friendly": 5, "trusted": 10}
MAX_DEEDS_PER_TURN = 3
MAX_WORDS = 25
SHOWN = 3  # Deeds a person's entry shows before the rest fold away, on the page and in the prompt.
VISIT_GAP_DAYS = 7
BETRAYED_CAP = TRUST_FLOORS["trusted"] - 1
_DIGIT = re.compile(r"\d")


def find(state: GameState, name: str) -> Npc | None:
    """A person in the People list, by exact name ignoring case."""
    wanted = name.strip().casefold()
    return next((n for n in state.npcs if n.name.casefold() == wanted), None)


def known(state: GameState, name: str) -> Npc:
    person = find(state, name)
    if person is None:
        raise Rejected(f"{name} is not someone the character knows; introduce_npc them first")
    if person.gone:
        raise Rejected(out_of_reach(person))
    if rare_story_state.in_ice(state, person.id):
        raise Rejected(f"{person.name} is in the ice, and nothing reaches them until it thaws")
    return person


def out_of_reach(person: Npc) -> str:
    """Why nothing can be done with someone who is gone."""
    return {
        "goes": f"{person.name} has gone their own way for good",
        "dies": f"{person.name} is dead",
    }.get(person.fate, f"{person.name} is lost and cannot be reached")


def deed_text(text: str) -> str:
    """A deed as the player reads it: one short sentence that starts with You and holds no digit."""
    told = " ".join(text.split()).rstrip(".")
    if told.split(" ")[0] not in ("You", "Your") or len(told.split()) < 3:
        raise Rejected('tell the deed to the player, starting with You, such as "You handed over the sack"')
    if _DIGIT.search(told):
        raise Rejected("a deed has no digits; write it in words")
    if len(told.split()) > MAX_WORDS:
        raise Rejected(f"a deed is at most {MAX_WORDS} words")
    return f"{told}."


def check_deed(person: Npc, kind: str, text: str) -> None:
    if kind == "amends" and not person.betrayed:
        raise Rejected(f"{person.name} holds no betrayal to make right; use help or kindness")
    if any(d.text.casefold() == text.casefold() for d in person.deeds):
        raise Rejected(f"{person.name} already remembers that")


def remember(
    sim: Simulation,
    person: Npc,
    kind: str,
    text: str,
    touches: str = "",
    more: int = 0,
    beyond_day: bool = False,
) -> str:
    """Record a deed this person knows of and move their trust. Returns how they see the character now.
    `touches` is the companion's value the deed touched, in words, and `more` what that adds to its size, in
    the deed's own direction (MF.S6b). `beyond_day` leaves a day's one warming as it was (MF.S6d)."""
    size, day = SIZES[kind], sim.state.day
    size += more if size > 0 else -more
    betrayed = kind == "betrayal" or (person.betrayed and kind != "amends")
    trust = person.trust
    if size > 0:
        already = person.warm_today if person.warm_day == day and not beyond_day else 0
        top = max(trust, BETRAYED_CAP) if betrayed else 100
        trust = min(top, trust + max(0, size - already))
    else:
        trust = max(-100, trust + size)
    sim.emit(
        "deed_remembered",
        {
            "id": person.id,
            "npc": person.name,
            "kind": kind,
            "size": size,
            "text": text,
            "day": day,
            "turn": sim.turn,
            "delta": trust - person.trust,
            "trust": trust,
            "from": person.disposition,
            "to": disposition_of(trust),
            "betrayed": betrayed,
            **({"touches": touches} if touches else {}),
            **({"beyond_day": True} if beyond_day else {}),
        },
    )
    return disposition_of(trust)


def ask_bonus(state: GameState, name: str | None) -> list[tuple[str, int]]:
    """The bonus on a check that asks this person for something, as (label, amount); none when Neutral."""
    if name is None:
        return []
    person = known(state, name)
    amount = ASK_BONUS[person.disposition]
    return [(f"{person.name} is {person.disposition}", amount)] if amount else []


def check_persuade(state: GameState, person: Npc) -> None:
    """Refuse a persuading spell or gift that could not warm this person now, before anything is spent."""
    if person.trust >= TRUST_FLOORS["friendly"]:
        raise Rejected(f"{person.name} is already {person.disposition}; only deeds win more")
    if state.persuaded_on.get(person.id) == state.day:
        raise Rejected(f"{person.name} has been persuaded once today; each person once a day")
    if person.warm_day == state.day and person.warm_today:
        raise Rejected(f"{person.name} has already warmed to the character today; once a day each")


def persuade(sim: Simulation, person: Npc) -> str:
    """One step warmer, to Friendly at most. Returns the new word."""
    after = DISPOSITIONS[DISPOSITIONS.index(person.disposition) + 1]
    sim.emit(
        "disposition_changed", {"npc": person.name, "id": person.id, "from": person.disposition, "to": after}
    )
    return after


def fate_words(person: Npc) -> str:
    """Why they are out of reach, for the narrator; empty while they are not."""
    return {
        "lost": " Lost: left behind and never found.",
        "goes": " Gone their own way for good.",
        "dies": " Dead.",
    }.get(person.fate, "")


def person_line(person: Npc) -> str:
    """What the narrator reads of a person: how they see the character, and the deeds behind it."""
    line = f"{person.name}, {person.role}, Tier {person.tier}, {person.disposition}"
    if person.deeds:
        told = " ".join(f"({'warmer' if d.up else 'colder'}) {d.text}" for d in person.deeds[-SHOWN:][::-1])
        line += f"; remembers, newest first: {told}"
    line += fate_words(person)
    if person.dreamt_on is not None:
        line += (
            " The character once walked in their body for an hour (Borrow a Body); they recall it as a "
            "dream, and do not know."
        )
    if person.betrayed:
        line += " Holds a betrayal not made right."
    return line


# Promises: a hook the character gave their word on. Keeping it is a real help, breaking it a real harm.


def close_promise(sim: Simulation, hook_id: int, kept: bool, missed: bool = False) -> None:
    hook = next(h for h in sim.state.hooks if h.id == hook_id)
    person = find(sim.state, hook.who)
    if person is None or person.gone or not hook.promise:
        return
    end = "and kept your word" if kept else "and missed the day" if missed else "and did not"
    text = f"You promised to {hook.promise}, {end}."
    if hook.deal is not None:
        text = f"You made a deal to {hook.promise}, {end}."
    if not any(d.text.casefold() == text.casefold() for d in person.deeds):
        broken = "harm" if hook.deal is None else "betrayal"
        remember(sim, person, "help" if kept else broken, text)
    if hook.deal is not None and not kept:
        from pantheon.engine import legend_people  # Here: it imports us.

        legend_people.deal_broken(sim, hook)


def lapse_promises(sim: Simulation) -> None:
    """A promise left past its day is broken, and the person it was made to remembers."""
    for hook in list(sim.state.hooks):
        if rare_story_state.waits(sim.state, hook.id):  # Frozen Sleep: it waits with them (D-208).
            continue
        if hook.promise and hook.deadline_day and not hook.resolved and sim.state.day > hook.deadline_day:
            sim.emit("hook_closed", {"hook_id": hook.id, "reason": "past the day promised"})
            if sim.state.wonders.dead_since is None:  # Nobody blames the dead (False Death, D-208).
                close_promise(sim, hook.id, kept=False, missed=True)


# Visits: now and then someone acts on what they remember without being asked.


def visitor(state: GameState, skip: str | None = None) -> tuple[Npc, str] | None:
    """Who may act unasked now, and whether it is `help` or `trouble`; None while nobody may.

    One visit is open at a time and they start at least a week apart. The person must hold a deed from an
    earlier day that matches how they see the character. The strongest feeling comes first, and the last
    visitor only when nobody else would. `skip` is the rival, who has scenes of their own. The companion is
    already there, someone lost cannot come (MF.S6), and a person whose own story waits has that to bring.
    """
    visits = [h for h in state.hooks if h.visit]
    if state.wonders.dead_since is not None:  # Nobody visits the dead (False Death, D-208).
        return None
    if state.fight is not None or state.downed or any(not h.resolved for h in visits):
        return None
    if visits and state.day - (visits[-1].day or 0) < VISIT_GAP_DAYS:
        return None
    ready = [
        n
        for n in state.npcs
        if n.id != skip
        and not n.gone
        and not rare_story_state.in_ice(state, n.id)
        and not any(h.companion_step and not h.resolved and h.who == n.name for h in state.hooks)
        and (state.companion is None or n.id != state.companion.npc)
        and n.disposition != "neutral"
        and not any(g.person and g.name.casefold() == n.name.casefold() for g in state.grudges)
        and any(d.up == (n.trust > 0) and d.day < state.day for d in n.deeds)
    ]
    if not ready:
        return None
    last = visits[-1].who.casefold() if visits else ""
    person = min(ready, key=lambda n: (n.name.casefold() == last, -abs(n.trust), n.turn, n.id))
    return person, "help" if person.trust > 0 else "trouble"
