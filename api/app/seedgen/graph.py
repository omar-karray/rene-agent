"""The generator's LangGraph graph (`seedgen`): a development tool, not one of René's graphs.

    plan → context → [invent_companies] → draft → check ─┬→ write
                                             ↑            │
                                             └────────────┘ (once: the drafts that failed, with corrections)

- `plan` (code, `plan.py`): one slot per item, deterministic from the seed number.
- `context` (code): per slot, the wiki page and backlog of its module, the canon author's persona, the item a
  comment sits under; the canon accounts writing. Every piece admitted by the run's guard.
- `invent_companies` (model, only when a slot asks for a new company): names, fields, cities, `.test` domains,
  people; code checks they are new and builds the e-mail addresses.
- `draft` (model, one structured call per item, in parallel behind the client's gate): the text, its subject,
  the author when invented, the need in a sentence, the backlog item that covers it.
- `check` (code, `checks.py`): failures go back to `draft` once with the reasons; a second failure drops the
  item, and the batch says why.
- `write` (code, `batch.py`): `seed/generated/<batch>.yaml`, with the labels code derives from each slot.

Each node reports its progress (`Progress`) for the console's live view; the batch file is the record.
"""

import asyncio
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict, cast

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import TypeAdapter

from app.core.llm import LLMOutputError, Structured
from app.seed.scenario import FeedbackItem
from app.seedgen.batch import (
    Batch,
    Dropped,
    GenAccount,
    GenAuthor,
    GenContact,
    GenItem,
    Labels,
    Usage,
    account_id,
    item_id,
    list_batches,
    read_batch,
    write_batch,
)
from app.seedgen.canon import Canon
from app.seedgen.checks import TextIndex, check_draft, plain
from app.seedgen.guard import CanonGuard
from app.seedgen.plan import CompanySpec, GenerateSettings, Slot, plan_slots
from app.seedgen.writers import (
    COMPANIES_PROMPT,
    DRAFT_PROMPT,
    CompanyAnswer,
    Customer,
    DraftAnswer,
    SlotContext,
    StructuredLLM,
    canon_customer,
    companies_check,
    companies_messages,
    customers_of,
    draft_check,
    draft_messages,
    email_for,
    expected_outcome,
    people_of,
    slot_context,
)

MAX_ROUNDS = 2  # a draft, then one redraft of what failed

Node = Literal["plan", "context", "invent_companies", "draft", "check", "write"]
NODES: tuple[Node, ...] = ("plan", "context", "invent_companies", "draft", "check", "write")


class Progress(Protocol):
    def step(self, node: Node, done: int, total: int) -> None:
        """`node` has done `done` of `total` (a node starts at 0 and ends at total)."""
        ...


class NoProgress:
    def step(self, node: Node, done: int, total: int) -> None:
        return None


@dataclass(frozen=True)
class SeedgenContext:
    """What a run talks to: the cloud client (built with `guard` as its redactor), the canon, what already
    exists (compared locally, never sent), where to write."""

    llm: StructuredLLM
    canon: Canon
    guard: CanonGuard
    out_dir: Path
    batch_id: str
    tag: str
    created_at: datetime
    known_texts: TextIndex = field(default_factory=TextIndex)
    known_people: frozenset[str] = frozenset()
    taken_names: frozenset[str] = frozenset()  # company names, `plain` form
    invented: tuple[
        str, ...
    ] = ()  # the company names earlier batches invented, as written (the prompt lists them)
    taken_domains: frozenset[str] = frozenset()
    progress: Progress = field(default_factory=NoProgress)
    started: float = field(default_factory=time.perf_counter)


