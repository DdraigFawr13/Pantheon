"""Oaths as earned gifts (D-059, docs/specs/oaths.md). A god notices a witnessed deed and offers its Oath;
only the player swears or refuses. Gifts are derived from the Oath's level, never stored."""

from __future__ import annotations

from typing import Any

from pantheon.engine import bestiary
from pantheon.engine.checks import Outcome, resolve_check
from pantheon.engine.hooks import add_engine_hook
from pantheon.engine.state import GameState, Hook
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.schemas import OATH_LEVELS, GameData, Gift, God, Oath, OathLevel, PetitionTemplate

BOON_CHOICES = ("weapon", "shield")
_BOON_SLOT = {"weapon": "weapon", "shield": "armour"}


def god_of(data: GameData, god_id: str) -> God:
    return next(g for g in data.gods if g.id == god_id)


def oath_of(data: GameData, oath_id: str) -> Oath | None:
    return next((o for o in data.oaths if o.id == oath_id), None)


def gods_of_entity(data: GameData, entity: str) -> list[str]:
    """The gods a Standing entity speaks for: the god itself, or every god listing the faction (A9)."""
    if entity in data.god_ids():
        return [entity]
    return [g.id for g in data.gods if entity in g.factions]


def open_offer(state: GameState) -> str | None:
    return next(iter(state.offered_on), None)


def can_notice(state: GameState, data: GameData, god_id: str) -> bool:
    """Whether a qualifying deed this turn makes the god offer its Oath (Build rules, Notice and offers)."""
    terms = data.rewards.oath
    sworn_gods = {o.god for o in data.oaths if o.id in state.oaths}
    refused = state.refused_on.get(god_id)
    return (
        state.standing.get(god_id, 0) >= terms.notice_standing
        and len(state.oaths) < terms.max_oaths
        and not state.offered_on
        and god_id not in sworn_gods
        and (refused is None or state.day - refused >= terms.refusal_days)
    )


def after_standing_gain(sim: Simulation, entity: str, kind: str, direction: str, witness: str) -> None:
    """A witnessed notable or grave gain: a faction's gods gain a little (A9), then a god may notice."""
    if direction != "+" or kind not in ("notable", "grave") or witness == "none":
        return
    data, state = sim.rules.data, sim.state
    gods = gods_of_entity(data, entity)
    if entity not in data.god_ids():
        slight = data.rewards.standing["slight"]
        people = next((f.name for f in data.factions if f.id == entity), entity).removeprefix("The ")
        for god_id in gods:
            change_standing(sim, god_id, slight, f"a deed for the {people}")
    ready = [g for g in gods if can_notice(state, data, g)]
    if ready:  # One offer at most: the higher Standing, then the first id (Notice ties).
        notice(sim, min(ready, key=lambda g: (-state.standing.get(g, 0), g)))


def notice(sim: Simulation, god_id: str) -> None:
    data, state = sim.rules.data, sim.state
    god = god_of(data, god_id)
    if god_id not in state.noticed:
        sim.emit("god_noticed", {"god": god_id, "day": state.day})
    sim.emit("oath_offered", {"god": god_id, "oath": god.first_oath, "day": state.day})


