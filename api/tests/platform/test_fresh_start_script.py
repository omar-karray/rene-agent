"""`infra/prod/fresh-start.sh`'s own steps, in bash on stubs (`dc` and `env_get` answer what the case needs,
nothing reaches Docker): the clock check, and the question sets the console wrote moved aside, golden ones
kept. The move runs as root in the API image on the server (the sets folder is the API user's): the `dc run`
stub records its arguments and runs the container's shell here, `/assistant` mapped to the temp folder."""

import re
import subprocess
from pathlib import Path

from tests.support import paths

SCRIPT = paths.REPO / "infra" / "prod" / "fresh-start.sh"
STUBS = r"""
set -euo pipefail
log() { echo "log: $*"; }
die() { echo "die: $*"; exit 1; }
env_get() { echo "${FILE_DEMO_NOW:-}"; }
dc() {
  if [[ "$1" != run ]]; then printf %s "${RUNNING_DEMO_NOW:-}"; return; fi
  echo "$*" >>"$RENE_SHARED/dc-run"
  local a=("$@") i=0
  while [[ "${a[i]}" != -c ]]; do i=$((i + 1)); done
  bash -c "${a[i + 1]//\/assistant/$RENE_SHARED/evals/assistant}" "${a[@]:i+2}"
}
SETS=$RENE_SHARED/evals/assistant/sets
"""


def run(shared: Path, functions: list[str], call: str, **env: str) -> subprocess.CompletedProcess[str]:
    source = SCRIPT.read_text()
    bodies = []
    for name in functions:
        found = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", source, re.M | re.S)
        assert found, f"fresh-start.sh has no {name}()"
        bodies.append(found[0])
    script = STUBS + "".join(bodies) + call + "\n"
    environment = {"RENE_SHARED": str(shared), "PATH": "/usr/bin:/bin", **env}
    return subprocess.run(
        ["bash", "-c", script], env=environment, capture_output=True, text=True, check=False
    )


def test_the_running_apis_clock_must_be_the_env_files() -> None:
    when = "2026-12-15T09:00:00+01:00"
    same = run(
        Path("/nonexistent"), ["clock_problem"], "clock_problem", FILE_DEMO_NOW=when, RUNNING_DEMO_NOW=when
    )
    assert same.returncode == 0 and same.stdout == "", same.stdout + same.stderr
    differ = run(Path("/nonexistent"), ["clock_problem"], "clock_problem", FILE_DEMO_NOW=when)
    assert f"DEMO_NOW is '{when}' in .env but '' in the running API" in differ.stdout
    assert "docker compose up -d copilot-api" in differ.stdout


def test_the_consoles_question_sets_are_moved_aside_and_the_golden_ones_kept(tmp_path: Path) -> None:
    sets = tmp_path / "evals" / "assistant" / "sets"
    (sets / "Thèmes clés").mkdir(parents=True)
    (sets / "Vide").mkdir()
    (sets / "qs-20261207-235000-740D.yaml").write_text("set: qs-20261207-235000-740D\nprovider: golden\n")
    (sets / "qs-20261211-100041-5175.yaml").write_text("set: qs-20261211-100041-5175\nprovider: local\n")
    (sets / "Thèmes clés" / "qs-20261214-085229-C16B.yaml").write_text("provider: mistral\n")

    done = run(tmp_path, ["console_sets", "move_sets_aside"], "move_sets_aside")
    assert done.returncode == 0, done.stdout + done.stderr
    assert sorted(p.name for p in sets.rglob("*")) == [
        "qs-20261207-235000-740D.yaml"
    ]  # folders emptied, gone
    [aside] = tmp_path.glob("evals/assistant/sets-before-fresh-start-*")
    assert sorted(str(p.relative_to(aside)) for p in aside.rglob("*.yaml")) == [
        "Thèmes clés/qs-20261214-085229-C16B.yaml",
        "qs-20261211-100041-5175.yaml",
    ]
    assert "moved aside: 2" in done.stdout
    # as root, in the API image, the whole assistant folder mounted (deployer cannot write the API user's)
    call = (tmp_path / "dc-run").read_text().splitlines()[0]  # the shell script follows on the next lines
    mount = f"{tmp_path}/evals/assistant:/assistant"
    assert call.startswith(f"run --rm --no-deps -T -u root -v {mount} copilot-api sh -c")


def test_no_sets_folder_is_nothing_to_move(tmp_path: Path) -> None:
    done = run(tmp_path, ["console_sets", "move_sets_aside"], "move_sets_aside")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "none to move aside" in done.stdout


def test_the_confirmation_reaches_the_prompt_after_a_docker_call() -> None:
    """A docker compose exec forwards stdin to the container: it must read /dev/null, or it swallows the line
    piped in (`echo "fresh start" | … run`, 2026-12-14) and the run stops before its first step."""
    source = SCRIPT.read_text()
    bodies = [
        re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", source, re.M | re.S)
        or re.search(rf"^{name}\(\) \{{.*?\}}\n", source, re.M)
        for name in ("api", "confirm")
    ]
    assert all(bodies), "fresh-start.sh has no api() or confirm()"
    eating_dc = 'dc() { cat >/dev/null; }\nCONFIRMATION="fresh start"\n'
    script = STUBS + eating_dc + "".join(b[0] for b in bodies if b) + "api app.x; confirm; echo confirmed\n"
    done = subprocess.run(
        ["bash", "-c", script],
        input="fresh start\n",
        env={"RENE_SHARED": "/nonexistent", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0 and "confirmed" in done.stdout, done.stdout + done.stderr
    empty = subprocess.run(
        ["bash", "-c", script],
        input="",
        env={"RENE_SHARED": "/nonexistent", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert empty.returncode == 1 and "aborted: nothing was changed" in empty.stdout
