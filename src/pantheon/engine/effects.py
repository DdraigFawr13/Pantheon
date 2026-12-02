"""Element signatures in fights: ten effect kinds (skills rework S3; docs/specs/skills-rework.md; D-102).

A signature is a row of `world/data/effects.yaml` (data); its `kind` is one rule here (code). A skill's
`effects` name its signatures, and they replace its affinity's `applied_by` condition
(`magic.hit_conditions`). Every number comes from the row, sized by rarity and insight (Sizing); the only
die here is the `strays` check, on the `world` stream. S4 adds the other seven kinds; until then a skill
that names one of them shows no fight effect.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pantheon.engine.magic import apply_condition, size_of
from pantheon.engine.state import Fight, Foe, GameState, SelfEffect
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import RARITIES, Effect, GameData, Skill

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
    }
)
FIGHT = 99  # "exchanges: fight" counts down from here: no fight lasts so long.
HIT_FORMS = ("bolt", "strike")
SELF_FORMS = ("ward", "guard", "wall", "move")  # Their signatures fire when cast, on the character.
SELF_KINDS = ("slip", "retaliate", "bonus")
STATS = ("attack", "defence")  # `bonus` stats built in S3; `mend` and `check` come with S4's elements.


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


def insight_level(state: GameState, skill_id: str) -> int:
    """A skill's insight (S5 adds `GameState.insight`); 0 until then. Sizing already adds it per level."""
    return 0


def _span(left: Any) -> str:
    return "the fight" if isinstance(left, int) and left >= FIGHT else str(left)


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
            return f"{name}: {n['hits']} hit{'s' if n['hits'] != 1 else ''} back ({_span(n['exchanges'])})"
        case "bonus":
            return f"{name}: +{n['amount']} {n['stat']} ({_span(n['exchanges'])})"
        case "spread":
            return f"{name}: to {n['foes']} more foe{'s' if n['foes'] != 1 else ''}"
        case "chain":
            return f"{name}: jumps to {n['foes']} more foe{'s' if n['foes'] != 1 else ''}"
        case "extra_move":
            return f"{name}: a second move"
    return f"{name}: story only"


def sized(state: GameState, data: GameData, skill: Skill, effect: Effect) -> dict[str, Any]:
    """The row's `params` for this skill: each `grows` key adds once per rarity row above Common and once per
    insight level. A `when` and a text value pass through; `fight` and `scene` become `FIGHT`."""
    rarity = size_of(state, data, skill.id)["rarity"]
    steps = RARITIES.index(rarity) + insight_level(state, skill.id)
    found: dict[str, Any] = {}
    for key, value in effect.params.items():
        if key in effect.grows and isinstance(value, int):
            value += effect.grows[key] * steps
        found[key] = FIGHT if key == "exchanges" and value in ("fight", "scene") else value
    return found


def active(state: GameState, data: GameData, skill: Skill | None) -> list[Active]:
    """A skill's signatures whose kinds are built, in order (a skill with none keeps the old rule)."""
    if skill is None or not skill.effects:
        return []
    found = [data.effect_of(e) for e in skill.effects]
    return [Active(e, sized(state, data, skill, e)) for e in found if e is not None and e.kind in BUILT]


def facts(data: GameData, foe: Foe) -> Facts:
    intent = next(i for i in data.combat.intents if i.id == foe.intent)
    blocked = any(
        left > 0 and (c := data.condition_of(n)) is not None and c.effect in ("no_blow", "no_guard")
        for n, left in foe.conditions.items()
    )
    return Facts(
        frozenset(n for n, left in foe.conditions.items() if left > 0),
        bool(intent.guards) and not blocked,
        foe.affinity,
    )


def holds(params: dict[str, Any], seen: Facts) -> bool:
    """A `when` test (`{}`: always)."""
    when = params.get("when") or {}
    if "target_has" in when and when["target_has"] not in seen.conditions:
        return False
    if "target_guarding" in when and bool(when["target_guarding"]) != seen.guarding:
        return False
    return not ("foe_element" in when and seen.element not in when["foe_element"])


