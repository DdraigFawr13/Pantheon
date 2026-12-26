"""MA.S2: learning by shard and teacher on the affinity ruleset (spec affinity-magic.md J3, J4, J8; D-136)."""

from pathlib import Path
from typing import Any

from pantheon.engine import affinity, mixes
from pantheon.engine.progression import _outside_skills, absorb_shard, first_pick, level_up, pick_skill
from pantheon.engine.state import CP_PER_SP, GameState, first_offer_key, xp_to_next
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.narrator.loop import SCRIBE_TOOLS
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines, main
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_rest_skills_regions import assert_replays, call, make, refused, turn

assert WORLD.data is not None
DATA = WORLD.data
SKILLS = {s.id: s for s in DATA.skills}
COMMON_FLAME, UNCOMMON_FLAME, RARE_FLAME = "ember_brand", "searing_mark", "t2_elementalist_wildfire"


def _flame(sim: Simulation, value: int) -> Simulation:
    """Give a rite character Flame awake at `value` (its third awake affinity)."""
    assert "flame" not in sim.state.affinities
    _set(sim, "flame", value)
    sim.emit("affinity_woke", {"affinity": "flame", "value": value, "rank": 1, "reason": "shard"})
    _set(sim, "flame", value)
    return sim


def _set(sim: Simulation, name: str, value: int) -> None:
    """Set a value through its event, so the timeline replays."""
    rank = affinity.band(DATA.affinity_rules, value) if name in sim.state.affinities else None
    payload = {"affinity": name, "value": value, "tenths": 0, "rank": rank, "reason": "shard", "day": 0}
    sim.emit("affinity_value_changed", payload | {"grown": 0})


def _shard(sim: Simulation, kind: str, target: str, rarity: str = "common") -> int:
    sim.emit("shard_gained", {"kind": kind, "target": target, "rarity": rarity, "fragment": False})
    return len(sim.state.shards) - 1


def _refused(sim: Simulation, index: int) -> str:
    before = len(sim.events)
    try:
        absorb_shard(sim, index)
    except Rejected as e:
        assert len(sim.events) == before  # A refusal changes nothing (D-022).
        return str(e)
    raise AssertionError("the shard was absorbed")


# J3: a skill shard checks the value gate.


def test_mas2_shard_needs_value() -> None:
    sim = _flame(made(), 18)
    index = _shard(sim, "skill", UNCOMMON_FLAME, "uncommon")
    assert _refused(sim, index) == "needs Flame 25"
    _set(sim, "flame", 25)
    absorb_shard(sim, index)
    assert sim.state.skills[UNCOMMON_FLAME] == 1
    assert sim.state.shards == []


def test_mas2_shard_gate_refusals() -> None:
    sim = _flame(made(), 60)
    assert _refused(sim, _shard(sim, "skill", "chorus_wall")).endswith("is no longer taught")
    path = next(s for s in DATA.skills if s.path and not s.cut)
    assert "not learnable on the affinity rules" in _refused(sim, _shard(sim, "skill", path.id, path.rarity))
    assert "cannot be learned" in _refused(sim, _shard(sim, "skill", COMMON_FLAME, "epic"))
    # Since MA.S3 a martial skill with no affinity is gated by its mapped affinities (test_mas3_martial_gate).
    # A hidden affinity's skill names only the gate, never the hidden value.
    hidden = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
    skill = next(s for s in DATA.skills if s.affinity == hidden and s.rarity == "common" and not s.cut)
    assert _refused(sim, _shard(sim, "skill", skill.id)) == f"needs {DATA.affinities.label(hidden)} 10"


def test_mas2_class_shards_unchanged() -> None:
    sim = make()  # A class character: the gate is never asked.
    index = _shard(sim, "skill", "hew", "uncommon")
    absorb_shard(sim, index)
    assert sim.state.skills["hew"] == 1


# J8, the shard half: an affinity shard raises a value, awake or hidden, and wakes it with room.


