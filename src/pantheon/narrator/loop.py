"""The turn loop: referee, then narrator, then scribe, on an uncommitted simulation (D-031).

Small local models skip tools when given a long list and free choice, so the engine runs the order:
a referee call that may only roll, a prose call that must narrate the result, and a scribe call that
records consequences. Nothing is committed here; a failed call never corrupts the log (OPS-03).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from typing import Any, Literal

from pantheon.engine import (
    affinity,
    answers,
    beasts,
    clever_moves,
    companion,
    day_away,
    fight_tricks,
    first_names,
    home,
    jobs,
    legend_back,
    legend_people,
    offers,
    own,
    pace,
    past,
    pointers,
    quiet,
    rare_field,
    rare_finds,
    rare_story,
    stories,
    story_loop,
    talents,
    tasks,
    threads,
    titles,
    told_time,
    trial_fight,
    trials,
    vows,
    wasted,
    wayback,
    weapon_history,
)
from pantheon.engine.combat import downed_exchange
from pantheon.engine.danger import Danger, ahead, losing, ways_out
from pantheon.engine.danger import told as tell_danger
from pantheon.engine.due import mark_due
from pantheon.engine.legend_rolls import keepable, passable, take_way
from pantheon.engine.oaths import apply_breaking_choice, reroll, rerollable, rerolls_left
from pantheon.engine.own_talents import can_spend_late, spend_late
from pantheon.engine.preview import (
    ODDS_MARKER,
    ask_first,
    fix_terms,
    never_rolls,
    offer_trick,
    shown_event,
    stamp_odds,
    strip_markers,
)
from pantheon.engine.reveal import release
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import EventRecord, GameState
from pantheon.engine.talent_days import toll, toll_held, toll_mana, toll_price, tollable
from pantheon.engine.talents_held import one
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import (
    ToolResult,
    apply_tool,
    check_preview,
    check_said,
    check_tool,
    tool_definitions,
    used_already,
)
from pantheon.engine.traits import skill_data
from pantheon.llm.client import LLMClient, LLMReply, LLMUnavailable, ToolCall
from pantheon.memory import budget
from pantheon.memory.budget import Memory
from pantheon.memory.scenes import Owed
from pantheon.narrator import fallback, foe_moves, lengths, outcomes
from pantheon.narrator.assemble import assemble, latest_rest, state_view
from pantheon.narrator.notices import CHECK_MARKER, place_notices
from pantheon.narrator.validators import prose_problems, repeats_earlier_turn, strip_action_list
from pantheon.narrator.voice import gods_line
from pantheon.storage.db import Summary
from pantheon.world.loader import World
from pantheon.world.schemas import GameData

MOMENT = (  # What suggest_actions says of the moment, for "Where you left off" (D-242).
    "In its now, say in one short sentence what is going on as the scene ends, and in here who is there: a "
    'list with one entry a person, such as ["Tam Reed", "Osk, the miller\'s boy"], or [] for nobody. '
    "In its place, give what this scene newly showed of where things are here, or []. In its spot, say in "
    "two to six words where within this place the character is now: the player reads it above the scene."
)
REFEREE_PROMPT = (
    "[Referee step, no story yet. If the player is attempting something physical, risky, stealthy, forceful "
    "or deceptive whose result is not certain, call request_check now and choose the stat, difficulty and "
    "challenge_tier. If the player uses a skill on the sheet to open, mend, find, cross, persuade, speak, "
    "scout, endure or pass (go by unseen or as someone else), call cast instead; its purpose sets the "
    "difficulty. If the action acts on a Lasting line in the Due list, call request_check with uses. "
    "If the player studies a creature (reading up, asking a hunter, following tracks), call request_check "
    "with study naming it. If the player strikes, shoots or casts at somebody who can fight back, or dares, "
    "shoves or challenges a foe who would answer it with a fight, call start_fight now with the foes who are "
    "there, and name in beside each known person who would fight for the character; "
    "that is never a Presence check, and the blow itself is asked for next. If the action does "
    "the next step of a held job (the Due list says which check it needs), call request_check with job set "
    "to its id. If the player asks a known person for something they could refuse (a favour, a secret, a "
    "better deal) and it matters, call request_check with asks naming them. If the action names a "
    "stat in brackets, use that stat. How hard a thing is, and its Tier, do not depend on the character's "
    "level or stats: the same door is as hard at Level 9 as at Level 2. The game counts the stat. "
    "An ordinary lock, gate or climb is Tier 1 anywhere; Tier 0 is only what hardly holds, "
    "such as a loose latch or a rotten fence. "
    "People and creatures have their own Tier. A basic task never rolls, for anyone: "
    "what most grown people manage with a little care is simply done, so reply NONE for it. "
    "Judge the difficulty with everything the player planned, prepared or brought counted in. When a "
    "plan makes it easier, say so in plan and without_plan, and the player reads the credit; when it helps "
    "with something already routine, without_plan is routine, and the roll gains a little. A cast takes plan "
    "alone, and the roll gains a little too. A spell or stamina "
    "skill always costs its price: if the player uses one for anything else and nothing could fail, call "
    "cast with purpose other. Set grave only "
    "when a failure could cost what can't be put right: a life, someone's freedom, a home, a bond. "
    "Searching for what somebody hid, following a trail and telling a lie that matters are checks when the "
    "player could fail and that would make the story more interesting. "
    "Asking a question, talking, looking around and walking somewhere safe are never checks: "
    "for those, reply with the single word NONE.]"
)
FIGHT_REFEREE_PROMPT = (
    "[Referee step, no story yet. A fight is on, so unless the player is only talking, call fight_move now. "
    "move is attack (with target, a foe's id from the Due list), guard, flee, study (with target: watch a "
    "creature to learn its ways) or settle (with target: talk it down, calm, trick, bribe or scare it off, "
    "with no skill; with offer when the player offers something real that a scene has shown it wants) or "
    "trick (with trick: an idea with the place, a thing or a skill that wants something "
    "other than a hit; the player sees its card before it rolls); getting a "
    "weapon back in hand is guard with take_up; stat is the stat the action "
    "really uses; skill only if a skill on the sheet applies. Reply with the single word NONE only for "
    "talk that asks nothing of a foe, in which case no exchange happens.]"
)
ON_TOP_PROMPT = (
    "[On top of the move: if the player also uses {skills}, call cast for it first, with purpose use and "
    "target self or the companion, then call fight_move for the move itself. It takes no turn.]"
)
SECOND_MOVE_PROMPT = (
    "[That move leaves the character one more this turn, before any foe strikes. If the player's own words "
    "already say what it is, call fight_move for it now. If they don't, reply with the single word NONE and "
    "never choose for them: tell the move, stop before any foe strikes, and leave the next move to the "
    "player.]"
)
FIRST_BLOW_PROMPT = (
    "[The fight is on: {foes}. The player's own words began it. If they also say what the character does to "
    "a foe (a blow, a shot, a spell), call fight_move for exactly that now, with target the foe they mean "
    "and skill only when the words name one. If they only dared, shoved or threatened, reply with the single "
    "word NONE and never choose for them: tell how it comes to a fight, up to the foes' first move, with "
    "nobody struck yet.]"
)
NOBODY_STRUCK = (
    "[The game has started the fight: {foes}. Tell how it comes to that, up to the foes' first move. Nobody "
    "has been struck yet, so write no {marker}.]"
)
OPEN_CHECK_PROMPT = (
    "[That took no roll, so this turn's check is still open. If the player's own words also try something "
    "whose result is not certain, call request_check or cast for it now, by the same rules as before. If "
    "they don't, reply with the single word NONE, and never choose for them.]"
)
MOVES_NOTE = (  # Each dice line goes where its own move is told (D-237 S4).
    "[The character made {count} moves this turn, one after the other: tell them in that order, in one "
    f"scene. {{rolled}}, so write {CHECK_MARKER} {{times}}.]"
)
FREE_REFEREE_PROMPT = (
    "[Referee step, no story yet. The last scene offered this move with no roll, so nothing rolls: it "
    "happens as offered, and people still answer as they would. If the move strikes or challenges a foe who "
    "would fight, call start_fight. Otherwise, only if the move uses a skill of the "
    "character's, call cast for it now, with purpose use when its own text works with no roll, or else with "
    "purpose other, so that it is paid for; otherwise reply with the single word NONE.]"
)
OPENS_REFEREE_PROMPT = (
    "[Referee step, no story yet. The last scene offered this move as the start of a fight, so nothing rolls "
    "first: call start_fight now with the foes who are there, and in beside each known person who would "
    "fight for the character. The player picks the first move after this "
    "scene, from the fight's menu, so choose none for them.]"
)
DOWNED_NOTE = (
    "[The character is Downed and cannot act; what the player typed is only what they try. The engine has "
    "decided: {summary} Narrate exactly that.]"
)
NARRATE_OUTCOME = (
    "[The engine has decided: {outcomes}. Narrate exactly that result, and do not soften it. "
    f"Put {CHECK_MARKER} on its own line at the exact moment the result happens; the game prints the dice "
    "there. Write the prose now.]"
)
DONE_FIRST = "[Before the check, with no dice, the engine has decided: {summary} Tell that first.]"
NARRATE_DONE = (
    "[The engine has decided, with no dice: {outcomes} Narrate exactly that, and do not soften it. Write the "
    "prose now.]"
)
OUTCOME_MEANINGS = {
    "triumph": "a triumph, better than hoped",
    "success": "a clean success",
    "success_at_cost": "success, but at a real and visible cost",
    "failure": "a failure: the attempt does not work and things get worse. What anybody said before still "
    "holds, so find the reason in this moment",
}
TRIAL_OPENING = (  # Before any prose: who judges, where, and what they ask (MF8.S10, D-233).
    "[The player faces their {name}. Before any prose, call set_trial: who judges it, where, and what "
    "they ask the character to show. Name the one foe who stands ready too, should the player rather "
    "fight: foe has their name, and either person: true or a creature (its sort), never both. Give each "
    "at most twenty-five words, with no digits. Make all of it from the character's own story, so that it"
    " could be nobody else's:\n{material}\n{judges} Nothing rolls this turn.]"
)
JUDGES = (  # Whether of a Trial or of a Crossing (MF8.S10b: narrators named a person, twice).
    "The Witness is a god they serve, crossed or met, a Sovereign, or a rift they know (witness_kind god, "
    "sovereign or rift), never a person: people from their life may look on, or be what is asked about.",
    "People judge a Crossing (witness_kind people), never a god, a Sovereign or a rift.",
)
NARRATE_OPENING = (
    "[The {name} opens. Witness: {witness}. Place: {place}. What is asked: {asks}. Ready to fight: {foe}. "
    "Tell how the character comes there, the Witness, what is asked in the Witness's own way, and in a line "
    "the foe, whom the player may fight instead. Nothing is tried or decided yet.]"
)
NARRATE_FIGHT = (  # The fight way opens (MF8.S10b).
    "[The player takes the {name} as a fight against {foe}. Tell how the two face each other before the "
    "Witness, up to the foe's first move. Nobody has moved yet.]"
)
NARRATE_FIGHT_END = (
    "[The fight ended, and the {name} with it. Let nothing before the "
    f"{CHECK_MARKER} line give the result away, not even that a blow lands. After it, say plainly how the "
    "fight ended and what that does to the character, as the engine told it. Nobody dies of a Trial: the foe "
    "yields, breaks off or is stopped, and a character who fell gets up again. End as any other scene.]"
)
NARRATE_STEP = (  # The player has read none of it yet: the scene comes before the result (D-223).
    "[That was a step of the {name}. Tell the step first, as a scene, and let nothing before the "
    f"{CHECK_MARKER} line give its result away. A success at a cost passes the step: show the price in the "
    "story, with nothing lost on the sheet.{end}]"
)
TRIAL_ENDS = (
    " This step ends it, so say plainly after the line how it ended and what it does to the character. End "
    "as any other scene."
)
TRIAL_APPROACHES = (
    "[The {name} goes on. End the closing thought on two or three approaches the character could take, each "
    "on a different stat{not_again}, each marked <<ODDS n>>. When something of theirs from the due material "
    "would back one, let the approach use it (not used yet: {helps}). Never say or hint which is best, and "
    "name no way back to another thread, whatever the due material says.]"
)
TRIAL_REFEREE_PROMPT = (
    "[Referee step, no story yet. A {name} is on. If the player tries to meet what is asked, call "
    "request_check now with trial: true, difficulty routine, challenge_tier {tier}, stakes, and the stat "
    "the action really uses{not_again}; add skill if one on the sheet applies. Give helped_by when the move "
    "leans on one thing of theirs from the due material, or on a plan they typed (kind plan, name their "
    "exact words). If the move only fits {last}, or if they only ask, look or talk, "
    "reply with the single word NONE.]"
)
TRIAL_FIGHT_SCRIBE_PROMPT = (
    "[Scribe step, no more story. The fight of a {name} is on: nothing pays, rests, travels or starts until "
    "it ends. Record at most a new person or place that will matter later, and weapon_in_hand if the scene "
    "let go of the weapon. Then call suggest_actions with "
    "three or four moves, each one brief plain line of at most twelve words with no digits and a fight "
    "(move, target, stat; skill if one applies). Offer attack, guard and settle, never flee or study. Make "
    "one the best answer to what the foe shows next, one non-violent, and give one a visible cost or risk "
    f"in its cost field. {MOMENT}]"
)
TRIAL_SCRIBE_PROMPT = (
    "[Scribe step, no more story. A {name} is on: nothing pays, rests, travels or starts until it ends. "
    "Record at most a new person, place or hook that will matter later. Then call suggest_actions with the "
    "two or three approaches the scene ends on, in that order. Each is one brief plain line of at most "
    "twelve words with no digits, and has a check with trial: true, a stat of its own{not_again}, difficulty "
    "routine, challenge_tier {tier} and stakes; skill if one applies; and helped_by when one thing of theirs "
    "from the due material backs it. Give none a cost, breaks or leads_to. "
    f"{MOMENT}]"
)
SCRIBE_PROMPT = (
    "[Scribe step, no more story. Record only what this scene really did; most turns need just one or two "
    "calls. grant_xp if a check was passed or survived, if offered, but never for a fight that ended this "
    "turn: its foes already paid their XP. apply_effect if the player was hurt (use a check_id or "
    "hazard:<name>). adjust_standing only if a god or faction that matters saw a deed. remember_deed "
    "when a known person saw, was told of or suffered something the character did that they care about; "
    "never for small talk. register_hook only for a new choice or person who should matter later, with "
    "known for what the character already knows (the player reads it, never the description), "
    "who and wants when someone now waits on the player, and promise when the character gave a known "
    "person their word; resolve_hook once the story has settled a hook, so it stops coming back (with "
    "kept for a promise or a companion's own story, and faded when it ended without the character or only "
    "leads into a new hook; the engine pays XP for ending a long one, so grant none for that). "
    "offer_companion when a known person would now travel with the character: someone Trusted, or Friendly "
    "after a passed check with asks; cares and "
    "cannot_stand come from who they are. offer_beast only when the due material says a beast may bond "
    "and an animal that fits the place has stayed by the character in the scene. offer_housemate only when "
    "the player asked "
    "someone to move into their home and they would. introduce_npc or introduce_location the first "
    "time an invented person or place matters, and reuse the known ones; someone from the story so far who "
    "is not in the known people is introduced when they next appear, with why. advance_time whenever the "
    "scene took real time: minutes for a search, a walk, a long talk or a meal, hours for a job of work, a "
    "journey or a sleep (rest is a night's sleep and ends the next morning, "
    "so add no hours for it; short_rest is about an hour). travel_to when the character arrives at a known "
    "place. train when the "
    "character spends days training a skill; cure_injury when their own healing skill cures an Injury; "
    "sell_shard when they sell a shard at a Tallyhouse; invent_skill only when the story needs a skill "
    "none covers. send_petition if a sworn god asked a small thing (with a template id when the due "
    "material offers some), or with oath_request when the player "
    "asks their god's favour or a Trial; resolve_petition when one was done or refused (a Trial: after its "
    "trial_hook check). test_burden when a scene tested a sworn Oath's Burden: kept or broken (a broken "
    "Burden is a Breach). raise_oath_conflict only when two sworn Oaths' Burdens truly cannot both "
    "be kept here, outside fights: the player then keeps one. engage_clock if a tested deed touched a "
    "global clock's threads; advance_clock "
    "only for a witnessed Standing change this turn with a god or faction the clock turns on, or "
    "beat:<clock> after a bounty tied to it failed. offer_story once somebody has asked the character to "
    "take up the story that may start here, never before, or with leave when the player says they are done "
    "with a story, in a fight too. find_truth in the turn a scene shows the character "
    "one of the truths listed for the story under way, before a step that needs it. "
    "take_bounty when the character takes one from the Tallyhouse board, bounty or job; job_step when "
    "this scene settled a held job's next step with no roll linked to it; record_beat when a "
    "taken bounty is done or failed, when an open step "
    "of the story under way closes (once the player has chosen, not when the scene leans that way), or at a "
    "board when the due material says a held job is proved (the engine pays "
    "both; never pay one yourself, and never call a job done before that). start_fight "
    "when foes attack or the player attacks them (give a foe that is plainly of an element its "
    "affinity; name each creature's sort in creature, or person: true for people; was, with the next "
    "threat down as threat, for a foe that the character's own plan weakened first; for a foe on a "
    "Grudge line that has come, only its grudge number; beside names every known person there who would "
    "fight for the character, and stays_out the friends there who would not), join_fight when such a person "
    "steps into a fight under way, and "
    "end_fight only if the story ends one early (got_away: true if the foe slips off unsettled), never "
    "because the player is winning a foe over: that is the fight move settle, which pays; "
    "the engine sets all fight damage, and searches won fights itself. "
    "grant_loot when a passed check opened a stash (cache:<what>). "
    "At a rift's place, enter_rift to go down; inside, fights use the "
    "floor's foe kinds (kind), foes_per_fight of them, clear_floor once its fight is won, descend from a "
    "clear floor, leave_rift "
    "to climb out, close_core on the deepest floor after its guardian falls and a passed check; nobody "
    "rests inside. adjust_inventory and adjust_currency when items or coin change hands in the story, at "
    "the economy list's prices; invent no item outside the item list. carry_thing when the story hands the "
    "character something else that matters, such as a key or a signed note, and with gone when it leaves "
    "them. weapon_in_hand when the scene lets go of the weapon in hand, or has it back. "
    "Always finish with suggest_actions: "
    "3 to 4 actions that fit this exact moment, one non-violent, one with a cost or risk in its cost "
    "field, no digits. Each label is one brief plain line of at most twelve words. Give an uncertain action "
    "a check (stat, difficulty, challenge_tier, stakes); talking, asking, looking and basic tasks have none. "
    "A blow always has one, and so has an action whose cost names somebody's reach or slippery footing: the "
    "game refuses it without. The one that goes straight at a foe who is there has opens_fight instead. "
    "A line only this character could choose gets a tag naming its Oath, class, profession or people, from "
    "the sheet. "
    "During a fight, give each action a fight (move, target, stat) instead of a check; its non-violent one "
    "is often settle, and one of them is the best answer to what the foes show next, never pointed out as "
    "such. In the turn a fight starts nobody has seen that yet: offer a guard, and an attack that gets past "
    "a guard if the character has one. The game refuses a longer label, a vow in one, a digit in a label "
    "or a cost, and leads_to during a fight. "
    f"{MOMENT}]"
)
VOW_PROMPT = (
    "[The player's move swears something. If it is a goal of the character's own, and not an Oath to a god, "
    "call propose_vow with their exact words. If it would only come with time, call nothing for it.]"
)
# The rules of the steps that are the same every turn, and what a brief says in their place once they were
# read (MF17.S3). The pointers keep what is refused most often.
STEP_RULES = {
    "referee step": (
        REFEREE_PROMPT,
        "[Referee step, no story yet, by its rules in your instructions: request_check or cast if the "
        "player's move is uncertain and matters; else reply with the single word NONE.]",
    ),
    "referee step in a fight": (
        FIGHT_REFEREE_PROMPT,
        "[Referee step, no story yet, by its rules in your instructions: call fight_move now, with move "
        "trick for an idea that wants something other than a hit; reply NONE only for talk "
        "that asks nothing of a foe.]",
    ),
    "scribe step": (
        SCRIBE_PROMPT,
        "[Scribe step, no more story, by its rules in your instructions: record only what this scene "
        "really did, the time it took among it, then suggest_actions with 3 to 4 actions, one non-violent, "
        "one with a cost or risk. No label is longer than twelve words, and no label or cost has a digit. In "
        "a fight each has a fight instead of a check, and one is a trick when a scene has told of something "
        f"to use. {MOMENT}]",
    ),
}
# Before the prose, outside a fight (D-121).
# The longest words a first step adds to the assembled input, as the budget counts them.
STEP_ROOM = max(
    budget.estimate(p)
    for p in (
        REFEREE_PROMPT,
        FIGHT_REFEREE_PROMPT,
        FREE_REFEREE_PROMPT,
        OPENS_REFEREE_PROMPT,
        TRIAL_REFEREE_PROMPT,
    )
)
OPENING_TRIES = 2  # For set_trial; then the engine says who judges.
TRIAL_TOOLS = ("register_hook", "introduce_npc", "introduce_location", "advance_time", "suggest_actions")
REFEREE_TOOLS = ("request_check", "cast", "craft", "gather", "use_rare_skill", "start_fight")
SCRIBE_TOOLS = (
    "grant_xp",
    "apply_effect",
    "adjust_standing",
    "register_hook",
    "resolve_hook",
    "propose_vow",
    "offer_vow_end",
    "introduce_npc",
    "remember_deed",
    "offer_companion",
    "offer_beast",
    "offer_housemate",
    "offer_story",
    "find_truth",
    "hold_end",
    "skip_hours",
    "meet_past_character",
    "introduce_location",
    "set_flag",
    "advance_time",
    "send_petition",
    "resolve_petition",
    "test_burden",
    "raise_oath_conflict",
    "engage_clock",
    "advance_clock",
    "take_bounty",
    "job_step",
    "record_beat",
    "travel_to",
    "train",
    "name_teacher",
    "learn_in_town",
    "cure_injury",
    "sell_shard",
    "buy_shard",
    "invent_skill",
    "grant_loot",
    "enter_rift",
    "descend",
    "clear_floor",
    "leave_rift",
    "close_core",
    "adjust_inventory",
    "adjust_currency",
    "weapon_in_hand",
    "carry_thing",
    "start_fight",
    "join_fight",
    "end_fight",
    "come_to_light",
    "make_deal",
    "ask_truth",
    "record_half_truth",
    "win_the_room",
    "call_contact",
    "send_animal",
    "use_feat",
    "use_rare_skill",
    "suggest_actions",
)
SUGGEST_PROMPT = (
    "[Now call suggest_actions with 3 to 4 next actions for the player, each one brief plain line "
    "of at most twelve words. Include a "
    "non-violent action and one with a visible cost or risk in its cost field. Give an uncertain action a "
    "check (stat, difficulty, challenge_tier, stakes); talking, asking, looking and basic tasks have none. "
    "A line only this character could choose gets a tag naming its Oath, class, profession or people, from "
    "the sheet. "
    "During a fight, give each action a fight (move, target, stat) instead of a check, and make one the "
    "best answer to what the foes show next. Use no digits. "
    f"{MOMENT} Write no more prose.]"
)

LOSING_PROMPT = (  # A fight that goes badly (D-323).
    "[This fight goes badly for the character, and the page says so. One of the actions is a way out of it: "
    "a fight with move {move}{how}. Let the scene show that the way is there.]"
)
_HOW_OUT = {"flee": ", by a way the place really gives", "settle": ", for they can't run now"}

SUMMARY_TOOLS = ("summarize_scene", "summarize_chapter")


def _trial_words(state: GameState, data: GameData | None = None) -> dict[str, Any]:
    """What the Trial's prompts say of where it stands."""
    last = state.trial.last_stat if state.trial is not None else ""
    return {
        "name": trials.name(state),
        "tier": state.tier + 1,
        "not_again": f", never {last} again now" if last else "",
        "last": last or "no stat",
        "foe": trials.foe_of(state).name,
        "helps": ", ".join(h.name for h in trials.unused(state, data)) or "nothing" if data else "",
    }


