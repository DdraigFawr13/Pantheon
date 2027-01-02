"""Engine-written turn text for when the model cannot answer (NAR-07). This path must never raise."""

from __future__ import annotations

from pantheon.engine import trials
from pantheon.engine.checks import final_outcome
from pantheon.engine.timeline import Simulation
from pantheon.narrator.notices import step_result, trial_result

_OUTCOME_WORDS = {
    "triumph": "a triumph",
    "success": "a success",
    "success_at_cost": "a success, at a cost",
    "failure": "a failure",
}

# Records the player can't see: no Ledger line tells of one, and nothing on the page shows it (D-294).
UNSEEN = {
    "actions_suggested",
    "affinities_used",
    "beat_due",
    "clock_engaged",
    "companion_clock_set",
    "deeds_noted",
    "day_away",
    "fall_told",
    "fight_over",
    "flag_set",
    "gains_noted",
    "hook_due",
    "hour_told",
    "hurt_noted",
    "intents_seen",
    "lapses_noted",
    "moment_told",
    "morning_begun",
    "odds_shown",
    "opening_used",
    "pass_counted",
    "pass_last",
    "pass_over",
    "pass_skipped",
    "passes_done",
    "person_talks",
    "quiet_day",
    "rare_deed_done",
    "rare_deed_moot",
    "refusals_counted",
    "scene_pressed",
    "secret_released",
    "skill_deeds_noted",
    "story_hurried",
    "story_meanwhile",
    "story_meeting_passed",
    "story_near",
    "story_passed",
    "story_reached",
    "story_waits",
    "talent_said",
    "teachers_unsaid",
    "tool_call_dropped",
    "turn_began",
    "vow_ready",
    "vows_rested",
    "way_shown",
    "way_taken",
    "way_used",
    "way_woken",
    "written_word",
    "written_word_closed",
}


def _asked(asks: str) -> str:
    return asks if asks.startswith("to ") else f"this: {asks}"


def render(sim: Simulation) -> str:
    results = [p for t, p in sim.events if t == "check_resolved"]
    parts = ["The narrator falls silent for a moment. The Ledger records only this:"]
    trial = trial_result(sim.events)  # A Trial's own result, not its roll's (D-223).
    if sim.state.trial is not None and any(t == "trial_opened" for t, _ in sim.events):
        run = sim.state.trial
        parts.append(f"- {run.witness} judges you: {run.place}. You are asked {_asked(run.asks)}.")
    elif sim.state.in_trial_fight and any(t == "trial_fight" for t, _ in sim.events):
        parts.append(f"- You fight {trials.foe_of(sim.state).name}, and nobody has moved yet.")
    elif results:
        for payload in results:
            final = final_outcome(sim.events, str(payload.get("check_id")))  # A reroll binds (D-059).
            outcome = trial or _OUTCOME_WORDS.get(str(final), "an unclear result")
            stakes = str(payload.get("stakes") or "your attempt")
            parts.append(f"- {stakes}: {outcome}{step_result(sim.events, str(payload.get('check_id')))}.")
        if any(t == "trial_step" for t, _ in sim.events):
            parts.append(f"- {trials.standing(sim.state, sim.rules.data) or 'The Trial is over'}")
        if fought := next((p for t, p in sim.events if t == "trial_resolved" and p.get("fought")), None):
            won = fought["result"] == "ascend"
            parts.append(f"- The Trial is over, and you {'passed' if won else 'did not pass'}")
    elif any(t not in UNSEEN for t, _ in sim.events):
        parts.append("- The Ledger kept the changes already made. Look at it before your next move.")
    else:
        parts.append("- Nothing has changed yet. Try again, or try something else.")
    return "\n".join(parts)
