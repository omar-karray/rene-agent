"""René's method tool, `get_method` (TU.4 lane C1, TOOLS_PLAN §3 « Method and docs »): how René works, with
the exact rules and numbers the code applies, read from `domain/method.py`'s catalogue.

- **No topic**: the list of topics (key and French title), so the model can pick one.
- **A topic**: its key (« triage »), or a word that names it (« S1 », « pic », « capacité »), accents and case
  folded by code (`method.find`). A word naming several topics is refused with their keys (a French
  `ToolError`): code never picks, the model calls again with one key.
- **What it returns**: the rule in short French prose, the formula, each parameter with its value and where it
  lives (`strategy.yaml` or a constant), a worked example computed by the real functions, and the product page
  that explains why. Every number in it is the code's: the answer may write them (hard rule 1).

`get_method` is the source of the rules' numbers; the docs search explains them in prose. No customer text, no
id: nothing to cite, so no refs.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.method import KEYS, Topic, catalogue, find
from app.graphs.assistant_base import ToolEnv, ToolError, ToolResult, model_text

NOTE = (
    "règles et chiffres lus dans le code au moment de l'appel : ils font foi sur toute page de documentation"
)
LIST_NOTE = "rappelle get_method avec la clé d'un sujet pour sa règle, ses paramètres et un exemple calculé"


class GetMethodArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str | None = Field(
        None,
        min_length=2,
        max_length=80,
        description=f"un sujet : {', '.join(KEYS)} ; ou les mots qui le nomment (thèmes en hausse, "
        "gravité, capacité) ; sans sujet : la liste des sujets",
    )


def topic_data(topic: Topic) -> dict[str, Any]:
    """One topic as the model reads it: French only, every number as the code holds it."""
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
    data["page"] = topic.doc.path("fr")
    data["note"] = NOTE
    return data


async def get_method(args: GetMethodArgs, env: ToolEnv) -> ToolResult:
    topics = catalogue(env.data.method_rules())
    if args.topic is None:
        items = [{"sujet": t.key, "titre": t.title.fr} for t in topics]
        return ToolResult(data={"sujets": items, "note": LIST_NOTE}, count=len(items))
    found = find(args.topic, topics)
    if len(found) == 1:
        return ToolResult(data=topic_data(found[0]), count=1)
    asked = model_text(args.topic, 80)
    if not found:
        listed = " ; ".join(f"{t.key} ({t.title.fr})" for t in topics)
        raise ToolError(
            f"aucun sujet de méthode ne correspond à « {asked} ». Les sujets : {listed}. Rappelle get_method "
            "avec l'une de ces clés"
        )
    listed = " ; ".join(f"{t.key} ({t.title.fr})" for t in found)
    raise ToolError(
        f"« {asked} » désigne plusieurs sujets : {listed}. Rappelle get_method avec une seule clé, une fois "
        "par sujet si la question en demande plusieurs"
    )
