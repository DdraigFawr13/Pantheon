"""What each marked word on a rules card means: one meaning for each word, used everywhere (D-211).

A card marks a word as `[[id|words shown]]` (`cards.py`); the page opens the meaning in a popup. A meaning is
a title and lines, in the same plain style as a card and with the character's own numbers. A new word is one
row of `WORDS`; every condition a foe can have has its row from its own data. A line may mark other words.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine import foe_hp, gear
from pantheon.engine.combat import INJURY_AMOUNT
from pantheon.engine.magic import INSIGHT_CAST
from pantheon.engine.own import second_rolls
from pantheon.engine.own.parts import CAP
from pantheon.engine.own_paths import CARRIED
from pantheon.engine.state import GameState
from pantheon.ui.cli import path_cards, tier_cards
from pantheon.ui.cli.cards import Card, Fighter, adds, count, levels_add, marked
from pantheon.ui.cli.cards import blow_hp as blow_hp
from pantheon.ui.cli.cards import hp as hp  # Its first home: others import it from here.
from pantheon.world.schemas import Condition, GameData, GroundMark, OwnThing

type Says = Callable[[GameState, GameData], list[str]]


def share(most: int, percent: int) -> int:
    """A percent of a full pool, rounded up as the engine rounds what an item or an Oath gives back."""
    return math.ceil(most * percent / 100)


def _always(*lines: str) -> Says:
    return lambda state, data: list(lines)


def _attack(state: GameState, data: GameData) -> list[str]:
    return [
        "You use your move for the turn to hurt one foe.",
        "On a Triumph, the foe loses twice your [[hits|damage]]. On a Success or a Success at a cost, it "
        "loses your damage once. On a Failure, it loses nothing.",
        "Unless you roll a Failure, the foe you attack can't attack you this turn.",
        "A foe that is blocking loses less: your damage counts one time fewer, except with a "
        "[[strike|Strike]] skill.",
    ]


def _block(state: GameState, data: GameData) -> list[str]:
    less = data.combat.block_percent
    return [
        "You use your move for the turn to protect yourself instead of attacking.",
        "On a Triumph or a Success, this turn's attacks do no damage to you. On a Success at a cost, they do "
        f"{less['success_at_cost']} % less damage. On a Failure, they do full damage.",
        "Some skills block better than this.",
    ]


def _roll(state: GameState, data: GameData) -> list[str]:
    twice = "When a skill gives you a second roll, the choice says so."
    return [
        "The game rolls a die with 20 sides to see how well a move goes, and adds your modifier: what your "
        "stat, your skill, your gear and your Tier bring to it.",
        "You see your modifier before you roll, but not how hard the thing is. The scene shows you that.",
        "The four results, from best to worst: Triumph, Success, Success at a cost (a weaker success), "
        "Failure.",
        "If the total is what you needed or more, you succeed. 6 more than that, or a 20 on the die, is a "
        "Triumph. 1 or 2 too few is a Success at a cost.",
        *([twice] if second_rolls(state, data) else []),
    ]


def _hits(state: GameState, data: GameData) -> list[str]:
    """What a foe's HP is and what one hit takes of it, in the character's own numbers (D-222)."""
    tier, stat, held = max(1, state.tier), foe_hp.best_stat(state), foe_hp.weapon(state, data)
    low, mid, top = _foe_hp(data, tier).values()
    worn, grown = data.item_of(state.equipped.get("weapon", "")), foe_hp.for_level(state, data)
    each = data.combat.hit_per_level_at(tier)  # Of the levels in this tier; the ones before it gave less.
    own, unit = (f"Level {state.level}", "level") if state.level else ("your Renown", "step")
    step = f"{own} ({each} more each {unit})"
    more = [f"plus {held} for your {gear.called(state, worn)}"] if held and worn is not None else []
    if state.conjured or state.edge_attacks:
        more = [
            f"plus {held} for your {state.conjured or 'weapon'}"
            + (" including Mana Blade" if state.edge_attacks else "")
        ]
    more += [f"plus {grown} for {step}"] if grown else []
    talk = f", plus {grown} for {step.split(' (')[0]}" if grown else ""
    return [
        "A foe's health. At 0 HP it is out of the fight.",
        f"At Tier {tier}, a minion has {low} HP, a standard foe {mid} and an elite {top}.",
        f"Your attack does damage equal to {', '.join(['the stat you roll', *more])}. The foe loses that "
        "much HP.",
        f"The numbers on your cards are for {stat.capitalize()}, your best stat: with it, a plain attack "
        f"does {foe_hp.hit(state, data)}. An attack that rolls a lower stat does less.",
        "On a Triumph, a plain attack does twice as much. If half is enough to beat the foe, the other half "
        "goes to the next foe.",
        f"When you talk a foe down, it loses HP too: the stat you roll{talk}, and twice that on a Triumph.",
    ]


def _companion_hits(state: GameState, data: GameData) -> list[str]:
    """A companion's health, which stays a count of hits (D-222)."""
    heavy = data.companions.heavy_blow_hits if data.companions is not None else 1
    return [
        "How much more a [[companion|companion]] can take in a fight. Their health is counted in hits, not "
        "in HP.",
        f"Each attack of a foe that gets through to them takes 1 hit, and a [[heavy|heavy attack]] {heavy}. "
        "At 0 hits they are out of the fight.",
    ]


