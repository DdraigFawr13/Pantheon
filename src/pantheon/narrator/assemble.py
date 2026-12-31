"""Build the prompt in fixed layers (NAR-01). Memory rides in the latest message (M3, D-086).

Public lore only (NAR-02). Lore beyond the canon core is retrieved per turn (`pantheon.memory`, slice S2).
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pantheon.engine import (
    adapted_talents,
    affinity,
    ally_parts,
    beasts,
    bestiary,
    casting,
    comeback,
    companion,
    effects,
    equipment,
    fight_tricks,
    first_names,
    gear,
    ground,
    grudges,
    heritage,
    home,
    improve,
    jobs,
    lasting,
    legend_back,
    legend_people,
    lessons,
    limits,
    mixes,
    offers,
    own,
    own_paths,
    own_talents,
    past,
    pointers,
    professions,
    quiet,
    rare_finds,
    rare_use,
    rifts,
    rival,
    skill_growth,
    small_rifts,
    stories,
    story_loop,
    talent_limits,
    talent_ways,
    talents,
    talents_held,
    titles,
    trials,
    trust,
    turns_up,
    vows,
    weeks,
    written,
)
from pantheon.engine.calendar import clock_value, date_of, day_and_month
from pantheon.engine.combat import CAUGHT, intent_label
from pantheon.engine.fight_tricks import left_note
from pantheon.engine.loot import format_cp, scaled
from pantheon.engine.oaths import oath_view, petition_due, petition_templates
from pantheon.engine.state import GameState, Hook, rival_magic
from pantheon.engine.talents_held import Held
from pantheon.engine.timeline import Rejected
from pantheon.engine.tools import known_weave_rows, outside_uses, weavable, weave_takers
from pantheon.engine.traits import can_do, skill_data, trait_of
from pantheon.engine.wayback import way_back
from pantheon.memory import budget
from pantheon.narrator import habits, lengths, opening
from pantheon.narrator.notices import scene_words
from pantheon.narrator.sitting import BEHIND, Kept
from pantheon.narrator.voice import gods_line
from pantheon.sealed import trace
from pantheon.world.loader import World
from pantheon.world.schemas import GameData, Recipe

_CANON_CORE = ("overview", "power_tiers", "pantheon")
_OPENING_LORE = ("protagonist_seed",)  # Until the first scene; other lore is retrieved (M3 S2).
_PROMPT = Path(__file__).resolve().parents[3] / "prompts" / "narrator.md"
_MAX_HOOKS_SHOWN = 12
_SKILLS = "the character's skills"
_MAX_PETITIONS_SHOWN = 3  # Templates offered when a god may send a petition (M3.5 item 4).
# What each violence level tells the narrator (ENG-14); the fixed content limits are in the prompt.
VIOLENCE = {
    "low": "People are hurt and die, but a wound is named, never described. No blood beyond a mention.",
    "moderate": "Wounds, blood and pain in a plain sentence, then the story moves on.",
    "graphic": "Wounds may be described in full where the scene earns it. "
    "The fixed content limits still hold.",
}
# Small local models follow the end of the prompt best. Not stored with the turn (first live playtest).
REMINDER = (
    "[Narrator: Hybrid. Write once in third person, past tense, close on the character. Follow the "
    "declared action through the place. Show what changed with a usable detail. Let people speak for "
    "themselves. Leave new feelings and decisions to the player. Give ordinary scenes room even after "
    "short replies. A quick exchange may end early. Keep established positions, promises and costs. "
    "Use the current sheet and latest outcome when older memories differ. Let a kept promise "
    "show in how someone acts. Leave settled business settled. "
    "Ask privately: What still needs doing here? Keep an unrelated thread quiet unless the player "
    "pursues it or it changes what someone must do now. Let the player notice connections. "
    "Make the practical meaning clear before the choice. Separate what people saw from what they suspect. "
    "Before writing, identify the player's aim and what each person would reasonably do here. "
    "Before handing back, compare the outcomes of the choices. Can the player leave a side topic "
    "and act on the situation? Picking from a narrow menu is weak evidence of interest. "
    "Numbers only from the sheet or this turn's results. Never state dice or invent belongings or injuries. "
    "Show what makes a choice risky and what it costs. Keep the action markers. "
    "No lists or headings. The character does only what the player typed: no other "
    "deed, choice, promise or answer. When someone asks one of them, stop there and leave it open: the "
    "choices are then mostly things to say. Stop at the first meaningful decision after the result, even "
    "mid-conversation. Compress agreed travel up to the first change in risk or terms. "
    "Leave the next action to the player. A quiet ending is enough.]"
)


def reminder(
    state: GameState,
    recent: Sequence[tuple[str, str]],
    *,
    scenes: Sequence[str] | None = None,
    turn: int | None = None,
) -> str:
    """`REMINDER`, with the length to tell this scene at (D-260), the last scene's real one, since a narrator
    cannot count its own words (D-175), and how the last `scenes` closed (D-235). They come from the save,
    since the brief itself shows fewer; without them `recent` serves."""
    past = [prose for _, prose in recent] if scenes is None else list(scenes)
    length = f"[Length, the closing choices included: {lengths.rule(state, turn)}]"
    pressure = (
        "[Give the player a way to deal with the immediate danger when they can act. "
        "Let an interruption come from something already happening here.]"
        if quiet.danger(state)
        else ""
    )
    focus = ""
    if state.scene_need:
        focus = f"[Still unresolved here (last reported): {state.scene_need}"
        if state.aside_count:
            focus += (
                f" Consecutive asides: {state.aside_count}. Answer the player, then leave a natural way back."
            )
            if state.aside_count >= 2:
                focus += " Check what changed while they talked. Respect a deliberate choice to keep talking."
        focus += "]"
    told = "\n".join(
        filter(
            None,
            [
                REMINDER,
                pressure,
                focus,
                habits.hour_line(past),
                habits.endings_line(past),
                length,
                opening.handoff(state, recent, turn),
            ],
        )
    )
    if not recent:
        return told
    return f"{told}\n[The last scene ran {scene_words(recent[-1][1])} words.]"


def people_talk(
    state: GameState,
    data: GameData,
    player_input: str,
    recent: Sequence[tuple[str, str]],
    turn: int | None,
) -> str:
    """How the known people in this scene talk, and a request for the line of one who has none (MV.S2).

    In the scene means named in the player's move or the last scene. Somebody written in advance, and the
    rival, bring their own line with the due material.
    """
    read = f"{player_input}\n{recent[-1][1] if recent else ''}"
    canon = {n.name: n.voice for n in data.regions.notables}
    own = data.rival.name if data.rival is not None else ""
    said, missing = [], []
    for person in state.npcs:
        if person.away or person.written or person.name == own or not _named(person.name, read):
            continue
        if talks := person.talks or canon.get(person.name, ""):
            said.append(f"{person.name}: {talks.rstrip('.')}.")
        elif turn is not None and turn > person.turn and ":" not in person.role:  # A Vessel has its god's.
            missing.append(person.name)
    lines = [f"[How these people talk, whenever they speak. {' '.join(said)}]"] if said else []
    if missing and state.fight is None:
        lines.append(
            f"[{missing[0]} is back and has no line on how they talk. If they speak in this scene, call "
            "introduce_npc for them in the scribe step with talks, taken from how they have talked so far.]"
        )
    return "\n".join(lines)


def _named(name: str, read: str) -> bool:
    """Whether the text names this person, by the whole name or the first one."""
    first = first_names.first_name(name).capitalize()
    return any(re.search(rf"\b{re.escape(n)}\b", read) for n in {name, first} if n)


def _talent_view(state: GameState, data: GameData) -> dict[str, Any]:
    """The Talent's name and rule in words; an Odd Gift's uses left today (D-079). Someone with several has a
    list of them, each with the id that `which_talent` takes (D-256)."""
    known = zip(talents_held.every(state, data), talents.summaries(state, data), strict=True)
    views = [_one_talent(state, data, held, said) for held, said in known]
    if len(views) < 2:
        return {"talent": views[0]} if views else {}
    ids = state.talent_ids
    return {"talents": [{"id": i, **view} for i, view in zip(ids, views, strict=True)]}


def _one_talent(state: GameState, data: GameData, held: Held, said: dict[str, Any]) -> dict[str, Any]:
    view = {"name": said["name"], "rule": said["rule"]}
    if "fight_uses" in said:  # Whether it can still be called on in this fight (D-197).
        view["fight_uses"] = said["fight_uses"]
    if talent_limits.EVERY in held.params:  # Used once in so many days (D-207).
        view["can_use"] = talent_limits.wait(state, held) == 0
    if talents_held.silent_left(state, held.own):
        return view
    match held.kind:
        case "innate":
            view["gift_uses_left_today"] = talents.day_left(state, held)
        case "toll":
            view["tolls_left_today"] = talents.day_left(state, held)
        case "saved_luck" if state.kept_roll:  # `session luck use`, before a check (D-207).
            view["roll_put_away"] = True
        case "own_early":  # `session early`, before a check (MP3.S13).
            view["can_spend_early"] = own_talents.can_spend_early(state, data)
        case "held_spell":
            view["held_spell"] = state.held_spell
            view["can_hold"] = state.held_spell is None and bool(talents.holds_left(state, data))
    return view


def _heritage_view(state: GameState, data: GameData) -> dict[str, Any]:
    feat = heritage.view(state, data)
    assert feat
    if feat["earned"]:
        return {"speciality": feat["id"], "only_outside_combat": feat["uses"], "d20_bonus": feat["d20_bonus"]}
    return {
        "optional_training": feat["id"],
        "progress": feat["progress"],
        "required": feat["required"],
        "uses_after_training": feat["uses"],
    }


def _speciality_view(state: GameState, data: GameData | None) -> dict[str, Any]:
    """Each speciality with its rank and the category a check naming it must be in (S6, D-105)."""
    found = {s.id: s for s in data.specialities} if data else {}
    return {
        k: {"rank": rank, **({"category": found[k].category} if k in found else {})}
        for k, rank in state.specialities.items()
        if not data or not heritage.matches(state, data, k)
    }


def _rift_view(state: GameState, data: GameData) -> dict[str, Any]:
    """Inside a rift: the floor, its tier and feature, whether it is clear, and the foe kinds it holds."""
    found = rifts.current(state, data)
    if found is None:
        return {}
    rift, floor = found
    if state.in_story_rift:  # Its story's own, with nothing to clear or to count (D-264).
        return {"rift": {"name": rift.name, "text": floor.text}}
    small = small_rifts.find(state, rift.id)
    kinds = [data.foe_of(f) for f in floor.foes]
    return {
        "rift": {
            "name": rift.name,
            **({"rank": small.rank} if small else {}),
            "floors": len(rift.floors),
            "floor": floor.n,
            "floor_name": floor.name,
            "tier": floor.tier,
            **({"floor_text": floor.text} if floor.text else {}),  # What it looks like (D-260).
            **({"feature": floor.feature} if floor.feature else {}),
            "clear": rifts.is_clear(state, rift, floor.n),
            "fight_won": rifts.beaten(state, data),
            "foe_kinds": [f"{k.id}: {k.name}, Tier {k.tier} {k.threat}" for k in kinds if k],
            **({"foes_per_fight": floor.group} if floor.group is not None else {}),
        }
    }


def _recipe_now(state: GameState, data: GameData, recipe: Recipe) -> str:
    """What `craft` would buy for a recipe here, or why it would be refused (D-238)."""
    short = professions.lacking(state, data, recipe)
    if not short:
        return ""
    if why := professions.cannot_get(state, data, recipe, state.purse_cp):
        return f"; {why}"
    named = ", ".join(f"{n} {i}" for i, n in short.items())
    return f"; craft buys {named} here for {format_cp(professions.material_cost(data, short))}"


def _improvements(state: GameState, data: GameData) -> list[str]:
    """What the trade could improve, beside the recipes (D-238)."""
    lines = []
    for improve_id in improve.ids(state, data):
        kind = improve.KINDS[improve_id]
        if gear.above(state, data, kind) is None:
            continue
        recipe = improve.recipe(state, data, improve_id)
        needs = ", ".join(f"{n} {i}" for i, n in recipe.inputs.items())
        does = improve.label(state, data, kind).replace("your ", "the character's ")
        lines.append(f"{improve_id}: {does} with {needs}{_recipe_now(state, data, recipe)}")
    return lines


def _improve_line(state: GameState, data: GameData) -> list[str]:
    """One line while something can be improved now."""
    ready = []
    for improve_id in improve.ids(state, data):
        try:
            professions.recipe_for(state, data, improve_id, state.purse_cp)
        except Rejected:
            continue
        ready.append(improve_id)
    if not ready:
        return []
    return [
        "The character holds a rare part and can improve a piece of their own gear here and now: `craft` "
        f"with {' or '.join(ready)}, never request_check with the pack changed by hand. The player picks the "
        "piece. One suggested action may offer it."
    ]


def _trade_view(state: GameState, data: GameData) -> dict[str, Any]:
    """The recipes the character's profession knows at its level, and whether it gathers (D-120)."""
    crafts = data.crafts
    if state.profession not in crafts.trades:
        return {}
    known = [
        r for r in crafts.recipes if r.profession == state.profession and r.level <= state.profession_level
    ]
    view: dict[str, Any] = {
        "recipes": [
            f"{r.id}: {r.output} from "
            + ", ".join(f"{n} {i}" for i, n in r.inputs.items())
            + _recipe_now(state, data, r)
            for r in known
        ]
        + _improvements(state, data)
    }
    if finer := [r.id for r in known if improve.takes_salvage(data, r)]:
        view["salvage_makes_finer"] = finer  # `craft` with salvage: true.
    if (gathering := crafts.gathering_of(state.profession)) is not None:
        view["gathers"] = True
        if picks := talents.finds_chosen(state, data):  # Green Thumb (D-197): what `gather` takes in `want`.
            view["player_chooses"] = picks
            view["finds"] = [f.item for f in gathering.finds]
    return {"trade": view}


