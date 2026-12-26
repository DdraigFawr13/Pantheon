"""The quick start (D-242): the player gives a name and the stat that comes first, and the dice settle the
rest of a new character on the affinity rules. The page only sends the two answers (GAME-02)."""

from __future__ import annotations

from itertools import permutations

from pantheon.engine import talents
from pantheon.engine.commands import RANDOM, CharacterChoices, choose_profession
from pantheon.engine.progression import open_offer, pick_skill
from pantheon.engine.state import STATS
from pantheon.engine.timeline import Rejected, Simulation

# What the character may owe, and to whom: small things a story can pick up. Assumed wording (D-242).
DEBTS = (
    "A favour to an older sister, who once took the blame",
    "A favour to a neighbour who kept a secret",
    "Two weeks' wages to a cook who covered a shift",
    "The price of a winter coat, to a tailor back home",
    "An honest answer to an old friend, about the night they left",
    "The name of a thief, promised to a market guard",
)
AGES = range(16, 31)


def roll(sim: Simulation, name: str, stat: str) -> CharacterChoices:
    """Everything `create_character` asks for. `stat` ends as the one highest stat, whatever the people and
    the origin add to the others."""
    if stat not in STATS:
        raise Rejected(f"a quick start puts one of these first: {', '.join(STATS)}")
    data = sim.rules.data

    def one(options: tuple[str, ...]) -> str:
        return sim.rng.choose_distinct("world", options, 1)[0]

    people = {p.id: p for p in data.peoples}[one(tuple(p.id for p in data.peoples))]
    origin = {o.id: o for o in data.origins.origins}[one(tuple(o.id for o in data.origins.origins))]
    people_stat = stat if people.stat == "any" else people.stat
    orders = []
    for rest in permutations([s for s in STATS if s != stat]):
        stats = dict(zip((stat, *rest), data.origins.stat_array, strict=True))
        final = {s: n + 3 * (s == people_stat) + 2 * (s == origin.stat) for s, n in stats.items()}
        if all(final[s] < final[stat] for s in rest):
            orders.append(stats)
    return CharacterChoices(
        name=name,
        people=people.id,
        origin=origin.id,
        age=AGES[sim.rng.roll("world", len(AGES)) - 1],
        flaw=one(tuple(data.origins.flaws)),
        debt=one(DEBTS),
        stats=orders[sim.rng.roll("world", len(orders)) - 1],
        people_stat=people_stat if people.stat == "any" else None,
        innate_affinity=RANDOM,
        ruleset="affinity",
        quick=True,
    )


def settle(sim: Simulation) -> None:
    """The picks a new character owes before the opening, each one rolled from what is on offer."""
    state, data = sim.state, sim.rules.data

    def one(options: list[str]) -> str:
        return sim.rng.choose_distinct("world", tuple(options), 1)[0]

    if state.talent_offers:
        talents.choose_talent(sim, one(state.talent_offers))
    while state.skill_offers:
        pick_skill(sim, one(open_offer(state)))
    if state.needs_profession:
        choose_profession(sim, one(list(data.professions.all())))
