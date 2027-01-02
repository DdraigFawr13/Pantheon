"""Narrator tools (ENG-02, architecture section 6). Each one validates, rolls, then emits events.

This is the thin slice's set (D-029). The narrator names a kind; the engine sets the size (ENG-09).
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from functools import cache
from typing import Annotated, Any, Literal, Self, cast

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)
from pydantic_core import ErrorDetails

from pantheon.engine import (
    adapted_talents,
    affinity,
    allies,
    ally_parts,
    answers,
    arcs,
    beasts,
    bestiary,
    big_deeds,
    casting,
    clever_moves,
    companion,
    danger,
    day_away,
    deeds,
    effects,
    equipment,
    fight_tricks,
    first_names,
    gear,
    grudges,
    home,
    improve,
    in_hand,
    jobs,
    lasting,
    lead_foe,
    legend_fights,
    legend_people,
    legend_rolls,
    lessons,
    limits,
    loop_foes,
    magic,
    mix_talents,
    new_talents,
    offers,
    outside_feats,
    own,
    own_story,
    own_talents,
    pace,
    past,
    people_skill,
    people_trait,
    professions,
    rare_field,
    rare_finds,
    rare_foes,
    rare_story,
    rare_use,
    rifts,
    rival,
    settle,
    skill_growth,
    stories,
    story_foes,
    story_loop,
    talent_days,
    talent_growth,
    talent_moves,
    talent_ways,
    talents,
    talents_on_talents,
    threads,
    travel,
    trials,
    trust,
    vows,
    way_out,
    weapon_magic,
    weapon_words,
    whereabouts,
    written,
)
from pantheon.engine.calendar import (
    MINUTES_PER_DAY,
    REST_MINUTES,
    SEASON_DAYS,
    SHORT_REST_MINUTES,
    clock_value,
    close_bounty,
    counted_days,
    date_of,
    night_minutes,
    pass_time,
)
from pantheon.engine.checks import (
    Approach,
    CheckOdds,
    CheckRequest,
    CheckResult,
    Difficulty,
    Outcome,
    OvercomeClaim,
    OvercomeKind,
    check_odds,
    in_steps,
    outcome_for,
    par,
    plan_steps,
    resolve_check,
    risk_band,
)
from pantheon.engine.combat import (
    come_back,
    foe_of,
    further_targets,
    hear_orders,
    injure,
    land_long,
    landed_words,
    move_terms,
    resolve_exchange,
    scouted,
    start_fight,
)
from pantheon.engine.due import parse_due
from pantheon.engine.fight_tricks import FightTrick, LeftBehind, check_left, take_left
from pantheon.engine.hooks import add_hook
from pantheon.engine.leftoff import HERE_MOST, listed, present
from pantheon.engine.loot import format_cp, pay_kills, roll_loot, scaled, scaled_xp, xp_cap
from pantheon.engine.oaths import (
    after_standing_gain,
    breach,
    breakable,
    check_request,
    check_rising,
    close_test,
    oath_of,
    petition_templates,
    petition_wait,
    raise_clash,
    raise_level,
)
from pantheon.engine.own import ways
from pantheon.engine.own.conjuring import weapon_shapes
from pantheon.engine.own.parts import Path
from pantheon.engine.people_skill import SPECIALITY_BONUS
from pantheon.engine.progression import (
    gain_xp,
    offer_deed_skill,
    rank_cap,
    rested,
    settle_levels,
)
from pantheon.engine.rare import RareUse
from pantheon.engine.state import (
    CP_PER_SP,
    START_SHRINE,
    STATS,
    Action,
    Foe,
    GameState,
    Hook,
    Npc,
    Shard,
    TrialFoe,
)
from pantheon.engine.talents_held import Held, working
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.engine.traits import bonuses, defence_stat, rolled_stat, skill_cost, skill_data, trait_of
from pantheon.engine.unique import fights as unique_fights
from pantheon.engine.unique import kept as unique_kept
from pantheon.engine.unique import parts as unique_parts
from pantheon.engine.wayback import way_back
from pantheon.sealed import trace
from pantheon.world.gates import GateError
from pantheon.world.names import name_words, same_name
from pantheon.world.schemas import (
    ANY_PURPOSE,
    PRICES,
    RARITIES,
    CannotStand,
    Cares,
    Form,
    GameData,
    Gathering,
    Item,
    OwnThing,
    Purpose,
    Rarity,
    Recipe,
    Skill,
    Trade,
)

MAX_REJECTION_DETAIL = 3
MAX_STANDING_PER_TURN = 2
MAX_TIME_CALLS_PER_TURN = 2
MAX_NPCS_PER_TURN = 2
MAX_LOCATIONS_PER_TURN = 1
MAX_THINGS_PER_TURN = 2
MAX_THINGS = 12  # From the story, carried at once (D-242).
_TOO_MANY_THINGS = f"at most {MAX_THINGS_PER_TURN} things from the story a turn"
HEALING_PROFESSIONS = ("physician",)  # Whose Rare Medicine cures an Injury (G-18; D-065 Assumed).
_SPANS = {  # Minutes in one, and the most one call may ask for.
    "minutes": (1, 240),
    "hours": (60, 24),
    "rest": (0, 1),  # To the next morning: `night_minutes`.
    "short_rest": (SHORT_REST_MINUTES, 1),
    "day": (MINUTES_PER_DAY, 90),  # "Two days on the cart" is a count of either (D-225).
    "days": (MINUTES_PER_DAY, 90),
}
_FLAG_KEY = re.compile(r"^story\.[a-z][a-z0-9_.]*$")
_DIGIT = re.compile(r"\d")
_OATH_CHOICE = re.compile(r"\b(swear|accept|refuse)\b", re.I)
MAX_ACTION_WORDS = 12
_NO_ROLL_MOVES = ("item", "rare", adapted_talents.MOVE)


@dataclass(frozen=True)
class ToolResult:
    name: str
    accepted: bool
    data: dict[str, Any] = field(default_factory=dict)
    reason: str = ""

    def payload(self) -> dict[str, Any]:
        if self.accepted:
            return {"status": "accepted", **self.data}
        return {"status": "rejected", "reason": self.reason}


class _Args(BaseModel):
    model_config = ConfigDict(extra="ignore")


def _said(text: str) -> str:
    """Words the game prints in its own lines: one line, with no mark-up, no closing stop and no digits."""
    text = " ".join(re.sub(r"[*_`<>\[\]]", "", text).split()).rstrip(" .")
    if _DIGIT.search(text):
        raise ValueError("write plan and added without digits; the engine owns the numbers")
    if len(text.split()) > offers.MAX_SAID_WORDS:
        raise ValueError(f"keep plan and added to {offers.MAX_SAID_WORDS} words each")
    return text


Said = Annotated[str, AfterValidator(_said)]


def plain_sign(text: str) -> str:
    """The reason a thing is easy or hard, or nothing where it says a number or a grade: the turn goes on
    without it, since a refusal costs the player a wait (D-259)."""
    text = " ".join(re.sub(r"[*_`<>\[\]]", "", text).split()).strip(' ."\u201c\u201d')
    graded = _DIGIT.search(text) or _GRADES.search(text)
    return "" if graded or len(text.split()) > MAX_SIGN_WORDS else text


MAX_SIGN_WORDS = 30
_GRADES = re.compile(
    r"\b(?:routine|hard|harder|hardest|severe|heroic|easy|easier|easiest|easily|difficult|difficulty|likely|"
    r"unlikely|possible|impossible|certain|chances?|odds|modifier|roll|per ?cent)\b",
    re.IGNORECASE,
)


class _Warned(_Args):
    """What the player reads before a check rolls, besides their modifier (MF8.S4)."""

    stakes: str = Field(
        default="",
        description="What is at risk, in a few words. Always give it: the player reads it before a roll.",
    )
    grave: bool = Field(
        default=False,
        description="True only when a failure could cost something that can't be put right: someone's life "
        "or freedom, a home, a bond. Never for coin, lost time, a wound or an awkward moment. The player "
        "sees their modifier and the stakes, and decides, before it rolls.",
    )
    sign: Annotated[str, AfterValidator(plain_sign)] = Field(
        default="",
        description="The one plain thing, there to be seen, that makes this easy or hard. In a suggested "
        "action: the scene's own words for it, copied exactly. For a move the player typed: the scene's "
        "words if it showed the thing, else what the character sees now, in one short sentence. Always a "
        "whole sentence about the place or somebody in it, never an order or half a line. The player "
        "reads it in place of any difficulty, so no number and no word such as hard, easy, likely or chance.",
    )
    added: Said = Field(
        default="",
        description="Only when the last scene offered the player's move with no roll and they added "
        "something that needs one: what they added, in a few plain words. The player is asked "
        "before it rolls.",
    )
    idea: str | None = Field(
        default=None,
        description="When the player's move is, in other words, one of the approaches the last scene "
        "marked: that approach, word for word as the brief lists it. Leave it out for any other move. The "
        "engine then keeps its difficulty, and gives a plan its credit, against that approach.",
    )

    @model_validator(mode="after")
    def _grave_says_why(self) -> Self:
        if self.grave and not self.stakes.strip():
            raise ValueError("a grave check needs stakes: say what could be lost")
        return self


class _Paid(_Args):
    """The other ways a Talent lets the player pay for a skill outside a fight."""

    pay_with_stamina: bool = Field(
        default=False, description="Iron Breath Talent only: pay the skill's mana cost from stamina."
    )
    pay_with_hp: bool = Field(
        default=False, description="Red Ink Talent only: pay the skill's mana cost in HP."
    )
    pay_with_coin: bool = Field(
        default=False, description="Paid in Silver Talent only: pay the skill's mana cost in coin."
    )
    pay_with_time: bool = Field(
        default=False,
        description="Take Your Time feat only: the skill costs an hour, which passes now, and no price.",
    )


class TrialHelp(_Args):
    """One thing of the character's own that backs a step of a Trial."""

    kind: Literal["person", "oath", "title", "vow", "item", "plan"]
    name: str = Field(
        min_length=1,
        description="Its name as the due material lists it; for plan, the player's own typed words, exactly.",
    )


_CHALLENGE = (  # An anchor of its own: narrators gave a town's ordinary gate Tier 0 (D-239).
    "Tier of the opposition or obstacle, 0 to 8. An ordinary lock, gate or climb is 1, whatever the "
    "character's level; 0 is only what hardly holds."
)


_STAT = (
    "Use vigor for powerful or agility for precise weapon attacks, including mana_blade and conjure_weapon. "
    "Other affinity skills use their affinity stat."
)


class RequestCheck(_Warned, _Paid):
    """Roll a check when an action has an uncertain outcome and real stakes, before narrating the result."""

    stat: Literal["vigor", "agility", "intellect", "resolve", "presence"] = Field(description=_STAT)
    difficulty: Difficulty
    challenge_tier: int = Field(ge=0, le=8, description=_CHALLENGE)
    approach: Approach = Field(default=Approach.OTHER, description="force for direct force, else other.")
    skill: str | None = Field(
        default=None,
        description="A skill on the sheet that this very roll uses, if any. Its rank adds to the roll. "
        "For a spell, only when the roll is whether the spell itself works: one that has already worked, or "
        "that only sets up the talking or the climb this roll is for, is a plan, not the skill. A spell or "
        "stamina skill named here is paid for at its own price, and refused when too little is left.",
    )
    category: str | None = Field(
        default=None,
        description="The everyday skill this check falls under, if any; a skill that is one names itself.",
    )
    speciality: str | None = Field(
        default=None,
        description="An everyday speciality that fits this check's category, such as fishing for survival; "
        "it adds 5 for each of its ranks.",
    )
    plan: Said = Field(
        default="",
        description="When something the player planned, prepared or brought makes this easier: that thing, "
        "in a few plain words, such as the rope around the beam. The player reads it beside their modifier. "
        "Only what they really set up, brought or thought of, never a plain try worded well.",
    )
    without_plan: Difficulty | None = Field(
        default=None,
        description="With plan: how hard this would be without it. Harder than difficulty when the plan made "
        "it easier; routine when this was routine already, and the engine adds a little to the roll.",
    )
    overcome: Literal["oath", "terrain", "divine_favor"] | None = Field(
        default=None, description="An Overcome Condition, for an action far above the character's tier."
    )
    search: bool = Field(
        default=False, description="True when the check is a search for something hidden. One a turn."
    )
    wilds: bool = Field(
        default=False,
        description="True when the check is tracking, foraging or reading the wilds. One a turn.",
    )
    trial_hook: int | None = Field(
        default=None,
        description="An open Trial petition's hook id: this check is the god's Trial. Hard, challenge_tier "
        "one above the character's, on the class's primary stat.",
    )

    trial: bool = Field(
        default=False,
        description="True when this check is a step of the Trial or Crossing that is on: routine, "
        "challenge_tier one above the character's, never on the stat of the step before.",
    )
    helped_by: TrialHelp | None = Field(
        default=None,
        description="With trial: the one thing of the character's own that backs this step, from the due "
        "material. Each helps once a Trial.",
    )
    study: str | None = Field(
        default=None,
        description="A creature this check studies outside a fight (reading up, asking a hunter, following "
        "tracks, looking over a carcass): its plain name, as in the creatures list. Never a person.",
    )
    job: str | None = Field(
        default=None,
        description="A held job's id, when this check does the job's next step from the due material.",
    )

    grudge: int | None = Field(
        default=None,
        description="A grudge's number from the due material, when this check talks, pays or tricks a way "
        "out of it without a fight.",
    )

    asks: str | None = Field(
        default=None,
        description="A known person's name, when the character asks them for something with this check: "
        "a favour, a secret, a better deal, to come along. How they see the character changes the roll, so "
        "a suggested action says it too.",
    )
    turned_on: bool = Field(
        default=False,
        description="With asks: true when the character has openly turned on them, now or earlier, and has "
        "not made it good: accused, threatened, robbed, tricked by a spell or shut in. They then don't help "
        "as a friend would, whatever their word in the list. Record what was done with remember_deed too.",
    )
    vow: int | None = Field(
        default=None,
        description="The number of one of the player's own vows, when this action truly serves it and the "
        "due material says a roll can move it on.",
    )
    follows: int | None = Field(
        default=None,
        description="A thread's hook id from the due material, when this check acts on the lead the "
        "character holds on it; the engine adds its bonus, once.",
    )
    find_companion: bool = Field(
        default=False,
        description="True when the check looks for a companion who was left behind: hard, challenge_tier the "
        "character's own, once a day.",
    )

    people_trait: bool = Field(
        default=False,
        description="True when this check is about the very thing that the sheet's trait_of_their_people "
        "names. The engine adds the trait's bonus.",
    )
    uses: Literal["speak", "scout", "pass"] | None = Field(
        default=None,
        description="On a `Lasting:` line in the due material: the spell whose answer, scouting or "
        "disguise this check acts on. The engine adds its bonus, once.",
    )

    def credited(self, odds: CheckOdds) -> bool:
        """Whether the plan it names did something: it made this easier, or added to these odds (D-242)."""
        return bool(self.plan) and (self.without_plan is not self.difficulty or odds.plan > 0)

    @property
    def flags(self) -> frozenset[str]:
        return frozenset(f for f in ("search", "wilds") if getattr(self, f))


class ApplyEffect(_Args):
    """Damage or heal the player's character. The engine sets the size."""

    kind: Literal["damage", "heal"]
    source: str = Field(
        description="damage: a check_id this turn, or hazard:<name>. heal: aid:<name>, or rest after sleep."
    )
    reason: str


class GrantXp(_Args):
    """Award experience for a deed. Name the kind; the engine sets the amount."""

    kind: Literal["minor", "major", "milestone"]
    reason: str


class AdjustStanding(_Args):
    """Change Standing with a god or faction after a deed they would care about. For a person, use
    remember_deed."""

    entity: str = Field(description="Lower-case id, such as a god's id.")
    kind: Literal["slight", "notable", "grave"]
    direction: Literal["+", "-"]
    witness: str = Field(
        default="none",
        description="Who saw it: npc:<name>, evidence:<item> or record:<office>; none if unseen.",
    )
    reason: str


class SetFlag(_Args):
    """Remember a story fact. The key must start with story. and the value is true or false."""

    key: str
    value: bool
    reason: str = ""


Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Describing = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=300)]


class IntroduceNpc(_Args):
    """Register a person the story invented, the first time they matter, at most 2 a turn. Reuse a known
    person instead."""

    name: Short = Field(
        description="Their name. Never the first name of somebody known: two people who share one mix the "
        "player up, so the engine refuses it."
    )
    role: Short = Field(
        description="What they do, in at most 40 characters, such as rifter; vessel:<god id> for a "
        "god's Vessel."
    )
    tier: int = Field(ge=0, le=8, description="Their Tier, 0 to 8.")
    disposition: Literal["friendly", "neutral", "wary", "hostile"]
    why: str = Field(
        default="",
        description="Only when the character already has a past with them and they are not neutral: the one "
        'deed that explains it, told to the player, such as "You carried Tam up so they could bury him."',
    )
    talks: str = Field(
        default="",
        max_length=200,
        description="How they talk, in one plain line for you alone: pace, what they come back to, how they "
        "ask or refuse. With it, someone known who has no such line yet may be named again; nothing else "
        "about them changes.",
    )
    heard_of: bool = Field(
        default=False,
        description="True when the character has only heard of them: somebody spoke of them, and they are "
        "not in the scene. The Ledger then says so, where it would say that the two have met.",
    )


class RememberDeed(_Args):
    """A known person learns of something the character did that they care about, and remembers it. The engine
    sets how much their trust moves. Only for a person who saw it, was told in the story, or had it done to
    them. One call per deed, one deed a person and 3 a turn, not for small talk."""

    npc: str = Field(description="The person's name, as in the known people.")
    kind: Literal["kindness", "help", "amends", "slight", "harm", "betrayal"] = Field(
        description="kindness: a small good turn. help: real help at a cost or risk. slight: rude "
        "or careless. harm: a real loss or lie, or turning on them openly. betrayal: breaking "
        "real trust, rare. amends: a deed that answers an open betrayal itself, such as returning what "
        "was taken."
    )
    deed: str = Field(
        description='What the character did, told to the player in one short sentence that starts with "You".'
    )
    how: Literal["saw", "told", "done_to_them"] = Field(description="How this person knows of it.")
    touches: Literal["cares", "cannot_stand"] | None = Field(
        default=None,
        description="Only for the companion, when the deed plainly touches what they care about (a warm "
        "kind) or can't stand (a cold kind), as the due material names it. It then counts for more.",
    )


class OfferCompanion(_Args):
    """A known person would travel with the character from now on; the game asks the player to say yes.

    Only someone Trusted, or Friendly after a request_check this turn with asks naming them that did not fail,
    and only when they would plausibly leave what they do now. One companion at a time."""

    npc: str = Field(description="The known person's name.")
    style: Literal["blade", "shield", "mender"] = Field(
        description="How they fight, from who they are: blade strikes, shield takes blows meant for the "
        "character, mender heals a little each exchange."
    )
    cares: Cares | None = Field(
        default=None, description="What they care about most, from who they are. Needed the first time."
    )
    cannot_stand: CannotStand | None = Field(
        default=None, description="What they can't stand. Needed the first time."
    )


class OfferBeast(_Args):
    """An animal in the scene would bond with the character for good; the game asks the player to say yes.

    Only when the due material says a beast may bond, and with a kind that fits the place. It fights beside
    the character as a companion does, and only one companion or beast is along at a time."""

    kind: str = Field(description="What animal it is, such as marsh wolf. No name: the player names it.")
    way: Literal["fang", "hide"] = Field(
        description="How it fights: fang strikes, hide takes blows meant for the character."
    )


class ComeToLight(_Args):
    """Something a rare skill hid has just come out in the story: a known person sees alive a character they
    thought dead, or learns that a memory was taken from them. The engine settles what follows."""

    what: Literal["false_death", "memory"]
    npc: str = Field(description="Who saw or learned it, as in the known people.")


class MakeDeal(_Args):
    """The player called on their Talent that makes a deal nobody can break, and a known person has just
    agreed to the terms in the scene. Write both sides as they were agreed; the other person will do exactly
    that and no more. Never to make someone agree, and never when the player did not call on it."""

    npc: str = Field(description="The known person's name.")
    theirs: str = Field(
        max_length=140,
        description="What they will do, exactly as agreed, starting with a verb and with no digits, such as "
        '"open the north gate at the next new moon".',
    )
    yours: str = Field(
        max_length=100,
        description="What the character will do in return, starting with a verb and with no digits, such as "
        '"bring back the tally-books". Breaking it is a betrayal.',
    )
    days: int | None = Field(
        default=None,
        ge=1,
        le=90,
        description="The days the character has for their side, if a day was named.",
    )


class AskTruth(_Args):
    """The player called on their Talent to ask a known person one question, or asked a foe that the due
    material says owes them a true answer, and the scene gave the answer.
    That person answered truly or said they will not; they cannot lie. If the true answer is a secret, or
    not settled by what you were told about the gods, the Ledger or the making of the world, they do not
    answer."""

    npc: str = Field(description="The known person's name, or that foe's.")
    question: str = Field(
        max_length=140, description='What the character asked, such as "who paid for the fire". No digits.'
    )
    answered: bool = Field(description="True if they answered, false if they said they will not.")
    answer: str = Field(
        default="",
        max_length=200,
        description="With answered: the true answer in one plain line with no digits. It holds from now on.",
    )
    asks: str = Field(
        default="",
        max_length=140,
        description="The one question they ask back, if they do, such as "
        '"why you came back alone". Never the player\'s answer.',
    )


class RecordHalfTruth(_Args):
    """The two things the character was told after a failed roll to find something out, one true and one
    false, in the order the roll's result gave."""

    first: str = Field(max_length=160, description="The first thing told, in one plain line with no digits.")
    second: str = Field(max_length=160, description="The second thing told, in the same way.")


class WinTheRoom(_Args):
    """The player called on their Talent as a check persuaded someone this turn: the known people who were in
    the room and listening take it the same way. Never when the player did not call on it."""

    listeners: list[str] = Field(
        default_factory=list,
        max_length=8,
        description="The names of the known people who were listening, without the one who was persuaded.",
    )
    crowd: str = Field(
        default="",
        max_length=80,
        description="Only when the Talent has grown to win over an angry crowd: who they are. No digits.",
    )
    what: str = Field(
        default="",
        max_length=140,
        description="Only when it has grown so that others hear of it: what everyone agrees to now. No "
        "digits.",
    )


class CallContact(_Args):
    """The player called on their Talent to know someone in the town the character is in. The player says who
    it is and how they met. That person does one thing, with no roll. A new person is introduced by this."""

    name: Short
    role: Short = Field(default="", description="For someone new: what they do, such as ferryman.")
    tier: int = Field(default=1, ge=0, le=8, description="For someone new: their Tier.")
    met: str = Field(
        default="",
        max_length=140,
        description="For someone new: how they met, told to the player as one deed, such as "
        '"You pulled Tam out of the river".',
    )
    gives: Literal["meeting", "news", "hiding"]
    what: str = Field(
        max_length=140,
        description="What they do, with no digits, such as "
        '"gets the character in to see the harbour master at dusk". News is true.',
    )


class SendAnimal(_Args):
    """The player sent their small animal on its one errand of the day: with a message, or to look at a place.
    It is not seen, needs no roll and comes back safe."""

    errand: Literal["message", "look", "fetch", "hide"] = Field(
        description="fetch (bring back a small thing) and hide (hide one) only when the Talent has grown so."
    )
    where: str = Field(max_length=80, description="Who it goes to, or the place it goes to. No digits.")
    what: str = Field(
        max_length=200,
        description="The message, what it saw, which is true, or the small thing. No digits.",
    )


class UseFeat(_Args):
    """The player called on a feat, or a way one has grown, that works outside fights. Only the ones the due
    material names, and only when the player asked for it. No roll; tell it in the scene, then record it."""

    use: Literal[
        "rumour",
        "want",
        "friend",
        "leave_spell",
        "spell_goes_off",
        "plan",
        "shade",
        "backs_down",
        "holds",
    ] = Field(
        description="rumour: start one here. want: what a person wants most. friend: someone turns up to "
        "help. leave_spell: leave a skill with what sets it off. spell_goes_off: one that was left goes off. "
        "plan: what a person plans next. shade: what a shade answers. backs_down: one person gives way. "
        "holds: an everyday spell holds someone or something for a minute."
    )
    who: str = Field(
        default="",
        max_length=80,
        description="The person, foe or shade it is about. rumour: only the person named as its source. "
        "leave_spell: the door, object or place. spell_goes_off: who or what set it off.",
    )
    what: str = Field(
        max_length=200,
        description="What the rumour says, what they want or plan or answer, how they help or back down, "
        "what sets the skill off, or what it does as it goes off. One plain clause, true, with no digits.",
    )
    more: str = Field(
        default="", max_length=140, description="want, once it has grown so: what they fear to lose."
    )
    skill: str = Field(
        default="",
        description="leave_spell, spell_goes_off and holds: the skill from the sheet. With "
        "spell_goes_off, what it was left on names it too.",
    )


class OfferHousemate(_Args):
    """A known person would move into the character's home; the game asks the player to say yes.

    Only when the player has asked them to move in, to a home they own: only the player buys one, on their own
    page, and nobody in the story can hand one over. They are Friendly or Trusted, the home has a guest room,
    and they run one of its other rooms, which then gives more."""

    npc: str = Field(description="The known person's name.")
    room: str = Field(description="The id of the built room they would run, from the Home line.")


class MeetPastCharacter(_Args):
    """The character has found the past character the due material names: the living one, or their grave.

    Only once the scene has truly brought them there. The engine records the meeting and hands over what that
    character leaves, once: say nothing of a lesson or a keepsake it does not return."""

    reason: str = Field(description="How the character came to them, in one line.")


class IntroduceLocation(_Args):
    """Register a place the story invented, the first time it matters. Reuse a known place instead."""

    name: Name
    region: str = Field(description="A region id.")
    description: Describing
    within: str | None = Field(
        default=None, description="The canon place id it is inside, such as the town an inn stands in."
    )


class RegisterHook(_Args):
    """Record a consequence that should come back later. Call it for every significant choice, at most 2 a
    turn: keep the two that matter most."""

    description: str = Field(
        description="What it is, for you alone: the player never reads it, so a surprise is safe here."
    )
    due_condition: str = Field(description="When this should come due, in plain words.")
    known: str = Field(
        default="",
        max_length=160,
        description="What the character already knows of it, one short line; the player reads this. Leave it "
        "empty for a surprise.",
    )
    source_choice: str = Field(
        default="",
        description="The player's choice that led to it, in a few plain words. The player can read it.",
    )
    who: str = Field(
        default="",
        max_length=40,
        description="When a person or group now waits on the player: their name, as the story gives it.",
    )
    wants: str = Field(
        default="",
        max_length=140,
        description=(
            "With who: what they want of the player, one short sentence to the player, such as "
            '"Wants you to tell her what happened to the sack." The player reads it after a break, so '
            "write only what the character knows."
        ),
    )
    due: str = Field(
        default="",
        description=(
            "Optional: when the engine should mark it due, as a condition it can read, e.g. day >= 12, "
            'place == "cinder_ford", clock.rift_tide >= 5, hook.3.resolved, beat.<id>, level >= 4. '
            "day counts days since play began: write day, and find today's as day_count in the sheet. Text "
            "values in quotes; join with "
            "and, or, not."
        ),
    )
    promise: str = Field(
        default="",
        max_length=100,
        description="With who, a known person: what the character gave them their word to do, starting with "
        'a verb and with no digits, such as "bring back the tally-books". Kept or broken, it changes trust.',
    )
    days: int | None = Field(
        default=None,
        ge=1,
        le=90,
        description="When the character knows the day it must be done by: the days left from now (one is "
        "tomorrow). The player sees the date, so leave it out for a surprise. With promise: the days "
        "they gave.",
    )
    visit: bool = Field(
        default=False,
        description="True when the person in the due material's `Unasked:` line acts now; who names them.",
    )
    tests_vow: int | None = Field(
        default=None,
        description="The number of the player's own vow this tests, when the due material says one may be "
        "tested: a chance to move it on, or a temptation to break it. Turning it down costs nothing.",
    )


class OfferVowEnd(_Args):
    """The very thing one of the player's own vows swore to do has now happened in the story, though its rolls
    are not all passed. Only for the whole deed, never for a step toward it, and never to be kind. It keeps
    nothing: the game asks the player whether to finish the vow, so do not write their answer."""

    vow: int = Field(description="The vow's number from the due material: one settled by rolls.")
    reason: str = Field(
        description="What in the story did the deed, in a few words. The player never reads it."
    )


class ProposeVow(_Args):
    """The player just swore a goal of their own in their typed move ("I vow to..."). Match it to what would
    prove it; the game shows them the terms and asks, so do not write their answer. Never for an Oath to a
    god, never for something the player did not type, and never one you thought of."""

    words: str = Field(
        description='The vow exactly as the player typed it, from "I vow" to the end of that sentence.'
    )
    kind: Literal["foes", "rift", "jobs", "rule", "rolls"] = Field(
        description="What proves it. foes: bringing down a kind of creature, or one foe who holds a grudge. "
        "rift: closing one. jobs: Tallyhouse jobs done. rule: something never done in a fight. rolls: any "
        "other goal that has to be worked for; hard checks made for it settle it."
    )
    target: str = Field(
        default="",
        description="foes: the creature's plain name, one of them (wolf), or the name of the foe with the "
        "grudge. rule: run (never run from a fight), tonics (none in a fight) or people (bring none down). "
        "rift: a great vow may give a rift's id. Otherwise empty.",
    )
    size: Literal["ordinary", "great"] = Field(
        default="ordinary", description="great only for a goal that would take a good part of the story."
    )
    heard_by: str = Field(
        default="",
        max_length=60,
        description="One known person who is in the scene and heard it, by name. Empty if nobody did.",
    )
    against_oath: str = Field(
        default="", description="A sworn Oath's id, when keeping this vow would break its Burden."
    )


class ResolveHook(_Args):
    """Close a hook once the story has settled it, well or badly, so it stops coming back. Petitions, bounties
    and Oath hooks close through their own tools."""

    hook_id: int = Field(description="The hook's number, as the due material and the way back show it.")
    reason: str = Field(description="How the story settled it, in one line.")
    kept: bool | None = Field(
        default=None,
        description="Required for a promise (whether the character kept it) and for a step of a companion's "
        "own story or of a hunt (whether it ended well); left out for any other hook.",
    )
    branch: Literal["a", "b"] | None = Field(
        default=None,
        description="Only for a step whose due material asks for it: which way the character's choice went.",
    )
    home_harmed: bool = Field(
        default=False,
        description="Only for trouble that came to the character's home, when a check failed this turn: true "
        "if it damaged the place. The engine picks the room it shuts.",
    )
    faded: bool = Field(
        default=False,
        description="True when it ended without the character: others settled it, its moment passed, or it "
        "only leads on into a new hook. Such a thread pays no XP.",
    )


class AdvanceTime(_Args):
    """Move the calendar when time really passes: a walk, a journey, a night's sleep. At most 2 calls a turn.

    rest is a night's sleep somewhere safe: it always ends the next morning, whatever the hour now, so add no
    hours for the night, and it refills everything. short_rest is about an hour anywhere not hostile and
    recovers a little; use it for a pause by day. Nobody rests in a rift or on hostile ground.
    """

    span: Literal["minutes", "hours", "rest", "short_rest", "day", "days"]
    count: int = Field(
        default=1,
        ge=1,
        description="How many of that span: at most 240 minutes, 24 hours or 90 days; a rest is always 1.",
    )
    reason: str


class TravelTo(_Args):
    """The character arrives at a known place: a canon place or one introduced earlier, once a turn. Time
    is separate."""

    place: str = Field(description="A place id or name.")
    reason: str


class Train(_Args):
    """The character spends whole days training one skill. The engine passes the time and sets the gain."""

    skill: str = Field(
        description="A skill on the sheet, or an everyday skill, a speciality or the skill of the "
        "character's people to learn from nothing."
    )
    days: int = Field(ge=1, description="Whole days spent training.")
    teacher: str | None = Field(
        default=None,
        description="Affinity rules only: a person named by name_teacher. They can teach one of their skills "
        "from nothing; the engine sets the fee, paid up front.",
    )
    reason: str


class NameTeacher(_Args):
    """Affinity rules only: a known person will teach the character 1 to 3 skills, once per person. The
    engine checks each skill and the person's Tier; the character learns them with train and teacher."""

    npc: str = Field(description="A known person, by name.")
    skills: list[str] = Field(min_length=1, description="Skill ids the person knows and will teach.")
    reason: str


class LearnInTown(_Args):
    """Affinity rules only: in a town, pay a teacher for one lesson in a Common skill of an affinity the
    character has. The engine sets the price, takes the coin and gives the skill; no time passes."""

    skill: str = Field(description="The skill, by name or id.")
    reason: str


class CureInjury(_Args):
    """Cure a lasting Injury: with the character's own Rare or better Life or healing profession skill, or
    by a healer met in the story (a shrine priest at a shrine, a physician at the Tallyhouse) for a price.
    Either healer comes to the character's own home once it has a sickroom, for less."""

    skill: str = Field(default="", description="The skill on the sheet that heals; leave empty for a healer.")
    healer: Literal["shrine_priest", "physician"] | None = Field(
        default=None,
        description="A healer the character pays instead of a skill: the engine sets price and days, and the "
        "last night is a full rest, so call no rest for it.",
    )
    injury: int = Field(default=0, ge=0, description="Which Injury, counting from 0 in the sheet's order.")
    reason: str


class InventSkill(_Args):
    """Invent a new skill when the story needs one no existing skill covers, or a gap shows. Never to win a
    fight in progress. Build it only from the character's own affinity and its signatures; the engine checks
    it, sets rarity, pool, cost and cooldown, and offers it to the player like a discovery."""

    name: str = Field(description="The skill's name, new to every skill and every invented skill.")
    affinity: str = Field(description="An affinity the character has at rank 1 or more.")
    form: Form
    effects: list[str] = Field(
        default_factory=list,
        description="1 or 2 signature ids of that affinity (never an `own_` or `long_` one).",
    )
    fx: str = Field(description="One line of what it does, in the words of its signatures and form.")
    blurb: str = Field(default="", description="One line of flavour.")


_MASTER = (
    "Master for a Day Talent only, and only when the player calls on it: this one job is worked as if the "
    "character's level were high enough for it."
)


class Craft(_Args):
    """The character works their crafting profession on one of its recipes, or improves a piece of gear they
    carry: always this tool, never request_check with the pack changed by hand. The engine checks the level
    and materials, rolls the check, takes the hours and pays the item and profession XP. In a town with a job
    board it also buys the common materials the pack lacks, at list price, so never buy them first."""

    recipe: str = Field(
        description="A recipe id of the character's own profession. With a rare part, a smith, "
        "leatherworker, tailor or enchanter improves the weapon or armour they carry: improve_weapon or "
        "improve_armour. It keeps its name."
    )
    salvage: bool = Field(
        default=False,
        description="For a tonic, draught or meal: adds salvage, so that a success makes the fine version.",
    )
    name: str | None = Field(
        default=None,
        description="Only when improving, and only if the player typed a new name for it: those words.",
    )
    talent: bool = Field(default=False, description=_MASTER)
    reason: str


class GatherArgs(_Args):
    """The character works their gathering profession where they are for a few hours. The engine rolls the
    check and sets what is found."""

    want: list[str] = Field(
        default_factory=list,
        description="Green Thumb Talent only: the find or finds the player chooses, by item id.",
    )
    talent: bool = Field(default=False, description=_MASTER)
    reason: str


class BuyShard(_Args):
    """At a Tallyhouse, buy a Common skill shard of any element at list price. Never affinity shards."""

    skill: str = Field(description="The skill the shard teaches: a Common skill of any element.")
    reason: str


