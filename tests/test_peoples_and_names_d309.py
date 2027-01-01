"""MF21.S6 (D-285, D-286, D-287, D-309): three more peoples, a custom and a skill for each people, three more
origins, and the pair names, as the owner answered the veto list on 2027-01-01."""

from io import StringIO
from pathlib import Path
from typing import Any

import pytest
import yaml
from rich.console import Console

from pantheon.engine import mixes, tools, weeks
from pantheon.engine.quick import roll
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS as STAT_IDS
from pantheon.engine.state import GameState, own_copy, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.narrator.assemble import state_view
from pantheon.ui.cli.app import _create_character, ledger_lines
from tests.engine.test_affinity_rite import DATA, RULES, STATS, _made
from tests.engine.test_rest_skills_regions import assert_replays, call, turn
from tests.engine.test_rest_skills_regions import refused as refuses
from tests.engine.test_start_choices_d247 import refused
from tests.engine.test_weeks import grudge, pick, ready, says
from tests.test_play import scripted
from tests.test_session import Game
from tests.test_table_page import _screen

ROOT = Path(__file__).resolve().parents[1]
PEOPLES = {p.id: p for p in DATA.peoples}
NEW_PEOPLES = {
    "galecrest": ("resolve", ("wind", "storm")),
    "duskkin": ("presence", ("light", "shadow")),
    "kilnborn": ("vigor", ("flame", "stone")),
}
NEW_ORIGINS = {
    "road_mender": ("vigor", "craft"),
    "market_interpreter": ("presence", "persuasion"),
    "ward_orderly": ("intellect", "medicine"),
}
# The owner's answers (D-309 "S6a, the answers"), with both affinities of each pair.
NAMES = {
    ("flame", "arcane"): "Starfire Mage",
    ("tide", "arcane"): "Tideweaver",
    ("storm", "arcane"): "Storm Wizard",
    ("wind", "arcane"): "Windrider",
    ("wind", "conjuring"): "Gale Sculptor",
    ("light", "conjuring"): "Lightweaver",
    ("shadow", "conjuring"): "Veil Caller",
    ("life", "conjuring"): "Lifeshaper",
    ("death", "conjuring"): "Gravewright",
    ("song", "conjuring"): "Echo Caller",
    ("conjuring", "arcane"): "Spellwright",
    ("poison", "conjuring"): "Venomsmith",
    ("sand", "conjuring"): "Dune Architect",
}
CHECK: dict[str, Any] = {
    "stat": "intellect",
    "difficulty": "hard",
    "challenge_tier": 1,
    "stakes": "lost time",
}
DAYS = DATA.rewards.training.points_per_rank


@pytest.fixture
def game(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Game:
    return Game(tmp_path, capsys)


# --- the findings -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pair", "name"), NAMES.items(), ids=lambda v: v if isinstance(v, str) else "-".join(v)
)
def test_f15_each_pair_has_the_name_the_owner_answered(pair: tuple[str, str], name: str) -> None:
    for values in ({pair[0]: 20, pair[1]: 10}, {pair[0]: 10, pair[1]: 20}):
        assert mixes.name(DATA, values) == name


def test_f15_a_lesser_water_reads_of_water() -> None:
    assert mixes.name(DATA, {"conjuring": 30, "arcane": 20, "tide": 10}) == "Spellwright of Water"


def test_f22_no_picture_without_a_known_maker_and_licence() -> None:
    """The three pictures stay out (owner). One that comes in needs a record of its source first (SAFE-05)."""
    kinds = {".webp", ".png", ".jpg", ".jpeg", ".gif", ".svg"}
    assert not [p.name for p in (ROOT / "docs" / "play").rglob("*") if p.suffix.lower() in kinds]


def test_f24_the_canon_page_tells_each_people_as_the_rules_have_them() -> None:
    """The three new ones have no trait, and the page says so and promises none (D-285)."""
    page = (ROOT / "world" / "peoples.md").read_text(encoding="utf-8")
    rows = [
        [c.strip() for c in line.split("|")[1:-1]] for line in page.splitlines() if line.startswith("| **")
    ]
    assert [r[0].strip("*") for r in rows] == [p.name for p in DATA.peoples]
    for row, people in zip(rows, DATA.peoples, strict=True):
        assert row[3] == ("Any one" if people.stat == "any" else people.stat.capitalize())
        assert (row[4] == "None") == (people.id in NEW_PEOPLES)
        if people.id not in ("humans", "riftborn"):
            assert row[2] == " or ".join(DATA.affinities.label(a) for a in people.innate_affinity)
        assert f"- **{people.name}:** {people.custom}\n" in page
        assert f"- **{people.name}:** {people.rite}\n" in page
    assert "no trait" in page


