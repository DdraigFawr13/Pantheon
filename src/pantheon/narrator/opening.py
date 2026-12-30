"""A playable prelude to the Awakening. The saved opening input identifies the handoff."""

from collections.abc import Sequence

from pantheon.engine.state import GameState

_START = "[The game begins. Open with The Awakening. Prelude at the mill."
OPENING_INPUT = (
    _START + " Start with a short backstory generated for this character. Give it roughly a third of "
    "an ordinary turn. Tell a specific little incident from their old work, something that went wrong "
    "or made someone glad they were there. Show the knack they carried away and how it got them work "
    "with this crew. Use their age, origin and what the player supplied. Invent modest everyday texture "
    "only. Leave family, convictions, debts, optional memories and life-changing decisions to the player. "
    "Carry the last action straight into this morning. Let us see their hands doing that same job "
    "at the ruined mill above the Sunken Stair. Show what the crew brings out of the dungeon and "
    "why someone here needs their help. A familiar face can tease them or lend a hand. "
    "Make every sentence make sense to a newcomer. Give the player a real everyday choice before "
    "anything breaks. End there. No time skip, heading, history lesson, forced hook, ominous warning "
    "or new quest. The fall, rescue, rival's survival and Ledger in the opening lore are still ahead. "
    "Keep the already selected powers offstage. Do not roll or spend time for the backstory.]"
)

# Ingredients, not fixed history. Selection never advances a campaign random stream.
_WORK = {
    "ledger_clerk": (
        "weighing an empty basket so the crew gets credit for the salvage inside",
        "matching a porter's tally stick to a load whose chalk label washed off",
    ),
    "toll_ferry_orphan": (
        "using a ferry hitch to steady a swinging load on the mill hoist",
        "balancing a salvage cart as they once balanced a crowded ferry",
    ),
    "shrine_sweeper": (
        "trimming a smoky lamp wick so a porter can see both hands on the ladder",
        "sweeping grit from the grooves in a stone threshold so the door will close",
    ),
    "road_mender": (
        "reading fresh dust along a joint to find which paving stone rocks under the carts",
        "fitting a plank over a rut so a loaded handcart can cross",
    ),
    "market_interpreter": (
        "showing a buyer why the crew counts bundles differently from the market",
        "passing a porter's hand signals to the hoist crew over the noise of the wheel",
    ),
    "ward_orderly": (
        "padding a shoulder strap where it has worn a porter's skin raw",
        "showing a new hand how to rinse stone dust from a grazed palm",
    ),
}


def workday(state: GameState, seed: int) -> str:
    """Keep a restart on the same task. A future or custom origin can draw directly from the sheet."""
    tasks = _WORK.get(state.origin)
    if not tasks:
        return OPENING_INPUT
    task = tasks[seed % len(tasks)]
    return f"{OPENING_INPUT[:-1]} Work to build on, if it fits the sheet: {task}.]"


def handoff(state: GameState, recent: Sequence[tuple[str, str]], turn: int | None) -> str:
    """Only the next move after a new prelude. Older campaigns began in the rubble."""
    if turn not in (None, 2) or not recent or not recent[-1][0].startswith(_START):
        return ""
    ledger = "Show the chosen class in the newly opened Ledger."
    if state.unwritten:
        ledger = "The character closes the Ledger. Leave it closed, with no class or level."
    elif state.ruleset == "affinity":
        ledger = "Show the sheet's awake affinities in the Ledger. No class is assigned."
    return (
        "[After the workday. Answer the player's action first. Carry the result into the next choice "
        "through someone's position, an object or something learned. If they left, stay with them. "
        "If a check, conversation or practical decision still needs their input, stop there. "
        "In either case defer the Awakening. Leave them free to return. "
        "Only once the immediate matter is settled and they are on the mill floor, "
        "the Sunken Stair gives way. Never repeat a fall already told. "
        "The character and rival survive. Describe the fall close up. "
        "The Ledger opens in their mind in their own handwriting. "
        + ledger
        + " No god or Oath. Stop at the first decision in the rubble with a rescuer nearby. "
        "Use the longer scene budget for the fall.]"
    )
