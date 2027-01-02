"""A weapon that leaves the character's hand in the story, and how it comes back (D-316).

The scene tells of it and the engine keeps it (`GameState.loose`), so the menu, the rolls and the sheet all
follow: its numbers stop counting, and the skills that work with a weapon are refused while the hand is empty.
A made weapon follows the same rule as the character's own. When a made one leaves the hand, the
character's own weapon is in use again, as whenever a made one ends (D-306).

No foe takes a weapon by this rule: in a fight only the player's own move lets go of one.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from pantheon.engine import gear, offers, own, weapon_magic, weapon_words
from pantheon.engine.timeline import Rejected
from pantheon.engine.weapon_magic import How, Loose
from pantheon.world.lookup import row_of

if TYPE_CHECKING:
    from pantheon.engine.state import Action, GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.world.schemas import GameData, Skill

IN_REACH = ("dropped", "thrown")  # These the character can pick up again; the others the story gives back.
IT = "it"  # What `take_up` says for the weapon that left the hand.


# What is where ----------------------------------------------------------------------------------------------


def called(state: GameState, data: GameData, weapon: str, made: bool) -> str:
    item = None if made else data.item_of(weapon)
    return weapon_magic.name(weapon) if made else gear.called(state, item) if item else weapon


def holds(state: GameState, data: GameData) -> str:
    """The name of the weapon in hand, or nothing."""
    weapon = state.conjured or state.equipped.get("weapon")
    return called(state, data, weapon, bool(state.conjured)) if weapon else ""


def lies(state: GameState, data: GameData) -> str:
    """One sentence on the weapon that left the hand, for the sheet, the cards and a refusal."""
    gone = state.loose
    if gone is None:
        return ""
    return f"{called(state, data, gone.weapon, gone.made)} is not in hand ({gone.how}: {gone.where})."


def reachable(state: GameState) -> bool:
    return state.loose is not None and state.loose.how in IN_REACH


def spare(state: GameState, data: GameData) -> list[str]:
    """The weapons the character still carries: not a copy that left the hand."""
    gone = state.loose
    out = gone.weapon if gone is not None and not gone.made else None
    rows = [(i, n - (i == out)) for i, n in state.inventory.items()]
    return [i for i, n in rows if n > 0 and (item := data.item_of(i)) is not None and item.kind == "weapon"]


def rows(state: GameState, data: GameData) -> list[dict[str, object]]:
    """A line on the gear list for the weapon that is out of the hand."""
    if state.loose is None:
        return []
    row = {"id": "weapon_out_of_hand", "name": lies(state, data), "count": 1, "kind": "effect"}
    return [{**row, "in_use": False, "bound": False, "about": None}]


def spare_or_near(state: GameState, data: GameData, item: str) -> bool:
    """Whether the character can take this carried weapon in hand now, outside a fight."""
    gone = state.loose
    return gone is None or gone.made or gone.weapon != item or reachable(state) or item in spare(state, data)


def works_with_weapon(data: GameData, skill: Skill | None) -> bool:
    """Whether the skill's own words need a weapon in the hand. One that makes a weapon needs none."""
    return skill is not None and (weapon_magic.sharpens(skill) or skill.id in data.weapon_skills)


def check(state: GameState, data: GameData, skill: Skill | None) -> None:
    """Refuse a skill that works with a weapon while the hand is empty."""
    if weapon_magic.armed(state) or skill is None:
        return
    if not weapon_magic.sharpens(skill) and (state.loose is None or not works_with_weapon(data, skill)):
        return  # Somebody who never had a weapon strikes with what they have, as before.
    raise Rejected(" ".join(filter(None, [f"{skill.name} needs a weapon in hand.", ways(state, data)])))


def ways(state: GameState, data: GameData) -> str:
    """Where the weapon is and how the hand gets one again, for the narrator."""
    said, more = [lies(state, data)], spare(state, data)
    if reachable(state):
        said.append(
            "To pick it up: move guard with take_up: it."
            if state.fight is not None
            else "To pick it up: weapon_in_hand with now: back."
        )
    if state.fight is not None and more and not weapon_magic.armed(state):
        said.append(f"To draw another: move guard with take_up: {' or '.join(more)}.")
    return " ".join(filter(None, said))


def brief(state: GameState, data: GameData) -> dict[str, str]:
    """For the narrator's sheet, while a weapon is out of the hand."""
    if state.loose is None:
        return {}
    now = holds(state, data) or "nothing: a plain attack is made with bare hands"
    return {"weapon_out_of_hand": f"{ways(state, data)} In hand now: {now}."}


# What happens to it -----------------------------------------------------------------------------------------

_LETS_GO = (
    r"drop|throw|hurl|fling|toss|chuck|lob|pitch|sling|cast|lower|sink|lay|leave|leaving|put|set|give|hand|"
    r"surrender|release|launch|let|part with|send|slide|kick|push|roll|lend|swing|tie|hang|dangle"
)


