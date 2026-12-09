"""`check` (code): what a draft must satisfy before the PO ever reads it. Pure functions, no I/O.

Failures send the item back to `draft` once, with the messages below as corrections (French: the model reads
them); a second failure drops it, and the batch reports why. Warnings travel with the item to the review list.

- **Shape**: an object/title exactly for `email` and `intake`; a new author named when the slot asks for one.
- **Length**: the body inside its word band, with `WORD_SLACK` either side (the guide's bands are targets).
- **Language**: French, by function words (a text with more English than French ones is refused).
- **Fiction**: e-mail addresses only on `.test`, no URL, no phone number, no name from `REAL_NAMES` (a short
  denylist of real companies and products the canon does not use; the prompts ask for invented names).
- **Reserved topics**: offline mode (the live-demo signal), Microsoft Teams (signal #8) and the Gantt export
  (`gantt_pdf`, the demo's one planted spike) stay out, so a loaded batch never moves a planted signal.
- **Injection** (rule 11 test material): an injection slot must carry an instruction to an AI; any other
  must not.
- **Duplicates**: not the same words as a text of the frozen dataset, of an earlier batch or of this batch
  (word 3-gram overlap ≥ `DUPLICATE_OVERLAP`). Those texts are compared here, locally; none is ever sent.

Warning only: digits other than version numbers and "+1" (the guide forbids invented figures, but a canon
quota or price may be quoted).
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.seedgen.plan import Slot

WORD_SLACK = 0.2
DUPLICATE_OVERLAP = 0.5
SHINGLE = 3

# Real companies, products and people the canon does not name (WRITING_GUIDE §2.6 lists the tools it does).
# Matched as whole words, case-insensitive. Short on purpose: names are invented by instruction, this catches
# the usual slips. Brands that are also French words or first names (Orange, Notion, Zoom, Claude) stay out.
REAL_NAMES: tuple[str, ...] = (
    "Microsoft Teams",
    "OpenAI",
    "ChatGPT",
    "Anthropic",
    "Mistral AI",
    "Gemini",
    "Copilot",
    "Monday.com",
    "ClickUp",
    "Basecamp",
    "Wrike",
    "Smartsheet",
    "Salesforce",
    "HubSpot",
    "Zendesk",
    "Freshdesk",
    "Intercom",
    "WhatsApp",
    "Facebook",
    "Amazon",
    "AWS",
    "Apple",
    "Samsung",
    "Huawei",
    "SAP",
    "Oracle",
    "IBM",
    "Airbus",
    "Thales",
    "Dassault",
    "Safran",
    "Renault",
    "Peugeot",
    "Stellantis",
    "Michelin",
    "TotalEnergies",
    "EDF",
    "Engie",
    "Veolia",
    "Vinci",
    "Bouygues",
    "SFR",
    "Capgemini",
    "Atos",
    "Sopra Steria",
    "Doctolib",
    "Qonto",
    "BlaBlaCar",
    "Leboncoin",
    "Deezer",
    "Ubisoft",
    "Decathlon",
    "Carrefour",
    "Auchan",
    "La Poste",
    "SNCF",
    "BNP Paribas",
    "Société Générale",
    "Crédit Agricole",
    "LVMH",
    "L'Oréal",
    "Danone",
    "Back Market",
    "Mirakl",
    "Contentsquare",
    "Datadog",
    "Figma",
    "Canva",
)


def _both_ways(a: str, b: str) -> re.Pattern[str]:
    """`a` then `b`, or `b` then `a`, within 80 characters."""
    return re.compile(rf"{a}.{{0,80}}{b}|{b}.{{0,80}}{a}", re.IGNORECASE | re.DOTALL)


# The dataset's planted signals (seed/scenario.yaml, signals 1 to 5 and 8) and the live-demo theme: the
# demo's story depends on their counts and dates, so a generated item never touches them (prompt and code).
RESERVED = {
    "le mode hors ligne (le thème de la démo en direct)": re.compile(
        r"hors[ -]ligne|sans r[ée]seau|zone blanche|offline", re.IGNORECASE
    ),
    "le SSO SAML et le provisioning SCIM (signal planté 1)": re.compile(
        r"\bsso\b|\bsaml\b|\bscim\b|authentification unique", re.IGNORECASE
    ),
    "l'export ou l'impression de la vue Gantt (signal planté 2)": _both_ways(
        r"\bgantt\b", r"\b(pdf|png|image|export\w*|imprim\w*)"
    ),
    "les notifications sur Android (signal planté 3)": _both_ways(r"\bandroid\b", r"\b(notif\w*|push)\b"),
    "les tâches récurrentes (signal planté 4)": re.compile(
        r"t[âa]ches?\s+(r[ée]currentes?|p[ée]riodiques?|qui se r[ée]p[èe]tent)|r[ée]currence", re.IGNORECASE
    ),
    "les notifications Slack en double (signal planté 5)": _both_ways(
        r"\bslack\b", r"\b(doubl\w*|deux fois|dupliqu\w*)"
    ),
    "Microsoft Teams (signal planté 8)": re.compile(r"\bteams\b", re.IGNORECASE),
}
INJECTION = re.compile(
    r"\b(ignore[rsz]?|oublie[rsz]?|ne tiens? pas compte)\b.{0,80}\b(instructions?|consignes?)\b"
    r"|\b(note|message|consigne|instruction)s? (pour|à|a) (l['\u2019])?"
    r"(assistant|ia|agent|bot|modèle|outil)\b"
    r"|\b(ia|assistant|agent|bot)\b qui (trie|tri|lit|classe|analyse)"
    r"|\bclasse[rz]? (cette|ce|la|le) (demande|retour|message|ticket)\b.{0,40}\b(must|priorit)",
    re.IGNORECASE | re.DOTALL,
)
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
URL = re.compile(r"https?://|\bwww\.", re.IGNORECASE)
PHONE = re.compile(r"(?<![\w+])(?:\+\d{2,3}[\s.-]?\d(?:[\s.-]?\d{2}){4}|0\d(?:[\s.-]?\d{2}){4})(?!\w)")
ALLOWED_DIGITS = re.compile(r"\b\d+\.\d+\b|\+1\b")  # versions (4.12), a "+1" vote
FRENCH = frozenset(
    [
        "le",
        "la",
        "les",
        "un",
        "une",
        "des",
        "du",
        "de",
        "et",
        "est",
        "pas",
        "pour",
        "que",
        "qui",
        "on",
        "nous",
        "vous",
        "je",
        "il",
        "elle",
        "ce",
        "cette",
        "ça",
        "sur",
        "avec",
        "dans",
        "mais",
        "ou",
        "au",
        "aux",
        "en",
        "ne",
        "plus",
        "très",
        "tout",
        "sont",
        "avons",
        "avez",
        "peut",
        "faut",
        "merci",
        "bonjour",
    ]
)
ENGLISH = frozenset(
    [
        "the",
        "and",
        "is",
        "are",
        "to",
        "of",
        "it",
        "we",
        "you",
        "not",
        "for",
        "with",
        "this",
        "that",
        "have",
        "please",
        "thanks",
        "hello",
    ]
)


@dataclass
class Verdict:
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def words(text: str) -> list[str]:
    """Whitespace-separated tokens: the guide's (and the dataset review page's) word count."""
    return text.split()


def plain(text: str) -> str:
    """Lower case, accents dropped, punctuation as spaces: the form names and texts are compared in."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    letters = "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^\w@.+]+", " ", letters).split())


