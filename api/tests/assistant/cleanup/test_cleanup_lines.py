"""What code says of the guided cleanup (LT 5c, conversation map §4.1): every line, in René's words, from
code's facts. Pure: no session, no model."""

from typing import Any

import pytest

from app.assistant.cleanup.drive import Driven
from app.assistant.cleanup.lines import (
    CRASHED,
    decided_line,
    done_line,
    entry_line,
    said,
    step_text,
    told_of,
    why_line,
)
from app.cleanup.candidates import Candidate
from app.cleanup.session import CleanupView, LastView
from app.runtime.guided.queue import Progress


def c(kind: str, subject: int, **facts: Any) -> Candidate:
    return Candidate.model_validate({"kind": kind, "subject": subject, **facts})


@pytest.mark.parametrize(
    ("candidate", "line"),
    [
        (
            c("duplicate", 35, into=34, similarity=0.953),
            "REQ-35 et REQ-34 disent la même chose (proches à 95 %) : je propose de fusionner REQ-35 dans "
            "REQ-34.",
        ),
        (
            c("thin_request", 36),
            "REQ-36 ne porte qu'un seul besoin : je propose de la retirer des demandes. Son besoin : « Sans "
            "suite »"
            " ou « Plus tard » ?",
        ),
        (
            c("thin_theme", 14, requests=0),
            "TH-14 ne contient plus aucune demande : je propose de le supprimer.",
        ),
        (
            c("thin_theme", 13, into=12, requests=1),
            "TH-13 ne contient qu'une demande : je propose de le fusionner dans TH-12, le thème le plus "
            "proche.",
        ),
        (
            c("homeless_need", 5),
            "Le besoin BES-5 n'est rangé dans aucune demande, et aucune ne lui ressemble : je propose d'en "
            "faire "
            "une nouvelle demande.",
        ),
        (
            c("waiting_need", 6, aside="later", waited_days=40),
            "Le besoin BES-6 est gardé pour plus tard depuis 40 jours : je propose d'en faire une nouvelle "
            "demande, ou vous le laissez de côté.",
        ),
    ],
)
def test_each_card_says_why_with_its_keys_and_codes_figures(candidate: Candidate, line: str) -> None:
    assert why_line(candidate) == line


@pytest.mark.parametrize(
    ("candidate", "outcome", "line"),
    [
        (c("duplicate", 35, into=34), "applied", "C'est fait : REQ-35 a rejoint REQ-34."),
        (c("thin_request", 36), "later", "C'est fait : REQ-36 est retirée, son besoin gardé pour plus tard."),
        (c("thin_request", 36), "excluded", "C'est fait : REQ-36 est retirée, son besoin classé sans suite."),
        (c("thin_theme", 14, requests=0), "applied", "C'est fait : TH-14 est supprimé."),
        (c("thin_theme", 13, into=12, requests=1), "applied", "C'est fait : TH-13 a rejoint TH-12."),
        (c("homeless_need", 5), "applied", "C'est fait : le besoin BES-5 a sa nouvelle demande."),
        (
            c("homeless_need", 5),
            "edited",
            "C'est fait : le besoin BES-5 a sa nouvelle demande, avec votre titre.",
        ),
        (c("waiting_need", 6), "later", "C'est noté : le besoin BES-6 est gardé pour plus tard."),
        (c("waiting_need", 6), "excluded", "C'est noté : le besoin BES-6 est classé sans suite."),
        (
            c("duplicate", 35, into=34),
            "rejected",
            "Entendu, je laisse tout en l'état : rien n'a changé. Je ne vous le reproposerai pas.",
        ),
        (c("duplicate", 35, into=34), "skipped", "Point passé : il reviendra au prochain ménage."),
        (
            c("duplicate", 35, into=34),
            "stale",
            "Cette carte était périmée (le backlog a changé entre-temps) : rien n'a été appliqué.",
        ),
        (c("duplicate", 35, into=34), "done", "Déjà fait par vous : rien de plus à appliquer."),
    ],
)
def test_each_answer_says_what_it_did(candidate: Candidate, outcome: Any, line: str) -> None:
    assert decided_line(candidate, outcome) == line


def test_the_entry_counts_each_kind_found_in_the_fixed_order() -> None:
    found = {"duplicate": 2, "thin_request": 1, "thin_theme": 0, "homeless_need": 1, "waiting_need": 0}
    assert entry_line(found) == (
        "Je fais le ménage dans le backlog : 4 points à revoir (2 doublons, 1 demande à un seul besoin, 1 "
        "besoin "
        "sans demande). Je vous les propose un par un : vous décidez de chacun."
    )


def test_the_end_says_the_tally_and_the_points_passed_over() -> None:
    assert (
        done_line({"applied": 2, "rejected": 1}, 0)
        == "Le ménage est fait. Vos décisions : 2 appliqués, 1 ignoré."
    )
    assert done_line({"later": 1}, 1) == (
        "Le ménage est fait. Vos décisions : 1 gardé pour plus tard. 1 point n'était plus d'actualité : je "
        "l'ai "
        "passé."
    )
    assert done_line({}, 2) == "Le ménage est fait. 2 points n'étaient plus d'actualité : je les ai passés."


def view(status: Any, **facts: Any) -> CleanupView:
    return CleanupView(status=status, **facts)


def test_a_stop_resume_and_crash_each_have_their_line() -> None:
    card = c("duplicate", 35, into=34, similarity=0.95)
    waiting = view("waiting", progress=Progress(total=5, taken=2, left=3), candidate=card, proposal_id=9)
    paused = view("paused", progress=Progress(total=5, taken=2, left=3), candidate=card, proposal_id=9)

    stopped = Driven(move="stop", before=waiting, view=paused)
    assert step_text(stopped) == "Je m'arrête là : il reste 4 points. « Reprendre » revient où vous en étiez."
    resumed = Driven(move="resume", before=paused, view=waiting)
    assert [t.line for t in told_of(resumed)] == ["resumed", "card"]
    assert step_text(resumed).startswith("Je reprends le ménage : point 2 sur 5.\n\nPoint 2 sur 5 · REQ-35")
    crashed = Driven(move="open", before=view("idle"), view=view("crashed"))
    assert step_text(crashed) == CRASHED


def test_a_decision_tells_what_it_did_before_the_next_card() -> None:
    before = view("waiting", progress=Progress(total=2, taken=1, left=1), candidate=c("thin_request", 36))
    after = view(
        "waiting",
        progress=Progress(total=2, taken=2, left=0),
        candidate=c("homeless_need", 5),
        proposal_id=11,
        last=LastView(proposal_id=10, outcome="excluded", candidate=c("thin_request", 36)),
    )
    told = told_of(Driven(move="excluded", before=before, view=after))
    assert [t.line for t in told] == ["decided", "card"]
    assert said(told[0]) == "C'est fait : REQ-36 est retirée, son besoin classé sans suite."
