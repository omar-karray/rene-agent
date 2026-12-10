"""René's method, as the code applies it (TU.4 lane C1): one catalogue of topics, read by the chat's
`get_method` tool (French) and rendered into the public reference page (`method/reference`, EN and FR).

Pure code: no I/O, no model, no clock. Drift-proof by construction:
- every number is read from where the rule lives, never typed here: the PO's policy
  (`seed/world/strategy.yaml`, passed in as `MethodRules`), the domain modules' constants or the analysis
  stages' (`analysis/requests/group.py`, `analysis/themes/group.py`: analysis v2, ADR-069), imported;
- every worked example is computed by calling the real pure function (`scoring.score_feature`,
  `triage.triage`, `trends.trend`, the stages' `new_groups`…), and its text is written from the result;
- so a changed threshold changes the topic, the chat's answer and the page; `tests/domain/test_method.py`
checks   each number against its source, `tests/screens/test_method_docs.py` fails when the checked-in page is
stale.

A topic has a key (what the model passes), a title, the rule in short prose, an optional formula, its
parameters (each with where it lives), an optional example, the code it comes from and the product page that
explains why. French is what René says (the tool returns it); English is the reference page's text.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from typing import TYPE_CHECKING, Literal

from app.analysis.grounding import decide, retrieve
from app.analysis.grounding.model import NeedToGround, Section
from app.analysis.requests import group as need_groups
from app.analysis.requests import model as need_model
from app.analysis.requests.model import MAX_REQUESTS_PER_GROUP, OpenNeed
from app.analysis.themes import group as theme_groups
from app.analysis.themes import model as theme_model
from app.analysis.themes.model import MAX_USER_PROBLEMS, UnthemedRequest
from app.domain import clustering, requests, trends
from app.domain.requests import Relation
from app.domain.vocabulary import REQUESTABLE, Channel, FeedbackKind, NeedKind, Resolution, Segment
from app.prioritization.rules import capacity, factors, scoring
from app.prioritization.rules import plan as planning
from app.prioritization.rules import triage as bugs
from app.prioritization.rules.factors import NeedEvidence, PriorityRules
from app.prioritization.rules.scoring import (
    Candidate,
    EffortEstimate,
    EvidenceExclusion,
    FeatureScore,
    ImpactAssessment,
    MoSCoW,
    Quadrant,
)
from app.prioritization.rules.triage import Report, TriageRules
from app.stories.estimation import scale as estimation
from app.stories.review import invest
from app.stories.review.invest import InvestCriterion

if (
    TYPE_CHECKING
):  # the canon's model, only for `MethodRules.of`: the domain never imports the seed at run time
    from app.seed.world import Strategy

Lang = Literal["fr", "en"]
LANGS: tuple[Lang, ...] = ("fr", "en")
REFERENCE_PAGE = "method/reference"  # the generated page, on the docs site (`app/screens/method.py`)
STRATEGY = "seed/world/strategy.yaml"


# ── What a topic is made of ─────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Text:
    """One text in both languages: French is what René says, English is the reference page's."""

    fr: str
    en: str

    def __call__(self, lang: Lang) -> str:
        return self.fr if lang == "fr" else self.en


@dataclass(frozen=True)
class Parameter:
    """One number of a rule, read from where it lives (`source`: a file and a path or a constant's name)."""

    key: str
    label: Text
    value: float
    source: str  # « seed/world/strategy.yaml · triage.blocking_accounts », « …/trends.py · WINDOW »
    percent: bool = False  # a share (0.7) the rule states as a percentage (70 %)

    def shown(self, lang: Lang) -> str:
        return pct(self.value, lang) if self.percent else num(self.value, lang)


@dataclass(frozen=True)
class Example:
    given: Text
    result: Text


@dataclass(frozen=True)
class DocLink:
    """A section of the docs site that explains the why: the page, its heading's anchor in each language."""

    page: str
    anchor: Text

    def path(self, lang: Lang) -> str:
        """The page's URL with its anchor; a section's `index` page is served at the section's root."""
        url = self.page.removesuffix("index").rstrip("/")
        return f"{'/fr' if lang == 'fr' else ''}/{url}/#{self.anchor(lang)}"


@dataclass(frozen=True)
class Topic:
    key: str
    title: Text
    rule: Text
    parameters: tuple[Parameter, ...]
    example: Example | None
    code: tuple[str, ...]  # the modules the rule lives in
    doc: DocLink
    formula: Text | None = None
    aliases: tuple[str, ...] = field(default=())  # folded words naming it (« pic », « s1 »), unique to it


@dataclass(frozen=True)
class Lens:
    id: str
    name: str
    weights: Mapping[Segment, float]


@dataclass(frozen=True)
class MethodRules:
    """The PO's policy the method reads (`strategy.yaml`): scoring and triage rules, lenses, capacity."""

    scoring: PriorityRules
    triage: TriageRules
    lenses: tuple[Lens, ...]
    capacity: float  # story points per sprint (`delivery.sprint_capacity_points`)
    horizon_sprints: int  # the sprints the plan fills (`delivery.horizon_sprints`)
    bug_reserve: float  # the share of the horizon kept for bugs (`delivery.bug_reserve`)

    @classmethod
    def of(cls, strategy: Strategy) -> MethodRules:
        return cls(
            scoring=strategy.scoring,
            triage=strategy.triage,
            lenses=tuple(Lens(x.id, x.name, dict(x.segment_weights)) for x in strategy.lenses),
            capacity=float(strategy.delivery.sprint_capacity_points),
            horizon_sprints=strategy.delivery.horizon_sprints,
            bug_reserve=strategy.delivery.bug_reserve,
        )


# ── Numbers and words as each language writes them ──────────────────────────────────────────────────


def num(x: float | Fraction, lang: Lang) -> str:
    """A number without float noise or trailing zeros, decimal comma in French: 0.395 → « 0,395 »."""
    text = f"{float(x):.4f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if lang == "fr" else text


def pct(share: float | Fraction, lang: Lang) -> str:
    """A share as a percentage: 0.7 → « 70 % » (French) or "70%"."""
    return f"{num(float(share) * 100, lang)}{' %' if lang == 'fr' else '%'}"


def _join(items: Sequence[str], lang: Lang) -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {'et' if lang == 'fr' else 'and'} {items[-1]}"


def _plural(n: float, one: str, many: str) -> str:
    return one if n == 1 else many


KIND_TEXT: dict[FeedbackKind, Text] = {
    "bug": Text("bug", "bug"),
    "feature_request": Text("demande de fonctionnalité", "feature request"),
    "ux": Text("remarque d'ergonomie", "usability remark"),
    "question": Text("question", "question"),
    "praise": Text("compliment", "praise"),
    "churn_risk": Text("risque de départ", "churn risk"),
}
EXCLUSION_TEXT: dict[EvidenceExclusion, Text] = {
    "suspicious_instruction": Text("signalé (consigne adressée à une IA)", "flagged (instructions to an AI)"),
    "bug": Text("bug (part au tri des bugs)", "bug (goes to bug triage)"),
    "not_a_request": Text("pas une demande", "not a request"),
}
QUADRANT_TEXT: dict[Quadrant, Text] = {
    "quick_win": Text("gain rapide", "quick win"),
    "big_bet": Text("pari", "big bet"),
    "fill_in": Text("appoint", "fill-in"),
    "time_sink": Text("gouffre", "time sink"),
}
MOSCOW_TEXT: dict[MoSCoW, str] = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}
CONFIDENCE_TEXT: dict[scoring.ConfidenceLevel, Text] = {
    "low": Text("faible", "low"),
    "medium": Text("moyenne", "medium"),
    "high": Text("forte", "high"),
}
RELATION_TEXT: dict[Relation, Text] = {
    "meme_besoin": Text("même besoin", "same need"),
    "couvre": Text("le couvre", "covers it"),
    "partiel": Text("en partie", "partly"),
    "voisin": Text("voisin", "neighbour"),
    "different": Text("différent", "different"),
}
INVEST_TEXT: dict[invest.InvestKey, Text] = {
    "independent": Text("Indépendante", "Independent"),
    "negotiable": Text("Négociable", "Negotiable"),
    "valuable": Text("Utile", "Valuable"),
    "estimable": Text("Estimable", "Estimable"),
    "small": Text("Petite", "Small"),
    "testable": Text("Testable", "Testable"),
}


def _code(module: object, name: str) -> str:
    """Where a constant lives, as the page shows it: « api/app/domain/trends.py · MIN_RECENT »."""
    path = getattr(module, "__name__", "").replace(".", "/")
    return f"api/{path}.py · {name}"


def _module(module: object) -> str:
    return f"api/{getattr(module, '__name__', '').replace('.', '/')}.py"


# ── Shared fixtures of the worked examples (invented, never the demo's data) ────────────────────────


EXAMPLE_NOW = datetime(2026, 1, 31, 12, tzinfo=UTC)  # a fixed date: an example never reads the clock
# Every « why » is a heading of a method page on the docs site (the anchor contract of the docs plan).
# `tests/screens/test_method_docs.py` checks each anchor against its page, in both languages.
ANALYSIS_PAGE = DocLink(
    "method/understanding-feedback", Text("du-retour-au-thème", "from-feedback-to-themes")
)  # analysis: needs → requests → themes
GROUNDING_PAGE = DocLink("method/understanding-feedback", Text("ancrer-un-besoin", "grounding-a-need"))
RICE_VIEW = DocLink("method/rice", Text("le-score-rice", "the-rice-score"))
PLAN_PAGE = "method/plan"
STORY_CHECKS = DocLink("method/stories", Text("les-contrôles-invest", "the-invest-checks"))


def _evidence(
    n: int,
    *,
    accounts: Sequence[str],
    channels: Sequence[Channel] = ("email",),
    segments: Mapping[str, Segment] | None = None,
    kind: FeedbackKind = "feature_request",
    sentiment: float = -0.6,
    start: int = 1,
) -> tuple[scoring.Evidence, ...]:
    """`n` feedback items spread over `accounts` and `channels` in turn, all on the same side."""
    return tuple(
        scoring.Evidence(
            feedback_id=str(start + i),
            account_id=accounts[i % len(accounts)],
            segment=(segments or {}).get(accounts[i % len(accounts)], "smb"),
            channel=channels[i % len(channels)],
            kind=kind,
            sentiment=sentiment,
        )
        for i in range(n)
    )


def _feature(cid: str, points: float, accounts: int = 4, level: scoring.ImpactLevel = "high") -> Candidate:
    names = [f"A{i + 1}" for i in range(accounts)]
    return Candidate(
        id=cid,
        evidence=_evidence(6, accounts=names, channels=("email", "intake")),
        impact=ImpactAssessment(level=level),
        effort=EffortEstimate(points=points),
    )


# ── The topics ──────────────────────────────────────────────────────────────────────────────────────