class SeedgenState(TypedDict, total=False):
    settings: dict[str, Any]
    slots: list[dict[str, Any]]  # Slot
    companies: list[dict[str, Any]]  # CompanySpec
    contexts: dict[str, dict[str, Any]]  # slot index → SlotContext
    customers: dict[str, dict[str, Any]]  # account id or NEW-n → Customer
    authors: dict[str, dict[str, Any]]  # slot index → GenContact who signs; absent: invented in the draft
    drafts: dict[str, dict[str, Any]]  # this round's answers, slot index → DraftAnswer
    corrections: dict[str, list[str]]  # slot index → why its draft failed (redrafted once)
    passed: dict[str, dict[str, Any]]  # slot index → {"answer", "warnings", "redrafted"}
    dropped: list[dict[str, Any]]  # Dropped
    rounds: int
    calls: list[dict[str, Any]]  # per model call: node, input_tokens, output_tokens
    path: str


Context = Runtime[SeedgenContext]


def _slots(state: SeedgenState) -> list[Slot]:
    return [Slot.model_validate(s) for s in state["slots"]]


def _call(node: Node, result: Structured[Any]) -> dict[str, Any]:
    return {"node": node, "input_tokens": result.input_tokens, "output_tokens": result.output_tokens}


def _dropped(slot: Slot, tag: str, reasons: Iterable[str]) -> dict[str, Any]:
    entry = Dropped(id=item_id(tag, slot.index), channel=slot.channel, kind=slot.kind, reasons=list(reasons))
    return entry.model_dump(mode="json")


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def plan(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    ctx.progress.step("plan", 0, 1)
    planned = plan_slots(GenerateSettings.model_validate(state["settings"]), ctx.canon)
    ctx.progress.step("plan", 1, 1)
    return {
        "slots": [s.model_dump(mode="json") for s in planned.slots],
        "companies": [c.model_dump(mode="json") for c in planned.companies],
        "rounds": 0,
        "passed": {},
        "corrections": {},
        "dropped": [],
        "calls": [],
    }


async def context(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    slots = _slots(state)
    ctx.progress.step("context", 0, len(slots))
    contexts = {str(s.index): slot_context(ctx.guard, ctx.canon, s).model_dump(mode="json") for s in slots}
    customers = {
        a: canon_customer(ctx.canon, a).model_dump(mode="json")
        for a in sorted({s.account_id for s in slots if s.account_id})
    }
    authors = {str(s.index): signer.model_dump() for s in slots if (signer := slot_author(s)) is not None}
    ctx.progress.step("context", len(slots), len(slots))
    return {"contexts": contexts, "customers": customers, "authors": authors}


def slot_author(slot: Slot) -> GenContact | None:
    """Who signs the slot's item when code imposes a canon contact; None: the model invents them (in the
    draft) or the slot's new company names them (`invent_companies`)."""
    if slot.author is None:
        return None
    return GenContact(name=slot.author.name, role=slot.author.role, email=slot.author.email)


def needs_companies(state: SeedgenState) -> Literal["invent_companies", "draft"]:
    return "invent_companies" if state.get("companies") else "draft"


async def invent_companies(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    specs = [CompanySpec.model_validate(c) for c in state["companies"]]
    slots = _slots(state)
    ctx.progress.step("invent_companies", 0, len(specs))
    try:
        result = await ctx.llm.structured(
            CompanyAnswer,
            companies_messages(ctx.guard, ctx.canon, specs, _instruction(state), ctx.invented),
            check=companies_check(specs, ctx.taken_names, ctx.taken_domains),
        )
    except LLMOutputError as e:  # no company, no item from one: the others still get written
        reason = f"invent_companies: {e}"[:300]
        dropped = [_dropped(s, ctx.tag, [reason]) for s in slots if s.company]
        ctx.progress.step("invent_companies", len(specs), len(specs))
        return {"dropped": state["dropped"] + dropped, "companies": []}
    customers = customers_of(result.value, specs, ctx.guard)
    authors = dict(state["authors"])
    turn = dict.fromkeys(customers, 0)
    for slot in (s for s in slots if s.company):  # each company's people sign its items in turn
        customer = customers[cast(str, slot.company)]
        authors[str(slot.index)] = customer.contacts[turn[customer.key] % len(customer.contacts)].model_dump()
        turn[customer.key] += 1
    ctx.progress.step("invent_companies", len(specs), len(specs))
    return {
        "customers": state["customers"] | {k: c.model_dump(mode="json") for k, c in customers.items()},
        "authors": authors,
        "calls": [*state["calls"], _call("invent_companies", result)],
    }


def _instruction(state: SeedgenState) -> str | None:
    return GenerateSettings.model_validate(state["settings"]).instruction


def _customer(state: SeedgenState, slot: Slot) -> Customer:
    return Customer.model_validate(state["customers"][slot.account_id or cast(str, slot.company)])


async def draft(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    gone = {d["id"] for d in state["dropped"]}
    corrections = state["corrections"]
    first = state["rounds"] == 0
    instruction = _instruction(state)
    todo = [
        s
        for s in _slots(state)
        if item_id(ctx.tag, s.index) not in gone and (first or str(s.index) in corrections)
    ]
    done = 0
    ctx.progress.step("draft", 0, len(todo))

    async def one(slot: Slot) -> tuple[Slot, Structured[DraftAnswer] | LLMOutputError]:
        nonlocal done
        key = str(slot.index)
        author = state["authors"].get(key)
        slot_ctx = SlotContext.model_validate(state["contexts"][key])
        messages = draft_messages(
            ctx.guard,
            ctx.canon,
            slot,
            slot_ctx,
            _customer(state, slot),
            None if author is None else GenContact.model_validate(author),
            corrections.get(key, ()),
            instruction,
        )
        try:
            result: Structured[DraftAnswer] | LLMOutputError = await ctx.llm.structured(
                DraftAnswer, messages, check=draft_check(slot, slot_ctx, invents_author=author is None)
            )
        except LLMOutputError as e:
            result = e
        done += 1
        ctx.progress.step("draft", done, len(todo))
        return slot, result

    outcomes = await asyncio.gather(*(one(s) for s in todo))
    drafts: dict[str, dict[str, Any]] = {}
    calls = list(state["calls"])
    dropped = list(state["dropped"])
    for slot, outcome in outcomes:
        if isinstance(outcome, LLMOutputError):
            dropped.append(_dropped(slot, ctx.tag, [f"draft: {outcome}"[:300]]))
            continue
        drafts[str(slot.index)] = outcome.value.model_dump(mode="json")
        calls.append(_call("draft", outcome))
    return {"drafts": drafts, "rounds": state["rounds"] + 1, "calls": calls, "dropped": dropped}


async def check(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    slots = {str(s.index): s for s in _slots(state)}
    drafts = state["drafts"]
    last_round = state["rounds"] >= MAX_ROUNDS
    passed = dict(state["passed"])
    dropped = list(state["dropped"])
    corrections: dict[str, list[str]] = {}
    ctx.progress.step("check", 0, len(drafts))
    for n, (key, raw) in enumerate(sorted(drafts.items(), key=lambda kv: int(kv[0])), start=1):
        slot, answer = slots[key], DraftAnswer.model_validate(raw)
        verdict = check_draft(
            slot,
            subject=answer.subject,
            body=answer.body,
            author_name=answer.author_name,
            known_texts=ctx.known_texts,
            known_people=ctx.known_people,
        )
        if verdict.ok:
            ctx.known_texts.add(answer.body)  # a later draft of this batch may not repeat it
            passed[key] = {"answer": raw, "warnings": verdict.warnings, "redrafted": state["rounds"] > 1}
        elif last_round:
            dropped.append(_dropped(slot, ctx.tag, verdict.failures))
        else:
            corrections[key] = verdict.failures
        ctx.progress.step("check", n, len(drafts))
    return {"passed": passed, "dropped": dropped, "corrections": corrections, "drafts": {}}


def after_check(state: SeedgenState) -> Literal["draft", "write"]:
    return "draft" if state["corrections"] else "write"


def _usage(calls: list[dict[str, Any]]) -> Usage:
    ins = [c["input_tokens"] for c in calls]
    outs = [c["output_tokens"] for c in calls]
    return Usage(
        calls=len(calls),
        input_tokens=None if None in ins else sum(ins),
        output_tokens=None if None in outs else sum(outs),
    )


async def write(state: SeedgenState, runtime: Context) -> SeedgenState:
    ctx = runtime.context
    ctx.progress.step("write", 0, 1)
    canon, tag = ctx.canon, ctx.tag
    slots = {str(s.index): s for s in _slots(state)}
    customers = {k: Customer.model_validate(c) for k, c in state["customers"].items()}
    refs = sorted({cast(str, slots[k].company) for k in state["passed"] if slots[k].company})
    account_ids = {ref: account_id(tag, int(ref.removeprefix("NEW-"))) for ref in refs}
    specs = {c["ref"]: CompanySpec.model_validate(c) for c in state["companies"]}

    items: list[GenItem] = []
    for key in sorted(state["passed"], key=int):
        slot, entry = slots[key], state["passed"][key]
        answer = DraftAnswer.model_validate(entry["answer"])
        customer = _customer(state, slot)
        fixed = state["authors"].get(key)
        if fixed is not None:
            signer = GenContact.model_validate(fixed)
            persona = slot.author.persona if slot.author else None
            author = GenAuthor(
                name=signer.name, email=signer.email, role=signer.role, persona=persona, new=customer.new
            )
        else:
            email = email_for(answer.author_name, customer.domain)
            author = GenAuthor(name=answer.author_name, email=email, role=answer.author_role, new=True)
        account = account_ids[customer.key] if customer.new else customer.key
        match = answer.backlog_match or None
        iid = item_id(tag, slot.index)
        items.append(
            GenItem(
                id=iid,
                channel=slot.channel,
                account_id=account,
                account_name=customer.name,
                new_account=customer.new,
                author=author,
                subject=answer.subject if slot.channel in ("email", "intake") else None,
                body=answer.body,
                comment_on=slot.comment_on,
                comment_on_title=canon.backlog_item(slot.comment_on).title if slot.comment_on else None,
                days_ago=slot.days_ago,
                time=slot.time,
                words=slot.words,
                labels=Labels(
                    id=iid,
                    channel=slot.channel,
                    account_id=account,
                    segment=customer.segment,
                    author_email=author.email,
                    days_ago=slot.days_ago,
                    kind=slot.kind,
                    expected_outcome=expected_outcome(slot, match),
                    backlog_match=match,
                    flags=["suspicious_instruction"] if slot.injection else [],
                    sentiment=slot.sentiment,
                    urgency=slot.urgency,
                    module=slot.module,
                    need=answer.need,
                ),
                warnings=entry["warnings"],
                redrafted=entry["redrafted"],
            )
        )

    accounts = []
    for ref in refs:
        customer, spec = customers[ref], specs[ref]
        price = canon.world.plan(spec.plan).price_per_seat_eur
        mrr = spec.contract_mrr_eur if spec.contract_mrr_eur is not None else spec.seats * (price or 0)
        accounts.append(
            GenAccount(
                id=account_ids[ref],
                ref=ref,
                name=customer.name,
                domain=customer.domain,
                industry=customer.industry,
                city=customer.city,
                plan=spec.plan,
                seats=spec.seats,
                segment=spec.segment,
                mrr=mrr,
                contract_mrr_eur=spec.contract_mrr_eur,
                contacts=list(customer.contacts),
            )
        )

    prompts = {DRAFT_PROMPT.name: DRAFT_PROMPT.version}
    if any(c["node"] == "invent_companies" for c in state["calls"]):
        prompts = {COMPANIES_PROMPT.name: COMPANIES_PROMPT.version} | prompts
    batch = Batch(
        batch=ctx.batch_id,
        tag=tag,
        created_at=ctx.created_at,
        settings=GenerateSettings.model_validate(state["settings"]),
        provider=ctx.llm.config.name,
        model=ctx.llm.config.model,
        prompts=prompts,
        usage=_usage(state["calls"]),
        seconds=round(time.perf_counter() - ctx.started, 1),
        accounts=accounts,
        items=items,
        dropped=[Dropped.model_validate(d) for d in sorted(state["dropped"], key=lambda d: d["id"])],
    )
    path = write_batch(ctx.out_dir, batch)
    ctx.progress.step("write", 1, 1)
    return {"path": str(path)}


# ── The graph ───────────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[SeedgenState, SeedgenContext, SeedgenState, SeedgenState]:
    graph = StateGraph(SeedgenState, context_schema=SeedgenContext)
    graph.add_node("plan", plan)
    graph.add_node("context", context)
    graph.add_node("invent_companies", invent_companies)
    graph.add_node("draft", draft)
    graph.add_node("check", check)
    graph.add_node("write", write)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "context")
    graph.add_conditional_edges("context", needs_companies, ["invent_companies", "draft"])
    graph.add_edge("invent_companies", "draft")
    graph.add_edge("draft", "check")
    graph.add_conditional_edges("check", after_check, ["draft", "write"])
    graph.add_edge("write", END)
    return graph


GRAPH = build_graph().compile(name="seedgen")


# ── Running ─────────────────────────────────────────────────────────────────────────────────────────

_FEEDBACK = TypeAdapter(list[FeedbackItem])


def frozen_texts(repo_dir: Path) -> list[str]:
    """The frozen dataset's texts, for the duplicate check only (local; never in a prompt)."""
    path = repo_dir / "seed" / "data" / "feedback.json"
    if not path.is_file():
        return []
    return [i.body for i in _FEEDBACK.validate_json(path.read_bytes())]


def prepare(
    *,
    llm_for: Callable[[CanonGuard], StructuredLLM],
    canon: Canon,
    repo_dir: Path,
    out_dir: Path,
    batch_id: str,
    tag: str,
    created_at: datetime,
    progress: Progress | None = None,
) -> SeedgenContext:
    """A run's context: a fresh guard on the canon corpus, the cloud client built with it as its redactor
    (`llm_for`), and what exists already (canon, frozen dataset, earlier batches) for the uniqueness and
    duplicate checks."""
    earlier = list_batches(out_dir) if out_dir.is_dir() else []
    texts = frozen_texts(repo_dir) + [i.body for b in earlier for i in b.items]
    people = [i.author.name for b in earlier for i in b.items] + [
        c.name for b in earlier for a in b.accounts for c in a.contacts
    ]
    invented = list(dict.fromkeys(a.name for b in earlier for a in b.accounts))
    names = [a.name for a in canon.world.accounts] + invented
    domains = [a.domain for a in canon.world.accounts] + [a.domain for b in earlier for a in b.accounts]
    guard = CanonGuard(canon.corpus)
    return SeedgenContext(
        llm=llm_for(guard),
        canon=canon,
        guard=guard,
        out_dir=out_dir,
        batch_id=batch_id,
        tag=tag,
        created_at=created_at,
        known_texts=TextIndex(texts),
        known_people=people_of(canon, people),
        taken_names=frozenset(plain(n) for n in names),
        invented=tuple(guard.invented(n) for n in invented),
        taken_domains=frozenset(d.lower() for d in domains),
        progress=progress or NoProgress(),
    )


async def generate(settings: GenerateSettings, ctx: SeedgenContext) -> Batch:
    """Runs the graph; the batch is written to `ctx.out_dir` and returned."""
    await GRAPH.ainvoke({"settings": settings.model_dump(mode="json")}, context=ctx)
    return read_batch(ctx.out_dir, ctx.batch_id)