def leave(sim: Simulation, how: How, where: str) -> dict[str, Any]:
    """The weapon in hand leaves it."""
    state, data = sim.state, sim.rules.data
    if not weapon_magic.armed(state):
        raise Rejected(f"there is no weapon in hand. {lies(state, data)}".strip())
    if not where.strip():
        raise Rejected("say in where what became of it, such as: on the floor by the stair")
    if re.search(r"\d", where):
        raise Rejected("where takes no digits; write them in words")
    if state.fight is not None and (how == "taken" or not re.search(rf"\b(?:{_LETS_GO})", sim.said, re.I)):
        raise Rejected(
            "in a fight a weapon leaves the hand only when the player's own move says so: let the scene show "
            "that the character keeps hold of it, and call this with now: kept"
        )
    made = bool(state.conjured)
    weapon = state.conjured or state.equipped["weapon"]
    gone = Loose(
        weapon=weapon,
        made=made,
        by=state.conjured_by,
        edge_attacks=state.edge_attacks if made else 0,
        edge_by=state.edge_by if made else None,
        how=how,
        where=" ".join(where.split()).rstrip("."),
    )
    sim.emit("weapon_left", {"loose": gone.model_dump(), "name": called(state, data, weapon, made)})
    now = holds(sim.state, data)
    return {"summary": f"{lies(sim.state, data)} In hand now: {now or 'nothing'}."}


def back(sim: Simulation) -> dict[str, Any]:
    """It is in the hand again."""
    gone, data = sim.state.loose, sim.rules.data
    if gone is None:
        raise Rejected("no weapon has left the character's hand")
    name = called(sim.state, data, gone.weapon, gone.made)
    sim.emit("weapon_back", {"name": name})
    return {"summary": f"{name} is in hand again."}


def told(sim: Simulation, now: str, where: str) -> dict[str, Any]:
    """`weapon_in_hand`: what the scene did with the weapon."""
    if sim.suggested:
        raise Rejected("call this before suggest_actions, so that the choices fit the hand")
    if now == "back":
        if sim.state.fight is not None:
            raise Rejected("in a fight picking it up is the player's move: guard with take_up")
        done = back(sim)
    elif now == "gone":
        if not weapon_magic.made(sim.state):
            raise Rejected("only a weapon that a skill made can be gone; say dropped, thrown, given or taken")
        weapon_magic.dismiss(sim)
        done = {"summary": f"In hand now: {holds(sim.state, sim.rules.data) or 'nothing'}."}
    elif now == "kept":
        done = {"summary": f"Still in hand: {holds(sim.state, sim.rules.data) or 'nothing'}."}
    else:
        done = leave(sim, now, where)  # type: ignore[arg-type]
    sim.hand_told = True
    return done


def check_take(state: GameState, data: GameData, move: str, skill: str | None, take: str) -> None:
    """Whether a turn of blocking can bring this weapon to the hand."""
    if move != "guard" or skill is not None:
        raise Rejected("take_up goes with move guard and no skill: the turn is spent getting the weapon")
    if take == IT:
        if state.loose is None:
            raise Rejected("no weapon has left the character's hand, so take_up has nothing to pick up")
        if not reachable(state):
            raise Rejected(f"{lies(state, data)} It can't be picked up here")
    elif weapon_magic.armed(state):
        raise Rejected("there is a weapon in hand, and no time to change gear in a fight")
    elif take not in spare(state, data):
        raise Rejected(f"take_up is {IT}, or the id of a weapon the character still carries")


def take_words(state: GameState, data: GameData, what: str) -> str:
    """The line for it on the choice's card."""
    gone, item = state.loose, data.item_of(what)
    name = called(state, data, gone.weapon, gone.made) if what == IT and gone is not None else ""
    name = name or (gear.called(state, item) if item is not None else what)
    return f"At the end of this turn you have your {name} in hand again, whatever you roll."


def take(sim: Simulation, what: str) -> str:
    """At the end of the turn of blocking, if the character still stands in the fight."""
    if sim.state.fight is None or sim.state.downed:
        return ""
    if what == IT:
        return str(back(sim)["summary"]) if sim.state.loose is not None else ""
    sim.emit("item_equipped", {"slot": "weapon", "item": what})
    return f"{holds(sim.state, sim.rules.data)} is in hand now."


def fight_over(sim: Simulation) -> None:
    """Once nobody is left to fight, the character picks up what they let go of."""
    if reachable(sim.state) and not sim.state.conjured:
        back(sim)


# What the scene and the choices say -------------------------------------------------------------------------

_SPEECH = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
_AWAY = (
    r"(?:lets? go of|letting go of|drop(?:s|ped|ping)?|thr[eo]w(?:s|n|ing)?|hurl(?:s|ed|ing)?|"
    r"fl[iu]ng(?:s|ing)?|toss(?:es|ed|ing)?|put(?:s|ting)? down|set(?:s|ting)? down|la(?:y|ys|id) down|"
    r"hand(?:s|ed) over|g[ia]ves? up|"
    r"lo(?:ses|st|sing) (?:his|her|their|my|your|its|the) (?:grip|hold) (?:on|of))"
)
_MINE = r"(?:(?:his|her|their|my|your|the|a|an|own|conjured|made|\w+ed|long|heavy|big|old|thin|slim|round) )*"


