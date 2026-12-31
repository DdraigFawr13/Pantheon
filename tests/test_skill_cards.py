"""Skill cards and fight choices say what the rules do (D-211 S2, docs/specs/ability-text.md).

A card's words are checked against the engine: every attack, block and heal by one use of it, and the
effects that last by a fight played turn by turn.
"""

import re
from typing import Any, get_args

import pytest

from pantheon.engine import casting, effects, foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import resolve_exchange
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import Creature, Fight, Foe, GameState, HeldTalent
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.traits import rolled_stat, skill_data
from pantheon.ui.cli import cards, fight_cards, glossary, skill_cards
from pantheon.world.schemas import EffectKind
from tests.engine.test_magic import force  # The fixture is imported so pytest finds it here.
from tests.test_rules_cards import BANNED, DATA, check_text, somebody
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]

FORM_MOVES = {
    **dict.fromkeys(effects.HIT_FORMS, "attack"),
    **dict.fromkeys(("ward", "guard", "wall"), "guard"),
    **dict.fromkeys(("mend", "bind", "sense"), "cast"),
    "move": "flee",
}
ROWS = {s.id: s for s in DATA.skills_on(True) if not s.cut}  # `somebody` is on the affinity rules (D-216).
EVERY = {i: c for i in ROWS if (c := skill_cards.skill_card(somebody(), DATA, i)) is not None}
CARDS = {i: c for i, c in EVERY.items() if i not in skill_cards.whole_cards()}  # The ones made from data.
OWN = {i for i in CARDS if any((e := DATA.effect_of(x)) and e.kind == "own" for x in ROWS[i].effects)}
OUTCOMES = {o: cards.OUTCOME_NAMES[o.value] for o in Outcome}


def foe(n: int = 1, intent: str = "strike", hits: int = 60, **more: Any) -> Foe:
    return Foe(id=f"f{n}", name=f"Foe {n}", tier=1, threat="standard", hits_left=hits, intent=intent, **more)


def facing(skill: str | None, *foes: Foe, **more: Any) -> Simulation:
    """A fight on the affinity rules against foes that last, with what the skill may need."""
    state = somebody(skills={skill: 1} if skill else {}, wounds=30, created=True)
    state.fight = Fight(foes=list(foes or (foe(), foe(2), foe(3))), **more)
    return Simulation(state, RngStreams.from_seed(1), CANON, 1)


def use(sim: Simulation, skill: str | None, outcome: Outcome | None, move: str = "", stat: str = "") -> None:
    """The move made at this result, on the stat its skill rolls or on `stat`."""
    row = skill_data(sim.state, DATA, skill)
    how = move or FORM_MOVES[str(row.form)]  # type: ignore[union-attr]
    resolve_exchange(
        sim, how, "f1", outcome, row, stat=stat or rolled_stat(sim.state, DATA, skill, "vigor", how)
    )


def lost_hp(sim: Simulation, since: int) -> int:
    hurt = [p for t, p in sim.events[since:] if t == "effect_applied" and p["kind"] == "damage"]
    return sum(p["amount"] for p in hurt)


def results(card: cards.Card) -> dict[str, str]:
    """Each result's text by its name, marks off."""
    rows = card["rolls"]["rows"]
    return {n: cards.plain(text) for k, text in rows for n in re.split(r", | or ", k)}


def text_of(skill: str, sim: Simulation) -> str:
    made = skill_cards.skill_card(sim.state, DATA, skill)
    assert made is not None
    return cards.as_text(made).replace("\u00a0", " ")


# Every skill ------------------------------------------------------------------------------------------------