def test_mas2_affinity_shard_wakes_hidden() -> None:
    sim = made()
    state = sim.state
    assert len(state.affinities) == 2
    hidden = next(a for a in DATA.affinities.basic if a not in state.affinities)
    state.affinity_values[hidden] = 3
    before = len(sim.events)
    absorb_shard(sim, _shard(sim, "affinity", hidden))
    assert state.affinity_values[hidden] == 13
    assert state.affinities[hidden] == 1
    new = sim.events[before:]
    woke = {
        "affinity": hidden,
        "value": 13,
        "rank": 1,
        "reason": "shard",
        "mix": mixes.of(state, DATA),
    }  # D-215.
    assert ("affinity_woke", woke) in new
    lines = ledger_lines(new, DATA)
    assert f"[bold]{DATA.affinities.label(hidden)}[/bold] wakes in you: 13." in lines
    # With three awake, the next one stays hidden and its rise shows no line (J2).
    other = next(a for a in DATA.affinities.basic if a not in state.affinities)
    state.affinity_values[other] = 5
    index = _shard(sim, "affinity", other)
    before = len(sim.events)
    absorb_shard(sim, index)
    assert state.affinity_values[other] == 15 and other not in state.affinities
    lines = ledger_lines(sim.events[before:], DATA)
    assert not any(DATA.affinities.label(other) in ln for ln in lines), lines


def test_mas2_affinity_shard_raises_awake_and_stops_at_tier_cap() -> None:
    sim = _flame(made(), 18)
    state = sim.state
    before = len(sim.events)
    absorb_shard(sim, _shard(sim, "affinity", "flame"))
    assert state.affinity_values["flame"] == 28 and state.affinities["flame"] == 2  # Rank follows value.
    assert "Flame rises to 28." in ledger_lines(sim.events[before:], DATA)
    changed = [p for t, p in sim.events[before:] if t == "affinity_value_changed"]
    raised = {
        "affinity": "flame",
        "value": 28,
        "tenths": 0,
        "rank": 2,
        "reason": "shard",
        "day": 0,
        "grown": 0,
    }
    assert changed == [{**raised, "from_rank": 1}]
    for _ in range(2):
        absorb_shard(sim, _shard(sim, "affinity", "flame"))
    assert state.affinity_values["flame"] == 48
    absorb_shard(sim, _shard(sim, "affinity", "flame"))
    assert state.affinity_values["flame"] == 49  # Tier 1's cap.
    assert _refused(sim, _shard(sim, "affinity", "flame")) == "Flame is at its Tier 1 cap of 49"


def test_mas2_raise_value_replays() -> None:
    sim = made()
    hidden = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
    sim.state.affinity_values[hidden] = 0
    sim.emit("affinity_values_set", {"values": dict(sim.state.affinity_values), "start": {}, "awake": {}})
    affinity.raise_value(sim, hidden, 25, "use")
    affinity.raise_value(sim, hidden, 25, "use")
    assert sim.state.affinity_values[hidden] == 5 and sim.state.affinity_tenths[hidden] == 0
    assert sim.state.affinity_grown[hidden] == 50 and sim.state.affinity_day == 0
    sim.state.minutes += 1440  # A new day resets the day's growth.
    affinity.raise_value(sim, hidden, 7, "shard")
    assert sim.state.affinity_grown == {hidden: 0} and sim.state.affinity_tenths[hidden] == 7
    state = GameState()
    from pantheon.engine.state import apply_event

    for t, p in sim.events:
        apply_event(state, t, p)
    assert state.affinity_values == sim.state.affinity_values
    assert state.affinity_tenths == sim.state.affinity_tenths


# J4: a named teacher.


def _with_teacher(skills: list[str], tier: int = 1, coin: int = 20) -> Simulation:
    sim = _flame(made(), 18)
    sim.emit("currency_changed", {"delta_cp": coin * CP_PER_SP - sim.state.purse_cp, "reason": "setup"})
    call(sim, "introduce_npc", name="Ilse Varrow", role="smith", tier=tier, disposition="friendly")
    call(sim, "name_teacher", npc="Ilse Varrow", skills=skills, reason="she owes the family")
    return turn(sim)