class SellShard(_Args):
    """At a Tallyhouse, sell one held shard or fragment. The engine sets the price: half the list price."""

    index: int = Field(ge=0, description="Which shard, counting from 0 in the sheet's order.")
    reason: str


class SendPetition(_Args):
    """A god the character is sworn to asks a small thing through a Vessel or an omen."""

    god: str = Field(description="Lower-case id of a god the character has sworn to.")
    template: str | None = Field(
        default=None,
        description="A petition id from the due material; the engine fills in the ask and when it is due.",
    )
    ask: str = Field(default="", description="Without a template: the task, refusal or offering, in brief.")
    due_condition: str = Field(default="", description="Without a template: when it is due, in plain words.")
    atones: str | None = Field(
        default=None,
        description="Only after an atonement lapsed: the breached Oath's id, for a new task. "
        "A Breach opens the first.",
    )
    oath_request: Literal["favour", "trial"] | None = Field(
        default=None,
        description="The player asks the god to raise their main Oath: favour (Sworn to Favoured, in a turn "
        "with a witnessed deed for that god) or trial (Favoured to Chosen).",
    )


class BurdenTest(_Args):
    """A scene tested a sworn Oath's Burden: record whether the character kept it. Breaking it is a Breach."""

    oath_id: str
    situation: Annotated[str, StringConstraints(min_length=10, max_length=300)]
    kept: bool


class RaiseOathConflict(_Args):
    """Two sworn Oaths' Burdens cannot both be kept in this situation: the player must keep one, and the
    other is breached (canon, no third way). Outside fights only, once a turn. The player answers next."""

    kept_a: str
    kept_b: str
    situation: Annotated[str, StringConstraints(min_length=10, max_length=200)]


class ResolvePetition(_Args):
    """Close an open petition after the player granted or refused it. Time lapses one left ignored."""

    hook_id: int
    granted: bool
    reason: str


class EngageClock(_Args):
    """Record that a tested deed this turn touched a global clock's threads, so it is not neglected."""

    clock_id: str = Field(description="seat_vote, rift_tide, grain_war, ember_fever or lanterns_price.")
    reason: str


class AdvanceClock(_Args):
    """Move a global clock one segment for a cause tied to it: a witnessed Standing change this turn."""

    clock_id: str = Field(description="seat_vote, rift_tide, grain_war, ember_fever or lanterns_price.")
    cause: str = Field(
        description="standing:<god or faction id> whose Standing changed this turn, or beat:<clock id> "
        "after a bounty tied to the clock failed this turn."
    )
    reason: str = Field(min_length=1, max_length=200)


class TakeBounty(_Args):
    """The character takes a bounty or a job from the Tallyhouse board in the story."""

    bounty_id: str = Field(
        description="A bounty's or job's id from the Tallyhouse board in the due material."
    )


class JobStep(_Args):
    """A scene has settled the next step of a held job and no check was linked to it: the thing is found,
    brought home or agreed. One a turn. It counts once a check for the job has passed, or when this turn's
    own check or won fight did the step. Never for something that has only begun."""

    job: str = Field(description="The held job's id from the due material.")
    shown: str = Field(
        min_length=1,
        max_length=200,
        description="4 or more words copied from this scene or a recent one that show the step done.",
    )


class RecordBeat(_Args):
    """Record how a taken bounty or a due story beat ended (done after a passed check or a won fight this
    turn, or failed), or that a due quiet or rival beat from the due material happened (done). A held job is
    done once the engine has counted its proof and the character is at a Tallyhouse board; the engine pays."""

    beat_id: str = Field(description="The bounty's or job's id, or a due beat's id from the due material.")
    outcome: Literal["done", "failed"]
    reason: str = Field(min_length=1, max_length=200)
    way: str | None = Field(
        default=None, description="For a story beat done that lists ways through: the id of the way taken."
    )
    chosen: str = Field(
        default="",
        max_length=200,
        description="For a story's step that a choice closes, when no roll settled it: the piece of the "
        "player's own move that did, word for word. An approach they picked counts.",
    )
    other_roll: str = Field(
        default="",
        max_length=200,
        description="With chosen, when a roll failed this turn that was about something else than this step: "
        "what that roll was for, in a few words. Never to get round a failed try at the step itself.",
    )


class OfferStory(_Args):
    """Somebody in the scene has asked the character to take up the story the due material says may start
    here, or, with leave, the player says they are done with one under way. That counts at any time, in a
    fight too. The game asks the player, at once or as soon as it can."""

    story: str = Field(description="The story's id from the due material.")
    leave: bool = Field(default=False, description="True when the player wants to let the story go.")


class FindTruth(_Args):
    """The character has seen, heard or worked out one of the truths that the due material lists for the story
    under way or for one that goes on later. Never before a scene has shown it, and never for a roll."""

    truth: str = Field(description="The truth's id from the due material.")
    clue: int = Field(ge=0, le=3, description="Which of its clues showed it, 1 to 3, or 0 for another way.")


class HoldEnd(_Args):
    """The scene that tells how a story ended stops short, at a moment the player gave their word to be at or
    to act in, so that they play it themselves. The next scene tells the end. Once a story."""

    moment: str = Field(
        min_length=1,
        max_length=200,
        description="Where the scene stopped and what the character promised to do there, as they know it.",
    )


class SkipHours(_Args):
    """In a place where the same hours come again and again, the player says they would rather skip some of
    them. Only when they ask for it in this turn's move."""

    to: Literal["evening", "again"] = Field(
        description="evening: to the last two scenes before it ends. again: it begins again after this scene."
    )
    chosen: str = Field(
        min_length=1,
        max_length=200,
        description="The piece of the player's own move that asks, word for word.",
    )


class FoeArg(_Args):
    name: str
    tier: int = Field(ge=0, le=8)
    threat: str = Field(description="minion, standard or elite.")
    affinity: str | None = Field(
        default=None,
        description="The foe's element, such as flame; left out, none.",
    )
    kind: str | None = Field(
        default=None,
        description="A foe kind id from the foe list; required in a rift; tier and threat must match.",
    )
    creature: str | None = Field(
        default=None,
        description="The sort of creature, singular, such as wolf for a scarred wolf; reuse a name "
        "from the creatures list if it is one. Not with kind.",
    )
    person: bool = Field(default=False, description="True for a person of any people, not a creature.")
    was: Literal["standard", "elite"] | None = Field(
        default=None,
        description="Only when something the character did before the fight, shown in the story, made this "
        "foe weaker: the threat it had before, one step above threat.",
    )


class BesideArg(_Args):
    name: str
    style: Literal["blade", "shield", "mender"] | None = Field(
        default=None,
        description="blade strikes, shield takes blows, mender heals; left out, by their work.",
    )


class StartFight(_Args):
    """Foes attack, or the player attacks them: a fight begins. The engine shows what each foe intends."""

    foes: list[FoeArg] = Field(default_factory=list, description="1 to 4 foes; none with grudge or back.")
    grudge: int | None = Field(
        default=None,
        description="A grudge's number from the due material: that foe comes back, alone.",
    )
    reason: str
    ambush: bool = Field(
        default=False,
        description="True if the character strikes first, unseen: no foe strikes in the first exchange.",
    )
    tracked: bool = Field(
        default=False, description="True if the character tracked this quarry first. One a day."
    )
    indoors: bool = Field(default=False, description="True under a roof or underground.")
    scouted: bool = Field(
        default=False,
        description="True to spend the `scout` spell on a `Lasting:` line that looked at this place or these "
        "foes: their next moves show.",
    )
    back: bool = Field(
        default=False,
        description="Only when the due material says the character may come back into the fight they left, "
        "and they do.",
    )
    left: LeftBehind | None = Field(
        default=None,
        description="Only when the due material names a clean cast made here just now that matters in this "
        "fight: it holds from the start, no roll.",
    )
    beside: list[BesideArg] = Field(
        default_factory=list,
        description="Each known person here who would fight for the character. A companion or beast is in "
        "it anyway.",
    )
    stays_out: list[str] = Field(
        default_factory=list,
        description="Friends here who would not fight.",
    )
    sprung: bool = Field(
        default=False,
        description="True if foes bring the fight and no move of the player led to it.",
    )


class JoinFight(_Args):
    """A known person in the scene steps into the fight under way and fights beside the character until it
    ends, with turns of their own. Only someone who would; it asks the player nothing."""

    name: str = Field(description="The known person's name.")
    style: Literal["blade", "shield", "mender"] | None = Field(
        default=None, description="As in start_fight's beside; left out, the game goes by their work."
    )


class EndFight(_Args):
    """End a fight for a story reason, such as a surrender or foes breaking off. Never for the Downed."""

    reason: str
    got_away: bool = Field(
        default=False,
        description="True when a foe escaped or broke off and is still an enemy, so it may come back; false "
        "when it yielded, was spared or made peace.",
    )


class UseRareSkill(RareUse, _Args):
    """Use one of the character's rarer abilities outside a fight, only when the player calls on it. The
    engine does what the ability does; narrate its summary."""


class FightMove(_Args):
    """The player's move in this exchange of a fight. The engine sets the difficulty and rolls.

    A skill rides its form's move: Bolt and Strike attack; Ward, Guard and Wall guard; Move flees; Sense, Mend
    and Bind cast (a cast spends the exchange while the foes strike). Study watches one creature to learn its
    ways, and the foes strike meanwhile. Settle talks one foe down, calms, tricks or scares it off, with the
    stat that fits how and no skill. Talent, with talent true, is for a Talent that is the whole move. Trick
    is an idea with the place, a thing or a skill, for something other than that skill's own move: it does
    what trick names, on the target, and no HP. The engine sizes every effect."""

    move: Literal["attack", "guard", "flee", "item", "cast", "study", "settle", "rare", "talent", "trick"]
    stat: Literal["vigor", "agility", "intellect", "resolve", "presence"] = Field(description=_STAT)
    target: str | None = Field(
        default=None,
        description="For attack, study, settle, Sense and Bind: the foe's id, such as f1. Mend takes none. A "
        "guard or a move takes one only if its skill needs a foe, while Call Lightning is up, or the turn "
        "after Returning Blade, Strike Twice or Pack from Everywhere: who the second hit lands on.",
    )
    also: list[str] = Field(
        default_factory=list,
        description="Only when the player names a second foe for a skill that reaches more than one: the ids "
        "of the foes it goes on to after target, in the player's order. The engine picks for any place left.",
    )
    skill: str | None = Field(default=None, description="A skill on the sheet that the move uses.")
    choice: str | None = Field(
        default=None,
        description="Only for a skill that asks the player to choose, or with any move while a skill at "
        "work takes orders (Wake the Trees, Four Seasons, Collect Poison). A refusal lists the choices.",
    )
    seen: str | None = Field(
        default=None,
        description="Only with a choice that the place must allow, such as Shove's wall or drop: 2 to 12 "
        "words copied from a scene the player has read that show it there.",
    )
    overspend: bool = Field(default=False, description="True if the player chose to spend below zero.")
    trait: bool = Field(default=False, description="True to call on the class's once-per-fight trait now.")
    pay_with_hp: bool = Field(
        default=False, description="Surge or a Red Ink Talent only: pay the skill's mana cost in HP."
    )
    pay_with_stamina: bool = Field(
        default=False, description="Iron Breath Talent only: pay the skill's mana cost from stamina."
    )
    pay_with_coin: bool = Field(
        default=False, description="Paid in Silver Talent only: pay the skill's mana cost in coin."
    )
    talent: bool = Field(
        default=False,
        description="True only when the player calls on their once-a-fight Talent, or lets go the spell they "
        "hold, with this move.",
    )
    talent_target: str | None = Field(
        default=None,
        description="With talent, for one aimed at a foe: that foe's id, if it is not the move's target. For "
        "one that heals or hands on a tonic: self or companion.",
    )
    which_talent: str | None = Field(
        default=None,
        description="With talent, only for a character with several that could go with this move: the id of "
        "the Talent called on.",
    )
    talent_affinity: str | None = Field(
        default=None,
        description="With talent, one of the character's affinities: what a foe is made weak to, or for "
        "Moving Spark where the spark goes next.",
    )
    item: str | None = Field(default=None, description="For item: a consumable the character carries.")
    take_up: str | None = Field(
        default=None,
        description="Only with move guard and no skill, when the sheet shows weapon_out_of_hand and the "
        "player goes for a weapon: it, for the one that left the hand, or the id of another weapon they "
        "carry while the hand is empty. They block this turn and have it in hand at its end.",
    )
    rare: RareUse | None = Field(
        default=None,
        description="Only when the player calls on a rarer ability: which, and what it needs. It goes on top "
        "of the move, or with move rare when it is the whole move; the character's list says which.",
    )
    order: Literal["strike", "cover", "tend", "back", "combine"] | None = Field(
        default=None,
        description="Only when the player tells their companion, or another who fights beside them, what to "
        "do; it lasts until changed.",
    )
    order_to: str | None = Field(
        default=None,
        description="Whom order is for, when more than one fights beside the character; left out, the first.",
    )
    ally_trait: bool | None = Field(
        default=None,
        description="Only when the player calls on the class trait that helps their companion, as the due "
        "material names it: true uses it with this move (or turns Bulwark on), false turns Bulwark off.",
    )
    weave: list[str] = Field(
        default_factory=list,
        description="Affinity rules only: change ids from the sheet's `weaves` for the skill's affinity, "
        "added to this one use, and only when the player named the change, asked for just what it does or "
        "picked a choice that has it. One in `known_weaves` goes at once. Any other, without confirmed, does "
        "nothing yet: the engine returns the price to show.",
    )
    confirmed: bool = Field(
        default=False, description="True once the player saw the weave's price and goes on."
    )
    long: Literal["begin", "finish"] | None = Field(
        default=None,
        description="Only for a skill the due material says has a long version, cast over two turns. begin: "
        "start it, with no roll; finish: land the one being cast. Without long, the skill's short version.",
    )
    trick: FightTrick | None = Field(
        default=None,
        description="Only with move trick: what it does and what with. State the facts; the engine works out "
        "how well it fits, and the player sees its card before anything rolls. target is the foe it acts on, "
        "stat the one that fits how it is done, skill one that is used in it.",
    )
    offer: settle.Offer | None = Field(
        default=None,
        description="Only with move settle, and only for a really good offer: the character offers something "
        "real that they can give or do, and a scene has shown that this foe wants or needs it. The player "
        "reads the reason. Leave it out for a plain plea, a threat, a trick or a lie.",
    )
    grown: skill_growth.GrownUse | None = Field(
        default=None,
        description="Only for a skill that `grown_skills` on the sheet lists with `grown`, and only the "
        "parts listed there: when the player says to use it so, or picked a choice that has it.",
    )
    talent_says: dict[str, str] = Field(
        default_factory=dict,
        description="Only for a Talent that `grown_talents` on the sheet lists with `talent_says`: its id, "
        "and one of the words listed there (more than one with a space between, if they apply), when the "
        "player makes that choice.",
    )


class EnterRift(_Args):
    """Go down into a rift at its place, to floor 1. Fights there use the floor's foe kinds."""

    rift: str = Field(description="A rift id or name.")
    reason: str


class Descend(_Args):
    """Down to the next floor of the rift; only from a floor that is clear."""

    reason: str


class ClearFloor(_Args):
    """The floor's fight is won and the floor is searched: the engine pays floor XP and rolls its loot."""

    reason: str


class CloseCore(_Args):
    """On the deepest floor, after its guardian falls and a check this turn passes: the core is destroyed and
    the rift closes for good. The engine grants the title, moves Standing and rolls the core's loot."""

    reason: str


class LeaveRift(_Args):
    """The character climbs out of the rift, from any floor."""

    reason: str


class GrantLoot(_Args):
    """After a tested deed pays off: a stash searched. The engine rolls what it holds; bounties and jobs pay
    by themselves when record_beat closes them."""

    source: str = Field(pattern=r"^cache:[A-Za-z0-9_ '-]{1,40}$", description="cache:<what was searched>.")
    affinity: str | None = Field(default=None, description="A basic affinity the place leans to, if any.")
    reason: str


class AdjustInventory(_Args):
    """An item changes hands in the story: bought, given, found lying in plain sight, sold or lost."""

    item: str = Field(description="An item id from the game's item list.")
    quantity: int = Field(description="Plus to gain, minus to lose; never zero.")
    reason: str
    copy_index: int | None = Field(
        default=None, ge=0, alias="copy", description="Which copy goes, only when asked for it."
    )


class WeaponInHand(_Args):
    """What this scene did with the weapon in the character's hand, when it left the hand or came back to it:
    dropped, thrown, given away or taken. Call it before suggest_actions. Until it is back, the game counts
    none of its numbers and offers none of its moves."""

    now: Literal["dropped", "thrown", "given", "taken", "gone", "back", "kept"] = Field(
        description="dropped or thrown: it left the hand and can be picked up again. given or taken: "
        "somebody else has it. gone: a weapon that a skill made is let go and is no more. back: it is in the "
        "hand again; in a fight that is the player's move instead (guard with take_up). kept: the scene only "
        "seemed to let go of it. In a fight a weapon leaves the hand only when the player's own move says "
        "so, and no foe takes it."
    )
    where: str = Field(
        default="",
        max_length=80,
        description="When it left the hand: where it is now, in a few words with no digits, such as 'on a "
        "line in the water under you'.",
    )


class CarryThing(_Args):
    """The story hands the character a thing that matters and that is no item of the game: a key, a signed
    note, a letter, a drawing. The player reads it under what they carry; it changes no number. Never for
    coin, an item on the game's list, or what they only look at."""

    name: Short = Field(description="What it is called, with no digits, such as Pella's spare key.")
    what: str = Field(
        default="",
        max_length=120,
        description="One short sentence to the player, with no digits: what it is for or who gave it, as far "
        "as the character knows. Name a thing they carry again to change this.",
    )
    gone: bool = Field(
        default=False,
        description="True when a thing the sheet lists under story_things is used up, given away or lost; "
        "name it as the sheet does.",
    )


class AdjustCurrency(_Args):
    """Coin changes hands in the story: a price paid, wages, a sale. Prices follow the economy list. What one
    turn can bring in has a limit, so nobody in the story promises more at once: for more they owe it."""

    amount_cp: int = Field(
        description="Copper, plus to gain or minus to pay; 100 cp is 1 sp (10 cp make a large copper)."
    )
    reason: str


_CHECK_ONLY = (
    "vow", "follows", "asks", "grudge", "job", "study", "trial_hook", "find_companion", "uses",
    "trial", "helped_by",
)  # fmt: skip


USE = "use"  # The purpose of a skill whose own rule works outside fights with no roll (MF7).
CHECK = "check"  # On `skill_spent`: a skill paid for by the plain check that named it (D-242).


class FormulaSpell(_Args):
    """The second of two spells cast together (D-309). If the first rolls, both go by that roll."""

    skill: str
    purpose: str
    target: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Cast(_Warned, _Paid):
    """Use a skill on the sheet outside a fight for one purpose; the purpose sets the check's difficulty.

    open (a lock, a door, a wall), mend (heal the caster), find (something hidden or far), cross (a gap,
    water, a height), persuade (move one known person's mind a step), speak (question a spirit, water, a
    place, a beast, a person or the dead), scout (look at a place ahead unseen), endure (one harm, such as
    the cold, cannot hurt the caster) or pass (go by someone unseen, as someone else or with a thing
    hidden). Speak, scout, endure and pass last until a full rest or a new day. The engine sets every effect.
    """

    formula: FormulaSpell | None = Field(
        default=None,
        description="Only for a Talent whose text on the sheet casts two spells together: the second spell. "
        "Put the one with the harder roll first. Both are paid for; one roll counts for both.",
    )
    skill: str = Field(
        description="The skill on the sheet that is used, or gift for the character's Odd Gift Talent (no "
        "roll, no cost, its own purpose only, and only where its words fit) or, with purpose other, for the "
        "gift their unique or Legendary Talent has (no roll, no cost, once a day, exactly what its words "
        "say), or way for the character's Always Another Way Talent when a way is shut and nothing was "
        "rolled (purpose open or cross)."
    )
    purpose: str = Field(
        description="One of: open, mend, find, cross, persuade, speak, scout, endure, pass; or hold, "
        "with a Spell in Hand Talent only: the fight spell is cast now with no roll and kept, target self; "
        "or use, with no roll, for a skill whose own text says what it does outside a fight, or in one on "
        "top of a move (then call it before fight_move); or other, with no roll, for any other spell or "
        "stamina skill used outside a fight where nothing could fail (conjure_weapon always, practice "
        "too, with the shape in target: axe, hammer, spear, sword, shield, or staff once it has Walking "
        "Staff): it is paid for, with no other effect set."
    )
    target: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] = Field(
        description="What it works on: a known person's name for persuade, self for mend (or, only "
        "with a Talent that cures and has grown so, a known person, or the poison or illness it cures), who "
        "is asked and about what for speak (the river about the ferry), the place for scout (the mill), the "
        "one harm for endure (cold), who or what to get past for pass (the gate guards), else the thing."
    )
    stat: Literal["vigor", "agility", "intellect", "resolve", "presence"] = Field(description=_STAT)
    challenge_tier: int = Field(ge=0, le=8, description=_CHALLENGE)
    plan: Said = Field(
        default="",
        description="When something the player planned, prepared or brought helps the spell: that thing, in "
        "a few plain words. It adds a little to the roll; the player reads it. Only what "
        "they set up, brought or thought of, never a plain try worded well.",
    )
    weave: list[str] = Field(
        default_factory=list,
        description="Affinity rules only: change ids from the sheet's `weaves` for the skill's affinity, "
        "added to this one use, and only when the player named the change, asked for just what it does or "
        "picked a choice that has it. One not in `known_weaves`, without confirmed, does nothing yet: the "
        "engine returns the price to show.",
    )
    confirmed: bool = Field(
        default=False, description="True once the player saw the weave's price and goes on."
    )
    lasts: bool = Field(
        default=False,
        description="Only for a skill that `grown_skills` on the sheet lists with `cast: lasts`, and only "
        "when the player says it should stay: what it does holds until the next full rest. Another skill "
        "made to last ends this. Also with purpose other; never with mend, persuade, use, hold, gift or way.",
    )

    @model_validator(mode="before")
    @classmethod
    def _no_check_fields(cls, args: Any) -> Any:
        """Unknown arguments are dropped, so these would look accepted and do nothing (D-183)."""
        sent = [f for f in _CHECK_ONLY if isinstance(args, dict) and args.get(f)]
        if sent:
            raise ValueError(f"a cast cannot carry {', '.join(sent)}; use request_check with skill for that")
        return args


class SuggestedAction(_Args):
    label: str = Field(description=f"One brief line of at most {MAX_ACTION_WORDS} words, with no digits.")
    violent: bool = False
    cost: str | None = Field(default=None, description="A visible cost or risk, in words with no digits.")
    tag: str | None = Field(
        default=None,
        description="An Oath, class, profession or people the character has, when this line is one only they "
        "could choose. A check shows its own stat or skill, so omit the tag for those.",
    )
    check: RequestCheck | None = Field(
        default=None,
        description="The check this action would roll, if it is uncertain; the game shows the modifier and "
        "rolls exactly this when picked. Omit it for talking, asking and looking, which never roll. Before "
        "you omit it for anything else, ask whether a body could slip or fall, whether anyone near could "
        "get a hand in first, and whether the same work has just failed: one yes, and it needs a check.",
    )
    purpose: str | None = Field(
        default=None,
        description="When check names a skill: what the skill does here, one of cast's purposes. Picking the "
        "action then casts it, and the engine sets the difficulty. Or other, when it does none of them. "
        "Leave it out when no skill is named, and for an Odd Gift, which takes no check either.",
    )
    target: str | None = Field(
        default=None, description="With purpose: what the skill works on, as cast's target."
    )
    asks_nobody: bool = Field(
        default=False,
        description="True when the label names a known person but the check asks them for nothing.",
    )
    fight: FightMove | None = Field(default=None, description="During a fight: the move this action makes.")
    opens_fight: bool = Field(
        default=False,
        description="Outside a fight, true on the action that goes straight at a foe who is there: picking "
        "it starts the fight with nothing rolled, and the player then picks a first move from the "
        "fight's menu. No check with it.",
    )
    breaks: str | None = Field(
        default=None,
        description="The id of a sworn Oath this action would break (at most one such action). The game "
        "shows its price, and picking it is a Breach.",
    )
    leads_to: str | None = Field(
        default=None,
        description="Only on the one action that leads back to the due material's `Way back:` thread: that "
        "thread's id, as given there. No action has it when there is no such line, or in a fight.",
    )


class SummarizeScene(_Args):
    """Summarise the scene the save owes, in the scribe step: 2 to 4 plain sentences, at most 80 words, of
    what happened and what was said or promised. Numbers only from that scene."""

    span_start: int = Field(description="The owed scene's first turn, as the step gives it.")
    span_end: int = Field(description="The owed scene's last turn.")
    text: str


class SummarizeChapter(_Args):
    """Summarise the chapter the save owes from its scene summaries, in the scribe step: at most 150 words,
    the threads that still matter first."""

    span_start: int = Field(description="The owed chapter's first turn, as the step gives it.")
    span_end: int = Field(description="The owed chapter's last turn.")
    text: str


class SuggestActions(_Args):
    """Offer 3 to 4 next actions, differing in kind: one non-violent, and one with a visible cost or risk."""

    actions: list[SuggestedAction]
    now: str = Field(
        default="",
        max_length=140,
        description="Always give it: what is going on as the scene ends, in one short sentence with no "
        "digits, such as 'Tam has hold of the rope, and the ferry is pulling away.' The player reads it when "
        "they come back days later, so call the character 'you' and say only what the scene has shown.",
    )
    here: Annotated[list[str], BeforeValidator(listed)] = Field(
        default_factory=list,
        description=f"Always give it: who is there as the scene ends, a list with one entry a person, at "
        f"most {HERE_MOST}, those who matter most first. A known person by their name; anybody else as "
        "'name, what they are', such as 'Osk, the miller's boy', and only by a name the player has read. "
        "An empty list when the character is alone.",
    )
    pressing: bool = Field(
        default=False,
        description="true while the scene ends in the middle of danger or a race against time outside a "
        "fight: a chase, a fire, somebody about to be hurt, minutes that count. The new skills and feats the "
        "player has to choose then wait. false once they could stop and think, also when trouble is only "
        "expected later.",
    )
    calm: bool = Field(
        default=False,
        description="true only when the scene ends at rest inside a town: nobody waits for an answer, "
        "nothing is about to happen, and the character could stay there for days. The page then holds out "
        "a week in town. false on the road, outside the town, or in the middle of anything.",
    )
    scene_need: str | None = Field(
        default=None,
        max_length=160,
        description="What is still undone here, in one plain sentence, such as 'Tam is still under the "
        "cart.' Leave it out when it is as before; an empty string once settled or left behind.",
    )
    aside: bool = Field(
        default=False,
        description="true when the player turned to something else while scene_need still waits.",
    )
    place: list[Annotated[str, Field(max_length=140)]] = Field(
        default_factory=list,
        max_length=2,
        description="What this scene newly showed of where things are and a later one could get wrong: ways "
        "in and out, which side, what is open, shut, broken or gone. Never how a thing is made. "
        "One plain sentence each, such as 'The cellar hatch is behind the bar, and its hinge is snapped.'",
    )
    spot: str = Field(
        default="",
        max_length=whereabouts.SPOT_MOST,
        description="Always give it: where in this place the character is, in two to six words, such as "
        "'On the altar step'.",
    )
    small: str = Field(
        default="",
        max_length=140,
        description="A small thing of this scene worth bringing back much later, if any: a gift, a "
        "joke, a habit, a way two people do something.",
    )
    fall: Literal["", "waits", "told"] = Field(
        default="",
        description="Only while the morning at the mill goes on: told when this scene told the fall.",
    )


class TrialFoeArg(_Args):
    name: str = Field(description="Their name, with no digits.")
    person: bool = Field(default=False, description="true for a person.")
    creature: str = Field(default="", description="For a creature: its sort in the plain singular.")
    affinity: str | None = Field(default=None, description="Its affinity, if it plainly has one.")


class SetTrial(_Args):
    """Say who judges the Trial that opens, where, and what they ask, from the character's own story."""

    witness: str = Field(description="Who judges it, by name.")
    witness_kind: Literal["god", "sovereign", "rift", "people"] = Field(
        description="god, sovereign or rift for a Trial; people for a Crossing."
    )
    place: str = Field(description="Where it is faced, in a few words.")
    asks: str = Field(
        description="What the Witness asks the character to show, in at most 25 words with no digits."
    )
    foe: TrialFoeArg = Field(
        description="The one champion the player may fight instead, from the same story: an equal match for "
        "this character a Tier up."
    )


def _on_own_stat[A: (FightMove, Cast, RequestCheck)](state: GameState, data: GameData, args: A) -> A:
    """The call on the stat it rolls (`traits.rolled_stat`)."""
    stat = rolled_stat(state, data, args.skill, args.stat, args.move if isinstance(args, FightMove) else None)
    return args if stat == args.stat else args.model_copy(update={"stat": stat})


def own_stat(state: GameState, data: GameData, check: dict[str, Any]) -> dict[str, Any]:
    """The same for a check as a dict, such as one an older save holds."""
    if "stat" not in check:
        return check
    return {**check, "stat": rolled_stat(state, data, check.get("skill"), check["stat"], check.get("move"))}


def _named_bonuses(
    state: GameState,
    data: GameData,
    args: RequestCheck,
    move: str | None = None,
    target: str | None = None,
    activating: bool = False,
    extra: tuple[tuple[str, int], ...] = (),
) -> list[tuple[str, int]]:
    """Every bonus on this check, by name. The odds, the roll and the Ledger line all read this one list."""
    category = _category(data, args)
    return [
        *bonuses(state, data, args.stat, args.skill, move, target, activating, category, args.flags),
        *magic.bonuses(state, data, args.skill, move, target, args.stat),
        *settle.bonuses(state, data, move, target),
        *own.attack_bonuses(state, data, move),
        *own.check_bonuses(state, data, own.Check(move, args.skill, target, category)),
        *own_talents.check_bonus(state, data, move),
        *outside_feats.hour_bonus(state, data, args.pay_with_time),
        *legend_fights.check_bonus(state, data, move, args.skill),
        *_speciality_bonus(state, data, args, category),
        *trust.ask_bonus(state, args.asks, args.turned_on),
        *_lead_bonus(state, data, args),
        *_people_bonus(state, data, args, category),
        *beasts.check_bonus(state, data, category),
        *lasting.check_bonus(state, data, args.uses, args.trial_hook is not None),
        *adapted_talents.flee_bonus(state, data, move),
        *trials.help_bonus(state, data, args),
        *extra,
    ]


def named_parts(
    state: GameState,
    data: GameData,
    args: RequestCheck,
    request: CheckRequest,
    bonuses_: Iterable[tuple[str, int]],
) -> list[tuple[str, int]]:
    """What the character brings to a check, by name and in hundredths, before it is rounded and without the
    Tier and the plan: the bonuses, the skill's rank, then the stat. They sum to what `check_odds` rounds, so
    the choice and the roll's line name the same numbers (GAME-02)."""
    found = [*bonuses_]
    if request.skill_rank:
        used = skill_data(state, data, args.skill)
        name = used.name if used else str(args.skill).replace("_", " ").capitalize()
        found.append((f"{name} rank {request.skill_rank}", 5 * request.skill_rank))
    found.append((f"{args.stat.capitalize()} {request.stat}", request.edge))
    total: dict[str, int] = {}
    for label, n in found:  # One trait can add twice (Thornhide in beast form): one part.
        total[label] = total.get(label, 0) + n
    return [(label, n) for label, n in total.items() if n]


def _check_request(
    state: GameState,
    data: GameData,
    args: RequestCheck,
    move: str | None = None,
    target: str | None = None,
    activating: bool = False,
    extra: tuple[tuple[str, int], ...] = (),
    in_fight: bool = False,
    rolls: bool = False,
) -> CheckRequest:
    """`in_fight` is for a fight move alone: a cast hands its purpose on as `move`, and a plain approach can
    be shown while a fight is on. `rolls`: how well it goes decides what it gives, so it always rolls."""
    trials.check_step(state, data, args)
    cast = move is not None and not in_fight  # Its purpose sets how hard it is, so a plan only adds.
    if not cast:
        offers.check_plan(args)
    legend_fights.check_off(state, data, None, skill_data(state, data, args.skill))
    adapted_talents.check_sneak(state, data, _category(data, args))
    overcome = None
    if args.overcome == "oath":
        if not set(state.oaths) - set(state.breached):
            raise Rejected("no unbreached Oath is sworn, so an Oath cannot be the Overcome Condition")
        overcome = OvercomeClaim(OvercomeKind.OATH)
    elif args.overcome == "terrain":
        overcome = OvercomeClaim(OvercomeKind.TERRAIN)
    elif args.overcome == "divine_favor":
        best = max((state.standing.get(g, 0) for g in data.god_ids()), default=0)
        overcome = OvercomeClaim(OvercomeKind.DIVINE_FAVOR, standing=best)
    found = _named_bonuses(state, data, args, move, target, activating, extra)  # First: a lead refuses here.
    other = args.job is not None or args.grudge is not None or args.trial_hook is not None
    if other and args.vow is not None and vows.is_last(vows.find(state, args.vow)):
        raise Rejected("this is the vow's last roll: it cannot settle a job, a grudge or a Trial as well")
    if args.grudge is not None and (args.vow is not None or args.job is not None):
        raise Rejected("one roll never pays twice: it settles the grudge, or it is for the vow or the job")
    if args.study is not None:
        bestiary.check_study(state, data, args.study, args.challenge_tier)
    if args.job is not None:
        jobs.check_terms(state, args.job, args.difficulty, args.challenge_tier)
    if args.vow is not None:
        vows.check_terms(state, data, args.vow, args.difficulty, args.challenge_tier)
    if args.grudge is not None:
        grudges.check_talk(state, args.grudge, args.difficulty, args.challenge_tier)
    outside = not in_fight and not args.trial and args.trial_hook is None
    sure, no_failure = _basic(state, data, args, rolls or move is not None) if outside else (False, False)
    return CheckRequest(
        difficulty=args.difficulty,
        stat=state.stats[args.stat],
        skill_rank=state.usable_skills.get((args.skill or "").lower(), 0),
        actor_tier=state.tier,
        challenge_tier=args.challenge_tier,
        approach=args.approach,
        overcome=overcome,
        bonus=sum(amount for _, amount in found),
        outside=outside,
        sure=sure,
        no_failure=no_failure,
        without=args.without_plan if args.plan and not cast else None,
        planned=outside
        and (
            bool(args.plan)
            if cast
            else offers.adds(args.model_dump(include={"plan", "without_plan", "difficulty"}))
        ),
    )


def _basic(state: GameState, data: GameData, args: RequestCheck, rolls: bool) -> tuple[bool, bool]:
    """Whether a check outside a fight succeeds with no roll, or can't fail: a Routine one on a thing below
    the character's Tier (D-239). Whoever is good at it just does it; for anyone else it costs something at
    worst, and so it does for a cast or a craft (`rolls`). Not where a check pays or sets its own terms, and
    not where a person is asked, who may say no."""
    own_terms = (args.trial_hook, args.job, args.vow, args.grudge, args.study, args.asks)
    if args.trial or args.find_companion or any(term is not None for term in own_terms):
        return False, False
    if args.difficulty is not Difficulty.ROUTINE or args.challenge_tier >= state.tier:
        return False, False
    good = not rolls and _good_at(state, data, args)
    return good, not good


def _good_at(state: GameState, data: GameData, args: RequestCheck) -> bool:
    """At the Tier's usual stat or above, or trained: a named skill, or this kind of check's own skill, its
    speciality, or a trait, title, charm or profession that adds to it."""
    category, skills = _category(data, args), state.usable_skills
    trained = any(skills.get((name or "").lower(), 0) for name in (args.skill, category))
    adds = bonuses(state, data, args.stat, None, category=category)
    adds += _speciality_bonus(state, data, args, category) + _people_bonus(state, data, args, category)
    return state.stats[args.stat] >= par(state.tier) or trained or sum(n for _, n in adds) > 0


