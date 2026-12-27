"""The card for each Talent (D-211 S1, docs/specs/ability-text.md).

One writer for each kind, and for each act of a Talent the player calls on. The numbers come from the Talent's
params as they grow, so a card is right at every Tier. The Talents about paths and the Legendary ones are in
`talent_cards_more.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from functools import cache
from typing import Any

from pantheon.engine import affinity, talent_growth, talents, talents_held
from pantheon.engine.magic import hit_length
from pantheon.engine.state import GameState
from pantheon.engine.unique import parts
from pantheon.ui.cli.cards import MOVE_COST, Card, Sized, a, card, chances, count, listed, once
from pantheon.ui.cli.glossary import hp
from pantheon.world.schemas import GameData, Talent

TOP_TIER = 7
GOOD = "a Triumph or a Success"
EXTRA, LIMIT, GROWS = "Extra bonus", "Limit", "At a higher Tier"
# What each purpose of a spell outside fights is, in plain words.
PURPOSES = {
    "open": "open something that is shut",
    "find": "find something out",
    "cross": "get past something in your way",
    "persuade": "win someone over",
    "mend": "heal yourself",
}


class Held(Sized):
    """A Talent as the character has it, or would have it: its params now and at each later Tier."""

    def __init__(self, state: GameState, data: GameData, talent: Talent) -> None:
        self.state, self.data, self.talent = state, data, talent
        self.tier = max(1, state.tier)
        self.p = self.at(self.tier)

    def at(self, tier: int) -> dict[str, Any]:
        assert self.data.talents is not None
        found: dict[str, Any] = dict(self.talent.params)
        for step in self.data.talents.growth.get(self.talent.kind, ()):
            for key, amount in step.add.items():
                found[key] = int(found.get(key, 0)) + amount * sum(t <= tier for t in step.tiers)
        return found

    def later(self, read: Callable[[dict[str, Any], int], int]) -> list[tuple[int, int]]:
        """(Tier, total) for each later Tier at which the number changes."""
        found, last = [], read(self.p, self.tier)
        for tier in range(self.tier + 1, TOP_TIER + 1):
            if (new := read(self.at(tier), tier)) != last:
                found.append((tier, last := new))
        return found

    def totals(self, key: str) -> list[tuple[int, int]]:
        """The same for one of its params: most never grow, and a page asks for hundreds."""
        assert self.data.talents is not None
        if not any(key in step.add for step in self.data.talents.growth.get(self.talent.kind, ())):
            return []
        return self.later(lambda p, _: int(p.get(key, 0)))

    def grows(self, key: str, say: Callable[[int], str] = str) -> str:
        """The totals to come: "2 from Tier 2, 3 from Tier 4"; empty if it stays as it is."""
        steps = self.totals(key)
        return listed([f"{say(n)} from Tier {tier}" for tier, n in steps], "and") if steps else ""

    def extra(self, whose: str, key: str = "check_bonus") -> list[tuple[str, str]]:
        """The row of a bonus to rolls that grows by Tier, with what it applies to."""
        have, steps = int(self.p.get(key, 0)), self.totals(key)
        to_come = ", ".join(f"{n} from [[tier|Tier]] {tier}" for tier, n in steps)
        if have:
            more = f" At a higher Tier: {to_come}." if steps else ""
            return [(EXTRA, f"{whose} get {chances(have)}.{more}")]
        if not steps:
            return []
        first = to_come.replace(" from", " more from", 1)
        return [(EXTRA, f"{whose} get more chances in 100 to succeed: {first}.")]

    def limit(self, key: str = "uses", each: str = "in each fight") -> tuple[str, str]:
        more = self.grows(key, times)
        return (
            LIMIT,
            f"{times(int(self.p[key]))} {each}." + (f" {more[0].upper()}{more[1:]}." if more else ""),
        )

    def often(self, each: str = "in each fight") -> str:
        """The start of a lead: "Once in each fight"."""
        return f"{times(int(self.p['uses']))} {each}"

    def higher(self, key: str, say: Callable[[int], str] = str) -> list[tuple[str, str]]:
        """The row of a number other than a bonus that grows."""
        more = self.grows(key, say)
        return [(GROWS, f"{more[0].upper()}{more[1:]}.")] if more else []

    def named(self, affinities: Sequence[str], word: str = "or") -> str:
        return listed([self.data.affinities.label(x) for x in affinities], word)


def half(t: Held) -> str:
    """Less than half HP, as the character's own number."""
    return f"{(t.state.max_hp - 1) // 2} HP or less"


