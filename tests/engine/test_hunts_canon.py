"""The deeds and hunts in `world/hunts/` (MF4.S5, D-208). KEPT FROM THE OWNER, like the files they test: in
chat, commits, PRs and docs describe this file only by its name.

Each deed has one run of engine events that does it and near misses that do not, so every one is reachable.
"""

import re

import pytest

from pantheon.engine import deeds, trust
from pantheon.engine.state import Npc
from pantheon.engine.timeline import Simulation
from pantheon.world.hunts import hunt_problems
from tests.engine.test_feats_canon import Script, end, exchange, fell, fresh, hurt_to, rolled, start
from tests.engine.test_rest_skills_regions import DATA


def cast(sim: Simulation, affinity: str, times: int, clean: bool) -> None:
    skill = next(s for s in DATA.skills if s.affinity == affinity)
    for _ in range(times):
        deeds.note_cast(sim, skill, clean)


def fought(
    affinity: str, times: int, foes: int = 1, hp: int = 100, turns: int = 1, result: str = "victory",
    burst: int = 0, clean: bool = True, threat: str = "standard",
) -> Script:  # fmt: skip
    def script(sim: Simulation) -> None:
        start(sim, foes=foes, threat=threat)
        if hp < 100:
            hurt_to(sim, hp)
        cast(sim, affinity, times, clean)
        fell(sim, *(f"f{n}" for n in range(1, burst + 1)))
        exchange(sim, turns)
        end(sim, result)

    return script


def befriended(first: int) -> Script:
    def script(sim: Simulation) -> None:
        seen = trust.disposition_of(first)
        person = Npc(id="p", name="P", role="x", tier=1, disposition=seen, turn=1, trust=first)
        sim.state.npcs.append(person)
        trust.remember(sim, person, "help", "You helped.")

    return script


def dry(percent: int, script: Script) -> Script:
    """The same fight with this much of the mana left as it begins."""

    def spent(sim: Simulation) -> None:
        used = sim.state.max_mana - sim.state.max_mana * percent // 100
        sim.emit("pool_paid", {"pool": "mana", "amount": used, "reason": "x"})
        script(sim)

    return spent


def odds(category: str, at: int) -> tuple[Script, list[Script]]:
    return rolled(at, category=category), [
        rolled(at + 1, category=category),
        rolled(at, "failure", category=category),
        rolled(at, category="craft"),
    ]


