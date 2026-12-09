"""A turn that never got its chance is « not answered », not a model fail (ADR-096): `error_kind`.

Why a failed or stopped workbench turn has no answer (`bench_answer.error_kind`), written when it ends
(`app/bench/model.py::filled`, the runner, `settle_orphans`): `provider` (the model's service failed or
refused: an HTTP error, no connection, out of credits), `timeout` (the model did not answer in time),
`stopped` (the PO pressed Stop), `interrupted` (the bench could not run or follow the turn), `rene`
(René's own failure: a fail, as any wrong answer). Null while a turn runs, and for an answer.

**Data step:** the rows written before this column get their kind once, from our own constant strings, copied
here as literals (a migration never imports app code that can change later):

- `stopped` status → `stopped`;
- an error that starts with « modèle injoignable » (`failure.UNREACHABLE`) then names the provider and the
  exception its call raised (a provider's failure) → `timeout` when that exception is our own or httpx's
  timeout type (`TimeoutError`, `TimeoutException`, `ConnectTimeout`, `ReadTimeout`, `WriteTimeout`,
  `PoolTimeout`), else `provider`; the same prefix with no exception named is our own code refusing before
  anything was sent (not configured, a model not allowed): `rene`;
- the bench's own texts for a turn it lost or could not run → `interrupted`;
- any other failed row → `rene`.

Written by hand to match `app/db/models.py::BenchAnswer` (no database at hand to autogenerate; `alembic check`
confirms it on the stack). Additive. Downgrade drops the column.

Revision ID: 0025
Revises: 0024 (eval_run)
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("provider", "timeout", "stopped", "interrupted", "rene")

# `app.assistant.failure.UNREACHABLE`: the detail's prefix of a provider's failure (`LLMUnavailable`), then
# « : <provider>: <exception type>: <message> » (`app.core.llm.LLMClient`)
UNREACHABLE = "modèle injoignable"
# The timeouts among those exception types: Python's own, and httpx's stable names (the timeout family)
TIMEOUT_TYPES = (
    "TimeoutError",
    "TimeoutException",
    "ConnectTimeout",
    "ReadTimeout",
    "WriteTimeout",
    "PoolTimeout",
)
# `app.bench.model.STOPPED`: what `filled` writes for a turn the PO stopped
STOPPED = "stopped by the PO"
# The bench's own texts for a turn it could not run or follow:
INTERRUPTED = (
    "interrupted: the API stopped during the turn",  # `app.bench.model.INTERRUPTED` (`settle_orphans`)
    "the turn's events were lost (the API restarted?)",  # `app.bench.turns.LOST`
    # `app.bench.turns.GONE` (a `TurnRefused`)
    "the conversation's thread is gone (deleted from René's history): start a new conversation",
    "the turn ended without an answer (the API restarted during it?)",  # `app.bench.recording.CUT`
)
# A provider's call that raised, as `LLMClient` words it: « modèle injoignable : mistral: HTTPStatusError:
# … », the provider's name then its exception's type. The same prefix without that shape is our own code
# refusing before anything was sent (« modèle injoignable : mistral: not configured … », a model not
# allowed): René's.
PROVIDER_PATTERN = f"^{UNREACHABLE} : [a-z]+: [A-Za-z_][A-Za-z0-9_]*(:|$)"
# The same, its exception a timeout: « modèle injoignable : local: ReadTimeout: … »
TIMEOUT_PATTERN = f"^{UNREACHABLE} : [a-z]+: ({'|'.join(TIMEOUT_TYPES)})(:|$)"
# The data step: the first rule that holds names the row's kind (a failed or stopped row only)
KIND_OF_ROW = """
    UPDATE bench_answer SET error_kind = CASE
        WHEN status = 'stopped' OR error = :stopped THEN 'stopped'
        WHEN error ~ :timeout THEN 'timeout'
        WHEN error ~ :provider THEN 'provider'
        WHEN error IN :interrupted THEN 'interrupted'
        ELSE 'rene'
    END
    WHERE status IN ('failed', 'stopped')
"""


def upgrade() -> None:
    op.add_column(
        "bench_answer",
        sa.Column(
            "error_kind",
            sa.Enum(*KINDS, name="error_kind", native_enum=False, create_constraint=True, length=11),
            nullable=True,
        ),
    )
    op.execute(
        sa.text(KIND_OF_ROW).bindparams(
            sa.bindparam("interrupted", list(INTERRUPTED), expanding=True),
            stopped=STOPPED,
            timeout=TIMEOUT_PATTERN,
            provider=PROVIDER_PATTERN,
        )
    )


def downgrade() -> None:
    op.drop_column("bench_answer", "error_kind")
