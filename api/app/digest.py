"""The weekly digest e-mail (T8.3): Home's « Depuis votre dernière visite » (`domain/news.py`) as a mail to
the PO, in French, plain text and HTML. Rendered by code from the same `News`, so the mail never disagrees
with Home. No model writes it (no summary, no schedule: plan cuts).

What it may carry: counts, titles and links only.
- Titles (theme labels, request titles) are generated from customer text: every one is HTML-escaped, and
  so is every other value put in the HTML, the account names and the links included.
- Flagged feedback (instructions to an AI, signal #7) appears as a count, never as text. `News` carries no
  feedback text at all, so nothing here can quote one.
- No author, no e-mail address of a customer.

Where it goes: a fictional address on the reserved `.test` domain (RFC 2606), never the support inbox. Ingest
reads `to:<support inbox>` only (`connectors/mailpit.support_query`), so the digest is never read back as
feedback; `check_recipient` refuses any setting that would break either rule.
"""

from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from html import escape
from zoneinfo import ZoneInfo

from app.core import brand
from app.domain.news import BugNews, News, NewTheme
from app.domain.vocabulary import Channel

CHANNEL_NAMES: dict[Channel, str] = {
    "email": "E-mail",
    "intake": "Ticket Plane",
    "comment": "Commentaire Plane",
    "inapp": "In-app",
}
MONTHS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
FONT = "'IBM Plex Sans', -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
SIGNATURE = (
    f"Écrit par le code de {brand.NAME} à partir des données (aucun modèle), sans le texte des retours."
)


@dataclass(frozen=True)
class Links:
    """The product's pages, as a browser opens them (public URLs, not the docker-internal ones). TU.7: the
    themes are on Analyse, the ranking and the bugs' triage on Priorisation, Demandes lists every request."""

    home: str
    analyse: str
    demandes: str
    priorisation: str
    bugs: str
    stories: str

    @classmethod
    def under(cls, base: str) -> "Links":
        root = base.rstrip("/")
        return cls(
            home=f"{root}/",
            analyse=f"{root}/analyse",
            demandes=f"{root}/demandes",
            priorisation=f"{root}/priorisation",
            bugs=f"{root}/priorisation?tab=bugs",
            stories=f"{root}/stories",
        )

    def pages(self) -> list[tuple[str, str]]:
        """The footer's links, in the nav's order (the PO's words)."""
        return [
            ("Analyse", self.analyse),
            ("Demandes", self.demandes),
            ("Priorisation", self.priorisation),
            ("Bugs S1 et S2", self.bugs),
            ("User stories", self.stories),
        ]


@dataclass(frozen=True)
class Digest:
    subject: str
    text: str
    html: str


def check_recipient(to: str, support_inbox: str) -> None:
    """A fictional `.test` address that is not the support inbox; else ValueError."""
    address = to.strip().lower()
    if "@" not in address or not address.rsplit("@", 1)[1].endswith(".test"):
        raise ValueError(f"the digest goes to a fictional .test address only, not {to!r}")
    if support_inbox.strip().lower() in address:
        raise ValueError("the digest must never go to the support inbox: ingest would read it as feedback")


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n <= 1 else many}"


def day(at: datetime, tz: ZoneInfo) -> str:
    """27 nov. 2026, in the PO's time zone."""
    local = at.astimezone(tz)
    return f"{local.day} {MONTHS[local.month - 1]} {local.year}"


# ── The lines, once: the text and the HTML say the same thing ───────────────────────────────────────


@dataclass(frozen=True)
class _Line:
    text: str  # plain, unescaped: the text part
    strong: str = ""  # an optional title shown first, in bold in the HTML


@dataclass(frozen=True)
class _Section:
    title: str
    lines: list[_Line]
    empty: str


def _theme_line(t: NewTheme, tz: ZoneInfo) -> _Line:
    first = day(t.first_feedback_at, tz)
    return _Line(f" : {_plural(t.size, 'retour', 'retours')}, le premier le {first}", t.label)


def _bug_line(b: BugNews, tz: ZoneInfo) -> _Line:
    first = f"premier signalement le {day(b.first_report, tz)}" if b.first_report else "aucun signalement"
    since = _plural(b.new_reports, "signalement", "signalements")
    return _Line(
        f" : {_plural(b.accounts, 'compte touché', 'comptes touchés')}, {first}"
        f"{' (nouveau)' if b.new else ''}, {since} depuis votre dernière visite",
        f"[{b.severity}] {b.title}",
    )


