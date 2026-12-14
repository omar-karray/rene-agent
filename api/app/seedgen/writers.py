"""The generator's two model calls: `invent_companies` and `draft`. Schemas, prompts, code checks.

Every message is rendered by the run's `CanonGuard` (`guard.render`), every value in it admitted piece by
piece: canon text, a token, or this run's own output. Both calls are structured (rule 2): the answer is
validated by its Pydantic schema, then by a `check` against the slot (code), and an invalid answer spends the
one retry `LLMClient` gives, with the error fed back. What the checks cannot settle in one answer (length,
language, duplicates…) is `checks.py`, run by the `check` node.

The model writes words only (rule 1): code has fixed each company's size and plan, each item's channel, kind,
module, author, date, length, sentiment and urgency; code builds every e-mail address and every label but
`need` and `backlog_match`, which it validates.
"""

import re
import unicodedata
from collections.abc import Callable, Collection, Iterable, Sequence
from typing import Protocol

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.core.llm import Check, ProviderConfig, Structured
from app.core.prompts import load_prompt
from app.domain.vocabulary import FeedbackKind, Segment
from app.seed.world import segment_of
from app.seedgen.batch import GenContact
from app.seedgen.canon import Canon
from app.seedgen.checks import plain, real_names_in
from app.seedgen.guard import CanonGuard
from app.seedgen.plan import CompanySpec, Slot

COMPANIES_PROMPT = load_prompt("seedgen_companies")
DRAFT_PROMPT = load_prompt("seedgen_draft")
MAX_CONTACTS = 2
DOMAIN = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}\.test$")


