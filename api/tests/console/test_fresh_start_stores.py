"""The fresh start in storage (`app/console/fresh_start/stores.py`): René's prefixes, named by the code that
writes them, emptied; anything else left; Plane's bucket refused. On the `local` backend, in a temporary
directory (no network)."""

from pathlib import Path

import pytest

from app.console.fresh_start import Refused
from app.console.fresh_start.stores import (
    PLANE_BUCKET,
    RENE_PREFIXES,
    check_bucket,
    clear_backend,
    read_backend,
)
from app.core.storage import PROBE_PREFIX, LocalBackend
from app.ingest.graph import RAW_PREFIX
from app.ingest.normalize import INAPP_PREFIX
from app.stories.delivery.export import EXPORT_PREFIX

KEYS = {
    "drops/inapp/FB-0001.json": True,  # the seed's drop
    "drops/inapp/SIM-GANTT-01.json": True,  # the simulator's sample
    "raw/email/2026-12-03/FB-0002.json": True,
    "exports/stories/story-12.md": True,
    "probe/storage-check-20261214T000000.txt": True,
    "notes/kept-by-hand.txt": False,  # no code of René's writes there: left
}


def test_renes_prefixes_are_the_codes_own() -> None:
    assert RENE_PREFIXES == (INAPP_PREFIX, RAW_PREFIX, EXPORT_PREFIX, PROBE_PREFIX)
    assert all(p.strip("/") for p in RENE_PREFIXES)  # never the empty prefix: that is the whole bucket


def test_renes_prefixes_are_emptied_and_the_rest_left(tmp_path: Path) -> None:
    backend = LocalBackend(tmp_path)
    for key in KEYS:
        backend.put(key, b"x", "text/plain")

    chosen = read_backend(backend)
    assert chosen.status == "ok"
    assert chosen.deleted == 5 and chosen.others == 1
    assert {p: len(o) for p, o in chosen.by_prefix.items()} == {
        INAPP_PREFIX: 2,
        RAW_PREFIX: 1,
        EXPORT_PREFIX: 1,
        PROBE_PREFIX: 1,
    }

    assert clear_backend(backend, chosen) == 5
    assert [o.key for o in backend.list_objects("")] == [k for k, goes in KEYS.items() if not goes]


def test_reading_a_backend_never_creates_its_directory(tmp_path: Path) -> None:
    root = tmp_path / "not-yet"
    chosen = read_backend(LocalBackend(root))
    assert chosen.deleted == 0 and chosen.status == "ok"
    assert not root.exists()


def test_planes_bucket_is_refused() -> None:
    with pytest.raises(Refused):
        check_bucket(PLANE_BUCKET)
    check_bucket("po-copilot")