def _weave_view(state: GameState, data: GameData) -> dict[str, Any]:
    """What a weave may add, per awake affinity, and the weaves already cast (MA.S4): the ids `fight_move`
    and `cast` take in `weave`. A skill weaves only its own affinity's changes, up to that affinity's rank.
    Each change ends with the skills on the sheet that take it (D-232)."""

    def on(effect_id: str) -> str:
        return ", ".join(s.id for s in weave_takers(state, data, effect_id)) or "none"

    return {
        "weaves": {
            label: {i: f"{rule}. Skills: {on(i)}" for i, _, rule in rows}
            for label, rows in weavable(state, data).items()
        },
        "known_weaves": [row["label"] for row in known_weave_rows(state, data)],
    }


def state_view(state: GameState, data: GameData | None = None) -> dict[str, Any]:
    """The curated sheet the narrator sees (D-022): no roll logs and nothing gated."""
    people = next((p for p in data.peoples if p.id == state.people), None) if data else None
    past = next((o.memory for o in data.origins.origins if o.id == state.origin), None) if data else None
    return {
        "date": date_of(state.day).view(),
        "hour": story_loop.hour(state, data),  # In words; a new date starts at dawn (D-223).
        "day_count": state.day,  # Days since play began: what a hook's `due` reads as `day` (M4.S1).
        "name": state.name,
        "people": state.people,
        **({"local_custom_if_relevant": people.custom} if people else {}),
        "origin": state.origin,
        **({"past_experience": past.experience} if past else {}),
        "age": state.age,
        "flaw": state.flaw,
        "tier": state.tier,
        "level": state.level,
        **({"unwritten": True, "renown": state.renown} if state.unwritten else {}),
        "class": state.class_id
        or (
            "(none: Unwritten)"
            if state.unwritten
            else "(none: affinity rules)"
            if affinity.on(state)
            else "(none yet)"
        ),
        **({"mix_name": mix} if data and (mix := mixes.of(state, data)) else {}),
        "profession": state.profession or "(none yet)",
        **({"profession_level": state.profession_level} if state.profession else {}),
        "stats": state.stats,
        "hp": state.hp,
        "max_hp": state.max_hp,
        "mana": state.mana,
        "max_mana": state.max_mana,
        "stamina": state.stamina,
        "max_stamina": state.max_stamina,
        "xp": state.xp,
        "xp_to_next": state.xp_bar if state.level or state.unwritten else 0,
        "downed": state.downed,
        "affinities": state.affinities,
        **({"ruleset": "affinity", "affinity_values": affinity.awake(state)} if affinity.on(state) else {}),
        **(_weave_view(state, data) if data and affinity.on(state) else {}),
        "skills": state.usable_skills,
        **({"grown_skills": grown} if data and (grown := skill_growth.told(state, data)) else {}),  # D-258.
        **({"grown_talents": more} if data and (more := talent_ways.told(state, data)) else {}),  # D-257.
        **({"resting_skills": state.cooldowns} if state.cooldowns else {}),  # Exchanges left (D-183).
        **({"burnt_out_skills": burnt} if (burnt := limits.burnt(state)) else {}),  # Until a full rest.
        **({"specialities": specs} if (specs := _speciality_view(state, data)) else {}),
        **(
            {"heritage": _heritage_view(state, data)}
            if people and data and heritage.available(state, data)
            else {}
        ),
        "oaths": oath_view(state, data) if data else state.oaths,
        **({"attunement": state.attunement} if state.attunement else {}),
        **(_talent_view(state, data) if data else {}),
        "purse_cp": state.purse_cp,
        "carried": state.inventory,
        **(
            {
                "equipment_details": {
                    key: [equipment.describe(item, r) for r in rows]
                    for key, rows in state.finishes.items()
                    if (item := data.item_of(key))
                }
            }
            if data and state.finishes
            else {}
        ),
        **({"called": state.own_names} if state.own_names else {}),  # The only name to use for that item.
        "equipped": {**state.equipped, "weapon": f"conjured {state.conjured}"}
        if state.conjured
        else state.equipped,
        **({"mana_blade_attacks_left": state.edge_attacks} if state.edge_attacks else {}),
        "standing": state.standing,
        "region": state.region,
        **({"place": state.place} if state.place else {}),
        **(_rift_view(state, data) if data and state.rift else {}),
        **(_trade_view(state, data) if data else {}),
        **({"titles": [titles.label(data, t) for t in state.titles]} if state.titles else {}),
        **({"injuries": [i.model_dump() for i in state.injuries]} if state.injuries else {}),
        **({"strains": state.strains} if state.strains else {}),  # Backlash, until a full rest (magic S4).
        **({"exhausted": True} if state.exhausted else {}),
        **({"keepsakes": state.keepsakes} if state.keepsakes else {}),
        # What `carry_thing` recorded (D-242).
        **({"story_things": [{"name": g.name, "what": g.what} for g in state.given]} if state.given else {}),
        **({"training": state.skill_progress} if state.skill_progress else {}),
        "short_rests_taken": state.short_rests,
        "story_flags": {k: v for k, v in state.flags.items() if k.startswith("story.")},
    }


