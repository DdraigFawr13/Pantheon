"""The card under each fight choice: only what the move does now (D-211 S2, docs/specs/ability-text.md).

An attack's results come from the commit's own code, run on a copy of the fight for each of the four results
(`combat.foretell`, GAME-02), so they name these foes and count everything that applies. The other moves use
the lines of the skill's own card (`skill_cards.py`). A move it can't word yet gives None, and the choice
keeps its old line (`words.move_rule`) until S3.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import ally_parts, effects, grudges, rare_foes, settle
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import blow_percent, foretell, would_answer
from pantheon.engine.companion import full_hits
from pantheon.engine.magic import guarding, size_of
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rules
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import Card, card, chances, listed
from pantheon.ui.cli.skill_cards import (
    BLOCKS,
    LINES,
    Use,
    block_results,
    by_hand,
    condition_word,
    hits_word,
    in_use,
    lines,
    skill_card,
    span,
)
from pantheon.world.schemas import GameData, Skill

CLEAN = "On a Triumph or a Success, "
SAY = "Your [[roll|roll]] decides what happens:"
# What else a move may call on: such a move does more than its skill, so its old line stays.
CALLS = ("rare", "weave", "talent", "trait", "choice", "pay_with_hp", "pay_with_stamina", "pay_with_coin")
# An attack's effects that outlast it: its results, worked out for this turn, don't show them.
LASTING = ("bonus", "tether", "tie")


def fight_card(state: GameState, rules: Rules, check: dict[str, Any] | None) -> Card | None:
    """What a suggested fight move does now, or None when its old line must stand."""
    if state.fight is None or not check or "move" not in check or any(check.get(c) for c in CALLS):
        return None
    data, move = rules.data, str(check["move"])
    skill = skill_data(state, data, check.get("skill"))
    if skill is None and check.get("skill"):
        return None
    if (
        skill is not None
        and by_hand(state, data, skill)
        and not (skill.form == "sense" and not skill.effects)
    ):
        return None
    foe = next((f for f in state.fight.standing if f.id == check.get("target")), None)
    made: Card | None = None
    if move == "attack" and foe is not None:
        made = _attack(state, rules, foe, skill)
    elif move == "guard":
        made = _block(state, data, skill)
    elif move == "flee":
        made = _run(state, data, skill)
    elif move == "cast" and skill is not None:
        made = _cast(state, data, skill, foe)
    elif move in ("study", "settle") and foe is not None:
        made = _study(state, data, foe) if move == "study" else _settle(state, data, foe)
    note = rare_foes.move_note(state, data, move, skill.form if skill is not None else None)
    return None if note else made


# Who does what ----------------------------------------------------------------------------------------------


def _attackers(state: GameState, data: GameData) -> list[Foe]:
    return [f for f in state.fight.standing if blow_percent(state, data, f) > 0] if state.fight else []


def _still(foes: Sequence[Foe]) -> str:
    if not foes:
        return "No foe attacks you this turn."
    return f"{listed([f.name for f in foes])} still attack{'s' if len(foes) == 1 else ''} you."


def _ally(state: GameState, data: GameData, skill: Skill | None) -> list[str]:
    """What a good result does for the companion now, from the same row as the commit."""
    due = ally_parts.due(state, data, skill)
    if due is None:
        return []
    rule, ally, _ = due
    name, n = ally.name, rule.blows
    back = min(rule.hits, full_hits(data, ally) - ally.hits_left)
    attacks = "the next attack" if n == 1 else f"each of the next {n} attacks"
    turns = span(rule.exchanges)
    said = {
        "mend": f"{name} gets {hits_word(back)} back",
        "raise": f"{name} gets up again with {hits_word(rule.hits)}, but is still hurt after the fight",
        "shield": f"{attacks} on {name} takes 1 hit fewer",
        "take": f"you take {rule.percent} % of the damage of {attacks} on {name}, and {name} takes none",
        "steady": f"{name}'s rolls get {chances(rule.amount)}, {turns}",
        "sharpen": f"{name}'s attacks take 1 more hit, {turns}",
        "again": f"{name} makes one more move this turn",
    }
    return [f"{CLEAN}{said[rule.part]}."] if rule.part in said else []


# An attack --------------------------------------------------------------------------------------------------


def _attack(state: GameState, rules: Rules, foe: Foe, skill: Skill | None) -> Card:
    data = rules.data
    rolls = {o.value: _after(state, rules, foe, o, skill) for o in Outcome}
    does = []
    if skill is not None:
        use = in_use(state, data, skill)
        for a in use.acts:
            kept = a.kind in LASTING or a.kind == "steal"
            does += LINES["bonus" if a.kind == "steal" else a.kind](use, a) if kept else []
    now = [f"{foe.name} is [[blocking|blocking]] this turn."] if guarding(data, foe) else []
    does = [CLEAN + line[0].lower() + line[1:] for line in does]
    return card("", [*now, *does, *_ally(state, data, skill)], (SAY, rolls))


def _after(state: GameState, rules: Rules, target: Foe, outcome: Outcome, skill: Skill | None) -> str:
    """One result of an attack, from the difference it makes to the fight."""
    after, attacking = foretell(state, rules, target.id, outcome, skill)
    data, was, now = rules.data, state.fight, after.fight
    assert was is not None and now is not None
    could = {f.id for f in _attackers(state, data)}
    later = {f.id: f for f in now.foes}
    said, lost = [], [f for f in was.standing if later[f.id].hits_left < f.hits_left]
    for foe in sorted(was.standing, key=lambda f: f.id != target.id):
        does = _befalls(data, foe, later[foe.id])
        if later[foe.id].hits_left and foe.id in could and not attacking.get(foe.id):
            does.append(
                "does no damage with its attack" if foe.id in attacking else "can't attack you this turn"
            )
        if does:
            said.append(f"{foe.name} {listed(does if foe in lost else ['loses no hits', *does])}.")
    said = [*(said or ["No foe loses a hit."]), *_mine(state, after, data)]
    if not now.standing:
        return " ".join([*said, "No foe is left."])
    if not any(attacking.values()) and (could & set(attacking) or {f.id for f in now.standing} <= could):
        return " ".join(said)  # Said above, foe by foe.
    return " ".join([*said, _still([f for f in now.standing if attacking.get(f.id)])])


def _befalls(data: GameData, foe: Foe, later: Foe) -> list[str]:
    does = [f"loses {hits_word(foe.hits_left - later.hits_left)}"] if later.hits_left < foe.hits_left else []
    if later.hits_left <= 0:
        return [*does, "is out of the fight"]
    for name, turns in later.conditions.items():
        if turns > foe.conditions.get(name, 0):
            does.append(f"is {condition_word(data, name)} {span(turns)}")
    return does + [
        f"is no longer {condition_word(data, name)}"
        for name, turns in foe.conditions.items()
        if turns > 0 and later.conditions.get(name, 0) <= 0
    ]


def _mine(state: GameState, after: GameState, data: GameData) -> list[str]:
    """What the attack does to the character: health, a shell, a helper and what a skill builds up."""
    was, now = state.fight, after.fight
    assert was is not None and now is not None
    said, healed = [], state.wounds - after.wounds
    if healed:
        said.append(f"You {'heal' if healed > 0 else 'lose'} {abs(healed)} HP.")
    if was.shell is not None and now.shell is None:
        said.append("You lose your [[shell|shell]].")
    if was.body is not None and now.body is None:
        said.append(f"Your {was.body.name} is gone.")
    for kind in {**was.counts, **now.counts}:
        moved, row = now.counts.get(kind, 0) - was.counts.get(kind, 0), data.counts[kind]
        if moved:
            words = f"[[count_{kind}|{row.one if abs(moved) == 1 else row.name.lower()}]]"
            said.append(f"You {'get' if moved > 0 else 'use up'} {abs(moved)} {words}.")
    ground = now.ground.id if now.ground is not None else None
    if ground != (was.ground.id if was.ground is not None else None):
        named = f"[[ground_{ground}|{data.grounds[ground].name.lower()}]]" if ground else "plain ground"
        said.append(f"The fight is now on {named}.")
    return said


# The other moves --------------------------------------------------------------------------------------------


def _now(state: GameState, data: GameData, use: Use) -> list[str]:
    """What the skill would find now: what is built up, a helper, a shell, and a foe it can answer."""
    fight, said = state.fight, []
    assert fight is not None
    for a in use.acts:
        if a.kind == "charge" and a.params.get("on") != "hurt":
            said.append(f"You have {fight.counts.get(str(a.params['count']), 0)} now.")
        elif a.kind in ("mend_body", "spend_body") and (
            fight.body is None or fight.body.effect != a.params["of"]
        ):
            said.append(f"You have no {a.params['noun']} now.")
        elif a.kind == "shell" and fight.shell is not None:
            said.append(f"You have a shell of {fight.shell.hp} HP now.")
        elif a.kind == "stance":
            on = next((e for e in fight.self_effects if e.kind == "stance" and e.effect == a.effect.id), None)
            said += [f"Now: {on.name}."] if on is not None else []
        elif a.kind == "undo":
            back = 0 if fight.undone else min(fight.lost_last, state.wounds)
            said.append(f"That is {back} HP now.")
        elif a.kind == "answer":
            _, foe = would_answer(state, data, use.skill)
            said.append(
                f"{foe.name} is about to make such an attack now."
                if foe
                else "No foe is about to make such an attack now."
            )
    return said


def _block(state: GameState, data: GameData, skill: Skill | None) -> Card | None:
    if skill is not None and skill.form not in BLOCKS:
        return None
    say = "You block this turn's attacks. Your [[roll|roll]] decides how much:"
    if skill is None:
        return card("", [], (say, block_results(state, data, None)))
    use, made = in_use(state, data, skill), skill_card(state, data, skill.id)
    assert made is not None
    return _bare(made, [*_now(state, data, use), *_ally(state, data, skill)])


def _bare(made: Card, more: Sequence[str] = ()) -> Card:
    """A skill's card without what the choice shows already: its first line, cost and times."""
    return {
        "lead": "",
        "does": [*made["does"], *more],
        **({"rolls": made["rolls"]} if "rolls" in made else {}),
    }


