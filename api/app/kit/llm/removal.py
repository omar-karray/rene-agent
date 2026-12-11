"""Whether a provider or a model may leave the catalog (ADR-121, the providers seal pass), as plain rules.

- A provider: a console one only (an environment provider is edited in `.env`), and only while no graph is
  assigned one of its models. It leaves with its models and its sealed key (`store.delete_provider`).
- A model: only while no graph is assigned it, and never one `.env` lists for an environment provider (the
  environment would keep it runnable while the catalog forgot it: disable it instead, or remove it from
  `.env`).

`usage` is the host's « used by »: each catalog model id → the graphs assigned to it (`ConsolePlug.usage`).
Each refusal names the graphs, so the admin knows what to reassign first.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from app.core.llm.config import LAB_MODELS_KEY, MODELS_KEY
from app.kit.llm.catalog import ModelEntry, ProviderEntry, split_model_id

type Usage = Mapping[str, tuple[str, ...]]


def graphs_on_provider(usage: Usage, provider_id: str) -> tuple[str, ...]:
    """The graphs assigned one of `provider_id`'s models, sorted, each once."""
    graphs = {g for model, users in usage.items() if split_model_id(model)[0] == provider_id for g in users}
    return tuple(sorted(graphs))


def provider_removal_refusal(provider: ProviderEntry, usage: Usage) -> str | None:
    """Why `provider` cannot be deleted now, or None."""
    if not provider.editable:
        return f"{provider.id} comes from the environment: remove it from .env, then restart the API"
    if graphs := graphs_on_provider(usage, provider.id):
        return (
            f"{provider.id} cannot be deleted: {', '.join(graphs)} run on its models; "
            "assign them another model first (Assignments)"
        )
    return None


def model_removal_refusal(
    model: ModelEntry, provider: ProviderEntry | None, usage: Usage, env_listed: Collection[str]
) -> str | None:
    """Why `model` cannot be deleted now, or None. `env_listed`: the catalog ids `.env` lists
    (`environment.environment_models`)."""
    if provider is not None and not provider.editable and model.id in env_listed:
        where = LAB_MODELS_KEY if model.scope == "lab" else MODELS_KEY.get(provider.id, "its models")
        return (
            f"{model.id} is listed in .env ({where}): remove it there and restart the API, or disable it here"
        )
    if graphs := tuple(sorted(usage.get(model.id, ()))):
        return (
            f"{model.id} cannot be deleted: {', '.join(graphs)} run on it; "
            "assign them another model first (Assignments)"
        )
    return None
