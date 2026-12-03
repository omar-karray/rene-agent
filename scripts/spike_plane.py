# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.28"]
# ///
"""Spike S1: prove what PO Copilot needs from Plane v1.5.1, against the running stack.

Run: `uv run scripts/spike_plane.py` (reads PLANE_API_KEY / PLANE_WORKSPACE_SLUG from .env).
Checks: auth · project with intake · work item · comment · intake item · backdating (created_at) ·
rate-limit headers · webhook delivery to copilot-api. Idempotent: reuses the project `SPIKE`.
Goes through Traefik on 127.0.0.1 with Host headers, so no /etc/hosts entry is needed.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
EDGE = "http://127.0.0.1"
PROJECT_IDENTIFIER = "SPIKE"
BACKDATE = datetime.now(UTC).replace(microsecond=0) - timedelta(days=40)

results: list[tuple[str, bool, str]] = []


def env() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}", flush=True)


def same_day(iso: str | None, target: datetime) -> bool:
    return bool(iso) and datetime.fromisoformat(str(iso)).date() == target.date()


def main() -> int:
    cfg = env()
    key, slug = (
        cfg.get("PLANE_API_KEY", ""),
        cfg.get("PLANE_WORKSPACE_SLUG", "cadenza"),
    )
    if not key:
        print("PLANE_API_KEY is empty in .env: create one in Plane (see docs/PLANE.md) first.")
        return 2

    plane = httpx.Client(
        base_url=f"{EDGE}/api/v1",
        headers={"Host": "plane.localhost", "X-API-Key": key},
        timeout=30,
    )
    copilot = httpx.Client(base_url=f"{EDGE}/api", headers={"Host": "copilot.localhost"}, timeout=10)
    ws = f"/workspaces/{slug}"

    # 1. auth
    me = plane.get("/users/me/")
    record(
        "auth (API key)",
        me.status_code == 200,
        f"HTTP {me.status_code} {me.json().get('email', '')}",
    )
    if me.status_code != 200:
        return 1

    # 2. project with intake enabled
    projects = plane.get(f"{ws}/projects/").json()
    items = projects.get("results", projects) if isinstance(projects, dict) else projects
    project = next((p for p in items if p.get("identifier") == PROJECT_IDENTIFIER), None)
    if project is None:
        r = plane.post(
            f"{ws}/projects/",
            json={"name": "Spike S1", "identifier": PROJECT_IDENTIFIER},
        )
        project = r.json()
        record("create project", r.status_code == 201, f"HTTP {r.status_code}")
    pid = project["id"]
    r = plane.patch(f"{ws}/projects/{pid}/", json={"intake_view": True})
    record(
        "enable intake on project",
        r.status_code == 200 and r.json().get("intake_view") is True,
        f"HTTP {r.status_code} intake_view={r.json().get('intake_view')}",
    )

    # 3. work item, backdated, with an external id (idempotency handle for push_to_plane, D12)
    stamp = datetime.now(UTC).strftime("%H%M%S")
    r = plane.post(
        f"{ws}/projects/{pid}/work-items/",
        json={
            "name": f"[spike {stamp}] Export Gantt en PDF",
            "description_html": "<p>Créé par le spike S1.</p>",
            "created_at": BACKDATE.isoformat(),
            "external_source": "po-copilot",
            "external_id": f"spike-{stamp}",
        },
    )
    item = r.json()
    record(
        "create work item (/work-items/)",
        r.status_code == 201,
        f"HTTP {r.status_code} id={item.get('id')}",
    )
    item_id = item.get("id")
    record(
        "backdate work item created_at",
        same_day(item.get("created_at"), BACKDATE),
        f"sent {BACKDATE.date()} got {str(item.get('created_at'))[:10]}",
    )
    dup = plane.post(
        f"{ws}/projects/{pid}/work-items/",
        json={
            "name": "dup",
            "external_source": "po-copilot",
            "external_id": f"spike-{stamp}",
        },
    )
    record(
        "duplicate external_id rejected",
        dup.status_code == 409,
        f"HTTP {dup.status_code}",
    )

    # 4. comment, backdated
    r = plane.post(
        f"{ws}/projects/{pid}/work-items/{item_id}/comments/",
        json={
            "comment_html": "<p>Client Acme : on en a besoin pour le comité.</p>",
            "created_at": BACKDATE.isoformat(),
        },
    )
    comment = r.json()
    record("create comment", r.status_code == 201, f"HTTP {r.status_code}")
    record(
        "backdate comment created_at",
        same_day(comment.get("created_at"), BACKDATE),
        f"sent {BACKDATE.date()} got {str(comment.get('created_at'))[:10]}",
    )

    # 5. intake item
    r = plane.post(
        f"{ws}/projects/{pid}/intake-issues/",
        json={
            "issue": {
                "name": f"[spike {stamp}] L'app Android ne notifie plus",
                "description_html": "<p>Ticket client (spike).</p>",
            }
        },
    )
    intake = r.json()
    record(
        "create intake item (/intake-issues/)",
        r.status_code == 201,
        f"HTTP {r.status_code}",
    )
    listed = plane.get(f"{ws}/projects/{pid}/intake-issues/")
    record(
        "list intake items",
        listed.status_code == 200,
        f"HTTP {listed.status_code} count={listed.json().get('total_count', '?')}",
    )
    _ = intake

    # 6. rate limit: headers + a short burst
    t0 = time.monotonic()
    statuses = [plane.get("/users/me/") for _ in range(20)]
    elapsed = time.monotonic() - t0
    rl = {k: v for k, v in statuses[-1].headers.items() if "ratelimit" in k.lower()}
    record(
        "rate limit (20-call burst)",
        all(s.status_code == 200 for s in statuses),
        f"{elapsed:.1f}s, last headers {rl or 'none'}",
    )

    # 7. webhook delivery (needs the webhook created in Plane's UI, see docs/PLANE.md)
    deadline = time.monotonic() + 30
    seen: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        resp = copilot.get("/debug/webhooks")
        if resp.status_code != 200:  # copilot-api still starting behind Traefik: retry
            time.sleep(2)
            continue
        seen = [d for d in resp.json() if d.get("item_id") == item_id]
        if seen:
            break
        time.sleep(2)
    record(
        "webhook reached copilot-api",
        bool(seen),
        f"{seen[0]['event']}/{seen[0]['action']} signed={seen[0]['signed']}" if seen else "nothing in 30 s",
    )

    failed = [name for name, ok, _ in results if not ok]
    print(
        f"\n{len(results) - len(failed)}/{len(results)} checks passed"
        + (f"; failed: {failed}" if failed else "")
    )
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
