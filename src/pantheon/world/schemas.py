"""Pydantic models for the tables in world/data/ (GAME-04: content is data)."""

from __future__ import annotations

from functools import cached_property
from typing import Any, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pantheon.world.lookup import once, once_for, row_of
from pantheon.world.names import foe_words, name_words

Stat = Literal["vigor", "agility", "intellect", "resolve", "presence"]
Rarity = Literal["common", "uncommon", "rare", "epic", "legendary", "mythic", "divine"]
RARITIES: tuple[Rarity, ...] = ("common", "uncommon", "rare", "epic", "legendary", "mythic", "divine")
_ID = r"^[a-z][a-z0-9_]*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class God(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    affinities: tuple[str, str]
    favoured_classes: tuple[str, ...]
    first_oath: str
    factions: tuple[str, ...] = ()  # Factions whose witnessed deeds count toward this god's notice (D-059, A9).


class Affinities(_Strict):
    basic: tuple[str, ...]
    rare: tuple[str, ...]
    sealed_rare_slots: int = Field(ge=0)
    names: dict[str, str] = Field(default_factory=dict)  # Shown names that differ from the id (D-088).
    # These four come from `world/data/affinities/` (MF15, D-247; `world/new_affinities.py`).
    later: tuple[str, ...] = ()  # The open ones among `basic` and `rare`: on the affinity rules alone.
    closed: tuple[str, ...] = ()  # Listed, not built: no rule, roll, offer or screen knows them.
    about: dict[str, str] = Field(default_factory=dict)
    colours: dict[str, tuple[str, int]] = Field(default_factory=dict)  # What Light's colours take from each.

    def all_named(self) -> tuple[str, ...]:
        return self.basic + self.rare

    def basic_on(self, affinity_rules: bool) -> tuple[str, ...]:
        """The basic ones of a ruleset: the class rules keep those they were written for."""
        return self.basic if affinity_rules else tuple(a for a in self.basic if a not in self.later)

    def label(self, affinity: str) -> str:
        """The name players read: `names` if it has one, else the id capitalised. Saves keep the id."""
        return self.names.get(affinity, affinity.capitalize())


class Mixes(_Strict):
    """What a mix of awake affinities is called (D-215). `engine/mixes.py` builds a name from these."""

    pairs: dict[str, dict[str, str]]  # Each affinity to those after it in `affinities.yaml` order.
    trios: tuple[tuple[tuple[str, str, str], str], ...]
    adds: dict[str, str]  # What a further affinity adds: "of Embers".


GiftKind = Literal[
    "regen",
    "reroll",
    "check_bonus",
    "intent_sight",
    "harvest",
    "first_strike",
    "item",
    "mend_boost",
    "story",
    "privilege",
    "skill_line",
    "class_option",
    "companion",
]
OathLevel = Literal["sworn", "favoured", "chosen"]
OATH_LEVELS: tuple[OathLevel, ...] = ("sworn", "favoured", "chosen")


class Gift(_Strict):
    """One reward of an Oath at one level (D-059). `text` is the line the sheet and the prompt show."""

    id: str = Field(pattern=_ID)
    name: str
    kind: GiftKind
    params: dict[str, int | str | bool] = Field(default_factory=dict)
    text: str


class OathGifts(_Strict):
    sworn: tuple[Gift, ...] = ()
    favoured: tuple[Gift, ...] = ()
    chosen: tuple[Gift, ...] = ()

    def at(self, level: OathLevel) -> tuple[Gift, ...]:
        return {"sworn": self.sworn, "favoured": self.favoured, "chosen": self.chosen}[level]


