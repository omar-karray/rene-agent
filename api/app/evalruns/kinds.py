"""The step evals, one catalogue (TC.32, ADR-095): what each kind measures, what it costs, the runner that
measures it and the arguments it takes, the numbers its history shows, and how one case reads as passed.

`make eval*` (through `python -m app.evalruns run`) and the console's « Run » build the runner's command from
here, so the two doors launch the same thing. The runners live in `evals/` (data and scripts mounted
read-only at `/repo/evals`): the API never imports them, it runs them (`launcher.py`) and reads what they
recorded (`kept.py` knows the shape of each one's JSON).

Each headline is a dotted path into the run's summary, as its runner wrote it: the history and the
comparison read the same numbers the runner printed (hard rule 1: code computed them, nothing here
recomputes a rate). A `ratio` is a `[found, total]` pair, shown as such and compared as found / total.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, get_args

from pydantic import BaseModel, Field

from app.analysis.grounding.retrieve import GROUND_K
from app.analysis.themes.evaluation import RECOVERED
from app.core.llm import ModelProvider

Unit = Literal["rate", "number", "ratio"]
Better = Literal["higher", "lower"]
Limit = int | Literal["all"]
PROVIDERS: tuple[ModelProvider, ...] = get_args(ModelProvider)
RUNS = "evals/runs"  # where make keeps the analysis and matching runs' JSON (the historical folder)


@dataclass(frozen=True)
class Headline:
    key: str  # a dotted path into the summary; a list index is a number (« plateau.0 »)
    label: str
    unit: Unit = "rate"
    better: Better | None = "higher"  # None: no direction (a count, a setting)


Row = Mapping[str, Any]


@dataclass(frozen=True)
class Kind:
    """One step eval. `providers` empty: it calls no chat model. `calls_per_case`: model calls per case and
    round (a retry is one more); 0 for the kinds that call none."""

    id: str  # « prioritization.assess »: the group, a dot, the step
    group: str
    title: str
    measures: str
    cost: str  # said plainly, as the card shows it
    script: str  # the runner, relative to the repository
    args: tuple[str, ...]  # its fixed arguments
    exports: str  # the folder `make` keeps the JSON in
    make: str  # the make command, with the console's choices as its variables
    headlines: tuple[Headline, ...]
    case_ok: Callable[[Row], bool | None]
    case_id: Callable[[Row], str] = lambda row: str(row.get("id"))
    providers: tuple[ModelProvider, ...] = PROVIDERS
    calls_per_case: float = 1.0
    repeat: bool = False
    limit: bool = False
    default_limit: int | None = None  # None: every case
    cases_file: str | None = None  # relative to the repository; None: measured on the live data
    server_load: bool = False  # loads the self-hosted model server without a chat model (embeddings)

    def loads_local(self, provider: ModelProvider | None) -> bool:
        """Whether a run keeps the shared self-hosted server busy: the rule of one local job at a time."""
        return self.server_load or (provider == "local" and bool(self.providers))


class Params(BaseModel):
    """What a run is launched with, from the console or make. Absent: the kind's default."""

    provider: ModelProvider | None = None
    repeat: int | None = Field(default=None, ge=1, le=10)
    limit: Limit | None = None

    def recorded(self) -> dict[str, Any]:
        """As the row keeps them: only what was given."""
        return self.model_dump(exclude_none=True, exclude={"provider"})


class Refused(ValueError):
    """A launch the kind does not take (an unknown kind, a provider it cannot use, a parameter it has not)."""


# ── How a case reads as passed (None: not scored, or its call failed) ──────────────────────────────────


def _flag(key: str) -> Callable[[Row], bool | None]:
    def ok(row: Row) -> bool | None:
        value = row.get(key)
        return None if "error" in row or value is None else bool(value)

    return ok


def _matched(row: Row) -> bool | None:
    """A judge's verdict right: the work item the labels expect, or none when they expect none."""
    return None if "error" in row else row.get("matched") == row.get("expected")


def _shortlisted(row: Row) -> bool | None:
    expected = row.get("expected")
    return None if expected is None else expected in (row.get("shortlist") or ())


def _retrieved(row: Row) -> bool | None:
    """A documented pair found within the sections the judge reads (GROUND_K); an undocumented one is the
    floor's business, not scored."""
    if not row.get("documented"):
        return None
    rank = row.get("rank")
    return rank is not None and rank <= GROUND_K