def _and_level(state: GameState, data: GameData) -> str:
    grown = foe_hp.for_level(state, data)
    return f", plus {grown} for your {'level' if state.level else 'Renown'}" if grown else ""


def _foe_hp(data: GameData, tier: int) -> dict[str, int]:
    """The HP of each sort of foe of a tier, the weakest first."""
    rows = sorted(data.combat.threats.items(), key=lambda r: r[1].hits)
    return {name: row.hits * data.combat.hit_hp_at(tier) for name, row in rows}


def _pool(name: str, spells: str) -> Says:
    def says(state: GameState, data: GameData) -> list[str]:
        most = {"mana": state.max_mana, "stamina": state.max_stamina}[name]
        back = math.ceil(most * data.combat.pool_regen_percent / 100)
        return [
            f"What you spend to use {spells}. You can have {most} at most.",
            f"In a fight you get about {back} back in a turn in which you spend no {name}, "
            "and none in a turn in which you do. A [[full_rest|full rest]] gives all of it back.",
        ]

    return says


def _heavy(data: GameData) -> int:
    damage = {i.id: i.damage_percent for i in data.combat.intents}
    return round(damage["heavy"] / damage["strike"])


def _condition(row: Condition) -> Says:
    """A condition's meaning, from its rule."""

    def says(state: GameState, data: GameData) -> list[str]:
        cut = f"Each of its attacks does about {blow_hp(state, data, row.blow_cut)} HP less damage to you."
        surer = f"Your moves against it get {adds(row.check_bonus)}."
        lines = {
            "no_blow": ["The foe can't attack or block."],
            "lose_hit": [
                f"The foe loses {foe_hp.hit(state, data)} [[hits|HP]] at the end of each [[turn|turn]]."
            ],
            "half_blow": ["The foe's attacks do half damage."],
            "no_guard": ["When the foe blocks, that doesn't protect it. Your attacks do full damage."],
            "slowed": [cut, surer],
            "weakened": [cut, surer],
            "strays": ["Each time the foe attacks, it misses half of the time."],
        }[row.effect]
        if row.check_bonus and surer not in lines:  # Held, blinded and prone (D-240).
            lines.append(surer)
        if row.settle_bonus:  # Pinned and disarmed (MF16.S18).
            lines.append(f"Your rolls to get it to give up get {adds(row.settle_bonus)}.")
        if row.id == "away":
            lines = ["The foe is gone from the fight for now. It can't attack, and nothing can hurt it."]
        if row.then is not None:
            lines.append(
                f"When this ends, the foe is [[{row.then}|{row.then}]] for {row.then_exchanges} turns."
            )
        if row.strays_into:
            lines.append("When it misses you, it hits another foe instead, which loses [[hits|HP]].")
        if row.wakes_to is not None:
            after = data.condition_of(row.wakes_to)
            name = after.name if after is not None else row.wakes_to
            lines.append(f"The first time it loses HP, it becomes [[{row.wakes_to}|{name}]] instead.")
        elif row.ends_on_hit:
            lines.append("This ends as soon as the foe loses HP.")
        return lines

    return says