def trial_notes(sim: Simulation) -> str:
    """What the prose of a turn in a Trial must do, once its roll is made (MF8.S10); empty outside one. A god
    who judges it is named after the brief was written, so how they talk comes here (D-235)."""
    state, notes = sim.state, []
    words = _trial_words(state, sim.rules.data)
    if any(t == "trial_step" for t, _ in sim.events):
        notes.append(NARRATE_STEP.format(**words, end="" if state.in_trial else TRIAL_ENDS))
    if any(t == "trial_resolved" and p.get("fought") for t, p in sim.events):
        notes.append(NARRATE_FIGHT_END.format(**words))
    if state.in_trial_fight:
        if any(t == "trial_fight" for t, _ in sim.events):
            notes.append(NARRATE_FIGHT.format(**words))
        notes.append(f"[{trials.standing(state, sim.rules.data)}]")
    elif state.trial is not None and state.in_trial:
        if any(t == "trial_opened" for t, _ in sim.events):
            run = state.trial
            told = {"witness": run.witness, "place": run.place, "asks": run.asks}
            notes.append(NARRATE_OPENING.format(**words, **told))
            if talk := gods_line((run.witness,)):
                notes.append(talk)
        notes += [f"[{trials.standing(state, sim.rules.data)}]", TRIAL_APPROACHES.format(**words)]
    return "\n".join(notes)


