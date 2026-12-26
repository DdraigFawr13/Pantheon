"""What the cards say of Summoning (MF15.S8, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/summoning.py`; every number comes from `world/data/affinities/summoning.yaml`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.state import Foe, GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

ALWAYS = "It always works. You don't roll for it."
GOOD = "[[good_hit|good hit]]"
CREATURE = "[[path_your_creature|creature]]"
ON_WAY = "[[path_on_its_way|on its way]]"
HP_ONLY_ON_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest still happens."
)
WHATEVER = "even if it is [[blocking|blocking]]"
PICKS = {"weapon": "Its weapon", "armour": "Its armour"}  # What Rust Eater asks.
EVERY = {2: "second", 3: "third", 4: "fourth", 5: "fifth"}


def _numbers(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


def _prone(use: Use) -> str:
    from pantheon.ui.cli.skill_cards import condition_word

    return condition_word(use.data, "prone")


def _times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


# Whole cards ------------------------------------------------------------------------------------------------

type _Lines = Callable[[Use, dict[str, Any]], list[str]]


def _attack(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import attack_card

        return attack_card(use, lead, does(use, _numbers(use)))

    return made


def _block(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import block_card

        return block_card(use, lead, does(use, _numbers(use)))

    return made


def _unrolled(lead: str, does: _Lines) -> Callable[[Use], Card]:
    """One that needs no roll and is no block."""

    def made(use: Use) -> Card:
        from pantheon.ui.cli.cards import MOVE_COST, card
        from pantheon.ui.cli.skill_cards import facts_of

        return card(lead, [*does(use, _numbers(use)), ALWAYS], None, facts_of(use, MOVE_COST))

    return made


def _bat_swarm(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import ATTACKER

    return [
        "Bats cover the foe's eyes. If it was about to attack you and there is another foe, it attacks that "
        f"one instead, which loses {use.foes(p['hits'])}. {ATTACKER}",
        f"On a Success at a cost, it still attacks you, but its attack does {p['cut']} % less damage.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _burrowing_worm(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Choose a foe or yourself. The worm comes up next turn, after your move and before your foes attack.",
        f"Under a foe: it is {_prone(use)}, {WHATEVER}. Its attack that turn does half damage. "
        "If that foe is down by then, it comes up under another one.",
        "Under you: the worm carries you out of reach, and no attack reaches you that turn.",
    ]


def _rust_eater(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word

    word, turns = condition_word, use.longer(p["exchanges"]) - 1
    return [
        "A creature eats a part of the foe's gear. You choose which, after you see your roll.",
        f"Its weapon: the foe is {word(use.data, 'disarmed')}. Its attacks do half damage for the next "
        f"{turns} turns.",
        f"Its armour: the foe is {word(use.data, 'sundered')}. For the next {turns} turns, a block doesn't "
        "protect it.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _open_call(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "One of three creatures comes. Each is as likely as the others:",
        f"One attacks. Every foe loses {use.takes(p['hits'])}, {WHATEVER}.",
        "One stands before you. No attack reaches you this turn.",
        f"One heals you for {use.hp(p['heal'])} HP.",
        "This is no block, so only the second one protects you from this turn's attacks.",
    ]


def _distant_roar(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "No foe dares to attack you this turn.",
        f"If a creature of yours is {ON_WAY}, no foe attacks you next turn either.",
    ]


def _trampling_herd(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [
        f"Every other foe loses {use.takes(p['hits'])}, {WHATEVER}.",
        f"A foe that was {_prone(use)} before this loses {use.more(p['more'])}.",
        f"Then every foe is {_prone(use)} {span(use.longer(p['exchanges']))}: its attacks do half damage.",
        "If the foe you choose is [[blocking|blocking]], it loses HP only on a Triumph. The rest still "
        "happens.",
    ]


def _winged_guardian(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK
    from pantheon.ui.cli.skill_cards import span

    return [
        "Choose yourself or a foe.",
        f"You: {span(p['turns'])}, the first attack on you each turn misses.",
        "A foe: it is lifted out of the fight and can't attack this turn. At the end of the turn it falls "
        f"and loses {use.takes(p['hits'], later=True)}. Next turn it is {_prone(use)}, so its attack does "
        "half damage.",
        NO_LOCK,
    ]


def _burning_creature(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word, span

    return [
        f"If your {CREATURE} is with you, every other foe is also {condition_word(use.data, 'burning')} "
        f"{span(use.longer(p['exchanges']))}.",
        "If the foe you choose is [[blocking|blocking]], it loses HP only on a Triumph. The rest still "
        "happens.",
    ]


def _trade_wounds(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You move wounds between you and your {CREATURE}. Choose who heals.",
        f"You: you heal {use.hp(p['heal'])} HP, and the creature can protect you 1 time less. If it could do "
        "that only once more, it goes home.",
        f"Your creature: you lose {use.hp(p['pays'])} HP, and it can protect you 1 more time. It can't get "
        "more than it came with.",
        "You can use this only while a creature is with you.",
    ]


def _signed_contract(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [
        f"When your {CREATURE} protects you {span(p['turns'])}, the attack does no damage at all, not half.",
        "Without a creature that protects you, this is only a block.",
    ]


def _arrive_now(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"What is {ON_WAY} comes at the end of this turn.",
        HP_ONLY_ON_TRIUMPH,
        "If you carry the path On Its Way, you can use this only while something is on its way.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _yours(p: Of) -> list[str]:
    def one(name: str) -> str:
        uses, every = p.effect(f"own_{name}", "uses"), p.effect(f"own_{name}", "every")
        return f"{p.skill(name)}: it can protect you {_times(uses)}, and attacks every {EVERY[every]} turn."

    return [
        "One creature can stand beside you. With any move, you can tell it to protect you or to attack. It "
        "does that until you tell it something else. At first it protects you.",
        f"Protect: the first attack on you each turn does {p['cut']} % less damage. After the last time, the "
        "creature goes home.",
        f"Attack: at the end of a turn, a foe loses {p.takes(1, later=True)}, even if it is "
        "[[blocking|blocking]]. Then the creature needs some turns before it can attack again.",
        one("summon_giant"),
        one("summon_hunter"),
        "A new creature sends the old one home. So does anything else that comes to stand beside you, but "
        "not your companion.",
    ]


def _coming(p: Of) -> list[str]:
    def one(name: str, more: str = "") -> str:
        hits, turns = p.effect(f"own_{name}", "hits"), p.effect(f"own_{name}", "turns")
        when = "the end of next turn" if turns == 1 else f"the end of the {EVERY[turns]} turn after this one"
        return f"{p.skill(name)} comes at {when}. A foe loses {p.takes(hits, later=True)}{more}."

    others = p.takes(p.effect("own_distant_dragon", "others"), later=True)
    return [
        "What you call comes some turns later. Only one can be on its way at a time.",
        one("quick_imp"),
        one("horned_charger", ", and every foe is [[prone|Prone]] the turn after"),
        one("distant_dragon", f", and every other foe loses {others}"),
        "A block doesn't protect a foe from any of them.",
        f"{p.skill('call_it_closer')} makes it come sooner.",
    ]


def _called(use: Use, a: Active) -> list[str]:
    p, who = a.params, a.params["who"]
    return [
        f"A {who} stands beside you. At first it protects you: the first attack on you each turn does half "
        "damage, starting this turn.",
        f"It can do that {_times(p['uses'])}. Then it goes home.",
        "With any later move, you can tell it to attack instead. It attacks at the end of every "
        f"{EVERY[p['every']]} turn, and a foe loses {use.takes(p['hits'], later=True)}.",
        "A creature that is with you already goes home.",
    ]


def _rush(use: Use, a: Active) -> list[str]:
    return [
        f"Your {CREATURE} attacks the foe you choose: it loses {use.takes(a.params['hits'])}, {WHATEVER}.",
        "It does this even if it has just attacked. Its turns until the next attack start anew.",
        "You need a creature with you.",
    ]


def _as_one(use: Use, a: Active) -> list[str]:
    return [
        f"If you told your {CREATURE} to attack, before or with this move, the foe loses "
        f"{use.more(a.params['hits'])}.",
    ]


def _calls(use: Use, a: Active) -> list[str]:
    p = a.params
    turns = int(p["turns"])
    when = (
        "at the end of next turn" if turns == 1 else f"at the end of the {EVERY[turns]} turn after this one"
    )
    said = [f"You call a {p['who']}. It comes {when}, and a foe loses {use.takes(p['hits'], later=True)}, "
            f"{WHATEVER}."]  # fmt: skip
    if p.get("others"):
        said.append(f"Every other foe loses {use.takes(p['others'], later=True)}.")
    if p.get("exchanges"):
        said.append(f"The turn after it comes, every foe is {_prone(use)}: its attack does half damage.")
    return [*said, "You can't use this while something is on its way."]


def _closer(use: Use, a: Active) -> list[str]:
    from pantheon.ui.cli.cards import count

    return [
        f"If the foe loses HP, what is {ON_WAY} comes {count(a.params['turns'], 'turn')} sooner.",
        "You can use this only while something is on its way.",
    ]


# What is chosen with a move ---------------------------------------------------------------------------------


def _chosen(sim: Simulation, choice: str) -> Sequence[str] | None:
    """What an order does, with the fight's copy changed so that the rest of the card knows of it."""
    from pantheon.engine.own import summoning as rules
    from pantheon.engine.own.parts import note
    from pantheon.ui.cli.cards import Fighter, count

    state, data, fight = sim.state, sim.rules.data, sim.state.fight
    assert fight is not None
    if choice not in (rules.ATTACK, rules.PROTECT) or not (skill := rules.creature(state)):
        return None
    note(sim, rules.TOLD, 1 if choice == rules.ATTACK else None)
    effect = next(e for e in data.effects if e.id == f"own_{skill}")
    who = str(effect.params["who"])
    if choice == rules.PROTECT:
        times = count(fight.own[rules.USES], "more time", "more times")
        return [f"Your {who} protects you: the first attack on you does half damage. It can do that {times}."]
    wait = max(0, fight.own[rules.SINCE] + int(str(effect.params["every"])) - fight.exchange)
    takes = Fighter(state, data).takes(int(str(effect.params["hits"])), later=True)
    when = f"in {count(wait, 'turn')}" if wait else "at the end of this turn"
    return [
        f"Your {who} attacks {when}: a foe loses {takes}. Until you say otherwise, it doesn't protect you."
    ]


