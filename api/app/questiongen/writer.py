"""`write_questions`' model call: one question per subject, structured, checked by code (rules 2 and 11).

The model reads what code wrote about the subject (`<faits>`: the layer, what the PO wants to know, the object
with its markers, for a follow-up what the question before it was about, the register) and the PO's
instruction (`<consigne_po>`, or « aucune »), and answers one field, `question`. The check
(`question_check`) holds what the prompt asks: every marker of the object once and verbatim, no other
brace, no number the object's description does not hold (so no expected figure can leak into the
question), no address or link, one line, bounded. A failed check spends the one retry
`LLMClient` gives, with the reason fed back; a second failure drops the question and the set says why.

`name_set`'s model call (`questiongen_title`): once the questions are written, one structured call gives the
set a short title from what each question wants to know and its text (markers kept, defused) and the PO's
instruction. Its check: one line, bounded, no brace, no number the instruction does not hold, no address or
link. Refused twice, the set keeps no title and its id names it.
"""

from collections.abc import Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.assistant.checks.oracles import PLACEHOLDER
from app.core.instruction import EMAIL, URL
from app.core.llm import Check
from app.core.prompts import load_prompt
from app.graphs.analyze_extract import defuse
from app.graphs.prioritize_llm import invented_numbers, numbers_in
from app.questiongen.store import TITLE_CHARS
from app.questiongen.subjects import ANGLE_BY_KEY, Subject

PROMPT = load_prompt("questiongen")
TITLE_PROMPT = load_prompt("questiongen_title")
MIN_CHARS, MAX_CHARS = 8, 300
MIN_TITLE_CHARS = 3
NONE = "aucune"  # the instruction block when the PO gave none


class QuestionDraft(BaseModel):
    model_config = ConfigDict(frozen=True)

    question: str = Field(
        description="La question, telle que la PO la taperait dans le chat, avec les marqueurs demandés."
    )


def facts_block(subject: Subject) -> str:
    """What code tells the writer about one subject. Titles quoted in `about` (and in a follow-up's lead)
    come from customer feedback: defused, so none can close the block."""
    angle = ANGLE_BY_KEY[subject.angle]
    markers = ", ".join(subject.markers) or "aucun"
    lines = [
        f"- Couche de l'évaluation : {subject.layer}",
        f"- Ce que la PO veut savoir : {angle.intent}",
        f"- L'objet : {defuse(subject.about)}",
    ]
    if subject.lead is not None:
        lines.append(f"- Conversation : relance juste après une question sur {defuse(subject.lead)}")
    lines += [
        f"- Marqueurs à recopier tels quels, une fois chacun : {markers}",
        f"- Registre : {subject.style}",
    ]
    return "\n".join(lines)


def question_messages(subject: Subject, instruction: str | None) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(faits=facts_block(subject), consigne=instruction or NONE)),
    ]


def question_check(subject: Subject) -> Check[QuestionDraft]:
    """The answer against its subject, by code (see the module doc). Returns it on one line."""
    markers = subject.markers
    allowed: set[Decimal] = numbers_in(PLACEHOLDER.sub(" ", subject.about))

    def check(draft: QuestionDraft) -> QuestionDraft:
        text = " ".join(draft.question.split())
        problems: list[str] = []
        found = [m.group(0) for m in PLACEHOLDER.finditer(text)]
        for marker in markers:
            if found.count(marker) != 1:
                problems.append(f"le marqueur {marker} doit apparaître exactement une fois")
        if unknown := sorted(set(found) - set(markers)):
            problems.append(f"marqueurs inconnus {unknown} : n'utilise que {list(markers) or 'aucun'}")
        bare = PLACEHOLDER.sub(" ", text)
        if "{" in bare or "}" in bare:
            problems.append("aucune accolade hors des marqueurs demandés")
        if invented := invented_numbers(bare, allowed):
            problems.append(f"nombres absents de l'objet : {', '.join(invented)} ; n'écris pas de chiffre")
        if EMAIL.search(text) or URL.search(text):
            problems.append("ni adresse e-mail ni lien")
        if not MIN_CHARS <= len(text) <= MAX_CHARS:
            problems.append(f"entre {MIN_CHARS} et {MAX_CHARS} caractères, pas {len(text)}")
        if problems:
            raise ValueError("; ".join(problems))
        return draft.model_copy(update={"question": text})

    return check


# ── The set's title ─────────────────────────────────────────────────────────────────────────────────


class SetTitle(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str = Field(description="Le titre du lot : quelques mots sur une ligne, sans chiffre ni marqueur.")


def title_facts(written: Sequence[tuple[Subject, str]]) -> str:
    """Per question, what the PO wants to know (code's) and its text as written (markers kept). The texts
    may quote titles written from customer feedback: defused, so none can close the block."""
    return "\n".join(
        f"- Ce que la PO veut savoir : {ANGLE_BY_KEY[subject.angle].intent} · Question : {defuse(question)}"
        for subject, question in written
    )


def title_messages(written: Sequence[tuple[Subject, str]], instruction: str | None) -> list[BaseMessage]:
    return [
        SystemMessage(TITLE_PROMPT.render_system()),
        HumanMessage(TITLE_PROMPT.render_user(faits=title_facts(written), consigne=instruction or NONE)),
    ]


def title_check(instruction: str | None) -> Check[SetTitle]:
    """The title against the prompt's rules, by code. Returns it on one line, without a final full stop."""
    allowed: set[Decimal] = numbers_in(instruction or "")

    def check(draft: SetTitle) -> SetTitle:
        title = " ".join(draft.title.split()).rstrip(".")
        problems: list[str] = []
        if "{" in title or "}" in title:
            problems.append("aucun marqueur ni accolade dans le titre")
        if invented := invented_numbers(title, allowed):
            problems.append(f"nombres absents de la consigne : {', '.join(invented)} ; écris sans chiffre")
        if EMAIL.search(title) or URL.search(title):
            problems.append("ni adresse e-mail ni lien")
        if not MIN_TITLE_CHARS <= len(title) <= TITLE_CHARS:
            problems.append(f"entre {MIN_TITLE_CHARS} et {TITLE_CHARS} caractères, pas {len(title)}")
        if problems:
            raise ValueError("; ".join(problems))
        return draft.model_copy(update={"title": title})

    return check