def test_mas2_teacher_teaches_known_skill() -> None:
    sim = _with_teacher([COMMON_FLAME])
    npc = sim.state.npcs[-1]
    assert sim.state.teachers == {npc.id: [COMMON_FLAME]}
    assert f"Ilse Varrow will teach {SKILLS[COMMON_FLAME].name}." in ledger_lines(sim.history, DATA)  # type: ignore[attr-defined]
    purse = sim.state.purse_cp
    result = call(sim, "train", skill=COMMON_FLAME, days=3, teacher="Ilse Varrow", reason="at the forge")
    assert result["rank"] == 1 and sim.state.skills[COMMON_FLAME] == 1
    assert purse - sim.state.purse_cp == 3 * 2 * CP_PER_SP  # 3 days at 2 silver.
    assert result["paid"] == "6 sp"
    # A held skill trains on toward its cap at the same fee.
    sim = turn(sim)
    _set(sim, "flame", 25)
    purse = sim.state.purse_cp
    call(sim, "train", skill=COMMON_FLAME, days=1, teacher="Ilse Varrow", reason="more")
    assert purse - sim.state.purse_cp == 2 * CP_PER_SP
    assert_replays(sim)


def test_mas2_teacher_refuses_unknown() -> None:
    sim = _with_teacher([COMMON_FLAME, UNCOMMON_FLAME], tier=2)
    teach = {"teacher": "Ilse Varrow", "reason": "x"}
    assert "does not teach" in refused(sim, "train", skill="kindle", days=3, **teach)
    assert refused(sim, "train", skill=UNCOMMON_FLAME, days=3, **teach) == "needs Flame 25"
    assert "not a teacher" in refused(
        sim, "train", skill=COMMON_FLAME, days=3, teacher="Nobody Known", reason="x"
    ) or "not someone the character knows" in refused(
        sim, "train", skill=COMMON_FLAME, days=3, teacher="Nobody Known", reason="x"
    )
    # Without a teacher, an unheld skill is still refused as today.
    assert "not on the sheet" in refused(sim, "train", skill=COMMON_FLAME, days=3, reason="x")
    # Coin short: refused, and the turn's training is not spent.
    sim.state.coin, sim.state.coin_cp = 1, 0
    assert "cost 6 sp" in refused(sim, "train", skill=COMMON_FLAME, days=3, **teach)
    sim.state.coin = 20
    call(sim, "train", skill=COMMON_FLAME, days=3, **teach)


def test_mas2_name_teacher_refusals() -> None:
    sim = _flame(made(), 18)
    assert "not someone the character knows" in refused(
        sim, "name_teacher", npc="Ilse Varrow", skills=[COMMON_FLAME], reason="x"
    )
    call(sim, "introduce_npc", name="Ilse Varrow", role="smith", tier=1, disposition="friendly")
    args = {"npc": "Ilse Varrow", "reason": "x"}
    assert "Tier 1" in refused(sim, "name_teacher", skills=[UNCOMMON_FLAME], **args)
    assert "at most 3" in refused(
        sim, "name_teacher", skills=["ember_brand", "cinder_shot", "kindle", "ember_mantle"], **args
    )
    assert "unknown skill" in refused(sim, "name_teacher", skills=["no_such_skill"], **args)
    assert "no longer taught" in refused(sim, "name_teacher", skills=["chorus_wall"], **args)
    call(sim, "name_teacher", skills=[COMMON_FLAME], **args)
    assert "already" in refused(sim, "name_teacher", skills=["kindle"], **args)
    # A class character has no teachers in phase A.
    cls = make()
    call(cls, "introduce_npc", name="Ilse Varrow", role="smith", tier=1, disposition="friendly")
    assert "affinity rules" in refused(cls, "name_teacher", skills=["hew"], **args)
    assert "affinity rules" in refused(cls, "train", skill="hew", days=1, teacher="Ilse Varrow", reason="x")


def test_mas2_name_teacher_is_a_scribe_tool() -> None:
    assert "name_teacher" in SCRIBE_TOOLS


