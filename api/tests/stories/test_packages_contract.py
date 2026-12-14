"""TV.1's contract, offline (ADR-089): what W1's builders build against, checked before a line of it is built.

1. René's draft-story tool (`app/assistant/tools/live.py`, `writes/story.py`) keeps working when S2 swaps v1's
   story graph for v2's: `start_story`'s signature, `StoryOutcome`'s and `StoryRow`'s v1 fields, `Status`,
   `NotAStory`, `RequestNotFound`, and `evidence_ids` as feedback ids. The v1 shapes are pinned here as data,
   so the pin outlives v1's files (W3).
2. The packages `app/prioritization/` and `app/stories/`: every module imports and says what it is; every
   `views.py` model builds from a sample and round-trips through JSON; every store Protocol has its in-memory
   fake (`tests/prioritization/support/fakes.py`, `tests/stories/support/fakes.py`) and its real
   implementation, with the same methods, parameters and async-ness. Each check walks every module, model or
   store once and names the offenders.
"""

import importlib
import inspect
import pkgutil
import types
import typing
from datetime import UTC, datetime
from typing import Any, Literal, get_args, get_origin

import annotated_types
from pydantic import BaseModel

import app.prioritization
import app.stories
from app.bugs.lane import SqlBugDecisions
from app.connectors.plane import PlaneClient
from app.core.storage import Storage
from app.prioritization import context as prioritization_context
from app.prioritization import views as prioritization_views
from app.prioritization.bug_states import SqlBugStates
from app.prioritization.evidence import store as evidence_store
from app.prioritization.judging import store as judgment_store
from app.prioritization.overrides import store as override_store
from app.stories import store as stories_store
from app.stories import views as stories_views
from app.stories.basis import store as basis_store
from app.stories.delivery import export as stories_export
from app.stories.delivery import plane as stories_plane
from app.stories.estimation.scale import Estimate
from app.stories.graphs import runner
from app.stories.model import UserStory
from app.stories.review.invest import INVEST_KEYS, InvestVerdict
from tests.prioritization.support import fakes as prioritization_fakes
from tests.stories.support import fakes as stories_fakes

PACKAGES = (app.prioritization, app.stories)

# ── 1. René's draft-story contract ──────────────────────────────────────────────────────────────────

# v1's `StoryOutcome` (`app/graphs/stories.py` at 886b45c): v2's keeps every field with the same type.
V1_STORY_OUTCOME = {
    "run_id": "int",
    "story_id": "int",
    "thread_id": "str",
    "status": "Literal['draft', 'approved', 'pushed', 'set_aside']",  # ADR-127 (0038), was `rejected`
    "waiting": "bool",
    "story": "UserStory",
    "invest": "Optional[InvestVerdict]",
    "invest_failure": "Optional[str]",
    "estimate": "Optional[Estimate]",
    "estimate_failure": "Optional[str]",
    "plane_issue_id": "Optional[str]",
    "plane_ref": "Optional[str]",
    "export_key": "Optional[str]",
    "generated_by": "Optional[GeneratedBy]",
}
# v1's `StoryRow` (`app/graphs/stories_store.py` at 886b45c).
V1_STORY_ROW = {
    "id": "int",
    "request_id": "int",
    "thread_id": "str",
    "title": "str",
    "status": "Literal['draft', 'approved', 'pushed', 'set_aside']",  # ADR-127 (0038), was `rejected`
    "points": "Optional[int]",
    "invest_passed": "Optional[bool]",
    "plane_issue_id": "Optional[str]",
}


def shape(annotation: Any) -> str:
    """A type as a stable string, whatever module the class lives in (`Optional[X]` for `X | None`)."""
    if isinstance(annotation, type) and not get_args(annotation):
        return annotation.__name__
    origin, args = get_origin(annotation), get_args(annotation)
    if origin is Literal:
        return f"Literal[{', '.join(repr(a) for a in args)}]"
    if origin in (typing.Union, types.UnionType):
        arms = [a for a in args if a is not type(None)]
        inner = shape(arms[0]) if len(arms) == 1 else f"Union[{', '.join(shape(a) for a in arms)}]"
        return f"Optional[{inner}]" if len(arms) < len(args) else inner
    return repr(annotation)


def fields_of(model: type[BaseModel]) -> dict[str, str]:
    return {name: shape(info.annotation) for name, info in model.model_fields.items()}


