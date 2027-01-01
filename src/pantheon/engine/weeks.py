"""Time between adventures: a week spent on two things while the world moves (MF.S10, D-178;
`docs/specs/downtime.md`).

Only the player takes a week: `spend` is a player command, never a narrator tool. It settles both picks
through the same functions the narrator's tools use, passes the days once and pays one reward. The card
(`offer`) and the commit (`spend`) read the same functions, so they agree (GAME-02). It rolls nothing new:
a craft, a gather or a thread is an ordinary check. Every number is in `world/data/weeks.yaml`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

from pantheon.engine import (
    affinity,
    arcs,
    companion,
    grudges,
    home,
    improve,
    jobs,
    legend_people,
    own,
    people_skill,
    professions,
    quiet,
    rifts,
    tools,
    trust,
    wayback,
)
from pantheon.engine.calendar import (
    SEASON_DAYS,
    clock_value,
    counted_days,
    day_and_month,
    season_step,
)
from pantheon.engine.checks import Difficulty, Outcome, adds
from pantheon.engine.loot import format_cp, scaled_xp, tier_scale, xp_cap
from pantheon.engine.progression import gain_xp, rested
from pantheon.engine.state import STATS, GameState, Hook, Injury, Npc
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import needs_attunement, skill_data
from pantheon.world.schemas import GameData, Stat, Weeks

PICKS = {
    "train": "Train a skill",
    "work": "Work for pay",
    "trade": "Work at your trade",
    "person": "Spend time with someone",
    "thread": "Follow up a thread",
    "heal": "Have an Injury healed",
}
_ASK = {
    "train": "Which skill",
    "trade": "Which recipe",
    "person": "Who",
    "thread": "Which thread",
    "heal": "Which Injury",
}
HEALERS = ("shrine_priest", "physician")
SCENE_TURNS = 3  # How long what has just happened keeps the page from offering a week (D-242, D-263).
HIDDEN = "Something in the story will not wait a week."  # For a deadline the page does not show.


@dataclass(frozen=True)
class Span:
    days: int
    cut_by: str | None = None  # The foe with a grudge whose arrival ends the week early.


@dataclass(frozen=True)
class Choice:
    """One pick, checked: its target and what it costs."""

    pick: str
    target: str = ""
    cost: int = 0  # A teacher's fee, a healer's price or a first try's materials, in copper.


@dataclass(frozen=True)
class Plan:
    """A week checked whole and not yet taken."""

    town: str
    town_name: str
    span: Span
    choices: tuple[Choice, ...]
    bed: int
    pay: int
    warns: tuple[str, ...]


def _rules(data: GameData) -> Weeks:
    if data.weeks is None:
        raise Rejected("there is no week to take in this world")
    return data.weeks


def _town_name(data: GameData, town: str) -> str:
    place = data.regions.place_of(town)
    return place.name if place is not None else town


# When a week is open.


def _choice_open(state: GameState, data: GameData, begun: bool) -> bool:
    """A pick the character owes comes first. A free point can wait (D-223), and so can a skill offer once the
    story has begun (D-242)."""
    return bool(
        state.needs_class
        or needs_attunement(state, data)
        or state.needs_profession
        or (state.skill_offers and not begun)
        or state.discovery_offer is not None
        or state.lesson_offer
        or state.rare_offer
        or state.branch_offers
        or state.path_offers
        or state.needs_evolution
        or (state.talent_offers and not state.talent_adds)  # One more can wait (D-257).
        or state.clash is not None
    )


def _coming(state: GameState) -> list[tuple[int, str]]:
    """The arrival day and name of each foe with a grudge the character has heard of, soonest first. One
    that waits in a rift never comes."""
    return sorted(
        (g.comes_on, g.name)
        for g in state.grudges
        if g.rift is None and g.hook_id is not None and g.comes_on is not None
    )


def refusal(state: GameState, data: GameData, turn: int) -> str:
    """Why no week can be taken now, or nothing."""
    if data.weeks is None:
        return "there is no week to take in this world"
    if state.dead:
        return "the character is dead"
    if state.retired:
        return "the character is retired"
    if state.fight is not None:
        return "not in the middle of a fight"
    if state.in_trial:
        return "not in the middle of a Trial"
    if state.rift is not None:
        return "not inside a rift"
    if state.downed:
        return "not while you are Downed"
    if state.level == 0 and not state.unwritten:
        return "a week is open from Level 1"
    if jobs.town_of(state, data) is None:
        return "a week is spent in a town with a job board; go to one first"
    if _choice_open(state, data, begun=turn > 1):
        return "make the choice that waits for you first"
    for day, name in _coming(state):
        if day <= state.day:
            return f"{grudges.shown(name)} has found you; deal with them first"
    last = state.week.turn if state.week is not None else 0
    if turn - last < data.weeks.gap_turns:
        return f"the next week is open in {last + data.weeks.gap_turns - turn} turns"
    return ""


def span(state: GameState, data: GameData) -> Span:
    """How long a week started today runs: a foe who arrives in it ends it that day."""
    days = _rules(data).days
    coming = next(((day, name) for day, name in _coming(state) if day < state.day + days), None)
    return Span(days) if coming is None else Span(coming[0] - state.day, coming[1])


# Coin.


def _trade_tries(data: GameData, cut: bool) -> int:
    """Tries at one recipe, or gathers, in a week at the trade."""
    return _rules(data).cut_trade_tries if cut else _rules(data).trade_tries


def _pay(state: GameState, data: GameData, days: int) -> int:
    return round(_rules(data).work_cp_a_day * days * tier_scale(state.tier, data))


def _bed(state: GameState, data: GameData, days: int) -> int:
    rules = _rules(data)
    return 0 if home.at_home(state, data) else rules.bed_cp * days // rules.days


def _funds(state: GameState, data: GameData, days: int) -> int:
    """The most there could be for a fee or a healer: with a week's work paid and the bed bought."""
    return state.purse_cp + _pay(state, data, days) - _bed(state, data, days)