def test_2f11_the_arcane_gift_keeps_its_wonder() -> None:
    table = yaml.safe_load((ROOT / "world" / "data" / "unique_talents.yaml").read_text(encoding="utf-8"))
    first = table["affinities"]["arcane"]["gifts"][0]
    assert "one small impossible thing" in first and "teapot that sings" in first and "candle" not in first


# --- the three peoples (D-285) ----------------------------------------------------------------------------


def test_d285_the_older_five_keep_their_places() -> None:
    assert list(PEOPLES) == ["humans", "riftborn", "fenfolk", "saltborn", "stonekin", *NEW_PEOPLES]


@pytest.mark.parametrize("people", NEW_PEOPLES)
@pytest.mark.parametrize("ruleset", ["classes", "affinity"])
def test_d285_birth_and_rite(people: str, ruleset: str) -> None:
    stat, pair = NEW_PEOPLES[people]
    for origin in DATA.origins.origins:
        expected = STATS.copy()
        expected[stat] += 3
        expected[origin.stat] += 2
        for first in pair:
            twin = {"second_affinity": "space", "rite": "twin"} if ruleset == "affinity" else {}
            sim = _made(7, people=people, origin=origin.id, innate_affinity=first, ruleset=ruleset, **twin)
            assert sim.state.stats == expected
            assert set(sim.state.affinities) == ({first, "space"} if twin else {first})
            assert replay(sim.events) == sim.state
    assert "innate affinity" in refused(people=people, ruleset=ruleset, innate_affinity="beast")


def test_d285_the_form_and_the_codex_show_every_people(game: Game, tmp_path: Path) -> None:
    rows = {p["id"]: p for p in _screen(game, tmp_path)["setup"]["peoples"]}
    assert len({p["custom"] for p in rows.values()}) == 8
    for people, (stat, pair) in NEW_PEOPLES.items():
        row = rows[people]
        assert row["stat"] == stat and row["affinities"] == list(pair) and not row["rare_affinities"]
        assert row["rite"] == PEOPLES[people].rite and PEOPLES[people].skill.name in row["skill"]
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=duskkin | affinity=shadow"
        " | origin=ledger_clerk | stats=a p v i r | flaw=Impatient | debt=A coat"
        " | ruleset=affinity | rite=twin | second=space | permadeath=off | violence=low",
    )
    assert code == 0, out
    state, _ = game.state()
    assert state.people == "duskkin" and set(state.affinities) == {"shadow", "space"}
    mine = next(p for p in _screen(game, tmp_path)["codex"]["peoples"] if p["current"])
    assert mine["custom"] == rows["duskkin"]["custom"] and mine["rite"] == rows["duskkin"]["rite"]


@pytest.mark.parametrize("people", NEW_PEOPLES)
def test_d285_the_terminal_offers_them_too(people: str) -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(4), RULES, 0)
    first = NEW_PEOPLES[people][1][0]
    ask = scripted(["Wren", "18", people, "1", "a p v i r", "Impatient", "A coat", "unwritten", first])
    output = StringIO()
    _create_character(sim, ask, Console(file=output, width=160))
    assert sim.state.unwritten and set(sim.state.affinities) == {first}
    assert PEOPLES[people].custom in " ".join(output.getvalue().split())
    assert state_view(sim.state, DATA)["custom_of_their_people"] == PEOPLES[people].custom


@pytest.mark.parametrize("stat", STAT_IDS)
def test_d285_a_quick_start_keeps_its_best_stat_for_every_people_and_origin(stat: str) -> None:
    """Each people may add to the stat that the origin adds to: the chosen one stays the highest."""
    seen = set()
    for seed in range(120):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 0)
        rolled = roll(sim, "Wren", stat)
        people, origin = (
            PEOPLES[rolled.people],
            next(o for o in DATA.origins.origins if o.id == rolled.origin),
        )
        final = dict(rolled.stats)
        final[rolled.people_stat or people.stat] += 3
        final[origin.stat] += 2
        assert all(final[s] < final[stat] for s in STAT_IDS if s != stat)
        seen.add((people.id, origin.id))
    assert {p for p, _ in seen} == set(PEOPLES) and {o for _, o in seen} >= set(NEW_ORIGINS)


# --- each people's skill (D-286) --------------------------------------------------------------------------


