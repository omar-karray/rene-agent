"""The themes stage (lane T, ADR-069, plan §5.3 as amended by §13): unthemed requests → themes.

    START ─ load_unthemed_requests ─ assign_to_themes ─ group_new_themes ─ name_themes ─ save_themes ─ END

- `load_unthemed_requests`: the requests with a centroid and no theme (their feedback, their nearest unflagged
  quotes), the saved themes' request centroids and their shown labels (`ThemeStore`).
- `assign_to_themes` (code, `themes/group.attach`): a request joins the saved theme clustering would have
  merged it into (`THEME_ATTACH_SIMILARITY`); the theme keeps its label, the PO's included.
- `group_new_themes` (code, `themes/group.new_groups`): the rest, average linkage over request centroids at
  `THEME_DISTANCE`, every kind together (a bug and a feature of one subject share a theme, as two requests);
  a group needs two requests or `MIN_FEEDBACK` feedback, else its requests stay unthemed for the next run.
- `name_themes` (model, `themes/name.py`): one call per new group, a label, a summary and 1 to 4 user
  problems, checked by code (a label of its own, no figure), one retry; a group still unnamed is not saved.
- `save_themes`: one transaction (`ThemeStore.save_themes`): themes, `request.theme_id`, the derived
  `feedback_theme`, the centroids (feedback space) of the themes whose members changed. It runs even when
  nothing is new: a request that grew brings its new feedback into its theme.

Each theme is told to the run's work log (ADR-126): a saved one by its id as requests join it, a new one under
its group's key (a `draft`) while it is grouped and named, then by its id from its save on.

A re-run with nothing new calls no model and writes nothing. Compiled as `group_themes`, it is the last node
of the `analyze` run (`pipeline.py`) and runs alone too: `python -m app.analysis.graphs.group_themes`.
"""

import asyncio
import sys
from collections.abc import Callable
from itertools import pairwise
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.analysis.context import AnalysisContext
from app.analysis.themes.group import THEME_ATTACH_SIMILARITY, THEME_DISTANCE, attach, new_groups
from app.analysis.themes.model import ThemeGroup, UnthemedRequest
from app.analysis.themes.name import Naming, name_groups
from app.analysis.themes.store import ThemeStore
from app.analysis.work import assigned_themes, grouped_themes, naming_watch, saved_themes
from app.core.embeddings import Vector
from app.core.model_io import CallReport


class ThemesOutput(TypedDict, total=False):
    """What the stage reports to the run (its parent's state keys)."""

    unthemed_requests: int  # requests in no theme when the stage started
    joined: dict[int, int]  # saved theme id → requests that joined it
    new_themes: int  # groups formed with enough support (one naming call each)
    unsupported: int  # requests in a group too small to be a theme: unthemed until the next run
    themes: list[int]  # themes created
    name_failed: int  # groups named invalid twice: not saved, formed again and retried next run
    stopped: str | None  # the provider became unreachable while naming (only set then)
    stopped_limit: dict[str, Any] | None  # the provider's limit when that is why (`limits.limit_view`, rev 3)


class ThemesState(ThemesOutput, total=False):
    requests: list[UnthemedRequest]
    members: dict[int, list[Vector]]
    labels: list[str]
    joins: dict[int, tuple[int, ...]]
    left: list[UnthemedRequest]
    groups: list[ThemeGroup]
    naming: Naming


Context = Runtime[AnalysisContext]


def _store(ctx: AnalysisContext) -> ThemeStore:
    if ctx.themes is None:
        raise RuntimeError("the analysis context has no theme store")
    return ctx.themes


def _log(ctx: AnalysisContext, step: str) -> Callable[[CallReport], None]:
    return lambda c: ctx.log_call(f"{step} {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s")


async def load_unthemed_requests(state: ThemesState, runtime: Context) -> ThemesState:
    store = _store(runtime.context)
    requests = await store.unthemed_requests()
    return {
        "requests": requests,
        "members": await store.theme_members(),
        "labels": await store.theme_labels(),
        "unthemed_requests": len(requests),
    }


async def assign_to_themes(state: ThemesState, runtime: Context) -> ThemesState:
    """Unthemed requests into the saved theme clustering would have merged them into: code only."""
    attachment = attach(
        state.get("requests", []), state.get("members", {}), similarity=THEME_ATTACH_SIMILARITY
    )
    assigned_themes(runtime.context.work, attachment.joins)
    return {
        "joins": attachment.joins,
        "left": list(attachment.left),
        "joined": {theme: len(ids) for theme, ids in attachment.joins.items()},
    }


async def group_new_themes(state: ThemesState, runtime: Context) -> ThemesState:
    """The requests left, grouped and held to the minimum support: code only."""
    found = new_groups(state.get("left", []), distance=THEME_DISTANCE)
    grouped_themes(runtime.context.work, found.groups)
    return {
        "groups": list(found.groups),
        "new_themes": len(found.groups),
        "unsupported": len(found.unsupported),
    }


async def name_themes(state: ThemesState, runtime: Context) -> ThemesState:
    """One model call per new group: its label, summary and user problems, checked by code."""
    ctx = runtime.context
    naming = await name_groups(
        ctx.router,
        state.get("groups", []),
        taken_labels=state.get("labels", []),
        on_call=_log(ctx, "name_themes"),
        watch=naming_watch(ctx.work),
    )
    update: ThemesState = {"naming": naming, "name_failed": len(naming.failed)}
    if naming.stopped is not None:  # only then: an earlier stage's `stopped` is not cleared
        update["stopped"] = naming.stopped
        update["stopped_limit"] = naming.stopped_limit
    return update


async def save_themes(state: ThemesState, runtime: Context) -> ThemesState:
    """Themes, requests' links, the derived `feedback_theme` and the centroids: one transaction."""
    ctx = runtime.context
    naming = state.get("naming", Naming())
    named = [(g, naming.names[g.key]) for g in state.get("groups", []) if g.key in naming.names]
    joins = state.get("joins", {})
    ids = await _store(ctx).save_themes(named, joins, ctx.run_id)
    saved_themes(ctx.work, [g for g, _ in named], ids, joins)
    return {"themes": ids}


def build_graph() -> StateGraph[ThemesState, AnalysisContext, ThemesState, ThemesOutput]:
    graph = StateGraph(ThemesState, context_schema=AnalysisContext, output_schema=ThemesOutput)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    steps = (load_unthemed_requests, assign_to_themes, group_new_themes, name_themes, save_themes)
    for node in steps:
        graph.add_node(node)
    graph.add_edge(START, steps[0].__name__)
    for before, after in pairwise(steps):
        graph.add_edge(before.__name__, after.__name__)
    graph.add_edge(steps[-1].__name__, END)
    return graph


GRAPH = build_graph().compile(name="group_themes")
group_themes = GRAPH  # the `analyze` run's node: `pipeline.py` adds it by this name


if __name__ == "__main__":
    from app.analysis.graphs.runner import main

    sys.exit(asyncio.run(main(GRAPH, sys.argv[1:])))
