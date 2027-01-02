"""`pantheon` command line: `new` creates a timeline, `play` runs the game, `fork` branches from a turn."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from functools import cache, partial
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import ValidationError
from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel

from pantheon import memory
from pantheon.config import Config, ConfigError, load_config
from pantheon.engine import (
    adapted_talents,
    affinity,
    allies,
    ally_parts,
    answers,
    beasts,
    casting,
    companion,
    equipment,
    evolutions,
    foe_hp,
    gear,
    home,
    in_hand,
    jobs,
    lasting,
    legend_back,
    legend_rolls,
    offers,
    own,
    own_paths,
    pace,
    past,
    people_skill,
    people_trait,
    quiet,
    rare,
    rare_field,
    rare_foes,
    skill_growth,
    stories,
    talent_growth,
    talents,
    tasks,
    titles,
    trials,
    trust,
    vows,
    weapon_magic,
    weeks,
    whereabouts,
)
from pantheon.engine.branches import branch_of, branch_rule, choose_branch
from pantheon.engine.calendar import date_of, day_and_month, format_date
from pantheon.engine.checks import (
    Approach,
    CheckRequest,
    Difficulty,
    check_odds,
    resolve_check,
    risk_band,
    sum_words,
)
from pantheon.engine.combat import foresee, intent_label, last_breath_brings
from pantheon.engine.commands import (
    CharacterChoices,
    allocate_point,
    choose_attunement,
    choose_class,
    choose_profession,
    create_character,
    innate_affinity_options,
    second_affinity_options,
)
from pantheon.engine.danger import Danger
from pantheon.engine.due import mark_due
from pantheon.engine.grudges import shown as foe_name
from pantheon.engine.leftoff import dated
from pantheon.engine.legend_fights import swear_off
from pantheon.engine.loot import format_cp
from pantheon.engine.magic import DECLINE, choose_discovery
from pantheon.engine.oaths import (
    BOON_CHOICES,
    boon_growth,
    breaking_price,
    clash_choices,
    oath_of,
    reached_gifts,
    refuse,
    settle_clash,
    swear,
)
from pantheon.engine.own_talents import spend_early
from pantheon.engine.paths import choose_path, path_name, path_style
from pantheon.engine.preview import modifier, new_weave, preview_text
from pantheon.engine.progression import (
    can_decline,
    choose_evolution,
    evolution_options,
    first_pick,
    is_extra_pick,
    offer_missed_picks,
    open_offer,
    pick_skill,
)
from pantheon.engine.reveal import release
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import (
    STATS,
    Action,
    EventRecord,
    GameState,
    Injury,
    Shard,
)
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import (
    FightMove,
    equip_item,
    first_spell,
    own_stat,
    resolve_offer,
    skill_price,
    unequip_item,
    use_item,
)
from pantheon.engine.traits import known_skills, needs_attunement, trait_of
from pantheon.llm.client import LLMClient
from pantheon.memory import scenes
from pantheon.narrator import opening
from pantheon.narrator.assemble import history_window
from pantheon.narrator.loop import TurnOutcome, take_turn
from pantheon.narrator.notices import check_notice, reroll_notice, trial_result
from pantheon.storage.db import Database, SaveError, TurnRecord
from pantheon.storage.undo import take_back
from pantheon.ui.cli import (
    danger_cards,
    evolution_cards,
    foe_lines,
    growth_cards,
    improve_words,
    past_games,
    standing_text,
    story_cards,
    talent_growth_cards,
    task_page,
    tier_cards,
    unique_cards,
)
from pantheon.ui.cli.cards import adds, count, found_on, listed, plain
from pantheon.ui.cli.fight_cards import trick_lines
from pantheon.ui.cli.item_cards import CHARM_HELPS, coins
from pantheon.ui.cli.skill_cards import span
from pantheon.ui.cli.weave_cards import woven_lines
from pantheon.ui.cli.words import sheet_words
from pantheon.world.loader import World, load_world
from pantheon.world.lookup import names_of
from pantheon.world.schemas import OATH_LEVELS, GameData, Item

type Ask = Callable[[str], str]

_REFUSE_TERMS = "No class or level. You grow through shards, gear, allies and reputation."
_BAR_WIDTH = 10
_COMMANDS = "[dim]Commands: sheet · hooks · use/equip/unequip <item> · help · quit[/dim]"
_FIGHT_COMMANDS = "[dim]Commands: inspect 2 · sheet · hooks · help · quit[/dim]"
_BARE_COMMANDS = {
    "sheet": "/sheet",
    "hooks": "/hooks",
    "help": "/help",
    "?": "/help",
    "quit": "/quit",
    "trial": "/trial",
    "trial fight": "/trial fight",
    "trial leave": "/trial leave",
    "trial yield": "/trial yield",
}
_BARE_GEAR = re.compile(r"(use|equip|unequip)\s+\S+", re.I)
_BARE_FORESEE = re.compile(r"foresee\s+\S+", re.I)
_BARE_HOME = re.compile(
    r"home(\s+(buy|build\s+\S+|name\s+.+|sell(\s+yes)?|repair|part|welcome\s+(yes|no)))?", re.I
)
_PICK = rf"(?:{'|'.join(weeks.PICKS)})\b[^;]*"
_BARE_WEEK = re.compile(rf"week(\s+{_PICK};\s*{_PICK})?", re.I)
_BARE_INSPECT = re.compile(r"inspect(\s+\S+)?", re.I)
_HELP = (
    "Describe what you do in your own words; the scene shows how hard things are, and "
    "what you bring to a roll stands beside each idea. In a fight, type a move's number or your own.\n"
    "Commands: sheet (your character) · hooks (what may come back) · inspect 2 (a fight move, free)\n"
    "use <item> · equip <item> · unequip weapon|armour|charm (gear, no turn)\n"
    "home (your place, or one you could buy) · home buy · home name <words> · home build <room> · "
    "home repair · home sell · home part (your housemate moves out)\n"
    "week (what a week in this town could be spent on) · week <pick>; <pick> (spend it, such as "
    "week train lore; work)\n"
    "foresee f1 (Omens, in a fight, if your Oath gives it) · "
    "/companion part (or strike, cover, tend, back, combine, trait, trait-off in a fight) · "
    "/retire (end this story while you live) · "
    "/luck (a Saved Luck Talent, to use the kept roll on the next check) · "
    "/early (a Spend Early Talent, before a roll outside a fight) · "
    "/ready <ability> (after a full rest, a rarer ability to have ready) · "
    "/swear-off <thing or break> (a Swear It Off Talent) · "
    "/talent <look, a flaw or a skill> (a Talent that asks you) · "
    "/take-back (a Take It Back Talent, to undo the turn you just took) · "
    "/beast name <name>, trick <id>, wait or call · "
    "help (this) · quit (saves first). The Oath choices are numbers on the list."
)
_NO_LIST = "There is no list outside a fight; type what you do."
_GO_AHEAD = "Go ahead? (y/n) "
_INSPECT_OUTSIDE = "inspect works on fight moves; outside a fight your modifiers stand in the scene."
_SAVED = "Saved. `pantheon play` resumes here."
_RETIRED = "This story has ended. `pantheon play` asks whether to pick it up again."
_FIGHT_ENDS = {
    "victory": "no foe is left standing",
    "settled": "nobody is left who wants to fight",
    "trial": "you beat your foe",
    "fled": "you got away",
    "story": "it broke off",
    "reckoning": "you died",
    "death": "you died",
}
_DEAD = (
    "[bold]This character is dead.[/bold] `pantheon fork N` branches from an earlier turn; "
    "`pantheon play --fresh` starts a new game."
)


def _new(args: argparse.Namespace, console: Console) -> int:
    config = load_config(Path(args.config) if args.config else None)
    world = load_world(config.world_dir)
    if world.data is None:
        console.print("[red]world/data/ is missing; cannot start a game.[/red]")
        return 1
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        create_timeline(db, world, config, args.seed, console)
    return 0


def create_timeline(db: Database, world: World, config: Config, seed_arg: int, console: Console) -> str:
    assert world.data is not None
    seed = seed_arg or config.seed or secrets.randbelow(2**62) + 1
    rng = RngStreams.from_seed(seed)
    tid = db.create_timeline(seed=seed, rng_state=rng.state())  # No opening gods are drawn (D-059).
    console.print(f"New timeline [bold]{tid[:8]}[/bold] · seed {seed}")
    return tid


def _pick(ask: Ask, console: Console, title: str, options: list[tuple[str, str]]) -> str:
    """Show a numbered list and return the chosen id. Keeps asking until the answer is valid."""
    console.print(f"\n[bold]{title}[/bold]")
    for number, (_, label) in enumerate(options, 1):
        console.print(f"  {number}. {label}")
    ids = {option_id for option_id, _ in options}
    while True:
        answer = ask("> ").strip()
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1][0]
        if answer in ids:
            return answer
        console.print("Pick a number from the list.")


def _assign_stats(ask: Ask, console: Console, array: tuple[int, ...]) -> dict[str, int]:
    console.print(f"\n[bold]Assign your stats[/bold] ({', '.join(str(v) for v in array)})")
    console.print(f"Name the five stats from strongest to weakest: {', '.join(STATS)}.")
    console.print("First letters are enough, such as [bold]a p v i r[/bold]. Press Enter for that order.")
    while True:
        parts = (ask("> ").strip().lower() or "a p v i r").replace(",", " ").split()
        chosen = [next((s for s in STATS if s.startswith(p)), "") for p in parts]
        if sorted(chosen) == sorted(STATS):
            return dict(zip(chosen, array, strict=True))
        console.print("Use each of the five stats once.")


UNWRITTEN_WARNING = (
    "The harder road: no Ledger, no class and no level. "
    "You grow by Renown and cross into each tier by a deed."
)


AFFINITY_NOTE = (
    "Experimental rules with no class: a rite reads your affinities, and you grow by what wakes in you."
)


# The rites of the affinity rules, as both creation forms show them (D-194, D-217). The numbers are the
# table's (`affinity_rules.yaml`); a test holds them to it.
RITES = (
    (
        "usual",
        "The usual rite",
        "Two affinities wake. 1 time in 4 a third one wakes too. Your first starts at 18 to 30. Each other "
        "one starts at 10 to 17, but 1 time in 5 it is strong and starts at 25 to 30.",
    ),
    (
        "wild",
        "A wild rite",
        "Three affinities wake and the dice pick all three, the first from your people's common ones. Your "
        "first starts at 18 to 30. Each other one starts at 10 to 17, but 1 time in 5 it is strong and "
        "starts at 25 to 30.",
    ),
    (
        "twin",
        "A twin rite",
        "Two affinities wake and both are strong: each starts at 25 to 30. A third one never wakes at the "
        "start.",
    ),
)
RITES_HINT = (
    "An affinity at 25 or more is strong: it can learn Uncommon skills, not only Common ones. You pick one "
    "skill for each affinity that wakes. An ordinary character starts with at most three, a fated "
    "one with at most four."
)


# A fated start, as both creation forms show it (MF3.S1, D-206), and the rites' lines for the fated: two
# strong affinities and up to two weaker ones (D-221).
FATES = (
    ("ordinary", "Ordinary", "The usual start."),
    (
        "fated",
        "Fated",
        "A better start for this new character: two strong affinities, and up to two weaker ones. One "
        "time in 4, a Legendary Talent is among the three on offer. Nothing after the start gets easier.",
    ),
)
_FATED_STRONG = "Two strong affinities wake, each at 25 to 30."
FATED_RITES = {
    "usual": f"{_FATED_STRONG} None, one or two weaker ones wake too, each as likely, at 10 to 17.",
    "wild": f"The dice pick every affinity, the first from your people's common ones. {_FATED_STRONG} One or "
    "two weaker ones wake too, each as likely, at 10 to 17.",
    "twin": f"{_FATED_STRONG} No weaker one wakes at the start.",
}


def _create_character(sim: Simulation, ask: Ask, console: Console) -> None:
    data = sim.rules.data
    console.print(Panel("[bold]Who were you, before the fall?[/bold]"))
    name = ""
    while not name:
        name = ask("Name: ").strip()
    age_text = ask("Age, 16 to 30 [22]: ").strip()
    age = int(age_text) if age_text.isdecimal() and 16 <= int(age_text) <= 30 else 22
    people = _pick(ask, console, "Your people", [(p.id, p.name) for p in data.peoples])
    chosen = next(p for p in data.peoples if p.id == people)
    console.print(escape(people_trait.preview(chosen.trait)))
    console.print(escape(chosen.custom))
    people_stat = None
    if chosen.stat == "any":
        people_stat = _pick(ask, console, "Which stat gets your people's +3?", [(s, s) for s in STATS])
    origin = _pick(
        ask,
        console,
        "Your origin",
        [(o.id, f"{o.name}: {o.stat} +2, {o.skill} 1. {o.past}") for o in data.origins.origins],
    )
    stats = _assign_stats(ask, console, data.origins.stat_array)
    flaws = "; ".join(data.origins.flaws)
    flaw = ask(f"\nYour flaw ({flaws}, or write one): ").strip() or data.origins.flaws[0]
    debt = ask("Your debt (a sum, a favour or a name owed, and to whom): ").strip() or "A favour owed"
    road = "awaken"
    if not sim.state.opening_gods:  # A timeline from before D-059 stays Unwritten by refusing both Oaths.
        console.print(f"\n[dim]Close it: {UNWRITTEN_WARNING}[/dim]")
        console.print(f"[dim]Affinities: {AFFINITY_NOTE}[/dim]")
        road = _pick(
            ask,
            console,
            "The Ledger opens",
            [("awaken", "Read it"), ("unwritten", "Close it"), ("affinity", "Read it on the affinity rules")],
        )
    options = innate_affinity_options(sim, people, "affinity" if road == "affinity" else "classes")
    innate = options[0]
    if len(options) > 1:  # After the road: the affinity rules have a longer list (D-247).
        innate = _pick(
            ask, console, "Your innate affinity", [*((a, a) for a in options), ("random", "random")]
        )
    second, rite, fate = "", "usual", "ordinary"
    if road == "affinity":
        fate = _pick(ask, console, "Your fate", [(id_, f"{name}. {text}") for id_, name, text in FATES])
        texts = {id_: text for id_, _, text in RITES} | (FATED_RITES if fate == "fated" else {})
        rite = _pick(ask, console, "The rite", [(id_, f"{name}. {texts[id_]}") for id_, name, _ in RITES])
    if road == "affinity" and rite != "wild":
        others = [(a, data.affinities.label(a)) for a in second_affinity_options(data) if a != innate]
        second = _pick(ask, console, "The second affinity to wake", [("", "Rolled"), *others])
    create_character(
        sim,
        CharacterChoices(
            name=name,
            people=people,
            origin=origin,
            age=age,
            flaw=flaw,
            debt=debt,
            stats=stats,
            people_stat=people_stat,
            innate_affinity=None if rite == "wild" else innate,
            unwritten=road == "unwritten",
            ruleset="affinity" if road == "affinity" else "classes",
            second_affinity=second or None,
            rite=cast(affinity.Rite, rite),
            fate="fated" if fate == "fated" else "ordinary",
        ),
    )
    if affinity.on(sim.state):  # The rite's Ledger line, before the first pick (MA.S1).
        for line in ledger_lines(sim.events, data):
            console.print(line)


def skill_offer_title(state: GameState, data: GameData) -> str:
    """Who offers a skill: big deeds, the class, or on the affinity rules the awake affinities (MA.S1)."""
    if state.skill_offers and state.skill_offers[0] in state.deed_offers:  # D-256.
        return "Your big deeds earned a new skill"
    if is_extra_pick(state) and (trait := people_trait.of(state, data)) is not None:
        return f"{trait.name}, your people's trait: pick one more skill"
    if not affinity.on(state):
        return "Your class offers a skill"
    if (name := first_pick(state, data)) is not None:
        return f"Pick your one starting skill for {data.affinities.label(name)}"
    return "Your affinities offer a skill"


_DEEDS = {  # By the kind `engine/big_deeds.py` gives a deed (D-256).
    "beaten": "you beat {}",
    "settled": "you talked down {}",
    "floor": "you cleared {}",
    "bounty": "you were paid for {}",
    "job": "you were paid for {}",
    "thread": "you ended a Thread: {}",
}


def _big_deed(p: Mapping[str, Any]) -> str:
    did = escape(_DEEDS[p["kind"]].format(p["name"].rstrip(".")))
    return f"[bold]Big deed:[/bold] {did}. {p['done']} of {p['of']} toward a new skill"


def pick_place(state: GameState, logged: Sequence[Mapping[str, Any]]) -> str:
    """ " (1 of 4)": the first open skill pick among those that came in the same turn, answered ones counted
    (D-240). Empty for a single pick, and for one the log does not know."""
    turns: list[int] = []
    for event in logged:
        if event["type"] == "skill_offers_cleared":
            turns = []
        elif event["type"] == "skill_offered":
            turns.append(int(event["turn"]))
    first = len(turns) - len(state.skill_offers)
    if first < 0 or first >= len(turns):
        return ""
    start = turns.index(turns[first])
    total = len(turns) - start
    return f" ({first - start + 1} of {total})" if total > 1 else ""


def declined_words(state: GameState, data: GameData) -> str:
    """What the player gives up with "Learn none" (D-232): only what a full rest alone offers can come again,
    and a town teaches the rest."""
    if not open_offer(state):
        return "You know all of these already"
    if set(state.skill_offers[0]) <= {s.id for s in own_paths.rest_skills(data)}:
        return "May be offered again after a later full rest"
    return "Can still be learned from teachers in towns"


def trial_name(state: GameState) -> str:
    """The Unwritten face a Crossing where the awakened face an Ascension Trial (D-119)."""
    return trials.long_name(state)


def recovery_line(state: GameState) -> str:
    """After a Setback or a Breaking the Trial waits for a full rest (`world/power_tiers.md`, Ascension
    Trial: retry after recovery); the menu says so rather than offer a Trial the engine refuses."""
    full = "" if state.trial_ready else ", once the XP bar is full"
    return f"The {trial_name(state)} can be tried again after a full rest{full}."


def progress_bar(state: GameState) -> tuple[int, int] | None:
    """XP held and XP to the next level or Renown step; None before the character can earn any."""
    if state.level or state.unwritten:
        return state.xp, state.xp_bar
    return None


def status_line(state: GameState) -> str:
    progress = "Unwritten"
    if state.unwritten:
        xp = f"XP {state.xp}/{state.xp_bar}"
        progress = f"Unwritten · Tier {state.tier} · Renown {state.renown} · {xp}"
    if state.level:
        progress = f"Tier {state.tier} · Level {state.level} · XP {state.xp}/{state.xp_bar}"
    health = f"HP {state.hp}/{state.max_hp}" + (" [red]DOWNED[/red]" if state.downed else "")
    return f"[dim]{format_date(date_of(state.day))} · {state.name} · {progress} · {health}[/dim]"


def skill_names(state: GameState, data: GameData) -> dict[str, str]:
    """Every skill's name by its id, the ones invented in play too."""
    return {s.id: s.name for s in (*state.invented.values(), *data.skills)}


