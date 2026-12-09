"""What the generator may read: the fictional canon, as files, and nothing else.

`CANON_FILES` is the whitelist, relative to the repository root. Its text is the guard's corpus (`guard.py`):
a value goes into a prompt only if it is a piece of these files, a code label, or this run's own output.
The frozen dataset (`seed/data/`), the labels, the review verdicts and every generated batch are outside it,
so no feedback text can reach the cloud model, even fictional.

The canon is read as is and never written: a request for a feature Cadenza lacks is a generated feedback
item, not a change to `product.yaml` or to the wiki.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app.seed.world import Account, BacklogItem, Contact, Module, Persona, World, load_world, segment_of

# Relative to the repository root. Globs are expanded in sorted order, so the corpus is stable.
CANON_FILES: tuple[str, ...] = (
    "seed/world/*.yaml",
    "seed/docs/**/*.md",
    "seed/WRITING_GUIDE.md",
)
GUIDE = "seed/WRITING_GUIDE.md"
WIKI = "seed/docs/02-produit"

# The wiki page of each product module (`product.yaml` ids). A test checks every module has its page.
WIKI_PAGES: Mapping[str, str] = {
    "kanban": "01-tableaux-kanban.md",
    "tasks": "02-listes-et-taches.md",
    "gantt": "03-vue-gantt.md",
    "sprints": "04-sprints-et-backlog.md",
    "reporting": "05-tableaux-de-bord-et-rapports.md",
    "comments": "06-commentaires-et-mentions.md",
    "notifications": "07-notifications.md",
    "mobile": "08-applications-mobiles.md",
    "integrations": "09-integrations.md",
    "auth": "10-authentification-et-securite.md",
    "admin": "11-administration-et-facturation.md",
    "search": "12-recherche.md",
    "onboarding": "13-prise-en-main.md",
    "api": "14-api-webhooks-et-serveur-mcp.md",
    "spart_ai": "15-assistant-spart-ai.md",
    "automations": "16-automatisations.md",
    "client_portal": "17-portail-client.md",
}


def canon_paths(repo_dir: Path) -> list[Path]:
    """Every whitelisted file, in a stable order."""
    paths: list[Path] = []
    for pattern in CANON_FILES:
        found = sorted(repo_dir.glob(pattern))
        if not found:
            raise FileNotFoundError(f"canon file(s) missing: {pattern} under {repo_dir}")
        paths.extend(p for p in found if p.is_file())
    return paths


def _strip_front_matter(page: str) -> str:
    """The page as a reader sees it: the YAML header between `---` lines dropped."""
    if page.startswith("---\n"):
        end = page.find("\n---\n", 4)
        if end != -1:
            return page[end + 5 :].lstrip("\n")
    return page


@dataclass(frozen=True)
class Canon:
    """The canon, loaded once per run: the world (typed), the wiki pages by module, the guide, the corpus."""

    world: World
    wiki: Mapping[str, str]  # module id → page text, front matter dropped
    guide: str
    corpus: str  # every whitelisted file's text, the guard's reference

    @classmethod
    def load(cls, repo_dir: Path) -> "Canon":
        paths = canon_paths(repo_dir)
        wiki_dir = repo_dir / WIKI
        return cls(
            world=load_world(repo_dir / "seed" / "world"),
            wiki={
                module: _strip_front_matter((wiki_dir / page).read_text(encoding="utf-8"))
                for module, page in WIKI_PAGES.items()
            },
            guide=(repo_dir / GUIDE).read_text(encoding="utf-8"),
            corpus="\n".join(p.read_text(encoding="utf-8") for p in paths),
        )

    # ── lookups ──────────────────────────────────────────────────────────────────────────────────────

    def module(self, module_id: str) -> Module:
        return next(m for m in self.world.modules if m.id == module_id)

    def account(self, account_id: str) -> Account:
        return next(a for a in self.world.accounts if a.id == account_id)

    def persona(self, persona_id: str) -> Persona:
        return next(p for p in self.world.personas if p.id == persona_id)

    def backlog_of(self, module_id: str) -> list[BacklogItem]:
        return [b for b in self.world.backlog if b.module == module_id]

    def backlog_item(self, item_id: str) -> BacklogItem:
        return next(b for b in self.world.backlog if b.id == item_id)

    def plan_name(self, plan_id: str) -> str:
        return self.world.plan(plan_id).name

    def segment_label(self, seats: int) -> str:
        return self.world.company.segments[segment_of(self.world, seats)].label

    def contacts(self) -> list[Contact]:
        return [c for a in self.world.accounts for c in a.contacts]

    def guide_section(self, heading: str) -> str:
        """A section of the writing guide, verbatim, from its heading line to the next heading of the same or
        a higher level. `heading` is the line's start (`### \\`email\\``, `## 7.`)."""
        lines = self.guide.splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith(heading))
        level = len(lines[start]) - len(lines[start].lstrip("#"))
        end = next(
            (
                i
                for i in range(start + 1, len(lines))
                if lines[i].startswith("#") and len(lines[i]) - len(lines[i].lstrip("#")) <= level
            ),
            len(lines),
        )
        return "\n".join(lines[start:end]).strip()
