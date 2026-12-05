"""René's reference grammar (TU.4 lane A1, ADR-054): what the PO types, what the model passes, what an answer
links. Pure: the table of what `resolve` finds, and what it must never find (a bare number)."""

import pytest

from app.graphs.assistant_refs import (
    LINK,
    MAX_PREFETCH,
    OBJECT_TYPES,
    REF_TYPES,
    Known,
    ObjectRef,
    RefError,
    parse_ref,
    resolve,
    work_item_number,
)

KNOWN = Known(
    external={11: 23, 7: 7},  # BL-11 is CAD-23 in Plane, BL-07 is CAD-7
    accounts={"Bâtiplus": 5, "Groupe Hélios": 12, "Hélios Énergie": 13},
    modules={"Gantt": "gantt", "vue Gantt": "gantt", "API publique": "api"},
)


def refs(*pairs: tuple[str, int | str]) -> list[ObjectRef]:
    return [ObjectRef(t, i) for t, i in pairs]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # a noun of the grammar, then its number; accents and case folded
        ("Où en est la demande 34 ?", refs(("request", 34))),
        ("Que dit le retour 397 ?", refs(("feedback", 397))),
        ("Que dit le retour #397 ?", refs(("feedback", 397))),  # one feedback, not two
        ("Que dit #397 exactement ?", refs(("feedback", 397))),
        ("Le thème 12 monte-t-il ?", refs(("theme", 12))),
        ("Le THEME 12 monte-t-il ?", refs(("theme", 12))),
        ("le theme n° 12", refs(("theme", 12))),
        ("La story 5 est-elle partie dans Plane ?", refs(("story", 5))),
        ("la user story numéro 5", refs(("story", 5))),
        ("Rédige la story de la demande 12", refs(("request", 12))),  # « story de » names no story
        ("request 8 and feedback 9", refs(("request", 8), ("feedback", 9))),  # the English switch
        # the backlog: CAD-n directly, BL-n only through Plane's external id, known by code
        ("Que contient CAD-17 dans le backlog ?", refs(("backlog", 17))),
        ("et cad 17 ?", refs(("backlog", 17))),
        ("Est-ce que BL-11 est en cours ?", refs(("backlog", 23))),
        ("Est-ce que BL-07 est en cours ?", refs(("backlog", 7))),
        ("Et BL-99 ?", []),  # an external id code does not know: nothing guessed
        # accounts: ACC-nn, or a name when it is the only one named
        ("Parle-moi du compte ACC-05.", refs(("account", 5))),
        ("Combien de retours de batiplus ?", refs(("account", 5))),
        ("Combien de retours de Groupe Hélios ?", refs(("account", 12))),
        ("Hélios Énergie ou Groupe Hélios ?", []),  # two accounts named: ambiguous, code does not choose
        ("Le module vue Gantt exporte-t-il ?", refs(("module", "gantt"))),
        # several, in the order written, each once, at most three
        ("Compare la demande 3 et la demande 7", refs(("request", 3), ("request", 7))),
        ("demande 3, demande 3 et retour 9", refs(("request", 3), ("feedback", 9))),
        (
            "retour 1, retour 2, retour 3, retour 4",
            refs(("feedback", 1), ("feedback", 2), ("feedback", 3)),
        ),
        # never a bare number
        ("Combien de comptes ? 34 comptes ?", []),
        ("Qu'est-ce qui est sorti dans la version 4.12 ?", []),
        ("Qu'est-ce qui est sorti dans la 4.12 ?", []),
        ("Combien d'e-mails sur les 30 derniers jours ?", []),
        ("Le top 5 du classement, et les bugs S1", []),
        ("34 retours sur l'export PDF", []),  # a count before the noun
        ("Quoi de neuf depuis une semaine ?", []),
        ("&#39;", []),
    ],
)
def test_the_resolver_finds_what_the_po_named_and_never_guesses_a_bare_number(
    question: str, expected: list[ObjectRef]
) -> None:
    assert resolve(question, KNOWN) == expected