def times(n: int) -> str:
    return {1: "Once", 2: "Twice"}.get(n, f"{n} times")


def more_foes(n: int) -> str:
    return count(n, "more foe")


def more_turns(n: int) -> str:
    return count(n, "more turn")


@cache
def _writers() -> Mapping[str, Callable[[Held], Card]]:
    """What writes the card of each kind of Talent."""
    from pantheon.ui.cli.adapted_cards_s11 import TALENTS
    from pantheon.ui.cli.talent_cards_more import MORE
    from pantheon.ui.cli.talent_cards_s3c import S3C
    from pantheon.ui.cli.talent_cards_s3d import S3D
    from pantheon.ui.cli.talent_cards_s5 import S5
    from pantheon.ui.cli.unique_cards import UNIQUE

    return {**KINDS, **MORE, **S5, **TALENTS, **S3C, **S3D, **UNIQUE}


def talent_card(state: GameState, data: GameData, talent: Talent) -> Card:
    made = _writers()[talent.kind](Held(state, data, talent))
    own = next((t.gift for t in state.talents if t.id == talent.id), None)
    gift = own or parts.legend_gift(state, data, talent)  # What a Legendary brings of the mix (D-261).
    if gift is None or data.unique_talents is None:
        return made
    return {**made, "facts": [*made.get("facts", []), *gift_facts(data.unique_talents.gift(gift))]}


def gift_facts(text: str | None) -> list[tuple[str, str]]:
    return [("Outside a fight", f"Once a day, you can {text}.")]