def _themes(r: MethodRules) -> Topic:
    """Analysis v2 (ADR-069): code groups requests into themes, with a minimum support; the model names."""
    distance, attach = theme_groups.THEME_DISTANCE, theme_groups.THEME_ATTACH_SIMILARITY
    min_requests, min_feedback = theme_groups.MIN_REQUESTS, theme_groups.MIN_FEEDBACK
    problems = MAX_USER_PROBLEMS
    backed = min_feedback + 1  # a lone request backed by enough feedback
    feedback = iter(range(1, 1000))

    def request(rid: int, vector: list[float], n: int) -> UnthemedRequest:
        return UnthemedRequest(rid, "feature", "t", "d", vector, tuple(next(feedback) for _ in range(n)))

    close = [request(k + 1, [1.0, 0.01 * k, 0.0], 1) for k in range(min_requests)]
    lone = request(min_requests + 1, [0.0, 1.0, 0.0], backed)
    alone = request(min_requests + 2, [0.0, 0.0, 1.0], 1)
    found = theme_groups.new_groups([*close, lone, alone], distance=distance)
    sizes = [len(g.requests) for g in found.groups]
    left = len(found.unsupported)

    def said(lang: Lang) -> str:
        if lang == "fr":
            made = ", ".join(f"{n} {_plural(n, 'demande', 'demandes')}" for n in sizes) or "0"
            return (
                f"{len(sizes)} {_plural(len(sizes), 'thème', 'thèmes')} ({made}) ; {left} "
                f"{_plural(left, 'demande reste', 'demandes restent')} sans thème, "
                f"{_plural(left, 'regroupée', 'regroupées')} à nouveau à l'analyse suivante."
            )
        made = ", ".join(f"{n} {_plural(n, 'request', 'requests')}" for n in sizes) or "0"
        return (
            f"{len(sizes)} {_plural(len(sizes), 'theme', 'themes')} ({made}); {left} "
            f"{_plural(left, 'request stays', 'requests stay')} in no theme, grouped again by the next "
            "analysis."
        )

    return Topic(
        key="themes",
        title=Text("Les thèmes : regrouper les demandes", "Themes: grouping the requests"),
        rule=Text(
            "Le code regroupe les demandes en thèmes, le modèle ne fait que nommer chaque thème. Un thème "
            "regroupe des demandes, pas des retours : chaque demande a un centre, la moyenne des vecteurs de "
            "ses besoins, calculés sur notre machine ; un regroupement hiérarchique (lien moyen, distance "
            "cosinus) fusionne les groupes de demandes tant que leur distance moyenne reste au plus "
            f"{num(distance, 'fr')}, bugs et fonctionnalités ensemble (un bug et une fonctionnalité du même "
            "sujet partagent un thème en deux demandes, et le tri des bugs liste toujours le bug). Un groupe "
            f"devient un thème s'il réunit au moins {min_requests} demandes ou au moins {min_feedback} "
            "retours distincts ; sinon ses demandes restent sans thème et sont regroupées à nouveau à "
            "l'analyse suivante. Une nouvelle demande rejoint un thème existant quand sa similarité moyenne "
            f"avec les demandes du thème est d'au moins {num(attach, 'fr')} ; la rejoindre ne change jamais "
            "le nom du thème. Le modèle lit les demandes les plus appuyées du groupe, jamais un retour "
            f"signalé, et écrit un nom, un résumé et de 1 à {problems} problèmes d'utilisateur, sans aucun "
            "chiffre. Un retour n'appartient à un thème que par les demandes de ses besoins. Même entrée, "
            "même résultat, dans n'importe quel ordre.",
            "Code groups requests into themes; the model only names each theme. A theme groups requests, "
            "not feedback: each request has a centre, the mean of its needs' vectors, computed on our own "
            "machine; hierarchical clustering (average linkage, cosine distance) merges groups of requests "
            f"while their average distance stays at most {num(distance, 'en')}, bugs and features together "
            "(a bug and a feature of one subject share a theme as two requests, and bug triage still lists "
            f"the bug). A group becomes a theme when it holds at least {min_requests} requests or at least "
            f"{min_feedback} distinct feedback items; otherwise its requests stay in no theme and are "
            "grouped again by the next analysis. A new request joins an existing theme when its average "
            f"similarity to the theme's requests is at least {num(attach, 'en')}; joining never renames the "
            "theme. The model reads the group's best-backed requests, never a flagged item, and writes a "
            f"name, a summary and 1 to {problems} user problems, with no figure. A feedback item belongs to "
            "a theme only through its needs' requests. Same input, same result, in any order.",
        ),
        parameters=(
            Parameter(
                "theme_distance",
                Text("distance cosinus moyenne maximale entre demandes", "maximum average cosine distance"),
                distance,
                _code(theme_groups, "THEME_DISTANCE"),
            ),
            Parameter(
                "min_requests",
                Text("demandes au moins pour un thème", "requests at least for a theme"),
                min_requests,
                _code(theme_groups, "MIN_REQUESTS"),
            ),
            Parameter(
                "min_feedback",
                Text("ou retours distincts au moins", "or distinct feedback items at least"),
                min_feedback,
                _code(theme_groups, "MIN_FEEDBACK"),
            ),
            Parameter(
                "attach_similarity",
                Text("similarité pour rejoindre un thème existant", "similarity to join an existing theme"),
                attach,
                _code(theme_groups, "THEME_ATTACH_SIMILARITY"),
            ),
            Parameter(
                "user_problems",
                Text("problèmes d'utilisateur au plus par thème", "user problems at most per theme"),
                problems,
                _code(theme_model, "MAX_USER_PROBLEMS"),
            ),
        ),
        example=Example(
            Text(
                f"{len(close)} demandes très proches l'une de l'autre ; une autre, loin d'elles, appuyée par "
                f"{backed} retours ; une dernière, loin de toutes, appuyée par 1 retour.",
                f"{len(close)} requests very close to each other; another, far from them, backed by {backed} "
                "feedback items; a last one, far from all, backed by 1 item.",
            ),
            Text(said("fr"), said("en")),
        ),
        code=(_module(theme_groups), _module(clustering)),
        doc=ANALYSIS_PAGE,
        aliases=(
            "clustering",
            "cluster",
            "groupe",
            "groupes",
            "sujets",
            "regroupement_des_themes",
            "regroupement_en_themes",
            "regrouper_les_themes",
        ),
    )


def _trends(r: MethodRules) -> Topic:
    window, minimum, growth = trends.WINDOW.days, trends.MIN_RECENT, trends.SPIKE_GROWTH
    recent = minimum + 4
    boundary = math.ceil(Fraction(recent) / (1 + growth))  # the fewest previous items that stop a spike
    few = minimum - 1

    def dates(n_recent: int, n_previous: int) -> list[datetime]:
        day = timedelta(days=1)
        return [EXAMPLE_NOW - day] * n_recent + [EXAMPLE_NOW - trends.WINDOW - day] * n_previous

    cases = [(recent, boundary - 1), (recent, boundary), (few, 0)]
    found = [trends.trend(dates(a, b), EXAMPLE_NOW) for a, b in cases]

    def case(t: trends.Trend, lang: Lang) -> str:
        if lang == "fr":
            why = (
                "en pic"
                if t.spike
                else f"pas en pic (moins de {minimum} récents)"
                if t.recent < minimum
                else f"pas en pic (pas plus de +{pct(growth, 'fr')})"
            )
            return f"{t.recent} contre {t.previous} : {why}"
        why = (
            "spike"
            if t.spike
            else f"no spike (fewer than {minimum} recent)"
            if t.recent < minimum
            else f"no spike (not more than +{pct(growth, 'en')})"
        )
        return f"{t.recent} against {t.previous}: {why}"

    return Topic(
        key="tendances",
        title=Text("Les thèmes en hausse (pic)", "Rising themes (spike)"),
        rule=Text(
            f"Pour chaque thème, le code compte ses retours des {window} derniers jours et des {window} "
            "jours "
            "d'avant, sur l'horloge de démo. Un thème est en pic (« En hausse ») quand il a au moins "
            f"{minimum} "
            f"retours récents et plus de +{pct(growth, 'fr')} par rapport à la période d'avant. Un retour "
            "daté "
            "après l'horloge de démo compte comme récent. Calculé à la lecture des thèmes, jamais "
            "enregistré.",
            f"For each theme, code counts its feedback of the last {window} days and of the {window} days "
            "before, "
            f"on the demo clock. A theme spikes (« En hausse ») when it has at least {minimum} recent items "
            "and "
            f"more than +{pct(growth, 'en')} over the period before. An item dated after the demo clock "
            "counts as "
            "recent. Computed when the themes are read, never stored.",
        ),
        formula=Text(
            f"pic = récents ≥ {minimum} et récents > (1 + {num(growth, 'fr')}) \u00d7 précédents",
            f"spike = recent ≥ {minimum} and recent > (1 + {num(growth, 'en')}) \u00d7 previous",
        ),
        parameters=(
            Parameter(
                "window", Text("jours par période", "days per period"), window, _code(trends, "WINDOW")
            ),
            Parameter(
                "min_recent",
                Text("retours récents au moins", "recent items at least"),
                minimum,
                _code(trends, "MIN_RECENT"),
            ),
            Parameter(
                "spike_growth",
                Text("hausse minimale sur la période d'avant", "growth over the period before"),
                float(growth),
                _code(trends, "SPIKE_GROWTH"),
                percent=True,
            ),
        ),
        example=Example(
            Text(
                f"Retours des {window} derniers jours contre les {window} jours d'avant, pour trois thèmes.",
                f"Items of the last {window} days against the {window} days before, for three themes.",
            ),
            Text(
                " ; ".join(case(t, "fr") for t in found) + ".", "; ".join(case(t, "en") for t in found) + "."
            ),
        ),
        code=(_module(trends),),
        doc=DocLink("app/dashboard", Text("les-blocs", "the-blocks")),
        aliases=(
            "tendance",
            "pic",
            "pics",
            "hausse",
            "spike",
            "trend",
            "trends",
            "monte",
            # phrases naming a theme and its rise: the rise, not the grouping (« thèmes » alone is `themes`)
            "en_hausse",
            "theme_en_hausse",
            "themes_en_hausse",
            "theme_en_pic",
            "themes_en_pic",
            "themes_qui_montent",
        ),
    )


def _requests(r: MethodRules) -> Topic:
    """Analysis v2 (ADR-057, ADR-059): code groups needs into requests per kind; the model writes them."""
    distance, attach = need_groups.NEED_DISTANCE, need_groups.ATTACH_SIMILARITY
    cohesion, most = need_groups.PARTITION_COHESION, MAX_REQUESTS_PER_GROUP
    kind_text = {"feature": Text("fonctionnalité", "feature"), "bug": Text("bug", "bug")}

    def need(nid: int, kind: NeedKind, vector: list[float]) -> OpenNeed:
        return OpenNeed(nid, nid, 0, kind, "besoin", ("citation",), None, vector, False, f"A{nid}")

    asks = [need(k + 1, "feature", [1.0, 0.01 * k, 0.0]) for k in range(3)]
    bug = need(len(asks) + 1, "bug", [1.0, 0.005, 0.0])  # as close to the asks as they are to each other
    lone = need(len(asks) + 2, "feature", [0.0, 0.0, 1.0])
    groups = need_groups.new_groups([*asks, bug, lone], distance=distance)

    def request_fr(kind: NeedKind, n: int) -> str:
        article = "un" if kind == "bug" else "une"
        of = "d'" if n == 1 else "de "
        return f"{article} {kind_text[kind].fr} {of}{n} {_plural(n, 'besoin', 'besoins')}"

    def said(lang: Lang) -> str:
        if lang == "fr":
            parts = [request_fr(g.kind, len(g.needs)) for g in groups]
            return (
                f"{len(groups)} demandes : {', '.join(parts)} ; le bug ne rejoint jamais une demande de "
                "fonctionnalité."
            )
        parts = [
            f"a {kind_text[g.kind].en} of {len(g.needs)} {_plural(len(g.needs), 'need', 'needs')}"
            for g in groups
        ]
        return f"{len(groups)} requests: {', '.join(parts)}; the bug never joins a feature request."

    return Topic(
        key="demandes",
        title=Text("Des besoins aux demandes", "From needs to requests"),
        rule=Text(
            "Le code regroupe les besoins en demandes, le modèle les rédige. Un besoin est une chose que le "
            "produit devrait faire ou cesser de faire, lue dans un retour avec ses citations ; chacun a son "
            "vecteur, calculé sur notre machine. Seuls les besoins nouveaux, les défauts et ceux qui butent "
            "sur une limite connue deviennent des demandes ; un besoin que le produit couvre déjà ou a déjà "
            "livré n'en devient jamais une. Les besoins sont regroupés par type, jamais un bug avec une "
            "fonctionnalité : un regroupement hiérarchique (lien moyen, distance cosinus) les fusionne tant "
            f"que leur distance moyenne reste au plus {num(distance, 'fr')}, et un groupe peut n'avoir qu'un "
            "besoin (une voix isolée n'est jamais perdue). Un nouveau besoin rejoint une demande existante "
            "de son type quand sa similarité moyenne avec les besoins de la demande est d'au moins "
            f"{num(attach, 'fr')}. Un groupe peu cohérent (cohésion sous {num(cohesion, 'fr')}) est montré "
            "au modèle en paquets de besoins presque identiques : le modèle dit lesquels forment une même "
            f"demande, {most} demandes au plus par groupe, et le code vérifie que chaque paquet est placé "
            "une fois. Un besoin signalé (consigne adressée à une IA) n'est jamais montré au modèle : le "
            "code le place dans la demande la plus proche. Chaque demande est ensuite rapprochée du backlog. "
            "Même entrée, même résultat, dans n'importe quel ordre.",
            "Code groups needs into requests; the model writes them. A need is one thing the product should "
            "do or stop doing, read in a feedback item with its quotes; each has its vector, computed on our "
            "own machine. Only new needs, defects and needs that hit a known limit become requests; a need "
            "the product already covers or has shipped never does. Needs are grouped per kind, never a bug "
            "with a feature: hierarchical clustering (average linkage, cosine distance) merges them while "
            f"their average distance stays at most {num(distance, 'en')}, and a group may hold one need (a "
            "lone voice is never lost). A new need joins an existing request of its kind when its average "
            f"similarity to the request's needs is at least {num(attach, 'en')}. A group of low cohesion "
            f"(below {num(cohesion, 'en')}) is shown to the model as buckets of near-identical needs: the "
            f"model says which ones make one request, at most {most} requests per group, and code checks "
            "each bucket is placed once. A flagged need (instructions to an AI) is never shown to the model: "
            "code places it in the nearest request. Each request is then matched against the backlog. Same "
            "input, same result, in any order.",
        ),
        parameters=(
            Parameter(
                "need_distance",
                Text("distance cosinus moyenne maximale entre besoins", "maximum average cosine distance"),
                distance,
                _code(need_groups, "NEED_DISTANCE"),
            ),
            Parameter(
                "attach_similarity",
                Text("similarité pour rejoindre une demande", "similarity to join a request"),
                attach,
                _code(need_groups, "ATTACH_SIMILARITY"),
            ),
            Parameter(
                "partition_cohesion",
                Text(
                    "cohésion sous laquelle le modèle partage le groupe", "cohesion below which it is split"
                ),
                cohesion,
                _code(need_groups, "PARTITION_COHESION"),
            ),
            Parameter(
                "requests_per_group",
                Text("demandes au plus par groupe", "requests at most per group"),
                most,
                _code(need_model, "MAX_REQUESTS_PER_GROUP"),
            ),
        ),
        example=Example(
            Text(
                f"{len(asks)} besoins de fonctionnalité très proches, un besoin de bug tout aussi proche "
                "d'eux, et un besoin de fonctionnalité loin de tous.",
                f"{len(asks)} feature needs very close to each other, a bug need just as close to them, and "
                "a feature need far from all.",
            ),
            Text(said("fr"), said("en")),
        ),
        code=(_module(need_groups), "api/app/analysis/requests/write.py"),
        doc=ANALYSIS_PAGE,
        aliases=(
            "demande",
            "request",
            "requests",
            "besoin",
            "besoins",
            "need",
            "needs",
            "regroupement_des_demandes",
            "regroupement_des_besoins",
            "regrouper_les_demandes",
        ),
    )