def injury_text(injury: Injury | dict[str, Any], skills: dict[str, str]) -> str:
    """An Injury or an `injury_gained` payload as the sheet shows it: "agility -10" or "Bolt -1 rank".
    `skills` maps ids to names."""
    got = injury if isinstance(injury, dict) else injury.model_dump()
    if got.get("skill"):
        return f"{skills.get(got['skill'], got['skill'])} -{got['amount']} rank"
    return f"{got['stat']} -{got['amount']}"


def _bar(label: str, value: int, maximum: int) -> str:
    filled = max(0, round(_BAR_WIDTH * value / maximum)) if maximum else 0
    return f"{label:<8}{'█' * filled}{'░' * (_BAR_WIDTH - filled)} {value}/{maximum}"


def _where(state: GameState, world: World) -> str:
    """The known place and region the character is in (G-40)."""
    assert world.data is not None
    region = world.data.regions.region_of(state.region)
    places = {p.id: p.name for p in world.data.regions.places} | {loc.id: loc.name for loc in state.locations}
    here = region.name if region else state.region
    within = [p for p in (whereabouts.floor(state, world.data), whereabouts.spot(state)) if p]
    return " · ".join([f"{places.get(state.place, state.place)}, {here}" if state.place else here, *within])


def _skill_lines(state: GameState, world: World) -> list[str]:
    """The skills held, by name and rank, each with its approved effect text under it (D-098)."""
    assert world.data is not None
    if not state.usable_skills:
        return ["Skills: none", *_speciality_lines(state, world.data)]
    known = known_skills(state, world.data)
    lines = ["Skills:"]
    for skill_id, rank in state.usable_skills.items():
        skill = known.get(skill_id)
        ways = [skill_growth.way_name(world.data, w) for w in skill_growth.ways_of(state, skill_id)]
        ways += evolution_cards.names(state, world.data, skill_id)
        level = f" · {', '.join(ways)}" if ways else ""
        if skill_id not in state.skills:
            level = " · visiting"  # A guest's spell (D-197).
        lines.append(f"  {escape(skill.name) if skill else skill_id} {rank}{level}")
        if skill is not None and (said := sheet_words(state, world.data, skill)):
            lines.append(f"    [dim]{escape(said)}[/dim]")
    lines += _speciality_lines(state, world.data)
    return lines


def _speciality_lines(state: GameState, data: GameData) -> list[str]:
    """Specialities grouped under their category, in the category list's order (S6, D-105)."""
    found = {s.id: s for s in data.specialities}
    lines: list[str] = []
    for category in data.everyday_skills:
        held = [
            (found[k], r)
            for k, r in state.specialities.items()
            if k in found and found[k].category == category.id
        ]
        if held:
            lines.append(f"  {category.name}: " + ", ".join(f"{s.name} {r}" for s, r in held))
    if found_own := people_skill.card(state, data):
        days = f"{found_own['practised']} of {found_own['days']} days practised"
        status = found_own["adds"] if found_own["earned"] else f"not trained, {days}"
        uses = " ".join(f"{name}: {use}" for name, use in found_own["uses"])
        lines.append(f"  {found_own['name']}, your people's skill ({status}). {uses}")
    return (["Specialities:", *lines]) if lines else []


def _path_text(state: GameState, data: GameData) -> str:
    if state.path is None:
        return ""
    return f" · Path: {path_name(data, state.path)} ({path_style(data, state.path)})"


def _affinity_text(state: GameState, element: str, rank: int) -> str:
    """An affinity on the sheet: its rank, and on the affinity ruleset its value too (awake ones only, J2)."""
    if affinity.on(state) and element in state.affinity_values:
        return f"{element} {state.affinity_values[element]} (rank {rank})"
    return f"{element} {rank}"


def sheet(state: GameState, world: World) -> Panel:
    assert world.data is not None
    current = world.data.class_of(state.class_id)
    lines = [
        f"[bold]{escape(state.name)}[/bold], {state.age}, {state.people}{', Fated' if state.fated else ''}",
        f"Class: {current.name if current else 'none (affinity rules)' if affinity.on(state) else 'none'}"
        f"{_path_text(state, world.data)}"
        f" · Profession: {f'{state.profession} {state.profession_level}' if state.profession else 'none'}",
        f"Tier {state.tier} · {f'Level {state.level}' if state.level else f'Renown {state.renown}'}"
        f" · {format_date(date_of(state.day))}",
        _bar("HP", state.hp, state.max_hp),
        _bar("Mana", state.mana, state.max_mana),
        _bar("Stamina", state.stamina, state.max_stamina),
        *([_bar("XP", *bar)] if (bar := progress_bar(state)) else []),
        f"Purse: {format_cp(state.purse_cp)}",
        " · ".join(f"{s.capitalize()} {state.stats[s]}" for s in STATS),
        "Affinities: "
        + (", ".join(_affinity_text(state, a, r) for a, r in state.affinities.items()) or "none"),
        *_skill_lines(state, world),
        "Oaths: " + ("; ".join(_oath_summary(o) for o in oath_list(state, world)) or "none"),
        "Standing: " + (", ".join(f"{e} {v:+d}" for e, v in state.standing.items()) or "none"),
        "Where: " + _where(state, world),
    ]
    trait = trait_of(state, world.data) if world.data else None
    if trait is not None:
        attuned = f" ({state.attunement.capitalize()})" if state.attunement else ""
        lines.insert(2, f"Trait: {trait.name}{attuned}")
    if world.data is not None:
        lines[3:3] = [
            ("Feat" if known["feat"] else "Talent")
            + f": {escape(known['name'])} ({known['rarity']})"
            + (f", from {known['base']}" if known["base"] != known["name"] else "")
            + f": {known['rule']}"
            for known in talents.summaries(state, world.data)
        ]
    if state.permadeath:
        lines.append("Death: final")
    if state.reckonings:
        lines.append(f"Reckonings: {state.reckonings}")
    if state.titles:
        lines.append("Titles: " + escape("; ".join(titles.label(world.data, t) for t in state.titles)))
    if state.injuries:
        lines.append(
            "Injuries: "
            + escape(", ".join(injury_text(i, skill_names(state, world.data)) for i in state.injuries))
        )
    if state.strains or state.exhausted:
        strain = [f"{stat} {n}" for stat, n in sorted(state.strains.items())]
        strain += ["exhausted"] if state.exhausted else []
        lines.append("Backlash until a full rest: " + ", ".join(strain))
    for row in lasting.rows(state, world.data) + own.lasting(state, world.data):
        lines.append(f"Still with you: {row['name']}. {escape(row['does'])}")
    if weapon_magic.made(state) or state.edge_attacks:
        lines.append(weapon_magic.describe(state, world.data))
    if state.loose is not None:
        lines.append(in_hand.lies(state, world.data))
    memory = next((o.memory for o in world.data.origins.origins if o.id == state.origin), None)
    if memory:
        lines.append(f"Before the fall: {escape(memory.experience)} {escape(memory.connection)}")
    if state.keepsakes:
        lines.append("Keepsakes: " + ", ".join(state.keepsakes))
    if state.given:
        lines.append("From the story: " + escape("; ".join(f"{g.name} ({g.what})" for g in state.given)))
    if state.inventory:
        carried = {k: gear.carried_as(state, i) for k in state.inventory if (i := world.data.item_of(k))}
        worn = {i for slot, i in state.equipped.items() if slot != "weapon" or not state.conjured}
        lines.append(
            "Gear: "
            + ", ".join(
                f"{escape(name)}{' x' + str(n) if n > 1 else ''}{' (in use)' if k in worn else ''}"
                for k, held in state.inventory.items()
                for name, n in [carried.get(k, (k, held))]
            )
        )
    for key, rows in state.finishes.items():
        if item := world.data.item_of(key):
            for copy_index, work in enumerate(rows):
                lines.append(f"{item.name} #{copy_index + 1} · {equipment.describe(world.data, item, work)}")
    if state.shards:
        lines.append("Shards: " + ", ".join(shard_label(s, world.data) for s in state.shards))
    return Panel(
        "\n".join(lines),
        title="The Ledger" if state.level or state.oaths else "Unwritten",
        border_style="yellow",
    )


def oath_list(state: GameState, world: World) -> list[dict[str, Any]]:
    """Each sworn Oath as the sheet, the page and the prompt show it: its level, the gifts reached so far
    and whether a Breach suspends them (D-059). Later levels' gifts stay hidden until reached."""
    data = world.data
    assert data is not None
    gods = {g.id: g.name for g in data.gods}
    out = []
    for oath_id in state.oaths:
        oath = oath_of(data, oath_id)
        if oath is None:
            continue
        gifts = []
        for gift in reached_gifts(state, data, oath):
            item = None
            if gift.kind == "item" and "weapon" not in gift.params and state.boon_choice in BOON_CHOICES:
                continue  # A boon's growth shows on the boon itself, once, at its current bonus.
            if gift.kind == "item" and state.boon_choice is not None and state.boon_choice in BOON_CHOICES:
                item = data.item_of(str(gift.params.get(state.boon_choice, "")))
            growth = boon_growth(state, data, item.id) if item else 0
            gifts.append(f"{item.name}: {item_detail(item, growth)}" if item else gift.text)
        out.append(
            {
                "id": oath.id,
                "name": oath.name,
                "god": gods.get(oath.god, oath.god),
                "level": state.oath_levels.get(oath.id, "sworn").capitalize(),
                "main": oath.id == state.main_oath,
                "suspended": oath.id in state.breached,
                "gifts": gifts,
                "burden": oath.burden,
            }
        )
    return out


def _oath_summary(o: dict[str, Any]) -> str:
    tags = ", ".join(
        [o["god"], o["level"], *(["main"] if o["main"] else []), *(["suspended"] if o["suspended"] else [])]
    )
    return f"{o['name']} ({tags}): " + "; ".join(o["gifts"])


def rules_for(world: World, permadeath: bool = False) -> Rules:
    """The rules both CLIs run: flags the narrator may open with a known person are kept apart (D-024)."""
    assert world.data is not None
    return Rules(
        world.data,
        {k: f.set_by for k, f in world.flags.items() if not f.needs_npc_role},
        permadeath,
        {k: f.needs_npc_role for k, f in world.flags.items() if f.needs_npc_role},
        world.secret_gates(),
    )


def _exchanges(count: int) -> str:
    return f"{count} exchange{'s' if count != 1 else ''}"


def _vow_lines(type_: str, p: dict[str, Any]) -> list[str]:
    """The Ledger lines of the player's own vows (MF.S9)."""
    words = f"“{p.get('words', '')}.”"
    match type_:
        case "vow_offered":
            return [f"A vow is on your lips: {words} Its terms come next."]
        case "vow_sworn":
            return [f"[bold]Vow sworn:[/bold] {words}"]
        case "vow_progressed" if p["done"] < p["need"]:
            return [f"Vow: {words} {p['done']} of {p['need']}"]
        case "vow_kept":
            early = f", finished early at {p['early']}" if "early" in p else ""
            return [f"[bold]Vow kept:[/bold] {words} +{p['xp']} XP{early}"]
        case "vow_deed_done":
            return [f"Vow: {words} The deed is done."]
        case "vow_closing":
            now = "Your next move for it makes the last roll." if p["on"] else "You carry on with it."
            return [f"Vow: {words} {now}"]
        case "vow_broken":
            return [f"[bold]Vow {p['how'] if p['how'] == 'given up' else 'broken'}:[/bold] {words}"]
        case "vow_released":
            return [f"{words} can no longer be kept. The vow lets you go, at no cost."]
        case "vow_left":
            return [f"Left unsworn: {words}"]
    return []


def _housemate_lines(type_: str, p: dict[str, Any]) -> list[str]:
    """A housemate's Ledger lines (MF.S8): asking, moving in, and why they left."""
    name = p["name"]
    match type_:
        case "housemate_offered":
            return [f"[bold]{name} would move into your home[/bold] and run the {p['room_name'].lower()}"]
        case "housemate_joined":
            return [f"[bold]{name} lives with you[/bold] and runs the {p['room_name'].lower()}"]
        case "housemate_declined":
            return [f"{name} does not move in" + (": the offer lapsed" if p["reason"] == "lapsed" else "")]
    why = {
        "choice": "you asked them to go",
        "trust": "they no longer trust you",
        "betrayal": "you betrayed them",
        "sold": "your home is sold",
        "lost": "they were never found",
        "goes": "their road leads away from yours, for good",
        "dies": "they are dead",
    }[p["reason"]]
    return [f"[bold]{name} moves out:[/bold] {why}"]


def _story_lines(type_: str, p: dict[str, Any], data: GameData | None) -> list[str]:
    """The Ledger lines of a written story (MF11.S2, D-236): its name, and how it ended."""
    match type_:
        case "story_begun" if not p["adopted"]:
            return [f"[bold]Story begun:[/bold] {p['name']}"]
        case "beat_recorded" if p["outcome"] == "done":
            return [f"{p['name']} moves on"]
        case "beat_recorded" if p["outcome"] == "failed":
            return [f"{p['name']} takes a bad turn"]
        case "story_refused" if p.get("asked") and data is not None and (arc := data.arc_of(p["story"])):
            return [f"[bold]Not now:[/bold] {arc.name}. It may come back later."]  # Talked past (D-242).
        case "story_parted" if not p.get("quiet"):  # Since MF11.S16 only once that scene is over.
            return [f"{p['name']} goes on later."]
        case "story_set_aside":
            return [f"{p['name']} goes on later{', in ' + p['where'] if p['where'] else ''}."]
        case "story_called":
            return [f"[bold]It is time:[/bold] {p['name']} goes on in {p['where']}, once you are there."]
        case "story_returned":
            return [f"[bold]{p['name']} goes on.[/bold]"]
        case "pass_begun" if (
            p["n"] > 1 and data is not None and (arc := data.arc_of(p["story"])) and arc.loop
        ):
            return [f"[bold]{arc.loop.again}[/bold]"]
        case "story_quit" if data is not None and (arc := data.arc_of(p["story"])):
            when = "the fight is over" if p["fight"] else "it can"
            return [f"[bold]Heard:[/bold] you are done with {arc.name}. The game asks you as soon as {when}."]
        case "story_ended" if p["left"]:
            return [f"You let {p['name']} go"]
        case "story_paid" if data is not None and (arc := data.arc_of(p["story"])):
            shown = next((e.shown for e in arc.endings if e.id == p["ending"]), "")  # Told by now (MF11.S5a).
            return [f"[bold]Story over:[/bold] {arc.name}. {shown}".rstrip()]
    return []  # A step missed happened off-screen; its rumour, if any, carries the news.


def _beast_lines(type_: str, p: dict[str, Any], data: GameData | None) -> list[str]:
    """The beast's own Ledger lines (MF.S6c); fights, hurt and searches are a companion's."""
    match type_:
        case "beast_offered":
            way = companion.style_of(data, p["way"]) if data is not None else None
            return [
                f"[bold]{beasts.a(p['kind'])} would bond with you[/bold]"
                + (f", as {way.label}" if way else "")
            ]
        case "beast_declined":
            return [
                f"The {p['kind']} goes its own way"
                + (": the offer lapsed" if p["reason"] == "lapsed" else "")
            ]
        case "beast_bonded":
            return [f"[bold]The {p['kind']} bonds with you[/bold]" + ("" if p["beside"] else ", and waits")]
        case "beast_named":
            return [f"{p['was']} is now called [bold]{escape(p['name'])}[/bold]"]
        case "beast_trick":
            does = p["text"][:1].lower() + p["text"][1:]
            return [f"[bold]{escape(p['name'])} learns {p['label']}:[/bold] {does}"]
        case "beast_waits":
            return [f"{escape(p['name'])} waits somewhere safe"]
        case "beast_called":
            return [f"{escape(p['name'])} is back at your side"]
    return []  # Bring Down's condition has its own line.


def _fights_as(label: str) -> str:
    """ "as a blade", or "with Stone and Life" for the rival's two affinities (D-296)."""
    return f"as {label}" if label.startswith("a ") else f"with {label}"


def _companion_lines(type_: str, p: dict[str, Any], data: GameData | None) -> list[str]:
    """One companion's Ledger lines (MF.S6): joining, orders, blows, hurt, search, and why they left."""
    name = p["name"]
    if p.get("beast"):  # Where a beast reads otherwise (MF.S6c).
        match type_:
            case "companion_bond":
                return [f"{name}'s Sure Bite turns a miss into a hit"]
            case "companion_left_behind":
                return [f"[bold]{name} is left behind.[/bold] Find it by {day_and_month(p['until'])}"]
            case "companion_searched" if p.get("returned"):
                return [f"[bold]{name} finds its way back to you[/bold]"]
            case "companion_parted":
                return [f"[bold]{name} is lost:[/bold] it was never found"]
    match type_:
        case "companion_offered":
            return [f"[bold]{name} would travel with you[/bold], {_fights_as(p['label'])}"]
        case "companion_joined":
            return [f"[bold]{name} travels with you[/bold], {_fights_as(p['label'])}"]
        case "companion_declined":
            return [f"{name} goes their own way" + (": the offer lapsed" if p["reason"] == "lapsed" else "")]
        case "companion_spared":
            part = "" if p["percent"] == 100 else f"{p['percent']}% of "
            return [f"You take {part}{p['by']}'s blow, meant for {name}"]
        case "companion_hit" if not p["hits"]:
            return [f"{p['by']}'s blow is turned from {name}"]
        case "companion_hit":
            down = f", {p['left']} left" if p["left"] else " and goes down"
            return [f"{name} takes {p['hits']} hit{'s' if p['hits'] > 1 else ''} from {p['by']}{down}"]
        case "companion_hurt":
            return [f"{name} is hurt, and fights again on {day_and_month(p['until'])}"]
        case "companion_carried":
            return [f"{name}, who is down, gets out of the fight with you"]
        case "companion_tended":
            return [f"{name} is better, and fights again on {day_and_month(p['until'])}"]
        case "companion_step_closed" if p["kept"]:
            if p["step"] < 3 or (p.get("written") and p.get("ending") != "stays"):
                return [f"[bold]You stood by {name}[/bold] in a trouble of their own"]
            return [f"[bold]You and {name} share a bond:[/bold] once a fight, their first miss hits instead"]
        case "companion_bond":
            return [f"Your bond with {name} turns a miss into a hit"]
        case "companion_warned" if p["stage"] == "due":
            return [f"{name} is no longer sure of you"]
        case "companion_left_behind":
            return [f"[bold]{name} is left behind.[/bold] Find them by {day_and_month(p['until'])}"]
        case "companion_searched":
            return [f"[bold]{name} is found[/bold]" if p["found"] else f"{name} is not found today"]
        case "companion_parted":
            why = {
                "choice": "you part ways",
                "trust": "they no longer trust you",
                "betrayal": "you betrayed them",
                "lost": "they were never found",
                "goes": "their road leads away from yours, for good",
                "dies": "they are dead",
                "ice": "they sleep in the ice",
                "dawn": "their one day is over",
            }[p["reason"]]
            return [f"[bold]{name} is gone from your side:[/bold] {why}"]
    return []  # An order shows on the fight screen.


