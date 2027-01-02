"""How a skill grows, as the player reads it (MF18.S7b, D-258): the choice of a way, the lines on the skill's
own card, and what a use of it means for a choice in a fight. The words of each way are canon data
(`world/data/skill_growth.yaml`); this module only says them (GAME-02)."""

from __future__ import annotations

from typing import Any

from pantheon.engine import foe_hp, skill_growth, techniques
from pantheon.engine.checks import Outcome
from pantheon.engine.own import ways
from pantheon.engine.skill_growth import FORGET, HALF, KEEP, MIX, REWRITE, SPARE, SPLIT, STRIKE_BACK
from pantheon.engine.state import STRONGER, Foe, GameState
from pantheon.engine.traits import plain_skill, skill_data
from pantheon.ui.cli import evolution_cards
from pantheon.ui.cli.cards import Card, card, count, plain
from pantheon.world.schemas import GameData, Skill


def _named(state: GameState, data: GameData, skill_id: str) -> str:
    skill = skill_data(state, data, skill_id)
    return skill.name if skill is not None else skill_id


def title(state: GameState, data: GameData) -> str:
    offered = skill_growth.standing_offer(state, data)
    assert offered is not None
    name = _named(state, data, offered.skill)
    if offered.trade:
        return f"{name}: keep Stronger, or trade it once for another way to grow"
    if offered.old:
        old = skill_growth.way_name(data, offered.old)
        return f"{name}: keep {old}, or trade it once for a way of its own"
    if offered.ask == REWRITE:
        return f"{name}: choose its way until your next full rest"
    if offered.ask == FORGET:
        _, waits = ways.blood_kinds(state, data, offered.skill)
        return f"{name} can know the blood of {', '.join(waits.values())}: choose which kind it forgets"
    return f"{name} grows: choose how"


