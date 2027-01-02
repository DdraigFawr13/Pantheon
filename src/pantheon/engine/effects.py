"""Element signatures in fights: 29 effect kinds (skills rework S3, S4; spec skills-rework.md; D-102, D-103).

A signature is a row of `world/data/effects.yaml` (data); its `kind` is one rule here (code). A skill's
`effects` name its signatures, and they replace its affinity's `applied_by` condition
(`magic.hit_conditions`). Every number comes from the row, sized by rarity and insight (Sizing); the only
die here is the `strays` check, on the `world` stream. S3 built ten kinds and S4 the other seven (`drain`,
`regrow`, `sustain`, `cleanse`, `tether`, `blood_price`, `sure_flee`). D-128 adds seven for Rare and
above: `detonate`, `execute`, `steal`, `trigger`, `field`, `summon` and `overdrive`. MP.S1 (D-180) adds
`charge`, which builds a count up in a fight, and `release`, which spends it (`counts.yaml`); MP.S2 adds
`stance`, a lasting way of fighting, one at a time; MP2.S6 (D-198) lets one mark who strikes, cost or give
back HP, bar healing, or climb. MP2.S7 adds `shell`, spare health that blows take first, and `shed`, which
throws it off for more hits. MP2.S8 adds `answer`, which meets a blow a foe shows, `foresee`, which shows
their next moves, and `tie`, which makes foes share hits or conditions. MP2.S9 adds `later`, which waits and
lands some exchanges on, `hasten`, which lands what waits now, `pass_debt`, which makes a waiting price the
foe's, and `away`, which sends a foe out of the world. MP2.S10 adds `hold`, which spreads this exchange's
harm over the next ones, `ease`, which cuts what is held, and `undo`, which gives back what the last exchange
cost; and a `charge` may build when a blow hurts. MP2.S11 adds `body`, a thing beside the character that takes
the first blow of each exchange and may strike, `mend_body`, which lets it take more, and `spend_body`, which
gives it up for hits. MP2.S12 adds `ground`, which changes what the fight stands on (`engine/ground.py`,
`grounds.yaml`), `worst`, which does the ground's worst to a foe, and `throw`, which throws it into the next
one; and a `condition` may go on `all`. MP3.S1 (D-199) adds `own`, what only one affinity's skills do;
`engine/own/` holds those rules.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import zip_longest
from typing import Any, NamedTuple

from pantheon.engine import foe_hp
from pantheon.engine.checks import MINUS, adds
from pantheon.engine.magic import apply_condition, has_effect, hit_length, size_rarity, skill_affinities, wake
from pantheon.engine.skill_growth import SMALL_KEEPS
from pantheon.engine.state import Body, Fight, Foe, GameState, Ground, SelfEffect, Shell, Tie
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import PLAIN, RARITIES, Effect, GameData, GroundRow, Skill, StanceSide

BUILT = frozenset(
    {
        "condition",
        "extra_hit",
        "ignore_guard",
        "slip",
        "retaliate",
        "bonus",
        "spread",
        "chain",
        "extra_move",
        "story",
        "drain",
        "regrow",
        "sustain",
        "cleanse",
        "tether",
        "blood_price",
        "sure_flee",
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
    }
)
FIGHT = 99  # "exchanges: fight" counts down from here: no fight lasts so long.
STANCE = "stance"  # The `source` of the HP a stance costs.
LATER = "later"  # The `source` of the hits, healing and price of an effect that waited.
HARM = "held_harm"  # The `source` of held harm as it comes off.
BODY = "body"  # The `source` of the hits a body strikes, or costs the others as it is given up.
CREATURE = "creature"  # In `Fight.own_words`: the skill whose creature is beside the character (Summoning).
AIMED = "aimed"  # On a foe: the exchange in which the character's helpers strike at it (Side by Side).
HIT_FORMS = ("bolt", "strike")
SELF_FORMS = ("ward", "guard", "wall", "move")  # Their signatures fire when cast, on the character.
SELF_KINDS = (
    "slip",
    "retaliate",
    "bonus",
    "regrow",
    "sustain",
    "trigger",
    "field",
    "summon",
    "answer",
    "later",
    "hold",
)  # Timed on the character, from `on_cast`.
WHEN_KINDS = ("condition", "extra_hit", "drain", "ground")  # The kinds whose `when` the preview words.
STATS = ("attack", "defence", "mend", "check")  # What a `bonus` may add to.
# Which kinds each form carries, for the preview: a kind outside its form's list has no fight effect.
_ON_HIT = (
    "condition", "extra_hit", "ignore_guard", "spread", "chain", "drain", "tether", "story",
    "detonate", "execute", "steal", "release", "shed", "tie", "own",
    "hasten", "pass_debt", "spend_body", "ground", "worst", "throw",
)  # fmt: skip
_ON_SELF = (
    "condition", "slip", "retaliate", "bonus", "regrow", "sustain", "cleanse", "story",
    "trigger", "field", "summon", "charge", "stance", "shell", "answer", "foresee",
    "later", "hasten", "hold", "ease", "undo", "body", "mend_body", "ground", "own",
)  # fmt: skip
_ON_MEND = (
    "slip", "retaliate", "bonus", "regrow", "sustain", "cleanse", "story", "trigger", "summon", "shell",
    "own",
)  # fmt: skip
_ON_BIND = ("condition", "tether", "story", "steal", "away", "own")
# Whole-number params an `overdrive` multiplies on the skill's other signatures (a FIGHT span is left alone).
_OVERDRIVE_KEYS = (
    "hits", "exchanges", "amount", "foes", "blows", "percent", "count", "hits_per", "max", "at_most",
    "window",
)  # fmt: skip


@dataclass(frozen=True)
class Active:
    """One of a skill's signatures with its numbers sized for this character."""

    effect: Effect
    params: dict[str, Any]

    @property
    def kind(self) -> str:
        return self.effect.kind

    @property
    def tag(self) -> str:
        return tag(self.effect, self.params)


@dataclass(frozen=True)
class Facts:
    """What a signature's `when` reads about its target, taken before the hit changes anything."""

    conditions: frozenset[str]
    guarding: bool
    element: str | None
    left: dict[str, int] = field(default_factory=dict)  # Exchanges left per condition (`detonate`).
    intent: str | None = None  # The blow it is about to land; None when it shows none, or cannot strike.
    tied: bool = False  # Tied to another foe that still stands.
    body: str | None = None  # The effect of the body beside the character.
    ground: str = PLAIN  # What the fight stands on.
    tallest: bool = False  # No foe has more HP left (Tallest First, D-258).


def insight_level(state: GameState, skill_id: str) -> int:
    """A skill's steps of Stronger (Insight before D-258); Sizing adds `grows` once for each."""
    return state.insight.get(skill_id, 0)


def _span(left: Any) -> str:
    return "the fight" if isinstance(left, int) and left >= FIGHT else str(left)


def _s(n: Any) -> str:
    return "" if n == 1 else "s"


def _trigger_words(n: dict[str, Any]) -> str:
    if n.get("on") == "downed":
        return f"a blow that would Down you leaves {n['heal_percent']} % HP instead"
    said = [
        *([f"{n['hits']} hit{_s(n['hits'])}"] if n.get("hits") else []),
        *([f"{n['condition']} ({n['exchanges']})"] if n.get("condition") else []),
    ]
    return f"the first foe to strike you takes {' and '.join(said)}"


def _shell_words(n: dict[str, Any]) -> str:
    if n.get("overheal"):
        return f"what heals you past full becomes a shell, up to {n['to']} % HP"
    most, burst = n.get("to", n["percent"]), n.get("burst")
    said = [
        f"a shell of {n['percent']} % HP",
        *([f"up to {most} %"] if most > n["percent"] else []),
        *([f"{n['regrow']} % back each turn until it breaks"] if n.get("regrow") else []),
        *([f"{n['fallen']} % more for each foe that falls"] if n.get("fallen") else []),
        *([f"whoever breaks it is {burst['condition']} ({burst['exchanges']})"] if burst else []),
    ]
    return ", ".join(said)


def _answer_words(n: dict[str, Any]) -> str:
    met = "blow of any kind" if n["intent"] == "any" else f"{n['intent']} blow"
    return f"the first {met} lands on nothing, and that foe loses {n['hits']} hit{_s(n['hits'])}"


def _tie_words(shares: str, foes: int) -> str:
    """What passes between that many tied foes."""
    if shares == "hits":
        return "a clean hit on one costs " + ("the other" if foes == 2 else "each of the others") + " 1 hit"
    every = "both" if foes == 2 else "all of them"
    if shares == "bleeding":
        return f"when one bleeds, {every} bleed"
    if shares == "falls":  # Tie Them All's (MF16): its own rule does it.
        return "when one falls, it pulls at " + ("the other" if foes == 2 else "the others")
    return f"what you put on one goes on {every}"


def _later_words(n: dict[str, Any], when: str) -> str:
    """What a `later` will do as it stands, and when."""
    if n["does"] == "heal":
        return f"{when} you heal {n['amount']} % HP"
    if n["does"] == "pay":
        return f"{when} you pay {n['amount']} % HP, never your last"
    grows = n.get("per_guard") and n["amount"] < n["to"]
    more = f", and {n['per_guard']} more for each guard until then, to {n['to']}" if grows else ""
    who = "every foe" if n.get("all") else "the first foe"
    return f"{when} {who} loses {n['amount']} hit{_s(n['amount'])}{more}"


def _hold_words(n: dict[str, Any]) -> str:
    both = "your companion's harm this turn is yours, and all of it" if n.get("companion") else ""
    return f"{both or 'the harm of this turn'} comes off over the next {n['turns']}"


def _body_words(n: dict[str, Any]) -> str:
    turns = {1: "every turn", 2: "every second turn"}.get(n["every"], f"every {n['every']} turns")
    strikes = f", and strikes {turns}" if n["every"] else ""
    return f"a {n['name']} takes the first blow each turn, {n['blows']} in all{strikes}"


def _spend_body_words(n: dict[str, Any]) -> str:
    hits = f"{n['hits']} hit{_s(n['hits'])}"
    gain = f"every other foe loses {hits}" if n.get("others") else f"+{hits}"
    return f"{gain} if you give up your {n['noun']}"


def _worst_words(n: dict[str, Any]) -> str:
    return f"the ground does its worst; on plain ground, {n['condition']} ({n['exchanges']})"


def _own_words(n: dict[str, Any]) -> str:
    """An `own` that spends all of a count on a clean hit; any other says it in its row (MP3)."""
    if n["does"] != "spend_all":
        return str(n["says"]).format(**n)
    most = f"{n['least']} or more {n['label'].lower()}" if n["least"] > 1 else n["label"].lower()
    said = [
        f"spends all your {most} for +{n['hits']} hit{_s(n['hits'])}",
        *([f"every foe is {n['condition']} ({n['exchanges']})"] if n.get("condition") else []),
    ]
    return " and ".join(said)


def _gain(n: dict[str, Any]) -> str:
    """What a bonus adds: to a roll in steps on the d20 (D-259), to a guard or a heal in percent."""
    stat, amount = n["stat"], int(n["amount"])
    if stat in ("attack", "check"):
        return f"{adds(amount)} {'to hit' if stat == 'attack' else 'on every roll'}"
    return f"{'+' if amount >= 0 else MINUS}{abs(amount)} {stat}"


