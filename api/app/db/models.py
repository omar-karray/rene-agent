"""The relational model (T1.3, ARCHITECTURE §5): SQLAlchemy 2 declarative classes, one per table.

Integrity lives in the schema, not only in code:
- feedback is unique per `(channel, source_ref)`: re-running ingest never duplicates an item (§4.1);
- every theme, request and score points to the feedback that justifies it through foreign keys
  (`feedback_theme`, `evidence`), so evidence cannot dangle (hard rule 5);
- closed vocabularies are VARCHAR + CHECK rather than native Postgres enums: adding a value later is a plain
  constraint swap in a migration, never an `ALTER TYPE`.

Stable theme identity (ADR-022): a theme is its row id. Each analysis run assigns new feedback to the
nearest existing centroid and only clusters the residual, so ids, labels and links survive new data;
`first_run_id` / `last_run_id` say when a theme appeared and when it last received feedback.

Vectors are `vector(768)` (the embedding model's fixed dimension, app/core/embeddings.py). Feedback vectors
carry the model that produced them, so a future model change can find what to re-embed.

Analysis v2 (0014, ADR-057): the **need** is the unit. `feedback_need` holds what the reading found in a
feedback, one row per thing to build or fix, with its own quotes and vector; a need points at the request it
backs (`request_id`, set by grouping, NULL while open). `evidence` and `feedback_theme` become derived from
it, so a feedback with two needs may back two requests (`ix_evidence_feedback_id` is no longer unique) and a
theme may hold several requests (no `(theme_id, kind)` constraint).

`knowledge_chunk` (0012, ADR-052) stands apart: sections of the two public sites, not customer data, linked to
nothing; the indexer rebuilds it from files.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Computed,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.embeddings import EMBEDDING_DIM

# Written as a list, read back as a numpy array (pgvector's result type).
Embedding = Sequence[float] | NDArray[np.float32]

# Deterministic constraint names: Alembic can then drop or alter them by name in later migrations.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {  # noqa: RUF012 (SQLAlchemy reads it as a class attribute)
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
    }


# ── Vocabularies ────────────────────────────────────────────────────────────────────────────────────


class Segment(StrEnum):
    SMB = "smb"
    MID = "mid"
    ENTERPRISE = "enterprise"


class Channel(StrEnum):
    """The four ingest channels (§4.1): support mail, Plane intake, Plane comments, in-app drops."""

    EMAIL = "email"
    INTAKE = "intake"
    COMMENT = "comment"
    INAPP = "inapp"


class FeedbackKind(StrEnum):
    BUG = "bug"
    FEATURE_REQUEST = "feature_request"
    UX = "ux"
    QUESTION = "question"
    PRAISE = "praise"
    CHURN_RISK = "churn_risk"


class NeedKind(StrEnum):
    """Mirrors `domain.vocabulary.NeedKind`: one need is a capability to build or a defect to fix."""

    FEATURE = "feature"
    BUG = "bug"


class Resolution(StrEnum):
    """Mirrors `domain.vocabulary.Resolution`: what the product's documentation says of a need (ADR-059)."""

    EXISTS = "exists"
    KNOWN_LIMIT = "known_limit"
    SHIPPED = "shipped"
    DEFECT = "defect"
    NEW = "new"


class RequestStatus(StrEnum):
    NEW = "new"
    MATCHED = "matched"  # same need as an existing Plane work item
    IN_BACKLOG = "in_backlog"  # pushed to Plane by the PO


class RequestKind(StrEnum):
    """Mirrors `domain.requests.RequestKind` and `scoring.Candidate.kind`."""

    FEATURE = "feature"  # a capability asked for: ranked by RICE
    BUG = "bug"  # a theme's bug reports: triaged by severity, never ranked by RICE (signal #9, TU.8)


class Framework(StrEnum):
    RICE = "rice"
    MOSCOW = "moscow"
    VALUE_EFFORT = "value_effort"


class Moscow(StrEnum):
    MUST = "must"
    SHOULD = "should"
    COULD = "could"
    WONT = "wont"


class ScoreSource(StrEnum):
    AGENT = "agent"
    PO = "po"  # a PO override: kept as its own row, the agent's score stays visible


class ChatOrigin(StrEnum):
    """Which frame created a conversation: the product's window or the console's assistant bench."""

    PRODUCT = "product"
    CONSOLE = "console"


class KnowledgeSource(StrEnum):
    """The two public sites the knowledge index reads (ADR-052): never `docs/*.md` (rule 14)."""

    WIKI = "wiki"  # the Cadenza wiki, `seed/docs`
    DOCS = "docs"  # the project's docs site, `docs/site/src/content/docs`


class KnowledgeLang(StrEnum):
    FR = "fr"
    EN = "en"