# Each pick: what refuses a target. `funds` is what a fee or a price may be paid from; None checks no coin,
# for the commit, which checks the whole sum at once.


def _split_teacher(target: str) -> tuple[str, str]:
    """`lore@tam` as the skill and the teacher; no teacher leaves the second empty."""
    skill, _, teacher = target.partition("@")
    return skill, teacher


def _train_args(state: GameState, target: str, days: int) -> tools.Train:
    """The `train` call these words stand for. A teacher is named by id or by name."""
    skill, teacher = _split_teacher(target)
    name = next((n.name for n in state.npcs if n.id == teacher), teacher)
    return tools.Train(skill=skill, days=days, teacher=name or None, reason="a week's training")


def _check_train(state: GameState, data: GameData, target: str, days: int, funds: int | None) -> Choice:
    args = _train_args(state, target, days)
    skill, fee = tools.training_terms(state, data, args, days, funds)
    if args.teacher is None:
        return Choice("train", skill)
    return Choice("train", f"{skill}@{trust.known(state, args.teacher).id}", fee)


def _check_trade(state: GameState, data: GameData, target: str, days: int, funds: int | None) -> Choice:
    if not target:
        professions.gathering_for(state, data)
        return Choice("trade")
    recipe, _ = professions.recipe_for(state, data, target, funds)
    return Choice(
        "trade", recipe.id, professions.material_cost(data, professions.lacking(state, data, recipe))
    )


def _beside(state: GameState, data: GameData, person: Npc) -> bool:
    """With the character wherever they were met: the companion, or a housemate while at home."""
    if state.companion is not None and state.companion.npc == person.id:
        return True
    return home.at_home(state, data) and any(
        h.npc == person.id for h in (state.home.housemates if state.home else [])
    )


def _check_person(state: GameState, data: GameData, target: str, days: int, funds: int | None) -> Choice:
    person = next((n for n in state.npcs if n.id == target), None)
    person = trust.known(state, person.name if person is not None else target)
    held = state.companion
    if held is not None and held.npc == person.id and held.search_until is not None:
        raise Rejected(f"{person.name} has been left behind; find them first")
    if data.rival is not None and person.id == data.rival.id:
        raise Rejected(f"{person.name} is the rival and walks their own road")
    if person.disposition == "hostile":
        raise Rejected(f"{person.name} is hostile")
    if grudges.held_by(state, person.name) is not None:
        raise Rejected(f"{person.name} holds a grudge that is not settled")
    if person.region not in (None, state.region) and not _beside(state, data, person):
        raise Rejected(f"{person.name} is not in this region")
    return Choice("person", person.id)


