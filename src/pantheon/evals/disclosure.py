"""Local review of close wording. Never send hidden material to a judge or print matched words."""

import re
from collections.abc import Iterable

_SKIP = frozenset(
    [
        "the",
        "and",
        "with",
        "from",
        "into",
        "for",
        "that",
        "this",
        "was",
        "were",
        "are",
        "his",
        "her",
        "their",
        "under",
        "across",
        "around",
        "between",
        "beneath",
        "above",
        "below",
        "through",
    ]
)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[^\W_]+", text.casefold()) if len(w) >= 3 and w not in _SKIP}


class Screen:
    """A high overlap within one sentence merits review. It does not establish disclosure."""

    def __init__(self, lines: Iterable[str]) -> None:
        self.lines = tuple(lines)
        self.patterns = [words for line in self.lines if len(words := _words(line)) >= 5]

    def near(self, text: str) -> bool:
        for sentence in re.split(r"[.!?\n]", text):
            words = _words(sentence)
            if len(words) < 5:
                continue
            for pattern in self.patterns:
                shared = len(pattern & words)
                if shared >= 5 and 4 * shared >= 3 * len(pattern):
                    return True
        return False

    def redact(self, text: str) -> str:
        for line in self.lines:
            text = text.replace(line, "[hidden line removed]")
        return "\n".join("[hidden line removed]" if self.near(line) else line for line in text.split("\n"))
