"""`get_items` (`app/assistant/tools/readers/items.py`, ADR-084): one object read by its key is the
fetcher's object, rows keep one shape with their relations capped, `missing` and `redirected` say
what was not read as asked, `expand` and the result's size budget, a feedback's needs and its path to
its theme, a trend's signed difference written by code."""

import asyncio
import json
from collections.abc import Collection
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.analysis.views import NeedView
from app.assistant.refs import ObjectRef, parse_ref
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers import items as items_reader
from app.assistant.tools.readers.items import GetItemsArgs
from app.assistant.tools.readers.objects import FETCHABLE, fetch_object, trend_facts
from app.assistant.tools.result import figures
from app.assistant.tools.sets.v2 import V2_TOOLS, v2_notes
from app.assistant.tools.text import defuse
from tests.assistant.support.backlog import WORLD as BACKLOG
from tests.assistant.support.backlog import BacklogData
from tests.assistant.support.canon import CanonData
from tests.assistant.support.knowledge import KnowledgeData, section_id
from tests.assistant.support.reads import run
from tests.assistant.support.world import NEED_VIEWS, FakeData, FakeDrafts, card
from tests.retrieval.support.knowledge import indexed, make_repo, searcher


# ── get_items ────────────────────────────────────────────────────────────────────────────────────────
class Readable:
    """The two reads `get_items` adds to a fetcher's world: nothing merged, no need rows (a world of its own
    for a type `SixData` does not hold: the backlog's, the canon's, the knowledge index's)."""

    async def need_rows(
        self, *, feedback_ids: Collection[int] = (), request_ids: Collection[int] = ()
    ) -> list[NeedView]:
        return []


class BacklogWorld(Readable, BacklogData):
    pass


class CanonWorld(Readable, CanonData):
    pass


class KnowledgeWorld(Readable, KnowledgeData):
    pass


def _world(kind: str, tmp_path: Path) -> tuple[str, FakeData]:
    """A key of `kind` and the fixture world that holds its object."""
    if kind == "backlog":
        return f"CAD-{BACKLOG.seq('Exporter le Gantt complet')}", BacklogWorld()
    if kind in ("account", "module"):
        return ("ACC-01" if kind == "account" else "module:gantt"), CanonWorld()
    if kind in ("wiki", "doc"):
        store = asyncio.run(indexed(make_repo(tmp_path)))
        source, slug, anchor = (
            ("wiki", "module-vue-gantt", "vue-gantt--limites-connues")
            if kind == "wiki"
            else ("docs", "product/assistant", "la-fenêtre")
        )
        section = section_id(store, source, "fr", slug, anchor)
        return f"{kind}:{section}", KnowledgeWorld(searcher(store))
    return {"request": "REQ-11", "theme": "TH-1", "feedback": "FB-102", "story": "US-7"}[kind], FakeData()


# What the six add to the fetcher's object, per type: a feedback's needs carry their request and quotes.
V2_ADDS: dict[str, set[str]] = {"feedback": {"request_ref", "citations"}}


def _holds(v2: Any, want: Any, path: str = "") -> list[str]:
    """Where the six's object differs from the fetcher's, but for what it adds (a field more in a row)."""
    if isinstance(want, dict) and isinstance(v2, dict):
        missing = [f"{path}.{k}: absent" for k in want if k not in v2]
        return missing + [d for k in want if k in v2 for d in _holds(v2[k], want[k], f"{path}.{k}")]
    if isinstance(want, list) and isinstance(v2, list) and len(v2) == len(want):
        return [
            d for i, (a, b) in enumerate(zip(v2, want, strict=True)) for d in _holds(a, b, f"{path}[{i}]")
        ]
    return [] if v2 == want else [f"{path}: {v2!r} != {want!r}"]


def _added(v2: Any, want: Any) -> set[str]:
    """The field names the six's object has that the fetcher's has not, at any depth."""
    if isinstance(want, dict) and isinstance(v2, dict):
        return {k for k in v2 if k not in want} | {n for k in want if k in v2 for n in _added(v2[k], want[k])}
    if isinstance(want, list) and isinstance(v2, list):
        return {n for a, b in zip(v2, want, strict=False) for n in _added(a, b)}
    return set()