def _hit_reason(p: dict[str, Any], data: GameData | None = None) -> str:
    """Why a hit was more or fewer (magic S3): the element, a pair, or burning."""
    losing = {c.id for c in data.conditions if c.effect == "lose_hit"} if data else {"burning", "bleeding"}
    element = {"weak": "weak to {}", "resists": "resists {}"}.get(p.get("element", ""), "")
    said = [
        element.format(_element(data, p.get("affinity", "")).lower()) if element else "",
        p.get("pair", ""),
        *([p["source"]] if p.get("source") in losing else []),
        *([p["tag"]] if p.get("tag") else []),
        *(["Triumph bonus hit from the same attack"] if p.get("source") == "carry" else []),
        *(["leftover damage from Carry Through"] if p.get("source") == "carry_through" else []),
        *(["second target of a split attack"] if p.get("source") == "split" else []),
        *(["strikes back"] if p.get("source") == "strike_back" else []),
    ]
    found = ", ".join(w for w in said if w)
    return f" ({found})" if found else ""


def _form_line(p: dict[str, Any], skills: dict[str, str]) -> str | None:
    """A skill's form at work (magic S1), when no other Ledger line already shows it."""
    skill = p.get("skill", "")  # A Talent's added form (D-079) has none.
    name = "Your Talent" if p.get("rider") else skills.get(skill, skill.replace("_", " "))
    extra = len(p.get("extra", []))
    match p["form"]:
        case "bolt" if extra:
            return f"{name} arcs on to {extra} more foe{'s' if extra > 1 else ''}"
        case "ward" | "guard" | "wall" if p["block_percent"]:
            stands = f"; it stands {p['standing']}% next exchange" if p.get("standing") else ""
            return f"{name} blocks {p['block_percent']}%{stands}"
        case "sense":
            foe = p.get("name", "the foe")  # Events before 2026.12.112 hold only its id.
            return f"{name}: {adds(p['sense_bonus'])} against {foe} this fight"
    return None  # Mend, Bind and Strike show as their heal, condition and hit lines.


_BACKLASH_COSTS = {
    "injury": "",  # The Injury and HP lost show on their own lines.
    "hp_loss": "",
    "strain": "{stat} {strain} until a full rest.",
    "exhausted": "No pool regen in fights until a full rest.",
}


def _backlash_line(p: dict[str, Any], data: GameData | None) -> str:
    """Overspending's cost (magic S4): the roll, then the body's toll in the skill's affinity's words."""
    skill = next((s for s in data.skills if s.id == p["skill"]), None) if data is not None else None
    name = skill.name if skill is not None else p["skill"].replace("_", " ")
    if p.get("source") == "weave":  # A weave's light risk (MA.S4): no overspend, never an Injury.
        head = f"[bold]Backlash[/bold] from the weave on {name}"
    else:
        odds = f"{p['percent']}% over, Injury risk {risk_band(p['chance'])}"  # Odds as words (D-080 (18)).
        head = f"[bold]Backlash[/bold] from {name} ({odds})"
    if p["row"] == "none":
        return f"{head}: no harm done"
    table = data.backlash if data is not None else None
    flavour = ""
    if table is not None:
        affinity = skill.affinity if skill is not None else None
        flavour = table.flavour.get(affinity or "", table.default_flavour)
    cost = _BACKLASH_COSTS[p["row"]].format(stat=p["stat"].capitalize(), strain=p.get("strain", 0))
    return f"{head}: " + (" ".join(part for part in (flavour, cost) if part) or p["row"].replace("_", " "))


def _element(data: GameData | None, affinity: str) -> str:
    """An affinity as the player reads it (D-088); without game data, the id capitalised."""
    return data.affinities.label(affinity) if data is not None else affinity.capitalize()


def element_id(data: GameData | None, typed: str) -> str:
    """The affinity id a player means: the id or its shown name, in any case (D-088: Water is tide)."""
    word = typed.strip().lower()
    if data is not None:
        for affinity, shown in data.affinities.names.items():
            if shown.lower() == word:
                return affinity
    return word


def shard_label(shard: Shard, data: GameData | None) -> str:
    """A held shard as the player reads it: a skill shard by its skill's name, a fragment or an affinity shard
    by its element's shown name and its kind, so the sheet tells skill and affinity fragments apart."""
    if shard.kind == "skill" and not shard.fragment:
        found = next((s for s in data.skills if s.id == shard.target), None) if data is not None else None
        return f"{found.name if found else shard.target} skill shard"
    return f"{_element(data, shard.target)} {shard.kind} {'fragment' if shard.fragment else 'shard'}"


def _branch_name(data: GameData | None, branch_id: str) -> str:
    found = branch_of(data, branch_id) if data is not None else None
    return found.name if found else branch_id