def _open_threads(state: GameState) -> list[Hook]:
    """Story threads a week may follow. A god's, a bounty, a job, a grudge, a companion's own story and a
    hunt are not among them, nor one already led, nor one the character knows nothing of (D-183)."""
    return [h for h in _story_threads(state) if not (h.resolved or h.lead or h.bounty or h.job)]


def _story_threads(state: GameState) -> list[Hook]:
    """Every thread the story opened, jobs and bounties too, open or closed, that the player has read of."""
    return [
        h
        for h in state.hooks
        if not (h.petition_god or h.oath_hook)
        and h.grudge is None
        and h.companion_step is None
        and not h.past
        and not h.written
        and not h.hunt
        and not legend_people.their_side(h)  # It comes by itself (D-207).
        and h.shown
    ]


def _check_thread(state: GameState, data: GameData, target: str, days: int, funds: int | None) -> Choice:
    if not any(str(h.id) == target for h in _open_threads(state)):
        raise Rejected(f"hook {target} is not a thread a week can follow")
    return Choice("thread", target)


def _check_heal(state: GameState, data: GameData, target: str, days: int, funds: int | None) -> Choice:
    index, _, healer = target.partition(":")
    if not index.isdigit() or int(index) >= len(state.injuries):
        raise Rejected("the character has no Injury to cure there")
    if healer not in HEALERS:
        raise Rejected(f"name a healer: {' or '.join(HEALERS)}")
    cost = tools.healer_price(state, data, healer)
    needed = data.rewards.healer_cure.days
    if days < needed:
        raise Rejected(f"healing takes {needed} days; your week would be too short")
    if funds is not None and funds < cost:
        raise Rejected(f"you are {format_cp(cost - funds)} short")
    return Choice("heal", f"{int(index)}:{healer}", cost)


_Check = Callable[[GameState, GameData, str, int, int | None], Choice]
_CHECKS: dict[str, _Check] = {
    "train": _check_train,
    "trade": _check_trade,
    "person": _check_person,
    "thread": _check_thread,
    "heal": _check_heal,
}


# The targets the card offers.


def _candidates(state: GameState, data: GameData, pick: str) -> list[str]:
    match pick:
        case "train":
            taught = [
                f"{skill}@{npc}"
                for npc, skills in state.teachers.items()
                for skill in skills
                if affinity.on(state)
            ]
            everyday = [s for s in data.everyday_ids() if s not in state.skills]
            own_people = people_skill.of(state, data)
            more = (own_people.id, own_people.wider) if own_people is not None else ()
            fresh = [s for s in more if s not in state.specialities]
            return [*state.skills, *state.specialities, *taught, *everyday, *fresh]
        case "trade":
            own = [r.id for r in data.crafts.recipes if r.profession == state.profession]
            return own + improve.ids(state, data)
        case "person":
            return [n.id for n in state.npcs]
        case "thread":
            return [str(h.id) for h in _open_threads(state)]
        case "heal":
            return [f"{n}:{healer}" for n in range(len(state.injuries)) for healer in HEALERS]
    return []


def _passes(state: GameState, data: GameData, pick: str, target: str, days: int, funds: int | None) -> bool:
    try:
        _CHECKS[pick](state, data, target, days, funds)
    except Rejected:
        return False
    return True


def _targets(state: GameState, data: GameData, pick: str, days: int, funds: int | None) -> list[str]:
    return [t for t in _candidates(state, data, pick) if _passes(state, data, pick, t, days, funds)]


def _skill_name(state: GameState, data: GameData, skill: str) -> str:
    if (found := people_skill.of(state, data)) is not None and found.id == skill:
        return f"{found.name}, your people's skill"
    speciality = data.speciality_of(skill)
    if speciality is not None:
        return speciality.name
    row = skill_data(state, data, skill)
    if row is not None:
        return row.name
    return next((e.name for e in data.everyday_skills if e.id == skill), skill)


