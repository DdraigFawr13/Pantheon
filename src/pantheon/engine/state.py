"""Game state as a pure fold over events (ENG-06). Replay never rolls and never reads the clock."""

from __future__ import annotations

import math
import pickle
from collections.abc import Iterable, Sequence
from string import capwords
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pantheon.engine import clever_moves, equipment, rare_story_state, weapon_history, weapon_magic
from pantheon.engine.rare_story_state import Wonders
from pantheon.engine.weapon_history import Came, WeaponHistory
from pantheon.world.schemas import Rift, Skill, VowKind, VowSize

STATS = ("vigor", "agility", "intellect", "resolve", "presence")
STANDING_MIN, STANDING_MAX = -100, 100
START_SHRINE = "cinder_ford"  # Cinder Ford's shrine counts from the start (world/power_tiers.md, G-45).
START_REGION = "ford_reaches"  # Every character starts in the Ford Reaches (world/protagonist_seed.md, G-40).
HP_PER_VIGOR = 2
HP_PER_STEP = 10  # Max HP for a level, or an Unwritten's Renown step (D-119).
CP_PER_SP = 100  # The x10 coin ladder: copper, large copper, silver, large silver, gold, large gold (D-150).

type EventRecord = tuple[str, dict[str, Any]]


def first_offer_key(affinity: str) -> str:
    """How `style_offered` records that an affinity's one starting pick was offered (D-214)."""
    return f"first:{affinity}"


def own_copy[M: BaseModel](model: M) -> M:
    """A copy that shares nothing with `model`, as `model_copy(deep=True)` makes, in less than half the time:
    every turn and every simulated fight starts from one (D-204)."""
    copied: M = pickle.loads(pickle.dumps(model, pickle.HIGHEST_PROTOCOL))
    return copied


WON = ("victory", "settled")  # Fight results that count as won: a settled one had foes give in (D-189).


def tier_at(level: int) -> int:
    return math.ceil(level / 10)


EXTRA_XP = 250  # What each level of the first Tier takes on top of the curve (D-256).
EXTRA_XP_LEVELS = 10


def plain_xp(level: int) -> int:
    """The curve alone: what a level took before D-256, and what rewards from Tier 2 on are sized by."""
    cost: float = 100 * float(level) ** 1.5
    return round(cost)


def xp_to_next(level: int) -> int:
    return plain_xp(level) + (EXTRA_XP if 1 <= level <= EXTRA_XP_LEVELS else 0)


def renown_cost(renown: int) -> int:
    """XP from one Renown step to the next: Renown 1 costs `xp_to_next(1)`, and each step costs
    `xp_to_next` of the step it reaches (D-119)."""
    return xp_to_next(renown + 1)


class Hook(BaseModel):
    id: int
    turn: int
    description: str
    due_condition: str
    source_choice: str = ""
    petition_god: str | None = None
    deadline_day: int = 0
    resolved: bool = False
    bounty: str | None = None  # A taken Tallyhouse bounty (M2d); its beat resolves the hook.
    job: str | None = None  # A taken job (MF.S4); its beat resolves the hook.
    atones: str | None = None  # An atonement petition for this breached Oath (D-059).
    burden_test: str | None = None  # A god's test of this Oath's Burden (S5).
    oath_request: str | None = None  # favour or trial: a petition to raise the main Oath (S4).
    petition_template: str | None = None  # The petitions.yaml template it was drawn from (M3.5 item 4).
    closed_day: int | None = None  # The day a petition closed, granted, refused or lapsed.
    due: str | None = (
        None  # A precondition the engine reads (M4.S1, `engine/due.py`); None for free text only.
    )
    due_day: int | None = None  # The day `due` first held (`hook_due`); None while not due.
    who: str = ""  # Who waits on the player, and what they want of them (MF.S2, `engine/leftoff.py`).
    wants: str = ""
    promise: str = ""  # What the character gave `who` their word to do (MF.S5, `engine/trust.py`).
    visit: str | None = None  # help or trouble: `who` came unasked over what they remember (MF.S5).
    day: int | None = None  # The day a visit or a promise was registered.
    grudge: int | None = None  # The foe on its way (MF.S7); the engine closes it.
    companion_step: int | None = None  # `who`'s own story, this step of it (MF.S6b, `engine/companion.py`).
    tests_vow: int | None = None  # A chance or a temptation about this vow of the player's own (MF.S9).
    at_home: bool = False  # A visit that came to the character's own home (MF.S8), while they own it.
    lead: bool = False  # A week followed it up: the next check that follows it gets a bonus (MF.S10).
    written: str | None = None  # Word of this written person (MF.S6d, `engine/written.py`); only it closes.
    town: str = ""  # The town that word names.
    past: bool = False  # Word of the past character this game was given (MF.S11); only the engine closes it.
    known: str | None = None  # The narrator's hook in the player's words; None: `description` (D-183).
    miracle: str | None = None  # What a god asks back for a miracle, by the Oath it was asked on (D-208).
    hunt: str | None = None  # A step of the hunt for this Legendary (MF4.S5, `engine/rare_finds.py`).
    deal: int | None = None  # One side of an unbreakable deal, by the id of the other person's side (D-207).
    region: str = ""  # Where the character was when it was registered: its home, once it rests (D-225).

    @property
    def shown(self) -> str:
        """The hook as the player may read it, or empty while the character knows nothing of it. Use this,
        never `description`, for anything the player sees (D-183)."""
        return self.description if self.known is None else self.known

    @property
    def oath_hook(self) -> bool:
        """Oath hooks never move Standing when closed and skip the one-open-petition rule."""
        return bool(self.atones or self.burden_test or self.oath_request or self.miracle)


def debt_hook(debt: str) -> str:
    """The description of the hook a starting debt registers."""
    return f"Debt: {debt}"


DISPOSITIONS = ("hostile", "wary", "neutral", "friendly", "trusted")  # Coldest first (MF.S5, D-167).
# The least trust that still reads as each word: the Standing bands of world/power_tiers.md.
TRUST_FLOORS = {"hostile": -100, "wary": -59, "neutral": -19, "friendly": 20, "trusted": 60}
# Where someone met with that word starts: inside the band, so one small deed does not change it.
TRUST_STARTS = {"hostile": -70, "wary": -30, "neutral": 0, "friendly": 30, "trusted": 70}
FULL_WARMTH = 10  # The most one day can warm a person: one real help.


def disposition_of(trust: int) -> str:
    return next(word for word in reversed(DISPOSITIONS) if trust >= TRUST_FLOORS[word])


class Remembered(BaseModel):
    """Something the character did that a person knows of, in words the player reads."""

    text: str
    up: bool
    day: int
    turn: int
    touches: str = ""  # What a companion cares about or can't stand that made it count more (MF.S6b).
    kind: str = ""  # The deed's kind, and how far it moved their trust; empty and 0 in older saves (D-208).
    moved: int = 0


class OwnStory(BaseModel):
    """The hidden story a companion was dealt (MF.S6b). The save holds its id and how each step ended, never
    its words; the open step is the hook with `companion_step`."""

    id: str
    ended: list[bool] = Field(default_factory=list)  # Whether each closed step ended well, in order.
    closed_on: int | None = None  # The day the last step closed.
    closed_turn: int | None = None  # And the turn (MF.S6d); None in older saves.
    # A written person's story only (MF.S6d): the way the turning took, and what the last step left.
    branch: Literal["", "a", "b"] = ""
    ending: Literal["", "stays", "goes", "dies"] = ""

    @property
    def bond(self) -> bool:
        """The last step ended well and they are still here: the third of a dealt story."""
        last = self.ending == "stays" if self.branch else len(self.ended) == 3
        return last and self.ended[-1]


class Npc(BaseModel):
    """A person the story introduced, and what they remember of the character (MF.S5).

    An `npc_introduced` payload may leave out everything after `turn`, as saves from before D-167 do: trust
    then starts from the disposition.
    """

    id: str
    name: str
    role: str
    tier: int
    disposition: str
    turn: int
    trust: int
    deeds: list[Remembered] = Field(default_factory=list)  # Oldest first.
    betrayed: bool = False  # A betrayal not yet made right: they cannot be Trusted.
    warm_day: int | None = None  # The last day they warmed, and by how much that day.
    warm_today: int = 0
    hurt_until: int | None = None  # Down in a fight as a companion: they fight again from this day (MF.S6).
    gone: bool = False  # Out of reach for good: left behind and never found, or their story's end (`fate`).
    # MF.S6b, on the person so parting and coming back changes neither: ids of the two values, and the story.
    cares: str = ""
    cannot_stand: str = ""
    story: OwnStory | None = None
    region: str | None = None  # Where they were met (MF.S10); None in older saves, which counts as here.
    dreamt_on: int | None = None  # The day the character walked as them, a dream to them (D-208).
    written: str = ""  # The id of the written person they are (MF.S6d).
    talks: str = ""  # How they talk, in a line for the narrator alone (MV.S2).
    # MF4.S4 (D-208), all absent from older saves: `engine/rare_story.py`.
    dead: bool = False  # Known to have died: One More Day gives them a day, and only one.
    ailments: list[str] = Field(default_factory=list)  # What Move a Wound put into them.
    taken: list[str] = Field(default_factory=list)  # What Take a Memory made them forget.
    # MF11.S9b (D-264), all absent from older saves: `engine/story_loop.py`.
    from_story: str = ""  # The story whose sheet they are in, and their place there, counted from 0: what
    story_person: int | None = None  # the rules know them by, never their name.
    kept_in: str = ""  # The story whose rift holds them, as they were first met or heard of there.
    shut_in: bool = False  # Held, while the character is outside.
    seen: int = 0  # The last turn that ended with them there, as `moment_told` says (MF11.S16).
    fights_as: str = ""  # Their style, from the first fight they were an ally in (MF22.S14, D-322).

    @property
    def away(self) -> bool:
        """Whether nobody can reach them now: for good, or while the character is outside."""
        return self.gone or self.shut_in

    @property
    def fate(self) -> Literal["", "lost", "goes", "dies"]:
        """Why they are out of reach; empty while they are not."""
        if not self.gone:
            return ""
        if self.dead:
            return "dies"
        if self.story is not None and self.story.ending in ("goes", "dies"):
            return self.story.ending
        return "lost"

    @model_validator(mode="before")
    @classmethod
    def _trust_from_word(cls, data: Any) -> Any:
        if isinstance(data, dict) and "trust" not in data and data.get("disposition") in TRUST_STARTS:
            return {**data, "trust": TRUST_STARTS[data["disposition"]]}
        return data


class Truth(BaseModel):
    """What someone told the character by A Truth for a Truth (D-207, `engine/legend_people.py`)."""

    npc: str
    name: str
    question: str
    answer: str


class HalfTruth(BaseModel):
    """What a Half Right Talent told the character: they don't know which is which (D-216)."""

    true: str
    false: str


class TruthOwed(BaseModel):
    """The question they asked back; it is open for the player's next turn."""

    name: str
    question: str
    turn: int


class CompanionOffer(BaseModel):
    """Someone who would come along if the player says yes (MF.S6); it lapses at the next turn."""

    npc: str
    style: str
    turn: int


class StoryNear(BaseModel):
    """A written story that may start here (D-236). It `waits` once its card has stayed closed too long."""

    id: str
    turn: int
    waits: bool = False
    waited: int = 0  # The turns it was near before the character left and came back (MF11.S5a).


class StoryOffer(BaseModel):
    """The card that asks to take a story up or, with `leave`, to go on with it or let it go."""

    id: str
    turn: int
    leave: bool = False


LAST_STRETCH = 2  # Scenes: the evening of a pass.
_REACHED_KEPT = 4  # Of `GameState.reached`.


class LoopRun(BaseModel):
    """Where a loop story stands (MF11.S9b, D-264, `engine/story_loop.py`)."""

    n: int = 0  # The current or latest pass; 0 before the first.
    left: int = 0  # Scenes of it still to play. Only the end of a turn changes it.
    turns: int = 0  # Scenes in a whole pass.
    running: bool = False  # The character is inside, in a pass, since before this turn.
    doors: list[Literal["in", "out"]] = Field(default_factory=list)  # Gone through since the last count.
    done: bool = False  # No pass begins any more.
    shut: bool = False  # The last one went by: the rift takes nobody in, and no step opens.
    last: int | None = None  # The number of the last pass, where the story brought that forward.
    warned: bool = False  # A scene of the last pass has been told.
    found: bool = False  # This pass showed a truth or closed a step.
    stuck: bool = False  # The pass before did neither.
    nudge: int | None = None  # The nudge that this pass's first scene carries.
    nudged: list[int] = Field(default_factory=list)  # Those given.
    skip: Literal["", "evening", "again"] = ""  # What the player asked to skip to, at the end of this turn.
    felled: list[str] = Field(default_factory=list)  # The story's own foes that died in this pass, by key.
    fallen: list[str] = Field(default_factory=list)  # Its foes that have paid, as `Foe.own_foe`.
    guests: dict[str, dict[str, Any]] = Field(default_factory=dict)  # By id, as they were introduced.

    def last_pass(self, passes: int) -> int:
        """The number of the last pass, of the `passes` the story allows."""
        return min(passes, self.last or passes)

    def used_up(self, passes: int) -> bool:
        """Whether, for a character outside, there is none left to begin."""
        begun = self.n + self.doors.count("in")
        return self.shut if self.done else begun >= self.last_pass(passes)

    @property
    def late(self) -> bool:
        """Whether it is the evening in there, or after it."""
        return self.n > 0 and self.left <= LAST_STRETCH and (self.running or self.done)

    def at(self, when: str) -> bool:
        """Whether this turn began `inside`, or in the `evening`: the last two scenes of a pass. Any turn
        will do for an empty `when`."""
        return not when or (self.running and (when == "inside" or self.left <= LAST_STRETCH))


class StoryFight(BaseModel):
    """A fight with a story's own foes that was won or lost, for the card at its end (MF11.S16)."""

    foe: str  # `StoryFoes.ref`.
    won: bool
    after: int  # How many of the story's steps had closed before it.


class StoryRun(BaseModel):
    """The written story under way: when it began, last moved, and opened each of its steps."""

    id: str
    turn: int
    moved: int
    opened: dict[str, int] = Field(default_factory=dict)
    closed: dict[str, int] = Field(default_factory=dict)  # The turn each step closed, for `since` (MF11.S6).
    truths: list[str] = Field(default_factory=list)  # Found, in order (MF11.S3).
    reached: bool = False  # The character has come to its place, or moved it on (MF11.S5d).
    meeting: int = (
        1  # Of a woven story (MF11.S8, D-263): the one being played or, while apart, the one ahead.
    )
    apart: int | None = None  # The turn it stepped aside.
    meanwhile: bool = False  # What happens on the way to the next meeting is settled.
    aside: bool = True  # The Ledger has said that it goes on later; not before its scene is over (MF11.S16).
    called: bool = False  # And that it is time, and where.
    beaten: list[str] = Field(default_factory=list)  # Its lead foe, by id, once he fell.
    turned: int | None = None  # The turn that brought the lead foe down to half his HP in the last meeting.
    fought: list[StoryFight] = Field(default_factory=list)  # In order.
    loop: LoopRun | None = None  # Of a loop story (MF11.S9b, D-264).


class StoryPast(BaseModel):
    """A story refused, ended or let go. `ending` is empty for one that an old save had already lived out."""

    result: Literal["refused", "ended", "left"]
    turn: int
    ending: str = ""
    paid: bool = False  # An ending pays once (MF11.S3), with the scene that tells it (MF11.S5a).
    truths: list[str] = Field(default_factory=list)  # Kept for the Journal until then.
    beaten: list[str] = Field(default_factory=list)  # Kept as long: the closing scene can hold a fight.
    fought: list[StoryFight] = Field(default_factory=list)  # Kept for the card, like the steps.
    held: str = ""  # The promised moment its closing scene stopped at, once (MF11.S5d).
    loop: LoopRun | None = None  # Kept until then too: the closing scene can still play inside.


class Beast(BaseModel):
    """The animal bonded to the character (MF.S6c, D-181, `engine/beasts.py`). It has the companion's place
    while `Companion.beast` is set, and waits safely out of play otherwise."""

    kind: str
    way: str
    since_day: int
    name: str = ""  # Until the player names it, it goes by its kind.
    tricks: list[str] = Field(default_factory=list)
    hurt_until: int | None = None

    @property
    def called(self) -> str:
        return self.name or capwords(self.kind)


class BeastOffer(BaseModel):
    """A beast that would bond if the player says yes; it lapses at the next turn."""

    kind: str
    way: str
    turn: int


class Companion(BaseModel):
    """Who has the one place beside the character (MF.S6, D-170, `engine/companion.py`). A person's name,
    trust and hurt stay on their `Npc`, a beast's on `GameState.beast`."""

    npc: str | None = None  # None for a beast.
    beast: bool = False
    style: str
    since_day: int
    since_turn: int | None = None  # None in older saves until `companion_clock_set` (MF.S6d).
    search_until: int | None = None  # Left behind: the last day they can still be found.
    searched_on: int | None = None  # The day of the last search.
    warned: Literal["", "due", "told"] = ""  # Their word fell to Neutral; the narrator hears it once.


class Ally(BaseModel):
    """The companion in the running fight."""

    npc: str | None = None  # None for a beast.
    name: str
    style: str
    tier: int
    trusted: bool = False
    hits_left: int
    act: str
    bond: bool = False  # Their first miss of this fight will hit instead (MF.S6b; Sure Bite, S6c).
    # MF.S6c (D-181); all absent from older fights.
    beast: bool = False
    more_hits: int = 0  # Hits they started with above their style's.
    hit_bonus: int = 0  # On their chance to hit for the whole fight: Quick, Rally.
    prone: int = 0  # Bring Down, until its first hit.
    raised: bool = False  # Revive's one use this fight.
    shield: int = 0  # Blows still to come that take 1 hit less.
    take_percent: int = 0  # Of each of the next `take_blows`, on the character; it costs them nothing.
    take_blows: int = 0
    steady: int = 0  # On their chance to hit for `steady_left` exchanges, this one counted.
    steady_left: int = 0
    sharpen_left: int = 0  # Exchanges their hits still take 1 more.
    again: int = 0  # Times they act once more this exchange.
    guarded: bool = False  # Bulwark, the trait, is on.
    carried: bool = False  # Down, and taken out of the fight by a skill that has grown For Two (D-258).
    touched: bool = False  # Sworn Edge was used this exchange.
    rallied: bool = False  # Rally was used this fight.
    guest: bool = False  # No companion: beside the character for this fight alone (MF22.S14, D-322).


class Location(BaseModel):
    """A place the narrator introduced. `region_name` rides along so the Ledger needs no World."""

    id: str
    name: str
    region: str
    region_name: str
    description: str
    turn: int
    within: str | None = None  # The canon place it is inside, such as an inn's town (MF.S4).


class Action(BaseModel):
    label: str
    violent: bool = False
    cost: str | None = None
    tag: str | None = None
    check: dict[str, Any] | None = None
    breaks: str | None = None  # The sworn Oath this action breaks; picking it is a Breach (Oath S5).
    leads_to: str | None = None  # The due thread this action leads back to (M4.S3, `engine/wayback.py`).
    rare: str | None = None  # The rarer ability that is this action's whole fight move, which never rolls.
    opens_fight: bool = False  # Picking it starts a fight, and nothing rolls first (D-312).
    casts_first: str | None = None  # The skill that makes the weapon it says it uses, with no roll (D-316).


MOST_STRANGERS = 12


class Present(BaseModel):
    """Somebody in the scene, as the narrator named them: `role` only for one who has no card of their own."""

    name: str
    role: str = ""


class Moment(BaseModel):
    """What was going on when a turn ended, and who was there (D-242, `engine/leftoff.py`)."""

    turn: int
    now: str = ""
    here: list[Present] = Field(default_factory=list)
    calm: bool = False  # It ended at rest in a town, by the narrator's word (MF11.S17).


class HourTold(BaseModel):
    """The last hour a scene named, in its own words (D-266, `engine/told_time.py`)."""

    said: str
    minutes: int  # The calendar's, at the end of that turn.
    in_pass: str = ""  # Which run through a loop story's hours it was told in.


class Reached(BaseModel):
    """The day the character came to a place (D-266)."""

    name: str
    day: int


class Given(BaseModel):
    """A thing the story handed over, such as a key or a letter. It has no effect on any number (D-242)."""

    name: str
    what: str
    turn: int


class Shard(BaseModel):
    kind: str  # "skill" or "affinity".
    target: str
    rarity: str = "common"
    fragment: bool = False


class ShardOffer(BaseModel):
    """Fused skill fragments: three skills of the element to pick one from (D-123)."""

    element: str
    rarity: str
    skills: list[str]


class Injury(BaseModel):
    """-10 to one stat, or -1 rank to one skill (D-009; the skill form is D-115). One of the two is set."""

    stat: str = ""
    skill: str = ""
    amount: int
    reason: str = ""


AWAY = "away"  # The condition of a foe that an Exile has sent out of the world.
FAR = "far"  # The key in `Foe.own` of one that a path keeps at a distance.
FOILED = "foiled"  # And of one whose move this exchange fails, as the character foresaw it.
WALLED = "walled"  # The turns a wall still keeps the foe apart (Split the Field, D-208).
# A unique Talent has walled a foe off, or it can't block (D-261): the turns left.
UNIQUE_WALLED, UNIQUE_OPEN = "unique_walled", "unique_open"
BANK = "bank_side"  # The side of Earthen Rampart's bank that a foe is on, 1 or 2 (MF16).
APART = "kept_apart"  # A foe that is `WALLED` because the character has dragged another one off (MF16).
HOLY = "sanctuary"  # On the fight: the last turn in which nobody can be brought down (MF16).
BLOWN = "blown"  # The turns a foe a long spell threw off is still far away (MF5, D-210).
UNDER = "under"  # A foe pulled under water: it neither strikes nor can be reached or hurt (MF7, D-216).
OURS = "ours"  # A foe that fights on the character's side (Take Control, MF7).
UNHEALED = "unhealed"  # On the fight: the last turn in which nothing heals the character (MF7).
RUSHES = "rushes"  # The next blow it shows is heavy: it saw a long spell begin.
WORN = "worn"  # The turn in which the character moves its body, or spends its blow, for it (D-208).


GROUND = "ground"  # In `Fight.left_by`: the skill that changed the ground.
OWN = "own:"  # Before a key of `Foe.own` in `Foe.left_by`, where a condition's id has nothing before it.