def _beat_line(world: World, beat_id: str) -> str:
    """A due authored beat: its own text, quietly, and how to mark it (D-120). The only sealed text that ever
    reaches the narrator, and only while the beat is due (NAR-02, WLD-04)."""
    body = " ".join(
        line.strip()
        for line in world.by_id(beat_id).body.splitlines()
        if line.strip() and not line.startswith("#")
    )
    return (
        f"A quiet beat is due ({beat_id}); stage it when the scene allows, never announce it, and keep it "
        f"out of suggest_actions: {body} When it has happened, call record_beat with beat_id {beat_id} and "
        "outcome done."
    )


def _trust_lines(state: GameState, data: GameData) -> list[str]:
    """People who wait on the character but are not in the People list, and who may act unasked (MF.S5)."""
    lines = []
    if missing := trust.unmet(state, data):
        lines.append(
            "Not in the known people yet, so nothing they learn is remembered; introduce_npc each one that "
            f"is a person when they next appear: {', '.join(missing)}."
        )
    coming = trust.visitor(state, data.rival.id if data.rival else None)
    if coming is not None:
        person, kind = coming
        cause = next(d.text for d in reversed(person.deeds) if d.up == (kind == "help") and d.day < state.day)
        what = (
            "offers help the character did not ask for: a warning, a loan, a word in the right ear"
            if kind == "help"
            else "makes trouble, never a fight: a refused door, a bad word spread, a debt called in"
        )
        lines.append(
            f"Unasked: {person.name} may come to the character over what they remember, and {what}. "
            f"The reason they have is this earlier deed: {cause}. Let it shape what they do. Only if "
            "this scene has room; then register_hook with visit true, who and wants. It can wait for a later "
            "turn."
        )
    return lines