def _injury_name(state: GameState, data: GameData, injury: Injury) -> str:
    what = _skill_name(state, data, injury.skill) if injury.skill else injury.stat.capitalize()
    return f"{what} -{injury.amount}"


def _item_name(data: GameData, item_id: str) -> str:
    item = data.item_of(item_id)
    return item.name if item is not None else item_id


def _target_name(state: GameState, data: GameData, pick: str, target: str, days: int) -> str:
    match pick:
        case "train":
            skill, teacher = _split_teacher(target)
            name = _skill_name(state, data, skill)
            if teacher:
                person = next(n for n in state.npcs if n.id == teacher)
                fee = tools.training_terms(state, data, _train_args(state, target, days), days, None)[1]
                name = f"{name} with {person.name} ({format_cp(fee)})"
            rank, then, points = tools.training_gain(state, data, skill, days)
            if people_skill.is_it(state, data, skill):
                after = "learned by the end" if then else people_skill.practised(state, data, points)
                return f"{name}: {after}"
            return f"{name}: rank {rank}, would reach rank {then}" if then > rank else name
        case "trade":
            recipe = professions.named_recipe(state, data, target)
            assert recipe is not None
            tries = _trade_tries(data, cut=days < _rules(data).days)
            cost, most = (professions.most_cost(state, data, recipe, n) for n in (1, tries))
            kind = improve.KINDS.get(target)
            name = improve.label(state, data, kind) if kind else _item_name(data, recipe.output)
            name = name[:1].upper() + name[1:]
            if most > cost:
                first = f"{format_cp(cost)}, " if cost else ""  # Short: a phone cuts off a longer row.
                return f"{name} ({first}up to {format_cp(most)} in all)"
            return f"{name} ({format_cp(cost)} for materials)" if cost else name
        case "person":
            return next(n.name for n in state.npcs if n.id == target)
        case "thread":
            return next(h.shown for h in state.hooks if str(h.id) == target)
    index, _, healer = target.partition(":")
    price = format_cp(tools.healer_price(state, data, healer))
    who = healer.replace("_", " ")
    return f"{_injury_name(state, data, state.injuries[int(index)])}: a {who}, {price}"


def _gathers(state: GameState, data: GameData) -> bool:
    try:
        professions.gathering_for(state, data)
    except Rejected:
        return False
    return True


def _off(state: GameState, data: GameData, pick: str, span_: Span) -> str:
    """Why a pick with no target is closed, in words for the card."""
    match pick:
        case "train":
            return "Nothing to train: every skill is at its cap."
        case "trade":
            if state.profession is None:
                return "You have no profession yet."
            return f"{state.profession.capitalize()}: you have no materials, and can't pay for any."
        case "person":
            return "Nobody you know is here to spend it with."
        case "thread":
            return "No thread is open to follow."
    if not state.injuries:
        return "You have no Injury."
    needed = data.rewards.healer_cure.days
    if span_.days < needed:
        return f"Healing takes {needed} days; your week would be too short."
    prices = []
    for healer in HEALERS:
        try:
            prices.append(tools.healer_price(state, data, healer))
        except Rejected:
            continue
    if not prices:
        return "No healer can be had here."
    return f"You are {format_cp(min(prices) - _funds(state, data, span_.days))} short."


def _gives(state: GameState, data: GameData, pick: str, span_: Span) -> str:
    days, cut = span_.days, span_.cut_by is not None
    rules = _rules(data)
    spelt = "Seven days" if days == 7 else f"{days} day{'s' if days > 1 else ''}"
    match pick:
        case "train":
            return f"{spelt} of practice toward its next rank."
        case "work":
            return f"{format_cp(_pay(state, data, days))}, with no roll."
        case "trade":
            tries = _trade_tries(data, cut)
            one, two = (
                ("gather", "gathers")
                if _gathers(state, data)
                else ("try at one recipe", "tries at one recipe")
            )
            buys = "" if _gathers(state, data) else " You buy the common materials you lack."
            if tries > 1 and buys:
                buys += " The price is for one try, then the most for both. If your coin runs short, you stop"
                buys += " after one."
            return f"{f'One {one}' if tries == 1 else f'Two {two}'}, rolled and paid as today.{buys}"
        case "person":
            less = "as after a small kindness." if cut else "as much as if you had done them a real favour."
            return f"They trust you more, {less}"
        case "thread":
            return (
                "One roll. If it goes well you learn something true, and your next roll on it gets "
                f"{adds(rules.lead_bonus)}."
            )
    return f"The healer's cure, at today's price. It takes {data.rewards.healer_cure.days} of the days."


