"""What « Générer » shows before any model call (ADR-109, owner's report R4): the drawn settings, the planned
item, and the prompt exactly as the run sends it; the models offered and the client each one gets.

The preview's guarantee is checked against a real run: the generator's graph on the fake chat model behind the
router's own client (`client_factory` → `LLMRouter.gated_client` → `LLMClient`), whose model records every
message it received after the client's redaction. Offline: no model server, no network.
"""

import asyncio
import random
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel

from app.console.catalog import RENE_NEEDS
from app.core.llm import CloudRedactionRequired, LLMRouter
from app.kit.llm.catalog import Catalog, ModelEntry, StepResult, Verification
from app.kit.llm.needs import declare
from app.seedgen import guard as guard_module
from app.seedgen.canon import Canon
from app.seedgen.graph import generate, prepare
from app.seedgen.guard import CanonGuard
from app.seedgen.plan import PlanError
from app.seedgen.sample_models import GeneratorModel, client_factory, default_model, offered_models, pick
from app.seedgen.sample_preview import (
    INJECTION_CHANCE,
    SampleSettings,
    draw_settings,
    preview,
    to_generate,
)
from tests.seedgen.support.fakes import FictionModel
from tests.simulator.support.plane import REPO

ENV = {
    "LLM_PROVIDER": "local",
    "LOCAL_LLM_URL": "http://model-server.test:1234/v1",
    "LOCAL_LLM_MODEL": "lumen-4-26b",
    "MISTRAL_API_KEY": "test-key",
    "MISTRAL_MODELS": "mistral-medium-2604,mistral-small-2603",
}
CLOUD = GeneratorModel(provider="mistral", label="Mistral", model="mistral-medium-2604", self_hosted=False)
LOCAL = GeneratorModel(provider="local", label="Serveur local", model="lumen-4-26b", self_hosted=True)
CREATED = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def canon() -> Canon:
    return Canon.load(REPO)


def router(model: FictionModel) -> LLMRouter:
    """The process's router shape on the fake model for both providers: the generator's client is its."""
    scripted = cast(BaseChatModel, model)
    return LLMRouter(ENV, models={"mistral": scripted, "local": scripted})


def settings(**fields: object) -> SampleSettings:
    base: dict[str, object] = {"channel": "email", "kind": "feature_request", "seed": 4242}
    return SampleSettings.model_validate(base | fields)


def run(canon: Canon, chosen: GeneratorModel, sample: SampleSettings, tmp_path: Path) -> FictionModel:
    """A real generation of `sample` on `chosen` (the fake model): what it received, call by call."""
    model = FictionModel()
    ctx = prepare(
        llm_for=client_factory(router(model), chosen),
        canon=canon,
        repo_dir=REPO,
        out_dir=tmp_path,
        batch_id="gen-20261212-150000-AB12",
        tag="AB12",
        created_at=CREATED,
    )
    asyncio.run(generate(to_generate(sample), ctx))
    return model


# ── The preview is what is sent ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("chosen", [CLOUD, LOCAL], ids=["cloud", "self-hosted"])
@pytest.mark.parametrize(
    "sample",
    [
        settings(),
        settings(channel="comment", kind="ux", injection=True, instruction="un client pressé"),
        settings(channel="intake", kind="bug", module="gantt"),
    ],
    ids=["email", "comment-injected", "intake-module"],
)
def test_the_preview_is_exactly_what_the_run_sends_first(
    canon: Canon, chosen: GeneratorModel, sample: SampleSettings, tmp_path: Path
) -> None:
    shown = preview(sample, canon, client_factory(router(FictionModel()), chosen))
    sent = run(canon, chosen, sample, tmp_path).sent[0]

    [call] = shown.calls
    assert (call.step, call.prompt, call.version) == ("draft", "seedgen_draft", "5")
    assert [(m.role, m.text) for m in call.messages] == [
        ("system" if i == 0 else "user", str(m.content)) for i, m in enumerate(sent)
    ]
    assert (shown.provider, shown.model, shown.masked) == (
        chosen.provider,
        chosen.model,
        not chosen.self_hosted,
    )
    assert f"- Canal : `{sample.channel}`" in call.messages[0].text
    assert shown.item.injection is sample.injection and shown.item.channel == sample.channel
    if sample.instruction:
        assert sample.instruction in call.messages[1].text


def test_a_new_company_shows_its_first_call_and_says_the_draft_follows_its_answer(
    canon: Canon, tmp_path: Path
) -> None:
    sample = settings(new_company=True)
    shown = preview(sample, canon, client_factory(router(FictionModel()), CLOUD))
    sent = run(canon, CLOUD, sample, tmp_path).sent

    first, draft = shown.calls
    assert (first.step, first.prompt, draft.step, draft.messages) == (
        "invent_companies",
        "seedgen_companies",
        "draft",
        [],
    )
    assert [m.text for m in first.messages] == [str(m.content) for m in sent[0]]
    assert shown.item.company is None and shown.item.author is None  # the model names them