def scene_notes(sim: Simulation) -> str:
    """What the turn's result asks of the prose, once its roll is made: a Trial's, or how a fight went."""
    return "\n".join(filter(None, [trial_notes(sim), outcomes.notes(sim)]))


def trial_opening(sim: Simulation) -> str:
    """The step before the prose in which the narrator says who judges a new Trial."""
    words = _trial_words(sim.state)
    judges = JUDGES[sim.state.unwritten]
    return TRIAL_OPENING.format(**words, judges=judges, material=trials.material(sim.state, sim.rules.data))


def scribe_prompt(
    names: tuple[str, ...],
    owed: Owed | None = None,
    shown_from: int | None = None,
    trial: GameState | None = None,
) -> str:
    """The scribe step's words: the full list when the scribe tools are offered, else only options, and
    the owed summary's instruction with the span's text (M3). `trial` is the state when a Trial is on."""
    full = any(n not in ("suggest_actions", *SUMMARY_TOOLS) for n in names)
    prompt = SCRIBE_PROMPT if full else SUGGEST_PROMPT
    if trial is not None and trial.in_trial:
        prompt = TRIAL_FIGHT_SCRIBE_PROMPT if trial.in_trial_fight else TRIAL_SCRIBE_PROMPT
        prompt = prompt.format(**_trial_words(trial))
    if trial is not None and losing(trial):
        move = ways_out(trial)[0]
        prompt = f"{prompt}\n\n{LOSING_PROMPT.format(move=move, how=_HOW_OUT[move])}"
    if "propose_vow" in names:
        prompt = f"{prompt}\n\n{VOW_PROMPT}"
    if owed is not None and owed.tool in names:
        prompt = f"{owed.step(shown_from)}\n\n{prompt}"
    return prompt