# Postgres text-search configuration per language: stemming and stop words of the chunk's own language. One
# place for the generated `tsv` column below and the search's query (`retrieval/knowledge.py`).
TEXT_SEARCH_CONFIG: dict[str, str] = {KnowledgeLang.FR: "french", KnowledgeLang.EN: "english"}
_ROW_CONFIG = "CASE WHEN lang = 'fr' THEN 'french'::regconfig ELSE 'english'::regconfig END"
# Title and heading weigh A, the text B: a query word in a heading ranks the section above a passing mention.
KNOWLEDGE_TSV = (
    f"setweight(to_tsvector({_ROW_CONFIG}, page_title || ' ' || heading), 'A') || "
    f"setweight(to_tsvector({_ROW_CONFIG}, text), 'B')"
)


class ChangeOperation(StrEnum):
    """Mirrors `domain.vocabulary.ChangeOperation`: a change to the analysis (ADR-063)."""

    RENAME = "rename"
    MERGE = "merge"
    MOVE = "move"
    DELETE = "delete"
    PLACE = "place"
    REANALYSE = "reanalyse"
    REPRIORITIZE = "reprioritize"  # a PO override of a ranking (TV.1, `app/prioritization/overrides/`)
    CREATE = "create"  # a new request René wrote in the guided analysis, the PO's to accept (P7, 0026)


class ProposalStatus(StrEnum):
    WAITING = "waiting"  # shown to the PO, the graph paused at its `interrupt()`
    APPLIED = "applied"
    REJECTED = "rejected"
    STALE = "stale"  # a target changed after it was proposed: never applied, René proposes again


class ChangeActor(StrEnum):
    PO = "po"
    RENE = "rene"  # a proposal of René's the PO accepted: René never writes alone
    PIPELINE = "pipeline"


class ChangeVia(StrEnum):
    CHAT = "chat"
    SCREEN = "screen"
    RUN = "run"


class AssignedProvider(StrEnum):
    """Mirrors `core.llm.ModelProvider`: the providers a graph can be assigned (ADR-062)."""

    LOCAL = "local"  # the self-hosted model server (the Mac mini today)
    MISTRAL = "mistral"  # the cloud API, always through the PII masking (ADR-058)


class BenchMode(StrEnum):
    """How a bench session asks its questions (TC.17, kept on the session since ADR-120): alone, each in a
    fresh thread, or as the next turns of the session's conversation (history, focus and follow-ups as in the
    app)."""

    ALONE = "alone"
    CONVERSATION = "conversation"


class BenchStatus(StrEnum):
    RUNNING = "running"  # the turn is going on in its chat
    DONE = "done"
    FAILED = "failed"  # the turn ended on an error (`error` says which)
    STOPPED = "stopped"  # the PO stopped it


class BenchErrorKind(StrEnum):
    """Why a workbench turn ended with no answer (ADR-096), written when it ends, never guessed on read. All
    but `rene` mean the turn never got its chance: « not answered », kept out of code's verdict counts."""

    PROVIDER = "provider"  # the model's service failed or refused (an HTTP error, no connection, no credits)
    TIMEOUT = "timeout"  # the model did not answer in time: a provider failure, counted apart
    STOPPED = "stopped"  # the PO pressed Stop
    INTERRUPTED = (
        "interrupted"  # the bench could not run or follow the turn (the API restarted, a thread gone)
    )
    RENE = "rene"  # René's own failure (a bug, our own refusal, no answer): a fail, as any wrong answer


class EvalStatus(StrEnum):
    """A step eval's run (TC.32, ADR-095): `interrupted` when its owner's process went away mid-run (its
    lock gone, `app/evalruns/store.py`), never left `running`."""

    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"  # the runner ended on an error, or stopped early (`error` says which)
    STOPPED = "stopped"  # the PO stopped it from the console, or Ctrl-C under make
    INTERRUPTED = "interrupted"


class EvalSource(StrEnum):
    """Who started a step eval's run: the same runner, three doors."""

    MAKE = "make"  # `make eval*`, recorded by the runner itself
    CONSOLE = "console"  # the Utilities page: the API opened the row, then launched the runner
    IMPORT = "import"  # a JSON run kept before TC.32, loaded once by `make eval-import`


class ActivityType(StrEnum):
    """What happened (René v2 P4, ADR-064): one event per fact, written in the fact's own transaction."""

    FEEDBACK_INGESTED = "feedback.ingested"
    RUN_STARTED = "run.started"
    RUN_FINISHED = "run.finished"
    RUN_FAILED = "run.failed"
    RUN_INTERRUPTED = "run.interrupted"  # its process died (ADR-056)
    RANKING_UPDATED = "ranking.updated"
    CHANGE_APPLIED = "change.applied"  # a `change_log` entry (ADR-063)
    CHANGE_UNDONE = "change.undone"
    STORY_DRAFTED = "story.drafted"
    STORY_REJECTED = "story.rejected"
    STORY_APPROVED = "story.approved"
    STORY_PUSHED = "story.pushed"
    BACKLOG_CHANGED = "backlog.changed"  # a diff of the Plane snapshot
    SETTINGS_CHANGED = "settings.changed"  # a model per graph (the console)
    BATCH_LOADED = "batch.loaded"  # a generated batch loaded into the channels (TC.13)
    ANALYSIS_RESET = "analysis.reset"