def tag(effect: Effect, params: dict[str, Any]) -> str:
    """The effect's short words, the same in the preview, the Ledger and the fight panel (GAME-02)."""
    name, n = effect.name, params
    match effect.kind:
        case "condition":
            return f"{name} ({_span(n['exchanges'])})"
        case "extra_hit":
            return f"{name}: +{n['hits']} hit{'s' if n['hits'] != 1 else ''}"
        case "ignore_guard":
            return f"{name}: ignores its guard"
        case "slip":
            return f"{name}: {n['blows']} blow{'s' if n['blows'] != 1 else ''}"
        case "retaliate":
            back = [
                *([f"{n['hits']} hit{_s(n['hits'])} back"] if n["hits"] else []),
                *([f"whoever strikes is {n['condition']} ({n['turns']})"] if n.get("condition") else []),
            ]
            return f"{name}: {', '.join(back)} ({_span(n['exchanges'])})"
        case "bonus":
            return f"{name}: {_gain(n)} ({_span(n['exchanges'])})"
        case "spread":
            return f"{name}: to {n['foes']} more foe{'s' if n['foes'] != 1 else ''}"
        case "chain":
            return f"{name}: jumps to {n['foes']} more foe{'s' if n['foes'] != 1 else ''}"
        case "extra_move":
            return f"{name}: a second move"
        case "drain":
            return f"{name}: heal {n['percent']} % per hit"
        case "regrow":
            per = f" for each foe that is {n['per']}" if n.get("per") else ""
            ally = f", and {n['ally']} hit{_s(n['ally'])} for your companion" if n.get("ally") else ""
            return f"{name}: {n['percent']} % back each exchange{per}{ally} ({_span(n['exchanges'])})"
        case "sustain":
            return f"{name}: the next blow that would Down you leaves 1 HP"
        case "cleanse":
            return f"{name}: ends {n['count']} backlash cost{'s' if n['count'] != 1 else ''}"
        case "tether":
            return f"{name}: {n['hits']} hit{'s' if n['hits'] != 1 else ''} when you are hurt"
        case "blood_price":
            return f"{name}: paid in HP, +{n['hits']} hit{'s' if n['hits'] != 1 else ''} on a clean hit"
        case "sure_flee":
            return f"{name}: a flight that cannot fail"
        case "detonate":
            return f"{name}: uses up {n['condition']}, +{n['hits_per']} hit{_s(n['hits_per'])} per turn left"
        case "execute":
            return f"{name}: finishes a foe at {n['at_most']} hit{_s(n['at_most'])} or fewer"
        case "steal":
            return f"{name}: foe {n['condition']} ({n['exchanges']}), you {_gain(n)}"
        case "trigger":
            return f"{name}: {_trigger_words(n)} ({_span(n['window'])})"
        case "field":
            said = [
                *([f"every foe {n['condition']} each exchange"] if n.get("condition") else []),
                *([_gain(n)] if n.get("stat") else []),
            ]
            return f"{name}: {', '.join(said)} ({_span(n['exchanges'])})"
        case "summon":
            hits = f"{n['hits']} hit{_s(n['hits'])}"
            return f"{name}: {hits} on the first foe each exchange ({_span(n['exchanges'])})"
        case "overdrive":
            return f"{name}: pay {n['hp_percent']} % HP, effects x{n['multiplier']}"
        case "charge":
            each = " each turn a blow hurts you" if n.get("on") == "hurt" else ""
            return f"{n['label']} +{n['add']}{each}"
        case "release":
            return f"{name}: +1 hit for each of up to {n['limit']} {n['label'].lower()}"
        case "stance":  # `params` is one side of it, as it is up on the character.
            return f"{n['name']}: {n['does']}"
        case "shell":
            return f"{name}: {_shell_words(n)}"
        case "own":
            return f"{name}: {_own_words(n)}"
        case "shed":
            return f"{name}: +{n['hits']} hit{_s(n['hits'])} if you throw off your shell"
        case "answer":
            return f"{name}: {_answer_words(n)}"
        case "foresee":
            return f"{name}: see each foe's next {n['intents']} moves"
        case "tie":
            ties = "ties it to the next foe" if n["foes"] == 2 else f"ties up to {n['foes']} foes"
            return f"{name}: {ties}: {_tie_words(n['shares'], n['foes'])}"
        case "later":
            return f"{name}: {_later_words(n, f'in {n["turns"]} turn{_s(n["turns"])}')}"
        case "hasten":
            return f"{name}: what you have waiting lands now"
        case "pass_debt":
            return f"{name}: +{n['hits']} hit{_s(n['hits'])} if you owe a debt, and you pay nothing"
        case "away":
            return f"{name}: out of the world, it cannot act or be hit ({n['exchanges']})"
        case "hold":
            return f"{name}: {_hold_words(n)}"
        case "ease":
            return f"{name}: {n['percent']} % of the harm still held is gone"
        case "undo":
            return f"{name}: get back the HP the last turn cost you, once a fight"
        case "body":
            return f"{name}: {_body_words(n)}"
        case "mend_body":
            return f"{name}: your {n['noun']} can take {n['blows']} more blow{_s(n['blows'])}, to {n['most']}"
        case "spend_body":
            return f"{name}: {_spend_body_words(n)}"
        case "ground":
            return f"{name}: the ground is {n['to']}{' again' if n['to'] == PLAIN else ''}"
        case "worst":
            return f"{name}: {_worst_words(n)}"
        case "throw":
            return f"{name}: thrown into the next foe, which loses {n['hits']} hit{_s(n['hits'])}"
        case "narrow":
            return f"{name}: one foe at a time can reach you ({_span(n['exchanges'])})"
        case "deflect":
            blows = "each blow" if n["blows"] >= FIGHT else f"the first {n['blows']} blow{_s(n['blows'])}"
            return f"{name}: {blows} at you each turn lands on a foe instead ({_span(n['exchanges'])})"
    return f"{name}: story only"


def sized(state: GameState, data: GameData, skill: Skill, effect: Effect) -> dict[str, Any]:
    """The row's `params` for this skill: each `grows` key adds once per rarity row above Common and once per
    insight level. A `when` and a text value pass through; `fight` and `scene` become `FIGHT`."""
    rarity = size_rarity(state, data, skill.id)
    steps = RARITIES.index(rarity) + insight_level(state, skill.id)
    found: dict[str, Any] = {}
    for key, value in effect.params.items():
        if key in effect.grows and isinstance(value, int):
            value += effect.grows[key] * steps
        found[key] = FIGHT if key == "exchanges" and value in ("fight", "scene") else value
    counted = data.counts.get(str(effect.params.get("count")))
    if (
        counted is not None
    ):  # A `charge`, `release` or `own` carries its count's name and most, for its words.
        found |= {"label": counted.name, "limit": counted.max}
    if effect.kind == "stance":
        found["sides"] = _sides(data, effect)
    body = data.effect_of(_works_on(effect.params))
    if body is not None:  # What the words call it, and the most it can take.
        found |= {"noun": body.params["name"], "most": body.params["blows"]}
    return found


def _works_on(params: dict[str, Any]) -> str:
    """The `body` effect that a `mend_body`, a `spend_body` or a `body_stands` test names; empty for none."""
    return str(params.get("of") or (params.get("when") or {}).get("body_stands", ""))


def active(state: GameState, data: GameData, skill: Skill | None) -> list[Active]:
    """A skill's signatures whose kinds are built, in order (a skill with none keeps the old rule)."""
    if skill is None or not skill.effects:
        return []
    found = [data.effect_of(e) for e in skill.effects]
    acts = [Active(e, sized(state, data, skill, e)) for e in found if e is not None and e.kind in BUILT]
    if state.fight is not None and state.fight.used_bare(skill.id):  # Half Price (D-258).
        kept = SMALL_KEEPS if skill.form in HIT_FORMS else frozenset({"story"})  # A small block only blocks.
        acts = [a for a in acts if a.kind in kept]
    drive = next((a for a in acts if a.kind == "overdrive"), None)
    if drive is None:
        return acts
    times = int(drive.params["multiplier"])  # Overdrive (D-128): every other signature is stronger.
    return [a if a is drive else Active(a.effect, _times(a.params, times)) for a in acts]


def marks_of(state: GameState, data: GameData, skill: Skill) -> dict[str, int]:
    """The marks a skill leaves on the foe it hits, with their turns, for a Talent that leaves them another
    way too (D-257): the conditions of its own that need nothing first, else the mark of its affinity."""
    if skill.form not in HIT_FORMS or data.talent_growth is None:
        return {}
    mine = [
        a.params for a in active(state, data, skill) if a.kind == "condition" and not a.params.get("when")
    ]
    if mine:
        return {str(p["condition"]): int(p["exchanges"]) for p in mine}
    marks = [data.talent_growth.marks[a] for a in skill_affinities(state, data, skill)]
    return {c: hit_length(data, c) for c in marks}


def leave_marks(sim: Simulation, foe: Foe, skill: Skill) -> list[str]:
    """`marks_of` this skill, put on a foe that is still up. Returns the words."""
    marks = marks_of(sim.state, sim.rules.data, skill) if foe.hp else {}
    return [apply_condition(sim, foe, c, turns) or "" for c, turns in marks.items()]


def _of_kind(state: GameState, data: GameData, skill: Skill | None, kind: str) -> list[Active]:
    """Those of its signatures that are of this kind. Most skills have none, and that is seen before any
    number is worked out: every move asks this of its skill several times."""
    rows = [data.effect_of(e) for e in skill.effects] if skill is not None else []
    if not any(row is not None and row.kind == kind for row in rows):
        return []
    return [a for a in active(state, data, skill) if a.kind == kind]


def _times(params: dict[str, Any], times: int) -> dict[str, Any]:
    return {
        k: v * times
        if k in _OVERDRIVE_KEYS and isinstance(v, int) and not (k == "exchanges" and v >= FIGHT)
        else v
        for k, v in params.items()
    }


HP_SPARED = "hp_spared"  # On the fight: how many more times a skill costs no HP.


def hp_spared(state: GameState) -> int:
    """How many more times in this fight a skill that would cost the character HP costs none (Clot, MF16)."""
    return state.fight.own.get(HP_SPARED, 0) if state.fight is not None else 0


def spare_hp(sim: Simulation) -> bool:
    """A skill is about to take its price in HP: whether it takes none, which uses one of those times up."""
    left = hp_spared(sim.state)
    if left:
        said = f"Clot: this skill costs no HP ({left - 1} more)"
        sim.emit("own_changed", {"key": HP_SPARED, "to": left - 1 or None, "tag": said})
    return left > 0


def overdrive_cost(state: GameState, data: GameData, skill: Skill | None, spared: bool = True) -> int:
    """HP an `overdrive` skill costs on top of its pool (0 for a skill with none). `spared`: counting what
    `hp_spared` leaves out."""
    if spared and hp_spared(state):
        return 0
    found = _of_kind(state, data, skill, "overdrive")
    if not found or skill is None or not _carries(skill, "overdrive"):
        return 0
    return math.ceil(state.max_hp * int(found[0].params["hp_percent"]) / 100)


def facts(data: GameData, foe: Foe, fight: Fight | None) -> Facts:
    intent = next(i for i in data.combat.intents if i.id == foe.intent)
    blocked = foe.foiled or any(
        left > 0 and (c := data.condition_of(n)) is not None and c.effect in ("no_blow", "no_guard")
        for n, left in foe.conditions.items()
    )
    return Facts(
        frozenset(n for n, left in foe.conditions.items() if left > 0),
        bool(intent.guards) and not blocked,
        foe.affinity,
        {n: left for n, left in foe.conditions.items() if left > 0},
        intent.id
        if intent.damage_percent and not foe.foiled and not has_effect(data, foe, "no_blow")
        else None,
        foe.id in [f.id for f in tied(fight)],
        fight.body.effect if fight is not None and fight.body is not None else None,
        fight.ground.id if fight is not None and fight.ground is not None else PLAIN,
        fight is not None and all(f.hp <= foe.hp for f in fight.standing),
    )


def holds(params: dict[str, Any], seen: Facts) -> bool:
    """A `when` test (`{}`: always)."""
    when = params.get("when") or {}
    if "target_has" in when and when["target_has"] not in seen.conditions:
        return False
    if "target_guarding" in when and bool(when["target_guarding"]) != seen.guarding:
        return False
    if "foe_intent" in when and when["foe_intent"] != seen.intent:
        return False
    if "target_tied" in when and bool(when["target_tied"]) != seen.tied:
        return False
    if "body_stands" in when and when["body_stands"] != seen.body:
        return False
    if "ground" in when and when["ground"] != seen.ground:
        return False
    return not ("foe_element" in when and seen.element not in when["foe_element"])


def rule_words(effect: Effect) -> str:
    """A change's rule on its own, as the sheet and the page list the weaves: the short words and what must be
    true of the foe for it to work (D-227)."""
    params: dict[str, Any] = dict(effect.params)
    when = _needs(effect.kind, params)
    foe = "the foe's affinity is" if "foe_element" in (params.get("when") or {}) else "the foe is"
    return tag(effect, params) + when.replace("it is", foe)


def _needs(kind: str, params: dict[str, Any]) -> str:
    """What must be true for an effect of this kind to work, after its short words; empty if nothing must."""
    if kind == "chain":  # As `chain_targets` picks them.
        return ", if another foe has a condition"
    if kind == "spread":
        return f", if it is {params['condition']}"
    return _when_words(params) if kind in WHEN_KINDS else ""


def _when_words(params: dict[str, Any]) -> str:
    when = params.get("when") or {}
    said = [
        *([f"it is {when['target_has']}"] if "target_has" in when else []),
        *(["it is guarding"] if when.get("target_guarding") else []),
        *([f"it is about to land a {when['foe_intent']} blow"] if "foe_intent" in when else []),
        *(["it is tied to another foe"] if when.get("target_tied") else []),
        *([f"your {params['noun']} stands"] if "body_stands" in when else []),
        *([f"the ground is {when['ground']}"] if "ground" in when else []),
        *([f"it is {' or '.join(when['foe_element'])}"] if "foe_element" in when else []),
    ]
    return f", if {' and '.join(said)}" if said else ""


def carries(skill: Skill, kind: str) -> bool:
    """Whether a skill's form acts on a signature of this kind; a weave of one it cannot carry is refused."""
    return _carries(skill, kind)


