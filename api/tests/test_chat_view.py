"""René's thread as the panel lays it out: `web/lib/chat-view.ts`, run under Node, as `test_mention` runs
`mention.ts`.

The module is pure (type imports only). Consecutive tool calls of one turn are one block; a chip's words come
from the tools' `labels` (code), the latest winning; a key an answer writes outside a link becomes a link to
itself when the API checked it, so the panel draws it as a chip. Skipped where Node cannot run TypeScript;
`make lint-web` still type-checks the module."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

MODULE = Path(__file__).resolve().parents[2] / "web/lib/chat-view.ts"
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


def tool(turn: int, ident: str, labels: dict[str, str] | None = None) -> dict[str, Any]:
    summary = {"count": 1, "ids": {}, **({"labels": labels} if labels else {})}
    return {"kind": "tool", "turn": turn, "id": ident, "name": "get_object", "args": {}, "summary": summary}


def user(turn: int) -> dict[str, Any]:
    return {"kind": "user", "turn": turn, "text": "?", "at": None}


def answer(turn: int) -> dict[str, Any]:
    return {"kind": "answer", "turn": turn, "text": "!", "refs": [], "fallback": False, "at": None}


def test_consecutive_tool_calls_of_a_turn_are_one_block() -> None:
    entries = [user(1), tool(1, "a"), tool(1, "b"), tool(1, "c"), answer(1), user(2), tool(2, "d"), answer(2)]
    laid = run(f"m.segments({json.dumps(entries)})")
    shape = [
        (s["kind"], [t["id"] for t in s["tools"]] if s["kind"] == "tools" else s["entry"]["kind"])
        for s in laid
    ]
    assert shape == [
        ("entry", "user"),
        ("tools", ["a", "b", "c"]),
        ("entry", "answer"),
        ("entry", "user"),
        ("tools", ["d"]),
        ("entry", "answer"),
    ]


def test_tool_calls_of_two_turns_are_two_blocks_even_side_by_side() -> None:
    laid = run(f"m.segments({json.dumps([tool(1, 'a'), tool(2, 'b')])})")
    assert [s["turn"] for s in laid] == [1, 2]


def test_a_chip_s_words_come_from_the_tools_labels_the_latest_winning() -> None:
    entries = [
        tool(1, "a", {"request:11": "Export Gantt"}),
        tool(1, "b", {"request:11": "Export Gantt PDF", "theme:1": "Exports"}),
        tool(1, "c"),  # no labels: an older thread
    ]
    labels = run(f"Object.fromEntries(m.threadLabels({json.dumps(entries)}))")
    assert labels == {"request:11": "Export Gantt PDF", "theme:1": "Exports"}
    one = run(f'm.labelOf(m.threadLabels({json.dumps(entries)}), {{"type": "theme", "id": 1}})')
    assert one == "Exports"


def link_keys(text: str, *keys: str) -> str:
    return run(f"m.linkKeys({json.dumps(text)}, new Set({json.dumps(list(keys))}))")


def test_a_checked_key_written_in_the_text_becomes_a_link_to_itself() -> None:
    assert link_keys("REQ-34 est en tête, devant REQ-12.", "REQ-34", "REQ-12") == (
        "[REQ-34](REQ-34) est en tête, devant [REQ-12](REQ-12)."
    )


def test_links_code_spans_and_unchecked_keys_stay_as_written() -> None:
    text = "Voir [SSO SAML](REQ-12), `REQ-12`, REQ-99 et XREQ-12."
    assert link_keys(text, "REQ-12") == text
