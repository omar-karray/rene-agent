"""What a runner's JSON says, read into the record's fields (TC.32): one reader per runner shape, used twice,
by the runner when it records its run (`record.py`) and by `make eval-import` on the files kept before the
table (`importer.py`). So a run recorded live and the same run imported read the same.

The JSON is each runner's own (`evals/run.py`, `evals/match.py`, `evals/analysis/themes.py`,
`evals/prioritization/run.py`, `evals/stories/run.py`; `evals/intent/run.py` since TC.36), unchanged by TC.32
but for a few additions read when present (`usage`, a reading row's `kind_ok`). Nothing is recomputed: the
summary is the runner's, the per-case results its rows; usage is summed from what the runner counted. A shape
a reader does not know raises `Unreadable`, never a guess.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.llm import ModelProvider


class Unreadable(ValueError):
    """A JSON body that is not the shape its kind's runner writes."""


@dataclass(frozen=True)
class Kept:
    """A run as its JSON tells it: what the record keeps."""

    kind: str
    provider: ModelProvider | None
    model: str | None
    prompts: tuple[str, ...]
    params: dict[str, Any]
    date: datetime | None  # when the runner says it started (its own clock)
    summary: dict[str, Any]
    results: list[dict[str, Any]]
    usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None  # the run ended early (a provider lost): its numbers are partial
    revision: str | None = None


Body = Mapping[str, Any]


def _map(value: object) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _rows(value: object) -> list[dict[str, Any]]:
    return [dict(r) for r in value if isinstance(r, Mapping)] if isinstance(value, list) else []


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _provider(value: object) -> ModelProvider | None:
    return "local" if value == "local" else ("mistral" if value == "mistral" else None)


