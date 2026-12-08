"""René's method catalogue (TU.4 lane C1, `domain/method.py`): every number is the code's, every example
is the real function's result, and a changed rule changes the topic (drift-proof by construction)."""

import importlib
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.analysis.requests import group as need_groups
from app.analysis.requests.model import MAX_REQUESTS_PER_GROUP
from app.analysis.themes import group as theme_groups
from app.analysis.themes.model import MAX_USER_PROBLEMS
from app.core.text_checks import numbers_in
from app.domain import clustering, method, trends
from app.domain.method import KEYS, MethodRules, Topic, catalogue, find, fold, num, pct
from app.retrieval.chunking import Slugger, front_matter, plain
from app.seed.world import load_world

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs" / "site" / "src" / "content" / "docs"
STRATEGY = load_world().strategy
RULES = MethodRules.of(STRATEGY)


def topics(rules: MethodRules = RULES) -> dict[str, Topic]:
    return {t.key: t for t in catalogue(rules)}


def with_scoring(**changes: Any) -> MethodRules:
    return replace(RULES, scoring=RULES.scoring.model_copy(update=changes))


def with_triage(**changes: Any) -> MethodRules:
    return replace(RULES, triage=RULES.triage.model_copy(update=changes))


def param(topic: Topic, key: str) -> float:
    return next(p.value for p in topic.parameters if p.key == key)


# ── Every number comes from where the rule lives ────────────────────────────────────────────────────


def test_the_catalogue_has_every_topic_once_in_order() -> None:
    assert tuple(t.key for t in catalogue(RULES)) == KEYS
    assert len(set(KEYS)) == len(KEYS)


def _from_yaml(path: str) -> Any:
    """`scoring.confidence.min_items`, `scoring.impact_scale.high.value`, `lenses.retention_smb.…`: a list is
    entered by the item whose `level` or `id` is the next part."""
    node: Any = STRATEGY.model_dump()
    for part in path.split("."):
        if isinstance(node, list | tuple):
            node = next(x for x in node if part in (x.get("level"), x.get("id")))
        else:
            node = node[part]
    return node


def _from_code(source: str) -> Any:
    module_path, name = source.split(" · ")
    module = importlib.import_module(module_path.removeprefix("api/").removesuffix(".py").replace("/", "."))
    value = getattr(module, name)
    return value.days if isinstance(value, timedelta) else value


@pytest.mark.parametrize("topic", catalogue(RULES), ids=lambda t: t.key)
def test_every_parameter_equals_its_source(topic: Topic) -> None:
    for p in topic.parameters:
        if p.source.startswith("seed/world/strategy.yaml · "):
            expected = _from_yaml(p.source.split(" · ")[1])
        else:
            expected = _from_code(p.source)
        assert p.value == expected, p.key


def test_the_known_numbers_are_the_codes() -> None:
    t = topics()
    assert param(t["triage"], "blocking_accounts") == STRATEGY.triage.blocking_accounts
    assert param(t["triage"], "large_accounts") == STRATEGY.triage.large_accounts
    assert param(t["tendances"], "window") == trends.WINDOW.days
    assert param(t["tendances"], "min_recent") == trends.MIN_RECENT
    assert param(t["moscow"], "capacity") == STRATEGY.delivery.sprint_capacity_points
    assert param(t["confiance"], "min_items") == STRATEGY.scoring.confidence.min_items


def test_themes_are_analysis_v2s_requests_grouped_not_v1s_feedback() -> None:
    """ADR-069: a theme groups requests at `THEME_DISTANCE` with a minimum support; v1's feedback clustering
    (0.395, `domain/clustering.py`) is no longer how themes are made, so its threshold is not stated there."""
    themes = topics()["themes"]
    assert param(themes, "theme_distance") == theme_groups.THEME_DISTANCE
    assert param(themes, "attach_similarity") == theme_groups.THEME_ATTACH_SIMILARITY
    assert param(themes, "min_requests") == theme_groups.MIN_REQUESTS
    assert param(themes, "min_feedback") == theme_groups.MIN_FEEDBACK
    assert param(themes, "user_problems") == MAX_USER_PROBLEMS
    assert num(clustering.DISTANCE_THRESHOLD, "fr") not in themes.rule.fr
    assert num(clustering.DISTANCE_THRESHOLD, "en") not in themes.rule.en
    assert num(theme_groups.THEME_DISTANCE, "fr") in themes.rule.fr
    assert "api/app/analysis/themes/group.py" in themes.code
    assert themes.doc.page == "core/graphs"  # the current page, not a legacy one


