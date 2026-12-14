"""The canon-only guard (ADR-050): the redactor rule 12's gate requires, for the generator's cloud client.

`LLMClient` refuses to exist for a cloud provider without a redactor, and passes every message it sends
through it. René has none until TT.1, so René's router still refuses the cloud model. The generator builds its
own client with this guard, which is stricter than a PII redactor: instead of cleaning any text, it
**refuses** every message it did not see built from allowed pieces, then scrubs e-mail addresses and phone
numbers anyway.

Allowed pieces, checked one by one when a prompt is rendered (`render`, `join`):
- a piece of a canon file (`canon.CANON_FILES`: the world YAML, the wiki, the writing guide), verbatim;
- a short token without spaces (an id, an enum value, a number, a date): it cannot carry a sentence;
- this run's own text (`remember`): what the cloud model answered in this run (fictional by construction,
  since it only ever saw the canon) and the check messages code wrote about it;
- the PO's instruction for the batch (`instruct`): their own sentence, typed in the console, which the
  settings already refused when it held an e-mail address, a URL or a phone number (`core/instruction.py`);
- the names of the companies earlier batches invented (`invented`): this generator's own output, fiction by
  construction (its model only ever saw the canon), listed in the companies prompt as names already taken
  (René logic 2).

Anything else, a feedback text from the database or the frozen dataset for instance, raises `CanonViolation`
before a byte leaves the machine. The guard is per run: what one run remembers is gone with it.

The retry message `LLMClient` adds after an invalid answer is not passed through the redactor; it is the
fixed retry prompt and the validation error about the model's own answer.
"""

import hashlib
import re
from collections.abc import Iterable
from typing import Literal

from app.core.instruction import EMAIL, PHONE
from app.core.prompts import Prompt

PROMPT_PREFIX = "seedgen_"  # the only prompt files the guard renders
TOKEN = re.compile(r"[\w.:+/\u2013-]{1,40}")  # no space: an id, a number, a date, an enum value
EMAIL_MASK = "[e-mail]"
PHONE_MASK = "[téléphone]"


class CanonViolation(Exception):
    """A text that does not come from the canon whitelist was about to be sent to the cloud model."""


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def scrub(text: str) -> str:
    """E-mail addresses and phone numbers masked, whatever their origin."""
    return PHONE.sub(PHONE_MASK, EMAIL.sub(EMAIL_MASK, text))


class CanonGuard:
    """Per run. `render` and `join` vouch for what they build; `__call__` (the redactor) sends only that."""

    def __init__(self, corpus: str) -> None:
        self._corpus = corpus
        self._known: set[str] = set()  # this run's own text (`remember`)
        self._vouched: set[str] = set()  # sha of the composites `join` built
        self._sendable: set[str] = set()  # sha of the messages `render` built

    def admit(self, value: str) -> str:
        """`value` unchanged when it is an allowed piece; `CanonViolation` otherwise."""
        piece = value.strip()
        if (
            not piece
            or TOKEN.fullmatch(piece)
            or piece in self._known
            or _sha(value) in self._vouched
            or piece in self._corpus
        ):
            return value
        raise CanonViolation(f"not from the canon whitelist: {piece[:80]!r}")

    def join(self, pieces: Iterable[str], sep: str = "\n") -> str:
        """Allowed pieces joined by a code separator; the result is allowed as a whole."""
        text = sep.join(self.admit(p) for p in pieces)
        self._vouched.add(_sha(text))
        return text

    def remember(self, value: str) -> str:
        """This run's own text (the model's answer, a check message): allowed in the run's later prompts."""
        self._known.add(value.strip())
        return value

    def instruct(self, instruction: str) -> str:
        """The PO's instruction for the batch: allowed in this run's prompts, delimited there (`writers`)."""
        self._known.add(instruction.strip())
        return instruction

    def invented(self, name: str) -> str:
        """A company name an earlier batch invented: allowed in this run's prompts, as a taken name."""
        self._known.add(name.strip())
        return name

    def render(self, prompt: Prompt, part: Literal["system", "user"], **values: str) -> str:
        """A part of a seedgen prompt with its slots filled by allowed pieces: the only text `__call__` lets
        through."""
        if not prompt.name.startswith(PROMPT_PREFIX):
            raise CanonViolation(f"{prompt.name}: the generator sends its own prompts only")
        admitted = {name: self.admit(value) for name, value in values.items()}
        text = prompt.render_system(**admitted) if part == "system" else prompt.render_user(**admitted)
        self._sendable.add(_sha(text))
        return text

    def __call__(self, text: str) -> str:
        """The redactor `LLMClient` applies to every message: refuses what `render` did not build, scrubs the
        rest."""
        if _sha(text) not in self._sendable:
            raise CanonViolation("a message not rendered from the canon whitelist was about to be sent")
        return scrub(text)
