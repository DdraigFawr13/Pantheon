"""One companion: who comes along, how they fight, and why they leave (MF.S6, D-170).

The engine rolls everything they do on its own `companion` stream, so a fight with nobody along rolls exactly
as before. How they see the character is `Npc.trust` (`engine/trust.py`); there is no second score. What they
care about makes a deed count more, and each carries a story from `world/companions/`, which the owner must
not read before it is played: the page and the Ledger never show its words.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, NamedTuple

from pantheon.engine import grudges, past, trust
from pantheon.engine.calendar import day_and_month
from pantheon.engine.checks import Difficulty, Outcome
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import Ally, EventRecord, Foe, GameState, Hook, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import CompanionAct, Companions, CompanionStory, CompanionStyle, GameData

SOURCE = "companion"  # On `foe_hit` and `effect_applied`: the companion did it.
MAX_TIERS_ABOVE = 1  # Nobody further above the character follows them.
_CHANCE_MIN, _CHANCE_MAX = 5, 95
_WEAKEST_FIRST = ("minion", "standard")


def _rules(data: GameData) -> Companions:
    if data.companions is None:
        raise Rejected("nobody can join in this build")
    return data.companions


def style_of(data: GameData, style: str) -> CompanionStyle:
    found = next((s for name, s in _rules(data).styles.items() if name == style), None)
    if found is None:
        raise Rejected(f"style must be one of {sorted(_rules(data).styles)}")
    return found


def _act_of(data: GameData, style: str, act: str) -> CompanionAct:
    rule = next((a for name, a in style_of(data, style).acts.items() if name == act), None)
    if rule is None:
        raise Rejected(f"{style_of(data, style).label} can {', '.join(style_of(data, style).acts)}")
    return rule


def _person(state: GameState, npc: str) -> Npc:
    return next(n for n in state.npcs if n.id == npc)


def with_you(state: GameState) -> Npc | None:
    """The companion, wherever they are; None when nobody has joined."""
    return _person(state, state.companion.npc) if state.companion is not None else None


def _hurt(state: GameState, person: Npc) -> bool:
    return person.hurt_until is not None and state.day < person.hurt_until


# Joining: the narrator may offer, and only the player says yes.


def _check_offer(sim: Simulation, person: Npc) -> None:
    """Everything that keeps this person from joining now. Read again when the player answers."""
    state, data = sim.state, sim.rules.data
    if state.companion is not None:
        raise Rejected("someone is already with the character; one companion at a time")
    if state.fight is not None or state.downed:
        raise Rejected("nobody joins in a fight or while the character is Downed")
    if data.rival is not None and person.id == data.rival.id:
        raise Rejected(f"{person.name} is the rival and walks their own road")
    past.refuse_joining(state, person)
    if person.role.strip().lower().startswith("vessel"):
        raise Rejected(f"{person.name} speaks for a god and cannot be a companion")
    if person.betrayed:
        raise Rejected(f"{person.name} holds a betrayal not made right")
    if grudges.held_by(state, person.name) is not None:
        raise Rejected(f"{person.name} holds a grudge that is not settled")
    if person.disposition not in ("friendly", "trusted"):
        raise Rejected(f"{person.name} is {person.disposition}; only someone Friendly or Trusted comes along")
    if person.tier > state.tier + MAX_TIERS_ABOVE:
        raise Rejected(f"{person.name} is too far above the character to follow them")


def _values(sim: Simulation, person: Npc, cares: str | None, cannot_stand: str | None) -> dict[str, str]:
    """The person's two values: the ones they already have, else the narrator's."""
    if person.cares:
        return {"cares": person.cares, "cannot_stand": person.cannot_stand}
    if not cares or not cannot_stand:
        raise Rejected(
            f"say what {person.name} cares about and what they can't stand: cares and cannot_stand"
        )
    return {"cares": cares, "cannot_stand": cannot_stand}


def offer(
    sim: Simulation, name: str, style: str, cares: str | None = None, cannot_stand: str | None = None
) -> dict[str, Any]:
    state, person = sim.state, trust.known(sim.state, name)
    if person is with_you(state) and not person.cares:  # They joined before companions had values.
        values = _values(sim, person, cares, cannot_stand)
        sim.emit("companion_values", {"npc": person.id, "name": person.name, **values})
        return {"npc": person.name, "note": "Their values are recorded."}
    label = style_of(sim.rules.data, style).label
    if state.companion_offer is not None:
        raise Rejected("an offer to come along is already open")
    if state.offered_on or state.clash is not None:
        raise Rejected("an Oath waits for the player's answer first")
    _check_offer(sim, person)
    asked = [sim.checks[check] for check, npc in sim.asked.items() if npc == person.id]
    if person.disposition == "friendly" and all(o is Outcome.FAILURE for o in asked):
        raise Rejected(
            f"{person.name} is Friendly, so they come only after a request_check this turn with asks naming "
            "them that did not fail"
        )
    values = _values(sim, person, cares, cannot_stand)
    sim.emit(
        "companion_offered",
        {"npc": person.id, "name": person.name, "style": style, "label": label, "turn": sim.turn, **values},
    )
    return {"npc": person.name, "note": "The game asks the player; never answer for them."}


def answer(sim: Simulation, yes: bool) -> str:
    """The player's own yes or no. Returns the line the narrator is told."""
    waiting = sim.state.companion_offer
    if waiting is None:
        raise Rejected("nobody is waiting to come along")
    person = _person(sim.state, waiting.npc)
    if not yes:
        sim.emit("companion_declined", {"npc": person.id, "name": person.name, "reason": "refused"})
        return f"[I tell {person.name} not to come along. Narrate the moment.]"
    _check_offer(sim, person)
    label = style_of(sim.rules.data, waiting.style).label
    sim.emit(
        "companion_joined",
        {
            "npc": person.id,
            "name": person.name,
            "style": waiting.style,
            "label": label,
            "since_day": sim.state.day,
        },
    )
    return f"[{person.name} comes along with me. Narrate the moment.]"