class ActivityActor(StrEnum):
    PO = "po"  # a person, named in `username`
    RENE = "rene"  # a proposal of René's the PO accepted
    PIPELINE = "pipeline"  # a run
    SYSTEM = "system"  # the API itself (start-up, a run found dead)


class StoryStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    PUSHED = "pushed"
    REJECTED = "rejected"  # the PO declined the draft at the interrupt (T6.4)


def choice(enum: type[StrEnum], name: str) -> Enum:
    """A closed vocabulary: VARCHAR + CHECK named `ck_<table>_<name>`, holding the enum's values."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(m.value) for m in enum),
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


# ── Tables ──────────────────────────────────────────────────────────────────────────────────────────


class Account(Base):
    """A customer company (seeded from `seed/world/accounts.yaml`): reach and segment weights read it."""

    __tablename__ = "account"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # the world canon id, e.g. ACC-01
    name: Mapped[str] = mapped_column(String(200))
    domain: Mapped[str] = mapped_column(String(255), unique=True)  # staff e-mail domain: ingest matches on it
    segment: Mapped[Segment] = mapped_column(choice(Segment, "segment"))
    plan: Mapped[str] = mapped_column(String(32))
    mrr: Mapped[int]  # monthly recurring revenue, whole euros
    seats: Mapped[int]


class Run(Base):
    """One execution of a graph: its provider and model, and the counts it reports (`stats`)."""

    __tablename__ = "run"

    id: Mapped[int] = mapped_column(primary_key=True)
    graph: Mapped[str] = mapped_column(String(32))  # ingest | analyze | prioritize | stories | ...
    provider: Mapped[str | None] = mapped_column(String(16))  # None for graphs without an LLM (ingest)
    model: Mapped[str | None] = mapped_column(String(100))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    stats: Mapped[dict[str, Any]] = mapped_column(server_default="{}")


class LlmSystemPrompt(Base):
    """The instructions part of a model call, stored once per distinct text (TC.4): a run of 273 calls with
    the same rendered prompt keeps one row, referenced by its SHA-256."""

    __tablename__ = "llm_system_prompt"

    sha: Mapped[str] = mapped_column(String(64), primary_key=True)
    text: Mapped[str] = mapped_column(Text)


class LlmCall(Base):
    """One model call made by a graph run, as sent and as answered (TC.4, `app/runtime/calls.py`).

    Local only, for the owner to read in the console: the messages are what the provider received, after
    redaction when the provider is a cloud one (hard rule 12), so the log shows exactly what left the machine.
    A retry is its own row (the feedback message is in its `messages`)."""

    __tablename__ = "llm_call"
    __table_args__ = (UniqueConstraint("run_id", "seq"), Index(None, "run_id", "node"))

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("run.id", ondelete="CASCADE"))
    seq: Mapped[int]  # order of the call within its run, from 1
    node: Mapped[str] = mapped_column(String(64))
    model: Mapped[str | None] = mapped_column(String(100))
    system_sha: Mapped[str | None] = mapped_column(ForeignKey("llm_system_prompt.sha"))
    messages: Mapped[list[dict[str, str]]] = mapped_column(JSONB)  # [{role, content}], system excluded
    response: Mapped[str | None] = mapped_column(Text)  # the model's raw text; None when the call failed
    error: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    seconds: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Feedback(Base):
    """One customer message from one channel. Columns after `raw_text` are filled by the `analyze` graph."""

    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("channel", "source_ref"),
        CheckConstraint("sentiment BETWEEN -1 AND 1", name="sentiment_range"),
        CheckConstraint("urgency BETWEEN 1 AND 3", name="urgency_range"),
        # HNSW rather than IVFFlat: it is valid on an empty table (IVFFlat picks its lists from the rows
        # present at build time, so one built by the migration would be poor), needs no retraining as rows
        # arrive, and its build cost is nothing at a few thousand rows. Cosine ops: the distance we query.
        Index(
            "ix_feedback_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[Channel] = mapped_column(choice(Channel, "channel"))
    source_ref: Mapped[str] = mapped_column(String(255))  # the channel's own id (message id, intake id, ...)
    account_id: Mapped[str | None] = mapped_column(ForeignKey("account.id"))  # None: sender not matched
    author: Mapped[str | None] = mapped_column(String(255))
    # Cadenza staff relaying a customer (TT.3, ADR-040): set by ingest's `attribute_relayed`, read by scoring
    internal_author: Mapped[bool] = mapped_column(server_default=false())
    received_at: Mapped[datetime]
    content_hash: Mapped[str] = mapped_column(String(64), index=True)  # author + words: ingest dedupe
    raw_text: Mapped[str] = mapped_column(Text)
    kind: Mapped[FeedbackKind | None] = mapped_column(choice(FeedbackKind, "kind"))
    sentiment: Mapped[float | None]  # -1..1
    urgency: Mapped[int | None] = mapped_column(SmallInteger)  # 1..3
    key_quote: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(8))
    suspicious_instruction: Mapped[bool | None]  # text addressed to an AI: kept out of naming and scoring
    feature_requests: Mapped[list[str] | None] = mapped_column(JSONB)  # as the model wrote them (T4.4 input)
    embedding: Mapped[Embedding | None] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    processed_at: Mapped[datetime | None]
    # The PO froze this feedback's reading (P6a, 0023, ADR-065): the reading never replaces it, and a reset of
    # the readings keeps it. A kept need freezes its feedback too, by code (`app/changes/keep.py`).
    reading_frozen_at: Mapped[datetime | None]


class Theme(Base):
    """A cluster of feedback with a stable identity (ADR-022): the row id outlives every re-analysis."""

    __tablename__ = "theme"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text)
    user_problem: Mapped[str] = mapped_column(Text)  # the first of `user_problems` (readers before v2)
    user_problems: Mapped[list[str] | None] = mapped_column(JSONB)  # 1-4 customer problems (v2, 0014)
    centroid: Mapped[Embedding] = mapped_column(Vector(EMBEDDING_DIM))
    first_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))
    last_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))
    # The PO's own label (René v2 P3, 0016, ADR-063): shown instead of `label` when set; never written by a
    # run, so a rerun that relabels the theme keeps what the PO chose. NULL: the generated label stands.
    po_label: Mapped[str | None] = mapped_column(String(200))
    # The PO shaped this theme (P6a, 0023, ADR-065): « Reset analysis » keeps it and its requests, unless the
    # reset forgets the PO's decisions. Written by `app/changes/` only.
    po_kept_at: Mapped[datetime | None]


# A pure link (no columns of its own): a theme's members, and the evidence behind its counts and trends.
feedback_theme = Table(
    "feedback_theme",
    Base.metadata,
    Column("feedback_id", ForeignKey("feedback.id", ondelete="CASCADE"), primary_key=True),
    Column("theme_id", ForeignKey("theme.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class CustomerRequest(Base):
    """A customer request (« Demande »), as PM tools call it (ADR-051): a need shared by customers (T4.4,
    ADR-037, ADR-057), of kind `feature` or `bug`, matched to the Plane backlog or new. The class is not
    `Request`, a name FastAPI's `Request` already takes in the modules that would import both.

    Since 0014 (ADR-057) a request is made from the needs that point at it (`feedback_need.request_id`) and a
    theme may hold many requests; `centroid` is the unit mean of its needs' vectors (NULL before v2).
    `backlog_match` keeps the backlog check as `analysis/requests/match.BacklogMatch` writes it (shortlist
    with similarities, verdict, reason); NULL until Plane could be read."""

    __tablename__ = "request"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    theme_id: Mapped[int | None] = mapped_column(ForeignKey("theme.id"))
    kind: Mapped[RequestKind] = mapped_column(
        choice(RequestKind, "kind"), server_default=RequestKind.FEATURE.value
    )
    plane_issue_id: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[RequestStatus] = mapped_column(
        choice(RequestStatus, "status"), server_default=RequestStatus.NEW.value
    )
    backlog_match: Mapped[dict[str, Any] | None]
    first_run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id"))  # the run that created it
    centroid: Mapped[Embedding | None] = mapped_column(Vector(EMBEDDING_DIM))  # its needs' mean (v2, 0014)
    # The PO's own title (René v2 P3, 0016, ADR-063): shown instead of `title` when set; never written by a
    # run.
    po_title: Mapped[str | None] = mapped_column(String(300))
    # The PO shaped this request (P6a, 0023, ADR-065): « Reset analysis » keeps it, its id, texts and needs,
    # unless the reset forgets the PO's decisions. Written by `app/changes/` only.
    po_kept_at: Mapped[datetime | None]


class FeedbackNeed(Base):
    """One need read in one feedback (analysis v2, ADR-057): a capability to build or a defect to fix, in
    René's words (`statement`, French), with the customer's own words behind it (`quotes`, verbatim,
    checked by code against `raw_text`) and the product module it is about (`module`, a canon key, or NULL).

    Written by the reading (`app/analysis/reading`), all the needs of a feedback at once, in reading order
    (`position`, unique per feedback); a feedback read again has its needs replaced. Its vector is made from
    the statement and the quotes, as a document; NULL until the model server embeds it (the next reading run
    selects `embedding IS NULL`). `request_id` is set by grouping (`app/analysis/requests`), NULL while the
    need is open; deleting a request reopens its needs (`ON DELETE SET NULL`)."""

    __tablename__ = "feedback_need"
    __table_args__ = (UniqueConstraint("feedback_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    feedback_id: Mapped[int] = mapped_column(ForeignKey("feedback.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(SmallInteger)  # 0, 1, … in the order the reading gave them
    kind: Mapped[NeedKind] = mapped_column(choice(NeedKind, "kind"))
    statement: Mapped[str] = mapped_column(Text)
    quotes: Mapped[list[str]] = mapped_column(JSONB)  # 1-3 verbatim excerpts of `feedback.raw_text`
    module: Mapped[str | None] = mapped_column(String(32))  # a module id of `seed/world/product.yaml`
    embedding: Mapped[Embedding | None] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    request_id: Mapped[int | None] = mapped_column(ForeignKey("request.id", ondelete="SET NULL"), index=True)
    read_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))  # the run whose reading found it
    # Grounding (0015, ADR-059): the need checked against the product's documentation (the wiki's sections in
    # the knowledge index). `resolution` NULL: not grounded yet. `grounding`: what backs the verdict, as
    # {"sections": [{"chunk_id", "score"}...] (retrieved, best first), "cited": [chunk_id...] (the ones the
    # verdict rests on, a subset), "read_kind": the reading's kind before grounding, "skipped": true when no
    # section was close enough and code decided without a model call, "reason": one French sentence}.
    # Grounding may change `kind` (a documented limit read as a bug is a feature); `read_kind` keeps the 1st.
    resolution: Mapped[Resolution | None] = mapped_column(choice(Resolution, "resolution"))
    grounding: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    grounded_run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id"))
    # « Pas une demande » (P6a, 0023, ADR-065): the PO set this need aside; grouping never reads it again.
    excluded_at: Mapped[datetime | None]


class Evidence(Base):
    """Why a request exists: one row per supporting feedback, with the quote shown to the PO."""

    __tablename__ = "evidence"

    request_id: Mapped[int] = mapped_column(ForeignKey("request.id", ondelete="CASCADE"), primary_key=True)
    # One row per (request, feedback): Reach counts a request's accounts, never one item twice. Since 0014
    # (ADR-057) a feedback with two needs may back two requests: the index on `feedback_id` is not unique.
    feedback_id: Mapped[int] = mapped_column(ForeignKey("feedback.id"), primary_key=True, index=True)
    quote: Mapped[str] = mapped_column(Text)


class Score(Base):
    """One scoring of a request in one framework. Factors are computed by code
    (`prioritization/rules/scoring.py`); the LLM only supplies Impact, the effort size, the MoSCoW ceiling and
    the rationale. An agent row belongs to a prioritize run (`run_id`) and keeps the model's judgment in
    `details`, so code rebuilds the plan without the model (TV.1, `prioritization/ranking.py`). The PO's
    overrides are the change log's (`prioritization/overrides/`)."""

    __tablename__ = "score"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("request.id", ondelete="CASCADE"), index=True)
    framework: Mapped[Framework] = mapped_column(choice(Framework, "framework"))
    # Units and formulas are those of app/prioritization/rules/scoring.py, which computes every factor.
    reach: Mapped[float | None]  # distinct accounts, segment-weighted under a strategy lens (e.g. 2.5)
    impact: Mapped[float | None]
    confidence: Mapped[float | None]
    effort: Mapped[float | None]  # story points (the unit of sprint capacity), not person-weeks
    value: Mapped[float | None]  # R x I x C; RICE = value / effort (scoring.rice), derived, not stored
    moscow: Mapped[Moscow | None] = mapped_column(choice(Moscow, "moscow"))
    rationale: Mapped[str | None] = mapped_column(Text)
    source: Mapped[ScoreSource] = mapped_column(choice(ScoreSource, "source"))
    provider: Mapped[str | None] = mapped_column(String(16))
    model: Mapped[str | None] = mapped_column(String(100))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id"), index=True)  # agent rows: their run
    details: Mapped[dict[str, Any] | None]  # agent: the model's judgment; po: the override (see docstring)
    # Agent rows (TV.1): the hash of what the model judged (title, description, the request's open
    # needs), so a run re-judges only what changed; and the facts at run time (needs, accounts, Reach,
    # Confidence, RICE, rank, category, horizon), so code tells when a rationale no longer matches.
    fingerprint: Mapped[str | None] = mapped_column(String(64))
    facts: Mapped[dict[str, Any] | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Story(Base):
    """A user story and its LangGraph thread: the PO's approval resumes `thread_id` (`interrupt()`)."""

    __tablename__ = "story"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("request.id"), index=True)
    payload: Mapped[dict[str, Any]]  # the `UserStory` schema, as validated
    points: Mapped[int | None]  # the relative estimate's points (T6.3): Effort once approved
    invest: Mapped[dict[str, Any] | None]  # the INVEST critic's last verdict, or why there is none (T6.2)
    estimate: Mapped[dict[str, Any] | None]  # the relative estimate, or why there is none (T6.3, 0009)
    status: Mapped[StoryStatus] = mapped_column(
        choice(StoryStatus, "status"), server_default=StoryStatus.DRAFT.value
    )
    plane_issue_id: Mapped[str | None] = mapped_column(String(64))
    thread_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    # TV.1: the run that wrote the current text, and the batch run that started it, if any.
    drafted_run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id", ondelete="SET NULL"))
    batch_run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id", ondelete="SET NULL"))
    # What the draft read: the needs, the theme problem it solves, the ranking run and rank it came from.
    basis: Mapped[dict[str, Any] | None]
    push_error: Mapped[str | None] = mapped_column(Text)  # the last failed push to Plane; cleared on success
    # The story this one was split from (splitting a large story into sub-stories, a later phase).
    parent_story_id: Mapped[int | None] = mapped_column(ForeignKey("story.id", ondelete="SET NULL"))