def _rival_lines(state: GameState, data: GameData) -> list[str]:
    """The rival's card and a due scene (D-124). Their Level is engine data and may be told."""
    found = rival.rival_of(data, state)
    if found is None or rival.unavailable(state, found):
        return []
    classes = {c.id: c.name for c in data.classes}
    gods = {g.id: g.name for g in data.gods}
    god = f"sworn to {gods[state.rival_god]}" if state.rival_god in gods else "sworn to no god yet"
    kind = rival_magic(state) or classes.get(state.rival_class or "", "")
    lines = [
        f"Rival: {found.name}, {kind}, Level {rival.level(state, found)}, {god}; {found.sketch}; "
        f"talks {found.voice}; wants {found.wants}. "
        f"They cannot be brought down before Tier {found.protected_below_tier}."
    ]
    if state.companion and state.companion.npc == found.id:
        lines.append(
            f"{found.name} is already travelling with you. Start from what they are doing now. "
            "Keep injuries and position. Defer any scene that needs a separate arrival."
        )
    waits = state.story_holds  # A written story under way goes first (D-236).
    scene = None if waits else rival.due_scene(state, data)
    if scene is not None:
        lines.append(
            f"A rival scene is due ({scene.id}); stage it when the scene allows, never announce it, and keep "
            f"it out of suggest_actions: {scene.text} When it has happened, call record_beat with beat_id "
            f"{scene.id} and outcome done."
        )
    return lines