@dataclass
class TurnOutcome:
    narration: str
    is_fallback: bool
    events: list[EventRecord]
    rng_state: dict[str, Any]
    state: GameState
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    log: list[str] = field(default_factory=list)
    preview: dict[str, Any] | None = None  # A Hard check waiting for the player; nothing ran (NAR-08).
    summaries: list[Summary] = field(default_factory=list)  # Stored with the turn (M3).
    # What ran with no roll before the check in `preview`: `take_turn` runs it again first (D-240).
    first: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    backed_off: bool = False  # The player stayed out of a fight: nothing ran (D-323).


_WHOLE_NUMBER = re.compile(r"(?<![\w.])\d+(?![\w.]*[A-Za-z_])")  # Not the digits of an id such as f1 or t2_x.


def numbers_in(value: Any) -> set[int]:
    """Every whole number the engine states in a value, in its lists and its sentences too: an exchange's
    summary ("mends 3 HP") and an Oath gift's text are the engine's numbers as much as a field is."""
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value}
    if isinstance(value, str):
        return {int(n) for n in _WHOLE_NUMBER.findall(value)}
    if isinstance(value, dict):
        return set().union(*(numbers_in(v) for v in value.values())) if value else set()
    if isinstance(value, (list, tuple)):
        return set().union(*(numbers_in(v) for v in value)) if value else set()
    return set()


class BackedOff(Exception):
    """The player was told of a fight they would probably lose, and stays out of it (D-323)."""