def _when_words(params: dict[str, Any]) -> str:
    when = params.get("when") or {}
    said = [
        *([f"it is {when['target_has']}"] if "target_has" in when else []),
        *(["it is guarding"] if when.get("target_guarding") else []),
        *([f"it is {' or '.join(when['foe_element'])}"] if "foe_element" in when else []),
    ]
    return f", if {' and '.join(said)}" if said else ""


def preview(state: GameState, data: GameData, skill: Skill | None) -> list[tuple[str, str]]:
    """What a skill's signatures will do, as (tag, where), for the preview and the pick (GAME-02).

    The tags are the ones the commit writes to the Ledger; `where` says on whom and when."""
    if skill is None or skill.form is None:
        return []
    found = []
    for a in active(state, data, skill):
        if a.kind == "condition":
            where = {
                "bolt": "on its target on a clean hit",
                "strike": "on its target on a clean hit",
                "bind": "on the foe it holds",
            }.get(skill.form, "on each foe that strikes you")
        elif a.kind in ("slip", "retaliate", "bonus", "extra_move") and skill.form in SELF_FORMS:
            where = "on you when cast"
        elif a.kind in ("extra_hit", "ignore_guard", "spread", "chain") and skill.form in HIT_FORMS:
            where = "on a clean hit"
        elif a.kind == "story" and skill.form in (*HIT_FORMS, *SELF_FORMS):
            where = "for the story, no fight rule"
        else:
            continue
        found.append((a.tag, where + (_when_words(a.params) if a.kind in ("condition", "extra_hit") else "")))
    return found


def preview_line(state: GameState, data: GameData, skill: Skill | None) -> str:
    return "; ".join(f"{t} {where}" for t, where in preview(state, data, skill))


# A hit ------------------------------------------------------------------------------------------------------


