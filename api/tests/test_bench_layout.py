"""The question workbench's layout and conversation switch as the browser keeps them (TC.17):
`web/app/console/questions/bench-layout.ts`, run under Node, as `test_chat_choice` runs `chat-choice.ts`.

The module is pure (no runtime import). A stored layout reads back field by field: a share out of range is
clamped, an unreadable one falls back to the default, and anything that is not a layout is the default.
Folding a chat unfolds the other, so one chat always stays in view; the questions fold on their own. The
conversation switch reads « conversation » or falls back to « alone ». Skipped where Node cannot run
TypeScript; `make lint-web` still type-checks the module."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

MODULE = Path(__file__).resolve().parents[2] / "web/app/console/questions/bench-layout.ts"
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


DEFAULT = {"split": 0.55, "stack": 0.5, "questionsFolded": False, "chatFolded": None}


def test_a_stored_layout_reads_back_as_written() -> None:
    layout = {"split": 0.4, "stack": 0.3, "questionsFolded": True, "chatFolded": "b"}
    assert run(f"m.parseLayout({json.dumps(json.dumps(layout))})") == layout
    assert run("m.parseLayout(null)") == DEFAULT == run("m.DEFAULT_LAYOUT")


@pytest.mark.parametrize("stored", ["", "{", "[]", "null", "42", '"layout"'])
def test_anything_that_is_not_a_layout_is_the_default(stored: str) -> None:
    assert run(f"m.parseLayout({json.dumps(stored)})") == DEFAULT


def test_each_field_falls_back_on_its_own() -> None:
    stored = {"split": 2, "stack": "half", "questionsFolded": "yes", "chatFolded": "c"}
    assert run(f"m.parseLayout({json.dumps(json.dumps(stored))})") == {
        "split": 0.75,  # clamped to the max
        "stack": 0.5,  # unreadable: the default
        "questionsFolded": False,
        "chatFolded": None,
    }
    assert run(f"m.parseLayout({json.dumps(json.dumps({'split': -1}))}).split") == 0.25


def test_folding_a_chat_unfolds_the_other_and_the_questions_fold_on_their_own() -> None:
    folded_a = run('m.toggleFold(m.DEFAULT_LAYOUT, "a")')
    assert folded_a["chatFolded"] == "a"
    assert run(f'm.toggleFold({json.dumps(folded_a)}, "b").chatFolded') == "b"  # A comes back
    assert run(f'm.toggleFold({json.dumps(folded_a)}, "a").chatFolded') is None
    both = run(f'm.toggleFold({json.dumps(folded_a)}, "questions")')
    assert (both["questionsFolded"], both["chatFolded"]) == (True, "a")


@pytest.mark.parametrize(
    ("stored", "mode"),
    [
        ('"conversation"', "conversation"),
        ('"alone"', "alone"),
        (None, "alone"),
        ("{", "alone"),
        ('"x"', "alone"),
    ],
)
def test_the_conversation_switch_reads_back_or_is_off(stored: str | None, mode: str) -> None:
    assert run(f"m.parseMode({json.dumps(stored)})") == mode