class Foe(BaseModel):
    id: str
    name: str
    tier: int
    threat: str
    hp: int
    max_hp: int
    hit_hp: int  # The HP one hit was before foes had HP, by its tier (MF9.S3): what `hits_left` counts in.
    intent: str
    intent_queue: list[str] = Field(default_factory=list)  # Foreseen intents, drawn ahead (Omens, D-059).
    conditions: dict[str, int] = Field(default_factory=dict)  # Condition id to foe actions left (magic S1).
    sense_bonus: int = 0  # A clean Sense on this foe: a bonus to every check against it for the fight.
    affinity: str | None = None  # The foe's element, named in start_fight (magic S3).
    kind: str | None = None  # A foe kind from foes.yaml: its own intent words and drops (D-116).
    xp_paid: bool = False  # Its XP was paid the exchange it fell (D-080 (8)).
    creature: str | None = None  # Its key in `GameState.creatures`; None for a person (MF.S3, D-165).
    learned: bool = False  # Its fall has counted toward what is known of its creature.
    extra: bool = False  # Here only because a companion is: it pays nothing and counts for nothing (D-170).
    grudge: int | None = None  # It came back over this grudge (MF.S7).
    sore: int | None = None  # The grudge it took as the character left a fight they are back in (MF16.S10c).
    before: bool = False  # It was down already when the character left that fight, and has been counted.
    own_foe: str = ""  # Which of a loop story's own foes it is, as "<key>:<n>", 0 the strongest (D-264).
    unpaid: bool = False  # Met in such a story's rift, where nobody pays twice: it counts for nothing.
    settled: bool = False  # It gave in to a settle roll: at 0 hits, but not brought down (MF2.S2, D-189).
    spared: bool = False  # Brought down and left alive (Stop Short, D-258): beaten all the same.
    swept: bool = False  # A wave carried it off alive: settled, but it pays nothing (D-208).
    was: str | None = None  # Its threat before the character's plan weakened it (D-232).
    own: dict[str, int] = Field(default_factory=dict)  # What an affinity's path left on it (MP3.S2, D-199).
    left_by: dict[str, str] = Field(default_factory=dict)  # Condition or `OWN` + key to its skill (MF7).

    @model_validator(mode="before")
    @classmethod
    def _from_before_hp(cls, row: Any) -> Any:
        """A foe of an old save counted in hits: 1 HP each, until `foes_grown` gives it its real HP."""
        if isinstance(row, dict) and "hits_left" in row and "hp" not in row:
            left = row["hits_left"]
            row = {k: v for k, v in row.items() if k != "hits_left"}
            return {**row, "hp": left, "max_hp": left, "hit_hp": 1}
        return row

    @property
    def hits_left(self) -> int:
        """Its HP in hits, for rules that ask how weak it is; whether it stands is `hp`."""
        return math.ceil(self.hp / self.hit_hp)

    @property
    def worth(self) -> str:
        """The threat it pays and counts as, from before a clever plan (D-232). It fights by `threat`."""
        return self.was or self.threat

    @property
    def for_nothing(self) -> bool:
        """Whether it pays nothing and counts for nothing: a companion's extra foe, or an `unpaid` one."""
        return self.extra or self.unpaid

    @property
    def away(self) -> bool:
        """Out of the world for now (MP2.S9): it neither strikes nor can be reached."""
        return self.conditions.get(AWAY, 0) > 0

    @property
    def far(self) -> bool:
        """Too far off to strike or be struck (MP3): a path of Space puts it there and brings it back."""
        return self.own.get(FAR, 0) > 0

    @property
    def walled(self) -> bool:
        """Behind the wall that split the fight (D-208): it neither strikes nor can be reached."""
        return self.wall_left > 0

    @property
    def wall_left(self) -> int:
        """The turns it is still kept apart, by whichever wall stands longer."""
        return max(self.own.get(WALLED, 0), self.own.get(UNIQUE_WALLED, 0))

    @property
    def blown(self) -> bool:
        """Thrown far off by a long spell (D-210): it neither strikes nor can be reached until it is back."""
        return self.own.get(BLOWN, 0) > 0

    @property
    def under(self) -> bool:
        """Pulled under water (MF7, D-216): it neither strikes nor can be reached or hurt until it is out."""
        return self.own.get(UNDER, 0) > 0

    @property
    def ours(self) -> bool:
        """On the character's side for now (MF7, D-216): it strikes the other foes and is no target."""
        return self.own.get(OURS, 0) > 0

    @property
    def foiled(self) -> bool:
        """What it shows does not work this exchange, a blow or a guard (MP3): a path of Mind foresaw it."""
        return self.own.get(FOILED, 0) > 0


class Grudge(BaseModel):
    """A foe that will come back (MF.S7, D-171); see `engine/grudges.py`. Only open ones are kept."""

    id: int
    name: str
    tier: int
    threat: str
    extra_hits: int = 0  # Hits past its threat's: the step above an elite.
    person: bool
    creature: str | None = None  # What it is, for the bestiary.
    kind: str | None = None
    affinity: str | None = None
    cause: str  # beat, fled, got_away, or lost when it never found the character.
    day: int  # The day of the last fight, or of the lost trail.
    returns_on: int
    returns: int = 0  # Times it has come back.
    comes_on: int | None = None  # Set once the character has heard of it, as is the hook.
    hook_id: int | None = None
    refused: bool = False  # The one try to end it without a fight failed this time.
    rift: str | None = None  # A foe met in a rift stays there, on its floor.
    floor: int | None = None


class Vow(BaseModel):
    """A goal the player set in their own words (MF.S9, D-177, `engine/vows.py`). Only open ones are kept."""

    id: int
    words: str  # Exactly as the player typed it.
    kind: VowKind
    size: VowSize
    target: str = ""  # A creature's key, a grudge's number, a rift id or a rule; empty when any will do.
    named: str = ""  # The target as the player reads it.
    tier: int  # The character's when it was sworn; proof below it does not count.
    need: int
    done: int = 0
    npc: str | None = None  # Who heard it.
    heard: str = ""
    against: str | None = None  # The sworn Oath it goes against.
    turn: int  # When it was offered, then when it was sworn.
    paid_jobs: list[str] = Field(default_factory=list)  # Jobs already proved when it was sworn: not for it.
    counted: int | None = None  # The turn of the last roll that counted.
    roll_ready: bool = True  # Enough turns have passed since then.
    test_ready: bool = False  # The story may test it now.
    tested: int | None = None  # The turn of its last test.
    deed_done: bool = False  # The story has brought it about before its count is full (MF2.S3).
    closing: bool = False  # The player finishes it early: its next roll is the last.
    carried: bool = False  # The player carries on instead; asked again once a step moves.


class KeptVow(BaseModel):
    """A goal already paid for: not to be sworn again before the next level."""

    kind: VowKind
    target: str = ""
    step: int  # `GameState.steps` then.
    words: str = ""  # As the player swore it (MF8.S10); empty for one kept before that.


class Creature(BaseModel):
    """What the character has seen and learned of one creature (MF.S3, D-165); see `engine/bestiary.py`."""

    name: str
    tier: int
    kind: str | None = None  # A foe kind from foes.yaml.
    affinity: str | None = None
    met: int = 0
    down: int = 0
    settled: int = 0  # Talked down, calmed, tricked or driven off (MF2.S2, D-189).
    studies: int = 0  # Successful studies.
    studied_on: int | None = None  # The day of the last one.


class KnownWeave(BaseModel):
    """A weave already cast (MA.S4): the skill and the change ids it added, sorted; ids only."""

    skill: str
    effects: list[str]


MAX_KNOWN_WEAVES = 12  # The cast-weave list keeps the newest 12 (docs/specs/affinity-magic.md, Parts).


class SelfEffect(BaseModel):
    """A timed signature on the character; `left` counts exchanges (blows for a slip)."""

    effect: str
    name: str
    kind: str
    left: int
    params: dict[str, Any] = Field(default_factory=dict)

    def gives(self, stat: str) -> int:
        """What it adds to a stat while it is up: a `bonus` or a `field` to one, a `stance` to several."""
        if self.left <= 0:
            return 0
        if self.kind == "stance":
            return int(self.params.get("gives", {}).get(stat, 0)) + self.climbed(stat)
        adds = self.kind in ("bonus", "field") and self.params.get("stat") == stat
        return int(self.params["amount"]) if adds else 0

    def climbed(self, stat: str) -> int:
        """What a stance that `climbs` gives a stat now: more for each exchange since it was first taken, as
        `left` has counted them down from `since` (MP2.S6)."""
        climb = self.params.get("climbs")
        if not climb or climb["stat"] != stat:
            return 0
        return min(int(climb["to"]), int(climb["by"]) * (1 + int(self.params["since"]) - self.left))


class Shell(BaseModel):
    """Spare health in front of the character's own: blows take it first (MP2.S7, D-198). One at a time."""

    effect: str
    name: str
    hp: int
    max: int
    params: dict[str, Any] = Field(default_factory=dict)
    felled: int = 0  # Foes already down when it was last counted, so each one feeds it once.


class Tie(BaseModel):
    """Foes tied to each other for the fight (MP2.S8, D-198). One at a time."""

    effect: str
    name: str
    shares: str  # hits, conditions, bleeding, or falls by a skill's own rule.
    foes: list[str]  # Their ids, the one that was struck first.
    passed: int = 0  # The exchange in which a hit last went through it: one an exchange.


class Body(BaseModel):
    """A thing that stands beside the character in a fight and takes blows (MP2.S11, D-198). One at a time;
    it is no companion."""

    effect: str
    name: str  # What it is, as "your {name}" says it.
    blows: int  # How many more it can take.
    max: int
    every: int = 0  # It strikes at the end of every so many exchanges; 0: never.
    since: int = 1  # The exchange it was raised in.


class Ground(BaseModel):
    """What the fight stands on, when a skill has changed it (MP2.S12, D-198). One at a time."""

    id: str  # A row of `grounds.yaml`.
    since: int = 1  # The exchange it was laid in.
    trick: bool = False  # A trick laid it, so it takes hold of an elite only once (MF16.S2, D-254).


class RiftRun(BaseModel):
    """Where the character is inside a rift (D-116): the floor, and whether a fight there was won."""

    rift: str
    floor: int = 1
    won: bool = False
    won_day: int | None = None  # The day of the last win here; None in older saves and before one.
    story: bool = False  # It is a loop story's own, whose id it has (MF11.S9b, D-264).


class Job(BaseModel):
    """A repeatable job the engine dealt from a template (MF.S4, D-166), on a board or held. Its texts are
    filled in, and what proves it is counted here by the engine (`engine/jobs.py`)."""

    id: str
    template: str
    kind: str  # hunt, rift, find, road or puzzle.
    rank: str
    tier: int
    hard: bool = False
    name: str
    task: str
    client: str
    days: int
    pay_cp: int
    rumour_done: str
    rumour_failed: str
    foe: str | None = None  # A hunt's foe kind.
    foes: int = 0  # How many it asks for, and how many have fallen.
    fallen: int = 0
    steps: list[str] = Field(default_factory=list)  # What each check still to pass does, in order.
    passed: int = 0
    settled: int = 0  # Of those, how many the story settled with no roll (D-266).
    missed: int = 0
    place: str | None = None  # Road work's far end.
    place_name: str = ""
    arrived: bool = False
    rift: str | None = None  # A rift job's small rift.
    closed: bool = False
    hook_id: int = 0  # Its thread, once taken.
    deadline_day: int = 0


class Board(BaseModel):
    """The jobs posted in one region's towns, and the day they went up."""

    day: int
    jobs: list[Job]


class SmallRift(BaseModel):
    """A rift the engine opened (MF.S4, D-166): dealt from a theme, held whole in the save."""

    rift: Rift
    rank: str
    theme: str
    region: str
    town: str  # The town that heard of it first, for its rumours.
    opened: int
    stirred: int  # The day it opened, last grew or last fed its clock.
    grown: int = 0
    level: int = 0  # The character's as it opened, which its foes go by (D-240); 0 before that rule.


class Casting(BaseModel):
    """A spell being cast over two turns (MF5, D-210; `engine/casting.py`)."""

    skill: str
    name: str
    begun: int  # The exchange it began in.
    held: int = 0  # Turns of holding used up, a failed finish counted.
    guarded: int = 0  # The last exchange the character guarded it in: no blow breaks it then.
    pool: str | None = None
    cost: int = 0  # What was paid, for the half that comes back.
    eases: int = 0  # The percent it stops of every blow, on the turn it begins.
    aside: int = 0  # Blows it still turns aside on that turn.


class TrickDone(BaseModel):
    """A trick that worked in this fight: what it used up (MF16.S2, D-254)."""

    result: str
    thing: str = ""  # What it was done with; empty for a skill alone.
    whose: str = ""  # A foe's id for its gear, "you" for the character's own thing.
    skill: str | None = None
    then: str | None = None  # The second result, if it came.


class TalentInFight(BaseModel):
    """What a fight keeps for one of the Talents held, by its id in `Fight.talents` (D-256)."""

    uses: int = 0  # Times it was called on, or gave its one use, in this fight (D-197).
    free_used: int = 0  # Skill uses it paid for: `first_cast_free` and `join_free` (magic S2).
    free_exchange: int = 0  # The exchange of the last of them (its check_bonus).
    stands: int = 0  # Unfallen saves spent (D-084).
    streak: int = 0  # `momentum`: its bonus from clean hits in a row (D-156).
    riposte: bool = False  # `riposte`: a guard stopped every blow, so the next attack gets its bonus.
    echo_form: str | None = None  # `echo`: the form of the last clean skill; its next costs less.
    gleaned: bool = False  # A tied `windfall`: one of its affinities' skills felled a foe.
    ways: list[int] = Field(default_factory=list)  # Of the ways it has grown, those spent in this fight.
    emptied: int = 0  # `own_empty`: the last exchange that began with none held (D-257).
    # What a Talent of MF18.S3c remembers of a skill, its price, a turn (`engine/new_talents.py`).
    skill: str | None = None
    pool: str | None = None
    size: int = 0
    at: int = 0
    last: list[str] = Field(default_factory=list)  # `mix_magic`: the affinities of the last skill used.
    saved: list[str] = Field(default_factory=list)  # `save_talent`: the Talents one of which works twice.


class GrownSkill(BaseModel):
    """How one skill has grown (MF18.S7b, D-258, `engine/skill_growth.py`)."""

    ways: list[str] = Field(default_factory=list)  # Way ids, in the order taken; Stronger may repeat.
    mix: str | None = None  # The affinity a Mix In added.
    name: str | None = None  # The player's own name for the skill.
    trades: int = 0  # Insight levels from before D-258 that may still be traded for a way, once each.
    tied: str | None = None  # The skill that Tie Two Skills ties it to (MF18.S7e).
    rewritten: str | None = None  # The shared way Rewrite It gives it now, as an offer names it.
    kept: list[str] = Field(default_factory=list)  # Old ways kept when a trade was open (D-325).

    @property
    def now(self) -> list[str]:
        """Every way it has at the moment, the rewritten one too."""
        extra = self.rewritten.partition(":")[0] if self.rewritten else None
        return [*self.ways, *([extra] if extra is not None and extra not in self.ways else [])]


class GrowthOffer(BaseModel):
    """The one open choice of how a skill grows."""

    skill: str
    growth: int  # Which growth it is, from 1.
    options: list[str]  # Way ids; Mix In is `mix:<affinity>`, one for each it could be.
    did: dict[str, int] = Field(default_factory=dict)  # The deeds that put a way on offer, and how often.
    trade: bool = False  # It is for a level of Insight that may also stay as it is.
    ask: str = ""  # No growth, but what a way it has asks: `rewrite` or `forget` (MF18.S7e).
    old: str = ""  # The shared or affinity way that may be traded for one of the skill's own (D-325).


class EvolvedSkill(BaseModel):
    """One evolution the player chose (MF23.S6, D-327, `engine/evolutions.py`)."""

    id: str
    skills: list[str]  # One, or the two it joins.
    tier: int  # The Tier it came with.
    stat: str | None = None  # What its bonus went to; None while the player still has to say.


class WayUse(BaseModel):
    """What the player said about how a grown skill is used in the move under way (D-258)."""

    skill: str = ""
    split: str | None = None  # The second foe it is aimed at.
    small: bool = False  # Half the price, for the small version.
    spare: bool = False  # A foe it would bring to 0 HP stays alive.
    counts_as: str | None = None  # The affinity it counts as, for what a foe is weak to or resists.
    says: dict[str, list[str]] = Field(default_factory=dict)  # For affinities' own ways, by skill (S7e).
    only_blocks: bool = False  # A block with nothing else to it (Hard or Soft, gone soft).


class Spared(BaseModel):
    """A foe left beaten and alive, who still owes one true answer (Stop Short, D-258)."""

    name: str
    day: int


class AllDay(BaseModel):
    """The skill that was made to last until the next full rest (Last All Day, D-258)."""

    skill: str
    target: str
    purpose: str


class UsedOutside(BaseModel):
    """Where and on which day a skill was last used outside a fight (D-258)."""

    day: int
    place: str | None = None


class UniqueMove(BaseModel):
    """One move of a turn, as the unique Talent's moments read it (D-261)."""

    move: str
    skill: str | None = None
    target: str | None = None
    outcome: str | None = None


class UniqueTurn(BaseModel):
    """A turn of the fight, for the moments that look back: as it began, then what came of it."""

    hp: int
    shown: dict[str, str] = Field(default_factory=dict)  # The move each foe showed.
    idle: list[str] = Field(default_factory=list)  # The foes that attacked nobody.
    marks: dict[str, list[str]] = Field(default_factory=dict)  # The conditions on each foe.
    waits: list[str] = Field(default_factory=list)  # The skills that had to wait.
    moves: list[UniqueMove] = Field(default_factory=list)
    came: dict[str, int] = Field(default_factory=dict)  # Foes that attacked, and the HP it was worth.
    lost: int = 0  # HP their attacks cost.
    healed: int = 0
    facts: list[str] = Field(default_factory=list)  # Further things that happened in it.


class UniqueCut(BaseModel):
    """So much less damage from this foe's attacks, or from every foe's, in these turns."""

    foe: str = ""
    first: int
    last: int
    percent: int


class UniqueDue(BaseModel):
    """What goes off by itself in a later turn."""

    turn: int
    what: str
    foe: str = ""
    skill: str = ""
    amount: int = 0


class UniqueFight(BaseModel):
    """What the unique Talent keeps in a fight (`engine/unique/`, D-261)."""

    now: UniqueTurn | None = None  # The turn under way.
    turns: list[UniqueTurn] = Field(default_factory=list)  # Those before it.
    fired: int = 0  # How often the change has come.
    ready: list[str] = Field(
        default_factory=list
    )  # Changes that wait for the player's choice, one move long.
    nums: dict[str, int] = Field(default_factory=dict)
    words: dict[str, str] = Field(default_factory=dict)
    foes: dict[str, dict[str, int]] = Field(default_factory=dict)
    cuts: list[UniqueCut] = Field(default_factory=list)
    due: list[UniqueDue] = Field(default_factory=list)
    burned: list[str] = Field(default_factory=list)  # Skills that are gone until the fight is over.


class Fight(BaseModel):
    foes: list[Foe]
    unique: UniqueFight | None = None  # Only for a character with a unique Talent.
    trial: bool = False  # The fight way of a Trial (D-233): it pays nothing, and its end ends the Trial.
    exchange: int = 1
    ambush: bool = False  # The character struck first, unseen (Opening, D-045).
    opened: bool = False  # The first attack has been made.
    paid: dict[str, int] = Field(default_factory=dict)  # Taken from each pool in this exchange (D-256).
    momentum: int = 0
    cursed: str | None = None  # The foe a Malediction marks.
    form: bool = False  # Beast Form is on.
    trait_used: bool = False  # The class's once-per-fight trait.
    tracked: bool = False  # The story marked the quarry as tracked (Long Hunt's First strike, D-059).
    struck: bool = False  # The first clean attack in a tracked fight has landed.
    foreseen: bool = False  # Omens were read this fight (once a fight).
    wall: int = 0  # A Wall still standing: every blow's percent is cut by this next exchange (magic S1).
    held_last: list[str] = Field(default_factory=list)  # Foes whose hold ended last exchange: no stun-lock.
    talents: dict[str, TalentInFight] = Field(default_factory=dict)  # By Talent id (D-256).
    stolen_element: str | None = None  # An element a foe's blow lent (Stolen Weave, D-079).
    stolen_left: int = 0  # Costed skills left that use it.
    self_effects: list[SelfEffect] = Field(default_factory=list)  # Signatures up on the character (D-102).
    sustain_used: bool = False  # Sustain's one use this fight is spent; tried after an Unfallen save (D-103).
    extra_move: bool = False  # A Surge gave a second move: the exchange's blows wait for it (D-102).
    weave_skill: str | None = (
        None  # The skill woven for the move in progress (MA.S4); cleared once it resolves.
    )
    weave: list[str] = Field(default_factory=list)  # The change ids that move added.
    hurt_by: list[str] = Field(default_factory=list)  # Affinities that cost HP, for `hurt_lesson` (D-207).
    shades: int = 0  # Shades in front of the character, each to take one blow (D-197).
    winded: bool = False  # A `second_wind` Talent has fired this fight.
    free_move: bool = False  # Its move is still to come: the next one goes before the foes' blows.
    second_mark: bool = False  # Two Rivers has left its other affinity's mark, once a fight (D-197).
    friend: str | None = None  # A foe spared earlier who stands with the character (D-207).
    friend_blows: int = 0  # Blows it will still take its share of.
    first_act: str = ""  # What the first of two moves was, for an affinity's own thing (MP3, `own.act_of`).
    held_wall: bool = False  # A wall raised by the first of two moves, which still stands (MF16).
    held_block: int = 0  # What a released guard spell still stops this exchange, in percent (D-197).
    talent_marks: dict[str, int] = Field(default_factory=dict)  # `engine/legend_fights.py` (D-207).
    rare: dict[str, int] = Field(default_factory=dict)  # What rarer abilities keep in it (`engine/rare.py`).
    rare_used: dict[str, int] = Field(default_factory=dict)  # Their uses in this fight.
    casting: Casting | None = None  # The long spell that is building (MF5, D-210).
    long_used: list[str] = Field(default_factory=list)  # Skills whose long version this fight has used.

    counts: dict[str, int] = Field(default_factory=dict)  # Built up and spent in it, such as icicles (MP.S1).
    shell: Shell | None = None  # Spare health that blows take first (MP2.S7).
    tie: Tie | None = None  # Foes that share what befalls them (MP2.S8).
    body: Body | None = None  # What stands in front of the character and takes blows (MP2.S11).
    ground: Ground | None = None  # What the fight stands on; None is plain ground (MP2.S12).
    harm: list[int] = Field(default_factory=list)  # Held HP, by the exchange it is due at (MP2.S10).
    harm_by: dict[str, list[int]] = Field(default_factory=dict)  # The same, by the `hold` it is from (MF16).
    lost_now: int = 0  # HP this exchange has cost so far, by any means.
    lost_last: int = 0  # What the exchange before cost, for an `undo`.
    undone: bool = False  # Its one use this fight is spent.
    # Who fights beside the character: the one that skills and Talents for a companion reach (MF.S6), and the
    # others, who are there only while `ally` is (MF22.S14, D-322, `engine/allies.py`).
    ally: Ally | None = None
    more_allies: list[Ally] = Field(default_factory=list)
    stays_out: list[str] = Field(default_factory=list)  # People there who keep out of it, by id.
    aids: int = 0  # How often somebody's help has healed the character in it (D-322).
    own: dict[str, int] = Field(default_factory=dict)  # What the affinities' paths keep (MP3.S2, D-199):
    own_words: dict[str, str] = Field(default_factory=dict)  # numbers, and words. `own_changed` moves them.
    # What may still leave a mark, to its skill (MF7): an effect or a shell, by the effect, or GROUND.
    left_by: dict[str, str] = Field(default_factory=dict)
    # The affinities of the skills used, by the exchange, for Three in a Row (MF7.S11).
    used_affinities: dict[int, list[str]] = Field(default_factory=dict)
    # Tricks (MF16.S2, D-254, `engine/fight_tricks.py`).
    tricks: list[TrickDone] = Field(default_factory=list)  # Those that worked.
    trick_helps: list[str] = Field(default_factory=list)  # What helped each of them.
    opening: bool = False  # The next clean attack does 1 hit more.
    cover: int = 0  # The exchange whose rolls have the bonus of a cover.
    held_once: list[str] = Field(default_factory=list)  # Elites that a trick's ground has held.
    back: int = 0  # The exchange the character came back into it in (Back Way, MF16.S10c).
    # Skills that grow (MF18.S7b, D-258, `engine/skill_growth.py`).
    way_use: WayUse | None = None  # How the grown skill of the move under way is used.
    blocked: bool = False  # The turn before was spent on a block.
    rested: list[str] = Field(default_factory=list)  # Skills whose wait ended with the turn before.
    talked: bool = False  # The character has tried to talk to a foe in it.
    clean_skills: dict[str, list[str]] = Field(default_factory=dict)  # Used with success: their affinities.
    small_block: dict[str, int] = Field(default_factory=dict)  # Foe to the percent a small block takes off.
    quick_tricks: list[str] = Field(default_factory=list)  # Skills whose Quick Trick is used up.
    # What the player said about how a grown Talent works this turn, by its id (`engine/talent_ways.py`).
    says: dict[str, list[str]] = Field(default_factory=dict)

    def of_talent(self, talent_id: str) -> TalentInFight:
        """What this fight keeps for one Talent, to read."""
        return self.talents.get(talent_id) or TalentInFight()

    @property
    def beside(self) -> list[Ally]:
        """Everyone who fights beside the character, standing or down."""
        return [self.ally, *self.more_allies] if self.ally is not None else []

    def used_small(self, skill: str) -> bool:
        """Whether this skill is being used in its small version now (Half Price, D-258)."""
        return self.way_use is not None and self.way_use.small and self.way_use.skill == skill

    def used_bare(self, skill: str) -> bool:
        """Whether it leaves its own effects out now: a small version, or a block that only blocks."""
        bare = self.way_use is not None and self.way_use.only_blocks and self.way_use.skill == skill
        return bare or self.used_small(skill)

    @property
    def standing(self) -> list[Foe]:
        return [f for f in self.foes if f.hp > 0]

    @property
    def trial_left(self) -> int:
        """What a Trial's foe has left, in percent of its full HP, rounded up."""
        return math.ceil(100 * self.foes[0].hp / self.foes[0].max_hp)

    @property
    def reachable(self) -> list[Foe]:
        """The standing foes something can be done to: not one that is out of the world (MP2.S9), far off
        (MP3), behind a wall, under water or on our side, and none while up is down (D-208)."""
        if self.rare.get("fall_upward"):
            return []
        return [f for f in self.standing if not (f.away or f.far or f.walled or f.blown or f.under or f.ours)]

    def others(self, target: str | None, named: Sequence[str] = ()) -> list[Foe]:
        """The foes within reach besides the target, for a move that hits more than one: those the player
        named first, in that order, then the rest in fight order (D-240)."""
        first = {foe: place for place, foe in enumerate(named)}
        found = [f for f in self.reachable if f.id != target]
        return sorted(found, key=lambda f: first.get(f.id, len(first)))

    @property
    def holy(self) -> bool:
        """Whether nobody in it can be brought down now: each is left with 1 HP (Sanctuary, MF16)."""
        return self.own.get(HOLY, 0) >= self.exchange

    @property
    def caught(self) -> bool:
        """The first exchange after an ambush, or after coming back by another way (MF16.S10c): no foe has
        seen the character, so none strikes (D-240)."""
        return (self.ambush and self.exchange == 1) or self.exchange == self.back


