"""MF.S4 (D-166): the written pieces jobs and small rifts are dealt from. The pieces are kept from the owner, so
no test names one: a failure gives the id of the piece to look at, and nothing more."""

import re
from collections import Counter
from collections.abc import Callable
from typing import Any

import pytest

from pantheon.world.jobs import job_problems
from pantheon.world.schemas import GameData
from tests.conftest import WORLD

assert WORLD.data is not None and WORLD.data.jobs is not None
DATA = WORLD.data
JOBS = WORLD.data.jobs
WRITTEN = [f for f in DATA.foes if f.id not in {k for r in DATA.rifts for fl in r.floors for k in fl.foes}]


def test_the_written_pieces_fit_canon() -> None:
    assert job_problems(DATA) == []


def test_every_slot_of_every_tier_has_enough_jobs_to_never_repeat() -> None:
    held = Counter(
        rank
        for t in DATA.job_templates
        for rank in (t.ranks or [JOBS.rank_of(f.tier, f.threat == "elite").id for f in [DATA.foe_of(t.foe)] if f])
    )
    for tier, slots in JOBS.slots.items():
        for ranks in slots:  # Three on the old board, two held and the last one closed may all be barred.
            assert sum(held[r] for r in ranks) >= 5, (tier, ranks)


def test_every_written_foe_shows_its_three_intents_and_a_heavy_blow_plain_to_see() -> None:
    for foe in WRITTEN:
        assert {i.kind for i in foe.intents} == {"strike", "heavy", "guard"}, foe.id
        assert len({i.label for i in foe.intents}) == 3 and foe.codex and foe.drops, foe.id
        heavy = next(i.label for i in foe.intents if i.kind == "heavy")
        assert foe.threat == "minion" or "plain to see" in heavy, foe.id


def test_every_written_foe_is_used() -> None:
    used = {f for t in DATA.rift_themes for f in t.foes} | {t.foe for t in DATA.job_templates if t.foe}
    assert {f.id for f in WRITTEN} == used


def test_nar04_no_written_text_states_a_number_the_engine_did_not_return() -> None:
    for job in DATA.job_templates:
        texts = (job.name, job.task, job.client, job.rumour_done, job.rumour_failed, *job.steps)
        assert not any(re.search(r"[0-9]", t) for t in texts), job.id


def change(**update: Any) -> Callable[[GameData], GameData]:
    return lambda data: data.model_copy(update=update)


FIRST, HUNT = DATA.job_templates[-1], next(t for t in DATA.job_templates if t.kind == "hunt")
THEME = DATA.rift_themes[0]
RULES_BAD = JOBS.model_copy(update={"towns": ("nowhere",)})


@pytest.mark.parametrize(
    ("broken", "said"),
    [
        (change(jobs=None), "is missing"),
        (change(jobs=RULES_BAD), "unknown board town nowhere"),
        (change(job_templates=(FIRST, FIRST)), "used twice"),
        (change(job_templates=(FIRST.model_copy(update={"task": "Go to {place}."}),)), "cannot use {place}"),
        (change(job_templates=(FIRST.model_copy(update={"steps": ("one",)}),)), "needs 3 steps"),
        (change(job_templates=(FIRST.model_copy(update={"ranks": ("Z",)}),)), "unknown rank Z"),
        (change(job_templates=(HUNT.model_copy(update={"foe": "nothing"}),)), "only a hunt, names its foe"),
        (change(rift_themes=(THEME.model_copy(update={"foes": THEME.foes[:3]}),)), "no Tier 1 elite"),
        (change(rift_themes=(THEME.model_copy(update={"floors": THEME.floors[:2]}),)), "needs 6 floors"),
        (change(rift_themes=(THEME.model_copy(update={"affinity": "blood"}),)), "not a basic affinity"),
    ],
)
def test_wld03_the_loader_names_what_is_wrong(broken: Callable[[GameData], GameData], said: str) -> None:
    assert any(said in p for p in job_problems(broken(DATA)))
