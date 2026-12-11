"""The catalog's port (`CatalogStore`) and its store in Postgres (`SqlCatalogStore`): `provider`,
`provider_secret` and `model` (migration 0030, ADR-121).

The database is the catalog's truth at runtime; the model file is its import and export (`model_file.py`).
Each write records its fact in the same transaction through the host's `Recorder` (René: the activity feed,
ADR-064): `provider.added`, `provider.key_set`, `model.verified`, `provider.deleted`, `model.deleted`, with
code identifiers only, never a key's value. Who did it comes from the host's `Who` (the signed-in person).

An environment provider is read-only here: `update_provider`, `set_key` and `delete_provider` refuse it
(`ReadOnlyProvider`). A deletion takes the provider's models and its sealed key with it, in one transaction;
whether a graph still runs on one is the route's check (`kit/llm/removal.py`), not the store's.

Who set a model's window (`ModelEntry.context_source`) is kept in its `params` JSON under
`CONTEXT_SOURCE_KEY`, taken out on every read: no column, no migration, and the parameters a page shows never
hold it.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol, cast

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.llm.config import Quirk
from app.db.models import CatalogModel, Provider, ProviderSecret
from app.db.session import get_sessionmaker
from app.kit.llm.catalog import (
    CONTEXT_SOURCES,
    Capability,
    Catalog,
    ContextSource,
    KeyState,
    ModelEntry,
    ProviderEntry,
    Verification,
)
from app.kit.llm.secrets import Sealed

# What a write records beside its fact (René: `activity.log.stage`), in the write's own transaction.
type Recorder = Callable[[AsyncSession, str, dict[str, Any]], Awaitable[None]]
type Who = Callable[[], str]  # the person acting (René: `activity.scope.acting_user`)

PROVIDER_FIELDS = frozenset({"label", "base_url", "privacy", "concurrency", "enabled"})
MODEL_FIELDS = frozenset(
    {
        "label",
        "context",
        "max_output",
        "capabilities",
        "params",
        "quirks",
        "price_in",
        "price_out",
        "currency",
        "scope",
        "enabled",
        "context_source",
    }
)
# The model's columns a change writes: its window's source lives in `params` (`CONTEXT_SOURCE_KEY`).
MODEL_COLUMNS = MODEL_FIELDS - {"context_source"}
CONTEXT_SOURCE_KEY = "_context_source"  # an underscore: no provider takes it as a call parameter


class CatalogMissing(LookupError):
    """No provider or model under that id."""


class CatalogConflict(ValueError):
    """A provider id already taken."""


class ReadOnlyProvider(ValueError):
    """An environment provider: edited in `.env` only."""

    def __init__(self, provider_id: str) -> None:
        super().__init__(f"{provider_id} comes from the environment: change it in .env, then restart the API")


@dataclass(frozen=True)
class ImportSummary:
    providers_added: tuple[str, ...] = ()
    providers_updated: tuple[str, ...] = ()
    providers_skipped: tuple[str, ...] = ()  # environment providers: read-only, their models still imported
    models_added: tuple[str, ...] = ()
    models_updated: tuple[str, ...] = ()


class CatalogStore(Protocol):
    async def load(self) -> Catalog: ...

    async def sealed(self) -> dict[str, Sealed]: ...

    async def import_environment(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> bool: ...

    async def add_provider(self, entry: ProviderEntry, sealed: Sealed | None = None) -> None: ...

    async def update_provider(self, provider_id: str, changes: Mapping[str, Any]) -> ProviderEntry: ...

    async def set_key(self, provider_id: str, sealed: Sealed) -> None: ...

    async def add_models(self, models: Sequence[ModelEntry]) -> list[str]: ...

    async def update_model(self, catalog_id: str, changes: Mapping[str, Any]) -> ModelEntry: ...

    async def delete_provider(self, provider_id: str) -> tuple[str, ...]: ...

    async def delete_model(self, catalog_id: str) -> None: ...

    async def record_verification(self, catalog_id: str, verification: Verification) -> None: ...

    async def replace_sealed(self, rows: Mapping[str, Sealed]) -> None: ...

    async def import_file(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> ImportSummary: ...


def apply_changes[E: (ProviderEntry, ModelEntry)](
    entry: E, changes: Mapping[str, Any], allowed: frozenset[str]
) -> E:
    """`entry` with `changes` applied; a field outside `allowed` is refused (a typo never passes silently)."""
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError(f"cannot change {', '.join(sorted(unknown))}")
    return replace(entry, **changes)


def provider_event(kind: str, provider_id: str) -> tuple[str, dict[str, Any]]:
    return kind, {"provider": provider_id}


def deletion_event(provider_id: str, models: Sequence[str]) -> tuple[str, dict[str, Any]]:
    return "provider.deleted", {"provider": provider_id, "models": len(models)}


def model_deletion_event(catalog_id: str, provider_id: str) -> tuple[str, dict[str, Any]]:
    return "model.deleted", {"provider": provider_id, "model": catalog_id}


def verification_event(
    catalog_id: str, provider_id: str, verification: Verification
) -> tuple[str, dict[str, Any]]:
    passed = verification.status == "passed"
    return "model.verified", {"provider": provider_id, "model": catalog_id, "passed": passed}


# ── rows ↔ entries ──────────────────────────────────────────────────────────────────────────────────


def _provider(row: Provider) -> ProviderEntry:
    return ProviderEntry(
        id=row.id,
        label=row.label,
        protocol=row.protocol.value,
        base_url=row.base_url,
        privacy=row.privacy.value,
        concurrency=row.concurrency,
        source=row.source.value,
        enabled=row.enabled,
        key_env=row.key_env,
        created_by=row.created_by,
    )


def _context_source(params: dict[str, Any]) -> ContextSource | None:
    """The window's source, taken out of a row's `params`."""
    source = params.pop(CONTEXT_SOURCE_KEY, None)
    return cast(ContextSource, source) if source in CONTEXT_SOURCES else None


def _model(row: CatalogModel) -> ModelEntry:
    params = dict(row.params)
    source = _context_source(params)
    return ModelEntry(
        provider_id=row.provider_id,
        served_id=row.served_id,
        label=row.label,
        context=row.context,
        max_output=row.max_output,
        capabilities=cast(tuple[Capability, ...], tuple(row.capabilities)),
        params=params,
        quirks=cast(tuple[Quirk, ...], tuple(row.quirks)),
        price_in=row.price_in,
        price_out=row.price_out,
        currency=row.currency,
        scope=row.scope.value,
        enabled=row.enabled,
        verification=None if row.verification is None else Verification.from_json(row.verification),
        context_source=source,
    )


def _provider_values(entry: ProviderEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "label": entry.label,
        "protocol": entry.protocol,
        "base_url": entry.base_url,
        "privacy": entry.privacy,
        "concurrency": entry.concurrency,
        "source": entry.source,
        "enabled": entry.enabled,
        "key_env": entry.key_env,
        "created_by": entry.created_by,
    }


def _model_params(entry: ModelEntry) -> dict[str, Any]:
    """The `params` column: the parameters sent with each call, and the window's source when there is one."""
    params = {k: v for k, v in entry.params.items() if k != CONTEXT_SOURCE_KEY}
    return params if entry.context_source is None else {**params, CONTEXT_SOURCE_KEY: entry.context_source}


