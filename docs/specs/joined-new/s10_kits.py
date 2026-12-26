"""The fights of MF15.S10a: each joined skill played by a short plan, beside the same kit without it.

    BALANCE_LEVEL=1 uv run python docs/specs/joined-new/s10_kits.py [runs] [name ...]"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "scripts"))

import balance_kits  # noqa: E402
import balance_sim  # noqa: E402
from kit_base import Kit, first, guard, heavy, hit  # noqa: E402
from lab import draft  # noqa: E402
from own_kits import conjuring as con  # noqa: E402
from own_kits import summoning as summ  # noqa: E402

from pantheon.engine import answers, own  # noqa: E402
from pantheon.engine.own import conjuring, illusion, poison, summoning  # noqa: E402
from pantheon.engine.traits import skill_data  # noqa: E402

TWO = balance_sim.Scenario("two", "2 strong foes", "elite", 2)
SHOWN = ("minions", "elite", "two")


def fight(sim):
    return sim.state.fight


def left(sim):
    return sum(f.hits_left for f in fight(sim).reachable)


def answered(plan):
    """What a skill asks after its hit is answered first, with the first choice it gives."""

    def moves(sim, stat, mode):
        held = answers.asked(sim.state)
        if held is None:
            return plan(sim, stat, mode)
        skill = skill_data(sim.state, sim.rules.data, held.skill)
        choice = own.asks(sim.state, sim.rules.data, skill, held.target)[0]
        return [{**hit(sim, stat, held.skill), "target": held.target, "choice": choice}]

    return moves


def base(ward, bolt):
    def moves(sim, stat, mode):
        if mode == "defend":
            return [guard(stat, ward)]
        return [*([guard(stat, ward)] if mode == "fight" and heavy(sim) else []), hit(sim, stat, bolt)]

    return moves


FORCE, SAND = base("soften_the_blow", "force_bolt"), base("dust_cloak", "sand_spray")


def pendulum(sim, stat, mode):
    due = fight(sim).own.get("pendulum")
    if due == fight(sim).exchange:
        return [guard(stat, "soften_the_blow")]
    ready = due is None and mode != "defend" and left(sim) > 1
    return [*([hit(sim, stat, "pendulum")] if ready else []), *FORCE(sim, stat, mode)]


def doubles(burst):
    def moves(sim, stat, mode):
        up = illusion._held(sim.state)
        found = [guard(stat, "shimmer")] if mode == "defend" else [hit(sim, stat, "false_blade")]
        make = [guard(stat, "make_doubles")]
        if burst and (up == 2 or (not up and mode == "defend")) and not fight(sim).own.get("bursting"):
            make = [guard(stat, "bursting_double"), *make]
        return [*make, *found] if mode == "defend" or heavy(sim) or (not up and left(sim) > 2) else found

    return moves


def thrown(sim, stat, mode):
    found, up = THINGS(sim, stat, mode), kinds(sim)
    if mode == "defend" or not up:
        return found
    foe = first(sim)
    want = "net" if foe.intent == "heavy" and "net" in up else "shield" if heavy(sim) and "shield" in up else None
    sure = foe.hits_left == 3 or (foe.intent == "guard" and foe.hits_left > 1)
    want = want or ("sword" if "sword" in up and sure else None)
    return [{**hit(sim, stat, "throw_what_stands"), "choice": want}, *found] if want else found


def kinds(sim):
    return [{"weapon": "sword", "burning_sword": "sword"}.get(t.kind, t.kind) for t in conjuring.things(sim.state)]


THINGS = con._play("t", rare=False)


def copied(sim, stat, mode):
    found, up = THINGS(sim, stat, mode), kinds(sim)
    want = next((k for k in ("net", "shield", "sword") if k in up), None)
    now = want and (mode == "defend" or heavy(sim) or left(sim) > 3)
    return [{**guard(stat, "sand_copy"), "choice": want}, *found] if now else found


HUNTER = summ._yours("summon_hunter", everything=False)


def hunter_with(skill):
    def moves(sim, stat, mode):
        found, up = HUNTER(sim, stat, mode), summoning.creature(sim.state)
        if not up:
            return found
        own = fight(sim).own
        if skill == "teach_a_spell":
            now = "taught" not in fight(sim).own_words and (mode == "defend" or heavy(sim))
            return [guard(stat, skill), *found] if now else found
        if skill == "take_its_turn":
            return [hit(sim, stat, skill), *found] if mode != "defend" and left(sim) > 1 else found
        if mode == "offense" or (mode == "fight" and not heavy(sim) and left(sim) > 3):
            armed = own.get("creature_sword")
            return found if armed else [{**guard(stat, skill), "choice": "sword"}, *found]
        if mode == "defend" or heavy(sim):
            return [{**guard(stat, skill), "choice": "shield"}, *found]
        return found

    return moves


def dart_hunter(teach):
    inner = hunter_with("teach_a_spell") if teach else HUNTER

    def moves(sim, stat, mode):
        found = inner(sim, stat, mode)
        return [{**m, "skill": "poison_dart"} if m.get("skill") == "bat_swarm" else m for m in found]

    return moves


def buried(sim, stat, mode):
    found = SAND(sim, stat, mode)
    waits = fight(sim).own_words.get("buried_spell")
    now = not waits and (mode == "defend" or heavy(sim) or first(sim).intent == "guard")
    return [{**guard(stat, "buried_spell"), "choice": "sand_spray"}, *found] if now else found


def doses(skill=None):
    def moves(sim, stat, mode):
        foe = first(sim)
        full = foe.own.get(poison.DOSES, 0) >= 2 and foe.intent != "guard"
        stop = [{**guard(stat, "paralyse"), "target": foe.id}] if full and (heavy(sim) or mode == "defend") else []
        ward = [guard(stat, "toxic_skin")] if mode == "defend" or (mode == "fight" and heavy(sim)) else []
        dart = [] if mode == "defend" else [hit(sim, stat, "poison_dart")]
        if skill == "brew_poison":
            many = len(fight(sim).reachable) > 1 or heavy(sim) or mode == "defend"
            brew = [{**guard(stat, skill), "choice": "2 doses"}] if many and left(sim) > 1 else []
            return [*brew, *stop, *ward, *dart]
        turn = fight(sim).exchange
        if skill == "imaginary_poison":
            now = foe.hits_left <= 4
        else:
            now = skill and not foe.own.get("long_ago") and (turn >= 4 or foe.hits_left <= 1 + turn / 2)
        return [*stop, *ward, *([hit(sim, stat, skill)] if skill and now and mode != "defend" else []), *dart]

    return moves


def glass(sim, stat, mode):
    found, own, now = SAND(sim, stat, mode), fight(sim).own, fight(sim).exchange
    since = own.get("hourglass")
    if since is None:
        fits = own.get("glass_turned", 0) < now and (mode == "defend" or heavy(sim) or left(sim) > 3)
        return [guard(stat, "hourglass"), *found] if fits else found
    turn = mode != "defend" and now - since >= 3 or (now > since and first(sim).hits_left <= 2 and not heavy(sim))
    return [{**m, "choice": "turn it over"} for m in found] + found if turn and mode != "defend" else found


F, S = ("force_bolt", "soften_the_blow"), ("sand_spray", "dust_cloak")
I, C = ("false_blade", "shimmer", "make_doubles"), (*con._PLAIN, "conjure_sword", "conjure_shield", "conjure_net")
H, P = (*summ._PLAIN, "summon_hunter"), ("poison_dart", "toxic_skin", "paralyse")
PAIRS = [
    ("Force, no path", F, FORCE, "vigor", {"pendulum": pendulum}),
    ("Which One Is You", I, doubles(False), "presence", {"bursting_double": doubles(True)}),
    ("Things That Stand", C, THINGS, "intellect", {"throw_what_stands": thrown, "sand_copy": copied}),
    ("Your Creature, hunter", H, HUNTER, "presence", {k: hunter_with(k) for k in ("arm_your_creature", "take_its_turn")}),
    ("Hunter, Poison Dart", (*H, "poison_dart"), dart_hunter(False), "presence", {"teach_a_spell": dart_hunter(True)}),
    ("Sand, no path", S, SAND, "agility", {"buried_spell": buried, "hourglass": glass}),
    ("Doses That Add Up", P, doses(), "agility", {k: doses(k) for k in ("brew_poison", "imaginary_poison", "poisoned_long_ago")}),
]
KITS = []
for name, skills, plan, stat, more in PAIRS:
    KITS.append(Kit(name, "x", skills, answered(plan), "", stat=stat))
    KITS += [Kit(f"  + {k}", "x", (*skills, k), answered(p), "", stat=stat) for k, p in more.items()]


def one(args):
    which, runs = args
    fights = balance_sim.scenarios_for
    balance_sim.scenarios_for = lambda data: [*fights(data), TWO]
    balance_kits.FIGHTS = SHOWN
    ready = draft.load(HERE / "s10.yaml", balance_sim.load_rules())
    with ready.running():
        return balance_kits.measure(ready.rules, KITS[which], runs)


if __name__ == "__main__":
    runs, only = int(sys.argv[1]) if len(sys.argv) > 1 else 200, sys.argv[2:]
    picked = [i for i, k in enumerate(KITS) if not only or any(o in k.name for o in only)]
    print(f"{'kit':28}" + "".join(f"{c:>9}" for c in (*SHOWN, "offense", "defense", "control", "sustain")))
    with ProcessPoolExecutor(4) as pool:
        for i, row in zip(picked, pool.map(one, [(i, runs) for i in picked]), strict=True):
            wins = "".join(f"{100 * row[c]:9.1f}" for c in SHOWN)
            print(f"{KITS[i].name:28}{wins}" + "".join(f"{row[c]:9.2f}" for c in ("offense", "defense", "control", "sustain")))