def _run(state: GameState, data: GameData, skill: Skill | None) -> Card | None:
    attackers = _attackers(state, data)
    if skill is not None and skill.form != "move":
        return None
    if skill is not None and effects.is_step(data, skill):
        use, made = in_use(state, data, skill), skill_card(state, data, skill.id)
        assert made is not None
        safe = use.has("slip") or use.has("extra_move")
        return _bare(made, [*_now(state, data, use), *([] if safe else [_still(attackers)])])
    if effects.sure_flee(state, data, skill) or grudges.in_fight(state) is not None:
        does = lines(in_use(state, data, skill)) if skill is not None else []
        return card("", ["You get out of the fight. It always works. You don't roll for it.", *does])
    stay = "You stay in the fight. " + _still(attackers)
    gone = "You get out of the fight."
    return card("", [], (SAY, {o.value: stay if o is Outcome.FAILURE else gone for o in Outcome}))


def _cast(state: GameState, data: GameData, skill: Skill, foe: Foe | None) -> Card | None:
    fight, attackers = state.fight, _attackers(state, data)
    assert fight is not None
    if skill.form == "mend":
        made = skill_card(state, data, skill.id)
        assert made is not None
        spare = [f"You are missing {state.wounds} HP now, so you can't heal more than that."]
        return _bare(made, [*spare, *_ally(state, data, skill), _still(attackers)])
    if foe is None:
        return None
    if skill.form == "bind":
        made = skill_card(state, data, skill.id)
        assert made is not None
        again = foe.id in fight.held_last
        note = [f"{foe.name} stopped being Held last turn, so this can't make it Held now."] if again else []
        others = [f for f in attackers if f.id != foe.id]
        more = [_still(others)] if others else []
        return _bare(made, [*note, *_ally(state, data, skill), *more])
    if skill.form == "sense":
        bonus = size_of(state, data, skill.id)["sense_bonus"]
        good = f"For the rest of the fight, all your rolls against {foe.name} get {chances(bonus)}."
        rolls = {
            o.value: good if o in (Outcome.TRIUMPH, Outcome.SUCCESS) else "Nothing happens" for o in Outcome
        }
        return card("", [*_ally(state, data, skill), _still(attackers)], (SAY, rolls))
    return None