SCRIPTS: dict[str, tuple[Script, list[Script]]] = {
    "pocket_embers": (
        fought("flame", 2, foes=3, threat="elite"),
        [
            fought("flame", 2, foes=3),
            fought("flame", 1, foes=3, threat="elite"),
            fought("flame", 2, foes=2, threat="elite"),
            fought("flame", 2, foes=3, clean=False, threat="elite"),
        ],
    ),
    "frozen_sleep": (fought("frost", 2), [fought("frost", 2, hp=90), fought("frost", 1)]),
    "sweep_away": (
        fought("tide", 2, foes=3, hp=60),
        [fought("tide", 2, foes=3, hp=50), fought("tide", 2, foes=2)],
    ),
    "gathering_storm": (
        fought("storm", 3, turns=6),
        [fought("storm", 3, turns=5), fought("storm", 2, turns=6)],
    ),
    "ride_the_wind": (
        fought("wind", 1, result="fled", threat="elite"),
        [
            fought("wind", 1, result="fled"),
            fought("wind", 1, threat="elite"),
            fought("wind", 0, result="fled", threat="elite"),
            fought("wind", 1, hp=50, result="fled", threat="elite"),
        ],
    ),
    "split_the_field": (
        fought("stone", 2, foes=3, hp=70),
        [fought("stone", 2, foes=2), fought("stone", 2, foes=3, hp=60)],
    ),
    "swing_a_foe": (
        fought("iron", 1, foes=2, burst=2, threat="elite"),
        [fought("iron", 1, foes=2, burst=2), fought("iron", 1, foes=2, burst=1, threat="elite")],
    ),
    "tree_road": odds("survival", 45),
    "turn_into_a_hare": (fought("beast", 1, result="settled"), [fought("beast", 1)]),
    "one_law": odds("lore", 45),
    "send_your_shadow": odds("stealth", 45),
    "move_a_wound": odds("medicine", 45),
    "false_death": (fought("death", 1, hp=10), [fought("death", 1, hp=30), fought("mind", 1, hp=10)]),
    "take_a_memory": odds("persuasion", 40),
    "lead_the_dance": (
        fought("song", 1, foes=2, result="settled"),
        [fought("song", 1, foes=1, result="settled"), fought("song", 1, foes=2)],
    ),
    "spell_trigger": odds("ritual", 45),
    "fall_upward": (fought("space", 2, hp=80), [fought("space", 2, hp=70)]),
    "blood_kin": (befriended(trust.TRUST_FLOORS["trusted"] - 1), [befriended(100), befriended(0)]),
    "borrow_a_body": odds("perception", 45),
    "stop_anything": (
        fought("force", 3, hp=60, threat="elite"),
        [
            fought("force", 3, hp=60),
            fought("force", 2, hp=60, threat="elite"),
            fought("force", 3, hp=50, threat="elite"),
            fought("force", 3, result="fled", threat="elite"),
        ],
    ),
    "perfect_poison": (
        fought("poison", 2, hp=50, turns=4, threat="elite"),
        [
            fought("poison", 2, hp=50, turns=4),
            fought("poison", 1, hp=50, turns=4, threat="elite"),
            fought("poison", 2, hp=40, turns=4, threat="elite"),
            fought("poison", 2, hp=50, turns=3, threat="elite"),
            fought("poison", 2, hp=50, turns=4, threat="elite", result="fled"),
        ],
    ),
    "boundless_mana": (
        dry(25, fought("arcane", 3, threat="elite")),
        [
            dry(35, fought("arcane", 3, threat="elite")),
            dry(25, fought("arcane", 2, threat="elite")),
            dry(25, fought("arcane", 3)),
            dry(25, fought("arcane", 3, threat="elite", result="fled")),
            dry(25, fought("arcane", 3, hp=0, threat="elite")),
        ],
    ),
    "uncover_the_past": (
        fought("sand", 4, turns=6, threat="elite"),
        [
            fought("sand", 4, turns=6),
            fought("sand", 3, turns=6, threat="elite"),
            fought("sand", 4, turns=5, threat="elite"),
            fought("sand", 4, turns=6, result="fled", threat="elite"),
            fought("sand", 4, hp=0, turns=6, threat="elite"),
        ],
    ),
    "false_place": (
        fought("illusion", 3, foes=2, hp=70, threat="elite"),
        [
            fought("illusion", 3, foes=2, hp=70),
            fought("illusion", 2, foes=2, hp=70, threat="elite"),
            fought("illusion", 3, hp=70, threat="elite"),
            fought("illusion", 3, foes=2, hp=60, threat="elite"),
            fought("illusion", 3, foes=2, hp=70, result="fled", threat="elite"),
        ],
    ),
    "castle_until_dawn": (
        fought("conjuring", 4, foes=2, hp=40, threat="elite"),
        [
            fought("conjuring", 4, foes=2, hp=40),
            fought("conjuring", 3, foes=2, hp=40, threat="elite"),
            fought("conjuring", 4, hp=40, threat="elite"),
            fought("conjuring", 4, foes=2, hp=30, threat="elite"),
            fought("conjuring", 4, foes=2, hp=40, result="fled", threat="elite"),
        ],
    ),
    "summon_colossus": (
        fought("summoning", 3, foes=2, turns=5, threat="elite"),
        [
            fought("summoning", 3, foes=2, turns=5),
            fought("summoning", 2, foes=2, turns=5, threat="elite"),
            fought("summoning", 3, turns=5, threat="elite"),
            fought("summoning", 3, foes=2, turns=4, threat="elite"),
            fought("summoning", 3, foes=2, hp=0, turns=5, threat="elite"),
            fought("summoning", 3, foes=2, turns=5, result="fled", threat="elite"),
        ],
    ),
    "your_later_self": (
        fought("time", 3, foes=2, hp=50, turns=6, threat="elite"),
        [
            fought("time", 3, foes=2, hp=50, turns=6),
            fought("time", 2, foes=2, hp=50, turns=6, threat="elite"),
            fought("time", 3, hp=50, turns=6, threat="elite"),
            fought("time", 3, foes=2, hp=50, turns=5, threat="elite"),
            fought("time", 3, foes=2, hp=40, turns=6, threat="elite"),
            fought("time", 3, foes=2, hp=50, turns=6, result="fled", threat="elite"),
        ],
    ),
}


def test_d208_every_deed_has_a_script_and_the_outline_holds() -> None:
    assert set(SCRIPTS) == {d.skill for d in DATA.rare_deeds}
    epics = [s for s in (DATA.rare_skills.skills if DATA.rare_skills else ()) if s.rarity == "epic"]
    assert (len(DATA.rare_deeds), len(DATA.rare_hunts)) == (len(epics), 11) and len(epics) >= 19
    assert hunt_problems(DATA.rare_deeds, DATA.rare_hunts, DATA) == []


@pytest.mark.parametrize("skill", sorted(SCRIPTS))
def test_d208_the_deed_is_reachable(skill: str) -> None:
    does, misses = SCRIPTS[skill]
    for script, done in ((does, True), *((m, False) for m in misses)):
        sim = fresh()
        script(sim)
        assert (skill in sim.rare_claims) is done


def test_d208_each_hunt_mixes_its_proofs_and_names_nobody() -> None:
    names = [g.name for g in DATA.gods] + [n.name for n in DATA.regions.notables]
    names += [p.name for p in DATA.regions.places] + [r.name for r in DATA.regions.regions]
    for n, hunt in enumerate(DATA.rare_hunts, 1):
        assert {s.proof for s in hunt.steps} == {"check", "elite"}, n
        said = " ".join(t for s in hunt.steps for t in (s.hook, s.way))
        assert not any(re.search(rf"\b{re.escape(name)}\b", said) for name in names), n