class _Turn:
    def __init__(
        self, client: LLMClient, sim: Simulation, max_retries: int, system: list[dict[str, Any]]
    ) -> None:
        self.client = client
        self.sim = sim
        self.max_retries = max_retries
        self.system = system
        self.rejections: Counter[str] = Counter()
        self.allowed: set[int] = set()
        self.tokens = [0, 0, 0]
        self.log: list[str] = []
        self.outcomes: list[str] = []
        self.details: list[str] = []  # What each exchange did, from the engine (D-039).
        self.moves: list[bool] = []  # Each fight move made this turn: whether it rolled dice (D-237 S4).
        self.luck_asked: set[str] = set()  # Checks whose good roll the player was asked about (D-207).
        self.on_top: list[str] = []  # What was used in a fight on top of the turn's move (D-228).
        self.recent: list[str] = []
        self.told: list[str] = []  # The same, with what the player typed now: the names in use (D-240).
        self.locks: dict[str, dict[str, Any]] | None = None  # The turn's stat locks, when previews apply.
        self.preview: dict[str, Any] | None = None
        self.dare: Callable[[GameState, Danger], bool] | None = None  # Asks before a fight they'd lose.
        self.weighed: dict[str, int] = {}  # The chances found this turn (D-323).
        self.picked = False  # While what the player picked or said yes to is rolled.
        self.first: list[tuple[str, dict[str, Any]]] = []  # What ran with no roll, outside a fight (D-240).
        self.undo: tuple[dict[str, Any], str, dict[str, Any]] | None = None  # Before the last call (D-207).
        # The template renders tools before the history, so a changing list empties the model's cache (D-031).
        self.tools = tool_definitions(sim.rules.data)

    def call(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, *, fast: bool = False
    ) -> LLMReply:
        reply = self.client.complete(self.system, messages, tools, fast=fast)
        self.tokens = [
            self.tokens[0] + reply.tokens_in,
            self.tokens[1] + reply.tokens_cached,
            self.tokens[2] + reply.tokens_out,
        ]
        return reply

    def run_tools(self, reply: LLMReply, offered: set[str]) -> list[dict[str, Any]]:
        """Apply each call and build its result. A tool refused on every try is dropped (NAR-06)."""
        results = []
        for call in reply.tool_calls:
            if self.rejections[call.name] > self.max_retries:  # Dropped on an earlier call this turn.
                payload: dict[str, Any] = {
                    "status": "dropped",
                    "reason": "too many rejections; carry on without it",
                }
            else:
                if call.name == "fight_move" and self.moves and not second_move_left(self.sim.state):
                    result = ToolResult(call.name, False, reason="the character has no move left this turn")
                elif call.name in offered:
                    result = self.apply(call.name, call.args)
                else:
                    result = ToolResult(call.name, False, reason=f"{call.name} is not available right now")
                payload = result.payload()
                if result.accepted:
                    self.allowed |= numbers_in(result.data)
                    self.log.append(f"ok {call.name}")
                    self.count_move(call.name, result.data)
                    if "outcome" in result.data:
                        self.outcomes.append(result.data["outcome"])
                        self.details += [result.data["summary"]] if "summary" in result.data else []
                    elif call.name == "cast" and self.sim.state.fight is not None:
                        self.on_top.append(result.data["summary"])  # The turn's own move is still to come.
                    elif call.name in ("use_rare_skill", "fight_move", "cast") and "summary" in result.data:
                        self.details.append(result.data["summary"])  # Nothing rolled, but it is settled.
                elif call.name not in offered:  # Not this step's tool: refused, not counted (D-053).
                    self.log.append(f"rejected {call.name}: {result.reason}")
                else:
                    self.rejections[call.name] += 1
                    self.log.append(f"rejected {call.name}: {result.reason}")
                    if self.rejections[call.name] > self.max_retries:  # First try and every retry failed.
                        self.sim.emit("tool_call_dropped", {"tool": call.name, "args": call.args})
                        self.log.append(f"dropped {call.name}")
                        payload["status"] = "dropped"
            results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(payload)})
        return results

    def count_move(self, name: str, data: dict[str, Any]) -> None:
        if name == "fight_move" and "preview" not in data:
            self.moves.append(data.get("check_id") is not None)

    def roll_chosen(self, messages: list[dict[str, Any]], check: dict[str, Any]) -> bool:
        """Roll the check the player saw on the option they picked (D-036). False if it no longer applies."""
        self.picked = True
        result = self.apply(check_tool(check), check)
        self.picked = False
        if not result.accepted:
            self.log.append(f"rejected chosen check: {result.reason}")
            return False
        self.allowed |= numbers_in(result.data)
        self.outcomes.append(result.data["outcome"])
        self.count_move(check_tool(check), result.data)
        note = NARRATE_OUTCOME.format(outcomes=OUTCOME_MEANINGS[result.data["outcome"]])
        summary = f" {result.data['summary']}" if "summary" in result.data else ""
        messages[-1] = {**messages[-1], "content": f"{messages[-1]['content']}\n\n{note}{summary}"}
        return True

    def offer_reroll(self, messages: list[dict[str, Any]], ask: Callable[[str], bool]) -> None:
        """Fair Wager (D-059): after a failed check and before any prose, the player may roll it again."""
        check_id = rerollable(self.sim)
        left = rerolls_left(self.sim.state, self.sim.rules.data)
        if check_id is None or not ask(
            f"The check failed. Reroll it with your Oath's gift ({left} left today)?"
        ):
            return
        self.replace_result(messages, reroll(self.sim, check_id), "used a reroll")
        self.log.append(f"rerolled {check_id}")

    def replace_result(self, messages: list[dict[str, Any]], data: dict[str, Any], what: str) -> None:
        """Tell the narrator that the check's new result replaces the first."""
        self.allowed |= numbers_in(data)
        self.outcomes[-1] = data["outcome"]
        note = (
            f"[The player {what}, and its result replaces the first: "
            f"{OUTCOME_MEANINGS[data['outcome']]}. Narrate this result only.]"
        ) + (f" {data['summary']}" if "summary" in data else "")
        self.add_note(messages, note)

    def offer_toll(self, messages: list[dict[str, Any]], ask: Callable[[str], bool]) -> None:
        """Pay the Toll (D-197): a check that still failed may be bought with HP before any prose."""
        check_id = tollable(self.sim)
        if check_id is None:
            return
        state, data = self.sim.state, self.sim.rules.data
        held = toll_held(state, data)
        assert held is not None
        name, price, mana = held.label, toll_price(state, held), toll_mana(state, held)
        pays = state.hp > price and ask(f"The check failed. Pay {price} HP with {name} to make it succeed?")
        in_mana = not pays and mana is not None
        if in_mana:
            pays = ask(f"The check failed. Pay {mana} mana with {name} to make it succeed?")
        if not pays:
            return
        what = f"paid with {'mana' if in_mana else 'HP'} to turn the check"
        self.replace_result(messages, toll(self.sim, check_id, in_mana), what)
        self.log.append(f"toll paid for {check_id}")

    def offer_late(self, messages: list[dict[str, Any]], ask: Callable[[str], bool]) -> None:
        """Spend Early, way 2 (D-257): its bonus goes on the roll just seen, before any prose."""
        check_id = can_spend_late(self.sim)
        if check_id is None:
            return
        name = talents.name_of(self.sim.state, self.sim.rules.data, "own_early")
        if not ask(f"Spend {name} on this roll for a better result? Your next fight starts with 1 less."):
            return
        self.replace_result(messages, spend_late(self.sim, check_id), f"used {name}")
        self.log.append(f"spent early on {check_id}")

    def apply(self, name: str, args: dict[str, Any]) -> ToolResult:
        """Apply a call. With Saved Luck, remember the turn as it stood before it (D-207)."""
        if name == "fight_move" and args.get("move") == fight_tricks.MOVE and not self.picked:
            try:  # Only a pick, or the player's go, rolls one; here it can only be refused.
                offer_trick(self.sim, {}, args, first=not self.moves)
            except Rejected as exc:
                return ToolResult(name, False, reason=str(exc))
        self.warn(name, args)
        keeps = one(self.sim.state, self.sim.rules.data, "saved_luck") is not None
        mark = self.sim.mark() if keeps else None
        result = apply_tool(self.sim, name, args)
        if mark is not None and result.accepted:
            self.undo = (mark, name, args)
        return result

    def warn(self, name: str, args: dict[str, Any]) -> None:
        """Ask before a call leads into a fight the character would probably lose (D-323). Foes that come
        unasked leave no choice, so that is only noted for the Ledger."""
        found = ahead(self.sim, name, args, self.weighed) if self.dare is not None else None
        if found is None:
            return
        sprung = name == "start_fight" and args.get("sprung") is True
        assert self.dare is not None
        if not sprung and not self.dare(self.sim.state, found):
            raise BackedOff
        tell_danger(self.sim, found, **({"sprung": True} if sprung else {}))
        self.log.append(f"told of danger: {found.chance} in 100")

    def offer_luck(self, messages: list[dict[str, Any]], ask: Callable[[str], bool]) -> None:
        """Saved Luck (D-207): a good roll may be put away before any prose. The call is made again from
        where it stood, so all that follows from the check follows from its failure."""
        check_id = keepable(self.sim)
        if check_id is None or self.undo is None or check_id in self.luck_asked:
            return
        self.luck_asked.add(check_id)
        name = talents.name_of(self.sim.state, self.sim.rules.data, "saved_luck")
        if not ask(f"A good roll. Put it away with {name}, so that this check fails?"):
            return
        mark, tool, args = self.undo
        self.sim.rewind(mark)
        self.sim.put_away = {check_id}
        self.replace_result(messages, apply_tool(self.sim, tool, args).data, f"put the roll away with {name}")
        self.log.append(f"put away {check_id}")

    def offer_way(self, messages: list[dict[str, Any]], ask: Callable[[str], bool]) -> None:
        """Always Another Way (D-207): a failed check to get past something is got past after all."""
        check_id = passable(self.sim)
        if check_id is None:
            return
        name = talents.name_of(self.sim.state, self.sim.rules.data, "another_way")
        if not ask(f"The check failed. If it was to get past something, find another way with {name}?"):
            return
        data = take_way(self.sim, check_id)
        self.replace_result(messages, {**data, "summary": data["way"]}, "found another way")
        self.log.append(f"another way for {check_id}")

    def add_note(self, messages: list[dict[str, Any]], note: str) -> None:
        content = messages[-1]["content"]
        if isinstance(content, str):
            messages[-1] = {**messages[-1], "content": f"{content}\n\n{note}"}
        else:
            messages[-1] = {**messages[-1], "content": [*content, {"type": "text", "text": note}]}

    def open_trial(self, messages: list[dict[str, Any]]) -> None:
        """Ask who judges a new Trial, before any prose; refused on every try, the engine says it (NAR-07)."""
        asked = [
            *messages[:-1],
            {**messages[-1], "content": f"{messages[-1]['content']}\n\n{trial_opening(self.sim)}"},
        ]
        for _ in range(OPENING_TRIES):
            reply = self.call(asked, self.tools, fast=True)
            if not reply.tool_calls:
                break
            results = self.run_tools(reply, {"set_trial"})
            if not self.sim.trial_opens:
                return
            asked += [{"role": "assistant", "content": reply.blocks()}, {"role": "user", "content": results}]
        self.log.append("the engine opened the Trial")
        apply_tool(self.sim, "set_trial", trials.filled(self.sim.state, self.sim.rules.data))

    def downed(self, messages: list[dict[str, Any]]) -> None:
        """A hostile exchange runs whatever the player typed, since the Downed cannot act (D-039)."""
        data = downed_exchange(self.sim)
        self.allowed |= numbers_in(data)
        note = DOWNED_NOTE.format(summary=data["summary"])
        messages[-1] = {**messages[-1], "content": f"{messages[-1]['content']}\n\n{note}"}

    def referee(self, messages: list[dict[str, Any]]) -> None:
        """Roll before any prose exists, so the story has to follow the dice (ENG-02, ENG-04)."""
        prompt = referee_prompt(self.sim.state, self.sim.said)
        trial = [
            *messages[:-1],
            {"role": "user", "content": f"{messages[-1]['content']}\n\n{prompt}"},
        ]
        for _ in range(self.max_retries + 1):
            reply = self.call(trial, self.tools, fast=True)
            if not reply.tool_calls:
                break
            step = self.run_step(reply)
            if step is None:
                return  # A Hard check waits for the player before anything rolls (NAR-08).
            reply, results = step
            if began(self.sim):
                self.first_blow(messages, reply, results)
                return
            trial += [{"role": "assistant", "content": reply.blocks()}, {"role": "user", "content": results}]
            if self.outcomes or self.details:
                self.tell(messages, reply, results)
                return
        if self.on_top:  # Used, and no move followed it (D-228).
            told = NARRATE_DONE.format(outcomes=" ".join(self.on_top))
            messages[-1] = {**messages[-1], "content": f"{messages[-1]['content']}\n\n{told}"}

    def first_blow(
        self, messages: list[dict[str, Any]], reply: LLMReply, results: list[dict[str, Any]]
    ) -> None:
        """The player's words began a fight: a blow in the same words is made now, not a turn later."""
        messages += [
            {"role": "assistant", "content": reply.blocks()},
            {"role": "user", "content": results},
        ]
        asked = messages[:]
        self.add_note(asked, referee_prompt(self.sim.state, self.sim.said, opened=True))
        picked = offers.opens(self.sim.state, self.sim.said)  # No blow is in those words (D-312).
        for _ in range(0 if picked else self.max_retries + 1):
            reply = self.call(asked, self.tools, fast=True)
            if not reply.tool_calls:
                break
            step = self.run_step(reply)
            if step is None:
                return  # A trick, or a spell the foe would waste, waits for the player's go.
            if self.moves:
                self.tell(messages, *step)
                return
            ran, results = step
            asked += [{"role": "assistant", "content": ran.blocks()}, {"role": "user", "content": results}]
        self.add_note(messages, NOBODY_STRUCK.format(foes=foe_names(self.sim.state), marker=CHECK_MARKER))

    def run_step(self, reply: LLMReply) -> tuple[LLMReply, list[dict[str, Any]]] | None:
        """Run a referee reply, and return it as it ran with its results. Outside a fight, what never rolls
        runs first, and a check beside it is judged by what that left (D-240). None if a check must wait."""
        offered = set(turn_tools(self.sim.state, self.sim.said))
        if self.sim.state.fight is not None and (self.trick_waits(reply) or self.wasted_waits(reply)):
            return None
        if self.locks is None or self.sim.state.fight is not None:
            return reply, self.run_tools(reply, offered)
        free = [c for c in reply.tool_calls if self.no_roll(c)]
        results = []
        for call in free:
            had = len(self.details)
            results += self.run_tools(replace(reply, tool_calls=(call,)), offered)
            if len(self.details) > had or (call.name == "start_fight" and began(self.sim)):
                self.first.append((call.name, call.args))
        if began(self.sim):  # A check beside it is refused: in a fight, a move is a fight_move.
            rest = replace(reply, tool_calls=tuple(c for c in reply.tool_calls if c not in free))
            return replace(reply, tool_calls=(*free, *rest.tool_calls)), results + self.run_tools(
                rest, offered
            )
        gated = self.gate(replace(reply, tool_calls=tuple(c for c in reply.tool_calls if c not in free)))
        if gated is None:
            return None
        ran = replace(reply, tool_calls=(*free, *gated.tool_calls))
        return ran, results + self.run_tools(gated, offered)

    def trick_waits(self, reply: LLMReply) -> bool:
        """Whether the reply has a trick the player typed: its card waits for their go (D-254). A refused one
        is left to `apply`, which refuses it in the same words and counts it."""
        call = next((c for c in reply.tool_calls if is_trick(c)), None)
        if call is None:
            return False
        locks = self.locks if self.locks is not None else {}
        try:
            self.preview = offer_trick(self.sim, locks, call.args, first=not self.moves)
        except Rejected:
            return False
        return True

    def wasted_waits(self, reply: LLMReply) -> bool:
        """Whether the reply pays for a spell that a blocking foe would waste: the player is asked first
        (MF11.S5b)."""
        call = next((c for c in reply.tool_calls if c.name == "fight_move"), None)
        found = wasted.waits(self.sim, call.args, first=not self.moves) if call is not None else None
        if found is not None:
            self.preview = found
        return found is not None

    def no_roll(self, call: ToolCall) -> bool:
        cast = call.name == "cast" and never_rolls(self.sim.rules.data, call.args)
        return cast or call.name in ("use_rare_skill", "start_fight")

    def open_check(self, messages: list[dict[str, Any]]) -> None:
        """A skill held or used with no roll leaves the turn's check open: ask whether the player's words name
        one (D-240). A move offered with no roll has none."""
        state = self.sim.state
        if self.preview is not None or self.outcomes or not self.details or state.fight is not None:
            return
        if offers.picked(state, self.sim.said):
            return
        asked = messages[:]
        self.add_note(asked, OPEN_CHECK_PROMPT)
        for _ in range(self.max_retries + 1):
            reply = self.call(asked, self.tools, fast=True)
            if not reply.tool_calls:
                return
            had = len(self.details)
            step = self.run_step(reply)
            if step is None:
                return
            if began(self.sim):
                self.first_blow(messages, *step)
                return
            if self.outcomes or len(self.details) > had:
                self.tell(messages, *step)
                return
            ran, results = step
            asked += [{"role": "assistant", "content": ran.blocks()}, {"role": "user", "content": results}]

    def run_first(self, messages: list[dict[str, Any]], first: Sequence[tuple[str, dict[str, Any]]]) -> None:
        """Run again what ran with no roll before the check the player has now said yes to (D-240)."""
        for name, args in first:
            result = self.apply(name, args)
            if not result.accepted:
                self.log.append(f"rejected {name}: {result.reason}")
                continue
            self.allowed |= numbers_in(result.data)
            self.log.append(f"ok {name}")
            began_so = f"the fight is on: {foe_names(self.sim.state)}."
            self.add_note(messages, DONE_FIRST.format(summary=result.data.get("summary", began_so)))

    def tell(self, messages: list[dict[str, Any]], reply: LLMReply, results: list[dict[str, Any]]) -> None:
        """Keep the call that settled something, and what the engine decided so far, for the prose."""
        note = ", then ".join(OUTCOME_MEANINGS[o] for o in self.outcomes)
        note = " ".join(w for w in [note, *self.on_top, *self.details] if w)
        told = (NARRATE_OUTCOME if self.outcomes else NARRATE_DONE).format(outcomes=note)
        told = "\n\n".join(filter(None, [told, moves_note(self.moves)]))
        messages += [
            {"role": "assistant", "content": reply.blocks()},
            {"role": "user", "content": [*results, {"type": "text", "text": told}]},
        ]

    def more_moves(self, messages: list[dict[str, Any]], ask: Callable[[str], bool] | None) -> None:
        """The second move a skill gave, in the same turn, when the player's words name it (D-237 S4)."""
        while self.moves and second_move_left(self.sim.state):
            if ask is not None:
                self.offer_luck(messages, ask)
            if not self.move_again(messages):
                return

    def move_again(self, messages: list[dict[str, Any]]) -> bool:
        asked = messages[:]
        self.add_note(asked, SECOND_MOVE_PROMPT)
        for _ in range(self.max_retries + 1):
            reply = self.call(asked, self.tools, fast=True)
            if not reply.tool_calls:
                return False
            made = len(self.moves)
            results = self.run_tools(reply, {"fight_move"})
            if len(self.moves) > made:
                self.tell(messages, reply, results)
                return True
            asked += [{"role": "assistant", "content": reply.blocks()}, {"role": "user", "content": results}]
        return False

    def scene(self) -> str:
        """The scene the player has just read, which shows why a thing is hard, or doesn't (D-259)."""
        return self.sim.told[-1] if self.sim.told else ""

    def gate(self, reply: LLMReply) -> LLMReply | None:
        """Lock each proposed check to its stat's first terms; stop at one that needs a preview (D-050)."""
        assert self.locks is not None
        trial = dict(self.locks)  # Kept only if nothing stops, so an unrolled check fixes no stat.
        calls = []
        for call in reply.tool_calls:
            if call.name in ("request_check", "cast"):
                try:  # A refused check fixes nothing; `run_tools` rejects and counts it.
                    check_preview(self.sim.state, self.sim.rules.data, call.args)
                    used = used_already(self.sim.events)
                    check_said(self.sim.state, self.sim.rules.data, self.sim.said, call.args, used)
                except (Rejected, ValueError, KeyError, TypeError):
                    calls.append(call)
                    continue
                state, data, said = self.sim.state, self.sim.rules.data, self.sim.said
                locked = fix_terms(state, data, trial, call.args, said)
                if ask_first(state, data, locked, said, self.scene()) is not None:
                    kept = fix_terms(state, data, self.locks, call.args, said)  # Only its stat is fixed.
                    self.preview = ask_first(state, data, kept, said, self.scene()) or kept
                    if self.preview.get("weave"):  # The player's yes to it is what confirms a weave.
                        self.preview = {**self.preview, "confirmed": True}
                    return None
                call = replace(call, args=locked)
            calls.append(call)
        self.locks.update(trial)
        return replace(reply, tool_calls=tuple(calls))

    def narrate(self, messages: list[dict[str, Any]]) -> str | None:
        """Prose with no tools, checked before anyone sees it. None means use the fallback text (NAR-07)."""
        for _ in range(self.max_retries + 1):
            reply = self.call(messages, self.tools)
            text = strip_action_list(reply.text).strip()
            bare = ODDS_MARKER.sub("", text)  # The engine fills the markers in; they are not its numbers.
            problems = ["the reply is empty"] if not text else prose_problems(bare, self.allowed)
            if reply.tool_calls:
                problems.append("this step is prose only, with no tool calls")
            problems += first_names.doubled(self.sim.state, self.sim.rules.data, bare, self.told)
            if repeats_earlier_turn(bare, self.recent):
                problems.append(
                    "it repeats earlier narration; answer what the player just did with new events"
                )
            if not problems:
                return text
            self.rejections["prose"] += 1
            self.log.append("rejected prose: " + "; ".join(problems))
            messages += [
                {"role": "assistant", "content": [{"type": "text", "text": text or "(no reply)"}]},
                {
                    "role": "user",
                    "content": "[That narration was not shown, because "
                    + "; ".join(problems)
                    + ". Write the whole narration again without that.]",
                },
            ]
        return None

    def scribe(
        self,
        messages: list[dict[str, Any]],
        narration: str,
        names: tuple[str, ...],
        rounds: int,
        prompt: str | None = None,
    ) -> None:
        """Record consequences after the prose. An outage leaves accepted events for the fallback (D-294)."""
        self.sim.prose = narration
        messages += [
            {"role": "assistant", "content": [{"type": "text", "text": narration}]},
            {"role": "user", "content": prompt or scribe_prompt(names)},
        ]
        for _ in range(rounds):
            reply = self.call(messages, self.tools, fast=True)
            if not reply.tool_calls:
                break
            messages += [
                {"role": "assistant", "content": reply.blocks()},
                {"role": "user", "content": self.run_tools(reply, set(names))},
            ]
            if self.sim.suggested:  # Memory adds no model call (D-086): an unwritten summary waits a turn.
                return
        if not self.sim.suggested and any(n != "suggest_actions" for n in names):
            again = scribe_prompt(("suggest_actions",), trial=self.sim.state)
            messages.append({"role": "user", "content": again})
            reply = self.call(messages, self.tools, fast=True)
            self.run_tools(reply, {"suggest_actions", "weapon_in_hand"} & {*names, "suggest_actions"})