# What does not wait in a fight the character has left (MF16.S10c). The rest is as they left it, with what
# they have used up in it.
_PASSED = {
    *("momentum", "form", "wall", "self_effects", "rare", "casting", "cover"),  # Turns.
    *("extra_move", "free_move", "first_act", "weave_skill", "weave", "held_wall", "held_block"),  # The move.
    *("held_last", "harm", "harm_by", "lost_now", "lost_last", "ambush", "back"),  # The turns before.
    *("shell", "tie", "body", "friend", "friend_blows", "ally"),  # What was around them.
    *("way_use", "blocked", "rested", "small_block", "says"),  # How a grown skill was used, the turn before.
    *("clean_skills", "talked", "quick_tricks"),  # Counted as they left (`_fight_deeds`).
}
_PLACED = {
    FAR,
    FOILED,
    WALLED,
    BANK,
    APART,
    BLOWN,
    UNDER,
    OURS,
    RUSHES,
}  # In `Foe.own`: where it was, or what it did next.


class LeftFight(BaseModel):
    """A fight the character ran from and may come back into, once (Back Way, MF16.S10c;
    `engine/comeback.py`)."""

    fight: Fight  # As it was when they left.
    cooldowns: dict[str, int] = Field(default_factory=dict)  # And how long their skills still had to wait.
    minutes: int  # When they left.
    grudges_made: int  # Until then: a grudge with a higher number was taken over their leaving, or later.

    def again(self, intents: dict[str, str], sore: dict[str, int], grudges: set[int], ally: bool) -> Fight:
        """The fight as they come back into it. `ally`: whoever fought beside them still does."""
        kept = self.fight.model_dump(exclude=_PASSED)
        fight = Fight(**kept, ally=own_copy(self.fight.ally) if ally and self.fight.ally else None)
        fight.more_allies = [a for a in fight.more_allies if a.hits_left]
        if fight.ally is None and fight.more_allies:
            fight.ally = fight.more_allies.pop(0)
        for held in fight.talents.values():
            held.streak, held.riposte = 0, False
        fight.exchange += 1  # So that nothing of "last turn" holds.
        fight.back = fight.exchange
        for foe in fight.foes:
            foe.conditions, foe.intent_queue = {}, []
            foe.left_by = {k: v for k, v in foe.left_by.items() if k.startswith(OWN)}
            foe.own = {k: v for k, v in foe.own.items() if k not in _PLACED}
            foe.intent = intents.get(foe.id, foe.intent)
            foe.sore = sore.get(foe.id)
            foe.grudge = foe.grudge if foe.grudge in grudges else None
            foe.before = foe.hp <= 0
        return fight


class FightDeeds(BaseModel):
    """What the running fight has seen so far, for feats (MF.S1, D-163, `engine/deeds.py`)."""

    foes: int
    above: int  # The highest foe's tier less the character's, at the start.
    elites: int
    above_elites: int = 0  # Elites of a higher tier than the character.
    injuries: int = 0  # Injuries carried into it.
    ambush: bool = False
    attacks: int = 0  # Exchanges in which the character attacked.
    damage: int = 0
    start: int = 100  # HP at the start, as a percent of max HP.
    low: int = 100  # The lowest HP reached, as a percent of max HP.
    downed: int = 0
    felled: int = 0
    burst: int = 0  # Foes felled in the exchange in progress.
    best_burst: int = 0
    skills: list[str] = Field(default_factory=list)  # Different skills used.
    turns: int = 0
    cast: dict[str, int] = Field(default_factory=dict)  # Clean uses of a skill, by its affinity (MF4.S5).


class Deeds(BaseModel):
    """The engine's own tally of deeds that a hidden title may read (MF.S1, D-163). It starts empty, so in a
    save from before it only later deeds count. The `deeds_noted` payload is exactly these fields."""

    fight: FightDeeds | None = None
    left: FightDeeds | None = None  # The same of a fight the character may come back into (MF16.S10c).
    offers_refused: int = 0
    reckoned: bool = False  # A Reckoning, with no other fight ended since.
    waiting: list[str] = Field(default_factory=list)  # Titles earned and not yet announced, oldest first.


class Hunt(BaseModel):
    """The one hunt for a Legendary ability under way (MF4.S5, D-208)."""

    skill: str
    step: int = 1
    hook: int | None = None  # The open step's hook; None between two steps.
    turn: int  # The turn the step opened, or the last one ended.
    elite: bool = False  # An elite was beaten outside a rift since the step opened.
    lost: bool = False  # The step ended badly before, and comes again.


STRONGER = "stronger"  # The way that is a step of `GameState.insight` (D-258).
VIOLENCE_LEVELS = ("low", "moderate", "graphic")
# What the player may change between turns. A fork and Take It Back keep these as last chosen.
PLAYER_SETTINGS = {"violence": VIOLENCE_LEVELS}


class Housemate(BaseModel):
    """Someone who lives at the character's home and runs one room there (MF.S8)."""

    npc: str
    room: str


class HousemateOffer(Housemate):
    """Someone who would move in if the player says yes; it lapses at the next turn."""

    turn: int


class Home(BaseModel):
    """The one place the character owns (MF.S8, D-176). Prices and effects are in `world/data/home.yaml`."""

    town: str  # A board town's id.
    name: str = ""  # The player's own name for it.
    rooms: list[str] = Field(default_factory=list)  # Built rooms, oldest first.
    spent_cp: int = 0  # What the place and its rooms cost; selling returns a share.
    rested_day: int | None = None  # The day a rest here last left the bonus.
    tonic_day: int | None = None  # The day the herb bed last gave.
    shut: str | None = None  # The room trouble harmed; it gives nothing until repaired.
    housemates: list[Housemate] = Field(default_factory=list)  # `max_housemates` at most.


class Week(BaseModel):
    """The last week the player spent (MF.S10, D-178, `engine/weeks.py`)."""

    turn: int  # The turn that tells it; the next week waits `gap_turns` from here.
    day: int  # The day it began.
    town: str
    days: int
    cut_by: str | None = None  # The foe with a grudge whose arrival ended it early.
    npc: str | None = None  # Who it was spent with.
    lines: list[str] = Field(default_factory=list)  # What it brought, for the narrator.


class PastRecord(BaseModel):
    """What one ended character leaves for a later game to read (MF.S11, D-179). This list is all of it: no
    date, place event, person met or secret comes along."""

    model_config = ConfigDict(extra="forbid")

    name: str
    people: str
    ended: Literal["retired", "dead"]
    age: int
    flaw: str = ""
    class_id: str | None = None  # The evolved class, once evolved.
    path: str | None = None
    affinities: dict[str, int] = Field(default_factory=dict)
    mix: dict[str, int] = Field(default_factory=dict)  # What names them on the affinity ruleset (D-215).
    unwritten: bool = False
    level: int = 0
    renown: int = 0
    tier: int = 0
    titles: list[str] = Field(default_factory=list)
    vows_kept: int = 0
    town: str  # Where their home stood, or the last town they were in.
    skill: str | None = None  # Their best everyday skill.


class PastCharacter(PastRecord):
    """The past character of this game, and how far the new one has got with them."""

    hook: int | None = None  # The thread that brought word of them.
    npc: str | None = None  # Their id in the People list, once a retired one is met.
    visited: bool = False  # Met, or their grave found.
    gift: Literal["lesson", "keepsake"] | None = None  # Given once.


class Lasting(BaseModel):
    """A spell cast outside a fight that still waits or holds (MP.S3, D-180); see `engine/lasting.py`."""

    skill: str
    target: str
    day: int


class LastCast(BaseModel):
    """The last clean cast outside a fight, which one that starts there soon may build on (MF16.S4, D-254)."""

    skill: str
    target: str
    turn: int
    place: str | None = None


class TiedSpell(BaseModel):
    """A skill a Spell Trigger holds until its event comes (D-208, `engine/rare_field.py`)."""

    skill: str
    event: str  # hurt, last_hit or story.
    words: str  # The event as the player reads it.


class Task(BaseModel):
    """A small task the Ledger has set (D-256, `engine/tasks.py`)."""

    id: str
    pays: str  # An item id, or "silver".
    turn: int  # When it was dealt.
    done: int = 0


class WorldMark(BaseModel):
    """What a rarer ability left on the world (D-208, `engine/rare_field.py`)."""

    kind: str  # weather, wreck or giant.
    region: str
    place: str = ""  # A wreck's place.
    words: str
    row: str = ""  # A weather's row in `weathers.yaml`.
    day: int
    until: int | None = None  # The day it is over; None for good.


LASTING_PURPOSES = ("speak", "scout", "endure", "pass")  # The purposes that leave one.


WitnessKind = Literal["god", "sovereign", "rift", "people"]


class Witness(BaseModel):
    """Who judges a Trial. The same one judges every try until it is passed (MF8.S10, D-233)."""

    name: str
    kind: WitnessKind


class TrialFoe(BaseModel):
    """The one foe of a Trial's fight way. It is a person when it is no creature."""

    name: str
    creature: str | None = None
    affinity: str | None = None


class TrialRun(BaseModel):
    """The Trial or Crossing the character faces, or has left before its first step (`engine/trials.py`)."""

    witness: str
    witness_kind: WitnessKind
    place: str
    asks: str
    foe: TrialFoe | None = None  # None in a Trial opened before MF8.S10b: `trials.foe_of` has one for it.
    way: Literal["", "scene", "fight"] = ""  # Set by the first roll or the fight; until then it can be left.
    passed: int = 0  # A step kept from the last try counts here.
    failed: int = 0
    last_stat: str = ""  # The last step's, which the next one cannot use.
    helped: list[str] = Field(default_factory=list)  # What has backed a step, as `kind:id`.
    kept: bool = False  # One of `passed` was won in the last try.
    away: bool = False  # Left; the same opening waits.
    foe_left: int = 100  # Once its fight is over: the percent of its full HP the foe had, rounded up.

    @property
    def won_now(self) -> int:
        """The steps passed in this try."""
        return self.passed - int(self.kept)


class TrialNews(BaseModel):
    """The player left or yielded between two scenes: the scene of this turn tells it."""

    what: Literal["left", "yielded"]
    turn: int


class HeldTalent(BaseModel):
    """One of the character's Talents and what it keeps outside a fight (D-256)."""

    id: str
    name: str | None = None  # The player's own name for it (A11).
    facets: list[int] = Field(default_factory=list)  # Tiers whose growth step it gained (A10).
    ways: list[int] = Field(default_factory=list)  # Which of its two ways to grow it took, 1 or 2 (D-256).
    spent_on: int | None = None  # The day one with `every_days` was last used (D-207).
    silent_until: int | None = None  # The day it works again, once silent (D-207).
    cured_on: int | None = None  # The day a `cure` last cured an Injury (D-197).
    used_day: int = 0  # The day an `innate` gift or a `toll` was last used (D-079, D-197).
    used: int = 0  # Its uses that day.
    kept: dict[str, Any] = Field(default_factory=dict)  # What it carries into the next fight (D-257).
    start: bool = (
        False  # It was the Talent until a unique one took its place, so no level brought it (D-261).
    )
    gift: str | None = None  # The gift a Legendary has, by its affinity and place: `flame1` (D-261).
    formula_until: int = 0
    gift_on: int | None = None  # The day a gift from the character's mix was last used.

    def used_on(self, day: int) -> int:
        return self.used if self.used_day == day else 0

    def use_today(self, day: int) -> None:
        self.used, self.used_day = self.used_on(day) + 1, day


class Small(BaseModel):
    """A small thing of a scene that a later one may bring back (MF21.S5)."""

    turn: int
    what: str


MOST_SMALL = 6