class Oath(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    god: str
    affinity: str
    perk: str  # Old saves only; no longer shown (D-059).
    burden: str
    gifts: OathGifts = OathGifts()
    tests: tuple[str, ...] = ()  # Burden test situations (S5).
    line: str | None = None  # The god's skill line, filled by the magic canon batches.


class OathTerms(_Strict):
    """Oath numbers (D-060 A1 to A9), first guesses tuned in play."""

    notice_standing: int = Field(ge=0)
    favoured_standing: int = Field(ge=0)
    chosen_standing: int = Field(ge=0)
    chosen_min_tier: int = Field(ge=1)
    breach_standing: int = Field(ge=0)
    atonement_days: int = Field(gt=0)
    offer_days: int = Field(gt=0)
    trial_retry_days: int = Field(gt=0)
    request_days: int = Field(gt=0)
    favour_min_days: int = Field(ge=0)
    test_first_days: int = Field(gt=0)
    test_every_days: int = Field(gt=0)
    test_days: int = Field(gt=0)
    refusal_days: int = Field(ge=0)
    max_oaths: int = Field(default=2, ge=1)


class ClassPath(_Strict):
    """One of a base class's three sub-paths, picked at level 5 (D-099 (2); docs/specs/skills-rework.md)."""

    id: str = Field(pattern=_ID)
    name: str
    style: str  # One line on how the path plays.


class BaseClass(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    primary: Stat
    secondary: Stat
    fragments_to_fuse: int = Field(default=3, ge=1)
    trait: str = ""  # The signature trait, as worded in world/power_tiers.md.
    blurb: str = ""  # One line on how the class feels to play, for the character page.
    affinity: str | None = None  # Opened at rank 1 when the class is chosen (D-087); Attuned opens its own.
    paths: tuple[ClassPath, ...] = ()  # Exactly 3 once the class has skills (D-099); the loader checks.


Form = Literal["bolt", "ward", "wall", "sense", "mend", "bind", "shape", "strike", "guard", "move"]
FORMS: tuple[Form, ...] = ("bolt", "ward", "wall", "sense", "mend", "bind", "shape", "strike", "guard", "move")


class FormRule(_Strict):
    """What a skill's form does in a fight: the move it rides (`none`: Shape, which works only outside fights)."""

    id: Form
    move: Literal["attack", "guard", "flee", "cast", "none"]


class SizeRow(_Strict):
    """How big a form's effect is at one rarity (docs/specs/magic.md A1)."""

    extra_targets: int = Field(ge=0)
    ward_bonus: int = Field(ge=0)
    move_bonus: int = Field(ge=0)
    mend_percent: int = Field(ge=0)
    sense_bonus: int = Field(ge=0)
    condition_exchanges: int = Field(ge=1)


class Sizes(_Strict):
    rows: dict[Rarity, SizeRow]
    tier_step: int = Field(ge=0)  # Added per tier above 1 to ward, move, mend and sense.

    @model_validator(mode="after")
    def _every_rarity_has_a_row(self) -> Sizes:
        missing = [r for r in RARITIES if r not in self.rows]
        if missing:
            raise ValueError(f"sizes: no row for {missing}")
        return self


class Way(_Strict):
    """One way a skill can grow (D-258). What it does is in `engine/skill_growth.py` and where the fight asks."""

    id: str
    name: str
    text: str  # On the card: `{percent}`, `{more}` and `{affinity}` are filled in.
    fits: tuple[str, ...]  # Any one of `skill_growth.FITS`.
    did: str = ""  # What the player did with the skill that offers it first; none: it is only ever drawn.
    deed: str = ""  # What `did` counts, where that is not the way's own id (`skill_growth.deeds`, D-325).
    by_form: dict[str, str] = Field(default_factory=dict)  # The text for a skill of that form, if it differs.
    percent: int = Field(default=100, ge=1)
    affinity: str | None = None  # Only for skills of this affinity (MF18.S7e, `engine/own/ways.py`).
    skill: str | None = None  # Only for this skill, in place of all others (D-317, `engine/own/skill_ways.py`).
    outside: str = ""  # What an affinity's or a skill's own way does outside fights, where `text` is for fights.
    params: dict[str, int] = Field(default_factory=dict)  # Its numbers, which also fill the gaps of a text.
    says: dict[str, str] = Field(default_factory=dict)  # The words of a choice it leaves, and what each does.
    told: bool = False  # It works by itself outside fights too, so the narrator reads its text.
    again: bool = False  # It may be taken more than once, and fills a place when too few others fit.
    late: bool = False  # Only ever the last growth, from Tier `last_from_tier` on (D-269).


class Technique(_Strict):
    """One more trick that a skill gets by itself once it has grown often enough (D-268, D-270). What it does is
    in the skill's own rule; `engine/techniques.py` says when."""

    skill: str
    name: str
    text: str  # On the card: its `params` are filled in.
    params: dict[str, int] = Field(default_factory=dict)


class SkillGrowth(_Strict):
    """When a skill grows, and the ways it can (docs/specs/skill-growth.md, D-258)."""

    uses: tuple[int, ...]
    last_from_tier: int = Field(ge=1)
    a_day: int = Field(ge=1)
    ways: int = Field(ge=1)
    least: int = Field(ge=1)
    name_after: int = Field(ge=1)
    technique_after: int = Field(default=2, ge=1)
    rows: tuple[Way, ...]
    techniques: tuple[Technique, ...] = ()  # From Tier `last_from_tier` on, after `technique_after` growths.

    def way(self, way_id: str) -> Way:
        return next(w for w in self.rows if w.id == way_id)

    @model_validator(mode="after")
    def _in_order(self) -> SkillGrowth:
        if list(self.uses) != sorted(set(self.uses)):
            raise ValueError("skill_growth: uses must rise")
        if len({w.id for w in self.rows}) != len(self.rows):
            raise ValueError("skill_growth: two ways with one id")
        return self


class SkillEvolution(Way):
    """What a skill, or two together, may become at a Trial (MF23.S6, D-327). Its rule is in
    `engine/own/evolutions.py`, and who is offered it in `engine/evolutions.py`. It is no growth."""

    skills: tuple[str, ...] = Field(min_length=1, max_length=2)  # Two: it joins them. Words go with the first.
    kind: Literal["further", "new", "joined"]  # The skill's purpose taken further, or turned on something new.

    @model_validator(mode="after")
    def _joins_two(self) -> SkillEvolution:
        if (len(set(self.skills)) == 2) != (self.kind == "joined"):
            raise ValueError(f"evolution {self.id}: a joined one names two skills, any other names one")
        return self


class SkillEvolutions(_Strict):
    """Evolutions for characters with affinities (docs/specs/evolutions.md)."""

    from_level: int = Field(ge=1)  # The player picks the two skills from here on.
    from_tier: int = Field(ge=2)  # The choice opens once the Trial has brought this Tier.
    shown: int = Field(ge=2)  # How many of the most used skills they pick from.
    bonus: int = Field(ge=0)  # To the stat that the evolved skill rolls.
    rows: tuple[SkillEvolution, ...]


class Condition(_Strict):
    """A state on a foe that changes what its shown intent does (magic S1: `held`; S3 the rest)."""

    id: str = Field(pattern=_ID)
    name: str
    effect: Literal["no_blow", "lose_hit", "half_blow", "no_guard", "slowed", "strays", "weakened"]
    applied_by: tuple[str, ...] = ()  # Affinities whose clean Bolt or Strike applies it; Bind applies `held`.
    hit_exchanges: int = Field(default=1, ge=1)  # How long a clean hit's condition lasts (magic S3).
    blow_cut: int = Field(default=0, ge=0)  # Percent points off the foe's blow (`slowed`, `weakened`; D-102).
    check_bonus: int = Field(default=0, ge=0)  # Added to checks against the foe while it lasts (D-102).
    settle_bonus: int = Field(default=0, ge=0)  # Added to talking the foe down alone, never to attacks (D-251).
    ends_on_hit: bool = False  # Ends when the foe takes a hit (`lulled`; D-102).
    verb: str = ""  # What a `lose_hit` foe does as it costs a hit: "burns" (MP.S2).
    then: str | None = None  # The condition it leaves on the foe as it runs out (`away`; MP2.S9).
    then_exchanges: int = Field(default=0, ge=0)
    wakes_to: str | None = None  # What a hit turns it into, for the turns it had left (MF5.S2, D-210).
    strays_into: int = Field(default=0, ge=0)  # The hits a blow that strays costs another foe (MF5.S2).

    @model_validator(mode="after")
    def _a_lost_hit_has_a_verb(self) -> Condition:
        if self.effect == "lose_hit" and not self.verb:
            raise ValueError(f"condition {self.id}: lose_hit needs a verb")
        return self


EffectKind = Literal[
    "condition",
    "extra_hit",
    "ignore_guard",
    "slip",
    "retaliate",
    "drain",
    "regrow",
    "sustain",
    "cleanse",
    "bonus",
    "extra_move",
    "spread",
    "chain",
    "tether",
    "blood_price",
    "sure_flee",
    "story",
    "detonate",
    "execute",
    "steal",
    "trigger",
    "field",
    "summon",
    "overdrive",
    "charge",
    "release",
    "stance",
    "shell",
    "shed",
    "answer",
    "foresee",
    "tie",
    "later",
    "hasten",
    "pass_debt",
    "away",
    "hold",
    "ease",
    "undo",
    "body",
    "mend_body",
    "spend_body",
    "ground",
    "worst",
    "throw",
    "own",
    "narrow",
    "deflect",
]
EFFECT_WHEN = (
    "target_has",
    "target_guarding",
    "foe_element",
    "foe_intent",
    "target_tied",
    "body_stands",
    "ground",
)
PLAIN = "plain"  # What a `ground` effect that ends the ground goes back to (MP2.S12, D-198).
OWN_DOES = (  # What an `own` effect does (MP3).
    "spend_all",
    *("from_hiding", "wake", "swap"),  # Shadow
    *("catch", "drop"),  # Wind
    *("call", "roll"),  # Storm
    *("deepen", "spread_cold", "keep", "thaw"),  # Frost
    *("plant", "harvest", "vine", "strangle"),  # Growth
    "recall",  # Water
    *("burst", "scatter", "rouse"),  # Flame
    *("edge", "plate", "pull"),  # Iron
    *("firm", "waited"),  # Stone
    *("enrage", "devour", "bite"),  # Beast
    *("steady", "surge", "fill", "spill"),  # Life
    *("reveal", "see_blow", "every_colour", "white"),  # Light
    *("plant_thought", "spread_thought", "predict"),  # Mind
    *("inhale", "exhale", "hour", "hasten"),  # Death
    *("lend", "collect", "cut", "brink"),  # Blood
    *("tighten", "snap", "swear", "call_in"),  # Binding
    *("resound", "hold_note", "ring"),  # Song
    *("circle", "every_wish", "leave", "snap_back"),  # Spirit
    *("open", "step", "push", "near"),  # Space
    *("every", "stop", "mend", "hide", "scatter_marks", "cold_arc", "root", "pack", "dawn", "pin", "haunt", "reap", "chain"),  # Joined skills (`engine/own/joined.py`)
    *("water", "draw", "tune", "howl", "stay_wild", "mountain", "temper"),  # The second 20, for a path's own module
    *("trade", "nightmare", "get_up", "rise", "lens", "truth", "blood_oath", "elsewhere", "shine", "hallway"),  # and with a rule of theirs (`engine/own/joined_second.py`)
    "rule",  # An adapted skill's own rule, by its id (MF7, `engine/own/adapted_s1.py` and its kin)
)
LATER_DOES = ("hits", "heal", "pay")  # What a `later` effect may do when it lands (MP2.S9, D-198).
TIE_SHARES = ("hits", "conditions", "bleeding")  # What passes between tied foes (MP2.S8, D-198).


class StanceStrikers(_Strict):
    """What a stance puts on each foe that strikes the character (MP2.S6, D-198)."""

    condition: str
    exchanges: int = Field(ge=1)


class StanceClimb(_Strict):
    """A bonus that grows with each exchange since the stance was first taken: `by`, `by` more, up to `to`."""

    stat: Literal["attack", "defence"]
    by: int = Field(ge=1)
    to: int = Field(ge=1)


class StanceSide(_Strict):
    """One way a `stance` can stand (MP.S2, D-180): what it gives, the count it builds or spends, and the
    moves it bars. A stance with two sides turns from one to the other; one with a single side ends."""

    name: str
    gives: dict[Literal["attack", "defence"], int] = Field(default_factory=dict)
    gain: str | None = None  # A count that rises by 1 at each exchange's end.
    spend: str | None = None  # A count a clean hit spends 1 of, for 1 more hit.
    bars: tuple[Literal["mana", "guard"], ...] = ()
    sure_flee: bool = False
    strikers: StanceStrikers | None = None
    pays: int = Field(default=0, ge=0)  # Percent of max HP lost at each exchange's end, never the last HP.
    heals: int = Field(default=0, ge=0)  # Percent of max HP back at each exchange's end.
    no_heal: bool = False  # No HP comes back from any source while it is up.
    climbs: StanceClimb | None = None
    keeps: str | None = None  # A count that a turn spent guarding does not cost (MP3.S1).
    adjective: bool = False  # Its name says how the character is: "You are Lit", not "The Bear comes in".


class Effect(_Strict):
    """One element signature: an effect kind with numbers for a Common skill (docs/specs/skills-rework.md).

    Each rarity row above Common and each insight level adds `grows` once (Sizing)."""

    id: str = Field(pattern=_ID)
    affinity: str
    name: str
    kind: EffectKind
    params: dict[str, str | int | dict[str, str | int | bool | list[str]] | list[StanceSide]] = Field(
        default_factory=dict
    )
    grows: dict[str, int] = Field(default_factory=dict)


class GroundMark(_Strict):
    """A condition a ground puts on a foe, and for how many exchanges."""

    condition: str
    exchanges: int = Field(ge=1)


class GroundFeed(_Strict):
    """More hits for a clean hit of one affinity."""

    affinity: str
    hits: int = Field(ge=1)


class GroundTouch(GroundMark):
    """What a clean hit of one affinity leaves on its foe."""

    affinity: str


class GroundHold(GroundMark):
    """What every foe gets at the end of each `every`th exchange, counted from the one it was laid in."""

    every: int = Field(ge=1)


class GroundSkills(_Strict):
    """A bonus on every check made with a skill of one affinity."""

    affinity: str
    bonus: int


class TrickFit(_Strict):
    """How hard a trick is that fits its moment well, fairly or poorly (D-254)."""

    difficulty: Literal["routine", "hard"]
    bonus: int = Field(default=0, ge=0)


class TrickResult(_Strict):
    """What a trick in a fight may do (MF16.S2, D-254), and its words for the player."""

    name: str
    now: str  # After the foe's name, once it is done: "is knocked down".
    was: str  # The same later, on a card; a whole sentence for one that acts on no foe (D-265).
    used: str  # What works once a fight: "knocking down".
    says: str  # What it means; empty for the ground, whose own row says it.
    card: str = ""  # What the card says of one that acts on no foe.
    on_foe: bool = False
    condition: str | None = None
    walls: bool = False  # Cut off, as the foes behind Split the Field's wall.
    lasts: dict[Literal["minion", "standard", "elite"], int] = Field(default_factory=dict)
    extra_hit: bool = False
    stops: int = Field(default=0, ge=0, le=100)
    next_roll: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _on_a_foe_it_lasts(self) -> TrickResult:
        acts = bool(self.condition) != self.walls
        if self.on_foe != acts or self.on_foe != (len(self.lasts) == 3):
            raise ValueError(f"trick {self.name}: on a foe it is a condition or a wall, with its turns by threat")
        return self


class FightTricks(_Strict):
    """`world/data/fight_tricks.yaml`."""

    fits: dict[Literal["good", "fair", "poor"], TrickFit]
    results: dict[str, TrickResult]


class WeatherRow(_Strict):
    """A weather that Choose the Weather can set over a region (D-208)."""

    name: str  # "Hard rain".
    says: str  # What it does, for the player.
    ground: str | None = None  # What a fight under the sky starts on; none: plain ground.
    roads_closed: bool = False


class GroundRow(_Strict):
    """What the ground does in a fight (MP2.S12, D-198). Everything but the words may be left out."""

    name: str  # "Icy ground".
    says: str  # What it does, for the player.
    gone: str  # The Ledger's words when it ends.
    miss_one_in: int = Field(default=0, ge=0)  # A foe's blow misses one time in this many; 0: never.
    misses: str = ""  # How such a foe reads, after its name.
    flee: int = 0  # Added to the character's roll to flee.
    skills: GroundSkills | None = None
    feeds: GroundFeed | None = None
    marks: GroundTouch | None = None
    bars: str | None = None  # A condition no foe can get on it.
    holds: GroundHold | None = None
    guard_heals: int = Field(default=0, ge=0)  # Percent of max HP, each turn the character guards.
    guard_defence: int = Field(default=0, ge=0)  # Percent points off each blow then.
    strikers: GroundMark | None = None  # On each foe that strikes while the character guards.
    ended_by: str | None = None  # The affinity whose clean hit ends it; none: only another ground does.
    burst: GroundMark | None = None  # What every foe gets when it is ended so.
    worst: GroundMark | None = None  # What Slam to the Ground does on it, if not the same as on plain ground.

    @model_validator(mode="after")
    def _a_miss_has_words(self) -> GroundRow:
        if bool(self.miss_one_in) != bool(self.misses):
            raise ValueError(f"ground {self.name}: a blow that misses says how")
        return self


class Count(_Strict):
    """A number a fight builds up and spends, such as icicles (MP.S1, D-180); it ends with the fight."""

    name: str  # How several of it read: "Icicles".
    one: str  # How one reads, in lower case: "icicle".
    max: int = Field(ge=1)
    start: int = Field(default=0, ge=0)  # Held as a fight begins by who can both build it and throw it.
    gains: str = ""  # What a stance that builds it does, for its words: "gathers water".

    @model_validator(mode="after")
    def _starts_within(self) -> Count:
        if self.start > self.max:
            raise ValueError(f"count {self.one}: starts above its most")
        return self

    def said(self, n: int) -> str:
        return f"{n or 'no'} {self.one if n == 1 else self.name.lower()}"


class OwnThing(_Strict):
    """A path: something one affinity has that no other does. It may have two (MP3, D-199,
    `world/data/own_things.yaml`). `engine/own/` holds the rule, by `id`; the numbers are here."""

    id: str = Field(pattern=_ID)
    affinity: str
    order: Literal[1, 2] = 1  # Which of its affinity's paths it is.
    name: str
    stock: str | None = None  # The count its rule moves (`counts.yaml`).
    skills: tuple[str, ...] = Field(min_length=1)  # Learning one of these starts the path.
    older: tuple[str, ...] = ()  # Those of them that work without the rule, being older than it.
    offer: tuple[str, ...] = ()  # The Common ones a full rest offers, once.
    step: Literal["", "any", "later"] = ""  # Whether a Talent can move it one step (`Path.step`, MP3.S13):
    # at any time, or later than a fight's start, when there is nothing to move yet.
    second_affinity: bool = False  # Open only to a character with another affinity too.
    params: dict[str, int] = Field(default_factory=dict)
    short: str = ""  # The same in one line without numbers, for choosing (D-203). A joined skill's row has none.
    text: str  # The rule as the player reads it.
    meets: str = ""  # What both paths of the affinity do together, on one row of the two.


class ElementRow(_Strict):
    """What a foe of one affinity is weak to (+1 hit) and resists (-1 hit, never below 1) (magic S3)."""

    weak_to: tuple[str, ...] = ()
    resists: tuple[str, ...] = ()


class Pair(_Strict):
    """A hit of `affinity` on a foe with `condition` adds a hit; `ends` takes the condition off (magic S3)."""

    id: str = Field(pattern=_ID)
    condition: str
    affinity: str
    ends: bool = False


class Elements(_Strict):
    affinities: dict[str, ElementRow]
    pairs: tuple[Pair, ...] = ()


class BacklashRow(_Strict):
    """One row of the backlash table's lesser band, by `roll - chance` (docs/specs/magic.md J6, A8)."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    id: Literal["hp_loss", "strain", "exhausted"]
    low: int = Field(alias="from", ge=1)
    high: int = Field(alias="to", ge=1)
    percent: int = Field(default=0, ge=0)  # hp_loss: share of max HP lost.
    amount: int = Field(default=0, ge=0)  # strain: taken off the move's stat.
    floor: int = Field(default=0, le=0)  # strain: the lowest a stat's strain goes.


class Backlash(_Strict):
    """What overspending costs the body: an Injury at or below D-009's chance, then the lesser band's rows."""

    lesser_band: int = Field(ge=0)
    rows: tuple[BacklashRow, ...]
    default_flavour: str
    flavour: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _rows_cover_the_band(self) -> Backlash:
        expected = 1
        for row in self.rows:
            if row.low != expected or row.high < row.low:
                raise ValueError(f"backlash: row {row.id} must start at {expected}")
            expected = row.high + 1
        if expected != self.lesser_band + 1:
            raise ValueError(f"backlash: rows must end at lesser_band {self.lesser_band}")
        return self

    def row_at(self, over: int) -> BacklashRow | None:
        return next((r for r in self.rows if r.low <= over <= r.high), None)


class LongPart(_Strict):
    """One turn of a long version (MF5, D-210): what it does, in data, and `says`, the same in plain words."""

    says: str
    hits: int = Field(default=0, ge=0)  # On every foe within reach. Only as it lands.
    aimed: int = Field(default=0, ge=0)  # More hits on the foe it is aimed at. Only as it lands.
    condition: str | None = None  # On every foe within reach, for `turns`, this one counted.
    turns: int = Field(default=1, ge=1)
    ground: str | None = None  # The ground it lays.
    blown: int = Field(default=0, ge=0)  # Turns every foe is far off, this one counted.
    effects: tuple[str, ...] = ()  # The signatures it puts on the character.
    pierces: bool = False  # Its hits go through a guard. Only as it lands.
    routs: bool = False  # The weakest foe that is no elite runs for good. Only as it lands.
    rusher: str | None = None  # On the foe that rushes, for this turn. Only while casting.
    eases: int = Field(default=0, ge=0, le=100)  # The percent it stops of every blow. Only while casting.
    aside: int = Field(default=0, ge=0)  # Blows it turns aside. Only while casting.


class Long(_Strict):
    """A skill's long version: cast over two turns, once a fight, at the short one's cost."""

    casting: LongPart
    lands: LongPart


class WeaponMagic(_Strict):
    """What a skill does to the weapon in hand, beyond its own attack (D-306, D-308): it makes one, or it
    sharpens the one there is. Every rule reads it from here, so a third such skill is a row of data."""

    makes: tuple[str, ...] = ()  # The shapes the player chooses from; none: it sharpens.
    hit: int = Field(default=0, ge=0)  # Hundredths to hit with what it makes, as an item's `attack_bonus`.
    damage: int = Field(gt=0)  # What the made weapon, or the edge, adds to a hit.
    second: int = Field(default=0, ge=0, le=100)  # The percent of it that a second made weapon adds (D-319).
    cover: int = Field(default=0, ge=0, le=100)  # How many percent less attacks do past a made shield.
    attacks: int = Field(default=0, ge=0)  # How many more weapon attacks an edge lasts.
    grows_with: Literal["vigor", "agility", "intellect", "resolve", "presence"]
    grows_from: int = Field(gt=0)  # 1 more damage here, and 1 more for each `grows_each` after it,
    grows_each: int = Field(gt=0)
    grows_most: int = Field(ge=0)  # up to this much.

    @model_validator(mode="after")
    def _makes_or_sharpens(self) -> WeaponMagic:
        if bool(self.makes) == bool(self.attacks):
            raise ValueError("a weapon skill makes a weapon or sharpens one: give makes or attacks")
        return self


class Skill(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    affinity: str | None = None
    rarity: Rarity
    form: Form | None = None  # Optional so test fixtures load; the loader rejects a canon skill without one.
    classes: tuple[str, ...] = ()
    pool: Literal["mana", "stamina"] | None = None
    cost: int = Field(default=0, ge=0)
    cooldown: int = Field(default=0, ge=0)
    blurb: str = ""  # One line of flavour, shown at the pick (D-087).
    fx: str = ""  # The approved effect text, shown on the sheet (D-098; docs/specs/skills-rework.md).
    can: str = ""  # What it does to the world, for its card alone, never the narrator's brief (D-251; `uses.py`).
    path: str | None = None  # A class path id: offered only to a character on that path (D-099 (2)).
    cut: bool = False  # Never offered or taught by a shard or discovery; kept if held (D-099 (6)).
    effects: tuple[str, ...] = ()  # 0 to 2 signature ids of the skill's own affinity (`effects.yaml`; D-102).
    tier: int = Field(default=1, ge=1, le=8)  # The tier whose class offers hold it (D-128).
    evolution: str | None = None  # An evolved class id: offered only to that evolution, never by a shard (D-128).
    needs: str | None = None  # A skill to hold before this one is offered, drawn or taught (MP3, D-199).
    affinity_only: bool = False  # Never reaches a character on the class rules (MP3, D-199).
    joins: str | None = None  # The second affinity of a joined skill, which needs and counts as both (MP3, D-199).
    mix: int = Field(default=0, ge=0)  # A play for any mix of this many affinities, which it needs (MF7, D-216).
    leans: str | None = None  # The path to have started before a joined skill is offered (MP3, D-199).
    limit: Literal["fight", "foe", "day", "week"] | None = None  # Used once in each: `engine/limits.py` (D-216).
    long: Long | None = None  # What it does when cast over two turns instead of now (MF5, D-210).
    weapon: WeaponMagic | None = None  # It makes or sharpens a weapon that lasts past the attack (D-306).

    @property
    def affinities(self) -> tuple[str, ...]:
        """Every affinity the skill counts as: none, one, or the two of a joined skill."""
        return tuple(a for a in (self.affinity, self.joins) if a is not None)

    @property
    def rest_only(self) -> bool:
        """Whether only a full rest offers it: a joined skill, or a play for any mix."""
        return self.joins is not None or bool(self.mix)


TalentKind = Literal[
    "discount",
    "extra_target",
    "lingering",
    "wounded_power",
    "first_cast_free",
    "purpose_bonus",
    "second_element",
    "rider",
    "innate",
    "turncoat",
    "last_stand",
    "pool_swap",
    "momentum",
    "riposte",
    "echo",
    "windfall",
    "tradecraft",
    "refund",
    "cure",
    "choose_find",
    "no_waste",
    "once",
    "jump",
    "shade",
    "second_wind",
    "foresight",
    "wild",
    "two_rivers",
    "guest",
    "toll",
    "price_swap",
    "held_spell",
    "own_start",
    "join_free",
    "own_on_miss",
    "own_empty",
    "join_again",
    "own_from_any",
    "own_heal",
    "own_early",
    "own_carry",
    "equal_strength",
    "morning_gift",
    "late_wounds",
    "never_twice",
    "skill_for_life",
    "all_or_nothing",
    "no_wasted_blow",
    "who_is_next",
    "two_at_once",
    "swear_off",
    "deal",
    "truth",
    "befriend",
    "beast_bond",
    "saved_luck",
    "another_way",
    "master_day",
    "hurt_lesson",
    "take_back",
    "half_right",
    "win_room",
    "knows_someone",
    "battle_medic",
    "cutting_words",
    "second_target",
    "push_luck",
    "know_outcome",
    "make_weakness",
    "distrust_magic",
    "useful_curse",
    "small_companion",
    "moving_spark",
    "three_in_row",
    "pay_double",
    "all_mana",
    "keep_guarding",
    "skip_wait",
    "reclaim_power",
    "mix_magic",
    "mana_from_pain",
    "magic_weapon",
    "one_for_all",
    "parting_sting",
    "set_up_first",
    "learn_blow",
    "follow_trick",
    "talk_fight",
    "quick_drink",
    "talent_and_spell",
    "save_talent",
    "borrowed_talent",
    "take_time",
    "quick_recovery",
    "rumour",
    "want",
    "friend",
    "leave_spell",
    "unique",
]
TALENT_PARAMS: dict[str, frozenset[str]] = {
    "unique": frozenset({"moment", "change", "gift", "once", "text"}),
    "discount": frozenset({"target", "percent"}),
    "extra_target": frozenset({"forms", "count"}),
    "lingering": frozenset({"exchanges"}),
    "wounded_power": frozenset({"bonus"}),
    "first_cast_free": frozenset({"casts"}),
    "purpose_bonus": frozenset({"purpose", "bonus"}),
    # Rule kinds (docs/specs/talent-kinds.md, D-079): each carries its growth keys at their base value.
    "second_element": frozenset({"from", "also", "both_ways"}),
    "rider": frozenset({"forms", "adds", "size_step"}),
    "innate": frozenset({"purpose", "words", "uses"}),
    "turncoat": frozenset({"skills"}),
    # The Soon kinds (D-084): Unfallen and Iron Breath.
    "last_stand": frozenset({"saves"}),
    "pool_swap": frozenset({"pays_from", "no_backlash"}),
    # New rule kinds (D-156). `affinities` ([] for anyone): only skills of these count, and the Talent fits
    # only a character with one of them awake.
    "momentum": frozenset({"per", "cap", "affinities"}),
    "riposte": frozenset({"bonus", "affinities"}),
    "echo": frozenset({"percent", "affinities"}),
    "windfall": frozenset({"rolls", "affinities"}),
    "tradecraft": frozenset({"bonus", "works"}),
    # Talents that do something (docs/specs/talents-rework.md, D-197).
    "refund": frozenset({"target"}),
    "cure": frozenset({"days"}),
    "choose_find": frozenset({"picks"}),
    "no_waste": frozenset(),
    # In fights (MT.S2). `once` is called on with a move, `uses` times a fight; the rest run by themselves.
    "once": frozenset({"act", "uses", "affinities"}),
    "jump": frozenset({"condition"}),
    "shade": frozenset({"affinities"}),
    "second_wind": frozenset(),
    "foresight": frozenset({"ahead"}),
    "wild": frozenset(),
    # Affinities, prices and the day (MT.S3). `rate` is what a point of mana costs: HP, or copper.
    "two_rivers": frozenset(),
    "guest": frozenset(),
    "toll": frozenset({"uses", "hp_percent"}),
    "price_swap": frozenset({"pays", "rate"}),
    "held_spell": frozenset({"spells"}),
    # Talents for the affinities' own things (docs/specs/affinity-own.md, MP3.S13, D-199; `own_talents.py`).
    "own_start": frozenset({"steps"}),
    "join_free": frozenset({"casts"}),
    "own_on_miss": frozenset({"steps"}),
    "own_empty": frozenset({"attack", "defence"}),
    "join_again": frozenset({"uses"}),
    "own_from_any": frozenset({"steps"}),
    "own_heal": frozenset({"percent"}),
    "own_early": frozenset({"bonus"}),
    "own_carry": frozenset({"steps"}),
    # Legendary Talents (docs/specs/legendary-talents.md, D-207). One used once in so many days takes
    # `every_days`, and one that can fall silent `silent_days` (`engine/talent_limits.py`).
    "equal_strength": frozenset(),
    "morning_gift": frozenset(),
    # In fights (MF3.S2.2, `engine/legend_fights.py`). Percents, but for `times` and `most`, which are hits.
    "late_wounds": frozenset(),
    "never_twice": frozenset({"new", "used"}),
    "skill_for_life": frozenset({"uses", "hp_percent"}),
    "all_or_nothing": frozenset({"times", "worse"}),
    "no_wasted_blow": frozenset({"most"}),
    "who_is_next": frozenset(),
    "two_at_once": frozenset({"uses", "second"}),
    "swear_off": frozenset({"bonus", "silent_days"}),
    # People and beasts (MF3.S2.4, `engine/legend_people.py`).
    "deal": frozenset({"every_days", "silent_days"}),
    "truth": frozenset({"every_days"}),
    "befriend": frozenset({"blows", "percent"}),
    "beast_bond": frozenset({"way"}),
    "saved_luck": frozenset(),
    "another_way": frozenset({"every_days"}),
    "master_day": frozenset({"every_days"}),
    "hurt_lesson": frozenset({"every_days"}),
    "take_back": frozenset({"every_days"}),
    # MF7.S5 (docs/specs/pathfinder.md, D-216; `engine/adapted_talents.py`). They don't grow yet.
    "half_right": frozenset(),
    "win_room": frozenset({"every_days"}),
    "knows_someone": frozenset({"every_days"}),
    "battle_medic": frozenset({"uses", "percent"}),
    "cutting_words": frozenset({"uses"}),
    "second_target": frozenset({"uses"}),
    "push_luck": frozenset({"one_in"}),
    "know_outcome": frozenset({"uses"}),
    "make_weakness": frozenset({"uses"}),
    "distrust_magic": frozenset({"part"}),  # One part of so many comes off blows and healing.
    "useful_curse": frozenset({"flee", "turns"}),
    "small_companion": frozenset({"uses", "every_days"}),
    # MF7.S11: plays for a mix of affinities (`engine/mix_talents.py`), which need so many of them awake.
    "moving_spark": frozenset({"uses", "mix"}),
    "three_in_row": frozenset({"uses", "mix"}),
    # MF18.S3c (docs/specs/new-talents.md, D-257; `engine/new_talents.py`, `engine/talents_on_talents.py`).
    "pay_double": frozenset({"uses"}),
    "all_mana": frozenset({"uses", "percent"}),  # Of the full mana, which must be left.
    "keep_guarding": frozenset({"uses"}),
    "skip_wait": frozenset({"uses"}),
    "reclaim_power": frozenset(),
    "mix_magic": frozenset({"percent"}),
    "mana_from_pain": frozenset({"percent"}),
    "magic_weapon": frozenset(),
    "one_for_all": frozenset({"uses"}),
    "parting_sting": frozenset({"percent"}),  # Of a plain attack's damage.
    "set_up_first": frozenset({"uses"}),
    "learn_blow": frozenset(),
    "follow_trick": frozenset(),
    "talk_fight": frozenset({"uses"}),
    "quick_drink": frozenset({"uses"}),
    "talent_and_spell": frozenset({"uses"}),
    "save_talent": frozenset(),
    "borrowed_talent": frozenset(),
    # MF18.S3d: for outside fights (`engine/outside_feats.py`).
    "take_time": frozenset(),
    "quick_recovery": frozenset({"every_days"}),
    "rumour": frozenset({"every_days"}),
    "want": frozenset({"every_days"}),
    "friend": frozenset({"every_days"}),
    "leave_spell": frozenset({"every_days"}),
}
# Those of MF18.S3c: they grow in their two ways alone, never by a tier.
S3C_KINDS = ("pay_double", "all_mana", "keep_guarding", "skip_wait", "reclaim_power", "mix_magic", "mana_from_pain", "magic_weapon", "one_for_all", "parting_sting", "set_up_first", "learn_blow", "follow_trick", "talk_fight", "quick_drink", "talent_and_spell", "save_talent", "borrowed_talent")
# Those of MF18.S3d, which do the same.
S3D_KINDS = ("take_time", "quick_recovery", "rumour", "want", "friend", "leave_spell")
# The kinds that may have no growth yet, besides every Legendary's (D-207, D-216).
UNGROWN = frozenset(
    {"half_right", "win_room", "knows_someone", "battle_medic", "cutting_words", "second_target", "push_luck", "know_outcome", "make_weakness", "distrust_magic", "useful_curse", "small_companion", "moving_spark", "three_in_row", *S3C_KINDS, *S3D_KINDS}
)
PRICES = ("hp", "coin")  # What a `price_swap` pays a mana cost in.
HOLDABLE = ("bolt", "strike", "bind", "sense", "ward", "guard", "wall")  # The forms a `held_spell` holds.
ACTS = ("clean", "open", "swap", "turn", "change", "cow", "trick", "settle", "flee")  # What a `once` does.
# The kinds that work outside fights; every other kind works in them. An offer holds one of each (D-197).
OUTSIDE_KINDS = frozenset(
    {"purpose_bonus", "innate", "tradecraft", "cure", "choose_find", "no_waste", "guest", "toll", "own_early", "deal", "truth", "another_way", "master_day", "half_right", "win_room", "knows_someone", *S3D_KINDS}
)
ANY_PURPOSE = "any"  # An `innate` gift for whichever of GIFT_PURPOSES the scene needs (Lucky Pockets, D-197).
GIFT_PURPOSES = ("open", "find", "cross")
RIDER_ADDS = ("ward", "sense")  # The forms a `rider` Talent can add (D-079).


class UniquePair(_Strict):
    """A moment and a change that make one rule together, in place of their own two and of a gift (D-309)."""

    moment: str
    change: str
    rule: Literal["two_spells"]  # Two spells with one move: `unique/fights.py` and `tools._combine`.
    minutes: int = Field(gt=0)  # How long it waits outside fights. In a fight it works once.
    text: str  # What the player reads,
    limit: str  # and how often.


class Talent(_Strict):
    """One rule of a character's own that changes how their skills work (docs/specs/magic.md A3, A4; D-056)."""

    id: str = Field(pattern=_ID)
    name: str  # A suggestion: the player names their own (A11).
    rarity: Rarity
    kind: TalentKind
    params: dict[str, str | int | list[str]]
    tags: tuple[str, ...] = ()  # Affinities, peoples, classes and origins that make it likelier (A3).
    excludes_trait: str | None = None  # A class id: not offered to that class (its trait already does this).
    offered: bool = True  # False: never drawn, but kept for a character who holds it (D-197).

    pair: UniquePair | None = None  # A unique Talent whose two parts have one rule of their own (D-309).

    @property
    def rule_key(self) -> str:
        """Its kind, or `once:<act>`: Talents with one key work alike and grow alike (D-257)."""
        return f"once:{self.params['act']}" if self.kind == "once" else self.kind

    @model_validator(mode="after")
    def _params_fit_kind(self) -> Talent:
        if set(self.params) != TALENT_PARAMS[self.kind]:
            raise ValueError(f"talent {self.id}: a {self.kind} takes {sorted(TALENT_PARAMS[self.kind])}")
        return self


class GrowthStep(_Strict):
    tiers: tuple[int, ...]
    add: dict[str, int]


class WildRow(_Strict):
    """One thing a `wild` Talent's clean spell may also do (D-197)."""

    id: str = Field(pattern=_ID)
    text: str
    does: Literal["hit", "condition", "mend", "refund", "shade", "hurt"]
    amount: int = 1  # Hits, exchanges, or a percent of max HP.
    condition: str | None = None
    bad: bool = False


class Talents(_Strict):
    talents: tuple[Talent, ...]
    wild: tuple[WildRow, ...] = ()  # Each as likely as any other.
    ways: tuple[str, ...] = ()  # Where an `another_way` comes out, after "it comes out" (D-207).
    growth: dict[TalentKind, tuple[GrowthStep, ...]]  # One facet per tier reached, Tier 2 to 7 (A10).
    featured_kinds: tuple[TalentKind, ...] = ()  # The one swap offer draws only from these (D-079, D-197).
    legend_one_in: int = Field(default=20, ge=1)  # An ordinary first offer holds a Legendary (D-206 (2)).


class TalentWay(_Strict):
    """One of the two ways a kind of Talent grows (D-257). What it does is where the kind's own rule is."""

    text: str
    built: bool = False  # Only a way that does something is offered.
    # The words the player's choice reaches the engine in: `foe` a foe's id, `intent` a move, else itself.
    says: dict[str, str] = Field(default_factory=dict)


class TalentPair(_Strict):
    """Two kinds of Talent that work together, and why, for the third Talent of an offer (D-257)."""

    of: tuple[str, str]
    why: str


class TalentLevels(_Strict):
    """The levels that bring a feat to pick, and those at which one that is held grows."""

    offers: tuple[int, ...]
    grows: tuple[int, ...]


class TalentGrowth(TalentLevels):
    """Feats as a character levels, and how each grows (docs/specs/unique-talents.md, D-261)."""

    before: TalentLevels  # As D-257 had them, for the levels a game reached under it.
    ways: dict[str, tuple[TalentWay, TalentWay]]  # By `Talent.rule_key`.
    marks: dict[str, str]  # By affinity: the condition its mark is, for a skill that leaves none itself.
    pairs: tuple[TalentPair, ...]


class TalentPart(_Strict):
    """A moment or a change of a unique Talent (D-261)."""

    id: str = Field(pattern=_ID)
    name: str
    text: str
    often: bool = False  # A moment that comes many times in a fight.
    strong: bool = False  # A change that, with such a moment, works once a fight.


class TalentParts(_Strict):
    """What one affinity brings to a unique Talent."""

    moments: tuple[TalentPart, TalentPart]
    changes: tuple[TalentPart, TalentPart]
    gifts: tuple[str, str]


class UniqueTalents(_Strict):
    """The parts of the unique Talents (docs/specs/unique-talents.md, D-261)."""

    dealt: bool  # Whether a new character is dealt one.
    taken: tuple[str, ...] = ()  # Pairs, "moment change", whose name the game uses already.
    once: tuple[str, ...] = ()  # Pairs that work once a fight.
    never: tuple[str, ...] = ()  # Pairs that are not dealt.
    repeats: dict[str, str] = Field(default_factory=dict)  # A gift, and the feat that does the same.
    pairs: tuple[UniquePair, ...] = ()  # Pairs with a rule of their own.
    affinities: dict[str, TalentParts]

    @cached_property
    def moments(self) -> dict[str, tuple[str, TalentPart]]:
        """Each moment by its id, with its affinity."""
        return {p.id: (a, p) for a, row in self.affinities.items() for p in row.moments}

    @cached_property
    def changes(self) -> dict[str, tuple[str, TalentPart]]:
        return {p.id: (a, p) for a, row in self.affinities.items() for p in row.changes}

    def works_once(self, moment: str, change: str) -> bool:
        """Whether this pair works once a fight: a strong change with a moment that comes often does."""
        both = self.moments[moment][1].often and self.changes[change][1].strong
        return both or f"{moment} {change}" in self.once

    def gift(self, gift_id: str) -> str | None:
        """The text of a gift, by its affinity and its place: `flame1`."""
        row = self.affinities.get(gift_id[:-1])
        return row.gifts[int(gift_id[-1]) - 1] if row is not None and gift_id[-1] in "12" else None

    @cached_property
    def rows_made(self) -> dict[str, Talent | None]:
        return {}

    def talent(self, talent_id: str) -> Talent | None:
        """The row of the Talent whose id names these three parts: `unique_kind_seed_flame1`."""
        if talent_id not in self.rows_made:
            self.rows_made[talent_id] = self._made(talent_id)
        return self.rows_made[talent_id]

    def _made(self, talent_id: str) -> Talent | None:
        kind, *parts = talent_id.split("_")
        if kind != "unique" or len(parts) != 3:
            return None
        moment, change, gift = parts
        named = {"moment": moment, "change": change, "gift": gift}
        if moment not in self.moments or change not in self.changes or not gift or self.gift(gift) is None:
            return None
        when, then = self.moments[moment][1], self.changes[change][1]
        once = self.works_once(moment, change)
        said = f"When {when.text}, {then.text}{' This works once a fight.' if once else ''}"
        outside = f"Once a day, outside a fight, you can {self.gift(gift)}."
        pair = next((p for p in self.pairs if (p.moment, p.change) == (moment, change)), None)
        if pair is not None:
            once, said, outside = True, pair.text, pair.limit
        return Talent(
            id=talent_id,
            name=f"{when.name} {then.name}",
            rarity="rare",
            kind="unique",
            params={**named, "once": int(once), "text": f"{said} {outside}"},
            offered=False,
            pair=pair,
        )


class RareSkill(_Strict):
    """An Epic or Legendary ability found in play, with a rule of its own (MF4, D-208)."""

    id: str = Field(pattern=_ID)
    name: str
    rarity: Literal["epic", "legendary"]
    affinities: tuple[str, ...] = ()  # One of them at the gate; none named means any awake one.
    text: str
    limit: str  # How often, as the player reads it.
    per_fight: int | None = Field(default=None, ge=1)
    per_rest: int | None = Field(default=None, ge=1)
    every_days: int | None = Field(default=None, ge=1)
    where: Literal["fight", "outside", "both"]
    takes: Literal["free", "move"]  # In a fight: on top of a move, or the whole of it.
    params: dict[str, int | str] = Field(default_factory=dict)
    live: bool = False  # Off until it is built and measured.


class RareGates(_Strict):
    epic: int
    legendary: int

    def of(self, rarity: str) -> int:
        return self.epic if rarity == "epic" else self.legendary


class RareSlots(_Strict):
    epic_per_tier: int = Field(ge=1)
    legendary: int = Field(ge=1)


class HuntPace(_Strict):
    """When hunts come, in turns of play: days pass too unevenly to count by (D-184)."""

    first_turn: int = Field(ge=1)  # No hunt opens before this turn of the game.
    step_gap: int = Field(ge=1)  # From the end of one step to the next.
    next_gap: int = Field(ge=1)  # From the end of one hunt to the next.


class RareSkills(_Strict):
    gates: RareGates
    slots: RareSlots
    offer: int = Field(ge=1)
    finds: dict[Literal["elite", "core", "small_core"], int]  # Percent, for an Epic.
    hunts: HuntPace
    skills: tuple[RareSkill, ...]


class RareDeed(_Strict):
    """What earns one Epic ability (`world/hunts/`), kept from the owner (D-208). Read as a hidden title's is:
    `event` is an engine event type, `when` a condition on it (`engine/deeds.py`)."""

    skill: str = Field(pattern=_ID)
    event: str
    when: str


class HuntStep(_Strict):
    hook: str  # What the narrator brings into play.
    way: str  # How it ends well.
    proof: Literal["check", "elite"]  # What the engine must have seen before the step may end well.


class RareHunt(_Strict):
    """The hunt that leads to one Legendary ability (`world/hunts/`), kept from the owner (D-208)."""

    skill: str = Field(pattern=_ID)
    needs_oath: bool = False  # Only for a character who has sworn an Oath and kept it.
    steps: tuple[HuntStep, HuntStep, HuntStep]


class DiscoveryNeeds(_Strict):
    """What earns a discovery: clean uses of one affinity and form (`martial` for skills with no affinity)."""

    affinity: str
    form: Form
    uses: int = Field(ge=5)  # A6: at least 5 clean uses.


class Discovery(_Strict):
    """A skill offered after the character's own repeated, clean use of a shape of skill (magic S6, J8)."""

    skill: str = Field(pattern=_ID)
    needs: DiscoveryNeeds


class Branch(_Strict):
    """A sub-affinity picked at Tier 2 that strengthens one form of its affinity (magic S7, J9)."""

    id: str = Field(pattern=_ID)
    name: str
    affinity: str
    favours: Form
    modifier: Literal["size_up", "adds_condition"]
    condition: str | None = None  # The condition an `adds_condition` branch's clean hits apply.

    @model_validator(mode="after")
    def _condition_matches_modifier(self) -> Branch:
        if (self.modifier == "adds_condition") != (self.condition is not None):
            raise ValueError(f"branch {self.id}: adds_condition needs a condition, and only it takes one")
        return self


class Title(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    stat: Stat | None = None
    stat_bonus: int = Field(default=0, ge=0)
    check_kind: str | None = None
    check_bonus: int = Field(default=0, ge=0)
    needs_witness: bool = True
    deed: str = ""  # What earned it, as the Ledger tells the player: "for <deed>".
    rare: bool = False  # A hidden title with a larger bonus (D-163).
    event: str | None = None  # Hidden titles only: the event that can earn it, and the condition on it.
    when: str | None = None


class Evolution(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    from_class: str
    primary: Stat
    secondary: Stat
    fragments_to_fuse: int = Field(default=3, ge=1)
    trait: str = ""  # The signature trait, as worded in world/power_tiers.md.
    blurb: str = ""  # One line on how the class feels to play, for the character page.
    needs_affinity: dict[str, int] = Field(default_factory=dict)
    needs_stat: dict[str, int] = Field(default_factory=dict)
    needs_oath: str | None = None
    needs_skill: str | None = None
    needs_title: str | None = None


class PeopleSkill(_Strict):
    """A speciality that only this people can train, for two uses outside fights (D-286)."""

    id: str = Field(pattern=r"^heritage_[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    wider: str = Field(pattern=_ID)  # The speciality anyone can train in its place.
    uses: dict[str, str] = Field(min_length=2, max_length=2)  # Everyday skill to what it is good for.


class PeopleTrait(_Strict):
    """What every character of a people can do from birth (MF21.S6b, D-309; `engine/people_trait.py`)."""

    name: str = Field(min_length=1)
    text: str = Field(min_length=1)  # For the player; `{adds}` is the bonus as the d20 has it.
    can: str = ""  # What they can simply do, for the narrator: it has no number and takes no roll.
    picks: int = Field(default=0, ge=0, le=1)  # More starting skills than others pick.
    bonus: int = Field(default=0, ge=0, le=10)  # In hundredths, outside fights and Trials.
    where: Literal["rift"] | None = None  # It counts on every roll there.
    about: str = ""  # Or only on a check about this, which the check itself says.
    kinds: tuple[str, ...] = ()  # The everyday skills such a check may be; none: any check.

    @model_validator(mode="after")
    def _one_rule(self) -> PeopleTrait:
        if (self.picks > 0) + (self.where is not None) + bool(self.about) != 1:
            raise ValueError(f"trait {self.name}: give it one of picks, where and about")
        if (self.bonus > 0) == (self.picks > 0) or ("{adds}" in self.text) != (self.bonus > 0):
            raise ValueError(f"trait {self.name}: a trait that adds to rolls has a bonus and says it")
        if self.kinds and not self.about:
            raise ValueError(f"trait {self.name}: kinds belong to what it is about")
        return self


class People(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    innate_affinity: tuple[str, ...]
    stat: Stat | Literal["any"]
    rite: str = Field(min_length=1)  # The affinity ruleset's rite, one spoiler-light sentence (MA.S1, D-136).
    custom: str = Field(min_length=1)  # Something anyone may know or try, never a bonus (D-285).
    trait: PeopleTrait
    skill: PeopleSkill


class ExtraAffinities(_Strict):
    """How often a rite wakes a third affinity, the most at a start, each one time in N (D-194, D-217)."""

    more_one_in: int = Field(ge=1)  # The usual rite wakes three; a wild one always does, a twin one never.
    rare_one_in: int = Field(ge=1)  # The third affinity is a rare one.


class AffinityRite(_Strict):
    """The rite's value ranges, inclusive (MA.S1)."""

    innate: tuple[int, int]
    second: tuple[int, int]
    strong: tuple[int, int]  # Both affinities of a twin rite, and a later one that comes out strong (D-217).
    strong_one_in: int = Field(ge=1)  # Each affinity after the first is a strong one.
    hidden_basic: tuple[int, int]
    hidden_rare: tuple[int, int]
    extra: ExtraAffinities


class FatedFloor(_Strict):
    """What a fated start is worth at least: a row of points for each thing counted (D-206)."""

    least: int = Field(ge=0)
    tries: int = Field(ge=1)
    first: dict[int, int]  # By the first affinity's value.
    awake: dict[int, int]  # By how many wake.
    strong: dict[int, int]  # By how many after the first are strong (D-217).
    rare_extras: dict[int, int]  # By how many beyond the first two are rare.
    legends: dict[int, int]  # By how many Talents on offer are Legendary; a unique one has no rarity (D-261).


class FatedRules(_Strict):
    """A fated start's odds, in place of the rite's own (MF3.S1, D-206)."""

    innate: tuple[int, int]
    weaker: dict[Literal["usual", "wild"], tuple[int, int]]  # How many wake beside the two strong (D-221).
    rare_one_in: int = Field(ge=1)  # Each weaker affinity is a rare one.
    legend_one_in: int = Field(ge=1)  # The Talent offer holds a Legendary, counted after the floor (D-207).
    floor: FatedFloor

    @model_validator(mode="after")
    def _every_start_has_points(self) -> FatedRules:
        low, high = self.innate
        floor = self.floor
        most = max(high for _, high in self.weaker.values())
        rows = (
            (floor.first, range(low, high + 1)),
            (floor.awake, range(2, 3 + most)),
            (floor.strong, range(3)),
            (floor.rare_extras, range(1 + most)),
            (floor.legends, range(2)),
        )
        if any(not set(wanted) <= set(row) for row, wanted in rows):
            raise ValueError("the fated floor needs points for everything a fated start can roll")
        return self


class AwakeCap(_Strict):
    base: int = Field(ge=0)
    per_tier: int = Field(ge=1)


class AffinityGrowth(_Strict):
    tenths_per_clean_use: int = Field(ge=0)
    daily_cap_tenths: int = Field(ge=0)


class SkillDeeds(_Strict):
    """The big deeds that pay a new Common skill (MF18.S5, D-256, `engine/big_deeds.py`)."""

    count: int = Field(ge=1)
    thread_turns: int = Field(ge=1)  # A Thread counts once it was open this long.
    job_rank: str  # The lowest rank of a job that counts.


class TaskCount(_Strict):
    """An engine event that counts for a small task, with a condition on it in the reveal-gate language."""

    event: str
    when: str | None = None


class SmallTask(_Strict):
    """One of the Ledger's small tasks (MF18.S8b, D-256, `engine/tasks.py`)."""

    id: str = Field(pattern=_ID)
    name: str
    goal: int = Field(ge=1)
    needs: Literal["weaves", "outside_spell", "tricks", "recipes", "jobs"] | None = None
    pays: tuple[str, ...] = ()  # Item ids; the first of use to the character. None of them: silver.
    counts: tuple[TaskCount, ...] = Field(min_length=1)
    how: str


class LedgerTasks(_Strict):
    held: int = Field(ge=1)
    swaps: int = Field(ge=0)
    silver: int = Field(ge=1)
    rows: tuple[SmallTask, ...]

    def row(self, task_id: str) -> SmallTask | None:
        return next((r for r in self.rows if r.id == task_id), None)


class WeaveTerms(_Strict):
    cost_percent_per_change: int = Field(ge=0)
    risk_percent_per_change: int = Field(ge=0, le=100)
    max_bonus_kind: int = Field(ge=0)
    cast_bonus_per_change: int = Field(ge=0)


class TeacherTerms(_Strict):
    fee_silver_per_day: dict[Rarity, int]
    basic_fee_silver_per_day: int = Field(default=1, ge=0)  # MA.S3b: the cheap learnable basics.
    max_skills: int = Field(ge=1)
    max_rarity_by_npc_tier: tuple[Rarity, ...]


class LessonTerms(_Strict):
    """What a town asks to teach a Common skill, in copper (D-214)."""

    price_cp: int = Field(gt=0)
    everyday_cp: int = Field(gt=0)  # The everyday magic: `GameData.everyday_magic`.


class LastingTerms(_Strict):
    """What a spell cast outside a fight gives while it lasts (MP.S3, D-180; Assumed)."""

    check_bonus: int = Field(gt=0)
    intents: int = Field(gt=0)  # Each foe's next intents a scouted fight shows.


class AffinityRules(_Strict):
    """The affinity ruleset's numbers (`world/data/affinity_rules.yaml`, docs/specs/affinity-magic.md; Assumed)."""

    bands: tuple[int, ...]
    rarity_gate: dict[Rarity, int]
    awake_at: int = Field(ge=1)
    awake_cap: AwakeCap
    value_cap_by_tier: tuple[int, ...]
    rite: AffinityRite
    fated: FatedRules
    aptitude_percent_per_start_point: int = Field(ge=0)
    growth: AffinityGrowth
    shard_points: int = Field(ge=0)
    rift_floor_points: int = Field(ge=0)
    skill_deeds: SkillDeeds
    stat_of: dict[str, Stat]
    choosable_rare: tuple[str, ...] = ()  # Rare affinities a new character may choose, first or second (D-247).
    lasting: LastingTerms
    style_offer: dict[str, tuple[str, ...]] = Field(default_factory=dict)  # One offer for each (MP.S3).
    second_offer: dict[str, tuple[str, ...]] = Field(default_factory=dict)  # And one more (MP2.S12).
    weave: WeaveTerms
    teacher: TeacherTerms
    lessons: LessonTerms


class Professions(_Strict):
    gathering: tuple[str, ...]
    crafting: tuple[str, ...]
    service: tuple[str, ...]

    def all(self) -> tuple[str, ...]:
        return self.gathering + self.crafting + self.service


class Flag(_Strict):
    """One entry of the flag registry (world/data/flags.yaml, world/sealed/data/flags.yaml; D-024)."""

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$")
    kind: Literal["bool", "counter"]
    set_by: Literal["engine", "beat", "narrator"]
    when: str = Field(min_length=1)
    accept: str | None = None
    needs_npc_role: str | None = None  # Open only once a known person has this role (introduce_npc).

    @model_validator(mode="after")
    def _narrator_flags_need_a_rule(self) -> Flag:
        if self.set_by == "narrator" and not self.accept:
            raise ValueError(f"flag {self.key}: set_by narrator needs an accept rule the engine checks")
        if self.needs_npc_role and self.set_by != "narrator":
            raise ValueError(f"flag {self.key}: needs_npc_role is only for narrator flags")
        return self


class FlagRegistry(_Strict):
    flags: tuple[Flag, ...]


class OriginMemory(_Strict):
    """A past with no thread in it: the narrator knows the experience, the player the rest (D-287)."""

    experience: str = Field(min_length=1)
    connection: str = Field(min_length=1)


class Origin(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    stat: Stat
    skill: str
    standing: dict[str, int]
    complication: str = ""  # Opens a story thread; an origin has this or a memory.
    memory: OriginMemory | None = None
    kit: dict[str, int] = Field(default_factory=dict)  # Item id to count (G-25).
    keepsakes: tuple[str, ...] = ()  # The kit's story items, which have no rules.

    @model_validator(mode="after")
    def _one_past(self) -> Origin:
        if bool(self.complication.strip()) == (self.memory is not None):
            raise ValueError("an origin has either a complication or a memory")
        return self

    @property
    def past(self) -> str:
        """Its complication or its memory, as the player reads it."""
        if self.memory is not None:
            return f"{self.memory.experience} {self.memory.connection}"
        return f"{self.complication}."


class Origins(_Strict):
    start_coin_silver: int = Field(ge=0)
    stat_array: tuple[int, int, int, int, int]
    flaws: tuple[str, ...]
    origins: tuple[Origin, ...]


class LevelGains(_Strict):
    primary: int = Field(ge=0)
    secondary: int = Field(ge=0)
    free_points: int = Field(ge=0)


class PetitionTerms(_Strict):
    granted: int = Field(ge=0)
    ignored: int = Field(ge=0)
    days: int = Field(gt=0)
    gap_days: int = Field(default=0, ge=0)  # Days after one closes before the god's next small petition.


class PetitionTemplate(_Strict):
    """A small petition a god may send its sworn (`petitions.yaml`, M3.5 item 4): a task, refusal or offering."""

    id: str = Field(pattern=_ID)
    god: str
    kind: Literal["task", "refusal", "offering"]
    ask: str
    due: str


class ShortRest(_Strict):
    """A short rest's recovery, as shares of each maximum (world/power_tiers.md, Rest; G-15)."""

    hp_percent: int = Field(ge=0, le=100)
    mana_percent: int = Field(ge=0, le=100)
    stamina_percent: int = Field(ge=0, le=100)
    per_full_rest: int = Field(ge=0)


class HealerCure(_Strict):
    """G-44: a shrine priest or a Tallyhouse physician cures one Injury for this price and these days' rest."""

    cost_cp: int = Field(gt=0)
    days: int = Field(gt=0)


class Training(_Strict):
    """G-27: a day's training is one point toward the next rank; the next rank costs this x that rank."""

    points_per_rank: int = Field(gt=0)
    xp: str  # A key of Rewards.xp, given once per training call.
    max_days: int = Field(gt=0)


class ShardSale(_Strict):
    """G-37: what the Tallyhouse pays for shards and fragments, as a share of the list price in copper."""

    buy_percent: int = Field(ge=0, le=100)
    shard_cp: dict[str, int]
    fragment_cp: dict[str, int]


class LootEntry(_Strict):
    """One way a loot roll can pay out: coin, an item, or a shard fragment (ENG-09)."""

    weight: int = Field(gt=0)
    coin_cp: tuple[int, int] | None = None  # An inclusive range in copper.
    item: str | None = None
    fragment: bool = False
    stars: int = Field(default=0, ge=0, le=5)
    rune: Literal["", "mana", "stamina", "vigor", "agility", "intellect", "resolve", "presence"] = ""
    scale_tier: bool = False

    @model_validator(mode="after")
    def _pays_one_thing(self) -> LootEntry:
        if sum((self.coin_cp is not None, self.item is not None, self.fragment)) != 1:
            raise ValueError("a loot entry pays exactly one of coin_cp, item or fragment")
        return self


class LootTable(_Strict):
    rolls: int = Field(ge=1)
    skill_fragment_percent: int = Field(default=0, ge=0, le=100)  # Of fragments, skill not affinity (D-123).
    entries: tuple[LootEntry, ...]


class ProfessionTerms(_Strict):
    """Profession levels and XP (world/power_tiers.md, Professions; D-121 Assumed first guesses)."""

    max_level: int = Field(default=70, gt=1)
    level_cost: int = Field(default=50, gt=0)  # Level n to n+1 costs this x n profession XP.
    check_bonus_per_level: int = Field(default=2, ge=0)  # On the profession's own craft and gather checks.
    xp_base: int = Field(default=40, ge=0)
    xp_per_level: int = Field(default=20, ge=0)  # x the recipe's level.
    failure_xp_percent: int = Field(default=33, ge=0, le=100)
    failure_lose_percent: int = Field(default=50, ge=0, le=100)  # Of a failed recipe's materials.
    gather_yield: dict[str, int] = Field(
        default_factory=lambda: {"triumph": 3, "success": 2, "success_at_cost": 1, "failure": 0}
    )


class GearTerms(_Strict):
    """When a better weapon or armour turns up, and the steps in order (D-230)."""

    first_level: int = Field(ge=1)
    every_levels: int = Field(ge=1)
    part_every_levels: int = Field(default=2, ge=1)  # For who improves gear: a rare part, not a find (D-238).
    weapons: tuple[str, ...]
    armour: tuple[str, ...]
    no_armour_skills: tuple[str, ...] = ()  # Who has one finds weapons first, as with a `defence_stats` trait.


class Rewards(_Strict):
    xp: dict[str, int]
    xp_per_turn_cap: int = Field(gt=0)
    foe_drop_percent: int = Field(default=50, ge=0, le=100)  # A fallen foe kind leaves one of its drops (D-118).
    elite_shard_percent: int = Field(default=0, ge=0, le=100)  # A fallen elite leaves an Uncommon skill shard.
    core_shard_rarity: Rarity | None = None  # Closing a core also gives a skill shard of this rarity (D-123).
    rift_skill_fragment_percent: int = Field(default=0, ge=0, le=100)  # Inside a rift, for every table.
    tier_time_growth: float = Field(default=1.5, gt=0)  # Each tier takes about this much longer (D-014).
    foe_xp: dict[str, int] = Field(default_factory=dict)  # Per foe brought down, by threat.
    foe_xp_above_percent: int = Field(default=50, ge=0)  # More per tier the foe stands above the character.
    foe_xp_below_percent: int = Field(default=25, ge=0, le=100)  # Kept per tier below: very little.
    foe_xp_one_up: dict[str, str] = Field(default_factory=dict)  # One Tier up pays at least this own-Tier threat.
    foe_xp_one_up_max_tier: int = Field(default=0, ge=0)  # The last Tier of the character's it holds for.
    thread_xp: dict[int, str] = Field(default_factory=dict)  # Turns a story thread was open to its XP kind.
    core_xp: dict[Literal["small", "written"], str] = Field(default_factory=dict)  # Closing a rift, by its kind.
    coin_gain_cp_per_turn: int = Field(default=360, ge=0)  # At Tier 1; scaled like XP.
    items_per_turn: int = Field(default=3, ge=0)
    loot: dict[str, LootTable] = Field(default_factory=dict)  # foe:<threat>, cache, bounty.
    level_gains: LevelGains
    standing: dict[str, int]
    damage_percent: dict[str, int]
    heal_percent: dict[str, int]
    petition: PetitionTerms
    oath: OathTerms
    short_rest: ShortRest
    training: Training
    shard_sale: ShardSale
    healer_cure: HealerCure
    profession: ProfessionTerms = Field(default_factory=ProfessionTerms)
    gear: GearTerms | None = None

    @model_validator(mode="after")
    def _training_xp_is_a_kind(self) -> Rewards:
        if self.training.xp not in self.xp:
            raise ValueError(f"training xp {self.training.xp} is not one of {sorted(self.xp)}")
        for kind in (*self.thread_xp.values(), *self.core_xp.values()):
            if kind not in self.xp:
                raise ValueError(f"unknown XP kind {kind}")
        return self


class Item(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    kind: Literal["weapon", "armour", "consumable", "gear", "material", "charm"]
    rarity: Rarity = "common"
    tier: int = Field(default=1, ge=0, le=8)
    value_cp: int = Field(ge=0)
    attack_bonus: int = Field(default=0, ge=0)  # Weapons: added to attack checks.
    damage: int = Field(default=0, ge=0)  # Weapons: a hit's size from MF9.S3 on; the chance bonus if unsaid.
    block_percent: int = Field(default=0, ge=0, le=100)  # Armour: percentage points off each blow.
    heal_percent: int = Field(default=0, ge=0, le=100)  # Consumables: of maximum HP.
    mana_percent: int = Field(default=0, ge=0, le=100)  # Consumables: of maximum mana restored (D-123).
    stamina_percent: int = Field(default=0, ge=0, le=100)  # Consumables: of maximum stamina restored.
    check: str | None = None  # Charms: the everyday skill whose checks they help while worn (D-123).
    check_bonus: int = Field(default=0, ge=0)
    oath_item: bool = False  # Granted by an Oath; cannot be sold or dropped (D-059).
    keepsake: bool = False  # A charm from a past character's grave (MF.S11): outside fights only, never sold.

    @property
    def equippable(self) -> bool:
        return self.kind in ("weapon", "armour", "charm")  # One of each worn; the kind is the slot.

    @model_validator(mode="before")
    @classmethod
    def _a_weapon_does_damage(cls, row: Any) -> Any:
        if isinstance(row, dict) and row.get("kind") == "weapon" and "damage" not in row:
            return {**row, "damage": row.get("attack_bonus", 0)}
        return row

    @model_validator(mode="after")
    def _only_a_weapon_does_damage(self) -> Item:
        if self.damage and self.kind != "weapon":
            raise ValueError(f"{self.id}: only a weapon has damage")
        return self

    @model_validator(mode="after")
    def _charm_helps_a_check(self) -> Item:
        if (self.kind == "charm") != (self.check is not None and self.check_bonus > 0):
            raise ValueError(f"{self.id}: a charm, and only a charm, names a check and a check_bonus")
        if self.keepsake and (self.kind != "charm" or self.value_cp):
            raise ValueError(f"{self.id}: a keepsake is a charm worth no coin")
        return self


class EverydaySkill(_Strict):
    """A mundane skill that is also a check category (world/power_tiers.md, Skills; G-13, G-14)."""

    id: str = Field(pattern=_ID)
    name: str
    covers: str


class Speciality(_Strict):
    """A named everyday skill under one of the 10 categories (skills rework S6, D-105)."""

    id: str = Field(pattern=_ID)
    name: str
    group: str
    category: str
    covers: str


class Faction(_Strict):
    """One of the eight factions of world/factions.md, the Standing list (G-28)."""

    id: str = Field(pattern=_ID)
    name: str
    gods: tuple[str, ...]
    region: str | None  # Its home region, or null for an order found in every city.
    highest_tier: int = Field(ge=0, le=8)


class BeatEffects(_Strict):
    """What a beat's outcome or a filled clock does to the world (M4.S2, M4.S4, spec branching.md D1, D5).
    Standing reads like `+notable`; a clock moves by whole segments, held between 0 and full (a filled clock
    never moves again); `hook` is a hook the engine registers."""

    flags: dict[str, bool | int] = Field(default_factory=dict)
    standing: dict[str, str] = Field(default_factory=dict)
    clocks: dict[str, int] = Field(default_factory=dict)
    rumour: str | None = None
    hook: str | None = None


class Clock(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    segments: int = Field(gt=0)
    start: int = Field(ge=0)
    filled: str
    causes: tuple[str, ...] = Field(min_length=1)  # standing:<god or faction> or beat:<this clock's id>.
    on_filled: BeatEffects = Field(default_factory=BeatEffects)  # Runs once, when it fills (M4.S4, D-135 (3)).

    @model_validator(mode="after")
    def _starts_within_its_segments(self) -> Clock:
        if self.start > self.segments:
            raise ValueError(f"clock {self.id}: start is above its segments")
        for cause in self.causes:
            kind, _, ref = cause.partition(":")
            if kind == "beat" and ref != self.id:
                raise ValueError(f"clock {self.id}: a beat cause must name its own clock, not {ref}")
            if kind not in ("standing", "beat") or not ref:
                raise ValueError(f"clock {self.id}: cause {cause} is not standing:<id> or beat:<id>")
        return self


class Bounty(_Strict):
    """A Tallyhouse bounty (M2d). Its id is also its beat id for `record_beat`; M4 may add other beats."""

    id: str = Field(pattern=_ID)
    name: str
    poster: str  # The Standing entity that posted it and pays Standing on the outcome.
    tier: int = Field(ge=0, le=8)
    days: int = Field(gt=0)  # From taking it to its deadline.
    task: str
    due: str
    clock: str | None = None  # Done engages this clock; failed or lapsed lets `beat:<clock>` advance it.
    rumour_done: str
    rumour_failed: str


class FoeIntent(_Strict):
    """A foe's own way of showing one of the three intent kinds (combat.yaml `intents`), with its weight."""

    kind: str = Field(pattern=_ID)
    label: str
    weight: int = Field(gt=0)


class FoeKind(_Strict):
    """A kind of foe from `foes.yaml` (G-33): its tier, threat, element, Codex line, intents and drops."""

    id: str = Field(pattern=_ID)
    name: str
    tier: int = Field(ge=0, le=8)
    threat: str
    affinity: str | None = None
    codex: str = ""
    intents: tuple[FoeIntent, ...] = ()
    drops: tuple[str, ...] = ()


# How many foes of each threat stand together; `_up` is one Tier above the character or the rift (D-240).
FoeRole = Literal["minion", "standard", "elite", "minion_up", "standard_up", "elite_up"]
FoeGroup = Annotated[dict[FoeRole, Annotated[int, Field(gt=0)]], Field(min_length=1)]


class RiftFloor(_Strict):
    n: int = Field(ge=1)
    tier: int = Field(ge=0, le=8)
    name: str
    text: str = ""
    feature: str = ""
    foes: tuple[str, ...]
    group: int | None = Field(default=None, ge=1)  # Foes in every fight on this floor (D-134); None: any.


class RiftCore(_Strict):
    """Closing a rift's core (D-118): the title it grants and the Standing it moves, as `+notable` or `-slight`."""

    title: str
    standing: dict[str, str] = Field(default_factory=dict)
    items: tuple[str, ...] = ()  # Always granted when the core is destroyed.


class Rift(_Strict):
    """A rift from `rifts.yaml` (M3.5): floors in order, each with its tier and foe kinds (D-116)."""

    id: str = Field(pattern=_ID)
    name: str
    place: str  # A place id in regions.yaml; the rift is entered there.
    affinity: str | None = None
    floor_xp: str = "major"  # The XP kind a cleared floor pays.
    refill_days: int = Field(default=7, gt=0)  # A cleared floor fills again this many days later.
    floors: tuple[RiftFloor, ...]
    core: RiftCore | None = None  # On the deepest floor; a rift without one cannot be closed.

    def floor(self, n: int) -> RiftFloor | None:
        return next((f for f in self.floors if f.n == n), None)


class JobRank(_Strict):
    """One rank of a job or small rift (D-166): how hard the task is and what it pays (`jobs.yaml`)."""

    id: str
    tier: int = Field(ge=0, le=8)  # The task's tier; the top rank also grows with the character.
    hard: bool = False
    coin_cp: tuple[int, int]  # Before the tier's own scale (`loot.tier_scale`).
    xp: int = Field(ge=0)  # At the task's own tier, before the gap rule of `loot.gap_xp`.
    standing: int = Field(ge=0)


class RiftFinds(_Strict):
    """The chance in 100 that closing a small rift of this rank turns up a rare or a very rare find."""

    rare: int = Field(ge=0, le=100)
    very_rare: int = Field(ge=0, le=100)


class SmallRiftFights(_Strict):
    """Who stands in a small rift opened from a level on (D-240). A floor's foes are all of one threat."""

    floors: tuple[FoeGroup, ...] = Field(min_length=1)
    guardian: FoeGroup
    hard_guardian: FoeGroup

    @model_validator(mode="after")
    def _one_threat_a_floor(self) -> SmallRiftFights:
        if any(len(g) != 1 for g in (*self.floors, self.guardian, self.hard_guardian)):
            raise ValueError("a small rift's floor holds foes of one threat")
        return self


class SmallRiftRules(_Strict):
    max_open: int = Field(gt=0)
    first_day: int = Field(ge=0)  # None before this day of a run.
    gap_days: tuple[int, int]  # From one opening or closing to the next opening.
    floors: tuple[int, int]
    max_floors: int = Field(gt=0)
    max_tier: int = Field(ge=1)  # The deepest tier the written foes reach.
    hard_percent: int = Field(ge=0, le=100)
    floor_xp: str
    refill_days: int = Field(gt=0)
    fights: dict[int, SmallRiftFights]  # From this level of the character's on.
    grow_days: int = Field(gt=0)
    grows: int = Field(ge=0)  # Growths before the rift feeds the clock instead.
    clock: str
    finds: dict[str, RiftFinds]  # By rank id.
    find_rarities: dict[int, tuple[str, str]]  # By the rift's tier: the rare find, then the very rare one.


class JobRules(_Strict):
    """The numbers behind repeatable jobs and small rifts (`jobs.yaml`, MF.S4, D-166)."""

    poster: str
    towns: tuple[str, ...]  # Places with a Tallyhouse board.
    ranks: tuple[JobRank, ...]  # Easiest first.
    slots: dict[int, tuple[tuple[str, ...], ...]]  # Character tier to the ranks each slot on the board draws.
    renew_days: int = Field(gt=0)
    hold: int = Field(gt=0)
    misses: int = Field(gt=0)  # Failed job checks that end the job.
    miss_standing: int = Field(ge=0)
    checks: dict[Literal["ordinary", "hard"], int]
    foes: dict[str, int]  # Threat to how many a hunt asks for.
    rift_job_percent: int = Field(ge=0, le=100)
    roads: dict[str, dict[str, int]]  # Region id to where its road work leads, and the days there on foot.
    rifts: SmallRiftRules

    @model_validator(mode="after")
    def _rifts_hold_foes_at_every_level(self) -> JobRules:
        if min(self.rifts.fights, default=1) != 0:
            raise ValueError("the small rifts' fights start at level 0")
        return self

    def rank(self, rank_id: str) -> JobRank:
        return next(r for r in self.ranks if r.id == rank_id)

    def rank_of(self, tier: int, hard: bool) -> JobRank:
        """The rank of a task of this tier; above the table's top tier it is the top rank."""
        found = next((r for r in self.ranks if r.tier == tier and r.hard == hard), None)
        return found or next((r for r in self.ranks if r.tier == tier), self.ranks[-1])


HomeGives = Literal["work_bonus", "tonics", "training_days", "cure_cost_cp", "housemate"]


class HomeRoom(_Strict):
    """A room a home can gain (D-176). `gives` names its one effect in `engine/home.py`; `value` is its size,
    `kept` its size while a housemate runs it. The guest room has neither: it gives the housemate."""

    id: str = Field(pattern=_ID)
    name: str
    cost_cp: int = Field(gt=0)
    gives: HomeGives
    value: int = Field(default=0, ge=0)
    kept: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _sized(self) -> HomeRoom:
        sized = self.value > 0 and self.kept > 0
        if sized if self.gives == "housemate" else not sized:
            raise ValueError(f"room {self.id}: value and kept go with every room but the guest room")
        return self


class HomeRules(_Strict):
    """The prices of a place of your own and what it gives (`home.yaml`, MF.S8, D-176)."""

    place_cp: int = Field(gt=0)
    place_percent: dict[str, int] = Field(default_factory=dict)  # Town to its share of `place_cp`; 100 if none.
    max_housemates: int = Field(ge=0)
    sell_percent: int = Field(ge=0, le=100)
    repair_percent: int = Field(ge=0, le=100)
    rested_bonus: int = Field(ge=0)
    tonic_item: str
    tonic_hold: int = Field(ge=0)
    rooms: tuple[HomeRoom, ...]

    def room(self, room_id: str) -> HomeRoom | None:
        return next((r for r in self.rooms if r.id == room_id), None)


class TrialRules(_Strict):
    """An Ascension Trial or a Crossing, as a scene in steps or a fight (`trial.yaml`, MF8.S10, D-233)."""

    steps: int = Field(default=3, gt=0)
    passes: int = Field(default=2, gt=0)
    help: int = Field(default=10, ge=0)
    xp_percent: int = Field(default=25, ge=0, le=100)
    foe_threat: str = "elite"
    near_percent: int = Field(default=50, ge=0, lt=100)
    kept_foe_percent: int = Field(default=75, gt=0, le=100)

    @property
    def fails(self) -> int:
        """The failed steps that end it: with that many, too few are left to pass."""
        return self.steps - self.passes + 1

    @model_validator(mode="after")
    def _can_be_passed(self) -> TrialRules:
        if self.passes > self.steps:
            raise ValueError("a Trial has at least as many steps as it needs passed")
        return self


class Weeks(_Strict):
    """Time between adventures: how long a week is and what it costs and gives (`weeks.yaml`, MF.S10, D-178)."""

    gap_turns: int = Field(gt=0)  # Turns from one week to the next, and before the first.
    days: int = Field(gt=0)
    bed_cp: int = Field(ge=0)  # A whole week's bed and board; a cut week pays for its days.
    work_cp_a_day: int = Field(ge=0)  # At Tier 1; rewards scale it above.
    trade_tries: int = Field(gt=0)
    cut_trade_tries: int = Field(gt=0)  # In a week a foe cuts short.
    lead_bonus: int = Field(ge=0)  # On the next check that follows a thread a week led.
    xp: str  # A reward kind of rewards.yaml, once a week.


class PastRules(_Strict):
    """What a past character leaves a later game, and when word of them comes (`past.yaml`, MF.S11, D-179)."""

    years: int = Field(gt=0)  # How long before the new game they lived.
    word_turn: int = Field(gt=0)  # The first turn word of them may come.
    gift_from: int = Field(gt=0)  # The Level, or Renown, from which they leave more than a story.
    lesson_ranks: int = Field(gt=0)
    region_tier: int = Field(gt=0)  # From this Tier their region knows of them, and not only their town.
    everywhere_tier: int = Field(gt=0)


JobKind = Literal["hunt", "rift", "find", "road", "puzzle"]


class JobTemplate(_Strict):
    """A written job the engine deals again and again (`world/jobs/`). Its texts may use {town}, {place}
    (road work's far end), {rift}, {foe} and {count}."""

    id: str = Field(pattern=_ID)
    kind: JobKind
    name: str
    task: str
    client: str  # Who waits on the character.
    days: int = Field(gt=0)  # Road work's are spare days, on top of the way there and back.
    ranks: tuple[str, ...] = ()  # A hunt's rank follows its foe, a rift job's its rift.
    regions: tuple[str, ...] = ()  # Empty: anywhere.
    foe: str | None = None  # A hunt's quarry.
    steps: tuple[str, ...] = ()  # What each job check does; an ordinary job skips the ones before the last.
    rumour_done: str
    rumour_failed: str


class FloorPiece(_Strict):
    name: str
    text: str
    feature: str = ""


class RiftTheme(_Strict):
    """The pieces small rifts of one element are dealt from (`world/jobs/`)."""

    id: str = Field(pattern=_ID)
    affinity: str
    names: tuple[str, ...]
    text: str  # The mouth, as a place on the map.
    rumour_opened: str  # These four may use {name} and {town}.
    rumour_grown: str
    rumour_feeds: str
    rumour_closed: str
    floors: tuple[FloorPiece, ...]
    foes: tuple[str, ...]


class RivalScene(_Strict):
    """A set scene with the rival (D-124): fires once when `when` holds, first_oath, stair_floor_<n> or level_<n>."""

    id: str = Field(pattern=_ID)
    when: str = Field(pattern=r"^(first_oath|stair_floor_[1-9][0-9]*|level_[1-9][0-9]*)$")
    text: str


class Rival(_Strict):
    """The other survivor of the fall (`rival.yaml`, M3.5 item 4, D-124)."""

    id: str = Field(pattern=_ID)
    name: str
    role: str
    tier: int = Field(ge=0, le=8)
    disposition: Literal["friendly", "neutral", "wary", "hostile"]
    voice: str = ""
    wants: str = ""
    sketch: str = ""
    level_every_days: int = Field(gt=0)
    level_spread: int = Field(ge=0)
    rumour_every_days: int = Field(gt=0)
    protected_below_tier: int = Field(ge=0)
    scenes: tuple[RivalScene, ...] = ()
    rumours: tuple[str, ...] = ()


class BeatWay(_Strict):
    """One way through a beat (M4.S6, D-135 (2)): `record_beat` done with this way runs `on_done`, then these
    effects. A later beat may read the way taken as `way.<beat id>`."""

    id: str = Field(pattern=_ID)
    text: str = Field(min_length=1)  # One line for the narrator: what the player does.
    after: str = Field(min_length=1)  # What the player did, for the end card (MF11.S3).
    needs: tuple[str, ...] = ()  # Truths the character must know first (MF11.S3).
    at: Literal["", "inside", "evening"] = ""  # Of a loop story: only while in there, or at its end (D-264).
    fell: str | None = None  # Only once that foe of the story's own died in this pass, by its `key`.
    effects: BeatEffects = Field(default_factory=BeatEffects)


class Beat(_Strict):
    """One step of a story: open when `when` holds, missed `expires` days later (None: never)."""

    id: str = Field(pattern=_ID)
    when: str  # Empty: open from the start. Else the M4 language (`engine/due.py`), checked by `world/arcs.py`.
    expires: int | None = Field(default=None, gt=0)
    meeting: int = Field(default=1, ge=1)  # Of a woven story: the meeting it belongs to (MF11.S8, D-263).
    brief: str = Field(min_length=1)  # One line for the narrator while the beat is due.
    proof: Literal["choice", "roll", "happens"]  # What closes it as done (D-236, R8).
    on_done: BeatEffects = Field(default_factory=BeatEffects)
    on_failed: BeatEffects | None = None  # None: a failed beat runs `on_missed`.
    on_missed: BeatEffects = Field(default_factory=BeatEffects)
    ways: tuple[BeatWay, ...] = ()  # With ways, done needs one of them (M4.S6).
    can_fail: bool = False  # Of a loop story: may be recorded failed before its passes are done (D-264).


class StoryStart(_Strict):
    """Where a story may begin, and who asks (D-236)."""

    when: str = Field(min_length=1)
    asks: str = Field(min_length=1)  # For the narrator.


class StoryPerson(_Strict):
    """Somebody in a story's sheet. A name from `regions.yaml` means that person."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    knows: str = Field(min_length=1)
    wants: str = Field(min_length=1)
    voice: str = Field(min_length=1)
    # Of a loop story (MF11.S9b, D-264): the one who remembers, and what they are called until a truth is found.
    remembers: bool = False
    as_: str = Field(default="", alias="as")
    until: str | None = None


class StoryEased(_Strict):
    """Another strength of the lead foe and those with him, for what the character did before (D-263)."""

    when: str = Field(min_length=1)
    strength: dict[int, FoeGroup] = Field(min_length=1)


class StoryFoes(_Strict):
    """Foes of a story's own, and how strong they are for the character's level (MF11.S5d). A foe whose name
    or creature holds the words of one of `called` is one of them, and the engine takes no other strength for
    it. The brief says the first of them."""

    called: tuple[str, ...] = Field(min_length=1)
    who: str = Field(min_length=1)
    fights: str = Field(min_length=1)  # What makes them fight.
    creature: str | None = None  # What sort of creature; None for people.
    strength: dict[int, FoeGroup] = Field(min_length=1)  # From this level on, the strongest first; all of them.
    # The story's one lead foe (MF11.S8, D-263): the only row with an id. He is the first of `strength`.
    id: str | None = Field(default=None, pattern=_ID)
    lead: tuple[str, ...] = ()  # What he himself may be called; the others in `called` are with him.
    eased: tuple[StoryEased, ...] = ()  # The first row that holds takes the place of `strength`.
    turn: str = ""  # What he does once, in the last meeting, when he is down to half his HP.
    # Of a loop story (MF11.S9b, D-264): what `fell` names them by, and when they can be fought.
    key: str | None = Field(default=None, pattern=_ID)
    at: Literal["", "evening"] = ""
    # What the end card says of a fight with them, won or lost (MF11.S16). Won: the first of them there fell.
    won: str = ""
    lost: str = ""

    @property
    def ref(self) -> str:
        """What a save knows this row by."""
        return self.id or self.key or self.called[0]

    def leads(self, name: str) -> bool:
        """Whether a foe of this name is the lead foe himself: his whole name, articles aside."""
        return name_words(name) in [name_words(lead) for lead in self.lead]

    @property
    def words(self) -> list[list[str]]:
        return [foe_words(called) for called in self.called]


class Truth(_Strict):
    """One thing the character can find out, and the three clues that show it (MF11.S3)."""

    id: str = Field(pattern=_ID)
    shown: str = Field(min_length=1)  # The Journal's line.
    clues: tuple[str, ...] = Field(min_length=3, max_length=3)


class StoryPlace(_Strict):
    id: str = Field(pattern=_ID)
    text: str = Field(min_length=1)


class StoryPay(_Strict):
    """What an ending pays: XP by its reward kind, and an item or a title, or neither (MF11.S3)."""

    xp: Literal["minor", "major", "milestone"]
    item: str | None = None
    title: str | None = None


type Fate = Literal["live", "lost"]


class StoryFates(_Strict):
    """What becomes of whoever is inside a loop story's rift, for good (MF11.S9b, D-264)."""

    guests: Fate | None = None
    but: dict[str, Fate] = Field(default_factory=dict)  # By name in `people`: who fares otherwise.


class StoryEnding(StoryFates):
    """How a story closes. The first whose `when` holds is taken; the last has none."""

    id: str = Field(pattern=_ID)
    when: str = ""
    effects: BeatEffects = Field(default_factory=BeatEffects)
    shown: str = Field(min_length=1)  # The Ledger's line.
    place: StoryPlace  # What changed there for good (MF11.S3).
    pays: StoryPay


class StoryLeft(StoryFates):
    effects: BeatEffects


class StoryMeanwhile(_Strict):
    """What may happen while a woven story is apart (D-263). A row without a condition always holds."""

    when: str = ""
    effects: BeatEffects


class StoryMeeting(_Strict):
    """A later meeting of a woven story: when it may open, and what happens on the way to it (D-263)."""

    when: str = Field(min_length=1)
    meanwhile: tuple[StoryMeanwhile, ...] = ()


class LoopRift(_Strict):
    name: str = Field(min_length=1)
    text: str = Field(min_length=1)
    tier: int = Field(ge=0, le=8)


class LoopNudge(_Strict):
    when: str = ""
    text: str = Field(min_length=1)


class Loop(_Strict):
    """A story that plays inside a rift of its own (MF11.S9b, D-264, `engine/story_loop.py`)."""

    rift: LoopRift
    place: str  # Where it is entered.
    turns: int = Field(ge=4, le=8)  # Scenes in one pass.
    passes: int = Field(ge=3, le=4)
    hours: tuple[Annotated[str, Field(min_length=1)], ...]  # One for each scene.
    again: str = Field(min_length=1)  # The player reads it when a pass begins again.
    done_when: str = Field(min_length=1)
    last_when: str = ""  # From then on the current pass is the last.
    nudges: tuple[LoopNudge, ...] = ()  # For a pass after one that got nowhere.


class Arc(_Strict):
    """A written story from `world/arcs/` (M4, D-135, D-236), kept from the owner like sealed canon (WLD-04).
    The player may read only `name`, `length`, `offer`, a truth's `shown`, a way's `after`, a foe's `won` and `lost`, an ending's
    `shown` and `place`, a person's `as`, a loop's `again`, and what a `rumour` or `hook` effect says."""

    id: str = Field(pattern=_ID)
    name: str = Field(min_length=1)
    region: str
    length: str = Field(min_length=1)  # On the card, in words.
    offer: str = Field(min_length=1)  # On the card: what is asked.
    start: StoryStart
    sheet: str = Field(min_length=1)  # The hidden truth, for the narrator from the moment the story is near.
    people: tuple[StoryPerson, ...] = ()
    foes: tuple[StoryFoes, ...] = ()
    truths: tuple[Truth, ...] = ()
    beats: tuple[Beat, ...] = Field(min_length=1)
    endings: tuple[StoryEnding, ...] = Field(min_length=1)
    left: StoryLeft  # What the player's letting it go does to the world.
    meetings: tuple[StoryMeeting, ...] = ()  # The second and later ones: with any, the story is woven (D-263).
    loop: Loop | None = None  # With one, it is a loop story (MF11.S9b, D-264).
    one_evening: bool = False  # What comes by itself comes before the character can sleep (MF11.S13).

    @property
    def last_meeting(self) -> int:
        return len(self.meetings) + 1

    @property
    def lead_foe(self) -> StoryFoes | None:
        return next((f for f in self.foes if f.id is not None), None)


class StoryRules(_Strict):
    """When written stories come near and ask (`stories.yaml`, D-236), all in turns."""

    first_turn: int = Field(gt=0)
    gap_turns: int = Field(gt=0)  # From one story's end to the next coming near.
    again_turns: int = Field(gt=0)  # Before a refused story may come back.
    unasked_turns: int = Field(gt=0)  # Near this long with no card: it becomes the way back.
    quiet_turns: int = Field(gt=0)  # A running story that did not move for this long asks.
    apart_turns: int = Field(gt=0)  # Between two meetings of a woven story (D-263).
    back_turns: int = Field(gt=0)  # From another story's end to a meeting, and from a parting to another story.


class Region(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    tier_cap: int | None = Field(ge=0, le=8)  # The key is required; null means canon names no cap.


class Place(_Strict):
    id: str = Field(pattern=_ID)
    name: str
    region: str
    shrine: bool = False  # A shrine to the Hands stands here (world/power_tiers.md, Shrines; G-45).


class Notable(_Strict):
    """A person canon already names, so the narrator cannot introduce them as a stranger.

    A resident (M3.5 item 4) also names the place they live, their faction, how they start out, how they
    talk and what they want; the narrator gets those when the character is at that place.
    """

    name: str
    role: str
    tier: int = Field(ge=0, le=8)
    place: str | None = None
    faction: str | None = None
    disposition: Literal["friendly", "neutral", "wary", "hostile"] = "neutral"
    voice: str = ""
    wants: str = ""


class Regions(_Strict):
    regions: tuple[Region, ...]
    places: tuple[Place, ...]
    notables: tuple[Notable, ...] = ()

    @model_validator(mode="after")
    def _ids_are_unique_and_places_are_in_regions(self) -> Regions:
        for kind, ids in (("region", [r.id for r in self.regions]), ("place", [p.id for p in self.places])):
            if len(set(ids)) != len(ids):
                raise ValueError(f"{kind} ids must be unique")
        known = {r.id for r in self.regions}
        for place in self.places:
            if place.region not in known:
                raise ValueError(f"place {place.id}: unknown region {place.region}")
        return self

    def region_of(self, region_id: str) -> Region | None:
        return next((r for r in self.regions if r.id == region_id), None)

    def place_of(self, place_id: str) -> Place | None:
        return next((p for p in self.places if p.id == place_id), None)


CheckDifficulty = Literal["routine", "hard", "severe", "heroic"]


class Threat(_Strict):
    hits: int = Field(gt=0)
    difficulty: CheckDifficulty
    damage_percent: int = Field(default=100, gt=0)  # The share of an intent's blow this threat deals (D-080).


class Intent(_Strict):
    id: str = Field(pattern=_ID)
    label: str
    weight: int = Field(gt=0)
    damage_percent: int = Field(ge=0)
    guards: bool = False
    then: str | None = None  # The intent a foe always shows next after this one (D-080 (4)).


class Trait(_Strict):
    """A class trait the engine runs in fights, as plain effects a class can combine (D-045)."""

    name: str
    attack_bonus_per_success: int = Field(default=0, ge=0)
    attack_bonus_cap: int = Field(default=0, ge=0)
    low_hp_attack_bonus: int = 0
    low_hp_defence_bonus: int = 0
    defence_stats: tuple[Stat, ...] = ()
    pool_discount_percent: dict[Literal["mana", "stamina"], int] = Field(default_factory=dict)
    ambush_attack_bonus: int = Field(default=0, ge=0)
    ambush_hit_multiplier: int = Field(default=1, ge=1)
    studied_attack_bonus: int = Field(default=0, ge=0)
    studied_from_exchange: int = Field(default=2, ge=1)
    attunements: tuple[str, ...] = ()
    attuned_discount_percent: int = Field(default=0, ge=0, le=100)
    attuned_bonus: int = Field(default=0, ge=0)
    hp_for_mana: bool = False
    curse_attack_bonus: int = Field(default=0, ge=0)
    curse_damage_percent: int = Field(default=0, ge=0)
    form_bonus: int = Field(default=0, ge=0)
    form_stats: tuple[Stat, ...] = ()
    form_blocks_skills: bool = False
    category_bonus: dict[str, int] = Field(default_factory=dict)  # Everyday skill id to a check bonus.

    @property
    def once_per_fight(self) -> str | None:
        """What `trait: true` on a move does: curse a foe, take a form, or nothing."""
        if self.curse_attack_bonus or self.curse_damage_percent:
            return "curse"
        if self.form_bonus:
            return "form"
        return None


class FightSize(_Strict):
    """One size of fight in `Combat.turns_up`: its share of ten fights, and the groups it draws from (D-240)."""

    size: str
    share: int = Field(gt=0, le=10)
    groups: tuple[FoeGroup, ...] = Field(min_length=1)


class Combat(_Strict):
    threats: dict[str, Threat]
    intents: tuple[Intent, ...]
    blow_hp: dict[int, int]
    blow_hp_more: int = Field(ge=0)
    blow_cap_percent: int = Field(gt=0, le=100)
    hit_hp: dict[int, int]
    hit_hp_more: int = Field(ge=0)
    hit_per_level: dict[int, int]
    turns_up: dict[int, tuple[FightSize, ...]] = Field(default_factory=dict)  # From this level on.
    max_foes: int = Field(gt=0)
    max_tier_above: int = Field(ge=0)
    attack_hits: dict[str, int]
    block_percent: dict[str, int]
    guard_difficulty: CheckDifficulty
    flee_difficulty: CheckDifficulty
    offer_bonus: int = Field(default=0, ge=0)  # For an offer the foe really wants (MF16.S18, D-251).
    pool_regen_percent: int = Field(ge=0)
    overspend_limit_percent: int = Field(ge=0)
    injury_chance_per_percent: int = Field(ge=0)
    last_breath_marks: int = Field(gt=0)
    final_reckoning: int = Field(gt=0)
    traits: dict[str, Trait] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _then_names_an_intent(self) -> Combat:
        ids = {i.id for i in self.intents}
        for intent in self.intents:
            if intent.then is not None and intent.then not in ids:
                raise ValueError(f"intent {intent.id}: then names no intent ({intent.then})")
        return self

    @model_validator(mode="after")
    def _turns_up_adds_up(self) -> Combat:
        for level, sizes in self.turns_up.items():
            if sizes and sum(s.share for s in sizes) != 10:
                raise ValueError(f"turns_up {level}: the shares are of ten fights")
            if any(sum(g.values()) > self.max_foes for s in sizes for g in s.groups):
                raise ValueError(f"turns_up {level}: a group is over max_foes")
        return self

    @model_validator(mode="after")
    def _blow_hp_has_every_tier(self) -> Combat:
        if sorted(self.blow_hp) != list(range(len(self.blow_hp))) or min(self.blow_hp.values(), default=0) < 1:
            raise ValueError("blow_hp names every tier from 0 up, each with 1 HP or more")
        return self

    def hp_at(self, tier: int) -> int:
        """The HP that a blow's points are percents of, at this tier (D-222)."""
        last = max(self.blow_hp)
        return self.blow_hp[min(tier, last)] + self.blow_hp_more * max(0, tier - last)

    @model_validator(mode="after")
    def _hit_hp_has_every_tier(self) -> Combat:
        if sorted(self.hit_hp) != list(range(1, len(self.hit_hp) + 1)) or min(self.hit_hp.values()) < 2:
            raise ValueError("hit_hp names every tier from 1 up, each with 2 HP or more")
        if sorted(self.hit_per_level) != list(range(1, len(self.hit_per_level) + 1)):
            raise ValueError("hit_per_level names every tier from 1 up")
        return self

    def hit_per_level_at(self, tier: int) -> int:
        """What one level or Renown step of this tier adds to a hit (MF9.S5)."""
        return self.hit_per_level[min(max(1, tier), max(self.hit_per_level))]

    def hit_grown(self, steps: int) -> int:
        """What this many levels or Renown steps add to a hit, each by the tier it is in."""
        return sum(self.hit_per_level_at((step + 9) // 10) for step in range(1, steps + 1))

    def hit_hp_at(self, tier: int) -> int:
        """The HP a foe of this tier has for each of its threat's hits (MF9.S3)."""
        last = max(self.hit_hp)
        return self.hit_hp[min(max(1, tier), last)] + self.hit_hp_more * max(0, tier - last)

    def blow_cost(self, tier: int, points: int) -> int:
        """The HP that a blow of these points takes from a character of this tier, rounded up."""
        return -(-self.hp_at(tier) * points // 100)

    def shown_blow(self, intent: str, threat: str, tier: int) -> int:
        """How hard a foe's shown move hits, only to set foes beside each other: 0 for one that is no blow."""
        shown = next(i.damage_percent for i in self.intents if i.id == intent)
        return shown * self.threats[threat].damage_percent * self.hp_at(tier)


type Act = Literal["strike", "cover", "tend", "back", "combine"]


class CompanionAct(_Strict):
    """What a companion does in one exchange (`companions.yaml`, D-170); chances and heal in percent."""

    hit: int = Field(default=0, ge=0, le=95)
    draw: int = Field(default=0, ge=0, le=100)
    heal: int = Field(default=0, ge=0, le=100)
    button: str  # The player's order, on the fight screen.
    next: str  # What the companion shows they will do.
    trusted: bool = False  # Only for someone who trusted the character when the fight began (D-297).


class CompanionStyle(_Strict):
    label: str
    fights: str
    hits: int = Field(gt=0)
    acts: dict[Act, CompanionAct] = Field(min_length=2)

    @model_validator(mode="after")
    def _acts_make_sense(self) -> CompanionStyle:
        if next(iter(self.acts)) == "back" or "back" not in self.acts:
            raise ValueError("a style can stay back, and never does so unasked")
        if next(iter(self.acts.values())).trusted:
            raise ValueError("what a companion does unasked needs no trust")
        return self


type Cares = Literal[
    "the_weak", "kept_words", "plain_truth", "good_work", "fair_shares", "old_ways", "far_places", "own_people"
]
type CannotStand = Literal[
    "cruelty", "lies", "desertion", "greed", "needless_killing", "bullies", "contempt", "recklessness"
]
type StyleId = Literal["blade", "shield", "mender"]


class CompanionPair(CompanionStyle):
    """How the rival fights beside the character on the affinity rules: with two affinities (D-296, D-297)."""

    affinities: tuple[str, str]
    stories_as: StyleId  # The style whose stories fit them: the stories name only those three.


class CompanionValues(_Strict):
    """What a companion can care about and not stand, each with the words the player reads."""

    cares: dict[Cares, str] = Field(min_length=8)
    cannot_stand: dict[CannotStand, str] = Field(min_length=8)


class StoryStep(_Strict):
    hook: str  # What the narrator brings into play; {name} is the companion.
    way: str  # How it ends well.


class CompanionStory(_Strict):
    """A companion's own story in three steps (`world/companions/`), kept from the owner (D-170)."""

    id: str = Field(pattern=_ID)
    styles: tuple[StyleId, ...] = Field(min_length=1)
    values: tuple[Cares | CannotStand, ...] = Field(min_length=1)
    steps: tuple[StoryStep, ...] = Field(min_length=3, max_length=3)


type Ending = Literal["stays", "goes", "dies"]
type BranchId = Literal["a", "b"]


class TurningStep(StoryStep):
    """The step where a choice of the player's decides which steps follow."""

    branches: dict[BranchId, str] = Field(min_length=2)  # What the character chose, one line each.


class LastStep(StoryStep):
    """What becomes of them, by whether it ended well."""

    kept: Ending
    failed: Ending


class WrittenAfter(_Strict):
    """The last two steps, by the branch the turning took."""

    a: tuple[StoryStep, LastStep]
    b: tuple[StoryStep, LastStep]


class WrittenPerson(_Strict):
    """Someone written in advance to meet and win over (`world/companions/`), kept from the owner (D-184)."""

    id: str = Field(pattern=_ID)
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    tier: int = Field(ge=0, le=2)
    style: StyleId
    cares: Cares
    cannot_stand: CannotStand
    voice: str
    wants: str
    word: str  # What people say of them: the only text here the page may show.
    steps: tuple[StoryStep, StoryStep, TurningStep]
    after: WrittenAfter


type WayId = Literal["fang", "hide"]
type TrickId = Literal["sure_bite", "tough", "quick", "bring_down", "good_nose", "finds_its_way"]
type AllyPart = Literal["mend", "raise", "shield", "take", "steady", "sharpen", "again", "hardy"]
PART_NEEDS: dict[str, tuple[str, ...]] = {
    "mend": ("hits",),
    "raise": ("hits",),
    "shield": ("blows",),
    "take": ("percent", "blows"),
    "steady": ("amount", "exchanges"),
    "sharpen": ("exchanges",),
    "again": (),
    "hardy": ("hits",),
}


class BeastRules(_Strict):
    """Who a beast bonds with, when it learns, and how soon another comes (`companions.yaml`, D-181)."""

    classes: tuple[str, ...]
    affinity: str
    affinity_value: int = Field(gt=0, le=100)
    skill: str = ""  # On the affinity rules, holding this one is enough (D-218).
    trick_levels: tuple[int, ...] = Field(min_length=1)
    again_days: int = Field(gt=0)
    after_loss_days: int = Field(gt=0)


class Trick(_Strict):
    """One thing a beast learns; each field left out does nothing."""

    name: str
    text: str  # What it does, as the player reads it.
    sure: bool = False  # Once a fight, its first miss hits instead.
    hits: int = Field(default=0, ge=0)
    hit: int = Field(default=0, ge=0)  # Points on its chance to hit.
    prone: int = Field(default=0, ge=0)  # Exchanges its first hit of a fight leaves a foe Prone.
    check: str = ""  # The everyday skill it helps with.
    check_bonus: int = Field(default=0, ge=0)
    returns: bool = False  # Left behind, it comes back by itself on the last day.


class AllyTrait(_Strict):
    """What a class trait does for the companion in a fight (`companions.yaml`, D-181)."""

    kind: Literal["bulwark", "edge", "rally"]
    name: str
    does: str  # Under the page's button.
    mana: int = Field(default=0, ge=0)
    hits: int = Field(default=0, ge=0)
    hit: int = Field(default=0, ge=0)  # Points on their chance to hit, always.


class WrittenRules(_Strict):
    """When word of a written person comes, and how long it stays open (`companions.yaml`, D-184)."""

    first_word_turn: int = Field(gt=0)
    word_gap_turns: int = Field(gt=0)
    word_lasts_turns: int = Field(gt=0)
    first_step_lasts_turns: int = Field(gt=0)


class AlliesRules(_Strict):
    """Who fights beside the character for one fight, companion or not (MF22.S14, D-322)."""

    most: int = Field(ge=1)  # Beside the character at once, a companion among them.
    more_hp: int = Field(ge=0, le=200)  # Percent of its plain HP that each foe gains for each past the first.
    late_alone: int = Field(ge=0, le=200)  # The same for the first, when they join late and one foe is left.
    aids: int = Field(ge=0)  # How often help from somebody can heal the character in one fight.
    roles: dict[StyleId, tuple[str, ...]]  # Words in what somebody does that tell how they fight.


class Companions(_Strict):
    """One companion's rules (MF.S6, D-170)."""

    heavy_blow_hits: int = Field(gt=0)
    hurt_days: int = Field(gt=0)
    search_days: int = Field(gt=0)
    tier_step: int = Field(ge=0)
    trusted_bonus: int = Field(ge=0)
    tougher: int = Field(ge=1)
    value_bonus: int = Field(gt=0)
    story_after_turns: int = Field(gt=0)
    step_gap_turns: int = Field(gt=0)
    written: WrittenRules
    values: CompanionValues
    styles: dict[StyleId, CompanionStyle] = Field(min_length=3)
    pairs: dict[str, CompanionPair] = Field(default_factory=dict)  # The rival's, in the order they are tried.
    ways: dict[WayId, CompanionStyle] = Field(default_factory=dict)  # Beasts (MF.S6c, D-181).
    beast: BeastRules | None = None  # None in canon without them: no beast bonds.
    tricks: dict[TrickId, Trick] = Field(default_factory=dict)
    ally_traits: dict[str, AllyTrait] = Field(default_factory=dict)  # Base class id to its trait.
    allies: AlliesRules | None = None  # None in canon without them: only a companion fights beside anyone.


class AllySkill(_Strict):
    """What one skill does for the companion in a fight (`ally_skills.yaml`, MF.S6c, D-181): a part, its
    summon told as theirs (`named`), or the reason it has none (`story`)."""

    part: AllyPart | None = None
    hits: int = Field(default=0, ge=0)
    blows: int = Field(default=0, ge=0)
    percent: int = Field(default=0, ge=0, le=100)
    amount: int = Field(default=0, ge=0, le=100)
    exchanges: int = Field(default=0, ge=0)
    named: bool = False
    story: str = ""

    @model_validator(mode="after")
    def _one_kind(self) -> AllySkill:
        if bool(self.part) + self.named + bool(self.story) != 1:
            raise ValueError("an ally skill has a part, is named, or says why it has none")
        given = {k for k in ("hits", "blows", "percent", "amount", "exchanges") if getattr(self, k)}
        if given != set(PART_NEEDS[self.part] if self.part else ()):
            raise ValueError(f"{self.part or 'no part'} does not take {sorted(given)}")
        return self


class AllySkills(_Strict):
    skills: dict[str, AllySkill] = Field(default_factory=dict)
    beasts: tuple[str, ...] = ()  # Skills that name "your beast" and keep their effects.
    two: dict[str, AllySkill] = Field(default_factory=dict)  # By form: a skill that has grown For Two.


VowKind = Literal["foes", "rift", "jobs", "rule", "rolls"]
VowSize = Literal["ordinary", "great"]
VowRuleId = Literal["run", "tonics", "people"]


class VowRule(_Strict):
    """A rule a vow may hold the character to, in words to the player; `needs` has a place for how many."""

    needs: str
    broken: str


class Vows(_Strict):
    """The player's own vows (`vows.yaml`, MF.S9, D-177)."""

    places: int = Field(gt=0)
    great_open: int = Field(gt=0)
    xp: dict[VowSize, str] = Field(min_length=2)  # A reward kind of rewards.yaml.
    proof: dict[VowKind, dict[VowSize, Annotated[int, Field(gt=0)]]] = Field(min_length=5)
    elite_counts: int = Field(gt=0)
    last_roll: dict[VowSize, CheckDifficulty] = Field(min_length=2)
    roll_gap: int = Field(gt=0)
    test_gap: int = Field(gt=0)
    tried_below: int = Field(gt=0, le=100)
    rules: dict[VowRuleId, VowRule] = Field(min_length=3)


class Purpose(_Strict):
    """An out-of-fight purpose a `cast` serves (docs/specs/magic.md A7, magic S5): its check and its forms."""

    id: Literal["open", "mend", "find", "cross", "persuade", "speak", "scout", "endure", "pass"]
    difficulty: CheckDifficulty
    forms: tuple[Form, ...] = ()
    skills: tuple[str, ...] = ()  # In place of forms: these alone, and the spell lasts (MP.S3, D-180).

    @model_validator(mode="after")
    def _forms_or_skills(self) -> Purpose:
        if bool(self.forms) == bool(self.skills):
            raise ValueError(f"purpose {self.id}: name its forms or its skills, not both")
        return self

    @property
    def needs(self) -> str:
        """What can serve it, as the narrator's tools and refusals name it."""
        return " or ".join(self.forms or self.skills)

    def serves(self, skill: Skill) -> bool:
        return skill.id in self.skills if self.skills else skill.form in self.forms


class Trade(_Strict):
    """How one profession works its trade: the check its crafting or gathering rolls."""

    stat: Stat
    category: str  # An everyday skill (check category).
    works: tuple[Literal["weapon", "armour"], ...] = ()  # What this trade can improve (D-238).


class Improve(_Strict):
    """What improving a piece of gear takes, and what salvage adds to a tonic or meal (MF12.S5c, D-238)."""

    part: str  # An item id: one improves one piece by one step.
    salvage: str  # An item id.
    counts_as_salvage: tuple[str, ...] = ()  # Drops that no recipe uses: 1 salvage each, spent first.
    salvage_by_tier: dict[int, int]  # The step's tier to how much it takes.
    hours: int = Field(gt=0)
    fine_salvage: int = Field(gt=0)  # On top of a consumable's recipe: a success then makes the fine one.


class GearWork(_Strict):
    """What can be done to one piece of gear, what it costs and what it adds (D-307, `engine/equipment.py`)."""

    glass: str  # An item id: what a higher tier and a rune take.
    star_level: tuple[int, ...] = Field(min_length=5, max_length=5)  # The level (or Renown step) for each star,
    rune_level: int = Field(ge=1)  # and for a rune.
    star_cost: tuple[int, ...] = Field(min_length=5, max_length=5)  # Salvage for each star, times the tier.
    raise_from: int = Field(ge=1, le=5)  # The stars a piece needs before its tier can go up.
    raise_: dict[Literal["weapon", "armour", "charm"], int] = Field(alias="raise")  # What each tier adds.
    stars: dict[Literal["weapon", "armour", "charm"], tuple[int, ...]]  # What 1 to 5 stars add in all.
    rune: int = Field(gt=0)  # Hundredths on the rolls of its stat.

    @model_validator(mode="after")
    def _five_each(self) -> GearWork:
        kinds = {"weapon", "armour", "charm"}
        if set(self.stars) != kinds or set(self.raise_) != kinds or {len(v) for v in self.stars.values()} != {5}:
            raise ValueError("gear work says what 5 stars and a tier add to a weapon, an armour and a charm")
        if any(list(v) != sorted(v) for v in self.stars.values()):
            raise ValueError("a piece never gets worse with one more star")
        return self


class Recipe(_Strict):
    id: str = Field(pattern=_ID)
    profession: str
    output: str  # An item id.
    inputs: dict[str, int] = Field(min_length=1)  # Item id to count.
    level: int = Field(default=1, ge=1)  # Profession level needed.
    difficulty: CheckDifficulty = "routine"
    hours: int = Field(default=2, gt=0)
    fine: str | None = None  # The item a triumph makes, one rarity up.


class GatherFind(_Strict):
    item: str
    weight: int = Field(gt=0)
    level: int = Field(default=1, ge=1)  # Profession level needed to find it.


class Gathering(_Strict):
    profession: str
    hours: int = Field(default=4, gt=0)
    finds: tuple[GatherFind, ...] = Field(min_length=1)


class Perk(_Strict):
    """A profession's signature perk at level 1 (D-123): a check bonus, and for some a trade edge."""

    name: str
    check: str  # An everyday skill (check category).
    bonus: int = Field(gt=0)
    text: str
    gather_extra: int = Field(default=0, ge=0)  # More finds on every gather that finds anything.
    shard_sale_percent: int | None = Field(default=None, ge=0, le=100)  # What the Tallyhouse pays, of list.


class Crafts(_Strict):
    """`crafts.yaml`: trades, recipes and gathering (M3.5 item 2). Optional until its canon batch lands."""

    trades: dict[str, Trade] = Field(default_factory=dict)  # Profession id to its check.
    perks: dict[str, Perk] = Field(default_factory=dict)  # Profession id to its signature perk.
    recipes: tuple[Recipe, ...] = ()
    gathering: tuple[Gathering, ...] = ()
    town_materials: tuple[str, ...] = ()  # What a board town sells a crafter as they work (D-238).
    improve: Improve | None = None
    work: GearWork | None = None

    def recipe_of(self, recipe_id: str) -> Recipe | None:
        return next((r for r in self.recipes if r.id == recipe_id), None)

    def gathering_of(self, profession: str | None) -> Gathering | None:
        return next((g for g in self.gathering if g.profession == profession), None)


class Adapted(_Strict):
    """What `world/data/adapted/*.yaml` changes on the affinity rules alone, after its switches (MF7, D-216;
    `world/adapted.py` reads them). `closed` says why a skill or a Talent is no longer offered."""

    changed: tuple[Skill, ...] = ()  # Whole rows, each in place of the one in `skills` with its id.
    again: dict[str, int] = Field(default_factory=dict)  # Skills changed before, and how often (MF16).
    closed: dict[str, str] = Field(default_factory=dict)
    closed_talents: dict[str, str] = Field(default_factory=dict)

    def change_key(self, skill: str) -> str:
        """What a state keeps to know that the character knows of this change: a later one has its own."""
        return f"{skill} {again}" if (again := self.again.get(skill, 0)) else skill


@once
def _ids(rows: tuple[Any, ...]) -> tuple[str, ...]:
    return tuple(row.id for row in rows)


@once_for
def _everyday(basics: dict[str, tuple[str, ...]], kits: dict[str, tuple[str, ...]]) -> frozenset[str]:
    return frozenset(i for lists in (basics, kits) for ids in lists.values() for i in ids)


@once_for
def _with_changes(skills: tuple[Skill, ...], changed: tuple[Skill, ...]) -> tuple[Skill, ...]:
    rows = {s.id: s for s in changed}
    return tuple(rows.get(s.id, s) for s in skills)


class GameData(_Strict):
    gods: tuple[God, ...]
    affinities: Affinities
    mixes: Mixes | None = None  # MF6; None in canon without them: no mix has a name.
    oaths: tuple[Oath, ...]
    classes: tuple[BaseClass, ...]
    peoples: tuple[People, ...]
    affinity_rules: AffinityRules
    # MA.S3 (D-140): martial skill id to the 1 or 2 affinities that gate it on the affinity ruleset.
    martial_affinities: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    weapon_skills: tuple[str, ...] = ()  # Skills that work with the weapon in hand, whichever it is (D-316).
    # MA.S3b (D-142): each named affinity's 2 everyday Common skills, free when it wakes on that ruleset.
    affinity_kits: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    # MA.S3b (D-142): each named affinity's cheap learnable basics (taught, never free, never drawn).
    affinity_basics: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    professions: Professions
    origins: Origins
    rewards: Rewards
    clocks: tuple[Clock, ...]
    combat: Combat
    regions: Regions
    bounties: tuple[Bounty, ...]
    everyday_skills: tuple[EverydaySkill, ...]
    specialities: tuple[Speciality, ...] = ()
    factions: tuple[Faction, ...]
    forms: tuple[FormRule, ...] = ()
    purposes: tuple[Purpose, ...] = ()
    sizes: Sizes | None = None
    skill_growth: SkillGrowth | None = None
    skill_evolutions: SkillEvolutions | None = None
    talent_growth: TalentGrowth | None = None
    unique_talents: UniqueTalents | None = None  # D-261; None in canon without them: none are dealt.
    ledger_tasks: LedgerTasks | None = None  # D-256; None in canon without them: none are dealt.
    conditions: tuple[Condition, ...] = ()
    effects: tuple[Effect, ...] = ()
    counts: dict[str, Count] = Field(default_factory=dict)  # MP.S1.
    own_things: tuple[OwnThing, ...] = ()  # MP3.S1.
    own_does: tuple[str, ...] = ()  # Further `OWN_DOES`, of the affinities of MF15.
    grounds: dict[str, GroundRow] = Field(default_factory=dict)  # MP2.S12.
    fight_tricks: FightTricks | None = None  # D-254; None in canon without them: no fight takes a trick.
    weathers: dict[str, WeatherRow] = Field(default_factory=dict)  # D-208.
    elements: Elements | None = None
    backlash: Backlash | None = None
    skills: tuple[Skill, ...] = ()
    adapted: Adapted = Field(default_factory=Adapted)  # MF7.
    talents: Talents | None = None
    rare_skills: RareSkills | None = None  # MF4; None in canon without them: none can be found.
    discoveries: tuple[Discovery, ...] = ()
    branches: tuple[Branch, ...] = ()
    items: tuple[Item, ...] = ()
    titles: tuple[Title, ...] = ()
    evolutions: tuple[Evolution, ...] = ()
    foes: tuple[FoeKind, ...] = ()
    rifts: tuple[Rift, ...] = ()
    crafts: Crafts = Field(default_factory=Crafts)
    petitions: tuple[PetitionTemplate, ...] = ()
    rival: Rival | None = None
    companions: Companions | None = None  # MF.S6; None in canon without them: nobody can join.
    ally_skills: AllySkills = Field(default_factory=AllySkills)  # MF.S6c.
    rare_deeds: tuple[RareDeed, ...] = ()  # These two from `world/hunts/*.yaml` (`world/hunts.py`).
    rare_hunts: tuple[RareHunt, ...] = ()
    companion_stories: tuple[CompanionStory, ...] = ()  # From `world/companions/*.yaml` (`world/companions.py`).
    written_people: tuple[WrittenPerson, ...] = ()  # From the same folder (D-184).
    vows: Vows | None = None  # MF.S9; None in canon without them: no vow can be sworn.
    arcs: tuple[Arc, ...] = ()  # From `world/arcs/*.yaml` (M4.S2), loaded by `world/arcs.py`.
    stories: StoryRules | None = None  # D-236; None in canon without them: no written story comes near.
    jobs: JobRules | None = None
    home: HomeRules | None = None
    weeks: Weeks | None = None  # MF.S10; None in canon without them: there is no week to take.
    trial: TrialRules = Field(default_factory=TrialRules)  # MF8.S10.
    past: PastRules | None = None  # MF.S11; None in canon without them: nobody from an earlier game appears.
    job_templates: tuple[JobTemplate, ...] = ()  # These two from `world/jobs/*.yaml` (`world/jobs.py`).
    rift_themes: tuple[RiftTheme, ...] = ()

    def beat_of(self, beat_id: str) -> tuple[Arc, Beat] | None:
        """The arc beat with this id, and its arc; None for bounties, rival scenes and unknown ids."""
        return next(((a, b) for a in self.arcs for b in a.beats if b.id == beat_id), None)

    def arc_of(self, arc_id: str | None) -> Arc | None:
        return row_of(self.arcs, arc_id)

    def skills_on(self, affinity_rules: bool) -> tuple[Skill, ...]:
        """Every skill's row as the character's ruleset has it: the affinity rules change some (MF7)."""
        if not affinity_rules or not self.adapted.changed:
            return self.skills
        return _with_changes(self.skills, self.adapted.changed)

    def shard_skills(self, element: str, rarity: str) -> tuple[str, ...]:
        """The skills a skill shard of this element and rarity can teach: every class's list, but no path
        skill and no retired one (owner's form prof1, D-123)."""
        basics = self.basic_ids()  # MA.S3b: taught, never drawn (D-142).
        return tuple(
            s.id
            for s in self.skills
            if s.affinity == element and s.rarity == rarity and not s.path and not s.evolution and not s.cut
            and s.id not in basics
            and s.joins is None  # Only a full rest offers one (MP3, D-199).
        )

    def basic_ids(self) -> frozenset[str]:
        """Every cheap learnable basic (MA.S3b, D-142)."""
        return frozenset(i for ids in self.affinity_basics.values() for i in ids)

    def everyday_magic(self) -> frozenset[str]:
        """The small spells of every affinity that win no fights: the core kits and the cheap basics (D-214)."""
        return _everyday(self.affinity_basics, self.affinity_kits)

    def god_ids(self) -> tuple[str, ...]:
        return _ids(self.gods)

    def faction_ids(self) -> tuple[str, ...]:
        return tuple(f.id for f in self.factions)

    def everyday_ids(self) -> tuple[str, ...]:
        return _ids(self.everyday_skills)

    def speciality_of(self, speciality: str) -> Speciality | None:
        return row_of(self.specialities, speciality)

    def form_rule(self, form: str | None) -> FormRule | None:
        return row_of(self.forms, form)

    def talent_of(self, talent_id: str | None) -> Talent | None:
        if self.unique_talents is not None and talent_id is not None and talent_id.startswith("unique_"):
            return self.unique_talents.talent(talent_id)
        return row_of(self.talents.talents, talent_id) if self.talents else None

    def purpose_of(self, purpose_id: str) -> Purpose | None:
        return row_of(self.purposes, purpose_id)

    def condition_of(self, condition_id: str) -> Condition | None:
        return row_of(self.conditions, condition_id)

    def effect_of(self, effect_id: str) -> Effect | None:
        return row_of(self.effects, effect_id)

    def foe_of(self, foe_id: str | None) -> FoeKind | None:
        return row_of(self.foes, foe_id)

    def petition_of(self, template_id: str | None) -> PetitionTemplate | None:
        return row_of(self.petitions, template_id)

    def rift_of(self, rift_id: str | None) -> Rift | None:
        return row_of(self.rifts, rift_id)

    def item_of(self, item_id: str) -> Item | None:
        return row_of(self.items, item_id)

    def class_of(self, class_id: str | None) -> BaseClass | Evolution | None:
        """A base class or an evolved one, by id. The engine treats both the same after evolving."""
        return row_of(self.classes, class_id) or row_of(self.evolutions, class_id)