def _lead_bonus(state: GameState, data: GameData, args: RequestCheck) -> list[tuple[str, int]]:
    """The bonus of a lead a week gave on a thread (MF.S10, D-178)."""
    if args.follows is None:
        return []
    if args.trial_hook is not None or args.job is not None or args.grudge is not None:
        raise Rejected("follows does not go with a Trial, a job or a grudge")
    hook = next((h for h in state.hooks if h.id == args.follows and h.lead and not h.resolved), None)
    if hook is None or data.weeks is None:
        raise Rejected(f"the character holds no lead on hook {args.follows}")
    return [("Your lead", data.weeks.lead_bonus)]


def _speciality_bonus(
    state: GameState, data: GameData, args: RequestCheck, category: str | None
) -> list[tuple[str, int]]:
    """A named speciality of the check's category adds 5 a rank on top of the category's own (S6, D-105)."""
    if args.speciality is None:
        return []
    key = args.speciality.strip().lower()
    if (skill := people_skill.of(state, data)) is not None and skill.id == key:
        if not state.specialities.get(key):
            raise Rejected(f"train {skill.name} before using it")
        if state.fight is not None or category not in skill.uses:
            raise Rejected(f"{skill.name} helps only outside a fight, with {' or '.join(skill.uses)}")
        return [(skill.name, SPECIALITY_BONUS)]
    found = data.speciality_of(key)
    if found is None:
        raise Rejected(f"unknown speciality: {args.speciality}")
    if found.category != category:
        raise Rejected(f"{found.name} belongs to the {found.category} category, not {category or 'none'}")
    rank = state.specialities.get(found.id, 0)
    return [(found.name, SPECIALITY_BONUS * rank)] if rank else []


def _people_bonus(
    state: GameState, data: GameData, args: RequestCheck, category: str | None
) -> list[tuple[str, int]]:
    """The trait of the character's people (D-309)."""
    trial = args.trial or args.trial_hook is not None
    return people_trait.bonus(state, data, category, args.people_trait, trial)


def _category(data: GameData, args: RequestCheck) -> str | None:
    """The check's everyday skill (G-14): named, or the skill used when it is one, or none."""
    everyday = data.everyday_ids()
    if args.category is not None:
        if args.category.lower() not in everyday:
            raise Rejected(f"category must be an everyday skill: {', '.join(everyday)}")
        return args.category.lower()
    skill = (args.skill or "").lower()
    return skill if skill in everyday else None


@dataclass(frozen=True, slots=True)
class CheckTerms:
    """A stored action's check as it would roll now: what the odds and the reasons beside them both read."""

    odds: CheckOdds
    args: RequestCheck | None = None  # None for an Odd Gift, which has no check.
    request: CheckRequest | None = None  # None when `sure` says why it never rolls.
    found: tuple[tuple[str, int], ...] = ()
    person: str | None = None  # Whom a request or a persuading cast is aimed at.
    in_fight: bool = False  # A fight move, whose tier is a foe's; a plain check suggested mid-fight is not.
    sure: str = ""
    second: tuple[str, str] | None = None  # A second roll: which kind, and the skill that gives it (MF7).


def check_terms(state: GameState, data: GameData, check: dict[str, Any]) -> CheckTerms:
    """The one reading of a stored action's check: a fight move, a cast or a plain check (GAME-02)."""
    if "move" in check:
        move = _to_hardest(state, data, FightMove.model_validate(check))
        if (held := answers.asked(state)) is not None:  # MF7: it has been rolled already.
            answers.check(state, data, move, held)
            return _never_rolls(held.outcome, None, "you have rolled for this already")
        state = talent_ways.using(state, data, move)  # What is said of a Talent changes the odds too (D-257).
        args = _fight_terms(state, data, move)
        if move.long == "begin" and not casting.unseen(state):
            return _never_rolls(Outcome.SUCCESS, args, "beginning a spell never needs a roll")
        if move.move == "flee":
            skill = skill_data(state, data, move.skill)
            how = way_out.way(state, data, skill, move.choice)
            if how == way_out.STAYS:  # A step never rolls (D-112).
                return _never_rolls(Outcome.SUCCESS, args, "this move never needs a roll")
            if how == way_out.TRIES:  # What lets a flight skip its roll is not for one that stays (MF16).
                return _rolled_terms(state, data, args, move.move, move.target, in_fight=True)
            if how == way_out.OUT:  # Nor does a sure flight (D-103 (8)).
                return _never_rolls(Outcome.TRIUMPH, args, "this escape cannot fail")
            if grudges.in_fight(state) is not None:  # Nor running from a grudge (MF.S7).
                return _never_rolls(Outcome.TRIUMPH, args, "you can always run from an old enemy")
            if rare_field.still(state):
                return _never_rolls(Outcome.TRIUMPH, args, "nobody moves to stop you")
        if move.trick is not None:  # What makes a skill's own move sure is no part of it (D-254).
            if unique_kept.tooled(state):  # D-261.
                return _never_rolls(Outcome.SUCCESS, args, "the thing you made is just right for it")
            extra, at = fight_tricks.extra(move.trick, data, state), args_target(data, move)
            return _rolled_terms(state, data, args, move.move, at, extra=extra, in_fight=True)
        by = own.sure(state, data, move.move, move.skill, move.target)  # MF7.
        if by := by or unique_kept.sure(state, move.move):  # D-261.
            return _never_rolls(SURE.get(move.move, Outcome.SUCCESS), args, f"{by} always works")
        called = talents.called(state, data, move)
        act = talents.act_of(called) if called is not None else None
        if called is not None and act in talent_moves.NO_ROLL:
            why = f"{called.label} never misses" if move.move == "attack" else f"{called.label} sees to it"
            return _never_rolls(talent_moves.NO_ROLL[act], args, why)
        third = mix_talents.third(state, data, skill_data(state, data, move.skill))
        if move.long != "begin" and third is not None:
            said = f"{third.label}: the third affinity in three turns"
            return _never_rolls(Outcome.TRIUMPH, args, said)
        if (follows := new_talents.follows(state, data, move)) is not None:
            return _never_rolls(Outcome.SUCCESS, args, f"{follows.label}: the foe has just been tricked")
        activating = move.trait and state.fight is not None and not state.fight.trait_used
        more = own.choice_bonus(state, data, skill_data(state, data, move.skill), move.choice)  # MF16.
        more = (*more, *settle.offer_bonus(data, move.offer))
        return _rolled_terms(state, data, args, move.move, move.target, activating, more, in_fight=True)
    if "purpose" in check and check.get("formula"):
        _pair(state, data, Cast.model_validate(check))
    if "purpose" in check and _is_unique_gift(state, data, check.get("skill"), check["purpose"]):
        unique_parts.check_gift(state, data)
        return _never_rolls(Outcome.SUCCESS, None, "your gift never fails")
    if "purpose" in check and str(check.get("skill", "")).lower() == GIFT:
        _gift_terms(state, data, Cast.model_validate(check))
        return _never_rolls(Outcome.SUCCESS, None, "your Odd Gift never fails")
    if "purpose" in check and str(check.get("skill", "")).lower() == legend_rolls.WAY:
        legend_rolls.way_terms(state, data, str(check["purpose"]))
        return _never_rolls(Outcome.SUCCESS, None, "there is always another way")
    if "purpose" in check and str(check["purpose"]).lower() == talent_days.HOLD:
        talent_days.hold_terms(state, data, str(check.get("skill", "")))
        return _never_rolls(Outcome.SUCCESS, None, "holding a spell needs no roll")
    if "purpose" in check and str(check["purpose"]).lower() == USE:
        _use_terms(state, data, Cast.model_validate(check))
        return _never_rolls(Outcome.SUCCESS, None, "this never needs a roll")
    if "purpose" in check and str(check["purpose"]).lower() == offers.OTHER:
        _other_terms(state, data, Cast.model_validate(check))
        return _never_rolls(Outcome.SUCCESS, None, "nothing here could fail")
    if "purpose" in check:
        cast = Cast.model_validate(check)  # The purpose rides as the move, for a purpose_bonus Talent.
        args = _cast_terms(state, data, cast)[0]
        person = cast.target if cast.purpose.lower() == "persuade" else None
        return _rolled_terms(state, data, args, cast.purpose.lower(), extra=_woven(data, cast), person=person)
    plain = _on_own_stat(state, data, RequestCheck.model_validate(check))
    _named_price(state, data, plain)  # Refused here when it can't be paid.
    rested = _rested(state, data, plain)
    return _rolled_terms(state, data, plain, extra=rested, person=plain.asks)


def _rested(state: GameState, data: GameData, args: RequestCheck) -> tuple[tuple[str, int], ...]:
    return () if args.trial else home.rested_bonus(state, data, args.trial_hook)


SURE = {"flee": Outcome.TRIUMPH}  # What a move that needs no roll comes to; anything else is a Success (MF7).


def _never_rolls(outcome: Outcome, args: RequestCheck | None, why: str) -> CheckTerms:
    return CheckTerms(CheckOdds(outcome, 0, False, None), args, sure=why)


def _rolled_terms(
    state: GameState,
    data: GameData,
    args: RequestCheck,
    move: str | None = None,
    target: str | None = None,
    activating: bool = False,
    extra: tuple[tuple[str, int], ...] = (),
    person: str | None = None,
    in_fight: bool = False,
) -> CheckTerms:
    request = _check_request(state, data, args, move, target, activating, extra, in_fight)
    found = tuple(_named_bonuses(state, data, args, move, target, activating, extra))
    odds = check_odds(request)
    lucky, paid = _luck(state, data, args, move, target), _twice(args) or unique_kept.twice(state)
    second = None
    if (paid or lucky) and odds.chance is not None and legend_rolls.roll_to_use(state) is None:
        second = (own.TWICE, paid) if paid or lucky is None else (lucky[0], lucky[2].name)
    return CheckTerms(odds, args, request, found, person, in_fight, second=second)


class _FightCheck(RequestCheck):
    """A fight move's check, with what the engine alone says of it."""

    twice: str = ""  # The Talent by which it rolls twice, and the better counts (Pay Double, D-257).


def _twice(args: RequestCheck) -> str:
    return args.twice if isinstance(args, _FightCheck) else ""


def _luck(
    state: GameState, data: GameData, args: RequestCheck, move: str | None, target: str | None
) -> tuple[str, Path, OwnThing] | None:
    """What rolls this check twice, or again if it fails, with twice first (MF7)."""
    check = own.Check(move, args.skill, target, _category(data, args))
    for kind in (own.TWICE, own.AGAIN):
        if found := own.luck(state, data, check, kind):
            return kind, *found
    return None


def _roll(
    sim: Simulation,
    request: CheckRequest,
    args: RequestCheck,
    move: str | None,
    target: str | None,
    seen: int | None = None,
) -> tuple[CheckResult, dict[str, Any]]:
    """The roll, with a second one where a skill gives it: twice and the better counts, or again after a
    failure (MF7). One kept roll or a check the tier gap decides takes no second. A roll the
    player has `seen` (Know the Outcome) is the first. The words for `check_resolved` name the skill."""
    result = resolve_check(sim.rng, request) if seen is None else resolve_check(sim.rng, request, seen)
    lucky, bought = _luck(sim.state, sim.rules.data, args, move, target), _twice(args)
    paid = bought or unique_kept.twice(sim.state)  # D-261.
    if (lucky is None and not paid) or result.automatic:
        return result, {}
    kind, name = (own.TWICE, paid) if paid or lucky is None else (lucky[0], lucky[2].name)
    if kind == own.AGAIN and result.outcome is not Outcome.FAILURE:
        return result, {}
    other = resolve_check(sim.rng, request)
    if lucky is not None and not paid:
        lucky[1].lucky(sim, lucky[2], own.Check(move, args.skill, target, _category(sim.rules.data, args)))
    order = [*Outcome]  # Worst first.
    best = max(result, other, key=lambda r: (order.index(r.outcome), -(r.roll or 0)))
    both = {"both": True} if bought and {result.outcome, other.outcome} <= set(magic.CLEAN) else {}
    return best, {"second": {"name": name, "kind": kind}, **both}


def _saved(
    sim: Simulation, request: CheckRequest, result: CheckResult, check: own.Check
) -> tuple[CheckResult, dict[str, Any]]:
    """The result once a rule has saved a failure by little, if one does (MF16), and what `check_resolved`
    says of it."""
    state, data = sim.state, sim.rules.data
    failed = result.outcome is Outcome.FAILURE and not request.no_failure
    if not failed or result.roll is None or result.chance is None:
        return result, {}
    if (found := own.near(state, data, check)) is None:
        return _by_favour(sim, result)
    rule, row, near = found
    if outcome_for(result.chance + near, result.roll) is Outcome.FAILURE:
        return _by_favour(sim, result)
    rule.lucky(sim, row, check)
    return replace(result, outcome=Outcome.SUCCESS_AT_COST), {"saved_by": row.name}


def _by_favour(sim: Simulation, result: CheckResult) -> tuple[CheckResult, dict[str, Any]]:
    """Favour (D-261): a failure in the fight becomes a success at a cost, once."""
    if not unique_kept.favour(sim.state):
        return result, {}
    return replace(result, outcome=Outcome.SUCCESS_AT_COST), {"saved_by": "Favour", "favour": True}


def check_preview(state: GameState, data: GameData, check: dict[str, Any]) -> CheckOdds:
    """What a stored action's check would roll with right now, for the screen (D-036)."""
    return check_terms(state, data, check).odds


def check_said(
    state: GameState, data: GameData, said: str, check: dict[str, Any], used: frozenset[str] = frozenset()
) -> None:
    """Refuse a check the player's own words rule out: one on a move offered with no roll, or one that does
    not say what they added to it (MF8.S4); and one that names an approach nobody showed, or a spell for a
    roll that is not its own (D-242). `used`: `used_already` this turn. What never rolls is no roll."""
    if check_terms(state, data, check).sure:
        return
    offers.refuse_roll(state, said)
    offers.check_added(state, said, str(check.get("added") or ""))
    offers.check_idea(state, check, said)
    _check_own_roll(state, data, check, used)
    if check.get("trial"):
        trials.check_plan(state, said, RequestCheck.model_validate(check))


def used_already(events: Iterable[tuple[str, dict[str, Any]]]) -> frozenset[str]:
    """The skills these events of a turn used with no roll."""
    free = (USE, offers.OTHER)
    return frozenset(p["skill"] for kind, p in events if kind == "skill_spent" and p.get("purpose") in free)


def _check_own_roll(
    state: GameState, data: GameData, check: dict[str, Any], used: frozenset[str] = frozenset()
) -> None:
    """A spell's rank helps only the roll that is the spell (D-242): not what is asked of someone, nor what
    follows once it has worked. A `cast` is always the spell's own roll."""
    skill = None if "purpose" in check else skill_data(state, data, check.get("skill"))
    if skill is None or skill.pool is None:
        return
    if skill.id in used:
        raise Rejected(f"{skill.name} has worked already, so this roll is not the spell: drop skill")
    if check.get("asks"):
        raise Rejected(
            f"asking someone is not {skill.name}'s own roll: drop skill, or cast it to persuade if it can"
        )


def check_tool(check: dict[str, Any]) -> str:
    """The check-step tool a stored or chosen check belongs to: a fight move, a cast or a plain check."""
    if "move" in check:
        return "fight_move"
    return "cast" if "purpose" in check else "request_check"


def _named_price(
    state: GameState, data: GameData, args: RequestCheck
) -> tuple[Skill, str | None, int] | None:
    """The spell or stamina skill a plain check names and what it is paid with (D-242), None when it names
    none, or Rejected when it can't be paid. In a fight nothing is: skills ride `fight_move` there."""
    if state.fight is not None:
        return None
    skill = skill_data(state, data, args.skill)
    if skill is None or skill.pool is None:
        if args.pay_with_stamina or args.pay_with_hp or args.pay_with_coin or args.pay_with_time:
            raise Rejected("this check names no skill with a cost to pay")
        return None
    if skill.id not in state.usable_skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    if weapon_magic.makes(skill):  # Outside a fight it never fails (D-319).
        raise Rejected(
            f"{skill.name} needs no roll outside a fight: cast {skill.id} with purpose other and the shape "
            f"in target ({', '.join(weapon_shapes(state, data, skill))}), and tell it as done. If something "
            "else is uncertain, such as a blow with the weapon, that roll names no skill"
        )
    return skill, *_outside_price(state, data, skill, args)


def outside_price(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """What the skill of a plain check or a cast costs outside a fight, in words; empty for no cost, and for a
    changed spell, whose own text says it."""
    skill = skill_data(state, data, check.get("skill"))
    if state.fight is not None or "move" in check or check.get("weave") or skill is None:
        return ""
    args = (Cast if "purpose" in check else RequestCheck).model_validate(check)
    pool, cost = _cast_price(state, data, skill, args)
    return _price_words(pool, cost) if pool and cost else ""


def _request_check(sim: Simulation, args: RequestCheck) -> dict[str, Any]:
    if sim.state.fight is not None:
        raise Rejected("in a fight, the player's action is a fight_move")
    args = _on_own_stat(sim.state, sim.rules.data, args)
    if (named := _named_price(sim.state, sim.rules.data, args)) is None:
        return _plain_check(sim, args)
    skill, pool, cost = named

    def act() -> dict[str, Any]:
        paid = _pay_outside(sim, skill, args, pool, cost, CHECK)
        result = _plain_check(sim, args)
        rare_field.wish_over(sim, skill.id)
        if refunded := _refund(sim, skill, *paid, Outcome(result["outcome"])):
            result["refund"] = refunded
        return result

    return _undone_if_refused(sim, act)


def _plain_check(sim: Simulation, args: RequestCheck) -> dict[str, Any]:
    offers.check_added(sim.state, sim.said, args.added)
    if args.trial:
        return _trial_step(sim, args)
    if args.flags and sim.flagged_check:
        raise Rejected("one search or wilds check a turn")
    if args.trial_hook is not None:
        _trial_terms(sim, args)
    if args.study is not None and sim.studies:
        raise Rejected("one study a turn")
    if args.job is not None and sim.job_checks:
        raise Rejected("one job check a turn")
    if args.vow is not None and sim.vow_checks:
        raise Rejected("one roll a turn for a vow")
    if args.find_companion:
        companion.check_search(sim, args.difficulty, args.challenge_tier)
    if args.grudge is not None and sim.grudge_checks:
        raise Rejected("one try a turn to end a grudge")
    rested = _rested(sim.state, sim.rules.data, args)
    result = roll_check(sim, args, extra=rested)
    sim.plain_checks.add(result["check_id"])
    if rested and not result["automatic"]:  # What never rolls had no use for it.
        sim.emit("rested_spent", {})
    if args.uses is not None:
        lasting.spend(sim, args.uses, "check")
    if args.follows is not None:
        sim.emit("lead_spent", {"hook_id": args.follows})
    if args.job is not None:
        sim.job_checks[result["check_id"]] = args.job
    if args.grudge is not None:
        sim.grudge_checks[result["check_id"]] = args.grudge
    if args.vow is not None:
        sim.vow_checks[result["check_id"]] = args.vow
        result["summary"] = vows.roll_words(sim, args.vow, Outcome(result["outcome"]))
    if args.study is not None:
        sim.studies[result["check_id"]] = (args.study, args.challenge_tier)  # A reroll settles it again.
        result["summary"] = bestiary.study(sim, args.study, args.challenge_tier, Outcome(result["outcome"]))
    if args.asks is not None:
        asked = trust.known(sim.state, args.asks)
        sim.asked[result["check_id"]] = asked.id
        rare_story.seen(sim, asked)  # They have seen the character alive (False Death, D-208).
    if args.find_companion:
        sim.search_check = (result["check_id"], sim.state.day)
        result["summary"] = companion.search_words(sim, Outcome(result["outcome"]))
    if args.trial_hook is not None:
        sim.trial_checks[args.trial_hook] = result["check_id"]
    sim.flagged_check = sim.flagged_check or bool(args.flags)
    return result


def _trial_step(sim: Simulation, args: RequestCheck) -> dict[str, Any]:
    """One step of an Ascension Trial or a Crossing (MF8.S10, D-233)."""
    if any(t == "trial_step" for t, _ in sim.events):
        raise Rejected("one step of a Trial a turn")
    trials.check_plan(sim.state, sim.said, args)
    return trials.settle(sim, args, roll_check(sim, args))


def _set_trial(sim: Simulation, args: SetTrial) -> dict[str, Any]:
    sort = args.foe.creature.strip() or None
    if args.foe.person == (sort is not None):
        raise Rejected(f"say what creature {args.foe.name} is (creature), or person: true for a person")
    foe = TrialFoe(name=args.foe.name, creature=sort, affinity=args.foe.affinity)
    return trials.open_as(sim, args.witness, args.witness_kind, args.place, args.asks, foe)


def _trial_terms(sim: Simulation, args: RequestCheck) -> None:
    """A Trial check: an open trial hook from an earlier turn, Hard, one tier up, the class's primary stat."""
    state, data = sim.state, sim.rules.data
    hook = next((h for h in state.hooks if h.id == args.trial_hook and h.oath_request == "trial"), None)
    if hook is None or hook.resolved:
        raise Rejected(f"hook {args.trial_hook} is not an open Trial")
    if hook.turn == sim.turn:
        raise Rejected("a Trial is faced in a turn after it arrives")
    if args.trial_hook in sim.trial_checks:
        raise Rejected("the Trial has already been tested this turn")
    cls = data.class_of(state.class_id)
    if args.difficulty is not Difficulty.HARD or args.challenge_tier != state.tier + 1:
        raise Rejected(f"a Trial check is hard at challenge_tier {state.tier + 1}")
    if cls is not None and args.stat != cls.primary:
        raise Rejected(f"a Trial check uses the class's primary stat, {cls.primary}")
    top = affinity.primary_stat(state, data) if affinity.on(state) else None
    if top is not None and args.stat != top:  # The top awake affinity's stat (MA.S1).
        raise Rejected(f"a Trial check uses your strongest affinity's stat, {top}")


def roll_check(
    sim: Simulation,
    args: RequestCheck,
    move: str | None = None,
    target: str | None = None,
    extra: tuple[tuple[str, int], ...] = (),
    in_fight: bool = False,
    rolls: bool = False,
) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    offers.refuse_roll(state, sim.said)
    request = _check_request(state, data, args, move, target, extra=extra, in_fight=in_fight, rolls=rolls)
    category = _category(sim.rules.data, args)
    found = _named_bonuses(state, sim.rules.data, args, move, target, extra=extra)
    skill_rank = request.skill_rank
    kept = legend_rolls.roll_to_use(state)
    seen = adapted_talents.next_roll(state) if kept is None else None  # Know the Outcome (D-216).
    again = unique_kept.next_roll(state) if kept is None and seen is None else None  # Refrain (D-261).
    second: dict[str, Any] = {}
    if kept is None:
        result, second = _roll(sim, request, args, move, target, again if seen is None else seen)
    else:
        result = resolve_check(sim.rng, request, kept)
    check_id = f"c{state.checks_made + 1}"
    result, saved = _saved(sim, request, result, own.Check(move, args.skill, target, category))
    result, luck = legend_rolls.settle_roll(sim, check_id, result, kept)
    sim.checks[check_id] = result.outcome
    sim.check_requests[check_id] = request
    event = {
        "check_id": check_id,
        "stat": args.stat,
        "stat_value": state.stats[args.stat],
        "skill": args.skill,
        "skill_rank": skill_rank,
        "difficulty": args.difficulty.value,
        "challenge_tier": args.challenge_tier,
        "approach": args.approach.value,
        "stakes": args.stakes,
        "tier_gap": result.tier_gap,
        "chance": result.chance,
        "roll": result.roll,
        **({} if result.modifier is None else {"modifier": result.modifier, "needed": result.needed}),
        "outcome": result.outcome.value,
        "complication": result.complication,
        "automatic": result.automatic,
        "overcome_applied": result.overcome_applied,
        **luck,
        **second,
        **saved,
    }
    if args.without_plan is not None and args.credited(odds := check_odds(request)):
        event |= {"plan": args.plan, "without_plan": args.without_plan.value}
        event |= {"plan_adds": odds.plan} if odds.plan else {}
        if steps := plan_steps(request, odds):
            event["plan_steps"] = steps
    if args.grave:
        event["grave"] = True
    if category:
        event["category"] = category
    if not in_fight and move is not None and data.purpose_of(move) is not None:
        event["purpose"] = move  # A spell cast outside a fight, for what (`_cast`).
    if args.speciality:
        event["speciality"] = args.speciality.strip().lower()
    if found:
        event["bonuses"] = [[name, amount] for name, amount in found]
        if in_fight and result.modifier is not None:  # A typed move had no choice to name them (D-266).
            named = {name for name, _ in found}
            brought = in_steps(named_parts(state, data, args, request, found))
            event["bonus_steps"] = [[name, n] for name, n in brought if name in named]
    sim.emit("check_resolved", event)
    if category and state.finishes and not result.automatic:
        charm = data.item_of(state.equipped.get("charm", ""))
        if charm and charm.check == category:
            equipment.trigger(sim, "charm")
    if seen is not None and not result.automatic:
        adapted_talents.roll_used(sim)
    doubled = second.get("second", {}).get("name") == unique_kept.DOUBLE
    repeated = again is not None and not result.automatic
    unique_fights.rolled(sim, result.roll, doubled=doubled, again=repeated, saved="favour" in saved)
    own.rolled(sim, own.Check(move, args.skill, target, category))
    finds = args.search or args.wilds or args.study is not None
    asks = args.asks is not None or move == "persuade"
    learns = adapted_talents.half_right(sim, result.outcome, category, move, finds, asks)
    return {
        "check_id": check_id,
        "outcome": result.outcome.value,
        "complication": result.complication,
        "automatic": result.automatic,
        **({"learns": learns} if learns else {}),
    }


def _rest_helps(state: GameState) -> bool:
    return bool(
        state.wounds
        or state.trial_recovery
        or state.mana_spent
        or state.stamina_spent
        or state.cooldowns
        or state.strains
        or state.exhausted
        or limits.burnt(state)
    )


def _can_rest_here(sim: Simulation) -> None:
    """Refuse a rest inside a rift, except in the scene that tells the end of the rift's own story."""
    if sim.state.rift is not None and not story_loop.tells_its_end(sim):
        raise Rejected(
            "nobody can rest or pass days inside a rift; leave_rift first. A night in there gives nothing "
            "back, and the player hears that before the night, not after: say it in the scene and stop "
            "there, or, when they know it already and sleep all the same, tell the night with span hours"
        )


def _sleep(sim: Simulation, reason: str) -> None:
    """A full rest, to the next morning (D-223), and what sleeping at home leaves (D-176)."""
    sim.rested = True
    keeps = own_talents.keeps_sleeping(sim.state, sim.rules.data)
    pass_time(sim, night_minutes(sim.state.minutes), "rest", reason)
    if keeps is not None:  # Carry Over, way 1 (D-257).
        sim.emit("own_kept", {"path": keeps})
    lasting.clear(sim, "rest")
    home.after_rest(sim)
    talent_days.after_rest(sim)


def full_rest(sim: Simulation, reason: str) -> None:
    """A whole full rest: the night, what it heals, and the shrine it may record (G-15, G-45)."""
    if _rest_helps(sim.state):
        _change_hp(sim, ApplyEffect(kind="heal", source="rest", reason=reason))
    else:
        _sleep(sim, reason)
    record_shrine(sim)


def days_in_bed(sim: Simulation, days: int, reason: str) -> None:
    """Days that end on the morning of the last one's date, their last night a full rest."""
    awake = (sim.state.day + days) * MINUTES_PER_DAY - REST_MINUTES - sim.state.minutes
    if awake > 0:  # One day, begun late at night, is only the sleep.
        pass_time(sim, awake, "days", reason)
    full_rest(sim, reason)


def _apply_effect(sim: Simulation, args: ApplyEffect) -> dict[str, Any]:
    done = _change_hp(sim, args)
    if args.source == "rest":  # A full rest called this way ends with the offers it owes too.
        done |= rested(sim)
        own.rested(sim)
    return done


def _change_hp(sim: Simulation, args: ApplyEffect) -> dict[str, Any]:
    state = sim.state
    table = sim.rules.data.rewards
    if state.fight is not None and (args.kind == "damage" or args.source == "rest"):
        raise Rejected("in a fight, the exchange sets the damage, and nobody rests")
    if args.kind == "damage":
        if state.downed:
            raise Rejected("the character is already Downed")
        if args.source in sim.checks:
            if args.source in sim.damaged_by:
                raise Rejected(f"{args.source} has already caused damage")
            percent = table.damage_percent.get(sim.checks[args.source].value)
            if percent is None:
                raise Rejected(f"{args.source} succeeded, so it causes no damage")
            sim.damaged_by.add(args.source)
        elif args.source.startswith("hazard:"):
            lasting.check_hazard(state, sim.rules.data, args.source)
            own.check_hazard(state, sim.rules.data, args.source.removeprefix(lasting.HAZARD))
            percent = table.damage_percent["hazard"]
        else:
            raise Rejected("source must be a check_id from this turn or hazard:<name>")
        whole = math.ceil(state.max_hp * percent / 100)
        amount = min(rare_story.share_harm(sim, whole), state.hp)  # Blood Kin, from any distance (D-208).
        if amount >= state.hp and outside_feats.stands(sim):  # A last stand outside fights (D-257).
            amount = state.hp - 1
    else:
        if state.wounds == 0 and not (args.source == "rest" and _rest_helps(state)):
            raise Rejected("the character has no wounds to heal")
        effects.check_healing(state)
        if args.source == "rest":
            if sim.rested:
                raise Rejected("the character has already rested this turn")
            _can_rest_here(sim)
            if awake := stories.before_the_night(sim):
                return {"no_time_passed": awake}
            day_away.passes(sim)
            story_loop.out_at_the_end(sim)
            amount = state.wounds
            _sleep(sim, args.reason)
        elif args.source.startswith("aid:"):
            allies.check_aid(state, sim.rules.data)
            amount = min(math.ceil(state.max_hp * table.heal_percent["aid"] / 100), state.wounds)
        else:
            raise Rejected("source must be rest or aid:<name>")
    helped = {"fight_aid": True} if state.fight is not None and args.source.startswith("aid:") else {}
    row = {"kind": args.kind, "amount": amount, "source": args.source, "reason": args.reason}
    sim.emit("effect_applied", {**row, **helped})
    if args.kind == "damage" and state.hp == 0:
        weapon_magic.end(sim, "you went down")
        sim.emit("downed", {"reason": args.reason})
    return {"kind": args.kind, "hp": state.hp, "max_hp": state.max_hp, "downed": state.downed}


def _grant_xp(sim: Simulation, args: GrantXp) -> dict[str, Any]:
    state = sim.state
    table = sim.rules.data.rewards
    if state.level == 0 and not state.unwritten:
        raise Rejected("no XP before the character exists or awakens")
    if any(t == "beat_recorded" and "job" in p and p["outcome"] == "done" for t, p in sim.events):
        raise Rejected("a job was paid this turn, XP and all; grant none for it")
    if vows.keeping(sim):
        raise Rejected("a vow is kept this turn and the engine pays its XP; grant none for it")
    if settle.gave_in(sim):
        raise Rejected("a foe gave in this turn and the engine sees to its XP; grant none for it")
    if grudges.talked_round(sim):
        raise Rejected("a grudge ends this turn and the engine pays its XP; grant none for it")
    if any(t == "rift_closed" for t, _ in sim.events):
        raise Rejected("a rift closed this turn and the engine paid its XP; grant none for it")
    if any(t == "fight_ended" for t, _ in sim.events):
        raise Rejected("a fight ended this turn and its foes already paid their XP; grant none for the fight")
    amount = scaled_xp(table.xp[args.kind], state, sim.rules.data)  # Larger at higher tiers (D-014, D-134).
    if sim.xp_this_turn + amount > xp_cap(state, sim.rules.data):
        raise Rejected("this turn has reached its XP limit")
    sim.xp_this_turn += amount
    leveled = gain_xp(sim, amount, args.kind, args.reason)
    return {
        "kind": args.kind,
        "level": state.level,
        "leveled_up": leveled,
        "trial_required": state.trial_ready,
    }


def _adjust_standing(sim: Simulation, args: AdjustStanding) -> dict[str, Any]:
    if any(args.entity.casefold() in (n.id, n.name.casefold()) for n in sim.state.npcs):
        raise Rejected(f"{args.entity} is a person; use remember_deed")
    sim.count_call("adjust_standing", MAX_STANDING_PER_TURN)
    if args.witness == "none":
        sim.emit("rumour_recorded", {"text": f"{args.entity}: {args.reason}"})
        return {
            "rumour": True,
            "note": "No witness, so this spreads as a rumour and Standing does not change.",
        }
    delta = sim.rules.data.rewards.standing[args.kind] * (1 if args.direction == "+" else -1)
    change_standing(sim, args.entity, delta, args.reason)
    sim.standing_causes.add(args.entity)
    if (
        args.kind in ("notable", "grave")
        and args.direction == "+"
        and args.entity in sim.rules.data.god_ids()
    ):
        sim.witnessed_gains.add(args.entity)
    after_standing_gain(sim, args.entity, args.kind, args.direction, args.witness)  # Notice (D-059).
    return {"entity": args.entity, "rumour": False}


def _advance_time(sim: Simulation, args: AdvanceTime) -> dict[str, Any]:
    state = sim.state
    minutes_each, most = _SPANS[args.span]
    more: dict[str, str] = {}
    if state.fight is not None and args.span != "minutes":
        raise Rejected("a fight takes minutes; end it first")
    if args.count > most:
        raise Rejected(f"at most {most} {args.span} in one call")
    sleeps = args.span in ("rest", "short_rest", "day", "days")
    if sleeps:
        _can_rest_here(sim)
    if args.span == "rest" and sim.rested:
        raise Rejected("the character has already rested this turn")
    short = sim.rules.data.rewards.short_rest
    if args.span == "short_rest" and state.short_rests >= short.per_full_rest:
        raise Rejected(f"at most {short.per_full_rest} short rests between full rests; rest fully first")
    if args.span in ("rest", "day", "days") and (awake := stories.before_the_night(sim)):
        return {"no_time_passed": awake}
    sim.count_call("advance_time", MAX_TIME_CALLS_PER_TURN)
    if args.span in ("rest", "day", "days"):
        day_away.passes(sim)
    if sleeps:
        story_loop.out_at_the_end(sim)
    if args.span == "short_rest":
        pass_time(sim, SHORT_REST_MINUTES, args.span, args.reason)
        outside_feats.short_rest(sim, args.reason)
    elif args.span == "rest":
        full_rest(sim, args.reason)
        more = rested(sim)
        own.rested(sim)
    else:
        pass_time(sim, minutes_each * args.count, args.span, args.reason)
    date = date_of(state.day)
    return {"date": date.view(), "hour": story_loop.hour(state, sim.rules.data), **more}


def _send_petition(sim: Simulation, args: SendPetition) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    gods = {o.god for o in data.oaths if o.id in state.oaths}
    if args.god not in gods:
        raise Rejected(f"{args.god} has no Oath from this character, so it sends no petitions")
    open_hooks = [h for h in state.hooks if h.petition_god == args.god and not h.resolved]
    name = next(g.name for g in data.gods if g.id == args.god)
    if args.oath_request is not None:  # Favour or Trial: raise the main Oath (Build rules, Levels (S4)).
        if args.atones is not None:
            raise Rejected("a petition either atones or asks to rise, not both")
        check_request(sim, args.god, args.oath_request)
        extra: dict[str, Any] = {
            "oath_request": args.oath_request,
            "deadline_day": state.day + data.rewards.oath.request_days,
        }
    elif args.atones is not None:  # An Oath hook: one open per Oath, and no Standing when closed (D-059).
        oath = oath_of(data, args.atones)
        if oath is None or oath.god != args.god or oath.id not in state.breached:
            raise Rejected(f"{args.atones} is not a breached Oath sworn to {args.god}")
        if any(h.atones == oath.id for h in open_hooks):
            raise Rejected(f"an atonement for the {oath.name} is already open")
        extra = {
            "atones": oath.id,
            "deadline_day": state.day + data.rewards.oath.atonement_days,
        }
    else:
        if any(not h.oath_hook for h in open_hooks):
            raise Rejected(f"{args.god} already has an open petition")
        wait = petition_wait(state, data, args.god)
        if wait:
            raise Rejected(f"{name} sends no new petition for {wait} more day{'s' if wait > 1 else ''}")
        extra = {"deadline_day": state.day + data.rewards.petition.days}
    ask, due = args.ask, args.due_condition
    if args.template is not None:
        if args.oath_request is not None or args.atones is not None:
            raise Rejected("a petition template is only for a small petition")
        if args.template not in {t.id for t in petition_templates(state, data, args.god)}:
            raise Rejected(f"{args.template} is not one of {name}'s petitions open to send now")
        template = data.petition_of(args.template)
        assert template is not None
        ask, due = template.ask, template.due
        extra["petition_template"] = template.id
    if not ask.strip() or not due.strip():
        raise Rejected("a petition needs a template, or an ask and a due_condition")
    source = f"petition from {name}"
    hook_id = add_hook(sim, f"{name} asks: {ask}", due, source, petition_god=args.god, **extra)
    return {"hook_id": hook_id}


def _resolve_petition(sim: Simulation, args: ResolvePetition) -> dict[str, Any]:
    state = sim.state
    hook = next((h for h in state.hooks if h.id == args.hook_id and h.petition_god), None)
    if hook is None or hook.petition_god is None:
        raise Rejected(f"hook {args.hook_id} is not a petition")
    if hook.resolved:
        raise Rejected(f"petition {args.hook_id} is already closed")
    if hook.turn == sim.turn:
        raise Rejected("a petition cannot be closed in the turn it arrives")
    if hook.oath_request:
        return _resolve_request(sim, hook, args)
    if hook.miracle:  # What a god asked back (D-208): refused, it is a Breach.
        sim.emit("petition_resolved", {"hook_id": hook.id, "granted": args.granted, "reason": args.reason})
        if not args.granted:
            rare_story.price_unpaid(sim, hook)
        return {"hook_id": hook.id, "granted": args.granted}
    if hook.oath_hook:  # Oath hooks move no Standing and spend no Standing call (Second-pass rules).
        sim.emit("petition_resolved", {"hook_id": hook.id, "granted": args.granted, "reason": args.reason})
        if args.granted and hook.atones and hook.atones in state.breached:
            sim.emit("oath_restored", {"oath": hook.atones, "god": hook.petition_god})
        return {"hook_id": hook.id, "granted": args.granted}
    sim.count_call("adjust_standing", MAX_STANDING_PER_TURN)
    terms = sim.rules.data.rewards.petition
    sim.emit("petition_resolved", {"hook_id": hook.id, "granted": args.granted, "reason": args.reason})
    change_standing(sim, hook.petition_god, terms.granted if args.granted else -terms.ignored, args.reason)
    return {"hook_id": hook.id, "granted": args.granted}


def _resolve_request(sim: Simulation, hook: Hook, args: ResolvePetition) -> dict[str, Any]:
    """Close a favour or Trial petition. Granting raises the main Oath; a Trial is granted only after its
    linked check passed this turn, and an ungranted Trial waits 30 days (Build rules, Levels (S4))."""
    state, data = sim.state, sim.rules.data
    payload: dict[str, Any] = {"hook_id": hook.id, "granted": args.granted, "reason": args.reason}
    trial = hook.oath_request == "trial"
    if args.granted:
        assert hook.petition_god is not None
        oath = check_rising(sim, hook.petition_god)
        if trial:
            check_id = sim.trial_checks.get(hook.id)
            if check_id is None or sim.checks[check_id] not in (Outcome.SUCCESS, Outcome.TRIUMPH):
                raise Rejected("a Trial is granted only after its linked check passed this turn")
        sim.emit("petition_resolved", payload)
        level = raise_level(sim, oath.id)
        return {"hook_id": hook.id, "granted": True, "oath_level": level}
    if trial:
        payload["trial_after"] = state.day + data.rewards.oath.trial_retry_days
        payload["god"] = hook.petition_god
    sim.emit("petition_resolved", payload)
    return {"hook_id": hook.id, "granted": False}


def _test_burden(sim: Simulation, args: BurdenTest) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, args.oath_id)
    if oath is None or oath.id not in state.oaths:
        raise Rejected(f"{args.oath_id} is not a sworn Oath")
    if any(t == "burden_tested" and p["oath"] == oath.id for t, p in sim.events):
        raise Rejected(f"the {oath.name} was already tested this turn")
    if not args.kept and oath.id in state.breached:
        raise Rejected(f"the {oath.name} is already breached; its atonement is open")
    if not args.kept and state.clash is not None and oath.id in state.clash:
        raise Rejected(f"the {oath.name} is in an open clash; the player's choice settles it")
    sim.emit("burden_tested", {"oath": oath.id, "situation": args.situation, "kept": args.kept})
    close_test(sim, oath.id)
    result: dict[str, Any] = {"oath": oath.id, "kept": args.kept}
    if not args.kept:
        result["atonement_hook"] = breach(sim, oath.id, "test", f"broke the {oath.name}: {args.situation}")
    return result