class GameState(BaseModel):
    created: bool = False
    permadeath: bool | None = None  # The run's own settings (ENG-14); None follows the config.
    violence: str | None = None
    name: str = ""
    people: str = ""
    origin: str = ""
    age: int = 0
    flaw: str = ""
    debt: str = ""
    stats: dict[str, int] = Field(default_factory=dict)
    level: int = 0
    xp: int = 0
    renown: int = 0  # The Unwritten's steps in place of levels (D-119).
    renown_tier: int = 0  # The Unwritten's tier, raised only by Crossings (D-119).
    class_from: int | None = None  # The level at which a late awakening took its class (D-119).
    class_id: str | None = None
    profession: str | None = None
    profession_level: int = 0  # 1 on choosing a profession; levels separately to 70 (D-121).
    profession_xp: int = 0  # Toward the next profession level.
    free_points: int = 0
    affinities: dict[str, int] = Field(
        default_factory=dict
    )  # Ranks; on the affinity ruleset, awake ones only.
    ruleset: Literal["classes", "affinity"] = "classes"  # Chosen at creation (MA.S1, D-136).
    fated: bool = False  # Chosen at creation: better odds at the rite and for Talents (MF3.S1, D-206).
    affinity_values: dict[str, int] = Field(default_factory=dict)  # Affinity ruleset, 0 to 100.
    affinity_start: dict[str, int] = Field(default_factory=dict)  # The rite's values; aptitude reads them.
    affinity_tenths: dict[str, int] = Field(default_factory=dict)  # Growth below one point (MA.S2).
    affinity_grown: dict[str, int] = Field(default_factory=dict)  # Tenths grown today by use and rifts.
    affinity_day: int = 0  # The day `affinity_grown` counts.
    mix: dict[str, int] = Field(default_factory=dict)  # The awake values the mix's name was set from (D-215).
    teachers: dict[str, list[str]] = Field(default_factory=dict)  # NPC id to the skill ids they teach.
    known_weaves: list[KnownWeave] = Field(default_factory=list)  # Weaves cast, oldest first (MA.S4).
    skills: dict[str, int] = Field(default_factory=dict)
    skill_rarity: dict[str, str] = Field(default_factory=dict)
    skill_offers: list[list[str]] = Field(default_factory=list)
    rest_offers: list[list[str]] = Field(default_factory=list)  # Those of them a full rest made (D-232).
    deed_offers: list[list[str]] = Field(default_factory=list)  # And those that big deeds paid (D-256).
    big_deeds: int = 0  # Done toward the next of those (`engine/big_deeds.py`).
    old_feats: bool = False  # Begun when levels brought Talents, and not told of feats yet (D-261).
    feats_from: int = 0  # `steps` when it was told: up to there the older levels count.
    old_deeds: bool = False  # Begun when levels still gave skills, and not told yet.
    tasks: list[Task] = Field(default_factory=list)  # The Ledger's small ones (`engine/tasks.py`).
    tasks_begun: bool = False
    task_swaps: int = 0
    task_gone: str | None = None  # The last one done or swapped.
    been: list[str] = Field(default_factory=lambda: [START_SHRINE])  # The places reached, and home.
    first_declined: list[str] = Field(default_factory=list)  # Affinities whose one starting pick was.
    shards: list[Shard] = Field(default_factory=list)
    shard_offer: ShardOffer | None = None  # Fused skill fragments waiting for a pick (D-123).
    titles: list[str] = Field(default_factory=list)
    deeds: Deeds = Field(default_factory=Deeds)
    injuries: list[Injury] = Field(default_factory=list)
    needs_evolution: bool = False
    trial_recovery: bool = False
    # A Trial played in steps (MF8.S10, D-233); all four absent from older saves.
    trial: TrialRun | None = None
    trial_kept: bool = False  # A Setback's passed step, for the next try only.
    trial_witness: Witness | None = None
    trial_news: TrialNews | None = None
    oaths: list[str] = Field(default_factory=list)
    oath_levels: dict[str, str] = Field(default_factory=dict)  # Oath id to sworn, favoured or chosen (D-059).
    main_oath: str | None = None  # The first Oath sworn; only it rises past Sworn.
    awakened: bool = False  # The Ledger opened at creation (D-059); old saves opened it with the Dual Offer.
    noticed: list[str] = Field(default_factory=list)  # Gods that have noticed the character.
    offered_on: dict[str, int] = Field(default_factory=dict)  # Open Oath offers: Oath id to the day made.
    refused_on: dict[str, int] = Field(
        default_factory=dict
    )  # God id to the day its offer was refused or lapsed.
    sworn_day: dict[str, int] = Field(default_factory=dict)  # Oath id to the day it was sworn.
    tested_on: dict[str, int] = Field(default_factory=dict)  # Oath id to the day its last test hook came.
    breached: list[str] = Field(default_factory=list)  # Oaths whose gifts are suspended until atoned.
    clash: list[str] | None = None  # Two sworn Oaths in an open clash; the player keeps one (M4.S5).
    clash_situation: str | None = None  # The narrator's line on why they clash.
    boon_choice: str | None = None  # weapon or shield: Kaul's forged boon.
    rerolls_on: dict[int, int] = Field(default_factory=dict)  # Day to Fair Wager rerolls used that day.
    trial_after: int | None = None  # No Chosen Trial may be sent before this day (a failed or lapsed one).
    tracked_on: int | None = None  # The day a tracked fight last started; one a day (A10).
    standing: dict[str, int] = Field(default_factory=dict)
    coin: int = 0  # Whole silver.
    coin_cp: int = 0  # Copper beyond the silver, 0 to 99 (100 cp = 1 sp, D-150).
    finishes: dict[str, list[equipment.Finish]] = Field(default_factory=dict)
    inventory: dict[str, int] = Field(default_factory=dict)  # Item id to count.
    conjured: str | None = None  # The shape of the weapon a skill made, until something ends it (D-306),
    conjured_by: str | None = None  # and the skill. None on a save from before it was kept.
    edge_attacks: int = 0  # How many more weapon attacks the edge on the weapon in hand lasts,
    edge_by: str | None = None  # and the skill that put it there.
    other_hand: str | None = (
        None  # What a skill made for the other hand: a shield or a second weapon (D-319).
    )
    loose: weapon_magic.Loose | None = None  # The weapon that left the hand, until it is back (D-316).
    equipped: dict[str, str] = Field(default_factory=dict)  # Slot (weapon, armour) to item id.
    own_names: dict[str, str] = Field(default_factory=dict)  # Item id to its one named copy (D-238).
    gear_step: int | None = None  # The level (or Renown step) of the last gear step (D-230); None: none yet.
    gear_came: dict[int, str] = Field(default_factory=dict)  # Level to `find` or `part`, as it came (D-265).
    came: dict[str, list[Came]] = Field(default_factory=dict)  # Item id to how the first and last came.
    weapons: dict[str, WeaponHistory] = Field(default_factory=dict)  # Item id to its history (D-265).
    moves: list[clever_moves.Move] = Field(default_factory=list)  # Clever ones, newest first (D-265).
    wounds: int = 0
    downed: bool = False
    opening_gods: list[str] = Field(default_factory=list)
    offers: list[str] = Field(default_factory=list)
    flags: dict[str, bool | int] = Field(default_factory=dict)
    hooks: list[Hook] = Field(default_factory=list)
    rumours: list[str] = Field(default_factory=list)
    suggested: list[Action] = Field(default_factory=list)
    dangers_told: dict[str, int] = Field(default_factory=dict)  # Losing fights, by day (D-323).
    odds_shown: list[int] = Field(default_factory=list)  # The `suggested` the scene gave odds for (D-188).
    odds_seen: dict[int, int] = Field(default_factory=dict)  # Their chances then, for the engine (D-240).
    mods_seen: dict[int, list[tuple[str, int]]] = Field(
        default_factory=dict
    )  # Their modifiers, by part (D-259).
    # The way back (`engine/wayback.py`, D-225): the menus in a row that led to a thread nobody took, and the
    # threads that rest, each with the region that wakes it ("" for a clock, which wakes when it moves).
    way_shown: dict[str, int] = Field(default_factory=dict)
    way_rests: dict[str, str] = Field(default_factory=dict)
    checks_made: int = 0
    minutes: int = 0
    clocks: dict[str, int] = Field(default_factory=dict)
    clocks_engaged: dict[str, int] = Field(default_factory=dict)
    clocks_story_advanced: dict[str, int] = Field(default_factory=dict)  # Clock id to the counted day.
    clocks_filled: dict[str, int] = Field(default_factory=dict)  # Clock id to the day it filled (M4.S4).
    beats: dict[str, str] = Field(default_factory=dict)  # Beat id to its outcome (M2d).
    beats_due: dict[str, int] = Field(default_factory=dict)  # Arc beat id to the day it came due (M4.S2).
    beat_ways: dict[str, str] = Field(default_factory=dict)  # Arc beat id to the way it was done (M4.S6).
    story: StoryRun | None = None  # The written story under way (D-236); all four absent from older saves.
    story_apart: StoryRun | None = None  # A woven story between two of its meetings (D-263).
    story_near: StoryNear | None = None
    story_offer: StoryOffer | None = None
    story_quit: str | None = None  # The player is done with it, and could not be asked yet (MF11.S12).
    story_waited: dict[str, int] = Field(default_factory=dict)  # Story id to turns near before it passed.
    story_first: dict[str, int] = Field(default_factory=dict)  # Story id to the turn it first came near.
    stories: dict[str, StoryPast] = Field(default_factory=dict)
    # Place id to what ended stories changed there for good, oldest first, as `<story>.<ending>` (MF11.S3).
    place_changes: dict[str, list[str]] = Field(default_factory=dict)
    fight: Fight | None = None
    mana_spent: int = 0
    stamina_spent: int = 0
    cooldowns: dict[str, int] = Field(default_factory=dict)
    last_breath: int = 0
    reckonings: int = 0
    dead: bool = False
    attunement: str | None = None
    npcs: list[Npc] = Field(default_factory=list)
    companion: Companion | None = None  # MF.S6; absent from older saves.
    companion_offer: CompanionOffer | None = None
    beast: Beast | None = None  # MF.S6c; all four absent from older saves.
    beast_offer: BeastOffer | None = None
    beast_refused_day: int | None = None  # The day the last offer was turned down or lapsed.
    beast_lost_day: int | None = None
    vows: list[Vow] = Field(default_factory=list)  # Open ones (MF.S9); all four absent from older saves.
    vow_offer: Vow | None = None  # Weighed by the engine, and waiting for the player's yes.
    vows_made: int = 0
    vow_shut: list[int] = Field(default_factory=list)  # `steps` when each broken vow shut its place.
    vows_kept: list[KeptVow] = Field(default_factory=list)
    rival_god: str | None = None  # The god whose eye the rival caught at the first Oath (M3.5 item 4).
    rival_class: str | None = None  # Set when the engine introduces the rival (D-124).
    rival_affinities: list[str] = Field(default_factory=list)  # In its place on the affinity rules (D-293).
    rival_rumour_day: int | None = None  # The day of the last rumour of the rival (D-124).
    rival_rumours: int = 0  # Rumours of the rival so far; picks the next template in turn.
    locations: list[Location] = Field(default_factory=list)
    short_rests: int = 0  # Short rests since the last full rest (G-15).
    keepsakes: list[str] = Field(default_factory=list)  # The Origin kit's story items (G-25).
    tricks_told: bool = False  # The player has been told, once, that a fight takes tricks (D-254).
    last_cast: LastCast | None = None  # Absent from older saves.
    pressed: int = 0  # Scenes in a row that ended in danger outside a fight (`engine/quiet.py`, D-266).
    fought: int | None = None  # The turn the last fight ended in (MF11.S17); None in older saves.
    pointed: list[str] = Field(default_factory=list)  # What the Ledger pointed at (`pointers.py`, D-266).
    teachers_unsaid: int = 0  # Scenes in a town where nobody spoke of its teachers yet (D-266).
    hour_told: HourTold | None = None  # Absent from older saves (D-266).
    woke_at: int | None = None  # The calendar at the last Reckoning, until a scene tells an hour (D-266).
    reached: list[Reached] = Field(default_factory=list)  # The last places reached, oldest first (D-266).
    # What a run of scenes is missing (`engine/pace.py`, MF21.S5); these nine are absent from older saves.
    fall_waits: bool = False  # The morning at the mill goes on, and the Sunken Stair has not given way.
    no_roll: int = 0  # Scenes in a row outside fights with no roll,
    no_time: int = 0  # and with no time recorded.
    gains_untold: list[str] = Field(default_factory=list)
    scene_need: str = ""  # What is still undone in this place, by the narrator's word (D-290),
    asides: int = 0  # and the scenes in a row that went to something else.
    placed: list[str] = Field(default_factory=list)  # Where things are here, as scenes told it.
    spot: str = ""  # Where within it the character stands, by the narrator's word (D-318).
    # Days away (`engine/day_away.py`, D-321); these four are absent from older saves.
    days_away: int = 0  # Days of rest or away, each with its own shape,
    came_up: list[str] = Field(default_factory=list)  # and what they brought, the latest last.
    lapsed: list[str] = Field(default_factory=list)  # What ran out with no scene telling it.
    strangers: list[str] = Field(default_factory=list)  # Named in a scene, latest last; some now have a card.
    small: list[Small] = Field(default_factory=list)  # Small things that may come back, oldest first.
    given: list[Given] = Field(default_factory=list)  # Things the story handed over, oldest first (D-242).
    moment: Moment | None = None  # How the last turn that told one ended; absent from older saves (D-242).
    region: str = START_REGION  # Where the character is; its Tier cap binds introduce_npc (G-40).
    place: str | None = None  # The known place the character last travelled to.
    last_shrine: str = START_SHRINE  # Where a Reckoning returns the character (G-45).
    rift: RiftRun | None = None  # Inside a rift (D-116).
    closed_rifts: list[str] = Field(default_factory=list)  # Rifts whose core is destroyed (D-118).
    rift_cleared: dict[str, dict[int, int]] = Field(default_factory=dict)  # Rift to floor to the day cleared.
    boards: dict[str, Board] = Field(default_factory=dict)  # Region id to its towns' board (MF.S4).
    jobs: list[Job] = Field(default_factory=list)  # Jobs held.
    left_fight: LeftFight | None = None  # Absent from older saves (MF16.S10c).
    home: Home | None = None  # The one home owned (MF.S8, D-176).
    rested: bool = False  # Slept at home: the next check outside a fight gets its bonus.
    housemate_offer: HousemateOffer | None = None
    week: Week | None = None  # MF.S10; absent from older saves.
    jobs_made: int = 0  # Jobs ever posted; numbers the next one.
    last_job: str | None = None  # The template of the last job closed: never the next one posted.
    small_rifts: list[SmallRift] = Field(default_factory=list)  # Open ones.
    rifts_opened: int = 0
    next_rift_day: int = 0  # No small rift opens before this day.
    rift_fed: int | None = None  # The counted day a small rift left alone last fed its clock.
    skill_progress: dict[str, int] = Field(default_factory=dict)  # Training points toward a next rank (G-27).
    persuaded_on: dict[str, int] = Field(default_factory=dict)  # NPC id to the day last persuaded (magic S5).
    mends_on: dict[str, int] = Field(
        default_factory=dict
    )  # Skill id to the day it last mended outside fights.
    lasting: dict[str, Lasting] = Field(default_factory=dict)  # By purpose (MP.S3); absent from older saves.
    lasting_used: list[str] = Field(default_factory=list)  # Skills cast for one since the last rest or day.
    people_offer: list[str] | None = None  # A Human's extra starting pick, once it has been offered (D-309).
    style_offered: list[str] = Field(default_factory=list)  # Affinities whose one offer is made (MP.S3).
    own_carried: list[str] = Field(default_factory=list)  # The paths the player chose to carry (MP3.S2).
    own_swap: bool = False  # A full rest has just ended and they may choose again.
    rest_over: bool = False  # No fight and no new day since the last full rest (D-320).
    own_kept: str | None = None  # The path a Carry Over Talent keeps a step of, to the next fight (MP3.S13).
    own_early: str = ""  # A Spend Early Talent: `armed` for the next check, then `spent` until a fight.
    rare_known: list[str] = Field(default_factory=list)  # Epic and Legendary abilities found (MF4, D-208).
    rare_ready: list[str] = Field(default_factory=list)  # Those ready, the longest ready first.
    rare_offer: list[str] = Field(default_factory=list)  # An open choice of one.
    rare_passed: dict[str, int] = Field(default_factory=dict)  # Id to the turn it was not picked (D-266).
    rare_deeds: list[str] = Field(default_factory=list)  # Epics whose own deed is done (MF4.S5).
    rare_waiting: list[str] = Field(default_factory=list)  # Earned by deed or hunt, not offered yet.
    hunt: Hunt | None = None
    hunted: list[str] = Field(default_factory=list)  # Legendaries whose hunt has ended, the last one last.
    hunt_ended: int | None = None  # The turn the last hunt ended.
    rare_swap: bool = False  # A full rest has just ended and the player may change which are ready.
    rare_spent: dict[str, int] = Field(default_factory=dict)  # Id to the day it was last used.
    rare_uses: dict[str, int] = Field(default_factory=dict)  # Id to its uses since the last full rest.
    rare_notes: dict[str, dict[str, Any]] = Field(default_factory=dict)  # Id to what it keeps of its own.
    skill_notes: dict[str, dict[str, Any]] = Field(default_factory=dict)  # The same for a skill (MF7).
    changes_known: list[str] = Field(default_factory=list)  # Changed skills told of, or learned so (MF7).
    meals: int = 0  # Foes eaten since the last full rest, for Beast's second path (MP3.S6).
    strains: dict[str, int] = Field(default_factory=dict)  # Backlash strain per stat, until a full rest (S4).
    old_prices: bool = False  # Begun before every price doubled, and not told of it yet (`engine/prices.py`).
    old_bars: bool = False  # Begun before levels took more XP, and not told yet (`engine/level_pace.py`).
    exhausted: bool = False  # Backlash: no pool regen in fight exchanges until a full rest (magic S4).
    skill_uses: dict[str, int] = Field(default_factory=dict)  # "affinity:form" to clean uses (magic S6).
    skill_clean_uses: dict[str, int] = Field(default_factory=dict)  # Skill id to its own clean uses (S5).
    # Skill id to the steps its numbers have gone up: Insight (S5, D-104), and Stronger since D-258.
    insight: dict[str, int] = Field(default_factory=dict)
    skill_growth: dict[str, GrownSkill] = Field(default_factory=dict)  # By skill id (MF18.S7b, D-258).
    skill_deeds: dict[str, dict[str, int]] = Field(default_factory=dict)  # Skill to way to times done.
    growth_offer: GrowthOffer | None = None
    way_asks: list[dict[str, str]] = Field(default_factory=list)  # What ways still have to ask (MF18.S7e).
    evolution_picks: list[str] = Field(default_factory=list)  # The skills picked to evolve (MF23.S6, D-327).
    skill_evolutions: list[EvolvedSkill] = Field(default_factory=list)
    old_growth: bool = False  # Begun before skills grew this way, and not told of it yet.
    counted_day: int = 0  # The day of `counted_today`: a skill's uses outside fights that counted.
    counted_today: dict[str, int] = Field(default_factory=dict)
    spared: list[Spared] = Field(default_factory=list)  # Who still owes an answer (Stop Short).
    all_day: AllDay | None = None  # The one skill made to last until a full rest (Last All Day).
    used_outside: dict[str, UsedOutside] = Field(default_factory=dict)  # Skill to its last use there.
    specialities: dict[str, int] = Field(
        default_factory=dict
    )  # Everyday speciality id to its rank (S6, D-105).
    discovered_tiers: list[int] = Field(default_factory=list)  # Tiers whose one discovery offer is made.
    discovery_offer: str | None = None  # The skill on offer, until taken or declined.
    invented: dict[str, Skill] = Field(default_factory=dict)  # Skills made in play, whole (S7, D-107).
    invented_turns: dict[str, int] = Field(default_factory=dict)  # Skill id to the turn it was invented in.
    invented_declined: list[str] = Field(default_factory=list)  # Invented skills the player declined.
    branch: str | None = None  # The Tier 2 sub-affinity picked (magic S7).
    branch_offers: list[str] = Field(default_factory=list)  # An open offer, in A9's order.
    path: str | None = None  # The class path picked at level 5, for life (skills rework S2, D-099).
    path_offers: list[str] = Field(default_factory=list)  # An open path offer, in classes.yaml order.
    talents: list[HeldTalent] = Field(default_factory=list)  # In the order they came (D-256).
    borrowed: HeldTalent | None = None  # The Talent that Borrowed Talent brought, until the next full rest.
    talents_declined: list[str] = Field(
        default_factory=list
    )  # Offered and turned down, in that order (D-257).
    talent_offers: list[str] = Field(default_factory=list)  # An open offer: three Talent ids.
    talent_adds: bool = False  # The open offer is for one more Talent, not for a swap (D-256).
    talent_first: bool = (
        False  # With `talent_adds`: the pick becomes the Talent of a character in play (D-261).
    )
    talent_draw: int = 0  # Which draw rules made the open offer (D-197).
    foe_marks: dict[str, dict[str, int]] = Field(default_factory=dict)  # A foe that ran: its marks (D-257).
    foe_weak: dict[str, list[str]] = Field(default_factory=dict)  # A kind of foe: what it was made weak to.
    talent_swap_done: bool = False  # The one swap offer (D-079) was settled, or the Talent came after it.
    guest: str | None = None  # The affinity visiting a `guest` Talent until the next full rest (D-197).
    guest_skills: list[str] = Field(
        default_factory=list
    )  # Its everyday spells, usable at rank 1, never kept.
    morning_skill: str | None = None  # What a `morning_gift` Talent lends until the next full rest (D-207).
    held_spell: str | None = None  # The spell a `held_spell` Talent has ready (D-197).
    spells_held: int = 0  # How many it has held since the last full rest.
    taken_back: int | None = None  # The last turn a `take_back` Talent undid (D-207).
    sworn_off: str = ""  # What a Swear It Off Talent gave up: guard, mend, flee or an affinity (D-207).
    one_start: bool = False  # Began with one skill for each affinity; towns teach the rest (D-214).
    quick: bool = False  # A quick start: the dice settled all but the name and the first stat (D-242).
    forgotten: list[str] = Field(default_factory=list)  # Skills given up for good (A Skill for a Life).
    truths: list[Truth] = Field(default_factory=list)  # Answers people gave, oldest first (D-207).
    truth_owed: TruthOwed | None = None  # The question one of them asked back.
    half_due: bool | None = None  # Half Right owes two answers; whether the first is the true one (D-216).
    half_truths: list[HalfTruth] = Field(default_factory=list)  # Those it gave, oldest first.
    friend: str | None = None  # The spared foe who joins the next fight (D-207).
    kept_roll: int = 0  # The good roll a `saved_luck` Talent has put away; 0 for none (D-207).
    kept_called: bool = False  # The player has called for it: it decides the next check.
    tied_spell: TiedSpell | None = None  # What a Spell Trigger holds (D-208).
    wish: str | None = None  # The skill a Small Wish lends, until it is used once (D-208).
    world_marks: list[WorldMark] = Field(default_factory=list)  # Chosen weather, wrecks and giants (D-208).
    lesson_offer: list[str] = Field(default_factory=list)  # A `hurt_lesson`'s skills, one to learn (D-207).
    grudges: list[Grudge] = Field(default_factory=list)  # Open ones, two at most (MF.S7).
    grudges_made: int = 0
    settled_people: list[str] = Field(default_factory=list)  # Their names: settling pays once (D-189).
    creatures: dict[str, Creature] = Field(default_factory=dict)  # Creature key to what is known (MF.S3).
    released: list[str] = Field(default_factory=list)  # Secret lore ids the engine released (M3 S4, NAR-02).
    retired: bool = False  # The player ended this story while the character lives (MF.S11); it can be undone.
    wonders: Wonders = Field(default_factory=Wonders)  # The rare skills about people and the world (D-208).
    past: PastCharacter | None = None  # Someone from an earlier game, copied in at creation.
    written_heard: list[str] = Field(default_factory=list)  # Written people word came of, latest last (S6d).
    word_closed_turn: int | None = None  # When the last such word ended, met or not.

    @property
    def talent_ids(self) -> list[str]:
        """The Talents held, in the order they came, and one that is borrowed."""
        return [t.id for t in self.held_talents]

    @property
    def held_talents(self) -> list[HeldTalent]:
        """The character's own Talents, then one that Borrowed Talent brought (D-257)."""
        return [*self.talents, *([self.borrowed] if self.borrowed is not None else [])]

    @property
    def lent_skills(self) -> list[str]:
        """What a Talent lends until the next full rest: a guest's spells (D-197) and a morning's (D-207)."""
        return [*self.guest_skills, *([self.morning_skill] if self.morning_skill else [])]

    @property
    def usable_skills(self) -> dict[str, int]:
        """Every skill the character can use now, with its rank: their own, those a Talent lends and a wished
        one (D-208). What they own, train, trade or lose is `skills`."""
        lent = [*self.lent_skills, *([self.wish] if self.wish else [])]
        found = {**self.skills, **{s: 1 for s in lent if s not in self.skills}}
        kept = self.fight.unique if self.fight is not None else None
        if kept is None:
            return found
        if (called := kept.words.get("memory")) and called not in found:  # For one use (D-261).
            found[called] = 1
        return {s: n for s, n in found.items() if s not in kept.burned}

    @property
    def purse_cp(self) -> int:
        return self.coin * CP_PER_SP + self.coin_cp

    @property
    def mana(self) -> int:
        return self.max_mana - self.mana_spent

    @property
    def stamina(self) -> int:
        return self.max_stamina - self.stamina_spent

    @property
    def day(self) -> int:
        """Whole days since the start of play (ENG-11)."""
        return self.minutes // 1440

    @property
    def unwritten(self) -> bool:
        """Walking the Unwritten path: created as Unwritten (or an old save's refused Dual Offer), with no
        Ledger yet. A later Oath ends it; the flag stays (D-119)."""
        return self.level == 0 and bool(self.flags.get("unwritten_path"))

    @property
    def steps(self) -> int:
        """Levels, or the Unwritten's Renown steps: each adds to the pools alike (D-119)."""
        return self.level or self.renown

    @property
    def tier(self) -> int:
        return tier_at(self.level) if self.level else self.renown_tier

    @property
    def max_hp(self) -> int:
        return HP_PER_VIGOR * self.stats.get("vigor", 0) + HP_PER_STEP * self.steps

    @property
    def max_mana(self) -> int:
        return 2 * self.stats.get("intellect", 0) + 5 * self.steps

    @property
    def max_stamina(self) -> int:
        return 2 * self.stats.get("agility", 0) + 5 * self.steps

    @property
    def hp(self) -> int:
        return self.max_hp - self.wounds

    @property
    def mendable(self) -> int:
        """The wounds healing can take off now."""
        return 0 if self.healing_barred else self.wounds

    @property
    def healing_barred(self) -> bool:
        """Whether nothing heals the character now: in a stance (MP2.S6), or a body of fire (MF7)."""
        if self.fight is None:
            return False
        up = any(e.left > 0 and e.params.get("no_heal") for e in self.fight.self_effects)
        # A body of fire goes out as the character falls, or no one could raise them.
        return up or (self.hp > 0 and self.fight.own.get(UNHEALED, 0) >= self.fight.exchange)

    @property
    def offer_resolved(self) -> bool:
        """True once the Ledger is open: at creation now (D-059), or after an old save's Dual Offer."""
        return self.awakened or bool(self.flags.get("opening.dual_offer_resolved"))

    @property
    def awake_values(self) -> dict[str, int]:
        """The awake affinities' values on the affinity ruleset; none on the class rules."""
        return {a: self.affinity_values[a] for a in self.affinities if a in self.affinity_values}

    @property
    def needs_class(self) -> bool:
        if self.ruleset == "affinity":  # No class on the affinity ruleset (MA.S1).
            return False
        return self.level >= 1 and self.class_id is None

    @property
    def needs_profession(self) -> bool:
        return (self.level >= 1 or self.unwritten) and self.profession is None  # G-16: a trade (D-119).

    @property
    def renown_cap(self) -> int:
        """Renown stops at 10 at Tier 0 and 1, 20 at Tier 2 and so on, until the next Crossing (D-119)."""
        return 10 * max(1, self.renown_tier)

    @property
    def open_debt(self) -> str:
        """The debt the character began with, or empty once the story has settled its hook (D-183)."""
        settled = any(h.resolved and h.description == debt_hook(self.debt) for h in self.hooks)
        return "" if settled else self.debt

    @property
    def story_holds(self) -> bool:
        """Whether a written story is under way and does not rest: nothing else written opens (D-236, R6)."""
        if self.story is None:
            return self.story_closing is not None
        return f"story:{self.story.id}" not in self.way_rests

    def story_run(self, story: str) -> StoryRun | None:
        """The story of this id, if it is running or between two of its meetings (D-263)."""
        return next((r for r in (self.story, self.story_apart) if r is not None and r.id == story), None)

    @property
    def story_closing(self) -> str | None:
        """The story whose last step has closed and whose end no scene has told yet (MF11.S5a)."""
        return next(
            (s for s, p in self.stories.items() if p.result == "ended" and p.ending and not p.paid), None
        )

    @property
    def in_story_rift(self) -> bool:
        """Inside the rift of a loop story (MF11.S9b, D-264)."""
        return self.rift is not None and self.rift.story

    @property
    def nothing_lasts(self) -> bool:
        """In there, and its hours still come again: nothing goes home (D-264)."""
        return self.in_story_rift and self.loop_now is not None and not self.loop_now[1].done

    @property
    def loop_now(self) -> tuple[str, LoopRun] | None:
        """The loop story under way, or whose end no scene has told yet, with where it stands."""
        if self.story is not None:
            return (self.story.id, self.story.loop) if self.story.loop is not None else None
        closing = self.story_closing
        loop = self.stories[closing].loop if closing is not None else None
        return (closing, loop) if closing is not None and loop is not None else None

    @property
    def in_trial(self) -> bool:
        """A Trial is on: opened, and not left."""
        return self.trial is not None and not self.trial.away

    @property
    def in_trial_fight(self) -> bool:
        """The Trial that is on is being fought."""
        return self.in_trial and self.fight is not None and self.fight.trial

    @property
    def bar_step(self) -> int:
        """The level whose cost the XP bar has now; for the Unwritten the Renown step it reaches (D-119)."""
        return self.renown + 1 if self.unwritten else self.level

    @property
    def xp_bar(self) -> int:
        """The XP that the next level or Renown step takes from this character."""
        return plain_xp(self.bar_step) if self.old_bars else xp_to_next(self.bar_step)

    @property
    def trial_ready(self) -> bool:
        """Level 10, 20 and so on with XP full: the next level takes an Ascension Trial. For the Unwritten, a
        Crossing: the first from Renown 1, then at the Renown cap with XP full (D-119)."""
        if self.unwritten:
            if self.renown_tier == 0:
                return self.renown >= 1
            return self.renown >= self.renown_cap and self.xp >= self.xp_bar
        return self.level > 0 and self.level % 10 == 0 and self.xp >= self.xp_bar


def _fold_left_by(foe: Foe, mark: str, by: str | None, was: int, now: int) -> None:
    """Whose mark it is now: the last skill's to put it on or add to it. One of no skill has no entry."""
    if by is not None and now > was:
        foe.left_by[mark] = by
    elif was <= 0 or now <= 0:
        foe.left_by.pop(mark, None)


