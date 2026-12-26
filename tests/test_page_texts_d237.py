"""D-237, MF12.S2: a shard's price, a new affinity rank, a Standing, a weakness and resting skills."""

from typing import Any

import pytest

from pantheon.engine import affinity, oaths
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import weak_to
from pantheon.engine.state import Action, Shard
from pantheon.engine.timeline import Simulation, change_standing
from pantheon.engine.tools import shard_price
from pantheon.storage.db import EventRecord
from pantheon.ui.chronicle import plain as unstyled
from pantheon.ui.cli import cards, fight_cards, item_cards, shard_cards, standing_text, words
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_magic import force
from tests.engine.test_rest_skills_regions import DATA, call, refused
from tests.test_rules_cards import check_text, somebody
from tests.test_skill_cards import facing, foe, results, use
from tests.test_skills_rework_s3 import CANON
from tests.test_table_page import TABLE_PAGE, _page_function

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


def _lines(events: list[EventRecord], **more: Any) -> list[str]:
    return [unstyled(line) for line in ledger_lines(events, DATA, **more)]


# A shard's price --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("job", ["hunter", "merchant"])  # The Merchant is paid more.
@pytest.mark.parametrize("fragment", [False, True])
@pytest.mark.parametrize("rarity", ["common", "uncommon", "rare", "epic"])
def test_d237_a_shard_shows_what_the_sale_pays(job: str, fragment: bool, rarity: str) -> None:
    one = Shard(kind="affinity", target="storm", fragment=fragment, rarity=rarity)  # type: ignore[arg-type]
    sim = facing(None)
    sim.state.fight, sim.state.shards, sim.state.profession = None, [one], job
    said, price = shard_cards.rows(sim.state, DATA)[0]["about"], shard_price(sim.state, DATA, one)
    before = sim.state.purse_cp
    if price is None:
        assert "doesn't buy" in said
        assert "no Tallyhouse buys it" in refused(sim, "sell_shard", index=0, reason="x")
        return
    call(sim, "sell_shard", index=0, reason="x")
    assert sim.state.purse_cp - before == price > 0
    assert f"buys it for {item_cards.coins(price)}." in said


# A new rank -------------------------------------------------------------------------------------------------


def _grown(value: int, tenths: int, reason: str, tier: int = 1) -> list[str]:
    sim = facing(None)
    sim.state.fight, sim.state.level = None, 10 * tier
    rank = affinity.band(DATA.affinity_rules, value)
    sim.state.affinities, sim.state.affinity_values = {"storm": rank}, {"storm": value}
    begun = len(sim.events)
    affinity.raise_value(sim, "storm", tenths, reason)
    return _lines(sim.events[begun:])


def test_d237_a_rank_that_comes_from_use_is_announced_with_what_it_opens() -> None:
    assert _grown(23, 10, "use") == []  # A point from use alone stays quiet, as before.
    said = (
        "Storm is now rank 2. You can now learn Uncommon Storm skills, raise your Storm skills to rank 2 and "
        "change a Storm spell in up to 2 ways at once."
    )
    assert _grown(24, 10, "use") == [said]
    assert _grown(20, 100, "shard") == ["Storm rises to 30.", said]
    assert _grown(25, 10, "use") == []  # Once.
    assert "learn Rare Storm skills" in _grown(49, 10, "use", tier=2)[0]
    top = _grown(74, 10, "use", tier=3)[0]
    assert "learn" not in top and "rank 4" in top  # No rarity opens there.


def test_d237_a_hidden_affinity_says_nothing_and_an_old_save_still_reads() -> None:
    sim = facing(None)
    sim.state.fight, sim.state.affinity_values = None, {"storm": 3}
    begun = len(sim.events)
    affinity.raise_value(sim, "storm", 20, "use")
    assert _lines(sim.events[begun:]) == []
    old = {"affinity": "storm", "value": 25, "tenths": 0, "rank": 2, "reason": "use", "day": 0, "grown": 10}
    assert _lines([("affinity_value_changed", old)]) == []


# Standing ---------------------------------------------------------------------------------------------------


def test_d237_a_standing_line_says_who_and_what_it_changes_once_each() -> None:
    sim = facing(None)
    begun = len(sim.events)
    change_standing(sim, "hale", -2, "the reeve")
    change_standing(sim, "veshra", 5, "a kindness")
    change_standing(sim, "ironmarch", 2, "a toll paid")
    events = sim.events[begun:]
    assert _lines(events) == [
        "Standing with the Hale Kingdoms: -2, now -2, neutral (the reeve). This changes how they treat you "
        "in the story.",
        "Standing with Veshra: +5, now +5, neutral (a kindness). A god can offer you an Oath at 20 or more, "
        "and raise it at 60 and 80.",
        "Standing with the Ironmarch: +2, now +2, neutral (a toll paid).",
    ]
    assert not [line for line in _lines(events, explain=False) if "changes" in line or "Oath" in line]


def test_d237_a_deed_for_a_faction_names_it_to_its_god() -> None:
    sim = facing(None)
    begun = len(sim.events)
    oaths.after_standing_gain(sim, "hale", "notable", "+", "npc:a")
    assert "(a deed for the Hale Kingdoms)" in _lines(sim.events[begun:])[0]