def _backlog(r: MethodRules) -> Topic:
    size, floor, parents = requests.SHORTLIST_SIZE, requests.SHORTLIST_FLOOR, requests.PARENT_LIMIT
    matching = [RELATION_TEXT[x] for x in requests.MATCHING]
    one: tuple[Relation, ...] = ("voisin", "couvre", "partiel")
    tie: tuple[Relation, ...] = ("meme_besoin", "partiel", "meme_besoin")
    picked, tied = requests.decide(one), requests.decide(tie)

    def listed(relations: Sequence[Relation], lang: Lang) -> str:
        return ", ".join(f"« {RELATION_TEXT[x](lang)} »" for x in relations)

    def verdict(position: int | None, relations: Sequence[Relation], lang: Lang) -> str:
        if position is None:
            return (
                "aucun rattachement : nouvelle demande, laissée au PO"
                if lang == "fr"
                else "no match: a new request, left to the PO"
            )
        said = RELATION_TEXT[relations[position]](lang)
        if lang == "fr":
            return f"rattachée au ticket n° {position + 1} montré (« {said} »)"
        return f"matched to ticket no. {position + 1} shown (« {said} »)"

    return Topic(
        key="rapprochement_backlog",
        title=Text("Le rapprochement avec le backlog", "Matching the backlog"),
        rule=Text(
            f"Le code montre, le modèle juge, le code tranche. Le code montre au plus {size} tickets du "
            "backlog dont "
            f"le titre est le plus proche de la demande (similarité d'au moins {num(floor, 'fr')}), plus "
            "jusqu'à "
            f"{parents} tickets sous lesquels sont postés des commentaires de la demande (un indice, jamais "
            "un "
            "rattachement). Le modèle donne pour chacun une relation et une raison : "
            f"{_join([f'« {x.fr} »' for x in RELATION_TEXT.values()], 'fr')}. Le code tranche : l'unique "
            f"« {matching[0].fr} », sinon l'unique « {matching[1].fr} » ; une égalité ou rien donne une "
            "nouvelle "
            "demande, laissée au PO. Rien n'est montré au-dessous du seuil : la demande est nouvelle sans "
            "appel au "
            "modèle.",
            f"Code shows, the model judges, code decides. Code shows at most {size} backlog tickets whose "
            "title is "
            f"closest to the request (similarity at least {num(floor, 'en')}), plus up to {parents} tickets "
            "the "
            "request's comments are posted under (a hint, never a match). The model gives each a relation "
            "and a "
            f"reason: {_join([f'« {x.en} »' for x in RELATION_TEXT.values()], 'en')}. Code decides: the only "
            f"« {matching[0].en} », else the only « {matching[1].en} »; a tie or nothing gives a new "
            "request, left "
            "to the PO. Nothing above the floor: the request is new without a model call.",
        ),
        parameters=(
            Parameter(
                "shortlist_size",
                Text("tickets montrés au plus", "tickets shown at most"),
                size,
                _code(requests, "SHORTLIST_SIZE"),
            ),
            Parameter(
                "shortlist_floor",
                Text("similarité minimale", "minimum similarity"),
                floor,
                _code(requests, "SHORTLIST_FLOOR"),
            ),
            Parameter(
                "parent_limit",
                Text("tickets parents montrés au plus", "parent tickets shown at most"),
                parents,
                _code(requests, "PARENT_LIMIT"),
            ),
        ),
        example=Example(
            Text(
                f"Le modèle juge trois tickets montrés : {listed(one, 'fr')} ; puis trois autres : "
                f"{listed(tie, 'fr')}.",
                f"The model judges three tickets shown: {listed(one, 'en')}; then three others: "
                f"{listed(tie, 'en')}.",
            ),
            Text(
                f"Premier cas : {verdict(picked, one, 'fr')}. Second cas : {verdict(tied, tie, 'fr')}.",
                f"First case: {verdict(picked, one, 'en')}. Second case: {verdict(tied, tie, 'en')}.",
            ),
        ),
        code=(_module(requests), "api/app/analysis/requests/match.py"),
        doc=ANALYSIS_PAGE,  # each request is matched with the backlog at the end of the analysis
        aliases=("backlog", "rapprochement", "match", "matching", "correspondance", "ticket", "tickets"),
    )


def _rice(r: MethodRules) -> Topic:
    kinds = [KIND_TEXT[k] for k in sorted(scoring.SCORABLE_KINDS)]
    others = [KIND_TEXT[k] for k in KIND_TEXT if k not in scoring.SCORABLE_KINDS and k != "bug"]
    evidence = (
        *_evidence(6, accounts=("A1", "A2", "A3", "A4"), channels=("email", "intake")),
        *_evidence(1, accounts=("A5",), kind="bug", start=7),
        scoring.Evidence(
            feedback_id="8",
            account_id="A6",
            segment="smb",
            channel="email",
            kind="feature_request",
            sentiment=-0.6,
            suspicious_instruction=True,
        ),
    )
    s = scoring.score_feature(
        Candidate(
            id="exemple",
            evidence=evidence,
            impact=ImpactAssessment(level="high"),
            effort=EffortEstimate(tshirt="M"),
        ),
        r.scoring,
    )
    level = next(x for x in r.scoring.impact_scale if x.level == s.impact.level)

    def result(lang: Lang) -> str:
        def n(x: float) -> str:
            return num(x, lang)

        sums = f"{n(s.reach.value)} \u00d7 {n(s.impact.value)} \u00d7 {n(s.confidence.value)} = {n(s.value)}"
        if lang == "fr":
            return (
                f"{len(s.excluded)} retours écartés : "
                f"{', '.join(f'#{x.feedback_id} {EXCLUSION_TEXT[x.reason].fr}' for x in s.excluded)}. "
                f"Valeur = {sums} ; RICE = {n(s.value)} / {n(s.effort.points)} = {n(s.rice)}."
            )
        return (
            f"{len(s.excluded)} items set aside: "
            f"{', '.join(f'#{x.feedback_id} {EXCLUSION_TEXT[x.reason].en}' for x in s.excluded)}. "
            f"Value = {sums}; RICE = {n(s.value)} / {n(s.effort.points)} = {n(s.rice)}."
        )

    channels = len(s.confidence.channels)
    return Topic(
        key="rice",
        title=Text("Le score RICE", "The RICE score"),
        rule=Text(
            "Le code calcule le score de chaque demande de fonctionnalité à partir de ses retours : "
            "Valeur = Reach \u00d7 Impact \u00d7 Confidence, puis RICE = Valeur / Effort. Seuls comptent les "
            "retours "
            "de type "
            f"{_join([k.fr for k in kinds], 'fr')}. Un bug n'entre jamais dans RICE : RICE pèse la valeur de "
            "quelque "
            "chose de nouveau, un bug est quelque chose de déjà vendu qui ne marche pas ; une demande bug "
            "part au tri "
            "par gravité (sujet triage) et un signalement de bug dans une demande de fonctionnalité est mis "
            "de côté. "
            f"{_join([k.fr.capitalize() if i == 0 else k.fr for i, k in enumerate(others)], 'fr')} ne sont "
            "pas des "
            "demandes. Un retour signalé est exclu de tous les facteurs. Chaque retour écarté reste listé "
            "avec sa "
            "raison. Classement : RICE décroissant ; à égalité, l'effort le plus petit d'abord, puis l'id. "
            "Le modèle "
            "ne donne que le niveau d'Impact (et une taille d'effort quand la story n'est pas estimée) ; "
            "tout le "
            "reste est compté par le code.",
            "Code scores each feature request from its feedback: Value = Reach \u00d7 Impact \u00d7 "
            "Confidence, then "
            f"RICE = Value / Effort. Only {_join([k.en for k in kinds], 'en')} items count. A bug never "
            "enters "
            "RICE: RICE weighs the value of something new, a bug is something already sold that does not "
            "work; a "
            "bug request goes to severity triage (topic triage) and a bug report inside a feature request is "
            "set "
            f"aside. {_join([k.en.capitalize() if i == 0 else k.en for i, k in enumerate(others)], 'en')} "
            "are not "
            "requests. A flagged item is excluded from every factor. Every item set aside stays listed with "
            "its "
            "reason. Ranking: RICE descending; on a tie, the smaller effort first, then the id. The model "
            "only gives "
            "the Impact level (and a size when the story is not estimated); code counts everything else.",
        ),
        formula=Text(
            "RICE = (Reach \u00d7 Impact \u00d7 Confidence) / Effort",
            "RICE = (Reach \u00d7 Impact \u00d7 Confidence) / Effort",
        ),
        parameters=(),
        example=Example(
            Text(
                f"Une demande de {len(evidence)} retours : {s.confidence.items} demandes de "
                f"{len(s.reach.accounts)} "
                f"comptes sur {channels} canaux, toutes du même côté, un bug et un retour signalé. Impact "
                f"« {level.label} », taille {s.effort.tshirt} ({num(s.effort.points, 'fr')} points).",
                f"A request of {len(evidence)} items: {s.confidence.items} asks from {len(s.reach.accounts)} "
                "accounts "
                f"over {channels} channels, all on the same side, one bug and one flagged item. Impact "
                f"« {level.level} », size {s.effort.tshirt} ({num(s.effort.points, 'en')} points).",
            ),
            Text(result("fr"), result("en")),
        ),
        code=(_module(scoring),),
        doc=RICE_VIEW,
        aliases=("score", "scores", "classement", "rang", "ranking", "priorisation", "prioriser"),
    )


_SEGMENTS: dict[str, Segment] = {"A1": "smb", "A2": "smb", "A3": "mid", "A4": "enterprise"}
_REACH_SAMPLE = _evidence(7, accounts=tuple(_SEGMENTS), segments=_SEGMENTS)


def _reach_given(lang: Lang) -> str:
    by = scoring.reach(_REACH_SAMPLE).by_segment
    parts = ", ".join(f"{n} {segment}" for segment, n in by.items())
    if lang == "fr":
        return f"{len(_REACH_SAMPLE)} retours de {sum(by.values())} comptes ({parts})."
    return f"{len(_REACH_SAMPLE)} items from {sum(by.values())} accounts ({parts})."


def _reach(r: MethodRules) -> Topic:
    plain = scoring.reach(_REACH_SAMPLE)
    return Topic(
        key="reach",
        title=Text("Reach (portée)", "Reach"),
        rule=Text(
            "Reach est le nombre de comptes clients distincts derrière les retours retenus, jamais le nombre "
            "de "
            "messages : un compte qui écrit cinq fois compte pour un. Avec une lentille stratégique, Reach "
            "devient "
            "la somme, sur ces comptes, du poids de leur segment (un poids par compte, sujet lentilles). Un "
            "message d'un commercial compte pour le compte qu'il nomme.",
            "Reach is the number of distinct customer accounts behind the scored feedback, never the number "
            "of "
            "messages: an account writing five times counts once. Under a strategy lens, Reach becomes the "
            "sum, "
            "over those accounts, of their segment's weight (one weight per account, topic lentilles). A "
            "sales "
            "rep's message counts for the account it names.",
        ),
        parameters=(),
        example=Example(
            Text(_reach_given("fr"), _reach_given("en")),
            Text(f"Reach = {num(plain.value, 'fr')}.", f"Reach = {num(plain.value, 'en')}."),
        ),
        code=(_module(scoring),),
        doc=RICE_VIEW,
        aliases=("portee", "comptes_distincts"),
    )


def _impact(r: MethodRules) -> Topic:
    steps = r.scoring.impact_scale
    cited, scored = ("1", "2", "9"), ("1", "2", "3")
    found = scoring.impact(ImpactAssessment(level="high", cited_feedback_ids=cited), r.scoring, set(scored))
    label = next(x.label for x in steps if x.level == found.level)
    scale = {lang: ", ".join(f"{x.label} {num(x.value, lang)}" for x in steps) for lang in LANGS}
    return Topic(
        key="impact",
        title=Text("Impact", "Impact"),
        rule=Text(
            "Le modèle choisit un niveau d'Impact sur la grille de la stratégie (chaque niveau a sa "
            "définition), en "
            "citant les retours qui le justifient ; le code traduit le niveau en nombre : "
            f"{scale['fr']}. Une citation hors des retours retenus est ignorée et listée. Le PO peut "
            "corriger le "
            "niveau ; le classement se recalcule sans appel au modèle.",
            "The model picks an Impact level on the strategy's grid (each level has its definition), citing "
            "the "
            f"feedback that justifies it; code turns the level into a number: {scale['en']}. A citation "
            "outside the "
            "scored feedback is ignored and listed. The PO can correct the level; the ranking is recomputed "
            "with no "
            "model call.",
        ),
        parameters=tuple(
            Parameter(
                f"impact_{x.level}",
                Text(
                    f"{x.label} : {' '.join(x.rubric.split())}",
                    f"{x.label} ({x.level}): {' '.join(x.rubric.split())}",
                ),
                x.value,
                f"{STRATEGY} · scoring.impact_scale.{x.level}.value",
            )
            for x in steps
        ),
        example=Example(
            Text(
                f"Le modèle répond « {label} » en citant les retours {', '.join(cited)} ; seuls "
                f"{_join(scored, 'fr')} sont retenus.",
                f"The model answers « {found.level} » citing items {', '.join(cited)}; only "
                f"{_join(scored, 'en')} are "
                "scored.",
            ),
            Text(
                f"Impact = {num(found.value, 'fr')} ; citation ignorée : "
                f"{', '.join(found.ignored_citations)}.",
                f"Impact = {num(found.value, 'en')}; ignored citation: {', '.join(found.ignored_citations)}.",
            ),
        ),
        code=(_module(scoring), "api/app/prioritization/judging/assess.py"),
        doc=DocLink("method/index", Text("qui-juge-qui-calcule", "who-judges-who-computes")),
        aliases=("grille", "niveau"),
    )