def test_requests_are_needs_grouped_per_kind() -> None:
    requests = topics()["demandes"]
    assert param(requests, "need_distance") == need_groups.NEED_DISTANCE
    assert param(requests, "attach_similarity") == need_groups.ATTACH_SIMILARITY
    assert param(requests, "partition_cohesion") == need_groups.PARTITION_COHESION
    assert param(requests, "requests_per_group") == MAX_REQUESTS_PER_GROUP
    assert num(need_groups.NEED_DISTANCE, "fr") in requests.rule.fr
    assert "api/app/analysis/requests/group.py" in requests.code
    assert requests.doc.page == "core/graphs"


def test_a_changed_theme_distance_changes_the_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(theme_groups, "THEME_DISTANCE", 0.3)
    t = topics()["themes"]
    assert param(t, "theme_distance") == 0.3 and "au plus 0,3" in t.rule.fr


@pytest.mark.parametrize("topic", catalogue(RULES), ids=lambda t: t.key)
def test_both_languages_state_the_same_numbers(topic: Topic) -> None:
    """The English page and René's French answer cannot disagree on a figure."""
    assert numbers_in(topic.rule.fr) == numbers_in(topic.rule.en)
    if topic.example is not None:
        assert numbers_in(topic.example.result.fr) == numbers_in(topic.example.result.en)
        assert numbers_in(topic.example.given.fr) == numbers_in(topic.example.given.en)


@pytest.mark.parametrize("topic", catalogue(RULES), ids=lambda t: t.key)
def test_every_parameter_is_stated_in_the_rule(topic: Topic) -> None:
    """A parameter the prose does not state would be a number René shows without saying what it does."""
    stated = numbers_in(topic.rule.fr)
    for p in topic.parameters:
        assert numbers_in(p.shown("fr")) <= stated, p.key


# ── A changed rule changes the topic ────────────────────────────────────────────────────────────────


def test_a_changed_triage_threshold_changes_the_rule_and_the_example() -> None:
    before = topics()["triage"]
    after = topics(with_triage(large_accounts=2))["triage"]
    assert param(after, "large_accounts") == 2
    assert "au moins 2 comptes le signalent" in after.rule.fr
    assert before.example is not None and after.example is not None
    assert "Premier cas : bloquant oui, large non : S2" in before.example.result.fr
    assert "Premier cas : bloquant oui, large oui : S1" in after.example.result.fr  # triage() says so now


def test_a_changed_t_shirt_size_changes_the_rice_example() -> None:
    sizes = {**RULES.scoring.effort_tshirt_points, "M": 8.0, "L": 9.0, "XL": 13.0}
    example = topics(with_scoring(effort_tshirt_points=sizes))["rice"].example
    assert example is not None
    assert "RICE = 8 / 8 = 1." in example.result.fr
    assert "(8 points)" in example.given.fr


def test_a_changed_confidence_rule_changes_the_prose_and_the_example() -> None:
    confidence = RULES.scoring.confidence.model_copy(update={"min_channels": 1})
    t = topics(with_scoring(confidence=confidence))["confiance"]
    assert "au moins 1 canaux distincts" in t.rule.fr
    assert t.example is not None and "confiance forte" in t.example.result.fr  # all three criteria met now


def test_a_changed_capacity_changes_the_budgets_and_the_placement() -> None:
    t = topics(replace(RULES, capacity=20))["moscow"]
    assert "(12 points)" in t.rule.fr and "(16 points)" in t.rule.fr  # 60 % and 80 % of 20
    assert t.example is not None
    assert t.example.result.fr == "3 pts → Must ; 5 pts → Must ; 8 pts → Should ; 13 pts → Won't."


def test_a_changed_code_constant_changes_the_topic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(trends, "MIN_RECENT", 5)  # `trend()` reads it too: the example follows
    t = topics()["tendances"]
    assert param(t, "min_recent") == 5
    assert "au moins 5 retours récents" in t.rule.fr
    assert t.example is not None and "9 contre 5 : en pic" in t.example.result.fr


def test_a_lens_added_to_the_strategy_appears_with_its_reach() -> None:
    lens = method.Lens("test", "Test", {"smb": 2.0, "mid": 1.0, "enterprise": 1.0})
    t = topics(replace(RULES, lenses=(*RULES.lenses, lens)))["lentilles"]
    assert param(t, "test.smb") == 2.0
    assert t.example is not None and "avec « Test » = 6." in t.example.result.fr  # 2 smb x 2 + 1 + 1


# ── The examples are the real functions' results (today's rules) ────────────────────────────────────


