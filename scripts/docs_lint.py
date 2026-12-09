# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Docs lint: block anything that must never reach the public docs site (AGENTS.md rule 14, ADR-021).

  uv run scripts/docs_lint.py [PATH ...]      default: docs/site/src docs/site/public docs/site/dist

Scans every text file under the given paths: the sources AND the built site, so a leak added by a
component, a plugin or the build itself is caught too. Fails on:
  secret        secret-like strings (private keys, provider tokens, `password = <value>`), and the
                literal value of any secret-looking key of the repo's `.env` (named, never printed)
  private-ip    addresses in 10/8, 172.16/12, 192.168/16, 100.64/10 (Tailscale / CGNAT)
  private-host  hostnames under .local, .lan, .internal, .home.arpa, .ts.net (Tailscale)
  email         addresses outside *.test, *.example, example.com/.org/.net
                Neither private-host nor email applies to third-party JavaScript bundled into dist (Pagefind's
                UI credits its translators by e-mail; minified Mermaid reads `e.local`-like properties); every
                other rule still runs there, and our pages are HTML, scanned in full
  private-doc   the brief's file name or "brief Thiga": Thiga's brief is never published
  diagram       content pages (src/content/**/*.md[x]) only: a diagram drawn as text art in a code
                block (box-drawing characters, ▶ ▼ ⇄ …), an image diagram (any file under
                public/diagrams/, an <img> or ![](…) pointing at one), or a Mermaid block that restyles
                itself (%%{init}%%, classDef, style, linkStyle, a class other than src/step/po/ext) or
                lacks accTitle/accDescr. Diagrams are Mermaid, in the shared style: docs/site/README.md,
                section "Diagrams". Built files are not checked (the Mermaid bundle in dist legitimately
                contains box-drawing characters)