def _raise_oath_conflict(sim: Simulation, args: RaiseOathConflict) -> dict[str, Any]:
    oaths = raise_clash(sim, args.kept_a, args.kept_b, args.situation)
    return {"clash": oaths, "next": "the player keeps one Oath; the turn after waits for that choice"}


def _engage_clock(sim: Simulation, args: EngageClock) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    if not sim.checks:
        raise Rejected("only a tested deed this turn can touch a clock's threads")
    clock = next((c for c in data.clocks if c.id == args.clock_id), None)
    if clock is None:
        raise Rejected(f"there is no clock {args.clock_id}")
    if clock_value(state, data, clock.id) >= clock.segments:
        raise Rejected(f"{clock.name} is already filled")
    today = counted_days(state.day)
    if state.clocks_engaged.get(clock.id) == today:
        raise Rejected(f"{clock.name} has already been touched today")
    sim.emit("clock_engaged", {"clock": clock.id, "counted_day": today, "reason": args.reason})
    return {"clock": clock.id}


def _take_bounty(sim: Simulation, args: TakeBounty) -> dict[str, Any]:
    state = sim.state
    if sim.rules.data.jobs is not None and jobs.town_of(state, sim.rules.data) is None:
        raise Rejected("there is no Tallyhouse board here; travel_to a town that has one first")
    bounty = next((b for b in sim.rules.data.bounties if b.id == args.bounty_id), None)
    if bounty is None:
        return jobs.take(sim, args.bounty_id.strip().lower())
    if bounty.id in state.beats or any(h.bounty == bounty.id for h in state.hooks):
        raise Rejected(f"{bounty.name} has already been taken")
    if bounty.tier > state.tier + 1:
        raise Rejected(f"the Tallyhouse will not give a Tier {state.tier} rifter a Tier {bounty.tier} bounty")
    hook_id = add_hook(
        sim,
        f"Bounty: {bounty.name}. {bounty.task}",
        bounty.due,
        "took a Tallyhouse bounty",
        deadline_day=state.day + bounty.days,
        bounty=bounty.id,
    )
    return {"hook_id": hook_id, "days": bounty.days}


def _record_beat(sim: Simulation, args: RecordBeat) -> dict[str, Any]:
    state = sim.state
    if args.way is not None and sim.rules.data.beat_of(args.beat_id) is None:
        raise Rejected("only a story beat that lists ways through takes a way")
    if args.chosen and sim.rules.data.beat_of(args.beat_id) is None:
        raise Rejected("only a story's step takes chosen")
    if rival.is_scene(sim.rules.data, args.beat_id):
        if state.fight is not None:
            raise Rejected("end the fight first")
        return rival.record_scene(sim, args.beat_id, args.outcome, args.reason)
    if args.beat_id == trace.BEAT_ID:
        trace.check(sim, args.outcome)
        sim.count_call("record_beat", 1)
        return trace.record(sim)
    if sim.rules.data.beat_of(args.beat_id) is not None:  # A story's step says itself what closes it.
        told = (args.reason, args.way, args.chosen, args.other_roll)
        return arcs.record(sim, args.beat_id, args.outcome, *told)
    job = jobs.held(state, args.beat_id)
    if job is not None:
        if state.fight is not None:
            raise Rejected("end the fight first")
        result = jobs.record(sim, job, args.outcome, args.reason)
        if args.outcome == "done":
            vows.job_done(sim, job)
        return result
    hook = next((h for h in state.hooks if h.bounty == args.beat_id and not h.resolved), None)
    if hook is None:
        raise Rejected(f"{args.beat_id} is not a taken, open bounty or a held job")
    if state.fight is not None:
        raise Rejected("end the fight first")
    if args.outcome == "done" and not arcs.paid_off(sim):
        raise Rejected("a bounty is done only after a check that paid off or a won fight this turn")
    sim.count_call("record_beat", 1)
    bounty = next(b for b in sim.rules.data.bounties if b.id == args.beat_id)
    close_bounty(sim, bounty, hook.id, args.outcome, args.reason)
    paid = roll_loot(sim, "bounty", f"bounty:{bounty.name}") if args.outcome == "done" else None
    found = gear.find(sim, f"bounty:{bounty.name}") if paid else {}
    if paid:
        big_deeds.bounty_paid(sim, bounty.name)
    return {
        "beat": bounty.id,
        "outcome": args.outcome,
        "standing": state.standing.get(bounty.poster, 0),
        **({"loot": paid} if paid else {}),
        **found,
    }


def _advance_clock(sim: Simulation, args: AdvanceClock) -> dict[str, Any]:
    """Only when the story supports it (world/factions.md): a cause tied to the clock, once a season."""
    state, data = sim.state, sim.rules.data
    clock = next((c for c in data.clocks if c.id == args.clock_id), None)
    if clock is None:
        raise Rejected(f"there is no clock {args.clock_id}")
    value = clock_value(state, data, clock.id)
    if value >= clock.segments:
        raise Rejected(f"{clock.name} is already filled")
    if args.cause not in clock.causes:
        allowed = ", ".join(c for c in clock.causes if c.startswith("standing:"))
        raise Rejected(f"{clock.name} does not turn on {args.cause}; its causes are {allowed}")
    if args.cause.startswith("beat:"):
        if clock.id not in sim.beat_causes:
            raise Rejected(f"no bounty tied to {clock.name} failed or lapsed this turn")
    elif (entity := args.cause.removeprefix("standing:")) not in sim.standing_causes:
        raise Rejected(f"no witnessed deed changed Standing with {entity} this turn")
    today = counted_days(state.day)
    if state.clocks_engaged.get(clock.id) == today:
        raise Rejected(f"{clock.name} has already been touched today")
    last = state.clocks_story_advanced.get(clock.id)
    if last is not None and today - last < SEASON_DAYS:
        raise Rejected(f"{clock.name} has already moved in the story this season")
    new_value = value + 1
    sim.emit(
        "clock_advanced",
        {
            "clock": clock.id,
            "name": clock.name,
            "was": value,
            "value": new_value,
            "segments": clock.segments,
            "neglected": False,
            "filled": new_value == clock.segments,
            "story": True,
            "reason": args.reason,
            "counted_day": today,
        },
    )
    sim.emit("clock_engaged", {"clock": clock.id, "counted_day": today, "reason": args.reason})
    return {
        "clock": clock.id,
        "value": new_value,
        "segments": clock.segments,
        "filled": new_value == clock.segments,
    }


def _call_contact(sim: Simulation, args: CallContact) -> dict[str, Any]:
    """Knows Someone (D-216): someone new is a friend from now on; someone known is asked as they are."""
    adapted_talents.contact_held(sim, args.name)

    def act() -> dict[str, Any]:
        if trust.find(sim.state, args.name) is None:
            if not args.role.strip() or not args.met.strip():
                raise Rejected("say what the new person does (role) and how they met (met)")
            new = IntroduceNpc(
                name=args.name, role=args.role, tier=args.tier, disposition="friendly", why=args.met
            )
            _introduce_npc(sim, new)
        return adapted_talents.call_contact(sim, args.name, args.gives, args.what)

    return _undone_if_refused(sim, act)


def _introduce_npc(sim: Simulation, args: IntroduceNpc) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    words = name_words(args.name)
    talks = " ".join(args.talks.split())
    if not words:
        raise Rejected("a name needs letters")
    kind, _, god = args.role.partition(":")
    if kind.strip().lower() == "vessel" and god.strip().lower() not in data.god_ids():
        raise Rejected(f"{args.role} names no god")
    own = story_loop.own_person(state, data, args.name)
    if own is not None:  # Somebody of a loop story, whatever they are called now (D-264).
        return _introduce_own(sim, args, own, talks)
    for npc in state.npcs:
        if same_name(words, name_words(npc.name)) and not stories.of_a_story(state, data, args.name, npc):
            return _known_already(sim, npc, talks)
    came = state.past  # MF.S11: part of their name means them; a longer name is someone else's.
    if came is not None and set(words) <= set(name_words(came.name)):
        how = "only meet_past_character brings them in" if came.ended == "retired" else "they died years ago"
        raise Rejected(f"{came.name} is a past character: {how}")
    found = written.card_for(state, data, args.name)
    if found is not None:  # MF.S6d: someone written in advance, met by following word of them.
        _count(sim, "introduce_npc", MAX_NPCS_PER_TURN, "at most 2 people a turn")
        return written.meet(sim, *found)
    heard = {"heard_of": True} if args.heard_of else {}
    canon = next((n for n in data.regions.notables if same_name(words, name_words(n.name))), None)
    if canon is not None:  # Meeting a canon person (D-124): the engine records their card, not the guess.
        _count(sim, "introduce_npc", MAX_NPCS_PER_TURN, "at most 2 people a turn")
        card = {
            "id": "_".join(name_words(canon.name)),
            "name": canon.name,
            "role": canon.role,
            "tier": canon.tier,
            "disposition": canon.disposition,
            "turn": sim.turn,
            "region": state.region,
            **heard,
        }
        sim.emit("npc_introduced", card)
        return {**card, "canon": True, "note": f"{canon.name} is canon: use this card"}
    if why := first_names.taken(state, data, args.name, args.role):  # D-240.
        raise Rejected(why)
    past = trust.deed_text(args.why) if args.why.strip() and args.disposition != "neutral" else None
    here = data.regions.region_of(state.region)
    cap = here.tier_cap if here else None
    if here is not None and cap is not None and args.tier > cap:
        raise Rejected(f"nobody above Tier {cap} lives in {here.name} (regions.yaml cap)")
    _count(sim, "introduce_npc", MAX_NPCS_PER_TURN, "at most 2 people a turn")
    payload = {
        "id": "_".join(words),
        "name": args.name,
        "role": args.role,
        "tier": args.tier,
        "disposition": args.disposition,
        "turn": sim.turn,
        "region": state.region,
        **({"deeds": [_past_deed(sim, args.disposition, past)]} if past else {}),
        **({"talks": talks} if talks else {}),
        **heard,
        **story_loop.marks(state, None, args.heard_of),
    }
    sim.emit("npc_introduced", payload)
    return payload


def _known_already(sim: Simulation, npc: Npc, talks: str) -> dict[str, Any]:
    if not talks or npc.talks or npc.written:
        raise Rejected(f"{npc.name} is already known")
    sim.emit("person_talks", {"id": npc.id, "talks": talks})
    return {"npc": npc.name, "talks": talks}


def _introduce_own(
    sim: Simulation, args: IntroduceNpc, own: story_loop.OwnPerson, talks: str
) -> dict[str, Any]:
    """Somebody of a loop story: one entry whichever of their names is used, and never under a name that is
    still a secret."""
    state, data = sim.state, sim.rules.data
    words, true = name_words(args.name), name_words(own.person.name)
    if own.hidden and not same_name(words, name_words(own.person.as_)):
        raise Rejected(f"introduce them as {own.shown}; the character doesn't know their name yet")
    met = own.met or next((n for n in state.npcs if same_name(true, name_words(n.name))), None)
    if met is not None:
        if met.name != own.shown and same_name(words, true) and met is own.met:
            story_loop.rename(sim, met, own.shown)
            return {"npc": own.shown}
        return _known_already(sim, met, talks)
    canon = next((n for n in data.regions.notables if n.name == own.person.name), None)
    here = data.regions.region_of(state.region)
    cap = here.tier_cap if here else None
    if canon is None and here is not None and cap is not None and args.tier > cap:
        raise Rejected(f"nobody above Tier {cap} lives in {here.name} (regions.yaml cap)")
    _count(sim, "introduce_npc", MAX_NPCS_PER_TURN, "at most 2 people a turn")
    slug = "_".join(name_words(own.person.as_ or own.person.name))
    taken = {n.id for n in state.npcs}
    payload = {
        "id": slug if slug not in taken else f"{slug}_{own.arc.id}",
        "name": own.shown,
        "role": canon.role if canon else args.role,
        "tier": canon.tier if canon else args.tier,
        "disposition": canon.disposition if canon else args.disposition,
        "turn": sim.turn,
        "region": state.region,
        **({"talks": talks} if talks else {}),
        **({"heard_of": True} if args.heard_of else {}),
        **story_loop.marks(state, own, args.heard_of),
    }
    sim.emit("npc_introduced", payload)
    return payload


def _past_deed(sim: Simulation, disposition: str, text: str) -> dict[str, Any]:
    """Why someone already sees the character as they do: it explains the word and moves nothing."""
    return {"text": text, "up": disposition == "friendly", "day": sim.state.day, "turn": sim.turn}


def _remember_deed(sim: Simulation, args: RememberDeed) -> dict[str, Any]:
    person = trust.known(sim.state, args.npc)
    if any(name == "deed_remembered" and p["id"] == person.id for name, p in sim.events):
        raise Rejected(f"{person.name} has already taken in a deed this turn; keep the one that matters most")
    text = trust.deed_text(args.deed)
    trust.check_deed(person, args.kind, text)
    touched = companion.touched(sim, person, args.kind, args.touches)
    _count(sim, "remember_deed", trust.MAX_DEEDS_PER_TURN, "at most 3 deeds a turn")
    if args.how != "told":  # They have seen the character alive (False Death, D-208).
        rare_story.seen(sim, person)
    return {"npc": person.name, "disposition": trust.remember(sim, person, args.kind, text, *touched)}


def _offer_companion(sim: Simulation, args: OfferCompanion) -> dict[str, Any]:
    return companion.offer(sim, args.npc, args.style, args.cares, args.cannot_stand)


def _offer_beast(sim: Simulation, args: OfferBeast) -> dict[str, Any]:
    return beasts.offer(sim, args.kind, args.way)


def _offer_story(sim: Simulation, args: OfferStory) -> dict[str, Any]:
    return stories.offer(sim, args.story, args.leave)


def _hold_end(sim: Simulation, args: HoldEnd) -> dict[str, Any]:
    return stories.hold_end(sim, args.moment)


def _find_truth(sim: Simulation, args: FindTruth) -> dict[str, Any]:
    return stories.find_truth(sim, args.truth, args.clue)


def _offer_housemate(sim: Simulation, args: OfferHousemate) -> dict[str, Any]:
    return home.offer(sim, args.npc, args.room)


def _introduce_location(sim: Simulation, args: IntroduceLocation) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    region = data.regions.region_of(args.region)
    if region is None:
        raise Rejected(f"there is no region {args.region}")
    words = name_words(args.name)
    if not words:
        raise Rejected("a name needs letters")
    for place in state.locations:
        if same_name(words, name_words(place.name)):
            raise Rejected(f"{place.name} is already on the map")
    for canon in data.regions.places:
        if same_name(words, name_words(canon.name)):
            raise Rejected(f"{canon.name} is already on the map (regions.yaml)")
    within = data.regions.place_of(args.within.strip().lower()) if args.within else None
    if args.within and (within is None or within.region != region.id):
        raise Rejected(f"{args.within} is not a canon place in {region.name}")
    _count(sim, "introduce_location", MAX_LOCATIONS_PER_TURN, "at most 1 place a turn")
    payload = {
        "id": "_".join(words),
        "name": args.name,
        "region": region.id,
        "region_name": region.name,
        "description": args.description,
        "turn": sim.turn,
        **({"within": within.id} if within else {}),
    }
    sim.emit("location_introduced", payload)
    return payload


def _travel_to(sim: Simulation, args: TravelTo) -> dict[str, Any]:
    """Arrive at a known place (G-40): the region, and so the Tier cap, follow the character."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("a fight must end before anyone travels")
    if not story_loop.tells_its_end(sim):
        rifts.no_rest(state, "travel")
    place = travel.known_place(state, data, args.place)
    if place.id == state.place:
        raise Rejected(f"the character is already at {place.name}")
    rare_field.check_roads(state, data)
    _count(sim, "travel_to", 1, "at most 1 arrival a turn")
    story_loop.out_at_the_end(sim)
    travel.arrive(sim, place, args.reason)
    return {"place": place.id, "region": place.region}


def _teacher_fee(
    state: GameState, data: GameData, args: Train, skill: str, days: int, funds: int | None
) -> int:
    """A named teacher's fee for these days in copper, after checking they teach the skill and, for one
    not held, the value gate (MA.S2). The fee is paid up front, out of `funds`; None checks no purse."""
    if not affinity.on(state):
        raise Rejected("teachers are for the affinity rules")
    npc = trust.known(state, args.teacher or "")
    taught = state.teachers.get(npc.id)
    if taught is None:
        raise Rejected(f"{npc.name} is not a teacher; name_teacher them first")
    if skill not in taught:
        raise Rejected(f"{npc.name} does not teach {skill}")
    row = skill_data(state, data, skill)
    assert row is not None  # name_teacher checked every id.
    if skill not in state.skills:
        refusal = affinity.learn_refusal(state, data, row, row.rarity)
        if refusal:
            raise Rejected(refusal)
    rarity = cast(Rarity, state.skill_rarity.get(skill, row.rarity))
    terms = data.affinity_rules.teacher
    per_day = terms.fee_silver_per_day.get(rarity)
    if rarity == "common" and skill in data.everyday_magic():  # Half the fee (MA.S3b, D-142, D-214).
        per_day = terms.basic_fee_silver_per_day
    if per_day is None:
        raise Rejected(f"a {rarity} skill cannot be taught on the affinity rules yet")
    fee = per_day * days * CP_PER_SP
    if funds is not None and funds < fee:
        raise Rejected(
            f"{days} days with {npc.name} cost {format_cp(fee)}; the character has {format_cp(funds)}"
        )
    return fee


def training_terms(
    state: GameState, data: GameData, args: Train, days: int, funds: int | None
) -> tuple[str, int]:
    """Every refusal of training this skill (G-27): its id, and the teacher's fee in copper."""
    if state.fight is not None:
        raise Rejected("nobody trains in a fight")
    rifts.no_rest(state, "train")
    skill = args.skill.strip().lower()
    if skill in state.forgotten:
        raise Rejected(f"{args.skill} was given up for good, and nobody can teach it again")
    fee = 0 if args.teacher is None else _teacher_fee(state, data, args, skill, days, funds)
    if people_skill.is_it(state, data, skill):
        if state.specialities.get(skill):
            raise Rejected(f"{skill} is at its cap of 1")
        return skill, fee
    is_speciality = (
        data.speciality_of(skill) is not None
    )  # No Skill row: its rank lives in state.specialities.
    held = state.specialities if is_speciality else state.skills
    if fee == 0 and skill not in held and skill not in data.everyday_ids() and not is_speciality:
        raise Rejected(
            f"{args.skill} is not on the sheet, and only everyday skills and specialities "
            "are learned from nothing"
        )
    if skill not in held and any(skill in offer for offer in state.skill_offers):
        raise Rejected(f"{skill} is on offer now; answer the offer first")  # The pick would be wasted.
    cap = rank_cap(state, data, skill_data(state, data, skill))
    if held.get(skill, 0) >= cap:
        raise Rejected(f"{skill} is at its cap of {cap} for now")
    return skill, fee


def training_gain(state: GameState, data: GameData, skill: str, days: int) -> tuple[int, int, int]:
    """What these days of training would leave: the rank now, the rank then and the points toward the next."""
    terms = data.rewards.training
    if people_skill.is_it(state, data, skill):  # One rank, and no more (D-286).
        known = state.specialities.get(skill, 0)
        points = state.skill_progress.get(skill, 0) + days + home.yard_points(state, data, days)
        return (known, 1, 0) if known or points >= terms.points_per_rank else (0, 0, points)
    held = state.specialities if data.speciality_of(skill) is not None else state.skills
    rank = held.get(skill, 0)
    cap = rank_cap(state, data, skill_data(state, data, skill))
    progress = state.skill_progress.get(skill, 0) + days + home.yard_points(state, data, days)
    new_rank = rank
    while new_rank < cap and progress >= terms.points_per_rank * (new_rank + 1):
        progress -= terms.points_per_rank * (new_rank + 1)
        new_rank += 1
    return rank, new_rank, progress


def train_skill(sim: Simulation, skill: str, days: int, reason: str) -> tuple[int, int]:
    """Give the training its gain; the days themselves pass elsewhere. Returns the rank and the points."""
    state, data = sim.state, sim.rules.data
    rank, new_rank, progress = training_gain(state, data, skill, days)
    sim.emit("trained", {"skill": skill, "days": days, "progress": progress, "reason": reason})
    its_people = people_skill.is_it(state, data, skill)
    if new_rank > rank and (its_people or data.speciality_of(skill) is not None):
        sim.emit("speciality_gained", {"speciality": skill, "rank": new_rank})
    elif new_rank > rank:
        used = skill_data(state, data, skill)
        rarity = state.skill_rarity.get(
            skill, used.rarity if used else "common"
        )  # A new one keeps its row's.
        sim.emit("skill_gained", {"skill": skill, "rank": new_rank, "rarity": rarity})
    return new_rank, progress


def _train(sim: Simulation, args: Train) -> dict[str, Any]:
    """G-27: whole days of training give progress toward one skill's next rank, and a little XP."""
    most = sim.rules.data.rewards.training.max_days
    if args.days > most:
        raise Rejected(f"at most {most} days of training in one call")
    done = train_days(sim, args)
    day_away.passes(sim)
    return done


def train_days(sim: Simulation, args: Train) -> dict[str, Any]:
    """`train` without its limit of days a call."""
    state, data = sim.state, sim.rules.data
    terms = data.rewards.training
    skill, fee = training_terms(state, data, args, args.days, state.purse_cp)
    _count(sim, "train", 1, "training happens once a turn")
    if fee:
        sim.emit("currency_changed", {"delta_cp": -fee, "reason": f"{args.days} days with {args.teacher}"})
    pass_time(sim, args.days * MINUTES_PER_DAY, "training", args.reason)
    new_rank, progress = train_skill(sim, skill, args.days, args.reason)
    xp = 0
    if state.level > 0 or state.unwritten:  # The Unwritten earn Renown XP (D-119).
        amount = scaled_xp(data.rewards.xp[terms.xp], state, data)
        if sim.xp_this_turn + amount <= xp_cap(state, data):
            sim.xp_this_turn += amount
            gain_xp(sim, amount, terms.xp, f"training {skill}")
            xp = amount
    return {
        "skill": skill,
        "rank": new_rank,
        "progress": progress,
        "next_rank_at": None
        if new_rank and people_skill.is_it(state, data, skill)
        else terms.points_per_rank * (new_rank + 1),
        "xp": xp,
        **({"paid": format_cp(fee)} if fee else {}),
    }


def _name_teacher(sim: Simulation, args: NameTeacher) -> dict[str, Any]:
    """MA.S2: once per person, 1 to `max_skills` learnable skills no rarer than the person's Tier allows."""
    state, data = sim.state, sim.rules.data
    terms = data.affinity_rules.teacher
    if not affinity.on(state):
        raise Rejected("teachers are for the affinity rules")
    npc = trust.known(state, args.npc)
    if npc.id in state.teachers:
        raise Rejected(f"{npc.name} is already a teacher")
    if len(args.skills) > terms.max_skills:
        raise Rejected(f"a teacher teaches at most {terms.max_skills} skills")
    ladder = terms.max_rarity_by_npc_tier
    top = ladder[min(max(npc.tier, 1), len(ladder)) - 1]
    ids: list[str] = []
    for given in args.skills:
        skill = skill_data(state, data, given.strip().lower())
        if skill is None:
            raise Rejected(f"unknown skill: {given}")
        if skill.cut or affinity.retired(state, data, skill.id):
            raise Rejected(f"{skill.name} is no longer taught")
        if skill.path is not None or skill.evolution is not None:
            raise Rejected(f"{skill.name} is not learnable on the affinity rules")
        if RARITIES.index(skill.rarity) > RARITIES.index(top):
            raise Rejected(
                f"a Tier {npc.tier} teacher teaches {top} skills at most; {skill.name} is {skill.rarity}"
            )
        if skill.id not in ids:
            ids.append(skill.id)
    names = [skill_data(state, data, i).name for i in ids]  # type: ignore[union-attr]
    sim.emit("teacher_named", {"npc": npc.id, "name": npc.name, "skills": ids, "reason": args.reason})
    return {"teacher": npc.name, "skills": names}


def _learn_in_town(sim: Simulation, args: LearnInTown) -> dict[str, Any]:
    return lessons.learn(sim, args.skill)


def _cure_injury(sim: Simulation, args: CureInjury) -> dict[str, Any]:
    """G-18: a Rare or better Life skill, or a Rare or better healing profession skill, cures an Injury."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("an Injury is tended after the fight")
    if args.injury >= len(state.injuries):
        raise Rejected("the character has no Injury to cure there")
    if bool(args.skill.strip()) == (args.healer is not None):
        raise Rejected("name either the character's own skill or a healer, not both")
    if args.healer is not None:
        return _healer_cure(sim, args, args.healer)
    skill = args.skill.strip().lower()
    if skill not in state.skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    rarity = state.skill_rarity.get(skill, "common")
    if RARITIES.index(rarity) < RARITIES.index("rare"):
        raise Rejected(f"curing an Injury needs a Rare or better skill; {skill} is {rarity}")
    used = skill_data(state, data, skill)
    life = used is not None and "life" in used.affinities
    healer = skill == "medicine" and state.profession in HEALING_PROFESSIONS
    if not (life or healer):
        raise Rejected("only a Life skill, or Medicine in a healing profession, cures an Injury")
    return _emit_cure(sim, args, {"skill": skill})


TALLYHOUSE = "tallyhouse_of_brannock"  # The Tallyhouse's physician (G-44); the Reaches have one Tallyhouse.


def healer_price(state: GameState, data: GameData, healer: str) -> int:
    """What this healer asks, or why they cannot be had here (G-44, D-069)."""
    house_call = home.cure_cost(state, data)  # A sickroom at home: the healer comes, for less (D-176).
    place = data.regions.place_of(state.place or START_SHRINE)  # Before any travel the character is at home.
    if house_call is None and healer == "shrine_priest" and not (place and place.shrine):
        raise Rejected("a shrine priest cures at a shrine; travel to one first")
    if house_call is None and healer == "physician" and (place is None or place.id != TALLYHOUSE):
        raise Rejected("a physician cures at the Tallyhouse; travel there first")
    return data.rewards.healer_cure.cost_cp if house_call is None else house_call


def pay_healer(sim: Simulation, healer: str, cost: int) -> None:
    sim.emit("currency_changed", {"delta_cp": -cost, "reason": f"a {healer.replace('_', ' ')}'s cure"})


def finish_cure(sim: Simulation, args: CureInjury, healer: str, cost: int) -> dict[str, Any]:
    """The healer's work, once paid and the days have passed."""
    cured = _emit_cure(sim, args, {"skill": "", "healer": healer, "cost_cp": cost})
    if healer == "shrine_priest":
        record_shrine(sim)
    return cured


def _healer_cure(sim: Simulation, args: CureInjury, healer: str) -> dict[str, Any]:
    """G-44 (D-069): a shrine priest at a shrine, or the Tallyhouse physician, for a price and days' rest."""
    state, data = sim.state, sim.rules.data
    cost = healer_price(state, data, healer)
    if state.purse_cp < cost:
        raise Rejected(f"the cure costs {format_cp(cost)}; the character has {format_cp(state.purse_cp)}")
    pay_healer(sim, healer, cost)
    days = data.rewards.healer_cure.days
    day_away.passes(sim)
    if sim.rested:  # One full rest a turn: the days still pass.
        pass_time(sim, days * MINUTES_PER_DAY, "days", args.reason)
        return {**finish_cure(sim, args, healer, cost), "paid": format_cp(cost)}
    days_in_bed(sim, days, args.reason)  # They count as a full rest, for a Trial too (D-237).
    cured = finish_cure(sim, args, healer, cost)
    offered = rested(sim)
    own.rested(sim)
    return {**cured, "paid": format_cp(cost), **offered}


def _emit_cure(sim: Simulation, args: CureInjury, extra: dict[str, Any]) -> dict[str, Any]:
    return lift_injury(sim, args.injury, args.reason, extra)


def lift_injury(sim: Simulation, index: int, reason: str, extra: dict[str, Any]) -> dict[str, Any]:
    """Lift the Injury: a stat gets its points back; a skill its rank, never past the skill's cap (D-115)."""
    state, injury = sim.state, sim.state.injuries[index]
    amount = injury.amount
    if injury.skill:
        used = skill_data(state, sim.rules.data, injury.skill)
        cap = rank_cap(state, sim.rules.data, used)
        amount = max(0, min(amount, cap - state.skills.get(injury.skill, 0)))
    payload = {
        "index": index,
        "stat": injury.stat,
        **({"injured_skill": injury.skill} if injury.skill else {}),
        "amount": amount,
        **extra,
        "reason": reason,
    }
    sim.emit("injury_cured", payload)
    return {"stat": injury.stat, "skill": injury.skill, "restored": amount}


def record_shrine(sim: Simulation) -> None:
    """G-45: resting at a shrine makes it the place a Reckoning returns the character to."""
    place = sim.rules.data.regions.place_of(sim.state.place or START_SHRINE)
    if place is not None and place.shrine and place.id != sim.state.last_shrine:
        sim.emit("shrine_recorded", {"place": place.id, "name": place.name})


def work_check(
    sim: Simulation, trade: Trade, difficulty: str, tier: int, stakes: str, work: str, reach: int = 0
) -> tuple[Outcome, dict[str, Any]]:
    """The one check a profession's work rolls, with the profession level's bonus (D-121) and a
    `tradecraft` Talent's (D-156)."""
    args = RequestCheck(
        stat=trade.stat,
        difficulty=Difficulty(difficulty),
        challenge_tier=tier,
        category=trade.category,
        stakes=stakes,
    )
    extra = [professions.level_bonus(sim.state, sim.rules.data, reach)]
    extra += talents.work_bonuses(sim.state, sim.rules.data, work)
    extra += home.work_bonus(sim.state, sim.rules.data)
    result = roll_check(sim, args, extra=tuple(extra), rolls=True)
    return Outcome(result["outcome"]), result


