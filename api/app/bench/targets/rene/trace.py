"""An answer's trace (TC.34a): what René did on his way to an answer, and what code refused. Pure.

The owner studies René's tuning from it (« where they passed, where they failed, what gets rejected, the code
gates »): code's check, tool use or the model's answer. Everything is read from what the turn already
records, nothing is stored anew (no column, no migration):

- **the run's facts** (`RunFacts`, `run.stats` read joined, `AnswerView.run_stats`): each read by a lenient
  reader, so a
  run older than a key, or a value of another shape, reads as none rather than failing the session;
- **the tool calls**, in the order they ran: each chip of the turn (`bench_answer.tools`), `ran` with the rows
  its summary counts, `empty` (nothing found), or `failed` with the tool's own error; a prefetch is code's
  call (`auto`), not the model's. Then each call code refused before it ran (`refused_calls`, ADR-100: an
  unknown tool or invalid arguments) with the message the model got. The run does not record where a
  refused call fell among those that ran, so they come after, in their own order; a run before ADR-100 only
  counts them (`invalid_calls`, said as `unlisted_refused`);
- **the intent read first** (TC.36, ADR-106): its kind, whether code or the model read it, the confidence, the
  path taken (code's own call or the agent loop) and why a code path fell back; none on a run before it, or a
  turn not read (the router off, a skill);
- **the steered round** (ADR-099 amended: a what-if offered `simulate_ranking` alone in its first round);
- **each answer attempt code's check refused** (`refused`, ADR-099), its reasons grouped by code into a few
  named checks (`refusal_checks`); the links code dropped (ADR-091) or reworded (ADR-079); the fallback.
"""

import re
from collections.abc import Mapping, Sequence
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, Field, computed_field

from app.assistant.answers.check import STORY_SHOWN
from app.assistant.answers.fallback import is_fallback
from app.assistant.graph.hints import asks_to_compute
from app.bench.model import AnswerView

# ── The run's facts ─────────────────────────────────────────────────────────────────────────────────


