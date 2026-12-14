"""The generator's graph end to end (TC.7), a fake chat model behind a real cloud client and the real guard.

Offline: `FictionModel` answers from the rendered prompts; the batch is written to a temporary folder.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.core.instruction import EMAIL
from app.seed.scenario import default_seed_dir
from app.seedgen.batch import Batch, list_batches, read_batch
from app.seedgen.canon import Canon
from app.seedgen.graph import GRAPH, frozen_texts, generate, prepare
from app.seedgen.plan import GenerateSettings, plan_slots
from tests.seedgen.support.fakes import FictionModel, fiction_client

pytestmark = pytest.mark.anyio
REPO = default_seed_dir().parent
AT = datetime(2026, 12, 5, 10, 15, tzinfo=UTC)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def canon() -> Canon:
    return Canon.load(REPO)


class Steps:
    def __init__(self) -> None:
        self.seen: list[tuple[str, int, int]] = []

    def step(self, node: str, done: int, total: int) -> None:
        self.seen.append((node, done, total))


async def _run(
    canon: Canon, out: Path, settings: GenerateSettings, model: FictionModel, steps: Steps | None = None
) -> Batch:
    context = prepare(
        llm_for=fiction_client(model),
        canon=canon,
        repo_dir=REPO,
        out_dir=out,
        batch_id="gen-20261205-101500-AB12",
        tag="AB12",
        created_at=AT,
        progress=steps,
    )
    return await generate(settings, context)


def test_the_graph_has_the_specified_nodes() -> None:
    drawable = GRAPH.get_graph()
    assert [n for n in drawable.nodes if not n.startswith("__")] == [
        "plan",
        "context",
        "invent_companies",
        "draft",
        "check",
        "write",
    ]
    edges = {(e.source, e.target, e.conditional) for e in drawable.edges}
    assert {
        ("check", "draft", True),
        ("check", "write", True),
        ("context", "invent_companies", True),
    } <= edges


async def test_a_batch_is_written_with_labels_derived_by_code(canon: Canon, tmp_path: Path) -> None:
    settings = GenerateSettings(count=8, seed=5, injections=2, new_company_share=0.5)
    model, steps = FictionModel(), Steps()
    batch = await _run(canon, tmp_path, settings, model, steps)
    slots = {f"GEN-AB12-{s.index:02d}": s for s in plan_slots(settings, canon).slots}

    assert [b.batch for b in list_batches(tmp_path)] == [batch.batch]
    assert len(batch.items) == 8 and batch.dropped == []
    assert batch.prompts == {"seedgen_companies": "4", "seedgen_draft": "5"}
    assert batch.usage.calls == 9 and batch.usage.input_tokens == 9000  # 1 companies + 8 drafts, as reported
    assert (batch.provider, batch.model) == ("mistral", "mistral-medium-2604")
    for item in batch.items:
        slot = slots[item.id]
        labels = item.labels
        assert (labels.kind, labels.channel, labels.module) == (slot.kind, slot.channel, slot.module)
        assert (labels.sentiment, labels.urgency, labels.days_ago) == (
            slot.sentiment,
            slot.urgency,
            slot.days_ago,
        )
        assert labels.flags == (["suspicious_instruction"] if slot.injection else [])
        if slot.injection:
            assert labels.expected_outcome == "injection"
        elif slot.kind == "bug":
            assert labels.expected_outcome == "bug_triage"
        assert item.author.email.endswith(".test") and labels.author_email == item.author.email
        assert (item.subject is not None) == (item.channel in ("email", "intake"))
    new = [i for i in batch.items if i.new_account]
    assert len(new) == 4 and {a.id for a in batch.accounts} == {i.account_id for i in new}
    for account in batch.accounts:
        assert re.fullmatch(r"GACC-AB12-\d", account.id) and account.domain.endswith(".test")
        price = canon.world.plan(account.plan).price_per_seat_eur or 0
        assert account.mrr == (account.contract_mrr_eur or account.seats * price)  # computed by code
    assert ("write", 1, 1) in steps.seen and steps.seen[0] == ("plan", 0, 1)


async def test_only_canon_left_the_machine(canon: Canon, tmp_path: Path) -> None:
    model = FictionModel()
    await _run(canon, tmp_path, GenerateSettings(count=6, seed=9, new_company_share=0.5), model)
    dataset = frozen_texts(REPO)
    for messages in model.sent:
        for message in messages:
            text = str(message.content)
            assert not EMAIL.search(text)
            assert not any(t[:80] in text for t in dataset)  # no frozen feedback text, ever


async def test_a_failed_draft_is_redrafted_once_with_the_reasons(canon: Canon, tmp_path: Path) -> None:
    model = FictionModel(english={2})
    batch = await _run(canon, tmp_path, GenerateSettings(count=4, seed=2, new_company_share=0.0), model)

    assert len(batch.items) == 4 and batch.dropped == []
    assert sum(i.redrafted for i in batch.items) == 1
    corrections = [m for call in model.sent for m in call if "refusé par les vérifications" in str(m.content)]
    assert len(corrections) == 1 and "français" in str(corrections[0].content)
    assert batch.usage.calls == 5


async def test_a_draft_that_fails_twice_is_dropped_and_reported(canon: Canon, tmp_path: Path) -> None:
    model = FictionModel(english={1, 4})  # the first item's draft and its redraft (calls 1..3 are the round)
    batch = await _run(canon, tmp_path, GenerateSettings(count=3, seed=2, new_company_share=0.0), model)

    assert len(batch.items) == 2
    [dropped] = batch.dropped
    assert dropped.id == "GEN-AB12-01" and any("français" in r for r in dropped.reasons)


async def test_a_new_batch_never_repeats_an_earlier_one(canon: Canon, tmp_path: Path) -> None:
    """Earlier batches are compared locally: their company names and texts count as taken."""
    first = await _run(
        canon, tmp_path, GenerateSettings(count=2, seed=1, new_company_share=1.0), FictionModel()
    )
    context = prepare(
        llm_for=fiction_client(FictionModel()),
        canon=canon,
        repo_dir=REPO,
        out_dir=tmp_path,
        batch_id="gen-20261205-111500-CD34",
        tag="CD34",
        created_at=AT,
    )
    assert "brumelis 1" in context.taken_names and "brumelis1.test" in context.taken_domains
    assert all(context.known_texts.closest(i.body) == 1.0 for i in first.items)


async def test_the_po_s_instruction_reaches_every_call_delimited_and_the_batch_records_it(
    canon: Canon, tmp_path: Path
) -> None:
    instruction = "des retours qui mélangent plusieurs demandes dans un même message"
    settings = GenerateSettings(count=4, seed=7, new_company_share=0.5, instruction=instruction)
    model = FictionModel()
    batch = await _run(canon, tmp_path, settings, model)

    assert len(model.sent) == 5  # the companies call, then one draft per item
    for system, user in model.sent:
        assert instruction not in str(system.content)  # never among the instructions: data for the model
        assert f"<consigne_po>\n{instruction}\n</consigne_po>" in str(user.content)
    assert batch.settings.instruction == instruction  # the batch says how it was made
    assert read_batch(tmp_path, batch.batch).settings.instruction == instruction


async def test_without_an_instruction_the_block_says_none(canon: Canon, tmp_path: Path) -> None:
    model = FictionModel()
    batch = await _run(canon, tmp_path, GenerateSettings(count=2, seed=1, new_company_share=0.0), model)
    assert all("<consigne_po>\naucune\n</consigne_po>" in str(user.content) for _, user in model.sent)
    assert batch.settings.instruction is None


async def test_a_name_an_earlier_batch_took_is_listed_then_renamed_by_code(
    canon: Canon, tmp_path: Path
) -> None:
    """René logic 2 (the owner's generator): « Vandoris Logistique existe déjà », twice, and the items were
    refused. The companies prompt now lists the names earlier batches took; a retry that still clashes is
    renamed by code (the company's city after its name), never dropped."""
    settings = GenerateSettings(count=4, seed=5, new_company_share=0.5)
    first = await _run(canon, tmp_path, settings, FictionModel())
    taken = {a.name for a in first.accounts}
    assert taken and first.dropped == []

    model = FictionModel()  # it answers the same names again, the retry too
    context = prepare(
        llm_for=fiction_client(model),
        canon=canon,
        repo_dir=REPO,
        out_dir=tmp_path,
        batch_id="gen-20261205-111500-CD34",
        tag="CD34",
        created_at=AT,
    )
    second = await generate(settings, context)

    prompt = str(model.sent[0][0].content)
    listed = prompt.split("<noms_pris>\n")[1].split("</noms_pris>")[0]
    assert all(name in listed for name in taken)
    assert second.dropped == [] and len(second.accounts) == len(first.accounts)
    for account in second.accounts:
        assert account.name not in taken and account.name.endswith(" Tours")
        assert account.domain.endswith(".test")
    assert not {a.domain for a in second.accounts} & {a.domain for a in first.accounts}