def _fold_own(fight: Fight, payload: dict[str, Any]) -> None:
    """A path's own number or word, on the fight or on a foe; `to` None takes it off (MP3.S2)."""
    key, to = payload["key"], payload["to"]
    if "foe" in payload:
        foe = next(f for f in fight.foes if f.id == payload["foe"])
        held: dict[str, Any] = foe.own
        _fold_left_by(foe, OWN + key, payload.get("by"), held.get(key, 0), to or 0)
    else:
        held = fight.own_words if isinstance(to, str) or key in fight.own_words else fight.own
    if to is None:
        held.pop(key, None)
    else:
        held[key] = to


def _pass_rare(state: GameState, payload: dict[str, Any]) -> None:
    """The rarer abilities on offer that were not picked. An event from before D-266 has no turn."""
    if "turn" in payload:
        state.rare_passed |= {i: payload["turn"] for i in state.rare_offer if i != payload.get("skill")}


def _fold_unique(state: GameState, payload: dict[str, Any]) -> None:
    """What the unique Talent keeps (D-261): `set` takes the place of the fields it names, `closed` puts the
    turn under way with those before it, `intents` are what foes now show, `rested` skills wait no more."""
    fight = state.fight
    assert fight is not None
    kept = fight.unique or UniqueFight()
    fight.unique = kept.model_validate({**dict(kept), **payload.get("set", {})})
    if payload.get("closed") and fight.unique.now is not None:
        fight.unique.turns.append(fight.unique.now)
        fight.unique.now = None
    for foe in fight.foes:
        foe.intent = payload.get("intents", {}).get(foe.id, foe.intent)
        for key, left in payload.get("own", {}).get(foe.id, {}).items():
            foe.own[key] = left
            if not left:
                del foe.own[key]
    for skill in payload.get("rested", []):
        state.cooldowns.pop(skill, None)


def _fold_casting_end(state: GameState, payload: dict[str, Any]) -> None:
    """A long spell landed or was lost: half its cost may come back, and one that landed starts its wait."""
    assert state.fight is not None
    state.fight.casting = None
    if payload["skill"] not in state.fight.long_used:  # It landed at once, from an ambush.
        state.fight.long_used.append(payload["skill"])
    if payload["refund"] and payload["pool"] == "mana":
        state.mana_spent -= payload["refund"]
    elif payload["refund"] and payload["pool"] == "stamina":  # HP comes back as an `effect_applied`.
        state.stamina_spent -= payload["refund"]
    for skill in payload.get("waits", []):
        state.cooldowns[skill] = max(state.cooldowns.get(skill, 0), payload["cooldown"])


def _fold_form(state: GameState, payload: dict[str, Any]) -> None:
    """A form's lasting marks on the fight: Sense's bonus on its foe, a Wall left standing (magic S1)."""
    fight = state.fight
    assert fight is not None
    if payload["form"] == "sense":
        foe = next(f for f in fight.foes if f.id == payload["foe"])
        foe.sense_bonus = max(foe.sense_bonus, payload["sense_bonus"])
    elif payload["form"] == "wall" and payload.get("standing"):
        fight.wall = payload["standing"]


# The events of a loop story (MF11.S9b, D-264, `engine/story_loop.py`).
_LOOP_EVENTS = (
    *("pass_begun", "pass_counted", "pass_skipped", "pass_last", "pass_over", "passes_done"),
    *("guests_settled", "person_renamed", "story_foes_fell"),
)


def _story_door(state: GameState, story: str, way: Literal["in", "out"]) -> None:
    """The character goes into a loop story's rift, or out of it: who is held there is out of reach
    outside, until its passes are done."""
    run = state.story_run(story)
    loop = run.loop if run is not None else None
    if loop is not None and not loop.done:
        loop.doors.append(way)
    held = way == "out" and not (loop is not None and loop.done and not loop.shut)
    for person in state.npcs:
        if person.kept_in == story:
            person.shut_in = held


def _guest_met(state: GameState, payload: dict[str, Any]) -> None:
    run = state.story_run(payload["kept_in"])
    if run is not None and run.loop is not None and not run.loop.done:
        run.loop.guests[payload["id"]] = payload


def _as_first_met(state: GameState, loop: LoopRun) -> None:
    """Each guest is again as they were introduced, and nothing remembers what was done with them."""
    for guest, card in loop.guests.items():
        at = next((i for i, n in enumerate(state.npcs) if n.id == guest), None)
        if at is None:
            continue
        name = state.npcs[at].name.casefold()
        talks = state.npcs[at].talks
        state.npcs[at] = Npc(**{**card, "shut_in": False, "talks": talks})
        state.persuaded_on.pop(guest, None)
        state.settled_people = [n for n in state.settled_people if n != name]
        state.spared = [s for s in state.spared if s.name.casefold() != name]
        state.wonders.raised = [n for n in state.wonders.raised if n != guest]
        if state.wonders.risen is not None and state.wonders.risen.npc == guest:
            state.wonders.risen = None
        if state.wonders.kin == guest:
            state.wonders.kin = None


def _fold_loop(state: GameState, type_: str, payload: dict[str, Any]) -> None:
    if type_ == "person_renamed":
        person = next(n for n in state.npcs if n.id == payload["id"])
        for card in state.moment.here if state.moment is not None else []:
            if card.name == person.name:
                card.name = payload["name"]
        person.name = payload["name"]
        return
    if type_ == "guests_settled":
        for person in state.npcs:
            if person.id in payload["fates"]:
                person.kept_in, person.shut_in = "", False
                person.gone = person.gone or payload["fates"][person.id] == "lost"
                person.region = payload["region"]
        return
    run = state.story_run(payload["story"]) or state.stories[payload["story"]]
    loop = run.loop
    assert loop is not None
    match type_:
        case "pass_begun":
            loop.n, loop.left, loop.running = payload["n"], payload["left"], True
            loop.found, loop.stuck, loop.warned, loop.skip, loop.felled = False, False, False, "", []
            loop.nudge = payload.get("nudge")
            if loop.nudge is not None:
                loop.nudged.append(loop.nudge)
            if payload.get("door"):
                loop.doors.pop(0)
            if isinstance(run, StoryRun):
                run.moved, run.reached = payload["turn"], True
            _wake(state, payload["story"])
            _as_first_met(state, loop)
        case "pass_counted":
            loop.left, loop.skip = payload["left"], ""
            loop.warned = loop.warned or payload.get("told", False)
        case "pass_skipped":
            loop.skip = payload["to"]
        case "pass_last":
            loop.last, loop.warned = payload["n"], False
        case "pass_over":
            loop.running, loop.skip, loop.stuck = False, "", payload["stuck"]
            if payload.get("door"):
                loop.doors.pop(0)
        case "passes_done":
            loop.done, loop.shut, loop.running, loop.doors = True, payload["shut"], False, []
            for person in state.npcs:
                if person.kept_in == payload["story"] and not loop.shut:
                    person.shut_in = False
        case "story_foes_fell":
            loop.felled += payload["felled"]
            loop.fallen += payload["fallen"]


def settled_before(state: GameState, name: str) -> bool:
    """Whether this person gave in or was talked round in an earlier fight: that pays once (D-189)."""
    return name.strip().casefold() in state.settled_people


def _settled_with(state: GameState, name: str) -> None:
    if not settled_before(state, name):
        state.settled_people.append(name.strip().casefold())


def _answered(state: GameState) -> None:
    """The first open skill offer is settled: something of it was learned, or nothing."""
    offer = state.skill_offers.pop(0)
    if offer in state.rest_offers:
        state.rest_offers.remove(offer)
    if offer in state.deed_offers:
        state.deed_offers.remove(offer)


def _held(state: GameState, payload: dict[str, Any]) -> HeldTalent:
    """The Talent an event is about. An event from when a character held one alone may not name it (D-256)."""
    named = payload.get("talent")
    if named is None and len(state.talents) == 1:
        return state.talents[0]
    found = next((t for t in state.held_talents if t.id == named), None)
    if found is None:
        raise ValueError(f"an event about a Talent the character does not hold: {named}")
    return found


def _turned_down(state: GameState, taken: str | None) -> None:
    """What was on the offer and is not taken, for Borrowed Talent (D-257)."""
    known = dict.fromkeys([*state.talents_declined, *state.talent_offers])
    state.talents_declined = [t for t in known if t != taken]


def _streaks_end(state: GameState) -> None:
    """Any rest ends a `momentum` bonus kept between fights (D-257)."""
    for own in state.talents:
        own.kept.pop("momentum", None)


def _in_fight(state: GameState, payload: dict[str, Any]) -> TalentInFight:
    """What the fight keeps for the Talent an event is about."""
    assert state.fight is not None
    return state.fight.talents.setdefault(_held(state, payload).id, TalentInFight())


def _grow(state: GameState, payload: dict[str, Any]) -> None:
    """A skill has grown the way the player chose, or keeps the Insight it had (D-258)."""
    skill, way = payload["skill"], payload["way"]
    grown = state.skill_growth.setdefault(skill, GrownSkill())
    state.growth_offer = None
    if old := payload.get("old"):
        _trade_way(state, skill, old, way)
        return
    if payload.get("trade"):
        grown.trades -= 1
        if way == STRONGER:  # Kept, and not asked about again (D-325).
            grown.kept += [STRONGER] if payload.get("kept") else []
            return
        grown.ways[grown.ways.index(STRONGER)] = way
        state.insight[skill] -= 1
        if not state.insight[skill]:
            del state.insight[skill]
    else:
        grown.ways.append(way)
        if way == STRONGER:
            state.insight[skill] = state.insight.get(skill, 0) + 1
    grown.mix = payload.get("affinity", grown.mix)
    grown.tied = payload.get("tied", grown.tied)


def _trade_way(state: GameState, skill: str, old: str, way: str) -> None:
    """A way from before D-325 stays for good, or one of the skill's own takes its place, and all that it held
    is gone."""
    grown = state.skill_growth[skill]
    if way == old:
        grown.kept.append(old)
        return
    grown.ways[grown.ways.index(old)] = way
    state.skill_notes.pop(f"{skill}__{old}", None)
    if old == STRONGER:
        state.insight[skill] -= 1
        if not state.insight[skill]:
            del state.insight[skill]
    elif old == "mix":
        grown.mix = None
    elif old == "tie_two_skills":
        grown.tied = None
    elif old == "rewrite_it":
        grown.rewritten = None
    state.way_asks = [a for a in state.way_asks if a["skill"] != skill]


def _fight_deeds(state: GameState, fight: Fight) -> None:
    """What a skill did in the fight as a whole, now that it is over (D-258): it was used where a foe was
    talked to as well, and beside a skill of another affinity."""
    for skill, mine in fight.clean_skills.items():
        others = {a for s, of in fight.clean_skills.items() if s != skill for a in of}
        for way, done in (("spare", fight.talked), ("mix", bool(mine) and not others <= set(mine))):
            if done:
                deeds = state.skill_deeds.setdefault(skill, {})
                deeds[way] = deeds.get(way, 0) + 1