def talent_views(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """For the screen, each Talent held: what the engine says of it, and its card."""
    held = zip(talents.summaries(state, data), talents_held.every(state, data), strict=True)
    return [{**said, "about": _with_ways(state, data, t.row)} for said, t in held]


def _with_ways(state: GameState, data: GameData, row: Talent) -> Card:
    """The card of a Talent held, with how it has grown (D-257)."""
    made = talent_card(state, data, row)
    grown = [f"Grown: {text}" for text in talent_growth.taken(state, data, row.id)]
    return once({**made, "does": [*made["does"], *grown]}) if grown else made


# Skills and affinities --------------------------------------------------------------------------------------


def _refund(t: Held) -> Card:
    what = t.named([t.p["target"]])
    return card(
        f"When {a(what)} skill fails, you get its cost back.",
        [
            f"This happens by itself each time you roll a [[roll|Failure]] with {a(what)} [[skill|skill]].",
            "You get back all the [[mana|mana]] or [[stamina|stamina]] you spent on it.",
            "The move is still used up.",
        ],
        facts=t.extra(f"Your {what} skills"),
    )


def _extra_target(t: Held) -> Card:
    form, n = str(t.p["forms"][0]), int(t.p["count"])
    name = form.capitalize()
    return card(
        f"Your {name} skills also hurt {'another foe' if n == 1 else more_foes(n)}.",
        [
            f"When you roll [[roll|{GOOD}]] with {a(f'[[{form}|{name}]]')} skill, {more_foes(n)} "
            f"{'loses' if n == 1 else 'lose'} {t.takes(1)}.",
            "If the skill already hurts more than one foe, this comes on top.",
            "A foe that is [[block|blocking]] doesn't lose this HP.",
            "You can't choose who the other foe is.",
        ],
        facts=[*t.higher("count", lambda k: f"{more_foes(k)} in all"), *t.extra(f"Your {name} skills")],
    )


def _lingering(t: Held) -> Card:
    n = int(t.p["exchanges"])
    return card(
        f"Every condition you put on a foe lasts {more_turns(n)}.",
        [
            "A [[condition|condition]] is something that affects a foe for some [[turn|turns]]. For example, "
            f"a skill that leaves a foe [[burning|Burning]] for 1 turn now does it for {1 + n} turns.",
            "This happens by itself, with every skill you use.",
        ],
        facts=[
            *t.higher("exchanges", lambda k: f"{more_turns(k)} in all"),
            *t.extra("Your [[bind|Bind]] skills"),
        ],
    )


def _first_free(t: Held) -> Card:
    n = int(t.p["casts"])
    first = "first skill" if n == 1 else f"first {n} skills"
    return card(
        f"The {first} you use in each fight {'is' if n == 1 else 'are'} free.",
        [
            f"You pay no [[mana|mana]] or [[stamina|stamina]] for {'it' if n == 1 else 'them'}. This happens "
            "by itself.",
            "A skill that costs nothing anyway doesn't count. You keep the free use for the next one.",
        ],
        facts=[
            *t.higher("casts", lambda k: f"the first {k} skills"),
            *t.extra("Your free skills"),
        ],
    )


def marks_left(t: Held, name: str, foe: str = "the foe") -> list[str]:
    """What a good attack of this affinity leaves on a foe, a sentence for each condition."""
    said = []
    for c in t.data.conditions:
        if name not in c.applied_by:
            continue
        n = hit_length(t.data, c.id)
        how_long = "this turn" if n == 1 else f"for {n} turns, this one included"
        words = {"no_blow": f"[[{c.id}|can't attack or block]] {how_long}"}
        said.append(f"{foe} " + words.get(c.effect, f"is [[{c.id}|{c.name.capitalize()}]] {how_long}"))
    return said


def _second_element(t: Held) -> Card:
    one, two = t.named([t.p["from"]]), t.named([t.p["also"]])
    both = bool(t.p.get("both_ways"))
    does = [
        f"A foe that is [[weakness|weak to]] {two} loses {t.more(1)} from your {one} attacks too.",
        *(
            f"When you roll [[roll|{GOOD}]] on an attack with {a(one)} skill, {said}."
            for said in marks_left(t, str(t.p["also"]))
        ),
        "The skills still do everything they did before.",
    ]
    if both:
        does.append(f"It works the other way too: your {two} skills also count as {one}.")
    grows = (
        [] if both or t.tier >= TOP_TIER else [(GROWS, f"From Tier 4, your {two} skills count as {one} too.")]
    )
    return card(
        f"Your {one} skills also count as {two} skills.",
        does,
        facts=[*grows, *t.extra(f"Your {one} and {two} skills")],
    )


def _rider(t: Held) -> Card:
    """The size of what is added grows with the Tier itself too, so its totals are read from both."""
    sizes = t.data.sizes
    assert sizes is not None
    rows, ward = list(sizes.rows.values()), t.p["adds"] == "ward"

    def size(p: dict[str, Any], tier: int) -> int:
        row = rows[min(int(p.get("size_step", 0)), len(rows) - 1)]
        base = row.ward_bonus if ward else row.sense_bonus
        return min(100 if ward else SENSE_MOST, base + sizes.tier_step * (tier - 1))

    n, form = size(t.p, t.tier), str(t.p["forms"][0])
    unit = " % less" if ward else ""
    more = listed([f"{k}{unit} from Tier {tier}" for tier, k in t.later(size)]) if t.later(size) else ""
    which, whose = {
        "spell": ("a skill of any [[affinity|affinity]]", "Your skills of any affinity"),
        "mend": ("a [[mend|Mend]] skill", "Your Mend skills"),
        "strike": ("a [[strike|Strike]] skill", "Your Strike skills"),
        "move": ("a [[move_skill|Move skill]]", "Your Move skills"),
    }[form]
    when = f"This happens by itself when you roll [[roll|{GOOD}]] with {which} in a fight."
    if ward:
        lead = {"spell": "Your spells", "mend": "Your healing skills"}[form]
        return card(
            f"{lead} also protect you for the turn.",
            [when, f"The foes' attacks then do {n} % less damage to you that [[turn|turn]]."],
            facts=[
                *([(GROWS, f"The attacks do even less damage: {more}.")] if more else []),
                *t.extra(whose),
            ],
        )
    foe = "that foe" if form == "strike" else "one foe. You can't choose which one"
    return card(
        {
            "strike": "After you hit a foe with a Strike skill, your later moves against it work more often.",
            "move": "Your Move skills also make your later moves against a foe work more often.",
        }[form],
        [
            when,
            f"For the rest of the fight, you get {chances(n)} against {foe}.",
            "It doesn't add up if you do it again.",
        ],
        facts=[
            *([(GROWS, f"You get more chances in 100 against that foe: {more}.")] if more else []),
            *t.extra(whose),
        ],
    )


SENSE_MOST = 30  # `magic._CAPS["sense_bonus"]`; a test holds them together.


def _turncoat(t: Held) -> Card:
    n = int(t.p["skills"])
    nxt = "next skill" if n == 1 else f"next {n} skills"
    return card(
        f"When a foe with an affinity hurts you, your {nxt} {'uses' if n == 1 else 'use'} that affinity.",
        [
            "This happens by itself when an attack from a foe with an [[affinity|affinity]], such as Flame, "
            "takes HP from you.",
            f"In that fight, your {nxt} that cost{'s' if n == 1 else ''} [[mana|mana]] or "
            f"[[stamina|stamina]] count{'s' if n == 1 else ''} as the foe's affinity instead of "
            f"{'its' if n == 1 else 'their'} own.",
            f"A foe that is [[weakness|weak to]] the new affinity then loses {t.more(1)}. Some "
            "affinities also leave a [[condition|condition]] on the foe you attack: Flame leaves it "
            "[[burning|Burning]], for example.",
        ],
        facts=[*t.higher("skills", lambda k: f"your next {k} skills"), *t.extra("Those skills")],
    )


def _pool_swap(t: Held) -> Card:
    safe = "using it anyway never hurts you"
    short = "if you have [[overspend|too little stamina]] for a spell"
    grows = [(GROWS, f"From Tier 3, {short}, {safe}.")]
    return card(
        "You can pay for spells with stamina instead of mana.",
        [
            "Each time you use a [[skill|skill]] that costs [[mana|mana]], you choose which one to pay with.",
            "You pay the same number: a spell that costs 6 mana costs 6 [[stamina|stamina]].",
            *([f"I{short[1:]}, {safe}."] if t.p.get("no_backlash") else []),
        ],
        facts=[*([] if t.p.get("no_backlash") else grows), *t.extra("Your skills that cost mana")],
    )


def _price_swap(t: Held) -> Card:
    coin, rate = t.p["pays"] == "coin", int(t.p["rate"])
    if coin:
        lead = "You can pay for spells with coins instead of mana."
        price = [
            f"Each point of mana costs {rate} [[copper|copper]]. A spell that costs 6 mana costs {6 * rate} "
            "copper.",
            "You need enough coins to pay all of it.",
        ]
    else:
        lead = "You can pay for spells with HP instead of mana."
        price = [
            "Each point of mana costs 1 HP. A spell that costs 6 mana costs 6 HP.",
            "You can't pay with your last HP: you must have more HP than the spell costs.",
        ]
    choose = "Each time you use a [[skill|skill]] that costs [[mana|mana]], you choose how to pay."
    return card(lead, [choose, *price], facts=t.extra("Your skills that cost mana"))


def _two_rivers(t: Held) -> Card:
    mine = [t.data.affinities.label(x) for x in affinity.strongest(t.state)]
    now = [f"Yours are {listed(mine)} now."] if len(mine) == 2 else []
    return card(
        "Your two strongest affinities count as each other.",
        [
            " ".join(["A skill of one [[affinity|affinity]] is also a skill of the other.", *now]),
            f"A foe that is [[weakness|weak to]] either one loses {t.more(1)} from your attacks with both.",
            f"Once in each fight, when you roll [[roll|{GOOD}]] on an attack with one of them, the foe also "
            "gets the [[condition|condition]] that attacks of the other one cause, if they cause one.",
        ],
        facts=t.extra("Skills of those two affinities"),
    )


def _echo(t: Held) -> Card:
    mine = t.p["affinities"]
    skill = f"{a(t.named(mine))} [[skill|skill]]" if mine else "a [[skill|skill]]"
    n = int(t.p["percent"])
    return card(
        "After a skill works in a fight, the next one of the same kind costs less.",
        [
            f"When you roll [[roll|{GOOD}]] with {skill} that costs [[mana|mana]] or [[stamina|stamina]], "
            f"your next skill in that fight costs {n} % less, if it is of the same [[kind|kind]], such as "
            "Bolt or Mend.",
            "If your next skill is of another kind, you pay its full cost, and the lower cost is gone.",
            "A skill always costs at least 1.",
        ],
        facts=[*t.higher("percent", lambda k: f"{k} % less"), *t.extra("Those next skills")],
    )


# In a fight, by itself --------------------------------------------------------------------------------------


def _jump(t: Held) -> Card:
    c = t.data.condition_of(str(t.p["condition"]))
    assert c is not None
    name, n = c.name.capitalize(), hit_length(t.data, c.id)
    return card(
        f"When a {name} foe is beaten, another foe becomes {name}.",
        [
            f"This happens by itself. The first foe must be [[{c.id}|{name}]] when it "
            "loses its last [[hits|HP]].",
            f"The other foe is {name} for the next {'turn' if n == 1 else f'{n} turns'}.",
            "You can't choose which foe it is. If every foe left has it already, nothing happens.",
            "It doesn't happen when a foe [[calm|gives in]].",
            f"This doesn't make the first foe {name}. You need a skill that does.",
        ],
        facts=t.extra("Your attacks"),
    )


def _last_stand(t: Held) -> Card:
    n = int(t.p["saves"])
    return card(
        f"{times(n)} in each fight, when an attack would take you to 0 HP, you stay up with 1 HP.",
        [
            "This happens by itself. You don't roll.",
            "It works against all the attacks of that [[turn|turn]] together.",
            "On a later turn, an attack can take you to [[zero_hp|0 HP]] as usual.",
        ],
        facts=[t.limit("saves"), *t.extra("Your rolls to [[block|block]] or [[get_away|run away]]")],
    )


def _momentum(t: Held) -> Card:
    per, cap, mine = int(t.p["per"]), int(t.p["cap"]), t.p["affinities"]
    skill = f" with {a(t.named(mine))} [[skill|skill]]" if mine else ""
    return card(
        "Each attack that works makes all your next rolls in the fight better.",
        [
            f"Each time you roll [[roll|{GOOD}]] on an [[attack|attack]]{skill}, all your rolls after it in "
            f"that fight get {chances(per)}. It adds up, to {cap} at most.",
            "If you roll a Success at a cost or a Failure on any attack, you lose all of it and start again.",
            "Other moves, such as [[block|blocking]], don't change it.",
            "It is gone when the fight ends.",
        ],
        facts=[(k, f"The most you can have: {v[0].lower()}{v[1:]}") for k, v in t.higher("cap")],
    )


def _riposte(t: Held) -> Card:
    mine = t.p["affinities"]
    skill = f" with {a(t.named(mine))} [[skill|skill]]" if mine else ""
    steps = t.later(lambda p, _: int(p["bonus"]))
    more = listed([f"{n} from Tier {tier}" for tier, n in steps]) if steps else ""
    return card(
        "When you block and take no damage, your next attack works more often.",
        [
            f"This happens by itself when you [[block|block]]{skill}, at least one foe attacks you, and no "
            "attack does any damage to you.",
            f"Your next [[attack|attack]] in that fight gets {chances(int(t.p['bonus']))}.",
            "It waits until you attack. That attack uses it up, even if it fails.",
        ],
        facts=[(GROWS, f"The chances your attack gets: {more}.")] if more else [],
    )


def _shade(t: Held) -> Card:
    what = t.named(t.p["affinities"])
    return card(
        f"When you beat a foe with {a(what)} skill, the next attack that would hurt you does nothing.",
        [
            f"This happens by itself when {a(what)} [[skill|skill]] takes a foe's last [[hits|HP]].",
            "The foe's ghost stands in front of you. It takes one attack for you, and then it is gone.",
            "If several foes attack at once, it takes the attack that would do the most damage.",
            "It leaves when the fight ends.",
        ],
        facts=t.extra("Your attacks"),
    )


def _second_wind(t: Held) -> Card:
    return card(
        "The first time you drop below half HP in a fight, you get an extra move.",
        [
            "This happens by itself when the foes' attacks leave you with less than half of your "
            f"[[full_hp|full HP]]. For you, that is {half(t)}.",
            "You make one move, and no foe attacks after it. Then the next [[turn|turn]] starts as usual.",
        ],
        facts=[
            (LIMIT, "Once in each fight."),
            *t.extra("While you are below half HP, your moves in a fight"),
        ],
    )


def _foresight(t: Held) -> Card:
    n = int(t.p["ahead"])
    return card(
        f"In a fight, you see what each foe will do for {count(n, 'more turn')}.",
        [
            "Everyone sees the move each foe will make this [[turn|turn]]. You also see its move "
            f"{'the turn after' if n == 1 else f'on the {n} turns after'}.",
            "So you can choose when to [[attack|attack]] and when to [[block|block]].",
        ],
        facts=t.extra("Your blocks"),
    )


def _wild(t: Held) -> Card:
    assert t.data.talents is not None
    said = {}
    for row in t.data.talents.wild:
        n = int(row.amount or 0)
        c = t.data.condition_of(str(row.condition)) if row.condition else None
        name = c.name.capitalize() if c else ""
        said[row.does] = {
            "hit": f"another foe loses {t.takes(n)}",
            "condition": f"another foe is [[{row.condition}|{name}]] this turn",
            "mend": f"you heal {hp(t.state, n)} HP",
            "refund": "you get the spell's cost back",
            "shade": "the next attack that would hurt you does nothing",
            "hurt": f"you lose {hp(t.state, n)} HP, but this never takes you to 0 HP",
        }[row.does]
    bad = said.pop("hurt")
    total = len(t.data.talents.wild)
    return card(
        "In a fight, each spell that works also does something random.",
        [
            f"This happens by itself when you roll [[roll|{GOOD}]] with a [[fight_spell|spell]] that costs "
            "[[mana|mana]] or [[stamina|stamina]].",
            f"One of {total} things happens, each as often as the others. {total - 1} of them are good: "
            f"{listed(list(said.values()), 'or')}.",
            f"One is bad: {bad}.",
            "If there is no other foe, the foe you aimed at is the one it happens to.",
        ],
        facts=t.extra("Your spells in fights"),
    )


# Called on in a fight ---------------------------------------------------------------------------------------


def _clean(t: Held) -> Card:
    return card(
        f"{t.often()}, when you have less than half HP, one attack works without a roll.",
        [
            f"You can use this when you have less than half of your [[full_hp|full HP]]. For you, that is "
            f"{half(t)}.",
            "Choose it when you [[attack|attack]]. The attack counts as a [[roll|Success]].",
            "You can attack with a [[skill|skill]]. You pay its cost as usual.",
        ],
        facts=[t.limit(), *t.extra("Your attacks")],
    )


def _open(t: Held) -> Card:
    n = t.data.combat.attack_hits["success"]
    return card(
        f"{t.often()}, make an attack that is sure to work, but let every foe hurt you.",
        [
            f"Choose it when you [[attack|attack]]. It counts as a [[roll|Success]]: the foe loses "
            f"{t.takes(n)}. You don't roll.",
            "In return, every foe that attacks this turn hurts you. That includes the foe you attack. "
            "Normally, a foe can't attack you on a turn when your attack works on it.",
            "You can attack with a [[skill|skill]]. You pay its cost as usual.",
        ],
        facts=[t.limit(), *t.extra("Your attacks")],
    )


def _swap(t: Held) -> Card:
    mine = f"{t.named(t.p['affinities'])} " if t.p["affinities"] else ""
    return card(
        f"{t.often()}, block with {a(mine) if mine else 'an '}attack skill, or attack with "
        f"{a(mine) if mine else 'a '}blocking skill.",
        [
            f"You can [[block|block]] with {a(mine) if mine else 'an '}[[attack_skill|attack skill]]. It "
            "protects you like a Ward skill.",
            f"You can [[attack|attack]] with {a(mine) if mine else 'a '}[[block_skill|blocking skill]]. "
            "It hurts the foe like a [[strike|Strike]] skill.",
            f"On [[roll|{GOOD}]], the other things the skill does still happen. For example, a skill that "
            "leaves a foe [[burning|Burning]] still does that when you block with it.",
        ],
        facts=[("Cost", "The skill's normal cost."), t.limit(), *t.extra("Your attacks and blocks")],
    )


def _turn(t: Held) -> Card:
    return card(
        f"{t.often()}, when you block, a foe that attacked you loses HP.",
        [
            "Choose it when you [[block|block]].",
            f"If you roll [[roll|{GOOD}]], one foe that attacked you this [[turn|turn]] loses "
            f"{t.takes(1)}. It is the one whose attack does the most damage.",
            "If your block doesn't work, or no foe attacks, you haven't used this up. You can try again.",
        ],
        facts=[t.limit(), *t.extra("Your blocks")],
    )


_RIDES = (
    "You choose this together with your normal move for the turn, so it costs no move. It works with any "
    "move but running away."
)


def _change(t: Held) -> Card:
    return card(
        f"{t.often()}, make one foe change what it is about to do.",
        [
            "In a fight, you see the move each foe will make this [[turn|turn]]. Choose one foe. It makes a "
            "different move instead.",
            "The game picks the new move at random. It may be better or worse for you.",
            "It always works. You don't roll for it.",
            _RIDES,
        ],
        facts=[t.limit(), *t.extra("Your tries to [[calm|get a foe to give in]]")],
    )


def _cow(t: Held) -> Card:
    return card(
        f"{t.often()}, make one foe block instead of attacking you.",
        [
            "Choose one foe. This [[turn|turn]] it [[block|blocks]], so it can't attack you.",
            f"While it blocks, it loses {t.damage(1)} [[hits|HP]] less from an [[attack|attack]].",
            "It always works. You don't roll for it. You can't use it on a foe that is already going to "
            "block.",
            _RIDES,
        ],
        facts=[t.limit(), *t.extra("Your tries to [[calm|get a foe to give in]]")],
    )


def _trick(t: Held) -> Card:
    return card(
        f"{t.often()}, stop one foe from attacking.",
        [
            "You do this with one of your [[everyday_spell|everyday spells]], such as Make Water. Normally "
            "you can't use those in a fight.",
            "The foe you choose can't [[attack|attack]] this [[turn|turn]]. If the spell is "
            "[[rarity|Uncommon]], that foe can't attack next turn either.",
            "It always works. You don't [[roll|roll]] for it.",
            "The foe loses no [[hits|HP]], and other foes can still attack you.",
        ],
        facts=[
            ("Cost", "The spell's normal cost, such as 5 [[mana|mana]]."),
            ("When", MOVE_COST),
            t.limit(),
            *t.extra(
                "Your other [[fight_spell|fight spells]] that heal you, stop a foe from attacking or study "
                "a foe"
            ),
        ],
    )


def _settle(t: Held) -> Card:
    return card(
        f"{t.often()}, one try to get a foe to give in works without a roll.",
        [
            "Choose it when you try to [[calm|get a foe to give in]]. The try counts as a [[roll|Success]].",
            "The foe loses as much [[hits|HP]] as on any Success, and it can't attack you this "
            "[[turn|turn]]. At 0 HP, it stops fighting, and nobody is hurt.",
            "It doesn't work on the last foe, at the very end of a [[rift|rift]].",
        ],
        facts=[("When", MOVE_COST), t.limit(), *t.extra("Your tries to get a foe to give in")],
    )


def _flee(t: Held) -> Card:
    return card(
        f"{t.often()}, run away without a roll.",
        [
            "Choose it when you [[get_away|run away]]. It always works: you are out of the fight, and no foe "
            "attacks you as you go.",
            "It needs no [[skill|skill]] and costs nothing.",
        ],
        facts=[t.limit(), *t.extra("Your rolls to run away")],
    )


ACTS: dict[str, Callable[[Held], Card]] = {
    "clean": _clean,
    "open": _open,
    "swap": _swap,
    "turn": _turn,
    "change": _change,
    "cow": _cow,
    "trick": _trick,
    "settle": _settle,
    "flee": _flee,
}


STORED_MOVE = "On the turn you use the stored spell, your normal move"


def _held_spell(t: Held) -> Card:
    n = int(t.p["spells"])
    if n == 1:
        rest = (
            "1 spell. After you store it, you can't store another until you take a [[full_rest|full rest]]."
        )
    else:
        rest = f"{n} spells between [[full_rest|full rests]]. You can only have one stored at a time."
    more = t.grows("spells")
    one = " You can still only have one stored at a time." if n == 1 else ""
    return card(
        "Store one spell before a fight, then use it in the fight as an extra move.",
        [
            "Outside a fight, choose one of your [[fight_spell|fight spells]] and pay its cost. The spell is "
            "now stored.",
            "In a fight, use the stored spell on any one of your [[turn|turns]]. You also make your normal "
            "move that turn.",
            "The stored spell always works. You don't [[roll|roll]] for it.",
            "If the stored spell is an [[attack|attack]], the foe loses [[hits|HP]] but nothing else "
            "happens to it. For example, a stored Icicle does not leave the foe [[chilled|Chilled]].",
        ],
        facts=[
            (LIMIT, rest),
            *([(GROWS, f"You can store more spells between full rests: {more}.{one}")] if more else []),
            *[(k, v.replace("move get", "move gets", 1)) for k, v in t.extra(STORED_MOVE)],
        ],
    )


# Outside fights ---------------------------------------------------------------------------------------------


def _innate(t: Held) -> Card:
    purpose = str(t.p["purpose"])
    what = "open, find or get past something" if purpose == "any" else PURPOSES[purpose]
    result = {
        "persuade": "The person must be someone you have met. They like you one step better after it: "
        "someone who is neutral becomes friendly, for example. It doesn't work on someone who is friendly.",
        "mend": f"You heal {hp(t.state, GIFT_HEALS)} HP, 10 % of your [[full_hp|full HP]].",
    }.get(purpose, f"It counts as a [[roll|Success]] at what you want to do: {what}.")
    return card(
        f"{t.often('a day')}, you can {t.p['words']}.",
        [
            "It always works. You don't [[roll|roll]] for it, and it costs no [[mana|mana]] or "
            "[[stamina|stamina]].",
            result,
        ],
        facts=[
            ("Can't use", "In a fight."),
            t.limit(each="a day"),
            *t.extra(f"Your spells outside fights to {what}"),
        ],
    )


GIFT_HEALS = 10  # Percent of full HP (`tools._gift`); a test holds them together.


def _cure(t: Held) -> Card:
    n = int(t.p["days"])
    return card(
        "Your healing skills can also cure an Injury.",
        [
            f"When you roll [[roll|{GOOD}]] with a [[mend|Mend]] skill outside a fight, it also cures one "
            "[[injury|Injury]]. If you have more than one, it cures the oldest.",
            "This happens by itself. It works even when you have all your HP.",
        ],
        facts=[
            (LIMIT, f"After it cures an Injury, it can't cure another for {n} days."),
            *t.higher("days", lambda k: f"{k} days"),
            *t.extra("Your Mend skills"),
        ],
    )


def _choose_find(t: Held) -> Card:
    n = int(t.p["picks"])
    return card(
        f"When you gather things, you choose {'one' if n == 1 else n} of the things you find.",
        [
            "This works with a profession that gathers, such as herbalist or miner. The other things you "
            "find are still random.",
            "You can choose anything your profession finds there, even if your [[job_level|profession "
            "level]] is too low for it.",
            "You choose only as many things as you find. If you find nothing, you get nothing.",
        ],
        facts=[*t.higher("picks", lambda k: f"you choose {k}"), *t.extra("Your rolls to gather")],
    )


def _no_waste(t: Held) -> Card:
    return card(
        "You lose no materials when you fail to make something, and you always find something.",
        [
            "When you make something with your profession and roll a [[roll|Failure]], you keep all the "
            "materials.",
            "When you gather with your profession and roll a Failure, you still find 1 thing.",
        ],
        facts=t.extra("Your rolls to make things and to gather"),
    )


def _guest(t: Held) -> Card:
    return card(
        "After each full rest, you get two everyday spells of an affinity you don't have.",
        [
            "The game picks the [[affinity|affinity]] at random when you take a [[full_rest|full rest]]. It "
            "is never the same one twice in a row, unless only one is left.",
            "You can use its two [[everyday_spell|everyday spells]] until your next full rest. You pay their "
            "cost as usual.",
            "You don't get the affinity itself, or its other spells.",
        ],
        facts=t.extra("Those two spells"),
    )


def _toll(t: Held) -> Card:
    percent, now = int(t.p["hp_percent"]), hp(t.state, int(t.p["hp_percent"]))
    cheaper = t.grows("hp_percent", lambda k: f"{k} % of your full HP")
    return card(
        f"{t.often('a day')}, pay HP to turn a failed roll into a Success.",
        [
            f"After you roll a [[roll|Failure]] outside a fight, you can pay {now} HP. The roll then counts "
            "as a Success.",
            "You must have more HP than you pay.",
            "It doesn't work if the task was too hard for you to succeed at all.",
        ],
        facts=[
            (
                "Cost",
                f"{now} HP, {percent} % of your [[full_hp|full HP]]."
                + (f" At a higher Tier: {cheaper}." if cheaper else ""),
            ),
            ("Can't use", "In a fight."),
            t.limit(each="a day"),
        ],
    )


KINDS: dict[str, Callable[[Held], Card]] = {
    "refund": _refund,
    "extra_target": _extra_target,
    "lingering": _lingering,
    "first_cast_free": _first_free,
    "second_element": _second_element,
    "rider": _rider,
    "turncoat": _turncoat,
    "pool_swap": _pool_swap,
    "price_swap": _price_swap,
    "two_rivers": _two_rivers,
    "echo": _echo,
    "jump": _jump,
    "last_stand": _last_stand,
    "momentum": _momentum,
    "riposte": _riposte,
    "shade": _shade,
    "second_wind": _second_wind,
    "foresight": _foresight,
    "wild": _wild,
    "once": lambda t: ACTS[str(t.p["act"])](t),
    "held_spell": _held_spell,
    "innate": _innate,
    "cure": _cure,
    "choose_find": _choose_find,
    "no_waste": _no_waste,
    "guest": _guest,
    "toll": _toll,
}