def craft_once(
    sim: Simulation, recipe: Recipe, trade: Trade, reason: str, reach: int = 0, name: str | None = None
) -> dict[str, Any]:
    """One try at a recipe: what it lacks bought, the check and what comes of it, with no time passed."""
    improves = recipe.id in improve.KINDS
    work = professions.doing(sim.state, sim.rules.data, recipe)
    bought = professions.buy_lacking(sim, recipe)
    stakes = work if improves else f"crafting {recipe.id}"
    tier = professions.challenge_tier(sim, recipe.output)
    outcome, check = work_check(sim, trade, recipe.difficulty, tier, stakes, "craft", reach)
    again = talent_ways.grew(sim.state, sim.rules.data, "no_waste", 2)
    if outcome is Outcome.FAILURE and again is not None:  # A second try, on the spot (D-257).
        outcome, check = work_check(sim, trade, recipe.difficulty, tier, stakes, "craft", reach)
    if improves:
        paid = professions.finish_improve(sim, recipe, outcome, reason, name)
    else:
        paid = professions.finish_craft(sim, recipe, outcome, reason, reach)
    said = {"bought": bought} if bought else {}
    return {"check_id": check["check_id"], "outcome": outcome.value, **said, **paid}


def _craft(sim: Simulation, args: Craft) -> dict[str, Any]:
    reach = legend_rolls.master_level(sim.state, sim.rules.data, args.recipe) if args.talent else 0
    if args.talent and args.salvage:
        raise Rejected("Master for a Day already makes a success the fine version; leave salvage out")
    recipe, trade = professions.plan_craft(sim, args.recipe, reach, args.salvage)
    if args.name is not None and recipe.id not in improve.KINDS:
        raise Rejected("only a piece the character improves takes a name")
    name = None if args.name is None else improve.checked_name(sim.said, args.name)
    _count(sim, "craft", 1, "crafting happens once a turn")
    if args.talent:
        legend_rolls.begin_mastery(sim)
    result = craft_once(sim, recipe, trade, args.reason, reach, name)
    pass_time(sim, recipe.hours * 60, "crafting", args.reason)
    return result


def gather_once(
    sim: Simulation,
    gathering: Gathering,
    trade: Trade,
    reason: str,
    wanted: list[str] | None = None,
    reach: int = 0,
) -> dict[str, Any]:
    """One gather: the check and what is found, with no time passed."""
    outcome, check = work_check(sim, trade, "routine", max(1, sim.state.tier), "gathering", "gather", reach)
    paid = professions.finish_gather(sim, gathering, outcome, reason, wanted, reach)
    return {"check_id": check["check_id"], "outcome": outcome.value, **paid}


def _gather(sim: Simulation, args: GatherArgs) -> dict[str, Any]:
    gathering, trade = professions.plan_gather(sim)
    professions.check_wanted(sim.state, sim.rules.data, gathering, args.want)
    reach = legend_rolls.master_level(sim.state, sim.rules.data) if args.talent else 0
    _count(sim, "gather", 1, "gathering happens once a turn")
    if args.talent:
        legend_rolls.begin_mastery(sim)
    result = gather_once(sim, gathering, trade, args.reason, args.want, reach)
    pass_time(sim, gathering.hours * 60, "gathering", args.reason)
    return result


def _buy_shard(sim: Simulation, args: BuyShard) -> dict[str, Any]:
    """Owner's form prof1 (D-123): the Tallyhouse sells Common skill shards, never affinity shards."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("nobody trades in a fight")
    skill = next((s for s in data.skills if s.id == args.skill.strip().lower()), None)
    if skill is None or skill.affinity is None or skill.id not in data.shard_skills(skill.affinity, "common"):
        raise Rejected(f"the Tallyhouse sells no shard of {args.skill}; only Common skills of an element")
    if refusal := affinity.closed_to(state, data, skill):
        raise Rejected(refusal)
    price = data.rewards.shard_sale.shard_cp["common"]
    if state.purse_cp < price:
        raise Rejected(
            f"a Common skill shard costs {format_cp(price)}; the character has {format_cp(state.purse_cp)}"
        )
    _count(sim, "buy_shard", 1, "one shard a turn")
    sim.emit("currency_changed", {"delta_cp": -price, "reason": f"bought a {skill.name} shard"})
    sim.emit("shard_gained", {"kind": "skill", "target": skill.id, "rarity": "common", "fragment": False})
    return {"skill": skill.id, "paid": format_cp(price), "purse": format_cp(state.purse_cp)}


def shard_price(state: GameState, data: GameData, shard: Shard) -> int | None:
    """G-37: what the Tallyhouse pays, in copper: half the list price (world/economy.md). None: not bought."""
    sale = data.rewards.shard_sale
    prices = sale.fragment_cp if shard.fragment else sale.shard_cp
    if shard.rarity not in prices:
        return None
    perk = data.crafts.perks.get(state.profession or "")  # The Merchant's Haggler (D-123).
    share = perk.shard_sale_percent if perk and perk.shard_sale_percent is not None else sale.buy_percent
    return prices[shard.rarity] * share // 100


def _sell_shard(sim: Simulation, args: SellShard) -> dict[str, Any]:
    """The Tallyhouse buys a shard or a fragment (`shard_price`)."""
    state = sim.state
    if state.fight is not None:
        raise Rejected("nobody trades in a fight")
    if args.index >= len(state.shards):
        raise Rejected("there is no such shard")
    shard = state.shards[args.index]
    kind, paid = "fragment" if shard.fragment else "shard", shard_price(state, sim.rules.data, shard)
    if paid is None:
        raise Rejected(f"a {shard.rarity} {kind} is not sold openly; no Tallyhouse buys it")
    sim.emit("shard_used", {"index": args.index})
    sim.emit("currency_changed", {"delta_cp": paid, "reason": f"sold a {shard.rarity} {shard.target} {kind}"})
    return {"paid": format_cp(paid), "purse": format_cp(state.purse_cp)}


def _count(sim: Simulation, name: str, limit: int, reason: str) -> None:
    """The count runs last, so a rejected call spends none of it."""
    try:
        sim.count_call(name, limit)
    except Rejected:
        raise Rejected(reason) from None


def _set_flag(sim: Simulation, args: SetFlag) -> dict[str, Any]:
    role = sim.rules.flag_roles.get(args.key)
    if role is not None:
        if not any(n.role.lower() == role.lower() for n in sim.state.npcs):
            raise Rejected(f"needs a known person with role {role}")
        sim.emit("flag_set", {"key": args.key, "value": args.value, "reason": args.reason})
        return {"key": args.key, "value": args.value}
    if args.key in sim.rules.flag_setters:
        raise Rejected(f"{args.key} cannot be set by the narrator in this build")
    if not _FLAG_KEY.match(args.key):
        raise Rejected("a narrator flag must start with story. and use lower-case letters")
    sim.emit("flag_set", {"key": args.key, "value": args.value, "reason": args.reason})
    return {"key": args.key, "value": args.value}


def _register_hook(sim: Simulation, args: RegisterHook) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if args.due.strip():
        try:
            parse_due(args.due, sim.state, sim.rules.data)
        except GateError as exc:
            raise Rejected(str(exc)) from exc
        extra["due"] = args.due.strip()
    who, wants = args.who.strip(), args.wants.strip()
    if bool(who) != bool(wants):
        raise Rejected("who and wants go together: name who waits on the player and what they want")
    if who:
        extra |= {"who": who, "wants": wants}
    extra |= _hook_person(sim, args, who)
    if args.tests_vow is not None:
        if args.due.strip() or args.promise.strip() or args.visit:
            raise Rejected("a vow's test has no due, promise or visit; the player may turn it down")
        vows.check_test(sim, args.tests_vow)
        extra["tests_vow"] = args.tests_vow
    if args.days is not None and not args.promise.strip():
        if not (args.known.strip() or who) or args.visit or args.tests_vow is not None:
            raise Rejected(
                "days is a deadline the character knows: say it in known, never for a visit or a vow"
            )
        extra["deadline_day"] = sim.state.day + args.days
    asked = f"{extra.get('who', who)}: {wants}" if who else ""
    extra["known"] = args.known.strip() or asked or args.source_choice.strip()  # All three: player's words.
    hook_id = add_hook(sim, args.description, args.due_condition, args.source_choice, **extra)
    if args.tests_vow is not None:
        sim.emit("vow_tested", {"vow": args.tests_vow, "hook_id": hook_id, "turn": sim.turn})
    return {"hook_id": hook_id}


def _hook_person(sim: Simulation, args: RegisterHook, who: str) -> dict[str, Any]:
    """A hook that is a promise to a known person, or a known person's unasked visit (MF.S5)."""
    state, data = sim.state, sim.rules.data
    promise = args.promise.strip().rstrip(".")
    if promise and args.visit:
        raise Rejected("a hook is a promise or a visit, not both")
    if promise:
        person = trust.known(state, who)
        if _DIGIT.search(promise):
            raise Rejected("a promise has no digits; write it in words")
        deadline = {"deadline_day": state.day + args.days} if args.days else {}
        return {"who": person.name, "promise": promise, "day": state.day, **deadline}
    if args.visit:
        coming = trust.visitor(state, data.rival.id if data.rival else None)
        if coming is None:
            raise Rejected("nobody comes unasked now; the due material says when someone may")
        person, kind = coming
        if person.name.casefold() != who.casefold():
            raise Rejected(f"only {person.name} may come unasked now")
        here = {"at_home": True} if home.at_home(state, data) else {}
        return {"who": person.name, "visit": kind, "day": state.day, **here}
    return {}


def _offer_vow_end(sim: Simulation, args: OfferVowEnd) -> dict[str, Any]:
    return vows.deed_done(sim, args.vow)


def _propose_vow(sim: Simulation, args: ProposeVow) -> dict[str, Any]:
    return vows.offer(sim, args.words, args.kind, args.target, args.size, args.heard_by, args.against_oath)


def _resolve_hook(sim: Simulation, args: ResolveHook) -> dict[str, Any]:
    """Close a story hook (NAR-05). Before this nothing could, so a due hook led the way back for good."""
    hook = next((h for h in sim.state.hooks if h.id == args.hook_id), None)
    if hook is None:
        raise Rejected(f"there is no hook {args.hook_id}")
    if hook.resolved:
        raise Rejected(f"hook {hook.id} is already closed")
    if hook.petition_god or hook.oath_hook:
        raise Rejected(f"hook {hook.id} is a god's; resolve_petition or test_burden closes it")
    if hook.bounty:
        raise Rejected(f"hook {hook.id} is a bounty; paying it closes it")
    if hook.job:
        raise Rejected(f"hook {hook.id} is a job; record_beat closes {hook.job}")
    if hook.grudge:
        raise Rejected(f"hook {hook.id} is a grudge; a fight or a check with grudge {hook.grudge} settles it")
    if hook.past:
        raise Rejected(f"hook {hook.id} is word of a past character; meet_past_character closes it")
    if hook.written:
        raise Rejected(f"hook {hook.id} is word of someone; introduce_npc with their name closes it")
    if not args.reason.strip():
        raise Rejected("say how the story settled it")
    if hook.turn == sim.turn:
        raise Rejected(f"hook {hook.id} was registered this turn; it closes once it has come back")
    if legend_people.their_side(hook) and args.kept is False:
        raise Rejected(f"hook {hook.id} is a deal nobody can break: it is done exactly as it was said")
    if hook.promise and args.kept is None:
        raise Rejected(f"hook {hook.id} is a promise to {hook.who}; say with kept whether it was kept")
    if hook.companion_step:
        own_story.check_step(sim, hook, args.kept, args.branch)
    elif args.branch is not None:
        raise Rejected(f"hook {hook.id} has no branch; leave it out")
    if hook.hunt:
        rare_finds.check_step(sim, hook, args.kept)
    if args.home_harmed:
        home.check_harm(sim, hook)
    sim.emit("hook_closed", {"hook_id": hook.id, "reason": args.reason.strip()})
    if hook.promise:
        trust.close_promise(sim, hook.id, kept=bool(args.kept))
    if hook.companion_step:
        own_story.close_step(sim, hook, bool(args.kept), args.branch)
    if hook.hunt:
        rare_finds.close_step(sim, hook, bool(args.kept))
    threads.note(sim, hook, args.kept, args.faded)
    harmed = {"home_harmed": home.harm(sim)} if args.home_harmed else {}
    return {"hook_id": hook.id, "closed": True, **harmed}


def _start_fight(sim: Simulation, args: StartFight) -> dict[str, Any]:
    if args.tracked and sim.state.tracked_on == sim.state.day:
        raise Rejected("one tracked fight a day")
    if args.scouted:
        lasting.check_scouted(sim.state)
    if args.left is not None:
        if any(f.was for f in args.foes):
            raise Rejected("either was or left: what the character did beforehand counts once")
        check_left(sim.state, args.left, sim.turn)
    cast = fight_tricks.last_cast(sim.state, sim.turn)
    done = _open_fight(sim, args)
    skill_growth.before_fight(sim, cast.skill if cast is not None else None)
    rare_field.under_the_sky(sim, args.indoors)
    if args.left is not None:
        done["left"] = take_left(sim, args.left)
    if args.scouted:
        scouted(sim)
        lasting.spend(sim, "scout", "fight")
    return done


def _for_first(sim: Simulation, args: FightMove) -> str | None:
    return companion.order_for_first(sim, args.order, args.order_to)


ONE_DOWN = {"elite": "standard", "standard": "minion"}  # What a plan leaves of a foe (D-232).


def _leave_rift(sim: Simulation, args: LeaveRift) -> dict[str, Any]:
    story_loop.check_leave(sim)
    return rifts.leave(sim, args.reason)


def _open_fight(sim: Simulation, args: StartFight) -> dict[str, Any]:
    data = sim.rules.data
    if sim.state.in_story_rift and (args.back or args.grudge is not None):  # D-264.
        raise Rejected("in there the only foes are the story's own and people; name them in foes")
    if args.back:
        if args.beside or args.stays_out:
            raise Rejected("whoever fought beside the character is still there; no beside with back")
        if args.foes or args.grudge is not None or args.ambush or args.tracked:
            raise Rejected("back brings the foes that were left; no foes, grudge, ambush or tracked with it")
        lead_foe.check_back(sim.state, data)
        return come_back(sim)
    if args.ambush:
        adapted_talents.check_sneak(sim.state, data)
    if args.grudge is not None:
        rare_story.check_fight(sim, [])
        back = grudges.rematch(sim, args.grudge, len(args.foes))
        beside, out = allies.come_along(sim, _beside(args), args.stays_out, [back.name])
        return start_fight(
            sim,
            [(back.name, back.tier, back.threat)],
            args.ambush,
            args.tracked,
            [back.affinity],
            [back.kind],
            [back.creature],
            back,
            beside=beside,
            stays_out=out,
        )
    rifts.check_foes(sim.state, data, [f.kind for f in args.foes])  # First: it names the floor's kinds.
    affinities = []
    creatures: list[str | None] = []
    for foe in args.foes:
        kind = data.foe_of(foe.kind) if foe.kind else None
        if foe.kind and kind is None:
            raise Rejected(f"unknown foe kind {foe.kind}")
        if foe.was is not None and ONE_DOWN[foe.was] != foe.threat:
            raise Rejected(
                f"{foe.name}: a plan makes a foe one step weaker, so was: {foe.was} goes with threat "
                f"{ONE_DOWN[foe.was]}"
            )
        if kind is not None and (kind.tier, kind.threat) != (foe.tier, foe.was or foe.threat):
            raise Rejected(f"a {kind.name} is Tier {kind.tier} {kind.threat}")
        affinities.append(foe.affinity or (kind.affinity if kind else None))
        if foe.person and (foe.kind or foe.creature):
            raise Rejected(f"{foe.name} is a person or a creature, not both")
        named = kind.name if kind else (foe.creature or "").strip()
        if not named and not foe.person:
            raise Rejected(f"say what creature {foe.name} is (creature), or person: true for a person")
        creatures.append(named or None)
    comers = [
        story_foes.Comer(f.name, c or "", f.tier, f.was or f.threat, bool(f.kind))
        for f, c in zip(args.foes, creatures, strict=True)
    ]
    story_loop.check_foes(sim.state, data, comers)
    story_foes.check(sim.state, data, comers)
    rival.protect(sim.state, data, [f.name for f in args.foes])
    grudges.protect(sim.state, [f.name for f in args.foes if f.person])
    rare_story.check_fight(sim, [f.name for f in args.foes])
    companion.protect(sim.state, [f.name for f in args.foes if f.person])
    written.protect(sim.state, data, [f.name for f in args.foes if f.person])
    beside, out = allies.come_along(
        sim, _beside(args), args.stays_out, [f.name for f in args.foes if f.person]
    )
    return start_fight(
        sim,
        [(f.name, f.tier, f.threat) for f in args.foes],
        args.ambush,
        args.tracked,
        affinities,
        [f.kind for f in args.foes],
        creatures,
        was=[f.was for f in args.foes],
        own_foes=story_loop.own_foes(sim.state, data, comers),
        beside=beside,
        stays_out=out,
    )


def _beside(args: StartFight) -> list[tuple[str, str | None]]:
    return [(b.name, b.style) for b in args.beside]


def _end_fight(sim: Simulation, args: EndFight) -> dict[str, Any]:
    fight = sim.state.fight
    if fight is None:
        raise Rejected("there is no fight to end")
    if sim.state.downed:
        raise Rejected("the Downed cannot be saved this way; aid them or let the exchanges run")
    if args.got_away and rare_foes.holds(sim.state):
        raise Rejected("One Law forbids running, so no foe can break off while it holds")
    if args.got_away and (held := ways.no_running(sim.state, sim.rules.data)) is not None:
        raise Rejected(held)
    pay_kills(sim)
    jobs.fallen(sim)
    bestiary.learn_fallen(sim)
    rare_field.fight_over(sim)
    result = "got_away" if args.got_away else "story"
    casting.over(sim, "over")
    before = len(sim.events)
    effects.pay_debts(sim)
    paid = landed_words(sim.events[before:], {})
    own_talents.fight_ending(sim)
    talent_ways.fight_ends(sim)
    legend_people.fight_ending(sim)
    vows.fight_ending(sim, result)
    sim.emit("fight_ended", {"result": "story", "reason": args.reason})
    in_hand.fight_over(sim)
    loop_foes.fight_over(sim, fight)
    grudges.fight_over(sim, fight, result)
    rare_story.fight_ending(sim)
    settle_levels(sim)
    return {"fight_over": True, **({"summary": " ".join(paid)} if paid else {})}


def _fight_terms(state: GameState, data: GameData, args: FightMove) -> RequestCheck:
    """Validate a move and work out its check, from state alone, so the odds and the roll agree (GAME-02)."""
    fight = state.fight
    if fight is None:
        raise Rejected("there is no fight")
    if state.downed:
        raise Rejected("the Downed cannot act")
    if args.move in _NO_ROLL_MOVES:
        raise Rejected("an item, a rarer ability or a Talent that is the whole move does not roll")
    state = talent_ways.using(state, data, args)
    unique_fights.refuses(state, args)
    args = _on_own_stat(state, data, args)
    if args.trick is not None or args.move == fight_tricks.MOVE:
        return _trick_terms(state, data, args)
    if args.weave:
        _weave_skill(state, data, args.skill, args.weave)
    _check_offer_move(args)
    if args.move == "settle":
        settle.check(state, data, args.skill, args.trait)
    used = skill_data(state, data, args.skill)
    if args.long is not None:
        _check_long(state, used, args, args.long)
        if args.target is None and args.long == "begin" and not casting.unseen(state):
            args = args.model_copy(update={"target": fight.reachable[0].id})  # It is aimed as it lands.
    elif args.weave and casting.cuts(state, args.skill, None):
        raise Rejected("a spell that is cut short takes no weave")
    effects.check_waiting(state, data, used)
    effects.check_body(state, data, used)
    in_hand.check(state, data, used)
    if args.take_up is not None:
        in_hand.check_take(state, data, args.move, args.skill, args.take_up)
    own.check(state, data, used, args.target, args.choice, args.move, args.long is not None)
    talent_moves.check(state, data, args, used)
    act = _act(state, data, args)
    if act in (new_talents.DOUBLE, new_talents.ALL_MANA):
        _check_worth(state, data, args, act)
    if args.long is not None and args.talent and _act(state, data, args) != "open":
        raise Rejected("a spell cast over two turns takes no such Talent")
    used = talent_moves.turned(state, data, args, used)
    magic.check_form(data, used, (args.skill or "").lower(), args.move)
    effects.check_bars(state, data, args.move, used)
    rare_field.check_move(state, data, args.move, used)
    if (
        used is not None
        and used.form == "mend"
        and not state.wounds
        and not ally_parts.helps(state, data, used)
        and not effects.overfills(state, data, used)
        and not own.heals_past_full(state, data, used)
    ):
        raise Rejected("HP is full; there is nothing to mend")
    difficulty, tier = move_terms(state, data, args.move, args.target, used)
    if args.also:
        _check_also(state, data, args)
    if fight.trial and args.move == "study":
        raise Rejected("the fight of a Trial teaches nothing about its foe")
    if fight.trial and args.move == "flee" and not way_out.stays(state, data, used, args.choice):
        raise Rejected("nobody runs from a Trial; the player may yield it instead")
    if args.move == "study":
        bestiary.check_study_foe(state, foe_of(fight, args.target))
    trait = trait_of(state, data)
    if args.trait and args.move in ("cast", "study"):
        raise Rejected(f"a {args.move} cannot call on the class's trait")
    if args.trait:
        kind = trait.once_per_fight if trait else None
        if kind is None:
            raise Rejected("this class has no trait to call on in a fight")
        if fight.trait_used:
            raise Rejected(f"{trait.name if trait else 'the trait'} is spent for this fight")
        if kind == "curse" and args.move != "attack":
            raise Rejected("a curse lands with an attack on its target")
    if args.skill is not None:
        forming = args.trait and trait is not None and trait.once_per_fight == "form"
        if trait is not None and trait.form_blocks_skills and (fight.form or forming):
            raise Rejected(f"no skills while {trait.name} lasts")
        paid = _skill_cost(state, data, args)
        own.check_price(state, data, used, args.choice, *paid[:2])
    else:
        paid = (None, 0, 0)
        own.check_price(state, data, None, args.choice)
    called = talents.called(state, data, args) if act == new_talents.KEEP else None
    if called is not None:
        new_talents.check_keep(state, called, paid)
    return _FightCheck(
        stat=defence_stat(state, data, args.stat, args.move),  # type: ignore[arg-type]
        difficulty=Difficulty(difficulty),
        challenge_tier=tier,
        approach=Approach.FORCE if args.move == "attack" else Approach.OTHER,
        skill=args.skill,
        stakes=f"{args.move} in the fight",
        twice=talents.name_of(state, data, "pay_double") if act == new_talents.DOUBLE else "",
    )


def _check_worth(state: GameState, data: GameData, args: FightMove, act: str) -> None:
    """Refuse to pay for a better roll that would change nothing: this move needs no roll, or, for Pay Double,
    it is rolled twice already or has been rolled (D-257)."""
    name = talents.name_of(state, data, "pay_double" if act == new_talents.DOUBLE else "all_mana")
    plain = args.model_copy(update={"talent": False, "which_talent": None, "talent_target": None})
    try:
        bare = check_terms(state, data, plain.model_dump())
    except Rejected:
        return  # What the Talent itself allows, such as a skill that waits.
    if bare.sure or bare.odds.outcome is not None:
        raise Rejected(f"this move needs no roll, so {name} would be wasted")
    if act == new_talents.DOUBLE and bare.args is not None:
        if legend_rolls.roll_to_use(state) is not None or adapted_talents.next_roll(state) is not None:
            raise Rejected(f"the next roll is made already, so {name} would be wasted")
        if _luck(state, data, bare.args, args.move, args.target) is not None:
            raise Rejected(f"this move is rolled twice already, so {name} would be wasted")


def _to_hardest(state: GameState, data: GameData, args: FightMove) -> FightMove:
    """Terms for every foe at once (Talk While You Fight, D-257) are rolled against the hardest one."""
    if state.fight is None or not args.talent or args.move != "settle" or not args.talent_says:
        return args
    stands = talent_ways.using(state, data, args)
    if not new_talents.to_all(stands, data, _act(state, data, args)):
        return args
    more = settle.offer_bonus(data, args.offer)
    found: list[tuple[int, str]] = []
    for foe in state.fight.reachable:
        one = args.model_copy(update={"target": foe.id})
        terms = _fight_terms(stands, data, one)
        found.append(
            (
                _rolled_terms(stands, data, terms, "settle", foe.id, extra=more, in_fight=True).odds.chance
                or 0,
                foe.id,
            )
        )
    return args.model_copy(update={"target": min(found)[1]}) if found else args


_NOT_WITH_TRICKS = (
    "trait",
    "talent",
    "which_talent",
    "talent_target",
    "talent_affinity",
    "weave",
    "long",
    "rare",
    "also",
    "item",
    "choice",
    "offer",
    "talent_says",
)


def args_target(data: GameData, args: FightMove) -> str | None:
    """The foe a trick acts on; None for one that acts on no foe, whichever the call names (D-254)."""
    assert args.trick is not None
    return args.target if fight_tricks.needs_target(data, args.trick) else None


def _trick_terms(state: GameState, data: GameData, args: FightMove) -> RequestCheck:
    """The check of a trick (D-254): the fit stored with it sets the difficulty, and its foe the tier, or the
    highest of those standing. A skill in it is known, rested and paid for, and nothing else of it counts."""
    fight, trick = state.fight, args.trick
    assert fight is not None
    if args.move != fight_tricks.MOVE or trick is None:
        raise Rejected("move trick and the field trick go together, and with no other move")
    extras = [name for name in _NOT_WITH_TRICKS if getattr(args, name)]
    if unique_parts.says_only(state, data, args.talent_says):  # D-261.
        extras = [name for name in extras if name != "talent_says"]
    if extras:
        raise Rejected(f"a trick takes no {' or '.join(extras)}")
    skill_growth.check(state, data, args)  # Quick Trick, and no other way (D-258).
    row = fight_tricks.fit_of(trick, data)
    used = skill_data(state, data, args.skill)
    own.check(state, data, used, None, None, args.move)
    talent_moves.check(state, data, args, used)
    effects.check_bars(state, data, args.move, used)
    rare_field.check_move(state, data, args.move, used)
    foe = foe_of(fight, args.target) if fight_tricks.needs_target(data, trick) else None
    fight_tricks.check(state, data, trick, args.target, foe, (args.skill or "").lower() or None)
    if args.skill is not None:
        class_trait = trait_of(state, data)
        if class_trait is not None and class_trait.form_blocks_skills and fight.form:
            raise Rejected(f"no skills while {class_trait.name} lasts")
        _skill_cost(state, data, args)
    elif args.pay_with_hp or args.pay_with_stamina or args.pay_with_coin or args.overspend:
        raise Rejected("a trick with no skill costs nothing to pay")
    return RequestCheck(
        stat=defence_stat(state, data, args.stat, args.move),  # type: ignore[arg-type]
        difficulty=Difficulty(row.difficulty),
        challenge_tier=foe.tier if foe is not None else max(f.tier for f in fight.standing),
        approach=Approach.OTHER,
        skill=args.skill,
        stakes="a trick in the fight",
    )


def graded_trick(sim: Simulation, args: FightMove) -> FightMove:
    """The call with its fit worked out from the scenes the player has read, whatever the narrator said."""
    state, data, trick = sim.state, sim.rules.data, args.trick
    if state.fight is None:
        raise Rejected("there is no fight")
    if trick is None:
        raise Rejected("move trick needs trick: what it does and what it is done with")
    plain = trick.model_copy(update={"graded": fight_tricks.Graded(fit="fair")})
    _fight_terms(state, data, args.model_copy(update={"trick": plain}))  # What can't be is refused first.
    foe = foe_of(state.fight, args.target) if fight_tricks.needs_target(data, trick) else None
    if unique_kept.tooled(talent_ways.using(state, data, args)):  # No scene has told of it yet (D-261).
        fit = fight_tricks.Graded(fit="good")
    else:
        fit = fight_tricks.grade(sim.told, state, data, trick, foe, skill_data(state, data, args.skill))
    kept = trick.model_copy(update={"graded": fit})
    return args.model_copy(update={"trick": kept, "target": foe.id if foe is not None else None})