def is_trick(call: ToolCall) -> bool:
    return call.name == "fight_move" and call.args.get("move") == fight_tricks.MOVE


def moves_note(rolled: list[bool]) -> str:
    """Which of the turn's moves rolled dice; empty for a turn of one move that rolled, or of none."""
    if rolled in ([], [True]):
        return ""
    if len(rolled) == 1:
        return f"[No dice were rolled for that move, so write no {CHECK_MARKER}.]"
    dice = [str(n) for n, r in enumerate(rolled, 1) if r]
    said = f"Dice were rolled for move {' and move '.join(dice)} only" if dice else "No dice were rolled"
    if len(dice) == len(rolled):
        said = "Dice were rolled for each"
    times = {0: "nowhere", 1: "once, for that move"}.get(len(dice), f"{len(dice)} times, once for each roll")
    return MOVES_NOTE.format(count=len(rolled), rolled=said, times=times)


def second_move_left(state: GameState) -> bool:
    """Whether the player may still move this turn after a move: a second one is left, and the character can
    make it with nothing to answer first (D-237 S4)."""
    return rare_field.move_left(state) and not state.downed and answers.asked(state) is None


def foe_names(state: GameState) -> str:
    return ", ".join(f"{f.id} {f.name}" for f in state.fight.standing) if state.fight is not None else ""


