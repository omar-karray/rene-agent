"""Step names, one vocabulary (TC.11): past runs read the names the graphs use now.

The pipeline steps were renamed verb + object in the product's words (`extract` → `read_feedback`, `moscow` →
`rank_requests`…, ARCHITECTURE §4). The rows written before keep the old names unless rewritten, and the
console would show two vocabularies, so this rewrites them:
- `llm_call.node`, the call log (TC.4), through the call's run;
- `run.stats -> 'steps'`, each step's `node` (TC.3), in run order;
- `run.stats -> 'failed'` of a prioritize run, keyed by the model step that failed (`assess` →
  `assess_impact`, `moscow` → `propose_moscow`, `explain` → `explain_ranks`);
- `request.backlog_match -> 'prompt'`, the judge's prompt ref, its file renamed after its node
  (`match_backlog v3` → `match_to_backlog v3`).

Scoped by graph (`run.graph`): a generic old name (`embed`, `read`, `write`, `score`, `explain`) is renamed
only in the runs of the graph that had it, never in another graph's (the seed generator has its own `write`
step). Stories and assistant runs are untouched: their names did not change. Only names are rewritten: ids,
counts, times, the call texts and every other key stay as they are. The maps below are frozen copies, not
imported: a migration is history.

Downgrade: the reverse maps, the same scoping.

Revision ID: 0013
Revises: 0012 (TU.4, the knowledge index)
Create Date: 2026-12-05
"""

import json
from collections.abc import Mapping, Sequence

from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# graph → old step name → new one (the steps whose name did not change are not listed).
STEPS: Mapping[str, Mapping[str, str]] = {
    "analyze": {
        "load_unprocessed": "load_unread_feedback",
        "extract": "read_feedback",
        "embed": "embed_feedback",
        "cluster": "group_new_themes",
        "gather_requests": "plan_requests",
        "match_backlog": "match_to_backlog",
    },
    "prioritize": {
        "collect_candidates": "load_requests",
        "llm_assess": "assess_impact",
        "score": "score_rice",
        "moscow": "rank_requests",
        "explain": "explain_ranks",
    },
    "ingest": {
        "normalize": "normalize_messages",
        "dedupe": "drop_duplicates",
        "upsert": "save_feedback",
        "archive_raw": "archive_payloads",
    },
    "knowledge": {
        "read": "read_sections",
        "embed": "embed_sections",
        "write": "save_sections",
    },
}
# A prioritize run's `failed`: model step → the items whose answer failed twice. `moscow` was the proposal's.
FAILED = {"assess": "assess_impact", "moscow": "propose_moscow", "explain": "explain_ranks"}
PROMPT = ("match_backlog", "match_to_backlog")


def _names(names: Mapping[str, str]) -> str:
    """A map as a SQL jsonb literal (constants of this file: nothing to escape but quotes)."""
    return "'" + json.dumps(dict(names)).replace("'", "''") + "'::jsonb"


def _steps(graph: str, names: Mapping[str, str]) -> None:
    """One graph's call log and step lists, through the same map: a name not in it is left alone."""
    op.execute(
        f"UPDATE llm_call AS c SET node = m.names ->> c.node "
        f"FROM run AS r, (SELECT {_names(names)} AS names) AS m "
        f"WHERE c.run_id = r.id AND r.graph = '{graph}' AND (m.names ->> c.node) IS NOT NULL"
    )
    # Rebuilt element by element in order; a run with no steps (an empty or missing list) is skipped, since
    # jsonb_agg over nothing is NULL.
    op.execute(
        f"UPDATE run SET stats = jsonb_set(stats, '{{steps}}', ("
        f"SELECT jsonb_agg(CASE WHEN (m.names ->> (s.step ->> 'node')) IS NULL THEN s.step "
        f"ELSE jsonb_set(s.step, '{{node}}', to_jsonb(m.names ->> (s.step ->> 'node'))) END ORDER BY s.n) "
        f"FROM jsonb_array_elements(stats -> 'steps') WITH ORDINALITY AS s(step, n), "
        f"(SELECT {_names(names)} AS names) AS m)) "
        f"WHERE graph = '{graph}' AND jsonb_typeof(stats -> 'steps') = 'array' "
        f"AND jsonb_array_length(stats -> 'steps') > 0"
    )


def _failed(names: Mapping[str, str]) -> None:
    op.execute(
        f"UPDATE run SET stats = jsonb_set(stats, '{{failed}}', ("
        f"SELECT jsonb_object_agg(COALESCE(m.names ->> f.key, f.key), f.value) "
        f"FROM jsonb_each(stats -> 'failed') AS f, (SELECT {_names(names)} AS names) AS m)) "
        f"WHERE graph = 'prioritize' AND jsonb_typeof(stats -> 'failed') = 'object' "
        f"AND stats -> 'failed' <> '{{}}'::jsonb"
    )


def _prompt(old: str, new: str) -> None:
    """`match_backlog v3` → `match_to_backlog v3`: the file's name changes, never its version."""
    op.execute(
        f"UPDATE request SET backlog_match = jsonb_set(backlog_match, '{{prompt}}', "
        f"to_jsonb('{new}' || substr(backlog_match ->> 'prompt', {len(old) + 1}))) "
        f"WHERE starts_with(backlog_match ->> 'prompt', '{old} ')"
    )


def _inverse(names: Mapping[str, str]) -> dict[str, str]:
    return {new: old for old, new in names.items()}


def upgrade() -> None:
    for graph, names in STEPS.items():
        _steps(graph, names)
    _failed(FAILED)
    old, new = PROMPT
    _prompt(old, new)


def downgrade() -> None:
    for graph, names in STEPS.items():
        _steps(graph, _inverse(names))
    _failed(_inverse(FAILED))
    old, new = PROMPT
    _prompt(new, old)