@pytest.mark.parametrize("people", PEOPLES)
def test_d286_trained_once_and_worth_one_on_its_two_checks(people: str) -> None:
    row = PEOPLES[people]
    first = "wind" if people in {"humans", "riftborn"} else row.innate_affinity[0]
    sim = _made(9, people=people, people_stat="resolve", innate_affinity=first, rite="twin")
    skill, ask = row.skill, {"skill": row.skill.id, "reason": "practise together"}
    fits = next(iter(skill.uses))
    assert "train" in refuses(sim, "request_check", **CHECK, category=fits, speciality=skill.id)
    call(sim, "train", days=1, **ask)
    assert skill.id not in sim.state.specialities
    assert state_view(sim.state, DATA)["skill_of_their_people"] == {
        "can_train": skill.id,
        "practised": f"1 of {DAYS} days",
        "for": skill.uses,
    }
    sim = turn(sim)
    result = call(sim, "train", days=DAYS - 1, **ask)
    assert result["rank"] == 1 and result["next_rank_at"] is None
    assert any(skill.name in line for line in ledger_lines(sim.events, DATA))
    view = state_view(sim.state, DATA)
    assert view["skill_of_their_people"]["speciality"] == skill.id and "specialities" not in view
    sim = turn(sim)
    assert "cap" in refuses(sim, "train", days=1, **ask)
    for category in skill.uses:
        plain = tools.check_preview(sim.state, DATA, {**CHECK, "category": category})
        args = {**CHECK, "category": category, "speciality": skill.id}
        before = tools.check_preview(sim.state, DATA, args)
        call(sim, "request_check", **args)
        event = sim.events[-1][1]
        assert plain.chance is not None and before.modifier is not None and plain.modifier is not None
        assert event["chance"] == before.chance == plain.chance + 5
        assert [skill.name, 5] in event["bonuses"] and before.modifier == plain.modifier + 1
    other = next(c for c in DATA.everyday_ids() if c not in skill.uses)
    assert refuses(sim, "request_check", **CHECK, category=other, speciality=skill.id)
    assert_replays(sim)


@pytest.mark.parametrize("people", PEOPLES)
def test_d286_another_peoples_skill_is_never_taught(people: str) -> None:
    sim = _made(8, people=people, people_stat="resolve", innate_affinity="random", rite="twin")
    for other in PEOPLES.values():
        if other.id != people:
            refuses(sim, "train", skill=other.skill.id, days=DAYS, reason="practice")
            refuses(
                sim,
                "request_check",
                **CHECK,
                category=next(iter(other.skill.uses)),
                speciality=other.skill.id,
            )
    assert not sim.state.specialities


@pytest.mark.parametrize("people", PEOPLES)
def test_d286_the_wider_speciality_can_outgrow_it_and_never_adds_to_it(people: str) -> None:
    skill = PEOPLES[people].skill
    sim = _made(8, people=people, people_stat="resolve", innate_affinity="random", rite="twin")
    call(sim, "train", skill=skill.id, days=DAYS, reason="field practice")
    wider = DATA.speciality_of(skill.wider)
    assert wider is not None
    state = own_copy(sim.state)
    state.skills[wider.category], state.specialities[wider.id] = 1, 2
    args = {**CHECK, "skill": wider.category}
    base = tools.check_preview(state, DATA, args).chance
    assert base is not None
    for name, bonus in [(wider.id, 10), (skill.id, 5)]:
        assert tools.check_preview(state, DATA, {**args, "speciality": name}).chance == base + bonus
    foe = {"name": "Guard", "person": True, "tier": 1, "threat": "standard"}
    call(sim, "start_fight", foes=[foe], reason="test")
    with pytest.raises(Rejected, match="outside a fight"):
        tools.check_preview(sim.state, DATA, {**args, "speciality": skill.id})


def test_d286_a_week_offers_only_the_skill_of_ones_own_people() -> None:
    sim = ready()
    own = PEOPLES[sim.state.people].skill
    targets = {t["id"] for t in pick(sim, "train")["targets"]}
    assert {own.id, own.wider} <= targets
    for other in PEOPLES.values():
        if other.skill != own:
            assert other.skill.id not in targets and says(sim, f"train {other.skill.id}; work")
    weeks.spend(sim, f"train {own.id}; work")
    assert sim.state.specialities == {own.id: 1} and own.id not in sim.state.skill_progress
    assert own.id not in {t["id"] for t in (weeks.offer(sim.state, DATA, 99) or {"picks": []})["picks"]}
    assert_replays(sim)


