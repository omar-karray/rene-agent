"""Object storage (S2): key rules, both backends, the runtime switch, best-effort writes, endpoints.

Offline: the `local` backend writes to a temporary directory; the `s3` backend runs on botocore's
Stubber (recorded request/response pairs, nothing leaves the process).
"""

import io
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.response import StreamingBody
from botocore.stub import Stubber
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.settings import Settings
from app.core.storage import (
    Health,
    InvalidKey,
    LocalBackend,
    ObjectNotFound,
    S3Backend,
    Storage,
    StorageError,
    StoredObject,
    check_key,
)
from app.main import app
from app.platform.storage import get_storage

pytestmark = pytest.mark.anyio

BUCKET = "po-copilot"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def s3_backend(**overrides: Any) -> S3Backend:
    options: dict[str, Any] = {
        "endpoint_url": "http://silo.test:9000",
        "region": "us-east-1",
        "access_key_id": "test-key",
        "secret_access_key": "test-secret",
        "bucket": BUCKET,
    } | overrides
    return S3Backend(**options)


def files_under(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def storage_on(tmp_path: Path, active: str = "local", s3: S3Backend | None = None) -> Storage:
    return Storage({"s3": s3 or s3_backend(), "local": LocalBackend(tmp_path)}, active=active)


# ── Keys ────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("key", ["raw/email/2026-12-03/FB-0001.json", "drops/inapp.json", "exports/US-12.md"])
def test_plain_relative_paths_are_valid_keys(key: str) -> None:
    assert check_key(key) == key


@pytest.mark.parametrize("key", ["", "/etc/passwd", "../secrets", "raw/../../x", "raw//x", "raw/.x", "a\\b"])
def test_keys_that_could_escape_or_collide_are_refused(key: str) -> None:
    with pytest.raises(InvalidKey):
        check_key(key)


# ── local backend (through the async facade) ───────────────────────────────────────────────────────


async def test_local_round_trip(tmp_path: Path) -> None:
    storage = storage_on(tmp_path)
    await storage.put("exports/US-12.md", "# Story\nÉté ✓".encode(), "text/markdown")
    assert await storage.get("exports/US-12.md") == "# Story\nÉté ✓".encode()
    assert files_under(tmp_path) == ["exports/US-12.md"]  # no temporary file left behind


async def test_local_listing_filters_by_prefix_sorts_and_hides_temporaries(tmp_path: Path) -> None:
    storage = storage_on(tmp_path)
    for key in ["raw/plane/b.json", "raw/email/a.json", "drops/x.json"]:
        await storage.put(key, b"{}")
    (tmp_path / "raw" / ".half-written.tmp").write_bytes(b"")

    listed = await storage.list_objects("raw/")

    assert [o.key for o in listed] == ["raw/email/a.json", "raw/plane/b.json"]
    assert all(o.size == 2 and o.modified.tzinfo is UTC for o in listed)
    assert len(await storage.list_objects()) == 3


async def test_local_missing_object_and_idempotent_delete(tmp_path: Path) -> None:
    storage = storage_on(tmp_path)
    with pytest.raises(ObjectNotFound):
        await storage.get("drops/none.json")
    await storage.delete("drops/none.json")  # no error, as in S3
    assert await storage.list_objects("drops/") == []


async def test_invalid_key_never_touches_the_disk(tmp_path: Path) -> None:
    storage = storage_on(tmp_path / "root")
    with pytest.raises(InvalidKey):
        await storage.put("../escaped.txt", b"x")
    assert not (tmp_path / "escaped.txt").exists()


def test_local_health(tmp_path: Path) -> None:
    assert LocalBackend(tmp_path / "new").health() == Health("local", "ok", str(tmp_path / "new"), 0)


# ── s3 backend (botocore Stubber: recorded exchanges, no network) ──────────────────────────────────


def test_s3_client_uses_path_style_and_fast_timeouts() -> None:
    config = s3_backend()._client.meta.config
    assert config.s3 == {"addressing_style": "path"}
    assert (config.connect_timeout, config.read_timeout) == (3.0, 10.0)
    assert config.retries["total_max_attempts"] == 2  # botocore: max_attempts counts retries only
    assert config.request_checksum_calculation == "when_required"


async def test_s3_round_trip_sends_the_expected_requests(tmp_path: Path) -> None:
    s3 = s3_backend()
    body = b'{"id": "FB-0001"}'
    with Stubber(s3._client) as stub:
        stub.add_response(
            "put_object",
            {},
            {"Bucket": BUCKET, "Key": "raw/email/a.json", "Body": body, "ContentType": "application/json"},
        )
        stub.add_response(
            "get_object",
            {"Body": StreamingBody(io.BytesIO(body), len(body))},
            {"Bucket": BUCKET, "Key": "raw/email/a.json"},
        )
        stub.add_response("delete_object", {}, {"Bucket": BUCKET, "Key": "raw/email/a.json"})
        storage = storage_on(tmp_path, "s3", s3)

        await storage.put("raw/email/a.json", body, "application/json")
        assert await storage.get("raw/email/a.json") == body
        await storage.delete("raw/email/a.json")
        stub.assert_no_pending_responses()


async def test_s3_listing_follows_pages_and_sorts(tmp_path: Path) -> None:
    s3 = s3_backend()
    when = datetime(2026, 12, 3, tzinfo=UTC)
    with Stubber(s3._client) as stub:
        stub.add_response(
            "list_objects_v2",
            {
                "Contents": [{"Key": "raw/b.json", "Size": 2, "LastModified": when}],
                "IsTruncated": True,
                "NextContinuationToken": "page-2",
            },
            {"Bucket": BUCKET, "Prefix": "raw/"},
        )
        stub.add_response(
            "list_objects_v2",
            {"Contents": [{"Key": "raw/a.json", "Size": 5, "LastModified": when}], "IsTruncated": False},
            {"Bucket": BUCKET, "Prefix": "raw/", "ContinuationToken": "page-2"},
        )
        listed = await storage_on(tmp_path, "s3", s3).list_objects("raw/")

    assert listed == [StoredObject("raw/a.json", 5, when), StoredObject("raw/b.json", 2, when)]


async def test_s3_missing_key_is_object_not_found(tmp_path: Path) -> None:
    s3 = s3_backend()
    with Stubber(s3._client) as stub:
        stub.add_client_error("get_object", "NoSuchKey", http_status_code=404)
        with pytest.raises(ObjectNotFound):
            await storage_on(tmp_path, "s3", s3).get("drops/none.json")


class _Unreachable:
    """Stands for a boto3 client whose endpoint is down (botocore raises before any HTTP response)."""

    def __getattr__(self, _name: str) -> Any:
        def fail(**_kwargs: Any) -> None:
            raise EndpointConnectionError(endpoint_url="http://silo.test:9000")

        return fail


async def test_s3_connection_failure_is_a_storage_error_without_botocore_leaking(tmp_path: Path) -> None:
    storage = storage_on(tmp_path, "s3", s3_backend(client=_Unreachable()))
    with pytest.raises(StorageError) as raised:
        await storage.put("raw/a.json", b"{}")
    assert not isinstance(raised.value, ObjectNotFound)
    assert "EndpointConnectionError" in str(raised.value)


def test_s3_health_statuses() -> None:
    ok = s3_backend()
    with Stubber(ok._client) as stub:
        stub.add_response("head_bucket", {}, {"Bucket": BUCKET})
        assert ok.health().status == "ok"

    denied = s3_backend()
    with Stubber(denied._client) as stub:
        stub.add_client_error("head_bucket", "403", http_status_code=403)
        report = denied.health()
    assert (report.status, report.error) == ("unreachable", "403 on 'po-copilot'")

    report = s3_backend(secret_access_key="").health()
    assert report.status == "misconfigured"
    assert report.location == "s3://po-copilot at http://silo.test:9000"


# ── facade: runtime switch, best-effort writes, settings ───────────────────────────────────────────


async def test_runtime_switch_changes_where_files_go(tmp_path: Path) -> None:
    storage = storage_on(tmp_path, "s3", s3_backend(client=_Unreachable()))
    with pytest.raises(StorageError):
        await storage.put("exports/US-1.md", b"x")

    storage.set_active("local")
    await storage.put("exports/US-1.md", b"x")
    assert (tmp_path / "exports" / "US-1.md").read_bytes() == b"x"

    with pytest.raises(ValueError, match="expected one of"):
        storage.set_active("r2")


async def test_best_effort_write_logs_and_never_raises(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    down = storage_on(tmp_path, "s3", s3_backend(client=_Unreachable()))
    with caplog.at_level(logging.WARNING, logger="app.core.storage"):
        assert await down.put_best_effort("raw/email/a.json", b"{}") is False
    assert "storage write skipped on s3" in caplog.text

    assert await storage_on(tmp_path).put_best_effort("raw/email/a.json", b"{}") is True


async def test_from_settings_builds_both_backends_and_health_shows_no_secret(tmp_path: Path) -> None:
    settings = Settings(
        storage_backend="local",
        s3_secret_access_key=SecretStr("do-not-print-me"),
        local_storage_dir=tmp_path,
    )
    storage = Storage.from_settings(settings)

    report = await storage.health()

    assert storage.active == "local"
    assert {b["backend"] for b in report["backends"]} == {"s3", "local"}
    assert "do-not-print-me" not in repr(report)


# ── endpoints ───────────────────────────────────────────────────────────────────────────────────────


def test_storage_endpoints(tmp_path: Path) -> None:
    storage = storage_on(tmp_path, "s3", s3_backend(client=_Unreachable()))
    app.dependency_overrides[get_storage] = lambda: storage
    try:
        client = TestClient(app)
        health = client.get("/health/storage").json()
        assert health["active"] == "s3"
        assert {b["backend"]: b["status"] for b in health["backends"]} == {"s3": "unreachable", "local": "ok"}

        assert client.put("/storage/active", json={"backend": "local"}).json() == {"active": "local"}
        assert storage.active == "local"
        assert client.put("/storage/active", json={"backend": "r2"}).status_code == 422
    finally:
        app.dependency_overrides.clear()