@pytest.mark.parametrize(
    "kind", ["request", "theme", "feedback", "story", "backlog", "account", "module", "wiki", "doc"]
)
def test_one_object_read_by_its_key_is_the_fetcher_s_object(kind: str, tmp_path: Path) -> None:
    """Lane v2.2 (ADR-084): `get_items` on one key shows the object its fetcher builds (`fetch_object`, no
    second projection), in the six's words; what it adds is named (`V2_ADDS`); its citable refs are the
    fetcher's. P5's golden pass: the six's summary lost 3 of 11 object questions on both models."""
    key, data = _world(kind, tmp_path)
    tool_env = ToolEnv(data=data, drafts=FakeDrafts({12: card()}))
    fetched = asyncio.run(fetch_object(parse_ref(key, FETCHABLE), tool_env))
    v2 = asyncio.run(V2_TOOLS["get_items"].run(GetItemsArgs.model_validate({"refs": [key]}), tool_env))

    (item,) = v2.data["items"]
    expected = v2_notes(fetched.data)
    assert _holds(item, expected) == []
    assert _added(item, expected) == V2_ADDS.get(kind, set())
    assert v2.refs == fetched.refs  # what an answer may cite: the object's keys, as the fetcher gives them
    assert v2.links == fetched.links


def test_a_list_row_keeps_one_shape_with_its_relations_as_counts_and_five_keys() -> None:
    (row,) = run("list_items", {"type": "request", "limit": 1}).data["items"]

    assert set(row) == {"ref", "type", "label", "facts", "relations"}
    assert (row["ref"], row["type"], row["label"]) == ("REQ-11", "request", "Export Gantt PDF")
    assert (row["facts"]["position"], row["facts"]["prochain_sprint"]) == (1, True)
    assert all(len(r["refs"]) <= items_reader.MAX_RELATED for r in row["relations"].values())


def test_detail_is_gone_and_a_need_is_no_relation_to_expand() -> None:
    """Lane v2.2: one object is always whole, so `detail` chose nothing; an object holds its own needs."""
    schema = GetItemsArgs.model_json_schema()
    assert set(schema["properties"]) == {"refs", "expand"}
    with pytest.raises(ValidationError):
        GetItemsArgs.model_validate({"refs": ["FB-102"], "detail": "full"})
    with pytest.raises(ValidationError):
        GetItemsArgs.model_validate({"refs": ["FB-102"], "expand": ["needs"]})


def test_relations_are_capped_at_five_keys_whatever_the_view_holds() -> None:
    view = {"ref": "TH-1", "type": "theme", "size": 53, "feedback_refs": [f"FB-{i}" for i in range(1, 20)]}
    ((_, relation),) = items_reader.relations(view, ObjectRef("theme", 1), "theme").items()
    assert relation == {
        "count": 53,
        "refs": ["FB-1", "FB-2", "FB-3", "FB-4", "FB-5"],
        # lane E5: a sample says it is one (Gemma wrote three keys never shown, beside three shown of six)
        "taille": "53 retours, 5 clés montrées ; les autres clés ne sont pas montrées : n'en écris aucune",
    }


def test_a_key_with_no_object_is_missing_with_the_reason_in_v2_words() -> None:
    result = run("get_items", {"refs": ["REQ-11", "REQ-999"]})

    assert [i["ref"] for i in result.data["items"]] == ["REQ-11"]
    assert result.data["missing"] == ["REQ-999"]
    reason = result.data["notes"][1]
    assert "REQ-999 n'existe pas" in reason and "list_items(type=request, sort=rank)" in reason
    assert "get_ranking" not in json.dumps(result.data)


def test_a_merged_key_is_read_at_its_new_key_and_says_so() -> None:
    data = FakeData(merged={ObjectRef("request", 15): ObjectRef("request", 11)})
    result = run("get_items", {"refs": ["REQ-15"]}, data)

    assert result.data["redirected"] == [{"from": "REQ-15", "to": "REQ-11", "comment": "fusionnée par la PO"}]
    assert result.data["items"][0]["ref"] == "REQ-11" and "note_fusion" in result.data


def test_keys_are_checked_and_capped_before_any_read() -> None:
    with pytest.raises(ValidationError, match="REQ-<n>"):  # the grammar, for the model's one retry
        GetItemsArgs.model_validate({"refs": ["demande 11"]})
    with pytest.raises(ValidationError):
        GetItemsArgs.model_validate({"refs": [f"REQ-{i}" for i in range(1, 10)]})
    assert GetItemsArgs.model_validate({"refs": ["REQ-11", "request:11"]}).refs == ["REQ-11"]


