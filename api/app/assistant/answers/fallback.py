"""The answer code writes when the model's answer is refused twice: what the tools returned, by key."""

from collections.abc import Mapping, Sequence

from app.assistant.answers.answer import MAX_REFS, Answer
from app.assistant.graph.state import AssistantState
from app.assistant.memory.history import current, tool_results
from app.assistant.refs import REF_TYPES, ObjectRef
from app.assistant.tools.tool import summary_line

FALLBACK = "Je n'ai pas pu formuler une réponse vérifiée."


def fallback(state: AssistantState) -> Answer:
    """The code-written answer when the model's was refused twice: what the tools returned, by key."""
    results = tool_results(current(state.get("messages", [])))
    if not results:
        return Answer(reponse=f"{FALLBACK} Pouvez-vous reformuler ou préciser la question ?", refs=[])
    lines = [f"{FALLBACK} Voici ce que les outils ont rendu :", ""]
    refs: list[str] = []
    for m in results:
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        found: Mapping[str, Sequence[int]] = artifact.get("refs", {})
        lines.append(f"- {summary_line(m.name or 'outil', artifact.get('count', 0), {})}")
        for kind in REF_TYPES:
            refs.extend(str(ObjectRef(kind, i)) for i in found.get(kind, ()))
    return Answer(reponse="\n".join(lines), refs=list(dict.fromkeys(refs))[:MAX_REFS])