def _asked(state: GameState, foe: Foe, choice: str) -> str | None:
    return PICKS.get(choice)


WORDS = Words(
    paths={"your_creature": _yours, "on_its_way": _coming},
    leads={
        "your_creature": "A creature stands beside you, and protects you or attacks as you tell it.",
        "on_its_way": "Call something from far away, and hold out until it comes.",
    },
    both={
        "summoning": lambda p: (
            f"Each time your creature protects you, what is on its way comes {p['sooner']} turn sooner."
        )
    },
    own={"creature": _called, "rush": _rush, "as_one": _as_one, "calls": _calls, "closer": _closer},
    purpose={
        "creature": "have a creature that protects you or attacks",
        "rush": "make your creature attack at once",
        "as_one": "hit harder together with your creature",
        "calls": "have something hit your foes later",
        "closer": "bring what you called sooner",
    },
    without_a_hit=frozenset({"creature", "rush", "calls"}),
    says={
        "tiny_servant": (
            "Call a tiny creature that fetches one small thing.",
            "You have to see the thing. The creature is as big as your hand.",
        ),
        "glowing_moth": ("Call a bright moth that lights your way.", "It stays for an hour."),
        "know_the_creature": (
            "Look at a strange creature and learn about it.",
            "You know where it comes from and what it wants.",
        ),
        "night_watcher": (
            "Call a small creature that watches over your camp until morning.",
            "It wakes you if anyone comes.",
        ),
        "pack_carrier": ("Call a strong, slow creature that carries your bags.", "It stays for a day."),
        "keyhole_crawler": (
            "Send a thin creature through a crack.",
            "It comes back and tells you what is on the other side.",
        ),
        "riding_beast": (
            "Call a creature that you can ride.",
            "It is as fast as a horse, and stays for half a day.",
        ),
        "flying_mount": (
            "Call a winged creature that carries you and one other person.",
            "It takes you over one wall, river or gap.",
        ),
        "strange_advisor": (
            "Ask an old creature one question.",
            "It can be about magic, monsters or far places. If the creature doesn't know, it tells you so.",
        ),
    },
    chosen=_chosen,
    asked=_asked,
    marks={},
    written={
        "bat_swarm": _attack("Attack, and turn the foe on another one.", _bat_swarm),
        "burrowing_worm": _block("Block, and send a worm that comes up next turn.", _burrowing_worm),
        "rust_eater": _attack("Attack, and ruin the foe's weapon or armour.", _rust_eater),
        "open_call": _unrolled("Call one of three creatures, at random.", _open_call),
        "distant_roar": _unrolled("Keep every foe from attacking.", _distant_roar),
        "trampling_herd": _attack("Hit every foe, and knock them all down.", _trampling_herd),
        "winged_guardian": _block("Block, and lift yourself or a foe.", _winged_guardian),
        "burning_creature": _attack("Attack, and set every foe on fire.", _burning_creature),
        "trade_wounds": _block("Block, and move wounds between you and your creature.", _trade_wounds),
        "signed_contract": _block("Block, and make your creature stop whole attacks.", _signed_contract),
        "arrive_now": _attack("Attack, and bring what you called at once.", _arrive_now),
    },
)
