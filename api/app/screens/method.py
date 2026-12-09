"""The method reference page (TU.4 lane C1): `docs/site/…/app/method.md` (English) and its French
twin under `fr/`, written from `domain/method.py`'s catalogue: the public page states the code's numbers.

  cd api && uv run python -m app.screens.method           write both pages   (make method-docs)
  cd api && uv run python -m app.screens.method --check   exit 1 when a page differs from the code

`tests/test_method_docs.py` runs the check offline: a changed rule (in `strategy.yaml` or a constant) fails
the tests until the pages are regenerated. The pages are generated, never edited by hand.
"""

import argparse
import sys
from pathlib import Path

from app.domain.method import REFERENCE_PAGE, Lang, MethodRules, Topic, catalogue
from app.retrieval.chunking import slug
from app.seed.world import load_world

REPO = Path(__file__).resolve().parents[3]
DOCS = REPO / "docs" / "site" / "src" / "content" / "docs"

PAGE: dict[Lang, dict[str, str]] = {
    "en": {
        "title": "René's method, rule by rule",
        "description": "Every rule René applies, its numbers read from the code and a worked example "
        "computed by it: a generated page, never written by hand.",
        "note_title": "Generated from the code",
        "note": "This page is written by `make method-docs` from `api/app/domain/method.py`, which reads "
        "each number where the rule lives (the PO's policy in `seed/world/strategy.yaml`, or a constant of "
        "the "
        "code) "
        "and computes each example with the real function. A test fails when this page and the code differ, "
        "so "
        "it cannot go stale. René answers method questions from the same catalogue, in French, with his "
        "`get_method` tool ([Method questions](/legacy/product/assistant/#method-questions)). "
        "The product pages say why each rule is built this way; this page says exactly what it is.",
        "topic": "Topic",
        "key": "Key for `get_method`",
        "formula": "Formula.",
        "parameter": "Parameter",
        "value": "Value",
        "source": "Where it lives",
        "example": "Example.",
        "result": "Result.",
        "code": "Code:",
        "why": "Why it is built this way",
    },
    "fr": {
        "title": "La méthode de René, règle par règle",
        "description": "Chaque règle que René applique, ses chiffres lus dans le code et un exemple calculé "
        "par lui : une page générée, jamais écrite à la main.",
        "note_title": "Générée depuis le code",
        "note": "Cette page est écrite par `make method-docs` à partir de `api/app/domain/method.py`, qui "
        "lit chaque chiffre là où vit la règle (la politique du PO dans `seed/world/strategy.yaml`, ou une "
        "constante "
        "du code) et calcule chaque exemple avec la vraie fonction. Un test échoue quand cette page et le "
        "code "
        "divergent : elle ne peut pas être périmée. René répond aux questions de méthode à partir du même "
        "catalogue, avec son outil `get_method` ([Questions de "
        "méthode](/fr/legacy/product/assistant/#questions-de-méthode)). "
        "Les pages produit disent pourquoi chaque règle est construite ainsi ; celle-ci dit exactement ce "
        "qu'elle est.",
        "topic": "Sujet",
        "key": "Clé pour `get_method`",
        "formula": "Formule.",
        "parameter": "Paramètre",
        "value": "Valeur",
        "source": "Où il vit",
        "example": "Exemple.",
        "result": "Résultat.",
        "code": "Code :",
        "why": "Pourquoi elle est construite ainsi",
    },
}


def page_path(lang: Lang, docs: Path = DOCS) -> Path:
    return docs / ("fr" if lang == "fr" else "") / f"{REFERENCE_PAGE}.md"


def _cell(text: str) -> str:
    """A table cell: one line, no column break."""
    return " ".join(text.split()).replace("|", "\\|")


def _source(source: str) -> str:
    """« api/app/domain/trends.py · MIN_RECENT » → two code spans around the dot."""
    return " · ".join(f"`{part}`" for part in source.split(" · "))


def _topic(topic: Topic, lang: Lang) -> list[str]:
    words = PAGE[lang]
    out = [f"## {topic.title(lang)}", "", topic.rule(lang), ""]
    if topic.formula is not None:
        out += [f"**{words['formula']}** `{topic.formula(lang)}`", ""]
    if topic.parameters:
        out += [f"| {words['parameter']} | {words['value']} | {words['source']} |", "|---|---|---|"]
        out += [
            f"| {_cell(p.label(lang))} | {p.shown(lang)} | {_source(p.source)} |" for p in topic.parameters
        ]
        out.append("")
    if topic.example is not None:
        out += [
            f"**{words['example']}** {topic.example.given(lang)}",
            "",
            f"**{words['result']}** {topic.example.result(lang)}",
            "",
        ]
    code = ", ".join(f"`{c}`" for c in topic.code)
    out += [
        f'{words["code"]} {code} · `get_method("{topic.key}")` · [{words["why"]}]({topic.doc.path(lang)})',
        "",
    ]
    return out


def render(rules: MethodRules, lang: Lang) -> str:
    """One language's page: front matter, the generated note, a table of the topics, then one section each."""
    words = PAGE[lang]
    topics = catalogue(rules)
    lines = [
        "---",
        f"title: {words['title']}",
        f'description: "{words["description"]}"',
        "sidebar:",
        "  order: 90",  # last in its section (René App), after the screens it explains
        "---",
        "",
        "<!-- Generated by `make method-docs` from api/app/domain/method.py: do not edit by hand. -->",
        "",
        f":::note[{words['note_title']}]",
        words["note"],
        ":::",
        "",
        f"| {words['topic']} | {words['key']} |",
        "|---|---|",
        *(f"| [{t.title(lang)}](#{slug(t.title(lang))}) | `{t.key}` |" for t in topics),
        "",
    ]
    for t in topics:
        lines += _topic(t, lang)
    return "\n".join(lines).rstrip("\n") + "\n"


def rules_from_canon(repo: Path = REPO) -> MethodRules:
    return MethodRules.of(load_world(repo / "seed" / "world").strategy)


def stale(rules: MethodRules, docs: Path = DOCS) -> list[Path]:
    """The pages that differ from what the code renders now (a missing page is stale)."""
    langs: tuple[Lang, ...] = ("en", "fr")
    return [
        page_path(lang, docs)
        for lang in langs
        if not page_path(lang, docs).exists()
        or page_path(lang, docs).read_text(encoding="utf-8") != render(rules, lang)
    ]


def write(rules: MethodRules, docs: Path = DOCS) -> list[Path]:
    written = []
    langs: tuple[Lang, ...] = ("en", "fr")
    for lang in langs:
        path = page_path(lang, docs)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(rules, lang), encoding="utf-8")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--check", action="store_true", help="exit 1 when a page differs from the code")
    args = parser.parse_args(argv)
    rules = rules_from_canon()
    if args.check:
        outdated = stale(rules)
        for path in outdated:
            print(f"stale: {path.relative_to(REPO)} (run: make method-docs)")
        return 1 if outdated else 0
    for path in write(rules):
        print(f"written: {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