# `ledger_offers`: Levels 3, 5, 7 and 9 of a tier offer Common skills of awake affinities (D-223, MF8.S9).


def _to_level(sim: Simulation, level: int) -> None:
    while sim.state.level < level:
        sim.emit("xp_gained", {"amount": xp_to_next(sim.state.level), "kind": "milestone", "reason": "setup"})
        level_up(sim)


def test_mas2_ledger_offers_can_be_switched_off() -> None:
    sim = made()
    sim.state.skill_offers.clear()
    rules = DATA.affinity_rules.model_copy(update={"ledger_offers": False})
    sim.rules = Rules(DATA.model_copy(update={"affinity_rules": rules}), sim.rules.flag_roles)
    _to_level(sim, 9)
    assert sim.state.skill_offers == []


def test_eng07_d223_levels_3_5_7_and_9_offer_a_common_skill_the_character_can_learn() -> None:
    everyday, offered = DATA.everyday_magic(), set()
    for seed in range(1, 9):  # Real starts: no affinity may leave a level with nothing to pick.
        sim = made(seed)
        while sim.state.skill_offers:
            pick_skill(sim, sim.state.skill_offers[0][0])
        came = []
        for level in range(2, 20):
            _to_level(sim, level)
            for offer in sim.state.skill_offers:
                came.append(level)
                offered |= set(offer)
                assert len(set(offer)) == 3
                if everyday & set(offer):  # Only when no other skill for life outside fights is left (D-242).
                    assert (
                        _outside_skills(sim.state, DATA) and set(_outside_skills(sim.state, DATA)) <= everyday
                    )
                assert all(affinity.learnable(sim.state, DATA, SKILLS[s]) for s in offer)
                assert all(SKILLS[s].rarity == "common" for s in offer)
                assert all(set(affinity.gating(DATA, SKILLS[s])) & set(sim.state.affinities) for s in offer)
            for offer in list(sim.state.skill_offers):
                pick_skill(sim, offer[-1])
                assert sim.state.skills[offer[-1]] == 1
        assert came == [3, 5, 7, 9, 13, 15, 17, 19]
    assert {SKILLS[s].affinity is None for s in offered} == {True, False}  # Weapon skills come too.


def test_eng07_d223_two_levels_at_once_never_offer_the_same_skill() -> None:
    sim = made()
    waiting = [list(o) for o in sim.state.skill_offers]
    _to_level(sim, 9)
    assert sim.state.skill_offers[: len(waiting)] == waiting  # The start's own picks still come first.
    everything = [s for offer in sim.state.skill_offers for s in offer]
    assert len(sim.state.skill_offers) == len(waiting) + 4 and len(set(everything)) == len(everything)


def test_eng07_d223_a_levels_skill_is_not_called_a_starting_pick() -> None:
    sim = made()
    while sim.state.skill_offers:
        pick_skill(sim, sim.state.skill_offers[0][0])
    woken = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
    sim.state.affinities[woken] = 1
    sim.state.skill_offers = [[s.id for s in DATA.skills if s.affinity == woken][:3]]
    assert first_pick(sim.state, DATA) is None  # Its own one pick waits for the next full rest.
    sim.emit("style_offered", {"affinity": first_offer_key(woken)})
    assert first_pick(sim.state, DATA) == woken


# End to end: `session absorb` on the affinity rules.


def test_mas2_session_absorb_affinity_shard(tmp_path: Path, capsys: Any) -> None:
    db_path, cfg = tmp_path / "g.db", tmp_path / "none.toml"
    base = ["session", "--db", str(db_path), "--config", str(cfg)]
    create = ["create", "--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan"]
    assert main([*base, *create, "--seed", "3", "--ruleset", "affinity"]) == 0
    shard = {"kind": "affinity", "target": "tide", "rarity": "common", "fragment": False}
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        start = db.load_state(tid).affinity_values["tide"]
        db.commit_events(tid, db.last_turn(tid) + 1, [("shard_gained", shard)], db.rng_state(tid))
    capsys.readouterr()
    assert main([*base, "absorb", "1"]) == 0
    assert f"Water rises to {start + 10}." in capsys.readouterr().out
    with Database.open(db_path) as db:
        assert db.load_state(db.latest_timeline()).affinity_values["tide"] == start + 10  # type: ignore[arg-type]