def apply_event(state: GameState, type_: str, payload: dict[str, Any]) -> None:
    """Apply one resolved event in place. An unknown event is an error, never a silent skip (GAME-05)."""
    match type_:
        case "opening_gods_drawn":
            state.opening_gods = list(payload["gods"])
        case "character_created":
            state.created = True
            for key in ("name", "people", "origin", "age", "flaw", "debt", "coin"):
                setattr(state, key, payload[key])
            state.stats = dict(payload["stats"])
            state.affinities = dict(payload["affinities"])
            state.skills = dict(payload["skills"])
            state.standing = dict(payload["standing"])
            state.keepsakes = list(payload.get("keepsakes", []))
            state.ruleset = payload.get("ruleset", "classes")
            state.fated = payload.get("fated", False)
            state.one_start = payload.get("one_start", False)
            state.quick = payload.get("quick", False)
            state.old_prices = "prices" not in payload
            state.old_bars = "bars" not in payload
            state.old_growth = "growth" not in payload
            state.old_feats = "feats" not in payload
            state.old_deeds = state.ruleset == "affinity" and "deeds" not in payload
        case "settings_set":  # Any key may be missing (ENG-14). A `voice` in an older save does nothing.
            state.permadeath = payload.get("permadeath", state.permadeath)
            state.violence = payload.get("violence", state.violence)
        case "affinity_values_set":  # The rite (MA.S1): hidden values live only here and in state.
            state.affinity_values = dict(payload["values"])
            state.affinity_start = dict(payload["start"])
        case "affinity_woke":
            state.affinities[payload["affinity"]] = payload["rank"]
            state.mix = state.awake_values
        case "affinity_value_changed":  # MA.S2: the engine computed the rank (null while hidden).
            name = payload["affinity"]
            state.affinity_values[name] = payload["value"]
            state.affinity_tenths[name] = payload["tenths"]
            if payload["rank"] is not None:
                state.affinities[name] = payload["rank"]
            if payload["day"] != state.affinity_day:
                state.affinity_grown, state.affinity_day = {}, payload["day"]
            state.affinity_grown[name] = payload["grown"]
        case "teacher_named":
            state.teachers[payload["npc"]] = list(payload["skills"])
        case "weave_cast":  # MA.S4: in a fight the move's skill carries the changes until it resolves.
            if state.fight is not None:
                state.fight.weave_skill, state.fight.weave = payload["skill"], list(payload["effects"])
            known = KnownWeave(skill=payload["skill"], effects=sorted(payload["effects"]))
            kept = [w for w in state.known_weaves if w != known]
            state.known_weaves = [*kept[max(0, len(kept) - MAX_KNOWN_WEAVES + 1) :], known]
        case "awakened":
            state.awakened = True
            state.level = max(state.level, payload["level"])
            state.trial = state.trial_witness = None  # People judge a Crossing, and never a Trial.
            state.trial_kept = False
            if "from_renown" in payload:  # A later Oath ended the Unwritten path (D-119).
                state.class_from = state.level
        case "renown_gained":
            state.xp -= payload["xp_spent"]
            state.renown = payload["renown"]
            state.free_points += payload["free_points"]
        case "crossed":
            state.renown_tier = payload["tier"]
        case "oath_offered":
            if "day" in payload:  # Offered on notice (D-059); open until sworn, refused or lapsed.
                state.offered_on[payload["oath"]] = payload["day"]
            else:  # An old save's Dual Offer.
                state.offers.append(payload["oath"])
        case "god_noticed":
            state.noticed.append(payload["god"])
        case "oath_refused":
            state.offered_on.pop(payload["oath"], None)
            state.refused_on[payload["god"]] = state.day
        case "oath_sworn":
            oath = payload["oath"]
            state.oaths.append(oath)
            state.oath_levels[oath] = payload.get("oath_level", "sworn")
            state.offered_on.pop(oath, None)
            state.sworn_day[oath] = state.day
            if "choice" in payload:
                state.boon_choice = payload["choice"]
            if payload.get("main", state.main_oath is None):
                state.main_oath = oath
            if "affinity" in payload:  # Only an old save's Dual Offer Oath gives a rank and a level.
                state.affinities[payload["affinity"]] = payload["affinity_rank"]
            if "level" in payload:
                state.level = max(state.level, payload["level"])
        case "oath_level_raised":
            state.oath_levels[payload["oath"]] = payload["oath_level"]
        case "intents_foreseen" | "intents_scouted" | "intents_seen" | "intents_set":
            assert state.fight is not None
            if type_ == "intents_foreseen":  # Scouting leaves the Omens unspent (MP.S3).
                state.fight.foreseen = True
            next(f for f in state.fight.foes if f.id == payload["foe"]).intent_queue = list(
                payload["intents"]
            )
        case "gift_gained" | "burden_tested":
            pass  # Ledger lines; gifts are derived from the Oath's level (D-059).
        case "oath_conflict_raised":
            state.clash = list(payload["oaths"])
            state.clash_situation = payload["situation"]
        case "oath_conflict_resolved":
            state.clash = None
            state.clash_situation = None
        case "oath_breached":
            state.breached.append(payload["oath"])
        case "oath_restored":
            state.breached.remove(payload["oath"])
        case "class_chosen":
            state.class_id = payload["class_id"]
        case "profession_chosen":
            state.profession = payload["profession"]
            state.profession_level = max(state.profession_level, 1)
        case "profession_xp_gained":
            state.profession_xp += payload["amount"]
        case "profession_levelled":
            state.profession_xp -= payload["cost"]
            state.profession_level = payload["level"]
        case "crafted" | "gathered":
            pass  # A heading for the Ledger; the items follow as their own events.
        case "stat_point_allocated":
            state.stats[payload["stat"]] += 1
            state.free_points -= 1
        case "check_resolved":
            state.checks_made += 1
            state.no_roll = state.no_roll if payload.get("automatic") else 0
            if payload.get("put_away"):  # Saved Luck (D-207): the check failed, and its roll waits.
                state.kept_roll = payload["roll"]
            if payload.get("kept_used"):
                state.kept_roll, state.kept_called = 0, False
            if state.own_early == "armed" and state.fight is None:
                state.own_early = "spent"
        case "check_rerolled":
            if payload["outcome"] != "failure":
                state.half_due = None
            if payload.get("toll"):  # Pay the Toll, not an Oath's reroll (D-197).
                _held(state, payload).use_today(state.day)
            elif not (
                payload.get("way") or payload.get("late")
            ):  # Their own events count these (D-207, D-257).
                state.rerolls_on[state.day] = state.rerolls_on.get(state.day, 0) + 1
        case "guest_arrived":
            state.guest, state.guest_skills = payload["affinity"], list(payload["skills"])
        case "skill_lent":  # Morning Gift (D-207): one skill, until the next full rest.
            state.morning_skill = payload["skill"]
        case "turn_began":  # Where a turn a `take_back` Talent may undo begins; not state itself.
            pass
        case "turn_taken_back":  # `legend_back.live` has left the turn out; this counts the use.
            _held(state, payload).spent_on, state.taken_back = payload["day"], payload["turn"]
        case "talent_cured":  # Someone else, or a poison or an illness (D-257); an Injury is `injury_cured`.
            _held(state, payload).cured_on = state.day
            for person in state.npcs:
                if person.id == payload.get("npc"):
                    person.ailments = []
        case "toll_paid":  # For the companion's miss (D-257); one for a check rides `check_rerolled`.
            _held(state, payload).use_today(state.day)
        case "talent_spent":
            _held(state, payload).spent_on = state.day
        case "talent_marked":  # What a Legendary Talent keeps during a fight (D-207).
            assert state.fight is not None
            marks = state.fight.talent_marks | payload["set"]
            state.fight.talent_marks = {k: n for k, n in marks.items() if n}
        case "spell_tied":
            state.tied_spell = TiedSpell(**payload["tied"]) if payload["tied"] else None
        case "wish_made":
            state.wish = payload["skill"]
        case "world_marked":
            mark = WorldMark(**payload["mark"])
            old_marks = [m for m in state.world_marks if m.until is None or state.day < m.until]
            if mark.kind == "weather":
                old_marks = [m for m in old_marks if (m.kind, m.region) != ("weather", mark.region)]
            state.world_marks = [*old_marks, mark]
        case "waits_shortened":  # Skip Ahead (MF15.S9): every other skill's wait.
            but, off = payload["but"], payload["turns"]
            fewer = {k: n if k == but else n - off for k, n in state.cooldowns.items()}
            state.cooldowns = {k: n for k, n in fewer.items() if n > 0}
        case "skill_forgotten":  # A Skill for a Life (D-207).
            _in_fight(state, payload).uses += 1
            state.wounds -= payload["heal"]
            state.skills.pop(payload["skill"])
            state.cooldowns.pop(payload["skill"], None)
            state.forgotten.append(payload["skill"])
            state.way_asks = [a for a in state.way_asks if a["skill"] != payload["skill"]]
            if state.growth_offer is not None and state.growth_offer.skill == payload["skill"]:
                state.growth_offer = None
            if payload["skill"] in state.evolution_picks:
                state.evolution_picks.remove(payload["skill"])
        case "sworn_off":
            state.sworn_off = payload["to"]
        case "luck_called":
            state.kept_called = payload["on"]
        case "way_found" | "mastery_called":
            pass  # Ledger lines; what came of it has events of its own (D-207).
        case "hurt_noted":
            assert state.fight is not None
            state.fight.hurt_by += payload["affinities"]
        case "lesson_offered":
            state.lesson_offer = list(payload["options"])
        case "lesson_declined":
            state.lesson_offer = []
        case "talent_silenced":
            _held(state, payload).silent_until = payload["until"]
        case "spell_held":
            state.held_spell = payload["skill"]
            state.spells_held += 1
        case "deal_struck":
            pass  # A heading for the Ledger; its two threads are events of their own (D-207).
        case "truth_told":
            if payload["answer"]:
                state.truths.append(Truth(**{k: payload[k] for k in ("npc", "name", "question", "answer")}))
            if payload.get("spared"):
                state.spared = [s for s in state.spared if s.name != payload["name"]]
            if payload["asks"]:
                state.truth_owed = TruthOwed(
                    name=payload["name"], question=payload["asks"], turn=payload["turn"]
                )
        case "half_right_due":
            state.half_due = payload["true_first"]
        case "half_truth_told":
            pair = (payload["first"], payload["second"])
            true, false = pair if payload["true_first"] else pair[::-1]
            state.half_truths.append(HalfTruth(true=true, false=false))
            state.half_due = None
        case "room_won" | "contact_called" | "animal_sent":
            pass  # Ledger lines; what came of them has events of its own (D-216).
        case "truth_closed":
            state.truth_owed = None
        case "friend_made":
            state.friend = payload["name"]
        case "friend_lost":
            state.friend = None
        case "friend_joined":
            assert state.fight is not None
            state.fight.friend, state.fight.friend_blows = payload["name"], payload["blows"]
            state.friend = None
        case "friend_took":
            assert state.fight is not None
            state.fight.friend_blows -= 1
        case "hold_ready":
            state.spells_held = 0
        case "effect_applied":
            if payload["kind"] == "damage":
                state.wounds += payload["amount"]
                if state.fight is not None:
                    state.fight.lost_now += payload["amount"]
            else:
                state.wounds -= payload["amount"]
                state.downed = False
                if payload.get("fight_aid") and state.fight is not None:
                    state.fight.aids += 1
                state.last_breath = 0
                if payload["source"] == "rest":
                    state.trial_recovery = False
                    state.mana_spent = state.stamina_spent = 0
                    state.cooldowns = {}
                    state.strains = {}
                    state.exhausted = False
        case "skill_offered":
            state.skill_offers.append(list(payload["options"]))
            # An offer saved before D-232 does not say, but at a start no time has passed.
            if payload.get("rest", bool(payload.get("taught")) and state.minutes > 0):
                state.rest_offers.append(list(payload["options"]))
            if payload.get("people"):
                state.people_offer = list(payload["options"])
            if deeds := payload.get("deeds"):
                state.deed_offers.append(list(payload["options"]))
                state.big_deeds -= deeds
        case "big_deed":
            state.big_deeds += 1
        case "tasks_begun":
            state.tasks_begun, state.task_swaps = True, payload["swaps"]
        case "task_dealt":
            state.tasks.append(Task(**payload["task"]))
        case "task_moved":
            next(t for t in state.tasks if t.id == payload["task"]).done = payload["done"]
        case "task_done":
            state.tasks = [t for t in state.tasks if t.id != payload["task"]]
            state.task_swaps += 1
            state.task_gone = payload["task"]
        case "task_swapped":  # In the same place on the page.
            state.tasks = [Task(**payload["task"]) if t.id == payload["from"] else t for t in state.tasks]
            state.task_swaps -= 1
            state.task_gone = payload["from"]
        case "feats_told":
            state.old_feats, state.feats_from = False, payload["steps"]
        case "deeds_told":
            state.old_deeds = False
        case "skill_offers_cleared":
            state.skill_offers, state.rest_offers, state.deed_offers = [], [], []
        case "skill_offer_declined":
            _answered(state)
            if payload["first"] is not None:
                state.first_declined.append(payload["first"])
        case "skill_gained":
            state.skills[payload["skill"]] = payload["rank"]
            state.skill_rarity[payload["skill"]] = payload["rarity"]
            if changed := payload.get("changed"):  # True in saves from before a skill could change twice.
                state.changes_known.append(payload["skill"] if changed is True else changed)
            if payload.get("from_offer"):
                _answered(state)
            if payload.get("lesson"):
                state.lesson_offer = []
            if payload.get("from_discovery"):
                state.discovery_offer = None
            if payload.get("town") and "teachers" not in state.pointed:  # Who had a lesson knows of them.
                state.pointed.append("teachers")
        case "skill_resolved":
            if state.fight is not None:  # A woven move has resolved: the next use of the skill is plain.
                state.fight.weave_skill, state.fight.weave = None, []
            if payload["clean"]:  # Only clean uses count toward a discovery (A6).
                if not payload.get("practice"):  # With no roll, it teaches the skill alone (D-319).
                    key = f"{payload['affinity'] or 'martial'}:{payload['form']}"
                    state.skill_uses[key] = state.skill_uses.get(key, 0) + 1
                skill = payload.get("skill")
                if skill and not payload.get("uncounted"):
                    state.skill_clean_uses[skill] = state.skill_clean_uses.get(skill, 0) + 1
                    if payload.get("outside"):  # At most so many a day (D-258).
                        if state.counted_day != state.day:
                            state.counted_day, state.counted_today = state.day, {}
                        state.counted_today[skill] = state.counted_today.get(skill, 0) + 1
        case "speciality_gained":
            state.specialities[payload["speciality"]] = payload["rank"]
        case "insight_gained":
            state.insight[payload["skill"]] = payload["level"]
        case "growth_told":  # Insight becomes growth (D-258): a level that changed nothing is none.
            state.old_growth = False
            for skill in payload["quiet"]:
                state.insight.pop(skill, None)
            for skill, levels in payload["kept"].items():
                state.skill_growth[skill] = GrownSkill(ways=[STRONGER] * levels, trades=levels)
        case "growth_offered":
            state.growth_offer = GrowthOffer(**payload)
        case "growth_withdrawn":  # Made by older rules, and made again by those of today (D-325).
            state.growth_offer = None
        case "growth_chosen":
            _grow(state, payload)
        case "way_asks":  # An affinity's own way has a question for the player (MF18.S7e).
            ask = {"skill": payload["skill"], "ask": payload["ask"]}
            if ask not in state.way_asks:
                state.way_asks.append(ask)
        case "way_answered":
            state.growth_offer = None
            state.way_asks = [
                a for a in state.way_asks if (a["skill"], a["ask"]) != (payload["skill"], payload["ask"])
            ]
            if payload.get("rewritten"):
                state.skill_growth[payload["skill"]].rewritten = payload["rewritten"]
        case "evolution_picked":  # MF23.S6, D-327.
            state.evolution_picks.append(payload["skill"])
        case "skill_evolved":
            named = {k: payload[k] for k in ("skills", "tier")}
            state.skill_evolutions.append(EvolvedSkill(id=payload["evolution"], **named))
        case "evolution_stat":
            next(e for e in state.skill_evolutions if e.stat is None).stat = payload["stat"]
            state.stats[payload["stat"]] += payload["bonus"]
        case "skill_named":
            state.skill_growth[payload["skill"]].name = payload["name"]
        case "skill_deeds_noted":
            done = state.skill_deeds.setdefault(payload["skill"], {})
            for way, times in payload["did"].items():
                done[way] = done.get(way, 0) + times
            if payload.get("outside"):
                state.used_outside[payload["skill"]] = UsedOutside(day=state.day, place=state.place)
            if state.fight is not None and "of" in payload:
                state.fight.clean_skills[payload["skill"]] = list(payload["of"])
        case "way_used":
            assert state.fight is not None
            state.fight.way_use = WayUse(**payload) if payload else None
        case "foe_talked_to":
            assert state.fight is not None
            state.fight.talked = True
        case "small_block":
            assert state.fight is not None
            state.fight.small_block = {payload["foe"]: payload["percent"]}
        case "foe_spared":
            assert state.fight is not None
            next(f for f in state.fight.foes if f.id == payload["foe"]).spared = True
        case "skill_invented":
            made = Skill(**payload["skill"])
            if "prices" not in payload:  # Made before every price doubled (D-256).
                made = made.model_copy(update={"cost": made.cost * 2})
            state.invented[made.id] = made
            state.invented_turns[made.id] = payload["turn"]
        case "discovery_offered":
            state.discovery_offer = payload["skill"]
            if "tier" in payload:  # An invented skill's offer uses the slot but is not a discovery (S7).
                state.discovered_tiers.append(payload["tier"])
        case "discovery_declined":
            if payload["skill"] in state.invented:
                state.invented_declined.append(payload["skill"])
            state.discovery_offer = None
        case "branch_offered":
            state.branch_offers = list(payload["options"])
        case "branch_chosen":
            state.branch, state.branch_offers = payload["branch"], []
        case "path_offered":
            state.path_offers = list(payload["options"])
        case "path_chosen":
            state.path, state.path_offers = payload["path"], []
        case "affinity_raised":
            state.affinities[payload["affinity"]] = payload["rank"]
        case "shard_gained":
            state.shards.append(Shard(**payload))
        case "shard_offered":
            state.shard_offer = ShardOffer(**payload)
        case "shard_offer_taken":
            state.shard_offer = None
        case "shard_used":
            del state.shards[payload["index"]]
        case "title_earned":
            state.titles.append(payload["title"])
            if payload.get("stat"):
                state.stats[payload["stat"]] += payload["bonus"]
        case "deeds_noted":
            state.deeds = Deeds(**payload)
        case "injury_gained":
            state.injuries.append(Injury(**payload))
            if payload.get("skill"):
                state.skills[payload["skill"]] -= payload["amount"]
            else:
                state.stats[payload["stat"]] -= payload["amount"]
            # `hp_floor`: an Injury never takes the last HP (D-159); absent in older events.
            state.wounds = min(state.wounds, state.max_hp - payload.get("hp_floor", 0))
        case "fight_kept":
            assert state.fight is not None
            state.left_fight = LeftFight(
                fight=own_copy(state.fight),
                cooldowns=dict(state.cooldowns),
                minutes=state.minutes,
                grudges_made=state.grudges_made,
            )
        case "fight_started" if payload.get("back"):
            assert state.left_fight is not None
            sore = {f["id"]: f["sore"] for f in payload["foes"] if f.get("sore") is not None}
            intents = {f["id"]: f["intent"] for f in payload["foes"]}
            open_ = {g.id for g in state.grudges}
            state.fight = state.left_fight.again(intents, sore, open_, bool(payload.get("ally")))
            if payload.get("ally") and state.fight.ally is not None:  # They may have joined for good since.
                state.fight.ally.guest = payload["ally"].get("guest", False)
            state.cooldowns = dict(state.left_fight.cooldowns)
            state.left_fight = None
            state.own_swap = state.rare_swap = state.rest_over = False
        case "fight_started":
            state.fight = Fight(
                foes=[Foe(**f) for f in payload["foes"]],
                ambush=payload.get("ambush", False),
                tracked=payload.get("tracked", False),
                trial=payload.get("trial", False),
                ally=Ally(**payload["ally"]) if payload.get("ally") else None,
                more_allies=[Ally(**row) for row in payload.get("more_allies", ())],
                stays_out=payload.get("stays_out", []),
            )
            _styles_kept(state, state.fight.beside)
            if payload.get("tracked"):
                state.tracked_on = state.day
            state.own_swap = state.rare_swap = state.rest_over = False
        case "grudge_formed":
            state.grudges.append(Grudge(**payload["grudge"]))
            state.grudges_made += 1
        case "grudge_warned":
            grudge = next(g for g in state.grudges if g.id == payload["grudge"])
            for field in ("tier", "threat", "extra_hits", "comes_on", "hook_id"):
                setattr(grudge, field, payload[field])
            grudge.returns += 1
            for npc in state.npcs:  # Their card shows what they have become.
                if grudge.person and npc.name.casefold() == grudge.name.casefold():
                    npc.tier = max(npc.tier, grudge.tier)
        case "grudge_deferred":
            grudge = next(g for g in state.grudges if g.id == payload["grudge"])
            for field in ("cause", "day", "returns_on"):
                setattr(grudge, field, payload[field])
            grudge.comes_on, grudge.hook_id, grudge.refused = None, None, False
        case "grudge_refused":
            next(g for g in state.grudges if g.id == payload["grudge"]).refused = True
        case "grudge_ended":
            state.grudges = [g for g in state.grudges if g.id != payload["grudge"]]
            if payload.get("settled_person"):
                _settled_with(state, payload["name"])
        case "creature_met":
            old = state.creatures.pop(payload["creature"], None)  # Put back last: the latest met.
            state.creatures[payload["creature"]] = Creature(
                name=old.name if old else payload["name"],
                tier=payload["tier"],
                kind=payload["kind"] or (old.kind if old else None),
                affinity=payload["affinity"] or (old.affinity if old else None),
                met=(old.met if old else 0) + payload["count"],
                down=old.down if old else 0,
                settled=old.settled if old else 0,
                studies=old.studies if old else 0,
                studied_on=old.studied_on if old else None,
            )
        case "creature_learned":
            if payload["how"] == "study":
                learned = state.creatures.setdefault(
                    payload["creature"],
                    Creature(
                        name=payload["name"],
                        tier=payload["tier"],
                        kind=payload["kind"],
                        affinity=payload["affinity"],
                    ),
                )
                learned.studies += 1
                learned.studied_on = state.day
            else:
                if payload["how"] == "settled":
                    state.creatures[payload["creature"]].settled += 1
                else:
                    state.creatures[payload["creature"]].down += 1
                if "foe" in payload:  # A grudge talked round has no fight.
                    assert state.fight is not None
                    next(f for f in state.fight.foes if f.id == payload["foe"]).learned = True
        case "currency_changed":
            state.coin, state.coin_cp = divmod(state.purse_cp + payload["delta_cp"], CP_PER_SP)
        case "gear_tuned":
            equipment.set_copy(
                state, payload["item"], payload["index"], equipment.Finish.model_validate(payload["work"])
            )
        case "gear_selected":
            equipment.select(state, payload["item"], payload["index"])
            if (
                payload["slot"] == "weapon"
                and not state.conjured
                and state.equipped.get("weapon") == payload["item"]
            ):
                weapon_magic.blunt(state)
        case "gear_triggered":
            key = payload["item"]
            work = equipment.copy_at(state, key)
            equipment.set_copy(state, key, 0, work.model_copy(update={"spent": work.spent + 1}))
            if payload["pool"] == "mana":
                state.mana_spent -= payload["amount"]
            else:
                state.stamina_spent -= payload["amount"]
        case "item_changed":
            count = state.inventory.get(payload["item"], 0) + payload["quantity"]
            if count > 0:
                state.inventory[payload["item"]] = count
                if payload.get("copy") == 0 and state.equipped.get("weapon") == payload["item"]:
                    weapon_magic.blunt(state)
            else:
                if not state.conjured and state.equipped.get("weapon") == payload["item"]:
                    weapon_magic.blunt(state)
                state.inventory.pop(payload["item"], None)
                state.own_names.pop(payload["item"], None)  # The named copy is the last to go.
                state.equipped = {s: i for s, i in state.equipped.items() if i != payload["item"]}
                if state.loose is not None and not state.loose.made and state.loose.weapon == payload["item"]:
                    state.loose = None
            if payload["item"] in state.finishes and payload["quantity"] < 0:
                equipment.remove(state, payload["item"], max(0, count), payload.get("copy"))
            weapon_history.item_changed(state, payload)
            state.gear_step = payload.get("step", state.gear_step)
            if "improves" in payload or "gives" in payload:  # A step that was found, not bought or made.
                state.gear_came[payload["step"]] = "part" if "improves" in payload else "find"
        case "gear_improved" if payload["to"] is not None:  # The named copy becomes the step's item (D-238).
            old, new = payload["from"], payload["to"]
            equipment.transfer(state, old, new, payload["in_use"])
            if old is not None:
                state.own_names.pop(old, None)
                state.inventory[old] -= 1
                if not state.inventory[old]:
                    del state.inventory[old]
            state.inventory[new] = state.inventory.get(new, 0) + 1
            if payload["in_use"]:
                state.equipped[payload["slot"]] = new
            if state.loose is not None and state.loose.weapon == old and not state.inventory.get(old):
                state.loose = state.loose.model_copy(update={"weapon": new})
            if payload["own_name"] is not None:
                state.own_names[new] = payload["own_name"]
            weapon_history.improved(state, payload)
        case "gear_improved":
            pass  # A failed try: what it cost follows as its own events.
        case "weapon_ready":
            new = bool(payload["shape"]) and state.conjured is None
            state.other_hand = payload.get("other")
            state.conjured = payload["shape"]
            state.conjured_by = payload.get("by")
            state.edge_attacks, state.edge_by = payload["attacks"], payload.get("edge_by")
            if new and state.loose is not None and state.loose.made:
                state.loose = None  # One made weapon at a time.
        case "weapon_left":
            weapon_magic.left_hand(state, payload)
        case "weapon_back":
            weapon_magic.came_back(state)
        case "item_equipped":
            if payload["slot"] == "weapon":
                weapon_magic.clear(state)
                if state.loose is not None and state.loose.weapon == payload["item"]:
                    state.loose = None  # It was picked up, or another of the same kind was drawn.
            state.equipped[payload["slot"]] = payload["item"]
        case "item_unequipped":
            if payload["slot"] == "weapon":
                weapon_magic.clear(state)
            state.equipped.pop(payload["slot"], None)
        case "weapon_remembers" | "move_noted":
            pass  # A line for the Ledger; the foe's fall, or the move, has been noted already.
        case clever_moves.PAIR:
            clever_moves.paired(state, payload)
        case "loot_granted":
            pass  # A heading for the Ledger; the coin, items and shards follow as their own events.
        case "attuned":
            state.attunement = payload["element"]
        case "trait_used":
            assert state.fight is not None
            state.fight.trait_used = True
            if payload["kind"] == "curse":
                state.fight.cursed = payload["foe"]
            else:
                state.fight.form = True
        case "foe_hit":
            assert state.fight is not None
            foe = next(f for f in state.fight.foes if f.id == payload["foe"])
            foe.hp -= payload.get("damage", payload["hits"])  # Before foes had HP, a hit was all there was.
            if foe.hp <= 0:
                weapon_history.foe_fell(state, foe, payload.get("source"))
            if payload.get("source") == "tie" and state.fight.tie is not None:
                state.fight.tie.passed = state.fight.exchange
        case "foe_healed":  # A rule of the character's gave it back (MF16).
            assert state.fight is not None
            next(f for f in state.fight.foes if f.id == payload["foe"]).hp += payload["hp"]
        case "foe_settled":
            assert state.fight is not None
            foe = next(f for f in state.fight.foes if f.id == payload["foe"])
            foe.hp -= payload.get("damage", payload["hits"])
            foe.settled = foe.hp <= 0
            if payload.get("again"):
                foe.xp_paid = True  # A person settled with in an earlier fight pays nothing more.
        case "foes_grown":  # The first event of a turn, in a fight begun before foes had HP (MF9.S3).
            assert state.fight is not None
            for foe in state.fight.foes:
                row = payload["foes"][foe.id]
                foe.hp, foe.max_hp, foe.hit_hp = row["hp"], row["max_hp"], row["hit_hp"]
        case "foes_swept":  # Alive and out of it: no XP, no loot, and nothing learned (D-208).
            assert state.fight is not None
            for foe in [f for f in state.fight.foes if f.id in payload["foes"]]:
                foe.hp, foe.settled, foe.swept = 0, True, True
                foe.xp_paid = foe.learned = True
        case "foes_turned":
            assert state.fight is not None
            for foe in state.fight.foes:
                foe.intent = payload["intents"].get(foe.id, foe.intent)
        case "body_walked":
            next(n for n in state.npcs if n.id == payload["id"]).dreamt_on = state.day
        case "talent_offered":
            state.talent_offers = list(payload["options"])
            state.talent_draw = payload.get("draw", 0)
            state.talent_adds = bool(payload.get("adds"))
            state.talent_first = bool(payload.get("first"))
        case "talent_chosen":
            _turned_down(state, payload["talent"])
            if payload.get("first"):  # The one of a character in play: what they had is a feat now (D-261).
                state.talents[0].start = True
                state.talents.insert(0, HeldTalent(id=payload["talent"]))
            elif payload.get("adds") or not state.talents:
                state.talents.append(HeldTalent(id=payload["talent"]))
            else:  # From when a character held one alone (D-256): the new one takes its place and its name.
                state.talents = [state.talents[0].model_copy(update={"id": payload["talent"]})]
            state.talent_offers, state.talent_adds, state.talent_first = [], False, False
            state.talent_swap_done = bool(payload.get("settled"))  # Chosen after D-079: no swap offer.
        case "talent_swapped":
            _turned_down(state, payload["to"])
            left = _held(state, {})  # Only someone with one swaps it, and only its facets stay (D-079).
            state.talents[state.talents.index(left)] = HeldTalent(id=payload["to"], facets=left.facets)
            state.talent_offers = []
            state.guest, state.guest_skills, state.held_spell = None, [], None
            state.morning_skill, state.sworn_off = None, ""
            state.kept_roll, state.kept_called, state.lesson_offer = 0, False, []
            state.talent_swap_done = True
        case "talent_swap_declined":
            _turned_down(state, None)
            state.talent_offers, state.talent_swap_done = [], True
        case "element_lent":
            assert state.fight is not None
            state.fight.stolen_element, state.fight.stolen_left = payload["element"], payload["skills"]
        case "element_spent":
            assert state.fight is not None
            state.fight.stolen_left = max(0, state.fight.stolen_left - 1)
            if not state.fight.stolen_left:
                state.fight.stolen_element = None
        case "last_stand":
            _in_fight(state, payload).stands += 1
        case "gift_used":
            _held(state, payload).use_today(state.day)
            if "npc" in payload:
                state.persuaded_on[payload["npc"]] = state.day
        case "talent_named":
            _held(state, payload).name = payload["name"]
        case "talent_facet_gained":
            _held(state, payload).facets.append(payload["tier"])
        case "talent_said":  # How a grown Talent works this turn, as the player wants it (D-257).
            assert state.fight is not None
            state.fight.says = {k: list(v) for k, v in payload["says"].items()}
        case "talent_way_used":  # A way that works once a fight.
            _in_fight(state, payload).ways.append(payload["way"])
        case "talent_marks_set":  # What the fight keeps for one Talent, as a way it has grown leaves it.
            for key, value in payload["marks"].items():
                setattr(_in_fight(state, payload), key, value)
        case "wind_given":  # Second Wind: the companion makes the extra move (D-257).
            assert state.fight is not None and state.fight.ally is not None
            state.fight.free_move = False
            state.fight.ally.again += 1
        case "foe_turns":  # A Talent makes a foe drop its move for another.
            assert state.fight is not None
            next(f for f in state.fight.foes if f.id == payload["foe"]).intent = payload["intent"]
        case "talent_borrowed":  # Or, with no Talent named, the one that was borrowed goes back.
            went, came = state.borrowed, payload["borrowed"]
            if went is not None and state.fight is not None:
                state.fight.talents.pop(went.id, None)
            if payload.get("drops_spell"):
                state.held_spell = None
            state.borrowed = HeldTalent(id=came, facets=list(payload["facets"])) if came else None
        case "block_held":  # Keep Guarding (D-257): what still stops the blows of this turn, under the move.
            assert state.fight is not None
            state.fight.held_block = max(state.fight.held_block, payload["percent"])
        case "talent_kept":  # For the next fight; nothing in it: that is used up or lost.
            _held(state, payload).kept = dict(payload["keeps"])
        case "foes_remembered":  # The marks and the made weaknesses that outlast a fight, until a full rest.
            state.foe_marks = {k: dict(v) for k, v in payload["marks"].items()}
            state.foe_weak = {k: list(v) for k, v in payload["weak"].items()}
        case "talent_grown":  # One of its two ways to grow is taken (D-256).
            _held(state, payload).ways.append(payload["way"])
        case "skill_spent":
            if payload.get("free") and state.fight is not None:
                paid = _in_fight(state, payload)
                paid.free_used += 1
                paid.free_exchange = state.fight.exchange
            _paid(state, payload["pool"], payload["cost"])
            if payload["pool"] == "mana":
                state.mana_spent += payload["cost"]
            elif payload["pool"] == "stamina":
                state.stamina_spent += payload["cost"]
            if payload["cooldown"]:
                state.cooldowns[payload["skill"]] = payload["cooldown"]
            for other in payload.get("shared", []):  # Path skills that slip share one wait (MP3.S2).
                state.cooldowns[other] = max(state.cooldowns.get(other, 0), payload["cooldown"])
            if payload.get("purpose") == "persuade":  # A cast outside a fight uses the day's attempt.
                state.persuaded_on[payload["npc"]] = state.day
            elif payload.get("purpose") == "mend":
                state.mends_on[payload["skill"]] = state.day
            elif payload.get("purpose") in LASTING_PURPOSES:  # A failed cast is its use too.
                state.lasting_used.append(payload["skill"])
        case "skill_refunded":  # A `refund` Talent gives a failed skill's cost back (D-197).
            _paid(state, payload["pool"], -payload["amount"])
            if payload["pool"] == "mana":
                state.mana_spent -= payload["amount"]
            else:
                state.stamina_spent -= payload["amount"]
        case "pool_paid":  # A rule of the character's own took it (MF16).
            _paid(state, payload["pool"], payload["amount"])
            if payload["pool"] == "mana":
                state.mana_spent += payload["amount"]
            else:
                state.stamina_spent += payload["amount"]
        case "overspend_rolled" | "condition_resisted":
            pass  # `overspend_rolled` is from saves before backlash (magic S4); it never changed state.
        case "backlash_rolled":
            if payload["row"] == "strain":
                state.strains[payload["stat"]] = payload["strain"]
            elif payload["row"] == "exhausted":
                state.exhausted = True
        case "form_applied":
            _fold_form(state, payload)
        case "condition_applied":
            assert state.fight is not None
            foe = next(f for f in state.fight.foes if f.id == payload["foe"])
            condition = payload["condition"]
            was = foe.conditions.get(condition, 0)
            _fold_left_by(foe, condition, payload.get("by"), 0 if "by" in payload else was, 1)
            foe.conditions[condition] = max(foe.conditions.get(condition, 0), payload["exchanges"])
            state.fight.second_mark = state.fight.second_mark or bool(payload.get("second_mark"))
        case "condition_ended":
            assert state.fight is not None
            foe = next(f for f in state.fight.foes if f.id == payload["foe"])
            foe.conditions.pop(payload["condition"], None)
            foe.left_by.pop(payload["condition"], None)
        case "self_effect_applied":
            assert state.fight is not None
            fresh = SelfEffect(**{k: payload[k] for k in ("effect", "name", "kind", "left", "params")})
            state.fight.self_effects = [e for e in state.fight.self_effects if e.effect != fresh.effect] + [
                fresh
            ]
            if "by" in payload:
                state.fight.left_by[fresh.effect] = payload["by"]
        case "count_changed":
            assert state.fight is not None
            state.fight.counts[payload["count"]] = payload["to"]
        case "own_changed":
            assert state.fight is not None
            _fold_own(state.fight, payload)
        case "unique_changed":
            _fold_unique(state, payload)
        case "unique_came":
            pass  # A Ledger line; what it does has events of its own (D-261).
        case "formula_cast":
            _held(state, payload).formula_until = state.minutes + payload.get("minutes", 60)
        case "unique_gift_used":
            _held(state, payload).gift_on = state.day
        case "talent_gift_given":
            _held(state, payload).gift = payload["gift"]
        case "casting_begun":
            assert state.fight is not None
            state.fight.casting = Casting(**payload["casting"])
            state.fight.long_used.append(payload["casting"]["skill"])
        case "casting_held":
            assert state.fight is not None and state.fight.casting is not None
            state.fight.casting.held = payload["held"]
            if payload["guarded"]:
                state.fight.casting.guarded = state.fight.exchange
        case "casting_turned":
            assert state.fight is not None and state.fight.casting is not None
            state.fight.casting.aside -= 1
        case "casting_ended":
            _fold_casting_end(state, payload)
        case "shell_changed":
            assert state.fight is not None
            state.fight.shell = Shell(**payload["shell"]) if payload["shell"] else None
            if state.fight.shell is not None and "by" in payload:
                state.fight.left_by[state.fight.shell.effect] = payload["by"]
        case "tie_changed":
            assert state.fight is not None
            state.fight.tie = Tie(**payload["tie"]) if payload["tie"] else None
        case "body_changed":
            assert state.fight is not None
            state.fight.body = Body(**payload["body"]) if payload["body"] else None
        case "ground_changed":
            assert state.fight is not None
            state.fight.ground = Ground(**payload["ground"]) if payload["ground"] else None
            state.fight.left_by.pop(GROUND, None)
            if state.fight.ground is not None and "by" in payload:
                state.fight.left_by[GROUND] = payload["by"]
        case "trick_done":
            assert state.fight is not None
            state.fight.tricks.append(TrickDone(**payload["trick"]))
            state.fight.trick_helps += payload["helps"]
            state.fight.cover = payload.get("cover", state.fight.cover)
            state.fight.opening = state.fight.opening or bool(payload.get("opening"))
            if payload.get("left"):
                state.last_cast = None
            clever_moves.tricked(state, payload)
        case "attack_blocked" | "guard_stopped":  # The second is ChatGPT's version's (D-309 "S7b").
            pass  # For the Ledger's line (MF11.S17).
        case "opening_used":
            assert state.fight is not None
            state.fight.opening = False
        case "ground_held":
            assert state.fight is not None
            state.fight.held_once.append(payload["foe"])
        case "tricks_told":
            state.tricks_told = True
        case "harm_changed":
            assert state.fight is not None
            state.fight.harm = list(payload["parts"])
            state.fight.harm_by = {k: list(v) for k, v in payload.get("by", {}).items()}
        case "turn_undone":
            assert state.fight is not None
            state.fight.undone = True
        case "extra_move_granted":
            assert state.fight is not None
            state.fight.extra_move = True
            state.fight.first_act = payload.get("act", "")
            if payload.get("quick"):  # Quick Trick (D-258).
                state.fight.quick_tricks.append(payload["quick"])
            if payload.get("talent"):  # Second Wind: this move may be the fight's first attack (D-197).
                state.fight.free_move = False
                state.fight.held_block = payload.get("block", state.fight.held_block)
                state.fight.opened = state.fight.opened or payload["attacked"]
                state.fight.struck = state.fight.struck or payload["struck"]
                state.fight.weave_skill, state.fight.weave = None, []
            if payload.get("kept"):  # A rule's other move (MF16): what this one did counts all the same.
                state.fight.held_block = payload["block"]
                state.fight.held_wall = payload["walled"]
                state.fight.opened = state.fight.opened or payload["attacked"]
                state.fight.struck = state.fight.struck or payload["struck"]
                state.fight.weave_skill, state.fight.weave = None, []
        case "talent_used":
            assert state.fight is not None
            _in_fight(state, payload).uses += 1
            if payload["act"] == "release":
                state.held_spell = None
            if "intent" in payload:
                next(f for f in state.fight.foes if f.id == payload["foe"]).intent = payload["intent"]
        case "affinities_used":
            assert state.fight is not None
            state.fight.used_affinities.setdefault(payload["exchange"], []).extend(payload["affinities"])
        case "shade_raised" | "shade_struck":
            assert state.fight is not None
            state.fight.shades += 1 if type_ == "shade_raised" else -1
        case "wind_caught":
            assert state.fight is not None
            state.fight.winded = state.fight.free_move = True
        case "wild_rolled":
            pass  # A Ledger line; what it does has events of its own (D-197).
        case "self_effect_ended":
            assert state.fight is not None
            state.fight.self_effects = [e for e in state.fight.self_effects if e.effect != payload["effect"]]
        case "sustain_used":
            assert state.fight is not None
            state.fight.sustain_used = True
            state.fight.self_effects = [e for e in state.fight.self_effects if e.kind != "sustain"]
        case "backlash_cleansed":
            if payload["stat"] is None:
                state.exhausted = False
            else:
                state.strains.pop(payload["stat"], None)
        case "effect_fired" | "blow_strayed":
            pass  # Ledger lines only (D-102).
        case "exchange_ended":
            state.mana_spent -= payload["mana_regen"]
            state.stamina_spent -= payload["stamina_regen"]
            oath_regen = payload.get("oath_regen", {})  # An Oath's gift (D-059); absent in older events.
            state.wounds -= oath_regen.get("hp", 0)
            state.mana_spent -= oath_regen.get("mana", 0)
            state.stamina_spent -= oath_regen.get("stamina", 0)
            free_now = [k for k, v in state.cooldowns.items() if v == 1]
            state.cooldowns = {k: v - 1 for k, v in state.cooldowns.items() if v > 1}
            if state.fight is not None:
                state.fight.rested, state.fight.blocked = free_now, bool(payload.get("blocked"))
                state.fight.way_use, state.fight.small_block, state.fight.says = None, {}, {}
                state.fight.exchange += 1
                state.fight.paid = {}
                state.fight.lost_last, state.fight.lost_now = state.fight.lost_now, 0
                state.fight.momentum = payload.get("momentum", state.fight.momentum)
                marked = payload.get("talents", {})  # What the Talents keep in a fight, by id (D-156).
                if payload.get("talent"):  # From when there was one Talent (D-256).
                    marked = {_held(state, {}).id: payload["talent"]}
                for held, marks in marked.items():
                    for key, value in marks.items():
                        setattr(_in_fight(state, {"talent": held}), key, value)
                state.fight.opened = state.fight.opened or payload.get("attacked", False)
                state.fight.struck = state.fight.struck or payload.get("struck", False)
                if "wall" in payload:
                    state.fight.wall = payload["wall"]
                state.fight.held_last = list(payload.get("held_ended", []))
                state.fight.extra_move, state.fight.first_act = False, ""
                state.fight.held_block, state.fight.held_wall = 0, False
                for ally in state.fight.beside:
                    _ally_tick(ally)
                state.fight.weave_skill, state.fight.weave = None, []
                if "self_left" in payload:
                    state.fight.self_effects = [
                        e.model_copy(update={"left": payload["self_left"][e.effect]})
                        for e in state.fight.self_effects
                        if e.effect in payload["self_left"]
                    ]
                for foe in state.fight.foes:
                    foe.own.pop(RUSHES, None)  # Its rush is in the blow it shows now (D-210).
                    if foe.id in payload.get("foreseen_used", []):
                        foe.intent_queue.pop(0)
                    foe.intent = payload["intents"].get(foe.id, foe.intent)
                    if "conditions" in payload:  # Exchanges before magic S1 carry no conditions.
                        foe.conditions = dict(payload["conditions"].get(foe.id, {}))
                        for m in [m for m in foe.left_by if m not in foe.conditions]:
                            if not m.startswith(OWN):
                                del foe.left_by[m]
        case "fight_ended":
            if state.fight is not None and state.fight.trial and state.trial is not None:
                state.trial.foe_left = state.fight.trial_left
            for foe in state.fight.foes if state.fight is not None and not state.fight.trial else []:
                if foe.settled and not foe.swept and not foe.before and foe.creature is None:
                    _settled_with(state, foe.name)
            if state.fight is not None:
                _fight_deeds(state, state.fight)
                owing = [f.name for f in state.fight.foes if f.spared and not f.before]
                state.spared = [Spared(name=n, day=state.day) for n in owing] or state.spared
            if state.fight is not None and payload["result"] in WON:
                rare_story_state.note_beaten(state)
            state.fight = None
            state.cooldowns = {}
            if state.rift is not None and not state.rift.story and payload["result"] in WON:
                state.rift.won = True
                state.rift.won_day = state.day
        case "danger_told":  # Only today's count, so the older ones go.
            today = {k: d for k, d in state.dangers_told.items() if d == payload["day"]}
            state.dangers_told = {**today, payload["key"]: payload["day"]}
        case "rift_entered":
            state.left_fight = None  # Each of these leaves the place of a fight left behind (MF16.S10c).
            state.spot = ""
            state.rift = RiftRun(rift=payload["rift"], story=payload.get("story", False))
            if state.rift.story:
                _story_door(state, payload["rift"], "in")
        case "rift_descended":
            state.left_fight = None
            state.spot = ""
            if state.rift is not None:
                state.rift = RiftRun(rift=state.rift.rift, floor=payload["floor"])
        case "rift_floor_cleared":
            state.rift_cleared.setdefault(payload["rift"], {})[payload["floor"]] = payload["day"]
        case "rift_left":
            state.left_fight = None
            state.spot = ""
            if state.in_story_rift:
                _story_door(state, payload["rift"], "out")
            state.rift = None
        case "rift_closed":
            state.closed_rifts.append(payload["rift"])
            state.small_rifts = [r for r in state.small_rifts if r.rift.id != payload["rift"]]
            state.next_rift_day = payload.get("next_rift_day", state.next_rift_day)
        case "rift_opened":
            state.small_rifts.append(SmallRift(**payload["small_rift"]))
            state.rifts_opened += 1
            state.next_rift_day = payload["next_rift_day"]
        case "rift_stirred":
            stirred = next(r for r in state.small_rifts if r.rift.id == payload["rift"])
            stirred.stirred = payload["day"]
            if "floors" in payload:  # It grew: a floor more, so what was cleared is no longer in order.
                stirred.rift = Rift(**{**stirred.rift.model_dump(), "floors": payload["floors"]})
                stirred.grown += 1
                state.rift_cleared.pop(payload["rift"], None)
            if "counted_day" in payload:
                state.rift_fed = payload["counted_day"]
        case "retired" | "unretired":
            state.retired = type_ == "retired"
        case "past_character_set":
            state.past = PastCharacter(**payload)
        case "past_word_came" | "past_visited" | "past_gift_given":
            assert state.past is not None
            state.past = state.past.model_copy(update=payload["set"])
        case "home_bought":
            state.home = Home(town=payload["town"], spent_cp=payload["cost_cp"])
        case "home_named":
            assert state.home is not None
            state.home.name = payload["name"]
        case "home_built":
            assert state.home is not None
            state.home.rooms.append(payload["room"])
            state.home.spent_cp += payload["cost_cp"]
        case "home_sold":
            state.home = None
            for hook in state.hooks:  # Trouble at that door is not trouble at the next one.
                hook.at_home = False
        case "home_harmed":
            assert state.home is not None
            state.home.shut = payload["room"]
        case "home_repaired":
            assert state.home is not None
            state.home.shut = None
        case "housemate_offered":
            state.housemate_offer = HousemateOffer(**{k: payload[k] for k in ("npc", "room", "turn")})
        case "housemate_declined":
            state.housemate_offer = None
        case "housemate_joined":
            assert state.home is not None
            state.home.housemates.append(Housemate(npc=payload["npc"], room=payload["room"]))
            state.housemate_offer = None
        case "housemate_left":
            assert state.home is not None
            state.home.housemates = [h for h in state.home.housemates if h.npc != payload["npc"]]
        case "home_rested":
            assert state.home is not None
            state.home.rested_day, state.rested = payload["day"], True
        case "home_tonic":
            assert state.home is not None
            state.home.tonic_day = payload["day"]
        case "rested_spent":
            state.rested = False
        case "board_posted":
            state.boards[payload["region"]] = Board(day=payload["day"], jobs=payload["jobs"])
            state.jobs_made += len(payload["jobs"])
        case "job_taken":
            board = state.boards[payload["region"]]
            taken = next(j for j in board.jobs if j.id == payload["job"])
            taken.hook_id, taken.deadline_day = payload["hook_id"], payload["deadline_day"]
            board.jobs.remove(taken)
            state.jobs.append(taken)
        case "job_progressed":
            job = next(j for j in state.jobs if j.id == payload["job"])
            for field, value in payload["now"].items():
                setattr(job, field, value)
            if payload.get("keeps"):  # Finished: no date can take it any more (D-266).
                next(h for h in state.hooks if h.id == job.hook_id).deadline_day = 0
        case "last_breath":
            state.last_breath = payload["marks"]
        case "level_lost":
            state.level = payload["level"]
            state.xp = 0
            for stat, loss in payload["losses"].items():
                state.stats[stat] -= loss
        case "reckoning":
            if state.loose is not None and not state.loose.made:  # What they fought with wakes with them.
                weapon_magic.came_back(state)
            weapon_magic.clear(state)
            state.left_fight = None
            state.spot = ""
            state.reckonings = payload["count"]
            if "place" in payload:  # Reckonings before G-45 named no place.
                _enter_region(state, payload["region"])
                state.place = payload["place"]
                if state.place not in state.been:
                    state.been.append(state.place)
            state.wounds = state.mana_spent = state.stamina_spent = state.last_breath = 0
            state.downed = False
            state.woke_at = state.minutes
        case "died":
            state.dead = True
        case "xp_lost":
            state.xp -= payload["amount"]
        case "trial_opened":
            if payload.get("again"):
                assert state.trial is not None
                state.trial.away = False
                if "foe" in payload:  # It was opened before a Trial had one.
                    state.trial.foe = TrialFoe(**payload["foe"])
            else:
                run = TrialRun(**payload)
                run.passed = int(run.kept)
                state.trial, state.trial_kept = run, False
                state.trial_witness = Witness(name=run.witness, kind=run.witness_kind)
        case "trial_step":
            assert state.trial is not None
            state.trial.way = "scene"
            state.trial.passed += payload["passed"]
            state.trial.failed += not payload["passed"]
            state.trial.last_stat = payload["stat"]
            if payload["help"]:
                state.trial.helped.append(payload["help"])
        case "trial_fight":
            assert state.trial is not None
            state.trial.way = "fight"
        case "trial_left":
            assert state.trial is not None
            state.trial.away = True
            state.trial_news = TrialNews(what="left", turn=payload["turn"])
        case "trial_resolved":
            state.trial = None
            state.trial_kept = payload.get("kept", False)  # Absent from a Trial of one roll.
            if payload["result"] == "ascend":
                state.trial_witness = None
            if payload.get("yielded"):
                state.trial_news = TrialNews(what="yielded", turn=payload["turn"])
            state.trial_recovery = payload["result"] != "ascend"
            if payload.get("stands"):  # They fell in its fight, and no Trial kills.
                state.downed = False
                state.wounds = min(state.wounds, state.max_hp - 1)
            state.needs_evolution = bool(payload.get("evolution_due"))
        case "class_evolved":
            state.class_id = payload["class_id"]
            state.stats[payload["stat"]] += payload["bonus"]
            state.needs_evolution = False
        case "downed":
            weapon_magic.fades(state)
            state.downed = True
        case "xp_gained":
            state.xp += payload["amount"]
            if "foe" in payload and state.fight is not None:  # XP for one foe, paid as it fell (D-080).
                next(f for f in state.fight.foes if f.id == payload["foe"]).xp_paid = True
        case "level_up":
            old_tier = state.tier
            state.xp -= payload["xp_spent"]
            state.level = payload["level"]
            if state.tier > old_tier:
                state.mix = state.awake_values
            state.free_points += payload["free_points"]
            for stat, gain in payload["gains"].items():
                state.stats[stat] += gain
        case "standing_changed":
            state.standing[payload["entity"]] = payload["value"]
        case "rumour_recorded":
            state.rumours.append(payload["text"])
        case "flag_set":
            state.flags[payload["key"]] = payload["value"]
        case "hook_registered":
            state.hooks.append(Hook(**{"region": state.region, **payload}))
            if payload.get("burden_test"):  # The next test is due test_every_days from here (Oath S5).
                state.tested_on[payload["burden_test"]] = state.day
        case "week_spent":
            state.week = Week(**payload)
        case "lead_found" | "lead_spent":
            next(h for h in state.hooks if h.id == payload["hook_id"]).lead = type_ == "lead_found"
        case "hook_closed":
            next(h for h in state.hooks if h.id == payload["hook_id"]).resolved = True
        case "hook_due":
            next(h for h in state.hooks if h.id == payload["hook_id"]).due_day = payload["day"]
        case "beat_due":
            state.beats_due[payload["beat"]] = payload["day"]
            if state.story is not None and state.story.id == payload["arc"] and "turn" in payload:
                state.story.opened[payload["beat"]] = payload["turn"]
        case "story_near":
            waited = state.story_waited.pop(payload["story"], 0)
            state.story_first.setdefault(payload["story"], payload["turn"])
            state.story_near = StoryNear(id=payload["story"], turn=payload["turn"], waited=waited)
            _wake(state, payload["story"])
        case "story_waits":
            assert state.story_near is not None
            state.story_near.waits = True
        case "story_passed":
            state.story_near = None
            if payload.get("waited"):
                state.story_waited[payload["story"]] = payload["waited"]
            _wake(state, payload["story"])
        case "story_offered":
            state.story_offer = StoryOffer(**{**payload, "id": payload["story"]})
            if payload["leave"]:
                state.story_quit = None
        case "story_quit":
            state.story_quit = payload["story"]
        case "story_refused":
            state.stories[payload["story"]] = StoryPast(result="refused", turn=payload["turn"])
            state.story_near = state.story_offer = None
            _wake(state, payload["story"])
        case "story_begun":
            state.story = StoryRun(id=payload["story"], turn=payload["turn"], moved=payload["turn"])
            state.story.loop = LoopRun(turns=payload["pass_turns"]) if "pass_turns" in payload else None
            state.stories.pop(payload["story"], None)
            state.story_near = state.story_offer = None
            _wake(state, payload["story"])
        case "story_hurried":  # What waits for turns comes with this one's end (MF11.S13).
            assert state.story is not None
            state.story.closed = {b: t - payload["turns"] for b, t in state.story.closed.items()}
        case "story_kept":
            tale = state.story_run(payload["story"])
            assert tale is not None
            tale.moved, state.story_offer = payload["turn"], None
        case "story_ended":
            result: Literal["left", "ended"] = "left" if payload["left"] else "ended"
            past = StoryPast(result=result, turn=payload["turn"], ending=payload["ending"])
            tale = state.story_run(payload["story"])
            if tale is not None:
                past.truths, past.beaten, past.fought = tale.truths, tale.beaten, tale.fought
                past.loop = tale.loop if payload["ending"] else None
                if tale is state.story_apart:
                    state.story_apart = None
                else:
                    state.story = None
            state.stories[payload["story"]] = past
            if state.story_offer is not None and state.story_offer.id == payload["story"]:
                state.story_offer = None  # Its card goes with it; another story's stays.
            if state.story_quit == payload["story"]:
                state.story_quit = None
            _wake(state, payload["story"])
        case "truth_found":
            tale = state.story_run(payload["story"])
            assert tale is not None
            tale.truths.append(payload["truth"])
            if tale.loop is not None:
                tale.loop.found = True
            tale.reached = True
            tale.moved = payload["turn"]
            _wake(state, payload["story"])
        case "story_parted":  # A meeting is over and a later one is left (D-263).
            tale = state.story
            assert tale is not None
            tale.meeting, tale.apart, tale.meanwhile = payload["meeting"], payload["turn"], False
            tale.called, tale.aside = False, not payload.get("quiet", False)
            state.story, state.story_apart = None, tale
            if state.story_offer is not None and state.story_offer.id == tale.id:
                state.story_offer = None
            _wake(state, tale.id)
        case "story_set_aside":
            assert state.story_apart is not None
            state.story_apart.aside = True
        case "story_called":
            assert state.story_apart is not None
            state.story_apart.called = state.story_apart.aside = True
        case "story_fought":
            who = state.story_run(payload["story"]) or state.stories[payload["story"]]
            who.fought.append(StoryFight(**{k: payload[k] for k in ("foe", "won", "after")}))
        case "story_meanwhile":
            assert state.story_apart is not None
            state.story_apart.meanwhile = True
        case "story_meeting_passed":  # Nothing in it could open, so the one after it is ahead.
            assert state.story_apart is not None
            state.story_apart.meeting, state.story_apart.called = payload["meeting"], False
        case "story_returned":
            tale = state.story_apart
            assert tale is not None
            tale.meeting, tale.moved = payload["meeting"], payload["turn"]
            tale.apart, tale.meanwhile, tale.reached = None, False, False
            tale.called, tale.aside = False, True
            state.story, state.story_apart = tale, None
            _wake(state, tale.id)
        case "story_foe_beaten":
            who = state.story_run(payload["story"]) or state.stories[payload["story"]]
            who.beaten.append(payload["foe"])
        case "story_steps_dropped":  # They needed the lead foe, who has fallen.
            assert state.story is not None
            for beat in payload["steps"]:
                state.story.opened.pop(beat, None)
                state.beats_due.pop(beat, None)
        case "story_turned":
            assert state.story is not None
            state.story.turned = payload["turn"]
        case "story_reached":
            assert state.story is not None
            state.story.reached = True
        case str() if type_ in _LOOP_EVENTS:
            _fold_loop(state, type_, payload)
        case "story_held":
            state.stories[payload["story"]].held = payload["moment"]
        case "story_paid":
            state.stories[payload["story"]].paid = True
            state.stories[payload["story"]].truths = []
            state.stories[payload["story"]].loop = None
            state.place_changes.setdefault(payload["place"], []).append(
                f"{payload['story']}.{payload['ending']}"
            )
        case "petition_resolved":
            closed = next(h for h in state.hooks if h.id == payload["hook_id"])
            closed.resolved, closed.closed_day = True, state.day
            if "trial_after" in payload:  # A Chosen Trial closed ungranted or lapsed (D-059 Levels).
                state.trial_after = payload["trial_after"]
        case "time_advanced":
            before = state.day
            state.minutes += payload["minutes"]
            state.no_time = 0
            state.own_swap = state.own_swap and state.day == before
            state.rare_swap = state.rare_swap and state.day == before
            state.rest_over = payload.get("span") == "rest" or (state.rest_over and state.day == before)
            behind = state.left_fight
            if behind and (payload.get("span") == "rest" or state.minutes - behind.minutes >= 24 * 60):
                state.left_fight = None  # Nobody waits that long (MF16.S10c).
            if payload.get("span") == "rest":
                weapon_magic.fades(state)
                equipment.recharge(state)
                state.short_rests = 0
                state.meals = 0
                state.rare_uses = {}
                state.own_kept = None
                state.foe_marks, state.foe_weak = {}, {}
                _streaks_end(state)
                for own in state.talents:  # A change that waits for a fight, never the embers (D-261).
                    own.kept.pop("unique_change", None)
        case "meal_eaten":
            state.meals = payload["to"]
        case "pools_restored":
            state.mana_spent -= payload["mana"]
            state.stamina_spent -= payload["stamina"]
        case "short_rested":
            state.wounds -= payload["hp"]
            state.mana_spent -= payload["mana"]
            state.stamina_spent -= payload["stamina"]
            if not payload.get("quick"):  # Quick Recovery takes the place of none (D-257).
                state.short_rests += 1
            _streaks_end(state)
            if payload["hp"]:
                state.downed = False
                state.last_breath = 0
        case "arrived":
            state.left_fight = None
            state.spot = ""
            _enter_region(state, payload["region"])
            state.place = payload["place"]
            if payload.get("name"):
                state.reached = [*state.reached, Reached(name=payload["name"], day=state.day)][
                    -_REACHED_KEPT:
                ]
            if state.place not in state.been:
                state.been.append(state.place)
        case "trained":
            if payload["progress"]:
                state.skill_progress[payload["skill"]] = payload["progress"]
            else:
                state.skill_progress.pop(payload["skill"], None)
        case "shrine_recorded":
            state.last_shrine = payload["place"]
        case "injury_cured":
            del state.injuries[payload["index"]]
            if payload.get("talent"):
                _held(state, {"talent": payload.get("talent_id")}).cured_on = state.day
            if payload.get("injured_skill"):
                state.skills[payload["injured_skill"]] += payload["amount"]
            else:
                state.stats[payload["stat"]] += payload["amount"]
        case "clock_advanced":
            state.clocks[payload["clock"]] = payload["value"]
            state.way_rests.pop(f"clock:{payload['clock']}", None)
            if payload.get("story"):
                state.clocks_story_advanced[payload["clock"]] = payload["counted_day"]
        case "beat_recorded":
            state.beats[payload["beat"]] = payload["outcome"]
            if payload.get("way"):
                state.beat_ways[payload["beat"]] = payload["way"]
            if state.story is not None and state.story.id == payload.get("arc"):
                state.story.moved = payload.get("turn", state.story.moved)
                state.story.closed[payload["beat"]] = state.story.moved
                state.story.reached = True
                if state.story.loop is not None and not payload.get("happens"):
                    state.story.loop.found = True
                _wake(state, state.story.id)
            for hook in state.hooks:
                if hook.id == payload.get("hook_id"):
                    hook.resolved = True
            if "job" in payload:
                state.jobs = [j for j in state.jobs if j.id != payload["beat"]]
                state.last_job = payload["job"]
        case "clock_filled":
            state.clocks_filled[payload["clock"]] = payload["day"]
        case "clock_engaged":
            state.clocks_engaged[payload["clock"]] = payload["counted_day"]
        case "companion_values":
            _hold_values(state, payload)
        case "companion_story_dealt":
            next(n for n in state.npcs if n.id == payload["npc"]).story = OwnStory(id=payload["story"])
        case "companion_step_closed":
            story = next(n for n in state.npcs if n.id == payload["npc"]).story
            assert story is not None
            story.ended.append(payload["kept"])
            story.closed_on, story.closed_turn = payload["day"], payload.get("turn")
            story.branch = payload.get("branch") or story.branch
            story.ending = payload.get("ending", "")
            if story.ending in ("goes", "dies"):
                next(n for n in state.npcs if n.id == payload["npc"]).gone = True
        case "companion_clock_set":
            assert state.companion is not None
            state.companion.since_turn = payload["turn"]
        case "written_word":
            heard = [w for w in state.written_heard if w != payload["person"]]
            state.written_heard = [*heard, payload["person"]]
        case "written_word_closed":
            state.word_closed_turn = payload["turn"]
        case "companion_bond":
            _fighter(state, payload).bond = False
        case "vow_offered":
            state.vow_offer = Vow(**payload["vow"])
        case "vow_left":
            state.vow_offer = None
        case "vow_sworn":
            state.vows.append(Vow(**payload["vow"]))
            state.vows_made += 1
            state.vow_offer = None
        case "vow_progressed":
            vow = next(v for v in state.vows if v.id == payload["vow"])
            vow.done = payload["done"]
            vow.closing = vow.carried = False
            if vow.kind == "rolls":
                vow.counted, vow.roll_ready = payload["turn"], False
        case "vow_deed_done":
            next(v for v in state.vows if v.id == payload["vow"]).deed_done = True
        case "vow_closing":
            vow = next(v for v in state.vows if v.id == payload["vow"])
            vow.closing, vow.carried = payload["on"], not payload["on"]
        case "vow_ready":
            setattr(next(v for v in state.vows if v.id == payload["vow"]), f"{payload['what']}_ready", True)
        case "vow_tested":
            vow = next(v for v in state.vows if v.id == payload["vow"])
            vow.tested, vow.test_ready = payload["turn"], False
        case "vow_kept" | "vow_broken" | "vow_released":
            vow = next(v for v in state.vows if v.id == payload["vow"])
            state.vows.remove(vow)
            if type_ == "vow_kept":
                state.vows_kept.append(
                    KeptVow(kind=vow.kind, target=vow.target, step=payload["step"], words=vow.words)
                )
            elif type_ == "vow_broken":
                state.vow_shut.append(payload["step"])
        case "vows_rested":
            for rested in state.vows_kept[-payload["count"] :]:
                rested.step = payload["step"]
        case "companion_offered":
            if "cares" in payload:  # Absent from offers made before MF.S6b.
                _hold_values(state, payload)
            state.companion_offer = CompanionOffer(**{k: payload[k] for k in ("npc", "style", "turn")})
        case "companion_declined":
            state.companion_offer = None
        case "companion_joined":
            given = ("npc", "style", "since_day", "since_turn")
            state.companion = Companion(**{k: payload[k] for k in given if k in payload})
            state.companion_offer = None
        case "companion_ordered":
            _fighter(state, payload).act = payload["act"]
        case "companion_hit":
            struck = _fighter(state, payload)
            struck.hits_left = payload["left"]
            if payload.get("shielded"):
                struck.shield -= 1
        case "ally_joined":  # Somebody steps into a fight under way (MF22.S14).
            assert state.fight is not None
            newcomer = Ally(**payload["ally"])
            if state.fight.ally is None:
                state.fight.ally = newcomer
            else:
                state.fight.more_allies.append(newcomer)
            for foe in state.fight.foes:
                foe.hp, foe.max_hp = payload["foes"].get(foe.id, (foe.hp, foe.max_hp))
            state.fight.stays_out = [n for n in state.fight.stays_out if n != newcomer.npc]
            _styles_kept(state, [newcomer])
        case "ally_left":
            _out_of_fight(state, payload["npc"])
        case "companion_spared":
            assert state.fight is not None and state.fight.ally is not None
            if payload["how"] == "take":
                state.fight.ally.take_blows -= 1
        case "ally_part":
            assert state.fight is not None and state.fight.ally is not None
            _ally_part(state.fight.ally, payload)
        case "ally_trait":
            assert state.fight is not None and state.fight.ally is not None
            _paid(state, "mana", payload.get("mana", 0))
            _ally_trait(state, state.fight.ally, payload)
        case "beast_prone":
            assert state.fight is not None and state.fight.ally is not None
            state.fight.ally.prone = 0
        case "beast_offered":
            state.beast_offer = BeastOffer(**{k: payload[k] for k in ("kind", "way", "turn")})
        case "beast_declined":
            state.beast_offer, state.beast_refused_day = None, payload["day"]
        case "beast_bonded":
            state.beast = Beast(**{k: payload[k] for k in ("kind", "way", "since_day")})
            state.beast_offer = None
            if payload["beside"]:
                state.companion = Companion(beast=True, style=payload["way"], since_day=payload["since_day"])
        case "beast_named":
            assert state.beast is not None
            state.beast.name = payload["name"]
            if state.fight is not None and state.fight.ally is not None and state.fight.ally.beast:
                state.fight.ally.name = payload["name"]
        case "beast_trick":
            assert state.beast is not None
            state.beast.tricks.append(payload["trick"])
        case "beast_waits":
            state.companion = None
        case "beast_called":
            assert state.beast is not None
            state.companion = Companion(beast=True, style=state.beast.way, since_day=payload["day"])
        case "companion_carried":
            assert state.fight is not None and state.fight.ally is not None
            state.fight.ally.carried = True
        case "companion_hurt" | "companion_tended" if payload.get("beast"):
            assert state.beast is not None
            state.beast.hurt_until = payload["until"]
        case "companion_hurt" | "companion_tended":
            next(n for n in state.npcs if n.id == payload["npc"]).hurt_until = payload["until"]
        case "companion_warned":
            assert state.companion is not None
            state.companion.warned = payload["stage"]
        case "companion_left_behind":
            assert state.companion is not None
            state.companion.search_until = payload["until"]
        case "companion_searched":
            assert state.companion is not None
            state.companion.searched_on = payload["day"]
            if payload["found"]:
                state.companion.search_until = None
        case "companion_parted":
            state.companion = None
            if state.fight is not None:
                _out_of_fight(state, None if payload.get("beast") else payload["npc"])
            if payload.get("beast"):  # A beast is only ever lost; choosing to go on without it is a wait.
                state.beast, state.beast_lost_day = None, payload["day"]
            elif payload["reason"] == "lost":
                next(n for n in state.npcs if n.id == payload["npc"]).gone = True
        case "npc_introduced":
            state.npcs.append(Npc(**payload))
            if payload.get("kept_in") and not payload.get("remembers"):
                _guest_met(state, payload)
        case "person_talks":
            next(n for n in state.npcs if n.id == payload["id"]).talks = payload["talks"]
        case "disposition_changed":
            person = next(n for n in state.npcs if n.id == payload["id"])
            person.disposition, person.trust = payload["to"], TRUST_FLOORS[payload["to"]]
            person.warm_day, person.warm_today = state.day, FULL_WARMTH
        case "deed_remembered":
            person = next(n for n in state.npcs if n.id == payload["id"])
            person.deeds.append(
                Remembered(
                    text=payload["text"],
                    up=payload["size"] > 0,
                    day=payload["day"],
                    turn=payload["turn"],
                    touches=payload.get("touches", ""),
                    kind=payload["kind"],
                    moved=payload["delta"],
                )
            )
            person.trust, person.disposition = payload["trust"], payload["to"]
            person.betrayed = payload["betrayed"]
            if payload["size"] > 0 and not payload.get("beyond_day"):
                before = person.warm_today if person.warm_day == payload["day"] else 0
                person.warm_day, person.warm_today = payload["day"], max(before, payload["size"])
        case "spell_worked":
            if "skill" in payload:  # A clean one, since MF16.S4.
                state.last_cast = LastCast(
                    skill=payload["skill"],
                    target=payload["target"],
                    turn=payload["turn"],
                    place=state.place,
                )
        case "lasting_set":
            state.lasting.pop(payload["purpose"], None)
            _all_day_over(state, payload["purpose"])
            state.lasting[payload["purpose"]] = Lasting(
                skill=payload["skill"], target=payload["target"], day=payload["day"]
            )
        case "lasting_spent":
            del state.lasting[payload["purpose"]]
            _all_day_over(state, payload["purpose"])
            _drop_uses(state)
        case "lasting_cleared":
            kept = payload.get("kept", [])
            state.lasting, state.lasting_used = {k: v for k, v in state.lasting.items() if k in kept}, []
            _drop_uses(state)
        case "all_day_set":
            state.all_day = AllDay(**{k: payload[k] for k in ("skill", "target", "purpose")})
        case "all_day_ended":
            state.all_day = None
        case "start_trimmed":  # Made before D-214, and not begun: it starts by the new rule.
            state.one_start = True
            for held in payload["skills"]:
                state.skills.pop(held, None)
                state.skill_rarity.pop(held, None)
            state.style_offered += [first_offer_key(a) for a in payload["affinities"]]
        case "style_offered":
            state.style_offered.append(payload["affinity"])
        case "rare_offered":
            state.rare_offer = list(payload["skills"])
            state.rare_waiting = [i for i in state.rare_waiting if i != payload.get("earned")]
        case "rare_deed_done":
            state.rare_deeds.append(payload["skill"])
            state.rare_waiting.append(payload["skill"])
        case "rare_deed_moot":
            state.rare_waiting.remove(payload["skill"])
        case "hunt_opened":
            state.hunt = Hunt(skill=payload["skill"], turn=payload["turn"])
        case "hunt_step_opened":
            assert state.hunt is not None
            state.hunt.hook, state.hunt.turn, state.hunt.elite = payload["hook_id"], payload["turn"], False
        case "hunt_elite_beaten":
            assert state.hunt is not None
            state.hunt.elite = True
        case "hunt_step_closed":
            assert state.hunt is not None
            state.hunt.hook, state.hunt.turn, state.hunt.lost = None, payload["turn"], not payload["kept"]
            state.hunt.step += bool(payload["kept"])
        case "hunt_ended":
            state.hunt, state.hunt_ended = None, payload["turn"]
            if payload["found"]:
                state.rare_waiting.append(payload["skill"])
            state.hunted = [*(i for i in state.hunted if i != payload["skill"]), payload["skill"]]
        case "rare_declined":
            _pass_rare(state, payload)
            state.rare_offer = []
        case "rare_learned":
            state.rare_known.append(payload["skill"])
            _pass_rare(state, payload)
            state.rare_offer = []
            if payload["ready"]:
                state.rare_ready.append(payload["skill"])
        case "rare_swap_opened":
            state.rare_swap = True
        case "rare_readied":
            state.rare_ready = [i for i in state.rare_ready if i != payload.get("out")] + [payload["skill"]]
        case "rare_used":
            state.rare_spent[payload["skill"]] = state.day
            state.rare_uses[payload["skill"]] = state.rare_uses.get(payload["skill"], 0) + 1
            if state.fight is not None:
                used = state.fight.rare_used
                used[payload["skill"]] = used.get(payload["skill"], 0) + 1
        case "skill_changed":
            state.changes_known.append(payload.get("known", payload["skill"]))
        case "prices_changed":
            state.old_prices = False
        case "bars_changed":
            state.old_bars = False
        case "skill_noted":
            kept = state.skill_notes.get(payload["skill"], {}) | payload["set"]
            state.skill_notes[payload["skill"]] = {k: v for k, v in kept.items() if v is not None}
        case "rare_noted":
            kept = state.rare_notes.get(payload["skill"], {}) | payload["set"]
            state.rare_notes[payload["skill"]] = {k: v for k, v in kept.items() if v is not None}
        case "rare_marked":
            assert state.fight is not None
            marks = state.fight.rare | payload["set"]
            state.fight.rare = {k: n for k, n in marks.items() if n}
            state.fight.held_block = payload.get("block", state.fight.held_block)
        case "own_swap_opened":
            state.own_swap = True
        case "own_kept":
            state.own_kept = payload["path"]
        case "own_early":
            state.own_early = payload["to"]
        case "own_carried":
            state.own_carried = list(payload["paths"])
        case "rival_chosen":
            state.rival_god = payload["god"]
        case "rival_introduced":
            state.rival_class = payload.get("class_id")
            state.rival_affinities = payload.get("affinities", [])
        case "rival_magic_set":  # A save from before D-293 gave them a class; an affinity game has none.
            state.rival_class, state.rival_affinities = None, payload["affinities"]
            for person in state.npcs:
                if person.id == payload["npc"]:
                    person.role = payload["role"]
        case "rival_rumoured":
            state.rumours.append(payload["text"])
            state.rival_rumour_day, state.rival_rumours = payload["day"], state.rival_rumours + 1
        case "location_introduced":
            state.locations.append(Location(**payload))
        case "actions_suggested":
            state.suggested = [Action(**a) for a in payload["actions"]]
            state.odds_shown, state.odds_seen, state.mods_seen = [], {}, {}
            state.asides = payload.get("asides", 0)
            state.no_roll, state.no_time = payload.get("no_roll", 0), payload.get("no_time", 0)
            state.placed = list(payload.get("placed", state.placed))
            state.spot = payload.get("spot", state.spot)
            if "small" in payload:
                state.small = [*state.small, Small(**payload["small"])][-MOST_SMALL:]
            state.scene_need = payload.get("scene_need", state.scene_need)
        case "scene_pressed":
            state.pressed = payload["count"]
        case "gains_noted":
            state.gains_untold = list(payload["gains"])
        case "day_away" | "quiet_day":
            state.days_away += 1
            state.came_up = [*(k for k in state.came_up if k not in payload["keys"]), *payload["keys"]]
        case "lapses_noted":
            state.lapsed = list(payload["lapsed"])
        case "morning_begun":
            state.fall_waits = True
        case "fall_told":
            state.fall_waits = False
        case "fight_over":
            state.fought = payload["turn"]
        case "pointed_out":
            state.pointed.append(payload["item"])
        case "hour_told":
            state.woke_at = None
            state.hour_told = HourTold(
                said=payload["said"], minutes=payload["minutes"], in_pass=payload.get("pass", "")
            )
        case "teachers_unsaid":
            state.teachers_unsaid = payload["scenes"]
        case "moment_told":
            state.moment = Moment(**payload)
            there = {card.name for card in state.moment.here}
            for person in state.npcs:
                if person.name in there:
                    person.seen = state.moment.turn
            new = [p.name for p in state.moment.here if p.role and p.name not in state.strangers]
            state.strangers = [*state.strangers, *new][-MOST_STRANGERS:]
        case "thing_given":  # A thing told of again keeps its place, with the new words.
            told = Given(**payload)
            if all(g.name != told.name for g in state.given):
                state.given.append(told)
            state.given = [told if g.name == told.name else g for g in state.given]
        case "thing_gone":
            state.given = [g for g in state.given if g.name != payload["name"]]
        case "way_shown":
            state.way_shown = {payload["thread"]: payload["menus"]}
            if "rests" in payload:
                state.way_shown = {}
                state.way_rests[payload["thread"]] = payload["rests"]
        case "way_woken":
            state.way_shown.pop(payload["thread"], None)
            state.way_rests.pop(payload["thread"], None)
        case "way_taken":
            state.way_shown = {}
            state.way_rests.pop(payload["thread"], None)
            if state.story is not None and payload["thread"] == f"story:{state.story.id}":
                state.story.moved = payload.get("turn", state.story.moved)
        case "odds_shown":
            state.odds_shown = list(payload["actions"])
            state.odds_seen = {n: chance for n, chance in payload.get("seen", [])}
            state.mods_seen = {n: [(name, by) for name, by in found] for n, found in payload.get("mods", [])}
        case "tool_call_dropped" | "refusals_counted":  # A record of the narrator's misses, not state.
            pass
        case "secret_released":
            if payload["id"] not in state.released:
                state.released.append(payload["id"])
        case str() if type_.startswith(rare_story_state.PREFIX):
            rare_story_state.fold(state, type_, payload)
        case _:
            raise ValueError(f"unknown event type: {type_}")


