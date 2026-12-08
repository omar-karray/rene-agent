"""The two read tool sets René can bind (René v2 P5, ADR-068), chosen by `ASSISTANT_TOOLS` (`v2` by default,
ADR-082): `v1`, the classic thirteen (`assistant_tools.TOOLS`), or `v2`, the six general tools
(`assistant_six.SIX`). They were named `classic` and `six` until lane v2.2 (ADR-084); those names are still
accepted wherever a set is named and read as `v1` and `v2` (`app/core/toolsets.py`).

A set has a **revision** (`revision`, a constant beside its definition): it moves when what the set's tools
return or say changes, so a bench answer is before or after a change by its run (`stats.toolset_revision`,
beside `stats.toolset`). v1.0 is the classic set as P5 measured it; v2.0 is ADR-068's six, v2.1 lane E5's
(ADR-082), v2.2 this lane's (a single object read whole is classic's object, ADR-084).

A set says, besides its tools, how code reads an object the PO named before the model's first turn (the
prefetch, ADR-054): `reader`, the tool, and `read_args`, its arguments for one key; the system prompt names
the same tool (`prompt_slots`). The write tool (`propose_rename`) is the same in both sets, bound only when
`ASSISTANT_WRITES` is on (D7). What the tools' schemas weigh, estimated once per set (fixed text), is the
budget's `tools` block (ADR-061).

A set also says, in one line per read tool, what each one answers (`gists`): the no-tool reminder lists them
(`readers`, lane E3a, ADR-075), so a tool added to a set is named in the reminder or the set fails to build.
The reminder named five readers by hand, not the wiki, the docs, the method or the backlog: Gemma answered
those questions with no tool after it (golden after, 13 runs).
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from app.core.toolsets import ToolSetName
from app.graphs.assistant_budget import estimate_tokens
from app.graphs.assistant_refs import ObjectRef
from app.graphs.assistant_six import SIX
from app.graphs.assistant_tools import TOOLS, WRITE_TOOLS, Tool


@dataclass(frozen=True)
class ToolSet:
    name: ToolSetName
    revision: str  # « v2.2 »: what a run records beside the set's name (`stats.toolset_revision`)
    reads: Mapping[str, Tool]
    reader: str  # the tool code reads a named object with (the prefetch)
    read_args: Callable[[ObjectRef], dict[str, Any]]  # its arguments for one object
    # The system prompt's words for that tool (`assistant_system` v12): its name, its argument, what it holds;
    # and the call that searches René's docs (v17, lane E4: how the app and the console work).
    prompt_slots: Mapping[str, str]
    gists: Mapping[str, str]  # per read tool, what it answers: the no-tool reminder's lines (`readers`)

    def __post_init__(self) -> None:
        if set(self.gists) != set(self.reads):
            raise ValueError(f"{self.name}: one gist per read tool, got {sorted(self.gists)}")

    def bound(self, writes: bool) -> Mapping[str, Tool]:
        """The tools a turn binds: the read tools always; the write tool only when writes are on (D7)."""
        return {**self.reads, **WRITE_TOOLS} if writes else self.reads

    def readers(self) -> str:
        """The read tools and what each one answers, one line each, in the set's order (the reminder)."""
        return "\n".join(f"- `{name}` : {self.gists[name]}" for name in self.reads)

    @property
    def read_tool(self) -> Tool:
        return self.reads[self.reader]

    def tokens(self, writes: bool) -> int:
        """The tool specs as the model server receives them, estimated: the budget's `tools`."""
        return self._tokens[writes]

    @cached_property
    def _tokens(self) -> dict[bool, int]:
        return {
            writes: estimate_tokens(json.dumps([t.spec.schema() for t in self.bound(writes).values()]))
            for writes in (False, True)
        }


# What the two sets share: René's own readers and the story.
_RENE_GISTS = {
    "get_method": (
        "comment René analyse et classe (regroupement, RICE, MoSCoW, tri des bugs) : règles, formules, "
        "seuils du code"
    ),
    "get_activity": "l'activité de René (un traitement, une période), quand la question porte sur elle",
    "draft_story": "la user story d'une demande, seulement quand la PO en demande une",
}
# v1.0: the classic thirteen as the P5 comparison measured them (ADR-068, ADR-082).
V1_REVISION = "v1.0"
CLASSIC = ToolSet(
    "v1",
    V1_REVISION,
    TOOLS,
    reader="get_object",
    read_args=lambda ref: {"ref": str(ref)},
    prompt_slots={
        "lecture": "get_object",
        "argument_lecture": "ref",
        "forme_cle": "une clé",
        "recherche_docs": "search_docs",
    },
    gists={
        "search_feedback": "les retours clients sur un sujet (un extrait, pas un total)",
        "count_feedback": (
            "un nombre de retours, compté par le code (une période seulement si la question en nomme une)"
        ),
        "get_themes": "les thèmes des retours et ce qui monte",
        "get_ranking": "le classement RICE et MoSCoW des demandes",
        "get_object": "un objet précis par sa clé (donnée par un outil, la PO ou l'écran)",
        "search_backlog": (
            "le backlog Plane, par mots ou par clé `CAD-<n>` (`by_rene` : les éléments que René y a poussés)"
        ),
        "search_wiki": (
            "le wiki interne de Cadenza : son produit, ses offres, ses OKR, ses modules, ses notes de version"
        ),
        "search_docs": (
            "la documentation de René, la tienne : comment marchent l'application et la console (écrans, "
            "boutons, actions, réglages), et le pourquoi de sa méthode"
        ),
        "get_product_modules": "les modules du produit : statut et limites connues",
        "list_accounts": "les comptes clients",
        "get_bug_triage": "le tri des bugs, par sévérité",
        **_RENE_GISTS,
    },
)
# v2.0: ADR-068's six; v2.1: lane E5's adjustments (ADR-082); v2.2: a single object read whole is classic's
# object, `detail` dropped (ADR-084).
V2_REVISION = "v2.2"
SIX_TOOLS = ToolSet(
    "v2",
    V2_REVISION,
    SIX,
    reader="get_items",
    read_args=lambda ref: {"refs": [str(ref)]},
    prompt_slots={
        "lecture": "get_items",
        "argument_lecture": "refs",
        "forme_cle": "une liste de clés",
        "recherche_docs": "search(scope=docs)",
    },
    gists={
        "get_items": "des objets précis par leurs clés (données par un outil, la PO ou l'écran)",
        "list_items": (
            "une liste d'un type, filtrée et triée par le code (`type=request, sort=rank` : le classement ; "
            "`type=request, kind=bug` : le tri des bugs ; `type=theme, sort=trend` : ce qui monte ; "
            "`type=backlog, by_rene=true` : ce que René a poussé dans Plane ; `type=module` : les modules)"
        ),
        "count_items": "un nombre, compté par le code (une période seulement si la question en nomme une)",
        "search": (
            "un sujet dans un corpus : `scope=feedback` les retours clients, `scope=wiki` le wiki interne "
            "de Cadenza (son produit, ses offres, ses OKR, ses modules), `scope=docs` la documentation de "
            "René, la tienne (l'application et la console : écrans, boutons, actions, réglages ; la "
            "méthode), `scope=backlog` le backlog Plane"
        ),
        **_RENE_GISTS,
    },
)
TOOLSETS: dict[ToolSetName, ToolSet] = {s.name: s for s in (CLASSIC, SIX_TOOLS)}
