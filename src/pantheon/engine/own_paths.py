"""Which paths a character has started, may learn from and carries (MP3.S2, D-199; docs/specs/affinity-own.md,
"Paths: opening and carrying").

A path is a row of `world/data/own_things.yaml`. This module only reads the state; it is apart from
`engine/own/`, which holds the rules, because `affinity.closed_to` and `magic.apply_condition` ask it too.
Whether the character is on the affinity ruleset at all is the caller's question.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import GameState
from pantheon.world.lookup import once, once_for
from pantheon.world.schemas import Effect, GameData, OwnThing, Skill

CARRIED = 2  # Paths whose rules run, at most.
OPENS = 2  # Skills of one path that open the affinity's other one.
RULED = ("rule", "every", "stop", "mend")  # What an `own` effect does that gives a skill a rule of its own.


@once
def _paths_of(rows: tuple[OwnThing, ...]) -> dict[str, list[OwnThing]]:
    """The paths each skill belongs to, in the order of the data."""
    found: dict[str, list[OwnThing]] = {}
    for path in rows:
        for skill in dict.fromkeys(path.skills):
            found.setdefault(skill, []).append(path)
    return found


def started(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths with a skill learned, in the order each one's first was. One a guest lends starts none."""
    paths = _paths_of(data.own_things)
    return list({t.id: t for s in state.skills if s in paths for t in paths[s]}.values())


def carried(state: GameState, data: GameData) -> list[OwnThing]:
    """The paths carried: those the player chose, then the others started, first come, while there is room."""
    have = {t.id: t for t in started(state, data)}
    order = [*(p for p in state.own_carried if p in have), *(p for p in have if p not in state.own_carried)]
    return [have[p] for p in order[:CARRIED]]


def may_choose(state: GameState, data: GameData) -> bool:
    """Whether the player may choose now which paths to carry: more are started than can be, and no fight or
    new day has come since the last full rest. So a skill learned in between, however it came, can be used
    straight away when it starts a third path (D-320)."""
    return (state.own_swap or state.rest_over) and len(started(state, data)) > CARRIED


def stepped(state: GameState, data: GameData, start: bool = False) -> OwnThing | None:
    """The path a Talent moves by a step: the first one carried that has one. `start`: that has one as a fight
    begins (MP3.S13)."""
    wanted = ("any",) if start else ("any", "later")
    return next((t for t in carried(state, data) if t.step in wanted), None)


def is_open(state: GameState, data: GameData, path: OwnThing) -> bool:
    """Whether its skills may be learned: it is started, no path of its affinity is, or two skills of the
    other one are held."""
    if path.second_affinity and not any(a != path.affinity for a in state.affinities):
        return False
    held = {
        t.id: sum(s in state.skills for s in t.skills) for t in data.own_things if t.affinity == path.affinity
    }
    return held[path.id] > 0 or not any(held.values()) or any(n >= OPENS for n in held.values())


def stops_foes(state: GameState, data: GameData) -> bool:
    """Whether this character has what may stop a foe under the rule against locking one: a path that is
    carried, or a skill with a rule of its own (MP3.S11, MF7). Only for them is it noted when a foe was
    stopped."""
    return bool(carried(state, data) or ruled(state, data))


@once
def _joined_among(rows: tuple[Skill, ...]) -> tuple[Skill, ...]:
    return tuple(s for s in rows if s.joins is not None)


@once
def _pairs_among(rows: tuple[Skill, ...]) -> frozenset[frozenset[str]]:
    return frozenset(frozenset(s.affinities) for s in rows)


def may_join(state: GameState, data: GameData) -> bool:
    """Whether the character has both affinities of any joined skill."""
    return any(state.affinities.keys() >= pair for pair in _pairs_among(joined_skills(data)))


def joined_skills(data: GameData) -> tuple[Skill, ...]:
    """Every joined skill in the data."""
    return _joined_among(data.skills)


@once_for
def _ruled_among(
    skills: tuple[Skill, ...], effects: tuple[Effect, ...], own_things: tuple[OwnThing, ...]
) -> dict[str, Skill]:
    does = {e.id for e in effects if e.kind == "own" and e.params["does"] in RULED}
    paths = _paths_of(own_things)
    return {
        s.id: s
        for s in skills
        if s.joins is not None or (s.id not in paths and not does.isdisjoint(s.effects))
    }


def has_rule(data: GameData, skill: Skill) -> bool:
    """Whether the skill, as the affinity rules have it, brings a rule of its own that no path must be carried
    for: a joined skill, or one with an `own` effect of `RULED` (MF7)."""
    return skill.id in _ruled_among(data.skills_on(True), data.effects, data.own_things)


def no_hit(data: GameData, skill: Skill | None) -> bool:
    """Whether an attack skill does no hit of its own, on its foe or a second one, and all it does is its rule
    (MF7: `no_hit: 1` on its `own` effect)."""
    return _says(data, skill, "no_hit")


def no_block(data: GameData, skill: Skill | None) -> bool:
    """Whether a ward stops nothing by itself, as its rule says what it does (MF16: `no_block: 1`)."""
    return _says(data, skill, "no_block")


def run_bonus(data: GameData, skill: Skill | None) -> int | None:
    """What a Move skill adds to the roll to get away in place of its size's, as its rule says (MF16: `run` on
    its `own` effect); None for one that says nothing."""
    rows = [data.effect_of(e) for e in skill.effects] if skill is not None and skill.form == "move" else []
    says = [e.params.get("run") for e in rows if e is not None and e.kind == "own"]
    return next((n for n in says if isinstance(n, int)), None)


