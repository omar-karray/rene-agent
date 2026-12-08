"""The `analyze` run (ADR-057, plan §13 « Runs », §14): one run id, one trace, whose nodes are the stages.

    START ─ read_new_feedback ─┬─ ground_needs ─┬─ plan_requests ─┬─ group_themes ─ END
                               └─ END           └─ END            └─ END
    (the provider, the model server or the wiki index stopped: nothing is grouped on a partial set)

- `read_new_feedback` is the reading stage's compiled graph (`read_feedback.GRAPH`): its own steps run inside
  it and show in the trace and the step stats under their own names (`load_unread_feedback`, `read_feedback`,
  `check_readings`, `embed_needs`, `save_readings`). The node is not called `read_feedback`: that is the model
  step inside it, and the call log and the prompt's usage read step names.
- `ground_needs` is the grounding stage's compiled graph (`ground_needs.GRAPH`, ADR-059): each need judged
  against the wiki (`load_ungrounded_needs`, `retrieve_sections`, `judge_needs`, `save_groundings`). A need
  reaches the requests only once grounded, so a stop there ends the run like a stop in the reading.
- `plan_requests` is the requests stage's compiled graph (`plan_requests.GRAPH`), drawn and traced by its own
  steps too. A provider lost while writing ends the run there: the requests written are saved, and themes are
  not formed over a partial set of requests (the next run writes the rest, then groups them).
- `group_themes` is the themes stage's compiled graph (`group_themes.GRAPH`, ADR-069): requests into saved
  themes or new ones, named by the model, `feedback_theme` re-derived (`load_unthemed_requests`,
  `assign_to_themes`, `group_new_themes`, `name_themes`, `save_themes`).

The console's « Run analysis » (`POST /analysis/run`) launches this graph; `python -m app.analysis.graphs.
pipeline [--limit N] [--ids …] [--again]` runs it from the container.
"""

import asyncio
import sys

from langgraph.graph import END, START, StateGraph

from app.analysis.context import AnalysisContext
from app.analysis.graphs import ground_needs, read_feedback
from app.analysis.graphs.group_themes import ThemesOutput, group_themes
from app.analysis.graphs.plan_requests import PlanOutput, plan_requests
from app.analysis.reading.select import Selection


class AnalysisState(
    read_feedback.ReadOutput, ground_needs.GroundOutput, PlanOutput, ThemesOutput, total=False
):
    selection: Selection | None  # the run's input, handed to the reading and grounding stages


def after_reading(state: AnalysisState) -> str:
    return END if state.get("stopped") else "ground_needs"


def after_grounding(state: AnalysisState) -> str:
    return END if state.get("stopped") else "plan_requests"


def after_planning(state: AnalysisState) -> str:
    return END if state.get("stopped") else "group_themes"


def build_graph() -> StateGraph[AnalysisState, AnalysisContext, AnalysisState, AnalysisState]:
    graph = StateGraph(AnalysisState, context_schema=AnalysisContext)
    graph.add_node("read_new_feedback", read_feedback.GRAPH)
    graph.add_node("ground_needs", ground_needs.GRAPH)
    graph.add_node(plan_requests)
    graph.add_node(group_themes)
    graph.add_edge(START, "read_new_feedback")
    graph.add_conditional_edges("read_new_feedback", after_reading, ["ground_needs", END])
    graph.add_conditional_edges("ground_needs", after_grounding, ["plan_requests", END])
    graph.add_conditional_edges("plan_requests", after_planning, ["group_themes", END])
    graph.add_edge("group_themes", END)
    return graph


GRAPH = build_graph().compile(name="analyze")


if __name__ == "__main__":
    from app.analysis.graphs.runner import main

    sys.exit(asyncio.run(main(GRAPH, sys.argv[1:])))