def _plain_text(value: Any) -> Any:
    """A payload with every string safe to put in Rich markup: a debt or a name may hold `[brackets]`."""
    if isinstance(value, str):
        return escape(value)
    if isinstance(value, dict):
        return {k: _plain_text(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain_text(v) for v in value]
    return value


def hook_lines(state: GameState) -> list[str]:
    """The open threads as the player may read them; when a narrator's own hook comes due stays with it."""
    return [
        f"  {h.id}. {escape(dated(h))}"
        + (f" ({left})" if (left := jobs.left_words(state, None, h.job)) else "")
        + (f" (due {escape(h.due_condition)})" if h.known is None else "")
        for h in state.hooks
        if h.shown and not h.resolved
    ]


def _tougher(p: dict[str, Any]) -> list[str]:
    """What a level, a Renown step or a new tier does to the character's HP and to what a foe's strike takes
    (D-222). None for an event from before the game kept it."""
    if "strike" not in p:
        return []
    strike, grown = p["strike"], p.get("max_hp")
    more = f"Max HP {grown[0]} to {grown[1]}. " if grown else ""
    worn = " through your armour" if strike.get("armour") else ""
    line = f"{more}A plain strike from a Tier {strike['tier']} foe takes {strike['hp']}{worn}."
    if hits := p.get("attack"):
        line += f" Your attack does {hits[0]} to {hits[1]} damage."
    return [line]


def _gear_does(gives: dict[str, int]) -> str:
    if "chance" in gives:
        more = f" and {gives['damage']} more damage" if gives.get("damage") else ""
        return f"gives your attacks {adds(gives['chance'])} to hit{more}"
    return f"takes {gives['less_hp']} HP off each attack on you"


def _better_gear(p: dict[str, Any], data: GameData | None) -> str:
    """A weapon or armour that turned up, beside what is in use (D-230), or that lies unused (D-266)."""

    def name(item_id: str) -> str:
        item = data.item_of(item_id) if data is not None else None
        return item.name if item is not None else item_id.replace("_", " ")

    weapon, used = "chance" in p["gives"], p["in_use"]
    now = f"Your {used.get('called') or name(used['item'])} {_gear_does(used['gives'])}" if used else ""
    now = now or f"You {'use no weapon' if weapon else 'wear no armour'} now"
    if "reason" not in p:
        head = f"[bold]Better gear in your pack:[/bold] {escape(p['called'])}"
        return f"{head}. It {_gear_does(p['gives'])}. {now}. {_PUT_ON}"
    found = f"[bold]Better gear:[/bold] {name(p['item'])} ({found_on(p['reason'])})"
    return f"{found}. It {_gear_does(p['gives'])}. {now}. It is in your pack: put it on to use it."


_PUT_ON = "To put it on: the Character tab, under Carried."


def _pointed_out(p: dict[str, Any], data: GameData | None) -> str:
    """What the Ledger says once of something that would help and lies unused (D-266)."""
    match p["kind"]:
        case "gear":
            return _better_gear(p, data)
        case "charm":
            swap = f", in place of your {escape(p['in_use'])}" if p["in_use"] else ""
            return (
                f"[bold]Not in use:[/bold] your {escape(p['called'])} would have given {adds(p['bonus'])} to "
                f"this turn's roll. It helps you {CHARM_HELPS[p['check']]}, while you wear it{swap}. "
                f"{_PUT_ON}"
            )
        case "part":
            buy = f" (you can buy the {p['buy']} you lack in this town, for {coins(p['buy_cp'])})"
            return (
                f"[bold]Your rare part can be used now.[/bold] With it you can "
                f"{escape(improve_words.can(p['improves']))}. It takes {p['salvage']} salvage"
                f"{buy if p['buy'] else ''} and {p['hours']} hours. To do it, say so in the story."
            )
        case "night":
            return (
                f"[bold]No night's rest in {escape(p['called'])}.[/bold] Sleeping inside a rift gives back "
                "no HP, mana or stamina, and nothing that waits for a full rest. To rest, leave first."
            )
        case _:
            least, most = format_cp(p["from_cp"]), format_cp(p["to_cp"])
            price = f"for {least}" if least == most else f"for {least} to {most} each"
            return (
                f"[bold]Teachers in this town[/bold] can teach you {count(p['skills'], 'skill')} of your "
                f"affinities, {price}. No time passes. See Lessons in town, on the Character tab."
            )


def _piece(p: dict[str, Any]) -> str:
    return escape(p.get("called") or p["item"].replace("_", " "))


def _improved(p: dict[str, Any]) -> str:
    """A crafter's work on a piece of gear, done or not (D-238)."""
    how = p["outcome"].replace("_", " ")
    if p["to"] is None:
        safe = f"and your {p['piece']} are" if p["piece"] else "is"
        return f"[bold]Not improved[/bold] ({how}). The rare part {escape(safe)} safe."
    said = improve_words.change(p["was"], p["now"])
    if p["piece"] is None:
        made = f"[bold]Made:[/bold] {escape(p['name'])} ({how}): {said}"
        return f"{made}. It is in your pack: put it on to use it."
    new = f", now called {escape(p['name'])}" if p["name"] != p["piece"] else ""
    return f"[bold]Improved:[/bold] your {escape(p['piece'])}{new} ({how}): {said}"


def _new_rank(p: dict[str, Any], data: GameData) -> str:
    """The rank an affinity's value has reached and what that opens (D-237)."""
    name, rank, rules = data.affinities.label(p["affinity"]), p["rank"], data.affinity_rules
    old = rules.bands[p["from_rank"] - 1] if p["from_rank"] else 0
    gates = [r.capitalize() for r, gate in rules.rarity_gate.items() if old < gate <= p["value"]]
    opens = [
        *([f"learn {' and '.join(gates)} {name} skills"] if gates else []),
        f"raise your {name} skills to rank {rank}",
        f"change a {name} spell in up to {count(rank, 'way')} at once",
    ]
    return f"[bold]{name} is now rank {rank}.[/bold] You can now {listed(opens)}."


def ledger_lines(events: list[EventRecord], data: GameData | None = None, explain: bool = True) -> list[str]:
    """What the engine decided this turn, shown beside the prose (GAME-04). Given the game data, Oath lines
    name gods, Oaths and gifts as the player sees them; without it they show ids. `explain`: say what a
    Standing changes, once for gods and once for factions."""
    explained: set[str] = set()

    def kept(p: dict[str, Any]) -> str:
        known = data.condition_of(p["condition"]) if data is not None else None
        return known.name if known is not None else str(p["condition"])

    names: dict[str, dict[str, str]] = {"god": {}, "oath": {}, "gift": {}}
    if data is not None:
        names["god"] = {g.id: g.name for g in data.gods}
        names["oath"] = {o.id: o.name for o in data.oaths}
        names["gift"] = {g.id: g.text for o in data.oaths for level in OATH_LEVELS for g in o.gifts.at(level)}
    skills = dict(names_of(data.skills)) if data is not None else {}
    of_peoples = {p.skill.id: p.skill.name for p in data.peoples} if data is not None else {}
    skills |= of_peoples
    skills |= {p["skill"]["id"]: p["skill"]["name"] for t, p in events if t == "skill_invented"}

    def skill(skill_id: str) -> str:
        """A skill as the sheet names it; an id the data doesn't know reads with spaces."""
        return skills.get(skill_id, skill_id.replace("_", " "))

    lines = []
    for type_, payload in events:
        p = _plain_text(payload)
        if type_.startswith(("oath_", "god_", "gift_", "burden_")) and "affinity" not in p:
            p = {k: names[k].get(v, v) if k in names else v for k, v in p.items()}
        match type_:
            case "check_rerolled":
                lines.append(reroll_notice(p).strip("*"))
            case "check_resolved":
                lines.append(check_notice(p, trial_result(events)).strip("*"))
            case "danger_told":
                lines += [line] if (line := danger_cards.ledger_line(p)) else []
            case "xp_gained" if p["kind"] == "vow":
                pass  # The vow's own line says it.
            case "xp_gained":
                lines.append(f"+{p['amount']} XP ({p['reason']})")
            case "renown_gained":
                lines.append(f"[bold]Renown {p['renown']}![/bold] +{p['free_points']} free point")
                lines += _tougher(p)
            case "crossed":
                lines.append(f"[bold]Crossed into Tier {p['tier']}[/bold]")
                lines += _tougher(p)
            case "awakened" if "from_renown" in p:
                lines.append(f"[bold]The Ledger opens: Level {p['level']}[/bold]")
            case "level_up":
                gains = ", ".join(f"{s} +{g}" for s, g in p["gains"].items())
                lines.append(f"[bold]Level {p['level']}![/bold] {gains}".rstrip())
                lines += _tougher(p)
            case "effect_applied" if p.get("source") == "rest" and not p["amount"]:
                lines.append("You rested. You had no HP to get back.")
            case "effect_applied":
                sign = "-" if p["kind"] == "damage" else "+"
                for_skill = p.get("source") in ("blood_price", "surge", "overdrive")  # The reason is its id.
                lines.append(f"{sign}{p['amount']} HP ({skill(p['reason']) if for_skill else p['reason']})")
            case "downed":
                lines.append("[red bold]Downed[/red bold]")
            case "standing_changed" if data is not None:
                line, means = standing_text.ledger_line(p, data), standing_text.meaning(data, p["entity"])
                lines.append(f"{line} {means}" if explain and means not in explained else line)
                explained.add(means)
            case "standing_changed":
                lines.append(
                    f"Standing with {p['entity']}: {p['delta']:+d}, now {p['value']:+d} ({p['reason']})"
                )
            case "beat_recorded" if p.get("arc"):
                lines += _story_lines(type_, p, data)
            case "beat_recorded" if "job" in p:
                lines.append(f"[bold]Job {p['outcome']}:[/bold] {p['name']} (rank {p['rank']})")
            case "job_progressed":
                lines.append(_job_line(p))
            case "board_posted":
                lines.append(f"New jobs are up on the Tallyhouse board at {p['town']}.")
            case "beat_recorded":
                kind = "Bounty" if "hook_id" in p else "Scene"  # A rival scene has no hook (D-124).
                lines.append(f"[bold]{kind} {p['outcome']}:[/bold] {p['name']}")
            case "rumour_recorded" | "rival_rumoured":
                lines.append(f"Rumour: {p['text']}")
            case "grudge_formed":
                lines.append(f"{foe_name(p['grudge']['name'])} will not forget you.")
            case "grudge_deferred":
                lost = p["cause"] == "lost"
                lines.append(
                    f"{foe_name(p['name'])} {'lost your trail, for now' if lost else 'will be back'}."
                )
            case "grudge_refused":
                lines.append(f"{foe_name(p['name'])} will hear no more talk.")
            case "grudge_ended":
                lines.append(_grudge_end(p))
            case "npc_introduced":
                how = "Heard of" if p.get("heard_of") else "Met"
                lines.append(f"{how}: {p['name']}, {p['role']} (Tier {p['tier']}, {p['disposition']})")
            case str() if type_.startswith("wonder_"):  # D-208.
                lines += [f"[bold]{escape(p['tag'])}[/bold]"] if p["tag"] else []
            case str() if type_.startswith("vow_"):
                lines += _vow_lines(type_, p)
            case str() if type_.startswith("housemate_"):
                lines += _housemate_lines(type_, p)
            case str() if type_.startswith("story_") or type_ == "pass_begun":
                lines += _story_lines(type_, p, data)
            case str() if type_.startswith("beast_"):
                lines += _beast_lines(type_, p, data)
            case "ally_part":
                lines.append(f"{p['by']}: {p['words']}")
            case "ally_trait":
                guard = f"you stand in front of {p['name']}" if p.get("on") else "off"
                does = {"edge": f"{p['name']} gets back a hit", "rally": f"{p['name']} acts again"}
                lines.append(f"{p['trait']}: {does.get(p['kind'], guard)}")
            case str() if type_.startswith("companion_"):
                lines += _companion_lines(type_, p, data)
            case "thing_given":
                lines.append(f"Now with you: {p['name']}. {p['what']}")
            case "thing_gone":
                lines.append(f"No longer with you: {p['name']}")
            case "location_introduced":
                lines.append(f"Found: {p['name']} ({p['region_name']})")
            case "disposition_changed":
                lines.append(f"{p['npc']}: {p['from']} to {p['to']}")
            case "deed_remembered":
                felt = "thinks better of you" if p["delta"] > 0 else "thinks worse of you"
                told = p["text"][:1].lower() + p["text"][1:]
                now = f" Now {p['to'].capitalize()}." if p["to"] != p["from"] else ""
                why = ""
                if p.get("touches"):
                    why = f" They {'care about' if p['size'] > 0 else 'cannot stand'} {p['touches']}."
                full = trust.already_warm(p)
                lines.append(f"{p['npc']} {felt if p['delta'] else 'will remember'}: {told}{why}{now}{full}")
            case "spell_worked" if p["purpose"] == "left":
                pass  # Leave a Spell's own line says it (D-257).
            case "spell_worked":
                lines.append(f"{p['purpose'].capitalize()}: {p['target']} ({p['outcome'].replace('_', ' ')})")
            case "lasting_set":
                holds = "one harm can't hurt you" if p["purpose"] == "endure" else "it waits to be used"
                lines.append(f"{skill(p['skill'])} stays with you: {holds}, until a full rest or a new day")
            case "lasting_spent":
                lines.append(f"{skill(p['skill'])} is spent on this {p['on']}")
            case "lasting_cleared" if p["skills"]:
                lines.append(f"No longer with you: {', '.join(skill(s) for s in p['skills'])}")
            case "all_day_set":
                lines.append(f"{skill(p['skill'])} on {escape(p['target'])} lasts until your next full rest")
                if "ends" in p:
                    lines.append(f"{skill(p['ends'])} no longer lasts that long")
            case "all_day_ended":
                lines.append(f"{skill(p['skill'])} on {escape(p['target'])} is over, after your full rest")
            case "oath_sworn" if "affinity" in p:  # An old save's Dual Offer.
                opened = _element(data, p["affinity"])
                lines.append(f"[bold]Oath sworn:[/bold] {p['oath']}. {opened} rank {p['affinity_rank']}.")
            case "oath_sworn":
                which = "your main Oath" if p["main"] else "a second Oath, which stays Sworn"
                lines.append(f"[bold]Sworn:[/bold] the {p['oath']} to {p['god']}, {which}")
            case "god_noticed":
                lines.append(f"[bold]{p['god']} has noticed you.[/bold]")
            case "oath_offered" if "day" in p:
                offer = f"{p['god']} offers the {p['oath']}"
                if lines and lines[-1] == f"[bold]{p['god']} has noticed you.[/bold]":
                    lines[-1] = f"[bold]{p['god']} has noticed you. {offer}[/bold]"
                else:
                    lines.append(f"[bold]{offer}[/bold]")
            case "oath_refused":
                lapsed = p["reason"] == "left unanswered"
                lines.append(f"The {p['oath']} offer lapsed" if lapsed else f"Refused: the {p['oath']}")
            case "gift_gained" if "item" in p:
                item = data.item_of(p["item"]) if data is not None else None
                grown = (
                    item_detail(item, p["bonus"] - (item.attack_bonus or item.block_percent)) if item else ""
                )
                lines.append(f"Gift: {item.name if item else p['item']} grows: {grown.split(', bound')[0]}")
            case "gift_gained":
                lines.append(f"Gift: {p['gift']}")
            case "oath_level_raised":
                level = str(p["oath_level"]).capitalize()
                god = names["god"].get(str(p.get("god", "")), str(p.get("god", "")))
                lines.append(f"[bold]{level}:[/bold] {god} raises your {p['oath']}".replace("  ", " "))
            case "intents_foreseen" | "intents_scouted" | "intents_set":
                labels = {i.id: i.label for i in data.combat.intents} if data is not None else {}
                seen = ", ".join(labels.get(i, i) for i in p["intents"])
                by = "Omens" if type_ == "intents_foreseen" else p.get("by", "Scouted")
                lines.append(f"{by}: {p['name']} will: {seen}")
            case "exchange_ended":
                regen = p.get("oath_regen", {})
                gained = ", ".join(
                    f"+{regen[k]} {n}"
                    for k, n in (("hp", "HP"), ("mana", "mana"), ("stamina", "stamina"))
                    if regen.get(k)
                )
                if gained:
                    lines.append(f"{gained} ({', '.join(p.get('oath_gifts', [])) or 'Oath gift'})")
                if p.get("struck"):
                    lines.append(f"First strike ({p.get('struck_by', 'Oath gift')}): double damage")
            case "burden_tested" if p["kept"]:
                lines.append(f"Burden kept: the {p['oath']}")
            case "oath_conflict_raised":
                both = " and the ".join(names["oath"].get(o, o) for o in p["oaths"])
                lines.append(f"[bold]Your Oaths clash:[/bold] the {both}. Keep one; the other is breached")
            case "oath_conflict_resolved":
                kept, lost = (
                    names["oath"].get(p["kept"], p["kept"]),
                    names["oath"].get(p["breached"], p["breached"]),
                )
                lines.append(f"Clash: you honoured the {kept} over the {lost}.")
            case "oath_breached":
                lines.append(
                    f"[red bold]Breach:[/red bold] you broke the {p['oath']}. Its gifts are suspended"
                )
            case "oath_restored":
                lines.append(f"[bold]Restored:[/bold] the {p['oath']}. Its gifts return")
            case "hook_registered":
                shown = p["description"] if p.get("known") is None else p["known"]
                lines.append(f"[dim]Consequence noted{f': {shown}' if shown else ''}[/dim]")
            case "actions_suggested" if data is not None:  # A breaking option's price, before it is picked.
                lines += [
                    f"Option {n}, {a['label']}: {breaking_price(data, a['breaks'])}"
                    for n, a in enumerate(p["actions"], 1)
                    if a.get("breaks")
                ]
            case "skill_gained":
                found = ", your own discovery" if p.get("from_discovery") else ""
                if p.get("kit") and data:  # MA.S3b: a core kit skill came with its waking affinity.
                    found = f", comes with {data.affinities.label(p['kit'])}"
                if p.get("town"):
                    found = f", a lesson in {p['town']}"
                if p.get("from_past"):
                    found = f", one lesson from {p['from_past']}"
                lines.append(
                    f"[bold]Skill:[/bold] {skill(p['skill'])} rank {p['rank']} ({p['rarity']}{found})"
                )
            case "skill_changed":
                lines.append(f"[bold]{escape(p['name'])}[/bold] works in a new way now: {escape(p['text'])}")
            case "prices_changed":
                lines.append(f"[bold]New prices:[/bold] {escape(p['text'])}")
            case "feats_told":
                lines.append(f"[bold]Feats:[/bold] {escape(p['text'])}")
            case "deeds_told":
                lines.append(f"[bold]New skills:[/bold] {escape(p['text'])}")
            case "big_deed":
                lines.append(_big_deed(p))
            case "skill_offered" if p.get("deeds"):
                lines.append(f"[bold]Task done:[/bold] {task_page.lower(task_page.LEARN)}")
            case "tasks_begun":
                lines.append(
                    "[bold]Your tasks:[/bold] the Ledger set you small tasks. They count by themselves "
                    "while you play"
                )
            case "task_moved":
                lines.append(f"[bold]Task:[/bold] {task_page.lower(p['name'])}, {p['done']} of {p['of']}")
            case "task_done":
                lines.append(f"[bold]Task done:[/bold] {task_page.lower(p['name'])}")
            case "task_swapped":
                lines.append(f"[bold]New task:[/bold] {task_page.lower(p['name'])}")
            case "bars_changed":
                lines.append(f"[bold]Slower levels:[/bold] {escape(p['text'])}")
            case "speciality_gained" if p["speciality"] in of_peoples:
                lines.append(f"[bold]Your people's skill:[/bold] {of_peoples[p['speciality']]}")
            case "speciality_gained":
                lines.append(f"[bold]Speciality:[/bold] {p['speciality']} rank {p['rank']}")
            case "insight_gained" if not p.get("quiet"):  # Before D-258.
                lines.append(f"[bold]Insight:[/bold] {skill(p['skill'])} reached insight {p['level']}")
            case "growth_told":
                lines.append(f"[bold]Skills grow:[/bold] {escape(p['text'])}")
            case "growth_offered" if data is not None and p.get("old"):
                old = skill_growth.way_name(data, p["old"])
                lines.append(f"[bold]Growth:[/bold] {skill(p['skill'])} may trade {old} for a way of its own")
            case "growth_offered" if p.get("trade"):
                lines.append(f"[bold]Growth:[/bold] {skill(p['skill'])} may trade Stronger for another way")
            case "growth_offered" if p.get("ask") == skill_growth.FORGET:
                lines.append(
                    f"[bold]Growth:[/bold] {skill(p['skill'])} knows too many kinds. Choose one to forget"
                )
            case "growth_offered" if p.get("ask"):
                lines.append(f"[bold]Growth:[/bold] {skill(p['skill'])} can be rewritten. Choose how")
            case "way_answered" if data is not None and p.get("rewritten"):
                way = p["rewritten"]
                grower = next((s for s in data.skills if s.id == p["skill"]), None)
                lines.append(
                    f"[bold]Growth:[/bold] {skill(p['skill'])}, until your next full rest: "
                    f"{skill_growth.way_name(data, way)}. {skill_growth.way_text(data, way, grower)}"
                )
            case "growth_offered":
                lines.append(f"[bold]Growth:[/bold] {skill(p['skill'])} is ready to grow. Choose how")
            case "growth_chosen" if data is not None:
                more = p.get("affinity") or p.get("tied")
                way = p["way"] + (f":{more}" if more else "")
                grower = next((s for s in data.skills if s.id == p["skill"]), None)
                lines.append(
                    f"[bold]Growth:[/bold] {skill(p['skill'])}: {skill_growth.way_name(data, way)}. "
                    f"{skill_growth.way_text(data, way, grower)}"
                )
            case "evolution_picked":
                place = "first" if p["place"] == 1 else "second"
                lines.append(f"[bold]Evolution:[/bold] {skill(p['skill'])} is the {place} skill you pick")
            case "skill_evolved" if data is not None and (row := evolutions.row_of(data, p["evolution"])):
                whose = " and ".join(skill(s) for s in p["skills"])
                lines.append(f"[bold]Evolution:[/bold] {whose}: {row.name}. {evolutions.text(row)}")
            case "evolution_stat":
                lines.append(f"[bold]Evolution:[/bold] {p['stat'].capitalize()} +{p['bonus']}")
            case "skill_named":
                lines.append(f"[bold]Skill named:[/bold] {skill(p['skill'])} is now {escape(p['name'])}")
            case "foe_spared":
                lines.append(escape(p.get("tag") or f"{p['name']} is beaten and left alive"))
            case "skill_invented":
                made = p["skill"]
                lines.append(f"[bold]Invented:[/bold] {made['name']} ({made['rarity']} {made['form']})")
            case "discovery_offered" if "tier" not in p:
                lines.append(f"[bold]Offered:[/bold] your own new skill, {skill(p['skill'])}")
            case "discovery_offered":
                lines.append(f"[bold]Discovery:[/bold] your practice opens a new skill, {skill(p['skill'])}")
            case "skill_offer_declined":
                lines.append(f"Skills turned down: {', '.join(skill(s) for s in p['skills'])}")
            case "discovery_declined":
                lines.append(f"Discovery declined: {skill(p['skill'])}")
            case "branch_offered":
                named = [_branch_name(data, b) for b in p["options"]]
                lines.append(
                    f"[bold]Branch:[/bold] {_element(data, p['affinity'])} opens into {' or '.join(named)}"
                )
            case "branch_chosen":
                picked = _branch_name(data, p["branch"])
                lines.append(f"[bold]Branch:[/bold] {picked}, a branch of {_element(data, p['affinity'])}")
            case "path_offered":
                named = [path_name(data, o) for o in p["options"]]
                lines.append(f"[bold]Path:[/bold] choose {' or '.join(named)}, yours for good")
            case "path_chosen":
                lines.append(f"[bold]Path:[/bold] {path_name(data, p['path'])}")
            case "affinity_values_set":  # The rite (MA.S1): awake values only, never the hidden ones (J2).
                rite = next((q.rite for q in data.peoples if q.id == p.get("people")), "") if data else ""
                read = ", ".join(f"{_element(data, a)} {v}" for a, v in p["awake"].items())
                sign = " It marks one line twice, and does not say why." if p.get("fated") else ""  # D-206
                lines.append(f"{rite} The Ledger reads: {read}.{sign}".strip())
            case "affinity_woke" if p.get("reason") != "rite":  # The rite's line already names them.
                lines.append(f"[bold]{_element(data, p['affinity'])}[/bold] wakes in you: {p['value']}.")
            case "affinity_value_changed" if p["rank"] is not None:  # Awake only (J2).
                if p["reason"] != "use":
                    lines.append(f"{_element(data, p['affinity'])} rises to {p['value']}.")
                if "from_rank" in p and data is not None:
                    lines.append(_new_rank(p, data))
            case "teacher_named":
                taught = ", ".join(skills.get(s, s) for s in p["skills"])
                lines.append(f"{p['name']} will teach {taught}.")
            case "affinity_raised":
                name, rank = _element(data, p["affinity"]), p["rank"]
                opens = f": your {name} skills can now rise to rank {rank}" if rank > 1 else ""
                lines.append(f"[bold]Affinity:[/bold] {name.lower()} rank {rank}{opens}")
            case "shard_gained":
                kind = "fragment" if p.get("fragment") else "shard"
                what = (
                    skills.get(p["target"], p["target"])
                    if p["kind"] == "skill" and kind == "shard"
                    else _element(data, p["target"])
                )
                lines.append(f"Shard: {what} {p['kind']} {kind} ({p['rarity']})")
            case "shard_offered":
                offered = ", ".join(skills.get(s, s) for s in p["skills"])
                shown = _element(data, p["element"])
                lines.append(f"[bold]Fused:[/bold] pick a {p['rarity']} {shown} skill: {offered}")
            case "crafted":
                made = p["made"] or "nothing"
                lines.append(f"[bold]Crafted:[/bold] {made} ({p['outcome'].replace('_', ' ')})")
            case "gathered":
                lines.append(f"[bold]Gathered[/bold] ({p['outcome'].replace('_', ' ')})")
            case "profession_xp_gained":
                lines.append(f"+{p['amount']} profession XP ({p['reason']})")
            case "profession_levelled":
                lines.append(f"[bold]Profession level {p['level']}[/bold]")
            case "pools_restored" if not p["stamina"]:
                lines.append(f"Restored {p['mana']} mana ({p['reason']})")
            case "pools_restored":
                lines.append(f"Restored {p['mana']} mana, {p['stamina']} stamina ({p['reason']})")
            case "title_earned":
                lines.append(f"[bold]Title:[/bold] {escape(titles.label(data, payload['title']))}")
            case "injury_gained":
                reason = p["reason"]
                if reason.startswith("overspending "):  # The rest is a skill's id.
                    reason = f"overspending {skill(reason.removeprefix('overspending '))}"
                lines.append(f"[red bold]Injury:[/red bold] {injury_text(p, skills)} ({reason})")
            case "xp_lost":
                lines.append(f"-{p['amount']} XP ({p['reason']})")
            case "trial_step":
                lines.append(f"Trial step {'passed' if p['passed'] else 'failed'}")
            case "trial_fight":
                lines.append(f"You fight {escape(p['foe'])} for your Trial.")
            case "trial_left":
                lines.append("You leave the Trial. Nothing is lost, and it waits for you.")
            case "trial_resolved":
                trial = "Crossing" if p.get("crossing") else "Ascension Trial"
                result = "Yielded" if p.get("yielded") else p["result"].capitalize()
                lines.append(f"[bold]{trial}: {result}[/bold]")
            case "class_evolved":
                lines.append(f"[bold]Class evolved:[/bold] {p['class_id']}, {p['stat']} +{p['bonus']}")
            case "time_advanced":
                lines.append(f"[dim]Time passes ({p['reason']}).[/dim]")
            case "short_rested":
                lead = "Right after the fight" if p.get("quick") else "Short rest"
                lines.append(
                    f"{lead}: +{p['hp']} HP, +{p['mana']} mana, +{p['stamina']} stamina ({p['reason']})"
                )
            case "arrived":
                lines.append(f"[bold]Arrived:[/bold] {p['name']} ({p['region_name']})")
            case "trained":
                lines.append(f"Trained {skill(p['skill'])} for {p['days']} day{'s' if p['days'] > 1 else ''}")
            case "injury_cured":
                by = (
                    skill(p["skill"])
                    if p["skill"]
                    else f"a {p['healer'].replace('_', ' ')}, {format_cp(p['cost_cp'])}"
                )
                lifted = (
                    f"{skill(p['injured_skill'])} +{p['amount']} rank"
                    if p.get("injured_skill")
                    else f"{p['stat']} +{p['amount']}"
                )
                lines.append(f"[bold]Injury cured:[/bold] {lifted} ({by})")
            case "home_bought":
                lines.append(f"[bold]Your home in {p['name']}.[/bold] The place is yours")
            case "retired":
                lines.append(
                    f"[bold]Retired:[/bold] {p['name']}. This story ends here, until you pick it up again"
                )
            case "unretired":
                lines.append(f"[bold]Back in play:[/bold] {p['name']}")
            case "past_character_set":
                lines.append(f"Someone who came before: {p['name']}")
            case "past_visited" if p["ended"] == "dead":
                lines.append(f"Found: the grave of {p['name']}")
            case "home_named":
                lines.append(f"Your home is now called {p['name']}")
            case "home_built":
                lines.append(f"[bold]Built at home:[/bold] {p['name']}")
            case "home_sold":
                lines.append(f"[bold]Sold:[/bold] {p['name']}")
            case "home_harmed":
                lines.append(
                    f"[bold]Harmed at home:[/bold] {p['name']}, shut until you repair it for "
                    f"{format_cp(p['cost_cp'])}"
                )
            case "home_repaired":
                lines.append(f"[bold]Repaired at home:[/bold] {p['name']}")
            case "week_spent":
                days = f"{p['days']} day{'s' if p['days'] > 1 else ''}"
                lines.append(
                    f"[bold]The week is spent:[/bold] {days}"
                    if p["days"] == 7
                    else f"[bold]The week ended early:[/bold] {days}"
                )
            case "lead_found":
                lines.append("[bold]A lead[/bold] on a thread: your next check that follows it gets a bonus")
            case "lead_spent":
                lines.append("Your lead is used")
            case "home_rested":
                lines.append("Rested at home: a bonus on your next plain check")
            case "shrine_recorded":
                lines.append(f"Last shrine: {p['name']}")
            case "clock_advanced":
                was = p.get("was")  # Not on a turn from before MF8.S6.
                eased = was is not None and p["value"] < was
                state = "[bold]has filled[/bold]" if p["filled"] else "eases" if eased else "moves"
                before = f", was {was}" if was is not None else ""
                lines.append(f"{p['name']} {state}: {p['value']} of {p['segments']}{before}")
            case "petition_resolved" if "trial_after" in p:
                when = format_date(date_of(p["trial_after"]))
                god = names["god"].get(str(p.get("god", "")), "The god")
                lines.append(f"The Trial is failed. {god} hears another from {when}")
            case "petition_resolved":
                lines.append(f"Petition {'granted' if p['granted'] else 'not granted'} ({p['reason']})")
            case "fight_started":
                foes = ", ".join(
                    f["name"] + (f" ({_element(data, f['affinity'])})" if f.get("affinity") else "")
                    for f in p["foes"]
                )
                head = "You are back in the fight" if p.get("back") else "A fight begins"
                lines.append(f"[bold]{head}:[/bold] {foes}")
                if p.get("ally") and "tougher" in p:
                    there = [p["ally"]["name"], *(a["name"] for a in p.get("more_allies", ()))]
                    grew = [] if p["tougher"] else ["there is one more foe"]
                    grew += ["the foes are tougher"] if p["tougher"] or len(there) > 1 else []
                    told = there[0] if len(there) == 1 else f"{', '.join(there[:-1])} and {there[-1]}"
                    fight = "fights" if len(there) == 1 else "fight"
                    lines.append(f"{told} {fight} beside you, so {' and '.join(grew)}")
            case "ally_joined":
                lines.append(
                    f"[bold]{p['name']} joins the fight on your side[/bold], so the foes still standing are "
                    "tougher"
                )
            case "ally_left":
                lines.append(f"{p['name']} no longer fights on your side")
            case "creature_learned" if p.get("level"):
                named = p["name"][:1].upper() + p["name"][1:]
                lines.append(
                    f"[bold]{named}: {p['level']}.[/bold] {adds(p['edge'])} on attacks, spells and settling "
                    "aimed at one"
                )
            case "creature_learned" if p["how"] == "study":
                lines.append(f"[bold]Studied:[/bold] {p['name']}")
            case "loot_granted":
                found = found_on(p["source"])
                found = f"the {found[4:]}" if found.startswith("The ") else found
                where = "on or near" if p.get("near") else "from"
                lines.append(f"[bold]Loot[/bold] {where} {found}:")
            case "currency_changed":
                sign = "+" if p["delta_cp"] > 0 else "-"
                lines.append(f"{sign}{coins(abs(p['delta_cp']))} ({found_on(p['reason'])})")
            case "item_changed" if "gives" in p:
                lines.append(_better_gear(p, data))
            case "item_changed" if "improves" in p:
                found = f"[bold]Rare part[/bold] ({found_on(p['reason'])})"
                lines.append(f"{found}. With it you can {escape(improve_words.can(p['improves']))}.")
            case "gear_improved":
                lines.append(_improved(p))
            case "pointed_out":
                lines.append(_pointed_out(p, data))
            case "item_changed":
                sign = "+" if p["quantity"] > 0 else ""
                charm = data.item_of(p["item"]) if data is not None and sign else None
                line = f"{sign}{p['quantity']} {_piece(p)} ({found_on(p['reason'])})"
                if charm is not None and charm.check is not None:  # What it is for, when it comes (D-266).
                    line += f". While you wear it, it helps you {CHARM_HELPS[charm.check]}"
                lines.append(line)
            case "weapon_remembers":  # D-265.
                lines.append(f"{escape(p['weapon'])}: {escape(p['foe'])} is now in its history")
            case "move_noted":  # D-265.
                on = f" on {listed(p['skills'])}" if p["skills"] else f": the {p['thing']}"
                lines.append(f"Clever move noted{on}")
            case "gear_tuned":
                lines.append(f"{p['name']} · {p['summary']}")
            case "gear_selected":
                lines.append(f"Selected another copy of {p['item']}.")
            case "gear_triggered":
                lines.append(f"{p['name']} restores {p['amount']} {p['pool']} · {p['left']} charges left")
            case "item_equipped":
                lines.append(f"Equipped: {_piece(p)} ({p['slot']})")
            case "item_unequipped":
                lines.append(f"Took off the {p['slot']}")
            case "attuned":
                lines.append(f"[bold]Attuned:[/bold] {_element(data, p['element'])}")
            case "trait_used":
                target = f" on {p['foe']}" if p.get("foe") else ""
                lines.append(f"[bold]{p['trait']}[/bold]{target}: once this fight")
            case "weapon_ready":
                lines.append(weapon_magic.said(p))
            case "weapon_left":
                lines.append(f"{p['name']} left your hand: {p['loose']['where']}")
            case "weapon_back":
                lines.append(f"{p['name']} is in your hand again")
            case "skill_spent" if p["cost"]:
                lines.append(f"{skill(p['skill'])}: -{p['cost']} {p['pool']}")
            case "guest_arrived":
                spells = ", ".join(skill(s) for s in payload["skills"])
                spells = f": {spells}" if spells else ""
                lines.append(
                    f"[bold]{escape(p['name'])}:[/bold] {_element(data, p['affinity'])} visits{spells}"
                )
            case "skill_lent":
                lent = f"{skill(p['skill'])} ({_element(data, p['affinity'])})"
                lines.append(f"[bold]{escape(p['name'])}:[/bold] {lent} is yours until the next full rest")
            case "talent_marked" if p.get("tag"):
                lines.append(escape(p["tag"]))
            case "spell_tied" | "wish_made" | "world_marked" if p.get("tag"):
                lines.append(f"[bold]{escape(p['tag'])}[/bold]")  # A rarer ability (D-208).
            case "skill_forgotten":
                lines.append(
                    f"[bold]{escape(p['name'])}:[/bold] {escape(p['skill_name'])} is forgotten for good; "
                    f"you stay up at {p['hp']} HP"
                )
            case "sworn_off":
                lines.append(escape(p["tag"]))
            case "deal_struck":
                lines.append(f"[bold]A deal nobody can break[/bold] with {p['name']}")
            case "truth_told":
                told = f"answers truly: {p['answer']}" if p["answer"] else "will not say, and cannot lie"
                lines.append(f"[bold]{p['name']}[/bold], asked {p['question']}, {told}")
                if p["asks"]:
                    lines.append(f"[bold]{p['name']}[/bold] asks in return: {p['asks']}")
            case "half_right_due":
                pass  # Said with the two things (D-242): alone, it tells of something the player can't find.
            case "half_truth_told":
                by = f"[bold]{escape(p['name'])}:[/bold] you" if p.get("name") else "You"
                lines.append(
                    f"{by} learn two things. One is true and one is false: {escape(p['first'])}. "
                    f"{escape(p['second'])}."
                )
            case "room_won":
                lines.append(
                    f"[bold]{escape(p['name'])}:[/bold] {', '.join(p['people'])} took it the same way"
                )
            case "contact_called":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] {p['npc']}. {escape(p['what'])}")
            case "animal_sent":
                how = "carries your message to" if p["errand"] == "message" else "looks at"
                lines.append(
                    f"[bold]{escape(p['name'])}[/bold] {how} {escape(p['where'])}: {escape(p['what'])}"
                )
            case "friend_made":
                lines.append(
                    f"[bold]{p['talent']}:[/bold] {p['name']} will stand with you in your next fight"
                )
            case "friend_joined":
                lines.append(f"[bold]{p['name']}[/bold] stands with you")
            case "friend_took":
                lines.append(f"[bold]{p['name']}[/bold] takes part of {p['by']}'s blow")
            case "turn_taken_back":
                lines.append(
                    f"[bold]{escape(p['name'])}:[/bold] turn {p['turn']} never happened; only you remember it"
                )
            case "luck_called":
                how = "decides your next check" if p["on"] else "stays put away"
                lines.append(f"[bold]{escape(p['name'])}:[/bold] the roll you kept {how}")
            case "way_found":
                lines.append(
                    f"[bold]{escape(p['name'])}:[/bold] another way past {escape(p['target'])}; "
                    f"it comes out {p['comes_out']}"
                )
            case "mastery_called":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] a master's hand, for this one job")
            case "lesson_offered":
                taught = f"{_element(data, p['affinity'])} hurt you, and can teach you a skill"
                lines.append(f"[bold]{escape(p['name'])}:[/bold] {taught}")
            case "lesson_declined":
                lines.append("Lesson declined")
            case "talent_silenced":
                lines.append(f"[bold]{escape(p['name'])}[/bold] falls silent for {p['days']} days")
            case "spell_held":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] {skill(p['skill'])} is held for a fight")
            case "talent_used" if p["act"] == "release":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] the held spell goes")
            case "block_held" | "talent_borrowed":  # D-257.
                lines.append(escape(p["tag"]))
            case "talent_used" if p["act"] in ("push", "look", "spark"):
                pass  # What it did has a line of its own (D-216).
            case "talent_used" if p["act"] == "row":  # MF7.S11.
                lines.append(f"[bold]{escape(p['name'])}:[/bold] the third gets its best result")
            case "talent_used" if p["act"] == "heal":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] the extra damage heals instead")
            case "talent_used":
                target = f" on {p['foe_name']}" if p.get("foe_name") else ""
                lines.append(f"[bold]{escape(p['name'])}[/bold]{escape(target)}: used this fight")
            case "shade_raised":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] a shade takes the next blow")
            case "wind_caught":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] your next move comes before their blows")
            case "wild_rolled":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] {p['text']}")
            case "skill_refunded":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] +{p['amount']} {p['pool']} back")
            case "last_stand" if p.get("tag"):  # It saved the companion (D-257).
                lines.append(escape(p["tag"]))
            case "pool_paid":
                lines.append(f"[bold]{escape(p['reason'])}:[/bold] -{p['amount']} {p['pool']}")
            case "skill_spent" if p.get("free"):
                by = data.talent_of(p.get("talent")) if data is not None else None
                lines.append(f"{skill(p['skill'])}: free ({by.name if by else 'Talent'})")
            case "talent_offered" if p.get("swap"):
                lines.append(
                    "[bold]The Ledger offers other Talents.[/bold] Swap yours for one, once, or keep it"
                )
            case "talent_offered" if p.get("first"):  # D-261.
                lines.append(
                    "[bold]The Ledger offers you a Talent of your own.[/bold] It is made from your "
                    "affinities, and nobody else ever has it. Pick one of three; "
                    f"{escape(p['was'])} stays with you as a feat"
                )
            case "talent_gift_given":
                lines.append(
                    f"[bold]{escape(p['name'])} brings a gift:[/bold] once a day, outside a fight, you can "
                    f"{escape(p['text'].rstrip('.'))}"
                )
            case "talent_offered" if p.get("adds"):
                lines.append("[bold]The Ledger offers a feat.[/bold] Pick one: it is yours for good")
            case "talent_grown":
                rule = f": {escape(p['text'].rstrip('.'))}" if p.get("text") else ""
                lines.append(f"[bold]{escape(p['name'])} grows[/bold]{rule}")
            case "unique_changed" if p.get("tag"):  # D-261.
                lines.append(escape(p["tag"]))
            case "unique_came":
                first = len(lines)  # It stands before what the change says of itself.
                while first and lines[first - 1].startswith(f"{escape(p['text'])}:"):
                    first -= 1
                lines.insert(first, f"[bold]{escape(p['name'])}:[/bold] {escape(p['text'])} comes")
            case "unique_gift_used":
                lines.append(f"[bold]{escape(p['name'])}:[/bold] you {escape(p['text'])}")
            case "talent_way_used" | "talent_cured" if p.get("tag"):
                lines.append(f"[bold]{escape(p['tag'])}[/bold]")
            case "talent_offered":
                lines.append("[bold]The Ledger offers a Talent.[/bold] Pick one: it is yours for good")
            case "talent_chosen" if data is not None:
                chosen = data.talent_of(p["talent"])
                rule = talents.rule(chosen.kind, dict(chosen.params)).rstrip(".") if chosen else ""
                what = "Feat" if p.get("adds") and not p.get("first") else "Talent"
                lines.append(f"[bold]{what}:[/bold] {p['name']} ({p['rarity'].capitalize()}): {rule}")
            case "talent_named":
                lines.append(f"[bold]Talent named:[/bold] {p['name']}")
            case "talent_swapped" if data is not None:
                new = data.talent_of(p["to"])
                lines.append(f"[bold]Talent swapped:[/bold] now {new.name if new else p['to']}; name it anew")
            case "talent_swap_declined":
                lines.append("[bold]Talent kept[/bold]: the swap offer is gone")
            case "element_lent":
                lines.append(
                    f"[bold]Stolen Weave:[/bold] the next spell is {_element(data, p['element']).lower()}"
                )
            case "gift_used":
                lines.append(f"[bold]Odd Gift:[/bold] {p['purpose']}, {p['target']} (no roll)")
            case "talent_facet_gained" if data is not None:
                lines.append(_facet_line(p, data))
            case "foe_hit":
                lines.append(foe_lines.hit_line(p, _hit_reason(p, data)))
            case "attack_blocked" | "guard_stopped":
                lines.append(f"{p['name']} blocks, so this attack takes no HP from it")
            case "foes_swept" | "foes_turned" | "body_walked":  # Rare skills that act on foes (D-208).
                lines.append(f"[bold]{escape(p['tag'])}[/bold]")
            case "foe_healed":
                lines.append(foe_lines.heal_line(p))
            case "foe_settled" if p["left"]:
                lines.append(foe_lines.settle_line(p))
            case "foe_settled":
                paid = ": you settled with them before, so no experience" if p.get("again") else ""
                lines.append(f"[bold]{p['name']} gives in[/bold]{paid}")
            case "overspend_rolled":
                lines.append(f"Overspent {skill(p['skill'])}: Injury risk {risk_band(p['chance'])}")
            case "backlash_rolled":
                lines.append(_backlash_line(p, data))
            case "weave_cast":  # MA.S4: the changes woven into this one use.
                rows = [data.effect_of(i) for i in p["effects"]] if data is not None else []
                changes = [row.name for row in rows if row is not None] or list(p["effects"])
                woven = skills.get(p["skill"]) or str(p["skill"])
                lines.append(f"Woven: {' + '.join([woven, *changes])}.")
            case "form_applied" if _form_line(p, skills):
                lines.append(_form_line(p, skills) or "")
            case "condition_applied" if p.get("back"):  # A foe that was away (MP2.S9).
                lines.append(p["tag"])
            case "condition_applied" if p.get(
                "tag"
            ):  # A signature's words (D-102): "Burn (1) on the bandit".
                lines.append(f"{p['tag']} on {p['name']}")
            case "condition_applied":
                lines.append(f"{p['name']} is {kept(p)} ({span(p['exchanges'])})")
            case "self_effect_applied" | "extra_move_granted" | "effect_fired":
                lines.append(f"[bold]{p['tag']}[/bold]")
            case "harm_changed" if not p.get("tag"):
                pass  # A part comes off: its HP has a line of its own (MP2.S10).
            case "turn_undone":
                lines.append(f"[bold]{p['tag']}[/bold]")
            case "own_kept" | "own_early" if not p.get("tag"):
                pass  # It is over: the fight's own lines say what came of it (MP3.S13).
            case "own_kept" | "own_early":
                lines.append(escape(p["tag"]))
            case "tricks_told":
                lines.append(
                    "[bold]New:[/bold] in a fight you can use the place, an object or a skill in your own "
                    "way. Say what you do, and you see your modifier first."
                )
            case "trick_done":
                lines += _trick_done(p, data)
            case "own_changed" if not p.get("tag"):
                pass  # A path's own note, with nothing for the player.
            case "rare_offered":
                lines.append("[bold]A rarer ability[/bold] is within reach: choose one, or none")
            case "rare_declined":
                lines.append("Rarer ability declined")
            case "rare_learned":
                ready = "ready" if p["ready"] else "known, not ready"
                lines.append(
                    f"[bold]{p['rarity'].capitalize()} ability:[/bold] {escape(p['name'])} ({ready})"
                )
            case "rare_swap_opened" if p["spare"]:
                lines.append(
                    "You may change which rarer abilities are ready, until the next fight or the next day"
                )
            case "rare_readied":
                out = f", in place of {escape(p['out_name'])}" if "out_name" in p else ""
                lines.append(f"[bold]Ready:[/bold] {escape(p['name'])}{out}")
            case "rare_used":
                lines.append(f"[bold]{escape(p['name'])}[/bold] used")
            case "rare_noted" | "rare_marked" if p.get("tag"):
                lines.append(escape(p["tag"]))
            case "skill_noted" if p.get("tag"):
                lines.append(escape(p["tag"]))
            case "rare_swap_opened" | "rare_noted" | "rare_marked" | "skill_noted":
                pass
            case "start_trimmed":
                if p["skills"]:
                    lines.append(
                        "[bold]Start:[/bold] one skill for each affinity. Learn these in towns instead: "
                        + ", ".join(map(skill, p["skills"]))
                    )
            case "own_swap_opened":
                lines.append("You may choose which 2 paths to carry, until the next fight or the next day")
            case "own_carried":
                lines.append(f"[bold]Paths carried:[/bold] {' and '.join(p['names'])}")
            case (
                "own_changed"
                | "waits_shortened"
                | "count_changed"
                | "shell_changed"
                | "tie_changed"
                | "harm_changed"
                | "body_changed"
                | "ground_changed"
                | "meal_eaten"
                | "casting_begun"
                | "casting_held"
                | "casting_turned"
                | "casting_ended"
            ):
                lines.append(p["tag"])
            case "self_effect_ended" if p.get("stance") or p.get("landed"):  # "The Bear leaves you" (MP.S2).
                lines.append(f"[bold]{p['tag']}[/bold]")
            case "self_effect_ended":
                lines.append(f"[bold]{p['tag']}[/bold]: spent")
            case "sustain_used":
                lines.append(f"[bold]{p['tag']}[/bold]: you stay up at 1 HP")
            case "backlash_cleansed":
                lines.append(f"[bold]{p['tag']}[/bold]: ends {p['ended']}")
            case "blow_strayed" if p.get("tag"):  # The ground made it miss (MP2.S12).
                lines.append(p["tag"])
            case "blow_strayed":
                lines.append(f"{p['name']} is {kept(p)}: its blow strays")
            case "condition_ended":
                lines.append(f"{p['name']} is no longer {kept(p)}")
            case "condition_resisted" if p.get("ground"):
                lines.append(f"{p['ground']} keeps {p['name']} from {kept(p)}")
            case "condition_resisted":
                lines.append(f"{p['name']} shakes off being {kept(p)}")
            case "fight_ended":
                lines.append(f"[bold]The fight ends:[/bold] {_FIGHT_ENDS[p['result']]}")
            case "last_breath":
                lines.append(f"[red bold]Last Breath {p['marks']}[/red bold]")
            case "level_lost":
                lines.append(f"[red]Level lost: now Level {p['level']}[/red]")
            case "reckoning":
                lines.append(
                    f"[red bold]Reckoning {p['count']}.[/red bold] "
                    f"You wake at {p.get('name', 'the last shrine')}."
                )
            case "died":
                lines.append("[red bold]The Ledger closes. This death is final.[/red bold]")
            case _:
                pass
    if named := [str(p["mix"]) for t, p in events if t in ("affinity_woke", "level_up") and "mix" in p]:
        said = beasts.a(named[-1])
        lines.append(
            f"[bold]You are now {said[0].lower()}{escape(said[1:])}.[/bold]"
        )  # Once, the last (D-215).
    return lines


