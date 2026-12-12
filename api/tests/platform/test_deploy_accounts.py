"""`infra/prod/deploy.sh`'s `accounts_ready` (ADR-122, the security review of 2026-12-12): Authelia's users
file is imported once, marked so on success, and left in place for a rollback to v2.0.0-beta.1. The function
runs in bash on stubs (`dc_in` records its calls, nothing reaches Docker)."""

import re
import subprocess
from pathlib import Path

from tests.support import paths

DEPLOY = paths.REPO / "infra" / "prod" / "deploy.sh"
STUBS = """
set -euo pipefail
log() { echo "log: $*"; }
die() { echo "die: $*"; exit 1; }
dc_in() {
  shift
  echo "$*" >>"$RENE_SHARED/calls"
  if [[ " $* " == *" import - "* ]]; then cat >/dev/null; [[ -z "${FAIL_IMPORT:-}" ]]; fi
}
"""


def accounts_ready(shared: Path, fail_import: bool = False) -> subprocess.CompletedProcess[str]:
    source = DEPLOY.read_text()
    function = re.search(r"^accounts_ready\(\) \{\n.*?^\}\n", source, re.M | re.S)
    assert function, "deploy.sh has no accounts_ready()"
    script = STUBS + function[0] + 'accounts_ready a1b2c3 "$RENE_SHARED/release"\n'
    env = {
        "RENE_SHARED": str(shared),
        "PATH": "/usr/bin:/bin",
        **({"FAIL_IMPORT": "1"} if fail_import else {}),
    }
    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=False)


def calls(shared: Path) -> list[str]:
    path = shared / "calls"
    return path.read_text().splitlines() if path.exists() else []


def test_the_users_file_is_imported_once_then_marked_and_kept_for_a_rollback(tmp_path: Path) -> None:
    users = tmp_path / "authelia" / "users.yml"
    users.parent.mkdir()
    users.write_text("users: {}\n")
    first = accounts_ready(tmp_path)
    assert first.returncode == 0, first.stdout + first.stderr
    assert [c for c in calls(tmp_path) if " import - " in f" {c} "] == [
        "run --rm --no-deps -T copilot-api python -m app.auth.accounts import -"
    ]
    assert users.exists()  # beta.1's Authelia mounts it: a rollback still signs people in
    assert len(list(users.parent.glob("users.yml.imported-*"))) == 1

    again = accounts_ready(tmp_path)
    assert again.returncode == 0 and "imported already" in again.stdout + again.stderr
    assert sum(" import - " in f" {c} " for c in calls(tmp_path)) == 1  # not a second time
    assert calls(tmp_path)[-1].endswith("accounts check")  # the admin check runs every time


def test_a_failed_import_stops_the_deploy_and_leaves_no_mark(tmp_path: Path) -> None:
    users = tmp_path / "authelia" / "users.yml"
    users.parent.mkdir()
    users.write_text("users: {}\n")
    failed = accounts_ready(tmp_path, fail_import=True)
    assert failed.returncode != 0
    assert not list(users.parent.glob("users.yml.imported-*"))  # the next deploy tries again
    assert not any(c.endswith("accounts check") for c in calls(tmp_path))


def test_no_users_file_imports_nothing(tmp_path: Path) -> None:
    done = accounts_ready(tmp_path)
    assert done.returncode == 0 and calls(tmp_path) == [
        "run --rm --no-deps -T copilot-api python -m app.auth.accounts check"
    ]