def _sections(news: News, tz: ZoneInfo) -> list[_Section]:
    a = news.arrivals
    channels = " · ".join(f"{CHANNEL_NAMES[c]} {n}" for c, n in a.by_channel.items() if n)
    feedback = [
        _Line(
            f"{_plural(a.total, 'nouveau retour', 'nouveaux retours')}"
            f"{f' ({channels})' if channels else ''}, de {_plural(a.accounts, 'compte', 'comptes')}"
            f"{f' et {a.unattributed} sans compte identifié' if a.unattributed else ''}."
        )
    ]
    if a.top_accounts:
        tops = ", ".join(f"{t.name} ({t.feedback})" for t in a.top_accounts)
        feedback.append(_Line(f"Les plus actifs : {tops}."))
    if a.flagged:
        feedback.append(
            _Line(
                f"{_plural(a.flagged, 'retour signalé', 'retours signalés')} : "
                "instructions adressées à l'IA, écartées du score. À relire dans Thèmes."
            )
        )
    runs = news.last_runs
    analysis = (
        f"Dernière analyse (run {runs.analysis.run_id}) : {_plural(runs.themes, 'thème', 'thèmes')}, "
        f"{_plural(runs.requests, 'demande', 'demandes')}, {_plural(runs.bugs, 'bug', 'bugs')}."
        if runs.analysis
        else "Aucune analyse pour l'instant."
    )
    ranking = (
        f"Dernière priorisation (run {runs.prioritize.run_id}) : "
        f"{_plural(runs.ranked, 'demande classée', 'demandes classées')}."
        if runs.prioritize
        else "Aucune priorisation pour l'instant."
    )
    s = runs.stories
    stories = (
        f"User stories : {_plural(s['pushed'], 'envoyée', 'envoyées')} dans Plane, "
        f"{_plural(s['approved'], 'validée', 'validées')}, {s['draft']} en relecture, "
        f"{_plural(s['rejected'], 'rejetée', 'rejetées')}."
    )
    return [
        _Section("Retours clients", feedback, ""),
        _Section("Nouveaux thèmes", [_theme_line(t, tz) for t in news.new_themes], "Aucun nouveau thème."),
        _Section(
            "En hausse",
            [
                _Line(f" : {t.recent} retours ces 14 derniers jours, contre {t.previous} avant", t.label)
                for t in news.spikes
            ],
            "Aucun thème en hausse.",
        ),
        _Section("Bugs S1 et S2", [_bug_line(b, tz) for b in news.bugs], "Aucun bug S1 ou S2."),
        _Section("Où en est l'agent", [_Line(analysis), _Line(ranking), _Line(stories)], ""),
    ]


def subject(news: News, tz: ZoneInfo) -> str:
    """Counts and a date only: no generated text in a header."""
    a = news.arrivals
    return (
        f"{brand.NAME} · depuis le {day(news.since, tz)} : "
        f"{_plural(a.total, 'retour', 'retours')}, "
        f"{_plural(len(news.new_themes), 'nouveau thème', 'nouveaux thèmes')}, "
        f"{_plural(len(news.bugs), 'bug S1/S2', 'bugs S1/S2')}"
    )


def _text(news: News, sections: list[_Section], links: Links, tz: ZoneInfo) -> str:
    out = [f"Depuis votre dernière visite, du {day(news.since, tz)} au {day(news.until, tz)}", ""]
    for section in sections:
        out.append(section.title)
        if not section.lines and section.empty:
            out.append(f"- {section.empty}")
        out += [f"- {line.strong}{line.text}" for line in section.lines]
        out.append("")
    out += [f"{name} : {url}" for name, url in links.pages()]
    out += ["", SIGNATURE]
    return "\n".join(out) + "\n"


def _html(news: News, sections: list[_Section], links: Links, tz: ZoneInfo) -> str:
    e = escape  # quote=True: also safe inside attributes
    window = f"Du {e(day(news.since, tz))} au {e(day(news.until, tz))}"
    parts = [
        f'<div style="font-family:{FONT};color:#0a0a0a;max-width:640px;line-height:1.5">',
        '<h1 style="font-size:20px;margin:0 0 4px">Depuis votre dernière visite</h1>',
        f'<p style="color:#525252;margin:0 0 16px">{window}</p>',
    ]
    for section in sections:
        parts.append(
            f'<h2 style="font-size:15px;margin:16px 0 6px">{e(section.title)}</h2><ul style="margin:0">'
        )
        if not section.lines and section.empty:
            parts.append(f'<li style="color:#525252">{e(section.empty)}</li>')
        for line in section.lines:
            strong = f'<strong lang="fr">{e(line.strong)}</strong>' if line.strong else ""
            parts.append(f"<li>{strong}{e(line.text)}</li>")
        parts.append("</ul>")
    parts.append('<p style="margin:20px 0 0">')
    parts += [f'<a href="{e(url)}" style="margin-right:16px">{e(name)}</a>' for name, url in links.pages()]
    parts.append("</p>")
    parts.append(f'<p style="color:#737373;font-size:12px;margin-top:20px">{e(SIGNATURE)}</p></div>')
    return "\n".join(parts)


def render(news: News, links: Links, tz: ZoneInfo) -> Digest:
    sections = _sections(news, tz)
    return Digest(
        subject=subject(news, tz),
        text=_text(news, sections, links, tz),
        html=_html(news, sections, links, tz),
    )


def message(digest: Digest, *, sender: str, to: str, at: datetime) -> EmailMessage:
    """The MIME message, text then HTML. `Date` is the demo clock, as in the seeded mails."""
    mail = EmailMessage()
    mail["From"] = f"{brand.NAME} <{sender}>"
    mail["To"] = to
    mail["Subject"] = digest.subject
    mail["Date"] = format_datetime(at)
    mail["Message-ID"] = make_msgid("digest", domain=sender.rsplit("@", 1)[-1])
    mail.set_content(digest.text)
    mail.add_alternative(digest.html, subtype="html")
    return mail