def _by(hook: Hook) -> str:
    """The last day of a thread with a deadline, as the player sees it (D-223)."""
    return f", by {day_and_month(hook.deadline_day)}" if hook.deadline_day else ""


def _pays(hook: Hook) -> str:
    """How a taken bounty is closed: nothing else in the lists gives its id (D-225)."""
    return f" Once it is done or failed, record_beat with beat_id {hook.bounty}." if hook.bounty else ""


def _rests(state: GameState, thread: str) -> str:
    return " (resting)" if thread in state.way_rests else ""


def _stake(hook: Hook) -> str:
    """Keep the person and their stake with a hook even if their sheet fell out of the brief."""
    if not hook.who:
        return ""
    parts = []
    if hook.wants:
        parts.append(f"{hook.who} is waiting. {hook.wants}")
    if hook.promise:
        parts.append(f"The character promised {hook.who} to {hook.promise}")
    return "".join(f" {part.rstrip('.')}." for part in parts)


def _lead(hook: Hook) -> str:
    """The lead a week left on a thread and the character has not used (MF.S10)."""
    if not hook.lead:
        return ""
    return f" The character holds a lead on it: a request_check that acts on it takes follows: {hook.id}."


def _skill_lines(state: GameState, data: GameData) -> list[str]:
    """What the sheet's skill ids are called and do, and the paths (D-201). It stands in the due material and
    not in `state_view`, because prose may quote any number the sheet holds and none of these."""
    found: list[str] = []
    for i in state.usable_skills:
        skill = skill_data(state, data, i)
        if skill is None or not skill.fx:
            continue
        rule = data.form_rule(skill.form)
        uses = outside_uses(state, data, skill)
        ways: list[str] = ["no fight move" if rule is None or rule.move == "none" else rule.move]
        ways += [f"cast: {', '.join(uses)}"] if uses else []
        move = f" ({'; '.join(ways)})"
        long = f". {casting.sheet_words(skill).rstrip('.')}" if skill.long is not None else ""
        can = can_do(state, data, i)
        more = f"What it can really do: {can}" if can else ""
        found.append(Kept(f"- {i} is {skill.name}{move}: {skill.fx.rstrip('.')}{long}.", _SKILLS, i, more))
    if not found:
        return []
    lines: list[str] = [
        Kept(
            "The character's skills, by the id tools take: name (its fight move; the purposes cast takes it "
            "for outside a fight): what it does. A cast for any other purpose is refused: for that, "
            "request_check with the skill named if the move could fail, or cast with purpose other if "
            "nothing could; it is paid for either way. Call each by its name in prose, show it do this, and "
            "never state its numbers.",
            _SKILLS,
        ),
        *found,
    ]
    if affinity.on(state) and (paths := own_paths.started(state, data)):
        up = {t.id for t in own_paths.carried(state, data)}
        said = [f"{t.name} ({'carried' if t.id in up else 'not carried'}): {t.text}" for t in paths]
        told = f"The character's paths, never with their numbers. {' '.join(said)}"
        lines.append(Kept(told, "the character's paths", "paths"))
    return lines


def can_lines(state: GameState, data: GameData) -> str:
    """What each skill can really do (D-251), for the instructions: read once, never in a turn's brief."""
    rows = [f"- {i}: {can}" for i in state.usable_skills if (can := can_do(state, data, i))]
    if not rows:
        return ""
    return "\n".join(
        [
            "### What the character's skills can really do",
            "",
            "For tricks in a fight and for uses outside one. A use that a line names, or plainly covers, is "
            "never a `stretch`; one it doesn't name may still be fair.",
            "",
            *rows,
        ]
    )


def _story_lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """The written story near or under way. What is true behind it stays as it is (D-236)."""
    held = state.story or state.story_near
    apart = state.story_apart.id if state.story_apart is not None else None  # Its sheet stands alone (D-263).
    story = held.id if held is not None else state.story_closing or apart
    arc = data.arc_of(story) if story is not None else None
    behind = stories.sheet_lines(state, arc) if arc is not None else []
    return [
        Kept(line, BEHIND, f"{behind.index(line) + 1} of {len(behind)}") if line in behind else line
        for line in stories.lines(state, data, turn)
    ]


def _likeness(state: GameState, data: GameData) -> dict[str, str]:
    """What the foes in this fight are like (D-260), by foe id: once a kind, on the first still standing."""
    told: dict[str, str] = {}
    for foe in state.fight.standing if state.fight is not None else ():
        kind = data.foe_of(foe.kind)
        if kind is not None and kind.codex and kind.codex not in told.values():
            told[foe.id] = kind.codex
    return told


def _hand_over_line(state: GameState, data: GameData) -> list[str]:
    """What the game can give, said before anybody in the story promises more (D-242)."""
    if state.fight is not None or not state.offer_resolved:
        return []
    most = format_cp(scaled(data.rewards.coin_gain_cp_per_turn, state, data))
    return [
        f"What the story can hand over: at most {most} in coin in one turn, and never a home, which only the "
        "player buys, on their own page. Nobody in the story promises more than that. For more, they offer a "
        "debt in writing, a lease or a room to sleep in."
    ]


def due_material(state: GameState, world: World, turn: int | None = None) -> str:
    return "\n".join(due_lines(state, world, turn))