def test_d286_a_week_cut_short_keeps_the_days_practised() -> None:
    sim = ready()
    own = PEOPLES[sim.state.people].skill
    grudge(sim, 2)
    names = {t["id"]: t["name"] for t in pick(sim, "train")["targets"]}
    assert f"2 of {DAYS} days" in names[own.id]
    weeks.spend(sim, f"train {own.id}; work")
    assert sim.state.skill_progress[own.id] == 2 and own.id not in sim.state.specialities
    assert_replays(sim)


def test_d286_an_older_invented_skill_with_the_same_id_stays_what_it_was() -> None:
    """A game that already holds a skill of that id keeps it, and is not offered the people's one."""
    sim = _made(8, people="riftborn", innate_affinity="wind", rite="twin")
    skill = PEOPLES["riftborn"].skill
    assert "skill_of_their_people" in state_view(sim.state, DATA)
    sim.state.invented[skill.id] = DATA.skills[0].model_copy(update={"id": skill.id})
    assert "skill_of_their_people" not in state_view(sim.state, DATA)
    assert skill.id not in weeks._candidates(sim.state, DATA, "train")


def test_d286_the_page_tells_the_skill_before_and_after(game: Game, tmp_path: Path) -> None:
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=kilnborn | affinity=flame"
        " | origin=ledger_clerk | stats=a p v i r | flaw=Impatient | debt=A coat"
        " | ruleset=affinity | rite=twin | second=space | permadeath=off | violence=low",
    )
    assert code == 0, out
    told = _screen(game, tmp_path)["people_skill"]
    assert told["name"] == "Kiln Memory" and not told["earned"] and told["practised"] == 0
    assert told["days"] == DAYS and told["adds"] == "+1" and len(told["uses"]) == 2
    assert told["wider"]["name"] == "Pottery" and told["wider"]["covers"]


# --- the three origins (D-287) ----------------------------------------------------------------------------


@pytest.mark.parametrize("origin", NEW_ORIGINS)
@pytest.mark.parametrize("road", ["classes", "affinity", "unwritten"])
def test_d287_a_memory_opens_no_thread_on_any_road(origin: str, road: str) -> None:
    stat, skill = NEW_ORIGINS[origin]
    row = next(o for o in DATA.origins.origins if o.id == origin)
    assert row.memory and row.keepsakes
    for p in DATA.peoples:
        sim = _made(
            9,
            origin=origin,
            people=p.id,
            people_stat="resolve",
            innate_affinity="random",
            ruleset="affinity" if road == "affinity" else "classes",
            unwritten=road == "unwritten",
        )
        s = sim.state
        stats = STATS.copy()
        stats["resolve" if p.stat == "any" else p.stat] += 3
        stats[stat] += 2
        assert s.stats == stats and s.skills[skill] == 1
        assert s.inventory == row.kit and s.keepsakes == list(row.keepsakes)
        assert all(s.standing[k] == v for k, v in row.standing.items())
        assert [h.description.split(":")[0] for h in s.hooks] == ["Debt"]
        view = state_view(s, DATA)
        assert view["past_experience"] == row.memory.experience
        assert row.memory.connection not in str(view)  # The player brings it up, not the narrator.
        assert replay(sim.events) == s


def test_d287_the_older_origins_keep_their_complication() -> None:
    for row in DATA.origins.origins:
        sim = _made(9, origin=row.id)
        has = any(h.description == f"Complication: {row.complication}" for h in sim.state.hooks)
        assert has == (row.id not in NEW_ORIGINS) == (row.memory is None)


def test_d287_the_page_shows_the_memory_to_the_player(game: Game, tmp_path: Path) -> None:
    options = _screen(game, tmp_path)["setup"]["origins"]
    assert [o["id"] for o in options] == ["ledger_clerk", "toll_ferry_orphan", "shrine_sweeper", *NEW_ORIGINS]
    assert options[3]["keepsakes"] == ["a folding rule with a brass hinge"]
    assert options[5]["kit"] == ["Healing tonic (2)"]
    assert all(o["standing"] for o in options)
    code, out = game(
        "tap",
        "Pantheon create: name=Wren | age=18 | people=riftborn | affinity=conjuring"
        " | origin=road_mender | stats=a p v i r | flaw=Curious | debt=A coat | ruleset=affinity"
        " | fate=fated | rite=twin | second=arcane | permadeath=off | violence=low",
    )
    assert code == 0, out
    screen = _screen(game, tmp_path)
    assert screen["origin_memory"]["connection"] in options[3]["text"]
    assert screen["keepsakes"] == options[3]["keepsakes"] and screen["mix"] == "Spellwright"
    state, _ = game.state()
    assert [h.description.split(":")[0] for h in state.hooks] == ["Debt", "Sign"]
