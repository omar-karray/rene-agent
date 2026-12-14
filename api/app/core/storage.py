"""Object storage (S2, ADR-023): one small async interface over two backends.

What it is: where René keeps *files*, as opposed to rows. One bucket, three prefixes:
  drops/    in-app feedback, JSON files dropped by the app and read by the ingest graph (4th channel)
  raw/      a copy of every ingested payload, kept as evidence (best-effort: never blocks ingestion)
  exports/  the Markdown copy of each user story the PO approved
What it is not: graph checkpoints and feedback rows (Postgres), embeddings (pgvector), Plane's own
attachments (its `uploads` bucket in the same silo, which we never touch).

Backends:
  s3     any S3 API. Our self-hosted silo today; Cloudflare R2 is another endpoint and keys in `.env`.
  local  a directory. Offline tests (no network in `make test`) and the demo fallback.
The active backend switches at runtime (`PUT /storage/active`), like the LLM provider.

boto3 is synchronous, so every call runs in a worker thread (`asyncio.to_thread`): the event loop that
serves the API and runs the graphs never waits on the network.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol, get_args

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.checks import CheckLine, render, timed

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

    from app.core.settings import Settings

log = logging.getLogger(__name__)

BackendName = Literal["s3", "local"]
BACKENDS: tuple[BackendName, ...] = get_args(BackendName)
HealthStatus = Literal["ok", "unreachable", "misconfigured"]

PROBE_PREFIX = "probe/"  # the storage check's round trip (its object is deleted after)
CONNECT_TIMEOUT_S = 3.0  # same budget as the LLM layer: a dead host fails fast
READ_TIMEOUT_S = 10.0


# ── Errors ──────────────────────────────────────────────────────────────────────────────────────────


class StorageError(Exception):
    """The backend could not do it (network, credentials, bucket). Callers decide whether it matters."""


class ObjectNotFound(StorageError):
    """No object under that key."""


class InvalidKey(StorageError):
    """A key that is not a plain relative path (bug in the caller, never retried)."""


# ── Values ──────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class StoredObject:
    key: str
    size: int
    modified: datetime


@dataclass(frozen=True)
class Health:
    backend: BackendName
    status: HealthStatus
    location: str  # bucket and endpoint, or directory: never a credential
    latency_ms: int | None = None
    error: str | None = None


def check_key(key: str) -> str:
    """Keys are relative POSIX paths, e.g. `raw/email/2026-12-03/FB-0001.json`.

    Refused: empty, absolute, backslashes, empty segments and segments starting with a dot (`..` would
    escape the local directory; `.name` is reserved for the local backend's temporary files).
    """
    segments = key.split("/")
    if not key or "\\" in key or any(not s or s.startswith(".") for s in segments):
        raise InvalidKey(f"invalid storage key {key!r}")
    return key


def check_prefix(prefix: str) -> str:
    """A listing prefix: empty (everything) or a key-like path, with or without a trailing slash."""
    if prefix:
        check_key(prefix.removesuffix("/"))
    return prefix


# ── Backends (synchronous; the `Storage` facade makes them async) ───────────────────────────────────


class Backend(Protocol):
    name: BackendName

    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def list_objects(self, prefix: str) -> list[StoredObject]: ...
    def delete(self, key: str) -> None: ...  # deleting a missing key is not an error (as in S3)
    def health(self) -> Health: ...


@contextmanager
def _s3_errors(key: str) -> Iterator[None]:
    """Translate botocore exceptions into this module's errors: callers never import botocore."""
    try:
        yield
    except ClientError as e:
        code = str(e.response.get("Error", {}).get("Code", ""))
        if code in {"NoSuchKey", "NotFound", "404"}:
            raise ObjectNotFound(key) from e
        raise StorageError(f"{code or 'S3 error'} on {key!r}") from e
    except BotoCoreError as e:  # connection refused, timeout, bad endpoint
        raise StorageError(f"{type(e).__name__} on {key!r}") from e


class S3Backend:
    """Any S3 API: silo (path-style addressing, like MinIO) or R2 (same code, other endpoint)."""

    name: BackendName = "s3"

    def __init__(
        self,
        *,
        endpoint_url: str,
        region: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        client: S3Client | None = None,
    ) -> None:
        self.bucket = bucket
        self.endpoint_url = endpoint_url
        self.configured = bool(endpoint_url and bucket and access_key_id and secret_access_key)
        self._client = client or boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            region_name=region,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(
                connect_timeout=CONNECT_TIMEOUT_S,
                read_timeout=READ_TIMEOUT_S,
                # First try + one retry: a blackholed endpoint fails in ~6 s (measured in S2). Not
                # `max_attempts`: botocore counts that one as retries only.
                retries={"total_max_attempts": 2, "mode": "standard"},
                s3={"addressing_style": "path"},  # bucket in the path: no wildcard DNS on silo
                # Checksums only where S3 requires them: the same requests then work on silo and R2.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    @property
    def location(self) -> str:
        return f"s3://{self.bucket} at {self.endpoint_url}"

    def put(self, key: str, data: bytes, content_type: str) -> None:
        with _s3_errors(key):
            self._client.put_object(
                Bucket=self.bucket, Key=check_key(key), Body=data, ContentType=content_type
            )

    def get(self, key: str) -> bytes:
        with _s3_errors(key):
            response = self._client.get_object(Bucket=self.bucket, Key=check_key(key))
            return response["Body"].read()

    def list_objects(self, prefix: str) -> list[StoredObject]:
        with _s3_errors(prefix):
            pages = self._client.get_paginator("list_objects_v2").paginate(
                Bucket=self.bucket, Prefix=check_prefix(prefix)
            )
            objects = [
                StoredObject(key=o["Key"], size=o["Size"], modified=o["LastModified"])
                for page in pages
                for o in page.get("Contents", [])
            ]
        return sorted(objects, key=lambda o: o.key)

    def delete(self, key: str) -> None:
        with _s3_errors(key):
            self._client.delete_object(Bucket=self.bucket, Key=check_key(key))

    def health(self) -> Health:
        if not self.configured:
            return Health(self.name, "misconfigured", self.location, error="S3_* settings incomplete")
        started = time.perf_counter()
        try:
            with _s3_errors(self.bucket):
                self._client.head_bucket(Bucket=self.bucket)
        except StorageError as e:
            return Health(self.name, "unreachable", self.location, error=str(e))
        return Health(
            self.name, "ok", self.location, latency_ms=round((time.perf_counter() - started) * 1000)
        )


class LocalBackend:
    """A directory: the key is the relative path. Writes are atomic (temporary file, then rename)."""

    name: BackendName = "local"

    def __init__(self, root: Path) -> None:
        self.root = root

    @property
    def location(self) -> str:
        return str(self.root)

    def put(self, key: str, data: bytes, content_type: str) -> None:  # content type: S3 metadata only
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f".{path.name}.tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
        except OSError as e:
            raise StorageError(f"{type(e).__name__} on {key!r}") from e

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError as e:
            raise ObjectNotFound(key) from e
        except OSError as e:
            raise StorageError(f"{type(e).__name__} on {key!r}") from e

    def list_objects(self, prefix: str) -> list[StoredObject]:
        check_prefix(prefix)
        if not self.root.is_dir():
            return []
        objects = []
        for path in self.root.rglob("*"):
            key = path.relative_to(self.root).as_posix()
            if path.is_file() and not path.name.startswith(".") and key.startswith(prefix):
                stat = path.stat()
                objects.append(StoredObject(key, stat.st_size, datetime.fromtimestamp(stat.st_mtime, UTC)))
        return sorted(objects, key=lambda o: o.key)

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError as e:
            raise StorageError(f"{type(e).__name__} on {key!r}") from e

    def health(self) -> Health:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            return Health(self.name, "misconfigured", self.location, error=type(e).__name__)
        if not os.access(self.root, os.W_OK):
            return Health(self.name, "misconfigured", self.location, error="directory not writable")
        return Health(self.name, "ok", self.location, latency_ms=0)

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)


# ── Facade ──────────────────────────────────────────────────────────────────────────────────────────


class Storage:
    """The active backend, switchable at runtime, behind async methods for the API and the graphs."""

    active: BackendName

    def __init__(self, backends: Mapping[BackendName, Backend], active: str) -> None:
        self._backends = dict(backends)
        self.set_active(active)

    @classmethod
    def from_settings(cls, settings: Settings) -> Storage:
        return cls(
            {
                "s3": S3Backend(
                    endpoint_url=settings.s3_endpoint_url,
                    region=settings.s3_region,
                    access_key_id=settings.s3_access_key_id,
                    secret_access_key=settings.s3_secret_access_key.get_secret_value(),
                    bucket=settings.s3_bucket,
                ),
                "local": LocalBackend(settings.local_storage_dir),
            },
            active=settings.storage_backend,
        )

    @property
    def backend(self) -> Backend:
        return self._backends[self.active]

    @property
    def backends(self) -> tuple[Backend, ...]:
        """Every backend, the active one included (the fresh start clears them all)."""
        return tuple(self._backends.values())

    def set_active(self, name: str) -> None:
        if name not in self._backends:
            raise ValueError(f"storage backend {name!r}: expected one of {sorted(self._backends)}")
        self.active = name  # narrowed to BackendName by the membership test

    async def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        await asyncio.to_thread(self.backend.put, key, data, content_type)

    async def put_best_effort(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> bool:
        """For archives (`raw/`, `exports/`): a storage failure is logged and never breaks a graph."""
        try:
            await self.put(key, data, content_type)
        except StorageError as e:
            log.warning("storage write skipped on %s: %s", self.active, e)
            return False
        return True

    async def get(self, key: str) -> bytes:
        return await asyncio.to_thread(self.backend.get, key)

    async def list_objects(self, prefix: str = "") -> list[StoredObject]:
        return await asyncio.to_thread(self.backend.list_objects, prefix)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.backend.delete, key)

    async def health(self) -> dict[str, Any]:
        reports = await asyncio.gather(*(asyncio.to_thread(b.health) for b in self._backends.values()))
        return {"active": self.active, "backends": [asdict(r) for r in reports]}


# ── `python -m app.core.storage` (make storage-check): a real round trip on the active backend ──────


async def _round_trip(storage: Storage, key: str, payload: bytes) -> str | None:
    """None when put → get → list → delete behaves, else what went wrong."""

    async def listed() -> bool:
        return key in {o.key for o in await storage.list_objects(PROBE_PREFIX)}

    await storage.put(key, payload, "text/plain; charset=utf-8")
    if await storage.get(key) != payload:
        return "read back differs"
    if not await listed():
        return "not listed after put"
    await storage.delete(key)
    if await listed():
        return "still listed after delete"
    return None


def _backend_line(health: Mapping[str, Any], active: str) -> CheckLine:
    """One backend's health; only the active one is required."""
    parts = [str(health["location"]), str(health["status"])]
    if health.get("latency_ms") is not None:
        parts.append(f"{health['latency_ms']} ms")
    if health.get("error"):
        parts.append(str(health["error"]))
    name = str(health["backend"])
    return CheckLine(f"backend {name}", health["status"] == "ok", ", ".join(parts), required=name == active)


async def storage_check(storage: Storage) -> list[CheckLine]:
    """`make storage-check` and the console's storage check: both backends' health, then a put, get, list,
    delete round trip on the active one, under `probe/` (the probe object is deleted)."""
    report = await storage.health()
    lines = [_backend_line(h, storage.active) for h in report["backends"]]
    key = f"{PROBE_PREFIX}storage-check-{datetime.now(UTC):%Y%m%dT%H%M%S%f}.txt"

    async def round_trip() -> str:
        if problem := await _round_trip(storage, key, "storage check: é ✓".encode()):
            raise StorageError(problem)
        return "put, get, list, delete: ok"

    return [*lines, await timed(f"round trip on {storage.active}", round_trip)]


async def _self_check() -> int:
    from app.core.settings import get_settings

    return render(await storage_check(Storage.from_settings(get_settings())))


if __name__ == "__main__":
    sys.exit(asyncio.run(_self_check()))
