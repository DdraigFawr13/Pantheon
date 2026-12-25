"""Cards say what a foe loses in HP, not in hits (D-222, MF9.S4; docs/specs/ability-text.md)."""

import re
from typing import Any

import pytest

from pantheon.engine import foe_hp
from pantheon.ui.cli import (
    cards,
    class_cards,
    glossary,
    oath_cards,
    path_cards,
    rare_cards,
    skill_cards,
    talent_cards,
)
from pantheon.world.schemas import Talent
from tests.test_rules_cards import DATA, TALENTS, somebody
from tests.test_skill_cards import EVERY, ROWS

# "2 hits", "more hits", "a hit": hits as an amount. "It hits another foe" and "hit harder" are no amounts.
COUNTED = re.compile(
    r"\b(\d+|one|two|a|an|no|any|many|more|fewer|fewest|less|most|last|first|extra|saved|usual|these|those|"
    r"the|its|all|of)\s+(?:more |extra |fewer )?hits?\b"
    r"(?! (?:you|it|him|her|them|another|the|every|one|with)\b)",
    re.I,
)
# A companion's health stays a count of hits, marked where a card first says it. "Good hit" is a result.
STAYS = re.compile(
    r"\[\[(?:companion_hits|good_hit)\|[^\]]+\]\]|\bgood hits?\b|"
    r"\bcompanion\S* gets [^.]*?\bhits?\b",
    re.I,
)


def in_hits(text: str) -> list[str]:
    """Where a text counts hits against a foe."""
    said = cards.plain(STAYS.sub("this", text))
    return [said[max(0, m.start() - 50) : m.end() + 20] for m in COUNTED.finditer(said)]


def shown(card: cards.Card | None) -> str:
    """Every word of a card with its marks on."""
    if card is None:
        return ""
    rolls = card.get("rolls", {"say": "", "rows": []})
    rows = [text for _, text in (*rolls["rows"], *card.get("facts", []))]
    return "\n".join([card["lead"], *card["does"], rolls["say"], *rows])


def test_the_search_finds_hits_and_leaves_what_stays() -> None:
    for text in (
        "The foe loses 1 [[hits|hit]].",
        "It loses 2 more hits.",
        "It takes a foe's last hit.",
        "for more hits than usual",
        "the foe with the fewest hits left",
    ):
        assert in_hits(text), text
    for text in (
        "It gets 1 [[companion_hits|hit]] back.",
        "Your next [[good_hit|good hit]] makes the foe lose 20 HP.",
        "Each attack on you hits another foe instead.",
        "Hide, then hit harder once.",
    ):
        assert not in_hits(text), text


def test_no_skill_path_or_rarer_ability_counts_hits() -> None:
    state, old = somebody(), somebody(ruleset="classes")
    ours = {i: EVERY[i] for i in EVERY}
    ours |= {
        f"{s.id}, class rules": skill_cards.skill_card(old, DATA, s.id) for s in DATA.skills if s.classes
    }
    ours |= {f"path {t.id}": path_cards.path_card(state, DATA, t) for t in DATA.own_things}
    assert DATA.rare_skills is not None
    ours |= {s.id: rare_cards.rare_card(state, DATA, s.id) for s in DATA.rare_skills.skills if s.live}
    assert not {i: found for i, card in ours.items() if (found := in_hits(shown(card)))}
    pairs = {a: path_cards.both(state, DATA, a) for a in path_cards.BOTH}
    assert not {a: found for a, text in pairs.items() if (found := in_hits(text))}


def test_no_talent_class_oath_or_word_counts_hits() -> None:
    state = somebody()
    texts = {t.id: shown(talent_cards.talent_card(state, DATA, t)) for t in TALENTS}
    texts |= {c.id: shown(class_cards.class_card(state, DATA, c)) for c in DATA.classes}
    texts |= {o.id: shown(oath_cards.oath_card(state, DATA, o)) for o in DATA.oaths}
    texts |= {w: "\n".join(says(state, DATA)) for w, (_, says) in glossary.words(DATA).items()}
    del texts["companion_hits"]  # The word for what stays a count.
    assert not {i: found for i, text in texts.items() if (found := in_hits(text))}


