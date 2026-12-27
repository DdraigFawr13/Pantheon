"""Checks on narrator prose (NAR-04, D-022, D-030)."""

from __future__ import annotations

import re

from pantheon.engine.tools import tool_definitions

_NUMBER = re.compile(r"\d[\d,.]*\d|\d")
_SMALL = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_NUMBER_WORDS = {
    **{w: n for n, w in enumerate(_SMALL, 1)},
    **{w: n * 10 for n, w in enumerate(_TENS, 2)},
    "hundred": 100,
    "zero": 0,
}
_UNITS = "points?|percent|damage|xp|experience|hit points?|hp|stamina|mana"
_ONE_WORD = "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
_WORD_WITH_UNIT = re.compile(
    rf"\b((?:{_ONE_WORD})(?:(?:-|\s+(?:and\s+)?)(?:{_ONE_WORD}))*)\s+(?:(?:more|extra|additional)\s+)?(?:{_UNITS})\b",
    re.I,
)
_BANNED = (
    (re.compile(r"\b\d*d(?:4|6|8|10|12|20|100)\b", re.I), "dice notation"),
    (
        re.compile(  # A roll of the dice, not of a shoulder, a barrel or thunder.
            rf"\b(?:you|they|he|she) roll(?:s|ed)? (?:an? |the )?"
            rf"(?:\d+|(?:{_ONE_WORD})\b(?! \w)|dice\b|die\b|check\b)"
            r"|\broll of (?:\d|the dice\b|a die\b)",
            re.I,
        ),
        "a dice roll",
    ),
    (
        re.compile(r"\bskill check\b|\bsaving throw\b|\bdifficulty class\b|\bsuccess at cost\b", re.I),
        "a game term",
    ),
    (re.compile(r"\b(?:DC|STR|AGI|DEX|INT|VIG|RES|PRE)\b"), "a stat abbreviation"),
)
_NAMES = [t["name"] for t in tool_definitions()]
# `cast`, `train`, `craft`, `gather` and `descend` are plain English too: only code marks make them a tool.
_TOOL_NAMES = re.compile(
    r"\b(?:" + "|".join(n for n in _NAMES if "_" in n) + r")\b"
    r"|`(?:" + "|".join(_NAMES) + r")`|\b(?:" + "|".join(_NAMES) + r")\("
)
_LIST_WORDS = r"choose|next action|actions?|options?|choices?"
_ACTION_LIST = re.compile(
    rf"(?:^[^\n]*\b(?:{_LIST_WORDS})\b[^\n]*:[*_ \t]*\n\s*)?"
    r"(?:^[ \t]*(?:\d+[.)]|[-*])[ \t]+.*(?:\n|\Z)){2,}",
    re.I | re.M,
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_MIN_SENTENCE = 25
_RULE = re.compile(r"^[ \t]*-{3,}[ \t]*$\n?", re.M)
_CLOSING_QUESTION = re.compile(r"\n\s*[*_]*what (?:will|do) you do\??[*_]*\s*\Z", re.I)


def strip_action_list(text: str) -> str:
    """Cut action lists the model wrote into its prose: those go through `suggest_actions` (D-030)."""
    text = re.sub(r"\n{3,}", "\n\n", _RULE.sub("", _ACTION_LIST.sub("", text)))
    return _CLOSING_QUESTION.sub("", text.rstrip()).rstrip()


def repeats_earlier_turn(text: str, recent: list[str]) -> bool:
    """True when a third or more of this reply's sentences appeared word for word in a recent turn."""
    sentences = {s.strip() for s in _SENTENCE.split(text) if len(s.strip()) > _MIN_SENTENCE}
    if not sentences:
        return False
    earlier = " ".join(recent)
    return sum(s in earlier for s in sentences) * 3 >= len(sentences)


def _spoken(words: str) -> int:
    """The value of a number said in words: "fifty-eight" is 58, "a hundred and five" is 105."""
    total = 0
    for word in re.split(r"[\s-]+", words.lower()):
        if word == "hundred":
            total = max(total, 1) * 100
        elif word != "and":
            total += _NUMBER_WORDS[word]
    return total


def prose_problems(text: str, allowed_numbers: set[int]) -> list[str]:
    """What is wrong with this reply as narration; empty means it may be shown."""
    problems = []
    for match in _NUMBER.finditer(text):
        digits = match.group().replace(",", "").rstrip(".")
        if not digits.isdigit() or int(digits) not in allowed_numbers:
            problems.append(f"the number {match.group()} did not come from the engine this turn")
    for match in _WORD_WITH_UNIT.finditer(text):
        if _spoken(match.group(1)) not in allowed_numbers:
            problems.append(f"the number in {match.group()!r} did not come from the engine this turn")
    problems += [f"it mentions {label}" for pattern, label in _BANNED if pattern.search(text)]
    named = _TOOL_NAMES.search(text)
    if named:
        problems.append(f"it names a tool in the prose ({named.group().strip('`(')})")
    return problems
