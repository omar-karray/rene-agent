"""The themes of analysis v2 measured on the live data, no model call (ADR-069, plan §5.4 and §6).

    python /repo/evals/analysis/themes.py score     # in copilot-api: JSON on stdout, progress on stderr
    python /repo/evals/analysis/themes.py sweep
    cd api && PYTHONPATH=. uv run python ../evals/analysis/themes.py report ../evals/runs/<file>.json
                                                        # on the host: its section of evals/analysis/report.md

`make eval-analysis` (score) and `make sweep-themes` (sweep) run the first two inside copilot-api, where the
database and Plane are at hand, keep the JSON under `evals/runs/`, then render it on the host. The console's
Utilities page launches the same command. Each run is recorded in the `eval_run` table (kinds
`analysis.themes`, `analysis.sweep`, TC.32); nothing else is written to the database or to Plane.

- **What is read.** Every request with a centroid (analysis v2's), with the feedback behind its needs and its
  theme; each feedback traced back to its dataset id (`e2e/labels.dataset_id`, Plane's seed tags for intake
  and comments) and so to its gold topic (`seed/labels.json`).
- **score**: the saved themes, scored by `themes/evaluation.score_themes`: count, requests per theme, the
  family and topic purity, each family's best theme, the topics split across themes.
- **sweep**: `THEME_DISTANCE` from 0.20 to 0.70 by 0.01 (`--start`, `--stop`, `--step`), every request
  grouped from zero at each value and scored the same way, with the incremental replay's agreement (ADR-041),
  then the plateau. Run it on the owner's first full analysis, before the themes are judged: it reads the
  request centroids, not the themes.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPORT = HERE / "report.md"
SECTION = "## Themes"

# The app is importable here: in the container (`PYTHONPATH=/app`) and on the host (`cd api`, `PYTHONPATH=.`).
from app.analysis.themes.evaluation import (  # noqa: E402
    SWEEP_FROM,
    SWEEP_STEP,
    SWEEP_TO,
    ThemeScores,
    distances,
    plateau,
    score_themes,
    sweep,
)
from app.analysis.themes.group import (  # noqa: E402
    MIN_FEEDBACK,
    MIN_REQUESTS,
    THEME_ATTACH_SIMILARITY,
    THEME_DISTANCE,
)
from app.analysis.themes.model import UnthemedRequest  # noqa: E402


def log(message: str) -> None:
    print(f"  {message}", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class World:
    requests: list[UnthemedRequest]  # every request with a centroid (`UnthemedRequest` is the grouping input)
    theme_of: dict[int, int]  # request id → its theme, for the themed ones
    labels: dict[int, str]  # theme id → its shown label
    topic_of: dict[int, str]  # feedback id → gold topic, for the feedback traced to the dataset


def constants() -> dict[str, float]:
    return {
        "THEME_DISTANCE": THEME_DISTANCE,
        "THEME_ATTACH_SIMILARITY": THEME_ATTACH_SIMILARITY,
        "MIN_REQUESTS": MIN_REQUESTS,
        "MIN_FEEDBACK": MIN_FEEDBACK,
    }


# ── What the database holds (in copilot-api only) ───────────────────────────────────────────────────


async def load_world() -> World:  # pragma: no cover - the database and Plane: run by the lead
    from sqlalchemy import select

    from app.changes.shown import request_title, theme_label
    from app.core.settings import get_settings
    from app.db.models import CustomerRequest, Feedback, FeedbackNeed, Theme
    from app.db.session import get_sessionmaker
    from app.e2e.labels import dataset_id, load_labels
    from app.e2e.stack import plane_refs

    settings = get_settings()
    labels = load_labels(settings.repo_dir / "seed")
    refs = await plane_refs(settings)
    async with get_sessionmaker()() as session:
        requests = (
            await session.execute(
                select(
                    CustomerRequest.id,
                    CustomerRequest.kind,
                    request_title(),
                    CustomerRequest.description,
                    CustomerRequest.centroid,
                    CustomerRequest.theme_id,
                )
                .where(CustomerRequest.centroid.is_not(None))
                .order_by(CustomerRequest.id)
            )
        ).tuples()
        feedback: dict[int, set[int]] = defaultdict(set)
        for request_id, feedback_id in (
            await session.execute(
                select(FeedbackNeed.request_id, FeedbackNeed.feedback_id).where(
                    FeedbackNeed.request_id.is_not(None)
                )
            )
        ).tuples():
            if request_id is not None:
                feedback[request_id].add(feedback_id)
        sources = (await session.execute(select(Feedback.id, Feedback.channel, Feedback.source_ref))).tuples()
        themes = (await session.execute(select(Theme.id, theme_label()))).tuples()
        rows = list(requests)
        topic_of = {
            i: labels[ds].theme
            for i, channel, ref in sources
            if (ds := dataset_id(str(channel), ref, refs.feedback)) is not None and ds in labels
        }
        theme_labels = {t: label for t, label in themes}
    world = World(
        requests=[
            UnthemedRequest(
                id=i,
                kind=str(kind),
                title=title,
                description=description,
                centroid=[float(x) for x in centroid],
                feedback_ids=tuple(sorted(feedback[i])),
            )
            for i, kind, title, description, centroid, _ in rows
            if centroid is not None
        ],
        theme_of={i: t for i, *_, t in rows if t is not None},
        labels=theme_labels,
        topic_of=topic_of,
    )
    log(f"{len(world.requests)} requests, {len(world.theme_of)} themed, {len(topic_of)} feedback traced")
    return world


# ── Measures (pure over a World: tested offline) ────────────────────────────────────────────────────


def scores_json(scores: ThemeScores) -> dict[str, Any]:
    body = asdict(scores)
    body["families_recovered"] = scores.families_recovered
    body["oversized"] = scores.oversized
    return body


def measure_themes(world: World) -> dict[str, Any]:
    """The saved themes, scored."""
    by_id = {r.id: r for r in world.requests}
    themes: dict[str, list[UnthemedRequest]] = defaultdict(list)
    for request_id, theme_id in sorted(world.theme_of.items()):
        themes[f"TH-{theme_id}"].append(by_id[request_id])
    unthemed = [r for r in world.requests if r.id not in world.theme_of]
    scores = score_themes(themes, unthemed, world.topic_of)
    return {
        "measure": "themes",
        "constants": constants(),
        "traced": len(world.topic_of),
        "labels": {f"TH-{t}": label for t, label in sorted(world.labels.items()) if f"TH-{t}" in themes},
        "scores": scores_json(scores),
    }


def measure_sweep(world: World, over: Sequence[float]) -> dict[str, Any]:
    """Every distance of `over`, from zero, scored; the plateau."""
    points = sweep(world.requests, world.topic_of, over)
    return {
        "measure": "sweep",
        "constants": constants(),
        "traced": len(world.topic_of),
        "requests": len(world.requests),
        "points": [
            {
                "distance": p.distance,
                "themes": p.scores.themes,
                "unthemed_requests": p.scores.unthemed_requests,
                "requests_per_theme": p.scores.requests_per_theme,
                "family_purity": p.scores.family_purity,
                "topic_purity": p.scores.topic_purity,
                "families_recovered": p.scores.families_recovered,
                "families": len(p.scores.families),
                "incremental_agreement": p.incremental_agreement,
            }
            for p in points
        ],
        "plateau": plateau(points),
    }


# ── The report (host) ───────────────────────────────────────────────────────────────────────────────


def _pct(x: float) -> str:
    return f"{round(100 * x)} %"


def render(body: Mapping[str, Any]) -> str:
    """One measure as the report's « Themes » section, in Markdown."""
    head = [
        SECTION,
        "",
        f"`{body['measure']}` at {body.get('at', '?')}, constants {body['constants']}, "
        f"{body['traced']} feedback traced to the gold.",
        "",
    ]
    if body["measure"] == "sweep":
        lines = [
            "| distance | themes | unthemed requests | requests / theme | family purity | topic purity "
            "| families recovered | incremental agreement |",
            "|---|---|---|---|---|---|---|---|",
        ]
        lines += [
            f"| {p['distance']:.2f} | {p['themes']} | {p['unthemed_requests']} | {p['requests_per_theme']} "
            f"| {_pct(p['family_purity'])} | {_pct(p['topic_purity'])} "
            f"| {p['families_recovered']}/{p['families']} | {_pct(p['incremental_agreement'])} |"
            for p in body["points"]
        ]
        span = body.get("plateau")
        lines += [
            "",
            f"Plateau: {span[0]:.2f} to {span[1]:.2f}." if span else "Plateau: none holds the purity.",
        ]
        return "\n".join(head + lines) + "\n"
    s = body["scores"]
    lines = [
        f"- Themes: {s['themes']} ({s['themed_requests']} requests themed, "
        f"{s['unthemed_requests']} unthemed); {s['requests_per_theme']} requests per theme, "
        f"the largest {s['largest_theme']}, "
        f"{s['single_request_themes']} of one request, {s['mixed_kind_themes']} with a bug and a feature.",
        f"- Purity: family {_pct(s['family_purity'])}, topic {_pct(s['topic_purity'])}.",
        *(
            [
                f"- **ALARM: the largest theme holds {s['largest_theme']} of {s['themed_requests']} "
                "themed requests (over 25 %): the threshold chains subjects.**"
            ]
            if s.get("oversized")
            else []
        ),
        f"- Families recovered (≥ 80 % recall and purity): {s['families_recovered']}/{len(s['families'])}.",
        "",
        "| family | topics | feedback | best theme | recall | purity |",
        "|---|---|---|---|---|---|",
    ]
    labels = body.get("labels", {})
    for f in s["families"]:
        theme = f["theme"]
        named = f"{theme} « {labels[theme]} »" if theme in labels else (theme or "—")
        lines.append(
            f"| {f['family']} | {f['topics']} | {f['feedback']} | {named} | {_pct(f['recall'])} "
            f"| {_pct(f['purity'])} |"
        )
    if s["split_topics"]:
        lines += ["", f"Topics split across themes: {', '.join(s['split_topics'])}."]
    return "\n".join(head + lines) + "\n"