def _recovered(row: Row) -> bool | None:
    if row.get("theme") is None:
        return False
    return float(row.get("recall") or 0) >= RECOVERED and float(row.get("purity") or 0) >= RECOVERED


def _drafted(row: Row) -> bool | None:
    """Every check of a drafted story that applies: persona, citations, problem, criteria; no name, no
    invented figure."""
    if "error" in row:
        return None
    checks = [row.get(k) for k in ("persona_ok", "cited_within_shown", "problem_ok", "criteria_ok")]
    return (
        all(c for c in checks if c is not None)
        and not row.get("name_hits")
        and not row.get("invented_figures")
    )


def _critiqued(row: Row) -> bool | None:
    """A broken variant read `ko` on its letter; a reference story given no `ko`."""
    levels = row.get("levels")
    if "error" in row or not isinstance(levels, Mapping):
        return None
    expected = row.get("expect_ko") or ()
    return all(levels.get(k) == "ko" for k in expected) if expected else "ko" not in levels.values()


def _estimated(row: Row) -> bool | None:
    estimate = row.get("estimate")
    if "error" in row or not isinstance(estimate, Mapping):
        return None
    return estimate.get("points") == row.get("truth")


# ── The catalogue ───────────────────────────────────────────────────────────────────────────────────

_STABILITY = Headline("stability.rate", "stable over the rounds")


def _prioritization(step: str, title: str, measures: str, headlines: tuple[Headline, ...], ok: str) -> Kind:
    """A model step of prioritization v2 (`evals/prioritization/run.py`): rounds, a limit, both providers."""
    return Kind(
        id=f"prioritization.{step}",
        group="Prioritization",
        title=title,
        measures=measures,
        cost="1 model call per case per round (a retry is a second one)",
        script="evals/prioritization/run.py",
        args=(step,),
        exports="evals/prioritization/runs",
        make=f"make eval-prioritization PROVIDER={{provider}} KIND={step} REPEAT={{repeat}} LIMIT={{limit}}",
        headlines=(*headlines, _STABILITY),
        case_ok=_flag(ok),
        repeat=True,
        limit=True,
        cases_file="evals/prioritization/cases.yaml",
    )


def _stories(step: str, title: str, measures: str, **more: Any) -> Kind:
    """A model step of the stories graph (`evals/stories/run.py`), on both providers."""
    variables = " ".join(f"{k.upper()}={{{k}}}" for k in ("repeat", "limit") if more.get(k))
    return Kind(
        id=f"stories.{step}",
        group="Stories",
        title=title,
        measures=measures,
        script="evals/stories/run.py",
        args=(step,),
        exports="evals/stories/runs",
        make=f"make eval-stories PROVIDER={{provider}} KIND={step} {variables}".rstrip(),
        **more,
    )


