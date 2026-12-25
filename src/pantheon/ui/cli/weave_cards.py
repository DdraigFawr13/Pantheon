"""What a changed spell (a weave) gives, wherever it is listed or priced (D-232, docs/specs/ability-text.md).

A change's words are the skill cards' own (`skill_cards.LINES`), written for the skill it goes on, as the same
change does different things on an attack and on a block.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import affinity, effects
from pantheon.engine.checks import risk_band
from pantheon.engine.magic import size_of
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected
from pantheon.engine.tools import weavable, weave_takers, woven_cost
from pantheon.engine.traits import skill_data
from pantheon.ui.cli.cards import Card, as_text, card, listed, once
from pantheon.ui.cli.skill_cards import ATTACKS, LINES, healing, in_use, span
from pantheon.ui.cli.words import move_rule, weakness
from pantheon.world.schemas import GameData, Skill

NO_FIGHT_RULE = "it changes nothing in a fight. The story shows what it does."
KINDS = (  # The kinds of skill, by the word that explains them.
    (("bolt",), "[[bolt|Bolt]]"),
    (("strike",), "[[strike|Strike]]"),
    (("ward", "guard", "wall"), "[[block_skill|Ward, Guard, Wall]]"),
    (("move",), "[[move_skill|Move]]"),
    (("mend",), "[[mend|Mend]]"),
    (("bind",), "[[bind|Bind]]"),
)


def _woven(data: GameData, skill: Skill, ids: Sequence[str]) -> Skill:
    """The skill as the cast has it (`traits.skill_data` during the move)."""
    return skill.model_copy(update={"effects": (*affinity.own_signatures(data, skill), *ids)})


def _gives(state: GameState, data: GameData, skill: Skill, ids: Sequence[str], one: str) -> str:
    """What the change `one` of a weave does on this skill."""
    use = in_use(state, data, _woven(data, skill, ids))
    act = next((a for a in use.acts if a.effect.id == one), None)
    if act is None:
        return NO_FIGHT_RULE
    kind, p = act.kind, act.params
    if kind == "condition" and p["condition"] == "held" and skill.form == "bind" and not p.get("when"):
        usual = use.longer(size_of(state, data, skill.id)["condition_exchanges"])
        n = use.longer(p["exchanges"])
        if n <= usual:
            return "it adds nothing here, as the skill already holds the foe for as long."
        return f"the foe is [[held|Held]] {span(n)}."
    if kind == "bonus" and p["stat"] == "mend" and skill.form == "mend":
        more = healing(use)[0] - healing(in_use(state, data, _woven(data, skill, [])))[0]
        now = f"you heal {more} HP more with this skill." if more else "it adds nothing here."
        return " ".join([now, *LINES[kind](use, act)])
    if kind == "blood_price":
        hit = f", and the foe loses {use.more(int(p['hits']))}" if skill.form in ATTACKS else ""
        return f"you pay for the skill with HP{hit}."
    said = {
        "extra_hit": f"the foe loses {use.more(int(p.get('hits', 1)))}.",
        "ignore_guard": "if the foe is [[blocking|blocking]], that doesn't protect it.",
        "extra_move": "you then make a second move, before the foes attack.",
        "sure_flee": "you get out of the fight for certain.",
        "story": NO_FIGHT_RULE,
    }
    text = " ".join(LINES[kind](use, act)) or said[kind]
    return text[0].lower() + text[1:]


def _works(data: GameData, skill: Skill, ids: Sequence[str]) -> str:
    """Which results of the roll bring the changes."""
    kinds = {row.kind for i in ids if (row := data.effect_of(i)) is not None}
    if kinds == {"story"} or "sure_flee" in kinds:
        return ""
    these = "This happens" if len(ids) == 1 else "These happen"
    if skill.form in ATTACKS:
        worn = {row.kind for i in _woven(data, skill, ids).effects if (row := data.effect_of(i)) is not None}
        shut = skill.form == "bolt" and "extra_hit" in kinds and "ignore_guard" not in worn
        more = " If the foe is [[blocking|blocking]], it loses HP only on a Triumph." if shut else ""
        return f"{these} on a Triumph or a Success.{more}"
    if skill.form == "bind":
        return f"{these} on a Triumph or a Success."
    if skill.form == "mend":
        return f"{these} on any result but a Failure."
    if skill.form == "move" and not effects.is_step(data, skill):
        return f"{these} whatever you roll. With a change, this skill doesn't get you out of the fight."
    if skill.form == "move":
        return f"{these} without a roll."
    return f"{these} on any roll, even a Failure."


def weave_card(state: GameState, data: GameData, skill_id: str, ids: Sequence[str], cost: str) -> Card | None:
    """A priced weave: what each change gives on this skill, when, and what it costs."""
    skill = skill_data(state, data, skill_id)
    if skill is None:
        return None
    does = [
        f"{row.name}: {_gives(state, data, skill, ids, row.id)}"
        for i in ids
        if (row := data.effect_of(i)) is not None
    ]
    risk = risk_band(affinity.weave_risk(data.affinity_rules, len(ids)))
    facts = [
        ("Cost", cost or "Nothing"),
        (
            "Backlash",
            f"{risk.capitalize()}. It would cost you some HP, or leave you [[strained|Strained]] or "
            "[[exhausted|Exhausted]].",
        ),
    ]
    return card("", [w for w in (*does, _works(data, skill, ids)) if w], None, facts)


def woven_card(state: GameState, data: GameData, check: dict[str, Any] | None) -> Card | None:
    """The same for a choice or a check that waits; None when it has no weave, or can't be made now."""
    if not check or not check.get("weave"):
        return None
    try:
        cost = woven_cost(state, data, check)
    except (Rejected, ValueError):
        return None
    made = weave_card(state, data, check["skill"], sorted(check["weave"]), cost)
    weak = weakness(state, data, check, skill_data(state, data, check["skill"]))
    return once({**made, "does": [weak, *made["does"]]}) if made is not None and weak else made