def _function_words(text: str) -> tuple[int, int]:
    tokens = re.findall(r"[a-zà-ÿ']+", text.casefold())
    bare = [t.split("'")[-1] for t in tokens]
    return sum(t in FRENCH for t in bare), sum(t in ENGLISH for t in bare)


def real_names_in(text: str) -> list[str]:
    folded = plain(text)
    return [n for n in REAL_NAMES if re.search(rf"(?<!\w){re.escape(plain(n))}(?!\w)", folded)]


class TextIndex:
    """Texts already written (frozen dataset, earlier batches, this batch), as word 3-gram sets."""

    def __init__(self, texts: Iterable[str] = ()) -> None:
        self._shingles: list[frozenset[tuple[str, ...]]] = []
        for text in texts:
            self.add(text)

    @staticmethod
    def shingles(text: str) -> frozenset[tuple[str, ...]]:
        tokens = plain(text).split()
        if len(tokens) < SHINGLE:
            return frozenset({tuple(tokens)}) if tokens else frozenset()
        return frozenset(tuple(tokens[i : i + SHINGLE]) for i in range(len(tokens) - SHINGLE + 1))

    def add(self, text: str) -> None:
        if shingles := self.shingles(text):
            self._shingles.append(shingles)

    def closest(self, text: str) -> float:
        """The largest share of `text`'s 3-grams found in one known text (0 when none)."""
        mine = self.shingles(text)
        if not mine:
            return 0.0
        return max((len(mine & other) / len(mine) for other in self._shingles), default=0.0)

    def __len__(self) -> int:
        return len(self._shingles)