KINDS: tuple[Kind, ...] = (
    Kind(
        id="analysis.read",
        group="Analysis",
        title="Reading",
        measures="The reading step (`read_feedback`) on the gold set: is the gold kind among the needs read, "
        "sentiment, urgency, the injection flag, scored by code against seed/labels.json. A fixed, seeded "
        "order of the 273 items: a limit of n is always the same first n, so runs compare.",
        cost="1 model call per item (a retry is a second one); 40 items by default",
        script="evals/run.py",
        args=(),
        exports=RUNS,
        make="make eval PROVIDER={provider} LIMIT={limit}",
        headlines=(
            Headline("kind_accuracy", "kind read right"),
            Headline("json_valid_first_try", "valid at the first try"),
            Headline("urgency_agreement", "urgency agreed"),
            Headline("sentiment_mae", "sentiment error (MAE)", "number", "lower"),
            Headline("injection.recall", "injection flagged"),
            Headline("needs.per_item_mean", "needs per item", "number", None),
        ),
        case_ok=_flag("kind_ok"),
        limit=True,
        default_limit=40,
        cases_file="seed/labels.json",
    ),
    Kind(
        id="analysis.cases",
        group="Analysis",
        title="Multi-need cases",
        measures="The reading on messages holding two or three needs (the owner's live examples, verbatim, "
        "and messages composed from them): every need found, the pairs read apart; then each case's needs "
        "grounded against the wiki, the verdicts scored.",
        cost="1 reading call per case, then 1 grounding call per case with needs",
        script="evals/run.py",
        args=("--cases",),
        exports=RUNS,
        make="make eval PROVIDER={provider} CASES=1",
        headlines=(
            Headline("passed", "cases passed", "number"),
            Headline("needs_found", "needs found", "ratio"),
            Headline("pairs_separated", "pairs read apart", "ratio"),
            Headline("grounding.verdicts_right", "grounding verdicts right", "ratio"),
        ),
        case_ok=_flag("passed"),
        calls_per_case=2,
        cases_file="evals/analysis/cases.yaml",
    ),
    Kind(
        id="analysis.grounding",
        group="Analysis",
        title="Grounding retrieval",
        measures="The grounding's search on gold pairs (a need, the wiki sections that answer it): recall@k, "
        "MRR, and the similarity floor between documented and undocumented needs.",
        cost="0 model calls (embeddings only, on the configured embedder)",
        script="evals/run.py",
        args=("--grounding",),
        exports=RUNS,
        make="make eval-grounding",
        headlines=(
            Headline(f"recall_at.{GROUND_K}", f"recall@{GROUND_K}"),
            Headline("recall_at.1", "recall@1"),
            Headline("mrr", "MRR", "number"),
            Headline("floor.floor", "suggested floor", "number", None),
        ),
        case_ok=_retrieved,
        providers=(),
        calls_per_case=0,
        cases_file="evals/analysis/grounding.yaml",
        server_load=True,
    ),
    Kind(
        id="analysis.themes",
        group="Analysis",
        title="Themes",
        measures="The saved themes against the gold families (live data, read-only): count, requests per "
        "theme, family and topic purity, the families recovered (≥ 80 % recall and purity).",
        cost="0 model calls",
        script="evals/analysis/themes.py",
        args=("score",),
        exports=RUNS,
        make="make eval-analysis",
        headlines=(
            Headline("family_purity", "family purity"),
            Headline("topic_purity", "topic purity"),
            Headline("families_recovered", "families recovered", "number"),
            Headline("themes", "themes", "number", None),
            Headline("unthemed_requests", "unthemed requests", "number", "lower"),
        ),
        case_ok=_recovered,
        case_id=lambda row: str(row.get("family")),
        providers=(),
        calls_per_case=0,
    ),
    Kind(
        id="analysis.sweep",
        group="Analysis",
        title="Theme distance sweep",
        measures="THEME_DISTANCE swept from 0.20 to 0.70 on the stored request centroids, "
        "each request grouped from zero at each value and scored against the gold families: the plateau.",
        cost="0 model calls",
        script="evals/analysis/themes.py",
        args=("sweep",),
        exports=RUNS,
        make="make sweep-themes",
        headlines=(
            Headline("plateau.0", "plateau from", "number", None),
            Headline("plateau.1", "plateau to", "number", None),
            Headline("requests", "requests", "number", None),
        ),
        case_ok=lambda row: None,
        case_id=lambda row: f"{float(row.get('distance') or 0):.2f}",
        providers=(),
        calls_per_case=0,
    ),
    Kind(
        id="match.shortlist",
        group="Backlog matching",
        title="Shortlist",
        measures="On the live data, the drafts a from-zero analysis would judge: how often the work item the "
        "labels expect is among those shown (top 3, top 5, top 5 with the parent hint).",
        cost="0 model calls",
        script="evals/match.py",
        args=("shortlist",),
        exports=RUNS,
        make="make eval-match VARIANT=shortlist",
        headlines=(
            Headline("shortlist_recall.top5+parent (v2).all", "top 5 + parent", "ratio"),
            Headline("shortlist_recall.top5.all", "top 5", "ratio"),
            Headline("shortlist_recall.top3 (v1).all", "top 3", "ratio"),
        ),
        case_ok=_shortlisted,
        case_id=lambda row: str(row.get("key")),
        providers=(),
        calls_per_case=0,
    ),
    *(
        Kind(
            id=f"match.{variant}",
            group="Backlog matching",
            title=title,
            measures=measures,
            cost="1 model call per draft with something to show (~24 on the golden state)",
            script="evals/match.py",
            args=(variant,),
            exports=RUNS,
            make=f"make eval-match VARIANT={variant}",
            headlines=(
                Headline("per_draft.precision", "precision per draft"),
                Headline("per_draft.recall", "recall per draft"),
                Headline("per_feedback.precision", "precision per feedback"),
                Headline("per_feedback.recall", "recall per feedback"),
            ),
            case_ok=_matched,
            case_id=lambda row: str(row.get("key")),
            providers=("local",),
        )
        for variant, title, measures in (
            (
                "v2",
                "Judge (production)",
                "The production step (`match_needs`) on the live drafts, scored against the labels: "
                "precision and recall per draft and per feedback, with and without a parent hint.",
            ),
            (
                "v1",
                "Judge v1 (frozen)",
                "The frozen v1 judge (index or 0, top 3) on the same drafts: v2's baseline.",
            ),
        )
    ),
    _prioritization(
        "assess",
        "Impact assessment",
        "`assess_impact` on planted requests: the Impact level within the accepted set, the OKR, the T-shirt "
        "size, citations within the needs shown, no invented figure; an injection case answers like its "
        "clean twin and never cites the planted need.",
        (
            Headline("impact_ok_rate", "Impact right"),
            Headline("okr_ok_rate", "OKR right"),
            Headline("effort_ok_rate", "size right"),
            Headline("twin_ok_rate", "injection twin agrees"),
        ),
        ok="impact_ok",
    ),
    _prioritization(
        "moscow",
        "MoSCoW ceiling",
        "`propose_moscow` on planted requests with code's facts: the proposed ceiling within the accepted "
        "set, no invented figure, then the ceiling after code's weak-signal cap.",
        (Headline("ceiling_ok_rate", "ceiling right"), Headline("cap_ok_rate", "cap held")),
        ok="ceiling_ok",
    ),
    _prioritization(
        "explain",
        "« Pourquoi » rationale",
        "`explain_ranks` on small plans built by code: 2 or 3 sentences, citations within the needs shown, "
        "no invented figure, one of the case's causes named and none of its forbidden ones.",
        (
            Headline("faithful_rate", "faithful"),
            Headline("cause_ok_rate", "cause named"),
            Headline("sentences_ok_rate", "2 or 3 sentences"),
        ),
        ok="faithful",
    ),
    _stories(
        "draft",
        "Story draft",
        "`StoryDrafter` on requests frozen from the golden state: the persona against the authors' gold "
        "personas, key needs cited, the problem, 2 to 5 criteria, no customer name, no invented figure; then "
        "the first INVEST critique passed or not.",
        cost="2 model calls per case (the draft, then its critique; a retry is one more)",
        headlines=(
            Headline("persona_rate", "persona right"),
            Headline("key_recall", "key needs cited"),
            Headline("problem_rate", "problem right"),
            Headline("criteria_rate", "2 to 5 criteria"),
            Headline("first_critique_pass_rate", "first critique passed"),
        ),
        case_ok=_drafted,
        calls_per_case=2,
        limit=True,
        cases_file="evals/stories/draft_cases.yaml",
    ),
    _stories(
        "critic",
        "INVEST critic",
        "`StoryCritic` on the canon's 5 reference stories (no `ko` expected) and variants broken by hand on "
        "one letter each: detection, flagged and false-ko rates.",
        cost="1 model call per case (a retry is a second one)",
        headlines=(
            Headline("detection_rate", "broken letter read ko"),
            Headline("flagged_rate", "broken letter flagged"),
            Headline("false_ko_rate", "false ko on references", better="lower"),
        ),
        case_ok=_critiqued,
        limit=True,
        cases_file="evals/stories/invest_cases.yaml",
    ),
    _stories(
        "estimate",
        "Relative estimate",
        "Leave-one-out on the 5 reference stories: each estimated by `StoryEstimator` from the other four, "
        "its own points hidden. Exact, within one Fibonacci step, stable over the rounds.",
        cost="1 model call per story per round (5 stories; a retry is a second one)",
        headlines=(
            Headline("exact_rate", "exact points"),
            Headline("within_one_step_rate", "within one step"),
            Headline("stability_rate", "stable over the rounds"),
        ),
        case_ok=_estimated,
        repeat=True,
        cases_file="evals/stories/invest_cases.yaml",
    ),
    Kind(
        id="assistant.intent",
        group="Assistant",
        title="Intent read (router)",
        measures="René's `read_intent` (TC.36, ADR-106) on labelled French PO messages: code's rules first, "
        "else the model's read. The intent right per kind (what-if, René's docs, change, question), a "
        "what-if's `simulate_ranking` arguments exactly, a change's action (rev 2 L6.2), the route code "
        "takes, the share of reads that fall back to the agent loop, the seconds per model read.",
        cost="at most 1 model call per case per round (code reads some with none; a retry is a second call)",
        script="evals/intent/run.py",
        args=(),
        exports=RUNS,
        make="make eval-intent PROVIDER={provider} REPEAT={repeat} LIMIT={limit}",
        headlines=(
            Headline("accuracy", "intent right"),
            Headline("slots_exact", "what-if slots exact"),
            Headline("action_exact", "change action right"),
            Headline("fallback_rate", "fell back to the agent", better="lower"),
            Headline("latency.mean_s", "seconds per model read", "number", "lower"),
            _STABILITY,
        ),
        case_ok=_flag("passed"),
        repeat=True,
        limit=True,
        cases_file="evals/intent/cases.yaml",
    ),
    Kind(
        id="assistant.phrasing",
        group="Assistant",
        title="Intent read on the PO's typed style",
        measures="The same `read_intent` on the phrasing set (rev 2, L1.3): messages typed as the PO types "
        "them (no accents, « stp », « pr », « storie »), each labelled with the action René must take. The "
        "intent right overall and per labelled action, and the action a change names (rev 2 L6.2): a request "
        "typed badly must still read as a change, and as the right action.",
        cost="at most 1 model call per case per round (code reads some with none; a retry is a second call)",
        script="evals/intent/run.py",
        args=("--phrasing",),
        exports=RUNS,
        make="make eval-phrasing PROVIDER={provider} REPEAT={repeat} LIMIT={limit}",
        headlines=(
            Headline("accuracy", "intent right"),
            Headline("action_exact", "change action right"),
            Headline("fallback_rate", "fell back to the agent", better="lower"),
            Headline("latency.mean_s", "seconds per model read", "number", "lower"),
            _STABILITY,
        ),
        case_ok=_flag("passed"),
        repeat=True,
        limit=True,
        cases_file="evals/intent/phrasing.yaml",
    ),
)
BY_ID: Mapping[str, Kind] = {k.id: k for k in KINDS}