def _need_evidence(
    accounts: Sequence[str], channels: Sequence[Channel] = ("email",), *, grounded: bool = False
) -> tuple[NeedEvidence, ...]:
    """One need per entry of `accounts`, spread over `channels` in turn, all on the same side; the first is a
    known limit the documentation confirms (a section cited) when `grounded`, the others are new."""
    return tuple(
        NeedEvidence(
            feedback_id=str(i + 1),
            account_id=account,
            segment="smb",
            channel=channels[i % len(channels)],
            kind="feature_request",
            sentiment=-0.6,
            need_id=i + 1,
            resolution="known_limit" if grounded and i == 0 else "new",
            documented=grounded and i == 0,
        )
        for i, account in enumerate(accounts)
    )


def _confidence(r: MethodRules) -> Topic:
    c = r.scoring.confidence
    values = c.values
    accounts = tuple(f"A{i + 1}" for i in range(c.min_accounts))
    one_voice = ("A1", "A1")
    cases = [
        _need_evidence(accounts, grounded=True),
        _need_evidence(accounts),
        _need_evidence(one_voice, ("email", "intake"), grounded=True),
    ]
    found = [
        factors.confidence(items, r.scoring, pressure=scoring.single_account_pressure(items))
        for items in cases
    ]

    def met(f: factors.RequestConfidence) -> int:
        return sum((f.volume_ok, f.channels_ok, f.agreement_ok, f.grounding_ok))

    def said(f: factors.RequestConfidence, lang: Lang) -> str:
        level = f"{CONFIDENCE_TEXT[f.level](lang)} ({num(f.value, lang)})"
        if f.pressure_cap:
            return level
        return f"{met(f)} {'critères' if lang == 'fr' else 'criteria'} : {level}"

    return Topic(
        key="confiance",
        title=Text("Confidence (confiance)", "Confidence"),
        rule=Text(
            f"Quatre critères, chacun vrai ou faux : volume (au moins {c.min_accounts} comptes distincts : "
            "un compte qui écrit six fois est une seule voix), diversité (au moins "
            f"{c.min_channels} canaux distincts), accord (au moins {pct(c.min_agreement, 'fr')} des "
            f"messages du même côté ; un message neutre, sentiment entre -{num(c.neutral_band, 'fr')} et "
            f"+{num(c.neutral_band, 'fr')}, va avec les deux côtés ; un message compte une fois même quand "
            "il porte deux besoins de la demande) et ancrage (au moins un besoin retenu que la "
            "documentation confirme : une limite connue ou un défaut dont le verdict cite une section du "
            "wiki ; jamais un besoin nouveau, ni un défaut tranché par le code sans section). "
            f"{c.high_criteria} critères remplis ou plus : confiance forte ({num(values['high'], 'fr')}) ; "
            f"{c.medium_criteria} : moyenne ({num(values['medium'], 'fr')}) ; moins : faible "
            f"({num(values['low'], 'fr')}), avec le signal « signal faible ». Pression d'un compte unique : "
            "si toute la demande vient d'un seul compte, ou seulement de collaborateurs internes (un "
            "commercial), la confiance est plafonnée à faible et la demande est signalée ; Reach reste le "
            "vrai nombre de comptes.",
            f"Four criteria, each true or false: volume (at least {c.min_accounts} distinct accounts: an "
            f"account writing six times is one voice), diversity (at least {c.min_channels} distinct "
            f"channels), agreement (at least {pct(c.min_agreement, 'en')} of the messages on the same side; "
            f"a neutral message, sentiment between -{num(c.neutral_band, 'en')} and "
            f"+{num(c.neutral_band, 'en')}, sides with both; a message counts once even when it carries two "
            "needs of the request) and grounding (at least one scored need the documentation confirms: a "
            "known limit or a defect whose verdict cites a wiki section; never a new need, nor a defect "
            f"decided by code with no section). {c.high_criteria} criteria met or more: high "
            f"confidence ({num(values['high'], 'en')}); {c.medium_criteria}: medium "
            f"({num(values['medium'], 'en')}); fewer: low ({num(values['low'], 'en')}), with the « weak "
            "signal » flag. Single-account pressure: when the whole request comes from one account, or only "
            "from internal staff (a sales rep), confidence is capped at low and the request is flagged; "
            "Reach stays the true number of accounts.",
        ),
        parameters=(
            Parameter(
                "min_accounts",
                Text("volume : comptes distincts au moins", "volume: distinct accounts at least"),
                c.min_accounts,
                f"{STRATEGY} · scoring.confidence.min_accounts",
            ),
            Parameter(
                "min_channels",
                Text("diversité : canaux distincts au moins", "diversity: distinct channels at least"),
                c.min_channels,
                f"{STRATEGY} · scoring.confidence.min_channels",
            ),
            Parameter(
                "min_agreement",
                Text("accord : part des messages du même côté", "agreement: share on the same side"),
                c.min_agreement,
                f"{STRATEGY} · scoring.confidence.min_agreement",
                percent=True,
            ),
            Parameter(
                "neutral_band",
                Text("neutre : |sentiment| au plus", "neutral: |sentiment| at most"),
                c.neutral_band,
                f"{STRATEGY} · scoring.confidence.neutral_band",
            ),
            Parameter(
                "high_criteria",
                Text("critères remplis pour une confiance forte", "criteria met for high confidence"),
                c.high_criteria,
                f"{STRATEGY} · scoring.confidence.high_criteria",
            ),
            Parameter(
                "medium_criteria",
                Text("critères remplis pour une confiance moyenne", "criteria met for medium confidence"),
                c.medium_criteria,
                f"{STRATEGY} · scoring.confidence.medium_criteria",
            ),
            *(
                Parameter(
                    f"value_{level}",
                    Text(f"confiance {CONFIDENCE_TEXT[level].fr}", f"{CONFIDENCE_TEXT[level].en} confidence"),
                    values[level],
                    f"{STRATEGY} · scoring.confidence.values.{level}",
                )
                for level in ("high", "medium", "low")
            ),
        ),
        example=Example(
            Text(
                f"{len(accounts)} besoins de {len(accounts)} comptes, tous par e-mail, tous du même côté, "
                "dont un que la documentation donne comme limite connue ; puis les mêmes sans cette "
                "limite ; puis "
                f"{len(one_voice)} besoins d'un seul compte sur 2 canaux, dont une limite connue.",
                f"{len(accounts)} needs from {len(accounts)} accounts, all by e-mail, all on the same side, "
                "one of them a known limit in the documentation; then the same with no known limit; then "
                f"{len(one_voice)} needs from a single account over 2 channels, one a known limit.",
            ),
            Text(
                f"Premier cas : {said(found[0], 'fr')}. Deuxième cas : {said(found[1], 'fr')}. "
                f"Troisième cas : plafonnée par la pression d'un compte unique : {said(found[2], 'fr')}.",
                f"First case: {said(found[0], 'en')}. Second case: {said(found[1], 'en')}. "
                f"Third case: capped by single-account pressure: {said(found[2], 'en')}.",
            ),
        ),
        code=(_module(factors), _module(scoring)),
        doc=RICE_VIEW,
        aliases=("confidence", "accord", "pression", "diversite", "volume"),
    )


def _effort(r: MethodRules) -> Topic:
    sizes = r.scoring.effort_tshirt_points
    table = {lang: ", ".join(f"{t} {num(sizes[t], lang)}" for t in scoring.TSHIRTS) for lang in LANGS}
    stories = {1: 3, 2: 2}  # two approved stories of the request, in points
    override = 13.0
    cases = [
        factors.request_effort(po_points=None, story_points={}, tshirt="L", rules=r.scoring),
        factors.request_effort(po_points=None, story_points=stories, tshirt="L", rules=r.scoring),
        factors.request_effort(po_points=override, story_points=stories, tshirt="L", rules=r.scoring),
    ]
    points = [x.points for x in cases]
    return Topic(
        key="effort",
        title=Text("Effort", "Effort"),
        rule=Text(
            "L'effort est toujours en points de story, comme la capacité de l'équipe. Il vient de la "
            "première de trois sources qui répond, dans cet ordre : la correction du PO ; sinon la somme "
            "des points des stories approuvées ou envoyées de la demande (sujet estimation) ; sinon la "
            "taille de t-shirt donnée par le modèle, traduite en "
            f"points : {table['fr']}. Un effort nul est refusé. Quand le PO corrige l'effort, le classement "
            "se recalcule sans appel au modèle.",
            "Effort is always in story points, like the team's capacity. It comes from the first of three "
            "sources that answers, in this order: the PO's correction; else the sum of the points of the "
            "request's approved or pushed stories (topic estimation); else the model's T-shirt size, mapped "
            f"to points: {table['en']}. A zero effort is refused. When the PO corrects the effort, the "
            "ranking is recomputed with no model call.",
        ),
        parameters=tuple(
            Parameter(
                f"tshirt_{t}",
                Text(f"taille {t}, en points", f"size {t}, in points"),
                sizes[t],
                f"{STRATEGY} · scoring.effort_tshirt_points.{t}",
            )
            for t in scoring.TSHIRTS
        ),
        example=Example(
            Text(
                "Une demande de taille L sans story approuvée ; puis la même avec deux stories approuvées de "
                f"{_join([str(x) for x in stories.values()], 'fr')} points ; puis la même avec une "
                f"correction du PO à {num(override, 'fr')} points.",
                "A request of size L with no approved story; then the same with two approved stories of "
                f"{_join([str(x) for x in stories.values()], 'en')} points; then the same with a PO "
                f"correction of {num(override, 'en')} points.",
            ),
            Text(
                f"Effort = {num(points[0], 'fr')} points (la taille), puis {num(points[1], 'fr')} points "
                f"(la somme des stories), puis {num(points[2], 'fr')} points (la correction du PO).",
                f"Effort = {num(points[0], 'en')} points (the size), then {num(points[1], 'en')} points "
                f"(the stories' sum), then {num(points[2], 'en')} points (the PO's correction).",
            ),
        ),
        code=(_module(factors), _module(scoring)),
        doc=RICE_VIEW,
        aliases=("tshirt", "taille", "cout"),
    )


def _quadrants(r: MethodRules) -> Topic:
    sample = [
        _feature("A", 2, accounts=4, level="high"),
        _feature("B", 13, accounts=4, level="massive"),
        _feature("C", 2, accounts=1, level="low"),
        _feature("D", 13, accounts=1, level="low"),
    ]
    scores = [scoring.score_feature(c, r.scoring) for c in sample]
    lines = scoring.medians(scores)
    assert lines is not None  # four scores
    placed = scoring.quadrants(scores)

    def row(s: FeatureScore, lang: Lang) -> str:
        value, colon = ("valeur", " :") if lang == "fr" else ("value", ":")
        return (
            f"{s.candidate_id} ({value} {num(s.value, lang)}, effort {num(s.effort.points, lang)}){colon} "
            f"{QUADRANT_TEXT[placed[s.candidate_id]](lang)}"
        )

    return Topic(
        key="valeur_effort",
        title=Text("La vue valeur / effort", "The value / effort view"),
        rule=Text(
            "La valeur est Reach \u00d7 Impact \u00d7 Confidence. Chaque demande est placée par rapport aux "
            "médianes "
            "de "
            "valeur et d'effort du lot classé (au moins la médiane = haut) : "
            f"valeur haute et effort bas, {QUADRANT_TEXT['quick_win'].fr} ; valeur et effort hauts, "
            f"{QUADRANT_TEXT['big_bet'].fr} ; valeur et effort bas, {QUADRANT_TEXT['fill_in'].fr} ; valeur "
            "basse et "
            f"effort haut, {QUADRANT_TEXT['time_sink'].fr}.",
            "Value is Reach \u00d7 Impact \u00d7 Confidence. Each request is placed against the medians of "
            "value and "
            "effort "
            "of the ranked set (at least the median = high): "
            f"high value and low effort, {QUADRANT_TEXT['quick_win'].en}; high value and effort, "
            f"{QUADRANT_TEXT['big_bet'].en}; low value and effort, {QUADRANT_TEXT['fill_in'].en}; low value "
            "and "
            f"high effort, {QUADRANT_TEXT['time_sink'].en}.",
        ),
        parameters=(),
        example=Example(
            Text(
                f"Quatre demandes ; médianes : valeur {num(lines.value, 'fr')}, effort "
                f"{num(lines.effort, 'fr')}.",
                f"Four requests; medians: value {num(lines.value, 'en')}, effort {num(lines.effort, 'en')}.",
            ),
            Text(
                " ; ".join(row(s, "fr") for s in scores) + ".", "; ".join(row(s, "en") for s in scores) + "."
            ),
        ),
        code=(_module(scoring),),
        doc=DocLink("method/rice", Text("valeur--effort", "value--effort")),
        aliases=("quadrant", "quadrants", "valeur", "value", "mediane", "medianes"),
    )


