"""Joined skills, the shared part (docs/specs/affinity-own.md, "Joined skills"; MP3.S11, D-199): what a full
rest offers, what counting as both affinities means, and what the skills' rules may ask for.

The joined skills here are made up, so each test pins one rule whatever the canon ones do.
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import affinity, magic, own, own_paths, progression
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active
from pantheon.engine.own import joined
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Blow, note
from pantheon.engine.progression import pick_skill
from pantheon.engine.talents import refund
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import sheet_words, skill_words
from pantheon.world.loader import _discovery_problems, _effect_problems, _magic_problems
from pantheon.world.schemas import Effect, GameData, OwnThing, Skill
from tests.engine import one_talent
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, fight, force, move, of
from tests.engine.test_own import CLASSES, NAMES, attack, awake, rested, saved, struck
from tests.engine.test_play_types_outside import holder, no, rest
from tests.test_effects import BRUTE, armed
from tests.test_skills_rework_s3 import CANON

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
ROWS = {s.id: s for s in DATA.skills}
SOLD = DATA.model_copy(update={"skills": tuple(s for s in DATA.skills if s.joins is None)})  # No canon one.


def pair(skill_id: str, first: str, second: str, form: str = "bolt", **more: Any) -> Skill:
    """A made-up joined skill."""
    plain = {
        "id": skill_id,
        "name": skill_id.replace("_", " ").title(),
        "affinity": first,
        "joins": second,
        "form": form,
        "rarity": "uncommon",
        "pool": "mana",
        "cost": 8,
        "cooldown": 3,
        "affinity_only": True,
        "effects": (f"own_{skill_id}",),
        "fx": "It does what it does.",
    }
    return Skill.model_validate({**plain, **more})


def does(skill: Skill, what: str = "every", **params: Any) -> Effect:
    """Its `own` effect."""
    params = params or {"condition": "blinded", "exchanges": 1}
    return Effect.model_validate(
        {
            "id": f"own_{skill.id}",
            "name": skill.name,
            "affinity": skill.affinity,
            "kind": "own",
            "params": {"does": what, "says": "it works", **params},
        }
    )


GUST = pair("t_gust", "shadow", "wind", "move")
BLAST = pair("t_blast", "shadow", "wind")
ARC = pair("t_arc", "tide", "storm")


def with_(*skills: Skill, effects: tuple[Effect, ...] | None = None, **more: Any) -> GameData:
    """The canon data with these joined skills in place of its own."""
    rows = effects if effects is not None else tuple(does(s) for s in skills)
    return SOLD.model_copy(
        update={"skills": (*SOLD.skills, *skills), "effects": (*SOLD.effects, *rows), **more}
    )


def old(data: GameData, *skills: str) -> Simulation:
    """A saved character with Water, Shadow and Wind awake, whose paths have made their offers."""
    sim = saved()
    sim.rules = replace(sim.rules, data=data)
    sim.state.style_offered += [f"own:{t.id}" for t in DATA.own_things]
    sim.state.style_offered += [f"{a}:2" for a in DATA.affinity_rules.second_offer]
    for skill in [s for s in sim.state.skills if s in ROWS and ROWS[s].affinity in ("shadow", "wind")]:
        del sim.state.skills[skill]
    return learn(sim, *skills)


def learn(sim: Simulation, *skills: str) -> Simulation:
    for skill in skills:
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    return sim


# The offer --------------------------------------------------------------------------------------------------


def test_a_joined_skill_is_offered_when_both_sides_are_known() -> None:
    sim = old(with_(GUST, ARC))
    assert rested(sim) == []
    learn(sim, "slip_away")
    assert rested(sim) == []  # Nothing of Wind's.
    learn(sim, "stoop")
    assert rested(sim) == [["t_gust"]]  # Storm is not awake, so nothing of Water and Storm.
    pick_skill(sim, "t_gust")
    assert sim.state.skills["t_gust"] == 1 and rested(sim) == []


def test_a_cheap_basic_or_a_joined_skill_is_no_side() -> None:
    basic = next(b for b in sorted(DATA.basic_ids()) if ROWS[b].affinity == "wind")
    sim = old(with_(GUST), "slip_away", basic)
    assert rested(sim) == []
    learn(sim, "t_gust", "stoop")
    del sim.state.skills["slip_away"]
    sim.rules = replace(sim.rules, data=with_(GUST, BLAST))
    assert rested(sim) == []  # Gust is Shadow's by its first affinity, and still no side.


def test_an_affinity_that_sleeps_offers_nothing() -> None:
    sim = old(with_(ARC), _of("tide"), _of("storm"))
    assert "storm" not in sim.state.affinities and rested(sim) == []
    sim.emit("affinity_woke", {"affinity": "storm", "value": 13, "rank": 1, "reason": "test"})
    sim.state.style_offered.append("storm")
    assert ["t_arc"] in rested(sim)


def _of(name: str) -> str:
    basics = DATA.basic_ids()
    return next(s.id for s in SOLD.skills if s.affinity == name and s.id not in basics and s.pool)


def test_one_that_leans_on_a_path_waits_for_it() -> None:
    lean = GUST.model_copy(update={"leans": "hidden"})
    sim = old(with_(lean), "shadow_swap", "stoop")
    begun = {t.id for t in own_paths.started(sim.state, sim.rules.data)}
    assert "hidden" not in begun and rested(sim) == []
    learn(sim, "slip_away")
    assert rested(sim) == [["t_gust"]]


def test_a_rest_offers_three_at_most_and_none_while_an_offer_waits() -> None:
    four = [pair(f"t_{n}", "shadow", "wind") for n in "abcd"]
    sim = old(with_(*four), "slip_away", "stoop")
    ((*first,),) = rested(sim)
    assert len(set(first)) == 3 and set(first) < {s.id for s in four}
    assert rested(sim) == []  # It waits.
    pick_skill(sim, first[0])
    assert [sorted(o) for o in rested(sim)] == [sorted({s.id for s in four} - {first[0]})]


def test_an_offer_of_other_skills_does_not_hold_it_back() -> None:
    sim = old(with_(GUST), "slip_away", "stoop")
    sim.emit("skill_offered", {"level": 0, "options": ["unseen", "winded"], "taught": True})
    assert rested(sim) == [["t_gust"]]


def test_who_can_join_nothing_draws_nothing() -> None:
    """A character with no joined skill open replays as before: the offer takes no draw."""
    sim = old(with_(ARC), "slip_away", "stoop")
    before = sim.rng.state()["world"]
    assert rested(sim) == [] and sim.rng.state()["world"] == before


def test_nothing_but_a_full_rest_gives_one() -> None:
    data = with_(GUST)
    sim = old(data, "slip_away", "stoop")
    assert affinity.closed_to(sim.state, data, GUST) == (
        "T Gust joins two affinities; it comes only at the end of a full rest"
    )
    for name in ("shadow", "wind"):
        assert "t_gust" not in affinity.shard_skills(sim.state, data, name, "uncommon")
        assert "t_gust" not in data.shard_skills(name, "uncommon")
    sim.state.teachers["tam"] = ["t_gust"]
    refused = no(sim, "train", skill="t_gust", days=1, teacher="Tam", reason="lessons")
    assert "t_gust" not in sim.state.skills and refused


# Counting as both -------------------------------------------------------------------------------------------


def test_a_joined_skill_counts_as_both() -> None:
    data = with_(BLAST)
    sim = awake("t_blast", data=data)
    assert BLAST.affinities == ("shadow", "wind") and ROWS["stoop"].affinities == ("wind",)
    assert magic.skill_affinities(sim.state, data, BLAST) == ["shadow", "wind"]
    assert magic.hit_conditions(sim.state, data, BLAST) == []  # No mark but those in its line.


@pytest.mark.parametrize("which", ["tide", "storm"])
def test_a_foe_weak_to_either_is_weak_to_it(force: Any, which: str) -> None:
    force(HIT)
    assert DATA.elements is not None
    rows = DATA.elements.affinities.items()
    foe = next(a for a, r in rows if which in r.weak_to and not {"tide", "storm"} - {which} & {*r.weak_to})
    other = next(a for a, r in rows if not {"tide", "storm"} & {*r.weak_to, *r.resists})

    def hits(born: str) -> int:
        sim = playing(ARC, foes=({**BRUTE, "affinity": born},))
        return struck(attack(sim, "t_arc"))

    assert hits(foe) == hits(other) + 1


def test_it_grows_the_lower_of_the_two_and_ranks_with_the_higher() -> None:
    data = with_(GUST)
    sim = awake("t_gust", data=data)
    for name, value, rank in (("shadow", 40, 2), ("wind", 20, 1)):
        sim.state.affinity_values[name] = value
        sim.state.affinities[name] = rank
    assert affinity.growth_affinity(sim.state, data, GUST) == "wind"
    sim.state.affinity_values["wind"] = 41
    assert affinity.growth_affinity(sim.state, data, GUST) == "shadow"
    sim.state.level = 5
    alone = [progression.skill_rank_cap(sim.state, a) for a in ("shadow", "wind")]
    assert alone == [2, 1] and progression.rank_cap(sim.state, data, GUST) == 2


def test_a_talent_for_either_affinity_serves_it() -> None:
    data = with_(GUST)
    sim = awake("t_gust", data=data)
    assert data.talents is not None
    back = next(t for t in data.talents.talents if t.kind == "refund")
    one_talent.hold(sim.state, back.id)
    for target, serves in (("shadow", True), ("wind", True), ("tide", False)):
        mine = back.model_copy(update={"params": {**back.params, "target": target}})
        talents = data.talents.model_copy(update={"talents": (mine,)})
        assert (refund(sim.state, data.model_copy(update={"talents": talents}), GUST) is not None) == serves


def test_what_the_player_reads() -> None:
    lean = GUST.model_copy(update={"leans": "hidden"})
    data = with_(lean)
    sim = awake("t_gust", data=data)
    assert skill_words(sim.state, data, "t_gust").startswith("Move · Shadow and Wind · ")
    assert own.rule_words(sim.state, data, lean) == "It counts as both affinities."
    assert "is not carried, so what this does for it is left out." in sheet_words(sim.state, data, lean)
    learn(sim, "slip_away")
    assert "is not carried" not in sheet_words(sim.state, data, lean)


# Its rule ---------------------------------------------------------------------------------------------------


def playing(
    skill: Skill, *effects: Effect, foes: tuple[dict[str, Any], ...] = TWO, hits: int = 9
) -> Simulation:
    """A fight for a character with this joined skill and no path."""
    data = with_(skill, effects=effects or None)
    sim = awake(skill.id, data=data)
    fight(sim, *["strike"] * len(foes), foes=foes)
    the(sim).foes[0].hits_left = hits
    return sim


def cast(sim: Simulation, skill: Skill, how: str) -> dict[str, Any]:
    sim.state.cooldowns.clear()
    return move(armed(sim), move=how, skill=skill.id)


def test_it_works_with_no_path_carried(force: Any) -> None:
    force(HIT)
    sim = playing(GUST)
    assert own.running(sim.state, sim.rules.data) == {}
    done = cast(sim, GUST, "flee")
    assert [(c["foe"], c["condition"]) for c in of(done["events"], "condition_applied")] == [
        ("f1", "blinded"),
        ("f2", "blinded"),
    ]


def test_every_foe_is_marked_by_an_attack_too_but_not_on_a_miss(force: Any) -> None:
    force(HIT)
    sim = playing(BLAST)
    assert len(of(attack(sim, "t_blast")["events"], "condition_applied")) == 2
    force(MISS)
    sim = playing(BLAST)
    assert of(attack(sim, "t_blast")["events"], "condition_applied") == []


def test_a_joined_skill_cannot_lock_a_foe(force: Any) -> None:
    """The rule against locking holds for joined skills, with no path carried to note it for them."""
    force(HIT)
    stop = does(BLAST, "stop", condition="held", exchanges=2)
    sim = playing(BLAST, stop, foes=(BRUTE,), hits=30)
    stopped = []
    for _ in range(6):
        sim.state.cooldowns.clear()
        stopped.append(len(of(attack(sim, "t_blast")["events"], "condition_applied")))
    assert stopped[0] == 1 and stopped[1:4] == [0, 0, 0] and sum(stopped) == 2


def test_mend_heals_only_after_a_hit(force: Any) -> None:
    mend = does(BLAST, "mend", heal=10)
    for outcome, intent, healed in ((HIT, "strike", True), (HIT, "guard", False), (MISS, "strike", False)):
        force(outcome)
        sim = armed(playing(BLAST, mend, foes=(BRUTE,)), intent)
        sim.state.wounds = sim.state.max_hp // 2
        done = move(sim, move="attack", target="f1", skill="t_blast")
        assert ("T Blast heals" in done["result"]["summary"]) == healed, (outcome, intent)
        assert (struck(done) > 0) == healed


def test_two_joined_skills_keep_to_their_own(force: Any) -> None:
    force(HIT)
    data = with_(GUST, BLAST)
    sim = fight(awake("t_gust", "t_blast", data=data), "strike", "strike", foes=TWO)
    assert len(of(cast(sim, GUST, "flee")["events"], "condition_applied")) == 2
    sim = fight(awake("t_gust", "t_blast", data=data), "strike", "strike", foes=TWO)
    assert len(of(attack(sim, "t_blast")["events"], "condition_applied")) == 2


class Probe(Joined):
    def __init__(self) -> None:
        self.seen: list[Any] = []

    def refusal(self, state: Any, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "it runs" if state.fight.own_words.get("runs") else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.seen.append((row.id, row.params, blow.hits > 0))
        return []

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.seen.append((row.id, "cast"))
        note(sim, "runs", "yes")
        return []


def test_one_with_more_to_it_has_its_own_rule(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    probe = Probe()
    monkeypatch.setitem(joined.RULES, "t_blast", probe)
    monkeypatch.setitem(joined.RULES, "t_gust", probe)
    sim = playing(BLAST, does(BLAST, "mend", heal=7))
    attack(sim)  # Not its skill.
    assert probe.seen == []
    attack(sim, "t_blast")
    assert probe.seen == [("t_blast", {"heal": 7}, True)]
    probe.seen.clear()
    sim = playing(GUST)
    cast(sim, GUST, "flee")
    assert probe.seen == [("t_gust", "cast")]
    sim.state.cooldowns.clear()
    assert no(armed(sim), "fight_move", move="flee", stat="agility", skill="t_gust") == "it runs"


def test_it_feeds_the_paths_of_both_its_affinities(force: Any) -> None:
    """Water and Storm: the tide and the charge both rise from it."""
    force(HIT)
    data = with_(ARC, effects=(does(ARC, "mend", heal=1),))
    paths = {t.affinity: t for t in data.own_things if t.id in ("tide", "charge")}
    sim = awake("t_arc", *(t.skills[0] for t in paths.values()), data=data)
    fight(sim, "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 9
    assert {"tide", "charge"} <= set(own.running(sim.state, data))
    done = attack(sim, "t_arc")
    assert {"tide", "static"} <= {c["count"] for c in of(done["events"], "count_changed")}


@pytest.mark.parametrize(
    ("skill", "after", "held"),
    [(ARC, "storm", "tide storm"), (pair("t_lamp", "light", "mind"), "mind", "mind")],
)
def test_a_joined_skill_colours_the_light(force: Any, skill: Skill, after: str, held: str) -> None:
    """Both its colours, the second one last; one that joins Light has the other's, and is a Light hit."""
    force(HIT)
    row = next(t for t in DATA.own_things if t.id == "colours")
    data = with_(skill, effects=(does(skill, "mend", heal=1),))
    sim = fight(awake(row.skills[0], skill.id, data=data), "strike", foes=(BRUTE,))
    the(sim).foes[0].hits_left = 30
    attack(sim, skill.id)
    words = the(sim).own_words
    assert (words["last_skill"], words["colours"]) == (after, held)
    sim.state.cooldowns.clear()
    done = attack(sim, skill.id)  # Again, right after another affinity's.
    assert ("coloured light" in done["result"]["summary"]) == ("light" in skill.affinities)


