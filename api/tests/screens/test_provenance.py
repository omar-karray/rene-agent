"""Provenance (the « IA » chip): which run, provider, model and prompts wrote a text, read from what is
stored and never guessed. The rules that are not a foreign key, offline."""

from datetime import UTC, datetime, timedelta
from typing import Any

from app.screens.provenance import RunRow, drafting_run, extraction_provenance, generated_by

T0 = datetime(2026, 12, 3, 23, 0, tzinfo=UTC)
DEMO_NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)
MODEL = "google/gemma-4-26b-a4b-qat"


def run(
    id: int,
    graph: str = "analyze",
    *,
    start: int = 0,
    end: int | None = 5,
    provider: str | None = "local",
    model: str | None = MODEL,
    **stats: Any,
) -> RunRow:
    """A run started `start` minutes after T0 and finished `end` minutes after T0 (None: still running)."""
    return RunRow(
        id=id,
        graph=graph,
        provider=provider,
        model=model,
        started_at=T0 + timedelta(minutes=start),
        finished_at=None if end is None else T0 + timedelta(minutes=end),
        stats=stats,
    )


def steps(*nodes: str) -> list[dict[str, Any]]:
    return [{"node": n, "runs": 1, "errors": 0, "seconds": 1.0, "llm_calls": 1} for n in nodes]


def test_no_run_no_provenance_and_a_run_names_itself() -> None:
    assert generated_by(None, ["name_themes"]) is None

    made = generated_by(run(7, end=3), ["name_themes"])
    assert made is not None
    assert made.model_dump() == {
        "provider": "local",
        "model": MODEL,
        "run_id": 7,
        "at": T0 + timedelta(minutes=3),
        "prompts": ["name_themes"],
    }
    unfinished = generated_by(run(8, start=1, end=None), [])
    assert unfinished is not None and unfinished.at == T0 + timedelta(minutes=1)  # started_at, at worst


# ── A story's drafting run ──────────────────────────────────────────────────────────────────────────


def test_the_drafting_run_is_the_last_one_that_drafted_this_story() -> None:
    draft = run(1, "stories", story_id=3, action=None, steps=steps("load_request", "draft", "review"))
    approve = run(2, "stories", story_id=3, action="approve", steps=steps("review", "approve"))
    other = run(3, "stories", story_id=4, steps=steps("draft"))
    assert drafting_run([draft, approve, other], 3) == draft  # approving writes no text

    regenerate = run(4, "stories", story_id=3, steps=steps("review", "draft", "invest_critic"))
    assert drafting_run([draft, approve, regenerate], 3) == regenerate
    assert drafting_run([approve, other], 3) is None
    assert drafting_run([run(5, "stories", story_id=3)], 3) is None  # no step log: nothing to show


# ── A feedback's extraction run ─────────────────────────────────────────────────────────────────────


def test_extraction_comes_from_the_run_whose_window_holds_processed_at() -> None:
    runs = [run(1, start=0, end=5, extracted=40), run(2, start=10, end=12, extracted=1)]

    made = extraction_provenance(T0 + timedelta(minutes=3), runs, None)
    assert made is not None and (made.run_id, made.prompts) == (1, ["read_feedback"])
    made = extraction_provenance(T0 + timedelta(minutes=11), runs, None)
    assert made is not None and made.run_id == 2


def test_outside_every_window_the_last_run_started_before_is_taken() -> None:
    runs = [run(1, start=0, end=5, extracted=40), run(2, start=10, end=12, extracted=1)]
    made = extraction_provenance(T0 + timedelta(minutes=7), runs, None)
    assert made is not None and made.run_id == 1
    assert extraction_provenance(T0 - timedelta(minutes=1), runs, None) is None  # before any run


def test_a_run_that_extracted_nothing_is_never_the_one() -> None:
    runs = [run(1, start=0, end=5, extracted=40), run(2, start=6, end=8, extracted=0)]
    made = extraction_provenance(T0 + timedelta(minutes=7), runs, None)
    assert made is not None and made.run_id == 1
    crashed = run(3, start=9, end=10, error="LLMUnavailable", steps=[])  # no count: it may have saved a chunk
    made = extraction_provenance(T0 + timedelta(minutes=9), [*runs, crashed], None)
    assert made is not None and made.run_id == 3


def test_not_analysed_has_no_provenance() -> None:
    assert extraction_provenance(None, [run(1, extracted=3)], None) is None


def test_a_frozen_demo_clock_cannot_place_a_row_in_time() -> None:
    """Every row reads `DEMO_NOW`: one extracting run is the one; several name their model only, when
    they share it; otherwise nothing."""
    one = [run(1, extracted=42), run(2, start=20, end=21, extracted=0)]
    made = extraction_provenance(DEMO_NOW, one, DEMO_NOW)
    assert made is not None and made.run_id == 1

    two = [run(1, extracted=42), run(2, start=20, end=21, extracted=1)]
    made = extraction_provenance(DEMO_NOW, two, DEMO_NOW)
    assert made is not None
    assert made.model_dump() == {
        "provider": "local",
        "model": MODEL,
        "run_id": None,
        "at": None,
        "prompts": ["read_feedback"],
    }

    mixed = [
        run(1, extracted=42),
        run(2, start=20, end=21, provider="mistral", model="mistral-small", extracted=1),
    ]
    assert extraction_provenance(DEMO_NOW, mixed, DEMO_NOW) is None
    assert extraction_provenance(DEMO_NOW, [], DEMO_NOW) is None