def _date(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _usage(
    calls: object = None, tokens: object = None, seconds: object = None, wall: object = None
) -> dict[str, Any]:
    """Calls, tokens in and out (when the provider reported them), model seconds, wall seconds."""
    spent = _map(tokens)
    out = {
        "calls": int(calls) if isinstance(calls, int) and not isinstance(calls, bool) else None,
        "input_tokens": spent.get("input_tokens", spent.get("input")),
        "output_tokens": spent.get("output_tokens", spent.get("output")),
        "seconds": _number(seconds),
        "wall_seconds": _number(wall),
    }
    return {k: v for k, v in out.items() if v is not None}


def _require(body: Body, *keys: str) -> None:
    missing = [k for k in keys if k not in body]
    if missing:
        raise Unreadable(f"not this runner's JSON: no {', '.join(missing)}")


# ── `evals/run.py`: the reading, the multi-need cases, the grounding retrieval ──────────────────────


def reading(body: Body) -> Kept:
    _require(body, "meta", "metrics")
    meta, metrics = _map(body["meta"]), _map(body["metrics"])
    latency = _map(metrics.get("latency_s"))
    return Kept(
        kind="analysis.read",
        provider=_provider(meta.get("provider")),
        model=_text(meta.get("model")),
        prompts=tuple(p for p in [_text(meta.get("prompt"))] if p),
        params={k: meta[k] for k in ("limit", "seed", "batch_size") if k in meta},
        date=_date(meta.get("date")),
        summary=metrics,
        results=_rows(body.get("rows")),
        usage=_usage(
            metrics.get("calls"), metrics.get("tokens"), latency.get("model_busy_total"), meta.get("wall_s")
        ),
        error=f"stopped early: {metrics['stopped']}" if metrics.get("stopped") else None,
        revision=_text(meta.get("revision")),
    )


def multi_need_cases(body: Body) -> Kept:
    _require(body, "meta", "summary", "cases")
    meta, grounding = _map(body["meta"]), _map(body.get("grounding"))
    verdicts = {v.get("id"): v for v in _rows(body.get("verdicts"))}
    results = [
        row
        | {"passed": bool(row.get("passed")) and bool(verdicts.get(row.get("id"), {}).get("passed", True))}
        for row in _rows(body["cases"])
    ]
    usage = _map(body.get("usage"))
    stopped = meta.get("stopped") or grounding.get("stopped")
    return Kept(
        kind="analysis.cases",
        provider=_provider(meta.get("provider")),
        model=_text(meta.get("model")),
        prompts=tuple(p for p in (_text(meta.get("prompt")), _text(grounding.get("prompt"))) if p),
        params={},
        date=_date(meta.get("date")),
        summary=_map(body["summary"]) | {"grounding": grounding},
        results=results,
        usage=_usage(
            usage.get("calls"), usage.get("tokens"), usage.get("seconds"), usage.get("wall_seconds")
        ),
        error=f"stopped early: {stopped}" if stopped else None,
        revision=_text(meta.get("revision")),
    )


def grounding_retrieval(body: Body) -> Kept:
    _require(body, "meta", "summary", "pairs")
    meta = _map(body["meta"])
    return Kept(
        kind="analysis.grounding",
        provider=None,
        model=_text(meta.get("embeddings")),
        prompts=(),
        params={k: meta[k] for k in ("ground_k", "ground_floor") if k in meta},
        date=_date(meta.get("date")),
        summary=_map(body["summary"]),
        results=_rows(body["pairs"]),
        usage=_usage(0),
        revision=_text(meta.get("revision")),
    )


# ── `evals/analysis/themes.py`: the saved themes, the distance sweep ───────────────────────────────


def themes(body: Body) -> Kept:
    _require(body, "measure", "scores")
    scores = _map(body["scores"])
    summary = {k: v for k, v in scores.items() if k != "families"}
    summary |= {"constants": _map(body.get("constants")), "traced": body.get("traced")}
    return Kept(
        kind="analysis.themes",
        provider=None,
        model=None,
        prompts=(),
        params={},
        date=_date(body.get("at")),
        summary=summary | {"labels": _map(body.get("labels"))},
        results=_rows(scores.get("families")),
        usage=_usage(0),
    )


def sweep(body: Body) -> Kept:
    _require(body, "measure", "points")
    return Kept(
        kind="analysis.sweep",
        provider=None,
        model=None,
        prompts=(),
        params={},
        date=_date(body.get("at")),
        summary={
            "plateau": body.get("plateau"),
            "requests": body.get("requests"),
            "traced": body.get("traced"),
            "constants": _map(body.get("constants")),
        },
        results=_rows(body["points"]),
        usage=_usage(0),
    )


# ── `evals/match.py`: the shortlist and the two judges ──────────────────────────────────────────────


def matching(body: Body) -> Kept:
    _require(body, "meta", "metrics")
    meta = _map(body["meta"])
    variant = meta.get("variant")
    if variant not in ("shortlist", "v1", "v2"):
        raise Unreadable(f"a matching run of no known variant ({variant!r})")
    return Kept(
        kind=f"match.{variant}",
        provider=_provider(meta.get("provider")),
        model=_text(meta.get("model")),
        prompts=tuple(p for p in [_text(meta.get("prompt"))] if p),
        params={
            k: meta[k]
            for k in ("drafts", "work_items", "floor", "shortlist_size", "parent_limit")
            if k in meta
        },
        date=_date(meta.get("date")),
        summary=_map(body["metrics"]),
        results=_rows(body.get("rows")),
        usage=_usage(meta.get("calls"), None, None, meta.get("wall_s")),
    )


# ── `evals/prioritization/run.py` and `evals/stories/run.py`: one model step each ──────────────────


def _step_run(group: str, usage: Callable[[Body], dict[str, Any]]) -> Callable[[Body], Kept]:
    def read(body: Body) -> Kept:
        _require(body, "kind", "summary", "items")
        summary = _map(body["summary"])
        params = {
            k: body[k] for k in ("repeat", "limit", "embedder", "critic", "clock") if body.get(k) is not None
        }
        return Kept(
            kind=f"{group}.{body['kind']}",
            provider=_provider(body.get("provider")),
            model=_text(body.get("model")),
            prompts=tuple(p for p in [_text(body.get("prompt"))] if p),
            params=params,
            date=_date(body.get("date")),
            summary=summary,
            results=_rows(body["items"]),
            usage=usage(body),
            error=f"stopped early: {summary['stopped']}" if summary.get("stopped") else None,
            revision=_text(body.get("revision")),
        )

    return read


def _prioritization_usage(body: Body) -> dict[str, Any]:
    cost = _map(_map(body.get("summary")).get("cost"))
    return _usage(cost.get("calls"), cost.get("tokens"), cost.get("seconds"), body.get("wall_s"))


def _stories_usage(body: Body) -> dict[str, Any]:
    """The draft counts its calls in its summary; the critic and the estimate per item (attempts)."""
    summary, items = _map(body.get("summary")), _rows(body.get("items"))
    if "calls" in summary:
        return _usage(summary.get("calls"), body.get("tokens"), summary.get("seconds"), body.get("wall_s"))
    calls = sum(int(i.get("attempts") or 0) for i in items)
    seconds = round(sum(float(i.get("seconds") or 0) for i in items), 1)
    return _usage(calls, body.get("tokens"), seconds, body.get("wall_s"))


prioritization = _step_run("prioritization", _prioritization_usage)
stories = _step_run("stories", _stories_usage)
assistant = _step_run("assistant", _prioritization_usage)  # `evals/intent/run.py`: its cost in the summary

# Each kind's reader, by the kind its runner records.
READERS: Mapping[str, Callable[[Body], Kept]] = {
    "analysis.read": reading,
    "analysis.cases": multi_need_cases,
    "analysis.grounding": grounding_retrieval,
    "analysis.themes": themes,
    "analysis.sweep": sweep,
    **{f"match.{v}": matching for v in ("shortlist", "v1", "v2")},
    **{f"prioritization.{k}": prioritization for k in ("assess", "moscow", "explain")},
    **{f"stories.{k}": stories for k in ("draft", "critic", "estimate")},
    "assistant.intent": assistant,
    "assistant.phrasing": assistant,
}


def read_kept(kind: str, body: Body) -> Kept:
    """The body read as `kind`'s runner wrote it; `Unreadable` when it is not, or names another kind."""
    reader = READERS.get(kind)
    if reader is None:
        raise Unreadable(f"no reader for {kind!r}")
    kept = reader(body)
    if kept.kind != kind:
        raise Unreadable(f"the JSON is a {kept.kind} run, not {kind}")
    return kept