def _horizon_of(r: MethodRules, sprints: int | None = None) -> capacity.Horizon:
    """The horizon the plan fills, as `strategy.yaml` gives it (or a trial span)."""
    return capacity.horizon(r.capacity, r.horizon_sprints, r.bug_reserve, sprints=sprints)


def _horizon(r: MethodRules) -> Topic:
    h = _horizon_of(r)
    trial = _horizon_of(r, h.sprints + 1)
    longest = capacity.MAX_SPRINTS
    return Topic(
        key="horizon",
        title=Text("L'horizon du plan", "The plan's horizon"),
        rule=Text(
            f"Le plan couvre {h.sprints} sprints de {num(h.sprint_points, 'fr')} points, soit "
            f"{num(h.total_points, 'fr')} points. Le code en met une part de côté pour les bugs "
            f"(sujet reserve_bugs) : la capacité des fonctionnalités, que MoSCoW remplit (sujet moscow), "
            f"est le reste, {num(h.feature_points, 'fr')} points. Le PO peut essayer un autre nombre de "
            f"sprints, de 1 à {longest}, sur l'écran ou en le demandant à René : l'essai n'est jamais "
            "enregistré et le plan réel ne change pas. Le nombre de sprints et la capacité d'un sprint sont "
            "ceux de la stratégie.",
            f"The plan covers {h.sprints} sprints of {num(h.sprint_points, 'en')} points, "
            f"{num(h.total_points, 'en')} points in all. Code sets a share of it aside for bugs (topic "
            "reserve_bugs): the feature capacity MoSCoW fills (topic moscow) is the rest, "
            f"{num(h.feature_points, 'en')} points. The PO can try another number of sprints, 1 to "
            f"{longest}, on the screen or by asking René: a trial is never saved and the real plan does not "
            "change. The number of sprints and a sprint's capacity are the strategy's.",
        ),
        formula=Text(
            "points du plan = sprints \u00d7 points par sprint",
            "plan points = sprints \u00d7 points per sprint",
        ),
        parameters=(
            Parameter(
                "horizon_sprints",
                Text("sprints du plan", "sprints in the plan"),
                h.sprints,
                f"{STRATEGY} · delivery.horizon_sprints",
            ),
            Parameter(
                "sprint_points",
                Text("points par sprint", "points per sprint"),
                h.sprint_points,
                f"{STRATEGY} · delivery.sprint_capacity_points",
            ),
            Parameter(
                "max_sprints",
                Text("sprints d'essai au plus", "trial sprints at most"),
                longest,
                _code(capacity, "MAX_SPRINTS"),
            ),
        ),
        example=Example(
            Text(
                f"Le plan sur {h.sprints} sprints, puis un essai sur {trial.sprints} sprints.",
                f"The plan over {h.sprints} sprints, then a trial over {trial.sprints} sprints.",
            ),
            Text(
                f"{num(h.total_points, 'fr')} points dont {num(h.reserve_points, 'fr')} pour les bugs et "
                f"{num(h.feature_points, 'fr')} pour les fonctionnalités ; en essai, "
                f"{num(trial.total_points, 'fr')} points dont {num(trial.reserve_points, 'fr')} pour les "
                f"bugs et {num(trial.feature_points, 'fr')} pour les fonctionnalités.",
                f"{num(h.total_points, 'en')} points, {num(h.reserve_points, 'en')} for bugs and "
                f"{num(h.feature_points, 'en')} for features; in the trial, {num(trial.total_points, 'en')} "
                f"points, {num(trial.reserve_points, 'en')} for bugs and {num(trial.feature_points, 'en')} "
                "for features.",
            ),
        ),
        code=(_module(capacity), "api/app/prioritization/ranking.py"),
        doc=DocLink(PLAN_PAGE, Text("horizon-du-plan", "the-horizon")),
        aliases=("horizons", "sprints", "horizon_du_plan", "nombre_de_sprints"),
    )


def _reserve(r: MethodRules) -> Topic:
    h = _horizon_of(r)
    t = r.triage
    day = timedelta(days=1)
    urgent = bugs.URGENT

    def request(fid: int, accounts: int, urgency: int, segment: Segment = "smb") -> bugs.Triage:
        reports = [
            Report(fid * 100 + k, "bug", f"A{fid}{k}", segment, urgency, EXAMPLE_NOW - day, False)
            for k in range(accounts)
        ]
        return bugs.triage(reports, t, EXAMPLE_NOW)

    wide = max(t.large_accounts, t.blocking_accounts)
    lane = {
        "a": request(1, t.blocking_accounts, urgent),  # blocking, not wide
        "b": request(2, wide + 1, 1),  # wide, not blocking
        "c": request(3, 1, 1),  # neither
        "d": request(4, wide, urgent),  # both
    }
    ordered = sorted(lane.items(), key=lambda bug: bugs.sort_key(ord(bug[0]), bug[1]))

    def row(name: str, x: bugs.Triage, lang: Lang) -> str:
        accounts = _plural(
            x.account_count,
            "compte" if lang == "fr" else "account",
            "comptes" if lang == "fr" else "accounts",
        )
        return f"{name} ({x.severity}, {x.account_count} {accounts})"

    def said(lang: Lang) -> str:
        sep = " ; " if lang == "fr" else "; "
        order = " > ".join(row(n, x, lang) for n, x in ordered)
        now = [n for n, x in ordered if x.severity == "S1"]
        first = "« à traiter maintenant »" if lang == "fr" else "« à traiter maintenant » (now)"
        return f"{order}{sep}{', '.join(now)} : {first}."

    reserve = pct(h.bug_reserve, "fr"), pct(h.bug_reserve, "en")
    return Topic(
        key="reserve_bugs",
        title=Text("La réserve bugs", "The bug reserve"),
        rule=Text(
            f"Une part de l'horizon, {reserve[0]} soit {num(h.reserve_points, 'fr')} points sur "
            f"{num(h.total_points, 'fr')}, est réservée aux bugs : le code la retire avant de remplir les "
            f"fonctionnalités, qui disposent des {num(h.feature_points, 'fr')} points restants. Les bugs ne "
            "passent jamais par RICE : ils forment leur propre liste, rangée par gravité (S1, puis S2, puis "
            "S3), à gravité égale par le plus grand nombre de comptes, puis par la demande la plus "
            "ancienne. La réserve dimensionne les fonctionnalités, elle ne raccourcit pas la liste des "
            "bugs. Un bug S1 est à traiter maintenant, hors de tout budget, quelle que soit la réserve. "
            "Une demande n'est jamais dans les deux listes.",
            f"A share of the horizon, {reserve[1]}, that is {num(h.reserve_points, 'en')} points out of "
            f"{num(h.total_points, 'en')}, is kept for bugs: code takes it out before filling the "
            f"features, which have the remaining {num(h.feature_points, 'en')} points. Bugs never go "
            "through RICE: they form their own list, ordered by severity (S1, then S2, then S3), at equal "
            "severity by the most accounts, then by the oldest request. The reserve sizes the features; it "
            "does not shorten the bug list. An S1 bug is for now, outside any budget, whatever the reserve "
            "holds. A request is never in both lists.",
        ),
        parameters=(
            Parameter(
                "bug_reserve",
                Text("part de l'horizon réservée aux bugs", "share of the horizon kept for bugs"),
                h.bug_reserve,
                f"{STRATEGY} · delivery.bug_reserve",
                percent=True,
            ),
        ),
        example=Example(
            Text(
                "Quatre bugs : a, bloquant mais pas large ; b, large mais pas bloquant ; c, ni l'un ni "
                "l'autre ; d, les deux.",
                "Four bugs: a, blocking but not wide; b, wide but not blocking; c, neither; d, both.",
            ),
            Text(said("fr"), said("en")),
        ),
        code=(_module(capacity), _module(planning), _module(bugs)),
        doc=DocLink(PLAN_PAGE, Text("la-réserve-bugs", "the-bug-reserve")),
        aliases=("reserve", "reserves", "reserve_de_bugs", "reserve_bug"),
    )


def _next_sprint(r: MethodRules) -> Topic:
    h = _horizon_of(r)
    budget = h.next_sprint_points
    typed: list[tuple[float, MoSCoW]] = [
        (13.0, "must"),
        (13.0, "must"),
        (8.0, "should"),
        (5.0, "could"),
        (3.0, "could"),
    ]
    above = capacity.cut_line(typed, budget)
    below = [p for p, _ in typed[above:]]
    return Topic(
        key="prochain_sprint",
        title=Text("La ligne du prochain sprint", "The next-sprint line"),
        rule=Text(
            "Le prochain sprint est la tête du plan que la capacité d'un sprint permet. Le code compte "
            f"{num(budget, 'fr')} points de fonctionnalités par sprint (la capacité d'un sprint, "
            f"{num(h.sprint_points, 'fr')} points, moins la réserve bugs de {pct(h.bug_reserve, 'fr')}) et "
            "parcourt le plan dans l'ordre : il prend chaque fonctionnalité tant que le total reste dans ce "
            "budget. La ligne est un préfixe : la première fonctionnalité qui ne tient pas la termine, même "
            "si une plus petite plus bas tiendrait encore ; la première fonctionnalité Won't la termine "
            "aussi, et le code ne met jamais un Won't au-dessus. Les épingles du PO passent avant (sujet "
            "epingles) : le code remplit la place qu'elles laissent.",
            "The next sprint is the head of the plan that one sprint's capacity allows. Code counts "
            f"{num(budget, 'en')} points of features per sprint (a sprint's capacity, "
            f"{num(h.sprint_points, 'en')} points, less the bug reserve of {pct(h.bug_reserve, 'en')}) and "
            "walks the plan in order: it takes each feature while the total stays within that budget. The "
            "line is a prefix: the first feature that does not fit ends it, even if a smaller one further "
            "down would still fit; the first Won't ends it too, and code never puts a Won't above it. The "
            "PO's pins come first (topic epingles): code fills the room they leave.",
        ),
        formula=Text(
            "budget du prochain sprint = points par sprint \u00d7 (1 \u2212 part des bugs)",
            "next-sprint budget = points per sprint \u00d7 (1 \u2212 bug share)",
        ),
        parameters=(
            Parameter(
                "sprint_points",
                Text("points par sprint", "points per sprint"),
                h.sprint_points,
                f"{STRATEGY} · delivery.sprint_capacity_points",
            ),
            Parameter(
                "bug_reserve",
                Text("part des bugs", "bug share"),
                h.bug_reserve,
                f"{STRATEGY} · delivery.bug_reserve",
                percent=True,
            ),
        ),
        example=Example(
            Text(
                "Cinq fonctionnalités dans l'ordre du plan, de "
                f"{_join([num(p, 'fr') for p, _ in typed], 'fr')} points, pour un budget de "
                f"{num(budget, 'fr')} points.",
                f"Five features in plan order, of {_join([num(p, 'en') for p, _ in typed], 'en')} points, "
                f"for a budget of {num(budget, 'en')} points.",
            ),
            Text(
                f"{above} au-dessus de la ligne ({num(sum(p for p, _ in typed[:above]), 'fr')} points) ; "
                f"la suivante ({num(below[0], 'fr')} points) ne tient pas et termine la ligne, bien que "
                f"celles de {_join([num(p, 'fr') for p in below[1:]], 'fr')} points tiendraient encore.",
                f"{above} above the line ({num(sum(p for p, _ in typed[:above]), 'en')} points); the next "
                f"({num(below[0], 'en')} points) does not fit and ends the line, though those of "
                f"{_join([num(p, 'en') for p in below[1:]], 'en')} points would still fit.",
            ),
        ),
        code=(_module(capacity), _module(planning)),
        doc=DocLink(PLAN_PAGE, Text("la-ligne-du-prochain-sprint", "the-next-sprint-line")),
        aliases=("ligne_du_prochain_sprint", "ligne_de_coupure", "coupure", "cut_line"),
    )