def extra_hits(acts: list[Active], seen: Facts) -> int:
    """Hits that `extra_hit` signatures add to the primary target of a clean hit."""
    return sum(int(a.params["hits"]) for a in acts if a.kind == "extra_hit" and holds(a.params, seen))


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
    """After a clean hit's own landing: each `condition` whose `when` held before the hit, then each `spread`
    of what the target now has to the next foes in fight order. Returns the summary words."""
    words = []
    for a in acts:
        if a.kind == "condition" and foe.hits_left and holds(a.params, seen):
            words.append(_put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"])))
    for a in acts:
        left = foe.conditions.get(str(a.params.get("condition")), 0)
        if a.kind != "spread" or not left or sim.state.fight is None:
            continue
        others = [f for f in sim.state.fight.standing if f.id != foe.id][: int(a.params["foes"])]
        words += [_put(sim, f, a, str(a.params["condition"]), left) for f in others]
    return words


def chain_targets(fight: Fight, foe: Foe, acts: list[Active]) -> list[tuple[Foe, Active]]:
    """The foes a `chain` jumps to: standing foes with any condition, in fight order, skipping the target."""
    found = []
    for a in acts:
        if a.kind == "chain":
            live = [f for f in fight.standing if f.id != foe.id and any(n > 0 for n in f.conditions.values())]
            found += [(f, a) for f in live[: int(a.params["foes"])]]
    return found


def on_bind(sim: Simulation, foe: Foe, acts: list[Active], seen: Facts) -> list[str]:
    """A Bind that holds also puts its `condition` signatures on its target."""
    return [
        _put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"]))
        for a in acts
        if a.kind == "condition" and holds(a.params, seen)
    ]


def story_line(sim: Simulation, skill: Skill, acts: list[Active]) -> None:
    """A `story` signature has no fight rule; its use still gets its one Ledger line."""
    for a in acts:
        if a.kind == "story":
            sim.emit(
                "effect_fired",
                {"effect": a.effect.id, "name": a.effect.name, "skill": skill.id, "tag": a.tag},
            )


# A cast on the character ------------------------------------------------------------------------------------


def on_cast(
    sim: Simulation, skill: Skill, outcome: Any, acts: list[Active], hitters: list[Foe], second: bool
) -> tuple[list[str], bool]:
    """A Ward, Guard, Wall or Move at work: its `condition`s go on every foe whose blow is above 0, its
    `slip`, `retaliate` and `bonus` on the character, and a Move's `extra_move` grants a second move unless
    this is that second move. Fires on any outcome, as the block does. Returns (words, second move)."""
    words: list[str] = []
    granted = False
    state = sim.state
    assert state.fight is not None
    story_line(sim, skill, acts)
    for a in acts:
        if a.kind == "condition":
            for foe in hitters:
                if holds(a.params, facts(sim.rules.data, foe)):
                    words.append(_put(sim, foe, a, str(a.params["condition"]), int(a.params["exchanges"])))
        elif a.kind in SELF_KINDS and (a.kind != "bonus" or a.params["stat"] in STATS):
            left = {"slip": "blows"}.get(a.kind, "exchanges")
            sim.emit(
                "self_effect_applied",
                {
                    "effect": a.effect.id,
                    "name": a.effect.name,
                    "kind": a.kind,
                    "left": int(a.params[left]),
                    "params": dict(a.params),
                    "skill": skill.id,
                    "tag": a.tag,
                },
            )
            words.append(f"{a.tag}.")
        elif a.kind == "extra_move" and skill.form == "move" and not second:
            sim.emit(
                "extra_move_granted",
                {"effect": a.effect.id, "name": a.effect.name, "skill": skill.id, "tag": a.tag},
            )
            words.append(f"{a.tag}.")
            granted = True
    return words, granted


def slipping(fight: Fight) -> str | None:
    """The `slip` effect on the character, if one is up: every blow this exchange is blocked in full."""
    return next((e.name for e in fight.self_effects if e.kind == "slip" and e.left > 0), None)


def bonus_of(fight: Fight, stat: str) -> list[tuple[str, int]]:
    """The `bonus` effects up on the character for a stat: (name, amount)."""
    return [
        (e.name, int(e.params["amount"]))
        for e in fight.self_effects
        if e.kind == "bonus" and e.params.get("stat") == stat and e.left > 0
    ]


def retaliate(sim: Simulation, hitters: list[Foe]) -> int:
    """At the exchange's end each foe whose blow was above 0 loses the hits of each `retaliate` up.
    Returns how many foes it brought down."""
    fight = sim.state.fight
    assert fight is not None
    dropped = 0
    for e in [e for e in fight.self_effects if e.kind == "retaliate" and e.left > 0]:
        for foe in hitters:
            hits = min(int(e.params["hits"]), foe.hits_left)
            if hits:
                sim.emit(
                    "foe_hit",
                    {
                        "foe": foe.id,
                        "name": foe.name,
                        "hits": hits,
                        "source": "retaliate",
                        "tag": tag_of(sim.rules.data, e),
                    },
                )
                dropped += 0 if foe.hits_left else 1
    return dropped


def tag_of(data: GameData, e: SelfEffect) -> str:
    found = data.effect_of(e.effect)
    return tag(found, e.params) if found is not None else e.name


def tick(fight: Fight) -> dict[str, Any]:
    """Every effect on the character counts down one exchange (blows for a `slip`); the payload key for
    `exchange_ended` lists what is left, so replays need no rule. Empty when nothing was up."""
    if not fight.self_effects:
        return {}
    return {"self_left": {e.effect: e.left - 1 for e in fight.self_effects if e.left > 1}}


def chip(data: GameData, e: SelfEffect) -> str:
    """The fight panel's tag for an effect on the character."""
    span = "" if e.left >= FIGHT else f", {e.left} left"
    return f"{tag_of(data, e)}{span}"


def stray(sim: Simulation, foes: list[Foe]) -> list[Foe]:
    """Each foe with a `strays` condition loses its blow 1 time in 2, rolled on the `world` stream; the
    returned foes' blows are lost this exchange."""
    lost = []
    for foe in foes:
        for name, left in sorted(foe.conditions.items()):
            known = sim.rules.data.condition_of(name)
            if left > 0 and known is not None and known.effect == "strays" and sim.rng.roll("world", 2) == 1:
                sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "condition": name})
                lost.append(foe)
                break
    return lost