def _count(kind: str) -> Says:
    """Something a skill builds up in a fight and another spends."""

    def says(state: GameState, data: GameData) -> list[str]:
        row = data.counts[kind]
        start = [
            f"If you know a skill that gives you these and one that uses them, you start each fight with "
            f"{row.start}."
        ]
        return [
            "Something that some skills give you in a fight, and others use up.",
            f"You can have {row.max} at most. You lose them when the fight ends.",
            *(start if row.start else []),
        ]

    return says


def _growth(state: GameState, data: GameData) -> list[str]:
    """How a skill grows the way it is used (D-258)."""
    table = data.skill_growth
    assert table is not None
    first, second, third = table.uses
    return [
        "Skills grow through use. Choose one of up to three ways and keep it for good. "
        "What you did with the skill decides up to two of them.",
        f"Look for a choice at {first} and {second} successful uses. From [[tier|Tier]] "
        f"{table.last_from_tier} on, a last choice is possible at {third}.",
        f"If fewer than {table.least} ways fit, your uses still count and the choice waits.",
        f"A Triumph or a Success counts. Outside fights, at most {table.a_day} uses of one skill count each "
        "day.",
        "One way is called Stronger: the numbers on the skill's card go up one step. If the skill is only "
        f"for use outside fights, you get {adds(INSIGHT_CAST)} instead.",
    ]


def _ground(kind: str) -> Says:
    """What the ground does in a fight, from its row."""

    def says(state: GameState, data: GameData) -> list[str]:
        row, label = data.grounds[kind], data.affinities.label

        def mark(put: GroundMark) -> str:
            return f"[[{put.condition}|{put.condition.capitalize()}]]"

        found = []
        if row.miss_one_in:
            found.append(f"Each attack on you misses 1 time in {row.miss_one_in}.")
        if row.flee:
            found.append(f"When you run away, your roll gets {adds(row.flee)}.")
        if row.skills:
            found.append(f"Your {label(row.skills.affinity)} skills get {adds(row.skills.bonus)}.")
        if row.feeds:
            found.append(
                f"Your {label(row.feeds.affinity)} attacks take {Fighter(state, data).more(row.feeds.hits)} "
                "on a Triumph or a Success."
            )
        if row.marks:
            found.append(
                f"On a Triumph or a Success, your {label(row.marks.affinity)} attacks make the foe "
                f"{mark(row.marks)} for {count(row.marks.exchanges, 'turn')}."
            )
        if row.bars:
            found.append(f"No foe can become [[{row.bars}|{row.bars.capitalize()}]].")
        if row.holds:
            found.append(
                f"Every {row.holds.every} turns, all foes become {mark(row.holds)} for the next "
                f"{count(row.holds.exchanges, 'turn').removeprefix('1 ')}."
            )
        if row.guard_heals:
            found.append(f"Each turn you block, you heal {hp(state, row.guard_heals)} HP.")
        if row.guard_defence:
            less = blow_hp(state, data, row.guard_defence)
            found.append(f"Each turn you block, each attack does about {less} HP less damage to you.")
        if row.strikers:
            found.append(
                f"Each foe that attacks you while you block is {mark(row.strikers)} next turn."
                if row.strikers.exchanges == 2
                else f"Each foe that attacks you while you block is {mark(row.strikers)} for the next "
                f"{row.strikers.exchanges - 1} turns."
            )
        if row.ended_by:
            burst = f" Every foe is then {mark(row.burst)}." if row.burst else ""
            found.append(
                f"It ends when your {label(row.ended_by)} attack rolls a Triumph or a Success.{burst}"
            )
        return found

    return says


