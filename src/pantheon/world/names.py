"""When two names are the same person or place (A10)."""

from __future__ import annotations

import re

_ARTICLES = {"the", "a", "an"}


def name_words(name: str) -> list[str]:
    """A name as lower-case words without punctuation or the articles the, a and an."""
    return [w for w in re.sub(r"[^\w\s]", "", name.lower()).split() if w not in _ARTICLES]


def foe_words(name: str) -> list[str]:
    """A foe's words, with "road-thief" as two and one hound the same as hounds."""
    words = name_words(name.replace("-", " "))
    return [w.removesuffix("s") if len(w) > 3 and not w.endswith("ss") else w for w in words]


def same_name(a: list[str], b: list[str]) -> bool:
    """The same name when equal, or when every word of the shorter is a word of the longer."""
    short, long = sorted((a, b), key=len)
    return short == long or set(short) <= set(long)
