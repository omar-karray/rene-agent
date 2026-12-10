"""A canon whose wiki index holds one module's page (the client portal), with fixed section ids."""

from collections.abc import Collection

from app.assistant.tools.readers.canon import LIMITS_HEADING
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import KnowledgeSection, PageSection, SectionLink
from app.seed.world import load_world
from tests.assistant.support.canon import CanonData

CANON = load_world()
PORTAL = next(m for m in CANON.modules if m.id == "client_portal")
LIMITS_ID, ROLE_ID, PLANS_ID = 501, 500, 502  # section ids of the fake index: never real ones


class WikiCanon(CanonData):
    """The canon, and a wiki index holding the portal's page: its limits section and two others."""

    def __init__(self, indexed: bool = True) -> None:
        super().__init__()
        self.indexed = indexed
        self.page = (
            PageSection(id=ROLE_ID, heading=f"{PORTAL.name} : rôle du module"),
            PageSection(id=LIMITS_ID, heading=LIMITS_HEADING.format(name=PORTAL.name)),
            PageSection(id=PLANS_ID, heading=f"{PORTAL.name} : offres"),
        )

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        heading = LIMITS_HEADING.format(name=PORTAL.name)
        if not self.indexed or heading not in headings or (source, lang) != ("wiki", "fr"):
            return []
        url = "https://wiki.test/produit/module-portail-client/#limites"
        return [
            SectionLink(
                id=LIMITS_ID, source="wiki", page_slug="p", page_title=PORTAL.name, heading=heading, url=url
            )
        ]

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        if section_id != LIMITS_ID:
            return None
        return KnowledgeSection(
            id=LIMITS_ID,
            source="wiki",
            lang="fr",
            page_slug="p",
            page_title=PORTAL.name,
            heading=self.page[1].heading,
            anchor="limites",
            text="…",
            url_path="/p/",
            url="https://wiki.test/p/#limites",
            released_on=None,
            page_sections=self.page,
        )
