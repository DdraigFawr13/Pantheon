"""What `session tools` prints: each tool's fields, short enough to be read whole (MF17.S5, D-252).

A narrator's screen shows about the first 30,000 characters of a long output. A field that is not read there
is guessed, and a wrong guess costs the player a second try. So what nearly every turn uses comes first, and
nothing is said twice.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from pantheon.engine.tools import tool_definition
from pantheon.world.schemas import GameData

FIRST = (  # The roll that comes before the prose, then what most scenes need, then the other rolls.
    "request_check",
    "suggest_actions",
    "introduce_npc",
    "register_hook",
    "remember_deed",
    "resolve_hook",
    "grant_xp",
    "advance_time",
    "start_fight",
    "cast",
    "fight_move",
)
_SAME_AS = {"check": "request_check", "fight": "fight_move"}  # Fields of a suggested action that hold a call.
_NOTHING: tuple[Any, ...] = (None, "", False, [])


def _slim(schema: dict[str, Any]) -> dict[str, Any]:
    """A field's schema without its title, an empty default or the "or null" that `required` says already."""
    slim = {k: v for k, v in schema.items() if k != "title"}
    if any(slim.get("default", ...) is n or slim.get("default", ...) == n for n in _NOTHING):
        slim.pop("default", None)
    if "anyOf" in slim:
        kinds = [k for k in slim["anyOf"] if k != {"type": "null"}]
        if len(kinds) == 1:
            slim = {**kinds[0], **{k: v for k, v in slim.items() if k != "anyOf"}}
        else:
            slim["anyOf"] = kinds
    if "properties" in slim:
        slim["properties"] = {name: _slim(field) for name, field in slim["properties"].items()}
        slim.pop("title", None)
    if isinstance(slim.get("items"), dict):
        slim["items"] = _slim(slim["items"])
    return slim


def _pointed(definition: dict[str, Any], names: Iterable[str]) -> dict[str, Any]:
    """`suggest_actions` with a word in place of the fields that another tool in the list spells out."""
    action = definition["input_schema"]["properties"]["actions"]["items"]
    fields = dict(action["properties"])
    for field, tool in _SAME_AS.items():
        if tool in names:
            said = fields[field].get("description", "")
            fields[field] = {"type": "object", "description": f"{said} Its fields are {tool}'s.".strip()}
    action["properties"] = fields
    return definition


def lines(names: tuple[str, ...], data: GameData | None) -> list[str]:
    """One line of JSON for each tool, the most used first."""
    listed = []
    for name in sorted(names, key=lambda n: FIRST.index(n) if n in FIRST else len(FIRST)):
        full = tool_definition(name, data)
        slim = {**full, "input_schema": _slim(full["input_schema"])}
        listed.append(json.dumps(_pointed(slim, names) if name == "suggest_actions" else slim))
    return listed