def _fight_trick(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """A trick (MF16.S2, D-254). Until the player has seen its odds nothing rolls and nothing is spent."""
    state, data = sim.state, sim.rules.data
    if not args.confirmed or args.trick is None or args.trick.graded is None:
        args = graded_trick(sim, args)
    if not args.confirmed:
        return {
            "preview": "the player sees what it does and their modifier first",
            "check": _stored(sim, args),
        }
    trick, target = args.trick, args_target(data, args)
    assert trick is not None
    request = _fight_terms(state, data, args)
    if args.order is not None:
        companion.check_order(sim, args.order, args.order_to)
    price = _skill_cost(state, data, args) if args.skill is not None else (None, 0, 0)
    if args.ally_trait is not None:
        ally_parts.check_trait(
            sim, args.ally_trait, _for_first(sim, args), price[1] if price[0] == "mana" else 0
        )
    opened = len(sim.events)
    lost = casting.on_move(sim, args.move, None)  # A spell that was building is lost, also this same one.
    if args.order is not None:
        companion.order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.use_trait(sim, args.ally_trait)
    backlash = _spend_skill(sim, args, price) if args.skill is not None else None
    fight_tricks.use_up(sim, trick)
    extra = fight_tricks.extra(trick, data, state)
    checked: dict[str, Any] = {"check_id": None, "outcome": Outcome.SUCCESS.value}
    if not unique_kept.tooled(state):  # D-261.
        checked = roll_check(sim, request, args.move, target, extra=extra, in_fight=True)
    outcome = Outcome(checked["outcome"])
    legend_fights.note_used(sim, args)
    skill = (args.skill or "").lower() or None
    if outcome in magic.CLEAN:
        on_ground = fight_tricks.GROUND in (trick.result, trick.then)
        skill_growth.did_trick(sim, skill_data(state, data, args.skill), on_ground)
    resolved = resolve_exchange(
        sim,
        args.move,
        target,
        outcome,
        opened=opened,
        stat=request.stat,
        trick=trick,
        trick_skill=skill,
        quick=skill_growth.is_quick(args),
    )
    resolved["summary"] = " ".join(w for w in (lost, resolved["summary"]) if w)
    if args.skill is not None:
        magic.count_use(sim, skill_data(state, data, args.skill), args.move, outcome)
        rare_field.wish_over(sim, args.skill)
    return {
        "check_id": checked["check_id"],
        "outcome": outcome.value,
        **({"backlash": backlash} if backlash else {}),
        **resolved,
    }


def can_attack(state: GameState, data: GameData, foe: Foe, skill: str) -> bool:
    """Whether an attack with this skill on this foe would be accepted now: known, rested, paid for."""
    try:
        _fight_terms(state, data, FightMove(move="attack", target=foe.id, stat="vigor", skill=skill))
    except Rejected:
        return False
    return True


def _check_also(state: GameState, data: GameData, args: FightMove) -> None:
    """The foes the player named beside the target: within reach, and no more than the skill goes on to, so
    the engine never drops a name in silence (D-240)."""
    assert state.fight is not None
    if args.long is not None:
        raise Rejected("a spell cast over two turns reaches every foe, so leave also out")
    ids = [f.id for f in state.fight.others(args.target)]
    if len(set(args.also)) < len(args.also) or not set(args.also) <= set(ids):
        raise Rejected(f"also names other foes within reach, each once: {ids}")
    skill = talent_moves.turned(state, data, args, _moving_skill(state, data, args))
    most = further_targets(state, data, skill)
    if len(args.also) > most:
        what = skill.name if skill is not None else f"{args.move} with no skill"
        if not most:
            raise Rejected(f"{what} goes on to no foe the player picks, so leave also out")
        more = f"{most} more foe{'s' if most > 1 else ''}"
        raise Rejected(f"{what} goes on to {more}: name at most {most} in also")


def _check_long(state: GameState, skill: Skill | None, args: FightMove, long: str) -> None:
    """A long version goes alone: nothing else changes how it is cast, or what pays for it (D-210)."""
    casting.check(state, skill, long)
    finishing = ("talent",) if long != "finish" else ()  # Take the Hit may go with it (`talent_moves.check`).
    extras = ("trait", *finishing, "weave", "pay_with_hp", "pay_with_coin")
    if any(getattr(args, name) for name in extras):
        raise Rejected("a spell cast over two turns takes no trait, Talent, weave or other price")


def _act(state: GameState, data: GameData, args: FightMove) -> str | None:
    """What the Talent this move calls on does, or None when it calls on none."""
    held = talents.called(state, data, args)
    return talents.act_of(held) if held is not None else None


def _skill_cost(state: GameState, data: GameData, args: FightMove) -> tuple[str | None, int, int]:
    """(pool, cost, overspent percent) of the move's skill, or Rejected if it cannot be used now.

    The pool is "hp" when Surge pays a mana cost in HP (D-045). An `overdrive` skill also costs HP (D-128),
    and HP must stay above all it costs.
    """
    state = talent_ways.using(state, data, args)
    if _act(state, data, args) in talent_moves.ON_TOP:
        return (
            None,
            0,
            0,
        )  # Paid for when it was cast, or the animal's; `talent_moves.check` settled the rest.
    skill = _moving_skill(state, data, args)
    paid = _pool_cost(state, data, args, skill)
    extra = effects.overdrive_cost(state, data, skill)
    if extra and state.hp <= extra + (paid[1] if paid[0] == "hp" else 0):
        raise Rejected(f"{args.skill} costs {extra} HP more, which would drop the character")
    return paid


def _moving_skill(state: GameState, data: GameData, args: FightMove) -> Skill | None:
    """The move's skill with its weave on, so a price shown before the cast is the price paid (GAME-02)."""
    skill = skill_data(state, data, (args.skill or "").lower())
    if skill is None or not args.weave:
        return skill
    return skill.model_copy(update={"effects": (*affinity.own_signatures(data, skill), *args.weave)})


WAIT_SKIPPED = (
    "again",
    "push",
    "spark",
    new_talents.SKIP,
)  # Acts of a Talent that use a skill which still waits (MP3.S13).


def _grew_act(state: GameState, data: GameData, act: str, way: int) -> bool:
    """Whether the Talent with this act has grown in this way (D-257)."""
    held = talents.with_act(state, data, act)
    return held is not None and held.way(way)


def _split_rest(state: GameState, data: GameData, args: FightMove, skill: Skill) -> tuple[str, int]:
    """Iron Breath, way 2 (D-257): the other pool, and what it pays of a price the skill's own pool can't
    meet. Nothing when the player does not split it, or need not."""
    held = talent_ways.grew(state, data, "pool_swap", 2)
    if skill.pool is None or not talent_ways.said(state, held, "split"):
        return "", 0
    cost = skill_cost(state, data, skill)
    cost += affinity.weave_extra(data.affinity_rules, cost, len(args.weave))
    mine, other = (state.mana, state.stamina) if skill.pool == "mana" else (state.stamina, state.mana)
    rest = max(0, cost - max(0, mine))
    if rest > other:
        raise Rejected(f"{skill.name} costs more than both pools hold")
    return ("stamina" if skill.pool == "mana" else "mana"), rest


def _pool_cost(
    state: GameState, data: GameData, args: FightMove, skill: Skill | None
) -> tuple[str | None, int, int]:
    name = (args.skill or "").lower()
    if name not in state.usable_skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    short = args.trick is None and casting.cuts(state, name, args.long)  # A trick loses the spell (D-254).
    act = _act(state, data, args)
    if skill is not None and act != new_talents.ALL_MANA and (args.long == "finish" or short):
        return skill.pool, 0, 0  # Paid for when it was begun (D-210).
    if skill is not None and act != new_talents.ALL_MANA and rare_field.wished(state, name):
        return skill.pool, 0, 0  # A Small Wish (D-208): once, for free.
    if skill is not None and act != new_talents.ALL_MANA and own.covers(state, data, skill, args.choice):
        return skill.pool, 0, 0  # A bottled spell was paid for when it was bottled (MF15.S3).
    if skill is not None and act != new_talents.ALL_MANA and unique_kept.free(state, skill):
        return skill.pool, 0, 0  # Kept on ice, or never learned: once, with no wait (D-261).
    if skill is not None:
        limits.check(state, skill, args.target)
    skipped = act in WAIT_SKIPPED
    skipped = skipped or (act in ("swap", new_talents.ALL_MANA) and _grew_act(state, data, str(act), 2))
    if state.cooldowns.get(name) and not (skipped or (skill is not None and own.ready(state, data, skill))):
        raise Rejected(f"{args.skill} is cooling down")
    if act == new_talents.ALL_MANA:
        return "mana", state.mana, 0
    if skill is None or skill.pool is None:
        return None, 0, 0  # A skill with no data, such as an origin's, costs nothing yet.
    cost = skill_cost(state, data, skill)
    if _free_by(state, data, args, skill) is not None or new_talents.free_setup(state, data, act):
        return skill.pool, 0, 0  # A free use cannot overspend, and Surge has nothing to pay (magic S2).
    cost += affinity.weave_extra(data.affinity_rules, cost, len(args.weave))  # A weave's price (MA.S4).
    cost = new_talents.charged(state, data, act, skill, cost)  # Twice, for some (D-257).
    spared = effects.hp_spared(state)
    if (cost or spared) and effects.blood_price(state, data, skill) is not None:
        if args.pay_with_stamina or args.pay_with_coin:
            raise Rejected(f"{skill.name} is paid in HP")
        if spared:  # Clot takes the price away (MF16).
            return "hp", 0, 0
        if state.hp <= cost:  # Bloodprice (Blood): the cost is paid in HP, and HP must stay above it (D-103).
            raise Rejected(f"paying {cost} HP would drop the character")
        return "hp", cost, 0
    if unique_fights.bargains(state):  # D-261.
        if state.hp <= cost:
            raise Rejected(f"paying {cost} HP would drop the character")
        return "hp", cost, 0
    if swapped := _price_swap(state, data, args, skill, cost):
        return (*swapped, 0)
    if args.pay_with_stamina:
        pool = _swap_pool(state, data, skill)
        current, maximum = state.stamina, state.max_stamina
    elif args.pay_with_hp:
        trait = trait_of(state, data)
        if trait is None or not trait.hp_for_mana or skill.pool != "mana":
            raise Rejected("only a Surge can pay a mana cost in HP")
        if state.hp <= cost:
            raise Rejected(f"paying {cost} HP would drop the character")
        return "hp", cost, 0
    else:
        pool = skill.pool
        current, maximum = (
            (state.mana, state.max_mana) if skill.pool == "mana" else (state.stamina, state.max_stamina)
        )
    breath = talent_ways.grew(state, data, "pool_swap", 1)
    if skill.pool == pool == "stamina" and talent_ways.said(state, breath, "mana"):  # Iron Breath (D-257).
        pool, current, maximum = "mana", state.mana, state.max_mana
    if not args.pay_with_stamina and pool == skill.pool:
        cost -= _split_rest(state, data, args, skill)[1]
    after = current - cost
    if after >= 0:
        return pool, cost, 0
    if act == adapted_talents.PUSH and _grew_act(state, data, act, 2):  # All that is left (D-257).
        return pool, max(0, current), 0
    if not args.overspend:
        raise Rejected(f"{args.skill} costs more {pool} than is left; the player must choose to overspend")
    percent = math.ceil(-after * 100 / maximum) if maximum else 100
    if percent > data.combat.overspend_limit_percent:
        raise Rejected(f"{args.skill} would overspend past the limit")
    return pool, cost, percent


def _free_by(state: GameState, data: GameData, args: FightMove, skill: Skill) -> Held | None:
    """The Talent that pays for this skill, also one that another Talent called on with this move sets off."""
    if _act(state, data, args) == new_talents.ALL_MANA:
        return None
    return talents.free_by(state, data, skill) or talents_on_talents.pays(state, data, skill, args)


def _swap_pool(state: GameState, data: GameData, skill: Skill) -> str:
    """Iron Breath (`pool_swap`, D-084): the pool a mana cost may be paid from instead, or Rejected."""
    pool = talents.pays_from(state, data)
    if pool is None:
        raise Rejected("only an Iron Breath Talent pays a mana cost from stamina")
    if skill.pool != "mana":
        raise Rejected(f"{skill.name} costs {skill.pool}; Iron Breath pays only mana costs")
    return pool


def _price_swap(
    state: GameState, data: GameData, args: FightMove | _Paid, skill: Skill, cost: int
) -> tuple[str, int] | None:
    """A `price_swap` Talent (D-197): (`hp` or `coin`, the price) of a mana cost it pays now, None when the
    call pays another way, or Rejected. A Surge pays in HP too, and is left to its own rule."""
    if args.pay_with_hp + args.pay_with_stamina + args.pay_with_coin > 1:
        raise Rejected("pay a cost one way: HP, stamina or coin")
    coin, hp = talents.pays_in(state, data, "coin"), talents.pays_in(state, data, "hp")
    if args.pay_with_coin and coin is None:
        raise Rejected("only a Paid in Silver Talent pays a mana cost in coin")
    if not isinstance(args, FightMove) and args.pay_with_hp and hp is None:
        raise Rejected("only a Red Ink Talent pays for a cast in HP")
    held = coin if args.pay_with_coin else hp if args.pay_with_hp else None
    if held is None:
        return None
    if skill.pool != "mana" and not (skill.pool == "stamina" and held.way(1)):  # D-257.
        raise Rejected(f"{skill.name} has no mana cost to pay another way")
    pays, price = str(held.params["pays"]), cost * int(held.params["rate"])
    if pays == "coin" and state.purse_cp < price:
        raise Rejected(f"it costs {format_cp(price)} and the character has {format_cp(state.purse_cp)}")
    if pays == "hp" and state.hp <= price:
        raise Rejected(f"paying {price} HP would drop the character")
    return pays, price


def _pay_price(sim: Simulation, skill: Skill, pays: str, price: int) -> None:
    """Pay what `_price_swap` found."""
    if not price:
        return
    if pays == "coin":
        sim.emit("currency_changed", {"delta_cp": -price, "reason": skill.name})
        return
    amount = min(price, sim.state.hp - 1)  # A weave's own backlash may have come first.
    sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": "talent", "reason": skill.name})


def _price_words(pool: str | None, cost: int) -> str:
    if not pool or not cost:
        return "no cost"
    if pool == TIME:
        return "an hour"
    return format_cp(cost) if pool == "coin" else f"{cost} {'HP' if pool == 'hp' else pool}"


def _wait(skill: Skill | None) -> int:
    """A cooldown of N shuts out the next N exchanges, and this exchange's own end also ticks it."""
    return skill.cooldown + 1 if skill is not None and skill.cooldown else 0


def _spend_skill(
    sim: Simulation, args: FightMove, price: tuple[str | None, int, int], paid: bool = False
) -> str | None:
    """Pay a skill's cost; an overspent pool rolls backlash, whose row is returned for the move's result.
    `price` is `_skill_cost`, worked out before a weave's backlash could change what is left to pay with.
    `paid`: it was paid for when its long version began (D-210)."""
    pool, cost, overspent = price
    spared = False  # A price in HP that is not taken (Clot, MF16).
    name = (args.skill or "").lower()
    skill = skill_data(sim.state, sim.rules.data, name)
    unasked = skill is not None and unique_kept.free(sim.state, skill)  # D-261.
    # A long spell that is only begun starts its wait when it lands (D-210).
    cooldown = 0 if args.long == "begin" and not casting.unseen(sim.state) else _wait(skill)
    if pool == "coin" or (
        pool == "hp" and args.pay_with_hp and talents.pays_in(sim.state, sim.rules.data, "hp") is not None
    ):
        assert skill is not None and pool is not None
        _pay_price(sim, skill, pool, cost)
        pool, cost = None, 0
    if pool == "hp":
        priced = skill is not None and effects.blood_price(sim.state, sim.rules.data, skill) is not None
        spared = priced and not cost
        if not spared:
            sim.emit(
                "effect_applied",
                {
                    "kind": "damage",
                    "amount": min(cost, sim.state.hp - 1),  # A weave's own backlash may have come first.
                    "source": "blood_price" if priced else "surge",
                    "reason": name,
                },
            )
        pool, cost = None, 0
    drive = effects.overdrive_cost(sim.state, sim.rules.data, skill)
    if spared or (not drive and effects.overdrive_cost(sim.state, sim.rules.data, skill, spared=False)):
        effects.spare_hp(sim)
    if drive:  # Overdrive (D-128): HP paid on top of the pool.
        drive = min(drive, sim.state.hp - 1)
        sim.emit("effect_applied", {"kind": "damage", "amount": drive, "source": "overdrive", "reason": name})
    free = _free_by(sim.state, sim.rules.data, args, skill) if skill is not None and not paid else None
    swapped = args.pay_with_stamina and free is None
    if free is not None and free.kind == "join_free" and free.way(1):  # The companion helps (D-257).
        companion.steadied(sim, free.id, free.label)
    if free is not None and free.kind == "join_free" and free.way(2):  # It has no wait either (D-257).
        cooldown = 0
    if free is not None and free.kind == talents_on_talents.SPELL and free.way(2):
        cooldown = 0
    act = _act(sim.state, sim.rules.data, args)
    if act == new_talents.SKIP and _grew_act(sim.state, sim.rules.data, act, 2):
        cooldown = max(0, cooldown - 1)
    whole = act == new_talents.ALL_MANA
    cooldown = 0 if unasked else cooldown
    if (
        skill is not None
        and free is None
        and not paid
        and not unasked
        and pool == skill.pool
        and not (swapped or whole)
    ):
        other, rest = _split_rest(sim.state, sim.rules.data, args, skill)
        if rest:
            sim.emit("pool_paid", {"pool": other, "amount": rest, "reason": f"{skill.name}, the rest"})
    waits = own.shared_wait(sim.state, sim.rules.data, skill) if cooldown else []
    sim.emit(
        "skill_spent",
        {
            "skill": name,
            "pool": pool,
            "cost": cost,
            "cooldown": cooldown,
            **({"shared": waits} if waits else {}),
            **({"free": True, "talent": free.id} if free is not None else {}),
            **({"swapped": True} if swapped else {}),
        },
    )
    if skill is not None:
        limits.use(sim, skill, args.target)
    new_talents.spent(sim, skill)
    unique_fights.spent(sim, name, *price[:2])
    if not overspent:
        return None
    if swapped and talents.safe_swap(sim.state, sim.rules.data):
        return None  # Iron Breath's Tier 3 facet: overspending the pool it pays from brings no backlash.
    row = magic.roll_backlash(sim, name, pool, args.stat, overspent)
    if row == "injury":
        injure(sim, f"overspending {name}", name)
    return row


def _refund(sim: Simulation, skill: Skill, pool: str | None, cost: int, outcome: Outcome) -> str | None:
    """A `refund` Talent (D-197): a failed skill of its affinity gives back what its pool paid."""
    state, data = sim.state, sim.rules.data
    if outcome is Outcome.FAILURE and (back := _swap_back(sim, skill)):
        return back
    if outcome is not Outcome.FAILURE or not cost or pool not in ("mana", "stamina"):
        return None
    held = talents.refund(state, data, skill)
    if held is None:
        return None
    name = held.label
    if held.way(2) and talent_ways.said(state, held, "hp"):  # As HP instead (D-257).
        heal = min(cost, state.mendable)
        if heal:
            sim.emit("effect_applied", {"kind": "heal", "amount": heal, "source": "talent", "reason": name})
        return f"{name}: the {cost} {pool} spent on {skill.name} comes back as {heal} HP."
    sim.emit("skill_refunded", {"skill": skill.id, "pool": pool, "amount": cost, "name": name})
    return f"{name}: the {cost} {pool} spent on {skill.name} comes back."


def _swap_back(sim: Simulation, skill: Skill) -> str:
    """Paid in Silver and Red Ink, way 2 (D-257): what the skill that just failed was paid with comes back."""
    state, data, rolls = sim.state, sim.rules.data, 0
    for type_, p in reversed(sim.events):
        rolls += type_ == "check_resolved"
        if rolls > 1 or type_ == "skill_refunded":
            break  # What was paid for an earlier try.
        coin = type_ == "currency_changed" and p["delta_cp"] < 0
        hp = type_ == "effect_applied" and p["kind"] == "damage" and p["source"] == "talent"
        if p.get("reason") != skill.name or not (coin or hp):
            continue
        held = talents.pays_in(state, data, "coin" if coin else "hp")
        if held is None or not held.way(2):
            return ""
        said = f"{held.label}: {skill.name} fails, and its price comes back"
        if coin:
            sim.emit("currency_changed", {"delta_cp": -p["delta_cp"], "reason": said})
        elif amount := min(p["amount"], state.mendable):
            back = {"kind": "heal", "amount": amount, "source": "talent", "reason": held.label}
            sim.emit("effect_applied", back)
        return f"{said}."
    return ""


def _weave_skill(state: GameState, data: GameData, name: str | None, ids: list[str]) -> Skill:
    """The skill a weave changes, or Rejected: the affinity's rules (`affinity.weave_refusal`) and whether
    the skill's form carries each change's kind at all (MA.S4; a change with no effect costs nothing)."""
    skill = skill_data(state, data, name)
    if name is None or skill is None or (name or "").lower() not in state.skills:
        raise Rejected("a weave changes a skill on the sheet")
    refusal = affinity.weave_refusal(state, data, skill, ids)
    if refusal is not None:
        raise Rejected(refusal)
    for effect_id in ids:
        row = data.effect_of(effect_id)
        assert row is not None  # weave_refusal checked it.
        if skill.form is None or not effects.carries(skill, row.kind):
            raise Rejected(f"{skill.name} ({skill.form or 'no form'}) cannot carry {row.name}")
    return skill


def asks_price(state: GameState, args: FightMove | Cast) -> bool:
    """A weave shows its price and waits, but only the first time it is used (D-232)."""
    return bool(args.weave) and not args.confirmed and not affinity.knows_weave(state, args.skill, args.weave)


def weave_price(state: GameState, data: GameData, skill: Skill, ids: list[str]) -> str:
    """What a weave costs now, in words; empty when it costs nothing."""
    base = skill_cost(state, data, skill) if skill.pool else 0
    cost = base + affinity.weave_extra(data.affinity_rules, base, len(ids))
    worn = [row.kind for i in (*skill.effects, *ids) if (row := data.effect_of(i)) is not None]
    return _with_overdrive(state, data, skill, "hp" if "blood_price" in worn else skill.pool, cost)


def _woven_cost(state: GameState, data: GameData, skill: Skill, args: FightMove | Cast) -> str:
    """The same for one move or cast, by the sum that takes it (GAME-02)."""
    if isinstance(args, FightMove):
        pool, cost, _ = _skill_cost(state, data, args)
    else:
        pool, cost = _cast_price(state, data, skill, args)
    return _with_overdrive(state, data, skill, pool, cost)


def woven_cost(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """What a stored fight move or cast with a weave costs now; Rejected if it can't be made now."""
    args = FightMove.model_validate(check) if "move" in check else Cast.model_validate(check)
    return _woven_cost(state, data, _weave_skill(state, data, args.skill, args.weave), args)


def trick_price(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """What a stored trick's skill costs now, in words; empty when it is free or there is none (D-254)."""
    return skill_price(state, data, FightMove.model_validate(check))


def skill_price(state: GameState, data: GameData, args: FightMove) -> str:
    """The same for the skill of any move."""
    skill = skill_data(state, data, args.skill)
    if skill is None:
        return ""
    pool, cost, over = _skill_cost(state, data, args)
    said = _with_overdrive(state, data, skill, pool, cost)
    return f"{said}, more than you have left" if over else said


def first_spell(state: GameState, data: GameData, action: Action) -> str | None:
    """What a choice with no roll casts to make its weapon, and the price, for its card (D-316). Empty when
    it casts nothing, None when the character can't pay, or when it starts a fight and the path that the skill
    needs there isn't carried: paths can be changed after the scene (MF22.S17)."""
    skill = skill_data(state, data, action.casts_first)
    if skill is None:
        return ""
    if action.opens_fight and own.not_carried(state, data, skill) is not None:
        return None
    try:
        price = skill_price(state, data, FightMove(move="attack", stat="agility", skill=skill.id))
    except Rejected:
        return None
    price = price or "nothing"
    if action.opens_fight:
        return f"The weapon is not made yet: {skill.name} makes it with your first move, for {price}."
    return f"{skill.name} costs {price}."


def _with_overdrive(state: GameState, data: GameData, skill: Skill, pool: str | None, cost: int) -> str:
    """The price in words, with the HP an `overdrive` skill takes on top; empty when it is free."""
    more = effects.overdrive_cost(state, data, skill)
    said = [_price_words(pool, cost)] if pool and cost else []
    return " and ".join([*said, *([f"{more} HP"] if more else [])])


def weave_preview(state: GameState, data: GameData, args: FightMove | Cast) -> str:
    """A weave's price and risk before anything rolls (MA.S4, J6): the same sums as the cast."""
    skill = _weave_skill(state, data, args.skill, args.weave)
    names = " + ".join(row.name for i in sorted(args.weave) if (row := data.effect_of(i)) is not None)
    cost = _woven_cost(state, data, skill, args)
    if isinstance(args, FightMove):
        _fight_terms(state, data, args)
    else:
        _cast_terms(state, data, args)
    check_preview(state, data, args.model_dump())
    risk = affinity.weave_risk(data.affinity_rules, len(args.weave))
    return f"{skill.name} + {names}: {cost or 'no cost'}. Light backlash: {risk_band(risk)}."


def weave_text(state: GameState, data: GameData, check: dict[str, Any]) -> str:
    """`weave_preview` for a stored fight move or cast with a weave (the session's preview, D-050)."""
    return weave_preview(
        state, data, FightMove.model_validate(check) if "move" in check else Cast.model_validate(check)
    )


def _weave_cast(sim: Simulation, skill: Skill, args: FightMove | Cast, cost: int, pool: str | None) -> str:
    """Record a confirmed weave before its cost is spent, then its one risk roll (MA.S4). Returns the row."""
    rules = sim.rules.data.affinity_rules
    risk = affinity.weave_risk(rules, len(args.weave))
    roll = sim.rng.roll("combat", 100)
    row = magic.weave_row(sim.rules.data, risk, roll)
    sim.emit("weave_cast", {"skill": skill.id, "effects": sorted(args.weave), "cost": cost, "risk": risk,
                            "roll": roll, "row": row})  # fmt: skip
    return magic.weave_backlash(sim, skill.id, pool, args.stat, risk, roll)


def weavable(state: GameState, data: GameData) -> dict[str, list[tuple[str, str, str]]]:
    """Each awake affinity's label and the changes it can weave, as (id, name, rule) (MA.S4, the sheet)."""
    if not affinity.on(state):
        return {}
    found: dict[str, list[tuple[str, str, str]]] = {}
    for name in affinity.awake(state):
        rows = [e for e in data.effects if e.affinity == name and affinity.signature(e)]
        if rows:
            found[data.affinities.label(name)] = [(e.id, e.name, effects.rule_words(e)) for e in rows]
    return found


def weave_takers(state: GameState, data: GameData, effect_id: str) -> list[Skill]:
    """The skills on the sheet that take this change, by the rules that refuse a weave (D-232)."""
    found = []
    for name in state.skills:
        try:
            found.append(_weave_skill(state, data, name, [effect_id]))
        except Rejected:
            continue
    return found


def weave_move(state: GameState, data: GameData, n: int) -> dict[str, Any]:
    """The fight move for known weave `n`, newest first from 1 (the page's WOVEN row), confirmed: the row
    showed its price and odds. Rejected if there is no such weave or no fight to use it in."""
    known = state.known_weaves[::-1]
    if state.fight is None:
        raise Rejected("a known weave is one tap in a fight; outside fights, say how the spell changes")
    if not 1 <= n <= len(known):
        raise Rejected(f"there is no known weave {n}")
    woven = known[n - 1]
    skill = skill_data(state, data, woven.skill)
    rule = data.form_rule(skill.form) if skill is not None else None
    if skill is None or rule is None or rule.move in ("none", "flee"):
        raise Rejected(f"{woven.skill} cannot be woven in a fight")
    stat = data.affinity_rules.stat_of[skill.affinity] if skill.affinity else None
    aimed = state.fight.reachable if rule.move in ("attack", "cast") else []
    target = aimed[0].id if aimed else None
    return {
        "move": rule.move,
        "stat": stat,
        "skill": skill.id,
        **({"target": target} if target else {}),
        "weave": list(woven.effects),
        "confirmed": True,
    }


def known_weave_rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The weaves this character has cast, newest first, as the page lists them (MA.S4, mock-up approved):
    a usable one in a fight carries its modifier; `n` is the number `weave_move` takes."""
    rows: list[dict[str, Any]] = []
    for n, woven in enumerate(state.known_weaves[::-1], start=1):
        skill = skill_data(state, data, woven.skill)
        if skill is None or woven.skill not in state.skills:
            continue
        names = [(row.name, effects.rule_words(row)) for i in woven.effects if (row := data.effect_of(i))]
        risk = risk_band(affinity.weave_risk(data.affinity_rules, len(woven.effects)))
        cost = weave_price(state, data, skill, woven.effects)
        odds = ""
        if state.fight is not None:
            try:
                move = FightMove.model_validate(weave_move(state, data, n))
                cost = _woven_cost(state, data, skill, move)
                odds = f"{str(move.stat).capitalize()} {check_preview(state, data, move.model_dump()).words}"
            except (Rejected, ValueError):
                odds = ""
        price = f"{cost} · backlash {risk}" if cost else f"backlash {risk}"
        rows.append(
            {
                "n": n,
                "skill": skill.id,
                "weave": list(woven.effects),
                "cost": cost,
                "label": " + ".join([skill.name, *(name for name, _ in names)]),
                "odds": odds,
                "price": price,
                "rule": f"{price} · " + "; ".join(f"{name}: {tag}" for name, tag in names),
            }
        )
    return rows


def _undone_if_refused(sim: Simulation, act: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Run something that may be refused halfway; then nothing of it has happened."""
    mark = sim.mark()
    try:
        return act()
    except Rejected:
        sim.rewind(mark)
        raise


def _fight_rare(sim: Simulation, args: FightMove, used: RareUse) -> dict[str, Any]:
    """A rarer ability in a fight (D-208): the whole move, or on top of one that then goes on as usual."""
    if sim.state.fight is None:
        raise Rejected("there is no fight")
    row = rare_use.check_move(sim.state, sim.rules.data, args.move, used)
    plain = args.model_copy(update={"rare": None})
    whole = args.move == "rare"
    if whole:
        if args.weave:
            raise Rejected("a rarer ability takes no weave")
        rare_field.check_move(sim.state, sim.rules.data, args.move, None)
        talent_moves.check(sim.state, sim.rules.data, plain, None)
        own.check_choice(sim.state, sim.rules.data, args.choice)
        if args.order is not None:
            companion.check_order(sim, args.order, args.order_to)
        if args.ally_trait is not None:
            ally_parts.check_trait(sim, args.ally_trait, _for_first(sim, args))
    opened = len(sim.events)
    lost = casting.on_move(sim, args.move, None) if whole else ""
    fell = 0
    if whole:
        own.take_price(sim, own.check_price(sim.state, sim.rules.data, None, args.choice))
        said, fell = hear_orders(sim, args.choice)
        lost = " ".join([lost, *said]).strip()
    done = rare_use.use(sim, used)
    after = done.pop("after", None)
    if sim.state.fight is None:  # It ended the fight by itself (False Death), so no move is left to make.
        return {"rare": row.id, **done}
    if whole or not sim.state.fight.standing:  # With no foe left, the move it rode is not needed.
        if whole and args.order is not None:
            companion.order(sim, args.order, args.order_to)
        if whole and args.ally_trait is not None:
            ally_parts.use_trait(sim, args.ally_trait)
        done["summary"] = f"{lost} {done['summary']}".strip()
        result = resolve_exchange(sim, "rare", None, None, opened=opened, done=done, heard=([], fell))
    else:
        try:
            result = _fight_move(sim, plain)
        except Rejected as exc:
            raise Rejected(f"with {row.name} used first: {exc}") from exc
        result["summary"] = f"{done['summary']} {result['summary']}"
    if after is not None:
        after(sim)
    return {"rare": row.id, **result}


def _use_rare_skill(sim: Simulation, args: UseRareSkill) -> dict[str, Any]:
    if sim.state.fight is not None:
        raise Rejected("in a fight, a rarer ability goes in fight_move's rare")

    def act() -> dict[str, Any]:
        done = rare_use.use(sim, args)
        after = done.pop("after", None)
        if after is not None:
            after(sim)
        return {"skill": args.skill, **done}

    return _undone_if_refused(sim, act)


def _fight_turn(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """The player's move, then the turn a character frozen by a Longest Night loses at once (D-208), and one
    that a rule takes from them (MF15.S9)."""
    at = sim.state.fight.exchange if sim.state.fight is not None else 0
    done = rare_field.thaw(sim, _fight_move(sim, args))
    fight = sim.state.fight
    if fight is None or fight.exchange == at or sim.state.downed or not (said := own.takes_turn(sim)):
        return done
    lost = resolve_exchange(sim, "still", None, None, done={"summary": f"{said}, and the foes attack."})
    rare_field.add_turn(done, lost)
    return done


def _fight_idle(sim: Simulation, args: FightMove, said: str) -> dict[str, Any]:
    """A whole turn of doing nothing, by an order (`Path.idles`): no roll and no block. A spell that is
    building waits (D-210)."""
    if args.weave or args.talent or args.trait or args.ally_trait or args.rare is not None:
        raise Rejected("this turn is spent doing nothing, so nothing else goes with it")
    if args.order is not None:  # It costs no move (D-170).
        companion.check_order(sim, args.order, args.order_to)
        companion.order(sim, args.order, args.order_to)
    done = {"summary": said}
    return {"check_id": None, **resolve_exchange(sim, "still", None, None, choice=args.choice, done=done)}


def _fight_move(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """One move. How a grown skill is used stands on the fight before anything is priced or rolled (D-258)."""
    if answers.asked(sim.state) is not None:
        return answers.answer(sim, args)
    args = _on_own_stat(sim.state, sim.rules.data, args)
    args, begun = _to_hardest(sim.state, sim.rules.data, args), len(sim.events)
    says = args.grown is not None or args.talent_says or unique_kept.of(sim.state) is not None
    if not says or sim.state.fight is None or asks_price(sim.state, args):
        done = _made_move(sim, args)
        talents_on_talents.went_off(sim, begun)
        return done

    def act() -> dict[str, Any]:
        talent_ways.used(sim, args)
        done = _made_move(sim, args)
        talents_on_talents.went_off(sim, begun)
        return done

    return _undone_if_refused(sim, act)


def _made_move(sim: Simulation, args: FightMove) -> dict[str, Any]:
    state = sim.state
    if args.move == fight_tricks.MOVE:
        return _fight_trick(sim, args)
    if args.trick is not None:
        raise Rejected("trick goes with move trick alone")
    _check_offer_move(args)
    if args.also and args.move in _NO_ROLL_MOVES:
        raise Rejected("also goes with an attack or a cast")
    sim.also = tuple(args.also)
    if args.rare is not None and not asks_price(state, args):  # A weave's price comes first.
        ability = args.rare
        return _undone_if_refused(sim, lambda: _fight_rare(sim, args, ability))
    if args.move == "rare":
        raise Rejected("move rare needs rare: which ability, and what it needs")
    if args.move == "item":
        if args.weave:
            raise Rejected("an item takes no weave")
        return _fight_item(sim, args)
    if args.move == adapted_talents.MOVE:
        return _fight_talent(sim, args)
    if args.long is not None:
        return _fight_long(sim, args, args.long)
    opened = len(sim.events)
    if asks_price(state, args):
        return {"preview": weave_preview(state, sim.rules.data, args)}  # Nothing rolls or is spent (J6).
    request = _fight_terms(state, sim.rules.data, args)
    if said := own.idles(state, sim.rules.data, args.choice):
        return _fight_idle(sim, args, said)
    _check_seen(sim, args)
    if not _offered_before(state, args):
        _check_offer(sim, args, sim.said)
    if args.order is not None:
        companion.check_order(sim, args.order, args.order_to)
    woven = None
    price = _skill_cost(state, sim.rules.data, args) if args.skill is not None else (None, 0, 0)
    if args.ally_trait is not None:
        ally_parts.check_trait(
            sim, args.ally_trait, _for_first(sim, args), price[1] if price[0] == "mana" else 0
        )
    plain = skill_data(state, sim.rules.data, args.skill)  # A weave never turns a flight into a step.
    if args.weave:
        assert plain is not None
        woven = _weave_cast(sim, plain, args, price[1], price[0])
    paid = casting.cuts(state, args.skill, None)
    by_ally = _act(state, sim.rules.data, args) == "release" and talent_ways.said(
        state, talent_ways.grew(state, sim.rules.data, "held_spell", 2), "companion"
    )  # The companion lets it go, so the spell that is building goes on (D-257).
    kept = (
        "" if by_ally else casting.on_move(sim, args.move, args.skill)
    )  # Held, cut short or dropped (D-210).
    if args.order is not None:  # It costs no move, and a refused move gives no order (D-170).
        companion.order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.use_trait(sim, args.ally_trait)
    did = skill_growth.deeds(state, sim.rules.data, plain)  # As it stands before it is paid for (D-258).
    due = own.choice_price(state, sim.rules.data, plain, args.choice)  # `_fight_terms` saw that it is there.
    trait = trait_of(state, sim.rules.data)
    if args.trait and trait is not None and state.fight is not None:
        kind = trait.once_per_fight
        sim.emit(
            "trait_used", {"trait": trait.name, "kind": kind, "foe": args.target if kind == "curse" else None}
        )
    act = _act(state, sim.rules.data, args)
    spends = (
        args.skill is not None and act not in talent_moves.ON_TOP
    )  # A held spell was paid for when it was cast.
    paying, was_full = len(sim.events), _was_full(state, price[0])
    backlash = _spend_skill(sim, args, price, paid) if spends else None
    own.take_price(sim, due)
    new_talents.paid_hp(sim, paying)
    used = talent_moves.turned(state, sim.rules.data, args, skill_data(sim.state, sim.rules.data, args.skill))
    called = talent_moves.call(sim, args)
    own.before_roll(sim, args.choice)  # MF16.
    how = way_out.way(state, sim.rules.data, plain, args.choice) if args.move == "flee" else ""
    blink = effects.sure_flee(state, sim.rules.data, used) if how in (way_out.OUT, way_out.RUNS) else None
    checked: dict[str, Any]
    if how == way_out.STAYS:  # A step never rolls (D-112).
        checked = {"check_id": None, "outcome": Outcome.SUCCESS.value}
    elif how == way_out.TRIES:
        checked = roll_check(sim, request, args.move, args.target, in_fight=True)
    elif blink is not None:  # Blink, or the Thief: the flight skips its roll and is a Triumph (D-103).
        sim.emit("effect_fired", blink._asdict())
        checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}
    elif how == way_out.OUT:  # A skill's own rule (MF16).
        checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}
    elif args.move == "flee" and grudges.in_fight(state) is not None:
        checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}  # It always works (MF.S7).
    elif args.move == "flee" and rare_field.still(state):
        checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}  # Nobody moves to stop it (D-208).
    elif own.sure(state, sim.rules.data, args.move, args.skill, args.target) or unique_kept.sure(
        state, args.move
    ):  # MF7, D-261.
        checked = {"check_id": None, "outcome": SURE.get(args.move, Outcome.SUCCESS).value}
    elif act in talent_moves.NO_ROLL:
        checked = {"check_id": None, "outcome": talent_moves.NO_ROLL[act].value}
    elif (third := mix_talents.third(state, sim.rules.data, plain)) is not None:  # MF7.S11.
        mix_talents.lands(sim, third)
        checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}
    elif new_talents.follows(state, sim.rules.data, args) is not None:  # D-257.
        new_talents.followed(sim, args.target)
        checked = {"check_id": None, "outcome": Outcome.SUCCESS.value}
    else:
        more = own.choice_bonus(state, sim.rules.data, plain, args.choice)  # MF16.
        more = (*more, *settle.offer_bonus(sim.rules.data, args.offer))
        checked = roll_check(sim, request, args.move, args.target, extra=more, in_fight=True)
    outcome = Outcome(checked["outcome"])
    legend_fights.note_used(sim, args)
    mix_talents.noted(sim, plain, args.move)
    _first_failed(sim, plain, outcome)
    refunded = _refund(sim, used, price[0], price[1], outcome) if used is not None else None
    refunded = unique_fights.gives_back(sim, used, *price[:2], outcome) or refunded  # Gust (D-261).
    doubled = talents.with_act(state, sim.rules.data, act) if act == new_talents.DOUBLE else None
    if doubled is not None and plain is not None:
        refunded = new_talents.paid_back(sim, doubled, plain, price) or refunded
    in_own_form = skill_data(state, sim.rules.data, args.skill) if act == "swap" else None
    deeds.note_cast(sim, plain if act in talent_moves.ON_TOP else used, outcome in magic.CLEAN)
    skill_growth.note(sim, plain, did, outcome in magic.CLEAN)
    asks = args.move == "attack" and outcome in magic.CLEAN and act != "swap"
    asks = asks and bool(own.asks(state, sim.rules.data, used, args.target))
    heard = hear_orders(sim, args.choice, used) if asks else None
    if heard is not None and _stands(state, args.target):
        assert used is not None and args.target is not None
        resolved = answers.ask(sim, used, args.target, outcome, act, opened, request.stat)  # MF7.
        resolved["summary"] = " ".join([*heard[0], resolved["summary"]])
    else:
        resolved = resolve_exchange(
            sim,
            args.move,
            args.target,
            outcome,
            used,
            act,
            in_own_form,
            args.choice,
            opened,
            stat=request.stat,
            heard=heard,
        )
    back = new_talents.reclaim(sim, opened, plain, *price[:2], was_full) if spends else ""
    tricked = new_talents.called_trick(sim, act, args.talent_target or args.target)
    taken = in_hand.take(sim, args.take_up) if args.take_up is not None else ""
    told = (kept, called, refunded, back, tricked, resolved["summary"], taken)
    resolved["summary"] = " ".join(w for w in told if w)
    magic.count_use(sim, plain if act in talent_moves.ON_TOP else used, args.move, outcome)
    rare_field.wish_over(sim, args.skill)
    return {
        "check_id": checked["check_id"],
        "outcome": outcome.value,
        **({"backlash": backlash} if backlash else {}),
        **({"weave_backlash": woven} if woven and woven != "none" else {}),
        **resolved,
    }


def _was_full(state: GameState, pool: str | None) -> bool:
    return (state.mana_spent if pool == "mana" else state.stamina_spent) <= 0


def _first_failed(sim: Simulation, skill: Skill | None, outcome: Outcome) -> None:
    """First Cast Free, way 1 (D-257): the free skill failed, so the next one costs nothing too."""
    state = sim.state
    held = talent_ways.grew(state, sim.rules.data, "first_cast_free", 1)
    if held is None or state.fight is None or skill is None or outcome is not Outcome.FAILURE:
        return
    mark = held.in_fight(state)
    if (
        mark.free_used == 1
        and mark.free_exchange == state.fight.exchange
        and not talent_ways.spent(state, held, 1)
    ):
        talent_ways.spend(sim, held, 1, "the free skill failed, so the next one is free too")


def _stands(state: GameState, target: str | None) -> bool:
    return state.fight is not None and any(f.id == target for f in state.fight.standing)