def due_lines(state: GameState, world: World, turn: int | None = None) -> list[str]:
    """The due material line by line. A `Kept` line stays as it is until its words change, so a narrator who
    has read it this sitting needs it no second time; every other line may matter this very turn."""
    assert world.data is not None
    lines = _skill_lines(state, world.data)
    if not state.offer_resolved:
        gods = {g.id: g for g in world.data.gods}
        oaths = {o.id: o for o in world.data.oaths}
        offers = []
        for god_id in state.opening_gods:
            oath = oaths[gods[god_id].first_oath]
            offers.append(
                f"{gods[god_id].name} offers the {oath.name}. Gift: {oath.perk}. Burden: {oath.burden}"
            )
        lines.append(
            "The Dual Offer is unresolved. "
            + "; ".join(offers)
            + ". The voices speak in the dark and answer "
            "questions. The player has not chosen and the Ledger stays closed until they do. The game gives "
            "the player a menu for swearing or refusing, so never present that choice in prose or in "
            "suggest_actions; suggest questions, bargains and reactions instead."
        )
    lines += trials.due_lines(state, world.data, turn)
    if state.fight is not None:
        likeness = _likeness(state, world.data)
        lines.append(
            f"A fight is on, exchange {state.fight.exchange}. Each foe's shown intent"
            + (", and what its kind is like (show only what can be seen)" if likeness else "")
            + ":"
        )
        lines += [
            f"- {f.id}: {f.name}, Tier {f.tier}, {f.threat}, "
            f"shows {intent_label(world.data, f.intent, f.kind)}"
            + "".join(f"; {c} for {n} more exchange{'s' if n > 1 else ''}" for c, n in f.conditions.items())
            + ("; sensed" if f.sense_bonus else "")
            + ("; behind a wall, out of reach" if f.walled else "")
            + ("; too far away to exchange attacks" if f.far else "")
            + ("; gone from the fight for now" if f.away else "")
            + ("; blown far off, out of reach" if f.blown else "")
            + ("; under water, out of reach" if f.under else "")
            + ("; fights on the character's side, so it is no target" if f.ours else "")
            + ("; study can teach more" if f.creature and not bestiary.studiable(state, f.creature) else "")
            + "."
            + (f" What it is like: {likeness[f.id]}" if f.id in likeness else "")
            for f in state.fight.standing
        ]
        reachable = state.fight.reachable
        if len(reachable) != len(state.fight.standing):
            targets = ", ".join(f.id for f in reachable) or "none"
            lines.append(f"Enemy targets within reach now: {targets}. Keep the separation visible.")
        if state.fight.caught:
            lines.append(CAUGHT)
        if used := fight_tricks.used_line(state):
            lines.append(used)
        if (under := ground.row_of(world.data, state.fight)) is not None:  # What was laid turns ago (D-201).
            lines.append(
                f"The fight stands on {under.name.lower()}, until something ends it: {under.says}. Keep it "
                "underfoot in the prose, and never state its numbers."
            )
        stance = effects.stance_of(state.fight)
        if stance is not None:  # So no suggested move is one it bars (MP.S2).
            lines.append(
                f"The character's stance: {effects.chip(world.data, stance)}. Never state its numbers."
            )
        lines += casting.lines(state, world.data)  # A spell cast over two turns (D-210).
        if paths := own.words(state, world.data):  # What its paths hold, and what it can't use (MP3.S2).
            lines.append(paths)
        trait = trait_of(state, world.data)
        if trait is not None:
            spent = "spent" if state.fight.trait_used else "ready"
            once = f"; its once-per-fight use (trait: true) is {spent}" if trait.once_per_fight else ""
            lines.append(f"Class trait {trait.name} runs in the engine{once}. Never state its numbers.")
        lines += grudges.lines(state)
    else:
        lines += bestiary.known_lines(state)
    for oath_id in state.offered_on:
        oath = next(o for o in world.data.oaths if o.id == oath_id)
        god = next(g.name for g in world.data.gods if g.id == oath.god)
        gives = "; ".join(g.text for g in oath.gifts.sworn)
        lines.append(
            f"{god} has noticed the character and offers the {oath.name} (Sworn gives: {gives}. Burden: "
            f"{oath.burden}). The god speaks in its own voice and hints at what binding to it means. "
            "The game gives the player the choice to swear or refuse, so never present it in prose or in "
            "suggest_actions, and never swear for them."
        )
    if state.offer_resolved and world.data.items:
        improves = world.data.crafts.improve
        never_sold = improves.part if improves is not None else None
        listed = ", ".join(
            f"{i.id} ({i.name}, {format_cp(i.value_cp)})"
            for i in world.data.items
            if not (i.oath_item or i.keepsake or i.tier > max(1, state.tier) or i.id == never_sold)
        )
        told = (
            f"Item ids for adjust_inventory, with prices: {listed}. That is what they cost; a trader "
            "pays the character half of it for goods and materials."
        )
        lines.append(Kept(told, "the price list", "prices"))
    lines += _hand_over_line(state, world.data)
    lines += _improve_line(state, world.data)
    if trace.due(state):
        lines.append(_beat_line(world, trace.BEAT_ID))
    lines += _story_lines(state, world.data, turn)
    thread = way_back(state, world.data)
    if thread is not None:  # The engine checks that one action leads here (M4.S3, D-145).
        lines.append(
            f"Way back: {thread.id}, {thread.line}. Exactly one suggested action leads toward it in the "
            f"scene's own terms, with leads_to {thread.id}; the player may ignore it. If this turn's calls "
            "start a fight, or settle that thread, leave leads_to out."
        )
    if state.way_rests:
        lines.append(
            "A thread marked (resting) was offered three times running and the player went another way. "
            "Don't offer it or weigh it in the closing thought unless they turn to it or the scene "
            "is about it."
        )
    lines += weeks.lines(state, world.data, turn)
    open_hooks = [
        h for h in state.hooks if not (h.resolved or h.past or h.written or h.deal or h.hunt)
    ]  # Those have lines.
    shown = [h for n, h in enumerate(open_hooks) if h.lead or n >= len(open_hooks) - _MAX_HOOKS_SHOWN]
    due_now = [h for h in open_hooks if h.due_day is not None]  # The engine marked these due (M4.S1): first.
    lines += [
        f"- Hook {h.id} (turn {h.turn}, DUE){_rests(state, f'hook:{h.id}')}: {h.description}. "
        f"Due: {h.due_condition}{_by(h)}.{_stake(h)}{_lead(h)}{_pays(h)}"
        for h in sorted(due_now, key=lambda h: (h.due_day, h.id))
    ]
    lines += [
        Kept(
            f"- Hook {h.id} (turn {h.turn}): {h.description}. Due: "
            f"{h.due_condition}{_by(h)}.{_stake(h)}{_lead(h)}{_pays(h)}",
            "open hooks",
            str(h.id),
        )
        for h in shown
        if h.due_day is None
    ]
    residents = [n for n in world.data.regions.notables if n.place is not None and n.place == state.place]
    if residents:
        here = "people who live here"
        head = "People who live here (canon; introduce_npc one when they first appear; keep their roles):"
        lines.append(Kept(head, here))
        lines += [
            Kept(
                f"- {n.name}, {n.role}, Tier {n.tier}, starts {n.disposition}"
                + (f"; talks {n.voice}" if n.voice else "")
                + (f"; wants {n.wants}" if n.wants else ""),
                here,
                n.name,
            )
            for n in residents
        ]
    lines += _rival_lines(state, world.data)
    sworn = {o.god for o in world.data.oaths if o.id in state.oaths}
    for hand in world.data.gods:
        if hand.id in sworn and petition_due(state, world.data, hand.id):
            picks = petition_templates(state, world.data, hand.id)[:_MAX_PETITIONS_SHOWN]
            lines.append(
                f"{hand.name} may send a small petition through a Vessel or an omen when the scene allows "
                "(send_petition with god and template):"
            )
            lines += [f"- {t.id} ({t.kind}): {t.ask}" for t in picks]
    if names := first_names.line(state, world.data):  # D-240.
        lines.append(names)
    if state.npcs:
        head = "Known people, how they see the character and why (they act and speak from it):"
        lines.append(Kept(head, "known people"))
        lately = sorted(state.npcs, key=lambda n: max([n.turn, *(d.turn for d in n.deeds)]))
        lines += [
            Kept(f"- {trust.person_line(n, state.day)}", "known people", n.name)
            for n in lately[-_MAX_HOOKS_SHOWN:]
        ]
    lines += _trust_lines(state, world.data)
    lines += companion.lines(state, world.data)
    lines += written.lines(state, world.data)
    lines += beasts.lines(state, world.data)
    lines += legend_people.lines(state, world.data)
    lines += adapted_talents.lines(state, world.data)
    lines += legend_back.lines(state, world.data, turn)
    lines += rare_use.lines(state, world.data)
    lines += rare_finds.lines(state, world.data)
    lines += ally_parts.lines(state, world.data)
    lines += lasting.lines(state, world.data)
    lines += comeback.lines(state)
    if left := left_note(state, world.data, turn):
        lines.append(left)
    lines += [f"In effect, {row['name']}: {row['does']}" for row in own.lasting(state, world.data)]
    lines += vows.lines(state, world.data, turn)
    if state.fight is None:
        lines += grudges.lines(state)
    if state.locations:
        lines.append(Kept("Known places:", "known places"))
        lines += [
            Kept(f"- {p.name}, {p.region_name}: {p.description}", "known places", p.name)
            for p in state.locations[-_MAX_HOOKS_SHOWN:]
        ]
    taken = {h.bounty for h in state.hooks if h.bounty}
    board = [b for b in world.data.bounties if b.id not in taken and b.tier <= state.tier + 1]
    in_town = world.data.jobs is None or jobs.town_of(state, world.data) is not None
    if board and state.offer_resolved and in_town:
        posted = "bounties on the Tallyhouse board"
        head = "Tallyhouse board (take_bounty with the id when the character takes one):"
        lines.append(Kept(head, posted))
        lines += [
            Kept(f"- {b.id}: {b.name} (Tier {b.tier}, {b.days} days). {b.task}", posted, b.id) for b in board
        ]
    lines += home.lines(state, world.data)
    lines += lessons.lines(state, world.data)
    lines += pointers.lines(state, world.data, turn)
    lines += past.lines(state, world.data)
    lines += jobs.lines(state, world.data)
    lines += small_rifts.lines(state)
    lines += rifts.lines(state, world.data)
    lines += turns_up.lines(state, world.data)
    for clock in world.data.clocks:
        value = clock_value(state, world.data, clock.id)
        if value >= clock.segments:
            lines.append(f"- {clock.name} has filled: {clock.filled}")
        elif value > clock.start:
            lines.append(f"- {clock.name} has moved: {value} of {clock.segments} segments.")
    return lines or ["(nothing due)"]