def began(sim: Simulation) -> bool:
    """Whether the player's own words started the fight that is on, this turn and before the prose."""
    return sim.state.fight is not None and any(t == "fight_started" for t, _ in sim.events)


def referee_prompt(state: GameState, player_input: str, *, moved: bool = False, opened: bool = False) -> str:
    """The referee step's words for this move: a fight's, one offered with no roll (MF8.S4), or any other.
    `moved`: the turn's first move is made and leaves a second. `opened`: the fight began with this move, so
    a blow in the player's words lands in the same turn (MF11.S5d)."""
    if moved:
        return SECOND_MOVE_PROMPT
    if offers.opens(state, player_input) and state.fight is None:
        return OPENS_REFEREE_PROMPT
    if opened:
        return FIRST_BLOW_PROMPT.format(foes=foe_names(state))
    if state.fight is not None:
        extra = own.on_top(state)
        return " ".join(
            [FIGHT_REFEREE_PROMPT, *([ON_TOP_PROMPT.format(skills=" or ".join(extra))] if extra else [])]
        )
    if state.in_trial:
        return TRIAL_REFEREE_PROMPT.format(**_trial_words(state))
    return FREE_REFEREE_PROMPT if offers.picked(state, player_input) else REFEREE_PROMPT


def turn_tools(
    state: GameState,
    player_input: str,
    *,
    rolled: bool = False,
    narrated: bool = False,
    checked: bool = False,
    owed: Owed | None = None,
) -> tuple[str, ...]:
    """The tools a turn may use now: the one rule behind the API loop and `pantheon session` (D-031).

    Before the prose, only the referee's `request_check`, `cast`, `craft` or `gather`, `start_fight` when the
    player's move is what begins one (MF11.S5d), or `fight_move` in a fight (D-039), with
    `cast` beside it for a skill used on top of the move (D-228), and `fight_move` again after a move that
    leaves a second one (D-237 S4);
    nothing while Downed in a fight, since the foes' exchange runs by itself. Until the player answers an old
    save's Dual Offer the scene is only talk, so there is nothing to roll; bracketed text is the game
    speaking. After the prose, the scribe's tools. XP rewards a tested deed, so a turn with no check cannot
    grant it. A summary the save owes (M3) is offered in the scribe step.
    """
    if not narrated:
        talk = player_input.startswith("[")
        if not state.offer_resolved or talk or (state.fight is not None and state.downed):
            return ()
        if rolled:
            return ("fight_move",) if second_move_left(state) else ()
        if state.in_trial and state.fight is None:  # Only a step of it can roll (MF8.S10).
            return ("request_check",)
        if offers.opens(state, player_input):  # The fight starts, and the first move is the next turn's.
            return ("start_fight",) if state.fight is None else ()
        if state.fight is not None:
            return ("fight_move", "cast") if own.on_top(state) else ("fight_move",)
        tools: tuple[str, ...] = REFEREE_TOOLS
        if offers.picked(state, player_input):  # Offered with no roll, so only what never rolls (MF8.S4).
            tools = ("cast", "use_rare_skill", "start_fight")
        return tuple(n for n in tools if n != "use_rare_skill" or state.rare_known)
    if state.in_trial:
        open_now = (*TRIAL_TOOLS, "weapon_in_hand") if state.in_trial_fight else TRIAL_TOOLS
        return (*open_now, owed.tool) if owed is not None else open_now
    names: tuple[str, ...] = SCRIBE_TOOLS if state.offer_resolved else ("suggest_actions",)
    if not state.rare_known or state.fight is not None:  # Only for someone who has one (D-208).
        names = tuple(n for n in names if n != "use_rare_skill")
    if not affinity.on(state) or state.fight is not None:  # A town's teachers (D-214).
        names = tuple(n for n in names if n != "learn_in_town")
    names = names if checked else tuple(n for n in names if n != "grant_xp")
    if not vows.typed(player_input):  # Only a turn in which the player swore something can weigh a vow.
        names = tuple(n for n in names if n != "propose_vow")
    if not vows.could_end(state):  # Only while the deed of an open vow may still come early (MF2.S3).
        names = tuple(n for n in names if n != "offer_vow_end")
    if not past.waiting(
        state
    ):  # Offered only while someone from an earlier game is still to be met (MF.S11).
        names = tuple(n for n in names if n != "meet_past_character")
    told = state.story is not None or state.story_apart is not None
    if not told and state.story_near is None:  # Only while a written story may be asked (D-236).
        names = tuple(n for n in names if n != "offer_story")
    if not told:
        names = tuple(n for n in names if n != "find_truth")
    if state.fight is not None or not any(jobs.steps_left(j) for j in state.jobs):  # D-266.
        names = tuple(n for n in names if n != "job_step")
    if not story_loop.may_skip(state):  # Only where a story's hours can be skipped (D-264).
        names = tuple(n for n in names if n != "skip_hours")
    if state.fight is None:  # Somebody steps into a fight under way (MF22.S14).
        names = tuple(n for n in names if n != "join_fight")
    if not stories.may_hold(state):  # Only while the scene tells how a story ended (MF11.S5d).
        names = tuple(n for n in names if n != "hold_end")
    names = tuple(
        n
        for n in names
        if n not in legend_people.shut_tools(state)
        and not (n == "come_to_light" and rare_story.light_shut(state))
    )  # Each a Talent's own (D-207).
    return (*names, owed.tool) if owed is not None else names


def _give_up(state: GameState, rules: Rules, ask: Callable[[str], bool], skills: list[str]) -> str | None:
    """A Skill for a Life (D-207): the skill the player forgets for good to stay up, or None to go down."""
    name = talents.name_of(state, rules.data, "skill_for_life")
    if not ask(f"This blow brings the character down. Forget a skill for good with {name} to stay up?"):
        return None
    rows = {s: skill_data(state, rules.data, s) for s in skills}
    return next((s for s, row in rows.items() if row is not None and ask(f"Forget {row.name}?")), None)