def _study(state: GameState, data: GameData, foe: Foe) -> Card:
    learn = f"You learn something about {foe.name}."
    rolls = {o.value: "You learn nothing" if o is Outcome.FAILURE else learn for o in Outcome}
    why = f"Once you know enough, your rolls against foes like {foe.name} get more chances to succeed."
    return card("", [why, _still(_attackers(state, data))], (SAY, rolls))


def _settle(state: GameState, data: GameData, foe: Foe) -> Card:
    """The settle roll (`engine/settle.py`): each result but a failure takes hits as an attack would."""
    attackers = _attackers(state, data)
    others = [f for f in attackers if f.id != foe.id]
    rolls = {}
    for o, passes in settle.PASSES.items():
        n, good = min(passes, foe.hits_left), o in (Outcome.TRIUMPH, Outcome.SUCCESS)
        out = n >= foe.hits_left
        does = [f"loses {hits_word(n)}"] if n else ["loses no hits"]
        does += ["gives up"] if out else []
        does += ["can't attack you this turn"] if good and not out and foe in attackers else []
        rolls[o.value] = f"{foe.name} {listed(does)}. {_still(others if good or out else attackers)}"
    why = (
        f"You don't fight {foe.name}. You talk to it, calm it, trick it or scare it. With 0 hits left it "
        "gives up: you get as much experience as for beating it, but there is no body to search."
    )
    return card("", [why], (SAY, rolls))