def one_foe(data: GameData, skill: Skill | None) -> bool:
    """Whether its rarity gives it no second foe to hit, as its rule says who is hit (MF7: `one_foe: 1`)."""
    return _says(data, skill, "one_foe")


def quiet(data: GameData, skill: Skill | None) -> bool:
    """Whether no foe notices an attack with it: it wakes nobody, and who is hidden stays hidden (MF16:
    `quiet: 1`)."""
    return _says(data, skill, "quiet")


def own_hits(data: GameData, skill: Skill | None) -> int | None:
    """How many hits a Strike's Success does in place of what its rarity gives, as its rule says (MF16:
    `own_hits` on its `own` effect); None for one that says nothing."""
    rows = [data.effect_of(e) for e in skill.effects] if skill is not None else []
    says = [e.params.get("own_hits") for e in rows if e is not None and e.kind == "own"]
    return next((n for n in says if isinstance(n, int)), None)


def guard_stops(data: GameData, skill: Skill | None) -> bool:
    """Whether a foe that is blocking loses nothing to a Strike, on any roll (MF16: `guard_stops: 1`)."""
    return _says(data, skill, "guard_stops")


def lets_strike(data: GameData, skill: Skill | None) -> bool:
    """Whether a clean attack with it leaves its foe free to attack this turn (MF7: `lets_strike: 1`)."""
    return _says(data, skill, "lets_strike")


def needs_another(data: GameData, skill: Skill | None) -> bool:
    """Whether its rule does nothing without what another skill leaves, such as a bleeding foe (MF7: `needs`
    on its `own` effect)."""
    return _says(data, skill, "needs")


def _says(data: GameData, skill: Skill | None, param: str) -> bool:
    found = [data.effect_of(i) for i in skill.effects] if skill is not None else []
    return any(e is not None and e.kind == "own" and e.params.get(param) for e in found)


def ruled(state: GameState, data: GameData) -> list[Skill]:
    """The skills with a rule of their own that the character can use now, in the order of the data."""
    rows = _ruled_among(data.skills_on(True), data.effects, data.own_things)
    lent = state.lent_skills
    if rows.keys().isdisjoint(state.skills) and rows.keys().isdisjoint(lent):
        return []  # Nearly everyone, and a fight asks many times a turn.
    return [s for i, s in rows.items() if i in state.skills or i in lent]


@once
def _rest_among(rows: tuple[Skill, ...]) -> tuple[Skill, ...]:
    return tuple(s for s in rows if s.rest_only)


def rest_skills(data: GameData) -> tuple[Skill, ...]:
    """What only a full rest offers: every joined skill, and each play for any mix of affinities (MF7.S11)."""
    return _rest_among(data.skills)


def joinable(state: GameState, data: GameData) -> list[Skill]:
    """Those of them a full rest may offer now. A joined one: both affinities awake, a skill learned from each
    side that is no cheap basic nor a joined one, and the path it leans on started, if it leans on one. A play
    for a mix: that many affinities awake, each with such a skill learned that leaves a mark for it to use."""
    from pantheon.engine.talent_draw import leaves_condition  # Here: it reads rules that read this module.

    basics, begun = data.basic_ids(), {t.id for t in started(state, data)}
    rows = {**state.invented, **{s.id: s for s in data.skills}}
    learned = [rows[i] for i in state.skills if i in rows and i not in basics and rows[i].joins is None]
    sides = {s.affinity for s in learned}
    marking = {s.affinity for s in learned if s.affinity in state.affinities and leaves_condition(data, s)}
    return [
        s
        for s in rest_skills(data)
        if s.id not in (*state.skills, *state.forgotten, *data.adapted.closed)
        and all(a in sides and a in state.affinities for a in s.affinities)
        and len(marking) >= s.mix
        and (s.leans is None or s.leans in begun)
    ]


def path_of(data: GameData, skill: Skill) -> OwnThing | None:
    """The path a skill belongs to, if it has one."""
    return next(iter(_paths_of(data.own_things).get(skill.id, ())), None)


def screen(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The page's Paths card, and the list to choose the two from while a full rest leaves it open (D-203)."""
    mine = started(state, data)
    if not mine:
        return None
    up, names, label = carried(state, data), {s.id: s.name for s in data.skills}, data.affinities.label
    choice, now = len(mine) > CARRIED, may_choose(state, data)
    if not choice and state.rest_over:
        when = (
            "You carry every path you have. If you learn a skill of a third before your next fight or "
            "the next day, you can choose your two at once."
        )
    elif not choice:
        when = "You carry every path you have. With a third, you choose two after a full rest."
    elif now:
        when = "You can change them now, until your next fight or the next day."
    else:
        when = "You can change them after a full rest, until your next fight or the next day."
    return {
        "open": now,
        "when": when,
        "list": [
            {
                "id": t.id,
                "name": t.name,
                "affinity": label(t.affinity),
                "does": t.short,
                "rule": t.text,
                "carried": t in up,
                # Its skills that can't be used without it: those older than the paths still can.
                "idle": [names[s] for s in t.skills if s in state.usable_skills and s not in t.older],
            }
            for t in mine
        ],
        "both": [
            {"affinity": label(t.affinity), "ids": pair, "gives": t.meets}
            for t in mine
            if t.meets and len(pair := [o.id for o in mine if o.affinity == t.affinity]) == CARRIED
        ],
    }