def test_d211_every_skill_has_a_card_in_plain_words_or_is_listed_for_one_by_hand() -> None:
    state = somebody()
    for card in CARDS.values():
        check_text(card, state)
    left = {i: skill_cards.by_hand(state, DATA, s) for i, s in ROWS.items() if i not in EVERY}
    assert all(left.values())
    # A skill made only of ordinary effects gets its card with no extra work.
    kinds = {i: {DATA.effect_of(e).kind for e in s.effects} for i, s in ROWS.items()}  # type: ignore[union-attr]
    plain = {"no fight rule", "path"}
    assert not [
        i for i, why in left.items() if kinds[i] and not kinds[i] & {"own", "story"} and why not in plain
    ]


def test_d211_every_effect_kind_has_a_sentence() -> None:
    """A new kind needs its pattern in `skill_cards.LINES` before a skill can use it."""
    assert set(skill_cards.LINES) == set(get_args(EffectKind))


def test_d211_every_attack_card_says_the_hp_the_engine_takes(uncounted: None) -> None:
    """Each attack with each result, on a foe with nothing on it: HP from every foe, and conditions. It rolls
    a stat that isn't the best one, so a card that shows another stat's damage fails."""
    told, one = 0, foe_hp.hit(facing(None).state, DATA, "vigor")
    assert one != foe_hp.hit(facing(None).state, DATA)
    for skill in (i for i in CARDS if ROWS[i].form in effects.HIT_FORMS):
        words = cards.as_text(skill_cards.rule_card(facing(skill).state, DATA, ROWS[skill], "vigor"))
        base = int(re.search(r"The foe you choose loses (\d+) HP", words)[1])  # type: ignore[index]
        others = re.search(rf"- (One|\d+) other foes? loses? {one} HP", words)
        extra = 0 if others is None else 1 if others[1] == "One" else int(others[1])
        for outcome, first in zip(Outcome, (0, one, base, base + one), strict=True):
            sim = facing(skill)
            use(sim, skill, outcome, stat="vigor")
            assert sim.state.fight is not None
            source = {"chain", "tie", "throw"}
            hits = [p for t, p in sim.events if t == "foe_hit" and p.get("source") not in source]
            lost = sum(p["damage"] for p in hits if p["foe"] == "f1" and "source" not in p)
            if skill in OWN and outcome in (Outcome.TRIUMPH, Outcome.SUCCESS):
                assert lost == first or (lost > first and "more HP" in words), (skill, outcome, lost)
            else:
                assert lost == first, (skill, outcome)
            clean = outcome in (Outcome.TRIUMPH, Outcome.SUCCESS)
            bolts = [p["damage"] for p in hits if p.get("source") == "bolt"]
            assert bolts == [one] * (min(extra, 2) if clean else 0), skill
            on = [p for t, p in sim.events if t == "condition_applied" and p["foe"] == "f1"]
            assert clean or not on, (skill, "a costly result does nothing else")
            for p in on:
                name = DATA.condition_of(p["condition"]).name.capitalize()  # type: ignore[union-attr]
                assert f"{name} {skill_cards.span(p['exchanges'])}" in words, (skill, p)
        told += 1
    assert told > 300


def test_d211_every_block_card_says_how_much_it_stops(uncounted: None) -> None:
    for skill in (i for i in CARDS if ROWS[i].form in ("ward", "guard", "wall") and "rolls" in CARDS[i]):
        for outcome, name in OUTCOMES.items():
            sim = facing(skill)
            use(sim, skill, outcome)
            block = next(p["block_percent"] for t, p in sim.events if t == "form_applied")
            said = results(skill_cards.skill_card(sim.state, DATA, skill) or {})[name].replace("\u00a0", " ")
            assert said == ("You take no damage" if block == 100 else f"You take {block} % less damage"), (
                skill
            )