def retire_step(sim: Simulation, words: list[str], step: str) -> str:
    """The player's `retire` command on both play paths (MF.S11): alone it says what it means, `yes` does it
    and `undo` takes it back. Returns the line to show."""
    state, data = sim.state, sim.rules.data
    match [w.lower() for w in words]:
        case []:
            past.refuse_retiring(state)
            undone = f"You can pick this game up again. `{step} yes` retires them."
            return f"{past.retire_terms(state, data)} {undone}"
        case ["yes"]:
            past.retire(sim)
            return f"{state.name} is retired. No turn plays until this game is picked up again."
        case ["undo"]:
            past.unretire(sim)
            return f"{state.name} is back in play."
    raise Rejected(f"`{step}`, `{step} yes` or `{step} undo`")


def retire_card(state: GameState, data: GameData) -> dict[str, str] | None:
    """The page's Retire control, or None where there is nothing to end."""
    if state.dead or data.past is None:
        return None
    if state.retired:
        return {"text": f"{state.name} is retired, and this story has ended. You can pick it up again."}
    return {
        "text": f"End this story while {state.name} lives. A new character may meet them later. You can pick "
        "this game up again whenever you like.",
        "confirm": past.retire_terms(state, data),
        "off": "Not in the middle of a fight." if state.fight is not None else "",
    }


def home_step(sim: Simulation, words: list[str], step: str) -> tuple[list[str], str]:
    """The player's `home` command on both play paths (D-176): what to print, and the line the narrator is
    told, if any. `step` is how this path spells the command. The caller saves what `sim` gained and prints
    its Ledger lines first."""
    state, data = sim.state, sim.rules.data
    verb = [w.lower() for w in words[:1]]
    match [*verb, *(words[1:] if verb == ["name"] else [w.lower() for w in words[1:]])]:
        case []:
            return _home_text(state, data, step), ""
        case ["buy"]:
            home.buy(sim)
            return [f"Name it with {step} name <words>, or build with {step} build <room>."], ""
        case ["name", *rest] if rest:
            home.rename(sim, " ".join(rest))
            return [], ""
        case ["build", room]:
            home.build(sim, room)
            return [], ""
        case ["repair"]:
            home.repair(sim)
            return [], ""
        case ["welcome", ("yes" | "no") as word]:
            return [], home.answer(sim, word == "yes")
        case ["part"]:
            return [], home.part(sim)
        case ["sell"]:
            back = format_cp(home.sale_price(state, data))
            return [f"Selling {home.title(state, data)} brings back {back}. To do it: {step} sell yes"], ""
        case ["sell", "yes"]:
            home.sell(sim)
            return [], ""
    raise Rejected(
        "home takes buy, name <words>, build <room>, repair, welcome yes|no, part, sell, or nothing to see it"
    )


def week_step(sim: Simulation, picks: str, go: bool) -> tuple[list[str], str]:
    """The player's `week` command on both play paths (MF.S10): what it warns of, and the line the narrator
    is told. Without `go`, a week with a warning is not taken and the line is empty. The caller saves what
    `sim` gained and prints its Ledger lines."""
    wanted = weeks.plan(sim.state, sim.rules.data, sim.turn, picks)
    if wanted.warns and not go:
        return list(wanted.warns), ""
    weeks.spend(sim, picks)
    return [], weeks.begin_line(sim.state, sim.rules.data)


