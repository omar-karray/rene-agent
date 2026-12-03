# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Configure everything the running stack needs after boot, idempotently (`make bootstrap`).

Today that is Plane (instance admin, workspace, API token, webhook to copilot-api, SMTP -> Mailpit), done by
`infra/plane/bootstrap_plane.py` inside plane-api. This script feeds it the .env values, writes back the two
values Plane generates (PLANE_API_KEY, PLANE_WEBHOOK_SECRET) into .env ONLY when they are empty, reloads
copilot-api so it sees them, then checks the result end to end through Traefik.
Secrets travel through stdin and memory only: never argv, never printed.

Usage: uv run scripts/bootstrap.py [--plane-only]
  --plane-only   configure Plane and .env, skip the copilot-api reload and edge checks (from-zero tests)
Env: ENV_FILE (default ./.env); COMPOSE_PROJECT_NAME / COMPOSE_FILE are honoured by docker compose itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = Path(os.environ.get("ENV_FILE", ROOT / ".env"))
CONTAINER_SCRIPT = ROOT / "infra" / "plane" / "bootstrap_plane.py"
RESULT_MARK = "@@BOOTSTRAP_RESULT@@ "
WEBHOOK_URL = "http://copilot-api:8000/webhooks/plane"
REQUIRED = ["PLANE_ADMIN_EMAIL", "PLANE_ADMIN_PASSWORD", "PLANE_WORKSPACE_SLUG", "PLANE_EMAIL_FROM"]


def die(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def read_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        die(f"{ENV_FILE} not found: run `make env` first.")
    values: dict[str, str] = {}
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def fill_env(updates: dict[str, str]) -> list[str]:
    """Write values for keys EMPTY in .env (append if absent). A value already set is never touched."""
    lines = ENV_FILE.read_text().splitlines()
    filled: list[str] = []
    for key, value in updates.items():
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                if line == f"{key}=":
                    lines[i] = f"{key}={value}"
                    filled.append(key)
                break
        else:
            lines.append(f"{key}={value}")
            filled.append(key)
    if filled:
        ENV_FILE.write_text("\n".join(lines) + "\n")
    return filled


def compose(*args: str, stdin: str | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", *args], input=stdin, capture_output=True, text=True, check=check, cwd=ROOT
    )


def health(service: str) -> str:
    out = compose("ps", "--format", "json", service, check=False).stdout.strip()
    if not out:
        return "not running"
    info = json.loads(out.splitlines()[0])
    return info.get("Health") or info.get("State", "?")


def wait_healthy(service: str, timeout: int = 120) -> None:
    deadline = time.monotonic() + timeout
    while (state := health(service)) != "healthy":
        if time.monotonic() > deadline:
            die(f"{service} is '{state}' after {timeout}s: see `make logs S={service}`.")
        time.sleep(2)


def http(url: str, host: str, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers={"Host": host, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except OSError as exc:
        return 0, str(exc).encode()


def configure_plane(env: dict[str, str]) -> dict[str, str]:
    print("Plane (inside plane-api):")
    if health("plane-api") != "healthy":
        die("plane-api is not healthy yet: run `make up` then `make wait`.")
    config = {
        "admin_email": env["PLANE_ADMIN_EMAIL"],
        "admin_password": env["PLANE_ADMIN_PASSWORD"],
        "admin_first_name": "Admin",
        "workspace_slug": env["PLANE_WORKSPACE_SLUG"],
        "workspace_name": env.get("PLANE_WORKSPACE_NAME") or "Cadenza",
        "api_key": env.get("PLANE_API_KEY", ""),
        "webhook_url": WEBHOOK_URL,
        "webhook_secret": env.get("PLANE_WEBHOOK_SECRET", ""),
        "smtp_host": "mailpit",
        "smtp_port": 1025,
        "email_from": f"Plane Cadenza <{env['PLANE_EMAIL_FROM']}>",
    }
    program = f"CONFIG = {config!r}\n" + CONTAINER_SCRIPT.read_text()
    run = compose(
        "exec",
        "-T",
        "plane-api",
        "python",
        "manage.py",
        "shell",
        "--no-imports",
        "-v",
        "0",
        stdin=program,
        check=False,
    )
    result: dict[str, str] | None = None
    for line in run.stdout.splitlines():
        if line.startswith(RESULT_MARK):
            result = json.loads(line[len(RESULT_MARK) :])
        else:
            print(line)
    if run.returncode != 0 or result is None:
        # stderr is Django's traceback (no secrets: CONFIG travels on stdin, tracebacks show code lines only)
        print(run.stderr.strip()[-3000:], file=sys.stderr)
        die("Plane bootstrap failed (nothing was committed: it runs in one transaction).")
    return result


def reload_api_and_check(env: dict[str, str]) -> None:
    print("copilot-api:")
    # Recreated only if its configuration changed (e.g. a value just written to .env); otherwise a no-op.
    compose("up", "-d", "--no-deps", "copilot-api")
    wait_healthy("copilot-api")
    probe = (
        "import hashlib,os;"
        "print(hashlib.sha256(os.environ.get('PLANE_WEBHOOK_SECRET','').encode()).hexdigest())"
    )
    seen = compose("exec", "-T", "copilot-api", "python", "-c", probe).stdout.strip()
    expected = hashlib.sha256(env["PLANE_WEBHOOK_SECRET"].encode()).hexdigest()
    if seen != expected:
        die(
            "copilot-api does not see PLANE_WEBHOOK_SECRET from .env: run `docker compose up -d copilot-api`."
        )
    print("  ok         running, webhook secret loaded")

    print("Edge checks (through Traefik):")
    code, body = http(
        "http://127.0.0.1/api/v1/users/me/", "plane.localhost", {"X-API-Key": env["PLANE_API_KEY"]}
    )
    if code != 200:
        die(f"Plane API rejected PLANE_API_KEY (HTTP {code}).")
    print(f"  ok         Plane API key works (user {json.loads(body).get('email')})")
    # Liveness, not readiness: setup must not fail because the Mac mini (the local model) is off.
    code, _ = http("http://127.0.0.1/api/health/live", "copilot.localhost")
    if code != 200:
        die(f"copilot-api /health/live answered HTTP {code} through Traefik.")
    print("  ok         copilot-api /health/live")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--plane-only", action="store_true", help="skip the copilot-api reload and edge checks"
    )
    args = parser.parse_args()

    env = read_env()
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        die(f"empty in .env: {', '.join(missing)}. Run `make env` (it adds new keys from .env.example).")

    result = configure_plane(env)
    filled = fill_env({"PLANE_API_KEY": result["api_key"], "PLANE_WEBHOOK_SECRET": result["webhook_secret"]})
    for key in filled:
        print(f"  wrote      {key} to .env ({len(result[key.removeprefix('PLANE_').lower()])} chars)")
    env = read_env()
    for key, value in (
        ("PLANE_API_KEY", result["api_key"]),
        ("PLANE_WEBHOOK_SECRET", result["webhook_secret"]),
    ):
        if env.get(key) != value:  # cannot happen: Plane registers the .env value when one is set
            die(f"{key} in .env differs from Plane's value.")

    if not args.plane_only:
        reload_api_and_check(env)
    print("bootstrap: done")


if __name__ == "__main__":
    main()
