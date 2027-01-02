"""How a game opens: a morning's work at the mill, then the fall (D-235, D-292, D-298).

The morning is there so that the player can show who the character is before anything breaks (owner, D-309).
It lasts as many turns as the player makes of it. `engine/pace.py` keeps whether the fall still waits.
"""

from __future__ import annotations

from pantheon.engine import pace
from pantheon.engine.state import GameState
from pantheon.narrator import lengths

OPENING_INPUT = (
    f"{pace.MORNING} It is an ordinary working morning at a ruined mill. Under it lies the Sunken Stair (a "
    "rift, a tear in the ground with a dungeon in it), and the character works up here for a crew of Rifters "
    "(people who go down into rifts for what can be won there). The first sentence says outright, in plain "
    "and blunt words, what the character feels about this morning: what they want and don't have, or what "
    "they are sick of. The next few show why, by what goes on in front of them. Take it from the background, "
    "flaw, people and debts on the sheet, and make it matter; invent no family and no past deed, and leave "
    "open what the sheet leaves open, such as who a favour is owed to. In passing, in a sentence or two, say "
    "what their old work taught them and how it serves them in the job in their hands now: tell the job "
    "itself, what it is for, and who is waiting on it. One person of the crew they like is there, and no "
    "second one: let the reader like them at once, by a joke or by some small thing they do or have kept for "
    "the character, and they are glad of a hand. The reader knows nothing yet, so every "
    "sentence makes sense by itself, the very first one too: whatever is wanted, it says what it is, and "
    "whatever the character does, it is clear why. But do not stop to explain: a new word gets a few words "
    "in passing when it comes up, and what the scene can do without comes out later. Nothing breaks in this "
    "scene: no fall, no omen, no god, no Oath and no Ledger, and nobody uses or speaks of the character's "
    "powers. Roll nothing. End on a small real choice about the work or about the person beside them, which "
    "shows what sort of person the character is, and leave it to the player. Keep this page short, since it "
    f"is the first one read: {lengths.OPENING.words} in all, the choices included, so aim for "
    f"{lengths.OPENING.aim}, and cut "
    "description before you cut the person or the feeling.]"
)

# Work to start from, never fixed history. Picking one touches no dice stream.
_WORK = {
    "ledger_clerk": (
        "weighing an empty basket, so that the crew is paid for what was in it and not for the wicker",
        "matching a porter's tally stick to a load whose chalk mark has washed off",
    ),
    "toll_ferry_orphan": (
        "tying a ferry hitch to steady a load that swings on the mill's hoist",
        "loading a cart so that it balances, as one loads a crowded ferry",
    ),
    "shrine_sweeper": (
        "trimming a smoking lamp, so that the porters can see both hands on the ladder",
        "sweeping grit out of a stone threshold, so that the store's door will shut",
    ),
    "road_mender": (
        "finding which paving stone rocks under the carts, by the fresh dust along its edge",
        "laying a plank over a rut, so that a loaded handcart can cross",
    ),
    "market_interpreter": (
        "showing a buyer why the crew counts its bundles differently from the market",
        "passing a porter's hand signs on to the men at the hoist, over the noise of the wheel",
    ),
    "ward_orderly": (
        "padding a shoulder strap where it has rubbed a porter raw",
        "showing a new hand how to get stone dust out of a grazed palm",
    ),
}
_LEDGER = {
    "affinity": "The reader sees the affinities that are awake in them; they are given no class.",
    "classes": "The reader sees the class that the player chose.",
}


def workday(state: GameState, seed: int) -> str:
    """The opening's words with a job that suits the character's old work, the same for the same seed."""
    tasks = _WORK.get(state.origin)
    if not tasks:
        return OPENING_INPUT
    return f"{OPENING_INPUT[:-1]} The job, if it fits the sheet: {tasks[seed % len(tasks)]}.]"


def handoff(state: GameState, turn: int | None = None) -> str:
    """What every brief says while the fall waits, whatever turn it is (F13): when it comes, and how."""
    if not pace.falls(state) or turn is None or turn <= 1:
        return ""
    if state.unwritten:
        ledger = "The character shuts it again: no class and no level."
    else:
        ledger = f"It opens at Level 1. {_LEDGER[state.ruleset]}"
    late = (
        " The morning has run long by now: let somebody of the crew need the character back on the mill "
        "floor, for a reason of their own, and leave it to the player whether they go."
        if turn >= pace.LONG_MORNING
        else ""
    )
    return (
        "[The morning at the mill goes on, and the Sunken Stair has not given way yet. First tell what comes "
        "of the player's move, and stay with the character wherever they go. The fall waits for another "
        "scene while a roll, a talk or a choice is open, or while they are away from the mill floor; say "
        f"fall: waits in suggest_actions then, and hint at nothing.{late} Once the matter in hand is settled "
        "and they are on the mill floor, the Stair gives way in the middle of what they are doing. Tell the "
        "collapse, the fall into the dark and the character surviving it as it is for the one falling: "
        "quick, close and frightening, and then the plain joy of being alive, shown in this character's own "
        "way. The rival in the opening lore survives it too. The Ledger opens in the character's mind for "
        "the first time: a page in their own handwriting that they do not remember writing, and the reader "
        f"sees what they make of it. {ledger} Name the skills in it, and what each "
        "lets them do, in a few plain words. No god appears and no Oath is offered. End in the rubble with "
        "a rescuer near and one clear short-term goal that the character has a reason to care about, and say "
        f"fall: told in suggest_actions. That scene takes the longer length, {lengths.LONG.words}.]"
    )
