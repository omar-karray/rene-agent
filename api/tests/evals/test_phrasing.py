"""The phrasing set (`evals/intent/phrasing.yaml`, rev 2 lane L1.3): the PO's real style, each message with
the action and the skill rev 2 must give it. Checked here offline: the intent eval's own loader reads it, its
labels come from closed lists, it spreads over the actions, and none of its text is copied from the seed."""

import importlib.util
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from app.assistant.memory.focus import Focus
from app.assistant.skills.registry import SKILLS as SHIPPED
from app.assistant.skills.registry import skill_named
from app.assistant.skills.switch import load_skill, skill_to_load
from app.core.yaml_io import safe_load
from tests.support import paths

INTENT = paths.REPO / "evals" / "intent"
PHRASING = INTENT / "phrasing.yaml"
ACTIONS = frozenset(
    {
        "draft_story",
        "edit_story",
        "set_aside_story",
        "delete_story",
        "rename",
        "reprioritize",
        "place",
        "create",
        "release",
        "analyse",
        "reanalyse",
        "exclude",
        "include",
        "merge",
        "move",
        "delete_request",
        "cleanup",
        "create_theme",
        "merge_theme",
        "delete_theme",
        "edit_need",
        "split_need",
        "merge_needs",
        "add_need",
        "delete_need",
        "bug_severity",
        "bug_status",
        "not_a_bug",
        "reclassify",
        "draft_bug_sheet",
        "simulate",
        "point",
        "none",
    }
)
SKILLS = frozenset({"none", "analyser", "organiser", "story", "point"})
WINDOW = 6  # words in a row: a run this long found elsewhere is a copy, not a coincidence


@pytest.fixture(scope="module")
def run() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_intent_run_phrasing", INTENT / "run.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_intent_run_phrasing"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def raw() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = safe_load(PHRASING.read_text(encoding="utf-8"))["cases"]
    return cases


def test_the_intent_eval_reads_the_set_as_it_reads_its_own_cases(run: ModuleType) -> None:
    cases = run.load_cases(PHRASING)  # the loader refuses a kind off its list, a case with no why
    assert len(cases) >= 40
    assert all(len(c.why) > 30 for c in cases)


def test_every_case_has_an_action_and_a_skill_from_the_closed_lists(raw: list[dict[str, Any]]) -> None:
    assert {c["action"] for c in raw} <= ACTIONS and {c["skill"] for c in raw} <= SKILLS
    actions = Counter(c["action"] for c in raw)
    # The beta's failures weigh most: stories, the base proposals, the analysis; questions as controls.
    assert actions["draft_story"] >= 5 and actions["none"] >= 5
    assert min(actions[a] for a in ("rename", "reprioritize", "place", "create", "release", "analyse")) >= 3
    assert len(actions) >= 25  # spread over the actions, not piled on a few
    # A base action loads no skill (plan rule 4); a question loads nothing.
    base = {"rename", "reprioritize", "create", "release", "exclude", "include", "simulate", "point", "none"}
    assert all(c["skill"] == "none" for c in raw if c["action"] in base)


def _words(text: str) -> list[str]:
    """Lower case, accents and punctuation dropped: « Crée-moi » and « cree moi » compare equal."""
    bare = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", bare)


def _sources() -> Iterator[Path]:
    yield from (p for p in sorted((paths.REPO / "seed").rglob("*")) if p.is_file())
    yield INTENT / "cases.yaml"
    yield paths.API / "app" / "prompts" / "read_intent.md"


def test_no_message_is_copied_from_the_seed_the_intent_cases_or_the_prompt(raw: list[dict[str, Any]]) -> None:
    texts = [c["message"] for c in raw] + [c["before"] for c in raw if c.get("before")]
    runs: dict[str, str] = {}
    for text in texts:
        words = _words(text)
        size = min(WINDOW, len(words))
        for start in range(len(words) - size + 1):
            runs[" ".join(words[start : start + size])] = text
    found: dict[str, list[str]] = {}
    for path in _sources():
        try:
            body = " " + " ".join(_words(path.read_text(encoding="utf-8"))) + " "
        except UnicodeDecodeError:
            continue  # a binary file holds no message
        for run, text in runs.items():
            if f" {run} " in body:
                found.setdefault(text, []).append(str(path.relative_to(paths.REPO)))
    assert found == {}


# ── The skill column, replayed offline with each case's labelled read (rev 2 L6.2) ────────────────────


def test_the_skill_column_replays_with_the_labelled_reads(run: ModuleType, raw: list[dict[str, Any]]) -> None:
    """Each case read as labelled (its kind, its action as the router names it, high confidence), the objects
    code resolved (`designated`), the analysis active before when its `before` is `/analyser`: the skill the
    thread is in after the message is the set's `skill` label, every case's. Layer 5's trigger (kind and
    object types) passed 32 of the 48 cases then; the action passes them all, the 4 organise cases of rev 2
    layer 4b (lane O) and the story skill's (« Rédiger les stories » ships in 4b, `skills/story/`), a bug's
    sheet's among them (ADR-123: `draft_bug_sheet` is the router's `draft_story`, the layer 4b join). Since
    read_intent v10 a need corrected and a bug decided load « Organiser les demandes », unless the analysis
    is active: it corrects needs itself, and stays."""
    labels = {c["id"]: c["skill"] for c in raw}
    missed = []
    for case in run.load_cases(PHRASING):
        before = Focus(skill="analyser") if str(case.before or "").startswith("/analyser") else Focus()
        named = [r.type for r in case.designated]
        active = skill_named(before.skill)
        loaded = skill_to_load(case.expected_action, True, named, SHIPPED.values(), active)
        after, _ = load_skill(before, loaded)
        if (after.skill or "none") != labels[case.id]:
            missed.append(case.id)
    assert missed == []
    assert sum(c["skill"] == "story" for c in raw) == 19  # 14 stories, 5 bug sheets
    # 66, the 8 bug cases of rev 2 layer 4b (`bs-*`), and 3 of read_intent v10 (a need, two bugs' decisions)
    assert len(raw) == 77
