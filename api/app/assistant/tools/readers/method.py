"""Runs `get_method`: how René works, with the exact rules and numbers the code applies, read from
`domain/method.py`'s catalogue.

- **No topic**: the list of topics (key and French title), so the model can pick one.
- **A topic**: its key (« triage »), or a word that names it (« S1 », « pic », « capacité »), accents and
  case folded by code (`method.find`). A word naming several topics is refused with their keys (a French
  `ToolError`): code never picks, the model calls again with one key. Words naming no topic are a plain
  result (`no_topic`, ADR-079) that says so and points to `search_docs` for how the app and the console work
  and to `search_wiki` for Cadenza's product, the topics listed below.
- **What it returns**: the rule in short French prose, the formula, each parameter with its value and where
  it lives (`strategy.yaml` or a constant), a worked example computed by the real functions, and the product
  page that explains why. Every number in it is the code's: the answer may write them (hard rule 1).

`get_method` is the source of the rules' numbers; the docs search explains them in prose, and is the source
for how René's app and console work (screens, buttons, actions, settings), which no topic covers. No
customer text.

**Its source, citable** (ADR-075): a topic's rule is also written on the docs site, in the generated method
page (`method/reference`, French twin), one section per topic headed by the topic's title. Code finds that
section in the knowledge index by its exact heading on that page (`AssistantData.knowledge_headed`; never a
`legacy/` page) and returns it as `section` (`doc:<n>`, its heading, its page), in the result's refs: the
answer may cite it in this turn (ADR-072's `citable`). Without it, models write the topic's title as a ref («
[Le score RICE](wiki:1) »), which the check refuses. A topic whose section the index does not hold says so
(`NO_SECTION`), so no section is invented. The list of topics cites nothing.
"""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.rows import keyed
from app.assistant.tools.text import model_text
from app.domain.method import KEYS, REFERENCE_PAGE, Topic, catalogue, find
from app.retrieval.knowledge_search import SectionLink

NOTE = (
    "règles et chiffres lus dans le code au moment de l'appel : ils font foi sur toute page de documentation"
)
LIST_NOTE = "rappelle get_method avec la clé d'un sujet pour sa règle, ses paramètres et un exemple calculé"
NO_SECTION = (
    "aucune section de la documentation ne porte ce sujet pour le moment : ne cite aucune section "
    "(ni doc: ni wiki:) ; dis que la règle et ses chiffres viennent du code de René"
)
# The miss's pointer: method = how René analyses and scores; docs = how the app and the console work; wiki =
# Cadenza's product. Tool names are v1's: the v2 wrapper rewrites them (`in_v2_words`).
NO_TOPIC = (
    "« {asked} » ne nomme aucun sujet de la méthode (comment René analyse et classe : regroupement, RICE, "
    "MoSCoW, tri des bugs, et leurs seuils). Pour le fonctionnement de l'application ou de la console de "
    "René (un écran, un bouton, une action, un réglage) : search_docs ; pour le produit Cadenza : "
    "search_wiki. Pour une règle de la méthode, rappelle get_method avec l'une des clés de « sujets »"
)
TITLE_CHARS = 160  # the longest section heading or page title shown


class GetMethodArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str | None = Field(
        None,
        min_length=2,
        max_length=80,
        description=f"un sujet : {', '.join(KEYS)} ; ou les mots qui le nomment (thèmes en hausse, "
        "gravité, capacité) ; sans sujet : la liste des sujets",
    )


async def topic_section(topic: Topic, env: ToolEnv) -> SectionLink | None:
    """The docs section that states this topic: on the method page, the French section headed by its title."""
    found = await env.data.knowledge_headed(
        [topic.title.fr], source="docs", lang="fr", page_slug=REFERENCE_PAGE
    )
    return found[0] if found else None


def topic_data(topic: Topic, section: SectionLink | None) -> dict[str, Any]:
    """One topic as the model reads it: French only, every number as the code holds it, and the docs section
    that states it (citable), or a note that there is none."""
    data: dict[str, Any] = {"sujet": topic.key, "titre": topic.title.fr, "regle": topic.rule.fr}
    if topic.formula is not None:
        data["formule"] = topic.formula.fr
    if topic.parameters:
        data["parametres"] = [
            {
                "nom": p.label.fr,
                "valeur": int(p.value) if float(p.value).is_integer() else p.value,
                **({"en_pourcentage": p.shown("fr")} if p.percent else {}),
                "source": p.source,
            }
            for p in topic.parameters
        ]
    if topic.example is not None:
        data["exemple"] = {"donnees": topic.example.given.fr, "resultat": topic.example.result.fr}
    if section is None:
        data["section"] = None
        data["note_section"] = NO_SECTION
    else:
        data["section"] = {
            **keyed("doc", section.id, model_text(section.heading, TITLE_CHARS)),
            "page": model_text(section.page_title, TITLE_CHARS),
        }
    data["note"] = NOTE
    return data


def topic_result(topic: Topic, section: SectionLink | None) -> ToolResult:
    """The topic, its section among the refs (citable this turn) and its public page for the chip."""
    if section is None:
        return ToolResult(data=topic_data(topic, None), count=1)
    return ToolResult(
        data=topic_data(topic, section),
        refs={"doc": [section.id]},
        count=1,
        links={f"doc:{section.id}": section.url},
    )


def no_topic(asked: str, topics: Sequence[Topic]) -> ToolResult:
    """Words that name no method topic: a result, not an error, that says so and where such a question is
    answered (ADR-079). Refused with « rappelle get_method avec l'une de ces clés », a model asked how the
    app or the console works calls `get_method` again and again, then says it found nothing; pointed to the
    docs search, it finds the answer. The topics stay listed, for a method question worded otherwise. Nothing
    citable."""
    items = [{"sujet": t.key, "titre": t.title.fr} for t in topics]
    data = {
        "sujet_demande": asked,
        "trouve": False,
        "sujets": items,
        "note": NO_TOPIC.format(asked=asked),
    }
    return ToolResult(data=data, count=0)


async def get_method(args: GetMethodArgs, env: ToolEnv) -> ToolResult:
    """The list of topics, one topic with its docs section, or a miss pointing elsewhere; several topics
    named by one word are refused with their keys."""
    topics = catalogue(env.data.method_rules())
    if args.topic is None:
        items = [{"sujet": t.key, "titre": t.title.fr} for t in topics]
        return ToolResult(data={"sujets": items, "note": LIST_NOTE}, count=len(items))
    found = find(args.topic, topics)
    if len(found) == 1:
        return topic_result(found[0], await topic_section(found[0], env))
    asked = model_text(args.topic, 80) or "?"  # None only for a text with nothing left to show
    if not found:
        return no_topic(asked, topics)
    listed = " ; ".join(f"{t.key} ({t.title.fr})" for t in found)
    raise ToolError(
        f"« {asked} » désigne plusieurs sujets : {listed}. Rappelle get_method avec une seule clé, une fois "
        "par sujet si la question en demande plusieurs"
    )