def offer_choices(state: GameState, data: GameData) -> list[tuple[str, str, str]]:
    """The open offer as the player's choices: (id, label, terms)."""
    waiting = state.companion_offer
    if waiting is None:
        return []
    person, style = _person(state, waiting.npc), style_of(data, waiting.style)
    terms = (
        f"In a fight: {style.label}, {style.hits} hits, {style.fights}. Fights grow to match. "
        "The offer lapses after your next turn."
    )
    return [
        ("companion:yes", f"Travel with {person.name}", terms),
        ("companion:no", f"Go on without {person.name}", "No harm done. They may offer again."),
    ]


# In a fight.


def fighter(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The companion as a new fight takes them in, or None when nobody fit is there."""
    person, held = with_you(state), state.companion
    if person is None or held is None or held.search_until is not None or _hurt(state, person):
        return None
    style = style_of(data, held.style)
    return {
        "npc": person.id,
        "name": person.name,
        "style": held.style,
        "tier": max(person.tier, state.tier),
        "trusted": person.disposition == "trusted",
        "hits_left": style.hits,
        "act": next(iter(style.acts)),
        **({"bond": True} if person.story is not None and person.story.bond else {}),
    }


def protect(state: GameState, people: Sequence[str]) -> None:
    """Nobody fights the person at their side as a foe, whatever the story says (D-170)."""
    person = with_you(state)
    if person is not None and person.name.casefold() in [name.strip().casefold() for name in people]:
        raise Rejected(f"{person.name} is the character's companion and never fights against them")


def one_more(threats: Sequence[str], room: int) -> int | None:
    """Which foe a fight with a companion has one more of: the last of the weakest. None when one more does
    not fit, because the foe stands alone, all are elite or the fight is full; then each is tougher."""
    if len(threats) < 2 or room < 1:
        return None
    for threat in _WEAKEST_FIRST:
        if threat in threats:
            return len(threats) - 1 - list(reversed(threats)).index(threat)
    return None


def another(name: str) -> str:
    bare = name.strip()
    for article in ("the ", "a ", "an "):
        if bare.lower().startswith(article):
            bare = bare[len(article) :]
    return f"Another {bare}"


def check_order(sim: Simulation, act: str) -> Ally:
    fight = sim.state.fight
    if fight is None or fight.ally is None:
        raise Rejected("no companion is in a fight")
    if not fight.ally.hits_left:
        raise Rejected(f"{fight.ally.name} is down")
    _act_of(sim.rules.data, fight.ally.style, act)
    return fight.ally


def order(sim: Simulation, act: str) -> None:
    """The player tells them what to do. It costs nothing and lasts until changed or the fight ends."""
    ally = check_order(sim, act)
    if act != ally.act:
        sim.emit("companion_ordered", {"npc": ally.npc, "name": ally.name, "act": act})


def draw(sim: Simulation, hitters: Sequence[Foe]) -> tuple[list[Foe], list[str]]:
    """Each foe about to land a blow may strike the companion instead. Returns those foes and the words."""
    fight, drawn, words = sim.state.fight, [], []
    ally = fight.ally if fight is not None else None
    if ally is None:
        return [], []
    rules = _rules(sim.rules.data)
    chance = _act_of(sim.rules.data, ally.style, ally.act).draw
    for foe in hitters if chance else ():
        if not ally.hits_left or sim.rng.roll("companion", 100) > chance:
            continue
        hits = min(ally.hits_left, rules.heavy_blow_hits if foe.intent == "heavy" else 1)
        left = ally.hits_left - hits
        sim.emit(
            "companion_hit", {"name": ally.name, "foe": foe.id, "by": foe.name, "hits": hits, "left": left}
        )
        drawn.append(foe)
        words.append(
            f"{foe.name}'s blow lands on {ally.name} instead, "
            + (f"who has {left} hit{'s' if left > 1 else ''} left." if left else "who goes down, hurt.")
        )
        if not left:
            _get_hurt(sim, ally.npc, ally.name)
    return drawn, words


def _get_hurt(sim: Simulation, npc: str, name: str) -> None:
    until = sim.state.day + _rules(sim.rules.data).hurt_days
    sim.emit("companion_hurt", {"npc": npc, "name": name, "until": until})


def hit_chance(data: GameData, tier: int, trusted: bool, act: CompanionAct, foe: Foe) -> int:
    rules = _rules(data)
    chance = act.hit + (tier - foe.tier) * rules.tier_step + (rules.trusted_bonus if trusted else 0)
    return max(_CHANCE_MIN, min(_CHANCE_MAX, chance))


def act(sim: Simulation, target: str | None) -> None:
    """The companion's own part of the exchange, after the foes' blows: a heal, then a strike at the player's
    target if it still stands, else at the first foe. A foe they fell is not the player's (`dropped`)."""
    state, fight = sim.state, sim.state.fight
    if fight is None or fight.ally is None or not fight.ally.hits_left:
        return
    ally = fight.ally
    rule = _act_of(sim.rules.data, ally.style, ally.act)
    if rule.heal and state.wounds and not state.downed:
        amount = min(state.wounds, math.ceil(state.max_hp * rule.heal / 100))
        sim.emit(
            "effect_applied",
            {
                "kind": "heal",
                "amount": amount,
                "source": SOURCE,
                "by": ally.name,
                "reason": f"{ally.name} tends you",
            },
        )
    foe = next((f for f in fight.standing if f.id == target), next(iter(fight.standing), None))
    if foe is None or not rule.hit:
        return
    hit = sim.rng.roll("companion", 100) <= hit_chance(sim.rules.data, ally.tier, ally.trusted, rule, foe)
    bonded = not hit and ally.bond
    if bonded:  # Once a fight, their first miss hits instead (MF.S6b).
        sim.emit("companion_bond", {"npc": ally.npc, "name": ally.name})
    if hit or bonded:
        sim.emit(
            "foe_hit",
            {
                "foe": foe.id,
                "name": foe.name,
                "hits": 1,
                "source": SOURCE,
                "tag": ally.name,
                **({"bond": True} if bonded else {}),
            },
        )


class Helped(NamedTuple):
    words: list[str]
    healed: int


def told(events: Sequence[EventRecord], hp: int) -> Helped:
    """What the companion did in these events, for the summary. `hp` is the HP before their heal."""
    words, healed = [], 0
    for type_, payload in events:
        if payload.get("source") != SOURCE:
            continue
        if type_ == "effect_applied":
            healed += payload["amount"]
            words.append(f"{payload['by']} tends the character for {payload['amount']} HP, to {hp + healed}.")
        elif type_ == "foe_hit":
            saved = ", a blow that looked sure to miss" if payload.get("bond") else ""
            words.append(f"{payload['tag']} lands a hit on {payload['name']}{saved}.")
    return Helped(words, healed)


def fight_over(sim: Simulation, result: str) -> None:
    """Called just before a fight ends: someone down when the character fled or died is left behind."""
    fight = sim.state.fight
    ally = fight.ally if fight is not None else None
    if ally is None or ally.hits_left or result not in ("fled", "reckoning"):
        return
    until = sim.state.day + _rules(sim.rules.data).search_days
    sim.emit("companion_left_behind", {"npc": ally.npc, "name": ally.name, "until": until})


# Left behind, opinions, and parting.


def check_search(sim: Simulation, difficulty: Difficulty, challenge_tier: int) -> None:
    """A check that looks for a companion left behind: Hard at the character's own tier, once a day."""
    held, person = sim.state.companion, with_you(sim.state)
    if held is None or person is None or held.search_until is None:
        raise Rejected("no companion has been left behind")
    if sim.state.day > held.search_until:
        raise Rejected(f"too late: {person.name} is lost")
    if held.searched_on == sim.state.day or sim.search_check is not None:
        raise Rejected(f"the character has looked for {person.name} today; once a day")
    if difficulty is not Difficulty.HARD or challenge_tier != sim.state.tier:
        raise Rejected(f"looking for {person.name} is hard at challenge_tier {sim.state.tier}")


def search_words(sim: Simulation, outcome: Outcome) -> str:
    person = with_you(sim.state)
    assert person is not None
    if outcome is Outcome.FAILURE:
        return f"{person.name} is not found today."
    return f"{person.name} is found: alive, hurt, and with the character again."


def _part(sim: Simulation, person: Npc, reason: str) -> None:
    waiting = open_step(sim.state, person)
    if waiting is not None:  # Their story waits; it opens again if they come back.
        sim.emit("hook_closed", {"hook_id": waiting.id, "reason": f"{person.name} left"})
    sim.emit("companion_parted", {"npc": person.id, "name": person.name, "reason": reason})


def part(sim: Simulation) -> str:
    """The player parts ways, or gives up looking for someone left behind, which loses them."""
    held, person = sim.state.companion, with_you(sim.state)
    if held is None or person is None:
        raise Rejected("nobody is with the character")
    if sim.state.fight is not None:
        raise Rejected("nobody leaves in the middle of a fight")
    if held.search_until is not None:
        _part(sim, person, "lost")
        return f"[I give up looking for {person.name}. Narrate the moment.]"
    _part(sim, person, "choice")
    return f"[I part ways with {person.name}. Narrate the parting.]"


def settle(sim: Simulation, story: bool = True) -> None:
    """Before a commit: an old offer lapses, a search is counted, and the companion acts on what they think.
    `story` is False for a player command, which is no turn."""
    state = sim.state
    if state.dead:
        return
    _let_down(sim)
    waiting = state.companion_offer
    if story and waiting is not None and waiting.turn < sim.turn:
        name = _person(state, waiting.npc).name
        sim.emit("companion_declined", {"npc": waiting.npc, "name": name, "reason": "lapsed"})
    held, person = state.companion, with_you(state)
    if held is None or person is None:
        return
    if sim.search_check is not None:  # Read here, so a reroll of the check has already counted.
        check_id, day = sim.search_check
        found = sim.checks[check_id] is not Outcome.FAILURE
        sim.search_check = None
        sim.emit("companion_searched", {"npc": person.id, "name": person.name, "day": day, "found": found})
        if found:
            _get_hurt(sim, person.id, person.name)
    if held.search_until is not None:
        if state.day > held.search_until:
            _part(sim, person, "lost")
        return
    if person.betrayed:
        _part(sim, person, "betrayal")
    elif state.fight is None and person.disposition in ("wary", "hostile"):
        _part(sim, person, "trust")
    elif story:
        _warn(sim, person, held.warned)
        _story_goes_on(sim, person, held.since_day)


def _warn(sim: Simulation, person: Npc, stage: str) -> None:
    """Each time their word falls to Neutral, the narrator's next turn holds one warning."""
    following = {"": "due", "due": "told"}.get(stage, stage) if person.disposition == "neutral" else ""
    if following != stage:
        sim.emit("companion_warned", {"npc": person.id, "name": person.name, "stage": following})


# What they care about, and their own story (MF.S6b).


def touched(sim: Simulation, person: Npc, kind: str, touches: str | None) -> tuple[str, int]:
    """The value a deed touches, in words, and what that adds to its size; nothing when it touches none."""
    if touches is None:
        return "", 0
    held, rules = sim.state.companion, _rules(sim.rules.data)
    if held is None or held.npc != person.id or held.search_until is not None or not person.cares:
        raise Rejected(
            f"touches is only for the companion while they are with the character, not for {person.name} now"
        )
    warm = trust.SIZES[kind] > 0
    if warm != (touches == "cares"):
        raise Rejected(
            "a kindness, help or amends can touch what they care about, and a slight, harm or betrayal what "
            "they can't stand; leave touches out"
        )
    return _value_words(sim.rules.data, person)[0 if warm else 1], rules.value_bonus


def _value_words(data: GameData, person: Npc) -> tuple[str, str]:
    values = _rules(data).values
    cares = next((words for i, words in values.cares.items() if i == person.cares), "")
    return cares, next((words for i, words in values.cannot_stand.items() if i == person.cannot_stand), "")


def open_step(state: GameState, person: Npc) -> Hook | None:
    """The step of their story that waits on the character now."""
    return next(
        (h for h in state.hooks if h.companion_step and not h.resolved and h.who == person.name), None
    )


def _tale(data: GameData, person: Npc) -> CompanionStory | None:
    """The written story they carry; None before one is dealt, or if canon no longer holds it."""
    if person.story is None:
        return None
    return next((s for s in data.companion_stories if s.id == person.story.id), None)


def _deal(sim: Simulation, person: Npc, style: str) -> CompanionStory | None:
    """A story nobody in this run was dealt: one that fits how they fight and most of what they value."""
    dealt = {n.story.id for n in sim.state.npcs if n.story is not None}
    free = [s for s in sim.rules.data.companion_stories if s.id not in dealt and style in s.styles]
    if not free:
        return None

    def fit(story: CompanionStory) -> int:
        return (person.cares in story.values) + (person.cannot_stand in story.values)

    best = [s for s in free if fit(s) == max(map(fit, free))]
    return best[sim.rng.roll("companion", len(best)) - 1]


def _story_goes_on(sim: Simulation, person: Npc, since_day: int) -> None:
    """After a few days together their story is dealt; each step then waits its days, the last for trust."""
    state, rules = sim.state, _rules(sim.rules.data)
    if state.fight is not None or state.downed or not person.cares or state.companion is None:
        return
    if state.day - since_day < rules.story_after_days:
        return
    if person.story is None:
        dealt = _deal(sim, person, state.companion.style)
        if dealt is None:
            return
        sim.emit("companion_story_dealt", {"npc": person.id, "name": person.name, "story": dealt.id})
    story, tale = person.story, _tale(sim.rules.data, person)
    if story is None or tale is None or open_step(state, person) is not None:
        return
    step = len(story.ended) + 1
    if step > len(tale.steps) or (step == len(tale.steps) and person.disposition != "trusted"):
        return
    if story.closed_on is not None and state.day - story.closed_on < rules.step_gap_days:
        return
    add_engine_hook(  # Words the player may read: the step's own words stay in `lines`.
        sim,
        f"{person.name} has something of their own to settle",
        "when a scene has room for it",
        "",
        who=person.name,
        wants="Has something of their own on their mind.",
        day=state.day,
        companion_step=step,
    )


_LET_DOWN = (
    "You let {name} down the first time their own trouble came up.",
    "You let {name} down halfway through a trouble of their own.",
    "You let {name} down at the end, when it mattered most to them.",
)


def check_step(sim: Simulation, hook: Hook, kept: bool | None) -> None:
    """Refuse to close a step of a companion's story before anything is recorded."""
    held = sim.state.companion
    if kept is None:
        raise Rejected(f"hook {hook.id} is {hook.who}'s own story; say with kept whether it ended well")
    if held is not None and held.search_until is not None:
        raise Rejected(f"{hook.who} has been left behind; their story waits until they are found")
    if sim.state.fight is not None:
        raise Rejected(f"{hook.who}'s story does not end in the middle of a fight")


def close_step(sim: Simulation, hook: Hook, kept: bool) -> None:
    """Count a step the story settled; `settle` counts what a bad end does to their trust."""
    person = trust.known(sim.state, hook.who)
    step = hook.companion_step or 1
    sim.emit(
        "companion_step_closed",
        {"npc": person.id, "name": person.name, "step": step, "kept": kept, "day": sim.state.day},
    )


def _let_down(sim: Simulation) -> None:
    """A step that ended badly this turn is a slight, unless the turn holds a cold deed of theirs already.
    Read at the commit, so the narrator's own deed may come before or after the step's end."""
    for type_, payload in list(sim.events):
        if type_ != "companion_step_closed" or payload["kept"]:
            continue
        person = _person(sim.state, payload["npc"])
        if any(t == "deed_remembered" and p["id"] == person.id and p["size"] < 0 for t, p in sim.events):
            continue
        trust.remember(sim, person, "slight", _LET_DOWN[payload["step"] - 1].format(name=person.name))


def unfinished(state: GameState, hook: Hook) -> bool:
    """A step of a story that closed only because they parted: nothing was settled."""
    person = trust.find(state, hook.who) if hook.companion_step else None
    if person is None or person.story is None or not hook.companion_step:
        return False
    return hook.companion_step > len(person.story.ended)


def _story_lines(state: GameState, data: GameData, person: Npc) -> list[str]:
    """The open step, for the narrator alone."""
    waiting, tale = open_step(state, person), _tale(data, person)
    if waiting is None or waiting.companion_step is None or tale is None or person.story is None:
        return []
    name, step = person.name, tale.steps[waiting.companion_step - 1]
    before = "".join(
        f" Before this ({'ended well' if well else 'ended badly'}): {past.hook.format(name=name)}"
        for past, well in zip(tale.steps, person.story.ended, strict=False)
    )
    return [
        f"{name}'s own story, step {waiting.companion_step} of {len(tale.steps)}, hook {waiting.id}. Bring "
        "it into play when a scene has room, bending small details to who they are; the player sees only "
        f"what the prose shows. {step.hook.format(name=name)} It ends well if: {step.way.format(name=name)} "
        "Never tell the player that. Once the character's choices have settled it, resolve_hook with kept."
        + before
    ]


# What the narrator and the page read.


def _shape(state: GameState, person: Npc) -> str:
    held = state.companion
    if held is not None and held.search_until is not None:
        return f"left behind, hurt; can be found until {day_and_month(held.search_until)}"
    if _hurt(state, person):
        assert person.hurt_until is not None
        return f"hurt, back in the fight on {day_and_month(person.hurt_until)}"
    return "fit to fight"


def lines(state: GameState, data: GameData) -> list[str]:
    """The narrator's due material about the companion."""
    out = []
    if state.companion_offer is not None:
        name = _person(state, state.companion_offer.npc).name
        out.append(
            f"{name} has offered to come along, and the game asks the player: never answer it in prose or in "
            "suggest_actions."
        )
    held, person = state.companion, with_you(state)
    if held is None or person is None:
        return out
    if held.search_until is not None:
        return [
            *out,
            f"Left behind: {person.name}, {_shape(state, person)}, then lost for good. When the character "
            "looks for them, request_check with find_companion true, hard, at the character's tier, once a "
            "day. Nothing else finds them.",
        ]
    out.append(
        f"With you: {person.name}, {person.disposition}, {style_of(data, held.style).label}, "
        f"{_shape(state, person)}. They are present and see what the character does."
    )
    cares, cannot_stand = _value_words(data, person)
    if cares:
        out.append(
            f"{person.name} cares about {cares}, and can't stand {cannot_stand}: their opinions come from "
            "this. A deed that touches one takes touches in remember_deed."
        )
    else:
        out.append(
            f"What {person.name} cares about is not recorded: call offer_companion for them once, with cares "
            "and cannot_stand. It only records them."
        )
    if state.fight is None:
        out += _story_lines(state, data, person)
    if held.warned == "due":
        out.append(
            f"{person.name} is no longer sure of the character: this scene, have them say so once, plainly, "
            "with what they hold against them, and that they may leave."
        )
    ally = state.fight.ally if state.fight is not None else None
    if ally is not None:
        does = _act_of(data, ally.style, ally.act).next
        out.append(
            f"In the fight {ally.name} "
            + (f"{does}; {ally.hits_left} hits left." if ally.hits_left else "is down.")
        )
    return out


def fight_card(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The companion's row on the fight screen: hits left, their next act and the player's orders."""
    ally = state.fight.ally if state.fight is not None else None
    if ally is None:
        return None
    style = style_of(data, ally.style)
    left = ally.hits_left
    return {
        "name": ally.name,
        "style": f"{style.label.split(' ', 1)[1]} · with you",
        "hits_left": left,
        "state": f"{left} hit{'' if left == 1 else 's'} left" if left else "down",
        "next": style.acts[ally.act].next if left else "",  # type: ignore[index]
        "orders": [
            {"id": name, "label": rule.button, "next": rule.next, "on": name == ally.act}
            for name, rule in style.acts.items()
        ]
        if left and not state.downed
        else [],
    }


def person_card(state: GameState, data: GameData, person: Npc) -> list[list[str]] | None:
    """What a companion's entry in the People list adds; None for everyone else."""
    held = state.companion
    if held is None or held.npc != person.id:
        return None
    style = style_of(data, held.style)
    shape = _shape(state, person)
    rows = [["Fights as", f"{style.label}: {style.fights}"], ["Shape", shape[:1].upper() + shape[1:]]]
    cares, cannot_stand = _value_words(data, person)
    if cares:
        rows += [["Cares about", cares], ["Can't stand", cannot_stand]]
    if person.story is not None and person.story.bond:
        rows.append(["Bond", "Once a fight, their first miss hits instead"])
    return rows