def test_a_cloud_model_gets_the_canon_guard_and_a_self_hosted_one_does_not(
    canon: Canon, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(guard_module, "scrub", lambda text: "[guard] " + text)  # seen wherever it applies
    sample = settings()
    cloud = preview(sample, canon, client_factory(router(FictionModel()), CLOUD)).calls[0].messages
    local = preview(sample, canon, client_factory(router(FictionModel()), LOCAL)).calls[0].messages

    assert all(m.text.startswith("[guard] ") for m in cloud)
    assert not any(m.text.startswith("[guard] ") for m in local)
    assert [m.text.removeprefix("[guard] ") for m in cloud] == [m.text for m in local]
    assert [str(m.content) for m in run(canon, CLOUD, sample, tmp_path / "c").sent[0]] == [
        m.text for m in cloud
    ]
    assert [str(m.content) for m in run(canon, LOCAL, sample, tmp_path / "l").sent[0]] == [
        m.text for m in local
    ]


def test_a_cloud_provider_never_gets_a_client_without_its_guard() -> None:
    with pytest.raises(CloudRedactionRequired):
        router(FictionModel()).for_scope("lab").gated_client("mistral", "mistral-medium-2604", redactor=None)
    local = router(FictionModel()).for_scope("lab").gated_client("local", "lumen-4-26b", redactor=None)
    cloud = (
        router(FictionModel())
        .for_scope("lab")
        .gated_client("mistral", "mistral-small-2603", redactor=CanonGuard(""))
    )
    assert (local.config.model, local.config.cloud, cloud.config.model) == (
        "lumen-4-26b",
        False,
        "mistral-small-2603",
    )


def test_an_unknown_module_is_refused_before_anything_is_rendered(canon: Canon) -> None:
    with pytest.raises(PlanError):
        preview(settings(module="nowhere"), canon, client_factory(router(FictionModel()), CLOUD))


# ── What code draws ─────────────────────────────────────────────────────────────────────────────────


def test_code_draws_the_settings_from_the_auto_mixes_and_injects_one_time_in_five() -> None:
    rng = random.Random(2026)
    drawn = [draw_settings(rng) for _ in range(5000)]
    share = sum(s.injection for s in drawn) / len(drawn)
    assert INJECTION_CHANCE == 0.2 and abs(share - INJECTION_CHANCE) < 0.02
    assert {s.channel for s in drawn} == {"email", "intake", "comment", "inapp"}
    assert abs(sum(s.new_company for s in drawn) / len(drawn) - 0.3) < 0.03
    assert all(s.module is None and s.instruction is None for s in drawn)
    assert len({s.seed for s in drawn}) > 4990  # a new seed each time
    one = to_generate(drawn[0])
    assert (one.count, one.window_days, one.channels, one.kinds) == (
        1,
        1,
        {drawn[0].channel: 1},
        {drawn[0].kind: 1},
    )


# ── The models offered ──────────────────────────────────────────────────────────────────────────────


def _verified(*passed: str) -> Verification:
    names = ("tool_call", "tool_loop", "json_schema")
    at = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
    return Verification(at, tuple(StepResult(n, n in passed, "", "", 0.1) for n in names))  # type: ignore[arg-type]


def test_only_models_verified_for_json_are_offered_and_the_default_is_today_s() -> None:
    declare(RENE_NEEDS)
    catalog = Catalog(
        models=(
            ModelEntry("local", "lumen-4-26b", verification=_verified("tool_call")),  # no JSON: not offered
            ModelEntry("mistral", "mistral-medium-2604", verification=_verified("json_schema")),
            ModelEntry("mistral", "mistral-small-2603", verification=_verified("json_schema")),
        )
    )
    offered = offered_models(router(FictionModel()), catalog)
    assert [(m.provider, m.model, m.self_hosted) for m in offered] == [
        ("mistral", "mistral-medium-2604", False),
        ("mistral", "mistral-small-2603", False),
    ]
    assert [m.model for m in offered_models(router(FictionModel()), None)] == [
        "lumen-4-26b",
        "mistral-medium-2604",
        "mistral-small-2603",
    ]
    assert default_model(offered, ("mistral", "mistral-small-2603")) == offered[1]  # the console's choice
    assert default_model(offered, ("mistral", "gone")) == offered[0]  # no longer offered: Mistral's first
    assert default_model([LOCAL], ("mistral", "mistral-medium-2604")) == LOCAL
    assert default_model([], ("mistral", "x")) is None
    assert pick(offered, "local", "lumen-4-26b") is None