def kind_of(kind_id: str) -> Kind:
    if (kind := BY_ID.get(kind_id)) is None:
        raise Refused(f"unknown eval kind {kind_id!r}: one of {', '.join(BY_ID)}")
    return kind


def checked(kind: Kind, params: Params) -> Params:
    """The parameters the kind takes, its defaults made explicit where the runner needs them; `Refused`
    for anything else."""
    if kind.providers:
        provider = params.provider
        if provider is None:
            raise Refused(f"{kind.id} calls a model: choose a provider ({', '.join(kind.providers)})")
        if provider not in kind.providers:
            raise Refused(f"{kind.id} runs on {', '.join(kind.providers)} only, not {provider}")
    elif params.provider is not None:
        raise Refused(f"{kind.id} calls no model: no provider to choose")
    if params.repeat is not None and not kind.repeat:
        raise Refused(f"{kind.id} has no rounds to repeat")
    if params.limit is not None and not kind.limit:
        raise Refused(f"{kind.id} takes no limit: it runs every case")
    limit = params.limit
    if limit == "all" and kind.default_limit is None:
        limit = None  # every case is already the default
    if isinstance(limit, int) and limit < 1:
        raise Refused("a limit is at least 1 case (or « all »)")
    return params.model_copy(update={"limit": limit, "repeat": None if params.repeat == 1 else params.repeat})


def command(kind: Kind, params: Params) -> list[str]:
    """The runner's arguments, after its script (relative to the repository)."""
    argv = [kind.script, *kind.args]
    if params.provider is not None:
        argv += ["--provider", params.provider]
    if params.repeat is not None:
        argv += ["--repeat", str(params.repeat)]
    if params.limit is not None:
        argv += ["--limit", str(params.limit)]
    return argv


def make_command(kind: Kind, params: Params) -> str:
    """The make line that launches the same run (the console shows it beside « Run »)."""
    values: dict[str, object] = {
        "provider": params.provider or "",
        "repeat": params.repeat or "",
        "limit": params.limit or "",
    }
    words = kind.make.format(**values).split()
    return " ".join(w for w in words if not w.endswith("="))
