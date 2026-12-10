"""Rules of the public docs lint (`scripts/docs_lint.py`, AGENTS.md rule 14).

The script is a standalone uv script (stdlib only), so it is loaded by path like the console tests read repo
files: no packaging, no network.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from tests.support import paths

REPO = paths.REPO


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("docs_lint", REPO / "scripts" / "docs_lint.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["docs_lint"] = module  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(module)
    return module


lint = _load()


def rules(text: str, **kwargs: object) -> list[str]:
    return [finding.rule for finding in lint.scan_text(text, "page.md", **kwargs)]


@pytest.mark.parametrize(
    "text",
    [
        "Le modèle tourne sur 10.0.4.12, port 1234.",
        "LMSTUDIO_URL=http://192.168.1.20:1234/v1",
        "routeur 172.20.0.1",
        "Tailscale 100.101.102.103",
    ],
)
def test_private_ips_fail(text: str) -> None:
    assert rules(text) == ["private-ip"]


@pytest.mark.parametrize(
    "text",
    [
        "Les plages 10/8, 172.16/12, 192.168/16 et 100.64/10 sont bloquées.",
        "Astro 7.4.14 et pnpm 12.25.1",
        "8.8.8.8 est public, 172.32.0.1 aussi, 127.0.0.1 est la machine locale",
        "version 10.0.4.12.1 du paquet",
        "http://copilot.localhost/api/health",
    ],
)
def test_public_or_non_addresses_pass(text: str) -> None:
    assert rules(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "ssh mini.local",
        "http://host.docker.internal:1234",
        "nas.lan",
        "mac-mini.tail1234.ts.net",
        "box.home.arpa",
    ],
)
def test_private_hostnames_fail(text: str) -> None:
    assert rules(text) == ["private-host"]


@pytest.mark.parametrize(
    "text", ["copilot.localhost", "les domaines `.local` et `.lan`", "localStorage.getItem"]
)
def test_hostname_lookalikes_pass(text: str) -> None:
    assert rules(text) == []


def test_emails_outside_allow_list_fail() -> None:
    assert rules("écrire à jean.dupont@gmail.com") == ["email"]
    assert rules("contact: someone@company.fr") == ["email"]


@pytest.mark.parametrize(
    "text",
    ["support@cadenza.test", "po@sub.cadenza.test", "a@example.com", "b@example.org", "c@demo.example"],
)
def test_allowed_emails_pass(text: str) -> None:
    assert rules(text) == []


def test_email_and_host_rules_are_skipped_for_vendor_bundles() -> None:
    # Pagefind credits its translators by e-mail; minified Mermaid reads `e.local`, `n.internal`.
    assert rules("credits: jan@cloudcannon.com", vendor=True) == []
    assert rules("if(e.local)return n.internal;", vendor=True) == []
    assert rules("if(e.local)return n.internal;") == ["private-host", "private-host"]
    assert rules("const u='http://10.0.4.12:1234'", vendor=True) == ["private-ip"]
    assert "secret" in rules("k='ghp_" + "a1B2" * 9 + "'", vendor=True)
    assert lint.is_vendor_bundle(Path("docs/site/dist/pagefind/pagefind-ui.js"))
    assert lint.is_vendor_bundle(Path("docs/site/dist/_astro/ui-core.js"))
    assert not lint.is_vendor_bundle(Path("docs/site/dist/index.html"))
    assert not lint.is_vendor_bundle(Path("docs/site/src/content/docs/index.mdx"))


@pytest.mark.parametrize(
    "text",
    [
        "-----BEGIN OPENSSH PRIVATE KEY-----",
        "AKIAABCDEFGHIJKLMNOP",
        "token ghp_" + "a1B2" * 9,
        "MISTRAL_API_KEY=Zx81kPq0Lm3nVb7Yt5Rc2Ws9",
        'password: "hunter2hunter2hunter2X9"',
        "plane_api_0123456789abcdef0123",
    ],
)
def test_secret_like_strings_fail(text: str) -> None:
    assert "secret" in rules(text)


@pytest.mark.parametrize(
    "text",
    [
        "le mot de passe est généré par make env",
        "PLANE_API_KEY=",
        "token: <generated>",
        "password = changeme",
    ],
)
def test_secret_lookalikes_pass(text: str) -> None:
    assert rules(text) == []


def test_env_secret_values_fail_and_are_never_echoed() -> None:
    value = "s3cr3t-Value-42"
    findings = lint.scan_text(f"oops {value} here", "page.md", {"PLANE_SECRET_KEY": value})
    assert [f.rule for f in findings] == ["secret"]
    assert value not in str(findings[0])
    assert "PLANE_SECRET_KEY" in str(findings[0])


def test_masked_secret_pattern_matches_are_not_echoed() -> None:
    secret = "Zx81kPq0Lm3nVb7Yt5Rc2Ws9"
    (finding,) = lint.scan_text(f"MISTRAL_API_KEY={secret}", "page.md")
    assert secret not in str(finding)


def test_load_env_secrets_keeps_secret_keys_only(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# comment\nPG_PASSWORD=longenoughpw\nS3_ACCESS_KEY_ID=po-copilot\n"
        "S3_SECRET_ACCESS_KEY='abcdefgh12'\nLLM_PROVIDER=local\nMISTRAL_API_KEY=\nLMSTUDIO_API_KEY=short\n",
        encoding="utf-8",
    )
    assert lint.load_env_secrets(env) == {"PG_PASSWORD": "longenoughpw", "S3_SECRET_ACCESS_KEY": "abcdefgh12"}
    assert lint.load_env_secrets(tmp_path / "missing") == {}


@pytest.mark.parametrize("text", ["voir docs/BREIF.md", "d'après le brief Thiga", "le brief de Thiga dit"])
def test_private_doc_mentions_fail(text: str) -> None:
    assert rules(text) == ["private-doc"]


def test_thiga_alone_passes() -> None:
    assert rules("le test technique « AI Product Builder » de Thiga") == []


def test_main_scans_a_tree_and_skips_binaries(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "ok.md").write_text("Rien à signaler.", encoding="utf-8")
    (tmp_path / "index.pf_fragment").write_bytes(b"10.0.0.1 binary index")
    assert lint.main([str(tmp_path)]) == 0
    (tmp_path / "leak.html").write_text("<p>10.1.2.3</p>", encoding="utf-8")
    assert lint.main([str(tmp_path)]) == 1
    assert "leak.html:1: private-ip: 10.1.2.3" in capsys.readouterr().out
    assert lint.main([str(tmp_path / "absent")]) == 2


# --- Diagrams: Mermaid only, in the shared style (docs/site/README.md, "Diagrams") ---------------------

CONTENT = Path("docs/site/src/content/docs/foundations/stack.md")
MERMAID_OK = (
    "Intro.\n\n```mermaid\nflowchart LR\n  accTitle: Two steps\n  accDescr: A request becomes a draft.\n"
    "  a[Request] --> b[Draft]\n  class a src\n  class b step\n```\n"
)


def diagram_findings(text: str, source: Path = CONTENT) -> list[tuple[int, str]]:
    return [(f.line, f.detail) for f in lint.scan_diagrams(text, str(source))]


def test_diagram_rules_apply_to_content_sources_only() -> None:
    assert lint.is_content_source(Path("docs/site/src/content/docs/index.mdx"))
    assert lint.is_content_source(CONTENT)
    assert not lint.is_content_source(Path("docs/site/dist/_astro/mermaid.core.js"))
    assert not lint.is_content_source(Path("docs/site/src/styles/custom.css"))
    assert not lint.is_content_source(Path("seed/docs/produit.md"))


@pytest.mark.parametrize(
    "art",
    [
        "   │\n   ▼\nTraefik",
        "request ──▶ draft",
        "┌────┐\n│ box │\n└────┘",
        "agent ⇄ tools",
        "⏸ the PO reviews",
    ],
)
def test_text_art_in_a_code_block_fails(art: str) -> None:
    ((line, detail),) = diagram_findings(f"# Page\n\n```\n{art}\n```\n")  # one finding per block
    assert line == 4
    assert "Mermaid" in detail and "README" in detail


def test_text_art_rule_reads_every_fence_kind() -> None:
    assert diagram_findings("```text\na ──▶ b\n```\n")
    assert diagram_findings("~~~\na ──▶ b\n~~~\n")


def test_arrows_in_prose_and_inline_code_pass() -> None:
    assert diagram_findings("The graph is `prepare → agent ⇄ tools → answer`.\n") == []
    assert diagram_findings("```bash\nmake setup   # creates .env → then make up\n```\n") == []


def test_a_mermaid_diagram_in_the_shared_style_passes() -> None:
    assert diagram_findings(MERMAID_OK) == []


@pytest.mark.parametrize("missing", ["accTitle", "accDescr"])
def test_mermaid_without_accessible_title_or_description_fails(missing: str) -> None:
    text = "\n".join(line for line in MERMAID_OK.splitlines() if missing not in line) + "\n"
    ((line, detail),) = diagram_findings(text)
    assert line == 3 and missing in detail


@pytest.mark.parametrize(
    "extra",
    [
        "%%{init: {'theme': 'forest'}}%%",
        "  classDef hot fill:#f00",
        "  style a fill:#f00",
        "  linkStyle 0 stroke:#f00",
        "  class a hot",
    ],
)
def test_mermaid_cannot_restyle_itself(extra: str) -> None:
    text = MERMAID_OK.replace("  a[Request]", f"{extra}\n  a[Request]")
    findings = diagram_findings(text)
    assert len(findings) == 1 and "README" in findings[0][1]


def test_the_four_shared_classes_are_allowed() -> None:
    text = MERMAID_OK.replace("  class b step", "  class b step\n  class a,b po\n  class b ext")
    assert diagram_findings(text) == []


@pytest.mark.parametrize(
    "image",
    ['<img src="/diagrams/pipeline.svg" alt="x" />', "![The flow](/diagrams/flow.png)"],
)
def test_image_diagrams_fail(image: str) -> None:
    ((line, detail),) = diagram_findings(f"Text.\n\n{image}\n")
    assert line == 3 and "Mermaid" in detail


def test_main_fails_on_image_diagrams_and_text_art(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    content = tmp_path / "src" / "content" / "docs"
    content.mkdir(parents=True)
    page = content / "page.md"
    page.write_text(MERMAID_OK, encoding="utf-8")
    assert lint.main([str(tmp_path / "src")]) == 0
    page.write_text("```\na ──▶ b\n```\n", encoding="utf-8")
    assert lint.main([str(tmp_path / "src")]) == 1
    assert "page.md:2: diagram:" in capsys.readouterr().out
    page.write_text(MERMAID_OK, encoding="utf-8")
    (tmp_path / "public" / "diagrams").mkdir(parents=True)
    (tmp_path / "public" / "diagrams" / "flow.png").write_bytes(b"\x89PNG")
    assert lint.main([str(tmp_path / "src"), str(tmp_path / "public")]) == 1
    assert "flow.png:1: diagram:" in capsys.readouterr().out


def test_box_drawing_in_a_built_bundle_is_not_a_diagram(tmp_path: Path) -> None:
    bundle = tmp_path / "dist" / "_astro"
    bundle.mkdir(parents=True)
    (bundle / "mermaid.core.js").write_text('const s="```\\n──▶\\n```";', encoding="utf-8")
    assert lint.main([str(tmp_path / "dist")]) == 0
