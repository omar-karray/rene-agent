"""René's `@` picker as the composer reads it: `web/lib/mention.ts`, run under Node, as `test_bench_layout`
runs `bench-layout.ts`.

The module is pure (no runtime import). An `@` opens the picker at the start of a line or after a space, never
inside a word (an e-mail address); a space typed since closes it. Picking replaces the whole word the caret is
in with the key and one space, and puts the caret after it. Skipped where Node cannot run TypeScript;
`make lint-web` still type-checks the module."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

MODULE = Path(__file__).resolve().parents[2] / "web/lib/mention.ts"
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


def mention_at(text: str, caret: int | None = None) -> Any:
    at = len(text) if caret is None else caret
    return run(f"m.mentionAt({json.dumps(text)}, {at})")


@pytest.mark.parametrize(
    ("text", "mention"),
    [
        ("@", {"start": 0, "end": 1, "query": ""}),
        ("@req", {"start": 0, "end": 4, "query": "req"}),
        ("compare @REQ-1", {"start": 8, "end": 14, "query": "REQ-1"}),
        ("first line\n@thème", {"start": 11, "end": 17, "query": "thème"}),
    ],
)
def test_an_at_sign_at_a_line_start_or_after_a_space_opens_a_mention(text: str, mention: Any) -> None:
    assert mention_at(text) == mention


@pytest.mark.parametrize(
    "text",
    ["", "no mention", "write to po@cadenza.example", "@export done", "@@", "@" + "x" * 41],
)
def test_no_mention_inside_a_word_after_a_space_or_past_the_cap(text: str) -> None:
    assert mention_at(text) is None


def test_the_query_stops_at_the_caret_the_word_goes_on_after_it() -> None:
    assert mention_at("see @REQ-12 now", 8) == {"start": 4, "end": 11, "query": "REQ"}


def test_picking_writes_the_key_and_one_space_with_the_caret_after_it() -> None:
    picked = run('m.insertKey("compare @req", m.mentionAt("compare @req", 12), "REQ-12")')
    assert picked == {"text": "compare REQ-12 ", "caret": 15}


def test_picking_inside_a_sentence_replaces_the_whole_word_and_keeps_the_space_after() -> None:
    text = "is @REQ-1x linked?"
    picked = run(f'm.insertKey({json.dumps(text)}, m.mentionAt({json.dumps(text)}, 7), "REQ-12")')
    assert picked == {"text": "is REQ-12 linked?", "caret": 10}
