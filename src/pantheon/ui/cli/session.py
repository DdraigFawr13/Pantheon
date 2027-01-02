"""`pantheon session`: the Claude Code session is the narrator, one command per turn step (D-041).

Each step is a separate process, so the pending turn is a small JSON file next to the database: the player's
input, the chosen check, every tool call in order and the accepted prose. Every step rebuilds the simulation
from the saved state and replays those calls, so the dice come out the same and nothing is saved until
`commit` (OPS-03). The engine still decides every number (ENG-01, ENG-02).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path
from typing import Any, NoReturn

from rich.console import Console
from rich.markup import escape
from rich.text import Text

from pantheon import memory
from pantheon.config import Config, load_config
from pantheon.engine import (
    adapted_talents,
    affinity,
    allies,
    ally_parts,
    answers,
    beasts,
    big_deeds,
    casting,
    changes,
    companion,
    danger,
    day_away,
    equipment,
    evolutions,
    fight_tricks,
    first_names,
    foe_hp,
    gear,
    home,
    jobs,
    lasting,
    legend_back,
    lessons,
    level_pace,
    limits,
    mixes,
    offers,
    own,
    pace,
    past,
    people_skill,
    people_trait,
    prices,
    quick,
    quiet,
    rare,
    rare_field,
    rare_foes,
    rerolls,
    rifts,
    skill_growth,
    stories,
    talent_growth,
    talents,
    tasks,
    titles,
    trial_fight,
    trials,
    trust,
    vows,
    wayback,
    weeks,
    whereabouts,
    written,
)
from pantheon.engine.bestiary import EDGES, KNOWN_POINTS, MASTERED_POINTS, habits, key_of, level_of, points
from pantheon.engine.branches import branch_of, choose_branch
from pantheon.engine.calendar import clock_value, date_of, day_and_month, format_date
from pantheon.engine.checks import adds
from pantheon.engine.combat import downed_exchange, foresee, intent_label, last_breath_brings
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
from pantheon.engine.due import mark_due
from pantheon.engine.leftoff import commitments, dated, left_off
from pantheon.engine.legend_fights import swear_off
from pantheon.engine.legend_rolls import (
    LESSON_TITLE,
    call_luck,
    check_keep,
    choose_lesson,
    keepable,
    passable,
    take_way,
)
from pantheon.engine.magic import DECLINE, choose_discovery, weak_to
from pantheon.engine.oaths import (
    apply_breaking_choice,
    breaking_price,
    clash_choices,
    has_gift,
    reroll,
    rerollable,
    strongest,
)
from pantheon.engine.own_talents import can_spend_late, spend_early, spend_for_ally, spend_late
from pantheon.engine.paths import choose_path, path_missed, path_name
from pantheon.engine.preview import (
    ODDS_MARKER,
    ask_first,
    fix_terms,
    in_fight,
    modifier,
    never_rolls,
    new_weave,
    offer_trick,
    preview_text,
    shown_event,
    stamp_odds,
    strip_markers,
)
from pantheon.engine.progression import (
    absorb_shard,
    can_decline,
    carry_paths,
    choose_evolution,
    evolution_options,
    fuse_fragments,
    missed_skill_offers,
    offer_missed_picks,
    open_offer,
    pick_shard_skill,
    pick_skill,
    start_deals,
)
from pantheon.engine.reveal import release
from pantheon.engine.rng import RngStreams, reroll_seeds
from pantheon.engine.state import (
    PLAYER_SETTINGS,
    STATS,
    VIOLENCE_LEVELS,
    Creature,
    EventRecord,
    Foe,
    GameState,
    PastRecord,
)
from pantheon.engine.talent_days import toll, toll_held, toll_words, tollable
from pantheon.engine.talents_held import every
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import (
    ToolResult,
    apply_tool,
    check_preview,
    check_said,
    check_tool,
    equip_item,
    known_weave_rows,
    refusal_words,
    unequip_item,
    use_item,
    used_already,
    weavable,
    weave_move,
)
from pantheon.engine.traits import known_skills, needs_attunement, trait_of
from pantheon.engine.unique import parts as unique_parts
from pantheon.engine.unique.kept import SOURCE as UNIQUE_SOURCE
from pantheon.engine.wasted import WARNS, waits
from pantheon.memory import budget, scenes
from pantheon.memory.scenes import Owed
from pantheon.narrator import arrivals, days, foe_moves, lengths, opening
from pantheon.narrator.assemble import (
    VIOLENCE,
    assemble,
    due_lines,
    gods_talk,
    latest_rest,
    offers_line,
    people_talk,
    reminder,
    state_view,
    violence_line,
)
from pantheon.narrator.fallback import render as render_fallback
from pantheon.narrator.habits import FELT as HABIT_SCENES
from pantheon.narrator.loop import (
    DOWNED_NOTE,
    NARRATE_DONE,
    NARRATE_OUTCOME,
    NOBODY_STRUCK,
    OPENING_TRIES,
    OUTCOME_MEANINGS,
    REFEREE_TOOLS,
    SCRIBE_TOOLS,
    STEP_RULES,
    began,
    foe_names,
    moves_note,
    numbers_in,
    referee_prompt,
    scene_notes,
    scribe_prompt,
    settle_turn,
    trial_opening,
    turn_tools,
)
from pantheon.narrator.notices import CHECK_MARKER, ODDS_MARK, place_notices, scene_words
from pantheon.narrator.sitting import RULES, Kept, Sitting, left_line
from pantheon.narrator.validators import prose_problems, repeats_earlier_turn, strip_action_list
from pantheon.storage.db import Database, ForkError, SaveError, StoryNote, Summary, TurnRecord
from pantheon.storage.undo import take_back
from pantheon.ui.cli import (
    blows,
    branch_cards,
    compass,
    danger_cards,
    evolution_cards,
    foe_lines,
    glossary,
    growth_cards,
    level_page,
    move_cards,
    past_games,
    path_cards,
    phone,
    quick_start,
    remake,
    rolls,
    shard_cards,
    skill_links,
    standing_text,
    start_picks,
    story_cards,
    story_notes,
    talent_growth_cards,
    task_page,
    tier_cards,
    tool_list,
    unique_cards,
    woke_cards,
)
from pantheon.ui.cli.app import (
    AFFINITY_NOTE,
    FATED_RITES,
    FATES,
    RITES,
    RITES_HINT,
    UNWRITTEN_WARNING,
    create_timeline,
    declined_words,
    element_id,
    home_step,
    hook_lines,
    inspect_option,
    ledger_lines,
    menu_price,
    menu_tag,
    modifier_lines,
    move_price,
    oath_list,
    odds_text,
    offer_choices,
    offer_start,
    offer_terms,
    pick_place,
    promised,
    recovery_line,
    retire_card,
    retire_step,
    rules_for,
    settle_offer,
    sheet,
    show_fight,
    skill_names,
    skill_offer_title,
    status_line,
    tell_beast,
    tell_companion,
    tell_vow,
    trial_name,
    week_step,
)
from pantheon.ui.cli.cards import plain as unmarked
from pantheon.ui.cli.cards import shown_in
from pantheon.ui.cli.class_cards import attunement_line, class_card, own_class_card, path_card
from pantheon.ui.cli.fight_cards import fight_card, option_card, resting, trick_lines, whose_odds
from pantheon.ui.cli.item_cards import coins, condition_line, injury_line, item_card, title_card
from pantheon.ui.cli.oath_cards import none_yet, oath_card, offer_line, refusal_line
from pantheon.ui.cli.rare_cards import rare_card
from pantheon.ui.cli.rare_cards import screen as rare_screen
from pantheon.ui.cli.rolls import affinity_words
from pantheon.ui.cli.sheet_cards import profession_card, setup_meanings, stat_card
from pantheon.ui.cli.skill_cards import lessons_card, list_text, offer_text, skill_uses
from pantheon.ui.cli.talent_cards import talent_card, talent_views
from pantheon.ui.cli.trick_cards import is_trick
from pantheon.ui.cli.weave_cards import change_cards, weave_card, woven_card, woven_choice, woven_lines
from pantheon.ui.cli.words import STAT_WORDS, move_rule
from pantheon.world.loader import World, load_world
from pantheon.world.schemas import GameData

PLAYING = ".playing"
# What a change of the rules says once to a game from before it.
RULE_NEWS = frozenset({"prices_changed", "bars_changed", "deeds_told", "growth_told"})
DARED = (  # After the go on a fight they would probably lose (D-323).
    "The player knows what they are walking into and goes ahead. Take the step that stopped again as it was, "
    "if this says nothing else. Let the scene show the danger in what can be seen and heard, and leave the "
    "chance to the card."
)
STAYED_OUT = "the player was told of this danger and chose to stay out of that fight"
STAYS_OUT = (
    "The player was told how dangerous it is and stays out. Tell what the roll did, and end the scene before "
    "that fight or that floor; the calls that lead there are refused this turn."
)
LOOK_FIRST = (  # Before the prose, near a rift (D-260).
    "If this scene goes into the rift, down to its next floor or into a fight with its foes, see them first: "
    "write only the calls that lead there to data/calls.json and run `session look data/calls.json`. It "
    "records nothing. Then the prose, and those calls again with the others."
)
# Steps after which the player's page may show something new, so they write its data themselves (D-160).
ORDERS = ("strike", "cover", "tend", "back", "combine")
# An order for the first beside the character, or for the second or third: `cover`, `cover@2` (MF22.S14).
ORDER_WORDS = (*ORDERS, *(f"{act}@{place}" for place in (2, 3) for act in ORDERS))
COMPANION_WORDS = ("yes", "no", "part", "trait", "trait-off", *ORDER_WORDS)
SCREEN_STEPS = frozenset(
    [
        "start",
        "create",
        "remake",
        "begin",
        "tool",
        "go",
        "reroll",
        "toll",
        "way",
        "take-back",
        "luck",
        "early",
        "forget",
        "swear-off",
        "talent",
        "look",
        "finish",
        "commit",
        "abandon",
        "fork",
        "choose",
        "swear",
        "refuse",
        "trial",
        "week",
        "foresee",
        "companion",
        "beast",
        "story",
        "carry",
        "learn",
        "ready",
        "vow",
        "use",
        "equip",
        "unequip",
        "tune",
        "fuse",
        "pick",
        "absorb",
        "set",
        "home",
        "retire",
    ]
)
_RECENT_SHOWN = 2
_SPAN_READ = 30  # How far back to look for turns read this sitting; a scene is 8, or a long fight.


WEAVE_TAP = re.compile(r"weave (\d+)", re.I)  # The page's WOVEN row: "Pantheon move: weave 2" (MA.S4).
_CODEX_LINE = re.compile(r"^- \*\*(?P<name>[^,*]+),[^*]*:\*\* (?P<line>.+)$")


def creature_entry(data: GameData, creature: Creature, met: int = 0, down: int = 0) -> dict[str, Any]:
    """A creature's Codex entry (MF.S3): its tallies (`met` and `down` add older ones), and once it is Known
    its line, habits, element and the character's edge."""
    held = points(creature)
    level = level_of(held)
    entry: dict[str, Any] = {
        "name": creature.name[:1].upper() + creature.name[1:],
        "tier": creature.tier,
        "met": creature.met + met,
        "down": creature.down + down,
        **({"settled": creature.settled} if creature.settled else {}),
    }
    if level is None:
        return {**entry, "learned": f"Learned {held} of {KNOWN_POINTS} toward knowing it"}
    kind = data.foe_of(creature.kind)
    row = data.elements.affinities.get(creature.affinity or "") if data.elements else None
    element = "none"
    if creature.affinity:
        named = {
            "weak to": [data.affinities.label(a).lower() for a in row.weak_to] if row else [],
            "resists": [data.affinities.label(a).lower() for a in row.resists] if row else [],
        }
        parts = [data.affinities.label(creature.affinity)]
        element = "; ".join(parts + [f"{k} {', '.join(v)}" for k, v in named.items() if v])
    more = "" if level == "mastered" else f". Mastered at {MASTERED_POINTS}, now {held}"
    return {
        **entry,
        "level": level.capitalize(),
        "line": kind.codex if kind else "",
        "habits": habits(data, creature.kind),
        "element": element,
        "edge": f"{adds(EDGES[level])} on attacks, spells and settling aimed at one{more}",
    }


def god_codex_lines(world: World) -> dict[str, str]:
    """Each god's public Codex line, read from `world/pantheon.md` "Codex lines" (D-064), by god id."""
    assert world.data is not None
    body = world.by_id("pantheon").body
    section = body.split("## Codex lines", 1)[-1].split("\n## ", 1)[0]
    ids = {g.name: g.id for g in world.data.gods}
    found = {}
    for text in section.splitlines():
        match = _CODEX_LINE.match(text.strip())
        if match and match["name"] in ids:
            found[ids[match["name"]]] = match["line"]
    return found


# On the People list; anyone else out of reach is Lost.
_FATES = {"goes": "Gone", "dies": "Died", "in": "Still in there"}


def _pill(data: GameData, tag: str | None) -> str:
    """The word on a choice's pill: a skill by its name, never by an id such as `y_douse`."""
    skill = next((s for s in data.skills if tag and s.id == tag.lower()), None)
    return (skill.name.replace(" ", "_") if skill is not None else tag or "").upper()


class SessionError(RuntimeError):
    """A step the session cannot take now; the message says what to do instead."""

    exit_code = 1


class ChoicesDue(SessionError):
    """No turn can begin yet: a choice the player owes comes first."""


@dataclass
class Pending:
    """A turn in progress. Only the inputs are kept; every result is replayed from them."""

    timeline: str
    turn: int
    player_input: str
    chosen_check: dict[str, Any] | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)
    narration: str | None = None
    preview: dict[str, Any] | None = None  # A typed action's check, shown but not rolled (D-050).
    rejections: dict[str, int] = field(default_factory=dict)  # Per tool, and "prose" (NAR-06).
    dropped: list[dict[str, Any]] = field(default_factory=list)  # Calls given up on, recorded at commit.
    rerolled: list[str] = field(default_factory=list)  # Check ids a Fair Wager reroll replaced (D-059).
    tolled: list[str] = field(default_factory=list)  # Check ids a Pay the Toll bought (D-197).
    toll_mana: bool = False  # In mana, with one that has grown so (D-257).
    late: list[str] = field(default_factory=list)  # Check ids Spend Early's bonus came after (D-257).
    forgets: str | None = None  # The skill given up to stay standing (D-207).
    ways: list[str] = field(default_factory=list)  # Check ids an Always Another Way got past (D-207).
    put_away: list[str] = field(default_factory=list)  # Check ids whose good roll Saved Luck kept (D-207).
    breaks: str | None = None  # The Oath the picked action breaks; the Breach is recorded on `go` (Oath S5).
    break_go: bool = False  # The player saw the price and went ahead.
    trial: bool = False  # The turn is an Ascension Trial or a Crossing (D-223).
    trial_go: bool = False  # The player saw its card and went ahead, so its scene opens.
    trial_fight: bool = False  # That turn is the fight way of the one that is on (MF8.S10b).
    looked: list[str] = field(default_factory=list)  # Floors and foes `look` described (D-260).
    unreached: list[str] = field(default_factory=list)  # Of those, what a rolled turn may leave out (D-315).
    day_asked: bool = False  # `finish` has stopped once over a day of rest (D-321).
    says: dict[str, str] = field(default_factory=dict)  # The page's words for the unique Talent (D-261).
    facing: dict[str, Any] | None = None  # A fight they'd probably lose, told and not entered yet (D-323).
    facing_call: dict[str, Any] | None = None  # The referee's call that starts it: `go` runs it.
    dared: list[dict[str, Any]] = field(default_factory=list)  # Such fights the player went on into.
    stays_out: list[str] = field(default_factory=list)  # And those they backed off from, by key.
    weighed: dict[str, int] = field(default_factory=dict)  # The chances found this turn.
    trial_out: str = ""  # "leave" or "yield": no turn, only a card that waits for the player's go (D-233).

    @property
    def waiting(self) -> bool:
        """A preview, a breaking choice's price or a Trial's odds wait for the player's `go`."""
        return (
            self.preview is not None
            or self.facing is not None
            or (self.breaks is not None and not self.break_go)
            or (self.trial and not self.trial_go)
            or bool(self.trial_out)
        )

    def dropped_names(self) -> set[str]:
        return {str(call["name"]) for call in self.dropped}

    @property
    def talk_only(self) -> bool:
        return self.player_input.startswith("[")


GIFT_WORKS = (
    "the gift works, and does exactly what its words say. What it finds, wakes or changes is yours to "
    "decide: make it true, and keep to it."
)


def _by_unique(type_: str, payload: dict[str, Any]) -> bool:
    """Whether the unique Talent did this in a fight, as the Ledger tells it (D-261)."""
    return type_ in ("unique_came", "unique_changed") or payload.get("source") == UNIQUE_SOURCE


@dataclass
class Replay:
    sim: Simulation
    results: list[ToolResult]
    allowed: set[int]
    outcomes: list[str]
    summaries: list[str] = field(default_factory=list)  # What each exchange did, from the engine (D-039).
    fighting: bool = False  # A fight was on when the turn began.
    downed: bool = False  # The turn began Downed in a fight, so the foes' exchange ran on its own.
    owed: Owed | None = None  # The summary the save owes this turn's scribe step (M3).
    could_forget: list[str] = field(default_factory=list)  # Skills one of which would have kept them up.
    moves: list[bool] = field(default_factory=list)  # Each fight move made: whether it rolled (D-237 S4).

    @property
    def gift_only(self) -> bool:
        """The gift of a Talent was used and nothing else was settled, so no dice are to be shown (D-261)."""
        types = {t for t, _ in self.sim.events}
        return "unique_gift_used" in types and not self.moves and len(self.outcomes) == 1