def _model_columns(changed: Iterable[str]) -> set[str]:
    """The columns a change of `changed` fields writes: a window or its source writes both, with `params`."""
    names = set(changed)
    if names & {"context", "context_source", "params"}:
        names |= {"context", "params"}
    return names & MODEL_COLUMNS


def _model_values(entry: ModelEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "provider_id": entry.provider_id,
        "served_id": entry.served_id,
        "label": entry.label,
        "context": entry.context,
        "max_output": entry.max_output,
        "capabilities": list(entry.capabilities),
        "params": _model_params(entry),
        "quirks": list(entry.quirks),
        "price_in": entry.price_in,
        "price_out": entry.price_out,
        "currency": entry.currency,
        "scope": entry.scope,
        "enabled": entry.enabled,
    }


def _key_state(provider: ProviderEntry, secret: ProviderSecret | None, env: Mapping[str, str]) -> KeyState:
    if secret is not None:
        return KeyState(set=True, via="console", set_by=secret.set_by, set_at=secret.set_at)
    if provider.key_env:
        return KeyState(set=bool(env.get(provider.key_env)), via="env", env_name=provider.key_env)
    return KeyState(set=False)


class SqlCatalogStore:
    """The catalog in Postgres. The sessions are taken at the first read, not when the store is built: an API
    whose database is not configured still starts."""

    def __init__(
        self,
        *,
        record: Recorder,
        who: Who,
        env: Mapping[str, str],
        sessions: Callable[[], async_sessionmaker[AsyncSession]] = get_sessionmaker,
    ) -> None:
        self._record, self._who, self._env, self._sessions = record, who, env, sessions

    async def _event(self, session: AsyncSession, event: tuple[str, dict[str, Any]]) -> None:
        await self._record(session, *event)

    async def load(self) -> Catalog:
        async with self._sessions()() as session:
            providers = (
                await session.scalars(
                    select(Provider).order_by(Provider.source != "env", Provider.created_at, Provider.id)
                )
            ).all()
            models = (await session.scalars(select(CatalogModel).order_by(CatalogModel.id))).all()
            secrets = {s.provider_id: s for s in (await session.scalars(select(ProviderSecret))).all()}
        entries = tuple(_provider(p) for p in providers)
        keys = {p.id: _key_state(p, secrets.get(p.id), self._env) for p in entries}
        return Catalog(providers=entries, models=tuple(_model(m) for m in models), keys=keys)

    async def sealed(self) -> dict[str, Sealed]:
        async with self._sessions()() as session:
            rows = (await session.scalars(select(ProviderSecret))).all()
        return {r.provider_id: Sealed(r.ciphertext, r.nonce, r.key_version) for r in rows}

    async def import_environment(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> bool:
        """Once: only while no provider is stored. Concurrent starts insert nothing twice."""
        async with self._sessions()() as session, session.begin():
            if await session.scalar(
                select(func.count()).select_from(Provider).where(Provider.source == "env")
            ):
                return False
            await session.execute(
                insert(Provider).values([_provider_values(p) for p in providers]).on_conflict_do_nothing()
            )
            if models:
                await session.execute(
                    insert(CatalogModel).values([_model_values(m) for m in models]).on_conflict_do_nothing()
                )
        return True

    async def add_provider(self, entry: ProviderEntry, sealed: Sealed | None = None) -> None:
        async with self._sessions()() as session, session.begin():
            if await session.get(Provider, entry.id) is not None:
                raise CatalogConflict(f"a provider {entry.id!r} exists already")
            session.add(Provider(**_provider_values(replace(entry, created_by=self._who()))))
            await self._event(session, provider_event("provider.added", entry.id))
            if sealed is not None:
                await session.flush()
                await self._seal(session, entry.id, sealed)

    async def _seal(self, session: AsyncSession, provider_id: str, sealed: Sealed) -> None:
        values = {
            "provider_id": provider_id,
            "ciphertext": sealed.ciphertext,
            "nonce": sealed.nonce,
            "key_version": sealed.key_version,
            "set_by": self._who(),
        }
        row = insert(ProviderSecret).values(**values)
        update = {k: row.excluded[k] for k in ("ciphertext", "nonce", "key_version", "set_by")}
        await session.execute(
            row.on_conflict_do_update(index_elements=["provider_id"], set_={**update, "set_at": func.now()})
        )
        await self._event(session, provider_event("provider.key_set", provider_id))

    async def _editable(self, session: AsyncSession, provider_id: str) -> Provider:
        row = await session.get(Provider, provider_id)
        if row is None:
            raise CatalogMissing(f"no provider {provider_id!r}")
        if row.source.value != "console":
            raise ReadOnlyProvider(provider_id)
        return row

    async def update_provider(self, provider_id: str, changes: Mapping[str, Any]) -> ProviderEntry:
        async with self._sessions()() as session, session.begin():
            row = await self._editable(session, provider_id)
            entry = apply_changes(_provider(row), changes, PROVIDER_FIELDS)
            for name in changes:
                setattr(row, name, getattr(entry, name))
            row.updated_at = datetime.now(UTC)
        return entry

    async def set_key(self, provider_id: str, sealed: Sealed) -> None:
        async with self._sessions()() as session, session.begin():
            await self._editable(session, provider_id)
            await self._seal(session, provider_id, sealed)

    async def add_models(self, models: Sequence[ModelEntry]) -> list[str]:
        if not models:
            return []
        async with self._sessions()() as session, session.begin():
            for provider_id in {m.provider_id for m in models}:
                if await session.get(Provider, provider_id) is None:
                    raise CatalogMissing(f"no provider {provider_id!r}")
            added = await session.scalars(
                insert(CatalogModel)
                .values([_model_values(m) for m in models])
                .on_conflict_do_nothing()
                .returning(CatalogModel.id)
            )
            return list(added)

    async def update_model(self, catalog_id: str, changes: Mapping[str, Any]) -> ModelEntry:
        async with self._sessions()() as session, session.begin():
            row = await session.get(CatalogModel, catalog_id)
            if row is None:
                raise CatalogMissing(f"no model {catalog_id!r}")
            entry = apply_changes(_model(row), changes, MODEL_FIELDS)
            values = _model_values(entry)
            for name in _model_columns(changes):
                setattr(row, name, values[name])
        return entry

    async def delete_provider(self, provider_id: str) -> tuple[str, ...]:
        """A console provider, its models and its sealed key, in one transaction; the ids of the models that
        went with it."""
        async with self._sessions()() as session, session.begin():
            row = await self._editable(session, provider_id)
            models = tuple(
                await session.scalars(
                    select(CatalogModel.id)
                    .where(CatalogModel.provider_id == provider_id)
                    .order_by(CatalogModel.id)
                )
            )
            await session.execute(delete(CatalogModel).where(CatalogModel.provider_id == provider_id))
            await session.execute(delete(ProviderSecret).where(ProviderSecret.provider_id == provider_id))
            await session.delete(row)
            await self._event(session, deletion_event(provider_id, models))
        return models

    async def delete_model(self, catalog_id: str) -> None:
        async with self._sessions()() as session, session.begin():
            row = await session.get(CatalogModel, catalog_id)
            if row is None:
                raise CatalogMissing(f"no model {catalog_id!r}")
            await session.delete(row)
            await self._event(session, model_deletion_event(catalog_id, row.provider_id))

    async def record_verification(self, catalog_id: str, verification: Verification) -> None:
        async with self._sessions()() as session, session.begin():
            row = await session.get(CatalogModel, catalog_id)
            if row is None:
                raise CatalogMissing(f"no model {catalog_id!r}")
            row.verification, row.verified_at = verification.to_json(), verification.at
            await self._event(session, verification_event(catalog_id, row.provider_id, verification))

    async def replace_sealed(self, rows: Mapping[str, Sealed]) -> None:
        """Rotation: every sealed key replaced in one transaction (all or nothing)."""
        async with self._sessions()() as session, session.begin():
            for provider_id, sealed in rows.items():
                secret = await session.get(ProviderSecret, provider_id)
                if secret is None:
                    raise CatalogMissing(f"no key for {provider_id!r}")
                secret.ciphertext, secret.nonce, secret.key_version = (
                    sealed.ciphertext,
                    sealed.nonce,
                    sealed.key_version,
                )

    async def import_file(
        self, providers: Sequence[ProviderEntry], models: Sequence[ModelEntry]
    ) -> ImportSummary:
        """Upsert, never delete: console providers created or updated, environment ones left as they are,
        models created or updated (their verification kept)."""
        added: list[str] = []
        updated: list[str] = []
        skipped: list[str] = []
        models_added: list[str] = []
        models_updated: list[str] = []
        async with self._sessions()() as session, session.begin():
            for entry in providers:
                row = await session.get(Provider, entry.id)
                if row is None:
                    session.add(
                        Provider(**_provider_values(replace(entry, source="console", created_by=self._who())))
                    )
                    await self._event(session, provider_event("provider.added", entry.id))
                    added.append(entry.id)
                elif row.source.value != "console":
                    skipped.append(entry.id)
                else:
                    for name in PROVIDER_FIELDS | {"protocol", "key_env"}:
                        setattr(row, name, getattr(entry, name))
                    updated.append(entry.id)
            await session.flush()
            for model in models:
                if await session.get(Provider, model.provider_id) is None:
                    raise CatalogMissing(f"no provider {model.provider_id!r} for {model.id}")
                row_m = await session.get(CatalogModel, model.id)
                values = _model_values(model)
                if row_m is None:
                    session.add(CatalogModel(**values))
                    models_added.append(model.id)
                else:
                    for name in MODEL_COLUMNS:
                        setattr(row_m, name, values[name])
                    models_updated.append(model.id)
        return ImportSummary(
            tuple(added), tuple(updated), tuple(skipped), tuple(models_added), tuple(models_updated)
        )
