"""`make pii-check` and the console's « Privacy » check (TT.1, ADR-058): the proof that nothing personal
reached the cloud model, read from what it actually received.

Every call of the call log (`llm_call`, TC.4) made on Mistral (its run's provider, or the configured Mistral
model's name on the call) is scanned, instructions, messages, tool results and the model's answer, with the
redaction's own detectors on today's lexicon (`core/pii_sources`: our files and database): any name of our
people or customer organisations, any e-mail address, phone number or URL is a finding. The check passes with
0 findings; each finding is reported with its run, call and step, so the leak can be traced to its prompt.

Scope, stated plainly: the calls the graphs log (analysis, prioritize, stories, assistant). The question-set
writer runs outside any graph run and logs no call: its masking is proven by the offline tests
(`tests/bench/targets/rene/test_questiongen.py`), like every call shape
(`tests/core/test_llm_masking.py`). The
feedback generator is not scanned: it sends only the fictional canon on purpose, behind its own guard
(ADR-050), and logs no call. A name absent from our data is not in the lexicon, so this check cannot see it
either (ADR-058).

Read-only: one SELECT, nothing written, nothing sent anywhere.
"""

import asyncio
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.checks import CheckLine, render, timed
from app.core.llm import ProviderConfig
from app.core.redaction import KINDS, PLACEHOLDER, Kind, Lexicon
from app.db.models import LlmCall, LlmSystemPrompt, Run

SHOWN = 5  # findings listed per line; the count says how many there are
LABELS: dict[Kind, str] = {
    "PERSONNE": "people's names",
    "ORGANISATION": "customer organisations",
    "EMAIL": "e-mail addresses",
    "TELEPHONE": "phone numbers",
    "URL": "URLs",
}


@dataclass(frozen=True)
class LoggedCall:
    """One logged call, as the cloud model received and answered it."""

    run_id: int
    seq: int
    node: str
    texts: tuple[str, ...]  # instructions, each message, the answer


@dataclass(frozen=True)
class Finding:
    run_id: int
    seq: int
    node: str
    kind: Kind
    text: str

    def where(self) -> str:
        return f"run {self.run_id} call {self.seq} ({self.node}): « {self.text[:40]} »"


def scan(calls: Sequence[LoggedCall], lexicon: Lexicon) -> tuple[list[Finding], int]:
    """Every value of the lexicon or the patterns left in the calls, and the placeholders seen (a sign the
    masking ran)."""
    findings: list[Finding] = []
    placeholders = 0
    for call in calls:
        for text in call.texts:
            placeholders += len(PLACEHOLDER.findall(text))
            findings += [
                Finding(call.run_id, call.seq, call.node, f.kind, f.text) for f in lexicon.find(text)
            ]
    return findings, placeholders


def report(calls: Sequence[LoggedCall], findings: Iterable[Finding], placeholders: int) -> list[CheckLine]:
    """One line for the scope, one per kind of value: ok when none was found."""
    if not calls:
        return [CheckLine("Mistral calls", True, "no Mistral call in the call log yet: nothing to check")]
    runs = len({c.run_id for c in calls})
    lines = [
        CheckLine(
            "Mistral calls", True, f"{len(calls)} calls in {runs} runs scanned, {placeholders} placeholders"
        )
    ]
    by_kind: dict[Kind, list[Finding]] = {k: [] for k in KINDS}
    for f in findings:
        by_kind[f.kind].append(f)
    for kind in KINDS:
        found = by_kind[kind]
        if not found:
            lines.append(CheckLine(LABELS[kind], True, "0 found"))
            continue
        top = Counter(f.where() for f in found).most_common(SHOWN)
        listed = "; ".join(w for w, _ in top)
        lines.append(CheckLine(LABELS[kind], False, f"{len(found)} found: {listed}"))
    return lines


async def logged_cloud_calls(sessions: async_sessionmaker[AsyncSession], model: str) -> list[LoggedCall]:
    """The calls whose run used Mistral, or that name the Mistral model (a run switched mid-way)."""
    query = (
        select(
            LlmCall.run_id,
            LlmCall.seq,
            LlmCall.node,
            LlmSystemPrompt.text,
            LlmCall.messages,
            LlmCall.response,
        )
        .join(Run, Run.id == LlmCall.run_id)
        .outerjoin(LlmSystemPrompt, LlmSystemPrompt.sha == LlmCall.system_sha)
        .where(or_(Run.provider == "mistral", LlmCall.model == model))
        .order_by(LlmCall.run_id, LlmCall.seq)
    )
    async with sessions() as session:
        rows = (await session.execute(query)).all()
    return [
        LoggedCall(
            run_id,
            seq,
            node,
            (system or "", *(str(m.get("content", "")) for m in messages or []), response or ""),
        )
        for run_id, seq, node, system, messages, response in rows
    ]


async def pii_check() -> list[CheckLine]:
    """The live check: today's lexicon over every Mistral call logged."""
    from app.core.pii_sources import live_pseudonymizer
    from app.db.session import get_sessionmaker

    lexicon: Lexicon | None = None
    calls: list[LoggedCall] = []

    async def load() -> str:
        nonlocal lexicon, calls
        lexicon = await live_pseudonymizer().lexicon()
        calls = await logged_cloud_calls(get_sessionmaker(), ProviderConfig.from_env("mistral").model)
        names = lexicon.names
        return f"{len(names.people)} people, {len(names.organisations)} organisations (files and database)"

    first = await timed("lexicon", load)
    if not first.ok or lexicon is None:
        return [first]
    findings, placeholders = scan(calls, lexicon)
    return [first, *report(calls, findings, placeholders)]


if __name__ == "__main__":
    sys.exit(render(asyncio.run(pii_check())))