def take_turn(
    client: LLMClient,
    world: World,
    rules: Rules,
    state: GameState,
    rng_state: dict[str, Any],
    recent: list[tuple[str, str]],
    player_input: str,
    turn: int,
    *,
    max_rounds: int = 3,
    max_retries: int = 2,
    violence: str = "moderate",
    chosen_check: dict[str, Any] | None = None,
    seed: int | None = None,
    locks: dict[str, dict[str, Any]] | None = None,
    previewed: bool = False,
    first: Sequence[tuple[str, dict[str, Any]]] = (),
    reroll_ask: Callable[[str], bool] | None = None,
    breaks: str | None = None,
    owed: Owed | None = None,
    memory: Memory | None = None,
    max_input: int = budget.MAX_INPUT,
    trial: Literal["", "open", "fight"] = "",
    told: Sequence[str] = (),
    dare: Callable[[GameState, Danger], bool] | None = None,
) -> TurnOutcome:
    """Play one turn without touching storage. The caller commits the outcome atomically (OPS-03).

    With `locks` (the turn's stat locks, owned by the caller), a Hard or harder check the referee asks for
    stops the turn before it rolls and comes back as `preview` (D-050, D-051). The caller shows it and, on
    the player's yes, plays the turn again with it as `chosen_check` and `previewed`, so no referee runs.
    What the turn used with no roll before that check comes back as `first`, and is given back the same way;
    the outcome's `state` has it done, for the odds (D-240).
    With `reroll_ask`, a failed check the player can reroll (Fair Wager, D-059) asks before the prose.
    With `breaks`, the player picked an action that breaks that Oath after seeing its price: the Breach is
    recorded first, whatever the action then rolls (Oath S5).
    With `owed` (`memory.scenes.owed`), the scribe step also asks for that summary; refused three times, the
    engine's template is kept instead (M3, D-086). `memory` is layers 4 and 5 (`pantheon.memory.layers`);
    with `recent` it is trimmed to `max_input` estimated tokens before the first call, and a turn still over
    is sent anyway and logs `over_budget` (S3).
    With `trial` the turn opens the Trial or Crossing that is due, or one the player left (MF8.S10): the
    narrator says who judges it before any prose, and nothing rolls. With "fight" the player takes the fight
    way of the one that is on, and nothing rolls either (MF8.S10b).
    `told` is every scene that a trick
    in a fight may quote (D-254). `dare` shows the player a fight they would probably lose before a call leads
    into it, and says whether they go in; if not, the turn comes back `backed_off`, with nothing run (D-323).
    """
    rng = RngStreams.from_state(rng_state, seed)
    sim = Simulation(state, rng, rules, turn)
    sim.said, sim.told = player_input, [*told]
    legend_back.begin(sim)
    wayback.begin(sim)
    pace.begin(sim)
    day_away.begin(sim)
    stories.begin(sim)
    fight_tricks.note_told(sim)
    if reroll_ask is not None:
        sim.forget = partial(_give_up, state, rules, reroll_ask)
    scenes = [told for said, told in recent if not said.startswith(legend_back.MARK)]
    cap = max_input - STEP_ROOM  # The step's words are added after the trim, and are input too (MEM-04).
    fitted = budget.fit(
        recent,
        memory or Memory(),
        latest_rest(state, world, player_input, violence, recent, turn=turn, scenes=scenes),
        cap,
    )
    recent = fitted.recent
    system, messages = assemble(
        state,
        world,
        recent,
        player_input,
        violence,
        memory=fitted.memory,
        turn=turn,
        scenes=scenes,
    )
    run = _Turn(client, sim, max_retries, system)
    run.log += fitted.trimmed
    if fitted.over:
        run.log.append(f"over_budget: input estimate {fitted.estimate} tokens, cap {cap}")
    run.recent = [narration for _, narration in recent]
    run.told = [player_input, *run.recent]
    run.locks, run.dare = locks, dare
    run.allowed = numbers_in(state_view(state, world.data))  # Prose may quote the engine's own sheet (D-033).
    sim.summary_due = owed.due(run.allowed) if owed is not None else None
    narration: str | None = None
    if breaks is not None:
        apply_breaking_choice(sim, breaks)
    if trial:
        (trials.fight if trial == "fight" else trials.begin)(sim)
    try:
        rolled = False
        if sim.trial_opens:
            run.open_trial(messages)
        if state.fight is not None and state.downed:
            run.downed(messages)
            rolled = True
        elif chosen_check is not None:
            run.run_first(messages, first)
            rolled = run.roll_chosen(messages, chosen_check) or previewed  # Nothing unseen rolls (NAR-08).
        if turn_tools(state, player_input, rolled=rolled):
            run.referee(messages)
            run.open_check(messages)
        if run.preview is None:
            run.more_moves(messages, reroll_ask)
        if run.preview is not None:
            tokens_in, tokens_cached, tokens_out = run.tokens
            return TurnOutcome(
                "",
                False,
                [],
                rng_state,
                sim.state if run.first else state,
                tokens_in,
                tokens_cached,
                tokens_out,
                run.log,
                run.preview,
                first=run.first,
            )
        if reroll_ask is not None:
            run.offer_reroll(messages, reroll_ask)
            run.offer_late(messages, reroll_ask)
            run.offer_toll(messages, reroll_ask)
            run.offer_way(messages, reroll_ask)
            run.offer_luck(messages, reroll_ask)
        if notes := scene_notes(sim):
            run.add_note(messages, notes)
        if longer := lengths.outcome_note(state, sim.state, (t for t, _ in sim.events), turn):
            run.add_note(messages, longer)
        narration = run.narrate(messages)
        if narration is not None:
            narration = place_notices(narration, sim.events)
            sim.told.append(narration)
            now = sim.state if trial or state.in_trial else state  # A Trial opens and ends within a turn.
            names = turn_tools(now, player_input, narrated=True, checked=bool(sim.checks), owed=owed)
            if any(type_ == "reckoning" for type_, _ in sim.events):  # The dead earn nothing for dying.
                names = ("suggest_actions",)
            if not sim.state.dead:
                answers = foe_moves.words(state, sim.rules.data)
                prompt = "\n\n".join(
                    filter(None, [answers, scribe_prompt(names, owed, turn - len(recent), sim.state)])
                )
                run.scribe(messages, narration, names, max_rounds, prompt)
    except BackedOff:
        tokens_in, tokens_cached, tokens_out = run.tokens
        return TurnOutcome(
            "", False, [], rng_state, state, tokens_in, tokens_cached, tokens_out, run.log, backed_off=True
        )
    except LLMUnavailable as exc:
        run.log.append(f"model unavailable: {exc}")
        if narration is not None:  # It may tell of things that no call recorded (D-294).
            sim.told.pop()
            narration = None
            run.log.append("the scribe step was cut off: the scene is withheld, what it recorded stands")
    if sim.trial_opens:  # Nobody could say who judges it, so the engine does (NAR-07).
        apply_tool(sim, "set_trial", trials.filled(sim.state, sim.rules.data))
    if owed is not None and not sim.summaries and run.rejections[owed.tool] > max_retries:
        sim.summaries.append({"level": owed.level, "text": owed.template})  # Refused three times (GAME-03).
        run.log.append(f"stored the template {owed.level} summary")
    if narration is not None and not sim.suggested:
        sim.emit("actions_suggested", {"actions": []})  # Old actions would no longer fit this scene.
    engine_wrote = narration is None
    if engine_wrote:
        sim.story_told = None  # The engine's own scene tells no story's end (MF11.S5a).
    if engine_wrote or not sim.suggested:
        wayback.ensure(sim)  # An engine-written turn still offers the way back (M4.S3, D-145).
        trial_fight.ensure(sim)
        if trials.ensure(sim):  # And a Trial its approaches, each marked (MF8.S10).
            prose = strip_markers(narration) if narration is not None else fallback.render(sim)
            narration = f"{prose}\n\n{trials.offer_lines(sim.state)}"
    if narration is not None:
        assert world.data is not None
        narration, shown, missing = stamp_odds(narration, sim.state, world.data)  # D-050, D-259.
        if shown:
            sim.emit("odds_shown", shown_event(sim.state, world.data, shown, narration))
        run.log += [f"removed <<ODDS {n}>>: no such suggested action" for n in missing]
    if run.rejections:  # What was refused before the turn went through (OPS-06, D-169).
        sim.emit("refusals_counted", {"counts": dict(run.rejections)})
    settle_turn(sim, "" if engine_wrote else narration or "")
    return TurnOutcome(
        narration=narration if narration is not None else fallback.render(sim),
        is_fallback=engine_wrote,
        events=sim.events,
        rng_state=rng.state(),
        state=sim.state,
        tokens_in=run.tokens[0],
        tokens_cached=run.tokens[1],
        tokens_out=run.tokens[2],
        log=run.log,
        summaries=[owed.summary(s["text"]) for s in sim.summaries] if owed is not None else [],
    )


def settle_turn(sim: Simulation, narration: str) -> None:
    """What ends every turn, in order, for the API loop and the session alike (D-274). `narration` is what the
    narrator wrote, "" for a turn in the engine's words."""
    wayback.settle(sim)  # A thread left alone on three menus rests (D-225).
    beasts.settle(sim)  # An old offer of a beast lapses (MF.S6c).
    rare_story.settle(sim)  # A shadow back from its errand, a kin who turned away (D-208).
    legend_people.settle(sim)  # A question asked back, or a deal with someone gone (D-207).
    companion.settle(sim)  # A search, a warning or a parting (MF.S6).
    vows.settle(sim)  # Rolls made for a vow, once no reroll can change them (MF.S9).
    stories.settle(sim)  # A written story starts, moves on, ends or asks (MF11.S2).
    threads.settle(sim)  # XP for a thread the character ended, if nothing else paid (MF8.S7).
    home.settle(sim)  # An old offer to move in, or a housemate moving out (MF.S8).
    past.settle(sim)  # Word of a past character (MF.S11).
    quiet.settle(sim)  # Whether choices wait for the next scene (D-266).
    rare_finds.settle(sim)  # A deed or a hunt that earns a rarer ability (MF4.S5, D-208).
    tasks.settle(sim)  # The Ledger's small tasks, from what the turn recorded (D-256).
    titles.settle(sim)  # A hidden feat earns its title (MF.S1).
    clever_moves.settle(sim)  # A clever move noted for the first time (D-265).
    weapon_history.settle(sim)  # An elite among the best a weapon brought down (D-265).
    day_away.settle(sim)  # What ran out while time passed (D-321).
    told_time.settle(sim, narration)  # The last hour the story named (D-266).
    pointers.settle(sim, narration)  # Unused gear, a town's teachers (D-266).
    pace.settle(sim, narration)  # Dice, clock and gains that the next brief reminds of (MF21.S5).
    mark_due(sim)  # Hooks whose `due` this turn made true (M4.S1).
    release(sim)  # The turn's last event: a gate its events opened (M3 S4).
