"""Build 7. Run python -m scripts.prompt_pilot from the checkout. No campaign or prompt dumps."""

from __future__ import annotations

import argparse
import json
from typing import Any

from pantheon.engine import beasts
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.llm.client import LLMClient, LLMReply
from pantheon.llm.mock import MockClient
from pantheon.memory.budget import estimate
from pantheon.narrator.assemble import assemble
from pantheon.narrator.loop import TurnOutcome, take_turn
from pantheon.world.schemas import GameData
from tests.conftest import WORLD
from tests.engine.test_beasts import ANIMAL, bonded, fight, keeper, left_behind
from tests.engine.test_rest_skills_regions import DATA, call
from tests.engine.test_talent_moves_d197 import held
from tests.narrator.test_loop import NONE, SUGGEST, tools
from tests.narrator.test_loop import call as tool_call

START = "- A character may bond with a beast,"
KEEP = "When the player calls on a class trait"
MOVE = "I sit down by the reeds and wait."
Blocks = list[dict[str, Any]]


def needed(state: GameState, data: GameData) -> bool:
    # Eligibility precedes the first offer. A missing animal may have no beasts.lines entry.
    return state.beast is not None or state.beast_offer is not None or beasts.entitled(state, data)


def variant(system: Blocks, state: GameState, data: GameData, *, inline: bool = False) -> Blocks:
    """Move only the bond rules past the cache boundary. Refuse ambiguous template edits."""
    if len(system) != 2:
        raise ValueError("Unexpected cache layout.")
    prefix = system[0]["text"]
    if prefix.count(START) != 1 or prefix.count(KEEP) != 1:
        raise ValueError("Review the narrator template before comparing prompts.")
    before, _, rest = prefix.partition(START)
    line, _, tail = rest.partition("\n")
    body, marker, shared = line.partition(KEEP)
    if not marker or "ally_trait" not in shared or "offer_beast" not in body:
        raise ValueError("The beast and ally rules changed.")
    if inline and needed(state, data):
        return system
    stable = before + "- " + marker + shared + "\n" + tail
    extra = "\n\n" + START + body.rstrip() if needed(state, data) else ""
    return [system[0] | {"text": stable}, system[1] | {"text": system[1]["text"] + extra}]


def cases() -> dict[str, Simulation]:
    pending = keeper()
    call(pending, "offer_beast", **ANIMAL)
    waiting = bonded()
    beasts.wait(waiting)
    refused = keeper()
    call(refused, "offer_beast", **ANIMAL)
    beasts.answer(refused, yes=False)
    affinity = keeper("cutpurse")
    affinity.state.ruleset, affinity.state.class_id = "affinity", None
    affinity.state.affinity_values["beast"] = 25
    oath = keeper("cutpurse")
    gift = next(o for o in DATA.oaths if any(g.kind == "companion" for g in o.gifts.at("chosen")))
    oath.state.oaths, oath.state.main_oath = [gift.id], gift.id
    oath.state.oath_levels[gift.id] = "chosen"
    talent = held("chosen_by_a_beast")
    talent.state.affinity_values["beast"] = 0
    return {
        "talent": talent,
        "ordinary": keeper("cutpurse"),
        "first": keeper(),
        "pending": pending,
        "bonded": bonded(),
        "waiting": waiting,
        "rescue": left_behind(),
        "refused": refused,
        "combat": fight(keeper()),
        "affinity": affinity,
        "oath": oath,
    }


class Candidate:
    """Change only the system blocks sent to the client. Leave tools and history intact."""

    def __init__(self, client: LLMClient, sim: Simulation, inline: bool):
        self.inline = inline
        self.client, self.sim = client, sim

    def complete(
        self, system: Blocks, messages: Blocks, tools: Blocks | None, *, fast: bool = False
    ) -> LLMReply:
        selected = variant(system, self.sim.state, self.sim.rules.data, inline=self.inline)
        return self.client.complete(selected, messages, tools, fast=fast)


def play(sim: Simulation, client: LLMClient, arm: str) -> TurnOutcome:
    return take_turn(
        Candidate(client, sim, arm == "inline") if arm != "baseline" else client,
        WORLD,
        sim.rules,
        sim.state.model_copy(deep=True),
        sim.rng.state(),
        [],
        MOVE,
        sim.turn,
    )


ARMS = ("baseline", "split", "inline")