def _pins(r: MethodRules) -> Topic:
    budget = _horizon_of(r).next_sprint_points
    names = ["A", "B", "C", "D"]
    rows: list[tuple[float, MoSCoW, planning.SprintPin | None]] = [
        (13.0, "must", None),
        (13.0, "must", None),
        (8.0, "should", None),
        (5.0, "could", None),
    ]

    def pinned(index: int, pin: planning.SprintPin) -> list[tuple[float, MoSCoW, planning.SprintPin | None]]:
        return [(p, c, pin if i == index else None) for i, (p, c, _) in enumerate(rows)]

    def above(sprint_rows: list[tuple[float, MoSCoW, planning.SprintPin | None]]) -> tuple[str, ...]:
        line = planning.sprint_line(sprint_rows, budget)
        return tuple(names[i] for i in line.order[: line.cut])

    plain = above(rows)
    in_c = above(pinned(2, "in"))
    out_a = above(pinned(0, "out"))
    heavy: list[tuple[float, MoSCoW, planning.SprintPin | None]] = [
        (p, c, "in" if i < 3 else None) for i, (p, c, _) in enumerate(rows)
    ]
    over = planning.sprint_line(heavy, budget).pinned_points

    def listed(x: tuple[str, ...], lang: Lang) -> str:
        return _join(list(x), lang)

    return Topic(
        key="epingles",
        title=Text("Les épingles du prochain sprint", "Next-sprint pins"),
        rule=Text(
            "Le PO peut forcer une fonctionnalité dans le prochain sprint (« Mettre dans le prochain "
            "sprint ») ou l'en écarter (« Pas ce sprint »). Une épingle agit sur la ligne du prochain "
            "sprint seulement (sujet prochain_sprint) : MoSCoW sur l'horizon est calculé comme sans "
            "épingle, et la catégorie d'une fonctionnalité ne change pas. Les fonctionnalités épinglées "
            "dedans passent au-dessus de la ligne en premier, dans l'ordre du plan, quelle que soit leur "
            "catégorie et quels que soient leurs points ; le code remplit ensuite la place qu'elles "
            f"laissent (les {num(budget, 'fr')} points du sprint moins les leurs) avec les fonctionnalités "
            "non épinglées, dans l'ordre du plan, en sautant celles épinglées dehors. Si les épingles "
            "dépassent à elles seules la capacité du sprint, elles restent toutes au-dessus de la ligne et "
            "le plan le dit : rien n'est retiré en silence. Une épingle se défait comme tout changement du "
            "PO.",
            "The PO can force a feature into the next sprint (« Mettre dans le prochain sprint ») or keep "
            "it out (« Pas ce sprint »). A pin acts on the next-sprint line only (topic prochain_sprint): "
            "MoSCoW over the horizon is computed as without pins, and a feature's category does not "
            "change. The features pinned in go above the line first, in plan order, whatever their "
            "category and their points; code then fills the room they leave (the sprint's "
            f"{num(budget, 'en')} points less theirs) with the unpinned features, in plan order, skipping "
            "the ones pinned out. If the pins alone exceed the sprint's capacity, they all stay above the "
            "line and the plan says so: nothing is dropped silently. A pin is undone like any change of "
            "the PO's.",
        ),
        parameters=(),
        example=Example(
            Text(
                f"Quatre fonctionnalités dans l'ordre du plan, A, B, C et D, de "
                f"{_join([num(p, 'fr') for p, _, _ in rows], 'fr')} points, pour un budget de "
                f"{num(budget, 'fr')} points. Sans épingle ; C épinglée dedans ; A épinglée dehors ; A, B "
                "et C épinglées dedans.",
                f"Four features in plan order, A, B, C and D, of "
                f"{_join([num(p, 'en') for p, _, _ in rows], 'en')} points, for a budget of "
                f"{num(budget, 'en')} points. With no pin; C pinned in; A pinned out; A, B and C pinned in.",
            ),
            Text(
                f"Au-dessus de la ligne : {listed(plain, 'fr')} ; puis {listed(in_c, 'fr')} ; puis "
                f"{listed(out_a, 'fr')} ; enfin A, B et C, soit {num(over, 'fr')} points épinglés pour "
                f"{num(budget, 'fr')} de capacité, tous gardés.",
                f"Above the line: {listed(plain, 'en')}; then {listed(in_c, 'en')}; then "
                f"{listed(out_a, 'en')}; finally A, B and C, {num(over, 'en')} points pinned for "
                f"{num(budget, 'en')} of capacity, all kept.",
            ),
        ),
        code=(_module(planning), "api/app/prioritization/overrides/model.py"),
        doc=DocLink(PLAN_PAGE, Text("épingles", "pins")),
        aliases=("epingle", "epingler", "epingles_du_prochain_sprint", "pin", "pins"),
    )


def _grounding(r: MethodRules) -> Topic:
    k, floor, chars = retrieve.GROUND_K, retrieve.GROUND_FLOOR, retrieve.SECTION_CHARS
    resolutions: dict[Resolution, Text] = {
        "exists": Text("existe", "exists"),
        "shipped": Text("livré", "shipped"),
        "known_limit": Text("limite connue", "known limit"),
        "defect": Text("défaut", "defect"),
        "new": Text("nouveau", "new"),
    }
    asked = [x for x in resolutions if x in REQUESTABLE]  # the ones that become requests
    answered = [x for x in resolutions if x not in REQUESTABLE]
    close = [Section(1, "p", "a", "Page", "Titre", "texte", floor + 0.1, False)]
    far = [Section(2, "p", "b", "Page", "Titre", "texte", floor - 0.1, False)]
    need_bug = NeedToGround(1, 1, "bug", "énoncé", ("citation",), None)
    need_feature = NeedToGround(2, 2, "feature", "énoncé", ("citation",), None)
    skipped = [
        (decide.below_floor(far, floor), decide.decided_by_code(1, need, far, floor).resolution)
        for need in (need_bug, need_feature)
    ]
    kinds = [decide.kind_after(x, "feature") for x in ("defect", "known_limit", "new")]
    assert not decide.below_floor(close, floor) and skipped[0][0]
    names = {lang: [resolutions[x](lang) for x in resolutions] for lang in LANGS}

    def kind(x: NeedKind, lang: Lang) -> str:
        return {"feature": Text("fonctionnalité", "feature"), "bug": Text("bug", "bug")}[x](lang)

    return Topic(
        key="ancrage",
        title=Text(
            "L'ancrage : vérifier un besoin dans la documentation", "Grounding a need in the documentation"
        ),
        rule=Text(
            "Chaque besoin lu dans un retour est vérifié dans la documentation de Cadenza (son wiki, en "
            f"français) avant de devenir une demande. Le code cherche les {k} sections les plus proches du "
            "besoin (similarité cosinus, vecteurs calculés sur notre machine) et en montre au plus "
            f"{chars} caractères chacune. Si la meilleure similarité est sous {num(floor, 'fr')}, ou s'il "
            "n'y a aucune section, le code tranche seul, sans appel au modèle : « défaut » quand la "
            "lecture y a vu un bug, sinon « nouveau ». Sinon le modèle rend un verdict par besoin, avec "
            f"les sections citées et une raison : {_join([f'« {x} »' for x in names['fr']], 'fr')}. Le code "
            "vérifie la réponse (chaque besoin jugé une fois, chaque citation parmi les sections montrées, "
            "un verdict autre que « nouveau » appuyé sur au moins une section, « livré » sur une note de "
            "version) et la renvoie au modèle une fois s'il y a une erreur. Seuls "
            f"{_join([f'« {resolutions[x].fr} »' for x in asked], 'fr')} deviennent des demandes ; un besoin "
            f"{_join([f'« {resolutions[x].fr} »' for x in answered], 'fr').replace(' et ', ' ou ')} reçoit "
            "une réponse de la documentation et n'est jamais classé. Le type du besoin suit le verdict, "
            "par code : « défaut » est un bug, « limite connue » une fonctionnalité ; dans les autres cas "
            "la description du client fait foi. Un retour dont tous les besoins sont répondus devient une "
            "question. Un besoin « limite connue » ou « défaut » compte comme ancrage dans la confiance "
            "quand son verdict cite une section (sujet confiance) : un « défaut » tranché par le code, "
            "sans section, n'y compte pas. Un retour signalé comme consigne à une IA est jugé sur les "
            "énoncés, jamais sur le texte du client.",
            "Each need read in a feedback item is checked against Cadenza's documentation (its wiki, in "
            f"French) before it becomes a request. Code looks for the {k} sections closest to the need "
            f"(cosine similarity, vectors computed on our own machine) and shows at most {chars} "
            f"characters of each. If the best similarity is below {num(floor, 'en')}, or there is no "
            "section, code decides alone, with no model call: « defect » when the reading saw a bug, "
            "else « new ». Otherwise the model returns one verdict per need, with the sections it cites and "
            f"a reason: {_join([f'« {x} »' for x in names['en']], 'en')}. Code checks the answer (each need "
            "judged once, each citation among the sections shown, a verdict other than « new » resting on "
            "at least one section, « shipped » on a release note) and sends it back to the model once when "
            "there is an error. Only "
            f"{_join([f'« {resolutions[x].en} »' for x in asked], 'en')} become requests; a need that is "
            f"{_join([f'« {resolutions[x].en} »' for x in answered], 'en').replace(' and ', ' or ')} is "
            "answered by the documentation and never ranked. The need's "
            "kind follows the verdict, by code: « defect » is a bug, « known limit » a feature; in the "
            "other cases the customer's description stands. A feedback item whose needs are all answered "
            "becomes a question. A « known limit » or « defect » need counts as grounding in confidence "
            "when its verdict cites a section (topic confiance): a « defect » decided by code, with no "
            "section, does not. A feedback flagged as instructions to an AI is judged on the statements, "
            "never on the customer's text.",
        ),
        parameters=(
            Parameter(
                "ground_k",
                Text("sections montrées par besoin", "sections shown per need"),
                k,
                _code(retrieve, "GROUND_K"),
            ),
            Parameter(
                "ground_floor",
                Text("similarité sous laquelle le code tranche seul", "similarity below which code decides"),
                floor,
                _code(retrieve, "GROUND_FLOOR"),
            ),
            Parameter(
                "section_chars",
                Text("caractères montrés par section", "characters shown per section"),
                chars,
                _code(retrieve, "SECTION_CHARS"),
            ),
        ),
        example=Example(
            Text(
                f"Deux besoins dont aucune section n'approche la similarité {num(floor, 'fr')} : l'un lu "
                "comme un bug, l'autre comme une fonctionnalité ; puis un besoin de fonctionnalité jugé "
                "« défaut », « limite connue » ou « nouveau ».",
                f"Two needs for which no section reaches similarity {num(floor, 'en')}: one read as a bug, "
                "the other as a feature; then a feature need judged « defect », « known limit » or « new ».",
            ),
            Text(
                f"Sous le seuil, le code tranche : {resolutions[skipped[0][1]]('fr')} pour le bug, "
                f"{resolutions[skipped[1][1]]('fr')} pour la fonctionnalité. Après le verdict, le type "
                f"devient : {', '.join(kind(x, 'fr') for x in kinds)}.",
                f"Below the floor, code decides: {resolutions[skipped[0][1]]('en')} for the bug, "
                f"{resolutions[skipped[1][1]]('en')} for the feature. After the verdict the kind "
                f"becomes: {', '.join(kind(x, 'en') for x in kinds)}.",
            ),
        ),
        code=(_module(retrieve), _module(decide), "api/app/analysis/grounding/judge.py"),
        doc=GROUNDING_PAGE,
        aliases=("grounding", "ancrer", "ancre", "resolution", "resolutions", "limite_connue", "known_limit"),
    )