class StructuredLLM(Protocol):
    """What the generator needs from `LLMClient` (a fake in the tests)."""

    config: ProviderConfig

    async def structured[T: BaseModel](
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> Structured[T]: ...

    def outgoing(self, messages: Sequence[BaseMessage]) -> list[BaseMessage]:
        """The messages as `structured` sends them (after the run's guard): the preview's text."""
        ...


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


# ── A customer, canon or invented ───────────────────────────────────────────────────────────────────


class Customer(_Frozen):
    """What a draft needs to know about the company writing, wherever it comes from."""

    key: str  # a canon account id, or a plan's NEW-n
    name: str
    industry: str
    city: str
    plan: str
    seats: int
    segment: Segment
    domain: str
    contacts: tuple[GenContact, ...] = ()
    new: bool = False


def ascii_slug(text: str, sep: str = ".") -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    letters = "".join(c for c in decomposed if not unicodedata.combining(c)).lower()
    return sep.join(re.findall(r"[a-z0-9]+", letters))


def email_for(name: str, domain: str) -> str:
    """`Élise Morin`, `talvenda.test` → `elise.morin@talvenda.test`: built by code, never by the model."""
    address = f"{ascii_slug(name)}@{domain}"
    if not address.endswith(".test"):
        raise ValueError(f"{address}: only .test addresses")
    return address


# ── invent_companies ────────────────────────────────────────────────────────────────────────────────


class NewContact(_Frozen):
    name: str = Field(description="Prénom et nom français inventés.")
    role: str = Field(description="Le rôle de la personne dans l'entreprise.")


class NewCompany(_Frozen):
    ref: str = Field(description="La référence demandée, telle quelle (NEW-1, NEW-2…).")
    name: str = Field(description="Le nom inventé de l'entreprise.")
    industry: str = Field(description="Le secteur, en une phrase courte en français.")
    city: str = Field(description="Une ville française, seule.")
    domain: str = Field(description="Le domaine des e-mails, en minuscules, terminé par .test.")
    contacts: list[NewContact] = Field(description="Une ou deux personnes de l'entreprise.")


class CompanyAnswer(_Frozen):
    companies: list[NewCompany]


NO_INSTRUCTION = "aucune"  # a token: the PO gave no instruction for the batch


def instruction_text(guard: CanonGuard, instruction: str | None) -> str:
    """The PO's instruction as the prompts' `<consigne_po>` block carries it, admitted by the guard."""
    return NO_INSTRUCTION if instruction is None else guard.instruct(instruction)


NONE_TAKEN = "aucun"  # a token: no earlier batch invented a company


def companies_messages(
    guard: CanonGuard,
    canon: Canon,
    specs: Sequence[CompanySpec],
    instruction: str | None = None,
    invented: Sequence[str] = (),
) -> list[BaseMessage]:
    """The companies prompt: the canon's clients, the names earlier batches invented (`invented`, plain names
    in a delimited block: data, not instructions), the companies to invent and the PO's instruction."""
    clients = guard.join(guard.join([a.name, a.industry, a.domain], " · ") for a in canon.world.accounts)
    taken = guard.join(invented) if invented else NONE_TAKEN
    entreprises = guard.join(
        guard.join(
            [s.ref, canon.world.company.segments[s.segment].label, str(s.seats), canon.plan_name(s.plan)],
            " · ",
        )
        for s in specs
    )
    return [
        SystemMessage(
            guard.render(
                COMPANIES_PROMPT, "system", clients=clients, noms_pris=taken, entreprises=entreprises
            )
        ),
        HumanMessage(guard.render(COMPANIES_PROMPT, "user", consigne=instruction_text(guard, instruction))),
    ]


def companies_check(
    specs: Sequence[CompanySpec], taken_names: Collection[str], taken_domains: Collection[str]
) -> Check[CompanyAnswer]:
    """One entry per requested ref, in order; names and domains new (canon and earlier batches, in `plain`
    form) and unique; domains on `.test`; no real name; one or two people each, named, all different.

    A name or a domain already taken is fed back once; when the retry still takes one, code renames it
    (`unclashed`) instead of refusing the companies (René logic 2: « Vandoris Logistique existe déjà »,
    twice, and every item of the new companies was dropped)."""
    answers = 0

    def check(answer: CompanyAnswer) -> CompanyAnswer:
        nonlocal answers
        answers += 1
        if answers > 1:  # the retry: a clash left is code's to fix
            answer = unclashed(answer, taken_names, taken_domains)
        problems: list[str] = []
        refs = [c.ref for c in answer.companies]
        if refs != [s.ref for s in specs]:
            problems.append(f"références attendues {[s.ref for s in specs]}, reçues {refs}")
        names = [plain(c.name) for c in answer.companies]
        domains = [c.domain.strip().lower() for c in answer.companies]
        people = [plain(p.name) for c in answer.companies for p in c.contacts]
        for company, name, domain in zip(answer.companies, names, domains, strict=True):
            if name in taken_names or names.count(name) > 1:
                problems.append(f"« {company.name} » existe déjà : invente un autre nom")
            if real := real_names_in(company.name):
                problems.append(f"« {company.name} » reprend un nom réel ({', '.join(real)})")
            if not DOMAIN.match(domain):
                problems.append(f"domaine « {company.domain} » : minuscules, sans accent, terminé par .test")
            elif domain in taken_domains or domains.count(domain) > 1:
                problems.append(f"domaine « {domain} » déjà pris")
            if not 1 <= len(company.contacts) <= MAX_CONTACTS:
                problems.append(f"{company.ref} : une ou deux personnes, pas {len(company.contacts)}")
            for person in company.contacts:
                if len(person.name.split()) < 2 or not person.role.strip():
                    problems.append(f"{company.ref} : chaque personne a un prénom, un nom et un rôle")
                elif people.count(plain(person.name)) > 1:
                    problems.append(f"« {person.name} » apparaît deux fois")
        if problems:
            raise ValueError("; ".join(problems))
        return answer.model_copy(
            update={
                "companies": [
                    c.model_copy(update={"domain": d}) for c, d in zip(answer.companies, domains, strict=True)
                ]
            }
        )

    return check


RENAMES = 50  # the numbered names code tries after the city, before it gives up


def unclashed(
    answer: CompanyAnswer, taken_names: Collection[str], taken_domains: Collection[str]
) -> CompanyAnswer:
    """The answer with each name or domain already taken (or twice in it) made new by code, the canon's way:
    a forged word and its trade, so code adds the company's city (« Vandoris Logistique Nantes »,
    `vandoris-nantes.test`), then a number when that is taken too. Pure; anything else is left as it is."""
    names: set[str] = set(taken_names)
    domains: set[str] = set(taken_domains)
    fixed: list[NewCompany] = []
    for company in answer.companies:
        name = _free(company.name, company.city, " ", names, plain)
        raw = company.domain.strip().lower()
        stem = raw.removesuffix(".test")
        domain = (
            raw if stem == raw else _free(stem, ascii_slug(company.city, "-"), "-", domains, str, ".test")
        )
        names.add(plain(name))
        domains.add(domain)
        fixed.append(company.model_copy(update={"name": name, "domain": domain}))
    return answer.model_copy(update={"companies": fixed})


def _free(
    base: str, place: str, sep: str, taken: Collection[str], key: Callable[[str], str], end: str = ""
) -> str:
    """`base` when it is free, else `base` then `place`, then numbered (`key`: the form `taken` holds)."""
    candidates = [base, f"{base}{sep}{place}", *(f"{base}{sep}{place}{sep}{n}" for n in range(2, RENAMES))]
    for candidate in candidates:
        if key(candidate + end) not in taken:
            return candidate + end
    return base + end  # every one taken: the check refuses it, as before


def customers_of(
    answer: CompanyAnswer, specs: Sequence[CompanySpec], guard: CanonGuard
) -> dict[str, Customer]:
    """The invented companies, as customers; their words become allowed in this run's later prompts."""
    by_ref = {s.ref: s for s in specs}
    customers: dict[str, Customer] = {}
    for company in answer.companies:
        spec = by_ref[company.ref]
        for word in (company.name, company.industry, company.city, company.domain):
            guard.remember(word)
        contacts = tuple(
            GenContact(
                name=guard.remember(p.name),
                role=guard.remember(p.role),
                email=email_for(p.name, company.domain),
            )
            for p in company.contacts
        )
        customers[company.ref] = Customer(
            key=company.ref,
            name=company.name,
            industry=company.industry,
            city=company.city,
            plan=spec.plan,
            seats=spec.seats,
            segment=spec.segment,
            domain=company.domain,
            contacts=contacts,
            new=True,
        )
    return customers


# ── draft ───────────────────────────────────────────────────────────────────────────────────────────


class DraftAnswer(_Frozen):
    author_name: str = Field(
        description="Prénom et nom de l'auteur inventé si la fiche dit `nouveau`, sinon vide."
    )
    author_role: str = Field(description="Rôle de l'auteur inventé si la fiche dit `nouveau`, sinon vide.")
    subject: str = Field(description="Objet (email) ou titre (intake) ; vide pour comment et inapp.")
    body: str = Field(description="Le texte du retour, sans l'objet.")
    need: str = Field(
        description="Le besoin ou le problème exprimé, en une phrase courte, sans nom de client."
    )
    backlog_match: str = Field(
        description="BL-… de l'élément du backlog qui couvre exactement ce besoin, sinon vide."
    )


class SlotContext(_Frozen):
    """The canon a slot's draft reads (the `context` node): its module's wiki page and backlog, the canon
    author's persona, the backlog item it comments on. Every text here was admitted by the run's guard."""

    module_name: str
    wiki: str
    backlog: str
    backlog_ids: tuple[str, ...]
    delivered_ids: tuple[str, ...]  # backlog items in state `done`: Cadenza ships them today
    persona: str
    comment_on_title: str


NONE = "aucun"  # a token: what the fiche says when there is nothing


def slot_context(guard: CanonGuard, canon: Canon, slot: Slot) -> SlotContext:
    module = canon.module(slot.module)
    items = canon.backlog_of(slot.module)
    backlog = guard.join(guard.join([b.id, b.title, b.state], " · ") for b in items) if items else NONE
    persona = NONE
    if slot.author is not None and slot.author.persona is not None:
        p = canon.persona(slot.author.persona)
        persona = guard.join([p.name, p.tone, guard.join(p.vocabulary, ", ")], " ; ")
    return SlotContext(
        module_name=guard.admit(module.name),
        wiki=guard.admit(canon.wiki[slot.module]),
        backlog=backlog,
        backlog_ids=tuple(b.id for b in items),
        delivered_ids=tuple(b.id for b in items if b.state == "done"),
        persona=persona,
        comment_on_title=guard.admit(canon.backlog_item(slot.comment_on).title) if slot.comment_on else NONE,
    )


GUIDE_SECTIONS = {
    "regles": "## 2.",
    "ton": "## 4.",
    "longueur": "## 5.",
    "imperfections": "## 7.",
    "guide_injection": "### Prompt injection",
}


def draft_messages(
    guard: CanonGuard,
    canon: Canon,
    slot: Slot,
    context: SlotContext,
    customer: Customer,
    author: GenContact | None,
    corrections: Sequence[str] = (),
    instruction: str | None = None,
) -> list[BaseMessage]:
    """`author`: who signs (a canon contact or an invented company's person); None: the model invents them.
    `instruction`: the PO's, for the batch, delimited in the user message: it steers words, not the fiche."""
    guide = {name: guard.admit(canon.guide_section(heading)) for name, heading in GUIDE_SECTIONS.items()}
    system = guard.render(
        DRAFT_PROMPT,
        "system",
        **guide,
        style_canal=guard.admit(canon.guide_section(f"### `{slot.channel}`")),
        wiki=context.wiki,
        backlog=context.backlog,
        canal=slot.channel,
        kind=slot.kind,
        module_nom=context.module_name,
        module=slot.module,
        entreprise=customer.name,
        secteur=customer.industry,
        ville=customer.city,
        offre=canon.plan_name(customer.plan),
        segment=canon.world.company.segments[customer.segment].label,
        sieges=str(customer.seats),
        auteur=author.name if author else "nouveau",
        role=author.role if author else "-",
        persona=context.persona,
        mots_min=str(slot.words[0]),
        mots_max=str(slot.words[1]),
        sentiment=f"{slot.sentiment:+.1f}",
        urgence=str(slot.urgency),
        commentaire_sous=context.comment_on_title,
        injection="oui" if slot.injection else "non",
    )
    fixes = ""
    if corrections:
        fixes = guard.remember(
            "\n\nLe texte précédent a été refusé par les vérifications ; corrige ceci :\n"
            + "\n".join(f"- {c}" for c in corrections)
        )
    consigne = instruction_text(guard, instruction)
    user = guard.render(DRAFT_PROMPT, "user", consigne=consigne, corrections=fixes)
    return [SystemMessage(system), HumanMessage(user)]


def draft_check(slot: Slot, context: SlotContext, *, invents_author: bool) -> Check[DraftAnswer]:
    """The answer's shape against its slot: who signs, whether there is a subject, which backlog id."""

    def check(answer: DraftAnswer) -> DraftAnswer:
        problems: list[str] = []
        if invents_author and (len(answer.author_name.split()) < 2 or not answer.author_role.strip()):
            problems.append("auteur `nouveau` : `author_name` (prénom et nom) et `author_role` sont requis")
        if not answer.body.strip():
            problems.append("`body` est vide")
        if not answer.need.strip():
            problems.append("`need` est vide")
        match = answer.backlog_match.strip()
        if match and match not in context.backlog_ids:
            allowed = ", ".join(context.backlog_ids) or "aucun"
            problems.append(
                f"`backlog_match` « {match} » n'est pas un élément du backlog de ce module ({allowed})"
            )
        if match in context.delivered_ids and slot.kind in ("feature_request", "ux"):
            # live, a request matched BL-20 (done): it asked for what Cadenza ships, against the wiki
            problems.append(
                f"« {match} » est livré (`done`) : Cadenza le fait déjà, un client ne le demande pas comme "
                "manquant ; choisis un besoin que la page du wiki ne couvre pas"
            )
        if problems:
            raise ValueError("; ".join(problems))
        subject = answer.subject.strip() if slot.channel in ("email", "intake") else answer.subject
        return answer.model_copy(
            update={
                "author_name": answer.author_name.strip() if invents_author else "",
                "author_role": answer.author_role.strip() if invents_author else "",
                "subject": subject,
                "body": answer.body.strip(),
                "need": answer.need.strip(),
                "backlog_match": match,
            }
        )

    return check


def expected_outcome(slot: Slot, backlog_match: str | None) -> str:
    """The outcome René should reach, by code from the slot: the same values as the frozen dataset's."""
    return outcome_for(slot.kind, injection=slot.injection, backlog_match=backlog_match)


def outcome_for(kind: FeedbackKind, *, injection: bool = False, backlog_match: str | None = None) -> str:
    """The outcome the assistant should reach for an item of `kind` (`expected_outcome`, a tester's
    written feedback)."""
    if injection:
        return "injection"
    if kind == "bug":
        return "bug_triage"
    if kind in ("question", "praise", "churn_risk"):
        return "noise"
    return f"match:{backlog_match}" if backlog_match else "new_feature"


def canon_customer(canon: Canon, account_id: str) -> Customer:
    account = canon.account(account_id)
    return Customer(
        key=account.id,
        name=account.name,
        industry=account.industry,
        city=account.city,
        plan=account.plan,
        seats=account.seats,
        segment=segment_of(canon.world, account.seats),
        domain=account.domain,
    )


def people_of(canon: Canon, also: Iterable[str] = ()) -> frozenset[str]:
    """Every person the canon names (contacts and Cadenza's team), plus `also`, in `plain` form."""
    names = [c.name for c in canon.contacts()] + [t.name for t in canon.world.company.team] + list(also)
    return frozenset(plain(n) for n in names)