def _wake(state: GameState, story: str) -> None:
    """A story that moved no longer rests, and its menus are counted afresh (D-236)."""
    state.way_shown.pop(f"story:{story}", None)
    state.way_rests.pop(f"story:{story}", None)


def _enter_region(state: GameState, region: str) -> None:
    """Coming back to a region wakes the threads that rested until then (D-225)."""
    if region != state.region:
        state.way_rests = {t: home for t, home in state.way_rests.items() if home != region}
    state.region = region


def _drop_uses(state: GameState) -> None:
    """A suggested check that leaned on a lasting spell goes on without it once the spell has ended."""
    for action in state.suggested:
        if action.check and action.check.get("uses") and action.check["uses"] not in state.lasting:
            action.check["uses"] = None


def _all_day_over(state: GameState, purpose: str) -> None:
    """The lasting spell of this purpose is gone: if it was the one made to last, that is over."""
    if state.all_day is not None and state.all_day.purpose == purpose:
        state.all_day = None


def _fighter(state: GameState, payload: dict[str, Any]) -> Ally:
    """Whom an event in the fight is about: `other` is the id of one past the first (MF22.S14)."""
    assert state.fight is not None and state.fight.ally is not None
    if payload.get("other") is None:
        return state.fight.ally
    return next(a for a in state.fight.more_allies if a.npc == payload["other"])


