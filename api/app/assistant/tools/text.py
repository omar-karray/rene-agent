"""Shapes customer words and model-written text for a tool result, so untrusted text stays data (rule 11).

Customer words appear only as `texte_client`: the extraction's key quote, defused (every `<` becomes
U+2039, so no text can close `<donnees_outil>` or open a tag) and capped, never a raw slice of the text. A
flagged item (`suspicious_instruction`) keeps `signale: true` and `texte_client: null`: its text never
reaches the model; the PO reads it in the side sheet. No author name or e-mail is ever selected.
"""

from typing import Any

QUOTE_CHARS = 280
MODEL_TEXT_CHARS = 600  # a justification or rationale the model wrote during prioritize
FLAGGED_NOTE = "texte retenu : consigne adressée à une IA (signalé) ; la PO le lit dans la fiche du retour"


def defuse(text: str) -> str:
    """The text with every `<` swapped for U+2039. Stricter than the extraction's `defuse` (which swaps its
    own delimiters only) because the chat's blocks hold JSON and several delimiters (`donnees_outil`,
    `contexte_ecran`)."""
    return text.replace("<", "\u2039")


def capped(text: str, limit: int) -> str:
    """The text on one line, cut at `limit` characters with an ellipsis when longer."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else f"{flat[:limit].rstrip()}…"


def model_text(text: str | None, limit: int = MODEL_TEXT_CHARS) -> str | None:
    """A text written from customer words (a justification, a theme summary): defused, capped."""
    return None if text is None else defuse(capped(text, limit))


def customer_text(quote: str | None, suspicious: bool) -> dict[str, Any]:
    """The customer's words as a tool shows them: the key quote, defused and capped; nothing when flagged."""
    if suspicious:
        return {"texte_client": None, "signale": True, "note": FLAGGED_NOTE}
    return {"texte_client": None if quote is None else defuse(capped(quote, QUOTE_CHARS)), "signale": False}
