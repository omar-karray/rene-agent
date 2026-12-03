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
  email         addresses outside *.test, *.example, example.com/.org/.net. Not applied to third-party
                JavaScript bundled into dist (Pagefind's UI credits its translators by e-mail); every other
                rule still runs there, and our pages are HTML, scanned in full
  private-doc   the brief's file name or "brief Thiga": Thiga's brief is never published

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
    """Third-party JavaScript copied into the build (Pagefind, Starlight's client code)."""
    parts = path.parts
    return "dist" in parts and ("pagefind" in parts or ("_astro" in parts and path.suffix in {".js", ".mjs"}))


def scan_line(
    line: str, env_secrets: Mapping[str, str] | None = None, *, check_email: bool = True
) -> Iterator[tuple[str, str]]:
    """Yield (rule, detail) for every problem on one line of text."""
    for name, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(line):
            yield "secret", f"{name} ({mask(match.group(0))})"
    for key, value in (env_secrets or {}).items():
        if value in line:
            yield "secret", f"value of {key} from .env"
    for match in IPV4.finditer(line):
        if is_private_ip(match.group(0)):
            yield "private-ip", match.group(0)
    for match in PRIVATE_HOST.finditer(line):
        yield "private-host", match.group(0)
    for match in EMAIL.finditer(line) if check_email else ():
        if not email_allowed(match.group(1)):
            yield "email", match.group(0)
    for match in PRIVATE_DOC.finditer(line):
        yield "private-doc", match.group(0)


def scan_text(
    text: str, source: str, env_secrets: Mapping[str, str] | None = None, *, check_email: bool = True
) -> list[Finding]:
    return [
        Finding(source, number, rule, detail)
        for number, line in enumerate(text.splitlines(), start=1)
        for rule, detail in scan_line(line, env_secrets, check_email=check_email)
    ]


def iter_text_files(paths: Iterable[Path]) -> Iterator[Path]:
    for path in paths:
        if path.is_file():
            yield path
            continue
        for candidate in sorted(path.rglob("*")):
            if (
                candidate.is_file()
                and candidate.suffix.lower() in TEXT_SUFFIXES
                and not SKIP_DIRS.intersection(candidate.relative_to(path).parts)
            ):
                yield candidate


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
    for file in iter_text_files(paths):
        count += 1
        text = file.read_text(encoding="utf-8", errors="replace")
        findings.extend(scan_text(text, display(file), env_secrets, check_email=not is_vendor_bundle(file)))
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
