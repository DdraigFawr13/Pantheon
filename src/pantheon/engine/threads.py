"""XP for ending a story thread, with no roll (MF8.S7, D-226).

`resolve_hook` notes each thread the character ended. The turn's end pays for one of them, the one open the
longest, when nothing else in the turn paid XP. The engine sizes it by how many turns the thread was open, so
a hook that lives a scene or two pays nothing and the narrator has no size to be generous with.
"""

from __future__ import annotations

import re
from textwrap import shorten

from pantheon.engine import big_deeds, legend_people
from pantheon.engine.loot import scaled_xp
from pantheon.engine.progression import gain_xp, offer_deed_skill
from pantheon.engine.state import Hook
from pantheon.engine.timeline import Simulation

_NAME_LENGTH = 70  # What the Ledger line shows of the thread's own words, as whole sentences.
_FIRST_LENGTH = 200  # The most of its first sentence, however long that is.
_SENTENCE_END = re.compile(r"(?<=[.!?]) ")


def note(sim: Simulation, hook: Hook, kept: bool | None, faded: bool) -> None:
    """Remember a thread the character ended. One that ended without them, a word not kept, the other
    person's side of a deal, or a test of a vow (which pays by itself) earns nothing."""
    if not (faded or kept is False or hook.tests_vow is not None or legend_people.their_side(hook)):
        sim.ended_threads.append(hook.id)


def pay_kind(sim: Simulation, hook: Hook) -> str | None:
    """The kind of XP a thread pays for the turns it was open, or None for a short one."""
    open_for = sim.turn - hook.turn
    steps = sorted(sim.rules.data.rewards.thread_xp.items())
    return next((kind for turns, kind in reversed(steps) if open_for >= turns), None)


def settle(sim: Simulation) -> None:
    """Before a commit, once everything else in the turn has paid."""
    state, data = sim.state, sim.rules.data
    if state.dead or (state.level == 0 and not state.unwritten) or not sim.ended_threads:
        return
    hook = min((h for h in state.hooks if h.id in sim.ended_threads), key=lambda h: (h.turn, h.id))
    big_deeds.thread_ended(sim, sim.turn - hook.turn, _name(hook))  # Whatever else paid XP this turn.
    offer_deed_skill(sim)
    # A roll, a fight or a vow already paid for this turn, or a story ended and pays with the next scene.
    if any(t in ("xp_gained", "story_ended") for t, _ in sim.events):
        return
    kind = pay_kind(sim, hook)
    if kind is not None:
        gain_xp(sim, scaled_xp(data.rewards.xp[kind], state, data), "thread", f"thread ended: {_name(hook)}")


def _name(hook: Hook) -> str:
    """The thread in words the player may read: a hunt's and a companion's steps are the narrator's alone."""
    if hook.hunt:
        return "a trail followed"
    if hook.companion_step:
        return f"{hook.who}'s own trouble"
    return _whole(" ".join(hook.shown.split())) or "something settled"


def _whole(said: str) -> str:
    """As many whole sentences as fit a line, and the first in any case; a very long one is cut (D-236)."""
    kept, *rest = _SENTENCE_END.split(said)
    for sentence in rest:
        if len(f"{kept} {sentence}") > _NAME_LENGTH:
            break
        kept = f"{kept} {sentence}"
    return shorten(kept, _FIRST_LENGTH, placeholder="…").removesuffix(".")
