"""`infra/prod/deploy.sh`'s `ship_golden_sets`: the shared sets folder belongs to the API's user after a
switch, so the copy runs as root in the release's own API image (a copy as deployer failed with « Permission
denied » and stopped the deploy of 2026-12-14). The function runs in bash on stubs (`dc_in` records its call,
nothing reaches Docker)."""

import re
import subprocess
from pathlib import Path

from tests.support import paths

DEPLOY = paths.REPO / "infra" / "prod" / "deploy.sh"
STUBS = """
set -euo pipefail
log() { echo "log: $*"; }
die() { echo "die: $*"; exit 1; }
dc_in() { echo "RENE_TAG=$RENE_TAG in=$1" >>"$CALLS"; shift; printf '%s\\n' "$@" >>"$CALLS"; }
"""


def function_source(name: str) -> str:
    found = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", DEPLOY.read_text(), re.M | re.S)
    assert found, f"deploy.sh has no {name}()"
    return found[0]


def test_the_golden_sets_are_copied_as_root_in_the_release_image(tmp_path: Path) -> None:
    calls = tmp_path / "calls"
    release = "/srv/rene/releases/a1b2c3"
    script = STUBS + function_source("ship_golden_sets") + f"ship_golden_sets a1b2c3 {release}\n"
    done = subprocess.run(
        ["bash", "-c", script],
        env={"CALLS": str(calls), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    args = calls.read_text().splitlines()
    # the release's image, not the running one
    assert args[0] == f"RENE_TAG=a1b2c3 in={release}"
    assert args[1:8] == ["run", "--rm", "--no-deps", "-T", "-u", "root", "-v"]
    assert args[8] == f"{release}/evals/assistant/sets:/golden:ro"
    assert args[9] == "copilot-api"
    inner = "\n".join(args[10:])
    # only the golden sets: the console's own stay as they are
    assert 'grep -qx "provider: golden"' in inner
    # and the API can still write its own sets afterwards
    assert "chown -R copilot:copilot /repo/evals/assistant/sets" in inner


def test_activate_ships_the_sets_after_the_images_are_checked() -> None:
    activate = function_source("activate")
    assert activate.index("docker image inspect") < activate.index('ship_golden_sets "$sha" "$release"')
    assert activate.count("ship_golden_sets") == 1