def _moscow(r: MethodRules) -> Topic:
    shares = r.scoring.moscow
    horizon = _horizon_of(r)
    feature_capacity = horizon.feature_points
    budgets = {k: feature_capacity * getattr(shares, k) for k in scoring.COMMITTED}
    cap = r.scoring.ceiling_cap
    ranked = scoring.rank(scoring.score_feature(_feature(f"P{p}", 13), r.scoring) for p in range(8))
    decisions = scoring.moscow(ranked, feature_capacity, shares)
    by_category = {c: sum(1 for d in decisions if d.category == c) for c in MOSCOW_TEXT}
    capped, was_capped = capacity.cap_ceiling("must", cap.flags, cap)
    flag_text = {
        "single_account_pressure": Text("la pression d'un compte unique", "single-account pressure"),
        "weak_signal": Text("un signal faible", "a weak signal"),
        "suspicious_evidence_excluded": Text("un retour signalé", "a flagged item"),
        "no_evidence": Text("aucune preuve", "no evidence"),
    }

    def counted(lang: Lang) -> str:
        return ("; " if lang == "en" else " ; ").join(
            f"{n} {MOSCOW_TEXT[c]}" for c, n in by_category.items() if n
        )

    def flags(lang: Lang) -> str:
        return (" ou " if lang == "fr" else " or ").join(flag_text[f](lang) for f in cap.flags)

    return Topic(
        key="moscow",
        title=Text("MoSCoW et la capacité", "MoSCoW and capacity"),
        rule=Text(
            "Le modèle propose une catégorie pour chaque demande ; le code applique la règle de capacité "
            "(règle DSDM), en parts cumulées de la capacité des fonctionnalités de l'horizon "
            f"({horizon.sprints} sprints de {num(r.capacity, 'fr')} points, moins "
            f"{pct(horizon.bug_reserve, 'fr')} réservés aux bugs, soit "
            f"{num(feature_capacity, 'fr')} points ; "
            "sujet horizon) : Must "
            f"au plus {pct(shares.must, 'fr')} ({num(budgets['must'], 'fr')} points), Must + Should au plus "
            f"{pct(shares.should, 'fr')} ({num(budgets['should'], 'fr')} points), Must + Should + Could au "
            f"plus {pct(shares.could, 'fr')} ({num(budgets['could'], 'fr')} points) ; ce qui ne tient pas "
            "est Won't (« Pas cet horizon »). Les Must passent en premier : le code place d'abord les "
            "demandes proposées Must, puis Should, puis Could, chacune dans l'ordre du classement RICE, "
            "et donne à chacune la plus haute catégorie, à partir de sa proposition, qui respecte tous les "
            "budgets cumulés. La proposition est un plafond : le code peut rétrograder, jamais promouvoir ; "
            "sans proposition, une demande peut aller jusqu'à Must. Plafond des signaux faibles : une "
            f"demande qui porte {flags('fr')} ne peut pas être proposée au-dessus de {MOSCOW_TEXT[cap.cap]}, "
            "ce que le code applique à la proposition du modèle ; le plafond que le PO fixe lui-même n'est "
            "jamais réduit. Le plan range ensuite les fonctionnalités par catégorie (Must, Should, Could, "
            "Won't), puis par rang RICE dans chaque catégorie. Chaque décision garde sa raison.",
            "The model proposes a category for each request; code applies the capacity rule (the DSDM rule), "
            "as cumulative shares of the horizon's feature capacity "
            f"({horizon.sprints} sprints of {num(r.capacity, 'en')} points, less "
            f"{pct(horizon.bug_reserve, 'en')} kept for bugs, {num(feature_capacity, 'en')} points; "
            "topic horizon): Must "
            f"at most {pct(shares.must, 'en')} ({num(budgets['must'], 'en')} points), Must + Should at most "
            f"{pct(shares.should, 'en')} ({num(budgets['should'], 'en')} points), Must + Should + Could at "
            f"most {pct(shares.could, 'en')} ({num(budgets['could'], 'en')} points); what does not fit is "
            "Won't (« Pas cet horizon »). Musts go first: code places the requests proposed Must first, "
            "then Should, then Could, each in RICE ranking order, and gives each the highest category, "
            "from its proposal down, that keeps every cumulative budget. The proposal is a ceiling: code "
            "may demote, never promote; with no proposal a request may reach Must. Weak-signal ceiling: a "
            f"request that carries {flags('en')} cannot be proposed above {MOSCOW_TEXT[cap.cap]}; code "
            "applies this to the model's proposal, and the ceiling the PO sets herself is never lowered. "
            "The plan then orders the features by category (Must, Should, Could, Won't), then by RICE rank "
            "within each category. Every decision keeps its reason.",
        ),
        parameters=(
            Parameter(
                "capacity",
                Text("capacité d'un sprint, en points", "sprint capacity, in points"),
                r.capacity,
                f"{STRATEGY} · delivery.sprint_capacity_points",
            ),
            Parameter(
                "horizon_sprints",
                Text("sprints de l'horizon", "sprints in the horizon"),
                horizon.sprints,
                f"{STRATEGY} · delivery.horizon_sprints",
            ),
            Parameter(
                "bug_reserve",
                Text("part de l'horizon réservée aux bugs", "share of the horizon kept for bugs"),
                horizon.bug_reserve,
                f"{STRATEGY} · delivery.bug_reserve",
                percent=True,
            ),
            *(
                Parameter(
                    f"share_{k}",
                    Text(
                        f"part cumulée {' + '.join(MOSCOW_TEXT[c] for c in scoring.COMMITTED[: i + 1])}",
                        f"cumulative share {' + '.join(MOSCOW_TEXT[c] for c in scoring.COMMITTED[: i + 1])}",
                    ),
                    getattr(shares, k),
                    f"{STRATEGY} · scoring.moscow.{k}",
                    percent=True,
                )
                for i, k in enumerate(scoring.COMMITTED)
            ),
        ),
        example=Example(
            Text(
                "Huit demandes de 13 points, toutes proposées Must, classées ; puis une demande proposée "
                "Must qui porte un signal faible.",
                "Eight requests of 13 points, all proposed Must, ranked; then a request proposed Must that "
                "carries a weak signal.",
            ),
            Text(
                f"{counted('fr')}. Avec le signal faible, le plafond passe de Must à "
                f"{MOSCOW_TEXT[capped]}{'' if was_capped else ' (inchangé)'}.",
                f"{counted('en')}. With the weak signal, the ceiling goes from Must to "
                f"{MOSCOW_TEXT[capped]}{'' if was_capped else ' (unchanged)'}.",
            ),
        ),
        code=(_module(scoring), _module(capacity)),
        doc=DocLink(PLAN_PAGE, Text("moscow", "moscow")),
        aliases=(
            "capacite",
            "capacity",
            "must",
            "should",
            "could",
            "wont",
            "budget",
            "sprint",
            "plafond",
            "plafond_signal_faible",
            "signal_faible",
            "weak_signal",
        ),
    )


def _lenses(r: MethodRules) -> Topic:
    plain = scoring.reach(_REACH_SAMPLE).value
    under = [(lens, scoring.reach(_REACH_SAMPLE, lens.weights).value) for lens in r.lenses]

    def weights(lens: Lens, lang: Lang) -> str:
        return ", ".join(f"{s} {num(w, lang)}" for s, w in lens.weights.items())

    def listed(lang: Lang) -> str:
        sep = " ; " if lang == "fr" else "; "
        return sep.join(f"« {lens.name} » ({lens.id}) : {weights(lens, lang)}" for lens in r.lenses)

    return Topic(
        key="lentilles",
        title=Text("Les lentilles stratégiques", "Strategy lenses"),
        rule=Text(
            "Une lentille repondère les segments dans Reach, et seulement là : Reach devient la somme, sur "
            "les "
            "comptes distincts, du poids de leur segment. Impact, Confidence et Effort ne changent pas "
            "(expliquer, "
            f"pas déformer). Les lentilles de la stratégie : {listed('fr')}.",
            "A lens reweights the segments in Reach, and only there: Reach becomes the sum, over the "
            "distinct "
            "accounts, of their segment's weight. Impact, Confidence and Effort do not change (explain, "
            "don't "
            f"distort). The strategy's lenses: {listed('en')}.",
        ),
        parameters=tuple(
            Parameter(
                f"{lens.id}.{segment}",
                Text(f"{lens.name} · poids {segment}", f"{lens.name} · {segment} weight"),
                weight,
                f"{STRATEGY} · lenses.{lens.id}.segment_weights.{segment}",
            )
            for lens in r.lenses
            for segment, weight in lens.weights.items()
        ),
        example=Example(
            Text(_reach_given("fr"), _reach_given("en")),
            Text(
                f"Reach sans lentille = {num(plain, 'fr')} ; "
                + " ; ".join(f"avec « {lens.name} » = {num(v, 'fr')}" for lens, v in under)
                + ".",
                f"Reach with no lens = {num(plain, 'en')}; "
                + "; ".join(f"with « {lens.name} » = {num(v, 'en')}" for lens, v in under)
                + ".",
            ),
        ),
        code=(_module(scoring), "api/app/prioritization/strategy.py"),
        doc=DocLink("method/strategy-lenses", Text("choisir-une-lentille", "choosing-a-lens")),
        aliases=("lentille", "lens", "lenses", "strategie", "segment", "segments", "poids"),
    )


def _triage(r: MethodRules) -> Topic:
    t = r.triage
    blocking, large, urgent = t.blocking_accounts, t.large_accounts, bugs.URGENT
    day = timedelta(days=1)

    def report(fid: int, account: str, segment: Segment, urgency: int) -> Report:
        return Report(fid, "bug", account, segment, urgency, EXAMPLE_NOW - day, False)

    smaller = [report(k + 1, f"A{k}", "smb", urgent) for k in range(blocking)]
    smaller.append(report(blocking + 1, "A0", "smb", urgent))  # the same account again: still one account
    calm = 1  # the bottom of the urgency scale
    wider = [*smaller, report(blocking + 2, "E1", "enterprise", calm)]
    first, second = bugs.triage(smaller, t, EXAMPLE_NOW), bugs.triage(wider, t, EXAMPLE_NOW)

    def yes(flag: bool, lang: Lang) -> str:
        return ("oui" if flag else "non") if lang == "fr" else ("yes" if flag else "no")

    def said(x: bugs.Triage, lang: Lang) -> str:
        if lang == "fr":
            return f"bloquant {yes(x.blocking, 'fr')}, large {yes(x.large, 'fr')} : {x.severity}"
        return f"blocking {yes(x.blocking, 'en')}, wide {yes(x.large, 'en')}: {x.severity}"

    return Topic(
        key="triage",
        title=Text("Le tri des bugs (S1 à S3)", "Bug triage (S1 to S3)"),
        rule=Text(
            "Une demande bug n'est jamais classée par RICE : RICE pèse la valeur de quelque chose de "
            "nouveau, un bug "
            "est quelque chose de déjà vendu qui ne marche pas. La priorisation la met de côté et le code "
            "lui donne "
            "une gravité, sans modèle, à partir de ses signalements de bug, comptés en comptes, jamais en "
            "messages. "
            f"Bloquant : au moins {blocking} comptes ont envoyé un signalement d'urgence {urgent} (le haut "
            "de "
            f"l'échelle d'urgence de l'extraction : quelque chose est cassé). Large : au moins {large} "
            "comptes le "
            "signalent, ou l'un d'eux est un compte enterprise. S1 = bloquant et large, S2 = l'un des deux, "
            "S3 = "
            "aucun. Un signalement signalé comme consigne à une IA est écarté et listé ; un auteur sans "
            "compte est "
            "un signalement, pas un compte. L'ancienneté (premier et dernier signalement, tendance) "
            "s'affiche à "
            "côté, elle ne change pas la gravité. Calculé à la lecture, jamais enregistré.",
            "A bug request is never ranked by RICE: RICE weighs the value of something new, a bug is "
            "something "
            "already sold that does not work. Prioritization sets it aside and code gives it a severity, "
            "with no "
            "model, from its bug reports, counted in accounts, never in messages. Blocking: at least "
            f"{blocking} accounts sent a report of urgency {urgent} (the top of extraction's urgency scale: "
            f"something is broken). Wide: at least {large} accounts report it, or one of them is an "
            "enterprise "
            "account. S1 = blocking and wide, S2 = one of the two, S3 = neither. A report flagged as "
            "instructions "
            "to an AI is set aside and listed; an author of no account is a report, not an account. Recency "
            "(first "
            "and last report, trend) is shown beside it and never changes the severity. Computed when read, "
            "never "
            "stored.",
        ),
        formula=Text(
            "S1 = bloquant et large ; S2 = bloquant ou large ; S3 = ni l'un ni l'autre",
            "S1 = blocking and wide; S2 = blocking or wide; S3 = neither",
        ),
        parameters=(
            Parameter(
                "blocking_accounts",
                Text("bloquant : comptes en urgence au moins", "blocking: urgent accounts at least"),
                blocking,
                f"{STRATEGY} · triage.blocking_accounts",
            ),
            Parameter(
                "urgent",
                Text("urgence qui rend bloquant", "urgency that makes it blocking"),
                urgent,
                _code(bugs, "URGENT"),
            ),
            Parameter(
                "large_accounts",
                Text("large : comptes touchés au moins", "wide: accounts reporting at least"),
                large,
                f"{STRATEGY} · triage.large_accounts",
            ),
        ),
        example=Example(
            Text(
                f"{len(smaller)} signalements de {first.account_count} comptes smb, tous en urgence {urgent} "
                "; puis "
                f"les mêmes plus un signalement d'un compte enterprise, en urgence {calm}.",
                f"{len(smaller)} reports from {first.account_count} smb accounts, all at urgency {urgent}; "
                "then the "
                f"same plus one report from an enterprise account, at urgency {calm}.",
            ),
            Text(
                f"Premier cas : {said(first, 'fr')}. Second cas : {said(second, 'fr')}.",
                f"First case: {said(first, 'en')}. Second case: {said(second, 'en')}.",
            ),
        ),
        code=(_module(bugs),),
        doc=DocLink("method/bug-triage", Text("comment-un-bug-est-trié", "how-a-bug-is-triaged")),
        aliases=(
            "bug",
            "bugs",
            "severite",
            "severity",
            "gravite",
            "s1",
            "s2",
            "s3",
            "bloquant",
            "blocking",
            "tri",
            "tri_des_bugs",
            "gravite_des_bugs",
        ),
    )