class ChatThread(Base):
    """One conversation with the assistant, as the history lists it (0010): a projection, by code, of what its
    LangGraph checkpoint holds (`app/assistant/threads.py`), written at the start and the end of each turn.

    The checkpoint stays the record of the conversation; this row only makes it findable: its title (the first
    question, cut by code, or the PO's rename), where it was started, when it last moved, its number of
    exchanges, and its text for the search. `text` is the questions and answers as written; `search` the same
    with the title, folded (lower case, no accents) so a search ignores both. `title` is NULL until the first
    question: such a row is not listed. `origin` is NULL for a conversation older than this table."""

    __tablename__ = "chat_thread"
    __table_args__ = (Index(None, "updated_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # the LangGraph thread id, `chat-<uuid>`
    title: Mapped[str | None] = mapped_column(String(80))
    origin: Mapped[ChatOrigin | None] = mapped_column(choice(ChatOrigin, "origin"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    turns: Mapped[int] = mapped_column(server_default="0")
    text: Mapped[str] = mapped_column(Text, server_default="")
    search: Mapped[str] = mapped_column(Text, server_default="")


class KnowledgeChunk(Base):
    """One section of a public page, searchable two ways (ADR-052, `app/retrieval/knowledge.py`).

    Written only by the indexer (`make knowledge-index`, or the console's « Rebuild knowledge index »), from
    the Cadenza wiki and the docs site sources, cut by `retrieval/chunking.py`. The natural key is
    `(source, lang, page_slug, anchor)`: a re-index upserts on it, so a chunk keeps its id while its section
    exists (a citation stays valid). `content_hash` is the hash of what the vector was made from: an unchanged
    chunk is never re-embedded. `tsv` is computed by Postgres from the title, heading and text in the chunk's
    language (`KNOWLEDGE_TSV`), so it cannot drift from them. `meta` holds `fragment` (the heading id the
    public link opens) and, by page, `days_ago` (a release note's offset from the demo clock, rule 13),
    `book`, `adr`, `part`."""

    __tablename__ = "knowledge_chunk"
    __table_args__ = (
        UniqueConstraint("source", "lang", "page_slug", "anchor"),
        Index(
            "ix_knowledge_chunk_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_knowledge_chunk_tsv", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[KnowledgeSource] = mapped_column(choice(KnowledgeSource, "source"))
    lang: Mapped[KnowledgeLang] = mapped_column(choice(KnowledgeLang, "lang"))
    page_slug: Mapped[str] = mapped_column(String(200))
    page_title: Mapped[str] = mapped_column(String(200))
    anchor: Mapped[str] = mapped_column(String(200))
    heading: Mapped[str] = mapped_column(Text)
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    url_path: Mapped[str] = mapped_column(String(300))
    meta: Mapped[dict[str, Any]] = mapped_column(server_default="{}")
    content_hash: Mapped[str] = mapped_column(String(64))
    embedding: Mapped[Embedding] = mapped_column(Vector(EMBEDDING_DIM))
    tsv: Mapped[str] = mapped_column(TSVECTOR, Computed(KNOWLEDGE_TSV, persisted=True))
    indexed_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ChangeProposal(Base):
    """A change to the analysis René proposes in the chat, waiting for the PO (René v2 P3, ADR-063,
    `docs/ASSISTANT_V2_PLAN.md` §5.4). Written by code when the model calls a `propose_*` tool; the graph then
    pauses at an `interrupt()` and the PO's decision resumes it. The model never applies anything.

    `targets`: the typed keys it changes (`["REQ-34"]`). `payload`: the operation's arguments as validated by
    code (`{"title": "…"}`). `expected`: each target's state when proposed, compared at apply time: a target
    that changed since makes the proposal `stale`, never applied. `diff`: what the PO's card shows, computed
    by code (before → after)."""

    __tablename__ = "change_proposal"
    __table_args__ = (Index(None, "status", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_thread.id", ondelete="SET NULL"), index=True
    )
    operation: Mapped[ChangeOperation] = mapped_column(choice(ChangeOperation, "operation"))
    targets: Mapped[list[str]] = mapped_column(JSONB)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    expected: Mapped[dict[str, Any]] = mapped_column(JSONB)
    diff: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[ProposalStatus] = mapped_column(
        choice(ProposalStatus, "status"), server_default=ProposalStatus.WAITING.value
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_at: Mapped[datetime | None]


class ChangeLog(Base):
    """Every change made to the analysis, whoever made it (ADR-063): the audit trail, the source of undo, and
    later of René's activity digest (P4).

    One entry per applied change. `proposal_id` is unique: a proposal applied twice (a double resume) finds
    its entry and writes nothing more (idempotency). `before` / `after`: the targets' changed fields.
    `inverse`: the operation that undoes it, applied by code with no model call (NULL: cannot be undone). An
    undo is an entry of its own whose `undoes_id` names the entry it reverses (unique: an entry is undone
    once)."""

    __tablename__ = "change_log"
    __table_args__ = (Index(None, "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proposal_id: Mapped[int | None] = mapped_column(ForeignKey("change_proposal.id"), unique=True)
    actor: Mapped[ChangeActor] = mapped_column(choice(ChangeActor, "actor"))
    via: Mapped[ChangeVia] = mapped_column(choice(ChangeVia, "via"))
    thread_id: Mapped[str | None] = mapped_column(String(64))  # kept as text: the log outlives a thread
    run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id"))
    operation: Mapped[ChangeOperation] = mapped_column(choice(ChangeOperation, "operation"))
    targets: Mapped[list[str]] = mapped_column(JSONB)
    before: Mapped[dict[str, Any]] = mapped_column(JSONB)
    after: Mapped[dict[str, Any]] = mapped_column(JSONB)
    inverse: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    undoes_id: Mapped[int | None] = mapped_column(ForeignKey("change_log.id"), unique=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class ModelAssignment(Base):
    """Which provider runs a graph's model calls (René v2 P2, ADR-062): chosen in the console, one row per
    graph that has been set (a graph with no row uses the default from the environment). Read at the start of
    each run, which records what it used (`run.provider`, `run.model`); a change applies to the next run. The
    PO's own choice for the chat in the app overrides the `assistant` default for their conversations."""

    __tablename__ = "model_assignment"

    graph: Mapped[str] = mapped_column(String(32), primary_key=True)  # a graph of `console.graphs.GRAPHS`
    provider: Mapped[AssignedProvider] = mapped_column(choice(AssignedProvider, "provider"))
    # The provider's model (TC.14: `mistral-small-…` beside the default `mistral-medium-…`); NULL: the model
    # the environment configures for that provider. One of the provider's allowed models, checked by the API.
    model: Mapped[str | None] = mapped_column(String(100))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class BenchSession(Base):
    """One session of the bench (ADR-120): a question set asked to one model, the PO grading each answer. The
    model is fixed at creation (`provider`, `model`), and so is the mode; `name` is generated from the model
    (`app/bench/naming.py`), unique and renamable, a label and never an address (URLs use the id). A
    `recorded` session holds a real thread's answers (a thread set, TC.31): no run, never asked. The PO's
    evaluation records, kept apart from the analysis: « Reset analysis » never touches them."""

    __tablename__ = "bench_session"
    __table_args__ = (Index(None, "set_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[str] = mapped_column(String(40))  # `evals/assistant/sets/<set_id>.yaml`, « qs-… »
    name: Mapped[str] = mapped_column(String(60), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[AssignedProvider] = mapped_column(choice(AssignedProvider, "provider"))
    model: Mapped[str] = mapped_column(String(100))
    mode: Mapped[BenchMode] = mapped_column(choice(BenchMode, "mode"), server_default=BenchMode.ALONE.value)
    recorded: Mapped[bool] = mapped_column(server_default=false())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class BenchQuestion(Base):
    """What the PO wrote about one question of a session: the question as edited (NULL: the set's text), the
    answer they expect, their observation. One row per question the PO touched."""

    __tablename__ = "bench_question"

    session_id: Mapped[int] = mapped_column(
        ForeignKey("bench_session.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[str] = mapped_column(String(40), primary_key=True)  # the set's question id
    text: Mapped[str | None] = mapped_column(Text)
    expected: Mapped[str | None] = mapped_column(Text)
    observation: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class BenchAnswer(Base):
    """One answer of the system under test to one question of a session: a relaunch is a new row. It keeps its
    own copy of the question asked and of the answer, so it stays readable after its thread is deleted (which
    erases the thread's call texts); `run_id` leads to the run's steps and model calls while they exist. The
    PO's `grade` (1 to 5, `app/bench/grade.py`) and comment sit beside code's checks, never merged."""

    __tablename__ = "bench_answer"
    __table_args__ = (
        Index(None, "session_id", "question_id", "asked_at"),
        CheckConstraint("grade BETWEEN 1 AND 5", name="grade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("bench_session.id", ondelete="CASCADE"))
    question_id: Mapped[str] = mapped_column(String(40))
    provider: Mapped[AssignedProvider] = mapped_column(choice(AssignedProvider, "provider"))
    model: Mapped[str] = mapped_column(String(100))  # as the run recorded it
    question: Mapped[str] = mapped_column(Text)  # the text sent, after the PO's edits
    thread_id: Mapped[str | None] = mapped_column(String(64))  # kept as text: the answer outlives a thread
    # Its place in its thread (1 for a question asked alone); a conversation is its thread: its answers share
    # `thread_id` (the mode is the session's)
    turn: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id", ondelete="SET NULL"))
    status: Mapped[BenchStatus] = mapped_column(
        choice(BenchStatus, "status"), server_default=BenchStatus.RUNNING.value
    )
    answer: Mapped[str | None] = mapped_column(Text)
    refs: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")  # the typed keys it cited
    tools: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")  # name, args, summary, ms
    seconds: Mapped[float | None]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    error: Mapped[str | None] = mapped_column(Text)
    # Why a failed or stopped turn has no answer (ADR-096); None while running or answered
    error_kind: Mapped[BenchErrorKind | None] = mapped_column(choice(BenchErrorKind, "error_kind"))
    grade: Mapped[int | None] = mapped_column(SmallInteger)  # the PO's, 1 to 5; None: not graded
    comment: Mapped[str | None] = mapped_column(Text)
    asked_at: Mapped[datetime] = mapped_column(server_default=func.now())


class EvalRun(Base):
    """One run of a step eval (TC.32, ADR-095): which step it measured (`kind`, « prioritization.assess »),
    on which provider and model, with which prompt versions and parameters, who started it and how it ended;
    its summary, its per-case results and what it spent, as its runner computed them (hard rule 1). The one
    record `make eval*` and the console's Utilities page both write; the JSON a make run keeps under the
    runner's `runs/` folder is its export (`export`, unique: `make eval-import` loads a kept file once).

    The developer's evaluation records: « Reset analysis » never touches them; `make demo-bake` keeps them.
    Linked to nothing: an eval reads frozen cases or the live data, it never writes René's tables."""

    __tablename__ = "eval_run"
    __table_args__ = (Index(None, "kind", "started_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))  # a kind of `app/evalruns/kinds.py`
    provider: Mapped[AssignedProvider | None] = mapped_column(choice(AssignedProvider, "provider"))
    model: Mapped[str | None] = mapped_column(String(100))  # None: no chat model (0 calls)
    prompts: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")  # « assess_impact v3 »
    params: Mapped[dict[str, Any]] = mapped_column(server_default="{}")  # repeat, limit…
    source: Mapped[EvalSource] = mapped_column(choice(EvalSource, "source"))
    status: Mapped[EvalStatus] = mapped_column(choice(EvalStatus, "status"), server_default="running")
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    revision: Mapped[str | None] = mapped_column(String(40))  # the code's git revision, when make knew it
    summary: Mapped[dict[str, Any]] = mapped_column(server_default="{}")
    results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")  # one per case (round)
    usage: Mapped[dict[str, Any]] = mapped_column(server_default="{}")  # calls, tokens, seconds
    error: Mapped[str | None] = mapped_column(Text)
    export: Mapped[str | None] = mapped_column(String(200), unique=True)  # « evals/…/runs/<file>.json »


class ActivityEvent(Base):
    """What happened, and who did it (René v2 P4, ADR-064): the feed René reads to know what changed since a
    conversation's last message (a digest written by code, no model call), and the trace of who did what.

    `id` is the sequence a thread remembers. `username` is the signed-in person the gate passes
    (production: `Remote-User`, `docs/PRODUCTION_NOTES.md`), `local` without a gate; a run's own events
    carry the person who launched it. `refs`: the typed keys concerned (« RUN-281 », « REQ-34 »); `data`:
    counts and details written by code (« 5 retours », before / after). Kept by « Reset analysis » (it is
    the trace, not derived data); `make demo-bake` keeps it."""

    __tablename__ = "activity_event"
    __table_args__ = (Index(None, "at"), Index(None, "username", "at"))

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    type: Mapped[ActivityType] = mapped_column(choice(ActivityType, "type"))
    actor: Mapped[ActivityActor] = mapped_column(choice(ActivityActor, "actor"))
    username: Mapped[str] = mapped_column(String(64), server_default="local")
    run_id: Mapped[int | None] = mapped_column(ForeignKey("run.id", ondelete="SET NULL"))
    thread_id: Mapped[str | None] = mapped_column(String(64))  # kept as text: the event outlives a thread
    refs: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    data: Mapped[dict[str, Any]] = mapped_column(server_default="{}")