# The data ---------------------------------------------------------------------------------------------------


def test_the_loader_takes_a_good_one() -> None:
    lean = GUST.model_copy(update={"leans": "hidden"})
    data = with_(lean, ARC)
    assert _magic_problems(data, NAMES, CLASSES) == [] and _effect_problems(data, NAMES) == []


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"joins": "treacle"}, "joins shadow and treacle, which are not two affinities"),
        ({"joins": "shadow"}, "joins shadow and shadow, which are not two affinities"),
        (
            {"rarity": "common"},
            "a joined skill is Uncommon, waits 3 or more, is affinity_only and has effects",
        ),
        ({"cooldown": 2}, "a joined skill is Uncommon, waits 3 or more, is affinity_only and has effects"),
        (
            {"affinity_only": False},
            "a joined skill is Uncommon, waits 3 or more, is affinity_only and has effects",
        ),
        ({"needs": "stoop"}, "a joined skill comes only from a full rest"),
        ({"leans": "cold"}, "leans on cold, which is not a path of either affinity"),
        ({"joins": None, "leans": "hidden"}, "leans on a path but joins nothing"),
    ],
)
def test_the_loader_refuses_a_bad_one(change: dict[str, Any], why: str) -> None:
    bad = with_(GUST.model_copy(update=change), effects=(does(GUST),))
    assert f"skill t_gust: {why}" in _magic_problems(bad, NAMES, CLASSES)


def test_the_loader_refuses_one_that_is_discovered() -> None:
    found = DATA.discoveries[0].model_copy(update={"skill": "t_gust"})
    why = "discovery t_gust: a joined skill comes only from a full rest"
    assert why in _discovery_problems(with_(GUST, discoveries=(found,)), NAMES)


def test_a_character_on_the_class_rules_has_none_of_it() -> None:
    sim = holder("slip_away", "stoop")
    sim.rules = replace(CANON, data=with_(GUST))
    start = len(sim.events)
    rest(sim)
    assert of(sim.events[start:], "skill_offered") == []