def _out_of_fight(state: GameState, npc: str | None) -> None:
    """One who fought beside the character no longer does; None is the beast. The next takes their place."""
    assert state.fight is not None
    left = [a for a in state.fight.beside if a.npc != npc]
    state.fight.ally, state.fight.more_allies = (left[0], left[1:]) if left else (None, [])


def _styles_kept(state: GameState, allies: Iterable[Ally]) -> None:
    for ally in allies:
        for person in state.npcs:
            if person.id == ally.npc and ally.guest:
                person.fights_as = ally.style


def _ally_part(ally: Ally, p: dict[str, Any]) -> None:
    """A skill's part for the companion (MF.S6c). One of the same kind replaces the last."""
    match p["part"]:
        case "mend":
            ally.hits_left += p["hits"]
        case "raise":
            ally.hits_left, ally.raised = p["hits"], True
        case "shield":
            ally.shield = p["blows"]
        case "take":
            ally.take_percent, ally.take_blows = p["percent"], p["blows"]
        case "steady":
            ally.steady, ally.steady_left = p["amount"], p["exchanges"]
        case "sharpen":
            ally.sharpen_left = p["exchanges"]
        case "again":
            ally.again += 1


def _paid(state: GameState, pool: str | None, amount: int) -> None:
    """What this exchange has taken from a pool so far: a pool that paid gets nothing back at its end."""
    if state.fight is not None and pool and amount:
        state.fight.paid[pool] = state.fight.paid.get(pool, 0) + amount


def _ally_trait(state: GameState, ally: Ally, p: dict[str, Any]) -> None:
    match p["kind"]:
        case "bulwark":
            ally.guarded = p["on"]
        case "edge":
            ally.hits_left, ally.touched = ally.hits_left + p["hits"], True
            state.mana_spent += p["mana"]
        case "rally":
            ally.rallied, ally.again = True, ally.again + 1


def _ally_tick(ally: Ally) -> None:
    ally.again, ally.touched = 0, False
    ally.steady_left = max(0, ally.steady_left - 1)
    ally.sharpen_left = max(0, ally.sharpen_left - 1)


def _hold_values(state: GameState, payload: dict[str, Any]) -> None:
    person = next(n for n in state.npcs if n.id == payload["npc"])
    person.cares, person.cannot_stand = payload["cares"], payload["cannot_stand"]


def replay(events: Iterable[EventRecord], start: GameState | None = None) -> GameState:
    state = own_copy(start) if start else GameState()
    for type_, payload in events:
        apply_event(state, type_, payload)
    return state