def swear(sim: Simulation, oath_id: str, choice: str | None = None) -> dict[str, Any]:
    """The player swears an offered Oath. Held Line asks weapon or shield for Kaul's forged boon."""
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, oath_id)
    if oath is None or oath_id not in state.offered_on:
        offered = ", ".join(state.offered_on) or "none"
        raise Rejected(f"no god offers {oath_id}; open offers: {offered}")
    if state.fight is not None:
        raise Rejected("an Oath cannot be sworn in a fight; end it first")
    boon = next((g for g in oath.gifts.sworn if g.kind == "item"), None)
    if boon is not None and choice not in BOON_CHOICES:
        raise Rejected(f"swearing the {oath.name} needs a choice: weapon or shield")
    if boon is None and choice is not None:
        raise Rejected(f"the {oath.name} takes no choice")
    first = not state.oaths
    if state.unwritten:  # Swearing ends the Unwritten path: the Ledger opens at the Renown step (D-119).
        sim.emit("awakened", {"level": max(1, state.renown), "from_renown": state.renown})
    payload: dict[str, Any] = {
        "oath": oath.id,
        "god": oath.god,
        "oath_level": "sworn",
        "main": state.main_oath is None,
    }
    if boon is not None:
        payload["choice"] = choice
    sim.emit("oath_sworn", payload)
    for gift in oath.gifts.sworn:
        sim.emit("gift_gained", {"oath": oath.id, "gift": gift.id})
    if boon is not None and choice is not None:
        item = str(boon.params["weapon" if choice == "weapon" else "shield"])
        sim.emit("item_changed", {"item": item, "quantity": 1, "reason": f"Kaul's forged boon ({oath.name})"})
        sim.emit("item_equipped", {"slot": _BOON_SLOT[choice], "item": item})
    if first:
        _rival_hook(sim, oath.god)
    return {"sworn": oath.id, "main": payload["main"]}


def _rival_hook(sim: Simulation, sworn_god: str) -> None:
    data = sim.rules.data
    others = sorted(g.id for g in data.gods if g.id != sworn_god)
    rival = god_of(data, others[sim.rng.roll("rival", len(others)) - 1])
    sim.emit("rival_chosen", {"god": rival.id, "reason": "first Oath sworn"})
    add_engine_hook(
        sim,
        f"A rival who survived the fall has caught {rival.name}'s eye",
        "when the player next deals with Rifters or that god's people",
        "first Oath sworn",
    )


def refuse(sim: Simulation, oath_id: str, reason: str = "refused") -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, oath_id)
    if oath is None or oath_id not in state.offered_on:
        raise Rejected(f"no god offers {oath_id}")
    sim.emit("oath_refused", {"oath": oath.id, "god": oath.god, "reason": reason})
    return {"refused": oath.id}


def lapse_offers(sim: Simulation) -> None:
    """An offer left unanswered past its days lapses (A6), like a refusal."""
    days = sim.rules.data.rewards.oath.offer_days
    for oath_id, day in list(sim.state.offered_on.items()):
        if sim.state.day > day + days:
            refuse(sim, oath_id, "left unanswered")


def breach(sim: Simulation, oath_id: str, by: str, reason: str) -> int:
    """A broken Burden: gifts suspended, Standing with the god down, and an atonement petition (D-059 (6))."""
    data = sim.rules.data
    oath = oath_of(data, oath_id)
    assert oath is not None
    terms = data.rewards.oath
    god = god_of(data, oath.god)
    sim.emit("oath_breached", {"oath": oath.id, "god": god.id, "by": by})
    change_standing(sim, god.id, -terms.breach_standing, reason)
    return add_engine_hook(
        sim,
        f"Atone to {god.name} for the {oath.name}",
        f"a task {god.name} sets, before the deadline",
        f"breach of the {oath.name}",
        petition_god=god.id,
        atones=oath.id,
        deadline_day=sim.state.day + terms.atonement_days,
    )


def gifts_of(state: GameState, data: GameData) -> list[tuple[Oath, Gift]]:
    """Active gifts: every sworn, unbreached Oath's gifts up to its level (Second-pass rules)."""
    active = []
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        if oath is None or oath_id in state.breached:
            continue
        level = state.oath_levels.get(oath_id, "sworn")
        for step in OATH_LEVELS[: OATH_LEVELS.index(level) + 1]:
            active += [(oath, g) for g in oath.gifts.at(step)]
    return active


def reached_gifts(state: GameState, data: GameData, oath: Oath) -> list[Gift]:
    """The gifts of an Oath up to the level reached, whether or not suspended: what the Journal lists."""
    level = state.oath_levels.get(oath.id, "sworn")
    return [g for step in OATH_LEVELS[: OATH_LEVELS.index(level) + 1] for g in oath.gifts.at(step)]


