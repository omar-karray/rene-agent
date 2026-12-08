"""The themes eval and the threshold sweep (ADR-069, plan §5.4 and §6): pure scoring against gold topics, and
`evals/analysis/themes.py` (what `make eval-analysis` and `make sweep-themes` run) on a tiny world, offline.

The world: requests on a circle (`at(degrees)`). The Spart AI family (two topics) near 0°, the Discord family
(one topic, two requests) near 120°, a how-to near 240° (not a topic: left out of every share)."""

import importlib.util
import json
import math
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from app.analysis.themes.evaluation import (
    ALARM_FROM,
    distances,
    family,
    plateau,
    rand_index,
    score_themes,
    sweep,
)
from app.analysis.themes.model import UnthemedRequest
from app.core.embeddings import Vector

THEMES_PY = Path(__file__).resolve().parents[2] / "evals" / "analysis" / "themes.py"


def at(degrees: float) -> Vector:
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0]


def request(id: int, degrees: float, *feedback: int, kind: str = "feature") -> UnthemedRequest:
    return UnthemedRequest(id, kind, f"demande {id}", "", at(degrees), tuple(feedback))


REQUESTS = [
    request(1, 0, 10, 11),
    request(2, 8, 12, kind="bug"),
    request(3, 120, 20, 21),
    request(4, 126, 22),
    request(5, 240, 30),
]
TOPIC_OF = {
    10: "spart_ai_slow",
    11: "spart_ai_slow",
    12: "spart_ai_wrong_answers",
    20: "discord_silent",
    21: "discord_silent",
    22: "discord_silent",
    30: "howto",
}


def test_a_family_is_the_topic_key_up_to_its_first_underscore() -> None:
    assert [family(t) for t in ("spart_ai_slow", "discord_silent", "sso_saml", "praise")] == [
        "spart",
        "discord",
        "sso",
        "praise",
    ]


def test_themes_matching_the_families_score_whole_and_pure() -> None:
    themes = {"TH-1": REQUESTS[:2], "TH-2": REQUESTS[2:4]}
    scores = score_themes(themes, REQUESTS[4:], TOPIC_OF)
    assert (scores.themes, scores.themed_requests, scores.unthemed_requests) == (2, 4, 1)
    assert (scores.requests_per_theme, scores.largest_theme, scores.single_request_themes) == (2.0, 2, 0)
    assert scores.mixed_kind_themes == 1  # the Spart AI bug beside its feature
    assert not scores.oversized  # four requests: too few for the alarm
    assert scores.family_purity == 1.0 and scores.topic_purity == pytest.approx(5 / 6, abs=1e-3)
    assert [(f.family, f.topics, f.feedback, f.theme) for f in scores.families] == [
        ("discord", 1, 3, "TH-2"),
        ("spart", 2, 3, "TH-1"),
    ]
    assert scores.families_recovered == 2 and [f.family for f in scores.multi_topic_families] == ["spart"]
    assert scores.split_topics == ()


def test_one_theme_for_everything_is_impure_and_a_split_family_is_not_recovered() -> None:
    merged = score_themes({"TH-1": REQUESTS[:4]}, [], TOPIC_OF)
    assert merged.family_purity == 0.5 and merged.families_recovered == 0

    split = score_themes({"TH-1": REQUESTS[:1], "TH-2": REQUESTS[1:2], "TH-3": REQUESTS[2:4]}, [], TOPIC_OF)
    spart = next(f for f in split.families if f.family == "spart")
    assert (spart.theme, spart.recall, spart.purity, spart.recovered) == ("TH-1", 0.667, 1.0, False)
    assert split.single_request_themes == 2


def test_the_rand_index_counts_pairs_together_or_apart_in_both() -> None:
    a = {"x": REQUESTS[:2], "y": REQUESTS[2:4]}
    assert rand_index(a, a, [1, 2, 3, 4, 5]) == 1.0
    b = {"x": REQUESTS[:4]}
    # pairs (1,3) (1,4) (2,3) (2,4) differ among 10
    assert rand_index(a, b, [1, 2, 3, 4, 5]) == 0.6


def test_the_sweep_finds_the_plateau_where_the_families_are_whole_and_pure() -> None:
    points = sweep(REQUESTS, TOPIC_OF, [0.001, 0.05, 0.3, 1.6])
    recovered = [p.scores.families_recovered for p in points]
    assert recovered == [0, 2, 2, 0]  # too tight: every request alone; too wide: the families merge
    assert [p.scores.themes for p in points] == [0, 2, 2, 1]
    assert all(0 <= p.incremental_agreement <= 1 for p in points)
    assert plateau(points) == (0.05, 0.3)
    assert distances(0.2, 0.25, 0.01) == [0.2, 0.21, 0.22, 0.23, 0.24, 0.25]


# ── `evals/analysis/themes.py` ──────────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def runner() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_analysis_themes", THEMES_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_analysis_themes"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def world(runner: ModuleType) -> object:
    return runner.World(
        requests=REQUESTS,
        theme_of={1: 7, 2: 7, 3: 8, 4: 8},
        labels={7: "Spart AI", 8: "Discord", 9: "Un thème v1"},
        topic_of=TOPIC_OF,
    )


def test_score_reads_the_saved_themes_and_names_them_in_the_report(runner: ModuleType) -> None:
    body = runner.measure_themes(world(runner))
    assert body["scores"]["themes"] == 2 and body["scores"]["families_recovered"] == 2
    assert body["labels"] == {"TH-7": "Spart AI", "TH-8": "Discord"}
    json.dumps(body)  # what the make target keeps
    text = runner.render({"at": "2026-12-08T09:00:00+00:00", **body})
    assert text.startswith("## Themes\n") and "| spart | 2 | 3 | TH-7 « Spart AI » | 100 % | 100 % |" in text


def test_sweep_reports_each_distance_and_the_plateau(runner: ModuleType) -> None:
    body = runner.measure_sweep(world(runner), [0.05, 0.3, 1.6])
    assert [p["families_recovered"] for p in body["points"]] == [2, 2, 0]
    assert body["plateau"] == (0.05, 0.3)
    text = runner.render(json.loads(json.dumps(body)))
    assert "| 0.30 | 2 | 1 | 2.0 | 100 % |" in text and "Plateau: 0.05 to 0.30." in text


def test_the_report_keeps_the_other_sections_and_replaces_its_own(runner: ModuleType) -> None:
    old = "# Analysis v2 eval\n\n## Requests\n\nkept\n\n## Themes\n\nold\n\n## Backlog\n\nkept too\n"
    new = runner.with_section(old, "## Themes\n\nnew\n")
    assert new == "# Analysis v2 eval\n\n## Requests\n\nkept\n\n## Themes\n\nnew\n\n## Backlog\n\nkept too\n"
    assert runner.with_section("", "## Themes\n\nnew\n") == "# Analysis v2 eval\n\n## Themes\n\nnew\n"
    assert runner.with_section("# Report\n", "## Themes\n\nx\n") == "# Report\n\n## Themes\n\nx\n"


def test_one_theme_holding_most_requests_raises_the_alarm() -> None:
    """2026-12-07: at THEME_DISTANCE 0.45, one theme held 62 of 63 requests."""
    many = [replace(r, id=r.id + 100 * k) for k in range(3) for r in REQUESTS]
    assert len(many) >= ALARM_FROM
    one = score_themes({"TH-1": many}, [], TOPIC_OF)
    spread = score_themes({f"TH-{i}": many[i : i + 3] for i in range(0, len(many), 3)}, [], TOPIC_OF)
    assert one.oversized and not spread.oversized