def prompt_lore_ids(state: GameState) -> tuple[str, ...]:
    """The lore entries this state puts in the system block: the opening's, until the first scene."""
    opening = not state.offer_resolved or (state.awakened and not state.suggested)
    return _OPENING_LORE if opening else ()


def _public_body(world: World, entry_id: str) -> str:
    entry = world.by_id(entry_id)
    assert entry.visibility == "public", f"{entry_id} is not public and cannot go in a prompt (NAR-02)"
    return entry.body


def history_window(last_turn: int, size: int) -> int:
    """How many past turns to send. It grows, then resets, so the model's cache survives most turns."""
    return size + last_turn % size


def assemble(
    state: GameState,
    world: World,
    recent: list[tuple[str, str]],
    player_input: str,
    violence: str = "moderate",
    *,
    memory: str = "",
    turn: int | None = None,
    scenes: Sequence[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (system blocks, messages). The first block is the stable, cached canon prefix (OPS-04).

    `memory` is layers 4 and 5, the Story so far and the lore and dossiers retrieved for this turn, already
    trimmed to the budget with `recent` (`pantheon.memory.budget.fit`). They change from turn to turn, so
    they go in the latest message, after the recent turns, and the system blocks stay cached (D-086).
    `violence` is the config's level, for a save that holds none (ENG-14). `scenes` are the last
    scenes before any trim, to say how they closed (D-235).
    """
    template = _PROMPT.read_text(encoding="utf-8").split("\n---\n", 1)[1].strip()
    for name, length in (("short", lengths.SHORT), ("long", lengths.LONG)):
        template = template.replace(f"{{{{{name}_scene}}}}", length.words)
        template = template.replace(f"{{{{{name}_aim}}}}", f"{length.aim} words")
    prefix, rest = template.split("{{canon_core}}")
    canon = "\n\n".join(_public_body(world, entry) for entry in _CANON_CORE)
    lore = "\n\n".join(_public_body(world, entry) for entry in prompt_lore_ids(state))
    rest = rest.replace("{{opening_lore}}", lore)
    assert world.data is not None
    can = can_lines(state, world.data)
    system: list[dict[str, Any]] = [
        {"type": "text", "text": prefix + canon, "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": "\n\n".join(filter(None, [rest.strip(), can]))},
    ]
    messages: list[dict[str, Any]] = []
    for said, narration in recent:
        messages += [{"role": "user", "content": said}, {"role": "assistant", "content": narration}]
    latest = latest_rest(state, world, player_input, violence, recent, turn=turn, scenes=scenes)
    messages.append({"role": "user", "content": budget.latest(memory, latest)})
    return system, messages


def violence_line(state: GameState, default: str) -> str:
    """The run's violence level and what it means, or the config's `default` when the save holds none."""
    level = state.violence or default
    return f"[Violence: {level}. {VIOLENCE[level]}]"


def offers_line(state: GameState, player_input: str) -> str:
    """What the last scene offered with no roll, so that the word is kept (MF8.S4), and what it marked,
    so that a move in other words keeps its terms (D-240). Empty when there was neither."""
    if player_input.startswith("["):
        return ""
    if offers.picked(state, player_input):
        kept = "[The last scene offered this move with no roll, so nothing rolls for it.]"
        if state.in_trial or len(state.suggested) < 2:
            return kept
        menu = " / ".join(a.label for a in state.suggested)
        return (
            f"{kept}\n[Previous options: {menu}. If all pursued one side topic, answer this move "
            "and reopen a local choice. Do not infer a longer commitment.]"
        )
    return "\n".join(filter(None, [_free_line(state), _weighed_line(state)]))


def _weighed_line(state: GameState) -> str:
    if state.fight is not None or state.in_trial:
        return ""
    listed = "; ".join(
        f"{action.label} ({check['stat']}, {check['difficulty']}, Tier {check['challenge_tier']})"
        for n in state.odds_seen
        if n <= len(state.suggested) and (check := (action := state.suggested[n - 1]).check) is not None
    )
    if not listed:
        return ""
    return (
        f"[Offered last scene as a roll: {listed}. If the player's move is one of these in other "
        "words, its check keeps that stat, difficulty and Tier, unless they changed how it is done.]"
    )


def _free_line(state: GameState) -> str:
    if not (free := offers.free(state)):
        return ""
    listed = "; ".join(label for _, label in free)
    return (
        f"[Offered last scene with no roll: {listed}. If the player's move is one of these in other words, "
        "roll nothing. If they add something to it that needs a roll, name what they added in the check's "
        "added: the game asks them before it rolls.]"
    )


def gods_talk(due: str, player_input: str, recent: Sequence[tuple[str, str]]) -> str:
    """How the gods who may speak this turn talk: those the due material, the move or the last scene names."""
    return gods_line((due, player_input, recent[-1][1] if recent else ""))


def latest_rest(
    state: GameState,
    world: World,
    player_input: str,
    violence: str = "moderate",
    recent: Sequence[tuple[str, str]] = (),
    *,
    turn: int | None = None,
    scenes: Sequence[str] | None = None,
) -> str:
    """The latest message after layers 4 and 5: the sheet, the due material, the player and the reminder.

    Sheet first and instructions last, so every call this turn reuses the model's cache up to the steps.
    """
    sheet = json.dumps(state_view(state, world.data), separators=(",", ":"))
    due = due_material(state, world, turn)
    told = violence_line(state, violence)
    if offered := offers_line(state, player_input):
        told = f"{told}\n{offered}"
    if talk := gods_talk(due, player_input, recent):
        told = f"{told}\n{talk}"
    assert world.data is not None
    if people := people_talk(state, world.data, player_input, recent, turn):
        told = f"{told}\n{people}"
    end = reminder(state, recent, scenes=scenes, turn=turn)
    asked = f"The player: {player_input}\n\n{end}"
    return f"[Character sheet: {sheet}]\n[Due: {due}]\n{told}\n\n{asked}"