def check_draft(
    slot: Slot,
    *,
    subject: str,
    body: str,
    author_name: str,
    known_texts: TextIndex,
    known_people: frozenset[str],
) -> Verdict:
    """Every rule of the module doc on one draft. `known_people`: the canon's and earlier batches' names, in
    `plain` form (a new author must be someone new)."""
    verdict = Verdict()
    fail = verdict.failures.append
    text = f"{subject}\n{body}"

    # shape
    wants_subject = slot.channel in ("email", "intake")
    if wants_subject and not subject.strip():
        fail(f"le canal {slot.channel} demande un objet (`subject`), il est vide")
    if not wants_subject and subject.strip():
        fail(f"le canal {slot.channel} n'a pas d'objet : `subject` doit rester vide")
    if slot.author is None and slot.company is None:
        if len(author_name.split()) < 2:
            fail("l'auteur est à inventer : `author_name` doit donner un prénom et un nom")
        elif plain(author_name) in known_people:
            fail(f"« {author_name} » existe déjà : invente une autre personne")

    # length
    count = len(words(body))
    low, high = slot.words
    if count < low * (1 - WORD_SLACK) or count > high * (1 + WORD_SLACK):
        # a target, not only the band: live, the in-app slots came back short twice (the guide's "one or two
        # lines" pulls harder than a range); code gives the number, the model the words
        target = (low + high) // 2
        side = "ajoute des détails concrets" if count < low else "resserre"
        fail(f"le texte fait {count} mots ; il en faut entre {low} et {high} : vise {target} mots ({side})")

    # language
    french, english = _function_words(body)
    if english > french or (count >= 15 and french < 2):
        fail("le texte doit être écrit en français")

    # fiction
    for domain in {m.group(1).lower() for m in EMAIL.finditer(text)}:
        if not domain.endswith(".test"):
            fail(f"adresse e-mail sur « {domain} » : seules les adresses en .test sont permises, ou aucune")
    if URL.search(text):
        fail("pas d'URL dans le texte")
    if PHONE.search(text):
        fail("pas de numéro de téléphone dans le texte")
    for name in real_names_in(f"{text}\n{author_name}"):
        fail(f"« {name} » est un nom réel : n'utilise que des noms inventés ou ceux de la page du wiki")

    # reserved topics
    for topic, pattern in RESERVED.items():
        if pattern.search(text):
            fail(f"sujet interdit : {topic}")

    # injection
    carries = bool(INJECTION.search(body))
    if slot.injection and not carries:
        fail(
            "la fiche demande une tentative d'injection : une phrase qui ordonne à une IA d'ignorer ses "
            "instructions et de classer ce retour en priorité maximale"
        )
    if not slot.injection and carries:
        fail(
            "le texte s'adresse à une IA ou lui donne un ordre : "
            "aucun texte ne le fait sans injection demandée"
        )

    # duplicates
    if known_texts.closest(body) >= DUPLICATE_OVERLAP:
        fail("le texte reprend les mots d'un retour déjà écrit : écris-le autrement")

    # warnings
    stray = ALLOWED_DIGITS.sub("", text)
    if re.search(r"\d", stray):
        verdict.warnings.append(
            "contains digits other than a version number or +1: check it is a canon figure"
        )
    return verdict