def _estimation(r: MethodRules) -> Topic:
    scale, split = estimation.FIBONACCI, estimation.SPLIT_ABOVE
    first_split = next((p for p in scale if estimation.split_suggested(p)), None)
    smaller, bigger = scale[2], scale[3]  # two neighbouring steps of the scale
    checks = [(bigger, smaller), (smaller, bigger)]  # (the story's points, a reference's), « plus grosse »
    results = [estimation.consistent(points, "plus_grosse", ref) for points, ref in checks]

    def said(lang: Lang) -> str:
        bigger_than = "plus grosse que" if lang == "fr" else "bigger than"
        ok = Text("cohérent", "consistent")(lang)
        ko = Text("refusé (contradiction, une nouvelle tentative)", "refused (a contradiction, one retry)")(
            lang
        )
        parts = [
            f"{points} points, « {bigger_than} » une référence de {ref} : {ok if fine else ko}"
            if lang == "fr"
            else f"{points} points, « {bigger_than} » a reference of {ref}: {ok if fine else ko}"
            for (points, ref), fine in zip(checks, results, strict=True)
        ]
        return (" ; " if lang == "fr" else "; ").join(parts)

    split_text = {
        "fr": f" ; à {first_split} points, le code demande un découpage" if first_split else "",
        "en": f"; at {first_split} points, code asks for a split" if first_split else "",
    }
    return Topic(
        key="estimation",
        title=Text("L'estimation relative", "Relative estimation"),
        rule=Text(
            "Une story est estimée par comparaison avec les stories de référence de l'équipe, jamais en "
            "jours, sur "
            f"l'échelle de Fibonacci ({', '.join(map(str, scale))}). Le modèle dit pour chaque référence si "
            "la story "
            "est plus petite, comparable ou plus grosse ; le code vérifie que ces comparaisons tiennent avec "
            "les "
            "points (plus grosse : au moins les points de la référence ; plus petite : au plus ; comparable "
            ": le "
            "même pas de l'échelle ou un pas d'écart) et refuse sinon. Au-dessus de "
            f"{split} points, une story est trop grosse pour un sprint : le code demande au modèle de la "
            "découper.",
            "A story is estimated by comparison with the team's reference stories, never in days, on the "
            "Fibonacci "
            f"scale ({', '.join(map(str, scale))}). The model says for each reference whether the story is "
            "smaller, "
            "comparable or bigger; code checks those comparisons hold with the points (bigger: at least the "
            "reference's points; smaller: at most; comparable: the same step of the scale or one step apart) "
            "and "
            f"refuses otherwise. Above {split} points a story is too big for a sprint: code asks the model "
            "to "
            "split it.",
        ),
        parameters=(
            Parameter(
                "split_above",
                Text("découpage au-dessus de, en points", "split above, in points"),
                split,
                _code(estimation, "SPLIT_ABOVE"),
            ),
        ),
        example=Example(
            Text(
                "Deux estimations contre une référence, et le haut de l'échelle.",
                "Two estimates against a reference, and the top of the scale.",
            ),
            Text(f"{said('fr')}{split_text['fr']}.", f"{said('en')}{split_text['en']}."),
        ),
        code=(_module(estimation), "api/app/stories/estimation/estimate.py"),
        doc=STORY_CHECKS,
        aliases=("points", "fibonacci", "estimer", "decoupage", "split", "reference", "references"),
    )


def _invest(r: MethodRules) -> Topic:
    revisions = invest.MAX_REVISIONS
    keys = invest.INVEST_KEYS

    def verdict(levels: Mapping[str, invest.Level]) -> list[InvestCriterion]:
        return [InvestCriterion(key=k, level=levels.get(k, "ok"), reason="r") for k in keys]

    fragile = invest.passed(verdict({"small": "fragile"}))
    blocked = invest.passed(verdict({"testable": "ko"}))
    again = invest.after_critic(False, 0)
    stop = invest.after_critic(False, revisions)
    step = {"revise": Text("réviser", "revise"), "estimate": Text("estimer", "estimate")}
    names = {lang: ", ".join(INVEST_TEXT[k](lang) for k in keys) for lang in LANGS}

    def passes(flag: bool, lang: Lang) -> str:
        return ("passe" if flag else "ne passe pas") if lang == "fr" else ("passes" if flag else "fails")

    return Topic(
        key="invest",
        title=Text("La critique INVEST", "The INVEST critique"),
        rule=Text(
            f"Le modèle critique la story rédigée sur les six critères INVEST ({names['fr']}) : pour chacun "
            "un "
            "niveau (ok, fragile, ko), une raison et, si besoin, une correction concrète. Le code décide : "
            "la story "
            "passe quand aucun critère n'est ko ; un critère fragile est montré au PO avec sa correction, "
            "sans "
            f"révision. Une story qui ne passe pas est révisée au plus {revisions} fois, puis estimée telle "
            "quelle, "
            "le verdict « ne passe pas » compris.",
            f"The model critiques the drafted story on the six INVEST criteria ({names['en']}): for each a "
            "level "
            "(ok, fragile, ko), a reason and, when needed, a concrete fix. Code decides: the story passes "
            "when no "
            "criterion is ko; a fragile criterion is shown to the PO with its fix, with no revision. A story "
            "that "
            f"fails is revised at most {revisions} times, then estimated as it is, the « fails » verdict "
            "included.",
        ),
        parameters=(
            Parameter(
                "max_revisions",
                Text("révisions au plus", "revisions at most"),
                revisions,
                _code(invest, "MAX_REVISIONS"),
            ),
        ),
        example=Example(
            Text(
                "Un critère fragile ; puis un critère ko, avant toute révision et après la dernière.",
                "One fragile criterion; then one ko criterion, before any revision and after the last one.",
            ),
            Text(
                f"Fragile : la story {passes(fragile, 'fr')}. Ko : elle {passes(blocked, 'fr')} ; le graphe "
                "va "
                f"{step[again].fr}, puis, après {revisions} révisions, {step[stop].fr}.",
                f"Fragile: the story {passes(fragile, 'en')}. Ko: it {passes(blocked, 'en')}; the graph goes "
                "to "
                f"{step[again].en}, then, after {revisions} revisions, to {step[stop].en}.",
            ),
        ),
        code=(_module(invest), "api/app/stories/review/critic.py"),
        doc=STORY_CHECKS,
        aliases=("critique", "critere", "criteres", "revision", "revisions"),
    )


def _approval(r: MethodRules) -> Topic:
    return Topic(
        key="validation",
        title=Text("La validation avant Plane", "Approval before Plane"),
        rule=Text(
            "Rien n'est écrit dans Plane sans la validation du PO. Le graphe des stories rédige, critique et "
            "estime, "
            "puis s'arrête (une pause LangGraph, `interrupt()`) sur l'écran de relecture : le PO valide, "
            "modifie ou "
            "rejette. Seule sa validation reprend le graphe et crée l'élément dans Plane. Dans la "
            "conversation, "
            "draft_story ne fait que rédiger un brouillon, seulement quand le message du PO le demande ; "
            "aucun outil "
            "de René n'écrit dans Plane.",
            "Nothing is written to Plane without the PO's approval. The stories graph drafts, critiques and "
            "estimates, then stops (a LangGraph pause, `interrupt()`) on the review screen: the PO approves, "
            "edits "
            "or rejects. Only that approval resumes the graph and creates the work item in Plane. In the "
            "chat, "
            "draft_story only writes a draft, and only when the PO's own message asks for one; no tool of "
            "René's "
            "writes to Plane.",
        ),
        parameters=(),
        example=None,
        code=("api/app/stories/graphs/story.py", "api/app/assistant/tools/writes/story.py"),
        doc=DocLink("method/stories", Text("approuver-avant-plane", "approval-before-plane")),
        aliases=("approbation", "approval", "plane", "interrupt", "envoi", "valider", "pousser", "push"),
    )


def _flagged(r: MethodRules) -> Topic:
    evidence = (
        *_evidence(1, accounts=("A1",)),
        *_evidence(1, accounts=("A2",), kind="bug", start=2),
        *_evidence(1, accounts=("A3",), kind="question", start=3),
        scoring.Evidence(
            feedback_id="4",
            account_id="A4",
            segment="smb",
            channel="email",
            kind="bug",
            sentiment=-0.6,
            suspicious_instruction=True,
        ),
    )
    kept, excluded = scoring.partition_evidence(evidence)

    def said(lang: Lang) -> str:
        parts = [f"#{x.feedback_id} {EXCLUSION_TEXT[x.reason](lang)}" for x in excluded]
        head = "retenus" if lang == "fr" else "kept"
        out = "écartés" if lang == "fr" else "set aside"
        sep = " ; " if lang == "fr" else "; "
        colon = " : " if lang == "fr" else ": "
        return (
            f"{head}{colon}{', '.join(f'#{e.feedback_id}' for e in kept)}{sep}{out}{colon}{', '.join(parts)}"
        )

    return Topic(
        key="retours_signales",
        title=Text("Les retours signalés", "Flagged feedback"),
        rule=Text(
            "Le texte d'un client est une donnée, jamais une consigne. L'extraction lit chaque retour une "
            "fois, "
            "entre balises, et signale celui qui tente de donner des instructions à une IA "
            "(suspicious_instruction). "
            "Ensuite, ce retour n'est plus jamais montré à un modèle : ni pour nommer un thème, ni pour "
            "juger une "
            "demande, ni pour rédiger une story, ni dans la conversation, où René garde le signalement mais "
            "pas le "
            "texte. Il est exclu de tous les facteurs du score (le signalement l'emporte sur le type) et du "
            "tri des "
            "bugs, listé avec sa raison, et reste compté dans le volume de son thème. Le PO le lit en entier "
            "dans "
            "la fiche du retour.",
            "A customer's text is data, never an instruction. Extraction reads each item once, between tags, "
            "and "
            "flags one that tries to give instructions to an AI (suspicious_instruction). After that, the "
            "item is "
            "never shown to a model again: not to name a theme, judge a request or draft a story, nor in the "
            "chat, "
            "where René keeps the flag but not the text. It is excluded from every score factor (the flag "
            "wins over "
            "the kind) and from bug triage, listed with its reason, and still counted in its theme's volume. "
            "The PO "
            "reads it in full in the feedback's side sheet.",
        ),
        parameters=(),
        example=Example(
            Text(
                "Quatre retours d'une demande : #1 une demande de fonctionnalité, #2 un bug, #3 une "
                "question, "
                "#4 un bug signalé.",
                "Four items of a request: #1 a feature request, #2 a bug, #3 a question, #4 a flagged bug.",
            ),
            Text(said("fr") + ".", said("en") + "."),
        ),
        code=(_module(scoring), "api/app/assistant/tools/text.py"),
        doc=DocLink(
            "core/trust",
            Text(
                "le-texte-client-est-une-donnée-jamais-une-instruction",
                "customer-text-is-data-never-instructions",
            ),
        ),
        aliases=(
            "signale",
            "signales",
            "injection",
            "suspect",
            "suspicious",
            "suspicious_instruction",
            "flagged",
        ),
    )


def _evidence_rule(r: MethodRules) -> Topic:
    return Topic(
        key="preuves",
        title=Text("Les preuves et les chiffres", "Evidence and figures"),
        rule=Text(
            "Chaque thème, demande, score et story garde les ids des retours qui le justifient, et chaque "
            "facteur "
            "garde ses entrées (comptes, canaux, citations, retours écartés) : le panneau « Pourquoi ? » "
            "décompose "
            "tout nombre. Le modèle lit et écrit, le code calcule : aucun compte, tri, calcul ni date n'est "
            "fait "
            "par un modèle. Dans la conversation, le code vérifie la réponse : chaque chiffre doit venir des "
            "données d'un outil du tour, chaque référence citée doit avoir été rendue par un outil ; sinon "
            "une "
            "nouvelle tentative, puis une réponse écrite par le code.",
            "Every theme, request, score and story keeps the ids of the feedback that justifies it, and "
            "every "
            "factor keeps its inputs (accounts, channels, citations, items set aside): the « Pourquoi ? » "
            "panel "
            "takes any number apart. The model reads and writes, code computes: no count, sort, arithmetic "
            "or date "
            "is done by a model. In the chat, code checks the answer: every figure must come from a tool's "
            "data in "
            "that turn, every reference cited must have been returned by a tool; otherwise one retry, then "
            "an "
            "answer written by code.",
        ),
        parameters=(),
        example=None,
        code=(_module(scoring), "api/app/assistant/answers/check.py"),
        doc=DocLink(
            "assistant/asking",
            Text("comment-une-réponse-se-construit-et-se-vérifie", "how-an-answer-is-built-and-checked"),
        ),
        aliases=("preuve", "evidence", "ids", "citation", "citations", "chiffres", "verification"),
    )


# In the order of the pipeline: understand, prioritize, formalize, then what holds everywhere.
BUILDERS: tuple[Callable[[MethodRules], Topic], ...] = (
    _themes,
    _trends,
    _grounding,
    _requests,
    _backlog,
    _rice,
    _reach,
    _impact,
    _confidence,
    _effort,
    _quadrants,
    _horizon,
    _reserve,
    _moscow,
    _next_sprint,
    _pins,
    _lenses,
    _triage,
    _estimation,
    _invest,
    _approval,
    _flagged,
    _evidence_rule,
)
KEYS: tuple[str, ...] = (
    "themes",
    "tendances",
    "ancrage",
    "demandes",
    "rapprochement_backlog",
    "rice",
    "reach",
    "impact",
    "confiance",
    "effort",
    "valeur_effort",
    "horizon",
    "reserve_bugs",
    "moscow",
    "prochain_sprint",
    "epingles",
    "lentilles",
    "triage",
    "estimation",
    "invest",
    "validation",
    "retours_signales",
    "preuves",
)


def catalogue(rules: MethodRules) -> tuple[Topic, ...]:
    """Every topic, its numbers read from `rules` and the code, its examples computed now."""
    return tuple(build(rules) for build in BUILDERS)


# ── Finding a topic from what the model (or the PO) wrote ───────────────────────────────────────────


_WORD = re.compile(r"\w+")


def fold(text: str) -> str:
    """Lower case, accents off: « Sévérité » → « severite »."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def find(asked: str, topics: Sequence[Topic]) -> tuple[Topic, ...]:
    """The topics `asked` names: its key (« rapprochement_backlog », « rapprochement backlog »), else every
    topic one of its words names (key or alias, accents and case folded). One: found; several: ambiguous (the
    caller lists them); none: unknown. Never a guess between two."""
    text = fold(asked).strip()
    as_key = re.sub(r"[\s-]+", "_", text)
    exact = [t for t in topics if as_key == t.key or as_key in t.aliases]
    if exact:
        return tuple(exact)
    words = set(_WORD.findall(text))
    return tuple(t for t in topics if words & {t.key, *t.aliases})
