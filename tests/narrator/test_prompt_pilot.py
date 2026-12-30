"""OPS-04, ENG-14. The pilot is opt-in and never writes a run."""

from typing import Any

import pytest

from pantheon.engine import beasts
from pantheon.narrator.assemble import assemble, violence_line
from scripts import prompt_pilot as pilot
from tests.conftest import WORLD
from tests.engine.test_beasts import keeper
from tests.engine.test_rest_skills_regions import DATA


@pytest.mark.parametrize("level", ["low", "moderate", "graphic"])
def test_eng14_pilot_keeps_authority_voice_and_saved_violence(level: str) -> None:
    prefixes = set()
    for name, sim in pilot.cases().items():
        sim.state.violence = level
        original, messages = assemble(sim.state, WORLD, [], pilot.MOVE, turn=sim.turn)
        before = repr(original)
        candidate = pilot.variant(original, sim.state, DATA)
        assert repr(original) == before
        prefixes.add(candidate[0]["text"])
        assert candidate[0]["cache_control"] == original[0]["cache_control"]
        for marker in ("## Authority boundaries", "Hybrid (D-272)", "ally_trait"):
            assert marker in candidate[0]["text"]
        assert violence_line(sim.state, "low") in messages[-1]["content"]
        assert pilot.START not in candidate[0]["text"]
        assert (pilot.START in candidate[1]["text"]) == (name != "ordinary")
        assert sum(b["text"].count(pilot.START) for b in original) == 1
    assert len(prefixes) == 1


def test_ops04_ineligible_pending_and_rescue_do_not_depend_on_due_text() -> None:
    for name in ("pending", "rescue"):
        sim = pilot.cases()[name]
        sim.state.class_id = "cutpurse"
        assert not beasts.entitled(sim.state, DATA)
        assert pilot.needed(sim.state, DATA)


def test_ops04_prompt_drift_stops_the_pilot() -> None:
    malformed: list[dict[str, Any]] = [{"text": "changed"}, {"text": ""}]
    with pytest.raises(ValueError):
        pilot.variant(malformed, keeper().state, DATA)


def test_ops04_paired_turns_match_for_offers_and_retries() -> None:
    rows = [r for r in pilot.rehearse() if r["turn"]]
    assert all(r["equal"] and not r["fallback"] for r in rows)
    assert {r["case"] for r in rows if r["offered"]} == {"first", "talent", "oath", "affinity"}
    assert sum(r["rejected"] for r in rows) == 1


def test_each_state_has_only_two_distinct_prompts() -> None:
    for name, sim in pilot.cases().items():
        full, _ = assemble(sim.state, WORLD, [], pilot.MOVE, turn=sim.turn)
        split = pilot.variant(full, sim.state, DATA)
        inline = pilot.variant(full, sim.state, DATA, inline=True)
        assert inline == (split if name == "ordinary" else full)
        assert full != split


def test_meter_separates_cache_writes_reads_and_unknowns() -> None:
    from types import SimpleNamespace

    usage = SimpleNamespace(input_tokens=42, output_tokens=7, cache_creation_input_tokens=55)
    sdk = SimpleNamespace(messages=SimpleNamespace(create=lambda **_: SimpleNamespace(usage=usage)))
    meter = pilot.Meter(sdk)
    meter.create(messages=[{"content": "test"}])
    usage.cache_read_input_tokens = 55
    usage.cache_creation_input_tokens = 0
    meter.create(messages=[{"content": "[That narration was not shown, because the reply is empty]"}])
    assert meter.prose_retries == 1
    assert meter.calls[0]["cache_read_input_tokens"] is None
    assert meter.calls[0]["cache_creation_input_tokens"] == 55
    assert meter.calls[1]["cache_read_input_tokens"] == 55
    assert meter.calls[1]["cache_creation_input_tokens"] == 0