# The warnings: each deadline the player can see that the week would miss.


def _clock_warnings(state: GameState, data: GameData, days: int) -> tuple[list[str], bool]:
    """Clocks that would fill: a line for each the page shows, and whether one it does not show would."""
    named, hidden = [], False
    before, after = counted_days(state.day), counted_days(state.day + days)
    for clock in data.clocks:
        value = start = clock_value(state, data, clock.id)
        for season in range(before // SEASON_DAYS + 1, after // SEASON_DAYS + 1):
            value += season_step(state, clock.id, season * SEASON_DAYS)[0]
        if not start < clock.segments <= value:
            continue
        if start > clock.start:  # The page's own rule for showing a clock.
            named.append(f"{clock.name} would fill during this week.")
        else:
            hidden = True
    return named, hidden


def _hook_warning(state: GameState, data: GameData, hook: Hook) -> str:
    date = day_and_month(hook.deadline_day)
    god = next((g.name for g in data.gods if g.id == hook.petition_god), "")
    if hook.bounty:
        name = next((b.name for b in data.bounties if b.id == hook.bounty), hook.description)
        return f"{name} is due by {date}. It would fail while you are here."
    if hook.promise:
        return f"You promised {hook.who} to {hook.promise}, by {date}. You would miss it."
    if hook.atones:
        return f"{hook.description}, by {date}. You would miss it."
    if hook.petition_god:
        return f"{god} waits until {date}: {hook.description}. You would miss it."
    text = hook.shown or "Something you agreed to"
    return f"{text.rstrip('.')}. It closes after {date}; you would miss it."


def warnings(state: GameState, data: GameData, days: int) -> list[str]:
    """What the player can already see would run out in these days, and one plain line for anything else."""
    end = state.day + days  # A deadline before this day is missed.
    out = [
        f"{job.name} is due by {day_and_month(job.deadline_day)}. It would fail while you are here."
        for job in state.jobs
        if job.deadline_day < end and jobs.needs(job)  # A finished one waits to be paid (D-266).
    ]
    out += [
        _hook_warning(state, data, h)
        for h in state.hooks
        if not (h.resolved or h.job or h.grudge is not None) and h.deadline_day and h.deadline_day < end
    ]
    for oath_id, made in state.offered_on.items():
        lapses = made + data.rewards.oath.offer_days
        oath = next((o for o in data.oaths if o.id == oath_id), None)
        if oath is not None and lapses < end:
            god = next(g.name for g in data.gods if g.id == oath.god)
            out.append(f"{god}'s offer of the {oath.name} lapses after {day_and_month(lapses)}.")
    held, side = state.companion, companion.beside(state)
    if side is not None and held is not None and held.search_until is not None and held.search_until < end:
        returns = side.person is None and any(t.returns for t in companion.tricks_of(state, data))
        if not returns:  # A beast that finds its way back is never lost.
            until = day_and_month(held.search_until)
            out.append(f"{side.name} can be found until {until}. You would be too late.")
    named, hidden = _clock_warnings(state, data, days)
    out += named
    for _, beat in arcs.due_beats(state, data):
        left = arcs.days_left(state, beat)
        hidden = hidden or (left is not None and left < days)
    return [*out, HIDDEN] if hidden else out


def _warns(state: GameState, data: GameData, span_: Span) -> list[str]:
    cut = []
    if span_.cut_by is not None:
        s = "s" if span_.days > 1 else ""
        cut = [
            f"{grudges.shown(span_.cut_by)} is looking for you: your week would end after "
            f"{span_.days} day{s}."
        ]
    return cut + warnings(state, data, span_.days)


# The card.


def _cost_line(state: GameState, data: GameData, span_: Span) -> str:
    bed = _bed(state, data, span_.days)
    length = "for the week" if span_.cut_by is None else f"for the {span_.days} days"
    cost = f"{format_cp(bed)} {length}" if bed else "nothing, you are home"
    must = ", so one of the two must be Work for pay" if state.purse_cp < bed else ""
    return f"Bed and board: {cost}. You have {format_cp(state.purse_cp)}{must}."


def _stirred(state: GameState) -> list[int]:
    """The turns in which something happened that a scene may still be about (MF11.S17): a thread, a job or a
    bounty opened, even one that has closed since, a written story moved, parted or ended, a fight ended."""
    runs = [r for r in (state.story, state.story_apart) if r is not None]
    return [
        *(h.turn for h in _story_threads(state)),
        *(t for r in runs for t in (r.moved, r.apart) if t is not None),
        *(p.turn for p in state.stories.values() if p.result != "refused"),
        *([state.fought] if state.fought is not None else []),
    ]


def in_the_middle(state: GameState, data: GameData, turn: int) -> bool:
    """Whether the scene is in the middle of something, so the page does not hold out a week (D-242, D-263).

    It always is in danger, while a written story asks or ends, and while a thread or a story step is due and
    has not been left to rest. Else the narrator's word that the scene ended calmly settles it: only they can
    see who waits for an answer, or that the character has walked out of the town. Without that word the
    scene must have been quiet for `SCENE_TURNS` turns."""
    if quiet.danger(state) or state.story_offer is not None:
        return True
    if state.story_closing is not None:  # The next scene tells how a written story ends (MF11.S5a).
        return True
    due = wayback.way_back(state, data)
    if due is not None and not due.id.startswith("clock:"):  # A clock runs for weeks, not for a scene.
        return True
    told = state.moment
    if told is not None and told.calm and told.turn == turn - 1:
        return False
    return any(turn - 1 - t <= SCENE_TURNS for t in _stirred(state))


def offer(state: GameState, data: GameData, turn: int) -> dict[str, Any] | None:
    """The card the page holds out unasked, or None while no week is open or the scene is busy. A player who
    asks for a week still gets one (`card`, `spend`)."""
    return None if in_the_middle(state, data, turn) else card(state, data, turn)


def card(state: GameState, data: GameData, turn: int) -> dict[str, Any] | None:
    """The card's data, or None while no week is open. It changes nothing."""
    if refusal(state, data, turn):
        return None
    town = _town_name(data, jobs.town_of(state, data) or "")
    span_ = span(state, data)
    funds = _funds(state, data, span_.days)
    picks = []
    for pick, name in PICKS.items():
        ids = _targets(state, data, pick, span_.days, funds)
        plain = pick == "work" or (pick == "trade" and _gathers(state, data) and not ids)
        off = "" if plain or ids else _off(state, data, pick, span_)
        targets = [{"id": t, "name": _target_name(state, data, pick, t, span_.days)} for t in ids]
        picks.append(
            {
                "id": pick,
                "name": name,
                "gives": "" if off else _gives(state, data, pick, span_),
                "off": off,
                "ask": _ASK[pick] if targets else "",
                "targets": targets or None,
            }
        )
    return {
        "label": f"Spend a week in {town}",
        "hint": "two things of your choice",
        "title": f"A week in {town}",
        "cost": _cost_line(state, data, span_),
        "warns": _warns(state, data, span_),
        "picks": picks,
    }


# The commit.


def _choice(state: GameState, data: GameData, text: str, days: int) -> Choice:
    pick, _, target = text.strip().partition(" ")
    pick, target = pick.lower(), target.strip()
    if pick not in PICKS:
        raise Rejected(f"a week's picks are {', '.join(PICKS)}; {pick} is none of them")
    if pick == "work":
        if target:
            raise Rejected("work takes nothing after it")
        rifts.no_rest(state, "work")
        return Choice("work")
    if not target and not (pick == "trade" and _gathers(state, data)):
        found = _targets(state, data, pick, days, None)
        if len(found) > 1:
            raise Rejected(f"say which for {pick}: {', '.join(found)}")
        if not found:
            raise Rejected(_off(state, data, pick, span(state, data)))
        target = found[0]
    return _CHECKS[pick](state, data, target, days, None)


def plan(state: GameState, data: GameData, turn: int, text: str) -> Plan:
    """The week these words ask for, checked whole, or the refusal. It changes nothing."""
    if reason := refusal(state, data, turn):
        raise Rejected(reason)
    parts = [p for p in text.split(";") if p.strip()]
    if len(parts) != 2:
        raise Rejected("a week is two things, such as: train lore; work")
    span_ = span(state, data)
    choices = tuple(_choice(state, data, p, span_.days) for p in parts)
    if choices[0].pick == choices[1].pick:
        raise Rejected("the two things of a week are different ones")
    works = any(c.pick == "work" for c in choices)
    pay = _pay(state, data, span_.days) if works else 0
    bed = _bed(state, data, span_.days)
    total = state.purse_cp + pay - bed - sum(c.cost for c in choices)
    if total < 0:
        must = "; Work for pay must be one of the two" if state.purse_cp < bed and not works else ""
        raise Rejected(f"you would be {format_cp(-total)} short for this week{must}")
    town = jobs.town_of(state, data)
    assert town is not None  # `refusal` checked it.
    warns = tuple(_warns(state, data, span_))
    return Plan(town, _town_name(data, town), span_, choices, bed, pay, warns)


def _coin(sim: Simulation, delta: int, reason: str) -> None:
    if delta:
        sim.emit("currency_changed", {"delta_cp": delta, "reason": reason})


def _trade(sim: Simulation, choice: Choice, tries: int, reason: str) -> str:
    """The trade's tries, each rolled and paid; what is lacking is bought for each, and the next
    is skipped once neither the pack nor the purse can supply it."""
    state, data, done = sim.state, sim.rules.data, []
    for _ in range(tries):
        try:
            if choice.target:
                recipe, trade = professions.recipe_for(state, data, choice.target, state.purse_cp)
                result = tools.craft_once(sim, recipe, trade, reason)
                bought = f"bought {result['bought']}, and " if "bought" in result else ""
                made = f"made {_item_name(data, result['made'])}" if result["made"] else "a failed try"
                made = f"improved your {result['called']}" if "called" in result else made
                done.append(bought + made)
            else:
                gathering, trade = professions.gathering_for(state, data)
                found = tools.gather_once(sim, gathering, trade, reason)["found"]
                done.append(f"found {', '.join(_item_name(data, i) for i in found) or 'nothing'}")
        except Rejected:
            break
    return f"Worked at the trade: {'; '.join(done)}."


def _follow(sim: Simulation, choice: Choice) -> str:
    """One Routine check on the best stat, with no skill and no home bonus. Any result but a failure is a
    lead."""
    state = sim.state
    hook = next(h for h in state.hooks if str(h.id) == choice.target)
    args = tools.RequestCheck(
        stat=cast(Stat, max(STATS, key=lambda s: state.stats[s])),  # A tie takes the sheet's order.
        difficulty=Difficulty.ROUTINE,
        challenge_tier=max(1, state.tier),
        stakes=f"following up: {hook.shown}",
    )
    found = tools.roll_check(sim, args)["outcome"] != Outcome.FAILURE.value
    if found:
        sim.emit("lead_found", {"hook_id": hook.id})
    result = "a lead: tell one true new thing about it" if found else "nothing came of it"
    return f"Followed up hook {hook.id} ({hook.shown}): {result}."


def _train(sim: Simulation, choice: Choice, days: int, reason: str) -> str:
    skill, teacher = _split_teacher(choice.target)
    name = _skill_name(sim.state, sim.rules.data, skill)
    rank = tools.training_gain(sim.state, sim.rules.data, skill, days)[0]
    then, _ = tools.train_skill(sim, skill, days, reason)
    with_ = next((f" with {n.name}" for n in sim.state.npcs if n.id == teacher), "")
    up = f"; now rank {then}" if then > rank else ""
    return f"Trained {name}{with_} for {days} day{'s' if days > 1 else ''}{up}."


def _spend_time(sim: Simulation, choice: Choice, plan_: Plan, start: int) -> str:
    person = next(n for n in sim.state.npcs if n.id == choice.target)
    if plan_.span.cut_by is None:
        kind = "help"
        text = f"You spent the week of {day_and_month(start)} with them in {plan_.town_name}."
    else:
        kind = "kindness"
        text = f"You spent a few days with them in {plan_.town_name}, from {day_and_month(start)}."
    trust.remember(sim, person, kind, text)
    return f"Spent the time with {person.name}."


def _heal(sim: Simulation, choice: Choice, reason: str) -> str:
    index, _, healer = choice.target.partition(":")
    injury = _injury_name(sim.state, sim.rules.data, sim.state.injuries[int(index)])
    args = tools.CureInjury.model_validate({"injury": int(index), "healer": healer, "reason": reason})
    tools.finish_cure(sim, args, healer, choice.cost)
    return f"A {healer.replace('_', ' ')} cured the Injury ({injury})."


def _reward(sim: Simulation, reason: str) -> None:
    state, data = sim.state, sim.rules.data
    kind = _rules(data).xp
    amount = scaled_xp(data.rewards.xp[kind], state, data)
    if sim.xp_this_turn + amount <= xp_cap(state, data):
        sim.xp_this_turn += amount
        gain_xp(sim, amount, kind, reason)


def spend(sim: Simulation, text: str) -> None:
    """Take the week: everything is checked first, so a refusal changes nothing."""
    state, data = sim.state, sim.rules.data
    wanted = plan(state, data, sim.turn, text)
    days, cut = wanted.span.days, wanted.span.cut_by
    start, reason = state.day, f"a week in {wanted.town_name}"
    by_pick = {c.pick: c for c in wanted.choices}
    _coin(sim, -wanted.bed, "a week's bed and board")
    for choice in wanted.choices:
        if choice.pick == "train" and choice.cost:
            teacher = _train_args(state, choice.target, days).teacher
            _coin(sim, -choice.cost, f"{days} days with {teacher}")
        elif choice.pick == "heal":
            tools.pay_healer(sim, choice.target.partition(":")[2], choice.cost)
    _coin(sim, wanted.pay, "a week's work")
    lines = {}
    if wanted.pay:
        lines["work"] = f"Worked for pay: {format_cp(wanted.pay)}."
    if "trade" in by_pick:
        tries = _trade_tries(data, cut=cut is not None)
        lines["trade"] = _trade(sim, by_pick["trade"], tries, reason)
    if "thread" in by_pick:
        lines["thread"] = _follow(sim, by_pick["thread"])
    # The days pass once, the last of them a full rest, so the week ends on the morning of its last date.
    tools.days_in_bed(sim, days, reason)
    if "train" in by_pick:
        lines["train"] = _train(sim, by_pick["train"], days, reason)
    if "person" in by_pick:
        lines["person"] = _spend_time(sim, by_pick["person"], wanted, start)
    if "heal" in by_pick:
        lines["heal"] = _heal(sim, by_pick["heal"], reason)
    _reward(sim, reason)
    carrying = rested(sim)  # Last, so it never offers what the week taught (MP.S3).
    own.rested(sim)
    bed = f"Bed and board cost {format_cp(wanted.bed)}." if wanted.bed else "Slept at home."
    told = [lines[c.pick] for c in wanted.choices] + [bed]
    if cut is not None:
        told.append(f"It ended early: {cut} has found the character.")
    told += carrying.values()
    person = by_pick.get("person")
    sim.emit(
        "week_spent",
        {
            "turn": sim.turn,
            "day": start,
            "town": wanted.town,
            "days": days,
            "picks": [f"{c.pick} {c.target}".strip() for c in wanted.choices],
            "cut_by": cut,
            "npc": person.target if person else None,
            "lines": told,
        },
    )


def begin_line(state: GameState, data: GameData) -> str:
    """What the narrator is told after a week, as `session begin` takes it."""
    assert state.week is not None
    return f"[I spend a week in {_town_name(data, state.week.town)}. Narrate it and what it brought.]"


def lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """The week the narrator tells this turn, when it is that turn."""
    week = state.week
    if week is None or week.turn != turn:
        return []
    return [
        f"Week: the character spent {week.days} day{'s' if week.days > 1 else ''} in "
        f"{_town_name(data, week.town)}, settled and paid by the game: a moment from each thing done, then "
        f"what the week changed, ending on something to act on. Add nothing it did not bring. "
        f"{' '.join(week.lines)}"
    ]