def _fight_long(sim: Simulation, args: FightMove, long: str) -> dict[str, Any]:
    """A turn of a long spell (MF5, D-210): it begins, with no roll, or it is finished. From an ambush it is
    begun and finished at once."""
    state, data = sim.state, sim.rules.data
    opened = len(sim.events)
    request = _fight_terms(state, data, args)
    skill = skill_data(state, data, args.skill)
    assert skill is not None
    if args.order is not None:
        companion.check_order(sim, args.order, args.order_to)
    price = _skill_cost(state, data, args)
    if args.ally_trait is not None:
        ally_parts.check_trait(
            sim, args.ally_trait, _for_first(sim, args), price[1] if price[0] == "mana" else 0
        )
    due = own.choice_price(state, data, skill, args.choice)
    lands = long == "finish" or casting.unseen(state)
    lost = casting.on_move(sim, "cast", None) if long == "begin" else ""  # Another spell was building.
    if args.order is not None:
        companion.order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.use_trait(sim, args.ally_trait)
    did = skill_growth.deeds(state, data, skill)
    paying, was_full = len(sim.events), _was_full(state, price[0])
    backlash = _spend_skill(sim, args, price) if long == "begin" else None
    legend_fights.note_used(sim, args)
    own.take_price(sim, due)
    new_talents.paid_hp(sim, paying)
    building = casting.building(state)  # What it cost when it began, for Reclaim Power (D-257).
    whole = price[:2] if long == "begin" or building is None else (building.pool, building.cost)
    said, fell = hear_orders(sim, args.choice, skill)  # Before the spell lands.
    lost = " ".join([lost, *said]).strip()
    outcome: Outcome | None = None
    checked: dict[str, Any] = {"check_id": None}
    if state.fight is None or not state.fight.standing:  # An order felled the last of them (MF16).
        done = {"summary": ""}
    elif lands:
        # MF7.S11: it counts in the turn it is finished.
        if _act(state, data, args) == "open":  # Take the Hit (D-257).
            lost = f"{lost} {talent_moves.call(sim, args)}".strip()
            checked = {"check_id": None, "outcome": talent_moves.NO_ROLL["open"].value}
        elif (third := mix_talents.third(state, data, skill)) is not None:
            mix_talents.lands(sim, third)
            checked = {"check_id": None, "outcome": Outcome.TRIUMPH.value}
        else:
            checked = roll_check(sim, request, args.move, args.target, in_fight=True)
        outcome = Outcome(str(checked["outcome"]))
        mix_talents.noted(sim, skill)
        wait = _wait(skill) if long == "finish" else 0
        shared = own.shared_wait(state, data, skill) if wait else []
        waits = {"waits": [skill.id, *shared], "cooldown": wait} if wait else {}
        deeds.note_cast(sim, skill, outcome in magic.CLEAN)  # Before it lands, as that may end the fight.
        skill_growth.note(sim, skill, did, outcome in magic.CLEAN)
        with sim.done_by(skill.id if affinity.on(state) else None), sim.rolling(request.stat):
            # If an order felled the one it was aimed at, it lands on the next (MF16).
            at = args.target if _stands(state, args.target) or not fell else state.fight.standing[0].id
            done = clever_moves.watch(sim, skill.id, at, lambda s: land_long(s, skill, at, outcome, waits))
        done |= {"acted": casting.finish_move(data, skill), "outcome": outcome.value, "skill": skill.id}
    else:
        with sim.done_by(skill.id if affinity.on(state) else None):
            done = casting.begin(sim, skill, price[0], price[1])
    done["summary"] = f"{lost} {done['summary']}".strip()
    act = "open" if lands and args.talent else None
    resolved = resolve_exchange(
        sim, "long", args.target, None, act=act, opened=opened, done=done, heard=([], fell)
    )
    if lands and (back := new_talents.reclaim(sim, opened, skill, *whole, was_full)):
        resolved["summary"] = f"{back} {resolved['summary']}"
    if outcome is not None:
        magic.count_use(sim, skill, args.move, outcome)
    return {
        "check_id": checked["check_id"],
        **({"outcome": outcome.value} if outcome is not None else {"casting": "begun"}),
        **({"backlash": backlash} if backlash else {}),
        **resolved,
    }


def _cast_terms(state: GameState, data: GameData, args: Cast) -> tuple[RequestCheck, Skill, Purpose]:
    """Validate a cast outside a fight and work out its check, from state alone (GAME-02; magic S5, A7)."""
    if state.fight is not None:
        raise Rejected("in a fight, a skill rides fight_move")
    args = _on_own_stat(state, data, args)
    purpose = data.purpose_of(args.purpose.lower())
    if purpose is None:
        raise Rejected(f"purpose must be one of: {', '.join(p.id for p in data.purposes)}")
    name = args.skill.lower()
    if name not in state.usable_skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    skill = skill_data(state, data, name)
    if skill is None:
        raise Rejected(f"{args.skill} is not on the sheet")
    if not purpose.serves(skill):
        needs = purpose.needs if purpose.skills else f"a {purpose.needs} skill"
        raise Rejected(
            f"{args.skill} cannot serve {purpose.id}; that needs {needs}{_serves(state, data, skill)}"
        )
    if why := own.forbidden(state, data, skill):  # D-218.
        raise Rejected(why)
    in_hand.check(state, data, skill)
    if args.lasts:
        skill_growth.check_lasts(state, data, skill, purpose.id)
    if purpose.skills:
        lasting.check_unused(state, data, name)
    limits.check(state, skill, None)
    if state.cooldowns.get(name):
        raise Rejected(f"{args.skill} is cooling down")
    others = args.pay_with_stamina or args.pay_with_hp or args.pay_with_coin or args.pay_with_time
    if others and skill.pool is None:
        raise Rejected(f"{skill.name} costs nothing to pay")
    if args.weave:
        _weave_skill(state, data, name, args.weave)
    _outside_price(state, data, skill, args)
    tier = args.challenge_tier
    legend_fights.check_off(state, data, None, skill, purpose.id)
    if purpose.id == "mend":
        other = args.target.lower() != "self"
        if other:
            outside_feats.cure_for(state, data, args.target)
        two = ally_parts.for_two(state, data, skill) and companion.hurt_beside(state)
        if not (other or state.wounds or two) and talents.cure_ready(state, data) is None:
            raise Rejected("HP is full; there is nothing to mend")
        if state.mends_on.get(name) == state.day:
            raise Rejected(f"{skill.name} has mended once today; each Mend works once a day outside fights")
        tier = state.tier  # As in a fight, a Mend is Routine at the character's own tier.
    elif purpose.id == "persuade":
        npc = trust.known(state, args.target)
        trust.check_persuade(state, npc)
    request = RequestCheck(
        stat=args.stat,
        difficulty=Difficulty(purpose.difficulty),
        challenge_tier=tier,
        skill=name,
        stakes=args.stakes or f"{purpose.id}: {args.target}",
        plan=args.plan,
        without_plan=Difficulty(purpose.difficulty) if args.plan else None,
        grave=args.grave,
        pay_with_time=args.pay_with_time,
    )
    return request, skill, purpose


