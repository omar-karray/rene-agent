"""Finds the need a proposal names: « le besoin de FB-<n> », and its number when the feedback holds several.

The model names a need by its feedback's key and the number `get_items` shows beside each of its needs
(`numero`, its reading position plus one: stable while the feedback's other needs change). A feedback with
one need needs no number; with several, an unnumbered call is refused with the list, so René asks or picks
by what each says, never by a guess of code's.
"""

from collections.abc import Sequence
from typing import Any

from pydantic import Field

from app.analysis.views import NeedView
from app.assistant.refs import ObjectRef
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError
from app.assistant.tools.text import model_text
from app.assistant.tools.writes.proposal import check_named, port_for


def number_field() -> Any:
    """The `besoin` argument of a tool naming a need: its number in its feedback, when it holds several."""
    return Field(None, ge=1, description="le numéro du besoin dans ce retour (numero), s'il en a plusieurs")


def numero(need: NeedView) -> int:
    """A need's number as the tools show it beside its feedback: its reading position, from 1."""
    return need.position + 1


async def needs_of(env: ToolEnv, feedback_id: int) -> list[NeedView]:
    """The needs read in a feedback, in reading order."""
    rows = await env.data.need_rows(feedback_ids=[feedback_id])
    return sorted((n for n in rows if n.feedback_id == feedback_id), key=lambda n: n.position)


async def need_of(env: ToolEnv, feedback_id: int, number: int | None) -> NeedView:
    """The need `number` of the feedback (its only one when `number` is None); a French `ToolError` naming
    what to pass otherwise. The proposal's guards run first: nothing of a feedback the PO did not name (or
    for a proposal that cannot be written) is read back to the model, not even its needs' list."""
    feedback = ObjectRef("feedback", feedback_id)
    port_for(env)
    check_named(env, feedback)
    needs = await needs_of(env, feedback_id)
    if not needs:
        raise ToolError(f"aucun besoin n'est lu dans {feedback} : il n'y a rien à ranger ni à corriger")
    if number is None:
        if len(needs) == 1:
            return needs[0]
        raise ToolError(f"{feedback} a {len(needs)} besoins : dis lequel avec besoin ({listed(needs)})")
    found = next((n for n in needs if numero(n) == number), None)
    if found is None:
        raise ToolError(f"{feedback} n'a pas de besoin {number} : ses besoins sont {listed(needs)}")
    return found


def listed(needs: Sequence[NeedView]) -> str:
    """The needs by number, each with René's sentence, a flagged feedback's with none (rule 11)."""
    return " ; ".join(
        f"{numero(n)}" + ("" if n.flagged else f" « {model_text(n.statement, 80)} »") for n in needs
    )


async def flagged_feedback(env: ToolEnv, feedback_id: int, needs: Sequence[NeedView]) -> bool:
    """The feedback is flagged (a suspicious instruction, rule 11): by its row, or by a need read from it.
    The row decides even before any need was read: an `add` on it writes none of its words either."""
    if any(n.flagged for n in needs):
        return True
    return any(row.suspicious for row in await env.data.feedback([feedback_id]))
