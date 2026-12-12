"""The Makefile's account targets (ADR-122, the security review of 2026-12-12): ACCOUNT is checked against the
username's characters before anything runs, and every value reaches the container as one argument, as typed,
never spliced into the shell line. `docker` is a stub on PATH that records its arguments: nothing runs."""

import os
import stat
import subprocess
from pathlib import Path

import pytest

from tests.support import paths

STUB = """#!/bin/sh
for arg in "$@"; do printf '%s\\0' "$arg"; done >>"$CALLS"
"""


def make(tmp_path: Path, *argv: str) -> tuple[int, list[list[str]]]:
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir(exist_ok=True)
    docker.write_text(STUB)
    docker.chmod(docker.stat().st_mode | stat.S_IEXEC)
    calls = tmp_path / "calls"
    env = {**os.environ, "PATH": f"{docker.parent}:{os.environ['PATH']}", "CALLS": str(calls)}
    done = subprocess.run(
        ["make", "--no-print-directory", "-C", str(paths.REPO), *argv],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    recorded = calls.read_text().split("\0")[:-1] if calls.exists() else []
    return done.returncode, [recorded] if recorded else []


@pytest.mark.parametrize("target", ["user-add", "user-passwd", "user-unlock"])
@pytest.mark.parametrize("account", ["", "two words", "a;id", "$(id)", "a" * 65, "é"])
def test_a_bad_account_stops_before_docker(tmp_path: Path, target: str, account: str) -> None:
    status, calls = make(tmp_path, target, f"ACCOUNT={account}")
    assert status != 0 and calls == []


def test_every_value_reaches_the_container_as_one_argument_as_typed(tmp_path: Path) -> None:
    name = 'O\'Brien "Jo" $(id) `id` $HOME & echo hi'
    status, calls = make(
        tmp_path, "user-add", "ACCOUNT=new.one", "GROUP=admins", f"NAME={name}", "EMAIL=jo@example.invalid"
    )
    assert status == 0
    assert calls == [
        [
            "compose",
            "exec",
            "copilot-api",
            "python",
            "-m",
            "app.auth.accounts",
            "add",
            "new.one",
            "--group",
            "admins",
            "--name",
            name,
            "--email",
            "jo@example.invalid",
        ]
    ]


def test_unlock_names_the_account_alone(tmp_path: Path) -> None:
    assert make(tmp_path, "user-unlock", "ACCOUNT=owner@example.invalid")[1] == [
        [
            "compose",
            "exec",
            "-T",
            "copilot-api",
            "python",
            "-m",
            "app.auth.accounts",
            "unlock",
            "owner@example.invalid",
        ]
    ]