def test_start_story_keeps_v1s_signature() -> None:
    params = inspect.signature(runner.start_story).parameters
    # v1's call still works: rev 2 added one keyword with its default (ADR-114, several stories per request)
    assert list(params) == ["context", "request_id", "another", "watchers"]
    assert params["another"].kind is inspect.Parameter.KEYWORD_ONLY and params["another"].default is False
    assert params["request_id"].annotation is int
    assert params["watchers"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["watchers"].default == ()
    assert inspect.iscoroutinefunction(runner.start_story)
    assert inspect.signature(runner.start_story).return_annotation is stories_views.StoryOutcome


def test_story_outcome_and_story_row_keep_v1s_fields() -> None:
    outcome, row = fields_of(stories_views.StoryOutcome), fields_of(stories_store.StoryRow)
    assert {name: outcome.get(name) for name in V1_STORY_OUTCOME} == V1_STORY_OUTCOME
    assert {name: row.get(name) for name in V1_STORY_ROW} == V1_STORY_ROW
    # v2's additions are optional: a v1 caller that never sets them still builds both
    for model, v1 in ((stories_views.StoryOutcome, V1_STORY_OUTCOME), (stories_store.StoryRow, V1_STORY_ROW)):
        added = set(model.model_fields) - set(v1)
        assert all(not model.model_fields[name].is_required() for name in added), model.__name__


def test_status_and_the_errors_rene_catches_keep_v1s_shapes() -> None:
    assert get_args(stories_store.Status) == ("draft", "approved", "pushed", "set_aside")  # ADR-127
    assert issubclass(stories_store.RequestNotFound, LookupError)
    assert issubclass(stories_store.NotAStory, ValueError)


def test_evidence_ids_are_feedback_ids() -> None:
    """René reads `int(i) for i in story.evidence_ids` and opens each as a feedback (`live.py`)."""
    assert shape(UserStory.model_fields["evidence_ids"].annotation) == repr(tuple[str, ...])
    story = UserStory.model_validate(sample(UserStory) | {"evidence_ids": ["412", "87"]})
    assert tuple(int(i) for i in story.evidence_ids) == (412, 87)


# ── 2. The skeletons ────────────────────────────────────────────────────────────────────────────────


def modules() -> list[str]:
    names: list[str] = []
    for package in PACKAGES:
        names.append(package.__name__)
        names += [m.name for m in pkgutil.walk_packages(package.__path__, f"{package.__name__}.")]
    return sorted(names)


def test_every_module_imports_and_says_what_it_is() -> None:
    undocumented = [name for name in modules() if not (importlib.import_module(name).__doc__ or "").strip()]
    assert undocumented == []


# A sample of each `views.py` model, built from its annotations: the first arm of a union, the first value of
# a Literal, the bounds a field declares. A new view that cannot build from a sample fails here. Code's
# results whose validators hold a rule (the six INVEST criteria in order, the split above 13 points) get a
# valid one.
KNOWN: dict[Any, dict[str, Any]] = {
    InvestVerdict: {
        "passed": True,
        "revisions": 0,
        "prompt": "invest_critic v2",
        "criteria": [{"key": key, "level": "ok", "reason": "Critère tenu."} for key in INVEST_KEYS],
    },
    Estimate: {
        "points": 3,
        "rationale": "Comparable à la référence.",
        "prompt": "estimate_story v1",
        "references_shown": [],
        "comparisons": [],
        "drivers": [],
        "split_suggested": False,
    },
}


def _value(annotation: Any, metadata: list[Any]) -> Any:
    origin, args = get_origin(annotation), get_args(annotation)
    if origin is typing.Annotated:
        return _value(args[0], [*metadata, *args[1:]])
    if origin in (typing.Union, types.UnionType):
        return _value(next(a for a in args if a is not type(None)), metadata)
    if origin is Literal:
        return args[0]
    if annotation in KNOWN:
        return KNOWN[annotation]
    if origin in (list, tuple, set):
        item = args[0] if args else Any
        size = max([getattr(m, "min_length", 0) for m in metadata] + [1])
        return [_value(item, []) for _ in range(size)]
    if origin is dict:
        return {_value(args[0], []): _value(args[1], [])}
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return sample(annotation)
    if annotation is bool:
        return True
    if annotation in (int, float):
        lows = [m.ge for m in metadata if isinstance(m, annotated_types.Ge)]
        lows += [m.gt + 1 for m in metadata if isinstance(m, annotated_types.Gt)]
        return annotation(max(lows, default=1))
    if annotation is str:
        size = max([getattr(m, "min_length", 0) or 0 for m in metadata] + [1])
        return ("Texte d'exemple. " * size)[: max(size, 16)]
    if annotation is datetime:
        return datetime(2026, 12, 10, 18, 0, tzinfo=UTC)
    if annotation is Any:
        return "x"
    raise AssertionError(f"no sample for {annotation!r}: extend `_value`")


def sample(model: type[BaseModel]) -> dict[str, Any]:
    return {name: _value(info.annotation, list(info.metadata)) for name, info in model.model_fields.items()}


def view_models() -> list[type[BaseModel]]:
    return [
        cls
        for module in (prioritization_views, stories_views)
        for cls in vars(module).values()
        if isinstance(cls, type) and issubclass(cls, BaseModel) and cls.__module__ == module.__name__
    ]


def test_every_view_builds_from_a_sample_and_round_trips() -> None:
    broken = []
    for model in view_models():
        built = model.model_validate(sample(model))
        if model.model_validate_json(built.model_dump_json()) != built:
            broken.append(f"{model.__module__}.{model.__name__}: no round trip")
        if model.model_json_schema()["title"] != model.__name__:  # FastAPI can document it
            broken.append(f"{model.__module__}.{model.__name__}: schema title")
    assert broken == []


# Each store Protocol, its in-memory fake and the class that implements it for real.
PROTOCOLS: list[tuple[type, type, type]] = [
    (
        prioritization_context.RunStore,
        prioritization_fakes.MemoryRunStore,
        prioritization_context.SqlRunStore,
    ),
    (evidence_store.EvidenceStore, prioritization_fakes.MemoryEvidenceStore, evidence_store.SqlEvidenceStore),
    (judgment_store.JudgmentStore, prioritization_fakes.MemoryJudgmentStore, judgment_store.SqlJudgmentStore),
    (override_store.OverrideStore, prioritization_fakes.MemoryOverrideStore, override_store.SqlOverrideStore),
    (stories_store.StoriesStore, stories_fakes.MemoryStoriesStore, stories_store.SqlStoriesStore),
    (basis_store.BasisStore, stories_fakes.MemoryBasisStore, basis_store.SqlBasisStore),
    (stories_plane.PlanePort, stories_fakes.FakePlane, PlaneClient),
    (stories_export.ExportSink, stories_fakes.MemoryExports, Storage),
    # Rev 2 layer 4b (ADR-123): the plan's bug lane decisions, read from `app/bugs/lane.py`.
    (
        prioritization_context.BugDecisionReader,
        prioritization_fakes.MemoryBugDecisions,
        SqlBugDecisions,
    ),
    # Rev 2, Priorisation's bugs view: each bug's status and sheet (`app/prioritization/bug_states.py`).
    (prioritization_context.BugStateReader, prioritization_fakes.MemoryBugStates, SqlBugStates),
]


def test_every_protocol_of_the_two_packages_has_a_fake() -> None:
    declared = {
        cls
        for name in modules()
        for cls in vars(importlib.import_module(name)).values()
        if isinstance(cls, type)
        and getattr(cls, "_is_protocol", False)
        and cls.__module__ == name
        and cls is not typing.Protocol
    }
    assert declared == {protocol for protocol, _, _ in PROTOCOLS}


def members(protocol: type) -> list[str]:
    return [name for name, value in vars(protocol).items() if callable(value) and not name.startswith("_")]


def same_call(expected: Any, actual: Any) -> bool:
    """Same async-ness, same parameters in the same order, with the same kinds, defaulted alike."""

    def key(fn: Any) -> list[tuple[str, Any, bool]]:
        return [
            (p.name, p.kind, p.default is not inspect.Parameter.empty)
            for p in inspect.signature(fn).parameters.values()
        ]

    return inspect.iscoroutinefunction(expected) == inspect.iscoroutinefunction(actual) and key(
        expected
    ) == key(actual)


def test_fakes_and_real_stores_keep_their_protocols_methods() -> None:
    broken = []
    for protocol, fake, real in PROTOCOLS:
        if not members(protocol):
            broken.append(f"{protocol.__name__}: no method")
        for name in members(protocol):
            for implementation in (fake, real):
                method = getattr(implementation, name, None)
                if method is None:
                    broken.append(f"{protocol.__name__}: {implementation.__name__}.{name} is missing")
                elif not same_call(getattr(protocol, name), method):
                    broken.append(f"{protocol.__name__}: {implementation.__name__}.{name} differs")
    assert broken == []
