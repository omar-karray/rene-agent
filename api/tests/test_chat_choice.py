"""The PO's chat choice as the browser keeps it (TC.14): `web/lib/chat-choice.ts`, run under Node.

The web app has no test runner of its own, so the guard sits here, as for the console's graph layouts: the
module is pure (no runtime import), and Node (22.6 and later) runs TypeScript by stripping its types. A value
stored before TC.14 (the bare provider) must still read as that provider with no model; the JSON form keeps a
model; anything else is no choice. Skipped where Node cannot run TypeScript (CI's api job has no Node of its
own); `make lint-web` still type-checks the module."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

MODULE = Path(__file__).resolve().parents[2] / "web/lib/chat-choice.ts"
NODE = shutil.which("node") or ""  # "": no Node, every test skipped


def _node_strips_types() -> bool:
    if not NODE:
        return False
    probe = subprocess.run(
        [NODE, "-p", "process.features.typescript ?? ''"], capture_output=True, text=True, check=False
    )
    return probe.returncode == 0 and probe.stdout.strip() in {"strip", "transform"}


pytestmark = pytest.mark.skipif(not _node_strips_types(), reason="needs Node that runs TypeScript (22.6+)")


def run(expression: str) -> Any:
    """Evaluates `expression` with the module's exports in scope; returns its JSON value."""
    script = f"import * as m from {json.dumps(MODULE.as_uri())};\nconsole.log(JSON.stringify({expression}));"
    out = subprocess.run(
        [NODE, "--no-warnings", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def test_a_value_stored_before_tc14_reads_as_the_provider_alone() -> None:
    assert run('[m.parseChoice("local"), m.parseChoice("mistral")]') == [
        {"provider": "local", "model": None},
        {"provider": "mistral", "model": None},
    ]


def test_the_json_form_keeps_the_model_and_round_trips() -> None:
    choice = {"provider": "mistral", "model": "mistral-small-2603"}
    assert run(f"m.parseChoice(m.serializeChoice({json.dumps(choice)}))") == choice


@pytest.mark.parametrize(
    "stored",
    [None, "", "replay", "claude", "{", "[]", '{"provider":"replay","model":"x"}', '{"model":"x"}'],
)
def test_anything_else_is_no_choice(stored: str | None) -> None:
    assert run(f"m.parseChoice({json.dumps(stored)})") is None


def test_a_menu_value_names_a_provider_and_a_model_that_may_hold_a_colon() -> None:
    assert run('m.parseChoiceValue(m.choiceValue("local", "gemma:2b"))') == {
        "provider": "local",
        "model": "gemma:2b",
    }
    assert run('m.parseChoiceValue("default")') is None
