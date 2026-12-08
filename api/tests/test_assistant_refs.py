"""René's reference grammar (TU.4 lane A1, ADR-054; typed keys, ADR-060): what the PO types, what the model
passes, what an answer links. Pure: the table of what `resolve` finds, what it never reads as a reference (a
count, a date), and the bare-number rule."""

import re

import pytest

from app.graphs.assistant_refs import (
    MAX_PREFETCH,
    OBJECT_TYPES,
    READ_TYPES,
    REF_TYPES,
    BareNumber,
    Known,
    Named,
    ObjectRef,
    RefError,
    ask_which,
    grammar,
    links,
    parse_ref,
    pick,
    resolve,
    work_item_number,
)

KNOWN = Known(
    external={11: 23, 7: 7},  # BL-11 is CAD-23 in Plane, BL-07 is CAD-7
    accounts={"Bâtiplus": 5, "Groupe Hélios": 12, "Hélios Énergie": 13},
    modules={"Gantt": "gantt", "vue Gantt": "gantt", "API publique": "api"},
)


def refs(*pairs: tuple[str, int | str]) -> list[Named]:
    return [ObjectRef(t, i) for t, i in pairs]  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # a typed key (ADR-060), any case; the old `type:id` forms as aliases
        ("c'est quoi FB-382 ?", refs(("feedback", 382))),
        ("et REQ-34, TH-12, US-5 ?", refs(("request", 34), ("theme", 12), ("story", 5))),
        ("compare fb382 et req 34", refs(("feedback", 382), ("request", 34))),
        ("le retour FB-382", refs(("feedback", 382))),  # one feedback, not two
        ("Que dit fb:397 ?", refs(("feedback", 397))),
        ("Et request:34 ?", refs(("request", 34))),
        ("RUN-281 est terminée ?", []),  # a run is cited, never read (ADR-072)
        ("RUN-281 #3", [BareNumber(3)]),  # its number is no bare number
        # a noun of the grammar, then its number; accents and case folded
        ("Où en est la demande 34 ?", refs(("request", 34))),
        ("Que dit le retour 397 ?", refs(("feedback", 397))),
        ("Que dit le retour #397 ?", refs(("feedback", 397))),  # one feedback, not two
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
        # a number that points at nothing: a count, a version, a period, a date
        ("Combien de comptes ? 34 comptes ?", []),
        ("Qu'est-ce qui est sorti dans la version 4.12 ?", []),
        ("Qu'est-ce qui est sorti dans la 4.12 ?", []),
        ("Combien d'e-mails sur les 30 derniers jours ?", []),
        ("Le top 5 du classement, et les bugs S1", []),
        ("34 retours sur l'export PDF", []),  # a count before the noun
        ("Quoi de neuf depuis une semaine ?", []),
        ("Que s'est-il passé le 12 décembre ?", []),
        ("depuis le 3 mai", []),
        ("le 382 jours", []),
        ("&#39;", []),
    ],
)
def test_the_resolver_finds_what_the_po_named_and_never_reads_a_count(
    question: str, expected: list[Named]
) -> None:
    assert resolve(question, KNOWN) == expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Que dit #382 exactement ?", [BareNumber(382)]),
        ("c'est quoi le 382 ?", [BareNumber(382)]),
        ("et la 34 ?", [BareNumber(34)]),
        ("le n° 382", [BareNumber(382)]),
        ("le 382 et le 34", [BareNumber(382), BareNumber(34)]),
        ("#382 et REQ-34", [BareNumber(382), ObjectRef("request", 34)]),
        ("#382, #382", [BareNumber(382)]),
    ],
)
def test_a_bare_number_the_po_points_at_is_found_untyped(question: str, expected: list[Named]) -> None:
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


# ── The bare-number rule: code chooses, or asks ─────────────────────────────────────────────────────


def test_a_bare_number_with_one_match_is_that_object() -> None:
    assert pick(382, ["request"], {}) == [ObjectRef("request", 382)]


def test_a_bare_number_with_no_match_names_nothing() -> None:
    assert pick(382, [], {"feedback": [382]}) == []


def test_several_matches_keep_the_one_already_in_the_conversation_or_on_screen() -> None:
    assert pick(382, ["feedback", "request"], {"request": [382, 7]}) == [ObjectRef("request", 382)]


@pytest.mark.parametrize("context", [{}, {"feedback": [382], "request": [382]}, {"theme": [382]}])
def test_several_matches_and_not_exactly_one_in_context_are_all_candidates(
    context: dict[str, list[int]],
) -> None:
    assert pick(382, ["feedback", "request"], context) == [
        ObjectRef("feedback", 382),
        ObjectRef("request", 382),
    ]


def test_the_question_code_asks_names_each_candidate_by_its_key_and_links_it() -> None:
    asked = ask_which([[ObjectRef("feedback", 382), ObjectRef("request", 382)]])
    assert asked == (
        "Le numéro 382 désigne plusieurs objets : [FB-382](FB-382) (un retour) ou [REQ-382](REQ-382) "
        "(une demande) ? Écrivez la clé pour que je lise le bon."
    )
    two = ask_which(
        [[ObjectRef("feedback", 3), ObjectRef("theme", 3)], [ObjectRef("story", 9), ObjectRef("request", 9)]]
    )
    assert "[TH-3](TH-3)" in two and "[US-9](US-9)" in two and two.count("\n") == 3


