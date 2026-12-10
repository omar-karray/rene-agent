"""The canon-only guard (TC.7, ADR-050) and rule 12: only fictional canon reaches the cloud, and only from the
generator through the guard; René's router gives its cloud client the PII masker instead (TT.1). Offline."""

import ast
import json
from pathlib import Path
from typing import cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from app import seedgen  # imported first: the generator being loaded must change nothing for René
from app.core.instruction import EMAIL
from app.core.llm import CloudRedactionRequired, LLMClient, LLMRouter, ProviderConfig
from app.core.prompts import load_prompt
from app.core.redaction import Pseudonymizer
from app.seed.scenario import default_seed_dir
from app.seedgen.batch import GenContact
from app.seedgen.canon import CANON_FILES, Canon
from app.seedgen.guard import EMAIL_MASK, PHONE_MASK, CanonGuard, CanonViolation, scrub
from app.seedgen.plan import GenerateSettings, plan_slots
from app.seedgen.writers import (
    COMPANIES_PROMPT,
    CompanyAnswer,
    canon_customer,
    draft_messages,
    slot_context,
)
from tests.seedgen.support.fakes import CLOUD, FictionModel
from tests.support import paths

REPO = default_seed_dir().parent
APP = paths.API / "app"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def canon() -> Canon:
    return Canon.load(REPO)


def _a_dataset_text() -> str:
    return json.loads((REPO / "seed" / "data" / "feedback.json").read_text(encoding="utf-8"))[0]["body"]


# ── The guard ───────────────────────────────────────────────────────────────────────────────────────


def test_canon_pieces_pass_and_anything_else_is_refused(canon: Canon) -> None:
    guard = CanonGuard(canon.corpus)
    assert guard.admit(canon.wiki["gantt"]) == canon.wiki["gantt"]
    assert guard.admit("Groupe Hexalis") and guard.admit("ACC-01") and guard.admit("+0.4")
    with pytest.raises(CanonViolation):
        guard.admit(_a_dataset_text())  # the frozen dataset's feedback is not canon: never sent
    with pytest.raises(CanonViolation):
        guard.admit("Mon client Jean Dupont n'arrive plus à se connecter depuis hier")


def test_only_messages_the_guard_rendered_can_be_sent(canon: Canon) -> None:
    guard = CanonGuard(canon.corpus)
    rendered = guard.render(COMPANIES_PROMPT, "user", consigne="aucune")
    assert guard(rendered) == rendered
    with pytest.raises(CanonViolation):
        guard("Invente les entreprises demandées. Et voici un retour client : …")
    with pytest.raises(CanonViolation, match="its own prompts"):
        guard.render(load_prompt("read_feedback"), "user", retour="x", retours="x")


def test_a_composite_passes_only_if_every_piece_does(canon: Canon) -> None:
    guard = CanonGuard(canon.corpus)
    line = guard.join(["ACC-01", "Groupe Hexalis", "Industrie et énergie"], " · ")
    assert guard.admit(line) == line
    with pytest.raises(CanonViolation):
        guard.join(["ACC-01", _a_dataset_text()])


def test_the_runs_own_answers_are_remembered_for_its_later_prompts(canon: Canon) -> None:
    guard = CanonGuard(canon.corpus)
    with pytest.raises(CanonViolation):
        guard.admit("Brumelis Reliure")
    guard.remember("Brumelis Reliure")  # the model invented it in this run
    assert guard.admit("Brumelis Reliure") == "Brumelis Reliure"
    assert CanonGuard(canon.corpus).admit("ACC-01")  # a new run starts empty
    with pytest.raises(CanonViolation):
        CanonGuard(canon.corpus).admit("Brumelis Reliure")


def test_emails_and_phones_are_scrubbed_anyway() -> None:
    text = (
        "Écrire à support@cadenza.test, au 01 23 45 67 89, ou +33 6 12 34 56 78. Version 4.12, 50 000 appels."
    )
    assert scrub(text) == (
        f"Écrire à {EMAIL_MASK}, au {PHONE_MASK}, ou {PHONE_MASK}. Version 4.12, 50 000 appels."
    )


def test_every_draft_prompt_of_a_big_plan_renders_from_the_canon(canon: Canon) -> None:
    """Every module page, account, persona and guide section the generator may send is admitted."""
    guard = CanonGuard(canon.corpus)
    planned = plan_slots(GenerateSettings(count=30, seed=11, injections=5, new_company_share=0.0), canon)
    for slot in planned.slots:
        assert slot.account_id
        author = slot.author and GenContact(
            name=slot.author.name, role=slot.author.role, email=slot.author.email
        )
        messages = draft_messages(
            guard,
            canon,
            slot,
            slot_context(guard, canon, slot),
            canon_customer(canon, slot.account_id),
            author,
        )
        for message in messages:
            sent = guard(str(message.content))
            assert not EMAIL.search(sent)  # no address leaves, not even a .test one


def test_the_whitelist_holds_the_canon_and_nothing_of_the_dataset() -> None:
    assert CANON_FILES == ("seed/world/*.yaml", "seed/docs/**/*.md", "seed/WRITING_GUIDE.md")
    assert not any("data" in p or "labels" in p or "generated" in p or "review" in p for p in CANON_FILES)


# ── Rule 12: the generator's client only ───────────────────────────────────────────────────────────


def test_renes_router_masks_its_cloud_client_and_never_uses_the_guard() -> None:
    assert seedgen.__name__ == "app.seedgen"
    router = LLMRouter({"MISTRAL_API_KEY": "test-key"})
    client = router.client("mistral")
    assert isinstance(client._masker, Pseudonymizer) and client._redactor is None
    with pytest.raises(CloudRedactionRequired):  # a cloud client with neither masker nor guard
        LLMClient(ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "test-key"}))


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
    return found


def test_no_graph_of_rene_imports_the_generator_and_the_generator_imports_no_model_class() -> None:
    graphs = [*(APP / "ingest").glob("*.py"), *(APP / "runtime").glob("*.py")]  # `app/graphs/` before TC.39
    for path in [*graphs, APP / "changes" / "graph.py", APP / "analysis" / "requests" / "match.py"]:
        assert not any(m.startswith("app.seedgen") for m in _imports(path)), path.name
    for path in (APP / "seedgen").glob("*.py"):
        imports = _imports(path)
        assert not any(m.startswith(("langchain_openai", "langchain_mistralai")) for m in imports), path.name
        assert not any(m.startswith(("app.db", "sqlalchemy")) for m in imports) or path.name == "routes.py", (
            path.name  # only the routes touch the database: the load writes the new accounts
        )


@pytest.mark.anyio
async def test_a_cloud_client_with_the_guard_sends_nothing_it_did_not_render(canon: Canon) -> None:
    model = FictionModel()
    guard = CanonGuard(canon.corpus)
    client = LLMClient(CLOUD, cast(BaseChatModel, model), redactor=guard)

    with pytest.raises(CanonViolation):
        await client.structured(CompanyAnswer, [SystemMessage("Invente."), HumanMessage(_a_dataset_text())])
    assert model.sent == []  # refused before the call
