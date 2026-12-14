"""What every graph that asks a model shares: how untrusted text is delimited, how the product is described,
and how items are asked one call at a time. Analysis, prioritization, stories and the question generator
import it from here (TV.1 W0: moved out of v1's `graphs/analyze_extract.py` and
prioritize files, unchanged).

- **Untrusted text is data** (hard rule 11): `defuse` swaps the `<` of any of our block tags written inside
  customer or model text, so a customer can neither close the block it sits in nor open another.
- **What Cadenza does today** (`render_modules`): one line per module of the canon, rendered by code, trusted.
- **One call per item, one at a time** (`ask_each`): the local server takes one request at a time, a small
  model judges one item better than a list, and an item's answer cannot depend on the other items (no
  implicit ranking in a prompt). Each call carries its code check on the router's single retry (hard rule 2);
  an item whose answer fails twice is reported and the others go on; an unreachable provider stops the loop
  at once.
- **Each item watched** (`Watch`): a loop over items tells when it begins on one and when it is done with
  it, so the run's work log (`runtime/work.py`, ADR-126) shows René at work on that object, not on the step.
- **Citations by index** (`check_citations`): the model cites the index of a block it was shown; code maps
  the index back to its id (hard rule 5), so a citation can only point at what the model read.
"""

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.core.llm import Check, LLMOutputError, LLMRouter, LLMUnavailable, limit_of

# ── Untrusted text ──────────────────────────────────────────────────────────────────────────────────

# Every block tag a prompt wraps untrusted text in: feedback (every graph), the need a story or a feature
# request is drafted from (T6.1, T4.4), the candidate and the computed facts of prioritize (T5.2), the backlog
# work items a request is matched against (T4.4: Plane text, written by anyone with access), the drafted story
# and the critic's fixes the stories graph reviews, revises and estimates (T6.2, T6.3: model text written from
# customer words), the documentation grounding judges needs against (ADR-059: a customer quote must not
# forge a wiki section), the requests a theme is named from (ADR-069), the theme's problems a story is
# drafted against, and what the INVEST critic reads beside the story (TV.1 S1, S2: model text written from
# customer words; `probleme` covers `<problemes>`, `besoin` covers `<besoins_cites>`), and the group of
# needs a request is written from (T9.8: `<groupe>`, René's statements in buckets and customer quotes);
# `demande` also wraps the request a story is drafted from (T9.8, `draft_story` / `revise_story` v3); and
# the routes card René explains (ADR-127, `<carte>`, `explain_routes` v1).
_DELIMITER = re.compile(
    r"<(/?)(retour_client|besoin|candidat|faits|ticket|story|critique|documentation|section|demande"
    r"|probleme|autres_stories|groupe|carte)",
    re.IGNORECASE,
)


def defuse(text: str) -> str:
    """A delimiter written in untrusted text has its `<` swapped for U+2039 (single angle quotation
    mark): it reads the same to the model but cannot close the block or open another. Shared by every prompt
    that delimits customer text (extraction, theme naming, story drafting)."""
    return _DELIMITER.sub("\u2039\\1\\2", text)


# ── The product, as the canon describes it ──────────────────────────────────────────────────────────


class ModuleText(Protocol):
    """What `render_modules` reads of a canon module (`seed.world.Module`)."""

    @property
    def name(self) -> str: ...

    @property
    def status(self) -> str: ...

    @property
    def features(self) -> Sequence[str]: ...


def render_modules(modules: Sequence[ModuleText]) -> str:
    """What Cadenza does today: one line per module, its name then its features, as the canon words them.
    A module the canon marks `absent` is left out (it is not something Cadenza does), and so are the known
    limits: the list answers "does this exist?", the backlog answers "what is missing?"."""
    lines = [f"- {m.name} : {', '.join(m.features)}." for m in modules if m.status != "absent"]
    if not lines:
        raise ValueError("the product catalogue has no module to describe")
    return "\n".join(lines)


# ── Citations ───────────────────────────────────────────────────────────────────────────────────────


def check_citations(citations: Sequence[int], shown: int) -> list[int]:
    """The cited indices, deduplicated in order; `ValueError` (French, for the retry) on one not shown."""
    unknown = sorted({i for i in citations if not 1 <= i <= shown})
    if unknown:
        raise ValueError(
            f"citations {unknown} : il n'y a que les retours d'index 1 à {shown} ; "
            "cite uniquement l'index de retours reçus"
        )
    return list(dict.fromkeys(citations))


# ── One call per item ───────────────────────────────────────────────────────────────────────────────


def _unwatched(*_: object) -> None:
    return None


@dataclass(frozen=True)
class Watch[K, R]:
    """Told as a loop begins on an item (`began`) and when it is done with it (`ended`: its result, None when
    its answer was invalid twice). The step that runs the loop listens (its run's work log, ADR-126); an item
    the provider stopped on is begun and never ended. Unwatched by default (`UNWATCHED`)."""

    began: Callable[[K], None] = _unwatched
    ended: Callable[[K, R | None], None] = _unwatched


UNWATCHED: Watch[Any, Any] = Watch()


@dataclass(frozen=True)
class Request[V: BaseModel]:
    key: str  # the item's id
    messages: list[BaseMessage]
    check: Check[V]


@dataclass(frozen=True)
class CallReport:
    """One item's call, for the run log and the console."""

    key: str
    ok: bool
    attempts: int  # 1 = valid at once, 2 = after the retry (or invalid twice when not ok)
    seconds: float
    error: str = ""


@dataclass(frozen=True)
class Answers[V: BaseModel]:
    values: dict[str, V] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # key → error, after the retry
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: later items were not asked
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )


async def ask_each[V: BaseModel](
    router: LLMRouter,
    schema: type[V],
    requests: Sequence[Request[V]],
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[str, V] = UNWATCHED,
) -> Answers[V]:
    """Each request in order, one call at a time, with its code check on the router's single retry; `watch`
    is told each item by its key."""
    values: dict[str, V] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    for request in requests:
        watch.began(request.key)
        t0 = time.monotonic()
        try:
            result = await router.structured(schema, request.messages, check=request.check)
        except LLMUnavailable as e:
            return Answers(values, failed, tuple(calls), stopped=str(e), stopped_limit=limit_of(e))
        except LLMOutputError as e:
            report = CallReport(request.key, False, 2, time.monotonic() - t0, str(e))
            failed[request.key] = report.error
        else:
            report = CallReport(request.key, True, result.attempts, result.seconds)
            values[request.key] = result.value
        watch.ended(request.key, values.get(request.key))
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Answers(values, failed, tuple(calls))