def test_a_feedback_s_object_carries_its_needs_quotes_verdict_section_and_request() -> None:
    result = run("get_items", {"refs": ["FB-102"]})

    first, second = result.data["items"][0]["besoins"]
    assert (first["resolution"], first["request_ref"]) == ("known_limit", "REQ-11")
    assert first["citations"] == [defuse("seule la zone visible <b>sort</b>")]  # the customer's words
    assert [s["ref"] for s in first["sections"]] == ["wiki:42"]
    assert (second["citations"], second["request_ref"]) == (["il manque des pages"], None)
    assert result.refs["wiki"] == [42] and result.refs["request"] == [11]  # what the object cites


def test_a_flagged_feedback_s_need_keeps_no_quote() -> None:
    row = items_reader.with_need_rows({"besoins": [{"resolution": None}]}, [NEED_VIEWS[3]])
    assert row["besoins"][0]["citations"] == []


def test_expand_reads_the_related_objects_as_rows_within_its_budget() -> None:
    result = run("get_items", {"refs": ["REQ-11"], "expand": ["theme"]})

    (theme,) = result.data["items"][0]["expanded"]["theme"]
    assert theme["ref"] == "TH-1" and theme["facts"]["size"] == 12 and "expanded" not in theme
    assert 1 in result.refs["theme"]


def test_a_result_past_its_size_shows_the_later_items_as_summaries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(items_reader, "RESULT_TOKENS", 50)
    result = run("get_items", {"refs": ["REQ-11", "REQ-12"]})

    first, second = result.data["items"]
    assert "resume_seulement" not in first and "priority" in first  # the first is always whole
    assert second["resume_seulement"] is True and "priority" not in second["facts"]
    assert "relis sa clé seule" in result.data["note"]


# ── Adjusted after the golden pass of 2026-12-08 (ADR-082) ───────────────────────────────────────────
def test_a_trend_carries_its_signed_difference_written_by_code_both_sets() -> None:
    """« 16 » (34 - 18) was the model's subtraction, refused by the figure check: code writes it now."""
    assert trend_facts(34, 18)["ecart"] == "+16 (14 derniers jours contre les 14 d'avant)"
    falling = trend_facts(2, 5)
    assert falling["ecart"].startswith("-3 ") and Decimal(3) in figures(falling)  # the check reads 3
    assert trend_facts(4, 4)["ecart"].startswith("0 ")
    (theme,) = run("get_items", {"refs": ["TH-1"]}).data["items"]
    assert theme["trend"]["ecart"].startswith("+4 ")  # the six's object: the fetcher's


def test_sections_to_read_next_are_shown_but_no_relation() -> None:
    view = {
        "ref": "wiki:7",
        "type": "wiki",
        "section_limites": {"ref": "wiki:8", "type": "wiki", "label": "Limites"},
        "autres_sections": [{"ref": "wiki:9", "type": "wiki", "label": "Rôle"}],
    }
    assert items_reader.relations(view, ObjectRef("wiki", 7), "module") == {
        "wiki": {"count": 1, "refs": ["wiki:8"]}
    }


def test_rendered_refs_keep_the_keys_a_summary_writes_and_drop_the_rest() -> None:
    shown = {"facts": {"limites": ["Pas de minuteur (CAD-31 (aussi nommé BL-30))."]}, "ref": "module:x"}
    refs = {"backlog": [31, 3], "wiki": [12]}
    assert items_reader.rendered_refs(refs, shown) == {"backlog": [31]}  # CAD-3 is not CAD-31's prefix


# ── A feedback's path to its theme goes through its request ──────────────────────────────────────────
def test_a_feedback_reads_its_path_to_the_theme_through_its_request() -> None:
    result = run("get_items", {"refs": ["FB-101"]}, FakeData())
    (item,) = result.data["items"]
    assert item["chemin_vers_le_theme"] == ["FB-101 → REQ-11 → TH-1"]
    assert {"feedback": [101], "request": [11], "theme": [1]}.items() <= {
        k: v for k, v in result.refs.items() if k in ("feedback", "request", "theme")
    }.items()
