"""Developer console, one model per graph (René v2 P2, ADR-062; TC.14): which provider and model each graph's
runs use.

- `GET /console/models`: for each graph whose model is chosen here, its provider, its model (null: the
  provider's default) and whether the console set it or it follows the environment default (`LLM_PROVIDER`);
  the providers that can be chosen, each with its default model and its allowed models (`MISTRAL_MODELS`;
  Mistral only with its key, always through the PII masking, ADR-058); and the latest kept eval score of the
  graph per provider and model (`console/eval_scores.py`), to choose on numbers.
- `PUT /console/models/{graph} {provider, model?}`: sets it (`provider: null`: back to the default; `model`
  absent or null: the provider's default). It applies to the graph's next run; a run in progress keeps the
  provider and model it started with (`run.provider`, `run.model`). 409 with the reason for a graph that is
  not in the console's registry, one whose model is not chosen here, a provider that cannot run now, a model
  that is not one of the provider's allowed models, or a model without its provider.

The two generators are chosen here too, their model on Mistral only (`MISTRAL_ONLY`): the dataset generator
(`seedgen`, ADR-050: its calls go through the canon guard) and the question writer (`questiongen`, ADR-058:
Mistral first, through the PII masking). Each row carries that one provider (`GraphModel.only`) with the lab's
models (`MISTRAL_LAB_MODELS`) beside the product's, so the owner picks the cost of what writes the console's
batches and Flux's « Recevoir un retour client » (`seedgen.routes.get_llm_factory`), and the question sets
(`bench.targets.rene.generator.writer_of`). `chosen_model` reads a row's choice for them.

Fixed, never chosen here: embeddings (on the self-hosted server or in process, rule 12), and the PO's own
choice for the chat, which the app sends with each message and which overrides the `assistant` default for
that PO.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.console.assignments import SqlAssignments
from app.console.eval_scores import METRICS, EvalScore, latest_scores
from app.console.graphs import GRAPHS
from app.core.llm import LLMRouter, ModelChoice, ModelProvider
from app.core.settings import get_settings
from app.platform.llm import Router

router = APIRouter(prefix="/console", tags=["console"])

# The graphs whose model the console chooses, in pipeline order: those that call a chat model for René.
MODEL_GRAPHS: tuple[str, ...] = ("analyze", "prioritize", "stories", "assistant")
# The generators chosen here on one provider only (their model, not their provider): after René's graphs.
MISTRAL_ONLY: tuple[str, ...] = ("seedgen", "questiongen")
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
# Why a graph of the registry has no model choice here (any other: « not chosen in the console »).
FIXED: dict[str, str] = {
    "ingest": "ingest makes no model call",
}


class AssignmentStore(Protocol):
    async def all(self) -> dict[str, ModelChoice]: ...

    async def assign(self, graph: str, choice: ModelChoice | None) -> None: ...


@lru_cache
def get_assignment_store() -> AssignmentStore:
    return SqlAssignments()


async def chosen_model(store: AssignmentStore, graph: str) -> str | None:
    """The model the console chose for `graph` (a `MISTRAL_ONLY` row: a Mistral model), or None."""
    chosen = (await store.all()).get(graph)
    return None if chosen is None else chosen.model


def get_evals_dir() -> Path:
    """`evals/` as copilot-api mounts it (read-only): the kept reports."""
    return get_settings().repo_dir / "evals"


Store = Annotated[AssignmentStore, Depends(get_assignment_store)]
EvalsDir = Annotated[Path, Depends(get_evals_dir)]


class ProviderChoice(BaseModel):
    provider: ModelProvider
    label: str  # where it runs, as the console names it (`LOCAL_LLM_LABEL`, « Mistral »; TC.21)
    model: str  # the configured default model id ("" when unset)
    models: list[str]  # the models that may be chosen (`MISTRAL_MODELS`; the self-hosted server: its one)
    refusal: str | None  # why it cannot be chosen now; None: it can


class GraphModel(BaseModel):
    graph: str
    provider: ModelProvider  # what its next run uses
    model: str | None  # the model chosen here; None: the provider's default (`ProviderChoice.model`)
    source: Literal["console", "default"]  # set here, or the environment default
    metrics: list[str]  # what its evals measure; empty: no eval covers this graph (show nothing)
    scores: list[EvalScore]  # the latest kept run per metric, provider and model; absent: not measured
    only: ProviderChoice | None = None  # runs on this provider alone, with these models (`MISTRAL_ONLY`)


class ModelsView(BaseModel):
    default: ModelProvider  # `LLM_PROVIDER`: a graph with no choice
    providers: list[ProviderChoice]
    graphs: list[GraphModel]


def _choice(llm: LLMRouter, p: ModelProvider) -> ProviderChoice:
    return ProviderChoice(
        provider=p,
        label=llm.configs[p].label,
        model=llm.configs[p].model,
        models=list(llm.allowed(p)),
        refusal=llm.refusal(p),
    )


def _graph_model(graph: str, assigned: dict[str, ModelChoice], llm: LLMRouter, evals: Path) -> GraphModel:
    chosen = assigned.get(graph)
    only = _choice(llm.for_scope("lab"), "mistral") if graph in MISTRAL_ONLY else None
    return GraphModel(
        graph=graph,
        provider=(llm.default if only is None else only.provider) if chosen is None else chosen.provider,
        model=None if chosen is None else chosen.model,
        source="default" if chosen is None else "console",
        metrics=[m.label for m in METRICS.get(graph, ())],
        scores=latest_scores(evals, graph),
        only=only,
    )


@router.get("/models")
async def models(llm: Router, store: Store, evals: EvalsDir) -> ModelsView:
    assigned = await store.all()
    return ModelsView(
        default=llm.default,
        providers=[_choice(llm, p) for p in PROVIDERS],
        graphs=[_graph_model(g, assigned, llm, evals) for g in (*MODEL_GRAPHS, *MISTRAL_ONLY)],
    )


class Assignment(BaseModel):
    provider: ModelProvider | None  # None: back to the environment default
    model: str | None = None  # one of the provider's allowed models; None: the provider's default

    def choice(self) -> ModelChoice | None:
        return None if self.provider is None else ModelChoice(self.provider, self.model)


def refusal(graph: str, body: Assignment, llm: LLMRouter) -> str | None:
    """Why `graph` cannot be set to `body`'s provider and model, or None."""
    choosable = ", ".join((*MODEL_GRAPHS, *MISTRAL_ONLY))
    if graph not in GRAPHS:
        return f"unknown graph {graph!r}: the console chooses the model of {choosable}"
    if graph in MISTRAL_ONLY:
        if body.provider not in (None, "mistral"):
            return f"{graph} runs on Mistral only (a lab generator, ADR-050, ADR-058): choose its model"
        if body.provider is None:
            return None if body.model is None else f"{graph}: a model needs its provider ({body.model})"
        if (why := llm.for_scope("lab").refusal("mistral", body.model)) is not None:
            return f"mistral cannot run {graph}: {why}"
        return None
    if graph not in MODEL_GRAPHS:
        fixed = FIXED.get(graph, "its model is not chosen in the console")
        return f"{graph}: {fixed}; the console chooses the model of {choosable}"
    if body.provider is None:
        return None if body.model is None else f"{graph}: a model needs its provider ({body.model})"
    if (why := llm.refusal(body.provider, body.model)) is not None:
        return f"{body.provider} cannot run {graph}: {why}"
    return None


@router.put("/models/{graph}")
async def assign(graph: str, body: Assignment, llm: Router, store: Store, evals: EvalsDir) -> GraphModel:
    """Applies to the graph's next run; a run in progress keeps its provider and model."""
    if (why := refusal(graph, body, llm)) is not None:
        raise HTTPException(status_code=409, detail=why)
    choice = body.choice()
    await store.assign(graph, choice)
    assigned = {} if choice is None else {graph: choice}
    return _graph_model(graph, assigned, llm, evals)