def woven_choice(state: GameState, data: GameData, check: dict[str, Any] | None) -> dict[str, Any]:
    """What a fight choice with a weave shows: its price on the button and its card below it."""
    made = woven_card(state, data, check)
    if made is None or check is None:
        return {}
    risk = risk_band(affinity.weave_risk(data.affinity_rules, len(check["weave"])))
    cost = woven_cost(state, data, check)
    price = f"{cost} · backlash {risk}" if cost else f"backlash {risk}"
    return {"rule": f"{price}. {move_rule(state, data, check)}", "about": made}


def woven_lines(state: GameState, data: GameData, check: dict[str, Any]) -> list[str]:
    """What the changes give, as plain lines for a terminal; the price stands above them."""
    made = woven_card(state, data, check)
    return as_text({"lead": "", "does": made["does"]}).strip().splitlines() if made else []


def kinds_of(kind: str) -> str:
    """The kinds of skill that take a change, as the player reads them."""
    forms = effects.forms_for(kind)
    return f"{listed([words for on, words in KINDS if on[0] in forms])} skills"


def change_cards(state: GameState, data: GameData) -> dict[str, list[dict[str, Any]]]:
    """Every change each awake affinity can weave: what it gives, and which skills take it."""
    return {
        label: [{"name": name, "about": _change_card(state, data, i)} for i, name, _ in rows]
        for label, rows in weavable(state, data).items()
    }


def _change_card(state: GameState, data: GameData, effect_id: str) -> Card:
    row = data.effect_of(effect_id)
    assert row is not None
    takers = weave_takers(state, data, effect_id)
    forms = effects.forms_for(row.kind)
    plain = [f for f in ("bolt", "ward") if f in forms] or forms[:1]  # An attack's words, and a block's.
    shown = takers or [_stand_in(data, row.affinity, form) for form in plain]
    said: dict[str, list[str]] = {}
    for skill in shown:
        words = " ".join(
            [_gives(state, data, skill, [effect_id], effect_id), _works(data, skill, [effect_id])]
        )
        name = f"With {skill.name}" if takers else "On an attack" if skill.form == "bolt" else "On a block"
        said.setdefault(words.strip(), []).append(name)
    does = [f"{listed(names).replace(' With', '')}: {words}" for words, names in said.items()]
    if len(said) == 1:
        does = [words[0].upper() + words[1:] for words in said]
    has = [
        s.name
        for name in state.skills
        if (s := skill_data(state, data, name)) is not None and effect_id in affinity.own_signatures(data, s)
    ]
    yours = [f"{listed([s.name for s in takers])}."] if takers else ["None yet."]
    yours += [f"{listed(has)} always {'has' if len(has) == 1 else 'have'} it."] if has else []
    return card("", does, None, [("Goes on", f"{kinds_of(row.kind)}."), ("Your skills", " ".join(yours))])


def _stand_in(data: GameData, element: str, form: str) -> Skill:
    """A plain Common skill of a form, for the words of a change that none of the character's skills take."""
    known = next(s for s in data.skills if s.form == form and s.rarity == "common")
    return known.model_copy(update={"affinity": element, "effects": ()})
