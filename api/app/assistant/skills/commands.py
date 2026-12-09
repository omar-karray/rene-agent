"""Reads a chat command from the PO's own message (ADR-091): `/organiser REQ-<n>`, `/point`.

A command is the message's first word, a slash then a skill's name; what follows is the PO's message as
usual (a key in it names the target: code reads it like any key she types). Only the PO's message is read,
never a tool result, so a customer text cannot start a skill (rule 11). A slash word that names no skill is
plain text.
"""

import re

from app.assistant.skills.model import Skill
from app.assistant.skills.registry import SKILLS

COMMAND = re.compile(r"\A\s*/(?P<name>[a-z][a-z0-9_]*)\b")


def command_in(text: str) -> Skill | None:
    """The skill the message's command starts, or None (no command, or an unknown one)."""
    match = COMMAND.match(text)
    return None if match is None else SKILLS.get(match.group("name"))