def _carries(skill: Skill, kind: str) -> bool:
    return form_carries(skill.form, kind)


def forms_for(kind: str) -> list[str]:
    """The forms that take a signature of this kind, in the order the player meets them (D-232)."""
    return [f for f in (*HIT_FORMS, *SELF_FORMS, "mend", "bind") if form_carries(f, kind)]


def form_carries(form: str | None, kind: str) -> bool:
    """Whether a form acts on a signature of this kind (the others have no fight effect)."""
    if kind == "overdrive":
        return form in (*HIT_FORMS, *SELF_FORMS, "mend", "bind", "sense")
    if kind == "blood_price":
        return form in (*HIT_FORMS, *SELF_FORMS, "mend", "bind")
    if kind in ("extra_move", "sure_flee"):
        return form == "move"
    return kind in {
        "bolt": _ON_HIT,
        "strike": _ON_HIT,
        "ward": _ON_SELF,
        "guard": _ON_SELF,
        "wall": _ON_SELF,
        "move": _ON_SELF,
        "mend": _ON_MEND,
        "bind": _ON_BIND,
    }.get(form or "", ())


def _where(skill: Skill, a: Active) -> str:
    """On whom and when a signature acts, for the preview."""
    form = skill.form
    if a.kind == "condition":
        if a.params.get("all"):
            return "on every foe on a clean hit"
        return {
            "bolt": "on its target on a clean hit",
            "strike": "on its target on a clean hit",
            "bind": "on the foe it holds",
        }.get(form or "", "on each foe that strikes you")
    if a.kind == "story" or (a.kind == "own" and form == "bind"):
        return "for the story, no fight rule"
    if a.kind == "away":
        return "on a success"
    if a.kind in ("hasten", "ground"):
        return "on a clean hit" if form in HIT_FORMS else "when cast"
    if a.kind == "blood_price":
        return "when you pay its cost in HP"
    if a.kind == "tether":
        return "on a clean hit" if form in HIT_FORMS else "on the foe it holds"
    if a.kind == "sure_flee":
        return "when you flee: no roll"
    if a.kind == "cleanse":
        return "when cast" if form != "mend" else "when it heals"
    if a.kind == "steal":
        return "on a clean hit" if form in HIT_FORMS else "on the foe it holds"
    if a.kind in ("detonate", "execute"):
        return "on a clean hit"
    if a.kind == "overdrive":
        return "when you pay its cost"
    if a.kind == "trigger":
        return ("when it heals, then " if form == "mend" else "on you when cast, then ") + (
            "when a foe strikes you" if a.params.get("on") == "struck" else "when a blow would Down you"
        )
    if a.kind in ("field", "summon"):
        return "when it heals, then each exchange's end" if form == "mend" else "on you, each exchange's end"
    if a.kind in (
        "extra_hit",
        "ignore_guard",
        "spread",
        "chain",
        "drain",
        "release",
        "shed",
        "tie",
        "pass_debt",
        "spend_body",
        "worst",
        "throw",
    ) or (a.kind == "own" and form in HIT_FORMS):
        return "on a clean hit"
    return "when it heals" if form == "mend" else "on you when cast"


def preview(state: GameState, data: GameData, skill: Skill | None) -> list[tuple[str, str]]:
    """What a skill's signatures will do, as (tag, where), for the preview and the pick (GAME-02).

    The tags are the ones the commit writes to the Ledger; `where` says on whom and when."""
    if skill is None or skill.form is None:
        return []
    found = []
    for a in active(state, data, skill):
        if not _carries(skill, a.kind):
            continue
        if a.kind in ("ease", "undo") and state.fight is not None:
            found.append((_relief_words(state, a), _where(skill, a)))
            continue
        if a.kind == "charge" and not a.params.get("on") and _full(state.fight, a):
            found.append((_stays(a), "on you when cast"))
            continue
        if a.kind == "stance":
            found += _stance_preview(data, state.fight, a)
            continue
        if a.kind == "shell":
            found += _shell_preview(state, a, _where(skill, a))
            continue
        if a.kind in ("body", "mend_body") and state.fight is not None:
            found.append((_body_preview(state.fight, a), _where(skill, a)))
            continue
        if a.kind == "tie" and state.fight is not None and len(state.fight.standing) < 2:
            found.append((f"{a.effect.name}: there is no other foe to tie it to", _where(skill, a)))
            continue
        if a.kind in ("ground", "worst", "throw") and state.fight is not None:
            when = _when_words(a.params) if a.kind in WHEN_KINDS else ""
            found.append((_ground_preview(data, state.fight, a), _where(skill, a) + when))
            continue
        if a.kind in ("hasten", "pass_debt") and state.fight is not None:
            found.append((_ready_words(state.fight, a), _where(skill, a)))
            continue
        found.append((a.tag, _where(skill, a) + _needs(a.kind, a.params)))
    return found


def preview_line(state: GameState, data: GameData, skill: Skill | None) -> str:
    return "; ".join(f"{t} {where}" for t, where in preview(state, data, skill))


# A count (MP.S1) --------------------------------------------------------------------------------------------


def _full(fight: Fight | None, a: Active) -> bool:
    return fight is not None and fight.counts.get(str(a.params["count"]), 0) >= int(a.params["limit"])


def _stays(a: Active) -> str:
    return f"{a.params['label']} stay at {a.params['limit']}"


def _charge(sim: Simulation, a: Active) -> str:
    """A `charge` adds to its count, up to the most it holds; a full one changes nothing."""
    fight = sim.state.fight
    assert fight is not None
    if _full(fight, a):
        return f"{_stays(a)}."
    count, limit = str(a.params["count"]), int(a.params["limit"])
    to = min(limit, fight.counts.get(count, 0) + int(a.params["add"]))
    said = f"{a.params['label']}: {to} of {limit}"
    sim.emit("count_changed", {"count": count, "to": to, "tag": said})
    return f"{said}."


def starting_counts(state: GameState, data: GameData) -> dict[str, int]:
    """What a fight begins with: a count with a `start` is held by a character whose skills both build and
    throw it."""
    counted: dict[str, set[object]] = {"charge": set(), "release": set()}
    for held in state.usable_skills:
        for a in active(state, data, skill_data(state, data, held)):
            if a.kind in counted:
                counted[a.kind].add(a.params["count"])
    both = counted["charge"] & counted["release"]
    return {name: count.start for name, count in data.counts.items() if count.start and name in both}


def ready_counts(sim: Simulation) -> None:
    for name, held in starting_counts(sim.state, sim.rules.data).items():
        count = sim.rules.data.counts[name]
        sim.emit("count_changed", {"count": name, "to": held, "tag": f"{count.name}: {held} of {count.max}"})


class Spend(NamedTuple):
    """What a clean hit takes off a count, for how many hits more, and what spends it."""

    by: str
    kind: str  # The count's id; empty for hits that cost none.
    spent: int
    hits: int
    as_needed: bool = False  # One of the count for each hit, and only those the foe still needs (MP3).
    heals: int = 0  # Hits a Heal Instead Talent turned into healing: they are no longer in `hits` (MP3.S13).

    @property
    def free(self) -> str:
        """The words for hits that cost no count."""
        return f"{self.by}: {self.hits} hit{_s(self.hits)} more" if self.hits and not self.kind else ""


def spending(
    fight: Fight,
    skill: Skill | None,
    acts: list[Active],
    base: int,
    needs: int,
    most: dict[str, int] | None = None,
) -> list[Spend]:
    """What a clean hit that already does `base` hits spends: a `release` one of its count for each more hit
    it takes to bring the foe down (`needs` in all), then a stance 1 of its own, unless the `release` spends
    that count. Nothing (a spend of 0) when the hit itself does nothing or the foe needs no more. `most` caps
    what a `release` takes of a count (MP3, `own.room`)."""
    found: list[Spend] = []
    need = max(0, needs - base) if base else 0
    release = next((a for a in acts if a.kind == "release"), None)
    if release is not None and skill is not None:
        count = str(release.params["count"])
        spent = min(fight.counts.get(count, 0), need, (most or {}).get(count, need))
        found.append(Spend(skill.name, count, spent, spent))
        need -= found[0].spent
    stance = stance_of(fight)
    own = stance.params.get("spend") if stance is not None else None
    if stance is not None and own and own not in [s.kind for s in found]:
        spent = min(fight.counts.get(own, 0), need, 1)
        found.append(Spend(stance.name, own, spent, spent))
    return found


def spend(sim: Simulation, by: str, count: str, spent: int) -> str:
    """Take `spent` off a count for a hit by a skill or a stance, named `by`."""
    fight = sim.state.fight
    assert fight is not None
    said = f"{by} spends {sim.rules.data.counts[count].said(spent)}"
    sim.emit("count_changed", {"count": count, "to": fight.counts.get(count, 0) - spent, "tag": said})
    return f"{said}."


def chips(data: GameData, fight: Fight) -> list[str]:
    """What the fight panel shows on the character: a tag for each effect, the body beside them, the ground,
    the shell, the harm held, the tie, then each count."""
    up = [chip(data, e) for e in fight.self_effects if e.left > 0]
    shell = [f"{fight.shell.name}: {_holds(fight.shell)}"] if fight.shell is not None else []
    both = tied(fight)
    tie = [f"{fight.tie.name}: {_knot(fight.tie, both)}"] if fight.tie is not None and both else []
    harm = [f"Held harm: {_harm_words(fight.harm)}"] if sum(fight.harm) else []
    body = [f"Your {fight.body.name}: takes {_more(fight.body)}"] if fight.body is not None else []
    return up + body + ground_chips(data, fight) + shell + harm + tie + count_chips(data, fight)


def count_chips(data: GameData, fight: Fight) -> list[str]:
    """The fight panel's tag for each count above 0."""
    return [
        f"{data.counts[c].name} {n} of {data.counts[c].max}"
        for c, n in fight.counts.items()
        if n > 0 and c in data.counts
    ]


# A shell (MP2.S7) -------------------------------------------------------------------------------------------