class Session:
    def __init__(self, db: Database, db_path: Path, world: World, config: Config, console: Console) -> None:
        assert world.data is not None
        self.db = db
        self.db_path = db_path
        self.page_doc = ""  # The page's document for this run, once a message has named the run.
        self.found_saved = False  # `settle_saved` cleared away a turn that was already in the save.
        self.blows_out = False  # This step has written a fight's move for the page (MF17.S4).
        self.world = world
        self.config = config
        self.console = console
        self.rules = rules_for(world, config.permadeath)
        table = world.data.unique_talents
        if table is not None and table.dealt:  # No unique Talent comes twice (D-261).
            had = past_games.had_talents(db, db_path.with_name(past_games.HAD), world.data)
            self.rules = replace(self.rules, had_talents=had)

    # Files beside the database.

    @property
    def pending_path(self) -> Path:
        return self.db_path.with_name(self.db_path.stem + ".turn.json")

    @property
    def marker(self) -> Path:
        return self.db_path.parent / PLAYING

    @property
    def previews_path(self) -> Path:
        """This turn's previews, kept across `abandon` so rewording an action cannot reshop its odds."""
        return self.db_path.with_name(self.db_path.stem + ".previews.json")

    @property
    def dropped_path(self) -> Path:
        """Turns dropped since the last saved one; the page unlocks after each (D-082 (9))."""
        return self.db_path.with_name(self.db_path.stem + ".dropped.json")

    @property
    def backfill_path(self) -> Path:
        """Refusals of the backfill summary in progress, so three of them store the template (D-086)."""
        return self.db_path.with_name(self.db_path.stem + ".backfill.json")

    @property
    def shown_path(self) -> Path:
        """Which suggested actions had their odds printed in the last scene (D-050)."""
        return self.db_path.with_name(self.db_path.stem + ".shown.json")

    @property
    def used_path(self) -> Path:
        """When each JSON file a step has used was last written, so none is used twice (D-202)."""
        return self.db_path.with_name(self.db_path.stem + ".used.json")

    def _used(self) -> dict[str, int]:
        try:
            found = json.loads(self.used_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return found if isinstance(found, dict) else {}

    def need_new(self, file: Path) -> None:
        """Refuse a file that has not been written since a step used it: the write before this step failed or
        was forgotten, and it still holds an earlier move (D-202)."""
        if self._used().get(str(file.resolve())) == file.stat().st_mtime_ns:
            raise SessionError(
                f"{file.name} was already used and has not been written since, so it still holds an earlier "
                "step's JSON. Write it again, then run this step. Nothing was recorded."
            )

    def mark_used(self, file: Path) -> None:
        used = self._used() | {str(file.resolve()): file.stat().st_mtime_ns}
        temp = self.used_path.with_name(self.used_path.name + ".tmp")
        temp.write_text(json.dumps(used), encoding="utf-8")
        os.replace(temp, self.used_path)

    def _side(self, path: Path, tid: str, turn: int) -> dict[str, Any]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data.get("values", {}) if data.get("at") == [tid, turn] else {}

    def _write_side(self, path: Path, tid: str, turn: int, values: dict[str, Any]) -> None:
        temp = path.with_name(path.name + ".tmp")
        temp.write_text(json.dumps({"at": [tid, turn], "values": values}), encoding="utf-8")
        os.replace(temp, path)

    def load_pending(self) -> Pending | None:
        if not self.pending_path.exists():
            return None
        try:
            return Pending(**json.loads(self.pending_path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError) as exc:
            raise SessionError(
                f"The turn in progress ({self.pending_path.name}) cannot be read: {exc}. "
                "Drop it with `uv run pantheon session abandon`."
            ) from exc

    def save_pending(self, pending: Pending) -> None:
        """Write beside the file and swap it in, so a crash never leaves half a turn (OPS-03)."""
        temp = self.pending_path.with_name(self.pending_path.name + ".tmp")
        temp.write_text(json.dumps(pending.__dict__, indent=1), encoding="utf-8")
        os.replace(temp, self.pending_path)

    def need_pending(self) -> Pending:
        pending = self.load_pending()
        if pending is None:
            raise SessionError("No turn is in progress. Start one with `session begin`.")
        return pending

    def settle_saved(self) -> bool:
        """Finish a commit that was cut off after the save and before its clean-up (OPS-03, D-262). The turn
        in the file is then the last one in the save, with the same number and words: nothing is played again.
        Any other file is left as it is."""
        try:
            pending = self.load_pending()
        except SessionError:  # It cannot be read; the step that needs it says so.
            return self.found_saved
        if pending is None or pending.timeline != self.db.latest_timeline():
            return self.found_saved
        if (pending.turn, pending.player_input) != self.db.last_said(pending.timeline):
            return self.found_saved
        self.clean_up(pending, self.db.load_state(pending.timeline).odds_shown)
        self.console.print(f"Turn {pending.turn} was saved. You can continue.")
        self.found_saved = True
        return True

    def timeline(self) -> str:
        tid = self.db.latest_timeline()
        if tid is None:
            raise SessionError("There is no game yet. Run `session create` first.")
        return tid

    def state(self) -> GameState:
        return self.db.load_state(self.timeline())

    def command_sim(self, *, living: bool = True) -> Simulation:
        tid = self.timeline()
        rng = RngStreams.from_state(self.db.rng_state(tid), self.db.seed(tid))
        state = self.db.load_state(tid)
        if living:
            self.alive(state)
        sim = Simulation(state, rng, self.rules, self.db.last_turn(tid) + 1)
        sim.told = self.told(state)
        return sim

    def commit_commands(self, sim: Simulation) -> None:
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
            self.db.commit_events(self.timeline(), sim.turn, sim.events, sim.rng.state())

    def fork(self, turn: int) -> None:
        """`session fork N`: branch the live timeline at the end of turn N; play goes on from there (D7)."""
        self.no_pending()
        parent = self.timeline()
        try:
            tid = self.db.fork(parent, turn)
        except ForkError as exc:
            raise SessionError(str(exc)) from exc
        self.console.print(
            f"New timeline {tid[:8]} from turn {turn} of {parent[:8]}. Session play continues it now; "
            "`session timelines` lists them all."
        )

    def timelines(self) -> None:
        """`session timelines`: every timeline, where each branched from, and which one play continues."""
        rows = self.db.timelines()
        if not rows:
            raise SessionError("There is no game yet. Run `session create` first.")
        live = self.timeline()
        for tid, parent, turn in rows:
            mark = "*" if tid == live else " "
            source = f", from turn {turn} of {parent[:8]}" if parent else ""
            self.console.print(
                f"{mark} {tid[:8]}: turns 0 to {self.db.last_turn(tid)}{source}",
                markup=False,
                highlight=False,
            )
        self.console.print(f"* live: session play continues {live[:8]}.", markup=False, highlight=False)

    def branch_label(self, tid: str) -> str:
        """Words for the phone page when the live timeline is a branch, else empty (M4.S4, D7)."""
        row = next((r for r in self.db.timelines() if r[0] == tid), None)
        if row is None or row[1] is None:
            return ""
        return f"Branch {tid[:8]} · from turn {row[2]}"

    @staticmethod
    def alive(state: GameState) -> None:
        """A final death ends the timeline (ENG-12), as `pantheon play` already says; a fork goes on."""
        if state.dead:
            raise SessionError(
                "This character is dead, and the death is final. `session fork N` goes back to the end of "
                "turn N; `session create --fresh` starts a new character."
            )
        if state.retired:
            raise SessionError(
                f"{state.name} is retired, so this story has ended. `session retire undo` picks it up again; "
                "`session create --fresh` starts a new character."
            )

    def no_pending(self) -> None:
        if self.pending_path.exists():
            raise SessionError(
                "A turn is in progress. Finish it with `session commit` or drop it with `abandon`."
            )

    # The turn, replayed from its inputs.

    def replay(self, pending: Pending) -> Replay:
        tid = pending.timeline
        if tid != self.db.latest_timeline() or pending.turn != self.db.last_turn(tid) + 1:
            raise SessionError("The save moved on since this turn began. Run `session abandon`.")
        state = self.db.load_state(tid)
        sim = Simulation(
            state, RngStreams.from_state(self.db.rng_state(tid), self.db.seed(tid)), self.rules, pending.turn
        )
        sim.said = pending.player_input
        sim.told = self.told(state)
        if pending.narration:  # What it offers after its prose may quote that too.
            sim.told.append(pending.narration)
            sim.prose = pending.narration
        legend_back.begin(sim)
        wayback.begin(sim)
        pace.begin(sim)
        day_away.begin(sim)
        stories.begin(sim)
        fight_tricks.note_told(sim)
        could_forget: list[str] = []

        def forget(skills: list[str]) -> str | None:
            if pending.forgets not in skills:
                could_forget[:] = skills
                return None
            return pending.forgets

        sim.forget = forget
        sim.put_away = set(pending.put_away)
        allowed = numbers_in(
            state_view(state, self.world.data)
        )  # Prose may quote the engine's own sheet (D-033).
        owed = self.owed(tid)
        sim.summary_due = owed.due(set(allowed)) if owed is not None else None
        outcomes: list[str] = []
        summaries: list[str] = []
        moves: list[bool] = []

        def count_move(name: str, data: dict[str, Any]) -> None:
            if name == "fight_move" and "preview" not in data:
                moves.append(data.get("check_id") is not None)

        fighting, downed = state.fight is not None, state.fight is not None and state.downed
        if pending.breaks is not None and pending.break_go:
            try:  # The choice is the Breach, whatever the action then rolls (Oath S5).
                apply_breaking_choice(sim, pending.breaks)
            except Rejected as exc:
                raise SessionError(
                    f"That choice no longer breaks an Oath ({exc}). Run `session abandon`."
                ) from exc
        if downed:
            exchange = downed_exchange(sim)  # The Downed cannot act; the foes press on (D-039).
            allowed |= numbers_in(exchange)
            summaries.append(exchange["summary"])
        elif pending.trial:
            if pending.trial_go:
                try:
                    (trials.fight if pending.trial_fight else trials.begin)(sim)
                except Rejected as exc:
                    raise SessionError(f"The Trial can't go on ({exc}). Run `session abandon`.") from exc
        elif pending.chosen_check is not None:
            chosen = apply_tool(sim, check_tool(pending.chosen_check), pending.chosen_check)
            if chosen.accepted:
                allowed |= numbers_in(chosen.data)
                outcomes.append(chosen.data["outcome"])
                count_move(chosen.name, chosen.data)
                summaries += [chosen.data["summary"]] if "summary" in chosen.data else []
                allowed |= self._replay_reroll(pending, sim, outcomes, summaries)
        results = []
        for call in pending.calls:
            self.tell_dared(pending, sim, call["name"])
            result = apply_tool(sim, call["name"], call["args"])
            results.append(result)
            if result.accepted:
                allowed |= numbers_in(result.data)
                count_move(result.name, result.data)
                if "outcome" in result.data:
                    outcomes.append(result.data["outcome"])
                    summaries += [result.data["summary"]] if "summary" in result.data else []
                    allowed |= self._replay_reroll(pending, sim, outcomes, summaries)
        return Replay(sim, results, allowed, outcomes, summaries, fighting, downed, owed, could_forget, moves)

    @staticmethod
    def tell_dared(pending: Pending, sim: Simulation, name: str) -> None:
        """Record the dangers the player went on into, just before the call that leads there (D-323)."""
        for row in pending.dared if name in danger.LEADS else ():
            if not danger.was_told(sim.state, row["key"]):
                danger.told(sim, danger.of_payload(row["danger"]), **row["more"])

    def told(self, state: GameState) -> list[str]:
        """The scenes the player has read: what a trick may quote (D-254)."""
        recent = self.config.recent_turns
        return self.db.told_scenes(self.timeline(), recent, fighting=state.fight is not None)

    @staticmethod
    def _replay_reroll(
        pending: Pending, sim: Simulation, outcomes: list[str], summaries: list[str]
    ) -> set[int]:
        """Run a recorded reroll, then a recorded toll (D-197) or another way (D-207), right after the check
        it names; its result replaces that check's."""
        allowed: set[int] = set()
        steps = (
            (pending.rerolled, reroll),
            (pending.late, spend_late),
            (pending.tolled, partial(toll, mana=pending.toll_mana)),
            (pending.ways, take_way),
        )
        for recorded, again in steps:
            if sim.last_roll is None or sim.last_roll not in recorded:
                continue
            try:
                data = again(sim, sim.last_roll)
            except Rejected:
                continue  # The turn no longer allows it; the first outcome stands.
            outcomes[-1] = data["outcome"]
            if "way" in data:  # It says where it comes out, beside anything the check said.
                summaries.append(data["way"])
            elif "summary" in data:
                summaries[-1] = data["summary"]
            allowed |= numbers_in(data)
        return allowed

    def owed(self, tid: str) -> Owed | None:
        return scenes.owed(self.db, tid, self.world, self.config.scenes_per_chapter)

    def offered(self, pending: Pending, run: Replay, *, scribe: bool = False) -> tuple[str, ...]:
        """The tools this step allows, by the same rules as the API loop (D-031). `scribe` asks for the
        scribe step's tools before the prose is in, for `finish`."""
        narrated = scribe or pending.narration is not None
        if not narrated and run.downed:
            return ()  # The foes' exchange ran by itself (D-039).
        if run.sim.trial_opens and not scribe:
            return ("set_trial",)  # Who judges it comes before any prose (MF8.S10).
        names = turn_tools(
            run.sim.state,
            pending.player_input,
            rolled=pending.chosen_check is not None or bool(run.outcomes) or bool(run.moves),
            narrated=narrated,
            checked=bool(run.sim.checks),
            owed=run.owed,
        )
        return tuple(n for n in names if n not in pending.dropped_names())

    @property
    def retries(self) -> int:
        return self.config.max_tool_retries

    def reject(self, pending: Pending, key: str, reason: str, args: Any = None) -> str:
        """Count one rejection in the turn in progress; `abandon` clears the count (NAR-06).

        A call gets its first try and `retries` more. The rejection after the last retry drops the tool
        for the turn, and commit records it. Returns the message for the narrator.
        """
        count = pending.rejections[key] = pending.rejections.get(key, 0) + 1
        left = self.retries + 1 - count
        if key != "prose" and left <= 0 and key not in pending.dropped_names():
            pending.dropped.append({"name": key, "args": args})
        self.save_pending(pending)
        if key in pending.dropped_names():
            return f"Rejected: {reason}. {self.dropped_note(key)}"
        if key == "set_trial":  # Fewer tries, and then the engine says it.
            left = OPENING_TRIES - count
        if left <= 0:
            return f"Not accepted: {reason}."
        return f"Rejected ({left} {'retry' if left == 1 else 'retries'} left): {reason}."

    def dropped_note(self, name: str) -> str:
        return f"{name} is dropped for this turn (NAR-06); carry on without it."

    def fallback_due(self, pending: Pending) -> bool:
        """The prose was refused on its first try and every retry, so the engine writes the turn (NAR-07)."""
        return pending.narration is None and pending.rejections.get("prose", 0) > self.retries

    def make_offers(self, state: GameState) -> GameState:
        """Make the offers the player is owed before a turn, and return the state that holds them."""
        data = self.world.data
        if data and (
            talents.due(state)
            or talents.swap_due(state, data)
            or missed_skill_offers(state, data)
            or path_missed(state, data)
            or changes.due(state, data)
            or prices.due(state)
            or level_pace.due(state)
            or big_deeds.told_due(state)
            or talent_growth.told_due(state)
            or big_deeds.offer_due(state, data)
            or skill_growth.due(state, data)
            or talent_growth.offer_due(state, data)
        ):  # A Talent offer, the one swap (S2, D-079), or a missed skill or path pick (D-080 (13), D-101).
            sim = self.command_sim()
            talents.ensure_talent_offer(sim)
            offer_missed_picks(sim)
            self.commit_commands(sim)
            for line in ledger_lines(sim.events, data):
                self.console.print(f"  {line}")
            return sim.state
        return state

    def trim_start(self, tid: str, state: GameState) -> GameState:
        """A character made before D-214 who has not begun starts by its rule: the free everyday skills go."""
        if self.db.last_turn(tid) or not lessons.trim_due(state) or state.retired:
            return state
        sim = self.command_sim()
        lessons.trim(sim)
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return sim.state

    def refresh_offer(self) -> bool:
        """Before a screen shows it, draw an open Talent offer again when an older draw made it (D-197), and
        make the one swap offer a fated character is owed (D-207) and one more Talent a Level brought (D-257).
        A choice of how a skill grows that older rules made, and a trade they owe, are dealt here too (D-325).
        A character made before D-214 who has not begun starts by its rule. True when an offer was dealt: no
        turn has pushed it yet, and one that is lost is dealt again, with other cards once the pool has
        changed (D-261)."""
        tid = self.db.latest_timeline()
        if tid is None or self.pending_path.exists():
            return False
        state = self.db.load_state(tid)
        state = self.trim_start(tid, state)
        due = talents.stale(state) or talents.legend_swap_due(state)
        due = due or talent_growth.offer_due(state, self.rules.data)
        due = due or (skill_growth.due(state, self.rules.data) and not state.old_growth)
        if not due or not state.created or state.retired or state.dead:
            return False
        now = self.make_offers(state)
        return (now.talent_offers, now.growth_offer) != (state.talent_offers, state.growth_offer)

    def deal_offer(self) -> None:
        """`refresh_offer`, and what keeps a new offer as it was dealt."""
        if self.refresh_offer():
            self.console.print("An offer was dealt. Run `scripts/saves.sh push` now, so it stays as it is.")

    def ready_state(self, tid: str, state: GameState) -> GameState:
        """The state a turn begins from, once every offer owed is made; refused while a choice is open."""
        state = self.make_offers(self.trim_start(tid, state))
        if due := self.choices_due(state, self.begun()):
            raise ChoicesDue("The player must choose first (`session choose <kind> <id>`): " + "; ".join(due))
        return state

    def _talent_words(self, state: GameState, words: str) -> dict[str, str]:
        """What the page's Talent button sent with this move, for `fight_move`, or a refusal (D-261)."""
        said = unique_cards.pick(state, self.rules.data, words)
        if said is None:
            raise SessionError("Your Talent can't do that now. Look at what the page shows, and try again.")
        return said

    def begin(
        self,
        player_input: str,
        option: int | None,
        orders: Sequence[str] = (),
        trait: str | None = None,
        talent: str | None = None,
    ) -> None:
        self.no_pending()
        for order in orders:  # The page sends them with the player's next move (MF.S6).
            self.companion_step(order)
        tid = self.timeline()
        state = self.db.load_state(tid)
        if not state.created:
            raise SessionError("Create the character first with `session create`.")
        self.alive(state)
        data = self.world.data
        state = self.ready_state(tid, state)
        assert data is not None
        chosen = None
        breaks = None
        preview_only = False
        price_first = False
        tap = WEAVE_TAP.fullmatch(player_input.strip()) if option is None else None
        if tap is not None:  # A known weave's row: its price and modifier were on it, so it rolls (MA.S4).
            try:
                chosen = weave_move(state, data, int(tap.group(1)))
            except Rejected as exc:
                raise SessionError(f"No weave: {exc}.") from exc
            label = next(r["label"] for r in known_weave_rows(state, data) if r["n"] == int(tap.group(1)))
            player_input = f"{label} (woven)"
        if option is not None:
            if not 1 <= option <= len(state.suggested):
                raise SessionError(f"There is no option {option}.")
            action = state.suggested[option - 1]
            chosen = action.check
            if chosen is not None and state.fight is None:
                try:
                    check_preview(state, data, chosen)
                except Rejected:  # Closed since, as by a price too high now: the referee rolls a fresh one.
                    chosen = None
            last = self.db.last_turn(tid)
            if chosen is not None and state.fight is None:
                shown = option in self._side(self.shown_path, tid, last).get("shown", [])
                # Its modifier was never on screen, or something is at stake or has changed (MF8.S4, D-259).
                preview_only = not shown or self._asks_first(tid, state, chosen, action.label) is not None
            if chosen is not None and chosen.get("trick"):  # Its card was on the choice (D-254).
                chosen = {**chosen, "confirmed": True}
            if chosen is not None and chosen.get("weave"):  # Its price is asked for only once (D-232).
                chosen, price_first = {**chosen, "confirmed": True}, new_weave(chosen, state)
            breaks = action.breaks
            if player_input and (action.opens_fight or option in dict(offers.free(state))):
                raise SessionError(
                    "This approach rolls nothing, and --option keeps only its label. If the "
                    "player's words add nothing, leave them out; if they add something, begin with the words "
                    "alone."
                )
            player_input = f"{action.label} ({action.tag})" if action.tag and not chosen else action.label
        if not player_input:
            player_input = opening.workday(state, self.db.seed(tid)) if self.db.last_turn(tid) == 0 else ""
        if not player_input:
            raise SessionError("Say what the player does, or pass --option N.")
        says = self._talent_words(state, talent) if talent is not None else {}
        rides = chosen is not None and check_tool(chosen) == "fight_move"
        if chosen is not None and rides and (trait is not None or says):
            if trait is not None:  # One move, spent or refused together (MF.S6c).
                chosen = {**chosen, "ally_trait": trait == "on"}
            if says:
                chosen, says = {**chosen, "talent_says": says}, {}
            tried = apply_tool(self.command_sim(), "fight_move", chosen)
            if not tried.accepted:
                raise SessionError(f"Not with this move: {tried.reason}.")
        if trait is not None and not rides:
            self.companion_step("trait" if trait == "on" else "trait-off")
        pending = Pending(tid, self.db.last_turn(tid) + 1, player_input, None if preview_only else chosen)
        pending.says = says  # For the move that the narrator makes of the player's own words.
        if option is not None and breaks is not None:  # Always the price first, and any roll (Oath S5).
            pending.breaks, pending.chosen_check, pending.preview = breaks, None, chosen
        elif preview_only and chosen is not None:
            locked = self._locked(pending, chosen, state)
            pending.preview = self._asks_first(tid, state, locked, player_input)
            if pending.preview is None:
                pending.chosen_check = locked  # Nothing about it needs the player's go (D-259).
        elif price_first and chosen is not None and self.still_works(chosen):
            pending.chosen_check, pending.preview = None, chosen
        run = self.replay(pending)
        if chosen is not None and not run.outcomes and not run.downed:
            pending.chosen_check = None  # The check no longer applies; the referee may roll a fresh one.
            run = self.replay(pending)
        self.save_pending(pending)
        self.brief(pending, run)

    def still_works(self, chosen: dict[str, Any]) -> bool:
        """Whether a picked move can be made now, tried on a copy of the save."""
        return apply_tool(self.command_sim(), check_tool(chosen), chosen).accepted

    def sitting(self, tid: str) -> Sitting:
        """What the narrator has read of this run since `session prompt` (MF17.S3)."""
        return Sitting(self.db_path.with_name("sitting.json"), tid)

    def standing(self, sitting: Sitting, tid: str, fitted: budget.Fit) -> None:
        """The scenes, the story so far and the lore that this narrator has not read yet, and the names of
        those they have. With no sitting on, all of it."""
        out = self.console.print
        rows = self.db.recent_turn_rows(tid, len(fitted.recent), every=True)
        scenes_ = [Kept(_scene(said, told), "scenes of turns", str(n)) for n, said, told in rows]
        shown, left = sitting.tell(scenes_)
        for line in shown:
            out(line)
        parts = fitted.parts
        story: list[str] = [Kept("[Story so far:", "the story so far")]
        story += [
            Kept(budget.summary_line(s), "the story so far", f"{s.level} {s.span_start} to {s.span_end}")
            for s in sorted(parts.story, key=lambda s: (s.span_start, s.level != "chapter"))
        ]
        lore = [Kept(text, "lore", _heading(text)) for text in (*parts.digests, *parts.found)]
        told, more = sitting.tell(story)
        if told:
            out(escape("\n" + "\n".join(told) + "]"))
        found, known = sitting.tell(lore)
        if found:
            out(escape("[Lore and dossiers for this turn:\n" + "\n\n".join(found) + "]"))
        digests = {_heading(text) for text in parts.digests}  # Always the same, so not worth a name.
        fits = [name for name in known.get("lore", []) if name not in digests]
        if more:
            left["the story so far"] = ["every earlier part"]
        if fits:
            left["lore and dossiers that fit this turn"] = fits
        if left:
            out(escape(left_line(left)))

    def recap(self) -> None:
        """What lasts in this run and the narrator has not read yet, read between turns so that no brief has
        to carry it (MF17.S3): after `prompt`, and after a switch to another run."""
        tid = self.timeline()
        state, sitting = self.db.load_state(tid), self.sitting(tid)
        if not state.created:
            return
        rows = self.db.recent_turns(tid, self.config.recent_turns)  # As far back as a trick may quote.
        layers = memory.layers(state, self.world, self.db, tid, "")
        self.standing(sitting, tid, budget.fit(rows, layers, "", self.config.max_input_tokens_per_turn))
        lasting = [x for x in due_lines(state, self.world) if isinstance(x, Kept)]
        told, _ = sitting.tell(lasting, extras=False)  # `prompt` has just listed what each skill can do.
        if told:
            self.console.print(escape("[Lasting material: " + "\n".join(told) + "]"))
        self.tell_story_notes(sitting, tid)
        sitting.save()

    def brief(self, pending: Pending, run: Replay) -> None:
        """What the API narrator would see this turn, minus the canon prefix (`session prompt`), and minus
        what this narrator has read since that step and has not changed (MF17.S3)."""
        self.show_blows(pending, run)  # First, so the page can go out while the rest is read.
        state = self.db.load_state(pending.timeline)
        sitting = self.sitting(pending.timeline)
        out = self.console.print
        out(f"[bold]Turn {pending.turn}[/bold] · timeline {pending.timeline[:8]}")
        fitted = self.fit(pending, state)
        self.standing(sitting, pending.timeline, fitted)
        backlog = len(scenes.owed_spans(self.db, pending.timeline))
        if backlog > 1:
            out(f"[{backlog} earlier scenes have no summary: run `session backfill` before the next turn.]")
        out(f"\n[Character sheet: {json.dumps(state_view(state, self.world.data), separators=(',', ':'))}]")
        lines = due_lines(state, self.world, pending.turn)
        due = "\n".join(lines)
        told, left = sitting.tell(lines)
        out(f"[Due: {escape(chr(10).join(told))}]")
        if left:
            out(escape(left_line(left)))
        self.tell_story_notes(sitting, pending.timeline)
        sitting.save()
        out(escape(violence_line(state, self.config.violence)))
        assert self.world.data is not None
        day = days.line(state, self.world.data, pending.player_input)
        if offered := offers_line(state, pending.player_input, day):
            out(escape(offered))
        if talk := gods_talk(due, pending.player_input, fitted.recent):
            out(escape(talk))
        if people := people_talk(state, self.world.data, pending.player_input, fitted.recent, pending.turn):
            out(escape(people))
        end = reminder(state, fitted.recent, scenes=self.last_scenes(pending), turn=pending.turn)
        out(f"\nThe player: {escape(pending.player_input)}\n\n{escape(end)}")
        out(f"\nInput estimate: {fitted.estimate} tokens (estimate)")
        if fitted.over:
            cap = self.config.max_input_tokens_per_turn
            out(escape(f"[over_budget: still over the {cap}-token cap after trimming; sent as it is.]"))
        self.next_step(pending, run, scribe=True)

    def tell_story_notes(self, sitting: Sitting, tid: str) -> None:
        """The player's notes on the telling that this narrator has not read yet (D-291)."""
        told, left = sitting.tell(story_notes.lines(self.db.story_notes(tid)))
        if told:
            self.console.print(escape("\n" + "\n".join(told) + "]"))
        if left:
            self.console.print(escape(left_line(left)))

    def story_notes(self, stop: int | None = None, follow: int | None = None) -> None:
        """`session story-notes`: list them, or stop or follow one again. No turn passes."""
        for n, on in ((stop, False), (follow, True)):
            if n is not None:
                self.follow_story_note(n, on)
        for line in story_notes.listed(self.db.story_notes(self.timeline())):
            self.console.print(line, markup=False, highlight=False, soft_wrap=True)
        if stop is not None or follow is not None:
            self.refresh_page()

    def follow_story_note(self, n: int, on: bool) -> StoryNote:
        """Stop a note (`on` false) or follow it again, and give it back as it is now."""
        tid = self.timeline()
        held = [x.n for x in story_notes.followed(self.db.story_notes(tid))]
        if on and n not in held and len(held) >= story_notes.MOST:
            raise SessionError(story_notes.FULL)
        if not self.db.follow_story_note(tid, n, on):
            raise SessionError(f"There is no story note {n}.")
        return next(x for x in self.db.story_notes(tid) if x.n == n)

    def last_scenes(self, pending: Pending) -> list[str]:
        """The last scenes that stand, to say how they closed: the brief itself shows fewer (D-235)."""
        return [prose for _, _, prose in self.db.recent_turn_rows(pending.timeline, HABIT_SCENES)]

    def fit(self, pending: Pending, state: GameState) -> budget.Fit:
        """This turn's input below the cached prefix, trimmed to the budget (M3 S3, D-086).

        The brief prints it and `commit` stores its estimate as the turn's `tokens_in` (session play has
        no provider count). Both read the same save, so they agree.
        """
        recent = self.db.recent_turns(pending.timeline, _RECENT_SHOWN)
        layers = memory.layers(state, self.world, self.db, pending.timeline, pending.player_input)
        rest = latest_rest(
            state,
            self.world,
            pending.player_input,
            self.config.violence,
            recent,
            turn=pending.turn,
            scenes=self.last_scenes(pending),
        )
        rest = "\n".join((*story_notes.lines(self.db.story_notes(pending.timeline)), rest))
        return budget.fit(recent, layers, rest, self.config.max_input_tokens_per_turn)

    def tell_talent(self, pending: Pending, run: Replay) -> None:
        """What the unique Talent did in the move, which the summary of the blows leaves out, and what it did
        the turn before, which may still be coming (D-261)."""
        if not run.fighting:
            return
        data, last = self.world.data, pending.turn - 1
        before = [(e["type"], e["payload"]) for e in self.db.events(pending.timeline) if e["turn"] == last]
        for words, events in (
            ("part of that result", run.sim.events),
            ("the turn before, so it may still be at work", before),
        ):
            if done := ledger_lines([e for e in events if _by_unique(*e)], data):
                told = "; ".join(Text.from_markup(line).plain for line in done)
                self.console.print(escape(f"[Their Talent, {words}: {told}.]"))

    def next_step(self, pending: Pending, run: Replay, *, scribe: bool = False) -> None:
        """What to do now. `scribe` adds the scribe step's words before the prose, once a turn, so the
        prose and every call can go in together with `finish`."""
        out = self.console.print
        self.show_blows(pending, run)
        if pending.narration is None:
            for type_, payload in run.sim.events:
                if type_ in ("check_resolved", "check_rerolled"):
                    word = "check" if type_ == "check_resolved" else "reroll"
                    out(f"Engine {word}: {escape(json.dumps(payload))}")
            if rerollable(run.sim) is not None:
                out("The check failed and a reroll is left: ask the player; `session reroll` rolls it.")
            if tollable(run.sim) is not None:
                payer = toll_held(run.sim.state, run.sim.rules.data)
                assert payer is not None
                price = toll_words(run.sim.state, payer)
                mana = " (`session toll mana` in mana)" if "mana" in price else ""
                out(
                    f"The check failed: ask if the player pays {price} to pass; `session toll` pays it{mana}."
                )
            if can_spend_late(run.sim) is not None:
                name = talents.name_of(run.sim.state, run.sim.rules.data, "own_early")
                out(
                    escape(
                        f"Ask if the player spends {name} on this roll, which then has a better result; the "
                        "next fight starts with 1 less. `session early` does it."
                    )
                )
            if run.could_forget:
                out(
                    "A blow brings the character down: before any prose, ask if the player gives up one "
                    f"skill for good to stay up: {', '.join(run.could_forget)}. "
                    "`session forget <skill>` does it."
                )
            if passable(run.sim) is not None:
                name = talents.name_of(run.sim.state, run.sim.rules.data, "another_way")
                out(
                    escape(
                        f"The check failed: if it was to get past something, ask if the player uses {name}; "
                        "`session way` takes another way."
                    )
                )
            if keepable(run.sim) is not None:
                name = talents.name_of(run.sim.state, run.sim.rules.data, "saved_luck")
                out(
                    escape(
                        f"A good roll: ask if the player puts it away with {name}, which makes this check "
                        "fail; `session luck keep` does it."
                    )
                )
            step = any(t == "trial_step" for t, _ in run.sim.events)
            what = "Trial" if step else "gift" if run.gift_only else "fight"
            for summary in run.summaries:
                out(f"Engine {what}: {escape(summary)}")
            self.tell_talent(pending, run)
            if run.sim.state.cooldowns:
                rest = ", ".join(f"{k} ({n})" for k, n in run.sim.state.cooldowns.items())
                out(f"Resting skills, exchanges left: {escape(rest)}. Suggest none of them.")
            if gone := limits.burnt(run.sim.state):  # Push Your Luck (D-216).
                out(f"Burnt out until a full rest: {escape(', '.join(gone))}. Suggest none of them.")
            # Once a move is made, or none is to come, the foes' next moves are known (D-232).
            if run.moves or "fight_move" not in self.offered(pending, run):
                assert self.world.data is not None
                if shown := foe_moves.words(run.sim.state, self.world.data):
                    out(escape(shown))
            if run.downed:
                out(escape(DOWNED_NOTE.format(summary=" ".join(run.summaries))))
            elif run.gift_only:
                out(escape(NARRATE_DONE.format(outcomes=GIFT_WORKS)))
            elif run.outcomes:
                note = ", then ".join(OUTCOME_MEANINGS[o] for o in run.outcomes)
                out(escape(NARRATE_OUTCOME.format(outcomes=note)))
                if told := moves_note(run.moves):
                    out(escape(told))
        if pending.waiting:
            self.show_preview(pending)
            go = "goes ahead" if pending.preview is None or pending.facing is not None else "rolls it"
            out(f"Step: show the player the preview and wait. `session go` {go}; `abandon` backs off.")
            return
        names = self.offered(pending, run)
        if pending.stays_out and pending.narration is None:
            out(STAYS_OUT)
        if run.sim.trial_opens:
            out(escape(trial_opening(run.sim)))
            out("Step: `session tool set_trial --file data/tool.json`, then the prose.")
            return
        if pending.narration is None:
            if notes := scene_notes(run.sim):
                out(escape(notes))
            types = [t for t, _ in run.sim.events]
            if longer := lengths.outcome_note(
                self.db.load_state(pending.timeline), run.sim.state, types, pending.turn
            ):
                out(escape(longer))
            if names:
                referee = referee_prompt(
                    run.sim.state,
                    pending.player_input,
                    moved=bool(run.moves),
                    opened=not run.fighting and began(run.sim),
                )
                referee = self.short(pending, referee)
                out(escape(referee.replace("reply with the single word NONE", "write the prose")))
                tools = " or ".join(f"`session tool {n} --file data/tool.json`" for n in names)
                out(f"Step: {tools} if it rolls, else the prose.")
            elif began(run.sim) and offers.opens(run.sim.state, pending.player_input):
                out(escape(NOBODY_STRUCK.format(foes=foe_names(run.sim.state), marker=CHECK_MARKER)))
            after = self.offered(pending, run, scribe=True)
            if scribe:
                owed = run.owed if run.owed is not None and run.owed.tool in after else None
                words = scribe_prompt(after, owed, self.read_from(pending), run.sim.state)
                out(escape(self.short(pending, words)))
            out(f"Tools with the prose: {', '.join(after)}.")
            if "start_fight" in after and run.sim.state.fight is None and self.near_a_rift(run.sim.state):
                out(LOOK_FIRST)
            out(
                "Step: write the prose to data/narration.md and the scribe step's calls, suggest_actions "
                'last, to data/calls.json as [{"name": ..., "args": {...}}, ...], then `session finish '
                "data/narration.md data/calls.json`. It checks both and commits the turn, or changes nothing."
            )
            return
        owing = run.owed is not None and run.owed.tool in names and not run.sim.summaries
        if run.sim.suggested or "suggest_actions" in pending.dropped_names():
            if owing:
                assert run.owed is not None
                out(f"Still owed: {run.owed.tool} for turns {run.owed.span_start} to {run.owed.span_end}.")
            out(f"Options recorded. Other tools now: {', '.join(names) or 'none'}. Then `session commit`.")
            return
        words = scribe_prompt(names, run.owed if owing else None, self.read_from(pending), run.sim.state)
        out(escape(self.short(pending, words)))
        out(f"Tools now: {', '.join(names)}. `session tools` shows their fields.")
        out("Step: each call's JSON in data/tool.json, then `session tool <name> --file data/tool.json`.")

    def near_a_rift(self, state: GameState) -> bool:
        """Whether this scene may come upon a floor, or foes of one, that the brief does not describe."""
        assert self.world.data is not None
        return bool(rifts.lines(state, self.world.data))

    def read_from(self, pending: Pending) -> int:
        """The first of the turns the narrator has in front of them: those the brief shows, and before them
        the ones read or written this sitting. A summary the save owes needs only the text of older ones."""
        first, sitting = pending.turn - _RECENT_SHOWN, self.sitting(pending.timeline)
        rows = self.db.recent_turn_rows(pending.timeline, _SPAN_READ, every=True) if sitting.on else []
        for n, said, told in reversed(rows):
            if not sitting.has("scenes of turns", str(n), _scene(said, told)):
                break
            first = min(first, n)
        return first

    def short(self, pending: Pending, words: str) -> str:
        """A step's words, with the rules that `session prompt` has printed only pointed at (MF17.S3)."""
        sitting = self.sitting(pending.timeline)
        for name, (rules, pointer) in STEP_RULES.items():
            if rules in words and sitting.has(RULES, name, rules):
                words = words.replace(rules, pointer)
        return words

    def tool(self, name: str, raw: str, file: str | None = None) -> None:
        if file is not None:
            self.need_new(Path(file))
            raw = Path(file).read_text(encoding="utf-8")  # No shell quoting to break the JSON (D-041).
        pending = self.need_pending()
        if pending.waiting:
            raise SessionError(
                "A preview is waiting for the player: `session go` or `session abandon` first."
            )
        run = self.replay(pending)
        names = self.offered(pending, run)
        if name in pending.dropped_names():
            self.console.print(f"[yellow]{escape(self.dropped_note(name))}[/yellow]")
            self.next_step(pending, run)
            return
        try:
            args = json.loads(raw)
        except json.JSONDecodeError as exc:
            if name not in names:
                raise SessionError(f"The arguments are not JSON: {exc}") from exc
            note = self.reject(pending, name, f"the arguments are not JSON: {exc}", {"raw": raw})
            raise SessionError(note) from exc
        if name not in names:
            raise SessionError(f"{name} is not available now. Tools now: {', '.join(names) or 'none'}.")
        if file is not None:  # Taken or refused, the next step needs its own.
            self.mark_used(Path(file))
        if (
            name in ("fight_move", "cast")
            and isinstance(args, dict)
            and args.get("weave")
            and not self.known_weave(run.sim.state, args)
        ):
            self.weave_tool(pending, run, name, args)  # A new one's price waits for the player's go (MA.S4).
            return
        if name == "fight_move" and isinstance(args, dict) and pending.says and not run.moves:
            args = {"talent_says": pending.says} | args  # What the player tapped goes with it.
        if name == "fight_move" and isinstance(args, dict) and args.get("move") == fight_tricks.MOVE:
            self.trick_tool(pending, run, name, args)
            return
        first = not (run.outcomes or run.moves or pending.chosen_check is not None)
        if name == "fight_move" and isinstance(args, dict) and (held := waits(run.sim, args, first=first)):
            pending.preview = held  # A spell that a blocking foe would waste (MF11.S5b).
            self.save_pending(pending)
            self.next_step(pending, run)
            return
        assert self.world.data is not None
        if (
            name in ("request_check", "cast")
            and run.sim.state.fight is None
            and not run.outcomes
            and not (
                name == "cast" and never_rolls(self.world.data, args)
            )  # It runs below, as a call of its own (D-227).
        ):
            try:  # Validate before locking, so a refused check fixes nothing.
                check_preview(run.sim.state, self.world.data, args)
                used = used_already(run.sim.events)
                check_said(run.sim.state, self.world.data, pending.player_input, args, used)
                locked = self._locked(pending, args, run.sim.state)
                check_preview(run.sim.state, self.world.data, locked)
            except (Rejected, ValueError, KeyError, TypeError) as exc:
                self.console.print(
                    f"[yellow]{escape(self.reject(pending, name, refusal_words(exc), args))}[/yellow]"
                )
                return
            pending.preview = self._asks_first(pending.timeline, run.sim.state, locked, pending.player_input)
            if pending.preview is None:
                self.roll(pending, locked)  # Nothing about it needs the player's go (D-259).
                run = self.replay(pending)
            self.save_pending(pending)
            self.next_step(pending, run)
            return
        before = len(run.sim.events)
        faced = self.faces(pending, run, name, args)
        if faced is not None and not isinstance(faced, str):
            pending.facing, pending.facing_call = faced.payload(), {"name": name, "args": args}
            self.save_pending(pending)
            self.next_step(pending, run)
            return
        result = ToolResult(name, False, reason=faced) if faced else apply_tool(run.sim, name, args)
        if not result.accepted:
            note = self.reject(pending, name, result.reason, args)  # NAR-06: nothing kept, retries counted.
            self.console.print(f"[yellow]{escape(note)}[/yellow]")
            if name == "set_trial" and pending.rejections[name] >= OPENING_TRIES:
                assert self.world.data is not None  # The engine says who judges (NAR-07).
                pending.calls.append({"name": name, "args": trials.filled(run.sim.state, self.world.data)})
                self.save_pending(pending)
                self.console.print("The engine opened the Trial itself.")
                self.next_step(pending, self.replay(pending), scribe=True)
                return
            if name in pending.dropped_names():
                self.next_step(pending, run)
            return
        pending.calls.append({"name": name, "args": args})
        self.save_pending(pending)
        self.console.print(escape(json.dumps(result.payload())))
        for line in ledger_lines(run.sim.events[before:], self.world.data):
            self.console.print(f"  {line}")
        self.next_step(pending, self.replay(pending))

    @staticmethod
    def known_weave(state: GameState, args: dict[str, Any]) -> bool:
        """Whether this call's weave was cast before, so it is a move like any other (D-232)."""
        skill, ids = args.get("skill"), args["weave"]
        return (
            isinstance(skill, str)
            and isinstance(ids, list)
            and all(isinstance(i, str) for i in ids)
            and affinity.knows_weave(state, skill, ids)
        )

    def weave_tool(self, pending: Pending, run: Replay, name: str, args: dict[str, Any]) -> None:
        """A new weave never rolls on the narrator's word: its price and modifier wait for the player's go, so
        it is the turn's first check and comes without `confirmed` (MA.S4, D-050)."""
        reason = None
        if args.get("confirmed"):
            reason = (
                "the player confirms a weave: send it without confirmed, and its price waits for `session go`"
            )
        elif run.outcomes or run.moves or pending.chosen_check is not None:
            reason = "a weave waits for the player's go, so it must be the turn's first check"
            if run.moves:  # The second move of a turn (D-237 S4).
                reason += ": write the prose, and let it be the player's next move"
        if reason is None:
            seen = apply_tool(run.sim, name, args)  # Unconfirmed: validated and priced, nothing emitted.
            reason = None if seen.accepted else seen.reason
        if reason is None and name == "cast":
            assert self.world.data is not None
            try:
                check_said(run.sim.state, self.world.data, pending.player_input, args)
            except Rejected as exc:
                reason = str(exc)
        if reason is not None:
            self.console.print(f"[yellow]{escape(self.reject(pending, name, reason, args))}[/yellow]")
            return
        locked = {**args, "confirmed": True}
        if name == "cast":
            locked = {**self._locked(pending, args, run.sim.state), "confirmed": True}
        pending.preview = locked
        self.save_pending(pending)
        self.next_step(pending, run)

    def trick_tool(self, pending: Pending, run: Replay, name: str, args: dict[str, Any]) -> None:
        """A typed trick never rolls on the narrator's word: its card waits for the player's go (D-254)."""
        seen = self._side(self.previews_path, pending.timeline, pending.turn)
        first = not (run.outcomes or run.moves or pending.chosen_check is not None)
        try:
            check = offer_trick(run.sim, seen, args, first=first)
        except Rejected as exc:
            self.console.print(f"[yellow]{escape(self.reject(pending, name, str(exc), args))}[/yellow]")
            return
        self._write_side(self.previews_path, pending.timeline, pending.turn, seen)
        pending.preview = check
        self.save_pending(pending)
        self.next_step(pending, run)

    def narrate(self, path: Path) -> None:
        pending = self.need_pending()
        if pending.waiting:
            raise SessionError(
                "A preview is waiting for the player: `session go` or `session abandon` first."
            )
        run = self.replay(pending)
        replacing = pending.narration is not None
        if not self.submit_prose(pending, run, path):
            return
        self.save_pending(pending)
        self.console.print("Prose replaced." if replacing else "Prose accepted.")
        self.next_step(pending, run)

    def submit_prose(self, pending: Pending, run: Replay, path: Path) -> bool:
        """Check the prose and set it on the turn; a refusal is counted, saved and printed (NAR-07)."""
        if run.sim.trial_opens:
            raise SessionError("Say who judges the Trial first: `session tool set_trial`.")
        text = strip_action_list(path.read_text(encoding="utf-8")).strip()
        # The engine fills the markers in at commit; they are not the narrator's numbers.
        bare = ODDS_MARKER.sub("", text)
        problems = ["the prose is empty"] if not text else prose_problems(bare, run.allowed)
        recent = [n for _, n in self.db.recent_turns(pending.timeline, self.config.recent_turns)]
        assert self.world.data is not None
        told = [pending.player_input, *recent]
        problems += first_names.doubled(run.sim.state, self.world.data, bare, told)
        if repeats_earlier_turn(bare, recent):
            problems.append("it repeats earlier narration; answer what the player just did with new events")
        if len(run.moves) > 1 and text.count(CHECK_MARKER) != sum(run.moves):  # A line for each roll.
            problems.append(
                f"write {CHECK_MARKER} once for each move that rolled dice: {sum(run.moves)} here"
            )
        elif run.outcomes and not run.gift_only and any(run.moves or [True]) and CHECK_MARKER not in text:
            problems.append(f"put {CHECK_MARKER} on its own line where the check's result lands")
        if problems:
            self.reject(pending, "prose", "")
            self.console.print("[yellow]Not accepted: " + escape("; ".join(problems)) + ".[/yellow]")
            if self.fallback_due(pending):
                self.console.print(
                    f"The prose was refused {self.retries + 1} times (NAR-07). `session commit` now saves "
                    "a fallback turn in the engine's words, or `narrate` once more."
                )
            return False
        if pending.narration:  # This prose takes its place.
            run.sim.told.pop()
        pending.narration = place_notices(text, run.sim.events)
        run.sim.told.append(pending.narration)
        run.sim.prose = pending.narration
        return True

    def finish(self, prose: Path, calls_file: Path) -> None:
        """The prose, every scribe call and the commit in one step, so a turn needs one command after the
        roll instead of one per call (D-160). All or nothing: the turn file keeps what it held before,
        plus the refusal counts, until the commit goes through.
        """
        pending = self.need_pending()
        if pending.waiting:
            raise SessionError(
                "A preview is waiting for the player: `session go` or `session abandon` first."
            )
        self.need_new(calls_file)
        calls = self.read_calls(calls_file)
        run = self.replay(pending)
        if not self.submit_prose(pending, run, prose):
            raise SessionError("Nothing was committed.")  # Exit 1, so no command after it goes ahead.
        refused: list[tuple[str, str, Any]] = []
        for call in calls:
            name, args = call["name"], call["args"]
            if name in pending.dropped_names():
                self.console.print(f"[yellow]{escape(self.dropped_note(name))}[/yellow]")
                continue
            names = self.offered(pending, run)
            if name not in names:
                refused.append((name, f"not available now. Tools now: {', '.join(names) or 'none'}", None))
                continue
            faced = self.faces(pending, run, name, args)
            if faced is not None and not isinstance(faced, str) and not refused:
                self.stop_before(faced, pending.weighed, "finish")
            kept_out = faced if isinstance(faced, str) else ""
            result = ToolResult(name, False, reason=kept_out) if kept_out else apply_tool(run.sim, name, args)
            if result.accepted:
                pending.calls.append({"name": name, "args": args})
            else:
                refused.append((name, result.reason, args))
                run = self.replay(pending)  # A refused call must leave nothing behind for the next one.
        if refused:
            before = self.need_pending()
            # Only the first refusal counts (NAR-06): the later ones may follow from it.
            name, reason, args = refused[0]
            note = f"Rejected: {reason}." if args is None else self.reject(before, name, reason, args)
            self.console.print(f"[yellow]{escape(f'{name}: {note}')}[/yellow]")
            for name, reason, _ in refused[1:]:
                self.console.print(f"[yellow]{escape(f'{name}: also refused: {reason}.')}[/yellow]")
            raise SessionError(
                f"Nothing was committed. Fix {calls_file.name} (keep the calls that were not named) and run "
                "the same `session finish` again."
            )
        self.seen_first(pending, run)
        self.day_first(pending, run)
        before_turn = self.db.load_state(pending.timeline)
        self.all_told(before_turn, run.sim.state, prose)
        types = [t for t, _ in run.sim.events]
        asked = lengths.of_turn(before_turn, run.sim.state, types, pending.turn, self.last_scenes(pending))
        self.commit(pending)
        self.mark_used(calls_file)
        words = scene_words(self.db.last_scene(pending.timeline))
        self.console.print(lengths.line(words, asked))
        self.say_unwritten(before_turn, run.sim.state)

    def say_unwritten(self, before: GameState, now: GameState) -> None:
        """A skill learned this turn whose ways to grow aren't written yet: somebody has to (D-325)."""
        data = self.world.data
        if data is None:
            return
        new = [s for s in data.skills if s.id in now.skills and s.id not in before.skills]
        if waiting := ", ".join(s.name for s in new if skill_growth.waits(now, data, s)):
            self.console.print(
                f"For whoever builds the game, not for the player: no ways to grow are written for {waiting} "
                "yet (D-325). Tell the coordinator, once."
            )

    def say_evolutions(self, state: GameState) -> None:
        """Skills were picked to evolve, and not all of it is written yet: somebody has to (D-327)."""
        data = self.world.data
        if data is None or evolutions.to_pick(state, data):
            return
        if waiting := "; ".join(" and ".join(p.skills) for p in evolutions.missing(state, data)):
            self.console.print(
                f"For whoever builds the game, not for the player: no evolution is written yet for {waiting} "
                "(D-327). Tell the coordinator, once."
            )

    def read_calls(self, path: Path) -> list[dict[str, Any]]:
        """The scribe step's calls from their file, in order."""
        try:
            calls = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SessionError(f"{path.name} is not JSON: {exc}. Nothing was recorded.") from exc
        if not isinstance(calls, list) or not all(
            isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("args"), dict)
            for c in calls
        ):
            raise SessionError(
                f'{path.name} must be a list of {{"name": ..., "args": {{...}}}}. Nothing was recorded.'
            )
        return calls

    def look(self, calls_file: Path) -> None:
        """What the calls that lead somewhere come upon, before the prose (D-260). They are tried on a copy of
        the turn and nothing is recorded, so no floor is described that the character could not reach now."""
        pending = self.need_pending()
        if pending.waiting:
            raise SessionError(
                "A preview is waiting for the player: `session go` or `session abandon` first."
            )
        run = self.replay(pending)
        for call in self.read_calls(calls_file):
            names = self.offered(pending, run, scribe=True)
            if call["name"] not in names:
                raise SessionError(f"{call['name']} is not available now. Tools now: {', '.join(names)}.")
            faced = self.faces(pending, run, call["name"], call["args"])
            if isinstance(faced, danger.Danger):
                self.stop_before(faced, pending.weighed, "look")
            if faced:
                raise SessionError(f"{call['name']}: {faced}. Nothing was recorded or counted.")
            result = apply_tool(run.sim, call["name"], call["args"])
            if not result.accepted:
                raise SessionError(
                    f"{call['name']} would be refused: {result.reason}. Nothing was recorded or counted."
                )
        looks = arrivals.reached(run.sim)
        if not looks:
            self.console.print("Nothing there has a description of its own. Write the prose.")
            return
        self.show_looks(pending, looks)
        self.console.print("Now the prose, then `session finish` with these calls among the others.")

    def faces(
        self, pending: Pending, run: Replay, name: str, args: dict[str, Any]
    ) -> danger.Danger | str | None:
        """The fight this call leads into, when the player would probably lose it and hasn't been told
        (D-323), or why the call is refused: they were, and stayed out. Foes that come unasked leave them no
        choice, so that is only noted for the Ledger."""
        if name not in danger.LEADS or not isinstance(args, dict):
            return None
        self.tell_dared(pending, run.sim, name)
        found = danger.ahead(run.sim, name, args, pending.weighed)
        if found is None or any(row["key"] == found.key for row in pending.dared):
            return None
        if found.key in pending.stays_out:
            return STAYED_OUT
        if name == "start_fight" and args.get("sprung") is True:
            pending.dared.append({"key": found.key, "danger": found.payload(), "more": {"sprung": True}})
            self.tell_dared(pending, run.sim, name)
            return None
        return found

    def stop_before(self, found: danger.Danger, weighed: dict[str, int], step: str) -> NoReturn:
        """Show the player the danger and wait. Nothing of this step is kept."""
        held = self.need_pending()
        held.facing, held.weighed = found.payload(), weighed
        self.save_pending(held)
        self.show_preview(held)
        raise SessionError(
            "Nothing was committed, and no try was used. The player hears of this danger first: show the "
            f"preview and wait. `session go` goes in, and then you run the same `session {step}` again; "
            "`abandon` backs off."
        )

    def show_looks(self, pending: Pending, looks: dict[str, str]) -> None:
        """Describe these, and note that this narrator has read them."""
        self.console.print(escape(arrivals.words(looks)))
        pending.looked = list(dict.fromkeys([*pending.looked, *looks]))
        pending.unreached = [key for key in pending.unreached if key not in looks]
        self.save_pending(pending)
        sitting = self.sitting(pending.timeline)
        for key, look in looks.items():
            sitting.read(arrivals.GROUP, key, look)
        sitting.save()

    def seen_first(self, pending: Pending, run: Replay) -> None:
        """A scene that reaches a floor or a kind of foe is told by a narrator who has read what it is like
        (D-260). The stop costs no retry and comes once; what `look` described is where the scene goes. Once
        dice have rolled they decide that, so then the scene is asked once and may stay behind (D-315)."""
        looks = arrivals.reached(run.sim)
        sitting = self.sitting(pending.timeline)
        new = {
            key: look
            for key, look in looks.items()
            if key not in pending.looked and not sitting.has(arrivals.GROUP, key, look)
        }
        if new:
            self.show_looks(self.need_pending(), new)
            raise SessionError(
                "Nothing was committed, and no try was used. Work what can be seen into the prose, then run "
                "the same `session finish` again."
            )
        gone = [key for key in pending.looked if key not in looks and key not in pending.unreached]
        if gone and arrivals.TOOLS.isdisjoint(pending.dropped_names()):
            if run.outcomes or run.moves:
                held = self.need_pending()
                held.unreached += gone
                self.save_pending(held)
                raise SessionError(
                    f"Nothing was committed, and no try was used. `session look` described {', '.join(gone)}"
                    ", and these calls don't lead there. If the roll kept the character from it, take "
                    "whatever the prose tells of it out and run the same `session finish` again. If the "
                    "scene does go there, put back the calls that lead there first."
                )
            raise SessionError(
                f"Nothing was committed. `session look` described {', '.join(gone)} for this scene, and the "
                "calls no longer lead there: put back the calls that do."
            )

    def all_told(self, before: GameState, after: GameState, prose: Path) -> None:
        """A fight's scene shows all who fight beside the character (MF22.S14). The stop costs no try."""
        if left_out := allies.unnamed(before, after, prose.read_text(encoding="utf-8")):
            raise SessionError(
                f"Nothing was committed, and no try was used. {' and '.join(left_out)} fought beside the "
                "character this turn, and the prose doesn't name them. Show what each did, as "
                "`Engine fight:` says, then run the same `session finish` again."
            )

    def day_first(self, pending: Pending, run: Replay) -> None:
        """A scene in which the character rests for a day or is away shows what came up meanwhile, or why it
        was quiet (D-321). The stop costs no try and comes once a turn: the words may tell it another way."""
        day = run.sim.day_away
        if pending.day_asked or day is None:
            return
        if {day_away.CAME_UP, day_away.QUIET}.isdisjoint(t for t, _ in run.sim.events):
            return
        assert self.world.data is not None
        known = bool(days.line(self.db.load_state(pending.timeline), self.world.data, pending.player_input))
        if known and day_away.told_in(day, pending.narration or ""):
            return
        held = self.need_pending()
        held.day_asked = True
        self.save_pending(held)
        self.console.print(escape(days.words(day)))
        raise SessionError(
            "Nothing was committed, and no try was used. "
            + ("The scene doesn't seem to show what that day held. " if known else "")
            + "Work it into the prose, or leave the prose as it is where it tells this already, then run the "
            "same `session finish` again."
        )

    def commit(self, pending: Pending | None = None) -> None:
        pending = pending or self.need_pending()
        run = self.replay(pending)
        if pending.waiting:
            raise SessionError(
                "A preview is waiting for the player: `session go` or `session abandon` first."
            )
        fallback = self.fallback_due(pending)
        if pending.narration is None and not fallback:
            raise SessionError("Write and `narrate` the prose before committing.")
        no_options = "suggest_actions" in pending.dropped_names()
        if not fallback and not run.sim.suggested and not no_options:
            raise SessionError("Call suggest_actions before committing: the player needs options.")
        for call in pending.dropped:  # NAR-06: the failure is logged with the turn.
            run.sim.emit("tool_call_dropped", {"tool": call["name"], "args": call["args"]})
        if pending.rejections:  # What was refused before the turn went through (OPS-06, D-169).
            run.sim.emit("refusals_counted", {"counts": dict(pending.rejections)})
        shown: list[int] = []
        if pending.narration is None:
            narration = render_fallback(run.sim)  # The previous suggestions stay (NAR-07).
            run.sim.story_told = None  # The engine's own scene tells no story's end (MF11.S5a).
        elif not run.sim.suggested:
            run.sim.emit("actions_suggested", {"actions": []})  # Old actions would no longer fit.
            narration = strip_markers(pending.narration)
        else:
            narration, shown = self.stamp_odds(pending.narration, run.sim.state)
            if shown:  # So the page can say why, long after this step (D-188).
                run.sim.emit("odds_shown", shown_event(run.sim.state, self.rules.data, shown, narration))
        if pending.narration is None or not run.sim.suggested:
            wayback.ensure(run.sim)  # An engine-written turn still offers the way back (M4.S3, D-145).
            trial_fight.ensure(run.sim)
            if trials.ensure(run.sim):  # And a Trial its approaches, each marked (MF8.S10).
                told = f"{narration}\n\n{trials.offer_lines(run.sim.state)}"
                narration, shown = self.stamp_odds(told, run.sim.state)
                run.sim.emit("odds_shown", shown_event(run.sim.state, self.rules.data, shown, narration))
        tokens_in = self.fit(pending, self.db.load_state(pending.timeline)).estimate
        record = TurnRecord(pending.turn, pending.player_input, narration, fallback, tokens_in, 0, 0)
        stored = self.summaries_to_store(pending, run)
        settle_turn(run.sim, pending.narration or "")
        self.db.commit_turn(
            pending.timeline, record, run.sim.events, run.sim.rng.state(), run.sim.state, stored
        )
        self.clean_up(pending, shown)
        self.console.print(escape(narration))
        for line in ledger_lines(run.sim.events, self.world.data):
            if line not in narration:
                self.console.print(f"  {line}")
        if any(type_ in ("level_up", "renown_gained") for type_, _ in run.sim.events):
            self.console.print(sheet(run.sim.state, self.world), soft_wrap=False)
        after = self.db.load_state(pending.timeline)
        if after.created and after.fight is None and not after.retired and not after.dead:
            self.make_offers(after)  # What this turn brought is on its own screen (D-257).
        self.menu()

    def clean_up(self, pending: Pending, shown: list[int]) -> None:
        """What is left once the turn is in the save. The file goes last: while it stands, `settle_saved` can
        do all of this again."""
        self.wrote(pending.timeline)
        self._write_side(self.shown_path, pending.timeline, pending.turn, {"shown": shown})
        self.pending_path.unlink()

    def wrote(self, tid: str) -> None:
        """The scene just saved is one the narrator knows: they wrote it."""
        sitting = self.sitting(tid)
        for n, said, told in self.db.recent_turn_rows(tid, 1, every=True):
            sitting.read("scenes of turns", str(n), _scene(said, told))
        sitting.save()

    @staticmethod
    def summaries_to_store(pending: Pending, run: Replay) -> list[Summary]:
        """The accepted summary, or the engine's template once the tool was refused three times (M3)."""
        owed = run.owed
        if owed is None:
            return []
        if run.sim.summaries:
            return [owed.summary(s["text"]) for s in run.sim.summaries]
        return [owed.summary(owed.template)] if owed.tool in pending.dropped_names() else []

    def backfill(self, file: str | None, engine: bool) -> None:
        """Summarise the save's earlier scenes once, one span per call (D-086 (4)); `--engine` stores the
        engine's templates for all of them instead."""
        self.no_pending()
        tid = self.timeline()
        out = self.console.print
        owed = self.owed(tid)
        if engine:
            stored = 0
            while owed is not None:
                self.db.add_summary(tid, owed.summary(owed.template))
                stored += 1
                owed = self.owed(tid)
            out(f"Stored the engine's summary for {stored} span{'s' if stored != 1 else ''}.")
            return
        if file is not None and owed is not None:
            self.backfill_one(tid, owed, Path(file).read_text(encoding="utf-8"))
            owed = self.owed(tid)
        if owed is None:
            out("Every scene and chapter has a summary.")
            return
        spans = scenes.owed_spans(self.db, tid)
        if spans:
            listed = ", ".join(f"{a} to {b}" for a, b in spans)
            plural = "s" if len(spans) != 1 else ""
            out(f"Backfill: {len(spans)} scene{plural} without a summary (turns {listed}).")
        out(escape(owed.step()))
        out(
            'Step: write {"span_start": ..., "span_end": ..., "text": ...} to data/summary.json, then '
            "`session backfill --file data/summary.json`."
        )

    def backfill_one(self, tid: str, owed: Owed, raw: str) -> None:
        """One backfill summary through the scribe tool's own checks; refused three times, the template."""
        sim = self.command_sim(living=False)  # A finished story still gets its summaries.
        sim.summary_due = owed.due(numbers_in(state_view(sim.state, self.world.data)))
        try:
            args = json.loads(raw)
        except json.JSONDecodeError as exc:
            result = ToolResult(owed.tool, False, reason=f"the file is not JSON: {exc}")
        else:
            result = apply_tool(sim, owed.tool, args if isinstance(args, dict) else {})
        if result.accepted:
            self.db.add_summary(tid, owed.summary(sim.summaries[0]["text"]))
            self.console.print(
                f"Stored the {owed.level} summary of turns {owed.span_start} to {owed.span_end}."
            )
            return
        # A chapter starts where its first scene did, so the count is kept for one level only.
        kept = self._side(self.backfill_path, tid, owed.span_start)
        refused = (int(kept.get("refused", 0)) if kept.get("level") == owed.level else 0) + 1
        self._write_side(self.backfill_path, tid, owed.span_start, {"refused": refused, "level": owed.level})
        if refused > self.retries:
            self.db.add_summary(tid, owed.summary(owed.template))
            self.console.print(
                f"[yellow]Refused {refused} times: {escape(result.reason)}. The engine's summary is stored "
                "instead (GAME-03).[/yellow]"
            )
            return
        left = self.retries + 1 - refused
        self.console.print(
            f"[yellow]Rejected ({left} {'retry' if left == 1 else 'retries'} left): {escape(result.reason)}."
            "[/yellow]"
        )

    def abandon(self) -> None:
        """Back off a turn nothing rolled in. Once dice have rolled the player has seen them, so the turn
        goes back to its roll instead: the prose, later calls and refusals go, the roll stays (D-159)."""
        kept = self.rolled_turn()
        if kept is None:
            self.pending_path.unlink(missing_ok=True)
            if tid := self.db.latest_timeline():
                last = self.db.last_turn(tid)
                self._write_side(self.dropped_path, tid, last, {"count": self.dropped(tid) + 1})
            self.console.print("The turn in progress is dropped; nothing was saved from it.")
            return
        self.save_pending(kept)
        self.console.print(
            f"The roll stands: turn {kept.turn} is back at its result, with nothing written after it."
        )
        self.next_step(kept, self.replay(kept))

    def dropped(self, tid: str) -> int:
        """How many turns were dropped since the last saved one."""
        return int(self._side(self.dropped_path, tid, self.db.last_turn(tid)).get("count", 0))

    def rolled_turn(self) -> Pending | None:
        """The turn in progress as it stood right after its rolls, or None when no dice have rolled (or the
        file or the save it began from is gone, so its roll no longer applies)."""
        try:
            pending = self.load_pending()
            if pending is None:
                return None
            kept = Pending(
                pending.timeline,
                pending.turn,
                pending.player_input,
                pending.chosen_check,
                calls=self.rolled_calls(pending.calls),
                rerolled=pending.rerolled,
                tolled=pending.tolled,
                toll_mana=pending.toll_mana,
                late=pending.late,
                forgets=pending.forgets,
                ways=pending.ways,
                put_away=pending.put_away,
                breaks=pending.breaks if pending.break_go else None,
                break_go=pending.break_go,
                trial=pending.trial,
                trial_go=pending.trial_go,
                trial_fight=pending.trial_fight,
                trial_out=pending.trial_out,
                dared=pending.dared,
                stays_out=[*pending.stays_out, *([pending.facing["key"]] if pending.facing else [])],
                weighed=pending.weighed,
            )
            run = self.replay(kept)
        except SessionError:
            return None
        saved = RngStreams.from_state(self.db.rng_state(kept.timeline), self.db.seed(kept.timeline))
        return kept if run.sim.rng.state() != saved.state() else None

    @staticmethod
    def rolled_calls(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The calls of the step before the prose. A fight counts among them only when a move was made in it
        this turn; one that the scribe step started goes with the prose."""
        moves = [n for n, c in enumerate(calls) if c["name"] == "fight_move"]
        opens = {n for n, c in enumerate(calls) if c["name"] == "start_fight" and any(m > n for m in moves)}
        kept = {"fight_move", *REFEREE_TOOLS} - {"start_fight"}
        return [c for n, c in enumerate(calls) if c["name"] in kept or n in opens]

    # Modifiers without an option menu (D-050).

    def _locked(self, pending: Pending, check: dict[str, Any], state: GameState) -> dict[str, Any]:
        """A stat's first preview this turn fixes its terms, kept beside the save across `abandon`."""
        seen = self._side(self.previews_path, pending.timeline, pending.turn)
        assert self.world.data is not None
        locked = fix_terms(state, self.world.data, seen, check, pending.player_input)
        self._write_side(self.previews_path, pending.timeline, pending.turn, seen)
        return locked

    def _asks_first(
        self, tid: str, state: GameState, check: dict[str, Any], said: str
    ) -> dict[str, Any] | None:
        """The card this check waits on, judged with the scene the player has just read (D-259)."""
        assert self.world.data is not None
        return ask_first(state, self.world.data, check, said, self.db.last_scene(tid))

    def preview_text(self, state: GameState, check: dict[str, Any]) -> str:
        assert self.world.data is not None
        return preview_text(state, self.world.data, check)

    def show_preview(self, pending: Pending) -> None:
        state = self.preview_state(pending)
        if pending.breaks is not None:
            assert self.world.data is not None
            self.console.print(
                f"[red bold]{escape(breaking_price(self.world.data, pending.breaks))}[/red bold]"
            )
        if (shown := self.before_card(pending, state)) is not None:
            self.console.print(f"Preview: {escape(shown['text'])}")
            for line in map(unmarked, shown["about"]["does"] if "about" in shown else []):
                self.console.print(f"  {escape(line)}")
            return
        if pending.preview is None:
            self.console.print("  Nothing happens until the player goes ahead.")
            return
        stakes = offers.stakes(pending.preview)
        self.console.print(f"Preview: {escape(self.preview_text(state, pending.preview))}")
        assert self.world.data is not None
        for line in modifier_lines(state, self.world, pending.preview):
            self.console.print(f"  {escape(line)}")
        more = woven_lines(state, self.world.data, pending.preview)
        for line in more or trick_lines(state, self.rules, pending.preview):
            self.console.print(f"  {escape(line)}")
        if stakes:
            self.console.print(f"  At stake: {escape(stakes)}. Nothing has been rolled yet.")

    def before_card(self, pending: Pending, state: GameState) -> dict[str, Any] | None:
        """The card that waits before a Trial opens, or before the player fights, leaves or yields one, and
        before a fight they would probably lose (D-323)."""
        assert self.world.data is not None
        if pending.facing is not None:
            found = danger.of_payload(pending.facing)
            return danger_cards.card(state, found, rolled=self.rolled_turn() is not None)
        if pending.trial_out:
            return tier_cards.before_step(state, self.world.data, pending.trial_out)
        if pending.trial_fight:
            return tier_cards.before_fight(state, self.rules)
        return tier_cards.before_trial(state, self.world.data) if pending.trial else None

    @property
    def screen_path(self) -> Path:
        """The game page's data, rewritten by every step that can change it (D-160)."""
        return self.db_path.with_name("screen.json")

    def write_screen(self, path: Path) -> None:
        path.write_text(start_picks.page_text(self.screen()), encoding="utf-8")

    def blows(self, pending: Pending | None, run: Replay | None = None) -> dict[str, Any]:
        """The screen's part that shows a fight's move before its story (MF17.S4): empty outside a fight, and
        while the player still has a say in what the dice did."""
        if pending is None or pending.waiting or pending.narration is not None:
            return {}
        run = run or self.replay(pending)
        done = run.downed or (run.fighting and run.moves and "fight_move" not in self.offered(pending, run))
        if not done or run.could_forget or not blows.final(run.sim):
            return {}
        events = run.sim.events
        told = [e for e in events if e[0] != "tricks_told"]  # A hint for the next move, not a result (D-254).
        lines = [Text.from_markup(line).plain for line in ledger_lines(told, self.world.data)]
        before = self.db.load_state(pending.timeline)
        return {
            **blows.card(pending.turn, before, run.sim.state, [self.pretty(line) for line in lines]),
            "fight": self.fight_data(run.sim.state, events),
        }

    def show_blows(self, pending: Pending, run: Replay) -> None:
        """Write the page with what the move did, and say so once a step."""
        if self.blows_out or not self.blows(pending, run):
            return
        try:
            self.write_screen(self.screen_path)
        except (SessionError, Rejected):
            return  # The move stands; `refresh_page` says what is wrong with the page, at the step's end.
        self.blows_out = True
        where = f" to {self.page_doc}" if self.page_doc else ""
        self.console.print(
            f"Page: {self.screen_path.name} shows what the move did. Send it{where} now, before the prose."
        )

    def refresh_page(self) -> None:
        """Write the page's data after a step. The step itself is done, so a failure here only says so."""
        if self.blows_out:  # Written a moment ago, and it may be on its way to the page.
            return
        try:
            self.write_screen(self.screen_path)
            pending = self.load_pending()
        except (SessionError, Rejected) as exc:
            self.console.print(f"[yellow]The page's data was not refreshed: {escape(str(exc))}.[/yellow]")
            return
        if pending is None or pending.waiting:  # Otherwise the narrator is mid-turn: nothing to show yet.
            self.say_ready()

    def say_ready(self) -> None:
        where = f" to {self.page_doc}" if self.page_doc else ""
        self.console.print(f"Page: {self.screen_path.name} is ready to send{where}.")

    def note(self, words: str) -> None:
        """A question or a refusal for the player, on the page (D-232). The version changes each time, also
        for the same words, so the page takes it as an answer; the next step's screen has no note."""
        if not words.strip():
            raise SessionError("a note needs words")
        shown = self.screen()
        shown |= {"note": words.strip(), "version": f"{shown['version']}:note-{secrets.token_hex(4)}"}
        self.screen_path.write_text(start_picks.page_text(shown), encoding="utf-8")
        self.say_ready()

    def screen_version(self, tid: str, events: int) -> str:
        """Changes whenever the player's screen does, so the page knows its move was taken (D-082 (9)).

        Saved events alone are not enough: a preview, a go and a back-off save nothing, and the page then
        kept its buttons locked as "Sent" for 10 minutes. A turn dropped with no preview (a fight's, or a
        refused move) leaves nothing else behind, so dropped turns are counted. A story note that is stopped
        or followed again is no event either (D-291), so the stopped ones are named.
        """
        try:
            # A preview closed and opened again has the same bytes, and an old tab must not roll it (D-276).
            opened = f"{self.dropped(tid)}:".encode()
            turn = hashlib.sha256(opened + self.pending_path.read_bytes()).hexdigest()[:12]
        except OSError:
            turn = f"-{self.dropped(tid) or ''}"
        stopped = ",".join(str(x.n) for x in self.db.story_notes(tid) if not x.followed)
        return f"{tid[:8]}:{events}:{turn}" + (f":off-{stopped}" if stopped else "")

    def modifier_rows(self, state: GameState, check: dict[str, Any] | None) -> dict[str, Any]:
        """A choice's modifier for the page; its sum stands on the button already (D-259)."""
        if check is None:
            return {"sum": "", "parts": [], "says": []}
        assert self.world.data is not None
        return {**phone.modifier_rows(modifier(state, self.world.data, check)), "sum": ""}

    def screen_preview(self) -> dict[str, Any] | None:
        pending = self.load_pending()
        if pending is None or not pending.waiting:
            return None
        state = self.preview_state(pending)
        assert self.world.data is not None
        if (shown := self.before_card(pending, state)) is not None:
            return {k: shown[k] for k in ("text", "stakes", "about") if k in shown}
        price = breaking_price(self.world.data, pending.breaks) if pending.breaks else ""
        if pending.preview is None:
            return {"text": price, "stakes": ""}
        text = self.preview_text(state, pending.preview)
        mine = modifier(state, self.world.data, pending.preview)
        card = woven_card(state, self.world.data, pending.preview)
        if is_trick(pending.preview) or WARNS in pending.preview:
            card = fight_card(state, self.rules, pending.preview)
        return {
            "text": f"{price}. {text}" if price else text,
            "stakes": offers.stakes(pending.preview),
            **phone.modifier_rows(mine),
            **({"about": card} if card else {}),
        }

    def reroll(self) -> None:
        """Fair Wager: roll the failed check again before any prose (D-059). The new outcome binds."""
        pending = self.need_pending()
        if pending.narration is not None:
            raise SessionError("The prose is written; a reroll comes right after the failed check.")
        run = self.replay(pending)
        check_id = rerollable(run.sim)
        try:
            if check_id is None:
                reroll(run.sim, run.sim.last_check or "")
        except Rejected as exc:
            raise SessionError(f"No reroll: {exc}.") from exc
        assert check_id is not None
        pending.rerolled.append(check_id)
        self.save_pending(pending)
        self.next_step(pending, self.replay(pending))

    def toll(self, mana: bool = False) -> None:
        """Pay the Toll: buy the failed check with HP before any prose (D-197), or with mana (D-257)."""
        pending = self.need_pending()
        if pending.narration is not None:
            raise SessionError("The prose is written; the toll is paid right after the failed check.")
        run = self.replay(pending)
        check_id = tollable(run.sim)
        try:
            toll(run.sim, check_id or run.sim.last_check or "", mana)
        except Rejected as exc:
            raise SessionError(f"No toll: {exc}.") from exc
        assert check_id is not None
        pending.tolled.append(check_id)
        pending.toll_mana = mana
        self.save_pending(pending)
        self.next_step(pending, self.replay(pending))

    def forget(self, skill: str) -> None:
        """A Skill for a Life: give one up for good, and the blow does not bring the character down (D-207).
        The turn is played again from the same dice, so nothing before the blow changes."""
        pending = self.need_pending()
        if pending.narration is not None:
            raise SessionError("The prose is written; a skill is given up right after the blow.")
        options, wanted = self.replay(pending).could_forget, skill.strip().lower().replace(" ", "_")
        if not options:
            raise SessionError("Nothing to stay up from: no blow brought the character down this turn.")
        if wanted not in options:
            raise SessionError(f"Give up one of: {', '.join(options)}.")
        pending.forgets = wanted
        self.save_pending(pending)
        self.next_step(pending, self.replay(pending))

    def swear_off(self, what: str) -> None:
        """Swear It Off: give one thing up, or `break` it (D-207). It takes no turn; not once dice rolled."""
        self.early(lambda sim: swear_off(sim, what))

    def talent(self, what: str) -> None:
        """A Talent that asks the player: look at the next roll, choose a flaw, or give an animal a skill
        (D-216). It takes no turn; not once dice rolled."""
        self.early(lambda sim: adapted_talents.command(sim, what))

    def spend(self, ally: bool = False) -> None:
        """Spend Early: before the roll, on the companion instead, or on the roll just seen (D-257)."""
        pending = self.load_pending()
        if ally:
            self.early(spend_for_ally)
        elif pending is not None and self.replay(pending).sim.checks:
            self._after_roll("late", can_spend_late, spend_late, "Not now")
        else:
            self.early()

    def way(self) -> None:
        """Always Another Way: get past what the failed check was for, before any prose (D-207)."""
        self._after_roll("ways", passable, take_way, "No other way")

    def keep_luck(self) -> None:
        """Saved Luck: put the good roll away before any prose. The turn runs again, and the check fails."""
        self._after_roll("put_away", keepable, lambda sim, _: check_keep(sim), "Not now")

    def _after_roll(
        self,
        record: str,
        found: Callable[[Simulation], str | None],
        refuse: Callable[[Simulation, str], object],
        no: str,
    ) -> None:
        """Record what the player does about the check just rolled; the replay then does it. `refuse` says
        why when there is no such check."""
        pending = self.need_pending()
        if pending.narration is not None:
            raise SessionError(f"{no}: the prose is written, and it comes right after the check.")
        run = self.replay(pending)
        check_id = found(run.sim)
        if check_id is None:
            try:
                refuse(run.sim, run.sim.last_roll or "")
            except Rejected as exc:
                raise SessionError(f"{no}: {exc}.") from exc
        assert check_id is not None
        getattr(pending, record).append(check_id)
        self.save_pending(pending)
        self.next_step(pending, self.replay(pending))

    def early(self, call: Callable[[Simulation], None] = spend_early) -> None:
        """Spend Early: the next check gets a bonus, called for before anything rolls (MP3.S13), or Saved
        Luck's roll decides it (D-207). It takes no turn, and may come while a preview waits for its `go`."""
        pending = self.load_pending()
        if pending is not None and (
            pending.narration is not None or (run := self.replay(pending)).sim.checks or run.outcomes
        ):
            raise SessionError("The dice have rolled; it is called for before the roll.")
        sim = self.command_sim()
        try:
            call(sim)
        except Rejected as exc:
            raise SessionError(f"Not now: {exc}.") from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        if pending is not None:
            self.next_step(pending, self.replay(pending))

    def take_back(self) -> None:
        """Take It Back: undo the turn just saved (D-207). The scene before it stands again."""
        self.no_pending()
        tid = self.timeline()
        self.alive(self.db.load_state(tid))
        try:
            sim = take_back(self.db, tid, self.rules)
        except Rejected as exc:
            raise SessionError(f"Not now: {exc}.") from exc
        # The older scene's modifiers are the ones on screen again, so its options may roll at once (D-050).
        self._write_side(self.shown_path, tid, self.db.last_turn(tid), {"shown": sim.state.odds_shown})
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        self.console.print(
            f"The scene stands as it did before that turn:\n\n{escape(self.db.last_scene(tid))}"
        )
        self.menu()

    def go(self) -> None:
        """The player saw the preview and goes ahead: roll exactly the previewed check."""
        pending = self.need_pending()
        if not pending.waiting:
            raise SessionError("No preview is waiting. Start a turn with `session begin`.")
        if pending.trial_out:
            self.trial_way_out(pending.trial_out)
            return
        if pending.facing is not None:
            row = {"key": pending.facing["key"], "danger": pending.facing, "more": {}}
            pending.dared.append(row)
            call, pending.facing, pending.facing_call = pending.facing_call, None, None
            pending.calls += [call] if call is not None else []
            self.save_pending(pending)
            self.console.print(DARED)
            self.next_step(pending, self.replay(pending))
            return
        pending.break_go, pending.trial_go = pending.breaks is not None, pending.trial
        check, pending.preview = pending.preview, None
        if check is not None:
            self.roll(pending, check)
        run = self.replay(pending)
        self.save_pending(pending)
        # Nothing rolls in a Trial's opening, so its scribe step's words come now.
        self.next_step(pending, run, scribe=pending.trial and not run.sim.trial_opens)

    @staticmethod
    def roll(pending: Pending, check: dict[str, Any]) -> None:
        """Set the turn's check to roll: first in the turn, or after what was used with no roll (D-227)."""
        if pending.calls:
            pending.calls.append({"name": check_tool(check), "args": check})
        else:
            pending.chosen_check = check

    def preview_state(self, pending: Pending) -> GameState:
        """The state a waiting check will roll from: the save, and what was used with no roll before it."""
        return self.replay(pending).sim.state if pending.calls else self.db.load_state(pending.timeline)

    def stamp_odds(self, narration: str, state: GameState) -> tuple[str, list[int]]:
        """Print each marked approach's modifier where the narrator put it, by the same sum as the roll."""
        assert self.world.data is not None
        text, shown, missing = stamp_odds(narration, state, self.world.data)
        if missing:
            raise SessionError(
                f"The prose names <<ODDS {missing[0]}>>, but suggest_actions has {len(state.suggested)} "
                "actions. Fix the marker and `narrate` again."
            )
        return text, shown

    def begun(self) -> bool:
        """Whether the opening has been played. From then on a skill offer waits, as a free point does."""
        return (tid := self.db.latest_timeline()) is not None and self.db.last_turn(tid) > 0

    @staticmethod
    def skill_line(state: GameState, data: GameData) -> str:
        names = known_skills(state, data)
        listed = [f"{o} ({names[o].rarity})" for o in open_offer(state)]
        return "skill: " + ", ".join([*listed, *([DECLINE] if can_decline(state) else [])])

    def choices_due(self, state: GameState, begun: bool = False) -> list[str]:
        """What the player must answer before the next turn. Once the story has `begun` (`self.begun()`), a
        skill offer is not among it (D-242)."""
        assert self.world.data is not None
        data = self.world.data
        due = []
        if state.needs_class:
            due.append("class: " + ", ".join(f"{c.id} ({c.primary}/{c.secondary})" for c in data.classes))
        trait = trait_of(state, data)
        if trait is not None and needs_attunement(state, data):
            due.append(f"attunement ({trait.name}): " + ", ".join(trait.attunements))
        if state.needs_profession:
            due.append("profession: " + ", ".join(data.professions.all()))
        if state.clash is not None:  # No third way: the next turn waits for the clash (M4.S5).
            due.append("clash: " + ", ".join(state.clash))
        if begun and quiet.danger(state):  # The rest waits until the danger is over (D-266).
            return due
        if state.skill_offers and not begun:
            due.append(Session.skill_line(state, data))
        if state.discovery_offer is not None:
            due.append(f"discovery: {state.discovery_offer}, {DECLINE}")
        if state.lesson_offer:
            due.append("lesson: " + ", ".join([*state.lesson_offer, DECLINE]))
        if state.rare_offer:
            due.append("rare: " + ", ".join([*state.rare_offer, rare.DECLINE]))
        if state.branch_offers:
            due.append("branch: " + ", ".join(state.branch_offers))
        if state.path_offers:
            due.append("path: " + ", ".join(state.path_offers))
        if state.needs_evolution:
            due.append("evolution: " + ", ".join(e.id for e in evolution_options(state, data)))
        if state.talent_offers and not state.talent_adds:  # One more Talent can wait (D-257).
            keep = ["keep (the Talent they have)"] if talents.swap_open(state) else []
            due.append(
                "talent: " + ", ".join([*(_talent_option(data, o) for o in state.talent_offers), *keep])
            )
        return due  # A Talent's name is optional and never due (D-080 (11)); a free point waits (D-223).

    def print_waiting(self, state: GameState) -> None:
        """A free point can wait while the player moves (D-223 (7)), and so can a skill offer once the story
        has begun (D-242), so they are named apart from what is due. In danger none
        of it is asked for (D-266)."""
        if self.begun() and quiet.danger(state):
            groups = [g["kind"] for g in self.choice_groups(state, begun=True)]
            if words := quiet.waiting(groups):
                self.console.print(f"{words} The page shows it then; leave it alone until the player asks.")
            return
        if state.free_points > 0:
            self.console.print(
                f"Can wait: point ({state.free_points} free): {', '.join(STATS)} "
                "(`session choose point <stat>`, between any two turns)"
            )
        if state.skill_offers and self.begun():
            assert self.world.data is not None
            line = self.skill_line(state, self.world.data)
            self.console.print(f"Can wait: {line} (`session choose skill <id>`, between any two turns)")
        assert self.world.data is not None
        if state.growth_offer is not None and state.fight is None:
            line = growth_cards.offer_line(state, self.world.data)
            self.console.print(
                f"Can wait: {escape(line)} (`session choose growth <id>`, between any two turns)"
            )
        for line in (
            *talent_growth_cards.waiting_lines(state, self.world.data),
            *evolution_cards.waiting_lines(state, self.world.data),
        ):
            self.console.print(f"Can wait: {escape(line)}")
        if state.fight is None and (named := growth_cards.naming(state, self.world.data)) is not None:
            self.console.print(
                f"Can wait: {named['name']} has grown twice and may have a name of the player's own "
                f'(`session choose skill_name "{named["skill"]}: <name>"`)'
            )

    def choice_groups(
        self,
        state: GameState,
        events_of: Sequence[dict[str, Any]] = (),
        begun: bool = False,
        seed: int | None = None,
    ) -> list[dict[str, Any]]:
        """The same choices as `choices_due`, with display names, so the page can ask them all at once.
        A group that `waits` holds up no move.
        `events_of` is the run's log, which tells a skill pick's place among those that came with it.
        `seed` is the run's own, which deals the rerolls of a starting pick (D-245)."""
        assert self.world.data is not None
        data = self.world.data
        groups: list[dict[str, Any]] = []

        def group(kind: str, title: str, options: list[tuple[str, str, str]], count: int = 1) -> None:
            items = [{"id": i, "name": n, "detail": d} for i, n, d in options]
            groups.append({"kind": kind, "title": title, "count": count, "options": items})

        if state.needs_class:
            group(
                "class",
                "Your class",
                [
                    (c.id, c.name, f"{c.primary.capitalize()} / {c.secondary.capitalize()}")
                    for c in data.classes
                ],
            )
            for option, cls in zip(groups[-1]["options"], data.classes, strict=True):
                option["about"] = class_card(state, data, cls)
        trait = trait_of(state, data)
        if trait is not None and needs_attunement(state, data):
            group(
                "attunement",
                f"{trait.name}: your element",
                [(e, data.affinities.label(e), attunement_line(state, data, e)) for e in trait.attunements],
            )
        if state.needs_profession:
            kinds = (
                ("Gathering", data.professions.gathering),
                ("Crafting", data.professions.crafting),
                ("Service", data.professions.service),
            )
            group("profession", "Your profession", [(p, p.capitalize(), k) for k, ps in kinds for p in ps])
            for option in groups[-1]["options"]:
                option["about"] = profession_card(state, data, option["id"])
        if state.free_points > 0:
            group(
                "point",
                "Place your free point" + (f"s ({state.free_points})" if state.free_points > 1 else ""),
                [(x, x.capitalize(), f"now {state.stats[x]}") for x in STATS],
                state.free_points,
            )
            groups[-1]["waits"] = True  # It never holds up a move (D-223 (7)).
            for option in groups[-1]["options"]:
                option["blurb"] = STAT_WORDS[option["id"]]
                option["about"] = stat_card(state, data, option["id"])
        for place, view in enumerate(start_picks.one_by_one(state, begun), 1):
            title = skill_offer_title(view, data) + pick_place(view, events_of)
            group("skill", title, [])
            skills = groups[-1]
            skills["options"] = [start_picks.option(view, data, o) for o in open_offer(view)]
            if place > 1:  # The page keeps one pick for each group, by this name or else its kind.
                skills["slot"] = f"skill#{place}"
            if seed is not None and (hands := start_deals(view, data, seed)):
                skills["more"] = [[start_picks.option(view, data, o) for o in hand] for hand in hands]
            if can_decline(view):
                none = {"id": DECLINE, "name": "Learn none", "detail": declined_words(view, data)}
                skills["options"].append(none)
            if begun:
                skills["waits"] = True
        if state.growth_offer is not None and state.fight is None:
            group("growth", growth_cards.title(state, data), [])
            groups[-1] |= {"options": growth_cards.options(state, data), "waits": True}  # D-258.
        groups += evolution_cards.groups(state, data)  # MF23.S6.
        if state.discovery_offer is not None:
            found = known_skills(state, data)[state.discovery_offer]
            group(
                "discovery",
                "Your practice opens a new skill",
                [
                    (found.id, found.name, f"{found.rarity.capitalize()} {found.form or ''}".strip()),
                    (DECLINE, "Decline", "No other discovery this tier"),
                ],
            )
            groups[-1]["options"][0] |= offer_text(state, data, found.id)
        if state.lesson_offer:
            names = known_skills(state, data)
            taught = [(o, names[o].name, names[o].rarity.capitalize()) for o in state.lesson_offer]
            group("lesson", LESSON_TITLE, [*taught, (DECLINE, "Learn none", "The Talent stays ready")])
            for option in groups[-1]["options"][:-1]:
                option |= offer_text(state, data, option["id"])
        if state.rare_offer:
            rares = [r for i in state.rare_offer if (r := rare.row(data, i)) is not None]
            found_ones = [(r.id, r.name, r.rarity.capitalize()) for r in rares]
            group("rare", rare.TITLE, [*found_ones, (rare.DECLINE, "Learn none", "It may be found again")])
            for option, r in zip(groups[-1]["options"], rares, strict=False):
                if about := rare_card(state, data, r.id):
                    option["about"] = about
                else:
                    option["blurb"] = r.text
        if state.branch_offers:
            branch_list = [b for b in (branch_of(data, o) for o in state.branch_offers) if b is not None]
            group(
                "branch",
                "Your affinity branches",
                [(b.id, b.name, "") for b in branch_list],
            )
            for option, branch in zip(groups[-1]["options"], branch_list, strict=True):
                option["about"] = branch_cards.branch_card(state, data, branch)
        if state.path_offers:
            group(
                "path",
                "Your path: one of three, yours for good",
                [(o, path_name(data, o), "") for o in state.path_offers],
            )
            for option in groups[-1]["options"]:
                option["about"] = path_card(state, data, option["id"])
        if state.talent_offers:
            swap = talents.swap_open(state)
            held = every(state, data)
            more = "A new feat: one of three, yours for good"
            if state.talent_first:  # D-261.
                more = "Your own Talent, made from your affinities: one of three, yours for good"
            group(
                "talent",
                "Swap your Talent for one of three, once, or keep it"
                if swap
                else (more if held else "Your Talent: one of three, yours for good"),
                [(o, t.name, talents.rarity_word(t)) for o in state.talent_offers if (t := data.talent_of(o))]
                + ([("keep", f"Keep {held[0].label if held else 'it'}", "")] if swap else []),
            )
            for option in groups[-1]["options"]:
                offered = data.talent_of(option["id"])
                if offered is None:
                    option["blurb"] = "Keep the Talent you have; this offer does not come again."
                    continue
                option["about"] = talent_card(state, data, offered)
            if state.talent_adds:  # D-257.
                groups[-1] |= {"waits": True, **({"first": True} if state.talent_first else {})}
                talent_growth_cards.say_partners(state, data, groups[-1]["options"])
        if ways := talent_growth_cards.options(state, data):
            group("talent_growth", talent_growth_cards.TITLE, [])
            groups[-1] |= {"options": ways, "waits": True}
        if state.needs_evolution:
            evolved = evolution_options(state, data)
            group("evolution", "Choose your evolved class", [(e.id, e.name, "") for e in evolved])
            for option, grown in zip(groups[-1]["options"], evolved, strict=True):
                option["about"] = class_card(state, data, grown)
        # The Talent comes first, before class (D-080), and how one grows right after it (D-257).
        groups.sort(key=lambda g: {"talent": 0, "talent_growth": 1}.get(g["kind"], 2))
        return groups

    def shown_choices(self, state: GameState, logged: list[dict[str, Any]], tid: str) -> dict[str, Any]:
        """The screen's `choice_groups`. In danger what can wait is left out of them, and `choices_wait` says
        in one line what comes later (D-266)."""
        begun = self.begun()
        groups = self.choice_groups(state, events_of=logged, begun=begun, seed=self.db.seed(tid))
        if not begun or not quiet.danger(state):
            return {"choice_groups": groups, "choices_wait": ""}
        now = [g for g in groups if g["kind"] in quiet.NEVER_WAIT]
        return {"choice_groups": now, "choices_wait": quiet.waiting(g["kind"] for g in groups)}

    def pretty(self, text: str) -> str:
        """Engine ids in Ledger lines become the names a player reads."""
        assert self.world.data is not None
        data = self.world.data
        names = {o.id: o.name for o in data.oaths}
        names |= {g.id: g.name for g in data.gods} | {c.id: c.name for c in data.classes}
        names |= {p.id: p.name for p in data.peoples} | {o.id: o.name for o in data.origins.origins}

        def swap(match: re.Match[str]) -> str:
            word = match.group(0)
            if word in names:
                return names[word]
            if word in STATS or word in data.professions.all():
                return word.capitalize()
            return word.replace("_", " ") if "_" in word else word

        return re.sub(r"\b[a-z][a-z_]*\b", swap, text)

    def menu(self) -> None:
        state = self.state()
        out = self.console.print
        due = self.choices_due(state, self.begun())
        if due:
            out("[bold]The player must choose first[/bold] (`session choose <kind> <id>`):")
            for line in due:
                out(f"  {escape(line)}")
        self.print_waiting(state)
        out(status_line(state))
        show_fight(state, self.world, self.console)
        if state.in_trial:
            assert self.world.data is not None
            now = tier_cards.trial_now(state, self.rules)
            assert now is not None
            out(f"[bold]{escape(now['line'])}[/bold]")
            for row in now["ways"]:
                out(f"  {row['label']} ({row['odds']}): `session trial {row['id']}`")
                if row.get("rule"):
                    out(f"     {escape(row['rule'])}")
        elif state.trial_ready and state.trial_recovery:
            out(recovery_line(state))
        elif state.trial_ready and state.fight is None:  # Never in a fight, where it is refused (D-223).
            out(f"[bold]Your {trial_name(state)} is ready.[/bold] The player may face it (`session trial`).")
        if state.fight is not None:  # A fight's moves stay on the menu beside the foes' intents (D-039).
            for number, action in enumerate(state.suggested, 1):
                out(
                    f"  {number}. {menu_tag(state, self.world, action)}{escape(action.label)}"
                    f"{menu_price(self.world, action)}"
                )
                if action.check is not None and self.world.data is not None:
                    for line in modifier_lines(state, self.world, action.check, whole=False):
                        out(f"     {escape(line)}")
        offers = offer_choices(state, self.world)
        terms = offer_terms(state, self.world)
        for oath_id, day in state.offered_on.items():
            assert self.world.data is not None
            lapses = format_date(date_of(day + self.world.data.rewards.oath.offer_days))
            out(f"[bold]An Oath is offered.[/bold] Answer by {lapses}, or it lapses ({escape(oath_id)}).")
        if state.clash is not None:
            out(f"[bold]Your Oaths clash.[/bold] {escape(state.clash_situation or '')}")
        for number, (choice_id, label) in enumerate(offers, offer_start(state)):
            out(f"  {number}. [bold]{label}[/bold] ({_offer_command(state, choice_id)})")
            out(f"     [dim]{escape(terms[choice_id])}[/dim]")
        if state.clash is not None:
            out("  [dim]Keep one Oath first; there is no third way.[/dim]")
            return
        out("  [dim]Type what you do.[/dim]" if state.fight is None else "  [dim]Or type your own.[/dim]")

    def status(self) -> None:
        tid = self.db.latest_timeline()
        if tid is None or not self.db.load_state(tid).created:
            self.console.print("No character yet. See `session setup`, then `session create`.")
            return
        pending = self.load_pending()
        last = self.db.last_scene(tid)
        if last:
            self.console.print(escape(last))
        if (state := self.db.load_state(tid)).retired:
            self.console.print(
                f"{escape(state.name)} is retired. `session retire undo` picks the game up again."
            )
            return
        if pending is not None:
            self.console.print(
                f"\n[bold]Turn {pending.turn} is in progress[/bold]: {escape(pending.player_input)}"
            )
            self.next_step(pending, self.replay(pending), scribe=True)
            return
        if not last:
            due = self.choices_due(self.db.load_state(tid))
            if due:  # A new character chooses its class and profession before the opening (D-059).
                self.console.print(
                    "[bold]The player must choose first[/bold] (`session choose <kind> <id>`):"
                )
                for line in due:
                    self.console.print(f"  {escape(line)}")
            self.console.print("The opening has not been played. Run `session begin` with no text.")
            return
        self.menu()

    def choose(self, kind: str, choice: str) -> str:
        """Returns the words the next turn begins with, when the choice is a scene to tell."""
        self.no_pending()
        sim = self.command_sim()
        handlers = {
            "class": choose_class,
            "attunement": choose_attunement,
            "profession": choose_profession,
            "point": allocate_point,
            "skill": pick_skill,
            "discovery": choose_discovery,
            "lesson": choose_lesson,
            "rare": rare.choose,
            "branch": choose_branch,
            "path": choose_path,
            "evolution": choose_evolution,
            "talent": talents.choose_talent,
            "talent_name": talents.name_talent,
            "talent_growth": talent_growth.choose,
            "growth": skill_growth.choose,
            **evolution_cards.COMMANDS,
            "skill_name": skill_growth.name_skill,
            "swap": tasks.swap,
        }
        try:
            if kind == "offer":
                text = settle_offer(sim, choice)
            elif kind == "clash":  # An Oath clash (M4.S5): keep one Oath, the other is breached.
                text = settle_offer(sim, f"clash:{choice}")
            elif kind == "vow":  # The player's own vow: swear, leave (MF.S9), finish or carry (MF2.S3).
                text = settle_offer(sim, f"vow:{choice}")
            elif kind in handlers:
                if kind == "talent":
                    self.offer_reroll(sim, choice)
                handlers[kind](sim, choice)
                text = ""
            else:
                raise SessionError(f"Unknown choice {kind}; use offer, clash, vow, {', '.join(handlers)}.")
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        if kind == evolution_cards.PICK:
            self.say_evolutions(sim.state)
        if kind == "offer" and sim.state.oaths:
            self.console.print(sheet(sim.state, self.world), soft_wrap=False)
        for line in self.choices_due(sim.state, self.begun()):
            self.console.print(f"Still to choose: {escape(line)}")
        self.print_waiting(sim.state)
        return text

    def offer_reroll(self, sim: Simulation, talent_id: str) -> None:
        """A Talent from a reroll the page showed: put that hand on offer first, so it is logged (D-246)."""
        if talent_id not in sim.state.talent_offers and not sim.state.talents:
            hands = self.talent_hands(self.timeline())
            if hand := next((h for h in hands if talent_id in h), None):
                rerolls.offer(sim, hand)

    def set(self, setting: str, value: str) -> None:
        """`session set <setting> <value>`: one of the player's own settings, between turns."""
        if value not in (known := PLAYER_SETTINGS[setting]):
            raise SessionError(f"{setting} takes one of {', '.join(known)}.")
        self.set_violence(value)

    def set_violence(self, level: str) -> None:
        """`session set violence <level>`: the narrator is told from the next turn on (ENG-14)."""
        self.no_pending()
        sim = self.command_sim()
        if sim.state.violence != level:
            sim.emit("settings_set", {"violence": level})
            self.commit_commands(sim)
        self.console.print(f"Violence is now {level}. {VIOLENCE[level]}")

    def gear(self, verb: str, what: str) -> None:
        """Player commands for gear: use a consumable, equip a weapon or armour, or take one off (D-047)."""
        self.no_pending()
        sim = self.command_sim()
        handlers = {"use": use_item, "equip": equip_item, "unequip": unequip_item, "tune": equipment.tune}
        try:
            handlers[verb](sim, what)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def home(self, words: list[str]) -> str:
        """The home's commands (D-176). Looking at it is free; the rest waits for the open turn to end."""
        if words:
            self.no_pending()
        sim = self.command_sim(living=bool(words))
        try:
            said, told = home_step(sim, words, "session home")
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        if sim.events:
            self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        for line in said:
            self.console.print(line, markup=False, highlight=False)
        return told

    def shard_step(self, verb: str, what: list[str]) -> None:
        """Player commands for shards (D-123): fuse fragments, pick a fused skill, absorb a shard."""
        self.no_pending()
        sim = self.command_sim()
        try:
            match verb:
                case "fuse":
                    if len(what) != 2:
                        raise Rejected("fuse takes a kind (skill or affinity) and an element")
                    fuse_fragments(sim, what[0], element_id(self.world.data, what[1]))
                case "pick":
                    pick_shard_skill(sim, " ".join(what))
                case _:
                    if len(what) != 1 or not what[0].isdigit() or int(what[0]) < 1:
                        raise Rejected("absorb takes the shard's number on the sheet, from 1")
                    absorb_shard(sim, int(what[0]) - 1)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def foresee(self, foe: str) -> None:
        """Omens (Kept Light, Favoured): once a fight, see a foe's next intents. It costs no move (D-068)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            foresee(sim, foe)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def retire(self, words: list[str]) -> None:
        """`session retire` says what it means, `yes` does it and `undo` takes it back (MF.S11, D-179)."""
        self.no_pending()
        sim = self.command_sim(living=words != ["undo"])
        try:
            said = retire_step(sim, words, "session retire")
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        self.console.print(said, markup=False, highlight=False)

    def vow_step(self, words: list[str]) -> None:
        """`session vow drop <n>` shows what giving up a vow costs; `yes` after it does it (MF.S9, D-177).
        `finish <n>` ends one early once its deed is done, `carry <n>` takes that back (MF2.S3, D-190)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            told = tell_vow(sim, words)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        if told:
            self.console.print(told, markup=False)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def companion_step(self, word: str) -> str:
        """`session companion yes|no|part`, or an order in a fight, which costs no move (MF.S6, D-170)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            text = tell_companion(sim, word)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return text

    def story_step(self, word: str) -> str:
        """`session story yes|no`: take a story up or not now, or go on with it or let it go (D-236)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            text = stories.answer(sim, word == "yes")
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return text

    def week(self, picks: str, go: bool) -> str:
        """`session week "<two picks>"`: take a week (MF.S10). With a warning or a cut in store it only says
        so, until `--go`. Saved before any prose, as a Trial is."""
        self.no_pending()
        sim = self.command_sim()
        try:
            warns, told = week_step(sim, picks, go)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        for line in warns:
            self.console.print(line, markup=False, highlight=False)
        if not told:
            self.console.print("Nothing changed. To take the week anyway, add --go.")
            return ""
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        for line in self.choices_due(sim.state, self.begun()):
            self.console.print(f"Still to choose: {escape(line)}")
        return told

    def beast_step(self, words: list[str]) -> str:
        """`session beast yes|no|name <name>|trick <id>|wait|call` (MF.S6c, D-181)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            text = tell_beast(sim, words)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        return text

    def learn(self, skill: str) -> None:
        """`session learn <skill>`: pay for a lesson in this town, between turns (D-214)."""
        self.no_pending()
        sim = self.command_sim()
        if sim.turn == 1 or self.choices_due(sim.state, self.begun()):
            raise SessionError("The starting picks and the opening come first.")
        try:
            lessons.learn(sim, skill)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def carry(self, paths: list[str]) -> None:
        """`session carry <path> <path>`: the two paths to carry, after a full rest (MP3.S2, D-199)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            carry_paths(sim, paths)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def ready(self, wanted: str) -> None:
        """`session ready <ability>`: have a rarer ability ready, after a full rest (MF4, D-208)."""
        self.no_pending()
        sim = self.command_sim()
        try:
            rare.make_ready(sim, wanted)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")

    def trial_way_out(self, way: str) -> None:
        """The player left or yielded: no turn of the story, so it is saved at once (D-233)."""
        sim = self.command_sim()
        try:
            (trials.leave if way == "leave" else trials.give_in)(sim)
        except Rejected as exc:
            raise SessionError(f"Not now: {exc}. Run `session abandon`.") from exc
        self.pending_path.unlink()
        self.commit_commands(sim)
        for line in ledger_lines(sim.events, self.world.data):
            self.console.print(f"  {line}")
        self.menu()

    def trial(self, way: str | None = None) -> None:
        """`session trial`: open the turn in which the character faces it (D-223, D-233). A card says what it
        is and costs, and nothing opens until `go`. `fight`, `leave` and `yield` have their own."""
        self.no_pending()
        tid = self.timeline()
        state = self.db.load_state(tid)
        self.alive(state)
        assert self.world.data is not None
        try:
            if way == "fight":
                trials.fight(self.command_sim())
                self.open_trial(Pending(tid, 0, "[I take the fight.]", trial=True, trial_fight=True), state)
                return
            if way is not None:  # Tried on a copy of the save, so that a refusal comes before the card.
                (trials.leave if way == "leave" else trials.give_in)(self.command_sim())
                pending = Pending(tid, self.db.last_turn(tid) + 1, f"[{way}]", trial_out=way)
                self.save_pending(pending)
                self.next_step(pending, self.replay(pending))
                return
            trials.check_trial(state, self.world.data)
        except Rejected as exc:
            raise SessionError(str(exc)) from exc
        self.open_trial(Pending(tid, 0, f"[I face the {trial_name(state)}.]", trial=True), state)

    def open_trial(self, pending: Pending, state: GameState) -> None:
        """A turn that waits for the player's go on its card, and is then told as any other."""
        self.ready_state(pending.timeline, state)
        pending.turn = self.db.last_turn(pending.timeline) + 1
        run = self.replay(pending)
        self.save_pending(pending)
        self.brief(pending, run)

    def screen(self) -> dict[str, Any]:
        """Everything the game page shows, as plain data (D-041). The page renders it; it decides nothing."""
        from pantheon.engine import in_hand, weapon_magic

        assert self.world.data is not None
        tid = self.db.latest_timeline()
        state = self.db.load_state(tid) if tid is not None else None
        if tid is None or state is None or not state.created:
            assert self.world.data is not None
            return {
                "created": False,
                "version": 0,
                "in_progress": False,
                "setup": self.setup_data(),
                "words": setup_meanings(self.world.data),
            }
        last = self.db.last_turn(tid)
        rows = self.db.recent_turn_rows(tid, phone.EARLIER_SHOWN + 1)
        recent = [(said, prose) for _, said, prose in rows[-1:]]
        logged = self.db.events(tid)
        changes = self.db.count_events(tid)  # Only ever grows, also when a turn is taken back.
        telling = self.pending_path.exists()  # The scene on its way tells the news, not both (MF11.S5d).
        events = [
            (e["type"], e["payload"])
            for e in logged
            if e["turn"] >= last and not (telling and e["turn"] > last and e["type"] in RULE_NEWS)
        ]
        prose = recent[0][1] if recent else ""
        if state.fight is not None:  # A scene saved before D-312 still weighs the moves its menu has.
            prose = in_fight(prose, ODDS_MARK)
        plain = [Text.from_markup(line).plain for line in ledger_lines(events, self.world.data)]
        oaths = {o.id: o.name for o in self.world.data.oaths}
        current = self.world.data.class_of(state.class_id)
        terms = offer_terms(state, self.world)
        options, rules = [], rules_for(self.world)
        for number, action in enumerate(state.suggested if state.fight is not None else [], 1):
            whose = whose_odds(state, self.world.data, action.check)
            odds = odds_text(state, self.world, action) + whose + promised(state, self.world, action)
            odds += move_price(state, self.world, action)
            now = option_card(state, rules, action)
            options.append(
                {
                    "n": number,
                    "label": action.label,
                    "tag": _pill(self.world.data, action.tag),
                    "odds": odds.strip(" ·"),
                    **self.modifier_rows(state, action.check),
                    "detail": Text.from_markup(
                        inspect_option(state, self.world, str(number), page=True)
                    ).plain,
                    **({"about": now} if now else {"rule": move_rule(state, self.world.data, action.check)}),
                    **woven_choice(state, self.world.data, action.check),
                    "price": breaking_price(self.world.data, action.breaks) if action.breaks else "",
                }
            )
        offers = [
            {"n": n, "id": cid, "label": label, "terms": terms[cid]}
            for n, (cid, label) in enumerate(
                # The clash and the player's own vow have boxes of their own on the page (M4.S5, MF.S9).
                [c for c in offer_choices(state, self.world) if not c[0].startswith(("clash:", "vow:"))],
                offer_start(state),
            )
        ]
        data = self.world.data
        trait = trait_of(state, data)
        skills = known_skills(state, data)
        origin = next((o for o in data.origins.origins if o.id == state.origin), None)
        people = next((p for p in data.peoples if p.id == state.people), None)
        fight = self.fight_data(state, events)
        # Not in a fight, before a full rest after a failure, or while a turn is open (D-223).
        trial_open = (
            state.trial_ready
            and not state.trial_recovery
            and state.fight is None
            and not state.in_trial
            and not self.pending_path.exists()
        )
        ended = tier_cards.after_trial(state, data, events)
        story_end = story_cards.end_card(state, data, events)
        rolled = phone.roll_moment(events, state.fight is not None)
        failed = rolled is not None and rolled["result"].startswith("failure") and not rolled["in_fight"]
        if rolled is not None and failed and (note := phone.toll_spent(state, data, events)):
            rolled["note"] = note
        clocks = []
        for clock in data.clocks:
            value = clock_value(state, data, clock.id)
            if value > clock.start:  # The same rule as the narrator's brief: only clocks that have moved.
                clocks.append(
                    {
                        "name": clock.name,
                        "value": value,
                        "segments": clock.segments,
                        "filled": clock.filled if value >= clock.segments else "",
                    }
                )
        missed = state.companion is not None and state.companion.search_until is not None
        behind = {"left_behind": True} if missed else {}  # Only one may come along, so it is theirs.
        dues = phone.deadline_rows(state, data)
        held = talent_views(state, data)
        nameless = talents.unnamed(state)  # An optional rename, never a gate (D-080 (11)).
        naming = next(({**t, "optional": True} for t in held if nameless and t["id"] == nameless.id), None)
        shown = {
            "created": True,
            "people_name": people.name if people else state.people,
            "origin_name": origin.name if origin else state.origin,
            "origin_memory": origin.memory.model_dump() if origin and origin.memory else None,
            "keepsakes": state.keepsakes,
            "people_trait": people_trait.card(state, data),
            "people_skill": people_skill.card(state, data),
            "fated": state.fated,
            "flaw": state.flaw,
            "debt": state.open_debt,
            "class_card": {"about": mine} if (mine := own_class_card(state, data)) else None,
            "class_stats": f"{current.primary.capitalize()} / {current.secondary.capitalize()}"
            if current
            else "",
            "skill_list": [
                {
                    "name": skills[k].name if k in skills else k.replace("_", " ").capitalize(),
                    "rank": rank,
                    "grown": ", ".join(
                        [
                            *(skill_growth.way_name(data, w) for w in skill_growth.ways_of(state, k)),
                            *evolution_cards.names(state, data, k),
                        ]
                    ),
                    "rarity": state.skill_rarity.get(k, skills[k].rarity if k in skills else ""),
                    "affinity": skills[k].affinity or "" if k in skills else "",
                    **(
                        {**list_text(state, data, skills[k]), "uses": skill_uses(data, skills[k])}
                        if k in skills
                        else {"fx": ""}
                    ),
                }
                for k, rank in state.usable_skills.items()
            ],
            "evolutions": evolution_cards.page(state, data),
            "loose_tricks": move_cards.loose(state, data),
            "speciality_list": [
                {
                    "category": c.name,
                    "items": [
                        {"name": sp.name, "rank": state.specialities[sp.id], "covers": sp.covers}
                        for sp in data.specialities
                        if sp.category == c.id and sp.id in state.specialities
                    ],
                }
                for c in data.everyday_skills
                if any(sp.category == c.id and sp.id in state.specialities for sp in data.specialities)
            ],
            "oath_list": [
                {
                    **o,
                    "about": oath_card(
                        state,
                        data,
                        next(x for x in data.oaths if x.id == o["id"]),
                        [("To be raised", step)] if (step := self.rise_step(state, o)) else [],
                    ),
                    "atone": atone_line(state, o),
                }
                for o in oath_list(state, self.world)
            ],
            "oath_empty": none_yet(data),
            "oath_offer": self.oath_offer(state, offers),
            "lasting": lasting.rows(state, data) + own.lasting(state, data),
            "vow_offer": vows.card(state, data),
            "vows": vows.rows(state, data),
            "shards": shard_cards.rows(state, data),
            "rumours": list(state.rumours),
            "cast": [
                *([{**pet, **behind}] if (pet := beasts.card(state, data)) else []),
                *(
                    {
                        "name": n.name,
                        "role": n.role,
                        "tier": n.tier,
                        "disposition": n.disposition,
                        "turn": n.turn,
                        **({"gone": True} if n.away else {}),
                        **(
                            {"fate": _FATES[fate]}
                            if (fate := "in" if n.shut_in else n.fate) in _FATES
                            else {}
                        ),
                        **({"past": lived} if (lived := past.person_line(state, data, n)) else {}),
                        **(
                            {"companion": card, "commitments": commitments(state, n.name), **behind}
                            if (card := companion.person_card(state, data, n))
                            else {}
                        ),
                        **(
                            {"rows": extra}
                            if (extra := trust.warmed_row(state, n) + written.person_rows(n))
                            else {}
                        ),
                        "why": [
                            {
                                "up": d.up,
                                "text": f"{d.text} ({d.touches})" if d.touches else d.text,
                                "date": day_and_month(d.day),
                            }
                            for d in reversed(n.deeds)
                        ],
                    }
                    for n in sorted(state.npcs, key=lambda n: n is not companion.with_you(state))
                ),
            ],
            "places": [
                {"name": p.name, "region": p.region_name, "description": p.description, "turn": p.turn}
                for p in state.locations
            ],
            "clocks": clocks,
            "story": phone.story_so_far(self.db.summaries(tid), scenes.owed_spans(self.db, tid)),
            "timeline": tid[:8],
            "story_notes": story_notes.page_rows(self.db.story_notes(tid)),
            "branch": self.branch_label(tid),
            "turn": rows[-1][0] if rows else last,  # The scene on the page.
            "version": self.screen_version(tid, changes),
            "in_progress": self.pending_path.exists(),
            "preview": self.screen_preview(),
            "odds": phone.shown_odds(prose, state, data),
            "date": format_date(date_of(state.day)),
            "where": whereabouts.row(state, data),
            "name": state.name,
            "mix": mixes.of(state, data),
            "people": state.people,
            "age": state.age,
            "class": current.name if current else "",
            "profession": (state.profession or "").capitalize(),
            "profession_level": state.profession_level,
            "profession_card": {"about": profession_card(state, data, state.profession)}
            if state.profession
            else None,
            "tier": state.tier,
            "tier_row": tier_cards.row(state),
            "skills_help": tier_cards.skills_help(state, data),
            "level": state.level,
            "unwritten": state.unwritten,
            "renown": state.renown,
            "xp": state.xp,
            "xp_next": state.xp_bar if state.level or state.unwritten else 0,
            "xp_full": tier_cards.past_full(state) or tier_cards.after_fight(state),
            "hp": state.hp,
            "max_hp": state.max_hp,
            "max_mana": state.max_mana,
            "max_stamina": state.max_stamina,
            "downed": state.downed,
            "mana": state.mana,
            "stamina": state.stamina,
            "trait": trait.name if trait else "",
            "attunement": (state.attunement or "").capitalize(),
            "talent": held[0] if held else None,
            **({"talents": held} if len(held) > 1 else {}),
            "talent_naming": naming or growth_cards.naming(state, data),
            "beast_naming": beasts.naming(state),
            "fight": fight,
            "codex": self.codex(state, logged),
            "purse": coins(state.purse_cp),
            "home": home.screen(state, data),
            "rare": rare_screen(state, data),
            "paths": path_cards.screen(state, data) if affinity.on(state) else None,
            "lessons": lessons_card(state, data, begun=self.begun()),
            "week": None if self.pending_path.exists() else weeks.offer(state, data, last + 1),
            "workshop": equipment.workshop(state, data),
            "gear": weapon_magic.rows(state, data)
            + in_hand.rows(state, data)
            + [
                {
                    "id": k,
                    "name": name,
                    "kind": item.kind if item else "",
                    "count": n,  # Of that name: beside a named copy, the name counts the others.
                    "in_use": k in state.equipped.values()
                    and not (state.conjured and item and item.kind == "weapon"),
                    "about": item_card(state, data, item) if item else None,
                    "bound": bool(item and item.oath_item),
                }
                for k, held in state.inventory.items()
                for item in [data.item_of(k)]
                for name, n in [gear.carried_as(state, item) if item else (k, held)]
            ],
            "coin": state.coin,
            "stats": {s: state.stats[s] for s in STATS},
            "stat_cards": {s: {"about": stat_card(state, data, s)} for s in STATS},
            "affinities": {data.affinities.label(a): r for a, r in state.affinities.items()},
            "ruleset": state.ruleset,
            "settings": {  # The values in force: the run's own, or the config's for an older save.
                "permadeath": self.config.permadeath if state.permadeath is None else state.permadeath,
                "violence": state.violence or self.config.violence,
            },
            "dead": state.dead,
            "retired": state.retired,
            "retire": retire_card(state, data),
            "affinity_values": {data.affinities.label(a): v for a, v in affinity.awake(state).items()},
            "skills": state.usable_skills,
            "oaths": [oaths[o] for o in state.oaths],
            "standing": {standing_text.name_of(data, e): v for e, v in state.standing.items()},
            "standing_list": standing_text.rows(state, data),
            "titles": [
                {"name": t.name, "about": title_card(t)} if t is not None else {"name": key}
                for key in state.titles
                for t in [next((t for t in data.titles if t.id == key), None)]
            ],
            "injuries": [injury_line(i, skill_names(state, data)) for i in state.injuries],
            "hooks": [
                f"{dated(h)} ({left})" if (left := jobs.left_words(state, data, h.job)) else dated(h)
                for h in state.hooks
                if h.shown and not h.resolved
            ],
            "story_now": story_cards.under_way(state, data),
            "story_apart": story_cards.apart(state, data),
            "stories_done": story_cards.past(state, data),
            "left_off": phone.left_off_card(
                left_off(state, data, rows[-1][0] if rows else None), rows[-1][1] if rows else ""
            )
            | ({"undated": phone.undated(state, data)} if dues else {}),
            "deadlines": dues,
            "story_page": phone.story_page(self.db_path),
            "given": [{"name": g.name, "what": g.what} for g in state.given],
            "prose": [line for line in prose.split("\n") if line.strip()] if prose else [],
            "ledger": [self.pretty(line) for line in plain if line not in prose],
            "earlier": phone.earlier_turns(rows),
            "roll": rolled,
            # These cards stand below the scene in this order, so the scene is read first (D-223, D-236,
            # D-240). A Trial's own card already tells the level or the Tier it gave.
            "trial_end": ended,
            "story_end": story_end,
            "moment": phone.big_moment(events, trial=bool(ended)),
            "awoke": woke_cards.cards(state, data, events),
            "moment_more": {} if ended else tier_cards.moment(state, data, events),
            "options": options,
            "offers": offers,
            "oath_clash": (
                {"situation": state.clash_situation, "choices": clash_choices(state, self.world.data)}
                if state.clash is not None
                else None
            ),
            "choices_due": self.choices_due(state, self.begun()),
            **self.shown_choices(state, logged, tid),
            "rolled": rolls.card(state, data, begun=bool(rows)),
            **self.reroll_view(tid, state, ahead := self.rolls_ahead(tid)),
            "who_you_are": quick_start.who_you_are(state, data, last),
            "trial_ready": trial_open,
            "trial_row": tier_cards.trial_row(state) if trial_open else None,
            "in_hand": in_hand.by_the_moves(state, data),
            "trial_now": None if self.pending_path.exists() else tier_cards.trial_now(state, self.rules),
            "foresee": self.foresee_options(state),
            "affinity_room": self.affinity_room(state),
            "weavable": {label: [n for _, n, _ in rows] for label, rows in weavable(state, data).items()},
            "weave_changes": change_cards(state, data),
            "known_weaves": [
                {
                    **row,
                    "about": weave_card(state, data, row["skill"], row["weave"], row["cost"]),
                    **self.modifier_rows(state, weave_move(state, data, row["n"]) if row["odds"] else None),
                }
                for row in (known_weave_rows(state, data) if affinity.on(state) else [])
            ],
        }
        shown |= self.blows(self.load_pending())
        shown["compass"] = way = compass.page(state, data, trial_open)
        shown["level_page"] = level_page.page(state, data, logged, shown["choice_groups"], last)  # D-256.
        shown["tasks"] = goals = task_page.page(state, data, logged, shown["choice_groups"])  # D-256.
        learn = goals is not None and goals["learn"] is not None
        shown["task_done"] = task_page.done(state, data, logged, shown["turn"], learn) if goals else []
        # What each marked word on those cards means, once for all of them (D-211).
        foes = shown["fight"]["foes"] if shown["fight"] is not None else []
        lines = [k["line"] for f in foes for k in f["condition_list"]]  # A foe's conditions open theirs too.
        lines += [
            shown["tier_row"],
            shown["skills_help"],
            "[[growth|Growth]]",
            *task_page.marked(goals),
            *(way["gate"] if way else []),
        ]  # Words outside a card (D-223).
        seen = shown_in({k: v for k, v in shown.items() if k != "lessons"})
        shown["words"] = glossary.meanings(state, data, [*seen, {"does": lines}])
        shown = start_picks.with_lessons_packed(shown, state, data)
        if not ahead or not start_picks.unpicked(state, logged):
            return shown
        # Each roll of the affinities has Talents of its own to go through (D-261).
        apart = shown["talent_hands"]["per_roll"]
        rolled = remake.talent_rolls(ahead, data, self.rules.had_talents) if apart else None
        return start_picks.with_starts(shown, (self.db.seed(tid), state), ahead, data, rolled)

    def foresee_options(self, state: GameState) -> list[dict[str, str]]:
        """The Omens button for each standing foe, while the gift is unspent this fight (D-059)."""
        assert self.world.data is not None
        gift = has_gift(state, self.world.data, "intent_sight")
        if gift is None or state.fight is None or state.fight.foreseen or state.downed:
            return []
        count = strongest(state, self.world.data, "intent_sight", "intents")
        return [
            {
                "foe": f.id,
                "label": f"Foresee the {f.name}'s next {count} intents ({gift.name}, once this fight)",
            }
            for f in state.fight.standing
        ]

    def rise_step(self, state: GameState, oath: dict[str, Any]) -> str:
        """How the main Oath rises next, without naming that level's gifts (owner, Oath S2 form)."""
        assert self.world.data is not None
        terms = self.world.data.rewards.oath
        if not oath["main"] or oath["suspended"] or oath["level"] == "Chosen":
            return ""
        if oath["level"] == "Favoured":
            god_id = next(o.god for o in self.world.data.oaths if o.id == oath["id"])
            if state.trial_after is not None and state.day < state.trial_after:
                when = format_date(date_of(state.trial_after))
                return f"Your last test failed. You can ask {oath['god']} for another from {when}."
            cls = self.world.data.class_of(state.class_id)
            stat = f" with {cls.primary.capitalize()}" if cls else ""
            return (
                f"You can be Chosen when your [[standing|Standing]] with {oath['god']} is "
                f"{terms.chosen_standing} or more (it is {state.standing.get(god_id, 0)}) and you are "
                f"[[tier|Tier]] {terms.chosen_min_tier} or higher (you are Tier {state.tier}). Then ask "
                f"{oath['god']} for a test. It is one hard [[roll|roll]]{stat}."
            )
        god_id = next(o.god for o in self.world.data.oaths if o.id == oath["id"])
        when = format_date(date_of(state.sworn_day.get(oath["id"], state.day) + terms.favour_min_days))
        return (
            f"You can be Favoured from {when}, when your [[standing|Standing]] with {oath['god']} is "
            f"{terms.favoured_standing} or more (it is {state.standing.get(god_id, 0)}). Then do something "
            f"important that {oath['god']} wants while someone sees it, and ask {oath['god']} right after."
        )

    def oath_offer(self, state: GameState, offers: list[dict[str, Any]]) -> dict[str, Any] | None:
        """The open Oath offer as the page's offer box shows it: Sworn gifts, Burden, deadline, choices."""
        assert self.world.data is not None
        data = self.world.data
        oath_id = next(iter(state.offered_on), None)
        oath = next((o for o in data.oaths if o.id == oath_id), None)
        if oath is None:
            return None
        lapses = format_date(date_of(state.offered_on[oath.id] + data.rewards.oath.offer_days))
        god = next(g.name for g in data.gods if g.id == oath.god)
        return {
            "god": god,
            "oath": oath.name,
            "lapses": lapses,
            "about": oath_card(state, data, oath),
            "later": offer_line(state, data, oath),
            "choices": [
                {**o, "terms": refusal_line(data, god) if o["id"].startswith("refuse:") else ""}
                for o in offers
                if o["id"].removeprefix("refuse:").split(":")[0] == oath.id
            ],
        }

    def codex(self, state: GameState, logged: list[dict[str, Any]]) -> dict[str, Any]:
        """Game knowledge for the page's Codex tab: public data only, and foes the character has met."""
        assert self.world.data is not None
        data = self.world.data
        cap = str.capitalize
        oaths = {o.id: o for o in data.oaths}
        classes = {c.id: c.name for c in data.classes}
        lines = god_codex_lines(self.world)
        bestiary: dict[str, dict[str, Any]] = {}
        left: dict[str, list[Any]] = {}  # This fight's foe id to [name, HP left].
        for event in logged:
            payload = event["payload"]
            if event["type"] == "fight_started":
                left = {f["id"]: [f["name"], f.get("hp", f.get("hits_left"))] for f in payload["foes"]}
                for foe in payload["foes"]:
                    if foe.get("creature") or foe.get("extra") or payload.get("back"):
                        continue  # The engine keeps creatures (MF.S3); an extra never counts (D-170), nor
                        # does one met when the fight began that they are back in (MF16.S10c).
                    entry = bestiary.setdefault(
                        foe["name"],
                        {
                            "name": foe["name"],
                            "tier": foe["tier"],
                            "threat": foe["threat"],
                            "met": 0,
                            "down": 0,
                        },
                    )
                    entry["met"] += 1
            elif event["type"] == "foes_grown":  # A fight from before foes had HP.
                for foe_id, row in payload["foes"].items():
                    left[foe_id][1] = row["hp"]
            elif event["type"] == "foe_settled" and payload["foe"] in left:
                left[payload["foe"]][1] = payload["left"]
                if not payload["left"] and left[payload["foe"]][0] in bestiary:
                    entry = bestiary[left[payload["foe"]][0]]
                    entry["settled"] = entry.get("settled", 0) + 1
            elif event["type"] == "foe_healed" and payload["foe"] in left:
                left[payload["foe"]][1] = payload["left"]
            elif event["type"] == "foe_hit" and payload["foe"] in left:
                left[payload["foe"]][1] -= payload.get("damage", payload["hits"])
                if left[payload["foe"]][1] <= 0 and left[payload["foe"]][0] in bestiary:
                    bestiary[left[payload["foe"]][0]]["down"] += 1
        for key, creature in state.creatures.items():
            old = next((n for n in bestiary if key_of(n) == key), None)  # From before MF.S3: tallies only.
            tally = bestiary.pop(old) if old is not None else {"met": 0, "down": 0}
            bestiary[key] = creature_entry(data, creature, tally["met"], tally["down"])
        return {
            "classes": [
                {
                    "name": c.name,
                    "stats": f"{cap(c.primary)} / {cap(c.secondary)}",
                    "about": class_card(state, data, c),
                    "current": c.id == state.class_id,
                }
                for c in data.classes
            ],
            "peoples": [
                {
                    "name": p.name,
                    "stat": "+3 to any stat" if p.stat == "any" else f"+3 {cap(p.stat)}",
                    "affinity": ", ".join(
                        "any basic affinity"
                        if a == "any_basic"
                        else "one from their birth rift"
                        if a == "birth_rift"
                        else cap(a)
                        for a in p.innate_affinity
                    ),
                    "trait": people_trait.preview(p.trait),
                    "custom": p.custom,
                    "rite": p.rite if affinity.on(state) else "",
                    "skill": people_skill.preview(p.skill),
                    "current": p.id == state.people,
                }
                for p in data.peoples
            ],
            "gods": [
                {
                    "name": g.name,
                    "affinities": " and ".join(cap(a) for a in g.affinities),
                    "favours": ", ".join(classes.get(c, c) for c in g.favoured_classes),
                    "line": lines.get(g.id, ""),
                    "oaths": [
                        {
                            "name": o.name,
                            "about": oath_card(state, data, o),
                        }
                        for o in data.oaths
                        if o.god == g.id
                    ],
                    "sworn": next(
                        (
                            state.oath_levels.get(o, "sworn").capitalize()
                            + (" · main" if o == state.main_oath else "")
                            for o in state.oaths
                            if o in oaths and oaths[o].god == g.id
                        ),
                        "",
                    ),
                }
                for g in data.gods
            ],
            "bestiary": list(bestiary.values()),
        }

    def fight_data(self, state: GameState, events: Sequence[EventRecord] = ()) -> dict[str, Any] | None:
        """The fight as the page shows it: each foe's shown intent comes from the engine (D-014).
        `events` are the last turn's: what each foe lost, and who fell and stays for this screen (D-222)."""
        assert self.world.data is not None
        state = foe_hp.current(state, self.world.data)  # As the next turn begins with it.
        fight = state.fight
        if fight is None:
            return None
        lost, talked = foe_lines.last_losses(fight, events), foe_lines.last_talks(fight, events)
        shown = [f for f in fight.foes if f.hp > 0 or foe_lines.fell_now(events, f)]
        brings = last_breath_brings(state, self.rules) if state.downed else ""
        return {
            "exchange": fight.exchange,
            **({"way_out": words} if (words := danger_cards.way_out(state)) else {}),
            "last_breath": state.last_breath,
            **({"last_breath_says": brings} if brings else {}),
            "momentum": adds(fight.momentum) if fight.momentum else "",
            "trait_used": fight.trait_used,
            "effects": [
                *answers.chips(state, self.world.data),
                *casting.chips(state),
                *own.chips(state, self.world.data),
                *rare_foes.chips(state),
                *rare_field.chips(state, self.world.data),
                *resting(state, self.world.data),
            ],
            "companion": self.companion_row(state),
            **({"allies": more} if (more := allies.cards(state, self.world.data)) else {}),
            **({"talent_now": now} if (now := unique_cards.now_row(state, self.world.data)) else {}),
            **({"talent": says} if (says := unique_cards.fight_row(state, self.world.data)) else {}),
            "foes": [
                {
                    "id": f.id,
                    "name": f.name,
                    "tier": f.tier,
                    "threat": f.threat,
                    **foe_lines.hp_row(state, self.world.data, f, lost.get(f.id, 0), talked.get(f.id, 0)),
                    "intent": intent_label(self.world.data, f.intent, f.kind),
                    "foreseen": [intent_label(self.world.data, i, f.kind) for i in f.intent_queue],
                    "cursed": fight.cursed == f.id,
                    "conditions": dict(f.conditions),  # Magic S1; the panel shows them from S3 (mock-up).
                    **self._foe_magic(state, f),
                }
                for f in shown
            ],
        }

    def companion_row(self, state: GameState) -> dict[str, Any] | None:
        assert self.world.data is not None
        row = companion.fight_card(state, self.world.data)
        if row is None:
            return None
        if costs := foe_lines.revive_budget(state, self.world.data):
            row["revive_budget"] = costs
        return {**row, **ally_parts.card(state, self.world.data)}

    def _foe_magic(self, state: GameState, foe: Foe) -> dict[str, Any]:
        """What the fight panel shows of a foe's element and conditions (magic S3, mock-up approved D-078)."""
        data = self.world.data
        assert data is not None
        shown: dict[str, Any] = {}
        row = data.elements.affinities.get(foe.affinity or "") if data.elements else None
        if foe.affinity:
            shown["element"] = {
                "name": data.affinities.label(foe.affinity),
                "weak_to": [data.affinities.label(a).lower() for a in weak_to(data, foe)],
                "resists": [data.affinities.label(a).lower() for a in row.resists] if row else [],
            }
        if openings := skill_links.openings(state, data, foe):
            shown["openings"] = openings
        listed = [(data.condition_of(c), left) for c, left in sorted(foe.conditions.items()) if left > 0]
        shown["condition_list"] = [
            {"name": k.name, "left": left, "line": condition_line(k, left)}
            for k, left in listed
            if k is not None
        ]
        by_effect = {k.effect: k.name.capitalize() for k, _ in listed if k is not None}
        intent = next(i for i in data.combat.intents if i.id == foe.intent)
        notes = []
        if intent.damage_percent and state.fight is not None and state.fight.caught:
            notes.append("hasn't seen you yet: it can't do this")
        elif "no_blow" in by_effect:
            notes.append(f"{by_effect['no_blow']}: it can't do this")
        elif "no_guard" in by_effect and intent.guards:
            notes.append(f"{by_effect['no_guard']}: blocking doesn't protect it")
        if "half_blow" in by_effect and intent.damage_percent and "no_blow" not in by_effect:
            notes.append(f"{by_effect['half_blow']}: half damage")
        # What the character's paths left on it (MP3): a number, where the page reads a condition's as turns.
        waits = own.waiting_marks(state, data)
        notes += [
            f"{k}: {n}{', and it waits while you are down' if k in waits else ''}"
            for k, n in own.foe_marks(state, data, foe).items()
        ]
        notes += adapted_talents.foe_notes(state, data, foe)
        if held := rare_foes.foe_note(state, foe) or casting.foe_note(foe):
            notes.append(held)
        if foe.extra:  # D-170.
            notes.append(
                "the foe of your Trial: it pays no experience or loot"
                if state.in_trial_fight
                else "here because you don't fight alone: it pays no experience or loot"
            )
        if notes:
            shown["intent_note"] = "; ".join(notes)
        return shown

    def affinity_room(self, state: GameState) -> str:
        """The Affinities card's line while every place for an awake affinity is taken (D-194)."""
        assert self.world.data is not None
        tier = affinity.room_at(state, self.world.data.affinity_rules) if affinity.on(state) else None
        return f"No other can wake until Tier {tier}." if tier is not None else ""

    def setup_data(self) -> dict[str, Any]:
        """The choices for a new character, for the game page's creation form."""
        assert self.world.data is not None
        data = self.world.data
        blank = Simulation(GameState(), RngStreams.from_seed(1), self.rules, 0)
        items = {i.id: i.name for i in data.items}
        names = {f.id: f.name for f in data.factions} | {g.id: g.name for g in data.gods}
        return {
            "peoples": [
                {
                    "id": p.id,
                    "name": p.name,
                    "stat": p.stat,
                    "trait": people_trait.preview(p.trait),
                    "custom": p.custom,
                    "rite": p.rite,
                    "skill": people_skill.preview(p.skill),
                    "affinities": (common := innate_affinity_options(blank, p.id)),
                    "rare_affinities": [  # Those only the affinity rules offer, a new common one too (D-247).
                        a for a in innate_affinity_options(blank, p.id, affinity.AFFINITY) if a not in common
                    ],
                }
                for p in data.peoples
            ],
            "origins": [
                {
                    "id": o.id,
                    "name": o.name,
                    "text": f"{o.stat.capitalize()} +2, {o.skill.capitalize()} 1. {o.past}",
                    "memory": o.memory is not None,
                    "kit": [f"{items[k]} ({n})" if n > 1 else items[k] for k, n in o.kit.items()],
                    "keepsakes": list(o.keepsakes),
                    "standing": [f"{names[k]} {n:+d}" for k, n in o.standing.items()],
                }
                for o in data.origins.origins
            ],
            "stats": list(STATS),
            "stat_words": dict(STAT_WORDS),
            "stat_array": list(data.origins.stat_array),
            "flaws": list(data.origins.flaws),
            "affinity_words": {
                a: [
                    data.affinities.label(a),
                    f"{said} Its skills use {data.affinity_rules.stat_of[a].capitalize()}.",
                ]
                for a, said in affinity_words(data).items()
            },
            "second_affinities": [
                ["", "Rolled"],
                *([a, data.affinities.label(a)] for a in second_affinity_options(data)),
            ],
            "rites": {
                "rows": [list(row) for row in RITES],
                "hint": RITES_HINT,
            },
            "fates": {
                "rows": [list(row) for row in FATES],
                "rites": FATED_RITES,
                "hint": "You can't change this once the character is made.",
            },
            "quick": {"kinds": [list(row) for row in quick_start.KINDS], "say": quick_start.SAY},
            "rulesets": [["classes", "Classes"], ["affinity", "Affinities (experimental, no class)"]],
            "settings": {"permadeath": self.config.permadeath, "violence": self.config.violence},
            **({"past": came} if (came := past_games.form(self.past_found(), data)) else {}),
        }

    def past_found(self) -> past_games.Found:
        return past_games.read(self.db_path.with_name(past_games.FILE))

    # A new character.

    def setup(self) -> None:
        assert self.world.data is not None
        data = self.world.data
        out = self.console.print
        blank = Simulation(GameState(), RngStreams.from_seed(1), self.rules, 0)
        out("[bold]New character[/bold]: ask the player, then run `session create`.")
        out("  Quick start: ask only for a name and one kind of person, then run")
        out("  `session create --name <name> --quick <stat>`. The game rolls the rest, the picks too.")
        for stat, kind, text in quick_start.KINDS:
            out(f"    {stat}: {kind}. {text}")
        for p in data.peoples:
            out(f"  people {p.id}: {p.name}, stat {p.stat}. {people_trait.preview(p.trait)} {p.custom}")
        for o in data.origins.origins:
            out(f"  origin {o.id}: {o.name}: {o.stat} +2, {o.skill} 1. {o.past}")
        out(
            f"  stats, strongest first, get {', '.join(map(str, data.origins.stat_array))}: "
            + ", ".join(STATS)
        )
        out(f"  flaws: {'; '.join(data.origins.flaws)} (or the player's own)")
        out("  age 16 to 30; a debt: a sum, a favour or a name owed, and to whom")
        out("  People with a choice of affinity or stat: `session create` lists them if needed.")
        out(f"  --unwritten to close the Ledger at the Awakening. {UNWRITTEN_WARNING}")
        out("  --permadeath on: the first death is final. Off: a death is a Reckoning, the fourth final.")
        out("  It is fixed once the character is created.")
        out(
            f"  --violence {', '.join(VIOLENCE_LEVELS)}: how wounds are told. "
            "`session set violence` changes it."
        )
        out(f"  --ruleset affinity for the experimental rules. {AFFINITY_NOTE}")
        rare = ", ".join(data.affinity_rules.choosable_rare)
        free = " and ".join(p.name for p in data.peoples if len(innate_affinity_options(blank, p.id)) > 2)
        out(f"  --affinity, with those rules: {free} may also start with a rare one: {rare}.")
        out("  --second <affinity>: with those rules, the second affinity to wake, any but the first:")
        out(f"  {', '.join(second_affinity_options(data))}. Left out, a common one is rolled.")
        out("  --rite wild: with those rules, three affinities wake and the dice pick them all;")
        out("  leave out --affinity and --second. The usual rite wakes two, and now and then three.")
        out("  --rite twin: with those rules, two affinities wake, both strong, and never a third.")
        out(f"  --fate fated: with those rules, any rite. {FATES[1][2]}")
        came = past_games.form(self.past_found(), data)
        if came is not None:
            out(f"  --past <id>: someone who came before, or nobody. {came['hint']}", highlight=False)
            for key, name, text in came["rows"]:
                out(f"    {key}: {escape(name)}. {escape(text)}", highlight=False)

    def quick_choices(self, args: argparse.Namespace) -> Callable[[Simulation], CharacterChoices]:
        """A quick start (D-242) takes a name and the stat that comes first; the dice do the rest."""
        given = [k for k, unset in _FULL_FORM.items() if getattr(args, k) != unset]
        if given:
            flags = ", ".join("--" + k.replace("_", "-") for k in given)
            raise SessionError(f"A quick start rolls everything else: leave out {flags}.")
        return lambda sim: quick.roll(sim, args.name, args.quick)

    def full_choices(self, args: argparse.Namespace) -> Callable[[Simulation], CharacterChoices]:
        if args.people is None or args.origin is None:
            raise SessionError("Pass --people and --origin, or --quick and the stat that comes first.")
        parts = (args.stats or "a p v i r").lower().replace(",", " ").split()
        order = [next((s for s in STATS if s.startswith(p)), "") for p in parts]
        if sorted(order) != sorted(STATS):
            raise SessionError(f"--stats must name each of {', '.join(STATS)} once.")
        assert self.world.data is not None
        stats = dict(zip(order, self.world.data.origins.stat_array, strict=True))
        blank = Simulation(GameState(), RngStreams.from_seed(1), self.rules, 0)
        try:
            affinities = innate_affinity_options(blank, args.people, args.ruleset)
        except Rejected as exc:
            raise SessionError(f"Character not created: {exc}") from exc
        if args.affinity is None and len(affinities) > 1 and args.rite != "wild":
            raise SessionError(f"Pass --affinity, one of: {', '.join(affinities)}, or random.")
        chosen = CharacterChoices(
            name=args.name,
            people=args.people,
            origin=args.origin,
            age=args.age,
            flaw=args.flaw or self.world.data.origins.flaws[0],
            debt=args.debt or "A favour owed",
            stats=stats,
            people_stat=args.people_stat,
            innate_affinity=args.affinity or (affinities[0] if len(affinities) == 1 else None),
            unwritten=args.unwritten,
            ruleset=args.ruleset,
            second_affinity=args.second,
            rite=args.rite,
            fate=args.fate,
        )
        return lambda sim: chosen

    def create(self, args: argparse.Namespace) -> None:
        tid = self.db.latest_timeline()
        if tid is not None and self.db.load_state(tid).created and not args.fresh:
            raise SessionError("A character exists. Pass --fresh to start a new timeline beside it.")
        if tid is not None and (left := self.db.load_state(tid)).retired and not args.leave_retired:
            raise SessionError(
                f"{left.name} is retired in this save, and `session retire undo` reaches only its newest "
                "character, so they could not be picked up again. Tell the player, then add --leave-retired."
            )
        came = None
        if args.past:
            came = self.past_found().ended.get(args.past)
            if came is None:
                raise SessionError(
                    f"No ended character is listed as {args.past}; `session setup` lists them."
                )
        # Check everything that can fail before a timeline is written.
        choices = self.quick_choices(args) if args.quick else self.full_choices(args)
        blank = Simulation(GameState(), RngStreams.from_seed(1), self.rules, 0)
        try:  # On a blank sheet first: a refused choice must not leave an empty timeline hiding the game.
            create_character(blank, choices(blank))
            if came is not None:
                past.begin(blank, came)
        except (Rejected, ValueError, KeyError) as exc:
            raise SessionError(f"Character not created: {exc}") from exc
        if tid is None or args.fresh:
            tid = create_timeline(self.db, self.world, self.config, args.seed, self.console)
        permadeath = self.config.permadeath if args.permadeath is None else args.permadeath == "on"
        chosen = {"permadeath": permadeath, "violence": args.violence or self.config.violence}
        if args.quick:
            chosen = dict(quick_start.SETTINGS)
        self.make(tid, choices, chosen, came, settle=bool(args.quick))
        if args.unwritten:
            self.console.print(UNWRITTEN_WARNING)
        self.console.print("Next: `session begin` with no text plays the opening.")

    def make(
        self,
        tid: str,
        choices: Callable[[Simulation], CharacterChoices],
        settings: dict[str, Any],
        came: PastRecord | None,
        *,
        settle: bool = False,
        keep: Callable[[GameState], list[str]] | None = None,
    ) -> None:
        """Roll the character into an empty timeline, save it and print its sheet. `keep` finds the Talent
        offer it has in place of its own, once it is rolled (D-246)."""
        rng = RngStreams.from_state(self.db.rng_state(tid), self.db.seed(tid))
        sim = Simulation(self.db.load_state(tid), rng, self.rules, 0)
        try:
            picked = choices(sim)
            create_character(sim, picked)
            if keep is not None:
                rerolls.offer(sim, keep(sim.state))
            if settle:
                quick.settle(sim)
        except (Rejected, ValueError, KeyError) as exc:
            raise SessionError(f"Character not created: {exc}") from exc
        sim.emit("settings_set", settings | remake.record(picked))
        if came is not None:
            past.begin(sim, came)
        self.db.commit_events(tid, 0, sim.events, rng.state())
        self.console.print(sheet(sim.state, self.world), soft_wrap=False)
        if came is not None:
            self.console.print(f"Someone who came before: {came.name}.", markup=False, highlight=False)

    def rerolls(self, tid: str) -> CharacterChoices | None:
        """What a reroll would ask for again, or None when this character can't be rerolled (D-244)."""
        if self.begun() or self.pending_path.exists() or self.db.load_state(tid).retired:
            return None
        return remake.asked(self.db.events(tid))

    def talent_hands(self, tid: str) -> list[list[str]]:
        """The Talents on offer and their rerolls, until the opening begins (D-246)."""
        if self.begun() or self.pending_path.exists():
            return []
        return remake.talent_hands(
            self.db.events(tid), self.rules.data, self.db.seed(tid), self.rules.had_talents
        )

    def rolls_ahead(self, tid: str) -> list[tuple[int, GameState]]:
        """The rerolls of the affinities the page can show, each with its seed."""
        again = self.rerolls(tid)
        return remake.ahead(again, self.rules, self.db.seed(tid)) if again else []

    def reroll_view(self, tid: str, state: GameState, made: list[tuple[int, GameState]]) -> dict[str, Any]:
        """What the page needs to look through rerolls by itself: of the affinities, and of the Talents."""
        data = self.rules.data
        shown = remake.talents_shown(state, data, self.talent_hands(tid))
        # Unique Talents are made of the affinities, so each roll has its own, in `starts` (D-261).
        apart = bool(made) and unique_parts.dealt(made[0][1], data)
        return {
            "rerolls": remake.rows(made, data, None if apart else shown),
            "talent_hands": {**shown, "per_roll": apart},
        }

    def remake(self, number: int, of: str, hand: int | None = None) -> None:
        """Take reroll `number` of the character `of`: the same choices, the roll the page showed (D-244).
        `hand` is the Talents to keep on offer, by their number there (D-246); without it they roll again."""
        tid = self.timeline()
        if len(of) < 8 or not tid.startswith(of):  # A message read twice must not reroll the new one.
            raise SessionError(f"The newest character here is {tid[:8]}, not {of}. Nothing was rerolled.")
        choices = self.rerolls(tid)
        if choices is None:
            raise SessionError(
                "This character can't be rerolled: only one whose opening has not begun, made with the full "
                "form since D-244."
            )
        if not 1 <= number <= remake.BATCH:
            raise SessionError(f"There are rerolls 1 to {remake.BATCH}.")
        data, hands = self.rules.data, self.talent_hands(tid)
        count = remake.BATCH + 1 if unique_parts.on(data) else len(hands)
        if hand is not None and not 0 <= hand < count:
            raise SessionError(f"There are Talent offers 0 to {count - 1}.")
        state = self.db.load_state(tid)
        kept = {"permadeath": state.permadeath, "violence": state.violence}
        met = (e["payload"] for e in self.db.events(tid) if e["type"] == "past_character_set")
        came = next((PastRecord(**p) for p in met), None)
        seed = reroll_seeds(self.db.seed(tid), number)[-1]
        fresh = create_timeline(self.db, self.world, self.config, seed, self.console)
        settings = {k: v for k, v in kept.items() if v is not None}

        def kept_hand(sheet: GameState) -> list[str]:
            assert hand is not None
            if unique_parts.dealt(sheet, data):  # The page showed those of the roll itself (D-261).
                return rerolls.hands_of(sheet, data, seed, remake.BATCH, self.rules.had_talents)[hand]
            return rerolls.keep_talents(sheet, data, [hands[hand]])[0]

        self.make(fresh, lambda sim: choices, settings, came, keep=None if hand is None else kept_hand)

    # The canon prefix and tool fields, read once per session.

    def prompt(self) -> None:
        """The fixed rules, and then all that lasts in this run. It starts the narrator's sitting: the
        briefs after it tell only what is new (MF17.S3)."""
        system, _ = assemble(self.state(), self.world, [], "")
        for block in system:
            self.console.print(escape(block["text"]), soft_wrap=True)
        sitting = self.sitting(self.timeline())
        sitting.begin()
        self.console.print("\n## The rules of each step\n")
        for name, (rules, _pointer) in STEP_RULES.items():
            self.console.print(escape(f"{name.capitalize()}: {rules}\n"), soft_wrap=True)
            sitting.read(RULES, name, rules)
        sitting.save()
        self.console.print("## Where this game stands\n")
        self.recap()

    def tools(self) -> None:
        pending = self.load_pending()
        names: tuple[str, ...] = tuple(dict.fromkeys((*REFEREE_TOOLS, "fight_move", *SCRIBE_TOOLS)))
        if pending is not None:  # Before the prose, the roll's tools and those that go in with it (D-183).
            run = self.replay(pending)
            names = tuple(
                dict.fromkeys((*self.offered(pending, run), *self.offered(pending, run, scribe=True)))
            )
        for line in tool_list.lines(names, self.world.data):
            self.console.print(escape(line), soft_wrap=True)


def _scene(said: str, told: str) -> str:
    return f"\n[dim]Earlier, the player: {escape(said)}[/dim]\n{escape(told)}"


def _heading(text: str) -> str:
    """What a piece of lore or a dossier goes by: its heading, or the person or place it is about."""
    first = text.split("\n", 1)[0].removeprefix("## ").removeprefix("# ").removeprefix("Dossier: ")
    return first if text.startswith("#") else re.split(r"[,:]", first, maxsplit=1)[0][:60]


def atone_line(state: GameState, oath: dict[str, Any]) -> str:
    """A breached Oath's line on the page: what it lost, and until when the god waits."""
    if not oath["suspended"]:
        return ""
    lost = f"You broke this Oath, so you get nothing from it now. To mend it, do the task {oath['god']} "
    hook = next((h for h in state.hooks if h.atones == oath["id"] and not h.resolved), None)
    if hook is None:
        return f"{lost}gives you."
    return f"{lost}gives you, by {format_date(date_of(hook.deadline_day))}. It is in your Threads."


def export_db(db_path: Path, out: Path) -> None:
    """A text dump of the whole save, so git can store and diff it (D-041)."""
    if not db_path.exists():
        raise SessionError(f"There is no save at {db_path}; nothing was written. Check --db.")
    conn = sqlite3.connect(db_path)
    try:
        out.write_text("\n".join(conn.iterdump()) + "\n", encoding="utf-8")
    finally:
        conn.close()


def _sidecars(path: Path) -> list[Path]:
    return [path.with_name(path.name + suffix) for suffix in ("-wal", "-shm")]


def _discard(temp: Path) -> None:
    for path in (temp, *_sidecars(temp)):
        path.unlink(missing_ok=True)


def import_db(dump: Path, db_path: Path) -> Path | None:
    """Rebuild the save from a dump. An existing save is moved aside, never overwritten (GAME-05).

    The dump is built and opened as a temp file first, so a bad dump changes nothing.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    temp = db_path.with_name(db_path.name + ".import.tmp")
    _discard(temp)
    try:
        conn = sqlite3.connect(temp)
        try:
            conn.executescript(dump.read_text(encoding="utf-8"))
            built = (
                not conn.in_transaction and conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
            )
        finally:
            conn.close()
        if not built:
            raise SessionError(f"{dump} is empty or cut short, so the save was left alone.")
        Database.open(temp).close()
    except (sqlite3.Error, SaveError) as exc:
        _discard(temp)
        raise SessionError(f"{dump} cannot be loaded, so the save was left alone: {exc}") from exc
    except SessionError:
        _discard(temp)
        raise
    backup = None
    if db_path.exists():
        backup = db_path.with_name(f"{db_path.name}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
        shutil.move(db_path, backup)
        for old, moved in zip(_sidecars(db_path), _sidecars(backup), strict=True):
            if old.exists():
                shutil.move(old, moved)
    for stale in _sidecars(db_path):  # Left from a save that had no main file.
        stale.unlink(missing_ok=True)
    os.replace(temp, db_path)
    return backup


def add_parser(sub: Any) -> None:
    session = sub.add_parser("session", help="play with Claude Code as the narrator (D-041)")
    session.add_argument("--db", help="database path (default: data/pantheon.db)")
    session.add_argument("--config", help="config file (default: config.toml)")
    steps = session.add_subparsers(dest="step", required=True)
    steps.add_parser("start", help="enter play mode: the play guard turns on")
    steps.add_parser("stop", help="leave play mode")
    steps.add_parser("status", help="the last scene and what to do next")
    steps.add_parser("prompt", help="the narrator's instructions and public canon, once per session")
    steps.add_parser("recap", help="what lasts in this run and was not read yet, after a switch (MF17.S3)")
    steps.add_parser("tools", help="the fields of the tools allowed now")
    steps.add_parser("setup", help="the choices for a new character")
    create = steps.add_parser("create", help="create the character")
    create.add_argument("--name", required=True)
    create.add_argument("--quick", choices=STATS, help="this stat first; everything else is rolled (D-242)")
    create.add_argument("--people")
    create.add_argument("--origin")
    create.add_argument("--stats", default="", help="the five stats, strongest first (default: a p v i r)")
    create.add_argument("--age", type=int, default=22)
    create.add_argument("--flaw", default="")
    create.add_argument("--debt", default="")
    create.add_argument("--people-stat", dest="people_stat")
    create.add_argument("--affinity", help="one of the people's affinities, or random (D-150)")
    create.add_argument("--seed", type=int, default=0)
    create.add_argument("--fresh", action="store_true", help="a new timeline beside the existing one")
    create.add_argument(
        "--unwritten", action="store_true", help="close the Ledger at the Awakening: the harder road (D-119)"
    )
    create.add_argument(
        "--ruleset", choices=("classes", "affinity"), default="classes", help="affinity: no class (D-136)"
    )
    create.add_argument(
        "--second", help="affinity rules: the second affinity to wake, any but the first (D-247)"
    )
    create.add_argument(
        "--rite",
        choices=("usual", "wild", "twin"),
        default="usual",
        help="affinity rules: wild wakes three, all rolled (D-194); twin two, both strong (D-217)",
    )
    create.add_argument(
        "--fate",
        choices=("ordinary", "fated"),
        default="ordinary",
        help="affinity rules: fated gives a better start, with a floor (D-206)",
    )
    create.add_argument("--permadeath", choices=("on", "off"), help="on: the first death is final (ENG-14)")
    create.add_argument("--violence", choices=VIOLENCE_LEVELS, help="how wounds are told (ENG-14)")
    create.add_argument("--past", help="an ended character from another game, as `session setup` lists them")
    create.add_argument(
        "--leave-retired", action="store_true", help="with --fresh: the retired character here stays retired"
    )
    again = steps.add_parser(
        "remake", help="take one of the rerolls the page showed, before the opening (D-244)"
    )
    again.add_argument("number", type=int)
    again.add_argument("of", help="the character it rerolls, as the page's message names it")
    again.add_argument("--talents", type=int, help="keep this Talent offer, by its number (D-246)")
    settings = steps.add_parser("set", help="change how wounds are told between turns")
    settings.add_argument("setting", choices=tuple(PLAYER_SETTINGS))
    settings.add_argument("value", choices=[v for known in PLAYER_SETTINGS.values() for v in known])
    tap = steps.add_parser("tap", help="play a message from the page, whole, in one step (MF17.S1)")
    tap.add_argument("message", help='as it came: "Pantheon ..."')
    begin = steps.add_parser("begin", help="start a turn with what the player does")
    begin.add_argument("text", nargs="?", default="")
    begin.add_argument("--option", type=int, help="the number of a suggested action")
    begin.add_argument(
        "--companion",
        choices=ORDER_WORDS,
        action="append",
        help="an order for who fights beside the character, before the move; once for each",
    )
    begin.add_argument("--ally-trait", choices=("on", "off"), help="the class trait that helps the companion")
    begin.add_argument("--talent", help="the words the page sent for the unique Talent, for this move")
    tool = steps.add_parser("tool", help="one narrator tool call")
    tool.add_argument("name")
    tool.add_argument("args", nargs="?", default="{}")
    tool.add_argument("--file", help="read the JSON arguments from this file")
    narrate = steps.add_parser("narrate", help="submit the prose, from a file")
    narrate.add_argument("file")
    look = steps.add_parser("look", help="what the calls that lead somewhere come upon, before the prose")
    look.add_argument("calls", help="a JSON list of those calls; nothing is recorded")
    finish = steps.add_parser("finish", help="submit the prose and every scribe call, and save the turn")
    finish.add_argument("file", help="the prose")
    finish.add_argument("calls", help='a JSON list of {"name": ..., "args": {...}}, suggest_actions last')
    steps.add_parser("commit", help="save the turn and show the options")
    backfill = steps.add_parser("backfill", help="summarise earlier scenes once, one span at a time (M3)")
    backfill.add_argument("--file", help="the JSON summary {span_start, span_end, text} for the owed span")
    backfill.add_argument("--engine", action="store_true", help="store the engine's summaries instead")
    steps.add_parser("abandon", help="drop the turn in progress")
    fork = steps.add_parser("fork", help="branch the live timeline from a turn and play on from there")
    fork.add_argument("turn", type=int)
    steps.add_parser("timelines", help="every timeline and which one play continues")
    steps.add_parser("go", help="roll the previewed check the player accepted (D-050)")
    steps.add_parser("reroll", help="Fair Wager: reroll the failed check before the prose (D-059)")
    toll_ = steps.add_parser("toll", help="Pay the Toll: buy the failed check before the prose (D-197)")
    toll_.add_argument("what", nargs="?", choices=("hp", "mana"), default="hp")
    steps.add_parser("way", help="Always Another Way: get past what the failed check was for (D-207)")
    steps.add_parser("take-back", help="Take It Back: undo the turn just saved (D-207)")
    luck = steps.add_parser("luck", help="Saved Luck: put the good roll away, or use the kept one (D-207)")
    luck.add_argument("what", choices=("keep", "use"))
    spend = steps.add_parser("early", help="Spend Early: a bonus on the next check (D-199)")
    spend.add_argument("what", nargs="?", choices=("roll", "companion"), default="roll")
    forget = steps.add_parser("forget", help="A Skill for a Life: give up a skill to stay up (D-207)")
    forget.add_argument("skill")
    off = steps.add_parser("swear-off", help="Swear It Off: guard, mend, flee, an affinity, or break (D-207)")
    off.add_argument("what")
    own = steps.add_parser("talent", help="what the sheet says a Talent or feat is told, such as look")
    own.add_argument("what")
    choose = steps.add_parser(
        "choose", help="a player choice: offer, class, profession, point, skill, path, evolution"
    )
    choose.add_argument("kind")
    choose.add_argument("choice")
    swear = steps.add_parser("swear", help="swear an offered Oath (D-059)")
    swear.add_argument("oath")
    swear.add_argument("pick", nargs="?", help="weapon or shield, for Kaul's forged boon")
    refuse = steps.add_parser("refuse", help="refuse an offered Oath")
    refuse.add_argument("oath")
    face = steps.add_parser(
        "trial", help="face the Ascension Trial, or fight, leave or yield the one that is on"
    )
    face.add_argument("way", nargs="?", choices=["fight", "leave", "yield"])
    omens = steps.add_parser("foresee", help="Omens: see a foe's next intents, once a fight (D-059)")
    omens.add_argument("foe", help="the foe's id on the fight screen, such as f1")
    own = steps.add_parser(
        "vow", help="give up a vow (`drop <n>`, then `yes`), or `finish <n>` or `carry <n>`"
    )
    own.add_argument("words", nargs="+")
    week = steps.add_parser("week", help="spend a week on two things, in a town with a job board (D-178)")
    week.add_argument("picks", help='the two, such as "train lore; work"')
    week.add_argument("--go", action="store_true", help="take it although it warns of something")
    ally = steps.add_parser("companion", help="answer an offer to come along, part, or give an order (MF.S6)")
    ally.add_argument("word", choices=COMPANION_WORDS)
    pet = steps.add_parser("beast", help="yes, no, name <name>, trick <id>, wait or call (MF.S6c)")
    pet.add_argument("words", nargs="+")
    one = steps.add_parser("ready", help="after a full rest, a rarer ability to have ready (D-208)")
    one.add_argument("ability", help='by name or id, such as "Tree Road"')
    town = steps.add_parser("learn", help="in a town, pay for a lesson in a Common skill (D-214)")
    town.add_argument("skill", help='by name or id, such as "Clear Mind"')
    tale = steps.add_parser("story", help="answer a written story's card (MF11.S2)")
    tale.add_argument("word", choices=["yes", "no"])
    two = steps.add_parser("carry", help="after a full rest, the two paths to carry (D-199)")
    two.add_argument("paths", nargs=2, help='each by name or id, such as "On the Wind" hidden')
    for verb, about in (
        ("use", "use a consumable item"),
        ("equip", "wield or wear an item"),
        ("unequip", "take off a slot"),
        ("tune", "work on item:copy:upgrade"),
    ):
        wear = steps.add_parser(verb, help=about)
        wear.add_argument("what", help="an item id, or for unequip a slot (weapon, armour, charm)")
    for verb, about, args_help in (
        ("fuse", "fuse fragments into a shard", "kind (skill or affinity) and element"),
        ("pick", "pick the skill fused skill fragments offer", "the skill id"),
        ("absorb", "absorb a held shard", "the shard's number on the sheet, from 1"),
    ):
        shard = steps.add_parser(verb, help=about)
        shard.add_argument("what", nargs="+", help=args_help)
    house = steps.add_parser("home", help="your home, or one you could buy here (D-176)")
    house.add_argument(
        "what",
        nargs="*",
        help="buy, name <words>, build <room>, repair, welcome yes|no, part, sell, or sell yes",
    )
    end = steps.add_parser("retire", help="end this story while the character lives (D-179)")
    end.add_argument("what", nargs="*", help="nothing to hear what it means, yes, or undo")
    came = steps.add_parser(
        "ended", help="list the ended characters of other saves; scripts/saves.sh runs it"
    )
    came.add_argument("folder", help="a folder of saves as text, one <run>.sql each")
    said = steps.add_parser("note", help="a question or a refusal on the page, which unlocks it (D-232)")
    said.add_argument("words")
    told = steps.add_parser(
        "story-notes", help="the player's notes on the telling; stop or follow one (D-291)"
    )
    told.add_argument("--stop", type=int, metavar="N")
    told.add_argument("--follow", type=int, metavar="N")
    steps.add_parser("sheet", help="the character sheet")
    steps.add_parser("invented", help="skills invented in play, one skills.yaml line each, for a canon: PR")
    steps.add_parser("hooks", help="consequences that may come back")
    screen = steps.add_parser("screen", help="write the game page's data as JSON")
    screen.add_argument("file")
    inspect = steps.add_parser("inspect", help="one option's modifier and stakes")
    inspect.add_argument("number")
    export = steps.add_parser("export", help="write the save as text")
    export.add_argument("file")
    load = steps.add_parser("import", help="replace the save from a text dump; the old one is kept as .bak")
    load.add_argument("file")


def run(args: argparse.Namespace, console: Console, world: World | None = None) -> int:
    """One step. `world` is for a test scene with people of its own; the game loads its own."""
    config = load_config(Path(args.config) if args.config else None)
    db_path = Path(args.db) if args.db else config.db_path
    try:
        if args.step == "export":
            export_db(db_path, Path(args.file))
            console.print(f"Saved the game as text to {args.file}.")
            return 0
        if args.step == "import":
            backup = import_db(Path(args.file), db_path)
            console.print(
                f"Loaded the save from {args.file}." + (f" The old one is {backup}." if backup else "")
            )
            return 0
        if args.step in ("start", "stop"):
            marker = db_path.parent / PLAYING
            if args.step == "start":
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.touch()
                console.print("Play mode on: only public files and `pantheon session` until `session stop`.")
            else:
                marker.unlink(missing_ok=True)
                console.print("Play mode off.")
            if args.step == "stop":
                return 0
        world = world or load_world(config.world_dir)
        if world.data is None:
            raise SessionError("world/data/ is missing.")
        if args.step == "ended":  # Before the save here is opened: a new run has none, and gets none.
            found = past_games.gather(Path(args.folder), world.data)
            past_games.write(found, db_path.with_name(past_games.FILE))
            for problem in found.unread:
                console.print(f"[yellow]Not read, so nobody from it is listed: {escape(problem)}[/yellow]")
            console.print(f"Ended characters found: {len(found.ended)}.")
            return 0
        if args.step == "tap":
            from pantheon.ui.cli import tap  # It runs the steps of this module, so it is loaded after it.

            tap.play(args.message, db_path, world, config, console)
            return 0
        with Database.open(db_path) as db:
            session = Session(db, db_path, world, config, console)
            try:
                if told := dispatch(session, args):
                    next_ = f'Next: `session begin "{told}"`'
                    console.print(next_, soft_wrap=True, markup=False, highlight=False)
            except SessionError:
                # A refused step can still have saved something to show, such as the Talents `begin` offers.
                if args.step in SCREEN_STEPS:
                    session.refresh_page()
                raise
            if args.step in SCREEN_STEPS:
                session.refresh_page()
    except SessionError as exc:
        console.print(f"[red]{escape(str(exc))}[/red]")
        return exc.exit_code
    except (FileNotFoundError, IsADirectoryError, UnicodeDecodeError) as exc:
        console.print(f"[red]That file cannot be read: {escape(str(exc))}[/red]")
        return 1
    return 0


def dispatch(session: Session, args: argparse.Namespace) -> str:
    """Run one step. Returns the words the next turn begins with, when the step leads straight into one."""
    if session.settle_saved() and args.step in ("commit", "finish", "abandon"):
        session.menu()  # The turn this step was for is in the save.
        return ""
    match args.step:
        case "start" | "status":
            session.deal_offer()
            session.status()
        case "recap":
            session.recap()
        case "prompt":
            session.prompt()
        case "tools":
            session.tools()
        case "setup":
            session.setup()
        case "create":
            session.create(args)
        case "remake":
            session.remake(args.number, args.of, args.talents)
        case "begin":
            session.begin(args.text, args.option, args.companion or (), args.ally_trait, args.talent)
        case "tool":
            session.tool(args.name, args.args, args.file)
        case "narrate":
            session.narrate(Path(args.file))
        case "look":
            session.look(Path(args.calls))
        case "finish":
            session.finish(Path(args.file), Path(args.calls))
        case "commit":
            session.commit()
        case "backfill":
            session.backfill(args.file, args.engine)
        case "abandon":
            session.abandon()
        case "fork":
            session.fork(args.turn)
        case "story-notes":
            session.story_notes(args.stop, args.follow)
        case "timelines":
            session.timelines()
        case "go":
            session.go()
        case "reroll":
            session.reroll()
        case "toll":
            session.toll(args.what == "mana")
        case "early":
            session.spend(args.what == "companion")
        case "forget":
            session.forget(args.skill)
        case "talent":
            session.talent(args.what)
        case "swear-off":
            session.swear_off(args.what)
        case "way":
            session.way()
        case "take-back":
            session.take_back()
        case "luck":
            session.keep_luck() if args.what == "keep" else session.early(call_luck)
        case "choose":
            return session.choose(args.kind, args.choice)
        case "swear":
            return session.choose("offer", f"{args.oath}:{args.pick}" if args.pick else args.oath)
        case "refuse":
            return session.choose("offer", f"refuse:{args.oath}")
        case "set":
            session.set(args.setting, args.value)
        case "trial":
            session.trial(args.way)
        case "week":
            return session.week(args.picks, args.go)
        case "foresee":
            session.foresee(args.foe)
        case "companion":
            return session.companion_step(args.word)
        case "story":
            return session.story_step(args.word)
        case "beast":
            return session.beast_step(args.words)
        case "ready":
            session.ready(args.ability)
        case "carry":
            session.carry(args.paths)
        case "learn":
            session.learn(args.skill)
        case "vow":
            session.vow_step(args.words)
        case "use" | "equip" | "unequip" | "tune":
            session.gear(args.step, args.what)
        case "home":
            return session.home(args.what)
        case "retire":
            session.retire(args.what)
        case "fuse" | "pick" | "absorb":
            session.shard_step(args.step, args.what)
        case "note":
            session.note(args.words)
        case "sheet":
            session.console.print(sheet(session.state(), session.world), soft_wrap=False)
        case "invented":
            for line in invented_lines(session.state()):
                session.console.print(line, soft_wrap=False, markup=False, highlight=False)
        case "hooks":
            for line in hook_lines(session.state()):
                session.console.print(line)
        case "screen":
            session.deal_offer()
            session.write_screen(Path(args.file))
            session.console.print(f"Screen written to {args.file}.")
        case "inspect":
            session.console.print(inspect_option(session.state(), session.world, args.number))
    return ""


# What the full form sends and a quick start does not, each as the parser leaves it.
_FULL_FORM: dict[str, Any] = {
    **dict.fromkeys(("people", "origin", "people_stat", "affinity", "second", "past")),
    **dict.fromkeys(("stats", "flaw", "debt"), ""),
    **{"age": 22, "ruleset": "classes", "rite": "usual", "fate": "ordinary", "unwritten": False},
    **{"permadeath": None, "violence": None},
}


def invented_lines(state: GameState) -> list[str]:
    """Each invented skill as one `skills.yaml` line, with the turn it was invented in (S7, D-107)."""
    lines = []
    bare = ("id", "affinity", "rarity", "form", "pool", "cost", "cooldown")
    for skill_id, skill in state.invented.items():
        row = skill.model_dump(mode="json", exclude_defaults=True)
        fields = {"id": skill.id, "name": skill.name, **row}
        parts = []
        for key, value in fields.items():
            if key in bare:
                parts.append(f"{key}: {value}")
            elif isinstance(value, list):
                parts.append(f"{key}: [{', '.join(str(v) for v in value)}]")
            else:
                parts.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
        lines.append(f"- {{{', '.join(parts)}}}  # invented turn {state.invented_turns.get(skill_id, 0)}")
    return lines or ["No skills invented."]


def _talent_option(data: GameData, talent_id: str) -> str:
    offered = data.talent_of(talent_id)
    assert offered is not None
    rule = talents.rule(offered.kind, dict(offered.params))
    return f"{talent_id} ({offered.name}, {talents.rarity_word(offered)}: {rule})"


def _offer_command(state: GameState, choice_id: str) -> str:
    """The command for one Oath choice: an old save's Dual Offer is `session choose offer`; an earned
    Oath is `session swear` or `session refuse` (D-059)."""
    if choice_id.startswith("clash:"):
        return f"`session choose clash {choice_id.removeprefix('clash:')}`"
    if choice_id.startswith("vow:"):
        return f"`session choose vow {choice_id.removeprefix('vow:')}`"
    if choice_id.startswith("companion:"):
        return f"`session companion {choice_id.removeprefix('companion:')}`"
    if choice_id in ("beast:yes", "beast:no"):
        return f"`session beast {choice_id.removeprefix('beast:')}`"
    if choice_id.startswith("beast:"):
        return f"`session beast trick {choice_id.removeprefix('beast:')}`"
    if choice_id.startswith("story:"):
        return f"`session story {choice_id.removeprefix('story:')}`"
    if choice_id.startswith("housemate:"):
        return f"`session home welcome {choice_id.removeprefix('housemate:')}`"
    if choice_id == "refuse" or choice_id in state.opening_gods:
        return f"`session choose offer {choice_id}`"
    if choice_id.startswith("refuse:"):
        return f"`session refuse {choice_id.removeprefix('refuse:')}`"
    return f"`session swear {choice_id.replace(':', ' ')}`"
