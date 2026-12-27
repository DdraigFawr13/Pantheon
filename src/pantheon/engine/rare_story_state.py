"""What the rare skills about people and the world keep in the save (MF4.S4, D-208), and how their events
change it. The rules are in `engine/rare_story.py`; `state.py` folds every `wonder_` event through here."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from pantheon.engine.state import GameState, Npc

PREFIX = "wonder_"


class Ice(BaseModel):
    """The one living thing or object Frozen Sleep holds."""

    what: str
    npc: str | None = None  # A known person's id; None for a thing or a stranger.
    hooks: list[int] = Field(default_factory=list)  # The threads that wait with it.
    day: int


class Errand(BaseModel):
    """What the character's shadow was sent to do."""

    task: str  # follow, listen or fetch.
    about: str
    back_at: int  # In minutes since the start of play.
    back_turn: int | None = None  # The turn it came back in.


class Lie(BaseModel):
    """What everyone in a place believes until the next dawn."""

    words: str
    place: str
    until: int  # In minutes since the start of play.
    heard: list[str] = Field(default_factory=list)  # Ids of known people who were there.


class Risen(BaseModel):
    """Someone dead who lives until the next dawn."""

    npc: str
    until: int


class Brew(BaseModel):
    """The one poison Perfect Poison has made (MF15.S4)."""

    does: str  # sleep, sickness or death.
    meant: str  # Whom or what it is meant for.
    at: int  # When it works, in minutes since the start of play.
    turn: int | None = None  # The turn its hour came in.


class Mask(BaseModel):
    """The one place that False Place makes look like another (MF15.S6)."""

    place: str
    looks: str
    until: int  # In minutes since the start of play.


class Castle(BaseModel):
    """What Castle Until Dawn has made (MF15.S7)."""

    where: str
    until: int  # In minutes since the start of play.


class Giant(BaseModel):
    """What Summon Colossus called, for its ten minutes (MF15.S8)."""

    task: str  # A key of `rare_story.COLOSSUS`.
    at: str
    until: int  # In minutes since the start of play.


class Beaten(BaseModel):
    """A foe of the last fight won: what a wound can be moved into, or a bottle can hold."""

    name: str
    tier: int
    threat: str
    person: bool
    creature: str | None = None
    kind: str | None = None
    affinity: str | None = None
    was: str | None = None  # Its threat before the character's plan weakened it (D-232).


class Wonders(BaseModel):
    ice: Ice | None = None
    errand: Errand | None = None
    lie: Lie | None = None
    risen: Risen | None = None
    raised: list[str] = Field(default_factory=list)  # Everyone who has had their one day.
    dead_since: int | None = None  # The day the world came to think the character dead.
    kin: str | None = None  # The id of the one person who is Blood Kin.
    bottle: Beaten | None = None
    freed: Beaten | None = None  # The bottled foe while it fights its one fight.
    brew: Brew | None = None
    mask: Mask | None = None
    castle: Castle | None = None
    colossus: Giant | None = None
    beaten: list[Beaten] = Field(default_factory=list)
    beaten_day: int = -1


def in_ice(state: GameState, npc: str) -> bool:
    return state.wonders.ice is not None and state.wonders.ice.npc == npc


def waits(state: GameState, hook_id: int) -> bool:
    """Whether this thread stands still with what is in the ice."""
    return state.wonders.ice is not None and hook_id in state.wonders.ice.hooks


def _person(state: GameState, npc: str) -> Npc:
    return next(n for n in state.npcs if n.id == npc)


def note_beaten(state: GameState) -> None:
    """The fight that is on has just been won: remember who lost it."""
    assert state.fight is not None
    state.wonders.beaten = [
        Beaten(
            name=f.name,
            tier=f.tier,
            threat=f.threat,
            person=f.creature is None,
            creature=state.creatures[f.creature].name if f.creature in state.creatures else f.creature,
            kind=f.kind,
            affinity=f.affinity,
            was=f.was,
        )
        for f in state.fight.foes
        if not f.extra and not f.swept and not state.in_story_rift  # Nothing of them leaves it (D-264).
    ]
    state.wonders.beaten_day = state.day


def fold(state: GameState, type_: str, p: dict[str, Any]) -> None:
    held = state.wonders
    match type_.removeprefix(PREFIX):
        case "iced":
            held.ice = Ice(**p["ice"])
        case "thawed":
            for hook in state.hooks:
                if held.ice is not None and hook.id in held.ice.hooks and hook.deadline_day:
                    hook.deadline_day += p["days"]
            held.ice = None
        case "rode":
            pass
        case "shadow_sent":
            held.errand = Errand(**p["errand"])
        case "shadow_back":
            assert held.errand is not None
            held.errand.back_turn = p["turn"]
        case "shadow_told":
            held.errand = None
        case "wound_moved":
            if (giver := p.get("from_npc")) is not None:
                person = _person(state, giver)
                person.hurt_until = None
                person.ailments = [a for a in person.ailments if a != p["what"]]
            if p.get("from_beast") and state.beast is not None:
                state.beast.hurt_until = None
            if (taker := p.get("to_npc")) is not None:
                person = _person(state, taker)
                person.ailments.append(p["what"])
                person.hurt_until = p["until"]
        case "played_dead":
            held.dead_since = p["day"]
        case "seen_alive":
            held.dead_since = None
        case "memory_taken":
            person = _person(state, p["npc"])
            person.taken.append(p["what"])
            if p.get("deed") is not None:
                del person.deeds[p["deed"]]
                person.trust, person.disposition = p["trust"], p["to"]
                person.betrayed = p["betrayed"]
        case "memory_known":
            _person(state, p["npc"]).taken = []
        case "kin_made":
            held.kin = p["npc"]
        case "kin_ended":
            held.kin = None
        case "kin_took":
            _person(state, p["npc"]).hurt_until = p["until"]
            ally = state.fight.ally if state.fight is not None else None
            if ally is not None and ally.npc == p["npc"]:
                ally.hits_left = 0
        case "risen":
            person = _person(state, p["npc"])
            person.dead, person.gone, person.hurt_until = True, False, None
            held.risen = Risen(npc=p["npc"], until=p["until"])
            held.raised.append(p["npc"])
        case "called_back":  # Call Them Back (MF7, D-216).
            person = _person(state, p["npc"])
            person.gone, person.hurt_until = False, p["until"]
        case "tired_out":
            state.exhausted = True
        case "laid_to_rest":
            _person(state, p["npc"]).gone = True
            held.risen = None
        case "lie_told":
            held.lie = Lie(**p["lie"])
        case "lie_known":
            held.lie = None
        case "poison_made":
            held.brew = Brew(**p["brew"])
        case "poison_works":
            assert held.brew is not None
            held.brew.turn = p["turn"]
        case "poison_told":
            held.brew = None
        case "place_masked":
            held.mask = Mask(**p["mask"])
        case "place_shown":
            held.mask = None
        case "castle_made":
            held.castle = Castle(**p["castle"])
        case "castle_gone":
            held.castle = None
        case "colossus_came":
            held.colossus = Giant(**p["colossus"])
        case "colossus_left":
            held.colossus = None
        case "bottled":
            held.bottle = Beaten(**p["foe"])
            held.beaten = [b for b in held.beaten if b.name != p["foe"]["name"]]
        case "bottle_broken":
            held.freed, held.bottle = held.bottle, None
        case "bottled_foe_left":
            held.freed = None
        case "miracle":
            if p["answer"] == "mend":
                state.strains, state.exhausted = {}, False
        case _:
            raise ValueError(f"unknown event type: {type_}")