def options(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The offer's choices, for the page: each with its rule, and what the player did to get it."""
    offered = skill_growth.standing_offer(state, data)
    assert offered is not None
    if offered.ask == FORGET:
        return _to_forget(state, data, offered.skill)
    found, skill = [], plain_skill(state, data, offered.skill)
    for option in offered.options:
        said = skill_growth.why(data, offered, option)
        lines = [*([said] if said else []), *_to_borrow(state, data, offered.skill, option)]
        found.append(
            {
                "id": option,
                "name": skill_growth.way_name(data, option),
                "detail": "",
                "about": card(skill_growth.way_text(data, option, skill), lines),
            }
        )
    if offered.trade:
        stays = "The skill stays as it is. This step of Stronger can't be traded later."
        found.append({"id": KEEP, "name": "Keep Stronger", "detail": "", "about": card(stays)})
    if offered.old:
        was = skill_growth.way_name(data, offered.old)
        stays = f"The skill keeps {was} for good. It can't be traded later."
        found.append({"id": KEEP, "name": f"Keep {was}", "detail": "", "about": card(stays)})
    if offered.ask:
        now = skill_growth.grown(state, offered.skill).rewritten
        if now is None:
            found.append(
                {"id": KEEP, "name": "None", "detail": "", "about": card("It gets no other way now.")}
            )
        else:
            name = skill_growth.way_name(data, now)
            stays = f"It keeps {name} until your next full rest."
            found = [o for o in found if o["id"] != now]
            found.append({"id": KEEP, "name": f"Keep {name}", "detail": "", "about": card(stays)})
    return found


def _to_borrow(state: GameState, data: GameData, skill_id: str, option: str) -> list[str]:
    """What Rewrite It lets this very skill choose from, each with its rule (D-317)."""
    if data.skill_growth is None or data.skill_growth.way(option.partition(":")[0]).affinity != "arcane":
        return []
    skill, found = plain_skill(state, data, skill_id), skill_growth.rewrites(state, data, skill_id)
    ways_ = [f"{skill_growth.way_name(data, w)}: {skill_growth.way_text(data, w, skill)}" for w in found]
    return [f"This skill can choose from {len(ways_)} ways now. They are listed below.", *ways_]


def _to_forget(state: GameState, data: GameData, skill_id: str) -> list[dict[str, Any]]:
    """Learn Its Blood knows three kinds, and a fourth is there to be known (MF18.S7e)."""
    known, waits = ways.blood_kinds(state, data, skill_id)
    new = ", ".join(waits.values())
    found = [
        (kind, f"Forget {name}", f"It then knows {new} in place of {name}.") for kind, name in known.items()
    ]
    found.append((KEEP, f"Leave {new}", "It keeps the three kinds it knows."))
    return [{"id": i, "name": name, "detail": "", "about": card(text)} for i, name, text in found]


def offer_line(state: GameState, data: GameData) -> str:
    """The same offer in one line, for a terminal."""
    found = options(state, data)
    return f"growth ({title(state, data)}): " + "; ".join(
        f"{o['id']} ({o['name']}: {plain(o['about']['lead'])})" for o in found
    )


# On the skill's own card ------------------------------------------------------------------------------------


def grown_lines(state: GameState, data: GameData, skill_id: str) -> list[str]:
    """One line for each way a skill has grown. A step of Stronger is in the card's numbers already."""
    has, skill = skill_growth.ways_of(state, skill_id), plain_skill(state, data, skill_id)
    steps = has.count(STRONGER)
    said = [
        f"{skill_growth.way_name(data, w)}: {skill_growth.way_text(data, w, skill)}"
        for w in has
        if w != STRONGER
    ]
    for rule, row, _ in ways.rules_of(state, data, skill_id):
        if kept := rule.lasts(state, row):
            said.append(f"{row.name}: {kept}.")
    if steps:
        times = "" if steps == 1 else f", {steps} times"
        said.append(f"Stronger{times}: the numbers on this card count it already.")
    return said


def grows_fact(state: GameState, data: GameData, skill_id: str) -> list[tuple[str, str]]:
    """How far the skill is from its next growth."""
    skill = plain_skill(state, data, skill_id)
    if skill is None or (found := skill_growth.progress(state, data, skill)) is None:
        return []
    done, wanted = found
    if state.growth_offer is not None and state.growth_offer.skill == skill_id:
        return [("[[growth|Growth]]", "You can choose now how it grows.")]
    return [("[[growth|Growth]]", _until(max(0, wanted - done), skill_growth.waits(state, data, skill)))]


def _until(left: int, waits: bool) -> str:
    """`waits`: its ways to grow are not written yet (D-325)."""
    if not left and waits:
        return "It is ready to grow. Its own ways to grow are still being written, so the choice comes later."
    if not left:
        return "It is ready to grow. You choose how once no fight is on."
    return f"It grows after {count(left, 'more successful use')}."


def nearest(state: GameState, data: GameData, most: int = 3) -> list[dict[str, str]]:
    """The skills that grow next, for the Compass (D-275): a waiting choice first, then the nearest."""
    found = []
    for skill_id in state.usable_skills:
        skill = plain_skill(state, data, skill_id)
        if skill is None:
            continue
        if state.growth_offer is not None and state.growth_offer.skill == skill_id:
            found.append((-1, skill.name, title(state, data)))
        elif progress := skill_growth.progress(state, data, skill):
            left = max(0, progress[1] - progress[0])
            found.append((left, skill.name, _until(left, skill_growth.waits(state, data, skill))))
    return [{"name": name, "next": line} for _, name, line in sorted(found)[:most]]


def with_growth(state: GameState, data: GameData, skill_id: str, made: Card) -> Card:
    """The skill's card with how it has grown and when it grows next."""
    if skill_id not in state.skills:
        return made
    trick = techniques.card_line(state, data, skill_id)
    evolved = evolution_cards.lines(state, data, skill_id)  # D-327.
    does = [*made["does"], *grown_lines(state, data, skill_id), *trick, *evolved]
    facts = [*made.get("facts", []), *grows_fact(state, data, skill_id)]
    return {**made, "does": does, **({"facts": facts} if facts else {})}


# On a choice in a fight -------------------------------------------------------------------------------------


def use_lines(
    state: GameState, data: GameData, skill: Skill | None, foe: Foe | None, stat: str | None = None
) -> list[str]:
    """What the player's word on a grown skill does now, and what its other ways add to this move. `state` has
    the use on it (`skill_growth.using`). What it does to the foes is in the four results already."""
    fight, use = state.fight, skill_growth.use_of(state, skill)
    if fight is None or skill is None:
        return []
    said, table = [], data.skill_growth
    if use is not None and use.small:
        said.append(f"{_name(data, HALF)}: this is the small version, for half the price.")
    if use is not None and use.split:
        second = next((f.name for f in fight.foes if f.id == use.split), "")
        said.append(f"{_name(data, SPLIT)}: you aim at {foe.name if foe else ''} and {second}.")
    if use is not None and use.counts_as:
        said.append(f"{_name(data, MIX)}: it counts as {data.affinities.label(use.counts_as)}.")
    if use is not None and use.spare and foe is not None:
        said.append(f"{_name(data, SPARE)}: at 0 HP, {foe.name} is beaten and stays alive.")
    if fight.blocked and skill_growth.has(state, skill, skill_growth.AFTER_BLOCK) and table is not None:
        more = table.way(skill_growth.AFTER_BLOCK).percent - 100
        said.append(f"{_name(data, skill_growth.AFTER_BLOCK)}: it does {more} % more damage now.")
    if skill.form in skill_growth.BLOCKS and skill_growth.has(state, skill, STRIKE_BACK):
        only = [foe] if use is not None and use.small and foe is not None else fight.standing
        if heavy := [f.name for f in only if f.intent == skill_growth.HEAVY]:
            lost = strike_back(state, data, stat)
            said.append(
                f"{_name(data, STRIKE_BACK)}: on a Triumph or a Success, {' and '.join(heavy)} "
                f"{'loses' if len(heavy) == 1 else 'each lose'} {lost} [[hits|HP]]."
            )
    return said


def strike_back(state: GameState, data: GameData, stat: str | None = None) -> int:
    assert data.skill_growth is not None
    size = foe_hp.hit(state, data, stat) * data.combat.attack_hits[Outcome.SUCCESS.value]
    return skill_growth.part(size, data.skill_growth.way(STRIKE_BACK).percent)


def _name(data: GameData, way: str) -> str:
    return skill_growth.way_name(data, way)


# Its name ---------------------------------------------------------------------------------------------------


def naming(state: GameState, data: GameData) -> dict[str, Any] | None:
    """The first skill that has grown enough to be given a name, for the page's naming box."""
    if state.fight is not None:
        return None
    skill_id = next(iter(skill_growth.nameable(state, data)), None)
    if skill_id is None or (skill := skill_data(state, data, skill_id)) is None:
        return None
    rarity = state.skill_rarity.get(skill_id, skill.rarity)
    return {
        "id": f"skill-{skill_id}",
        "skill": skill_id,
        "name": skill.name,
        "rarity": rarity.capitalize(),
        "optional": True,
    }