def with_section(report: str, section: str) -> str:
    """`report` with its « Themes » section replaced by `section` (or added at the end)."""
    start = report.find(SECTION + "\n")
    if start < 0:
        prefix = report.rstrip("\n")
        return (prefix + "\n\n" if prefix else "# Analysis v2 eval\n\n") + section
    end = report.find("\n## ", start + len(SECTION))
    if end < 0:
        return report[:start] + section
    return report[:start] + section.rstrip("\n") + "\n\n" + report[end + 1 :]


# ── Entry points ────────────────────────────────────────────────────────────────────────────────────


async def run(measure: str, over: Sequence[float]) -> dict[str, Any]:  # pragma: no cover - live
    """The measure on the live data, recorded as `analysis.themes` or `analysis.sweep` (TC.32)."""
    from app.db.session import dispose_engine
    from app.evalruns.record import recorded

    kind = "analysis.themes" if measure == "score" else "analysis.sweep"
    params = {"start": over[0], "stop": over[-1], "points": len(over)} if over else {}
    async with recorded(kind, params=params) as rec:
        try:
            world = await load_world()
        finally:
            await dispose_engine()
        body = measure_themes(world) if measure == "score" else measure_sweep(world, over)
        body = {"at": datetime.now(UTC).isoformat(timespec="seconds"), **body}
        rec.keep(body)
    return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("score", help="the saved themes against the gold (copilot-api)")
    swept = sub.add_parser("sweep", help="THEME_DISTANCE swept on the request centroids (copilot-api)")
    swept.add_argument("--start", type=float, default=SWEEP_FROM)
    swept.add_argument("--stop", type=float, default=SWEEP_TO)
    swept.add_argument("--step", type=float, default=SWEEP_STEP)
    shown = sub.add_parser("report", help="render a kept JSON into evals/analysis/report.md (host)")
    shown.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    if args.command == "report":
        section = render(json.loads(args.file.read_text(encoding="utf-8")))
        REPORT.write_text(
            with_section(REPORT.read_text(encoding="utf-8") if REPORT.exists() else "", section)
        )
        print(section)
        return 0
    over = distances(args.start, args.stop, args.step) if args.command == "sweep" else []
    from app.evalruns.record import run_main  # pragma: no cover - live

    async def measured() -> int:  # pragma: no cover - live
        print(json.dumps(await run(args.command, over), ensure_ascii=False, indent=1))
        return 0

    return run_main(measured)  # pragma: no cover - live


if __name__ == "__main__":
    sys.exit(main())