def test_the_examples_today() -> None:
    t = topics()
    results = {k: v.example.result.fr for k, v in t.items() if v.example is not None}
    assert results["rice"].endswith("Valeur = 4 \u00d7 2 \u00d7 1 = 8 ; RICE = 8 / 5 = 1,6.")
    assert (
        results["triage"]
        == "Premier cas : bloquant oui, large non : S2. Second cas : bloquant oui, large oui : S1."
    )
    assert results["tendances"].startswith(
        "12 contre 7 : en pic ; 12 contre 8 : pas en pic (pas plus de +50 %)"
    )
    assert results["moscow"] == "3 pts → Must ; 5 pts → Must ; 8 pts → Must ; 13 pts → Should."
    assert results["themes"] == (
        "2 thèmes (2 demandes, 1 demande) ; 1 demande reste sans thème, regroupée à nouveau à l'analyse "
        "suivante."
    )
    assert results["demandes"] == (
        "3 demandes : une fonctionnalité de 3 besoins, une fonctionnalité d'1 besoin, un bug d'1 besoin ; "
        "le bug ne rejoint jamais une demande de fonctionnalité."
    )
    assert "#4 signalé" in results["retours_signales"]
    assert set(t) - set(results) == {"validation", "preuves"}  # rules with nothing to compute


# ── Words ───────────────────────────────────────────────────────────────────────────────────────────


def test_numbers_and_shares_as_each_language_writes_them() -> None:
    assert (num(0.395, "fr"), num(0.395, "en"), num(40.0, "fr"), num(1.6000000001, "en")) == (
        "0,395",
        "0.395",
        "40",
        "1.6",
    )
    assert (pct(0.7, "fr"), pct(0.7, "en"), pct(0.6, "fr")) == ("70 %", "70%", "60 %")


def test_every_label_map_covers_its_vocabulary() -> None:
    from typing import get_args

    from app.domain import requests
    from app.domain.vocabulary import FEEDBACK_KINDS
    from app.prioritization.rules import scoring

    assert set(method.KIND_TEXT) == set(FEEDBACK_KINDS)
    assert set(method.EXCLUSION_TEXT) == set(get_args(scoring.EvidenceExclusion))
    assert set(method.QUADRANT_TEXT) == set(get_args(scoring.Quadrant))
    assert set(method.RELATION_TEXT) == set(requests.RELATIONS)
    assert set(method.INVEST_TEXT) == set(method.invest.INVEST_KEYS)


# ── Finding a topic ─────────────────────────────────────────────────────────────────────────────────


def test_aliases_are_folded_words_unique_to_one_topic() -> None:
    seen: dict[str, str] = {}
    for t in catalogue(RULES):
        for word in (t.key, *t.aliases):
            assert word == fold(word) and word.replace("_", "").isalnum(), word
            assert word not in seen, f"{word}: {seen.get(word)} and {t.key}"
            seen[word] = t.key


@pytest.mark.parametrize(
    ("asked", "keys"),
    [
        ("triage", ["triage"]),
        ("rapprochement backlog", ["rapprochement_backlog"]),
        ("Sévérité", ["triage"]),
        ("S1", ["triage"]),
        ("thème en pic", ["tendances"]),
        ("calcul du score RICE", ["rice"]),
        ("Capacité du sprint", ["moscow"]),
        ("retour signalé", ["retours_signales"]),
        ("RICE et MoSCoW", ["rice", "moscow"]),  # ambiguous: the tool lists them
        # the French words models write (bench sessions 28-31)
        ("thèmes", ["themes"]),
        ("regroupement des thèmes", ["themes"]),
        ("regroupement des demandes", ["demandes"]),
        ("besoins", ["demandes"]),
        ("thèmes en hausse", ["tendances"]),
        ("thème en hausse", ["tendances"]),
        ("pics", ["tendances"]),
        ("tendances", ["tendances"]),
        ("gravité", ["triage"]),
        ("gravité des bugs", ["triage"]),
        ("météo", []),
    ],
)
def test_find(asked: str, keys: list[str]) -> None:
    assert [t.key for t in find(asked, catalogue(RULES))] == keys


# ── The docs anchors exist ──────────────────────────────────────────────────────────────────────────


def _anchors(page: str, lang: str) -> set[str]:
    base = DOCS / ("fr" if lang == "fr" else "") / page
    path = next(p for p in (base.with_suffix(".md"), base.with_suffix(".mdx")) if p.exists())
    meta, body = front_matter(path.read_text(encoding="utf-8"))
    slugger = Slugger()
    slugger(str(meta["title"]))
    found = set()
    fenced = False
    for line in body.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and line.startswith("#"):
            found.add(slugger(plain(line.lstrip("#").strip())))
    return found


@pytest.mark.parametrize("topic", catalogue(RULES), ids=lambda t: t.key)
def test_every_topic_links_to_an_existing_section(topic: Topic) -> None:
    for lang in method.LANGS:
        assert topic.doc.anchor(lang) in _anchors(topic.doc.page, lang), (lang, topic.doc.path(lang))


def test_figures_are_decimals_the_answer_check_reads() -> None:
    """The French rule of triage states the thresholds the eval expects René to write (`rule.*`)."""
    stated = numbers_in(topics()["triage"].rule.fr)
    assert {Decimal(STRATEGY.triage.blocking_accounts), Decimal(STRATEGY.triage.large_accounts)} <= stated