def _words(state: GameState, data: GameData, weapon: str, made: bool) -> str:
    """A pattern for what a scene may call this weapon."""
    item = None if made else data.item_of(weapon)
    names = (
        [weapon, *(["rapier"] if made and weapon == "sword" else [])]
        if item is None
        else [item.name.split()[-1], called(state, data, weapon, made)]
    )
    return "|".join(sorted({re.escape(n.casefold()) for n in names}, key=len, reverse=True))


def lets_go(text: str, words: str) -> bool:
    """Whether the text, outside speech, seems to tell of this weapon leaving the hand."""
    plain = _SPEECH.sub(" ", text).casefold()
    return bool(
        re.search(rf"\b{_AWAY} {_MINE}(?:{words}|weapon)\b", plain)
        or re.search(rf"\b(?:{words}|weapon)\b[^.!?\n]*,? and let go\b", plain)
        or re.search(rf"\blet(?:s|ting)? {_MINE}(?:{words}|weapon) (?:go|fall|drop)\b", plain)
        or re.search(rf"\b(?:{words}|weapon) (?:fell|slipped|flew|was (?:torn|knocked|wrenched))\b", plain)
    )


def check_scene(sim: Simulation) -> None:
    """Before the choices: a scene that seems to let go of the weapon says what became of it. Wording alone
    was not kept (D-311), and a wrong guess costs the narrator one short call."""
    state, data = sim.state, sim.rules.data
    weapon = state.conjured or state.equipped.get("weapon")
    shut = state.in_trial and not state.in_trial_fight  # The tool isn't open then.
    if sim.hand_told or not weapon or state.downed or shut or not state.offer_resolved:
        return
    words = _words(state, data, weapon, bool(state.conjured))
    if lets_go(sim.prose, words) or (sim.prose and lets_go(sim.said, words)):
        raise Rejected(
            f"this turn seems to let go of {holds(state, data)}, which is still in hand by the rules: call "
            "weapon_in_hand first, with now and where it is, or with now: kept if it never left the hand"
        )


def check_choices(sim: Simulation, actions: Sequence[Action]) -> list[Action]:
    """No choice uses a weapon that the character doesn't have, unless it says that it makes it, and a hand
    that was emptied can be filled again. Gives back the choices, with the spell on one that casts it."""
    state, data = sim.state, sim.rules.data
    if state.downed or not state.offer_resolved:  # Nothing is done with a hand yet, or any more.
        return list(actions)
    gone, held = state.loose, state.conjured or state.equipped.get("weapon")
    words = _words(state, data, gone.weapon, gone.made) if gone is not None else ""
    out = []
    for action in actions:
        check, label = action.check or {}, action.label
        skill = row_of(data.skills, check.get("skill") or "")
        if check.get("take_up"):
            out.append(action)
            continue
        fights = state.fight is not None or action.opens_fight
        uses = fights and check.get("move") in ("attack", "guard", "cast") and not weapon_magic.makes(skill)
        if gone is not None and uses and held != gone.weapon and re.search(rf"\b(?:{words})\b", label, re.I):
            raise Rejected(f'"{label}" uses a weapon that is out of the hand. {ways(state, data)}')
        by = weapon_words.check(
            state, data, label, skill, blow=fights or action.violent, rolls=action.check is not None
        )
        out.append(action if by is None else action.model_copy(update={"casts_first": by.id}))
    can = [*([IT] if reachable(state) else []), *spare(state, data)] if gone is not None else []
    took = any((a.check or {}).get("take_up") for a in actions)
    if state.fight is not None and can and not held and not took:
        raise Rejected(f"the hand is empty, so one action gets a weapon back. {ways(state, data)}")
    went = offers.opens(state, sim.said) if state.fight is not None else None
    first = next((a.casts_first for a in state.suggested if a.opens_fight and a.label == went), None)
    made = any((a.check or {}).get("skill") == first for a in actions)
    spell = row_of(data.skills, first or "")  # Its path may have been left behind since (MF22.S17).
    if spell is not None and not made and own.not_carried(state, data, spell) is None:
        raise Rejected(f'the player picked "{went}", so one action makes that weapon now, with skill {first}')
    return out


def by_the_moves(state: GameState, data: GameData) -> str:
    """What is in hand, for the line above the moves. Outside a fight only when it matters to one of them."""
    matters = (
        state.fight is not None or weapon_magic.made(state) or state.edge_attacks or state.loose is not None
    )
    if not matters and not any(a.opens_fight for a in state.suggested):
        return ""
    return f"{weapon_words.in_hand_line(state, data, 'In your hand')} {lies(state, data)}".strip()
