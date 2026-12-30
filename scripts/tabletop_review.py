"""Repeat the tabletop audit in memory with python -m scripts.tabletop_review. No saves."""

from itertools import permutations

from pantheon.engine import affinity, own_paths, rare, skill_growth, talent_draw
from pantheon.engine.commands import second_affinity_options
from pantheon.engine.state import GameState, GrownSkill, HeldTalent
from scripts.lab.same import can_meet
from tests.engine.test_affinity_rite import DATA, _made


def starts() -> None:
    workable: set[str] = set()
    abilities: set[str] = set()
    options = second_affinity_options(DATA)
    for n, (first, second) in enumerate(permutations(options, 2), 1):
        state = _made(
            n,
            people="riftborn",
            age=18,
            innate_affinity=first,
            second_affinity=second,
            rite="twin",
            fate="fated",
        ).state
        awake = affinity.awake(state)
        assert set(awake) == {first, second}, (first, second)
        assert all(affinity.is_strong(DATA.affinity_rules, value) for value in awake.values())
        workable.update(talent_draw.workable(state, DATA))
        for grade in ("epic", "legendary"):
            state.affinity_values = dict.fromkeys((first, second), DATA.rare_skills.gates.of(grade))
            abilities.update(row.id for row in rare.fits(state, DATA, grade))
    print(len(options) * (len(options) - 1), "ordered starts passed")
    print(len(workable), "talent templates at creation and", len(abilities), "rare abilities at their gates")
    extra = _made(
        1, people="riftborn", innate_affinity="conjuring", second_affinity="arcane", rite="twin", fate="fated"
    ).state
    extra.affinities.update(storm=1, arcane=2, conjuring=2)
    extra.affinity_values.update(storm=16, arcane=30, conjuring=30)
    extra.skills.update(falling_anvil=1, arcane_bolt=1, spark_bolt=1)
    extra.talents = [HeldTalent(id="stare_down")]
    workable.update(talent_draw.workable(extra, DATA))
    print(len(workable), "templates including a later synthetic build")
    pairs = {
        frozenset(s.affinities)
        for s in own_paths.joined_skills(DATA)
        if s.id not in DATA.adapted.closed and len(s.affinities) == 2
    }
    print(len(pairs), "distinct joined pairs")


def growth() -> None:
    rows = can_meet(DATA)
    print(len(rows), "skills in the lab pool")
    routes = 0
    elements: set[str] = set()
    for skill in rows:
        if not skill.pool:
            continue
        first = skill.affinity or next(iter(DATA.martial_affinities.get(skill.id, ())), "shadow")
        second = skill.joins or ("binding" if first != "binding" else "shadow")
        state = GameState(
            ruleset="affinity",
            level=20,
            affinity_values={first: 60, second: 55},
            affinities={first: 3, second: 2},
            skills={skill.id: 1, "arcane_bolt": 1, "falling_anvil": 1},
            skill_clean_uses={skill.id: 50},
        )
        ways = skill_growth.fitting(state, DATA, skill)
        if len(ways) < DATA.skill_growth.least:
            print("No first offer in fixture", skill.name)
            continue
        for way in ways:
            state.skill_growth[skill.id] = GrownSkill(ways=[way.id])
            second_ways = skill_growth.fitting(state, DATA, skill)
            if len(second_ways) < DATA.skill_growth.least:
                print("No second offer in fixture", skill.name, "after", way.id)
            for follow in second_ways:
                state.skill_growth[skill.id] = GrownSkill(ways=[way.id, follow.id])
                third = skill_growth.fitting(state, DATA, skill)
                assert len(third) >= DATA.skill_growth.least, (skill.id, way.id, follow.id)
                assert any(w.id in skill_growth.ADVANCED for w in third), skill.id
                routes += 1
                elements.update(skill.affinities)
    print(routes, "two-choice paths checked for Tier 2 across", len(elements), "affinities")


if __name__ == "__main__":
    starts()
    growth()
