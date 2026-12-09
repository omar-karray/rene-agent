"""The PO's free instruction to a generator (the feedback generator, René's question sets).

The PO may steer what a generator writes with a sentence of their own (« des retours qui mélangent plusieurs
demandes », « des questions qu'on poserait en comité produit »). It is the PO's text, not a customer's, but it
is treated with the same care: bounded, whitespace folded, and refused when it holds an e-mail address, a URL
or a phone number (the datasets are fictional, and the feedback generator's prompts go to the cloud model).
The prompts receive it delimited, as guidance that steers the wording and never overrides what code decided
(the plan, the labels, the checks, the expected facts: rule 1) nor the prompt's own rules (rule 11).
"""

from typing import Annotated

from pydantic import AfterValidator

from app.core.redaction import EMAIL, PHONE, URL  # one set of patterns: the cloud masking's (ADR-058)

__all__ = ["EMAIL", "MAX_INSTRUCTION", "PHONE", "URL", "Instruction", "clean_instruction"]

MAX_INSTRUCTION = 500


def clean_instruction(value: str | None) -> str | None:
    """One line, trimmed; None when empty; `ValueError` when it holds an address, a URL or a phone number."""
    if value is None:
        return None
    text = " ".join(value.split())
    if EMAIL.search(text) or URL.search(text) or PHONE.search(text):
        raise ValueError("an instruction holds no e-mail address, URL or phone number: the data is fictional")
    return text or None


# A settings field: `instruction: Instruction = Field(default=None, max_length=MAX_INSTRUCTION)`.
Instruction = Annotated[str | None, AfterValidator(clean_instruction)]
