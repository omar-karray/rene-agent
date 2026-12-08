"""René's method, as the code applies it (TU.4 lane C1): one catalogue of topics, read by the chat's
`get_method` tool (French) and rendered into the public reference page (`app/method`, EN and FR).

Pure code: no I/O, no model, no clock. Drift-proof by construction:
- every number is read from where the rule lives, never typed here: the PO's policy
  (`seed/world/strategy.yaml`, passed in as `MethodRules`), the domain modules' constants or the analysis
  stages' (`analysis/requests/group.py`, `analysis/themes/group.py`: analysis v2, ADR-069), imported;
- every worked example is computed by calling the real pure function (`scoring.score_feature`,
  `triage.triage`, `trends.trend`, the stages' `new_groups`…), and its text is written from the result;
- so a changed threshold changes the topic, the chat's answer and the page; `tests/test_method.py` checks
  each number against its source, `tests/test_method_docs.py` fails when the checked-in page is stale.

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

from app.analysis.requests import group as need_groups
from app.analysis.requests import model as need_model
from app.analysis.requests.model import MAX_REQUESTS_PER_GROUP, OpenNeed
from app.analysis.themes import group as theme_groups
from app.analysis.themes import model as theme_model
from app.analysis.themes.model import MAX_USER_PROBLEMS, UnthemedRequest
from app.domain import clustering, estimation, invest, requests, scoring, trends
from app.domain import triage as bugs
from app.domain.invest import InvestCriterion
from app.domain.requests import Relation
from app.domain.scoring import (
    Candidate,
    EffortEstimate,
    EvidenceExclusion,
    FeatureScore,
    ImpactAssessment,
    MoSCoW,
    Quadrant,
    ScoringRules,
)
from app.domain.triage import Report, TriageRules
from app.domain.vocabulary import Channel, FeedbackKind, NeedKind, Segment

if (
    TYPE_CHECKING
):  # the canon's model, only for `MethodRules.of`: the domain never imports the seed at run time
    from app.seed.world import Strategy

Lang = Literal["fr", "en"]
LANGS: tuple[Lang, ...] = ("fr", "en")
REFERENCE_PAGE = "app/method"  # the generated page, on the docs site (`app/method_docs.py`)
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
        return f"{'/fr' if lang == 'fr' else ''}/{self.page}/#{self.anchor(lang)}"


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

    scoring: ScoringRules
    triage: TriageRules
    lenses: tuple[Lens, ...]
    capacity: float  # story points per sprint (`delivery.sprint_capacity_points`)

    @classmethod
    def of(cls, strategy: Strategy) -> MethodRules:
        return cls(
            scoring=strategy.scoring,
            triage=strategy.triage,
            lenses=tuple(Lens(x.id, x.name, dict(x.segment_weights)) for x in strategy.lenses),
            capacity=float(strategy.delivery.sprint_capacity_points),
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
# Analysis v2 (needs → requests → themes) is told on the current pages; the `legacy/` ones describe v1.
ANALYSIS_PAGE = DocLink("core/graphs", Text("analyse", "analysis"))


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
        doc=DocLink(
            "legacy/product/understand", Text("les-thèmes-en-hausse-construit", "rising-themes-built")
        ),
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
        code=(_module(requests), "api/app/graphs/request_match.py"),
        doc=DocLink(
            "legacy/product/understand",
            Text("les-demandes-et-le-backlog-construit", "feature-requests-and-the-backlog-built"),
        ),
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
        doc=DocLink("legacy/product/prioritize", Text("les-formules", "the-formulas")),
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
        doc=DocLink("legacy/product/prioritize", Text("les-formules", "the-formulas")),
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
        code=(_module(scoring), "api/app/graphs/prioritize_assess.py"),
        doc=DocLink(
            "legacy/product/prioritize", Text("ce-que-fait-le-modèle-construit", "what-the-model-does-built")
        ),
        aliases=("grille", "niveau"),
    )


def _confidence(r: MethodRules) -> Topic:
    c = r.scoring.confidence
    values = c.values
    sample = _evidence(c.min_items + 1, accounts=("A1", "A2", "A3"), channels=("email",))
    one_channel = scoring.confidence(sample, r.scoring, pressure=False)
    accounts = len({e.account_id for e in sample})
    one_account = _evidence(c.min_items + 1, accounts=("A1",), channels=("email", "intake"))
    capped = scoring.confidence(one_account, r.scoring, pressure=scoring.single_account_pressure(one_account))

    def said(f: scoring.ConfidenceFactor, lang: Lang) -> str:
        level = CONFIDENCE_TEXT[f.level](lang)
        return f"{level} ({num(f.value, lang)})"

    return Topic(
        key="confiance",
        title=Text("Confidence (confiance)", "Confidence"),
        rule=Text(
            f"Trois critères, chacun vrai ou faux : volume (au moins {c.min_items} retours retenus), "
            "diversité (au "
            f"moins {c.min_channels} canaux distincts) et accord (au moins {pct(c.min_agreement, 'fr')} des "
            "retours "
            f"du même côté ; un retour neutre, sentiment entre -{num(c.neutral_band, 'fr')} et "
            f"+{num(c.neutral_band, 'fr')}, va avec les deux côtés). Trois critères remplis : confiance "
            "forte "
            f"({num(values['high'], 'fr')}) ; deux : moyenne ({num(values['medium'], 'fr')}) ; zéro ou un : "
            "faible "
            f"({num(values['low'], 'fr')}), avec le signal « signal faible ». Pression d'un compte unique : "
            "si toute "
            "la demande vient d'un seul compte, ou seulement de collaborateurs internes (un commercial), la "
            "confiance est plafonnée à faible et la demande est signalée ; Reach reste le vrai nombre de "
            "comptes.",
            f"Three criteria, each true or false: volume (at least {c.min_items} scored items), diversity "
            "(at least "
            f"{c.min_channels} distinct channels) and agreement (at least {pct(c.min_agreement, 'en')} of "
            "the items "
            f"on the same side; a neutral item, sentiment between -{num(c.neutral_band, 'en')} and "
            f"+{num(c.neutral_band, 'en')}, sides with both). Three criteria met: high confidence "
            f"({num(values['high'], 'en')}); two: medium ({num(values['medium'], 'en')}); zero or one: low "
            f"({num(values['low'], 'en')}), with the « weak signal » flag. Single-account pressure: when the "
            "whole "
            "request comes from one account, or only from internal staff (a sales rep), confidence is capped "
            "at "
            "low and the request is flagged; Reach stays the true number of accounts.",
        ),
        parameters=(
            Parameter(
                "min_items",
                Text("volume : retours retenus au moins", "volume: scored items at least"),
                c.min_items,
                f"{STRATEGY} · scoring.confidence.min_items",
            ),
            Parameter(
                "min_channels",
                Text("diversité : canaux distincts au moins", "diversity: distinct channels at least"),
                c.min_channels,
                f"{STRATEGY} · scoring.confidence.min_channels",
            ),
            Parameter(
                "min_agreement",
                Text("accord : part des retours du même côté", "agreement: share on the same side"),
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
                f"{one_channel.items} retours de {accounts} comptes, tous par e-mail, tous du même côté ; "
                "puis "
                f"{capped.items} retours d'un seul compte sur {len(capped.channels)} canaux.",
                f"{one_channel.items} items from {accounts} accounts, all by e-mail, all on the same side; "
                "then "
                f"{capped.items} items from a single account over {len(capped.channels)} channels.",
            ),
            Text(
                "Premier cas : volume et accord remplis, diversité non : confiance "
                f"{said(one_channel, 'fr')}. "
                f"Second cas : plafonnée par la pression d'un compte unique : {said(capped, 'fr')}.",
                f"First case: volume and agreement met, diversity not: {said(one_channel, 'en')} confidence. "
                f"Second case: capped by single-account pressure: {said(capped, 'en')}.",
            ),
        ),
        code=(_module(scoring),),
        doc=DocLink("legacy/product/prioritize", Text("les-formules", "the-formulas")),
        aliases=("confidence", "accord", "pression", "diversite", "volume"),
    )


def _effort(r: MethodRules) -> Topic:
    sizes = r.scoring.effort_tshirt_points
    table = {lang: ", ".join(f"{t} {num(sizes[t], lang)}" for t in scoring.TSHIRTS) for lang in LANGS}
    by_size = scoring.effort(EffortEstimate(tshirt="L"), r.scoring)
    estimated = 5
    by_points = scoring.effort(EffortEstimate(points=estimated, tshirt="L"), r.scoring)
    return Topic(
        key="effort",
        title=Text("Effort", "Effort"),
        rule=Text(
            "L'effort est toujours en points de story, comme la capacité de l'équipe. Les points de la story "
            "quand "
            "elle est estimée (sujet estimation), sinon la taille de t-shirt donnée par le modèle, traduite "
            "en "
            f"points : {table['fr']}. Un effort nul est refusé. Le PO peut corriger l'effort ; le classement "
            "se "
            "recalcule sans appel au modèle.",
            "Effort is always in story points, like the team's capacity. The story's points when it is "
            "estimated "
            "(topic estimation), else the model's T-shirt size, mapped to points: "
            f"{table['en']}. A zero effort is refused. The PO can correct the effort; the ranking is "
            "recomputed "
            "with no model call.",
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
                f"Une demande de taille L sans story estimée ; puis la même, sa story estimée à {estimated} "
                "points.",
                "A request of size L with no estimated story; then the same, its story estimated at "
                f"{estimated} "
                "points.",
            ),
            Text(
                f"Effort = {num(by_size.points, 'fr')} points, puis {num(by_points.points, 'fr')} points "
                "(les points "
                "de la story l'emportent).",
                f"Effort = {num(by_size.points, 'en')} points, then {num(by_points.points, 'en')} points "
                "(the "
                "story's points win).",
            ),
        ),
        code=(_module(scoring),),
        doc=DocLink("legacy/product/prioritize", Text("les-formules", "the-formulas")),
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
        doc=DocLink("legacy/product/prioritize", Text("classement-et-égalités", "ranking-and-ties")),
        aliases=("quadrant", "quadrants", "valeur", "value", "mediane", "medianes"),
    )


def _moscow(r: MethodRules) -> Topic:
    shares, capacity = r.scoring.moscow, r.capacity
    budgets = {k: capacity * getattr(shares, k) for k in scoring.COMMITTED}
    ranked = scoring.rank(scoring.score_feature(_feature(f"P{p}", p), r.scoring) for p in (13, 8, 5, 3))
    decisions = scoring.moscow(ranked, capacity, shares)
    points = [num(d.effort, "fr") for d in decisions]

    def placed(lang: Lang) -> str:
        unit = "pts"
        return ("; " if lang == "en" else " ; ").join(
            f"{num(d.effort, lang)} {unit} → {MOSCOW_TEXT[d.category]}" for d in decisions
        )

    return Topic(
        key="moscow",
        title=Text("MoSCoW et la capacité", "MoSCoW and capacity"),
        rule=Text(
            "Le modèle propose une catégorie pour chaque demande ; le code applique la règle de capacité "
            "(règle "
            "DSDM), en parts cumulées de la capacité d'un sprint "
            f"({num(capacity, 'fr')} points) : Must au plus {pct(shares.must, 'fr')} "
            f"({num(budgets['must'], 'fr')} points), Must + Should au plus {pct(shares.should, 'fr')} "
            f"({num(budgets['should'], 'fr')} points), Must + Should + Could au plus "
            f"{pct(shares.could, 'fr')} "
            f"({num(budgets['could'], 'fr')} points) ; ce qui ne tient pas est Won't. Les Must passent en "
            "premier : "
            "le code place d'abord les demandes proposées Must, puis Should, puis Could, chacune dans "
            "l'ordre du "
            "classement. La proposition est un plafond : le code peut rétrograder, jamais promouvoir ; sans "
            "proposition, une demande peut aller jusqu'à Must. Chaque décision garde sa raison.",
            "The model proposes a category for each request; code applies the capacity rule (the DSDM rule), "
            "as "
            f"cumulative shares of a sprint's capacity ({num(capacity, 'en')} points): Must at most "
            f"{pct(shares.must, 'en')} ({num(budgets['must'], 'en')} points), Must + Should at most "
            f"{pct(shares.should, 'en')} ({num(budgets['should'], 'en')} points), Must + Should + Could at "
            "most "
            f"{pct(shares.could, 'en')} ({num(budgets['could'], 'en')} points); what does not fit is Won't. "
            "Musts "
            "go first: code places the requests proposed Must, then Should, then Could, each in ranking "
            "order. The "
            "proposal is a ceiling: code may demote, never promote; with no proposal a request may reach "
            "Must. "
            "Every decision keeps its reason.",
        ),
        parameters=(
            Parameter(
                "capacity",
                Text("capacité d'un sprint, en points", "sprint capacity, in points"),
                capacity,
                f"{STRATEGY} · delivery.sprint_capacity_points",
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
                f"Quatre demandes proposées Must, de {_join(points, 'fr')} points, classées (la moins "
                "coûteuse "
                "d'abord, à valeur égale).",
                f"Four requests proposed Must, of {_join([num(d.effort, 'en') for d in decisions], 'en')} "
                "points, "
                "ranked (the cheapest first, at equal value).",
            ),
            Text(placed("fr") + ".", placed("en") + "."),
        ),
        code=(_module(scoring),),
        doc=DocLink(
            "legacy/product/prioritize",
            Text("moscow--le-modèle-propose-le-code-tranche", "moscow-the-model-proposes-code-decides"),
        ),
        aliases=("capacite", "capacity", "must", "should", "could", "wont", "budget", "sprint"),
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
        code=(_module(scoring), "api/app/strategy_routes.py"),
        doc=DocLink(
            "legacy/product/prioritize",
            Text(
                "les-lentilles-stratégiques--expliquer-pas-déformer-construit",
                "strategy-lenses-explain-dont-distort-built",
            ),
        ),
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
        doc=DocLink("legacy/product/understand", Text("le-tri-des-bugs-construit", "bug-triage-built")),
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
        code=(_module(estimation), "api/app/graphs/stories_estimate.py"),
        doc=DocLink(
            "legacy/product/formalize", Text("lestimation-relative-construit", "the-relative-estimate-built")
        ),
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
        code=(_module(invest), "api/app/graphs/stories_critic.py"),
        doc=DocLink(
            "legacy/product/formalize",
            Text(
                "la-critique-invest-et-les-révisions-construit", "the-invest-critique-and-the-revisions-built"
            ),
        ),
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
        code=("api/app/graphs/stories.py", "api/app/graphs/assistant_tools.py"),
        doc=DocLink(
            "legacy/product/formalize",
            Text("la-validation-et-lenvoi-dans-plane-construit", "approval-and-sending-to-plane-built"),
        ),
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
        code=(_module(scoring), "api/app/graphs/assistant_base.py"),
        doc=DocLink("legacy/product/trust", Text("déjà-en-place", "already-in-place")),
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
        code=(_module(scoring), "api/app/graphs/assistant.py"),
        doc=DocLink(
            "legacy/product/assistant",
            Text("ce-que-le-code-vérifie-dans-une-réponse", "what-code-checks-in-an-answer"),
        ),
        aliases=("preuve", "evidence", "ids", "citation", "citations", "chiffres", "verification"),
    )


# In the order of the pipeline: understand, prioritize, formalize, then what holds everywhere.
BUILDERS: tuple[Callable[[MethodRules], Topic], ...] = (
    _themes,
    _trends,
    _requests,
    _backlog,
    _rice,
    _reach,
    _impact,
    _confidence,
    _effort,
    _quadrants,
    _moscow,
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
    "demandes",
    "rapprochement_backlog",
    "rice",
    "reach",
    "impact",
    "confiance",
    "effort",
    "valeur_effort",
    "moscow",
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