def _mapping(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _versions(value: Any) -> dict[str, str]:
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None  # a bool is an int


def _name(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _texts(value: Any) -> list[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _texts_if_recorded(value: Any) -> list[str] | None:
    return _texts(value) if isinstance(value, list) else None


def _records(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


class RunFacts(BaseModel):
    """What an answer's run row says beyond the answer's own row (`run.stats`, read joined): the prompt files
    its model calls sent with their versions (rule 6, ADR-075), whether code asked the PO back (`clarified`,
    ADR-060), René's focus after the turn (ADR-061: `primary`, `working_set`), and the trace's facts: the
    calls code refused (counted, `invalid_calls`; named, `refused_calls`, ADR-100), each answer attempt's
    refusal (`refused`, ADR-099: None when the run is older than the record, never read as « none refused »),
    the steered tool, the links dropped or reworded, the tool rounds and model calls, the fallback. Empty when
    the run is gone; a key a run predates, or a value of another shape, reads as none."""

    prompts: Annotated[dict[str, str], BeforeValidator(_versions)] = Field(default_factory=dict)
    clarified: Annotated[bool | None, BeforeValidator(_flag)] = None
    invalid_calls: Annotated[int | None, BeforeValidator(_count)] = None
    focus: Annotated[dict[str, Any] | None, BeforeValidator(_mapping)] = None
    refused_calls: Annotated[list[dict[str, Any]], BeforeValidator(_records)] = Field(default_factory=list)
    refused: Annotated[list[str] | None, BeforeValidator(_texts_if_recorded)] = None
    steered: Annotated[str | None, BeforeValidator(_name)] = None
    dropped_links: Annotated[list[str], BeforeValidator(_texts)] = Field(default_factory=list)
    reworded: Annotated[list[str], BeforeValidator(_texts)] = Field(default_factory=list)
    rounds: Annotated[int | None, BeforeValidator(_count)] = None
    tool_turns: Annotated[int | None, BeforeValidator(_count)] = None
    fallback: Annotated[bool | None, BeforeValidator(_flag)] = None
    intent: Annotated[dict[str, Any] | None, BeforeValidator(_mapping)] = None  # `read_intent`'s (TC.36)


# ── The intent read first (TC.36) ───────────────────────────────────────────────────────────────────


class TraceIntent(BaseModel):
    """The PO's intent as `read_intent` read it, as the trace shows it: each field read leniently."""

    kind: Annotated[str | None, BeforeValidator(_name)] = None  # what_if, docs, change, question
    source: Annotated[str | None, BeforeValidator(_name)] = None  # code or model
    confidence: Annotated[str | None, BeforeValidator(_name)] = None  # the model's: high, medium, low
    route: Annotated[str | None, BeforeValidator(_name)] = None  # simulation, docs (code's call) or agent
    fallback: Annotated[str | None, BeforeValidator(_name)] = None  # why a code path went to the agent loop
    seconds: float | None = None  # the model's read

    @classmethod
    def of(cls, raw: Mapping[str, Any] | None) -> "TraceIntent | None":
        """The run's record, or None when the turn has none (an older run, the router off, a skill)."""
        if raw is None:
            return None
        seconds = raw.get("seconds")
        return cls.model_validate(
            {
                **raw,
                "seconds": seconds
                if isinstance(seconds, int | float) and not isinstance(seconds, bool)
                else None,
            }
        )


# ── A refusal, grouped into its check ───────────────────────────────────────────────────────────────

RefusalCheck = Literal["invented_figure", "computing", "link", "story_form", "other"]
REFUSAL_CHECKS: tuple[RefusalCheck, ...] = ("invented_figure", "computing", "link", "story_form", "other")
# The words each refusal of the answer check writes (`answers/check.py`, `answers/wording.py`,
# `refs.RefError`), in French as the model reads them. Copied, not imported: most are f-strings there.
# `tests/bench/test_trace.py` runs the check itself, so a change of its words fails a test, never the console.
REFUSAL_WORDS: Mapping[RefusalCheck, tuple[str, ...]] = {
    "invented_figure": ("chiffres absents des données",),
    "link": (
        "références jamais rendues par les outils",  # a ref no tool showed
        "sections non rendues par un outil",  # a section no search of this message rendered
        "référence invalide",  # a ref outside the grammar
        "mais mène à",  # a link whose words name another key
        "ne nomme pas cette section",  # a section link worded unlike its heading
        "n'est pas dans les données : le n°",  # a number cited under another type
    ),
    "story_form": (STORY_SHOWN[:40],),  # a reason is cut at 500 characters: its start is enough
}
# The last attempt's refusal, as the router raises it (`core/llm.py`): the model never read this prefix.
_LAST_ATTEMPT = re.compile(r"^[\w-]+: invalid structured output after one retry: ")


def shown_reason(reason: str) -> str:
    """A refusal as code's check wrote it: the last attempt's without the router's prefix."""
    return _LAST_ATTEMPT.sub("", reason, count=1)


def refusal_checks(reason: str, question: str) -> list[RefusalCheck]:
    """The named checks one refused attempt failed, in `REFUSAL_CHECKS` order. An invented figure where the
    PO asked René to compute (`hints.asks_to_compute`, the rule that ends such a turn on the figures read,
    ADR-099) is `computing`: the model did the arithmetic code owns (rule 1). Anything else (the schema's own
    error, a reason cut before its words) is `other`."""
    found = [check for check, words in REFUSAL_WORDS.items() if any(w in reason for w in words)]
    if "invented_figure" in found and asks_to_compute(question):
        found[found.index("invented_figure")] = "computing"
    return sorted(found, key=REFUSAL_CHECKS.index) or ["other"]


# ── One answer's trace ──────────────────────────────────────────────────────────────────────────────

CallOutcome = Literal["ran", "empty", "failed", "refused"]


class TraceCall(BaseModel):
    """One tool call of the turn and what came of it."""

    name: str
    args: dict[str, Any]
    outcome: CallOutcome
    rows: int | None = None  # ran or empty: the count its chip showed
    detail: str | None = None  # failed: the tool's error; refused: the message the model got
    ms: int | None = None
    by_code: bool = False  # a prefetch: code called it before the model's first round


class RefusedAttempt(BaseModel):
    attempt: int  # 1: the first answer; 2: the retry, fed the first one's reasons
    checks: list[RefusalCheck]
    reason: str  # as code's check wrote it, in French (`shown_reason`): attempt 1's was fed to the retry


class Trace(BaseModel):
    calls: list[TraceCall]  # those that ran, in order, then those code refused
    unlisted_refused: int  # refused calls the run counts but does not name (a run before ADR-100)
    intent: TraceIntent | None  # the intent read first (TC.36); None: not read, or a run before it
    steered: str | None  # the tool offered alone in the first round
    rounds: int | None  # tool rounds that ran (None: the run does not say)
    attempts_recorded: bool  # the run records refused attempts (ADR-099); False: an older run, unknown
    attempts: list[RefusedAttempt]
    fallback: bool | None  # both attempts refused: code's answer replaced the model's; None: no answer yet
    clarified: bool | None  # code asked the PO back
    dropped_links: list[str]  # links to objects the turn never read, removed by code before the check
    reworded: list[str]  # section links whose words code mended on the last attempt

    @computed_field  # type: ignore[prop-decorator]
    @property
    def retried(self) -> bool:
        """The first attempt was refused and the retry passed: code's check changed the answer."""
        return bool(self.attempts) and self.fallback is False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def checks(self) -> list[RefusalCheck]:
        """Each check that refused an attempt, once, in `REFUSAL_CHECKS` order."""
        return [c for c in REFUSAL_CHECKS if any(c in a.checks for a in self.attempts)]


def _empty(summary: Mapping[str, Any] | None) -> bool:
    """Whether a call's chip says it found nothing: a count of 0 and no object read. A chip with no summary
    (written before chips had one) says nothing: not empty."""
    if summary is None:
        return False
    ids = summary.get("ids")
    return not _count(summary.get("count")) and not (isinstance(ids, dict) and any(ids.values()))


def _call_ran(chip: Mapping[str, Any]) -> TraceCall:
    """A chip as a call that ran: failed when the tool answered an error, empty when it found nothing."""
    summary = _mapping(chip.get("summary"))
    error = _name(chip.get("error"))
    outcome: CallOutcome = "failed" if error else "empty" if _empty(summary) else "ran"
    return TraceCall(
        name=str(chip.get("name", "?")),
        args=_mapping(chip.get("args")) or {},
        outcome=outcome,
        rows=None if error or summary is None else _count(summary.get("count")),
        detail=error,
        ms=_count(chip.get("ms")),
        by_code=chip.get("auto") is True,
    )


def _call_refused(call: Mapping[str, Any]) -> TraceCall:
    return TraceCall(
        name=str(call.get("name", "?")),
        args=_mapping(call.get("args")) or {},
        outcome="refused",
        detail=_name(call.get("error")),
    )


def fell_back(facts: RunFacts, text: str | None) -> bool | None:
    """Whether code's answer replaced the model's: the run's record, else (an older run) the answer's text;
    None while there is no answer."""
    if facts.fallback is not None:
        return facts.fallback
    return None if text is None else is_fallback(text)


def trace_of(tools: Sequence[Mapping[str, Any]], facts: RunFacts, question: str, text: str | None) -> Trace:
    """One answer's trace, from its tool chips, its run's facts, its question (what a refusal's check reads)
    and its text."""
    refused = facts.refused or []
    return Trace(
        calls=[*map(_call_ran, tools), *map(_call_refused, facts.refused_calls)],
        unlisted_refused=max(0, (facts.invalid_calls or 0) - len(facts.refused_calls)),
        intent=TraceIntent.of(facts.intent),
        steered=facts.steered,
        rounds=facts.rounds,
        attempts_recorded=facts.refused is not None,
        attempts=[
            RefusedAttempt(attempt=i, checks=refusal_checks(r, question), reason=shown_reason(r))
            for i, r in enumerate(refused, start=1)
        ],
        fallback=fell_back(facts, text),
        clarified=facts.clarified,
        dropped_links=facts.dropped_links,
        reworded=facts.reworded,
    )


def run_facts(answer: AnswerView) -> RunFacts:
    """What the answer's run row says beyond its own row (empty when the run is gone)."""
    return RunFacts.model_validate(answer.run_stats)


def answer_trace(answer: AnswerView) -> Trace:
    """An answer's trace, computed on read: a change of the grouping rereads every past answer."""
    return trace_of(answer.tools, run_facts(answer), answer.question, answer.answer)
