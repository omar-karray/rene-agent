"""The product's display name (ADR-048): one constant per codebase, technical identifiers unchanged.

The web part reads repository files, beside the API's constant it is compared with: the check is about where
the name is written, not about rendering.
"""

import re

from app.core import brand
from app.core.prompts import load_prompt
from app.main import app
from app.screens import digest
from app.stories.delivery.plane import EXTERNAL_SOURCE
from app.stories.delivery.render import to_html, to_markdown
from app.stories.model import Criterion, UserStory
from tests.support import paths

REPO = paths.REPO
OLD_NAME = "PO Copilot"

STORY = UserStory(
    title="Exporter le Gantt en PDF",
    persona_id="camille",
    as_a="cheffe de projet",
    i_want="exporter le Gantt en PDF",
    so_that="je puisse le partager avec le client",
    acceptance_criteria=(
        Criterion(given="un projet avec un Gantt", when="j'exporte", then="un PDF est téléchargé"),
        Criterion(given="un Gantt de 200 tâches", when="j'exporte", then="toutes les tâches y figurent"),
    ),
    evidence_ids=("12", "40"),
)


def test_the_name_and_its_lines() -> None:
    assert brand.NAME == "René"
    assert brand.TAGLINE["fr"] == "René, le copilote des Product Owners de Cadenza"
    assert brand.TAGLINE["en"] == "René, the Product Owners' copilot at Cadenza"
    assert brand.SHORT == {"fr": "Le copilote des PO", "en": "The POs' copilot"}


def test_texts_written_by_code_carry_the_name() -> None:
    # the Plane work item description and the exported Markdown end with the evidence line
    assert f"dans {brand.NAME}." in to_html(STORY)
    assert f"dans {brand.NAME}." in to_markdown(STORY)
    assert OLD_NAME not in to_html(STORY) + to_markdown(STORY)
    assert app.title == f"{brand.NAME} API"
    assert (
        brand.NAME in digest.SIGNATURE
    )  # the weekly digest (its subject and sender: tests/screens/test_digest.py)


def test_the_assistant_is_rene() -> None:
    # prompts are files (rule 6): they name the agent themselves, with the same full line
    for name in ("assistant_system", "assistant_answer"):
        assert load_prompt(name).system.startswith(f"Tu es {brand.TAGLINE['fr']} ")


def test_technical_identifiers_do_not_follow_the_name() -> None:
    # stories already pushed are found by this key: renaming it would push them twice
    assert EXTERNAL_SOURCE == "po-copilot"


def test_web_reads_the_name_from_one_place() -> None:
    web = REPO / "web"
    source = (web / "lib" / "brand.ts").read_text()
    assert re.search(r'const NAME = "René";', source)
    for locale in ("fr", "en"):
        dictionary = (web / "lib" / "i18n" / f"{locale}.ts").read_text()
        assert 'import { BRAND } from "../brand";' in dictionary
        assert f"BRAND.tagline.{locale}" in dictionary and f"BRAND.short.{locale}" in dictionary
        assert "    title: BRAND.name," in dictionary  # the chat window's title: the assistant is René
    # Every dictionary, comments included, builds the name from BRAND: never written in one (the rule of
    # the i18n files, ADR-048)
    written = sorted(p.name for p in (web / "lib" / "i18n").glob("*.ts") if "René" in p.read_text())
    assert written == []
    leftovers = [
        str(path.relative_to(REPO))
        for folder in ("app", "lib", "components")
        for path in (web / folder).rglob("*.ts*")
        if OLD_NAME in path.read_text()
    ]
    assert leftovers == []