def oath_view(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The sworn Oaths as the narrator sees them: level, gifts reached, Burden, and any Breach."""
    view = []
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        if oath is None:
            continue
        view.append(
            {
                "oath": oath.name,
                "god": god_of(data, oath.god).name,
                "level": state.oath_levels.get(oath_id, "sworn"),
                "main": oath_id == state.main_oath,
                "gifts": [g.text for g in reached_gifts(state, data, oath)],
                "burden": oath.burden,
                **({"breached": "gifts suspended until atoned"} if oath_id in state.breached else {}),
            }
        )
    return view


def strongest(state: GameState, data: GameData, kind: str, param: str) -> int:
    """The largest value of a gift parameter among the active gifts of a kind. A later level's gift
    replaces the earlier one's number (twice a day, not three times), so values never add (D-059)."""
    return max((int(g.params[param]) for _, g in gifts_of(state, data) if g.kind == kind), default=0)


def has_gift(state: GameState, data: GameData, kind: str) -> Gift | None:
    return next((g for _, g in gifts_of(state, data) if g.kind == kind), None)


def rerolls_left(state: GameState, data: GameData) -> int:
    """Fair Wager rerolls left today: the active `reroll` gift's count less those used (D-059)."""
    count = strongest(state, data, "reroll", "count")
    return max(0, count - state.rerolls_on.get(state.day, 0))


def rerollable(sim: Simulation) -> str | None:
    """The check a reroll would replace now, or None: the last call rolled it, it failed by the dice, out of
    a fight, nothing rerolled this turn, and a reroll is left today (Build rules, Reroll)."""
    check_id = sim.last_check
    if check_id is None or sim.rerolled or sim.state.fight is not None:
        return None
    if check_id in sim.put_away:  # Its good roll was put away: this one stays failed (D-207).
        return None
    if sim.checks.get(check_id) is not Outcome.FAILURE or not rerolls_left(sim.state, sim.rules.data):
        return None
    return check_id


def reroll(sim: Simulation, check_id: str) -> dict[str, Any]:
    """Roll a failed check again on the `checks` stream against the same terms; the new outcome binds."""
    if rerollable(sim) != check_id:
        if not rerolls_left(sim.state, sim.rules.data):
            raise Rejected("no reroll is left today")
        raise Rejected(
            "a reroll needs a failed check, out of a fight, with nothing else done since it rolled "
            "and no reroll yet this turn"
        )
    result = resolve_check(sim.rng, sim.check_requests[check_id])
    if result.automatic:
        raise Rejected("the tier gap decided that check, so a reroll cannot change it")
    sim.checks[check_id] = result.outcome
    sim.rerolled = True
    sim.emit(
        "check_rerolled",
        {
            "check_id": check_id,
            "outcome": result.outcome.value,
            "roll": result.roll,
            "chance": result.chance,
            "modifier": result.modifier,
            "needed": result.needed,
            "complication": result.complication,
        },
    )
    words = settled_words(sim, check_id, result.outcome)
    return {
        "check_id": check_id,
        "outcome": result.outcome.value,
        "complication": result.complication,
        **({"summary": words} if words else {}),
    }


def settled_words(sim: Simulation, check_id: str, outcome: Outcome) -> str | None:
    """What a check's new outcome does for the study, search or vow it was rolled for, in words."""
    studied, searched = sim.studies.get(check_id), sim.search_check
    if studied:
        return bestiary.study(sim, *studied, outcome)
    if searched is not None and searched[0] == check_id:
        from pantheon.engine.companion import search_words  # It reads the calendar, which reads this module.

        return search_words(sim, outcome)
    if check_id in sim.vow_checks:
        from pantheon.engine.vows import roll_words  # It reads what a vow counts, which reads this module.

        return roll_words(sim, sim.vow_checks[check_id], outcome)
    return None


def boon_growth(state: GameState, data: GameData, item_id: str) -> int:
    """What Kaul's forged boon gains above its item data: each level's `step` past Sworn (D-059, S4).
    The Sworn gift names the items; the later `item` gifts carry only a step."""
    total = 0
    for _, gift in gifts_of(state, data):
        if gift.kind == "item" and "weapon" not in gift.params and item_id == _boon_item(state, data):
            total += int(gift.params.get("step", 0))
    return total


def _boon_item(state: GameState, data: GameData) -> str | None:
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        boon = next((g for g in oath.gifts.sworn if g.kind == "item"), None) if oath else None
        if boon is not None and state.boon_choice in BOON_CHOICES:
            return str(boon.params[state.boon_choice])
    return None


def next_level(state: GameState) -> OathLevel | None:
    """The level the main Oath would rise to next, or None at Chosen or with no main Oath."""
    if state.main_oath is None:
        return None
    index = OATH_LEVELS.index(state.oath_levels.get(state.main_oath, "sworn"))
    return OATH_LEVELS[index + 1] if index + 1 < len(OATH_LEVELS) else None


def check_rising(sim: Simulation, god_id: str) -> Oath:
    """The god's main Oath can still rise now: held by that god, unbreached, below Chosen."""
    state, data = sim.state, sim.rules.data
    oath = oath_of(data, state.main_oath or "")
    if oath is None or oath.god != god_id:
        raise Rejected(f"only the main Oath rises, and {god_id} does not hold it")
    if oath.id in state.breached:
        raise Rejected(f"the {oath.name} is breached; atone first")
    if next_level(state) is None:
        raise Rejected(f"the {oath.name} is already Chosen")
    return oath


def check_request(sim: Simulation, god_id: str, request: str) -> Oath:
    """Validate a favour or trial petition to a god (Build rules, Levels (S4)); return the main Oath."""
    state, data = sim.state, sim.rules.data
    terms = data.rewards.oath
    oath = check_rising(sim, god_id)
    wanted = "favoured" if request == "favour" else "chosen"
    if next_level(state) != wanted:
        level = state.oath_levels.get(oath.id, "sworn")
        raise Rejected(f"a {request} petition raises a main Oath to {wanted}; the {oath.name} is {level}")
    standing = state.standing.get(god_id, 0)
    if request == "favour":
        if standing < terms.favoured_standing:
            raise Rejected(f"favour needs Standing {terms.favoured_standing} with {god_id} (now {standing})")
        sworn = state.sworn_day.get(oath.id, state.day)
        if state.day - sworn < terms.favour_min_days:
            raise Rejected(
                f"favour needs {terms.favour_min_days} days sworn (day {sworn + terms.favour_min_days})"
            )
        if god_id not in sim.witnessed_gains:
            raise Rejected(f"favour needs a witnessed notable or grave deed for {god_id} this turn")
    else:
        if standing < terms.chosen_standing:
            raise Rejected(f"a Trial needs Standing {terms.chosen_standing} with {god_id} (now {standing})")
        if state.tier < terms.chosen_min_tier:
            raise Rejected(f"a Trial needs Tier {terms.chosen_min_tier} (now Tier {state.tier})")
        if state.trial_after is not None and state.day < state.trial_after:
            raise Rejected(f"{god_id} hears another Trial from day {state.trial_after}")
    if any(h.oath_request and h.petition_god == god_id and not h.resolved for h in state.hooks):
        raise Rejected(f"a {request} petition to {god_id} is already open")
    return oath


def raise_level(sim: Simulation, oath_id: str) -> OathLevel:
    """The god grants it: the main Oath rises one level, and that level's gifts are recorded."""
    data = sim.rules.data
    oath = oath_of(data, oath_id)
    level = next_level(sim.state)
    assert oath is not None and level is not None and oath_id == sim.state.main_oath
    sim.emit("oath_level_raised", {"oath": oath.id, "oath_level": level, "god": oath.god})
    for gift in oath.gifts.at(level):
        payload: dict[str, Any] = {"oath": oath.id, "gift": gift.id}
        boon = _boon_item(sim.state, data)
        if gift.kind == "item" and boon is not None:  # The boon grows: the Ledger names it and its bonus.
            item = data.item_of(boon)
            assert item is not None
            payload |= {"item": boon, "bonus": (item.attack_bonus or item.block_percent)}
            payload["bonus"] += boon_growth(sim.state, data, boon)
        sim.emit("gift_gained", payload)
    return level


# Burden tests and breaking options (Oath S5, docs/specs/oaths.md J5).


def open_test(state: GameState, oath_id: str) -> int | None:
    """The id of the Oath's open Burden test hook, if any (one at a time)."""
    return next((h.id for h in state.hooks if h.burden_test == oath_id and not h.resolved), None)


def test_due_day(state: GameState, data: GameData, oath_id: str) -> int:
    """When the god next tests the Oath: test_first_days after swearing, then test_every_days after the last
    test arrived. Derived from the day sworn and the last test's day, so old saves need no event."""
    terms = data.rewards.oath
    if oath_id in state.tested_on:
        return state.tested_on[oath_id] + terms.test_every_days
    return state.sworn_day.get(oath_id, 0) + terms.test_first_days


def schedule_tests(sim: Simulation) -> None:
    """Time passing brings each god's test of its Oath when due: one open test per Oath, none while the
    Oath is breached (its due day waits). The situation is drawn from the Oath's `tests`."""
    state, data = sim.state, sim.rules.data
    for oath_id in list(state.oaths):
        oath = oath_of(data, oath_id)
        if oath is None or not oath.tests or oath_id in state.breached or open_test(state, oath_id):
            continue
        if state.day < test_due_day(state, data, oath_id):
            continue
        situation = oath.tests[sim.rng.roll("world", len(oath.tests)) - 1]
        god = god_of(data, oath.god)
        add_engine_hook(
            sim,
            f"{god.name} tests your {oath.name}: {situation}",
            "when the story can put it to the character; record it with test_burden, kept or broken",
            f"{god.name}'s test of the {oath.name}",
            burden_test=oath.id,
            deadline_day=state.day + data.rewards.oath.test_days,
        )


def lapse_tests(sim: Simulation) -> None:
    """A test hook left unanswered past its deadline closes with no penalty."""
    for hook in sim.state.hooks:
        if hook.burden_test and not hook.resolved and sim.state.day > hook.deadline_day:
            sim.emit("hook_closed", {"hook_id": hook.id, "reason": "left unanswered"})


def close_test(sim: Simulation, oath_id: str) -> None:
    """`test_burden` answers the Oath's open test, kept or broken."""
    hook_id = open_test(sim.state, oath_id)
    if hook_id is not None:
        sim.emit("hook_closed", {"hook_id": hook_id, "reason": "tested"})


def breakable(state: GameState, data: GameData, oath_id: str) -> Oath:
    """An Oath a suggested action may break: sworn and not already breached."""
    oath = oath_of(data, oath_id)
    if oath is None or oath_id not in state.oaths:
        raise Rejected(f"breaks names {oath_id!r}, which is not a sworn Oath")
    if oath_id in state.breached:
        raise Rejected(f"the {oath.name} is already breached")
    return oath


def breaking_price(data: GameData, oath_id: str) -> str:
    """What picking a breaking action costs, as the player sees it before choosing (J5)."""
    oath = oath_of(data, oath_id)
    assert oath is not None
    god = god_of(data, oath.god)
    return (
        f"Breaks the {oath.name}: gifts suspended, Standing with {god.name} "
        f"-{data.rewards.oath.breach_standing}"
    )


def apply_breaking_choice(sim: Simulation, oath_id: str) -> int:
    """The player picked an action that breaks a sworn Oath: the choice is the Breach, whatever any check
    then rolls. Returns the atonement hook's id."""
    oath = breakable(sim.state, sim.rules.data, oath_id)
    return breach(sim, oath.id, "choice", f"chose to break the {oath.name}")


def _small_petitions(state: GameState, god_id: str) -> list[Hook]:
    return [h for h in state.hooks if h.petition_god == god_id and not h.oath_hook]


def petition_wait(state: GameState, data: GameData, god_id: str) -> int:
    """Days before a god may send its next small petition: `gap_days` after the last closed (M3.5 item 4)."""
    closed = [h.closed_day for h in _small_petitions(state, god_id) if h.closed_day is not None]
    if not closed:
        return 0
    return max(0, max(closed) + data.rewards.petition.gap_days - state.day)


def petition_templates(state: GameState, data: GameData, god_id: str) -> list[PetitionTemplate]:
    """The god's templates not yet sent; once all have been sent, all are open again."""
    mine = [t for t in data.petitions if t.god == god_id]
    sent = {h.petition_template for h in _small_petitions(state, god_id)}
    fresh = [t for t in mine if t.id not in sent]
    return fresh or mine


def petition_due(state: GameState, data: GameData, god_id: str) -> bool:
    """A sworn god with templates, no open small petition and no wait left may send one now."""
    if not any(t.god == god_id for t in data.petitions):
        return False
    if any(not h.resolved for h in _small_petitions(state, god_id)):
        return False
    return petition_wait(state, data, god_id) == 0


# Oath clashes (M4.S5, spec branching.md D6, canon power_tiers.md "Oath conflict"): the narrator declares that
# two sworn Burdens cannot both be kept; the player keeps one and the other is breached. No third way.


def raise_clash(sim: Simulation, first: str, second: str, situation: str) -> list[str]:
    """Open a clash between two sworn, unbreached Oaths: outside fights, once a turn, one at a time."""
    state, data = sim.state, sim.rules.data
    if first == second:
        raise Rejected("a clash needs two different Oaths")
    for oath_id in (first, second):
        oath = oath_of(data, oath_id)
        if oath is None or oath_id not in state.oaths:
            raise Rejected(f"{oath_id!r} is not a sworn Oath")
        if oath_id in state.breached:
            raise Rejected(f"the {oath.name} is already breached, so it cannot clash")
    if state.fight is not None:
        raise Rejected("an Oath clash waits until the fight ends; in a fight, a move may carry `breaks`")
    if any(t == "oath_conflict_raised" for t, _ in sim.events):
        raise Rejected("an Oath clash can be raised only once a turn")
    if state.clash is not None:
        raise Rejected("an Oath clash is already open; the player answers it first")
    sim.emit("oath_conflict_raised", {"oaths": [first, second], "situation": situation})
    return [first, second]


def clash_choices(state: GameState, data: GameData) -> list[dict[str, str]]:
    """The open clash's two choices, each priced with the other Oath's Breach (the approved mock-up)."""
    if state.clash is None:
        return []
    from pantheon.engine.calendar import date_of, format_date

    due = format_date(date_of(state.day + data.rewards.oath.atonement_days))
    choices = []
    for kept_id in state.clash:
        other_id = next(o for o in state.clash if o != kept_id)
        kept, other = oath_of(data, kept_id), oath_of(data, other_id)
        assert kept is not None and other is not None
        god, other_god = god_of(data, kept.god), god_of(data, other.god)
        choices.append(
            {
                "id": kept_id,
                "label": f"Honour the {kept.name} ({god.name})",
                "rule": breaking_price(data, other_id),
                "terms": f"Then atone to {other_god.name} by {due}, or the {other.name} stays broken.",
            }
        )
    return choices


def settle_clash(sim: Simulation, kept_id: str) -> str:
    """The player keeps one Oath; the other goes through today's Breach. Returns the line for the narrator."""
    state, data = sim.state, sim.rules.data
    if state.clash is None:
        raise Rejected("no Oath clash is open")
    if kept_id not in state.clash:
        raise Rejected(f"the clash is between {' and '.join(state.clash)}; keep one of them")
    other_id = next(o for o in state.clash if o != kept_id)
    kept, other = oath_of(data, kept_id), oath_of(data, other_id)
    assert kept is not None and other is not None
    sim.emit("oath_conflict_resolved", {"kept": kept_id, "breached": other_id})
    breach(sim, other_id, "conflict", f"kept the {kept.name} over the {other.name}")
    return (
        f"[I honour the {kept.name} over the {other.name}. Narrate what keeping it costs, "
        f"and how {god_of(data, other.god).name} takes the Breach.]"
    )
