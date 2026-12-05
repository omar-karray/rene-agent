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
    """One model call made by a graph run, as sent and as answered (TC.4, `app/graphs/calls.py`).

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


class Theme(Base):
    """A cluster of feedback with a stable identity (ADR-022): the row id outlives every re-analysis."""

    __tablename__ = "theme"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text)
    user_problem: Mapped[str] = mapped_column(Text)
    centroid: Mapped[Embedding] = mapped_column(Vector(EMBEDDING_DIM))
    first_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))
    last_run_id: Mapped[int] = mapped_column(ForeignKey("run.id"))


# A pure link (no columns of its own): a theme's members, and the evidence behind its counts and trends.
feedback_theme = Table(
    "feedback_theme",
    Base.metadata,
    Column("feedback_id", ForeignKey("feedback.id", ondelete="CASCADE"), primary_key=True),
    Column("theme_id", ForeignKey("theme.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class CustomerRequest(Base):
    """A customer request (« Demande »), as PM tools call it (ADR-051): a need extracted from feedback (T4.4,
    ADR-037), of kind `feature` or `bug`, matched to the Plane backlog or new. The class is not `Request`, a
    name FastAPI's `Request` already takes in the modules that would import both.

    At most one per theme and kind (`(theme_id, kind)` unique, TU.8: a theme's feature asks and its bug
    reports make two requests; a re-run never duplicates either), or one per group of residual needs
    (`theme_id` NULL). `backlog_match` keeps the backlog check as `graphs/request_match.BacklogMatch` writes
    it (shortlist with similarities, verdict, reason); NULL until Plane could be read."""

    __tablename__ = "request"
    __table_args__ = (UniqueConstraint("theme_id", "kind"),)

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


class Evidence(Base):
    """Why a request exists: one row per supporting feedback, with the quote shown to the PO."""

    __tablename__ = "evidence"

    request_id: Mapped[int] = mapped_column(ForeignKey("request.id", ondelete="CASCADE"), primary_key=True)
    # One feedback, one request (migration 0008): Reach counts a request's accounts, never one item twice.
    feedback_id: Mapped[int] = mapped_column(
        ForeignKey("feedback.id"), primary_key=True, index=True, unique=True
    )
    quote: Mapped[str] = mapped_column(Text)


class Score(Base):
    """One scoring of a request in one framework. Factors are computed by code (`domain/scoring.py`);
    the LLM only supplies Impact, the effort size, the MoSCoW ceiling and the rationale. An agent row belongs
    to a prioritize run (`run_id`) and keeps the model's judgment in `details`, so code can re-rank without
    the model (T5.3, `graphs/prioritize_ranking.py`). A PO override is a new row with `source=po` holding the
    full override state in `details`; the agent's rows stay visible."""

    __tablename__ = "score"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("request.id", ondelete="CASCADE"), index=True)
    framework: Mapped[Framework] = mapped_column(choice(Framework, "framework"))
    # Units and formulas are those of app/domain/scoring.py, which computes every factor.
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


class ChatThread(Base):
    """One conversation with the assistant, as the history lists it (0010): a projection, by code, of what its
    LangGraph checkpoint holds (`app/assistant_threads.py`), written at the start and the end of each turn.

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