def test_d211_every_healing_card_heals_what_it_says() -> None:
    for skill in (i for i in CARDS if ROWS[i].form == "mend"):
        words = text_of(skill, facing(skill))
        full = int(re.search(r"[Yy]ou heal (\d+) HP", words)[1])  # type: ignore[index]
        part = int(re.search(r"at a cost: .*?[Yy]ou heal (\d+) HP", words)[1])  # type: ignore[index]
        for outcome, worth in (
            (Outcome.SUCCESS, full),
            (Outcome.SUCCESS_AT_COST, part),
            (Outcome.FAILURE, 0),
        ):
            sim = facing(skill, foe(intent="guard"))
            use(sim, skill, outcome)
            healed = [
                p["amount"] for t, p in sim.events if t == "effect_applied" and p.get("source") == "mend"
            ]
            assert sum(healed) == worth, (skill, outcome)


# Effects that last, turn by turn ----------------------------------------------------------------------------


def _turns(sim: Simulation, n: int) -> list[int]:
    """HP the foes take in each of the next `n` turns, while the character does nothing."""
    took = []
    for _ in range(n):
        assert sim.state.fight is not None
        for f in sim.state.fight.standing:
            f.intent = "strike"
        sim.state.wounds, begun = 10, len(sim.events)
        use(sim, None, None, "item")
        took.append(lost_hp(sim, begun))
    return took


def _first(kind: str, *forms: str, **params: Any) -> str:
    """A carded skill of these forms whose only effect is of this kind, with these parameters."""
    for i in CARDS:
        rows = [DATA.effect_of(e) for e in ROWS[i].effects]
        found = rows[0] if len(rows) == 1 and ROWS[i].form in forms else None
        if found and found.kind == kind and params.items() <= found.params.items():
            return i
    raise AssertionError(kind)


def _length(line: str) -> int:
    """The turns a line's span counts, this one among them."""
    if found := re.search(r"this turn and the next (\d+) turns", line, re.I):
        return int(found[1]) + 1
    return 2 if re.search(r"this turn and next turn", line, re.I) else 1


@pytest.mark.parametrize(("kind", "params"), [("slip", {}), ("bonus", {"stat": "defence"})])
def test_d211_a_span_of_less_damage_is_as_long_as_the_card_says(kind: str, params: dict[str, Any]) -> None:
    skill = _first(kind, "ward", "guard", **params)
    sim = facing(skill, foe())
    words = next(line for line in text_of(skill, sim).splitlines() if "damage to you" in line)
    usual = _turns(facing(None, foe()), 1)[0]
    use(sim, skill, Outcome.SUCCESS)
    took, n = _turns(sim, 5), _length(words)
    assert [t < usual for t in took] == [True] * (n - 1) + [False] * (6 - n), (words, took)
    if kind == "bonus":
        less = int(re.search(r"about (\d+) HP", words)[1])  # type: ignore[index]
        assert n == 1 or abs(usual - took[0] - less) <= 1 or took[0] == 0
    else:
        assert took[: n - 1] == [0] * (n - 1)


def _hp_by_turn(sim: Simulation, skill: str, n: int, outcome: Outcome = Outcome.SUCCESS) -> list[int]:
    """HP foes lose in the turn the skill is used and in each after it."""
    lost = []
    for turn in range(n):
        assert sim.state.fight is not None
        for f in sim.state.fight.standing:
            f.intent = "strike"
        sim.state.wounds, begun = 10, len(sim.events)
        use(sim, *((skill, outcome) if not turn else (None, None, "item")))
        lost.append(sum(p["damage"] for t, p in sim.events[begun:] if t == "foe_hit"))
    return lost


@pytest.mark.parametrize("kind", ["retaliate", "summon"])
def test_d211_damage_that_comes_each_turn_comes_as_often_as_the_card_says(kind: str) -> None:
    skill = _first(kind, "ward", "guard")
    sim = facing(skill, foe())
    line = next(x for x in text_of(skill, sim).splitlines() if x.startswith("- ") and "loses" in x)
    n, each = _length(line), int(re.search(r"loses (\d+) HP", line)[1])  # type: ignore[index]
    assert _hp_by_turn(sim, skill, 6) == [each] * n + [0] * (6 - n), line