WORDS: dict[str, tuple[str, Says]] = {
    "blocking": (
        "Blocking",
        lambda state, data: [
            "Some foes block instead of attacking. The fight shows which ones do this turn.",
            "A foe that blocks doesn't attack you this turn, and most attacks take "
            f"{Fighter(state, data).damage(1)} [[hits|HP]] less from it. After that, its next move is a "
            "[[heavy|heavy attack]].",
        ],
    ),
    "heavy": (
        "Heavy attack",
        lambda state, data: [
            "A foe's stronger attack. The fight shows when a foe is about to make one.",
            f"It does {_heavy(data)} times the damage of a plain attack.",
        ],
    ),
    "minion": (
        "Minion",
        lambda state, data: [
            f"The weakest sort of foe. At your Tier, it has {_foe_hp(data, max(1, state.tier))['minion']} "
            "[[hits|HP]], "
            "and its attacks do less damage than those of other foes."
        ],
    ),
    "elite": (
        "Elite",
        lambda state, data: [
            f"The strongest sort of foe. At your Tier, it has {_foe_hp(data, max(1, state.tier))['elite']} "
            "[[hits|HP]], its "
            "attacks do more damage, and your moves against it have to reach a higher number."
        ],
    ),
    "shell": (
        "Shell",
        _always(
            "Extra health on top of your HP. Attacks take from the shell first.",
            "It lasts until it is used up or the fight ends. You can have one shell at a time.",
        ),
    ),
    "roll": ("Roll", _roll),
    "turn": ("Turn", _always("You make one move, then the foes attack. That is one turn.")),
    "hits": ("HP", _hits),
    "companion_hits": ("A companion's hits", _companion_hits),
    "attack": ("Attack", _attack),
    "block": ("Block", _block),
    "full_hp": (
        "Full HP",
        lambda state, data: [f"Your health when you are not hurt. Yours is {state.max_hp}."],
    ),
    "zero_hp": ("0 HP", _always("You fall. You can't act, and you may die.")),
    "mana": ("Mana", _pool("mana", "spells")),
    "stamina": ("Stamina", _pool("stamina", "skills of the body, such as a sword cut")),
    "full_rest": (
        "Full rest",
        _always("A night's sleep somewhere safe. The next morning you have all your HP, mana and stamina."),
    ),
    "tier": ("Tier", lambda state, data: tier_cards.road(state)),
    "next_tier": ("The next Tier", tier_cards.next_tier),
    "trial": ("Ascension Trial", tier_cards.trial),
    "growth": ("Growth", _growth),
    "rarity": (
        "Rarity",
        _always("How strong a skill is, from weakest: Common, Uncommon, Rare, Epic, Legendary."),
    ),
    "skill": (
        "Skill",
        _always("Something you have learned to do, listed on your Character tab. A spell is a skill too."),
    ),
    "affinity": (
        "Affinity",
        _always(
            "A kind of magic your character can use, such as Water or Beast. A skill of an affinity has its "
            "name on it.",
        ),
    ),
    "fight_spell": (
        "Fight spell",
        _always("A skill you can use in a fight that belongs to an [[affinity|affinity]], such as Frost."),
    ),
    "everyday_spell": (
        "Everyday spell",
        _always("A small spell for life outside fights, such as making water or lighting a candle."),
    ),
    "bolt": (
        "Bolt",
        _always("A kind of skill: an [[attack|attack]] from a distance. A skill's kind is shown with it."),
    ),
    "strike": (
        "Strike",
        _always(
            "A kind of skill: an [[attack|attack]] from close by. Its full damage also goes through to a "
            "foe that blocks. A skill's kind is shown with it.",
        ),
    ),
    "block_skill": (
        "Blocking skill",
        _always("A skill of the kind Ward, Guard or Wall. A skill's kind is shown with it."),
    ),
    "attack_skill": (
        "Attack skill",
        _always("A skill of the kind Bolt or Strike. A skill's kind is shown with it."),
    ),
    "mend": (
        "Mend",
        _always("A kind of skill: it heals you. A skill's kind is shown with it."),
    ),
    "bind": (
        "Bind",
        _always(
            "A kind of skill: it stops a foe from attacking or blocking for a [[turn|turn]] or more. A "
            "skill's kind is shown with it.",
        ),
    ),
    "kind": (
        "Kind of skill",
        _always(
            "What a skill is for. Bolt and Strike are attacks, Ward, Guard and Wall protect you, Mend heals "
            "you, Bind stops a foe, Sense studies a foe, Move moves you, and Shape is for life outside "
            "fights. A skill's kind is shown with it.",
        ),
    ),
    "move_skill": (
        "Move skill",
        _always(
            "A kind of skill for moving, such as to get out of a fight. A skill's kind is shown with it."
        ),
    ),
    "wait": ("Wait", _always("Some skills can't be used again for a few turns after you use them.")),
    "condition": (
        "Condition",
        _always("Something that affects a foe for some turns, such as [[burning|burning]]."),
    ),
    "weakness": (
        "Weak to",
        lambda state, data: [
            f"A foe that belongs to an [[affinity|affinity]] loses {Fighter(state, data).more(1)} from "
            "skills of certain other affinities. A fire creature is weak to Water, for example.",
        ],
    ),
    "calm": (
        "Get a foe to give in",
        lambda state, data: [
            "A move in a fight. You talk to a foe, calm it or scare it until it stops fighting.",
            "On a Success or a Success at a cost, the foe loses [[hits|HP]] equal to the stat you roll"
            f"{_and_level(state, data)}. On a Triumph, it loses twice as much. On a Failure, it loses "
            "nothing. At 0 HP it gives in, and nobody is hurt.",
            "On a Triumph or a Success, that foe can't attack you this turn.",
        ],
    ),
    "good_hit": (
        "Good hit",
        _always(
            "An attack of yours that rolls a Triumph or a Success and makes the foe lose [[hits|HP]]. "
            "If the foe is [[blocking|blocking]], many attacks do that only on a Triumph.",
        ),
    ),
    "study": (
        "Study a foe",
        _always("A move in a fight: you watch a foe to learn how its kind fights. It can still attack you."),
    ),
    "get_away": (
        "Run away",
        _always(
            "A move that takes you out of the fight, unless you roll a Failure. Then you stay, and the foes "
            "attack you.",
        ),
    ),
    "injury": (
        "Injury",
        lambda state, data: [
            f"A lasting wound. Until it is cured, one of your stats is up to {INJURY_AMOUNT} lower, or "
            "one of your skills is 1 rank lower. Rest doesn't cure it.",
        ],
    ),
    "overspend": (
        "Spend more than you have",
        lambda state, data: [
            "You can use a skill when you have too little mana or stamina for it, up to "
            f"{data.combat.overspend_limit_percent} % too little.",
            "That may hurt you: you may lose HP, get an [[injury|Injury]], or be [[strained|strained]] or "
            "[[exhausted|exhausted]].",
        ],
    ),
    "exhausted": (
        "Exhausted",
        _always(
            "You get no mana or stamina back during fights until you take a [[full_rest|full rest]]. This "
            "can happen when you spend more than you have.",
        ),
    ),
    "strained": (
        "Strained",
        _always(
            f"Rolls with one of your stats get {adds(-5)} to {adds(-15)} until you take a "
            "[[full_rest|full rest]]. This can happen when you spend more mana or stamina than you have.",
        ),
    ),
    "rift": (
        "Rift",
        _always("A dangerous place to explore, with foes and loot in it. The last foe waits at its end."),
    ),
    "loot": ("Loot", _always("Coins, items and pieces of shards you find after you win a fight.")),
    "copper": (
        "Copper",
        lambda state, data: [
            "The smallest coin. 10 copper make a large copper, and 10 large copper make a silver.",
            "10 silver make a large silver, 10 large silver a gold, and 10 gold a large gold.",
        ],
    ),
    "job_level": (
        "Profession level",
        lambda state, data: [
            "How good you are at your profession. It starts at 1 and rises as you work at it.",
            f"{levels_add(data)} at its work.",
        ],
    ),
    "fine": (
        "Fine",
        _always(
            "A better version of the item, and worth more. A fine weapon does more damage, fine armour takes "
            "more HP off each attack, and a fine tonic, draught or meal gives back more.",
            "A fine charm, such as a ring, helps your rolls as much as a plain one. It is only worth more.",
        ),
    ),
    "speciality": (
        "Speciality",
        _always("An everyday skill you can learn, such as Medicine. The Character tab lists yours."),
    ),
    "shard": (
        "Shard",
        _always("A crystal you find in rifts and after some fights. You can use it to grow, or sell it."),
    ),
    "joined": (
        "Joined skill",
        _always("A skill made from two [[affinity|affinities]], such as Shadow and Wind."),
    ),
    "awake": (
        "Awake",
        _always("An [[affinity|affinity]] your character can use now. Your Character tab lists yours."),
    ),
    "path": (
        "Path",
        lambda state, data: [
            "A special way of fighting that an [[affinity|affinity]] gives you. You start one when you learn "
            "one of its skills. Many paths build something up during a fight.",
            f"You can carry {CARRIED} paths at a time. All paths together make a foe lose at most "
            f"{Fighter(state, data).more(CAP)} from one attack.",
        ],
    ),
    "level": (
        "Level",
        _always("You gain levels as you play. Each one makes your character stronger."),
    ),
    "standing": (
        "Standing",
        _always(
            "A number for how much a god or a group likes you. It goes up when you do things they want and "
            "someone sees it. It goes down when you act against them.",
        ),
    ),
    "oath": (
        "Oath",
        _always(
            "A promise you make to a god. The god gives you something for it, and you must follow one rule.",
        ),
    ),
    "companion": (
        "Companion",
        _always("Someone who travels with you and fights beside you: a person or an animal."),
    ),
    "surprise": (
        "Surprise attack",
        _always("You attack before the foe knows you are there. The story decides when you can."),
    ),
}