# Which hit a card's number is -------------------------------------------------------------------------------


def _with(kind: str, *forms: str) -> str:
    """A skill of these forms with an effect of this kind."""
    return next(
        i
        for i, s in ROWS.items()
        if s.form in forms and any((e := DATA.effect_of(x)) and e.kind == kind for x in s.effects)
    )


def test_what_the_move_does_is_sized_by_the_stat_rolled_and_what_comes_later_by_the_best() -> None:
    state = somebody()
    rolled, best = foe_hp.hit(state, DATA, "vigor"), foe_hp.hit(state, DATA)
    assert rolled < best
    use = skill_cards.in_use(state, DATA, ROWS[_with("tether", "bolt", "strike")], "vigor")
    assert use.takes(1) == f"{rolled} [[hits|HP]]" and use.takes(1, later=True) == f"{best} [[hits|HP]]"
    words = cards.as_text(skill_cards.rule_card(state, DATA, use.skill, "vigor"))
    assert f"The foe you choose loses {rolled}" in words or f"loses {2 * rolled} HP" in words
    assert re.search(rf"loses ({best}|{2 * best}) HP at the end of each turn in which", words)
    assert f"loses {rolled} HP" not in cards.as_text(skill_cards.rule_card(state, DATA, use.skill))


def test_a_foe_made_to_hit_another_does_the_damage_of_its_own_tier() -> None:
    """And what a foe may have left is counted in its own size too."""
    finish = ROWS[_with("execute", "bolt", "strike")]
    long = ROWS["maze_of_doors"].long
    assert long is not None
    for tier in (1, 3):
        state = somebody(level=10 * (tier - 1) + 1)
        assert state.tier == tier
        own = DATA.combat.hit_hp_at(tier)
        said = cards.plain(skill_cards.in_own_hp(state, DATA, long.lands.says))
        assert f"another foe instead, which loses {own} HP." in said and "an attacker of your Tier" in said
        acts = skill_cards.in_use(state, DATA, finish).acts
        most = next(int(a.params["at_most"]) for a in acts if a.kind == "execute")
        words = cards.as_text(skill_cards.rule_card(state, DATA, finish))
        assert f"leaves the foe with {most * own} HP or less" in words and "for a foe of your Tier" in words


@pytest.mark.parametrize("skill", sorted(i for i, s in ROWS.items() if s.long is not None))
def test_a_long_version_says_hp_with_the_size_of_each_hit(skill: str) -> None:
    state, row = somebody(), ROWS[skill].long
    assert row is not None
    rolled, best = foe_hp.hit(state, DATA, "vigor"), foe_hp.hit(state, DATA)
    for part in (row.casting, row.lands):
        said = skill_cards.in_own_hp(state, DATA, part.says, "vigor")
        assert not in_hits(said), said
        if part.hits:
            assert f"loses {part.hits * rolled} [[hits|HP]]" in said, said
        if part.aimed:
            more = "more " if part.hits else ""
            assert f"loses {part.aimed * rolled} {more}[[hits|HP]]" in said, said
        if "at the end of each" in said and "heal" not in said:
            assert f"loses {best} [[hits|HP]] at the end of each" in said, said


def _talent(kind: str) -> Talent:
    return next(t for t in TALENTS if t.kind == kind)


def test_a_talent_says_the_damage_it_does(even_hits: None) -> None:
    state: Any = somebody()
    risky = shown(talent_cards.talent_card(state, DATA, _talent("all_or_nothing")))
    hits, times = DATA.combat.attack_hits, int(_talent("all_or_nothing").params["times"])
    assert f"The foe loses {hits['success'] * times * DATA.combat.hit_hp_at(1)} HP." in risky