def test_d211_a_trap_works_once_in_its_turns_and_leaves_what_it_says() -> None:
    """Every trigger: its hits, and whether its condition still does anything after the turn it is put on."""
    seen = 0
    for skill in CARDS:
        rows = [DATA.effect_of(e) for e in ROWS[skill].effects]
        trap = next((r for r in rows if r and r.kind == "trigger" and r.params["on"] == "struck"), None)
        if trap is None or ROWS[skill].form not in ("ward", "guard"):
            continue
        sim = facing(skill, foe())
        line = next(
            x for x in text_of(skill, sim).splitlines() if x.startswith("- The first foe that attacks")
        )
        use(sim, skill, Outcome.FAILURE)
        assert sim.state.fight is not None
        on, name = sim.state.fight.foes[0].conditions, str(trap.params.get("condition", ""))
        left = on.get(name, 0)
        known = DATA.condition_of(name)
        if known is None:
            continue
        seen += 1
        turns = left + 1 if known.effect == "lose_hit" else left
        said = re.search(rf"is {known.name} for (?:the )?(\d+)?", line, re.I)
        assert (said is None) == (turns == 0), (skill, line, left)
        if said is not None and "rest of the fight" not in line:
            assert int(said[1] or 1) == turns, (skill, line, left)
    assert seen > 10


def test_d211_healing_over_turns_and_a_second_life_match_the_card() -> None:
    skill = _first("regrow", "ward", "guard")
    sim = facing(skill, foe(intent="guard"))
    line = next(x for x in text_of(skill, sim).splitlines() if "You heal" in x)
    each, n = int(re.search(r"heal (\d+) HP", line)[1]), _length(line)  # type: ignore[index]
    healed = []
    for turn in range(5):
        assert sim.state.fight is not None
        sim.state.fight.foes[0].intent = "guard"
        begun = sim.state.wounds
        use(sim, *((skill, Outcome.SUCCESS) if not turn else (None, None, "item")))
        healed.append(begun - sim.state.wounds)
    assert healed == [each] * n + [0] * (5 - n), line
    skill = _first("trigger", "ward", "guard", on="downed")
    for spare in (1, -10):  # Above what it leaves, and below.
        sim = facing(skill, *(foe(n) for n in range(1, 7)))
        left = int(re.search(r"left with (\d+) HP", text_of(skill, sim))[1])  # type: ignore[index]
        use(sim, skill, Outcome.SUCCESS)
        assert sim.state.fight is not None
        for f in sim.state.fight.standing:
            f.intent = "strike"
        sim.state.wounds = sim.state.max_hp - left - spare
        use(sim, None, None, "item")
        assert not sim.state.downed and sim.state.hp == min(left, left + spare)


# The choices in a fight -------------------------------------------------------------------------------------


def _choice(sim: Simulation, move: str, skill: str | None = None, target: str = "f1", **more: Any) -> Any:
    check = {"move": move, "skill": skill, "target": target, "stat": "vigor", **more}
    return fight_cards.fight_card(sim.state, CANON, check)


def test_d211_a_fight_choice_names_what_each_foe_loses_and_who_still_attacks() -> None:
    sim = facing("all_teeth", foe(hits=9), foe(2, "guard", 1), counts={"icicle": 2})
    said = results(_choice(sim, "attack", "all_teeth"))
    assert said["Triumph"] == (
        "Foe 1 loses 148 HP (167 left) and can't attack you this turn. You use up 2 icicles. "
        "No foe attacks you this turn."
    )
    assert said["Success at a cost"] == "Foe 1 loses 37 HP (278 left). Foe 1 still attacks you."
    assert said["Failure"] == "No foe loses HP. Foe 1 still attacks you."
    assert _choice(sim, "attack", target="f2")["does"] == ["Foe 2 is [[blocking|blocking]] this turn."]
    assert results(_choice(sim, "attack", target="f2"))["Success"].startswith("No foe loses HP.")
    assert sim.state.fight is not None and sim.state.fight.counts == {
        "icicle": 2
    }  # Nothing is used by looking.