def rehearse() -> list[dict[str, Any]]:
    rows = []
    for name, sim in cases().items():
        system, _ = assemble(sim.state, WORLD, [], MOVE, turn=sim.turn)
        other = variant(system, sim.state, DATA)
        delta = [estimate(b["text"]) - estimate(a["text"]) for a, b in zip(system, other, strict=True)]
        row = {"case": name, "prefix_est_delta": delta[0], "suffix_est_delta": delta[1]}
        inline = variant(system, sim.state, DATA, inline=True)
        row["inline_est_delta"] = estimate(inline[0]["text"]) - estimate(system[0]["text"])
        # The referee script is for quiet moves only. A pending menu is inspected, never answered.
        if name in ("pending", "combat"):
            rows.append(row | {"turn": False})
            continue
        script = [NONE]
        if name == "ordinary":
            script.append(LLMReply())  # The same rejected empty narration on both sides.
        offered = name in ("first", "affinity", "oath", "talent")
        script.append(
            LLMReply(text="A marsh wolf settled beside the reeds." if offered else "The reeds swayed.")
        )
        if offered:
            script.append(tools(tool_call("offer_beast", kind=ANIMAL["kind"], way=ANIMAL["way"])))
        script.append(SUGGEST)
        clients = [MockClient(script) for _ in ARMS]
        a, b, c = [play(sim, client, arm) for client, arm in zip(clients, ARMS, strict=True)]

        def requests(client: MockClient) -> list[dict[str, Any]]:
            return [{k: v for k, v in case.items() if k != "system"} for case in client.calls]

        rows.append(
            row
            | {
                "turn": True,
                "equal": a == b == c and requests(clients[0]) == requests(clients[1]) == requests(clients[2]),
                "calls_per_arm": len(clients[0].calls),
                "fallback": b.is_fallback,
                "offered": any(t == "beast_offered" for t, _ in b.events),
                "rejected": sum(line.startswith("rejected ") for line in b.log),
            }
        )
    return rows


class Meter:
    """Wrap the configured SDK at the usage boundary, before the game folds token counters."""

    def __init__(self, sdk: Any):
        self.sdk = sdk
        self.messages = self
        self.calls: list[dict[str, int | None]] = []
        self.prose_retries = 0

    def create(self, **kwargs: Any) -> Any:
        last = kwargs["messages"][-1]["content"]
        if isinstance(last, str) and last.startswith("[That narration was not shown, because "):
            self.prose_retries += 1
        reply = self.sdk.messages.create(**kwargs)
        self.calls.append(
            {
                field: getattr(reply.usage, field, None)
                for field in (
                    "input_tokens",
                    "cache_creation_input_tokens",
                    "cache_read_input_tokens",
                    "output_tokens",
                )
            }
        )
        return reply


def measure(sim: Simulation, arm: str, meter: Meter, model: str, think: bool) -> dict[str, Any]:
    from pantheon.llm.anthropic_adapter import AnthropicClient

    start, retries = len(meter.calls), meter.prose_retries
    client = AnthropicClient(model, think=think, client=meter)
    outcome = play(sim, client, arm)
    if any(line.startswith("model unavailable") for line in outcome.log):
        raise RuntimeError("Provider unavailable. Discard the incomplete comparison.")
    return {
        "arm": arm,
        "usage": meter.calls[start:],
        "prose_retries": meter.prose_retries - retries,
        "invalid_offer_attempts": sum(x.startswith("rejected offer_beast:") for x in outcome.log),
        "rejections": sum(x.startswith("rejected ") for x in outcome.log),
        "dropped": sum(x.startswith("dropped ") for x in outcome.log),
        "fallback": outcome.is_fallback,
        "preview": outcome.preview is not None,
        "offered": any(t == "beast_offered" for t, _ in outcome.events),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        choices=("ordinary", "first", "waiting", "rescue", "refused"),
        help="Send two distinct synthetic turns to the configured Anthropic API. May incur charges.",
    )
    parser.add_argument("--reverse", action="store_true", help="Run the split prompt before the baseline.")
    args = parser.parse_args()
    if not args.live:
        print(json.dumps(rehearse(), indent=2))
        return

    import os

    from pantheon.config import load_config
    from pantheon.llm.anthropic_adapter import AnthropicClient

    config = load_config()
    if not config.narrator_model or not os.getenv("ANTHROPIC_API_KEY") or config.base_url:
        parser.error("Live usage needs a configured Anthropic model and key. No turns sent.")
    sim = cases()[args.live]
    meter = Meter(AnthropicClient(config.narrator_model).client)
    # On each fixed state inline equals baseline or split. Do not pay for identical requests.
    for arm in ("split", "baseline") if args.reverse else ("baseline", "split"):
        row = measure(sim, arm, meter, config.narrator_model, config.think)
        print(json.dumps({"case": args.live, **row}), flush=True)


if __name__ == "__main__":
    main()
