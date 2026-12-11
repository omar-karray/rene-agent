"""The catalog's port in memory (`CatalogStore`): the kit's tests run on it, offline, as the bench's core runs
on a fake target. It keeps the SQL store's rules: environment providers imported once and read-only, a
provider id taken once, an event per write (`events`), never a key's value."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from app.core.redaction import NO_MASKING, Masking
from app.kit.llm.catalog import Catalog, KeyState, ModelEntry, ProviderEntry, Verification
from app.kit.llm.secrets import Sealed
from app.kit.llm.store import (
    MODEL_FIELDS,
    PROVIDER_FIELDS,
    CatalogConflict,
    CatalogMissing,
    ImportSummary,
    ReadOnlyProvider,
    apply_changes,
    deletion_event,
    model_deletion_event,
    provider_event,
    verification_event,
)

WHO = "admin-1"


@dataclass
class MemoryCatalogStore:
    env: Mapping[str, str] = field(default_factory=dict)
    providers: dict[str, ProviderEntry] = field(default_factory=dict)
    models: dict[str, ModelEntry] = field(default_factory=dict)
    secrets: dict[str, tuple[Sealed, str]] = field(default_factory=dict)
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    imports: int = 0  # how many times the environment was imported

    async def load(self) -> Catalog:
        keys: dict[str, KeyState] = {}
        for p in self.providers.values():
            if p.id in self.secrets:
                keys[p.id] = KeyState(
                    True, "console", set_by=self.secrets[p.id][1], set_at=datetime(2026, 12, 11, tzinfo=UTC)
                )
            elif p.key_env:
                keys[p.id] = KeyState(bool(self.env.get(p.key_env)), "env", env_name=p.key_env)
            else:
                keys[p.id] = KeyState(False)
        providers = sorted(self.providers.values(), key=lambda p: p.editable)  # the environment's first
        return Catalog(tuple(providers), tuple(sorted(self.models.values(), key=lambda m: m.id)), keys)

    async def sealed(self) -> dict[str, Sealed]:
        return {k: s for k, (s, _) in self.secrets.items()}

    async def import_environment(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> bool:
        if any(not p.editable for p in self.providers.values()):
            return False
        self.imports += 1
        self.providers.update({p.id: p for p in providers})
        self.models.update({m.id: m for m in models})
        return True

    async def add_provider(self, entry: ProviderEntry, sealed: Sealed | None = None) -> None:
        if entry.id in self.providers:
            raise CatalogConflict(f"a provider {entry.id!r} exists already")
        self.providers[entry.id] = replace(entry, created_by=WHO)
        self.events.append(provider_event("provider.added", entry.id))
        if sealed is not None:
            self._seal(entry.id, sealed)

    def _seal(self, provider_id: str, sealed: Sealed) -> None:
        self.secrets[provider_id] = (sealed, WHO)
        self.events.append(provider_event("provider.key_set", provider_id))

    def _editable(self, provider_id: str) -> ProviderEntry:
        if provider_id not in self.providers:
            raise CatalogMissing(f"no provider {provider_id!r}")
        if not self.providers[provider_id].editable:
            raise ReadOnlyProvider(provider_id)
        return self.providers[provider_id]

    async def update_provider(self, provider_id: str, changes: Mapping[str, Any]) -> ProviderEntry:
        entry = apply_changes(self._editable(provider_id), changes, PROVIDER_FIELDS)
        self.providers[provider_id] = entry
        return entry

    async def set_key(self, provider_id: str, sealed: Sealed) -> None:
        self._editable(provider_id)
        self._seal(provider_id, sealed)

    async def add_models(self, models: Sequence[ModelEntry]) -> list[str]:
        for m in models:
            if m.provider_id not in self.providers:
                raise CatalogMissing(f"no provider {m.provider_id!r}")
        added = [m.id for m in models if m.id not in self.models]
        self.models.update({m.id: m for m in models if m.id in added})
        return added

    async def update_model(self, catalog_id: str, changes: Mapping[str, Any]) -> ModelEntry:
        if catalog_id not in self.models:
            raise CatalogMissing(f"no model {catalog_id!r}")
        self.models[catalog_id] = apply_changes(self.models[catalog_id], changes, MODEL_FIELDS)
        return self.models[catalog_id]

    async def delete_provider(self, provider_id: str) -> tuple[str, ...]:
        self._editable(provider_id)
        models = tuple(sorted(m for m, e in self.models.items() if e.provider_id == provider_id))
        for model_id in models:
            del self.models[model_id]
        self.secrets.pop(provider_id, None)
        del self.providers[provider_id]
        self.events.append(deletion_event(provider_id, models))
        return models

    async def delete_model(self, catalog_id: str) -> None:
        model = self.models.pop(catalog_id, None)
        if model is None:
            raise CatalogMissing(f"no model {catalog_id!r}")
        self.events.append(model_deletion_event(catalog_id, model.provider_id))

    async def record_verification(self, catalog_id: str, verification: Verification) -> None:
        model = self.models[catalog_id]
        self.models[catalog_id] = replace(model, verification=verification)
        self.events.append(verification_event(catalog_id, model.provider_id, verification))

    async def replace_sealed(self, rows: Mapping[str, Sealed]) -> None:
        for provider_id, sealed in rows.items():
            self.secrets[provider_id] = (sealed, self.secrets[provider_id][1])

    async def import_file(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> ImportSummary:
        added, updated, skipped = [], [], []
        for entry in providers:
            known = self.providers.get(entry.id)
            if known is None:
                self.providers[entry.id] = replace(entry, source="console", created_by=WHO)
                self.events.append(provider_event("provider.added", entry.id))
                added.append(entry.id)
            elif not known.editable:
                skipped.append(entry.id)
            else:
                self.providers[entry.id] = replace(entry, source="console", created_by=known.created_by)
                updated.append(entry.id)
        models_added, models_updated = [], []
        for model in models:
            if model.provider_id not in self.providers:
                raise CatalogMissing(f"no provider {model.provider_id!r} for {model.id}")
            known_m = self.models.get(model.id)
            (models_added if known_m is None else models_updated).append(model.id)
            self.models[model.id] = replace(
                model, verification=None if known_m is None else known_m.verification
            )
        return ImportSummary(
            tuple(added), tuple(updated), tuple(skipped), tuple(models_added), tuple(models_updated)
        )


class RecordingMasker:
    """A masker that changes nothing and counts the calls it masked (these tests are about who is masked;
    `tests/core/test_llm_masking.py` is about how)."""

    def __init__(self) -> None:
        self.begun = 0

    async def begin(self) -> Masking:
        self.begun += 1
        return NO_MASKING