def test_d211_every_fight_choice_reads_plainly_and_agrees_with_the_commit(uncounted: None) -> None:
    """Every carded skill in a fight; an attack's words against the same attack made."""
    for skill in EVERY:
        if ROWS[skill].form in (None, "shape"):  # For life outside fights: never a choice in one.
            continue
        move, sim = FORM_MOVES[str(ROWS[skill].form)], facing(skill)
        card = _choice(sim, move, skill)
        assert card is not None, skill
        text = cards.as_text(card)
        assert not (found := BANNED.search(text)), (skill, found, text)
        glossary.meanings(sim.state, DATA, [card])
        if move == "attack" and "rolls" in card:  # Final Mercy never rolls: its own test plays it.
            said = results(card)["Success"]
            use(sim, skill, Outcome.SUCCESS)
            at_once = (None, "chain", "carry", "tie")  # The turn's end is not the attack.
            whole = {"trample", "touch_of_the_grave", "send_it_home"}  # Their rules' hits are the attack.
            mine = ROWS[skill].name if skill in whole else None
            hits = [p for t, p in sim.events if t == "foe_hit"]
            hits = [p for p in hits if p.get("source") in at_once or (mine and p.get("tag") == mine)]
            lost = sum(p["damage"] for p in hits if p["foe"] == "f1")
            assert (
                f"Foe 1 loses {lost} HP" in said
                if lost
                else "Foe 1 loses no HP" in said or "No foe loses" in said
            ), (skill, said, hits)


def test_d211_a_card_written_whole_is_the_one_a_fight_shows(uncounted: None) -> None:
    """Every bullet of the skill's own card stands on its fight choice too."""
    for skill in skill_cards.whole_cards():
        if ROWS[skill].form == "shape":  # For life outside fights.
            continue
        sim = facing(skill)
        rolls = rolled_stat(sim.state, DATA, skill, "vigor", FORM_MOVES[str(ROWS[skill].form)])
        there = skill_cards.rule_card(sim.state, DATA, ROWS[skill], rolls)
        card = _choice(sim, FORM_MOVES[str(ROWS[skill].form)], skill)
        assert set(there["does"]) <= set(card["does"]), skill


def test_d211_other_moves_have_their_four_results_and_a_move_with_more_keeps_its_line() -> None:
    sim = facing(None, foe(hits=2), foe(2))
    sim.state.creatures["foe-1"] = Creature(name="Foe 1", tier=1)
    for move in ("guard", "flee", "study", "settle"):
        card = _choice(sim, move)
        assert len(results(card)) == 4 and not BANNED.search(cards.as_text(card)), move
    assert results(_choice(sim, "settle"))["Triumph"] == "Foe 1 gives up. Foe 2 still attacks you."
    assert _choice(sim, "attack", talent=True) is None and _choice(sim, "attack", weave=["spread"]) is None
    state: GameState = sim.state.model_copy(update={"fight": None})
    assert fight_cards.fight_card(state, CANON, {"move": "attack", "target": "f1"}) is None


def test_d211_a_talent_that_makes_conditions_last_shows_on_the_card() -> None:
    longer = next(t for t in DATA.talents.talents if t.kind == "lingering")
    state = somebody(talents=[HeldTalent(id=longer.id)])
    card = skill_cards.skill_card(state, DATA, "rime_dart")
    assert (
        card is not None and "The foe is [[chilled|Chilled]] this turn and the next 2 turns." in card["does"]
    )


# A spell cast over two turns (D-210) ------------------------------------------------------------------------

LONG = sorted(i for i, s in ROWS.items() if s.long is not None)


