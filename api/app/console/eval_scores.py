"""The latest kept eval score of a graph on each provider and model, for the console's model choice (ADR-062,
TC.14).

Read-only, from the JSON the evals keep under `evals/` (mounted read-only in copilot-api): no model call,
no computation beyond picking the newest run per provider and model. Every report names the model it ran on,
so two Mistral models are told apart: a graph's baseline is per provider and model (rule 6), a model change
is an eval run, and the console shows « not measured » until there is one. A graph with no eval (prioritize
today) lists no metric, and the console shows nothing.

Each metric names the files that hold it and how to read one; a file that cannot be read, or that lacks the
number, is skipped (an old format), never guessed. Since TC.32 (ADR-095) make keeps a step eval's JSON as
`<time>_<kind>_<provider>.json`: each metric reads both names, the one before and the one since.
"""

import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from pydantic import BaseModel

log = logging.getLogger(__name__)


class EvalScore(BaseModel):
    """One kept run's headline number: `value` is a rate (0 to 1) computed by the eval's own code."""

    metric: str
    provider: str
    model: str | None
    value: float
    n: int | None  # items, questions or cases the rate is over
    date: str  # ISO 8601, as the eval wrote it
    prompt: str | None
    source: str  # the file under `evals/`


@dataclass(frozen=True)
class _Reading:
    provider: str
    model: str | None
    value: float
    n: int | None
    date: str
    prompt: str | None


Reader = Callable[[Mapping[str, Any]], _Reading | None]


@dataclass(frozen=True)
class Metric:
    label: str
    patterns: tuple[str, ...]  # globs under `evals/`
    read: Reader


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _reading(meta: Mapping[str, Any], value: object, n: object) -> _Reading | None:
    provider, date, rate = _text(meta.get("provider")), _text(meta.get("date")), _number(value)
    if provider is None or date is None or rate is None:
        return None
    return _Reading(provider, _text(meta.get("model")), rate, _count(n), date, _text(meta.get("prompt")))


def _section(body: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = body.get(key)
    return value if isinstance(value, Mapping) else {}


def read_feedback_run(body: Mapping[str, Any]) -> _Reading | None:
    """`make eval`: the reading step on the gold set (`evals/run.py`), kind accuracy over the items."""
    metrics = _section(body, "metrics")
    return _reading(_section(body, "meta"), metrics.get("kind_accuracy"), metrics.get("items"))


def assistant_report(body: Mapping[str, Any]) -> _Reading | None:
    """`make eval-assistant`: René's real turn on the reference questions, tool choice overall."""
    overall = _section(_section(body, "metrics"), "overall")
    meta = _section(body, "meta")
    prompts = meta.get("prompts")
    prompt = ", ".join(p for p in prompts if isinstance(p, str)) if isinstance(prompts, list) else None
    reading = _reading(meta, overall.get("tool_choice"), overall.get("n"))
    return None if reading is None else replace(reading, prompt=prompt or None)


def _story_run(key: str, n_key: str) -> Reader:
    def read(body: Mapping[str, Any]) -> _Reading | None:
        prompt = _text(body.get("prompt"))
        summary = _section(body, "summary")
        meta = {"provider": body.get("provider"), "model": body.get("model"), "date": body.get("date")}
        reading = _reading(meta, summary.get(key), summary.get(n_key))
        return None if reading is None else replace(reading, prompt=prompt)

    return read


# The graphs with an eval, and what each measures. Not listed: a graph no eval covers yet (prioritize).
METRICS: Mapping[str, tuple[Metric, ...]] = {
    "analyze": (
        Metric(
            "reading: kind accuracy",
            ("runs/*_read_feedback-*.json", "runs/*_analysis.read_*.json"),
            read_feedback_run,
        ),
    ),
    "stories": (
        Metric(
            "estimate: exact points",
            ("stories/runs/*_estimate_*.json", "stories/runs/*_stories.estimate_*.json"),
            _story_run("exact_rate", "estimates"),
        ),
        Metric(
            "INVEST critic: detection",
            ("stories/runs/*_critic_*.json", "stories/runs/*_stories.critic_*.json"),
            _story_run("detection_rate", "cases"),
        ),
    ),
    "assistant": (Metric("chat: tool choice", ("assistant/report.json",), assistant_report),),
}


def _load(path: Path) -> Mapping[str, Any] | None:
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.warning("eval scores: %s could not be read", path)
        return None
    return body if isinstance(body, Mapping) else None


def latest_scores(evals_dir: Path, graph: str) -> list[EvalScore]:
    """For each metric of `graph`, the newest kept run on each provider and model (by the date the eval
    wrote); a report that names no model counts as its own (provider, None) pair."""
    scores: list[EvalScore] = []
    for metric in METRICS.get(graph, ()):
        newest: dict[tuple[str, str | None], tuple[_Reading, Path]] = {}
        for path in sorted({p for pattern in metric.patterns for p in evals_dir.glob(pattern)}):
            body = _load(path)
            reading = None if body is None else metric.read(body)
            if reading is None:
                continue
            pair = (reading.provider, reading.model)
            kept = newest.get(pair)
            if kept is None or reading.date > kept[0].date:
                newest[pair] = (reading, path)
        scores += [
            EvalScore(
                metric=metric.label,
                provider=r.provider,
                model=r.model,
                value=r.value,
                n=r.n,
                date=r.date,
                prompt=r.prompt,
                source=path.relative_to(evals_dir).as_posix(),
            )
            for r, path in sorted(newest.values(), key=lambda kept: (kept[0].provider, kept[0].model or ""))
        ]
    return scores
