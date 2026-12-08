"""Typed keys (René v2 P0, ADR-060): one name per object for the PO, the model and the links. Pure."""

import pytest

from app.domain.keys import KEY_TYPES, PLANE_PROJECT, Key, find_keys, format_key, linked_names, parse_key


@pytest.mark.parametrize(
    ("key", "text"),
    [
        (Key("feedback", 382), "FB-382"),
        (Key("request", 34), "REQ-34"),
        (Key("theme", 12), "TH-12"),
        (Key("story", 5), "US-5"),
        (Key("backlog", 17), "CAD-17"),
        (Key("account", 5), "ACC-05"),  # two digits at least, as the account table writes it
        (Key("account", 123), "ACC-123"),
        (Key("run", 281), "RUN-281"),
    ],
)
def test_a_key_is_written_once_and_read_back(key: Key, text: str) -> None:
    assert format_key(key.type, key.id) == text
    assert str(key) == text
    assert parse_key(text) == key


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("fb-382", Key("feedback", 382)),  # any case
        ("Req 34", Key("request", 34)),  # a space
        ("th12", Key("theme", 12)),  # nothing between
        (" US-5 ", Key("story", 5)),
        ("cad-017", Key("backlog", 17)),
        ("ACC-5", Key("account", 5)),
        ("RUN-0281", Key("run", 281)),
    ],
)
def test_parse_key_reads_what_a_po_types(text: str, key: Key) -> None:
    assert parse_key(text) == key


@pytest.mark.parametrize(
    "text",
    [
        "382",
        "#382",
        "FB",
        "FB-",
        "FB-x",
        "FB--3",
        "fb:382",
        "request:34",
        "XX-3",
        "FB-3 et REQ-4",
        "BL-11",
        "",
    ],
)
def test_parse_key_reads_one_whole_key_and_nothing_else(text: str) -> None:
    assert parse_key(text) is None


def test_the_backlog_prefix_is_the_plane_project_identifier() -> None:
    assert PLANE_PROJECT == "CAD"
    assert format_key("backlog", 7, project="OPS") == "OPS-7"
    assert parse_key("OPS-7", project="OPS") == Key("backlog", 7)
    assert parse_key("CAD-7", project="OPS") is None


def test_find_keys_finds_every_key_in_a_text_in_order() -> None:
    text = "Compare FB-382, req 34 et CAD-17 ; pas 382 ni fb:9 ni affb-3."
    assert [(text[s:e], k) for s, e, k in find_keys(text)] == [
        ("FB-382", Key("feedback", 382)),
        ("req 34", Key("request", 34)),
        ("CAD-17", Key("backlog", 17)),
    ]


def test_every_type_has_a_distinct_prefix() -> None:
    prefixes = {format_key(t, 1).split("-")[0] for t in KEY_TYPES}
    assert len(prefixes) == len(KEY_TYPES)


# « Name(KEY) » with no link brackets (lane E3a, ADR-075; bench s32 to s38: half a chip). Invented names.
LABELS = {Key("account", 7): "Brindelle Studio", Key("request", 3): "Export iCal"}


@pytest.mark.parametrize(
    ("text", "linked"),
    [
        ("Le plus actif : Brindelle Studio(ACC-07).", "Le plus actif : [Brindelle Studio](ACC-07)."),
        (
            "brindelle studio(acc 07) et Export iCal(REQ-3)",
            "[brindelle studio](ACC-07) et [Export iCal](REQ-3)",
        ),
        ("[Brindelle Studio](ACC-07)", "[Brindelle Studio](ACC-07)"),  # already a link
        ("Brindelle Studio (ACC-07)", "Brindelle Studio (ACC-07)"),  # a name, then its key: prose
        ("Studio(ACC-07)", "Studio(ACC-07)"),  # not the object's name: left as written
        ("XBrindelle Studio(ACC-07)", "XBrindelle Studio(ACC-07)"),  # the end of a longer word
        ("Autre(ACC-99)", "Autre(ACC-99)"),  # no label known for the key
    ],
)
def test_a_name_glued_to_its_key_in_brackets_becomes_its_link(text: str, linked: str) -> None:
    assert linked_names(text, LABELS) == linked