def test_the_resolver_keeps_only_the_types_code_can_fetch_and_caps_after_filtering() -> None:
    fetchable = ("request", "theme", "feedback", "story")
    question = "CAD-17, demande 4, ACC-05, thème 2, retour 9, story 1"
    assert resolve(question, KNOWN, types=fetchable) == refs(("request", 4), ("theme", 2), ("feedback", 9))
    assert len(resolve(question, KNOWN)) == MAX_PREFETCH


@pytest.mark.parametrize(
    ("question", "joins"),
    [
        ("Pourquoi ce rang ?", True),
        ("Explique-moi ce score", True),
        ("Rédige la story de cette demande", True),
        ("Et celle-ci ?", True),
        ("Que pensent les clients de l'élément sélectionné ?", True),
        ("Y a-t-il des bugs bloquants ?", False),  # a question of its own: the selection is not read
        ("Quels sont nos KR ce semestre ?", False),  # « ce » is not a pointer by itself
        ("Qu'est-ce qui monte ?", False),
    ],
)
def test_the_selection_joins_only_when_the_po_points_at_it(question: str, joins: bool) -> None:
    selected = ObjectRef("request", 12)
    assert resolve(question, selection=selected) == ([selected] if joins else [])


def test_the_selection_comes_after_what_the_message_names_and_is_not_repeated() -> None:
    selected = ObjectRef("request", 12)
    assert resolve("Compare ce rang avec la demande 3", selection=selected) == refs(
        ("request", 3), ("request", 12)
    )
    assert resolve("cette demande, la demande 12", selection=selected) == refs(("request", 12))
    assert resolve("ce rang", selection=selected, types=("theme",)) == []


# ── What the model passes ───────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("fb:397", ObjectRef("feedback", 397)),
        ("feedback:397", ObjectRef("feedback", 397)),  # the type's name is the scheme's synonym
        (" Request:34 ", ObjectRef("request", 34)),
        ("request : 34", ObjectRef("request", 34)),
        ("theme:12", ObjectRef("theme", 12)),
        ("story:5", ObjectRef("story", 5)),
        ("backlog:17", ObjectRef("backlog", 17)),
        ("account:5", ObjectRef("account", 5)),
        ("wiki:123", ObjectRef("wiki", 123)),
        ("doc:456", ObjectRef("doc", 456)),
        ("module:gantt", ObjectRef("module", "gantt")),
    ],
)
def test_parse_ref_reads_the_grammar(text: str, expected: ObjectRef) -> None:
    assert parse_ref(text) == expected
    assert parse_ref(str(expected)) == expected  # `str` writes the canonical form back


@pytest.mark.parametrize(
    "text",
    ["demande 34", "#397", "CAD-17", "request:abc", "module:12", "fb:", "fb:-3", "client:4", "", "fb:397:2"],
)
def test_parse_ref_refuses_anything_else_and_shows_the_grammar(text: str) -> None:
    with pytest.raises(
        RefError, match="écris type:id, par exemple fb:397 \\(retour\\), request:34 \\(demande\\)"
    ):
        parse_ref(text)


def test_parse_ref_refuses_a_type_it_is_not_asked_for_and_shows_only_those() -> None:
    with pytest.raises(RefError) as refused:
        parse_ref("backlog:17", types=("request", "feedback"))
    assert str(refused.value).endswith("par exemple fb:397 (retour), request:34 (demande)")


def test_every_citable_type_has_a_link_and_cad_17_links_as_backlog_17() -> None:
    assert set(REF_TYPES) < set(OBJECT_TYPES) and "module" not in REF_TYPES  # a module is an argument only
    text = "Voir [CAD-17](backlog:17), [#3](fb:3), [x](account:5), [y](module:2) et [z](wiki:9)."
    assert [(s, int(i)) for _, s, i in LINK.findall(text)] == [
        ("backlog", 17),
        ("fb", 3),
        ("account", 5),
        ("wiki", 9),
    ]
    assert (work_item_number("CAD-17"), work_item_number("cad-017"), work_item_number("BL 11")) == (
        17,
        17,
        None,
    )