def test_d237_standing_words_follow_canons_bands() -> None:
    seen = {v: standing_text.word(v) for v in (-100, -60, -59, -20, -19, 0, 19, 20, 59, 60, 100)}
    assert list(seen.values()) == [
        *["an enemy"] * 2, *["disliked"] * 2, *["neutral"] * 3, *["liked"] * 2, *["loved"] * 2,
    ]  # fmt: skip


def test_d237_the_journal_says_what_each_standing_can_still_do() -> None:
    def rows(**more: Any) -> dict[str, str]:
        state = somebody(standing={"hale": -4, "veshra": 5, "kaul": 60, "old_mill": 1}, **more)
        return {r["name"]: r["about"] for r in standing_text.rows(state, DATA)}

    free = rows()
    assert list(free) == ["The Hale Kingdoms", "Veshra", "Kaul", "Old mill"]
    assert "your Standing with Veshra rises by 2 too" in free["The Hale Kingdoms"]
    assert "At 20 or more, Veshra can offer you an Oath" in free["Veshra"]
    assert "above your Tier" in free["Kaul"] and "above your Tier" not in free["Veshra"]
    line = {"oaths": ["held_line"], "main_oath": "held_line"}
    assert "can rise at 60 or more" in rows(**line, oath_levels={"held_line": "sworn"})["Kaul"]
    assert "can rise at 80 or more" in rows(**line, oath_levels={"held_line": "favoured"})["Kaul"]
    assert "can rise" not in rows(**line, oath_levels={"held_line": "chosen"})["Kaul"]
    assert "offers you none" in rows(oaths=["held_line", "long_hunt"], main_oath="held_line")["Veshra"]


def test_d237_the_page_reads_the_standing_list_and_an_older_screen_without_one() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "(s.standing_list || [])" in _page_function(html, "renderJournal")


# A weakness -------------------------------------------------------------------------------------------------


def _weak_pair() -> tuple[str, str]:
    """An affinity, and one that foes of it are weak to: Storm, as the tester met it."""
    assert DATA.elements is not None
    return next(a for a, row in DATA.elements.affinities.items() if "storm" in row.weak_to), "storm"


BOLT = "before_the_thunder"  # Piercing Bolt, the skill of the note.


def _option(sim: Simulation, **check: Any) -> cards.Card:
    action = Action(label="x", tag="x", check={"stat": "vigor", **check})
    made = fight_cards.option_card(sim.state, CANON, action)
    assert made is not None
    check_text({**made, "lead": "A choice."}, somebody())
    return made


def test_d237_a_choice_says_the_foe_is_weak_to_it_and_the_results_count_it() -> None:
    kind, _ = _weak_pair()
    sim = facing(BOLT, foe(affinity=kind), foe(2))
    assert "storm" in weak_to(DATA, sim.state.fight.foes[0])  # type: ignore[union-attr]
    weak, plain_one = (_option(sim, move="attack", target=t, skill=BOLT) for t in ("f1", "f2"))
    assert "Foe 1 is weak to Storm, so this takes more HP from it." in cards.as_text(weak)
    assert "weak to" not in cards.as_text(plain_one)
    assert "weak to" not in cards.as_text(_option(sim, move="attack", target="f1"))  # A plain attack.
    left = [f.hp for f in sim.state.fight.foes]  # type: ignore[union-attr]
    use(sim, BOLT, Outcome.SUCCESS)
    other = facing(BOLT, foe(), foe(2))
    use(other, BOLT, Outcome.SUCCESS)
    lost = left[0] - sim.state.fight.foes[0].hp  # type: ignore[union-attr]
    assert lost > left[0] - other.state.fight.foes[0].hp  # type: ignore[union-attr]
    assert f"loses {lost} HP" in results(weak)["Success"]


def test_d237_a_blocking_move_or_a_dead_target_has_no_weakness() -> None:
    kind, _ = _weak_pair()
    sim = facing(BOLT, foe(affinity=kind))
    bolt = next(s for s in DATA.skills if s.id == BOLT)
    ward = next(s for s in DATA.skills if s.affinities == ("storm",) and s.form in ("ward", "guard", "wall"))
    check = {"move": "attack", "target": "f1"}
    assert words.weakness(sim.state, DATA, check, bolt)
    assert not words.weakness(sim.state, DATA, {**check, "move": "guard"}, ward)
    assert not words.weakness(sim.state, DATA, {**check, "target": "f9"}, bolt)
    assert "weak to Storm" in words.move_rule(sim.state, DATA, {**check, "skill": BOLT})


# Resting skills ---------------------------------------------------------------------------------------------


def test_d237_the_fight_names_resting_skills_until_they_are_ready(force: Any) -> None:
    ward = next(
        s for s in DATA.skills_on(True) if s.cooldown == 2 and s.form == "ward" and s.affinities == ("tide",)
    )
    sim = facing(ward.id)
    sim.state.wounds = 0
    assert fight_cards.resting(sim.state, DATA) == []
    force(Outcome.SUCCESS)
    turn = {"stat": "resolve", "stakes": "x"}
    call(sim, "fight_move", **turn, move="guard", skill=ward.id)
    for left in ("2 more turns", "1 more turn"):
        assert fight_cards.resting(sim.state, DATA) == [f"{ward.name} is resting: {left}"]
        assert "cooling down" in refused(sim, "fight_move", **turn, move="guard", skill=ward.id)
        call(sim, "fight_move", **turn, move="guard")
    assert fight_cards.resting(sim.state, DATA) == []