def test_d210_a_card_has_a_line_for_each_turn_of_a_long_version() -> None:
    carded = [i for i in LONG if i in CARDS]
    assert carded
    for skill in carded:
        text, row = cards.as_text(CARDS[skill]), ROWS[skill].long
        assert row is not None
        me = somebody()
        rolls = rolled_stat(me, DATA, skill, "")  # What it does at once is not rolled for.
        turns = ("Long version, turn 1: ", "Long version, turn 2: ")
        lands = skill_cards.in_own_hp(me, DATA, row.lands.says, rolls)
        for line in (*turns, skill_cards.in_own_hp(me, DATA, row.casting.says), lands):
            assert cards.plain(line).replace(" %", "\u00a0%") in text


@pytest.mark.parametrize("skill", LONG)
def test_d210_the_choice_to_finish_says_what_the_commit_does(skill: str, force: Any) -> None:
    move = FORM_MOVES[str(ROWS[skill].form)]
    first = facing(skill)
    first.state.wounds = 0  # A price in HP leaves enough to stand through the first turn.
    begun = _choice(first, move, skill, long="begin")
    assert "rolls" not in begun and len(begun["does"]) == 3
    assert apply_tool(first, "fight_move", _args(move, skill, long="begin")).accepted
    for outcome in Outcome:
        sim = Simulation(first.state, RngStreams.from_seed(1), CANON, 2)
        card = _choice(sim, move, skill, long="finish")
        assert not BANNED.search(cards.as_text(card))
        glossary.meanings(sim.state, DATA, [card])
        said, spell = results(card)[OUTCOMES[outcome]], casting.building(sim.state)
        assert spell is not None and sim.state.fight is not None
        before = {f.id: f.hits_left for f in sim.state.fight.foes}
        force(outcome)
        assert apply_tool(sim, "fight_move", _args(move, skill, long="finish", target="f1")).accepted
        landed = [p for t, p in sim.events if t == "foe_hit" and p.get("source") == "long"]
        for n in (1, 2, 3):
            lost = sum(p["damage"] for p in landed if p["foe"] == f"f{n}")
            assert (f"Foe {n} loses {lost} HP" in said) is bool(lost), (outcome, said, before)
        hurt = bool(lost_hp(sim, 0))
        strays = "Dreaming" in said  # Each attack may miss, and the word's popup says how often.
        assert hurt is ("still attack" in said) or strays, (outcome, said)


def _args(move: str, skill: str | None = None, **more: Any) -> dict[str, Any]:
    return {"move": move, "stat": "vigor", **({"skill": skill} if skill else {}), **more}


def test_d210_another_choice_says_what_it_does_to_the_spell() -> None:
    sim = facing("noonfall")
    assert apply_tool(sim, "fight_move", _args("attack", "noonfall", long="begin")).accepted
    assert _choice(sim, "guard")["does"][0] == "You keep casting Sunburst. No attack can end it this turn."
    assert _choice(sim, "attack")["does"][0] == "You give up Sunburst. You get 8 mana back."
    hidden = facing("noonfall", ambush=True)
    said = _choice(hidden, "attack", "noonfall", long="begin")
    assert "happens this turn" in said["does"][0] and "used up" in results(said)["Failure"]


def test_skill_finder_uses_the_actual_actions_and_purposes() -> None:
    for skill, expected in (
        ("held_edge", {"Defend"}),
        ("mana_blade", {"Attack", "Open"}),
        ("study_an_item", {"Sense", "Find", "Persuade"}),
        ("x_cutpurse_lift", {"Control", "Open"}),
    ):
        assert set(skill_cards.skill_uses(DATA, ROWS[skill])) == expected


def test_companion_and_cleanse_filters_follow_the_rules() -> None:
    for name in ("mana_to_health", "call_them_back", "side_by_side"):
        assert "Companion" in skill_cards.skill_uses(DATA, ROWS[name])
    for name in ("mending_tide", "end_all_curses", "clean_hands"):
        assert "Cleanse" in skill_cards.skill_uses(DATA, ROWS[name])
    assert "Cleanse" not in skill_cards.skill_uses(DATA, ROWS["mana_to_health"])
