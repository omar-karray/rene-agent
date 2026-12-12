"""The bug sheet prompt's blocks (plan LB.2). Pure.

Trusted canon in the system part (the modules, by id and name); untrusted text in the user part, delimited
and defused (rule 11): the bug request (`<demande>`, model text written from customer words) and its needs,
one `<retour_client index="n">` block each, as a story's draft shows them (`stories.drafting.render.
render_needs`: René's statement, the customer's verbatim quotes, channel, segment, module).
"""

from collections.abc import Sequence

from app.bugs.basis import BugInput
from app.core.model_io import defuse
from app.seed.world import Module
from app.stories.drafting.render import render_needs


def render_module_ids(modules: Sequence[Module]) -> str:
    """The modules the sheet may name, one per line: `id` — name (the absent ones too: a bug is in a
    module that exists, but the list is the canon's whole vocabulary of modules)."""
    return "\n".join(f"- `{m.id}` : {m.name}" for m in modules)


def render_request(bug: BugInput) -> str:
    return defuse(f"Titre : {bug.title}\nDescription : {bug.description}")


def render_bug_needs(bug: BugInput, module_names: dict[str, str]) -> str:
    return render_needs(bug.needs, module_names)