def outside_uses(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """The purposes `cast` takes this skill for, `use` among them when its own rule works with no roll."""
    uses = [p.id for p in data.purposes if p.serves(skill)]
    return [*uses, *([USE] if own.has_use(state, data, skill) else [])]


def _serves(state: GameState, data: GameData, skill: Skill) -> str:
    """What a refused cast could be instead (D-225)."""
    if uses := outside_uses(state, data, skill):
        return f". cast takes {skill.name} for: {', '.join(uses)}; for anything else, {_ANYTHING_ELSE}"
    return f". cast takes {skill.name} for nothing of that kind: {_ANYTHING_ELSE}"


_ANYTHING_ELSE = "request_check with it if the move could fail, or cast with purpose other if nothing could"


def _cast_cost(state: GameState, data: GameData, skill: Skill, args: _Paid) -> int:
    """A cast's cost outside a fight, with a weave's price on top (MA.S4)."""
    if rare_field.wished(state, skill.id) or outside_feats.first_free(state, data, skill) is not None:
        return 0
    cost = skill_cost(state, data, skill) if skill.pool else 0
    changes = len(args.weave) if isinstance(args, Cast) else 0
    return cost + affinity.weave_extra(data.affinity_rules, cost, changes)


def _cast_price(state: GameState, data: GameData, skill: Skill, args: _Paid) -> tuple[str | None, int]:
    """What pays for a cast outside a fight, a Talent's other price included, and how much; or Rejected."""
    cost = _cast_cost(state, data, skill, args)
    if args.pay_with_time:
        outside_feats.takes_time(state, data)
        if args.pay_with_hp or args.pay_with_stamina or args.pay_with_coin:
            raise Rejected("pay a cost one way: an hour, HP, stamina or coin")
        if isinstance(args, Cast) and args.weave:
            raise Rejected("an hour pays for the skill as it is, with no weave")
        if not cost:
            raise Rejected(f"{skill.name} costs nothing now, so it needs no hour")
        return TIME, outside_feats.HOUR
    if swapped := _price_swap(state, data, args, skill, cost):
        return swapped
    return (_swap_pool(state, data, skill) if args.pay_with_stamina else skill.pool), cost


def _outside_price(state: GameState, data: GameData, skill: Skill, args: _Paid) -> tuple[str | None, int]:
    """`_cast_price`, or Rejected when its pool holds too little."""
    pool, cost = _cast_price(state, data, skill, args)
    if cost > {"mana": state.mana, "stamina": state.stamina}.get(pool or "", cost):
        raise Rejected(f"{skill.id} costs more {pool} than is left, and nobody overspends outside a fight")
    return pool, cost


def leave_skill(sim: Simulation, skill: Skill) -> None:
    """Leave a Spell (D-257): the skill is paid for now, as for any use outside a fight."""
    state, data, args = sim.state, sim.rules.data, _Paid()
    if why := own.forbidden(state, data, skill):
        raise Rejected(why)
    limits.check(state, skill, None)
    pool, cost = _outside_price(state, data, skill, args)
    _pay_outside(sim, skill, args, pool, cost, offers.OTHER)
    limits.use(sim, skill, None)


def _pay_outside(
    sim: Simulation, skill: Skill, args: _Paid, pool: str | None, cost: int, purpose: str, **more: Any
) -> tuple[str | None, int]:
    """Pay for a skill used outside a fight, or on top of a move, at the price already worked out. Returns
    what a pool paid, which a refund gives back: HP or coin (D-197) never comes back."""
    begun = len(sim.events)
    if pool in PRICES:
        _pay_price(sim, skill, pool, cost)
        pool, cost = None, 0
    if pool == TIME:
        outside_feats.spend_hour(sim, skill)
        pool, cost = None, 0
    elif (free := outside_feats.first_free(sim.state, sim.rules.data, skill)) is not None:
        outside_feats.spend_rested(sim, free, f"{skill.name} is free after a short rest")
    new_talents.paid_hp(sim, begun)  # Mana from Pain (D-257).
    paid = {"skill": skill.id, "pool": pool, "cost": cost, "cooldown": 0, "purpose": purpose, **more}
    sim.emit("skill_spent", paid | ({"swapped": True} if args.pay_with_stamina else {}))
    new_talents.spent(sim, skill)
    return pool, cost


def _woven(data: GameData, args: Cast) -> tuple[tuple[str, int], ...]:
    """Outside fights a weave helps the check: +`cast_bonus_per_change` a change, shown as "Woven"."""
    if not args.weave:
        return ()
    return (("Woven", data.affinity_rules.weave.cast_bonus_per_change * len(args.weave)),)


def _talent_cure(sim: Simulation, skill: Skill, outcome: Outcome) -> dict[str, Any]:
    """A `cure` Talent (D-197): a clean Mend outside a fight also lifts the oldest Injury, once in a while."""
    held = talents.cure_ready(sim.state, sim.rules.data)
    if outcome not in magic.CLEAN or held is None:
        return {}
    said = {"skill": skill.id, "talent": held.label, "talent_id": held.id}
    cured = _emit_cure(sim, CureInjury(skill=skill.id, reason=held.label), said)
    return {"injury_cured": cured}


TIME = "time"  # What pays for a skill in an hour (Take Your Time, D-257).
GIFT = "gift"  # A `cast` with this skill is the character's Odd Gift (D-079).


def _is_unique_gift(state: GameState, data: GameData, skill: object, purpose: object) -> bool:
    """Whether a cast of `gift` is for the unique Talent's (D-261): it is unless the character has an Odd Gift
    too, which is asked for by a purpose of its own."""
    if str(skill or "").lower() != GIFT or unique_parts.giver(state, data) is None:
        return False
    return str(purpose).lower() == offers.OTHER or not working(state, data, "innate")


def _gift_terms(state: GameState, data: GameData, args: Cast) -> tuple[Held, Purpose]:
    """An Odd Gift (`innate` Talent): its own purpose, outside fights, within its uses today (D-079). Of
    several, one that is for this purpose alone goes before one that is for any (D-256)."""
    if state.fight is not None:
        raise Rejected("an Odd Gift works outside a fight")
    gifts = working(state, data, "innate")
    if not gifts:
        raise Rejected("the character has no Odd Gift Talent")
    purpose = data.purpose_of(args.purpose.lower())
    fit = [t for t in gifts if purpose is not None and talents.gift_serves(t.params, purpose.id)]
    if purpose is None or not fit:
        raise Rejected("; ".join(_serves_only(t.params) for t in gifts))
    left = [t for t in fit if talents.day_left(state, t)]
    if not left:
        raise Rejected("the Odd Gift has been used today")
    if purpose.id == "mend" and not state.wounds:
        raise Rejected("HP is full; there is nothing to mend")
    if purpose.id == "persuade":
        npc = trust.known(state, args.target)
        trust.check_persuade(state, npc)
    return min(left, key=lambda t: t.params["purpose"] == ANY_PURPOSE), purpose


def _serves_only(p: dict[str, Any]) -> str:
    serves = "open, find or cross" if p["purpose"] == ANY_PURPOSE else p["purpose"]
    return f"the Odd Gift serves {serves} only: {p['words']}"


def _gift(sim: Simulation, args: Cast) -> dict[str, Any]:
    """The Odd Gift works as a Success with no roll and no cost, and records what that purpose records."""
    state, data = sim.state, sim.rules.data
    held, purpose = _gift_terms(state, data, args)
    npc = trust.known(state, args.target) if purpose.id == "persuade" else None
    sim.emit(
        "gift_used",
        {
            "purpose": purpose.id,
            "target": args.target,
            "talent": held.id,
            **({"npc": npc.id} if npc else {}),
        },
    )
    result = {"outcome": Outcome.SUCCESS.value, "gift": True}
    if len(working(state, data, "innate")) > 1:
        result["talent"] = held.label  # Which one it was.
    if npc is not None:
        after = trust.persuade(sim, npc)
        return {**result, "summary": f"{npc.name} turns {after}."}
    if purpose.id == "mend":
        heal = math.ceil(state.max_hp * 10 / 100)  # As a Common Mend's Success (sizes.yaml common row).
        sim.emit("effect_applied", {"kind": "heal", "amount": heal, "source": "gift", "reason": "Odd Gift"})
        return {**result, "healed": heal}
    sim.emit("spell_worked", {"purpose": purpose.id, "target": args.target, "outcome": Outcome.SUCCESS.value})
    return result


def _use_terms(state: GameState, data: GameData, args: Cast) -> tuple[Skill, str | None, int]:
    """The skill of a `use` and what it is paid with, or Rejected if it can't be used now (GAME-02)."""
    if state.downed:
        raise Rejected("the Downed cannot act")
    answers.refuse_others(state, data)
    skill = skill_data(state, data, args.skill)
    if skill is None or skill.id not in state.usable_skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    if not own.has_use(state, data, skill):
        raise Rejected(f"{skill.name} has no use without a roll{_serves(state, data, skill)}")
    if why := own.no_use(state, data, skill, args.target) or own.forbidden(state, data, skill):
        raise Rejected(why)
    limits.check(state, skill, None)
    if args.weave:
        raise Rejected("a use with no roll takes no weave")
    if own.free_use(state, data, skill, args.target):
        return skill, None, 0
    return skill, *_outside_price(state, data, skill, args)


def _use(sim: Simulation, args: Cast) -> dict[str, Any]:
    """A skill whose own rule works with no roll, outside a fight or on top of a move (MF7): pay, then the
    rule does it."""
    fruit = ways.fruit(sim.state, sim.rules.data, args.skill.lower())
    if fruit is not None and args.target.strip().lower().removeprefix("a ").removeprefix("the ") == "fruit":
        if sim.state.fight is not None:
            raise Rejected("in a fight, eating the fruit goes with a move: fight_move's grown.says")
        return {"summary": fruit[0].eat(sim, fruit[1])}  # Bear Fruit (MF18.S7e).
    skill, pool, cost = _use_terms(sim.state, sim.rules.data, args)
    _pay_outside(sim, skill, args, pool, cost, USE)
    limits.use(sim, skill, None)
    if cost and sim.state.fight is None:
        magic.count_practice(sim, skill, USE)
    return {"summary": own.use(sim, skill, args.target)}


def _other_terms(state: GameState, data: GameData, args: Cast) -> tuple[Skill, str | None, int]:
    """The skill used with purpose `other` and what it is paid with (D-242), or Rejected."""
    if state.fight is not None:
        raise Rejected("in a fight, a skill rides fight_move")
    if args.skill.lower() not in state.usable_skills:
        raise Rejected(f"{args.skill} is not on the sheet")
    skill = skill_data(state, data, args.skill)
    if skill is None or skill.pool is None:
        raise Rejected(f"{args.skill} costs nothing, so it needs no call: tell it")
    if own.has_use(state, data, skill):
        raise Rejected(f"{skill.name} has a rule of its own with no roll: cast it with purpose {USE}")
    if why := own.forbidden(state, data, skill):
        raise Rejected(why)
    limits.check(state, skill, None)
    if state.cooldowns.get(skill.id):
        raise Rejected(f"{args.skill} is cooling down")
    if args.weave:
        raise Rejected("a use with no roll takes no weave")
    if weapon_magic.makes(skill):
        _field_shape(state, data, skill, args.target)
    else:
        in_hand.check(state, data, skill)
    if args.lasts:
        skill_growth.check_lasts(state, data, skill, offers.OTHER)
    return skill, *_outside_price(state, data, skill, args)


def _field_shape(state: GameState, data: GameData, skill: Skill, target: str) -> str:
    shapes = weapon_shapes(state, data, skill)
    named = weapon_words.shapes_in(target, shapes)
    if len(named) != 1:
        raise Rejected(f"name one weapon in target: {', '.join(shapes)}")
    return named[0]


def _other(sim: Simulation, args: Cast, first: str | None = None) -> dict[str, Any]:
    """A paid field use with no roll. Weapon preparation persists. Other effects are narrated (D-242).
    `first`: the weapon just made together with this one (D-319)."""
    skill, pool, cost = _other_terms(sim.state, sim.rules.data, args)
    _pay_outside(sim, skill, args, pool, cost, offers.OTHER)
    if weapon_magic.makes(skill):
        weapon_magic.make(sim, skill, _field_shape(sim.state, sim.rules.data, skill, args.target), first)
    elif weapon_magic.sharpens(skill):
        weapon_magic.sharpen(sim, skill)
    limits.use(sim, skill, None)
    rare_field.wish_over(sim, skill.id)
    magic.count_practice(sim, skill, offers.OTHER)
    skill_growth.did_outside(sim, skill, offers.OTHER, args.target)
    said = f"{skill.name} is used and paid for. It heals, opens or wins nothing by the rules."
    if skill.weapon is not None:
        said = f"{skill.name} is used and paid for. {weapon_magic.describe(sim.state, sim.rules.data)}."
    if args.lasts:
        said = f"{said} {lasting.all_day(sim, offers.OTHER, skill.id, args.target)}"
    return {"summary": said}


def _pair(state: GameState, data: GameData, args: Cast) -> tuple[Held, Cast, Cast]:
    talent = unique_parts.held(state, data)
    if talent is None or talent.row.pair is None or state.fight is not None:
        raise Rejected(
            "only a Talent that casts two spells together allows a second one, and only outside fights"
        )
    left = talent.own.formula_until - state.minutes
    if left > 0:
        raise Rejected(f"{talent.label} works again in {left} minutes")
    assert args.formula
    first = args.model_copy(update={"formula": None})
    second = Cast(**args.formula.model_dump(), stat=args.stat, challenge_tier=args.challenge_tier)
    if first.skill.lower() == second.skill.lower() and not _two_weapons(state, data, first, second):
        raise Rejected("choose two different spells")
    if args.weave:
        raise Rejected("two spells cast together take no weave")
    made, edged = (weapon_magic.of(data, s.skill) for s in (second, first))
    no_roll = {first.purpose.lower(), second.purpose.lower()} == {offers.OTHER}
    if no_roll and weapon_magic.makes(made) and weapon_magic.sharpens(edged):
        first, second = second, first  # The weapon, and then its edge. A roll always comes first.
    levels = []
    costs: dict[str, int] = {}
    for spell in (first, second):
        purpose = spell.purpose.lower()
        level = -1
        if purpose in (USE, offers.OTHER):
            terms = _use_terms if purpose == USE else _other_terms
            row, pool, cost = terms(state, data, spell)
            if purpose == offers.OTHER and weapon_magic.makes(row):  # The second finds a weapon in hand.
                state = state.model_copy(update={"conjured": _field_shape(state, data, row, spell.target)})
        else:
            request, row, _ = _cast_terms(state, data, spell)
            level = list(Difficulty).index(Difficulty(request.difficulty))
            pool, cost = _cast_price(state, data, row, spell)
        if not row.affinity or row.pool is None:
            raise Rejected(f"{talent.label} takes two affinity spells")
        levels.append(level)
        if pool in ("mana", "stamina"):
            costs[pool] = costs.get(pool, 0) + cost
            if costs[pool] > getattr(state, pool):
                raise Rejected(f"Not enough {pool} for both spells")
    if levels[1] > levels[0]:
        raise Rejected("put the spell with the harder roll first")
    return talent, first, second


def _two_weapons(state: GameState, data: GameData, first: Cast, second: Cast) -> bool:
    """One skill may be cast twice at once to make two different weapons (D-319)."""
    skill = weapon_magic.of(data, first.skill)
    if skill is None or not weapon_magic.makes(skill):
        return False
    if {first.purpose.lower(), second.purpose.lower()} != {offers.OTHER}:
        raise Rejected(f"to make two weapons at once, both take purpose {offers.OTHER}")
    if len({_field_shape(state, data, skill, s.target) for s in (first, second)}) == 1:
        raise Rejected("name two different weapons, one in each target")
    return True


def _combine(sim: Simulation, args: Cast) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    talent, first, second = _pair(state, data, args)
    result = _single_cast(sim, first)
    if first.skill.lower() == second.skill.lower():
        skill = weapon_magic.of(data, first.skill)
        assert skill is not None
        extra = _other(sim, second, _field_shape(state, data, skill, first.target))
    else:
        extra = _single_cast(sim, second, result if "check_id" in result else None)
    assert talent.row.pair is not None
    said = {"talent": talent.id, "skills": [first.skill, second.skill], "minutes": talent.row.pair.minutes}
    sim.emit("formula_cast", said)
    summaries = [str(r["summary"]) for r in (result, extra) if r.get("summary")]
    return {**result, "second_spell": extra, "summary": " ".join([talent.label + ".", *summaries])}


def _cast(sim: Simulation, args: Cast) -> dict[str, Any]:
    if args.formula is not None:
        return _undone_if_refused(sim, lambda: _combine(sim, args))
    return _single_cast(sim, args)


def _single_cast(sim: Simulation, args: Cast, shared: dict[str, Any] | None = None) -> dict[str, Any]:
    """A skill used outside a fight (magic S5, J7): spend, roll at the purpose's difficulty, then its effect.

    No cooldown is set; the daily limits replace it. A failed Mend or persuade still uses the day's attempt.
    An Odd Gift (`skill: gift`) never rolls (D-079).
    """
    alone = (GIFT, legend_rolls.WAY, talent_days.HOLD, USE)
    if args.lasts and (args.skill.lower() in alone or args.purpose.lower() in alone):
        raise Rejected("lasts goes with a skill cast for a purpose of its own, or for other; leave it out")
    if _is_unique_gift(sim.state, sim.rules.data, args.skill, args.purpose):
        return unique_parts.use_gift(sim)
    if args.skill.lower() == GIFT:
        return _gift(sim, args)
    if args.skill.lower() == legend_rolls.WAY:
        return legend_rolls.open_way(sim, args.purpose, args.target)
    if args.purpose.lower() == talent_days.HOLD:
        return talent_days.hold(sim, args.skill)
    if args.purpose.lower() == USE:
        return _use(sim, args)
    if args.purpose.lower() == offers.OTHER:
        return _other(sim, args)
    state, data = sim.state, sim.rules.data
    args = _on_own_stat(state, data, args)
    if asks_price(state, args):
        return {"preview": weave_preview(state, data, args)}  # Nothing rolls or is spent (MA.S4).
    offers.refuse_roll(state, sim.said)
    offers.check_added(state, sim.said, args.added)
    request, skill, purpose = _cast_terms(state, data, args)
    npc = trust.known(state, args.target) if purpose.id == "persuade" else None
    pool, cost = _cast_price(state, data, skill, args)
    if args.weave:
        _weave_cast(sim, skill, args, cost, pool)
    more = {"affinity": skill.affinity, "form": skill.form, **({"npc": npc.id} if npc else {})}
    pool, cost = _pay_outside(sim, skill, args, pool, cost, purpose.id, **more)
    limits.use(sim, skill, None)
    checked = shared if shared is not None else roll_check(sim, request, purpose.id, extra=_woven(data, args))
    sim.plain_checks.add(checked["check_id"])
    outcome = Outcome(checked["outcome"])
    magic.count_use(sim, skill, purpose.id, outcome, outside=True)
    rare_field.wish_over(sim, skill.id)
    if outcome in magic.CLEAN:
        skill_growth.did_outside(sim, skill, purpose.id, args.target)
    result = {k: v for k, v in checked.items() if k in ("check_id", "outcome", "learns")}
    if refunded := _refund(sim, skill, pool, cost, outcome):
        result["refund"] = refunded
    if purpose.id == "mend" and args.target.lower() != "self":  # Someone else, or a poison (D-257).
        if outcome not in magic.CLEAN:
            return {**result, "summary": "It cures nothing."}
        cure = outside_feats.cure_for(state, data, args.target)
        return {**result, "summary": outside_feats.cured(sim, cure)}
    if purpose.id == "mend":
        heal = magic.mend_heal(sim, skill, outcome)
        if heal:
            sim.emit(
                "effect_applied", {"kind": "heal", "amount": heal, "source": "mend", "reason": skill.name}
            )
        if outcome in magic.CLEAN and ally_parts.for_two(state, data, skill) is not None:
            tended = companion.tend(sim)  # For Two (D-258).
            result |= {"summary": tended} if tended else {}
        return {**result, "healed": heal, **_talent_cure(sim, skill, outcome)}
    if npc is not None:
        if outcome not in magic.CLEAN:
            return {**result, "summary": f"{npc.name} is unmoved."}
        after = trust.persuade(sim, npc)
        return {**result, "summary": f"{npc.name} turns {after}."}
    target = lasting.settle_target(purpose.id, args.target)
    clean = {"skill": skill.id, "turn": sim.turn} if outcome in magic.CLEAN else {}
    sim.emit("spell_worked", {"purpose": purpose.id, "target": target, "outcome": outcome.value, **clean})
    stays = args.lasts and outcome is not Outcome.FAILURE
    if not purpose.skills:
        return {**result, "summary": lasting.all_day(sim, purpose.id, skill.id, target)} if stays else result
    if outcome is Outcome.FAILURE:
        return {**result, "summary": f"{skill.name} brings nothing, and is spent until a rest or a new day."}
    said = lasting.leave(sim, purpose.id, skill.id, target)
    if stays:
        said = f"{said} {lasting.all_day(sim, purpose.id, skill.id, target)}"
    return {**result, "summary": said}


def _fight_item(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """Using a consumable is the player's whole exchange: nothing rolls, and the foes' blows land."""
    state = sim.state
    if state.fight is None:
        raise Rejected("there is no fight")
    if state.downed:
        raise Rejected("the Downed cannot act")
    talent_moves.check(state, sim.rules.data, args, None)
    own.check_choice(state, sim.rules.data, args.choice)
    due = own.check_price(state, sim.rules.data, None, args.choice)
    act = _act(state, sim.rules.data, args)
    whom = new_talents.drinks(state, sim.rules.data, args) if act == new_talents.DRINK else "self"
    item = _held_consumable(state, sim.rules.data, args.item, needed=whom == "self")
    if act == new_talents.KEEP and (held := talents.with_act(state, sim.rules.data, act)) is not None:
        new_talents.check_keep(state, held, (None, 0, 0))
    if args.order is not None:
        companion.check_order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.check_trait(sim, args.ally_trait, _for_first(sim, args))
    lost = casting.on_move(sim, "item", None)  # D-210.
    own.take_price(sim, due)
    opened, up = len(sim.events), len(state.fight.standing)
    called = talent_moves.call(sim, args)
    done = None
    if whom == "self":
        use_consumable(sim, item)
    else:  # Quick Drink, once it has grown (D-257).
        sim.emit("item_changed", {"item": item.id, "quantity": -1, "reason": "used"})
        called = new_talents.give_tonic(sim, item.name, item.heal_percent, whom)
    if act == new_talents.DRINK:
        done = {"summary": called, "dropped": up - len(state.fight.standing)}
        called = ""
    vows.drank(sim, item)
    if args.order is not None:
        companion.order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.use_trait(sim, args.ally_trait)
    resolved = resolve_exchange(
        sim, "item", None, None, act=act, choice=args.choice, opened=opened, done=done
    )
    resolved["summary"] = " ".join(w for w in (lost, called, resolved["summary"]) if w)
    return {"item": item.id, **resolved}


def _fight_talent(sim: Simulation, args: FightMove) -> dict[str, Any]:
    """A Talent that is the whole move (D-216): no roll and no cost, and the foes' blows land."""
    state = sim.state
    if state.fight is None:
        raise Rejected("there is no fight")
    if state.downed:
        raise Rejected("the Downed cannot act")
    if args.skill is not None or args.weave:
        raise Rejected("a Talent that is the whole move takes no skill")
    rare_field.check_move(state, sim.rules.data, args.move, None)
    talent_moves.check(state, sim.rules.data, args, None)
    own.check_choice(state, sim.rules.data, args.choice)
    due = own.check_price(state, sim.rules.data, None, args.choice)
    if args.order is not None:
        companion.check_order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.check_trait(sim, args.ally_trait, _for_first(sim, args))
    opened = len(sim.events)
    lost = casting.on_move(sim, args.move, None)  # D-210.
    own.take_price(sim, due)
    if args.order is not None:
        companion.order(sim, args.order, args.order_to)
    if args.ally_trait is not None:
        ally_parts.use_trait(sim, args.ally_trait)
    done = {"summary": f"{lost} {adapted_talents.medic(sim, args)}".strip()}
    return resolve_exchange(sim, args.move, None, None, choice=args.choice, opened=opened, done=done)


def _held_consumable(state: GameState, data: GameData, item_id: str | None, needed: bool = True) -> Item:
    item = data.item_of(item_id or "")
    if item is None or not state.inventory.get(item.id):
        raise Rejected(f"the character carries no {item_id}")
    if item.kind != "consumable":
        raise Rejected(f"{item.name} is not something to use up")
    needs = (
        (item.heal_percent and state.mendable > 0)
        or (item.mana_percent and state.mana_spent > 0)
        or (item.stamina_percent and state.stamina_spent > 0)
    )
    if needed and (item.heal_percent or item.mana_percent or item.stamina_percent) and not needs:
        if item.heal_percent and state.wounds:
            effects.check_healing(state)
        raise Rejected(
            "the character has no wounds to heal"
            if item.heal_percent
            else f"{item.name} would restore nothing"
        )
    return item


def use_consumable(sim: Simulation, item: Item) -> None:
    state = sim.state
    sim.emit("item_changed", {"item": item.id, "quantity": -1, "reason": "used"})
    if item.heal_percent and (state.mendable or not state.wounds):  # A stance may let nothing heal.
        amount = min(math.ceil(state.max_hp * item.heal_percent / 100), state.wounds)
        sim.emit(
            "effect_applied",
            {"kind": "heal", "amount": amount, "source": f"item:{item.id}", "reason": item.name},
        )
    mana = min(max(state.mana_spent, 0), math.ceil(state.max_mana * item.mana_percent / 100))
    stamina = min(max(state.stamina_spent, 0), math.ceil(state.max_stamina * item.stamina_percent / 100))
    if mana or stamina:  # Draughts and meals (D-123).
        sim.emit("pools_restored", {"mana": mana, "stamina": stamina, "reason": item.name})


def use_item(sim: Simulation, item_id: str) -> None:
    """A player command: use a consumable outside a fight (inside one it is the exchange's move)."""
    if sim.state.fight is not None:
        raise Rejected("in a fight, using an item is the move for the exchange")
    use_consumable(sim, _held_consumable(sim.state, sim.rules.data, item_id))


def equip_item(sim: Simulation, item_id: str) -> None:
    """A player command: wield a weapon or wear armour the character carries."""
    state = sim.state
    item = sim.rules.data.item_of(item_id)
    if item is None or not state.inventory.get(item.id):
        raise Rejected(f"the character carries no {item_id}")
    if item.kind == "weapon" and not in_hand.spare_or_near(state, sim.rules.data, item.id):
        raise Rejected(f"{in_hand.lies(state, sim.rules.data)} Get it back in the story first")
    if not item.equippable:
        raise Rejected(f"{item.name} cannot be worn or wielded")
    if state.fight is not None:
        raise Rejected("there is no time to change gear in a fight")
    if state.equipped.get(item.kind) == item.id and not (weapon_magic.made(state) and item.kind == "weapon"):
        raise Rejected(f"{gear.called(state, item)} is already in use")
    sim.emit("item_equipped", {"slot": item.kind, "item": item.id})


def unequip_item(sim: Simulation, slot: str) -> None:
    if slot == "weapon" and weapon_magic.made(sim.state) and sim.state.fight is None:
        weapon_magic.dismiss(sim)
        return
    if slot not in sim.state.equipped:
        raise Rejected(f"nothing is in the {slot} slot")
    if sim.state.fight is not None:
        raise Rejected("there is no time to change gear in a fight")
    sim.emit("item_unequipped", {"slot": slot})


def _grant_loot(sim: Simulation, args: GrantLoot) -> dict[str, Any]:
    state = sim.state
    if state.fight is not None:
        raise Rejected("fallen foes are searched when the fight is won; the engine does it")
    if not any(o is not Outcome.FAILURE for o in sim.checks.values()):
        raise Rejected("loot follows a tested deed that paid off: roll a check first")
    table = args.source.split(":")[0]
    if table not in sim.rules.data.rewards.loot:
        raise Rejected(f"there is no {table} loot yet")
    if args.affinity is not None and args.affinity not in sim.rules.data.affinities.basic:
        raise Rejected(f"affinity must be a basic affinity, not {args.affinity}")
    sim.count_call("grant_loot", 1)  # Counted only once every check has passed (D-022).
    return roll_loot(sim, table, args.source, args.affinity)


def _adjust_inventory(sim: Simulation, args: AdjustInventory) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    item = data.item_of(args.item)
    if item is None:
        raise Rejected(f"unknown item {args.item}; use an id from the item list")
    if args.quantity == 0:
        raise Rejected("quantity must not be zero")
    if item.oath_item:
        raise Rejected(f"{item.name} is bound to your Oath")
    if item.keepsake:
        raise Rejected(f"{item.name} comes only from a past character's grave, and is never sold")
    if args.quantity < 0 and state.inventory.get(item.id, 0) < -args.quantity:
        raise Rejected(f"the character does not carry {-args.quantity} {gear.called(state, item)}")
    if args.quantity > 0:
        if item.tier > max(1, state.tier) or item.rarity not in ("common", "uncommon"):
            raise Rejected(f"{item.name} is beyond what the story can simply hand over; it must be looted")
        added = sim.call_counts["items_added"] + args.quantity
        if added > data.rewards.items_per_turn and not sim.exempt_from_limits:
            raise Rejected(f"at most {data.rewards.items_per_turn} items arrive in one turn")
        sim.call_counts["items_added"] = added
    step = gear.counted(state, data, item)  # Never for one sold: it is among those owned.
    if args.quantity < 0:
        step |= equipment.leaves(state, data, item, -args.quantity, args.copy_index)
    sim.emit("item_changed", {"item": item.id, "quantity": args.quantity, "reason": args.reason, **step})
    lost = {"lost": step["lost"]} if step.get("lost") else {}
    return {"item": item.id, "carried": state.inventory.get(item.id, 0), **lost}


def _carry_thing(sim: Simulation, args: CarryThing) -> dict[str, Any]:
    state = sim.state
    name, what = " ".join(args.name.split()), " ".join(args.what.split())
    if _DIGIT.search(name + what):
        raise Rejected("a thing from the story has no digits; write it in words")
    held = next((g for g in state.given if g.name.casefold() == name.casefold()), None)
    if args.gone:
        if held is None:
            raise Rejected(
                f"the character does not carry {name}; story_things on the sheet lists what they do"
            )
        sim.emit("thing_gone", {"name": held.name})
        return {"gone": held.name}
    if any(name.casefold() in (i.id, i.name.casefold()) for i in sim.rules.data.items):
        raise Rejected(f"{name} is an item of the game: use adjust_inventory")
    if not what:
        raise Rejected("say in what, in one short sentence, what it is for or who gave it")
    if held is None and len(state.given) >= MAX_THINGS:
        raise Rejected(
            f"the character carries {MAX_THINGS} things from the story; mark one gone that no longer matters"
        )
    _count(sim, "carry_thing", MAX_THINGS_PER_TURN, _TOO_MANY_THINGS)
    given = {"name": held.name if held else name, "what": f"{what.rstrip('.')}.", "turn": sim.turn}
    sim.emit("thing_given", given)
    return {"name": given["name"], "what": given["what"]}


def _adjust_currency(sim: Simulation, args: AdjustCurrency) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    if args.amount_cp == 0:
        raise Rejected("amount_cp must not be zero")
    if args.amount_cp < 0 and state.purse_cp < -args.amount_cp:
        raise Rejected(f"the character has only {format_cp(state.purse_cp)}")
    if args.amount_cp > 0:
        bound = scaled(data.rewards.coin_gain_cp_per_turn, state, data)
        gained = sim.call_counts["coin_gained"] + args.amount_cp
        if gained > bound and not sim.exempt_from_limits:
            raise Rejected(
                f"at most {format_cp(bound)} comes in one turn at this tier; more is owed, not handed over: "
                "say so in the prose, and register_hook the debt"
            )
        sim.call_counts["coin_gained"] = gained
    sim.emit("currency_changed", {"delta_cp": args.amount_cp, "reason": args.reason})
    return {"purse": format_cp(state.purse_cp)}


def _check_offer_move(args: FightMove) -> None:
    if args.offer is not None and args.move != settle.MOVE:
        raise Rejected("offer goes only with move settle")


def _check_offer(sim: Simulation, args: FightMove, said: str) -> None:
    if args.offer is not None and sim.state.fight is not None:
        settle.check_offer(sim.told, said, args.offer, foe_of(sim.state.fight, args.target))


def _offered_before(state: GameState, args: FightMove) -> bool:
    """Whether the last scene's actions had this very offer, so its words were checked then."""
    if args.offer is None:
        return True
    checks = [a.check for a in state.suggested if a.check is not None and a.check.get("offer")]
    mine = (args.offer.model_dump(), args.target)
    return any((c["offer"], c.get("target")) == mine for c in checks)


def _fight_check_dict(sim: Simulation, args: FightMove, label: str) -> dict[str, Any]:
    """What a suggested move stores: the check it will roll, for the odds, plus the move itself (D-036)."""
    if (held := answers.asked(sim.state)) is not None:  # MF7: rolled already, so there is no check to make.
        answers.check(sim.state, sim.rules.data, args, held)
        return args.model_dump(mode="json")
    if args.move == fight_tricks.MOVE:  # Graded as it is offered, so the pick rolls at the odds shown.
        args = graded_trick(sim, args.model_copy(update={"confirmed": False}))
    stored = _stored(sim, args)
    _check_offer(sim, args, label)
    return stored


def _check_seen(sim: Simulation, args: FightMove) -> None:
    """A choice that the place must allow needs the words of a scene that show it does (MF16, D-251)."""
    state, data = sim.state, sim.rules.data
    needs = own.scene(state, data, skill_data(state, data, args.skill), args.choice)
    if not needs:
        if args.seen is not None:
            raise Rejected("seen goes only with a choice that the place must allow")
        return
    if args.seen is None:
        raise Rejected(
            f"the choice {args.choice} needs {needs}, and seen: 2 to 12 words copied from a scene the player "
            "has read that show it; if none does, it is not there"
        )
    fight_tricks.check_told(sim.told, args.seen, "seen", str(args.choice))


def _stored(sim: Simulation, args: FightMove) -> dict[str, Any]:
    request = _fight_terms(sim.state, sim.rules.data, args)
    _check_seen(sim, args)
    if args.rare is not None:
        rare_use.check_move(sim.state, sim.rules.data, args.move, args.rare)  # As the move will be (D-225).
    return {**args.model_dump(mode="json"), **request.model_dump(mode="json")}


def _character_tags(sim: Simulation) -> set[str]:
    """What a suggested action may be tagged with: only what this character really has (D-033)."""
    state, data = sim.state, sim.rules.data
    names = [*_rolled_tags(state), state.profession or ""]
    names += [o.name for o in data.oaths if o.id in state.oaths]
    current = data.class_of(state.class_id)
    names += [current.name] if current else []
    names += [p.name for p in data.peoples if p.id == state.people]
    return {name.lower() for name in names if name}


def _rolled_tags(state: GameState) -> set[str]:
    """Tags that promise a roll, so they must come with a check (D-036)."""
    return {*STATS, *state.usable_skills}


def _settled_action(
    action: SuggestedAction, state: GameState, tags: set[str], fight_check: dict[str, Any] | None = None
) -> Action:
    if fight_check is not None:
        tag = fight_check["skill"] or fight_check["stat"]
        return Action(
            label=action.label,
            violent=action.violent,
            cost=action.cost,
            tag=tag,
            check=fight_check,
            breaks=action.breaks,
        )
    tag = action.tag
    if tag is not None and tag.lower() not in tags:
        raise Rejected(f"this character has no {tag!r} to tag an action with")
    rolled = tag is not None and tag.lower() in _rolled_tags(state)
    if not state.offer_resolved:  # Nothing rolls before the Dual Offer is answered.
        return Action(
            label=action.label,
            violent=action.violent,
            cost=action.cost,
            tag=None if rolled else tag,
            breaks=action.breaks,
        )
    if rolled and action.check is None:
        raise Rejected(f"the tag {tag!r} promises a roll, so give that action a check")
    if action.check is not None and tag is None:
        tag = action.check.skill or action.check.stat
    return Action(**{**action.model_dump(mode="json"), "tag": tag})


def _offered_check(sim: Simulation, action: SuggestedAction) -> dict[str, Any] | None:
    """The check an offer stores, at the odds it will roll (D-242): a skill used for one of its purposes is
    offered as that cast, and one offered as easier than its cast says what else it does. How a person named
    in the label sees the character is counted, or the action says that nothing is asked of them."""
    state, data, check = sim.state, sim.rules.data, action.check
    if not state.offer_resolved:  # Nothing rolls before the Dual Offer is answered.
        return None
    if check is None:
        if data.purpose_of((action.purpose or "").lower()) is not None:
            raise Rejected("purpose goes with a check that names the skill, so leave it out here")
        return None
    stored = own_stat(state, data, {**check.model_dump(mode="json"), "idea": None})
    if state.fight is not None:  # No spell is cast for a purpose there: it rides a fight move.
        return stored
    skill = skill_data(state, data, check.skill)
    if action.purpose is not None and action.purpose.lower() != offers.OTHER:
        if check.skill == GIFT:
            raise Rejected("an Odd Gift rolls nothing: leave out check and purpose, and let the label say it")
        if skill is None:
            raise Rejected("purpose says what a skill does: name the skill in the check")
        if not action.target:
            raise Rejected("give target with purpose: what the skill works on")
        cast = {**stored, "purpose": action.purpose.lower(), "target": action.target}
        try:
            args = Cast.model_validate(cast)
        except ValidationError as exc:
            raise Rejected(refusal_words(exc)) from exc
        request, _, purpose = _cast_terms(state, data, args)
        return {
            **args.model_dump(mode="json"),
            "stat": request.stat,
            "difficulty": purpose.difficulty,
            "challenge_tier": request.challenge_tier,
        }
    if skill is not None and action.purpose is None and not check.trial:
        order = [*Difficulty]
        harder = [
            p.id
            for p in data.purposes
            if p.serves(skill) and order.index(Difficulty(p.difficulty)) > order.index(check.difficulty)
        ]
        if harder:
            raise Rejected(
                f"{skill.name} is cast at its own difficulty for: {', '.join(harder)}. Say in purpose which "
                f"of these it does here, with target, or {offers.OTHER} if it does none"
            )
    _check_own_roll(state, data, stored)
    if check.asks is None and check.stat == "presence" and not action.asks_nobody and not check.trial:
        known = [n for n in first_names.spoken_of(state, action.label) if not n.away]
        if counted := [n.name for n in known if trust.ask_bonus(state, n.name)]:
            raise Rejected(
                f"how {counted[0]} sees the character changes this roll: set asks to them in the check, or "
                "asks_nobody if nothing is asked of them"
            )
    return stored


def _check_way_back(sim: Simulation, actions: list[SuggestedAction]) -> None:
    """While a thread is due, exactly one action leads back to it, and none leads anywhere else (D-145)."""
    thread = way_back(sim.state, sim.rules.data)
    leads = [a.leads_to for a in actions if a.leads_to is not None]
    if thread is None:
        if leads and sim.state.fight is not None:
            raise Rejected("a fight is on, so no action takes leads_to until it is over; leave it out")
        story = sim.state.story
        if story is not None and leads == [f"story:{story.id}"] == [sim.told_way]:
            return  # The brief asked for it; then this turn closed the only open step (MF11.S6).
        if leads:
            raise Rejected("nothing is due, so no action takes leads_to")
        return
    if sim.told_way not in (None, thread.id) and not leads:
        return  # This turn's own calls brought it up, and the brief never named it (D-225).
    if leads != [thread.id]:
        raise Rejected(
            f"one action, and only one, must lead back to the due thread ({thread.line}) in the scene's own "
            f"terms, with leads_to {thread.id!r}"
        )


def _casting_choices(sim: Simulation) -> list[str]:
    """Which of finish, hold and cut short the spell being cast allows now (D-210)."""
    state, data, spell = sim.state, sim.rules.data, casting.building(sim.state)
    if spell is None or state.fight is None or state.downed:
        return []
    skill = skill_data(state, data, spell.skill)
    assert skill is not None
    move = {"move": casting.finish_move(data, skill), "stat": "intellect"}
    near = state.fight.reachable
    aimed = {"target": near[0].id} if near else {}
    tried = {
        "finish": {**move, **aimed, "skill": skill.id, "long": "finish"},
        "hold": {**move, "move": "guard"},
        "cut": {**move, **aimed, "skill": skill.id, "choice": own.any_choice(state, data, skill)},
    }
    found = []
    for name, args in tried.items():
        try:
            _fight_terms(state, data, FightMove.model_validate(args))
        except Rejected:
            continue
        found.append(name)
    return [n for n in found if n != "hold" or casting.holds_left(state)]


def _check_casting(sim: Simulation, actions: list[Action]) -> None:
    """While a spell is being cast, the player sees every way it can go, and one move that gives it up."""
    can = _casting_choices(sim)
    offered = [a.check for a in actions if a.check is not None and "move" in a.check]
    if lacks := casting.missing(sim.state, offered, can):
        raise Rejected(f"a spell is being cast, so one action must be {lacks}")


def _on_own_step(state: GameState, data: GameData, action: SuggestedAction) -> SuggestedAction:
    """An approach in a Trial on the stat its step rolls."""
    if action.check is None:
        return action
    return action.model_copy(update={"check": _on_own_stat(state, data, action.check)})


def _suggest_actions(sim: Simulation, args: SuggestActions) -> dict[str, Any]:
    actions = args.actions
    if _DIGIT.search(args.now + "".join(args.here)):
        raise Rejected("now and here take no digits; write them in words")
    if len(args.here) > HERE_MOST:
        raise Rejected(f"here names at most {HERE_MOST}: keep those who matter most")
    in_hand.check_scene(sim)
    minimum = 3
    if not sim.state.offer_resolved:  # The game's menu already offers swearing and refusing.
        actions = [a for a in actions if not _OATH_CHOICE.search(a.label)]
        minimum = 1
    if waits := answers.asked(sim.state):  # MF7: each answer to the roll, and nothing else.
        answers.check_offers(sim.state, sim.rules.data, [a.fight for a in actions], waits)
        minimum = len(actions)
    if in_trial := sim.state.in_trial and not sim.state.in_trial_fight:
        state, data = sim.state, sim.rules.data
        trials.check_offers(state, [_on_own_step(state, data, a) for a in actions])
        minimum = len(actions)
    if not minimum <= len(actions) <= 4:
        raise Rejected("offer 3 to 4 actions")
    if any(len(a.label.split()) > MAX_ACTION_WORDS for a in actions):
        raise Rejected(f"keep each action to {MAX_ACTION_WORDS} words")
    if any(vows.typed(a.label) for a in actions):
        raise Rejected("a vow is the player's own; never suggest one")
    breaking = [a.breaks for a in actions if a.breaks is not None]
    if len(breaking) > 1:
        raise Rejected("at most one action may break an Oath")
    if any(a.check is not None and a.check.added for a in actions):
        raise Rejected("added is only for the player's own move; leave it out of a suggested action")
    opening = [a for a in actions if a.opens_fight]
    if opening and (sim.state.fight is not None or sim.state.in_trial or waits):
        raise Rejected("opens_fight is for a scene with no fight on and no Trial; leave it out")
    if len(opening) > 1 or any(a.check is not None or a.purpose for a in opening):
        raise Rejected("one action at most has opens_fight, and it has no check or purpose")
    label = offers.opens(sim.state, sim.said) if sim.state.fight is None else None
    if label and not any(t == "fight_started" for t, _ in sim.events):
        raise Rejected(f'the player picked "{label}", which starts a fight: call start_fight first')
    for oath_id in breaking:
        breakable(sim.state, sim.rules.data, oath_id)
    if not waits and not in_trial:
        _check_way_back(sim, actions)
    tags = _character_tags(sim)
    settled = []
    for suggested in actions:
        # The Downed cannot move, so what they would try stays words; the exchange runs regardless.
        rolls = suggested.fight is not None and suggested.fight.move not in _NO_ROLL_MOVES
        moves = rolls and not sim.state.downed
        fight_check = (
            _fight_check_dict(sim, suggested.fight, suggested.label) if moves and suggested.fight else None
        )
        base = suggested.model_copy(update={"fight": None})
        action = _settled_action(base, sim.state, tags, fight_check)
        if fight_check is None and (offered := _offered_check(sim, suggested)) and action.check is not None:
            action = action.model_copy(update={"check": offered})
        if (
            suggested.fight
            and suggested.fight.move == "rare"
            and suggested.fight.rare
            and not sim.state.downed
        ):
            row = rare_use.check_move(sim.state, sim.rules.data, "rare", suggested.fight.rare)
            action = action.model_copy(update={"rare": row.id})  # So the choice can show its card.
        settled.append(action)
    if sim.state.offer_resolved and sim.state.fight is None and not waits and not in_trial:
        offers.check_risks(settled, offers.strained(sim.events))
    for action in settled:
        if action.check is not None:
            check_preview(sim.state, sim.rules.data, action.check)
    if not waits and not casting.building(sim.state) and danger.losing(sim.state):
        out = danger.ways_out(sim.state)
        if not any(a.fight is not None and a.fight.move == out[0] for a in actions):
            raise Rejected(
                f"this fight goes badly, so one action is a way out of it: fight with move {out[0]}"
            )
    _check_casting(sim, settled)
    if not waits and not casting.building(sim.state):
        settled = in_hand.check_choices(sim, settled)
        for action in settled:
            if first_spell(sim.state, sim.rules.data, action) is None:
                raise Rejected(
                    f'"{action.label}" makes a weapon that the character can\'t pay for now, or whose path '
                    "they don't carry"
                )
    if waits or in_trial:
        pass  # The answers to a roll are what they are, and each approach in a Trial is a step of it.
    elif all(a.violent or a.opens_fight for a in actions):
        raise Rejected("at least one action must be non-violent")
    elif not any(a.cost for a in args.actions):
        raise Rejected("at least one action must name a visible cost or risk in its cost field")
    if any(_DIGIT.search(a.label + (a.cost or "")) for a in actions):
        raise Rejected("action labels and costs must not contain digits; the engine owns the numbers")
    pace.check_fall(sim, args.fall)
    more = pace.menu(sim, args.scene_need, args.aside, args.place, args.small) | whereabouts.note(
        sim, args.spot
    )
    sim.emit("actions_suggested", {"actions": [a.model_dump() for a in settled], **more})
    if args.fall == "told" and sim.state.fall_waits:
        sim.emit("fall_told", {})
    if args.now.strip() or args.here or args.calm:
        here = [p.model_dump() for p in present(sim.state, args.here)]
        calm = {"calm": True} if args.calm and not args.pressing else {}
        sim.emit("moment_told", {"turn": sim.turn, "now": " ".join(args.now.split()), "here": here, **calm})
    sim.suggested, sim.pressing = True, args.pressing
    return {"count": len(actions)}


def _summarize(sim: Simulation, level: str, args: SummarizeScene | SummarizeChapter) -> dict[str, Any]:
    """Keep the owed summary on the simulation; the commit stores it with the turn (M3, D-086)."""
    due = sim.summary_due
    if due is None or due.level != level:
        raise Rejected(f"no {level} summary is owed now")
    if any(s["level"] == level for s in sim.summaries):
        raise Rejected(f"this {level} summary is already recorded")
    if (args.span_start, args.span_end) != (due.span_start, due.span_end):
        raise Rejected(f"the owed {level} is turns {due.span_start} to {due.span_end}")
    text = " ".join(args.text.split())
    if not text:
        raise Rejected("the summary is empty")
    words = len(text.split())
    if words > due.max_words:
        raise Rejected(f"keep it to {due.max_words} words; this has {words}")
    problems = due.problems(text)
    if problems:
        raise Rejected("; ".join(problems))
    sim.summaries.append(
        {"level": level, "span_start": due.span_start, "span_end": due.span_end, "text": text}
    )
    return {"stored": level}


def _summarize_scene(sim: Simulation, args: SummarizeScene) -> dict[str, Any]:
    return _summarize(sim, "scene", args)


def _summarize_chapter(sim: Simulation, args: SummarizeChapter) -> dict[str, Any]:
    return _summarize(sim, "chapter", args)


def resolve_offer(sim: Simulation, choice: str) -> dict[str, Any]:
    """Settle an old save's Dual Offer (D-059: new characters have none). A player command, not a tool."""
    state = sim.state
    data = sim.rules.data
    if not state.opening_gods:
        raise Rejected("there is no Dual Offer")
    if state.offer_resolved:
        raise Rejected("the Dual Offer has already been resolved")
    choice = choice.strip().lower().replace("-", "_")
    gods = {g.id: g for g in data.gods if g.id in state.opening_gods}
    oaths = {o.id: o for o in data.oaths}
    if choice != "refuse" and choice not in gods:
        raise Rejected(f"choice must be refuse or one of {sorted(gods)}")
    ordered = sorted(gods)
    if choice == "refuse":
        rival_god = ordered[sim.rng.roll("rival", 2) - 1]
        sim.emit("flag_set", {"key": "unwritten_path", "value": True, "reason": "refused both Oaths"})
        result: dict[str, Any] = {"sworn": None, "level": 0}
    else:
        oath = oaths[gods[choice].first_oath]
        rank = min(state.affinities.get(oath.affinity, 0) + 1, 2)
        sim.emit(
            "oath_sworn",
            {"oath": oath.id, "god": choice, "affinity": oath.affinity, "affinity_rank": rank, "level": 1},
        )
        rival_god = next(g for g in ordered if g != choice)
        result = {"sworn": oath.id, "level": 1, "affinity": oath.affinity, "affinity_rank": rank}
    sim.emit("flag_set", {"key": "opening.dual_offer_resolved", "value": True, "reason": "the Dual Offer"})
    rival_oath = oaths[gods[rival_god].first_oath]
    sim.emit("rival_chosen", {"god": rival_god, "reason": "the Dual Offer"})
    sim.exempt_from_limits = True
    source = f"Dual Offer: {choice}"
    for god_id in ordered:
        name = gods[god_id].name
        verb = "answer to the Oath" if god_id == choice else "response to being refused"
        add_hook(sim, f"{name}'s {verb}", "within the next few days, through a Vessel or an omen", source)
    add_hook(
        sim,
        f"A rival who survived the fall swore {rival_oath.name} to {gods[rival_god].name}",
        "when the player next deals with Rifters or that god's people",
        source,
    )
    sim.exempt_from_limits = False
    return result


_STAMINA_FORMS = ("strike", "guard", "move")
_INVENT_COST = {"common": 10, "uncommon": 16}


_is_signature = affinity.signature  # `_invent_skill` has an `affinity` of its own.


def _signatures(data: GameData, element: str) -> str:
    """The signature ids an invented skill of this affinity may use, for a refusal: the narrator sees no other
    list of them on the class rules."""
    ids = [e.id for e in data.effects if e.affinity == element and affinity.signature(e)]
    return f"; {element} has: {', '.join(ids)}" if ids else ""


def _invent_skill(sim: Simulation, args: InventSkill) -> dict[str, Any]:
    """S7 (D-107): build a skill from existing forms and signatures; the engine checks it, sets its rarity,
    pool, cost and cooldown (the `skills.yaml` header rules), and offers it through the discovery slot."""
    state, data = sim.state, sim.rules.data
    if state.fight is not None:
        raise Rejected("nobody invents a skill in a fight")
    if state.discovery_offer is not None:
        raise Rejected("a skill offer is already open")
    name = " ".join(args.name.split())
    skill_id = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not name or not re.match(r"^[a-z][a-z0-9_]*$", skill_id):
        raise Rejected("the name must start with a letter")
    used_ids = {*(s.id for s in data.skills), *state.invented, *data.everyday_ids()}
    used_ids |= {sp.id for sp in data.specialities} | {p.skill.id for p in data.peoples}
    used_names = {s.name.lower() for s in (*data.skills, *state.invented.values())}
    used_names |= {p.skill.name.lower() for p in data.peoples}
    if skill_id in used_ids or name.lower() in used_names:
        raise Rejected(f"{name} clashes with an existing skill; choose a new name")
    affinity = args.affinity.strip().lower()
    if state.affinities.get(affinity, 0) < 1:
        raise Rejected(f"the character has no {affinity} affinity")
    ids = [e.strip().lower() for e in args.effects]
    if not 1 <= len(ids) <= 2 or len(set(ids)) != len(ids):  # Spec: 1 or 2 effects, all of the affinity.
        raise Rejected(f"an invented skill has 1 or 2 different effects{_signatures(data, affinity)}")
    for effect_id in ids:
        effect = data.effect_of(effect_id)
        effect = effect if effect is not None and _is_signature(effect) else None
        if effect is None:
            raise Rejected(
                f"{effect_id} is not an element signature (own effects belong to one skill)"
                f"{_signatures(data, affinity)}"
            )
        if effect.affinity != affinity:
            raise Rejected(
                f"{effect_id} is a {effect.affinity} signature, not {affinity}{_signatures(data, affinity)}"
            )
    rarity: Rarity = "common" if state.tier <= 1 else "uncommon"
    skill = Skill(
        id=skill_id,
        name=name,
        affinity=affinity,
        rarity=rarity,
        form=args.form,
        pool="stamina" if args.form in _STAMINA_FORMS else "mana",
        cost=_INVENT_COST[rarity],
        cooldown=2 if args.form in ("mend", "bind") else 0,
        fx=args.fx.strip(),
        blurb=args.blurb.strip(),
        effects=tuple(ids),
    )
    sim.emit("skill_invented", {"skill": skill.model_dump(mode="json"), "turn": sim.turn, "prices": 2})
    sim.emit("discovery_offered", {"skill": skill.id, "invented": True})
    return {"skill": skill.id, "name": name, "rarity": rarity, "offered": True}


_TOOLS: dict[str, tuple[type[_Args], Callable[[Simulation, Any], dict[str, Any]]]] = {
    "request_check": (RequestCheck, _request_check),
    "apply_effect": (ApplyEffect, _apply_effect),
    "grant_xp": (GrantXp, _grant_xp),
    "adjust_standing": (AdjustStanding, _adjust_standing),
    "set_flag": (SetFlag, _set_flag),
    "register_hook": (RegisterHook, _register_hook),
    "resolve_hook": (ResolveHook, _resolve_hook),
    "propose_vow": (ProposeVow, _propose_vow),
    "offer_vow_end": (OfferVowEnd, _offer_vow_end),
    "introduce_npc": (IntroduceNpc, _introduce_npc),
    "remember_deed": (RememberDeed, _remember_deed),
    "offer_companion": (OfferCompanion, _offer_companion),
    "offer_beast": (OfferBeast, _offer_beast),
    "offer_housemate": (OfferHousemate, _offer_housemate),
    "offer_story": (OfferStory, _offer_story),
    "find_truth": (FindTruth, _find_truth),
    "hold_end": (HoldEnd, _hold_end),
    "skip_hours": (SkipHours, lambda sim, a: story_loop.skip_hours(sim, a.to, a.chosen)),
    "come_to_light": (ComeToLight, lambda sim, a: rare_story.come_to_light(sim, a.what, a.npc)),
    "make_deal": (MakeDeal, lambda sim, a: legend_people.make_deal(sim, a.npc, a.theirs, a.yours, a.days)),
    "ask_truth": (
        AskTruth,
        lambda sim, a: legend_people.ask_truth(sim, a.npc, a.question, a.answered, a.answer, a.asks),
    ),
    "record_half_truth": (
        RecordHalfTruth,
        lambda sim, a: adapted_talents.record_half_truth(sim, a.first, a.second),
    ),
    "win_the_room": (
        WinTheRoom,
        lambda sim, a: adapted_talents.win_the_room(sim, a.listeners, a.crowd, a.what),
    ),
    "call_contact": (CallContact, _call_contact),
    "use_feat": (UseFeat, outside_feats.use),
    "send_animal": (SendAnimal, lambda sim, a: adapted_talents.send_animal(sim, a.errand, a.where, a.what)),
    "meet_past_character": (MeetPastCharacter, lambda sim, a: past.meet(sim, a.reason)),
    "introduce_location": (IntroduceLocation, _introduce_location),
    "advance_time": (AdvanceTime, _advance_time),
    "send_petition": (SendPetition, _send_petition),
    "resolve_petition": (ResolvePetition, _resolve_petition),
    "test_burden": (BurdenTest, _test_burden),
    "raise_oath_conflict": (RaiseOathConflict, _raise_oath_conflict),
    "engage_clock": (EngageClock, _engage_clock),
    "advance_clock": (AdvanceClock, _advance_clock),
    "take_bounty": (TakeBounty, _take_bounty),
    "job_step": (JobStep, lambda sim, a: jobs.step(sim, a.job, a.shown)),
    "record_beat": (RecordBeat, _record_beat),
    "travel_to": (TravelTo, _travel_to),
    "train": (Train, _train),
    "name_teacher": (NameTeacher, _name_teacher),
    "learn_in_town": (LearnInTown, _learn_in_town),
    "cure_injury": (CureInjury, _cure_injury),
    "invent_skill": (InventSkill, _invent_skill),
    "sell_shard": (SellShard, _sell_shard),
    "buy_shard": (BuyShard, _buy_shard),
    "craft": (Craft, _craft),
    "gather": (GatherArgs, _gather),
    "start_fight": (StartFight, _start_fight),
    "join_fight": (JoinFight, lambda sim, a: allies.join(sim, a.name, a.style)),
    "end_fight": (EndFight, _end_fight),
    "fight_move": (FightMove, _fight_turn),
    "cast": (Cast, _cast),
    "use_rare_skill": (UseRareSkill, _use_rare_skill),
    "grant_loot": (GrantLoot, _grant_loot),
    "enter_rift": (EnterRift, lambda sim, a: rifts.enter(sim, a.rift, a.reason)),
    "descend": (Descend, lambda sim, a: rifts.descend(sim, a.reason)),
    "clear_floor": (ClearFloor, lambda sim, a: rifts.clear_floor(sim, a.reason)),
    "leave_rift": (LeaveRift, _leave_rift),
    "close_core": (CloseCore, lambda sim, a: rifts.close_core(sim, a.reason)),
    "adjust_inventory": (AdjustInventory, _adjust_inventory),
    "adjust_currency": (AdjustCurrency, _adjust_currency),
    "weapon_in_hand": (WeaponInHand, lambda sim, a: in_hand.told(sim, a.now, a.where)),
    "carry_thing": (CarryThing, _carry_thing),
    "set_trial": (SetTrial, _set_trial),
    "suggest_actions": (SuggestActions, _suggest_actions),
    "summarize_scene": (SummarizeScene, _summarize_scene),
    "summarize_chapter": (SummarizeChapter, _summarize_chapter),
}


_WEEK_SETTLED = frozenset(["train", "craft", "gather", "grant_xp", "cure_injury"])
_WARM_DEEDS = ("help", "kindness", "amends")


def _week_paid(state: GameState, turn: int, name: str, args: _Args) -> bool:
    """Whether, in the turn that tells a week, this call would pay what the week already did (MF.S10)."""
    week = state.week
    if week is None or week.turn != turn:
        return False
    if isinstance(args, AdvanceTime):
        return args.span != "minutes" and args.span != "hours"
    if isinstance(args, ApplyEffect):
        return args.source == "rest"
    if isinstance(args, AdjustCurrency):
        return args.amount_cp > 0
    if isinstance(args, RememberDeed):
        person = trust.find(state, args.npc)
        return args.kind in _WARM_DEEDS and person is not None and person.id == week.npc
    return name in _WEEK_SETTLED


def _shut_by_trial(sim: Simulation, name: str, args: _Args) -> bool:
    """Whether a Trial, on or opening, refuses this call: it would roll, rest, travel or pay (D-233)."""
    if sim.trial_opens:
        return name != "set_trial"
    if not sim.state.in_trial:
        return False
    if isinstance(args, AdvanceTime):
        return args.span != "minutes"
    open_now = trials.FIGHT_TOOLS if sim.state.in_trial_fight else trials.OPEN_TOOLS
    return name not in open_now and name != "set_trial"


def _plain(error: ErrorDetails) -> str:
    """One field's fault, saying what to write where pydantic's own words leave that open."""
    if error["type"] == "list_type":
        return 'write a list, one entry each, such as ["one", "two"]'
    return error["msg"].removeprefix("Value error, ")


def refusal_words(exc: Exception) -> str:
    """Why a call was refused, in short lines the narrator can act on."""
    if not isinstance(exc, ValidationError):
        return str(exc)
    return "; ".join(
        ": ".join(filter(None, (".".join(str(p) for p in e["loc"]), _plain(e))))
        for e in exc.errors()[:MAX_REJECTION_DETAIL]
    )


def apply_tool(sim: Simulation, name: str, args: dict[str, Any]) -> ToolResult:
    """Validate and apply one narrator call. An invalid call changes nothing (ENG-02)."""
    if name not in _TOOLS:
        return ToolResult(name, False, reason=f"unknown tool {name}; use only the tools listed")
    schema, handler = _TOOLS[name]
    tried = sim.state.in_trial_fight
    try:
        parsed = schema.model_validate(args)
    except ValidationError as exc:
        return ToolResult(name, False, reason=refusal_words(exc))
    try:
        if _week_paid(sim.state, sim.turn, name, parsed):
            raise Rejected("the week this turn tells has settled that already")
        if _shut_by_trial(sim, name, parsed):
            own_moves = "moves" if tried else "steps"
            raise Rejected(
                f"a {trials.name(sim.state)} is on, and only its own {own_moves} go ahead until it ends"
            )
        if sim.state.nothing_lasts:
            story_loop.check_lasts(sim.state, name, parsed.model_dump())
        data = handler(sim, parsed)
    except Rejected as exc:
        return ToolResult(name, False, reason=str(exc))
    if not sim.state.old_growth:  # A game from before D-258 is told of it first, between turns.
        skill_growth.offer(sim)
        talent_growth.offer(sim)
    offer_deed_skill(sim)
    step = isinstance(parsed, RequestCheck) and parsed.trial  # Settled at its roll: nothing turns it.
    if tried:  # A roll in a Trial's fight is good for nothing else, and a fall ends both.
        sim.checks.pop(data.get("check_id", ""), None)
        if ended := trials.settle_fight(sim):
            step = True
            data = {**data, "summary": " ".join(filter(None, [data.get("summary"), ended]))}
    sim.last_check = data["check_id"] if name == "request_check" and not step else None  # For a reroll.
    sim.last_roll = None if step else data.get("check_id")
    return ToolResult(name, True, data)


def _inline_refs(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            return _inline_refs(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
        return {k: _inline_refs(v, defs) for k, v in node.items() if k != "$defs"}
    if isinstance(node, list):
        return [_inline_refs(v, defs) for v in node]
    return node


def _canon_hints(data: GameData) -> dict[tuple[str, str], str]:
    """Argument notes read from canon data, so a description never copies canon (SRC-01)."""
    capped = [f"{r.name}, Tier {r.tier_cap}" for r in data.regions.regions if r.tier_cap is not None]
    hints = {
        ("introduce_location", "region"): "One of: " + ", ".join(r.id for r in data.regions.regions) + ".",
        ("request_check", "category"): "One of: " + ", ".join(data.everyday_ids()) + ".",
        ("request_check", "speciality"): "The trained skill of the character's people, or one of: "
        + "; ".join(
            f"{c}: " + ", ".join(s.id for s in data.specialities if s.category == c)
            for c in data.everyday_ids()
        )
        + ".",
        ("cast", "purpose"): "Each with its forms, or the only skills that serve it: "
        + "; ".join(f"{p.id} ({', '.join(p.forms or p.skills)})" for p in data.purposes)
        + ".",
        ("adjust_currency", "amount_cp"): "At most "
        + format_cp(data.rewards.coin_gain_cp_per_turn)
        + " comes in in one turn at Tier 1; the due material gives today's limit.",
        ("travel_to", "place"): "Canon places: " + ", ".join(p.id for p in data.regions.places) + ".",
    }
    if capped:
        hints["introduce_npc", "tier"] = "Nobody above the Tier cap of the region the character is in: " + (
            ", ".join(capped) + "."
        )
    return hints


@cache
def _schema(name: str) -> dict[str, Any]:
    """A tool's argument schema, built once: pydantic takes over a millisecond for each. Never change it."""
    return _TOOLS[name][0].model_json_schema()


def tool_definition(name: str, data: GameData | None = None) -> dict[str, Any]:
    schema = _TOOLS[name][0]
    raw = _schema(name)
    if data is not None:
        raw = {**raw, "properties": {arg: dict(prop) for arg, prop in raw.get("properties", {}).items()}}
        for (tool, arg), hint in _canon_hints(data).items():
            if tool == name:
                prop = raw["properties"][arg]
                prop["description"] = f"{prop.get('description', '')} {hint}".strip()
    return {
        "name": name,
        "description": (schema.__doc__ or "").strip(),
        "input_schema": _inline_refs(
            {k: v for k, v in raw.items() if k != "description"}, raw.get("$defs", {})
        ),
    }


def tool_definitions(data: GameData | None = None) -> list[dict[str, Any]]:
    return [tool_definition(name, data) for name in _TOOLS]
