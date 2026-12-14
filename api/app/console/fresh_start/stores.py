"""Storage and Mailpit at a fresh start.

**Storage**: René's prefixes are emptied, each named by the code that writes it, so a renamed prefix follows:
the in-app drops (the seed's, the simulator's and the generator's samples alike, `drops/inapp/`), the raw
copies ingest keeps (`raw/`), the approved stories' Markdown exports (`exports/stories`) and the storage
check's probe (`probe/`). An object under any other prefix is counted and left. Both backends are cleared
(`s3`: René's bucket on silo; `local`: the API's directory), since the API can switch between them at runtime.
Plane's own bucket (`uploads`) is never touched: René's client only holds its own bucket, and a configuration
that names Plane's is refused.

**Mailpit**: every message goes (the customer e-mails, Plane's own notifications); the seed sends the
customer e-mails again.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.console.fresh_start import Refused
from app.core.storage import PROBE_PREFIX, Backend, StorageError, StoredObject
from app.ingest.graph import RAW_PREFIX
from app.ingest.normalize import INAPP_PREFIX
from app.stories.delivery.export import EXPORT_PREFIX

RENE_PREFIXES: tuple[str, ...] = (INAPP_PREFIX, RAW_PREFIX, EXPORT_PREFIX, PROBE_PREFIX)
PLANE_BUCKET = "uploads"  # Plane's attachments, in the same silo (docs/DEPLOY.md « Storage »)


@dataclass(frozen=True)
class BackendSelection:
    """One backend's objects: René's, by prefix, and the others (left). A backend that does not answer is
    listed with its status and nothing to delete."""

    backend: str
    location: str
    by_prefix: dict[str, tuple[StoredObject, ...]]
    others: int
    status: str = "ok"

    @property
    def deleted(self) -> int:
        return sum(len(objects) for objects in self.by_prefix.values())


def prefix_of(key: str) -> str | None:
    """The René prefix a key falls under, or None."""
    return next((p for p in RENE_PREFIXES if key.startswith(p)), None)


def select_objects(backend: str, location: str, objects: Sequence[StoredObject]) -> BackendSelection:
    """Pure: the objects sorted by René's prefixes."""
    by_prefix: dict[str, list[StoredObject]] = {p: [] for p in RENE_PREFIXES}
    others = 0
    for o in objects:
        if (prefix := prefix_of(o.key)) is None:
            others += 1
        else:
            by_prefix[prefix].append(o)
    return BackendSelection(backend, location, {p: tuple(o) for p, o in by_prefix.items()}, others)


def check_bucket(bucket: str) -> None:
    """Refuses a configuration where René's bucket is Plane's."""
    if bucket == PLANE_BUCKET:
        raise Refused(f"S3_BUCKET is {PLANE_BUCKET!r}, Plane's bucket: the fresh start never touches it")


def read_backend(backend: Backend) -> BackendSelection:
    """Synchronous, like the backends (the caller runs it in a thread). A listing only: no health probe,
    which would create the local directory."""
    location = str(getattr(backend, "location", backend.name))
    try:
        objects = backend.list_objects("")
    except StorageError as e:
        return BackendSelection(backend.name, location, {}, 0, status=f"unreachable ({e})")
    return select_objects(backend.name, location, objects)


def clear_backend(backend: Backend, chosen: BackendSelection) -> int:
    """Deletes René's objects of one backend; returns how many."""
    keys = [o.key for objects in chosen.by_prefix.values() for o in objects]
    for key in keys:
        backend.delete(key)
    return len(keys)