def _part(state: GameState, percent: Any) -> int:
    """A percent of max HP, rounded up."""
    return -(-state.max_hp * int(percent) // 100)


def _most(state: GameState, a: Active) -> int:
    return _part(state, a.params.get("to", a.params.get("percent", 0)))


def _holds(shell: Shell) -> str:
    return f"shell {shell.hp} of {shell.max} HP"


def _same_shell(state: GameState, a: Active) -> Shell | None:
    """The shell that is up, if this signature is the one that made it."""
    up = state.fight.shell if state.fight is not None else None
    return up if up is not None and up.effect == a.effect.id else None


def _shell_preview(state: GameState, a: Active, where: str) -> list[tuple[str, str]]:
    up, same = state.fight.shell if state.fight is not None else None, _same_shell(state, a)
    if same is not None and same.hp >= _most(state, a):
        return [(f"{same.name}: the shell stays at {same.hp} HP", where)]
    when = "if a new one forms" if a.params.get("overheal") else "when cast"
    lost = [(f"your {up.name} shell is gone", when)] if up is not None and same is None else []
    return [(a.tag, where), *lost]


def _left_by(sim: Simulation, effect: str) -> str | None:
    """The skill that put this effect or shell on the character, if one did (MF7)."""
    return sim.state.fight.left_by.get(effect) if sim.state.fight is not None else None


def _set_shell(sim: Simulation, shell: Shell | None, said: str) -> str:
    sim.emit("shell_changed", {"shell": shell.model_dump() if shell is not None else None, "tag": said})
    return f"{said}."


def _down(fight: Fight) -> int:
    """Foes that have fallen so far; one that was talked down has not."""
    return sum(not f.hp and not f.settled for f in fight.foes)


def _raise_shell(sim: Simulation, a: Active, gain: int) -> list[str]:
    """Put up a shell of `gain` HP. The same skill's shell is added to, up to its most; another's is gone."""
    state = sim.state
    fight, most, same = state.fight, _most(state, a), _same_shell(state, a)
    assert fight is not None
    if gain <= 0:
        return []
    if same is not None and same.hp >= most:
        return [f"{same.name}: the shell stays at {same.hp} HP."]
    words = []
    if fight.shell is not None and same is None:
        words.append(_set_shell(sim, None, f"The {fight.shell.name} shell is gone"))
    up = Shell(
        effect=a.effect.id,
        name=a.effect.name,
        hp=min(most, (same.hp if same is not None else 0) + gain),
        max=most,
        params=a.params,
        felled=same.felled if same is not None else _down(fight),
    )
    return [*words, _set_shell(sim, up, f"{up.name}: {_holds(up)}")]


def overfills(state: GameState, data: GameData, skill: Skill | None) -> bool:
    """Whether a Mend has a use with no wounds: what it heals past full goes to a shell with room."""
    for a in active(state, data, skill):
        if a.kind == "shell" and a.params.get("overheal"):
            same = _same_shell(state, a)
            return same is None or same.hp < _most(state, a)
    return False


def overfill(sim: Simulation, acts: list[Active], spare: int) -> list[str]:
    """After a Mend: the `spare` HP it healed past full goes to its `overheal` shell."""
    return [
        w for a in acts if a.kind == "shell" and a.params.get("overheal") for w in _raise_shell(sim, a, spare)
    ]


def soak(sim: Simulation, amount: int) -> int:
    """The shell takes a blow's HP before the character does. Returns what gets through."""
    shell = sim.state.fight.shell if sim.state.fight is not None else None
    if shell is None or amount <= 0:
        return amount
    taken = min(amount, shell.hp)
    left = shell.model_copy(update={"hp": shell.hp - taken})
    if left.hp:
        _set_shell(sim, left, f"{shell.name}: the shell takes {taken} HP, {left.hp} left")
    else:
        _set_shell(sim, None, f"{shell.name}: the shell takes {taken} HP and breaks")
    return amount - taken


def burst(sim: Simulation, shell: Shell, hitters: list[Foe]) -> list[str]:
    """A shell with a `burst` broke: its condition goes on each foe whose blow was above 0."""
    put = shell.params.get("burst")
    if not put:
        return []
    name, turns = str(put["condition"]), int(put["exchanges"])
    said = f"{shell.name}: {name} ({turns})"
    with sim.done_by(_left_by(sim, shell.effect)):
        return [apply_condition(sim, foe, name, turns, tag=said) or "" for foe in hitters]


def tend_shell(sim: Simulation) -> None:
    """At the exchange's end a shell still up gains its `fallen` percent for each foe that fell since it was
    last counted, then its `regrow` percent, up to its most, while the character is up and a foe stands."""
    state, fight = sim.state, sim.state.fight
    if fight is None or fight.shell is None or not fight.standing or state.downed:
        return
    fell = _down(fight) - fight.shell.felled
    for key, times, why in (("fallen", fell, "grows as a foe falls"), ("regrow", 1, "grows back")):
        shell = fight.shell
        gain = _part(state, shell.params.get(key, 0)) * times
        if gain <= 0 or (shell.hp >= shell.max and key == "regrow"):
            continue
        up = shell.model_copy(update={"hp": min(shell.max, shell.hp + gain), "felled": shell.felled + fell})
        fell = 0
        said = (
            f"{up.name} {why}: {_holds(up)}"
            if up.hp > shell.hp
            else f"{up.name}: the shell stays at {up.hp} HP"
        )
        _set_shell(sim, up, said)


def shedding(fight: Fight, acts: list[Active], base: int, needs: int) -> Active | None:
    """The `shed` that throws the shell off for its hits on a clean hit that already does `base`; None keeps
    the shell: none is up, the hit itself does nothing, or the foe needs no more."""
    if fight.shell is None or not 0 < base < needs:
        return None
    return next((a for a in acts if a.kind == "shed"), None)


def throw_shell(sim: Simulation, a: Active) -> str:
    fight = sim.state.fight
    assert fight is not None and fight.shell is not None
    hits = f"{a.params['hits']} hit{_s(a.params['hits'])}"
    return _set_shell(sim, None, f"{a.effect.name} throws off the {fight.shell.name} shell for {hits} more")


# Answers and ties (MP2.S8) ----------------------------------------------------------------------------------


def answering(data: GameData, a: Active | SelfEffect, foes: list[Foe]) -> Foe | None:
    """The foe an `answer` meets: the first of these, in fight order, whose shown blow it matches."""
    wanted = a.params["intent"]
    return next(
        (f for f in foes if (shown := facts(data, f, None).intent) is not None and wanted in ("any", shown)),
        None,
    )


def answer(sim: Simulation, hitters: list[Foe]) -> list[tuple[Foe, str, int]]:
    """Before the blows: each `answer` up meets one of the foes whose blow would land. That foe loses the
    hits, and the caller drops its blow. Returns each foe met, the answer's name and the HP lost."""
    fight = sim.state.fight
    assert fight is not None
    met: list[tuple[Foe, str, int]] = []
    for e in [e for e in fight.self_effects if e.kind == "answer" and e.left > 0]:
        foe = answering(sim.rules.data, e, [f for f in hitters if f not in [m[0] for m in met]])
        if foe is None:
            continue
        landed = foe_hp.land(sim, foe, int(e.params["hits"]), source="answer", tag=e.name)
        met.append((foe, e.name, landed.damage))
    return met


def tied(fight: Fight | None) -> list[Foe]:
    """The tied foes still standing; none once fewer than two are."""
    if fight is None or fight.tie is None:
        return []
    found = [f for f in fight.standing if f.id in fight.tie.foes]
    return found if len(found) > 1 else []


def listed(names: list[str]) -> str:
    """Names as a sentence lists them: "Wolf, Hound and Rat"."""
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _knot(tie: Tie, foes: list[Foe]) -> str:
    return f"{listed([f.name for f in foes])} are tied; {_tie_words(tie.shares, len(foes))}"


def knot(fight: Fight, foe: Foe, acts: list[Active], named: Sequence[str] = ()) -> Tie | None:
    """The tie a clean hit on this foe makes: it and the next standing foes, as `Fight.others` lists them.
    None when the skill has none, or no other foe stands."""
    a = next((a for a in acts if a.kind == "tie"), None)
    others = [f.id for f in fight.others(foe.id, named)][: int(a.params["foes"]) - 1] if a else []
    if a is None or not others:
        return None
    return Tie(
        effect=a.effect.id,
        name=a.effect.name,
        shares=str(a.params["shares"]),
        foes=[foe.id, *others],
        passed=fight.tie.passed if fight.tie is not None else 0,  # One an exchange, whichever tie it uses.
    )


def _tie(sim: Simulation, foe: Foe, acts: list[Active]) -> list[str]:
    """Tie the foe that was hit to the next ones. The new tie replaces the old; one that is up on the same
    foes stays as it is."""
    fight = sim.state.fight
    assert fight is not None
    new, now = knot(fight, foe, acts, sim.also), fight.tie
    if new is None or (now and now.effect == new.effect and {f.id for f in tied(fight)} == set(new.foes)):
        return []
    said = f"{new.name}: {_knot(new, [f for f in fight.standing if f.id in new.foes])}"
    sim.emit("tie_changed", {"tie": new.model_dump(), "tag": said})
    return [f"{said}."]


def _through_hits(acts: list[Active]) -> bool:
    return any(a.kind == "tie" and a.params["shares"] == "hits" for a in acts)


def tie_first(sim: Simulation, foe: Foe, acts: list[Active]) -> list[str]:
    """A tie that shares hits goes on as the hit lands, so that hit goes through it too; `on_hit` puts on the
    others, once it is known that the foe still stands."""
    return _tie(sim, foe, acts) if _through_hits(acts) else []


def pulled(fight: Fight, tie: Tie | None, struck: list[str]) -> list[Foe]:
    """The foes a tie that shares hits costs 1 hit, when these ids took a clean one: every other foe tied to
    the first of them, fallen or not. None if a hit has gone through a tie in this exchange already."""
    if tie is None or tie.shares != "hits" or tie.passed == fight.exchange:
        return []
    first = next((i for i in struck if i in tie.foes), None)
    return [f for f in fight.reachable if f.id in tie.foes and f.id != first] if first is not None else []


def share(sim: Simulation, since: int) -> list[str]:
    """What the character has put on a tied foe since that event goes on the others tied to it, for the same
    span, if the tie shares it."""
    fight, words = sim.state.fight, []
    foes = {f.id: f for f in tied(fight)}
    if fight is None or fight.tie is None or fight.tie.shares in ("hits", "falls"):
        return []
    for type_, p in sim.events[since:]:
        if type_ != "condition_applied" or p["foe"] not in foes:
            continue
        name, left = str(p["condition"]), int(p["exchanges"])
        if fight.tie.shares == "bleeding" and name != "bleeding":
            continue
        known = sim.rules.data.condition_of(name)
        said = f"{fight.tie.name}: {known.name if known else name} ({_span(left)})"
        for other in foes.values():
            if other.id != p["foe"] and not other.away and other.conditions.get(name, 0) < left:
                with sim.done_by(p.get("by")):
                    words.append(apply_condition(sim, other, name, left, tag=said, tied=True) or "")
    return words


# Now or later (MP2.S9) --------------------------------------------------------------------------------------


def waiting(fight: Fight | None, *does: str) -> list[SelfEffect]:
    """The `later` effects still to land, oldest first; only those that do one of these, if any is named."""
    up = [e for e in fight.self_effects if e.kind == "later" and e.left > 0] if fight is not None else []
    return [e for e in up if not does or e.params["does"] in does]


def _ready_words(fight: Fight, a: Active) -> str:
    """What a `hasten` or a `pass_debt` would work on now."""
    if a.kind == "pass_debt":
        return a.tag if waiting(fight, "pay") else f"{a.effect.name}: you owe no debt"
    ready = [e.name for e in waiting(fight, "hits", "heal")]
    return f"{a.effect.name}: {listed(ready)} lands now" if ready else f"{a.effect.name}: nothing is waiting"


def check_waiting(state: GameState, data: GameData, skill: Skill | None) -> None:
    """Refuse a skill whose own effect is still to land, before anything is spent."""
    mine = [a.effect.id for a in _of_kind(state, data, skill, "later")]
    up = next((e for e in waiting(state.fight) if e.effect in mine), None)
    if up is not None:
        raise Rejected(f"{up.name} is still waiting: {_later_words(up.params, _when_due(up))}")


def _when_due(e: SelfEffect) -> str:
    return "at the end of this turn" if e.left == 1 else f"in {e.left} turns"


def grow_waiting(sim: Simulation) -> list[str]:
    """A guard adds its hits to each `later` with a `per_guard`, up to its most. It runs before the guard's
    own skill is cast, so the guard that starts one does not feed it."""
    words = []
    for e in waiting(sim.state.fight, "hits"):
        more = int(e.params.get("per_guard", 0))
        amount = min(int(e.params.get("to", 0)), int(e.params["amount"]) + more)
        if not more or amount <= int(e.params["amount"]):
            continue
        said = f"{e.name} grows to {amount} hits"
        params = {**e.params, "amount": amount}
        sim.emit("self_effect_applied", {**e.model_dump(), "params": params, "tag": said})
        words.append(f"{said}.")
    return words


def _land_later(sim: Simulation, e: SelfEffect) -> int:
    """One waiting effect lands and is over. Hits go to the first foe within reach, or to all of them, past
    any guard; with none within reach they go on waiting. Returns how many foes it brought down."""
    state, does, dropped = sim.state, e.params["does"], 0
    assert state.fight is not None
    foes = state.fight.reachable[: None if e.params.get("all") else 1] if does == "hits" else []
    if does == "hits" and not foes:
        return 0
    amount = 0
    if does == "heal" and state.hp > 0:
        amount = min(_part(state, e.params["amount"]), state.mendable)
    elif does == "pay":
        amount = max(0, min(_part(state, e.params["amount"]), state.hp - 1))
    said = f"{e.name} comes due" if does == "pay" else f"{e.name} lands"
    if does != "hits" and not amount:
        said += ", with nothing to heal" if does == "heal" else ", with nothing left to take"
    sim.emit("self_effect_ended", {"effect": e.effect, "name": e.name, "tag": said, "landed": True})
    if amount:
        kind = "heal" if does == "heal" else "damage"
        sim.emit("effect_applied", {"kind": kind, "amount": amount, "source": LATER, "reason": e.name})
    for foe in foes:
        foe_hp.land(sim, foe, int(e.params["amount"]), source=LATER, tag=e.name)
        wake(sim, foe)
        dropped += 0 if foe.hp else 1
    return dropped


def land_due(sim: Simulation) -> int:
    """At the exchange's end every `later` whose last exchange this is lands. Returns the foes it brought
    down."""
    return sum(_land_later(sim, e) for e in waiting(sim.state.fight) if e.left == 1)


def hasten(sim: Simulation) -> int:
    """Every waiting hit and heal lands now; a price still waits for its day. Returns the foes brought
    down."""
    return sum(_land_later(sim, e) for e in waiting(sim.state.fight, "hits", "heal"))


def pay_debts(sim: Simulation) -> None:
    """The fight is about to end: a price still waiting is paid now, then all the harm still held is taken
    (MP2.S10), neither with the last HP."""
    state = sim.state
    for e in waiting(state.fight, "pay"):
        _land_later(sim, e)
    _forgiven(sim)
    held = sum(state.fight.harm) if state.fight is not None else 0
    if held:
        _set_harm(sim, [])
        amount = max(0, min(held, state.hp - 1))
        if amount:
            sim.emit("effect_applied", _harm_lost(amount))


def passing(fight: Fight, acts: list[Active], base: int) -> tuple[Active, SelfEffect] | None:
    """The `pass_debt` of a clean hit that does something, and the price it makes the foe's; None if the
    character owes nothing."""
    a = next((a for a in acts if a.kind == "pass_debt"), None)
    owed = waiting(fight, "pay")
    return (a, owed[0]) if a is not None and owed and base > 0 else None


def pass_on(sim: Simulation, a: Active, debt: SelfEffect) -> str:
    hits = f"{a.params['hits']} hit{_s(a.params['hits'])}"
    said = f"{a.effect.name} makes the {debt.name} debt the foe's, for {hits} more"
    sim.emit("self_effect_ended", {"effect": debt.effect, "name": debt.name, "tag": said, "landed": True})
    return f"{said}."


def exiling(acts: list[Active]) -> Active | None:
    """The `away` a Bind carries in place of its hold."""
    return next((a for a in acts if a.kind == "away"), None)


# Holding harm (MP2.S10) -------------------------------------------------------------------------------------


FROM_FOE = "@"  # In a key of `Fight.harm_by`, before the id of the foe that part came from (`put_off`).


def _set_harm(
    sim: Simulation, parts: list[int], said: str = "", by: dict[str, list[int]] | None = None
) -> None:
    """`by` is how much of each part came from which `hold`, so that a rule can cancel its own (MF16)."""
    kept = {k: v for k, v in (by or {}).items() if any(v)} if any(parts) else {}
    more = {**({"tag": said} if said else {}), **({"by": kept} if kept else {})}
    sim.emit("harm_changed", {"parts": parts if any(parts) else [], **more})


def _added(a: list[int], b: list[int]) -> list[int]:
    return [x + y for x, y in zip_longest(a, b, fillvalue=0)]


def cancel_harm(sim: Simulation, effect: str, name: str) -> int:
    """The part of the harm that this `hold` put off to the end of this turn never comes (MF16): a rule
    calls it before `harm_due`, from `after_hit`, `healed` or `acted`. Returns the HP."""
    fight = sim.state.fight
    if fight is None or not fight.harm:
        return 0
    mine = fight.harm_by.get(effect, [])
    gone = min(mine[0], fight.harm[0]) if mine else 0
    if gone:
        by = {**fight.harm_by, effect: [0, *mine[1:]]}
        _set_harm(sim, [fight.harm[0] - gone, *fight.harm[1:]], f"{name}: {gone} HP of held harm is gone", by)
    return gone


def _harm_lost(amount: int) -> dict[str, Any]:
    return {"kind": "damage", "amount": amount, "source": HARM, "reason": "held harm"}


def _harm_words(parts: list[int]) -> str:
    """How much is held and when it comes off. `parts` starts with the end of the exchange in progress."""
    due = [(n, p) for n, p in enumerate(parts) if p]
    when = [f"{p} {'at the end of this turn' if not n else f'in {n} turn{_s(n)}'}" for n, p in due]
    return f"{sum(parts)} HP, {listed(when)}"


def holding(fight: Fight, companion: bool = False) -> SelfEffect | None:
    """The `hold` up for this exchange's blows; with `companion`, only one that takes the companion's too."""
    up = [e for e in fight.self_effects if e.kind == "hold" and e.left > 0]
    return next((e for e in up if e.params.get("companion") or not companion), None)


def withhold(sim: Simulation, amount: int) -> tuple[int, str]:
    """A `hold` takes the blows' HP before a shell or the character does. It comes off at the ends of the next
    exchanges, each part rounded up and the last what is left. Returns what gets through, and the words."""
    fight = sim.state.fight
    up = holding(fight) if fight is not None else None
    if fight is None or up is None or amount <= 0:
        return amount, ""
    turns = int(up.params["turns"])
    each, left, parts = -(-amount // turns), amount, [0]  # Nothing at this exchange's own end.
    for _ in range(turns):
        parts.append(min(each, left))
        left -= parts[-1]
    said = f"{up.name}: {amount} HP of harm is held, to come off over the next {turns} turns"
    by = {**fight.harm_by, up.effect: _added(parts, fight.harm_by.get(up.effect, []))}
    _set_harm(sim, _added(parts, fight.harm), said, by)
    return 0, f"{said}."


def put_off(sim: Simulation, by: str, shares: dict[str, int], turns: int, said: str) -> None:
    """A rule puts the blows' HP off to the end of the turn `turns` after this one (MF15.S9). `shares` is what
    came from which foe, by id: that part never comes if the foe is down by then."""
    fight = sim.state.fight
    assert fight is not None
    parts, held = list(fight.harm), dict(fight.harm_by)
    for foe, amount in shares.items():
        key, late = f"{by}{FROM_FOE}{foe}" if foe else by, [*[0] * turns, amount]
        parts, held[key] = _added(parts, late), _added(held.get(key, []), late)
    _set_harm(sim, parts, said, held)


def _forgiven(sim: Simulation) -> None:
    """What was put off from a foe that is down never comes."""
    fight = sim.state.fight
    down = {f.id for f in fight.foes if not f.hp} if fight is not None else set()
    gone = {k for k in fight.harm_by if k.partition(FROM_FOE)[2] in down} if fight is not None else set()
    if fight is None or not gone:
        return
    parts = list(fight.harm)
    for key in gone:
        parts = [max(0, a - b) for a, b in zip_longest(parts, fight.harm_by[key], fillvalue=0)]
    lost = sum(fight.harm) - sum(parts)
    said = f"{lost} HP of held harm never comes: the foe is down"
    _set_harm(sim, parts, said, {k: v for k, v in fight.harm_by.items() if k not in gone})


def harm_due(sim: Simulation) -> int:
    """At the exchange's end: the part of the held harm that comes off now. The caller takes it."""
    _forgiven(sim)
    fight = sim.state.fight
    if fight is None or not fight.harm:
        return 0
    due = fight.harm[0]
    _set_harm(sim, fight.harm[1:], by={k: v[1:] for k, v in fight.harm_by.items()})
    return due


def _eased(harm: list[int], percent: int) -> list[int]:
    """What is still held after an `ease`, each part rounded up."""
    return [-(-p * (100 - percent) // 100) for p in harm]


def _given_back(state: GameState) -> int:
    """The HP an `undo` would heal now: what the exchange before cost, never more than the wounds."""
    fight = state.fight
    return 0 if fight is None or fight.undone else min(fight.lost_last, state.mendable)


def _relief_words(state: GameState, a: Active) -> str:
    """What an `ease` or an `undo` would do now."""
    fight, name = state.fight, a.effect.name
    assert fight is not None
    if a.kind == "ease":
        held = sum(fight.harm)
        gone = held - sum(_eased(fight.harm, int(a.params["percent"])))
        return f"{name}: {gone} of the {held} HP held is gone" if gone else f"{name}: no harm to ease"
    if fight.undone:
        return f"{name}: the one time it works in a fight is spent"
    back = _given_back(state)
    return f"{name}: get back {back} HP, once a fight" if back else f"{name}: nothing to get back"


def _relieve(sim: Simulation, a: Active) -> str:
    """An `ease` or an `undo` at work, before this exchange's blows. One that does nothing is not spent."""
    fight = sim.state.fight
    assert fight is not None
    said = _relief_words(sim.state, a)
    if a.kind == "ease":
        percent = int(a.params["percent"])
        parts = _eased(fight.harm, percent)
        if parts != fight.harm:
            _set_harm(sim, parts, said, {k: _eased(v, percent) for k, v in fight.harm_by.items()})
    elif back := _given_back(sim.state):
        said = f"{a.effect.name}: the last turn's {back} HP comes back"
        sim.emit("turn_undone", {"effect": a.effect.id, "name": a.effect.name, "tag": said})
        sim.emit(
            "effect_applied", {"kind": "heal", "amount": back, "source": "undo", "reason": a.effect.name}
        )
    return f"{said}."


def scar(sim: Simulation, hurt: int) -> None:
    """At the exchange's end each `charge` that builds when `hurt` adds to its count, if the blows cost HP,
    while the character is up and a foe stands."""
    fight = sim.state.fight
    if fight is None or not hurt or sim.state.downed or not fight.standing:
        return
    for e in [e for e in fight.self_effects if e.kind == "charge" and e.left > 0]:
        count, most = str(e.params["count"]), int(e.params["limit"])
        held = fight.counts.get(count, 0)
        to = min(most, held + int(e.params["add"]))
        if to > held:
            said = f"{e.params['label']}: {to} of {most}"
            sim.emit("count_changed", {"count": count, "to": to, "tag": said})


# A body beside you (MP2.S11) --------------------------------------------------------------------------------


def _more(body: Body) -> str:
    return f"{body.blows} more blow{_s(body.blows)}"


def _set_body(sim: Simulation, body: Body | None, said: str) -> str:
    sim.emit("body_changed", {"body": body.model_dump() if body is not None else None, "tag": said})
    return f"{said}."


def dismiss_body(sim: Simulation) -> None:
    """Whatever stands beside the character goes, as another one comes in its place (MF15.S8)."""
    if sim.state.fight is not None and sim.state.fight.body is not None:
        _set_body(sim, None, f"Your {sim.state.fight.body.name} is gone")


def _mine(fight: Fight, effect: str) -> Body | None:
    """The body that is up, if this effect raised it."""
    return fight.body if fight.body is not None and fight.body.effect == effect else None


def _body_preview(fight: Fight, a: Active) -> str:
    """What a `body` or a `mend_body` would do now."""
    if a.kind == "mend_body":
        up = _mine(fight, str(a.params["of"]))
        if up is None:
            return f"{a.effect.name}: you have no {a.params['noun']} to mend"
        return a.tag if up.blows < up.max else f"{a.effect.name}: your {up.name} is whole"
    up = _mine(fight, a.effect.id)
    if up is not None:
        whole = up.blows == int(a.params["blows"])
        return f"{a.effect.name}: your {up.name} {'stands as it was' if whole else 'is whole again'}"
    return a.tag + (f"; your {fight.body.name} is gone" if fight.body is not None else "")


def check_body(state: GameState, data: GameData, skill: Skill | None) -> None:
    """Refuse to raise the dead while no foe has fallen, before anything is spent."""
    raises = any(a.params.get("fallen") for a in _of_kind(state, data, skill, "body"))
    if raises and state.fight is not None and not _down(state.fight):
        raise Rejected("no foe has fallen yet, so there is nothing to raise")


def _raise_body(sim: Simulation, a: Active) -> list[str]:
    """Put a `body` beside the character. The same skill makes its own whole again, and it goes on striking
    when it would have; any other body is gone."""
    fight, blows = sim.state.fight, int(a.params["blows"])
    assert fight is not None
    same = _mine(fight, a.effect.id)
    if same is not None:
        if same.blows >= blows:
            return [f"Your {same.name} stands as it was."]
        whole = same.model_copy(update={"blows": blows, "max": blows})
        return [_set_body(sim, whole, f"Your {same.name} is whole again and takes {_more(whole)}")]
    words = [_set_body(sim, None, f"Your {fight.body.name} is gone")] if fight.body is not None else []
    up = Body(
        effect=a.effect.id,
        name=str(a.params["name"]),
        blows=blows,
        max=blows,
        every=int(a.params["every"]),
        since=fight.exchange,
    )
    said = f"{a.effect.name}: a {up.name} stands beside you and takes {blows} blow{_s(blows)}"
    return [*words, _set_body(sim, up, said)]


def _mend_body(sim: Simulation, a: Active) -> str:
    fight = sim.state.fight
    assert fight is not None
    up = _mine(fight, str(a.params["of"]))
    if up is None or up.blows >= up.max:
        return f"{_body_preview(fight, a)}."
    mended = up.model_copy(update={"blows": min(up.max, up.blows + int(a.params["blows"]))})
    return _set_body(sim, mended, f"{a.effect.name}: your {up.name} takes {_more(mended)}")


def body_takes(sim: Simulation, foe: Foe) -> str:
    """The body takes this foe's whole blow, and is gone once it has taken its number."""
    fight = sim.state.fight
    assert fight is not None and fight.body is not None
    left = fight.body.model_copy(update={"blows": fight.body.blows - 1})
    took = f"Your {left.name} takes {foe.name}'s blow"
    if not left.blows:
        return _set_body(sim, None, f"{took} and falls")
    return _set_body(sim, left, f"{took} and can take {_more(left)}")


def helpers(fight: Fight) -> bool:
    """Whether anyone fights beside the character: a companion, a body, a creature, a summons, a pack."""
    called = any(e.kind == "summon" and e.left > 0 for e in fight.self_effects)
    ally = fight.ally is not None and fight.ally.hits_left > 0
    mine = fight.body is not None or bool(fight.own.get("pack")) or CREATURE in fight.own_words
    return ally or called or mine


def helped_at(fight: Fight, last: bool = False) -> Foe | None:
    """The foe a body, or what a skill called, strikes: the one the character bade them to this exchange
    (`AIMED`, Side by Side), else the first within reach, or the `last`."""
    within = fight.reachable
    aimed = next((f for f in within if f.own.get(AIMED) == fight.exchange), None)
    return aimed or next(iter(reversed(within) if last else within), None)


def body_strikes(sim: Simulation) -> int:
    """At the exchange's end a body whose turn it is costs the first foe within reach 1 hit, past any guard.
    Returns how many foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    up, foe = fight.body, helped_at(fight)
    if up is None or foe is None or not up.every or (fight.exchange - up.since + 1) % up.every:
        return 0
    return _body_hits(sim, [foe], 1, f"your {up.name}")


def _body_hits(sim: Simulation, foes: list[Foe], hits: int, by: str) -> int:
    dropped = 0
    for foe in foes:
        foe_hp.land(sim, foe, hits, source=BODY, tag=by)
        wake(sim, foe)
        dropped += 0 if foe.hp else 1
    return dropped


def giving_up(fight: Fight, foe: Foe, acts: list[Active], base: int, needs: int) -> Active | None:
    """The `spend_body` that gives up the body on a clean hit that already does `base` of the `needs` that
    would bring the foe down; None keeps it: it is not up, the hit itself does nothing, or there is nothing
    more to gain."""
    a = next((a for a in acts if a.kind == "spend_body"), None)
    if a is None or not base or _mine(fight, str(a.params["of"])) is None:
        return None
    if a.params.get("others"):
        return a if any(f.id != foe.id for f in fight.reachable) else None
    return a if base < needs else None


def give_up(sim: Simulation, a: Active) -> str:
    others = "every other foe" if a.params.get("others") else "it"
    hits = f"{a.params['hits']} hit{_s(a.params['hits'])}"
    more = "" if a.params.get("others") else " more"
    return _set_body(
        sim, None, f"{a.effect.name} gives up your {a.params['noun']}: {others} takes {hits}{more}"
    )


def burst_body(sim: Simulation, foe: Foe, a: Active) -> int:
    """A body given up costs every other foe within reach its hits. Returns how many it brought down."""
    fight = sim.state.fight
    assert fight is not None
    return _body_hits(
        sim, [f for f in fight.reachable if f.id != foe.id], int(a.params["hits"]), a.effect.name
    )


# The ground (MP2.S12); what each one does is in `engine/ground.py` ------------------------------------------


def _ground_of(data: GameData, fight: Fight) -> GroundRow | None:
    return data.grounds.get(fight.ground.id) if fight.ground is not None else None


def worst_of(a: Active, row: GroundRow | None) -> tuple[str, int]:
    """What a `worst` puts on a foe: the ground's own, or the skill's where the ground has none."""
    if row is not None and row.worst is not None:
        return row.worst.condition, row.worst.exchanges
    return str(a.params["condition"]), int(a.params["exchanges"])


def _ground_preview(data: GameData, fight: Fight, a: Active) -> str:
    """What a `ground`, a `worst` or a `throw` would do now."""
    if a.kind == "ground":
        same = fight.ground is not None and fight.ground.id == a.params["to"]
        return f"{a.effect.name}: the ground stays {a.params['to']}" if same else a.tag
    if a.kind == "worst":
        condition, turns = worst_of(a, _ground_of(data, fight))
        return f"{a.effect.name}: {condition} ({turns})"
    return a.tag if len(fight.reachable) > 1 else f"{a.effect.name}: there is no other foe to throw it into"


def ground_chips(data: GameData, fight: Fight) -> list[str]:
    """The fight panel's tag for the ground, with the turns until it takes hold."""
    row = _ground_of(data, fight)
    if row is None or fight.ground is None:
        return []
    due = ""
    if row.holds is not None:
        turns = row.holds.every - 1 - (fight.exchange - fight.ground.since) % row.holds.every
        due = f" (next: {f'in {turns} turn{_s(turns)}' if turns else 'at the end of this turn'})"
    return [f"{row.name}: {row.says}{due}"]


def lay_ground(sim: Simulation, a: Active) -> str:
    """The ground changes, and the old one is gone. Laid again it stays as it is, and so does its clock."""
    fight, to = sim.state.fight, str(a.params["to"])
    assert fight is not None
    if fight.ground is not None and fight.ground.id == to:
        return f"{a.effect.name}: the ground stays {to}."
    up = Ground(id=to, since=fight.exchange)
    sim.emit("ground_changed", {"ground": up.model_dump(), "tag": a.tag})
    return f"{a.tag}."


# A stance (MP.S2) -------------------------------------------------------------------------------------------


def stance_of(fight: Fight | None) -> SelfEffect | None:
    """The stance the character stands in; one at a time."""
    if fight is None:
        return None
    return next((e for e in fight.self_effects if e.kind == "stance" and e.left > 0), None)


def _sides(data: GameData, effect: Effect) -> list[dict[str, Any]]:
    """A stance's sides, each with its short words (`does`)."""
    sides = effect.params["sides"]
    assert isinstance(sides, list)
    return [{**s.model_dump(mode="json", exclude_defaults=True), "does": _side_words(data, s)} for s in sides]


def _side_words(data: GameData, side: StanceSide) -> str:
    gives = [(stat, side.gives[stat]) for stat in ("defence", "attack") if stat in side.gives]
    said = [_gain({"stat": stat, "amount": n}) for stat, n in gives]
    if side.climbs:
        climb = side.climbs
        by, to = ({"stat": climb.stat, "amount": n} for n in (climb.by, climb.to))
        said.append(f"{_gain(by)}, and as much again each turn, up to {_gain(to)}")
    if side.strikers:
        put = data.condition_of(side.strikers.condition)
        name = put.name if put else side.strikers.condition
        said.append(f"whoever strikes you is {name} ({side.strikers.exchanges})")
    if side.pays:
        said.append(f"you lose {side.pays} % HP each turn")
    if side.heals:
        said.append(f"you heal {side.heals} % HP each turn")
    if side.no_heal:
        said.append("nothing heals you")
    if side.gain:
        said.append(data.counts[side.gain].gains)
    if side.spend:
        said.append(f"each clean hit spends {data.counts[side.spend].said(1)} for 1 more hit")
    if side.keeps:
        said.append(f"guarding costs you no {data.counts[side.keeps].name.lower()}")
    if side.sure_flee:
        said.append("a flight that cannot fail")
    said += [{"mana": "no skill that costs mana", "guard": "no guarding"}[b] for b in side.bars]
    return ", ".join(said)


def _next_side(fight: Fight | None, a: Active) -> int | None:
    """The side a use of this stance takes now: the first, or the one after its own, or None when its own is
    up and has no other."""
    now = stance_of(fight)
    if now is None or now.effect != a.effect.id:
        return 0
    return 1 - int(now.params["side"]) if len(a.params["sides"]) > 1 else None


def _two_sided(data: GameData, e: SelfEffect) -> bool:
    found = data.effect_of(e.effect)
    return found is not None and len(_sides(data, found)) > 1


def _leaves(data: GameData, e: SelfEffect) -> str:
    if _two_sided(data, e):
        return f"{e.name} ends"
    return f"you stop being {e.name}" if e.params.get("adjective") else f"the {e.name} leaves you"


def _climbing(e: SelfEffect) -> str:
    """A climbing stance's bonus as it stands, for its words; empty for any other."""
    climb = e.params.get("climbs")
    return f"now {_gain({'stat': climb['stat'], 'amount': e.climbed(climb['stat'])})}" if climb else ""


def _standing(effect: Effect, taken: dict[str, Any], side: int, now: SelfEffect | None) -> SelfEffect:
    """A side of a stance as it goes up. `now` is its other side, if that is up: a climb keeps its count."""
    left = now.left if now is not None and taken.get("climbs") else FIGHT
    params = {"side": side, **taken, **({"since": FIGHT} if taken.get("climbs") else {})}
    return SelfEffect(effect=effect.id, name=taken["name"], kind="stance", left=left, params=params)


def _stance_preview(data: GameData, fight: Fight | None, a: Active) -> list[tuple[str, str]]:
    now, side, sides = stance_of(fight), _next_side(fight, a), a.params["sides"]
    if now is not None and side is None:
        return [(_leaves(data, now), "when cast")]
    told = [f"{s['name']} ({s['does']})" for s in sides]
    if now is not None and side is not None and now.effect == a.effect.id and sides[side].get("climbs"):
        turned = _climbing(_standing(a.effect, sides[side], side, now))
        told[side] = f"{sides[side]['name']} ({sides[side]['does']}, {turned})"
    found = [(told[side or 0], "on you when cast")]
    if fight is None and len(sides) > 1:  # A pick: the player reads both sides before learning it.
        found.append((told[1], "when cast again"))
    if now is not None and now.effect != a.effect.id:
        found.append((_leaves(data, now), "when cast"))
    return found


def _stand(sim: Simulation, effect: Effect, side: int, skill: str, said: str) -> str:
    """Put a side of a stance on the character; it replaces the stance's other side."""
    taken = _sides(sim.rules.data, effect)[side]
    up = _standing(effect, taken, side, stance_of(sim.state.fight))
    sim.emit("self_effect_applied", {**up.model_dump(), "skill": skill, "tag": said})
    return f"{said}."


def _leave(sim: Simulation, e: SelfEffect) -> str:
    said = _leaves(sim.rules.data, e)
    said = said[0].upper() + said[1:]
    sim.emit("self_effect_ended", {"effect": e.effect, "name": e.name, "tag": said, "stance": True})
    return f"{said}."


def _take_stance(sim: Simulation, skill: Skill, a: Active) -> list[str]:
    """A stance's use: it starts, turns to its other side or ends, and any other stance ends."""
    fight = sim.state.fight
    now, side = stance_of(fight), _next_side(fight, a)
    if now is not None and side is None:
        return [_leave(sim, now)]
    words = [_leave(sim, now)] if now is not None and now.effect != a.effect.id else []
    sides = a.params["sides"]
    name = sides[side or 0]["name"]
    said = f"The {name} comes in"
    if len(sides) > 1:
        said = f"You turn to {name}"
    elif sides[0].get("adjective"):
        said = f"You are {name}"
    return [*words, _stand(sim, a.effect, side or 0, skill.id, said)]


def run_dry(sim: Simulation) -> list[str]:
    """After a clean hit's spending: a stance that spends a count with none left falls back to its first
    side, whichever of the two spent the last."""
    fight, data = sim.state.fight, sim.rules.data
    now = stance_of(fight)
    if fight is None or now is None or not now.params.get("spend"):
        return []
    effect = data.effect_of(now.effect)
    if effect is None or fight.counts.get(str(now.params["spend"]), 0) or not int(now.params["side"]):
        return []
    first = _sides(data, effect)[0]["name"]
    return [_stand(sim, effect, 0, "", f"{now.name} falls back to {first}")]


def gather(sim: Simulation) -> None:
    """At the exchange's end a stance that builds a count adds 1 to it, up to its most, while the character
    is up and a foe stands."""
    fight = sim.state.fight
    now = stance_of(fight)
    if fight is None or now is None or not now.params.get("gain") or not fight.standing or sim.state.downed:
        return
    count = str(now.params["gain"])
    rule, held = sim.rules.data.counts[count], fight.counts.get(count, 0)
    if held < rule.max:
        said = f"{rule.name}: {held + 1} of {rule.max}"
        sim.emit("count_changed", {"count": count, "to": held + 1, "tag": said})


def strikers_tag(now: SelfEffect | None) -> str:
    """The Ledger's words for what a stance puts on who strikes; empty for a stance that puts nothing."""
    put = now.params.get("strikers") if now is not None else None
    return f"{now.name}: {put['condition']} ({put['exchanges']})" if now is not None and put else ""


def stance_strikers(sim: Simulation, hitters: list[Foe]) -> None:
    """At the exchange's end, after `retaliate`: a stance with `strikers` marks each foe whose blow was above
    0 (MP2.S6)."""
    now = stance_of(sim.state.fight)
    said = strikers_tag(now)
    if now is None or not said:
        return
    put = now.params["strikers"]
    with sim.done_by(_left_by(sim, now.effect)):
        for foe in hitters:
            apply_condition(sim, foe, put["condition"], int(put["exchanges"]), tag=said)


def stance_price(sim: Simulation) -> None:
    """At the exchange's end a stance that `pays` takes its percent of max HP, never the last HP (MP2.S6)."""
    state, now = sim.state, stance_of(sim.state.fight)
    if now is None or not now.params.get("pays"):
        return
    amount = min(-(-state.max_hp * int(now.params["pays"]) // 100), state.hp - 1)
    if amount > 0:
        sim.emit("effect_applied", {"kind": "damage", "amount": amount, "source": STANCE, "reason": now.name})


def stance_falls(sim: Simulation) -> None:
    """A character who goes down leaves a stance that lets nothing heal, or no one could raise them."""
    now = stance_of(sim.state.fight)
    if now is not None and now.params.get("no_heal"):
        _leave(sim, now)


def check_healing(state: GameState) -> None:
    """Refuse a heal that a stance would make nothing of, before anything is spent (MP2.S6)."""
    now = stance_of(state.fight)
    if now is not None and now.params.get("no_heal"):
        raise Rejected(f"nothing heals the character {_while(now)}")
    if state.healing_barred:
        raise Rejected("nothing can heal the character this turn")


def _while(now: SelfEffect) -> str:
    if now.params.get("adjective"):
        return f"while you are {now.name}"
    return f"while the {now.name} is in you"


def check_bars(state: GameState, data: GameData, move: str, skill: Skill | None) -> None:
    """Refuse a move the character's stance bars, before anything is spent. A skill with a `stance` is always
    allowed, so there is always a way out. In a trick nothing of a skill happens but its price (D-254), so
    it heals nobody and is no way out."""
    now, trick = stance_of(state.fight), move == "trick"
    if now is None and skill is not None and skill.form == "mend" and not trick:
        check_healing(state)
    if now is None or (not trick and any(a.kind == "stance" for a in active(state, data, skill))):
        return
    if not trick and skill is not None and skill.form == "mend":
        check_healing(state)
    bars = now.params.get("bars", [])
    if "mana" in bars and skill is not None and skill.pool == "mana":
        raise Rejected(f"no skill that costs mana {_while(now)}")
    if "guard" in bars and move == "guard":
        raise Rejected(f"no guarding {_while(now)}")


# A hit ------------------------------------------------------------------------------------------------------


def extra_hit_acts(acts: list[Active], seen: Facts) -> list[Active]:
    """The signatures that add hits to the primary target of a clean hit: `extra_hit` when its `when` holds,
    `blood_price` always, and `detonate` when the target has its condition."""
    return [
        a
        for a in acts
        if (a.kind == "extra_hit" and holds(a.params, seen))
        or a.kind == "blood_price"
        or (a.kind == "detonate" and _detonation(a, seen))
    ]


def _detonation(a: Active, seen: Facts) -> int:
    """Hits a `detonate` adds: its `hits_per` for each exchange the condition has left, up to `max`."""
    left = seen.left.get(str(a.params["condition"]), 0)
    return min(left * int(a.params["hits_per"]), int(a.params["max"])) if left > 0 else 0


def extra_hits(acts: list[Active], seen: Facts) -> int:
    """Hits that `extra_hit` and `blood_price` signatures add to the primary target of a clean hit."""
    return sum(
        _detonation(a, seen) if a.kind == "detonate" else int(a.params["hits"])
        for a in extra_hit_acts(acts, seen)
    )


def ignores_guard(acts: list[Active]) -> bool:
    return any(a.kind == "ignore_guard" for a in acts)


def note_guard_ignored(sim: Simulation, skill: Skill, acts: list[Active], seen: Facts) -> list[str]:
    """One Ledger line when `ignore_guard` mattered: the foe was guarding and the skill is no Strike."""
    if not (ignores_guard(acts) and seen.guarding and skill.form != "strike"):
        return []
    a = next(a for a in acts if a.kind == "ignore_guard")
    sim.emit("effect_fired", {"effect": a.effect.id, "name": a.effect.name, "skill": skill.id, "tag": a.tag})
    return [f"{a.effect.name}: its guard does not hold."]


def _put(sim: Simulation, foe: Foe, a: Active, condition: str, exchanges: int) -> str:
    return apply_condition(sim, foe, condition, exchanges, tag=a.tag) or ""


def on_hit(sim: Simulation, foe: Foe, skill: Skill, acts: list[Active], seen: Facts) -> list[str]:
    """After a clean hit's own landing: a `tie` goes on, then each `condition` whose `when` held before the
    hit, on `all` foes if it says so, then each `spread` of what the target now has to the next foes in fight
    order. Returns the summary words."""
    words = _tie(sim, foe, acts) if foe.hp and not _through_hits(acts) else []
    for a in acts:  # A detonation uses its condition up (its extra hits landed with the hit).
        if a.kind == "detonate" and _detonation(a, seen) and foe.conditions.get(str(a.params["condition"])):
            sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": a.params["condition"]})
    for a in acts:
        if a.kind == "condition" and foe.hp and holds(a.params, seen):
            words.append(_put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"])))
        if a.kind == "condition" and a.params.get("all") and holds(a.params, seen) and sim.state.fight:
            for other in [f for f in sim.state.fight.reachable if f.id != foe.id]:
                words.append(_put(sim, other, a, str(a.params["condition"]), int(a.params["exchanges"])))
    for a in acts:
        left = foe.conditions.get(str(a.params.get("condition")), 0)
        if a.kind != "spread" or not left or sim.state.fight is None:
            continue
        others = sim.state.fight.others(foe.id, sim.also)[: int(a.params["foes"])]
        words += [_put(sim, f, a, str(a.params["condition"]), left) for f in others]
    words += [_tether(sim, foe, skill, a) for a in acts if a.kind == "tether" and foe.hp]
    words += [_steal(sim, foe, skill, a) for a in acts if a.kind == "steal" and foe.hp]
    return words


def _steal(sim: Simulation, foe: Foe, skill: Skill, a: Active) -> str:
    """A Steal puts its condition on the foe and the same span of a `bonus` on the character."""
    words = _put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"]))
    if a.params["stat"] in STATS:
        _self(sim, skill, a, int(a.params["exchanges"]), dict(a.params), kind="bonus")
    return f"{words} {a.tag}."


def execute(sim: Simulation, foe: Foe, acts: list[Active]) -> tuple[int, list[str]]:
    """After a clean hit has landed: an `execute` finishes a foe left with `at_most` hits or fewer. Returns
    (foes it brought down, the summary words)."""
    for a in acts:
        if a.kind == "execute" and 0 < foe.hits_left <= int(a.params["at_most"]):
            foe_hp.fell(sim, foe, source="execute", tag=a.tag)
            if foe.hp:  # On holy ground (MF16).
                return 0, []
            return 1, [f"{a.effect.name} finishes {foe.name}."]
    return 0, []


def _tether(sim: Simulation, foe: Foe, skill: Skill, a: Active) -> str:
    """A Tether ties the character to `foe` for the fight: a new Tether of the same id replaces the old."""
    _self(sim, skill, a, FIGHT, {**a.params, "foe": foe.id})
    return f"{a.tag}."


def drain(sim: Simulation, acts: list[Active], seen: Facts, hits: int) -> tuple[list[str], int]:
    """After a clean hit that dealt `hits` hits to its target: each `drain` whose `when` held before the hit
    heals the percent of max HP for every hit dealt, never more than the wounds. Returns the words, and what
    the drains were worth before that."""
    state, words, worth = sim.state, [], 0
    for a in acts:
        if a.kind != "drain" or hits < 1 or not holds(a.params, seen):
            continue
        asked = -(-state.max_hp * int(a.params["percent"]) // 100) * hits
        worth, healed = worth + asked, min(asked, state.mendable)
        if healed > 0:
            sim.emit("effect_applied", {"kind": "heal", "amount": healed, "source": "drain", "reason": a.tag})
            words.append(f"{a.effect.name} heals {healed} HP.")
    return words, worth


def chain_targets(
    fight: Fight, foe: Foe, acts: list[Active], named: Sequence[str] = ()
) -> list[tuple[Foe, Active]]:
    """The foes a `chain` jumps to: those with any condition, as `Fight.others` lists them."""
    found = []
    for a in acts:
        if a.kind == "chain":
            live = [f for f in fight.others(foe.id, named) if any(n > 0 for n in f.conditions.values())]
            found += [(f, a) for f in live[: int(a.params["foes"])]]
    return found


def on_bind(sim: Simulation, foe: Foe, skill: Skill, acts: list[Active], seen: Facts) -> list[str]:
    """A Bind that holds also puts its `condition` signatures on its target and a `tether` on you."""
    words = [
        _put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"]))
        for a in acts
        if a.kind == "condition" and holds(a.params, seen)
    ]
    words += [_tether(sim, foe, skill, a) for a in acts if a.kind == "tether"]
    words += [_steal(sim, foe, skill, a) for a in acts if a.kind == "steal"]
    story_line(sim, skill, acts)
    return words


def story_line(sim: Simulation, skill: Skill, acts: list[Active]) -> None:
    """A `story` signature has no fight rule; its use still gets its one Ledger line."""
    for a in acts:
        if a.kind == "story":
            sim.emit(
                "effect_fired",
                {"effect": a.effect.id, "name": a.effect.name, "skill": skill.id, "tag": a.tag},
            )


# A cast on the character ------------------------------------------------------------------------------------


def _self(
    sim: Simulation, skill: Skill, a: Active, left: int, params: dict[str, Any], kind: str | None = None
) -> None:
    """Put a timed effect on the character. A boost to attacks or checks comes after this exchange's own
    roll, so one that lasts 1 exchange is up through the next one, where it can help (D-159)."""
    if left == 1 and (kind or a.kind) in ("bonus", "field") and params.get("stat") in ("attack", "check"):
        left = 2
    sim.emit(
        "self_effect_applied",
        {
            "effect": a.effect.id,
            "name": a.effect.name,
            "kind": kind or a.kind,
            "left": left,
            "params": params,
            "skill": skill.id,
            "tag": a.tag,
        },
    )


def put_up(sim: Simulation, skill: Skill, effect_id: str, short: int = 0) -> list[str]:
    """A timed signature that a long spell puts on the character (D-210), `short` turns less, at least 1."""
    effect = sim.rules.data.effect_of(effect_id)
    assert effect is not None
    a = Active(effect, sized(sim.state, sim.rules.data, skill, effect))
    lasts = int(a.params.get("exchanges", FIGHT))  # A Sustain waits all fight for its one blow.
    a.params["exchanges"] = lasts if lasts >= FIGHT else max(1, lasts - short)
    _self(sim, skill, a, a.params["exchanges"], dict(a.params))
    return [f"{a.tag}."]


def cleansed_now(state: GameState, count: int) -> list[str | None]:
    """The backlash costs that `count` of them would end: exhaustion (None) first, then the largest strain
    (ties by stat name). The skill's card tells the same (MF21.S7c)."""
    strains = sorted(state.strains, key=lambda s: (-state.strains[s], s))
    return [*([None] if state.exhausted else []), *strains][:count]


def _cleanse(sim: Simulation, skill: Skill, a: Active) -> list[str]:
    """End `count` backlash costs (`cleansed_now`)."""
    words = []
    for stat in cleansed_now(sim.state, int(a.params["count"])):
        ended = "exhaustion" if stat is None else f"{stat} strain"
        sim.emit(
            "backlash_cleansed",
            {"effect": a.effect.id, "skill": skill.id, "tag": a.tag, "ended": ended, "stat": stat},
        )
        words.append(f"{a.effect.name} ends {ended}.")
    return words


def _on_self(sim: Simulation, skill: Skill, acts: list[Active]) -> list[str]:
    """A cast's signatures on the character: `slip`, `retaliate`, `bonus`, `regrow`, `sustain`, `answer`,
    `later` and `hold` become timed effects, a `cleanse` ends backlash costs now, a `charge` adds to its
    count, or goes up for the fight if it builds when `hurt`, a `stance` is taken, a `shell` goes up, an
    `ease` or `undo` does its work, a `body` is raised or mended, and the `ground` changes."""
    words: list[str] = []
    for a in acts:
        if a.kind in SELF_KINDS and (a.kind != "bonus" or a.params["stat"] in STATS):
            left = {"slip": "blows", "trigger": "window"}.get(a.kind, "exchanges")
            span = 1 if a.kind in ("answer", "hold") else FIGHT  # Those are for this exchange's blows.
            if a.kind == "later":
                span = int(a.params["turns"]) + 1  # This exchange's own end does not count.
            _self(sim, skill, a, int(a.params[left]) if left in a.params else span, dict(a.params))
            words.append(f"{a.tag}.")
        elif a.kind == "cleanse":
            words += _cleanse(sim, skill, a)
        elif a.kind == "charge" and a.params.get("on") == "hurt":
            _self(sim, skill, a, FIGHT, dict(a.params))
            words.append(f"{a.tag}.")
        elif a.kind == "charge":
            words.append(_charge(sim, a))
        elif a.kind in ("ease", "undo"):
            words.append(_relieve(sim, a))
        elif a.kind == "body":
            words += _raise_body(sim, a)
        elif a.kind == "mend_body":
            words.append(_mend_body(sim, a))
        elif a.kind == "ground":
            words.append(lay_ground(sim, a))
        elif a.kind == "stance":
            words += _take_stance(sim, skill, a)
        elif a.kind == "shell" and not a.params.get("overheal"):  # That one waits for the heal: `overfill`.
            words += _raise_shell(sim, a, _part(sim.state, a.params["percent"]))
    return words


def on_mend(sim: Simulation, skill: Skill, acts: list[Active]) -> list[str]:
    """A Mend that heals: its self signatures, before the heal so a `mend` bonus counts for this Mend."""
    story_line(sim, skill, acts)
    return _on_self(sim, skill, acts)


def on_cast(
    sim: Simulation,
    skill: Skill,
    outcome: Any,
    acts: list[Active],
    hitters: list[Foe],
    second: bool,
    first: dict[str, str] | None = None,
) -> tuple[list[str], bool]:
    """A Ward, Guard, Wall or Move at work: its `condition`s go on every foe whose blow is above 0, its
    self signatures on the character, and a Move's `extra_move` grants a second move unless this is that
    second move; `first` is what the grant keeps of this one
    (MP3). Fires on any outcome, as the block does. Returns (words, second move)."""
    words: list[str] = []
    granted = False
    story_line(sim, skill, acts)
    for a in acts:
        if a.kind == "condition":
            for foe in hitters:
                if holds(a.params, facts(sim.rules.data, foe, sim.state.fight)):
                    words.append(_put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"])))
        elif a.kind == "extra_move" and skill.form == "move" and not second:
            sim.emit(
                "extra_move_granted",
                {"effect": a.effect.id, "name": a.effect.name, "skill": skill.id, "tag": a.tag}
                | (first or {}),
            )
            words.append(f"{a.tag}.")
            granted = True
    return words + _on_self(sim, skill, acts), granted


def slipping(fight: Fight) -> str | None:
    """The `slip` effect on the character, if one is up: every blow this exchange is blocked in full."""
    return next((e.name for e in fight.self_effects if e.kind == "slip" and e.left > 0), None)


def bonus_of(fight: Fight, stat: str) -> list[tuple[str, int]]:
    """What the effects up on the character, a stance too, add to a stat: (name, amount)."""
    return [(e.name, n) for e in fight.self_effects if (n := e.gives(stat))]


def retaliate(sim: Simulation, hitters: list[Foe]) -> int:
    """At the exchange's end each foe whose blow was above 0 loses the hits of each `retaliate` up, and takes
    its condition if it has one (D-210). Returns how many foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    dropped = 0
    for e in [e for e in fight.self_effects if e.kind == "retaliate" and e.left > 0]:
        for foe in hitters:
            tag = tag_of(sim.rules.data, e)
            if foe_hp.land(sim, foe, int(e.params["hits"]), source="retaliate", tag=tag).hits:
                dropped += 0 if foe.hp else 1
            if e.params.get("condition") and foe.hp:
                apply_condition(sim, foe, str(e.params["condition"]), int(e.params["turns"]))
    return dropped


def triggered(sim: Simulation, hitters: list[Foe]) -> int:
    """At the exchange's end each `struck` trigger up fires on the first foe whose blow was above 0, then
    ends. Returns how many foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    dropped = 0
    for e in [e for e in fight.self_effects if e.kind == "trigger" and e.left > 0]:
        foe = next((f for f in hitters if f.hp), None)
        if e.params.get("on") != "struck" or foe is None:
            continue
        said = tag_of(sim.rules.data, e)
        if foe_hp.land(sim, foe, int(e.params.get("hits", 0)), source="trigger", tag=said).hits:
            dropped += 0 if foe.hp else 1
        if e.params.get("condition") and foe.hp:
            with sim.done_by(_left_by(sim, e.effect)):
                apply_condition(sim, foe, str(e.params["condition"]), int(e.params["exchanges"]), tag=said)
        ended(sim, e)
    return dropped


def ended(sim: Simulation, e: SelfEffect, saved: bool = False) -> None:
    """A self effect's one use is spent: it comes off the character. `saved`: it kept them from a Down."""
    said = {"effect": e.effect, "name": e.name, "tag": tag_of(sim.rules.data, e)}
    sim.emit("self_effect_ended", {**said, **({"saved": True} if saved else {})})


def downed_by(sim: Simulation, amount: int) -> int:
    """A `downed` trigger up: a blow that would Down the character leaves them at its `heal_percent` of max
    HP instead (never below 1; no damage below that line), and the trigger ends. Returns the damage left."""
    state = sim.state
    fight = state.fight
    held = (
        next(
            (
                e
                for e in fight.self_effects
                if e.kind == "trigger" and e.left > 0 and e.params.get("on") == "downed"
            ),
            None,
        )
        if fight is not None
        else None
    )
    if held is None or amount < state.hp:
        return amount
    floor = max(1, math.ceil(state.max_hp * int(held.params["heal_percent"]) / 100))
    ended(sim, held, saved=True)
    return max(0, state.hp - floor)


def summoned(sim: Simulation) -> int:
    """At the exchange's end each `summon` up strikes the first standing foe. Returns foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    dropped = 0
    for e in [e for e in fight.self_effects if e.kind == "summon" and e.left > 0]:
        foe = helped_at(fight)
        if foe is None:
            break
        foe_hp.land(sim, foe, int(e.params["hits"]), source="summon", tag=tag_of(sim.rules.data, e))
        dropped += 0 if foe.hp else 1
    return dropped


def fields(fight: Fight) -> list[SelfEffect]:
    """The `field` effects up that put a condition on every foe, taken before the exchange's tick."""
    return [e for e in fight.self_effects if e.kind == "field" and e.left > 0 and e.params.get("condition")]


def field_foes(sim: Simulation, up: list[SelfEffect]) -> None:
    """After the exchange's tick, each `field` puts its condition for 1 exchange on every standing foe
    without it, so it bites in the next exchange."""
    fight = sim.state.fight
    assert fight is not None
    for e in up:
        for foe in fight.reachable:
            if foe.conditions.get(str(e.params["condition"]), 0) <= 0:
                with sim.done_by(_left_by(sim, e.effect)):
                    apply_condition(sim, foe, str(e.params["condition"]), 1, tag=tag_of(sim.rules.data, e))


def tethered(sim: Simulation, hurt: int) -> int:
    """At the exchange's end, if the character lost HP, each Tether's target loses its hits. Returns how many
    foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    dropped = 0
    for e in [e for e in fight.self_effects if e.kind == "tether" and e.left > 0] if hurt else []:
        foe = next((f for f in fight.reachable if f.id == e.params.get("foe")), None)
        if foe is None:
            continue
        foe_hp.land(sim, foe, int(e.params["hits"]), source="tether", tag=tag_of(sim.rules.data, e))
        dropped += 0 if foe.hp else 1
    return dropped


def regrow(sim: Simulation) -> int:
    """At the exchange's end each `regrow` up, and a stance that `heals`, heals its percent of max HP, never
    more than the wounds, and never a character who is down. Returns the HP healed."""
    state, total = sim.state, 0
    fight = state.fight
    assert fight is not None
    for e in [e for e in fight.self_effects if e.kind in ("regrow", "stance") and e.left > 0]:
        percent = int(e.params["percent"] if e.kind == "regrow" else e.params.get("heals", 0))
        if per := e.params.get("per"):  # Bloodbind's long version heals as they bleed (D-210).
            percent *= sum(1 for f in fight.standing if f.conditions.get(per, 0) > 0)
        healed = min(-(-state.max_hp * percent // 100), state.mendable)
        if healed > 0 and state.hp > 0:
            reason = tag_of(sim.rules.data, e) if e.kind == "regrow" else e.name
            sim.emit(
                "effect_applied", {"kind": "heal", "amount": healed, "source": "regrow", "reason": reason}
            )
            total += healed
    return total


def sustaining(fight: Fight) -> SelfEffect | None:
    """The `sustain` up on the character, if the fight's one use is still unspent."""
    if fight.sustain_used:
        return None
    return next((e for e in fight.self_effects if e.kind == "sustain" and e.left > 0), None)


def blood_price(state: GameState, data: GameData, skill: Skill | None) -> Active | None:
    """The skill's `blood_price` signature, if it has one: its cost is paid in HP."""
    found = _of_kind(state, data, skill, "blood_price")
    return found[0] if found else None


class SureFlight(NamedTuple):
    """What makes a flight certain, as `effect_fired` names it."""

    effect: str
    name: str
    skill: str
    tag: str


def sure_flee(state: GameState, data: GameData, skill: Skill | None) -> SureFlight | None:
    """What lets a flight skip the roll and resolve as a Triumph: a Move's `sure_flee` signature, or the
    stance the character stands in, with or without a skill (MP.S2)."""
    if skill is not None and skill.form == "move":
        for a in active(state, data, skill):
            if a.kind == "sure_flee":
                return SureFlight(a.effect.id, a.effect.name, skill.id, a.tag)
    now = stance_of(state.fight)
    if now is None or not now.params.get("sure_flee"):
        return None
    return SureFlight(now.effect, now.name, "", f"{now.name}: a flight that cannot fail")


def is_step(data: GameData, skill: Skill | None) -> bool:
    """A Move with a fight effect other than `sure_flee` is a step (D-112): the character stays in the
    fight, the move needs no roll, and its effect fires."""
    if skill is None or skill.form != "move" or not skill.effects:
        return False
    kinds = [e.kind for i in skill.effects if (e := data.effect_of(i)) is not None]
    return bool(kinds) and "sure_flee" not in kinds


def tag_of(data: GameData, e: SelfEffect) -> str:
    found = data.effect_of(e.effect)
    return tag(found, e.params) if found is not None else e.name


def tick(fight: Fight) -> dict[str, Any]:
    """Every effect on the character counts down one exchange (blows for a `slip`); the payload key for
    `exchange_ended` lists what is left, so replays need no rule. Empty when nothing was up. A `later` that
    was due and found no foe within reach waits for the next exchange (MP2.S9)."""
    if not fight.self_effects:
        return {}
    left = {e.effect: max(e.left - 1, int(e.kind == "later")) for e in fight.self_effects}
    return {"self_left": {i: n for i, n in left.items() if n > 0}}


def chip(data: GameData, e: SelfEffect) -> str:
    """The fight panel's tag for an effect on the character."""
    if e.kind == "later":
        return f"{e.name}: {_later_words(e.params, _when_due(e))}"
    span = "" if e.left > FIGHT // 2 else f", {e.left} left"  # A fight-long effect ticks down from FIGHT.
    climb = f", {_climbing(e)}" if e.kind == "stance" and _climbing(e) else ""
    return f"{tag_of(data, e)}{climb}{span}"


def stray(sim: Simulation, foes: list[Foe]) -> list[Foe]:
    """Each foe with a `strays` condition loses its blow 1 time in 2, rolled on the `world` stream; the
    returned foes' blows are lost this exchange, or `strays_into` another foe (D-210)."""
    lost = []
    for foe in [f for f in foes if f.hp]:
        if not foe.hp:  # Felled a moment ago by another's stray blow.
            continue
        for name, left in sorted(foe.conditions.items()):
            known = sim.rules.data.condition_of(name)
            if left > 0 and known is not None and known.effect == "strays" and sim.rng.roll("world", 2) == 1:
                sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "condition": name})
                lost.append(foe)
                if known.strays_into:
                    _strikes_another(sim, foe, known.strays_into, "stray", f"{foe.name}'s blow")
                break
    return lost


# Blows that go elsewhere (MF5.S2, D-210) --------------------------------------------------------------------


def _strikes_another(sim: Simulation, foe: Foe, hits: int, source: str, by: str, alone: bool = False) -> None:
    """A foe's blow lands on the next foe in line, or on itself if it stands `alone`, with hits
    of its own size."""
    fight = sim.state.fight
    assert fight is not None
    near = fight.reachable
    after = [f for f in near if f.id > foe.id] + [f for f in near if f.id < foe.id]
    struck = after[0] if after else foe if alone else None
    if struck is None:
        return
    foe_hp.land(sim, struck, hits, foe.hit_hp, source=source, tag=by)
    wake(sim, struck)


def _up(fight: Fight, kind: str) -> SelfEffect | None:
    return next((e for e in fight.self_effects if e.kind == kind and e.left > 0), None)


def reaching(fight: Fight, foes: list[Foe]) -> list[Foe]:
    """Those of these attackers whose blows get as far as the character: a `narrow` lets in the first alone,
    and a `deflect` sends its blows elsewhere before that."""
    doors, ring = _up(fight, "deflect"), _up(fight, "narrow")
    left = foes[int(doors.params["blows"]) :] if doors is not None else foes
    return left[:1] if ring is not None else left


def deflect(sim: Simulation, hitters: list[Foe]) -> list[Foe]:
    """Each blow a `deflect` meets lands on another foe, or on its own striker if there is no other. Returns
    the foes whose blows it took; one that falls first strikes nobody."""
    fight = sim.state.fight
    assert fight is not None
    doors = _up(fight, "deflect")
    if doors is None:
        return []
    met = hitters[: int(doors.params["blows"])]
    for foe in met:
        if foe.hp:
            by = f"{foe.name}'s blow, through a door"
            _strikes_another(sim, foe, int(doors.params["hits"]), "deflect", by, alone=True)
    return met