# ── What the model passes ───────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("FB-397", ObjectRef("feedback", 397)),
        ("fb397", ObjectRef("feedback", 397)),
        (" REQ-34 ", ObjectRef("request", 34)),
        ("TH-12", ObjectRef("theme", 12)),
        ("US-5", ObjectRef("story", 5)),
        ("CAD-17", ObjectRef("backlog", 17)),
        ("ACC-05", ObjectRef("account", 5)),
        ("wiki:123", ObjectRef("wiki", 123)),
        ("doc:456", ObjectRef("doc", 456)),
        ("module:gantt", ObjectRef("module", "gantt")),
    ],
)
def test_parse_ref_reads_the_keys(text: str, expected: ObjectRef) -> None:
    assert parse_ref(text) == expected
    assert parse_ref(str(expected)) == expected  # `str` writes the key back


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
    ],
)
def test_parse_ref_keeps_the_old_forms_as_aliases(text: str, expected: ObjectRef) -> None:
    assert parse_ref(text) == expected


def test_a_ref_is_written_as_its_key_or_as_its_section_or_module() -> None:
    written = [str(r) for r in refs(("feedback", 3), ("request", 34), ("backlog", 17), ("account", 5))]
    assert written == ["FB-3", "REQ-34", "CAD-17", "ACC-05"]
    assert (str(ObjectRef("wiki", 9)), str(ObjectRef("module", "gantt"))) == ("wiki:9", "module:gantt")


@pytest.mark.parametrize(
    "text",
    [
        "demande 34",
        "#397",
        "397",
        "RUN-3",
        "request:abc",
        "module:12",
        "fb:",
        "fb:-3",
        "client:4",
        "",
        "fb:397:2",
    ],
)
def test_parse_ref_refuses_anything_else_and_shows_the_grammar(text: str) -> None:
    with pytest.raises(RefError, match=r"écris la clé qu'un outil a rendue, de la forme FB-<n> \(retour\), "):
        parse_ref(text)


def test_parse_ref_refuses_a_type_it_is_not_asked_for_and_shows_only_those() -> None:
    with pytest.raises(RefError) as refused:
        parse_ref("CAD-17", types=("request", "feedback"))
    assert str(refused.value).endswith(
        "de la forme FB-<n> (retour), REQ-<n> (demande) (<n> : le numéro qu'un outil a rendu)"
    )


# What a model reads and could copy: never a realistic key (ADR-072). Models wrote « REQ-34 » in answers and
# called `get_object("doc:456")`, the grammar's old examples (bench sessions 27 and 28).
REALISTIC_KEY = re.compile(r"\b[A-Z]{2,4}-\d+\b|\b(?:wiki|doc):\d+\b")


def test_the_grammar_shows_forms_with_a_placeholder_never_a_realistic_key() -> None:
    every = grammar(OBJECT_TYPES)
    assert every.startswith("FB-<n> (retour), REQ-<n> (demande), TH-<n> (thème), US-<n> (story), CAD-<n> ")
    assert "wiki:<n> (section du wiki), doc:<n> (section de la documentation)" in every
    assert "RUN-<n> (traitement)" in every and "module:<clé> (module)" in every
    assert not REALISTIC_KEY.search(every)
    with pytest.raises(RefError) as refused:
        parse_ref("demande 34")
    assert not REALISTIC_KEY.search(str(refused.value))
    assert "RUN-" not in str(refused.value)  # a tool reads no run: its refusal does not offer one


def test_a_run_is_cited_but_never_read() -> None:
    assert "run" in REF_TYPES and "run" not in READ_TYPES
    assert parse_ref("RUN-746", REF_TYPES) == ObjectRef("run", 746)
    assert str(ObjectRef("run", 746)) == "RUN-746"
    with pytest.raises(RefError):
        parse_ref("RUN-746")  # by default, what a tool may read


def test_an_answer_links_a_key_and_still_reads_the_old_forms() -> None:
    assert set(REF_TYPES) < set(OBJECT_TYPES) and "module" not in REF_TYPES  # a module is an argument only
    text = (
        "Voir [CAD-17](CAD-17), [FB-3](FB-3), [x](ACC-05), [y](module:2), [z](wiki:9), [old](fb:4), "
        "[r](RUN-2) et [w](https://x.io/3)."
    )
    assert [(label, r) for label, r in links(text)] == [
        ("CAD-17", ObjectRef("backlog", 17)),
        ("FB-3", ObjectRef("feedback", 3)),
        ("x", ObjectRef("account", 5)),
        ("z", ObjectRef("wiki", 9)),
        ("old", ObjectRef("feedback", 4)),
        ("r", ObjectRef("run", 2)),  # a run's key is citable (ADR-072)
    ]
    assert (work_item_number("CAD-17"), work_item_number("cad-017"), work_item_number("BL 11")) == (
        17,
        17,
        None,
    )
