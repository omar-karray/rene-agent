# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Stack health, read-only. Never prints a secret value (at most "set (N chars)").

  uv run scripts/doctor.py prereqs          tools, Docker memory, port 80          (make prereqs)
  uv run scripts/doctor.py wait [SECONDS]   block until every service is ready     (make wait, default 900 s)
  uv run scripts/doctor.py status           services, URLs, Plane config, .env     (make status)

"Ready" = healthy if the service has a healthcheck, running if not, exit 0 for one-shot jobs (restart: "no").
"""

from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_MEMORY_GB = 12  # Plane + our stack; 16 GB recommended
URLS = [  # (label, Host header, path): everything goes through Traefik on 127.0.0.1:80
    ("René UI", "copilot.localhost", "/"),  # a 302 to /connexion when signed out (ADR-122)
    ("René, no sign-in", "copilot.localhost:8081", "/api/health"),  # the scripts' loopback entry
    ("René API", "copilot.localhost", "/api/health/live"),
    ("Dev console", "copilot.localhost", "/console"),
    ("Mailpit", "mail.localhost", "/"),
    ("Plane", "plane.localhost", "/"),
    ("Plane god-mode", "plane.localhost", "/god-mode/"),
    ("Silo console", "storage.localhost", "/"),
    ("Traefik dashboard", "traefik.localhost", "/dashboard/"),
]
# Keys a human may leave empty for now (filled when the matching task lands), and keys `make bootstrap` fills.
HUMAN_KEYS = {
    "LOCAL_LLM_MODEL",
    "LMSTUDIO_MODEL",
    "MISTRAL_API_KEY",
    "MISTRAL_MODEL",
    "MISTRAL_MODELS",
    "MISTRAL_LAB_MODELS",
    "DEMO_NOW",
}
# Keys whose empty value means a default (ADR-078): the embeddings use the self-hosted LLM's server and key.
DEFAULTED_KEYS = {"EMBEDDINGS_URL", "EMBEDDINGS_API_KEY"}
# The `local` provider's keys were named after LM Studio (ADR-078): a new name left empty is set by its legacy
# twin.
NEW_PREFIX, LEGACY_PREFIX = "LOCAL_LLM_", "LMSTUDIO_"
BOOTSTRAP_KEYS = {"PLANE_API_KEY", "PLANE_WEBHOOK_SECRET"}
GREEN, RED, YELLOW, DIM, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"


def run(*cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, check=False)


def mark(ok: bool | None) -> str:
    return f"{GREEN}ok  {RESET}" if ok else (f"{YELLOW}warn{RESET}" if ok is None else f"{RED}FAIL{RESET}")


# ── services ────────────────────────────────────────────────────────────────────────────────────────────
def services() -> list[dict[str, str]]:
    """One row per declared service: name, kind (oneshot/health/plain), state, ok."""
    cfg = run("docker", "compose", "config", "--format", "json")
    if cfg.returncode != 0:
        sys.exit(f"docker compose config failed:\n{cfg.stderr.strip()}")
    declared = json.loads(cfg.stdout)["services"]
    ps = run("docker", "compose", "ps", "-a", "--format", "json").stdout
    live = {c["Service"]: c for c in (json.loads(line) for line in ps.splitlines() if line.strip())}
    rows = []
    for name, spec in sorted(declared.items()):
        kind = (
            "oneshot" if spec.get("restart") == "no" else ("health" if _has_health(name, spec) else "plain")
        )
        c = live.get(name)
        if c is None:
            state, ok = "not created", False
        elif kind == "oneshot":
            state = f"{c['State']} (exit {c.get('ExitCode', '?')})"
            ok = c["State"] == "exited" and c.get("ExitCode") == 0
        elif kind == "health":
            state = f"{c['State']}, {c.get('Health') or 'no health yet'}"
            ok = c["State"] == "running" and c.get("Health") == "healthy"
        else:
            state, ok = c["State"], c["State"] == "running"
        rows.append({"name": name, "kind": kind, "state": state, "ok": ok})
    return rows


def _has_health(name: str, spec: dict) -> bool:
    if "healthcheck" in spec:
        return not spec["healthcheck"].get("disable", False)
    # healthcheck baked into the image (copilot-api, some Plane images): ask the container itself
    cid = run("docker", "compose", "ps", "-aq", name).stdout.strip()
    if not cid:
        return False
    out = run(
        "docker", "inspect", "--format", "{{json .Config.Healthcheck}}", cid.splitlines()[0]
    ).stdout.strip()
    return out not in ("", "null") and '"NONE"' not in out


def wait(timeout: int) -> int:
    start, last = time.monotonic(), ""
    while True:
        rows = services()
        pending = [r for r in rows if not r["ok"]]
        if not pending:
            print(f"all {len(rows)} services ready in {time.monotonic() - start:.0f}s")
            return 0
        crashed = [r for r in pending if r["kind"] == "oneshot" and "exited" in r["state"]]
        if crashed:
            print_services(rows)
            print(
                f"{RED}one-shot job failed{RESET}: {crashed[0]['name']} (`make logs S={crashed[0]['name']}`)"
            )
            return 1
        elapsed = time.monotonic() - start
        if elapsed > timeout:
            print_services(rows)
            names = " ".join(r["name"] for r in pending)
            print(
                f"{RED}timeout after {timeout}s{RESET}; not ready: {names}\n  next: `make logs S=<service>`"
            )
            return 1
        line = f"waiting ({elapsed:.0f}s/{timeout}s): {len(pending)} not ready: " + " ".join(
            r["name"] for r in pending
        )
        if line.split(": ", 1)[1] != last:
            print(line, flush=True)
            last = line.split(": ", 1)[1]
        time.sleep(5)


def print_services(rows: list[dict[str, str]]) -> None:
    print("Services")
    for r in rows:
        print(f"  {mark(r['ok'])} {r['name']:<15} {DIM}{r['kind']:<8}{RESET} {r['state']}")


# ── URLs, Plane, .env ─────────────────────────────────────────────────────────────────────────────────
def probe(host: str, path: str) -> int:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            return None  # a redirect (e.g. to a sign-in page) already proves the route works

    name, _, port = host.partition(":")
    req = urllib.request.Request(f"http://127.0.0.1:{port or 80}{path}", headers={"Host": name})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return 0


def print_urls() -> bool:
    print("URLs (through Traefik, 127.0.0.1:80)")
    all_ok = True
    for label, host, path in URLS:
        code = probe(host, path)
        ok = 200 <= code < 400
        all_ok &= ok
        url = f"http://{host}{path}"
        print(f"  {mark(ok)} {url:<41} {label:<18} {DIM}HTTP {code or 'unreachable'}{RESET}")
    return all_ok


def read_env() -> dict[str, str]:
    path = ROOT / ".env"
    if not path.exists():
        return {}
    pairs = (line.partition("=") for line in path.read_text().splitlines() if "=" in line and line[:1] != "#")
    return {k.strip(): v.strip() for k, _, v in pairs}


def print_plane(env: dict[str, str]) -> None:
    print("Plane configuration (plane-db)")
    slug = env.get("PLANE_WORKSPACE_SLUG", "cadenza").replace("'", "")
    sql = (
        f"select (select count(*) from workspaces where slug='{slug}' and deleted_at is null),"
        " (select count(*) from api_tokens where is_active and deleted_at is null),"
        f" (select count(*) from webhooks w join workspaces ws on ws.id=w.workspace_id where ws.slug='{slug}'"
        "   and w.url='http://copilot-api:8000/webhooks/plane' and w.deleted_at is null and w.is_active),"
        " (select count(*) from instance_admins),"
        " (select coalesce(max(value),'') from instance_configurations where key='EMAIL_HOST')"
    )
    out = run(
        "docker", "compose", "exec", "-T", "plane-db", "psql", "-U", "plane", "-d", "plane", "-tA", "-c", sql
    )
    if out.returncode != 0:
        print(f"  {mark(False)} plane-db unreachable")
        return
    ws, tokens, hooks, admins, smtp = out.stdout.strip().split("|")
    print(f"  {mark(ws == '1')} workspace '{slug}': {ws}")
    login = env.get("PLANE_ADMIN_EMAIL", "?")
    print(f"  {mark(admins != '0')} instance admins: {admins} {DIM}(login {login}){RESET}")
    print(f"  {mark(tokens != '0')} active API tokens: {tokens}")
    print(f"  {mark(hooks == '1')} active webhooks to copilot-api: {hooks}")
    print(f"  {mark(smtp == 'mailpit')} instance SMTP host: {smtp or 'not set'}")


def print_env(env: dict[str, str]) -> bool:
    print(".env (values never shown)")
    if not env:
        print(f"  {mark(False)} .env missing: run `make env`")
        return False
    ok = True
    for key, value in env.items():
        if value:
            print(f"  {mark(True)} {key:<24} {DIM}set ({len(value)} chars){RESET}")
            continue
        legacy = LEGACY_PREFIX + key.removeprefix(NEW_PREFIX)
        if key.startswith(NEW_PREFIX) and env.get(legacy):
            print(f"  {mark(True)} {key:<24} {DIM}empty: {legacy} sets it{RESET}")
            continue
        if key in DEFAULTED_KEYS:
            print(f"  {mark(True)} {key:<24} {DIM}empty: the self-hosted LLM's (ADR-078){RESET}")
            continue
        state = None if key in HUMAN_KEYS else False
        ok &= state is None
        hint = "filled by `make bootstrap`" if key in BOOTSTRAP_KEYS else "empty (human, see docs/PLAN.md §7)"
        print(f"  {mark(state)} {key:<24} {hint}")
    return ok


def status() -> int:
    rows = services()
    print_services(rows)
    urls_ok = print_urls()
    env = read_env()
    print_plane(env)
    env_ok = print_env(env)
    healthy = all(r["ok"] for r in rows) and urls_ok
    print(f"\nstack: {'ready' if healthy else 'NOT ready'}; .env: {'complete' if env_ok else 'incomplete'}")
    print(
        "Plane login: PLANE_ADMIN_EMAIL / PLANE_ADMIN_PASSWORD in .env (`make plane-password` to change it)"
    )
    return 0 if healthy else 1


# ── prerequisites ─────────────────────────────────────────────────────────────────────────────────────
def prereqs() -> int:
    print("Prerequisites")
    failed = False
    for tool, why in (
        ("docker", "runs the stack"),
        ("uv", "runs scripts and the api tests"),
        ("openssl", "make env"),
    ):
        ok = shutil.which(tool) is not None
        failed |= not ok
        print(f"  {mark(ok)} {tool:<8} {DIM}{why}{RESET}")
    print(f"  {mark(shutil.which('pnpm') is not None or None)} pnpm     {DIM}web lint/dev (optional){RESET}")
    info = run("docker", "info", "--format", "{{.MemTotal}}")
    if info.returncode != 0:
        print(f"  {mark(False)} Docker daemon not reachable: start Docker Desktop")
        return 1
    gb = int(info.stdout.strip() or 0) / 1e9
    mem_ok = gb >= MIN_MEMORY_GB
    print(f"  {mark(mem_ok or None)} Docker memory {gb:.1f} GB {DIM}(≥ 16 GB recommended){RESET}")
    ours = run("docker", "compose", "ps", "-q", "traefik").stdout.strip()
    with socket.socket() as s:
        s.settimeout(1)
        busy = s.connect_ex(("127.0.0.1", 80)) == 0
    port_ok = not busy or bool(ours)
    failed |= not port_ok
    who = "free" if not busy else ("our traefik" if ours else "taken by another program")
    print(f"  {mark(port_ok)} port 127.0.0.1:80 {DIM}{who}{RESET}")
    return 1 if failed else 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        return status()
    if cmd == "wait":
        return wait(int(sys.argv[2]) if len(sys.argv) > 2 else 900)
    if cmd == "prereqs":
        return prereqs()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