def _week_text(sim: Simulation) -> list[str]:
    """What a week could be spent on, for `week` with nothing after it."""
    card = weeks.card(sim.state, sim.rules.data, sim.turn)
    if card is None:
        return [f"No week now: {weeks.refusal(sim.state, sim.rules.data, sim.turn)}."]
    out = [f"{card['title']}. {card['cost']}", *card["warns"]]
    for pick in card["picks"]:
        targets = ", ".join(f"{t['id']} ({t['name']})" for t in pick["targets"] or [])
        out.append(f"  {pick['id']}: {pick['off'] or pick['gives']}" + (f" {targets}" if targets else ""))
    return [*out, "To take it: week <pick> <target>; <pick> <target>"]


def _home_text(state: GameState, data: GameData, step: str) -> list[str]:
    card = home.screen(state, data)
    if card is None:
        return ["You have no home. You can buy one in a town with a job board."]
    if "buy" in card:
        could = [f"  You could build: {r['name']}, {r['price']}: {r['gives']}" for r in card["could"]]
        return ["You have no home.", card["pitch"], *could, card["off"] or f"To buy: {step} buy"]
    lines = [f"{card['name']}. {card['sub']}."]
    for r in card["rooms"]:
        pill = f" ({r['pill']})" if r["pill"] else ""
        fix = f" {r['repair']} ({step} repair). {r['off']}".rstrip() if r["repair"] else ""
        lines.append(f"  {r['name']}{pill}: {r['gives']}{fix}")
    for r in card["next"]:
        lines.append(
            f"  To add: {r['name']}, {r['price']} ({step} build {r['id']}): {r['gives']} {r['off']}".rstrip()
        )
    return lines


def _grudge_end(p: dict[str, Any]) -> str:
    """How a foe with a grudge was settled (MF.S7)."""
    name = foe_name(p["name"])
    match p["how"]:
        case "forgotten":
            return f"{name} no longer knows what they held against you."
        case "sated":
            return f"{name} has had enough of you, and lets you be."
        case "rift":
            return f"{name} is gone with its rift."
    return f"Settled: {name} holds no more grudge."


def _job_line(p: dict[str, Any]) -> str:
    """What a job's proof just gained, or the check that failed it."""
    if p["proved"]:
        return f"[bold]Job proved:[/bold] {p['name']} (rank {p['rank']}); any Tallyhouse board pays it."
    if "missed" in p["now"]:
        return f"Job setback: {p['name']} ({p['now']['missed']} failed)"
    left = f"; still to do: {p['left']}" if p.get("left") else ""  # Older saves don't say (D-266).
    return f"Job: {p['name']} moves on{left}"


def _facet_line(p: dict[str, Any], data: GameData) -> str:
    """ "<name> grows (Tier 2): <rule>", the rule worded with the params after the step."""
    found = data.talent_of(p.get("talent"))
    if found is None:
        return f"[bold]Talent grows[/bold] (Tier {p['tier']})"
    rule = talents.rule(found.kind, {"check_bonus": 0, **found.params, **p["params"]}).rstrip(".")
    return f"[bold]{p.get('name') or found.name} grows[/bold] (Tier {p['tier']}): {rule}"


def _talent_choice(sim: Simulation, ask: Ask, console: Console) -> None:
    """The Talent offer, a new character's first pick (D-080 (17)); its name is optional (D-080 (11))."""
    data = sim.rules.data
    talents.ensure_talent_offer(sim)  # Each turn starts here, so old saves get their offer too (magic S2).
    if sim.state.talent_offers:
        offered = [data.talent_of(o) for o in sim.state.talent_offers]
        labels = [
            (o.id, f"{o.name} ({talents.rarity_word(o)}): {talents.rule(o.kind, dict(o.params))}")
            for o in offered
            if o is not None
        ]
        if talents.swap_open(sim.state):  # The one swap for an older Talent (D-079, D-207).
            labels.append(("keep", "Keep the Talent you have"))
            title = "Swap your Talent for one of three, once"
        else:
            title = "The Ledger offers a Talent, yours for good"
            if sim.state.talent_adds:
                title = "A new feat: one of three, yours for good"
            if sim.state.talent_first:  # D-261.
                title = "Your own Talent, made from your affinities: one of three, yours for good"
        talents.choose_talent(sim, _pick(ask, console, title, labels))


def _player_choices(sim: Simulation, ask: Ask, console: Console) -> None:
    """Choices that belong to the player, asked as soon as they are due."""
    data = sim.rules.data
    unfinished = sim.state.needs_class or sim.state.needs_profession or needs_attunement(sim.state, data)
    if sim.turn > 1 and quiet.danger(sim.state) and not unfinished:  # It waits for the danger's end (D-266).
        return
    _talent_choice(sim, ask, console)
    offer_missed_picks(sim)  # An old save's missed class skill pick (D-080 (13)).
    while sim.state.talent_offers:  # One more for each level that brought one (D-257).
        _talent_choice(sim, ask, console)
        talent_growth.offer(sim)
    if sim.state.needs_class:
        console.print(
            Panel("The Ledger opens: a page in your own handwriting that you do not remember writing.")
        )
        classes = [(c.id, f"{c.name}: {c.primary} / {c.secondary}") for c in data.classes]
        choose_class(sim, _pick(ask, console, "Choose your class", classes))
    trait = trait_of(sim.state, data)
    if trait is not None and needs_attunement(sim.state, data):
        elements = [(e, data.affinities.label(e)) for e in trait.attunements]
        choose_attunement(sim, _pick(ask, console, f"{trait.name}: choose your element", elements))
    if sim.state.needs_profession:
        professions = [(p, p) for p in data.professions.all()]
        choose_profession(sim, _pick(ask, console, "Choose your profession", professions))
    while sim.state.free_points > 0:
        allocate_point(sim, _pick(ask, console, "Place your free point", [(s, s) for s in STATS]))
    if sim.state.path_offers:  # Before the skills: the held-back skill offers come with the pick.
        paths = [(o, f"{path_name(data, o)}: {path_style(data, o)}") for o in sim.state.path_offers]
        choose_path(sim, _pick(ask, console, "Your path: one of three, yours for good", paths))
    names = known_skills(sim.state, data)
    while sim.state.skill_offers:
        options = [(o, f"{names[o].name} ({names[o].rarity})") for o in open_offer(sim.state)]
        if can_decline(sim.state):
            options.append((DECLINE, "Learn none"))
        pick_skill(sim, _pick(ask, console, skill_offer_title(sim.state, data), options))
    if sim.state.discovery_offer is not None:
        found = names[sim.state.discovery_offer]
        options = [(found.id, f"{found.name} ({found.rarity}, {found.form})"), (DECLINE, "Decline")]
        choose_discovery(sim, _pick(ask, console, "Your practice opens a new skill", options))
    if sim.state.lesson_offer:
        options = [
            (o, f"{names[o].name} ({names[o].rarity}, {names[o].form})") for o in sim.state.lesson_offer
        ]
        legend_rolls.choose_lesson(
            sim, _pick(ask, console, legend_rolls.LESSON_TITLE, [*options, (DECLINE, "Learn none")])
        )
    if sim.state.rare_offer:
        options = [
            (r.id, f"{r.name} ({r.rarity.capitalize()}): {r.text} Limit: {r.limit}.")
            for i in sim.state.rare_offer
            if (r := rare.row(data, i)) is not None
        ]
        rare.choose(sim, _pick(ask, console, rare.TITLE, [*options, (rare.DECLINE, "Learn none")]))
    while ways := talent_growth_cards.options(sim.state, data):  # D-257.
        grown = [(o["id"], f"{o['name']}: {plain(o['about']['lead'])}") for o in ways]
        talent_growth.choose(sim, _pick(ask, console, talent_growth_cards.TITLE, grown))
    skill_growth.offer(sim)
    while sim.state.growth_offer is not None:  # D-258.
        grown = [
            (o["id"], f"{o['name']}: {plain(o['about']['lead'])}")
            for o in growth_cards.options(sim.state, data)
        ]
        skill_growth.choose(sim, _pick(ask, console, growth_cards.title(sim.state, data), grown))
    while asked := next(iter(evolution_cards.groups(sim.state, data)), None):  # D-327.
        rows = [
            (o["id"], f"{o['name']}: {plain(o['about']['lead'])}" if "about" in o else o["name"])
            for o in asked["options"]
        ]
        evolution_cards.COMMANDS[asked["kind"]](sim, _pick(ask, console, asked["title"], rows))
    if sim.state.branch_offers:
        branch_list = [b for b in (branch_of(data, o) for o in sim.state.branch_offers) if b is not None]
        picks = [(b.id, f"{b.name}: {branch_rule(b, data)}") for b in branch_list]
        choose_branch(sim, _pick(ask, console, "Your affinity branches", picks))
    if sim.state.needs_evolution:
        evolved = [(e.id, e.name) for e in evolution_options(sim.state, data)]
        choose_evolution(sim, _pick(ask, console, "Choose your evolved class", evolved))
    _talent_choice(sim, ask, console)  # An old timeline's offer comes once it has a class.


def _trick_done(p: dict[str, Any], data: GameData | None) -> list[str]:
    """What a trick did that no other line says, and what it used up for the fight (D-254)."""
    trick, rows = p["trick"], data.fight_tricks.results if data is not None and data.fight_tricks else {}
    done = [rows[r] for r in (trick["result"], trick["then"]) if r in rows]
    said = [f"[bold]{r.now[0].upper()}{r.now[1:]}:[/bold] {r.says}" for r in done if not r.on_foe and r.says]
    names = {s.id: s.name for s in data.skills} if data is not None else {}
    skill = names.get(trick["skill"], trick["skill"] or "")
    parts = [f"the {trick['thing']}" if trick["thing"] else "", skill, *(r.used for r in done)]
    used = [escape(part) for part in parts if part]
    return [*said, f"[bold]Used up for this fight's tricks:[/bold] {', '.join(used)}"]


def _show(outcome: TurnOutcome, console: Console, data: GameData | None = None) -> None:
    console.print(Panel(Markdown(outcome.narration), border_style="red" if outcome.is_fallback else "blue"))
    for line in ledger_lines(outcome.events, data):
        if line not in outcome.narration:  # A check the narrator placed in the story is already on screen.
            console.print(f"  {line}")
    for line in story_cards.end_lines(outcome.state, data, outcome.events) if data is not None else []:
        console.print(line, markup=False, highlight=False)


def promised(state: GameState, world: World, action: Action) -> str:
    """What the action would take from its foe, to go after its modifier; empty when nothing or unknown."""
    short = foe_lines.promise(state, rules_for(world), action.check).short
    return f" · {short}" if short else ""


def move_price(state: GameState, world: World, action: Action) -> str:
    """What the skill of a fight move takes, to go after its modifier: " · 12 mana" (MF11.S5d). Empty for a
    move with no price; a weave says its own (`woven_choice`), and so does the card of a rarer ability."""
    check = action.check
    if state.fight is None or not check or not check.get("skill") or check.get("weave"):
        return ""
    if "move" not in check:
        return ""
    assert world.data is not None
    try:
        price = skill_price(state, world.data, FightMove.model_validate(check))
    except (Rejected, ValidationError):  # An old suggestion that no longer fits says no price.
        return ""
    return f" · {price}" if price else ""


def odds_text(state: GameState, world: World, action: Action) -> str:
    """The character's modifier on a suggested action, from the same sum as the roll (D-036, D-259)."""
    assert world.data is not None
    return "" if action.check is None else f" {modifier(state, world.data, action.check).mark}"


def menu_tag(state: GameState, world: World, action: Action) -> str:
    """The brackets before a fight choice in a terminal: "[FLAME BOLT · Intellect +6 · 106 damage]"."""
    odds = odds_text(state, world, action) + promised(state, world, action) + move_price(state, world, action)
    odds = odds.strip(" ·")
    if not action.tag:
        return f"[bold]\\[{odds}][/bold] " if odds else ""
    named = "" if odds.lower().startswith(f"{action.tag.lower()} ") else action.tag.upper()
    return f"[bold]\\[{' · '.join(filter(None, [named, odds]))}][/bold] "


def modifier_lines(state: GameState, world: World, check: dict[str, Any], *, whole: bool = True) -> list[str]:
    """A roll's modifier for a terminal: the sum unless it stands above already, its parts, and the rest."""
    assert world.data is not None
    mine = modifier(state, world.data, check)
    return [*([mine.sum] if whole else []), *mine.lines()]


def show_fight(state: GameState, world: World, console: Console) -> None:
    """Each foe's intent comes from the engine, so the player always sees it (D-014, GAME-04)."""
    assert world.data is not None
    if state.fight is None:
        return
    console.print(f"[bold]Exchange {state.fight.exchange}[/bold]")
    state = foe_hp.current(state, world.data)
    assert state.fight is not None
    for foe in state.fight.standing:
        shown = intent_label(world.data, foe.intent, foe.kind)
        row = foe_lines.hp_row(state, world.data, foe, 0)
        blow = f", you lose {row['blow']} HP" if row["blow"] else ""
        console.print(
            f"  {foe.name} (Tier {foe.tier}, {foe.hp}/{foe.max_hp} HP) shows {shown}{blow}", highlight=False
        )
    data = world.data
    if (
        on_you := answers.chips(state, data)
        + casting.chips(state)
        + own.chips(state, data)
        + rare_foes.chips(state)
        + rare_field.chips(state, data)
    ):
        console.print(f"  You: {'; '.join(on_you)}", highlight=False)
    console.print(f"  {in_hand.by_the_moves(state, data)}", highlight=False, markup=False)
    if (now := unique_cards.now_row(state, data)) is not None:
        console.print(f"  {escape(now['name'])}: {escape(now['says'])}", highlight=False)
    first = companion.fight_card(state, world.data)
    for ally in [*([first] if first is not None else []), *allies.cards(state, world.data)]:
        shown = f"{ally['state']}) {ally['next']}" if ally["next"] else f"{ally['state']})"
        console.print(f"  [green]{escape(ally['name'])}[/green] ({ally['style']}, {shown}")
    if state.downed:
        brings = last_breath_brings(state, rules_for(world))
        console.print(f"  [red bold]You are Downed.[/red bold] Last Breaths: {state.last_breath}. {brings}")


def _show_actions(state: GameState, world: World, console: Console) -> None:
    assert world.data is not None
    console.print(status_line(state))
    show_fight(state, world, console)
    if (now := tier_cards.trial_now(state, rules_for(world))) is not None:
        console.print(f"[bold]{now['line']}[/bold]")
        for row in now["ways"]:
            console.print(f"  {row['label']} ({row['odds']}): type [bold]trial {row['id']}[/bold]")
            if row.get("rule"):
                console.print(f"     [dim]{escape(row['rule'])}[/dim]")
    elif state.trial_ready and state.trial_recovery:
        console.print(recovery_line(state))
    elif state.trial_ready and state.fight is None:  # Never in a fight, where it is refused (D-223).
        console.print(
            f"[bold]Your {trial_name(state)} is ready.[/bold] "
            "Type [bold]trial[/bold] when you choose to face it."
        )
    if state.fight is None:
        return  # No menu outside a fight: the scene's closing thought carries the choices (D-050).
    for number, action in enumerate(state.suggested, 1):
        console.print(
            f"  {number}. {menu_tag(state, world, action)}{escape(action.label)}{menu_price(world, action)}"
        )
        if action.check is not None and world.data is not None:
            for line in modifier_lines(state, world, action.check, whole=False):
                console.print(f"     {escape(line)}")
            for line in trick_lines(state, rules_for(world), action.check):
                console.print(f"     {escape(line)}")


def breaking_option(state: GameState) -> int | None:
    """The number of the suggested action that breaks an Oath, if any (at most one, Oath S5)."""
    return next((n for n, a in enumerate(state.suggested, 1) if a.breaks), None)


def menu_price(world: World, action: Action) -> str:
    """A fight menu line's price for an action that breaks an Oath."""
    if action.breaks is None or world.data is None:
        return ""
    return f" [red]({escape(breaking_price(world.data, action.breaks))})[/red]"


_CLASH_FIRST = "[yellow]Your Oaths clash: keep one by its number first. There is no third way.[/yellow]"


def offer_start(state: GameState) -> int:
    """The Dual Offer's first number: after a fight's moves, or 1 when no list is shown (D-050)."""
    return len(state.suggested) + 1 if state.fight is not None else 1


def inspect_option(state: GameState, world: World, rest: str, page: bool = False) -> str:
    """Everything known about one option, without using game time. The `page` shows its label and modifier
    already, so it gets only the rest."""
    if not rest.strip():
        return "Name an option, such as inspect 2."
    number = int(rest) if rest.isdecimal() else 0
    if not 1 <= number <= len(state.suggested):
        return f"There is no option {rest}."
    action = state.suggested[number - 1]
    lines = [] if page else [f"[bold]{escape(action.label)}[/bold]"]
    if action.check is None:
        lines.append("No roll.")
        lines += [spell] if world.data and (spell := first_spell(state, world.data, action)) else []
    else:
        assert world.data is not None
        check = own_stat(state, world.data, action.check)
        if not page:
            lines += [escape(line) for line in modifier_lines(state, world, check)]
        if full := foe_lines.promise(state, rules_for(world), check).full:
            lines.append(escape(full))
        lines += [escape(line) for line in trick_lines(state, rules_for(world), check)]
        if check.get("stakes"):
            lines.append(f"At stake: {escape(str(check['stakes']))}")
    shown_above = {*STATS, (action.check or {}).get("skill")}
    if action.tag and action.tag.lower() not in shown_above:
        lines.append(f"Rests on: {action.tag}")
    if action.cost:
        lines.append(f"Cost or risk: {action.cost}")
    return "\n".join(lines)


def offer_choices(state: GameState, world: World) -> list[tuple[str, str]]:
    """The Oath choices only the player makes, as (choice id, label): an old save's Dual Offer, or the
    offers gods make on notice (D-059), then someone's offer to come along (MF.S6) or move in (MF.S8). Ids
    carry no spaces: `<oath>`, `<oath>:<weapon|shield>`, `refuse:<oath>`, `companion:<yes|no>`,
    `housemate:<yes|no>`, `beast:<yes|no|trick id>`, `story:<yes|no>`, `vow:<swear|leave|finish|carry>`."""
    assert world.data is not None
    gods = {g.id: g for g in world.data.gods}
    oaths = {o.id: o for o in world.data.oaths}
    choices: list[tuple[str, str]] = [
        (f"clash:{c['id']}", c["label"]) for c in clash_choices(state, world.data)
    ]  # An open Oath clash (M4.S5): keep one, the other is breached.
    if not state.offer_resolved:
        choices += [
            (g, f"Swear the {oaths[gods[g].first_oath].name} to {gods[g].name}") for g in state.opening_gods
        ]
        choices.append(("refuse", "Refuse both gods"))
    for oath_id in state.offered_on:
        oath = oaths[oath_id]
        swear = f"Swear the {oath.name} to {gods[oath.god].name}"
        if any(g.kind == "item" for g in oath.gifts.sworn):
            choices += [
                (f"{oath_id}:weapon", f"{swear}, and take the blade"),
                (f"{oath_id}:shield", f"{swear}, and take the shield"),
            ]
        else:
            choices.append((oath_id, swear))
        choices.append((f"refuse:{oath_id}", f"Refuse the {oath.name}"))
    choices += [(i, label) for i, label, _ in companion.offer_choices(state, world.data)]
    choices += [(i, label) for i, label, _ in home.offer_choices(state, world.data)]
    choices += [(i, label) for i, label, _ in beasts.offer_choices(state, world.data)]
    choices += [(i, label) for i, label, _ in stories.offer_choices(state, world.data)]
    vow = vows.card(state, world.data)  # The player's own vow, once nothing else waits (MF.S9).
    choices += [(f"vow:{c['id']}", c["label"]) for c in vow["choices"]] if vow else []
    return choices