No allow-comment escape hatch on purpose: a page that must describe a rule does so without the literal.
Exit 0 when clean, 1 when something is found, 2 on usage errors. Matched secrets are always masked.
"""

from __future__ import annotations

import ipaddress
import re
import sys
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "site"
DEFAULT_PATHS = (SITE / "src", SITE / "public", SITE / "dist")
ENV_FILE = ROOT / ".env"

# Files that can carry published text. Pagefind's index fragments (.pf_*) are compressed binaries built
# from the HTML pages, which are scanned themselves.
TEXT_SUFFIXES = frozenset(
    {
        ".md",
        ".mdx",
        ".astro",
        ".html",
        ".htm",
        ".css",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".json",
        ".svg",
        ".txt",
        ".xml",
        ".yml",
        ".yaml",
        ".webmanifest",
    }
)
SKIP_DIRS = frozenset({"node_modules", ".astro"})

PRIVATE_NETWORKS = tuple(
    ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
)
ALLOWED_EMAIL_DOMAINS = frozenset({"example.com", "example.org", "example.net"})
ALLOWED_EMAIL_SUFFIXES = (".test", ".example")
ENV_SECRET_KEY = re.compile(r"(KEY|SECRET|PASSWORD|TOKEN)", re.IGNORECASE)
ENV_NOT_SECRET = re.compile(r"_ID$", re.IGNORECASE)  # S3_ACCESS_KEY_ID is a user name, not a secret
MIN_ENV_SECRET_LENGTH = 8  # shorter values ("true", "s3") would match ordinary words

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Plane API key", re.compile(r"\bplane_api_[0-9a-f]{16,}")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    (
        "credential assignment",
        re.compile(
            # a name containing key/secret/password/token (MISTRAL_API_KEY, S3_SECRET_ACCESS_KEY, "password"),
            # then = or :, then a 16+ character value with letters AND digits (placeholders and prose pass)
            r"(?i)(?<![A-Za-z0-9])[\w-]*(?:api[_-]?key|secret|passw(?:or)?d|access[_-]?key|token)[\w-]*"
            r"[\"']?\s*[:=]\s*[\"']?(?=[A-Za-z0-9+/_\-]*\d)(?=[A-Za-z0-9+/_\-]*[A-Za-z])[A-Za-z0-9+/_\-]{16,}"
        ),
    ),
)
IPV4 = re.compile(r"(?<![\w.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?!\.?\d)")
PRIVATE_HOST = re.compile(
    r"(?i)(?<![\w.-])(?:[a-z0-9-]+\.)+(?:local|lan|internal|home\.arpa|ts\.net)(?![\w-]|\.[a-z0-9])"
)
EMAIL = re.compile(r"(?<![\w.%+-])[A-Za-z0-9._%+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![\w-])")
PRIVATE_DOC = re.compile(r"(?i)\bbreif\b|\bbrief\s+(?:de\s+|du\s+|from\s+)?thiga\b")

# Diagrams (docs/site/README.md, "Diagrams"): Mermaid only, one shared style.
DIAGRAM_HELP = "see docs/site/README.md, section Diagrams"
CONTENT_SUFFIXES = frozenset({".md", ".mdx"})
# Box drawing (U+2500-257F), the triangles used as arrowheads (U+25B2-25C5), ⇄ ⇆ and ⏸: text-art material.
DIAGRAM_ART = re.compile(r"[─-╿▲-◅⇄⇆⏸]")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([\w-]*)")
DIAGRAM_IMAGE = re.compile(r"(?i)<img\b[^>]*\bsrc=[\"'][^\"']*/diagrams/|!\[[^\]]*\]\([^)]*/diagrams/")
MERMAID_CLASSES = frozenset({"src", "step", "po", "ext"})
MERMAID_RESTYLE = re.compile(r"^\s*(?:%%\{|classDef\b|style\b|linkStyle\b)")
MERMAID_CLASS = re.compile(r"^\s*class\s+\S+\s+(\S+?)\s*;?\s*$")
MERMAID_ACCESSIBILITY = ("accTitle", "accDescr")


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    detail: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule}: {self.detail}"


def mask(value: str) -> str:
    """Never echo a secret: keep 4 characters so a human can find the spot, hide the rest."""
    return value[:4] + "…" if len(value) > 4 else "…"


def is_private_ip(text: str) -> bool:
    try:
        address = ipaddress.ip_address(text)
    except ValueError:  # 999.1.1.1 and friends: not an address
        return False
    return any(address in network for network in PRIVATE_NETWORKS)


def email_allowed(domain: str) -> bool:
    domain = domain.lower()
    return domain in ALLOWED_EMAIL_DOMAINS or domain.endswith(ALLOWED_EMAIL_SUFFIXES)


def is_vendor_bundle(path: Path) -> bool:
    """Third-party JavaScript copied into the build (Pagefind, Starlight's client code, Mermaid)."""
    parts = path.parts
    return "dist" in parts and ("pagefind" in parts or ("_astro" in parts and path.suffix in {".js", ".mjs"}))


def scan_line(
    line: str, env_secrets: Mapping[str, str] | None = None, *, vendor: bool = False
) -> Iterator[tuple[str, str]]:
    """Yield (rule, detail) for every problem on one line of text.

    `vendor`: third-party minified JavaScript. The e-mail and host rules are skipped there (Pagefind
    credits its translators by e-mail; minified Mermaid reads properties such as `e.local` or
    `n.internal`, which look like host names); secrets, private IPs and the brief are still checked.
    """
    for name, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(line):
            yield "secret", f"{name} ({mask(match.group(0))})"
    for key, value in (env_secrets or {}).items():
        if value in line:
            yield "secret", f"value of {key} from .env"
    for match in IPV4.finditer(line):
        if is_private_ip(match.group(0)):
            yield "private-ip", match.group(0)
    for match in PRIVATE_HOST.finditer(line) if not vendor else ():
        yield "private-host", match.group(0)
    for match in EMAIL.finditer(line) if not vendor else ():
        if not email_allowed(match.group(1)):
            yield "email", match.group(0)
    for match in PRIVATE_DOC.finditer(line):
        yield "private-doc", match.group(0)


def scan_text(
    text: str, source: str, env_secrets: Mapping[str, str] | None = None, *, vendor: bool = False
) -> list[Finding]:
    return [
        Finding(source, number, rule, detail)
        for number, line in enumerate(text.splitlines(), start=1)
        for rule, detail in scan_line(line, env_secrets, vendor=vendor)
    ]


def is_content_source(path: Path) -> bool:
    """A page of a site's content collection (src/content/…): the only place the diagram rules apply."""
    return path.suffix.lower() in CONTENT_SUFFIXES and _has_parts(path, ("src", "content"))


def is_diagram_image(path: Path) -> bool:
    return _has_parts(path, ("public", "diagrams"))


def _has_parts(path: Path, run: tuple[str, str]) -> bool:
    parts = path.parts
    return any(parts[i : i + 2] == run for i in range(len(parts) - 1))


def scan_diagrams(text: str, source: str) -> list[Finding]:
    """Diagram rules for one content page: Mermaid only, in the shared style, never text art or an image."""
    findings: list[Finding] = []

    def found(line: int, detail: str) -> None:
        findings.append(Finding(source, line, "diagram", f"{detail} ({DIAGRAM_HELP})"))

    fence: str | None = None  # the opening marker while inside a code block
    language = ""
    opened = 0
    art_reported = False
    accessibility: set[str] = set()
    for number, line in enumerate(text.splitlines(), start=1):
        marker = FENCE.match(line)
        if fence is None:
            if marker:
                fence, language, opened = marker.group(1), marker.group(2).lower(), number
                art_reported, accessibility = False, set()
            elif DIAGRAM_IMAGE.search(line):
                found(number, "image diagram: draw it as a Mermaid block instead")
            continue
        if (
            marker
            and marker.group(1)[0] == fence[0]
            and len(marker.group(1)) >= len(fence)
            and not marker.group(2)
        ):
            for key in MERMAID_ACCESSIBILITY if language == "mermaid" else ():
                if key not in accessibility:
                    found(opened, f"Mermaid diagram without {key}")
            fence = None
        elif language == "mermaid":
            accessibility.update(k for k in MERMAID_ACCESSIBILITY if line.lstrip().startswith(f"{k}:"))
            if MERMAID_RESTYLE.match(line):
                found(number, "Mermaid diagram restyles itself: the shared style comes from the site config")
            elif (cls := MERMAID_CLASS.match(line)) and cls.group(1) not in MERMAID_CLASSES:
                found(number, f"Mermaid class {cls.group(1)!r}: use src, step, po or ext")
        elif not art_reported and DIAGRAM_ART.search(line):
            found(number, "text-art diagram in a code block: draw it as a Mermaid block instead")
            art_reported = True
    return findings


def iter_files(paths: Iterable[Path]) -> Iterator[Path]:
    for path in paths:
        if path.is_file():
            yield path
            continue
        for candidate in sorted(path.rglob("*")):
            if candidate.is_file() and not SKIP_DIRS.intersection(candidate.relative_to(path).parts):
                yield candidate


def iter_text_files(paths: Iterable[Path]) -> Iterator[Path]:
    return (path for path in iter_files(paths) if path.suffix.lower() in TEXT_SUFFIXES)


def load_env_secrets(env_file: Path) -> dict[str, str]:
    """Secret-looking values from `.env` (absent in CI: then only the patterns apply)."""
    if not env_file.is_file():
        return {}
    secrets: dict[str, str] = {}
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip("\"'")
        key = key.strip()
        if (
            ENV_SECRET_KEY.search(key)
            and not ENV_NOT_SECRET.search(key)
            and len(value) >= MIN_ENV_SECRET_LENGTH
        ):
            secrets[key] = value
    return secrets


def display(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def main(argv: list[str]) -> int:
    paths = [Path(arg).resolve() for arg in argv] or list(DEFAULT_PATHS)
    missing = [p for p in paths if not p.exists()]
    if missing:
        for path in missing:
            print(
                f"docs-lint: {display(path)} does not exist (dist: run `make docs-build` first)",
                file=sys.stderr,
            )
        return 2
    env_secrets = load_env_secrets(ENV_FILE)
    findings: list[Finding] = []
    count = 0
    for file in iter_files(paths):
        if is_diagram_image(file):
            findings.append(
                Finding(display(file), 1, "diagram", f"image diagram: draw it in Mermaid ({DIAGRAM_HELP})")
            )
        if file.suffix.lower() not in TEXT_SUFFIXES:
            continue
        count += 1
        text = file.read_text(encoding="utf-8", errors="replace")
        findings.extend(scan_text(text, display(file), env_secrets, vendor=is_vendor_bundle(file)))
        if is_content_source(file):
            findings.extend(scan_diagrams(text, display(file)))
    for finding in findings:
        print(finding)
    scanned = ", ".join(display(p) for p in paths)
    env_note = f"{len(env_secrets)} .env secret value(s) checked" if env_secrets else "no .env"
    if findings:
        print(
            f"docs-lint: {len(findings)} problem(s) in {count} files ({scanned}; {env_note})", file=sys.stderr
        )
        return 1
    print(f"docs-lint: ok, {count} files scanned ({scanned}; {env_note})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