# J5: martial skills are gated by their mapped affinities (MA.S3).


def _wake(sim: Simulation, name: str, value: int) -> Simulation:
    """Wake a hidden affinity at `value` through its events, so the timeline replays."""
    assert name not in sim.state.affinities
    _set(sim, name, value)
    sim.emit("affinity_woke", {"affinity": name, "value": value, "rank": 1, "reason": "shard"})
    _set(sim, name, value)
    return sim


def _hidden_pair(sim: Simulation, rarity: str) -> str:
    """A mapped martial skill of a rarity whose every mapped affinity is hidden."""
    return next(
        k
        for k, names in DATA.martial_affinities.items()
        if len(names) == 2 and SKILLS[k].rarity == rarity and not set(names) & set(sim.state.affinities)
    )


def test_mas3_martial_gate() -> None:
    sim = made()
    skill = _hidden_pair(sim, "common")
    first, second = DATA.martial_affinities[skill]
    label = DATA.affinities.label
    index = _shard(sim, "skill", skill)
    assert _refused(sim, index) == f"needs {label(first)} or {label(second)} 10"
    _wake(sim, second, 12)  # Either mapped affinity opens it.
    absorb_shard(sim, index)
    assert sim.state.skills[skill] == 1
    # Its rank cap follows the highest awake mapped rank: rank 1 at 12, rank 2 at 25.
    assert "cap of 1" in _refused(sim, _shard(sim, "skill", skill))
    _set(sim, second, 25)
    absorb_shard(sim, len(sim.state.shards) - 1)
    assert sim.state.skills[skill] == 2
    # An Uncommon mapped skill needs 25 in one of its affinities.
    uncommon = _hidden_pair(sim, "uncommon")
    names = [label(a) for a in DATA.martial_affinities[uncommon]]
    assert _refused(sim, _shard(sim, "skill", uncommon, "uncommon")) == f"needs {names[0]} or {names[1]} 25"
    assert_replays(sim)


def test_mas3_mapped_rank_cap_without_an_awake_affinity() -> None:
    """A held mapped skill with no awake mapped affinity keeps rank cap 1 (Build rules)."""
    from pantheon.engine.progression import rank_cap

    sim = made()
    skill = _hidden_pair(sim, "common")
    sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": "common"})
    assert rank_cap(sim.state, DATA, SKILLS[skill]) == 1
    assert "cap of 1" in _refused(sim, _shard(sim, "skill", skill))
    # On the class rules a skill with no affinity keeps today's tier cap.
    cls = make()
    assert rank_cap(cls.state, DATA, SKILLS[skill]) == rank_cap(cls.state, DATA, None)


def test_mas3_song_learns_a_strike_from_a_teacher() -> None:
    """Morgan tries: a Song character learns a Strike skill from a teacher."""
    sim = made()
    if "song" not in sim.state.affinities:
        _wake(sim, "song", 12)
    strike = next(
        k for k, names in DATA.martial_affinities.items()
        if "song" in names and SKILLS[k].form == "strike" and SKILLS[k].rarity == "common"
    )  # fmt: skip
    sim.emit("currency_changed", {"delta_cp": 20 * CP_PER_SP - sim.state.purse_cp, "reason": "setup"})
    call(sim, "introduce_npc", name="Ilse Varrow", role="drillmaster", tier=1, disposition="friendly")
    call(sim, "name_teacher", npc="Ilse Varrow", skills=[strike], reason="she drilled the militia")
    sim = turn(sim)
    result = call(sim, "train", skill=strike, days=3, teacher="Ilse Varrow", reason="in the yard")
    assert result["rank"] == 1 and sim.state.skills[strike] == 1
    assert_replays(sim)