def offer_terms(state: GameState, world: World) -> dict[str, str]:
    """Each Oath choice in plain words; the gods' voices stay oblique (D-033). Only Sworn gifts show
    before they are reached (owner, Oath S2 form)."""
    assert world.data is not None
    data = world.data
    gods = {g.id: g for g in data.gods}
    oaths = {o.id: o for o in data.oaths}
    terms = {"refuse": _REFUSE_TERMS}
    terms |= {f"clash:{c['id']}": f"{c['rule']}. {c['terms']}" for c in clash_choices(state, data)}
    for god in state.opening_gods:
        oath = oaths[gods[god].first_oath]
        terms[god] = f"Gift: {oath.perk}. Burden: {oath.burden}."
    refusal = data.rewards.oath.refusal_days
    for oath_id in state.offered_on:
        oath = oaths[oath_id]
        burden = f"Burden: {oath.burden}."
        terms[oath_id] = "Sworn gives: " + "; ".join(g.text for g in oath.gifts.sworn) + f". {burden}"
        boon = next((g for g in oath.gifts.sworn if g.kind == "item"), None)
        if boon is not None:
            moved = {
                slot: f"; your {gear.called(state, item)} goes to the pack"
                for slot, held in state.equipped.items()
                if (item := data.item_of(held)) is not None
            }
            for pick, slot in (
                ("weapon", "equipped now" + moved.get("weapon", "")),
                ("shield", "worn now" + moved.get("armour", "")),
            ):
                item = data.item_of(str(boon.params[pick]))
                assert item is not None
                terms[f"{oath_id}:{pick}"] = f"{item.name}: {item_detail(item)}, {slot}. {burden}"
        terms[f"refuse:{oath_id}"] = (
            f"No penalty. {gods[oath.god].name} may offer again after another witnessed deed, "
            f"at most once in {refusal} days."
        )
    terms |= {i: text for i, _, text in companion.offer_choices(state, data)}
    terms |= {i: text for i, _, text in home.offer_choices(state, data)}
    terms |= {i: text for i, _, text in beasts.offer_choices(state, data)}
    terms |= {i: text for i, _, text in stories.offer_choices(state, data)}
    vow = vows.card(state, data)
    if vow is not None:
        yes, no = (f"vow:{c['id']}" for c in vow["choices"])
        terms[yes] = f"{vow['vow']} " + " ".join(f"{k}: {t}" for k, t in vow["terms"])
        terms[no] = vow["foot"]
    return terms


def item_detail(item: Item, growth: int = 0) -> str:
    """An item's effect in words; worth is left out for an Oath's item, which is never sold. `growth` is
    what a forged boon gains from its Oath's level (D-059)."""
    parts = [
        f"{adds(item.attack_bonus + growth)} on attacks" if item.attack_bonus else "",
        f"blows {item.block_percent + growth} points softer" if item.block_percent else "",
        f"heals {item.heal_percent}% of max HP" if item.heal_percent else "",
        f"restores {item.mana_percent}% of max mana" if item.mana_percent else "",
        f"restores {item.stamina_percent}% of max stamina" if item.stamina_percent else "",
        f"{adds(item.check_bonus)} on {item.check} checks while worn"
        + (", outside fights" if item.keepsake else "")
        if item.check
        else "",
        "bound to your Oath, never sold or dropped"
        if item.oath_item
        else "worth no coin"
        if item.keepsake
        else f"worth {format_cp(item.value_cp)}",
    ]
    return ", ".join(p for p in parts if p)


def settle_offer(sim: Simulation, choice: str) -> str:
    """Make one Oath choice from `offer_choices` and return the line the narrator is told."""
    data = sim.rules.data
    if choice.startswith("clash:"):
        return settle_clash(sim, choice.removeprefix("clash:"))
    if choice.startswith("companion:"):
        return companion.answer(sim, choice == "companion:yes")
    if choice.startswith("beast:"):
        word = choice.removeprefix("beast:")
        return tell_beast(sim, [word] if word in ("yes", "no") else ["trick", word])
    if choice.startswith("story:"):
        return stories.answer(sim, choice == "story:yes")
    if choice in ("vow:swear", "vow:leave"):
        vows.answer(sim, choice == "vow:swear")
        return ""  # The scene that holds the vow is already told.
    if choice in ("vow:finish", "vow:carry"):
        vows.answer_end(sim, choice == "vow:finish")
        return ""  # Their next move for it makes the last roll.
    if choice.startswith("housemate:"):
        return home.answer(sim, choice == "housemate:yes")
    if choice == "refuse" or (sim.state.opening_gods and not sim.state.offer_resolved):
        result = resolve_offer(sim, choice)
        if result["sworn"]:
            return (
                f"[I swear the {result['sworn']} Oath to {choice}. The Ledger opens. Narrate the aftermath.]"
            )
        return "[I refuse both gods and stay Unwritten. Narrate the aftermath.]"
    verb, _, oath_id = choice.partition(":")
    if verb == "refuse":
        refuse(sim, oath_id)
        oath = oath_of(data, oath_id)
        assert oath is not None
        return f"[I refuse the {oath.name}. Narrate the moment, and how the god takes it.]"
    oath_id, pick = verb, oath_id or None
    swear(sim, oath_id, pick)
    oath = oath_of(data, oath_id)
    assert oath is not None
    god = next(g.name for g in data.gods if g.id == oath.god)
    taken = f", and take {god}'s {'blade' if pick == 'weapon' else 'shield'}" if pick else ""
    return f"[I swear the {oath.name} to {god}{taken}. Narrate the swearing and what changes.]"


def tell_vow(sim: Simulation, words: list[str]) -> str:
    """The player's word on an open vow of their own. `drop <n>` names the price and changes nothing; `drop
    <n> yes` gives it up. `finish <n>` ends one early once its deed is done; `carry <n>` takes that back.
    Returns what to tell them; the Ledger lines say the rest."""
    if len(words) == 2 and words[0] in ("finish", "carry") and words[1].isdigit():
        vows.answer_end(sim, words[0] == "finish", int(words[1]))
        return ""
    if (
        len(words) not in (2, 3)
        or words[0] != "drop"
        or not words[1].isdigit()
        or words[2:] not in ([], ["yes"])
    ):
        raise Rejected("say drop, finish or carry and the vow's number, such as `vow drop 1`")
    vow = vows.find(sim.state, int(words[1]))
    if vow is None:
        held = ", ".join(f"{v.id} “{v.words}”" for v in sim.state.vows) or "none"
        raise Rejected(f"there is no open vow {words[1]}; open: {held}")
    cost = f"Giving up “{vow.words}” costs you: {vows.drop_price(sim.state, vow)}."
    if len(words) == 2:
        return f"{cost} Nothing has changed yet; `vow drop {vow.id} yes` does it."
    vows.drop(sim, vow.id)
    return cost


def tell_companion(sim: Simulation, word: str) -> str:
    """The player's word on their companion: yes or no to an offer, part, or an order in a fight. Returns the
    line the narrator is told, or nothing for an order."""
    if word in ("yes", "no"):
        return companion.answer(sim, word == "yes")
    if word == "part":
        return companion.part(sim)
    if word in ("trait", "trait-off"):  # The class trait that helps them (MF.S6c).
        ally_parts.use_trait(sim, word == "trait")
        return ""
    act, _, place = word.partition("@")  # `strike@2` is for the second beside the character (MF22.S14).
    companion.order(sim, act, int(place) if place else None)
    return ""


def tell_beast(sim: Simulation, words: list[str]) -> str:
    """The player's word on their beast (MF.S6c): yes or no to an offer, name <name>, trick <id>, wait or
    call. Returns the line the narrator is told, or nothing when it needs no turn."""
    match words:
        case ["yes" | "no"]:
            return beasts.answer(sim, words[0] == "yes")
        case ["name", *name] if name:
            beasts.name(sim, " ".join(name))
        case ["trick", trick]:
            beasts.teach(sim, trick)
        case ["wait"]:
            beasts.wait(sim)
        case ["call"]:
            beasts.call(sim)
        case _:
            raise Rejected("say yes, no, name <name>, trick <id>, wait or call")
    return ""


def spoken_choice(line: str, state: GameState, world: World) -> str | None:
    """Which offer choice a typed line seems to make; the game asks before acting on it."""
    assert world.data is not None
    lowered = line.lower()
    if "?" in lowered:
        return None
    if re.search(r"\brefuse\b.*\b(both|all|you)\b", lowered):
        return "refuse"
    if not re.search(r"\b(swear|accept)\b", lowered):
        return None
    gods = {g.id: g for g in world.data.gods if g.id in state.opening_gods}
    oaths = {o.id: o.name.lower() for o in world.data.oaths}
    named = [g.id for g in gods.values() if g.name.lower() in lowered or oaths[g.first_oath] in lowered]
    return named[0] if len(named) == 1 else None


class Game:
    """One play session. The database is the save: every turn commits before the next prompt."""

    def __init__(
        self,
        db: Database,
        tid: str,
        world: World,
        rules: Rules,
        config: Config,
        client: LLMClient,
        ask: Ask,
        console: Console,
    ) -> None:
        self.db = db
        self.tid = tid
        self.world = world
        self.rules = rules
        self.config = config
        self.client = client
        self.ask = ask
        self.console = console
        self.state = db.load_state(tid)
        self.locks: dict[str, dict[str, Any]] = {}  # This turn's stat locks (D-050), in memory only.
        self.locks_turn = 0

    def _command_sim(self) -> Simulation:
        rng = RngStreams.from_state(self.db.rng_state(self.tid), self.db.seed(self.tid))
        return Simulation(self.state, rng, self.rules, self.db.last_turn(self.tid) + 1)

    def _commit_commands(self, sim: Simulation) -> None:
        beasts.settle(sim, story=False)
        companion.settle(sim, story=False)
        vows.settle(sim, story=False)
        home.settle(sim, story=False)
        tasks.settle(sim, story=False)
        titles.settle(sim, award=False)
        stories.settle(sim, story=False)
        pace.between(sim)
        mark_due(sim)
        release(sim)
        if sim.events:
            self.db.commit_events(self.tid, sim.turn, sim.events, sim.rng.state())
        self.state = sim.state

    def player_choices(self) -> None:
        sim = self._command_sim()
        _player_choices(sim, self.ask, self.console)
        self._commit_commands(sim)

    def _take(
        self,
        player_input: str,
        turn: int,
        chosen_check: dict[str, Any] | None,
        previewed: bool,
        breaks: str | None = None,
        trial: Literal["", "open", "fight"] = "",
        first: Sequence[tuple[str, dict[str, Any]]] = (),
    ) -> TurnOutcome:
        with self.console.status("The world answers..."):
            return take_turn(
                self.client,
                self.world,
                self.rules,
                self.state,
                self.db.rng_state(self.tid),
                self.db.recent_turns(self.tid, history_window(turn - 1, self.config.recent_turns)),
                player_input,
                turn,
                max_rounds=self.config.max_tool_rounds,
                max_retries=self.config.max_tool_retries,
                violence=self.config.violence,
                chosen_check=chosen_check,
                seed=self.db.seed(self.tid),
                locks=self.locks,
                previewed=previewed,
                first=first,
                reroll_ask=lambda text: self.ask(f"{text} (y/n) ").strip().lower() in ("y", "yes"),
                dare=self.dares,
                breaks=breaks,
                owed=scenes.owed(self.db, self.tid, self.world, self.config.scenes_per_chapter),
                memory=memory.layers(self.state, self.world, self.db, self.tid, player_input),
                max_input=self.config.max_input_tokens_per_turn,
                trial=trial,
                told=self.db.told_scenes(
                    self.tid, self.config.recent_turns, fighting=self.state.fight is not None
                ),
            )

    def show_preview(self, check: dict[str, Any], state: GameState | None = None) -> None:
        """A check's card before it rolls: what is seen, the modifier, what is at stake (NAR-08, D-259)."""
        assert self.world.data is not None
        state = state or self.state
        self.console.print(f"Preview: {escape(preview_text(state, self.world.data, check))}")
        for line in modifier_lines(state, self.world, check):
            self.console.print(f"  {escape(line)}")
        for line in woven_lines(state, self.world.data, check) or trick_lines(state, self.rules, check):
            self.console.print(f"  {escape(line)}")
        if stakes := offers.stakes(check):
            self.console.print(f"  At stake: {escape(stakes)}.")

    def confirm_break(self, action: Action) -> bool:
        """A breaking action always waits for the player's yes, with its price and any roll (Oath S5)."""
        assert self.world.data is not None and action.breaks is not None
        self.console.print(f"[red bold]{escape(breaking_price(self.world.data, action.breaks))}[/red bold]")
        if action.check is not None:
            self.show_preview(action.check)
        if self.ask(_GO_AHEAD).strip().lower() in ("y", "yes"):
            return True
        self.console.print("You back off. Nothing was rolled or saved.")
        return False

    def dares(self, state: GameState, found: Danger) -> bool:
        """A fight they would probably lose: the card, and whether the player goes in all the same (D-323)."""
        shown = danger_cards.card(state, found)
        self.console.print(f"Before you go in: {escape(shown['text'])}")
        for line in shown["about"]["does"]:
            self.console.print(f"  {escape(line)}")
        return self.ask(_GO_AHEAD).strip().lower() in ("y", "yes")

    def _go_ahead(self, check: dict[str, Any], state: GameState | None = None) -> bool:
        """Show what waits and ask; with no yes, nothing has happened. `state`: the turn so far, for the
        modifier."""
        self.show_preview(check, state)
        self.console.print("  Nothing has been rolled yet.")
        if self.ask(_GO_AHEAD).strip().lower() in ("y", "yes"):
            return True
        self.console.print("You back off. Nothing was rolled or saved.")
        return False

    def turn(
        self,
        player_input: str,
        chosen_check: dict[str, Any] | None = None,
        breaks: str | None = None,
        *,
        trial: Literal["", "open", "fight"] = "",
    ) -> None:
        turn = self.db.last_turn(self.tid) + 1
        if self.locks_turn != turn:
            self.locks, self.locks_turn = {}, turn
        if chosen_check is not None and chosen_check.get("weave"):
            asks = breaks is None and new_weave(chosen_check, self.state)  # A Breach has shown it already.
            if asks and not self._go_ahead(chosen_check):
                return
            chosen_check = {**chosen_check, "confirmed": True}  # Its price is asked for only once (D-232).
        if chosen_check is not None and chosen_check.get("trick"):  # Its card was on the choice (D-254).
            chosen_check = {**chosen_check, "confirmed": True}
        outcome = self._take(
            player_input, turn, chosen_check, previewed=breaks is not None, breaks=breaks, trial=trial
        )
        spent = (0, 0, 0)
        if outcome.backed_off:
            self.console.print("You back off. Nothing was saved.")
            return
        if outcome.preview is not None:  # The check waits for the player (NAR-08, D-259).
            if not self._go_ahead(outcome.preview, outcome.state):
                return
            spent = (outcome.tokens_in, outcome.tokens_cached, outcome.tokens_out)
            outcome = self._take(
                player_input, turn, outcome.preview, previewed=True, breaks=breaks, first=outcome.first
            )
            if outcome.backed_off:
                self.console.print("You back off. Nothing was saved.")
                return
        record = TurnRecord(
            turn,
            player_input,
            outcome.narration,
            outcome.is_fallback,
            outcome.tokens_in + spent[0],
            outcome.tokens_cached + spent[1],
            outcome.tokens_out + spent[2],
        )
        self.db.commit_turn(
            self.tid, record, outcome.events, outcome.rng_state, outcome.state, outcome.summaries
        )
        self.state = outcome.state
        _show(outcome, self.console, self.world.data)
        self.player_choices()
        if any(type_ in ("level_up", "renown_gained") for type_, _ in outcome.events):
            self.console.print(sheet(self.state, self.world))

    def _gear(self, verb: str, what: str) -> None:
        """Use, equip or unequip through the engine, with no turn (D-047); a refusal changes nothing."""
        handlers = {"use": use_item, "equip": equip_item, "unequip": unequip_item, "tune": equipment.tune}
        sim = self._command_sim()
        try:
            handlers[verb](sim, what)
        except Rejected as exc:
            self.console.print(f"[red]{escape(str(exc))}[/red]")
            return
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def _home(self, words: list[str]) -> str | None:
        """The home's commands (D-176); a refusal changes nothing. Only someone moving in or out, or told not
        to, goes to the narrator."""
        sim = self._command_sim()
        try:
            said, told = home_step(sim, words, "home")
        except Rejected as exc:
            self.console.print(f"[red]{escape(str(exc))}[/red]")
            return None
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        for line in said:
            self.console.print(line, markup=False, highlight=False)
        return told or None

    def _retire(self, words: list[str]) -> None:
        """`/retire` says what it means and `/retire yes` ends the story (MF.S11)."""
        sim = self._command_sim()
        try:
            said = retire_step(sim, words, "/retire")
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return
        self._commit_commands(sim)
        self.console.print(said, markup=False, highlight=False)

    def picks_up(self) -> bool:
        """A retired character's game goes on only when the player says so."""
        if not self.state.retired:
            return True
        self.console.print(f"{escape(self.state.name)} is retired.")
        if self.ask("Pick this game up again? (y/n) ").strip().lower() not in ("y", "yes"):
            return False
        self._retire(["undo"])
        return True

    def _foresee(self, foe: str) -> None:
        """Omens (Kept Light, Favoured): see a foe's next intents, once a fight, with no move spent."""
        sim = self._command_sim()
        try:
            foresee(sim, foe)
        except Rejected as exc:
            self.console.print(f"[red]{escape(str(exc))}[/red]")
            return
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def _early(self, call: Callable[[Simulation], None]) -> None:
        """Something called for before the next check, which takes no turn: Spend Early's bonus (MP3.S13),
        Saved Luck's roll or what Swear It Off gives up (D-207)."""
        sim = self._command_sim()
        try:
            call(sim)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def _take_back(self) -> None:
        """`/take-back`: undo the turn just taken (Take It Back, D-207); the scene before it stands again."""
        try:
            sim = take_back(self.db, self.tid, self.rules)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return
        self.state = sim.state
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        self.console.print(Panel(Markdown(self.db.last_scene(self.tid)), border_style="blue"))
        self.player_choices()

    def _vow(self, words: list[str]) -> None:
        """`/vow drop <number>`: what giving it up costs, and `yes` after it does it (MF.S9). `/vow finish
        <number>` ends one early, `/vow carry <number>` takes that back (MF2.S3)."""
        sim = self._command_sim()
        try:
            told = tell_vow(sim, words)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return
        self._commit_commands(sim)
        for line in [*([escape(told)] if told else []), *ledger_lines(sim.events, self.world.data)]:
            self.console.print(f"  {line}")

    def _companion(self, word: str) -> str | None:
        """`/companion yes|no|part`, or an order for the fight; an order takes no turn (MF.S6)."""
        sim = self._command_sim()
        try:
            text = tell_companion(sim, word)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return None
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return text or None

    def _beast(self, words: list[str]) -> str | None:
        """`/beast yes|no|name <name>|trick <id>|wait|call` (MF.S6c)."""
        sim = self._command_sim()
        try:
            text = tell_beast(sim, words)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return None
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return text or None

    def _settle_offer(self, choice: str) -> str | None:
        sim = self._command_sim()
        try:
            text = settle_offer(sim, choice)
        except Rejected as exc:
            self.console.print(f"[yellow]{exc}[/yellow]")
            return None
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        for line in story_cards.end_lines(sim.state, self.world.data, sim.events) if self.world.data else []:
            self.console.print(line, markup=False, highlight=False)  # A story let go (MF11.S12).
        self.player_choices()
        if sim.state.oaths and text:
            self.console.print(sheet(self.state, self.world))
        return text or None

    def _week(self, picks: str) -> str | None:
        """Spend a week (MF.S10): a refusal changes nothing, and a warned week asks first."""
        sim = self._command_sim()
        if not picks:
            for line in _week_text(sim):
                self.console.print(line, markup=False, highlight=False)
            return None
        try:
            warns, told = week_step(sim, picks, go=False)
            if not told:
                for line in warns:
                    self.console.print(line, markup=False, highlight=False)
                if self.ask(_GO_AHEAD).strip().lower() not in ("y", "yes"):
                    self.console.print("Nothing changed.")
                    return None
                _, told = week_step(sim, picks, go=True)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            return None
        self._commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        self.player_choices()
        return told

    def _face_trial(self) -> None:
        """The card first, then the scene that opens it (D-223, D-233)."""
        assert self.world.data is not None
        try:
            trials.check_trial(self.state, self.world.data)
        except Rejected as exc:
            self.console.print(f"[yellow]{exc}[/yellow]")
            return
        shown = tier_cards.before_trial(self.state, self.world.data)
        for line in [shown["text"], *map(plain, shown["about"]["does"])]:
            self.console.print(f"  {escape(line)}")
        if self.ask(_GO_AHEAD).strip().lower() not in ("y", "yes"):
            self.console.print("You back off. Nothing was rolled or saved.")
            return
        self.turn(f"[I face the {trial_name(self.state)}.]", trial="open")

    def _fight_trial(self) -> None:
        """`trial fight`: its terms first, then the turn that opens the fight (D-233)."""
        try:
            trials.fight(self._command_sim())  # On a copy, so that a refusal comes before the question.
        except Rejected as exc:
            self.console.print(f"[yellow]{exc}[/yellow]")
            return
        shown = tier_cards.before_fight(self.state, self.rules)
        for line in [shown["text"], *map(plain, shown["about"]["does"])]:
            self.console.print(f"  {escape(line)}")
        if self.ask(_GO_AHEAD).strip().lower() in ("y", "yes"):
            self.turn("[I take the fight.]", trial="fight")
        else:
            self.console.print("You back off. Nothing was rolled or saved.")

    def _leave_trial(self, way: str) -> None:
        """`trial leave` or `trial yield`: what it costs first, and no turn of the story (D-233)."""
        assert self.world.data is not None
        out = trials.leave if way == "leave" else trials.give_in
        try:
            out(self._command_sim())  # On a copy, so that a refusal comes before the question.
        except Rejected as exc:
            self.console.print(f"[yellow]{exc}[/yellow]")
            return
        shown = tier_cards.before_step(self.state, self.world.data, way)
        self.console.print(f"  {escape(shown['text'])}")
        if self.ask(_GO_AHEAD).strip().lower() in ("y", "yes"):
            self._early(out)
        else:
            self.console.print("Nothing changed.")

    def _command(self, line: str) -> str | None:
        """Return the text to send to the narrator, or None when the command needs no turn."""
        command, _, rest = line.partition(" ")
        match command.lower():
            case "/sheet":
                self.console.print(sheet(self.state, self.world))
            case "/inspect":
                if self.state.fight is None:  # Outside a fight they come only from the scene (D-050).
                    self.console.print(_INSPECT_OUTSIDE)
                else:
                    self.console.print(inspect_option(self.state, self.world, rest))
            case "/trial":
                if rest.strip().lower() in ("leave", "yield"):
                    self._leave_trial(rest.strip().lower())
                elif rest.strip().lower() == "fight":
                    self._fight_trial()
                else:
                    self._face_trial()
            case "/hooks":
                for line in hook_lines(self.state):
                    self.console.print(line)
            case "/swear":
                if rest:
                    return self._settle_offer(":".join(rest.split()))
                self.console.print("Use the numbers on the list to swear an Oath.")
            case "/refuse":
                return self._settle_offer(f"refuse:{rest.strip()}" if rest.strip() else "refuse")
            case "/use" | "/equip" | "/unequip" | "/tune":
                self._gear(command[1:].lower(), rest.strip())
            case "/home":
                return self._home(rest.split())
            case "/week":
                return self._week(rest.strip())
            case "/retire":
                self._retire(rest.split())
            case "/foresee":
                self._foresee(rest.strip())
            case "/early":
                self._early(spend_early)
            case "/ready":
                self._early(partial(rare.make_ready, wanted=rest))
            case "/luck":
                self._early(legend_rolls.call_luck)
            case "/talent":
                self._early(partial(adapted_talents.command, what=rest))
            case "/swear-off":
                self._early(partial(swear_off, wanted=rest))
            case "/take-back":
                self._take_back()
            case "/vow":
                self._vow(rest.split())
            case "/companion":
                return self._companion(rest.strip().lower())
            case "/beast":
                return self._beast(rest.split())
            case _:
                self.console.print(_HELP)
        return None

    def run(self) -> None:
        if self.db.last_turn(self.tid) == 0:
            self.console.print(_HELP)
            self.turn(opening.workday(self.state, self.db.seed(self.tid)))
        else:
            self.console.print(Panel(Markdown(self.db.last_scene(self.tid)), border_style="blue"))
            self.player_choices()  # A choice left open by quitting, or by forking at that turn.
        while True:
            if self.state.dead:
                self.console.print(_DEAD)
                return
            if self.state.retired:
                self.console.print(_RETIRED)
                return
            _show_actions(self.state, self.world, self.console)
            offers = offer_choices(self.state, self.world)
            first = offer_start(self.state)
            terms = offer_terms(self.state, self.world)
            for number, (choice_id, label) in enumerate(offers, first):
                self.console.print(f"  {number}. [bold]{label}[/bold]")
                self.console.print(f"     [dim]{escape(terms[choice_id])}[/dim]")
            fighting = self.state.fight is not None
            self.console.print(
                "  [dim]Or type your own.[/dim]" if fighting else "  [dim]Type what you do.[/dim]"
            )
            self.console.print(f"  {_FIGHT_COMMANDS if fighting else _COMMANDS}")
            line = self.ask("\nWhat do you do? ").strip()
            if not line:
                continue
            line = _BARE_COMMANDS.get(line.lower(), line)
            if any(
                p.fullmatch(line) for p in (_BARE_INSPECT, _BARE_GEAR, _BARE_FORESEE, _BARE_HOME, _BARE_WEEK)
            ):
                line = f"/{line}"
            choice = None
            if line.isdecimal() and first <= int(line) < first + len(offers):
                choice = offers[int(line) - first][0]
            elif not line.startswith("/") and not line.isdecimal():
                spoken = spoken_choice(line, self.state, self.world)
                labels = dict(offers)
                if (
                    spoken
                    and self.ask(f"{labels[spoken]}? This cannot be undone. (y/n) ").strip().lower() == "y"
                ):
                    choice = spoken
            if choice:
                text = self._settle_offer(choice)
                if text:
                    self.turn(text)
                continue
            if line.lower() == "/quit":
                self.console.print(_SAVED)
                return
            if self.state.clash is not None and not line.startswith("/"):
                self.console.print(_CLASH_FIRST)  # No third way: the clash is answered first (M4.S5).
                continue
            chosen_check, breaks = None, None
            if line.isdecimal() and not fighting and breaking_option(self.state) != int(line):
                self.console.print(_NO_LIST)  # Only the option that breaks an Oath is picked by number.
                continue
            if line.isdecimal() and 1 <= int(line) <= len(self.state.suggested):
                action = self.state.suggested[int(line) - 1]
                if action.breaks is not None and not self.confirm_break(action):
                    continue
                chosen_check, breaks = action.check, action.breaks
                line = f"{action.label} ({action.tag})" if action.tag and not action.check else action.label
            elif line.startswith("/"):
                text = self._command(line)
                if text is None:
                    continue
                line = text
            self.turn(line, chosen_check, breaks)