def _path(row: OwnThing) -> Says:
    return lambda state, data: path_cards.lines(state, data, row)


def words(data: GameData) -> dict[str, tuple[str, Says]]:
    """Every word that has a meaning: the list above, each condition, count, ground and path."""
    counts = {f"count_{i}": (row.name, _count(i)) for i, row in data.counts.items()}
    grounds = {f"ground_{i}": (row.name, _ground(i)) for i, row in data.grounds.items()}
    conditions = {c.id: (c.name.capitalize(), _condition(c)) for c in data.conditions}
    paths = {f"path_{t.id}": (t.name, _path(t)) for t in data.own_things if t.id in path_cards.PATHS}
    return {**conditions, **counts, **grounds, **paths, **WORDS}


def meanings(state: GameState, data: GameData, made: Sequence[Card]) -> dict[str, dict[str, Any]]:
    """The meanings of the words marked on these cards, and of those marked in the meanings. A word with no
    meaning is an error in the card, so it raises KeyError."""
    known, found, todo = words(data), {}, marked(made)
    while todo:
        word = todo.pop(0)
        if word in found:
            continue
        title, says = known[word]
        found[word] = {"title": title, "lines": [s.replace(" %", "\u00a0%") for s in says(state, data)]}
        todo += marked(found[word])
    return found