def _play(args: argparse.Namespace, console: Console, ask: Ask, client: LLMClient | None) -> int:
    config = load_config(Path(args.config) if args.config else None)
    world = load_world(config.world_dir)
    assert world.data is not None
    if client is None:
        if not config.narrator_model:
            console.print(
                "[red]Set the narrator under [models] in config.toml (see config.example.toml).[/red]"
            )
            return 1
        if not config.base_url and not os.environ.get("ANTHROPIC_API_KEY"):
            console.print(
                "[red]No API key. Put ANTHROPIC_API_KEY=... in a .env file next to start.bat.[/red]"
            )
            return 1
        # Imported here: the SDK takes about half of a command's start-up, and session play never calls it.
        from pantheon.llm.anthropic_adapter import AnthropicClient

        client = AnthropicClient(config.narrator_model, config.base_url, config.think)
    rules = rules_for(world, config.permadeath)
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        tid = db.find_timeline(args.timeline) if args.timeline else db.latest_timeline()
        if tid is None or args.fresh:
            if tid is not None and (left := db.load_state(tid)).retired:
                console.print(f"{left.name} stays retired. To pick them up again: --timeline {tid[:8]}")
            tid = create_timeline(db, world, config, args.seed, console)
        try:
            state = db.load_state(tid)
            if not state.created:
                rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
                had = past_games.had_talents(db, config.db_path.with_name(past_games.HAD), rules.data)
                sim = Simulation(state, rng, replace(rules, had_talents=had), 0)
                _create_character(sim, ask, console)
                sim.emit("settings_set", {"permadeath": config.permadeath, "violence": config.violence})
                db.commit_events(tid, 0, sim.events, rng.state())
            game = Game(db, tid, world, rules, config, client, ask, console)
            if game.picks_up():
                game.run()
        except (EOFError, KeyboardInterrupt):
            console.print(f"\n{_SAVED}")
    return 0


def _fork(args: argparse.Namespace, console: Console) -> int:
    config = load_config(Path(args.config) if args.config else None)
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        parent = db.find_timeline(args.timeline) if args.timeline else db.latest_timeline()
        if parent is None:
            console.print("[red]There is no timeline to fork yet.[/red]")
            return 1
        tid = db.fork(parent, args.turn)
    console.print(
        f"New timeline [bold]{tid[:8]}[/bold] from turn {args.turn} of {parent[:8]}. "
        f"`pantheon play` continues it; `pantheon play --timeline {parent[:8]}` returns to the original."
    )
    return 0


def _roll(args: argparse.Namespace, console: Console) -> int:
    """`pantheon roll`: a d100 check by the engine's own rules, outside any game (M1f, no LLM)."""
    rng = RngStreams.from_seed(args.seed)
    request = CheckRequest(
        difficulty=Difficulty(args.difficulty),
        stat=args.stat,
        skill_rank=args.skill,
        actor_tier=args.tier,
        challenge_tier=args.challenge,
        approach=Approach(args.approach),
        bonus=args.bonus,
        outside=args.outside,
    )
    try:
        odds = check_odds(request)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        return 1
    shown = "settled by the tier gap"
    if odds.modifier is not None:
        shown = f"modifier {odds.words}, needed {odds.needed} ({odds.percent} in 100)"
    console.print(f"Tier gap {odds.tier_gap:+d}, {shown}, seed {args.seed}")
    for _ in range(args.count):
        result = resolve_check(rng, request)
        rolled = "no roll"
        if result.roll is not None and result.modifier is not None and result.needed is not None:
            rolled = f"{sum_words(result.roll, result.modifier, result.needed)} (d100 {result.roll:02d})"
        extra = " + complication" if result.complication else ""
        console.print(f"  {rolled}: {result.outcome.value.replace('_', ' ')}{extra}")
    return 0


def _timeline(db: Database, prefix: str | None, console: Console) -> str | None:
    tid = db.find_timeline(prefix) if prefix else db.latest_timeline()
    if tid is None:
        console.print("[red]There is no timeline yet. Start one with `pantheon play`.[/red]")
    return tid


def _show_sheet(args: argparse.Namespace, console: Console) -> int:
    """`pantheon sheet`: the character sheet of a timeline, read from the save (M1f)."""
    config = load_config(Path(args.config) if args.config else None)
    world = load_world(config.world_dir)
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        tid = _timeline(db, args.timeline, console)
        if tid is None:
            return 1
        state = db.load_state(tid)
    console.print(sheet(state, world))
    show_fight(state, world, console)
    return 0


def _log(args: argparse.Namespace, console: Console) -> int:
    """`pantheon log`: the recorded events, turn by turn, as the Ledger shows them (M1f, GAME-04)."""
    config = load_config(Path(args.config) if args.config else None)
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        tid = _timeline(db, args.timeline, console)
        if tid is None:
            return 1
        logged = db.events(tid, every=True)
    stand = {e["seq"] for e in legend_back.live(logged)}  # The log is the whole record (D-207).
    data = load_world(config.world_dir).data  # Skills, gods and Oaths by name, as the sheet shows them.
    if args.turn is not None:
        logged = [e for e in logged if e["turn"] == args.turn]
    if args.type:
        logged = [e for e in logged if e["type"] == args.type]
    shown = logged[-args.last :] if args.last else logged
    console.print(f"[dim]Timeline {tid[:8]}: {len(shown)} of {len(logged)} events[/dim]")
    for event in shown:
        lines = ledger_lines([(event["type"], event["payload"])], data)
        text = lines[0] if lines else escape(json.dumps(event["payload"], separators=(",", ":")))
        text += "" if event["seq"] in stand else " [dim](taken back)[/dim]"
        console.print(f"[dim]t{event['turn']:<4}{event['type']:<22}[/dim] {text}")
    return 0


def _chronicle(args: argparse.Namespace, console: Console) -> int:
    """`pantheon chronicle`: the story so far as Markdown, a phone page or a novel, read from the save."""
    from pantheon.ui import (
        chronicle,
        chronicle_page,
        novel,
    )  # Chronicle builds on this module's sheet and Ledger, so it loads after them.

    config = load_config(Path(args.config) if args.config else None)
    world = load_world(config.world_dir)
    with Database.open(Path(args.db) if args.db else config.db_path) as db:
        tid = _timeline(db, args.timeline, console)
        if tid is None:
            return 1
        if args.format == "novel":
            story = novel.build(db, tid)
            if not story.chapters:
                console.print("Nothing to tell yet.")
                return 1
            count = len(story.chapters)
            text, name = novel.render(story), story.name
            size = f"{count} chapter{'' if count == 1 else 's'}"
        else:
            built = chronicle.build(db, world, tid)
            if args.format == "html":
                text = chronicle_page.render_html(built, novel.build(db, tid))
            else:
                text = chronicle.render_markdown(built)
            size, name = f"{len(built.entries)} turns", built.name
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        console.print(f"Wrote {args.out}: {size} of {name}.")
    else:
        print(text)
    return 0


@cache
def _parser() -> argparse.ArgumentParser:
    """Every command's arguments, built once a process: the tests call `main` thousands of times."""
    parser = argparse.ArgumentParser(prog="pantheon")
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="create a timeline")
    play = sub.add_parser("play", help="play the latest timeline; a new game starts when there is none")
    fork = sub.add_parser("fork", help="branch a new timeline from the end of a turn")
    fork.add_argument("turn", type=int, help="the turn to branch from")
    roll = sub.add_parser("roll", help="roll a check by the engine's rules, outside any game")
    roll.add_argument("--stat", type=int, default=30, help="the stat's value")
    roll.add_argument("--difficulty", choices=[d.value for d in Difficulty], default="routine")
    roll.add_argument("--tier", type=int, default=1, help="the character's tier")
    roll.add_argument("--challenge", type=int, default=1, help="the challenge's tier")
    roll.add_argument("--skill", type=int, default=0, help="the skill's rank")
    roll.add_argument("--approach", choices=[a.value for a in Approach], default="other")
    roll.add_argument("--bonus", type=int, default=0, help="a trait or gear bonus")
    roll.add_argument("--outside", action="store_true", help="outside a fight, where a high stat adds more")
    roll.add_argument("--count", type=int, default=1, help="how many rolls")
    roll.add_argument("--seed", type=int, default=1)
    sheet = sub.add_parser("sheet", help="show a timeline's character sheet")
    log = sub.add_parser("log", help="show a timeline's recorded events")
    chronicle = sub.add_parser("chronicle", help="the story so far, as Markdown, a page or a novel")
    chronicle.add_argument("--format", choices=["md", "html", "novel"], default="md")
    chronicle.add_argument("--out", help="write here instead of printing")
    log.add_argument("--turn", type=int, help="only this turn")
    log.add_argument("--type", help="only this event type, such as xp_gained")
    log.add_argument("--last", type=int, help="only the last N events")
    for command in (new, play):
        command.add_argument("--seed", type=int, default=0, help="seed (0 = config or random)")
    for command in (new, play, fork, sheet, log, chronicle):
        command.add_argument("--db", help="database path (default: data/pantheon.db)")
        command.add_argument("--config", help="config file (default: config.toml)")
    for command in (play, fork, sheet, log, chronicle):
        command.add_argument("--timeline", help="the start of a timeline's id (default: the latest)")
    play.add_argument("--fresh", action="store_true", help="start a new timeline instead of resuming")
    from pantheon.ui.cli import evals, session  # They build on this module's screens, so load after them.

    session.add_parser(sub)
    evals.add_parser(sub)
    return parser


def main(argv: list[str] | None = None, ask: Ask | None = None, client: LLMClient | None = None) -> int:
    args = _parser().parse_args(argv)
    from pantheon.ui.cli import evals, session

    console = Console()
    try:
        if args.command == "session":
            # Claude Code reads this output, so lines are not wrapped to a terminal's width.
            return session.run(args, Console(soft_wrap=True, highlight=False))
        if args.command == "eval":
            return evals.run(args, console)
        if args.command == "new":
            return _new(args, console)
        if args.command == "fork":
            return _fork(args, console)
        if args.command == "roll":
            return _roll(args, console)
        if args.command == "sheet":
            return _show_sheet(args, console)
        if args.command == "log":
            return _log(args, console)
        if args.command == "chronicle":
            return _chronicle(args, console)
        return _play(args, console, ask or console.input, client)
    except (SaveError, ConfigError) as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
