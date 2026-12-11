"""The assistant's conversation list (owner, 2026-12-04): titles by code, the projection of each turn, search,
rename, real delete and the backfill, offline (`MemoryThreads` on the same rules as the SQL store, the SQL
itself checked as compiled statements)."""

import asyncio
import time
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.activity.scope import LOCAL
from app.assistant.checkpoint import read_entries
from app.assistant.threads import (
    TITLE_CHARS,
    Projection,
    after_turn,
    backfill,
    erase_statements,
    fold,
    like_pattern,
    project,
    search_query,
    title_of,
)
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import DEMO_NOW, STOP, THREAD, Blocking, Chat
from tests.support.fakes import MemoryThreads, answer_json, tool_call

T0 = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def answered(*answers: str) -> Chat:
    """A chat whose turns each search once, then answer the next text."""
    script: list[object] = []
    for text in answers:
        script += [tool_call("search", scope="feedback", query="Gantt"), STOP, answer_json(text)]
    return Chat(*script)


def ask(client: TestClient, thread: str, text: str) -> None:
    assert client.post(f"/assistant/threads/{thread}/messages", json={"text": text}).status_code == 202
    assert follow(client, thread)[-1]["type"] == "done"


# ── The title, by code ─────────────────────────────────────────────────────────────────────────────────


def test_a_short_question_is_its_own_title_with_whitespace_collapsed() -> None:
    assert title_of("  Quels retours\nsur le   Gantt ?  ") == "Quels retours sur le Gantt ?"


def test_a_long_question_is_cut_at_a_word_boundary_with_an_ellipsis_within_60_characters() -> None:
    question = "Quels comptes ETI se plaignent de l'export PDF du Gantt depuis la dernière mise à jour ?"
    title = title_of(question)
    assert len(title) <= TITLE_CHARS and title.endswith("…")
    assert title == "Quels comptes ETI se plaignent de l'export PDF du Gantt…"
    assert question.startswith(title[:-1])


def test_a_cut_drops_the_punctuation_left_before_the_ellipsis() -> None:
    question = "a" * 50 + ", " + "b" * 20  # the last boundary that fits follows the comma
    assert title_of(question) == "a" * 50 + "…"


def test_a_single_word_longer_than_the_limit_is_cut_inside() -> None:
    title = title_of("a" * 100)
    assert title == "a" * (TITLE_CHARS - 1) + "…"


# ── The projection of a checkpoint ────────────────────────────────────────────────────────────────────


def test_the_projection_counts_exchanges_and_keeps_questions_and_answers_as_text() -> None:
    entries = [
        {"kind": "user", "turn": 1, "text": "Gantt ?", "at": "2026-12-04T09:00:00+00:00"},
        {"kind": "tool", "turn": 1, "name": "search_feedback", "args": {}},
        {"kind": "answer", "turn": 1, "text": "Deux retours.", "at": "2026-12-04T09:00:05+00:00"},
        {"kind": "user", "turn": 2, "text": "Et les ETI ?", "at": "2026-12-04T09:10:00+00:00"},
    ]
    p = project(entries)
    assert (p.first_question, p.turns) == ("Gantt ?", 2)
    assert p.text == "Gantt ?\n\nDeux retours.\n\nEt les ETI ?"
    assert (p.started, p.moved) == (T0, T0 + timedelta(minutes=10))


def test_a_turn_keeps_a_title_the_po_gave() -> None:
    p = Projection("Gantt ?", 1, "Gantt ?", T0, T0)
    first = after_turn(None, p, T0)
    assert first.title == "Gantt ?"
    renamed = after_turn(first.__class__(**{**first.__dict__, "title": "Export Gantt"}), p, T0)
    assert renamed.title == "Export Gantt"


def test_search_ignores_case_and_accents_and_takes_wildcards_literally() -> None:
    assert fold("Échéance  RÉSUMÉ") == "echeance resume"
    assert like_pattern("100%_É") == "%100\\%\\_e%"


# ── Through the API: projection, list, search, rename ───────────────────────────────────────────────


def test_a_turn_is_listed_with_its_title_origin_and_exchanges() -> None:
    chat = answered("Deux retours sur le Gantt.", "Trois comptes ETI.")
    threads = MemoryThreads(chat.runs.runs)
    for client in connect(chat, threads=threads):
        created = client.post("/assistant/threads", json={"origin": "console"})
        thread = created.json()["thread_id"]
        ask(client, thread, "  Quels retours\nsur le Gantt ?")
        ask(client, thread, "Et les ETI ?")

        (row,) = client.get("/assistant/threads").json()
        assert row["id"] == thread and row["title"] == "Quels retours sur le Gantt ?"
        assert (row["origin"], row["turns"]) == ("console", 2)
        assert row["updated_at"] == DEMO_NOW.isoformat().replace("+00:00", "Z")
        text = threads.rows[thread].text
        assert "Et les ETI ?" in text and "Trois comptes ETI." in text  # the answers are searchable


def test_a_thread_without_a_question_is_not_listed_and_the_origin_defaults_to_product() -> None:
    chat = answered("Bonjour.")
    threads = MemoryThreads(chat.runs.runs)
    for client in connect(chat, threads=threads):
        empty = thread_of(client)
        assert client.get("/assistant/threads").json() == []
        assert threads.rows[empty].origin == "product"


def test_the_list_is_newest_activity_first_and_searches_title_and_text() -> None:
    threads = MemoryThreads()
    rows = {
        "chat-a": ("Export PDF du Gantt", "Les clients veulent l'échéance", T0),
        "chat-b": ("Notifications Android", "Rien sur les exports", T0 + timedelta(hours=2)),
        "chat-c": ("Résumé de la semaine", "Trois thèmes", T0 + timedelta(hours=1)),
    }
    for thread_id, (question, answer, at) in rows.items():
        p = Projection(question, 1, f"{question}\n\n{answer}", at, at)
        asyncio.run(threads.turn_ended(thread_id, p, at, LOCAL))
    for client in connect(Chat(), threads=threads):
        listed = client.get("/assistant/threads").json()
        assert [r["id"] for r in listed] == ["chat-b", "chat-c", "chat-a"]
        by_text = client.get("/assistant/threads", params={"q": "ECHEANCE"}).json()
        assert [r["id"] for r in by_text] == ["chat-a"]  # in the answer, case and accents ignored
        by_title = client.get("/assistant/threads", params={"q": "résumé"}).json()
        assert [r["id"] for r in by_title] == ["chat-c"]
        assert [r["id"] for r in client.get("/assistant/threads", params={"q": "export"}).json()] == [
            "chat-b",
            "chat-a",
        ]
        assert len(client.get("/assistant/threads", params={"limit": 2}).json()) == 2
        assert client.get("/assistant/threads", params={"limit": 0}).status_code == 422


def test_a_rename_is_trimmed_and_bounded_and_survives_the_next_turn() -> None:
    chat = answered("Deux retours.", "Encore.")
    threads = MemoryThreads(chat.runs.runs)
    for client in connect(chat, threads=threads):
        thread = thread_of(client)
        ask(client, thread, "Quels retours sur le Gantt ?")
        done = client.patch(f"/assistant/threads/{thread}", json={"title": "  Export   Gantt  "})
        assert done.status_code == 200 and done.json()["title"] == "Export Gantt"
        assert client.patch(f"/assistant/threads/{thread}", json={"title": "   "}).status_code == 422
        assert client.patch(f"/assistant/threads/{thread}", json={"title": "x" * 81}).status_code == 422
        assert client.patch("/assistant/threads/chat-nope", json={"title": "Gantt"}).status_code == 404
        ask(client, thread, "Et ensuite ?")
        assert client.get("/assistant/threads").json()[0]["title"] == "Export Gantt"


# ── Delete: the text erased everywhere, the numbers kept ──────────────────────────────────────────────


def test_a_delete_erases_checkpoint_row_and_call_texts_and_keeps_the_runs() -> None:
    chat = answered("Deux retours.")
    calls: dict[int, list[dict[str, object]]] = {}
    threads = MemoryThreads(chat.runs.runs, calls)
    for client in connect(chat, threads=threads):
        thread = thread_of(client)
        ask(client, thread, "Quels retours sur le Gantt ?")
        (run_id,) = chat.runs.runs
        calls[run_id] = [
            {
                "node": "agent",
                "messages": [{"role": "user", "content": "Gantt ?"}],
                "response": "{}",
                "input_tokens": 1200,
                "output_tokens": 20,
                "seconds": 1.4,
            }
        ]
        other = {"stats": {"thread_id": "chat-other"}}
        chat.runs.runs[99] = other

        assert client.delete(f"/assistant/threads/{thread}").status_code == 204

        assert asyncio.run(read_entries(chat.saver, thread)) == []  # the checkpoint
        assert thread not in threads.rows and client.get("/assistant/threads").json() == []
        assert client.get(f"/assistant/threads/{thread}").status_code == 404
        (call,) = calls[run_id]
        assert (call["messages"], call["response"]) == ([], None)
        assert (call["input_tokens"], call["output_tokens"], call["seconds"]) == (1200, 20, 1.4)
        run = chat.runs.runs[run_id]
        assert run["model"] == "gemma-test" and run["stats"]["erased"] is True
        assert run["stats"]["thread_id"] == thread and run["stats"]["turn"] == 1  # numbers kept
        assert "erased" not in other["stats"]  # another thread's run untouched
        assert client.delete(f"/assistant/threads/{thread}").status_code == 404  # nothing left


def test_a_delete_is_refused_while_a_turn_runs() -> None:
    data = Blocking()
    chat = Chat(tool_call("search", "c1", scope="feedback", query="Gantt"), data=data)
    threads = MemoryThreads(chat.runs.runs)
    for client in connect(chat, threads=threads):
        thread = thread_of(client)
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Gantt ?"})
        deadline = time.monotonic() + 2
        while not data.started.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        refused = client.delete(f"/assistant/threads/{thread}")
        assert refused.status_code == 409 and "running" in refused.json()["detail"]
        assert threads.rows[thread].title == "Gantt ?"  # titled while the first answer is written
        client.delete(f"/assistant/threads/{thread}/turn")
        follow(client, thread)
        assert client.delete(f"/assistant/threads/{thread}").status_code == 204


def test_a_delete_never_reaches_another_graphs_thread() -> None:
    chat = Chat(data=Blocking())
    for client in connect(chat, threads=MemoryThreads(chat.runs.runs)):
        assert client.delete("/assistant/threads/story-0123abcd").status_code == 404


def test_the_erase_statements_find_runs_by_thread_and_keep_their_numbers() -> None:
    compiled = [s.compile(dialect=postgresql.dialect()) for s in erase_statements("chat-x")]
    calls, marked, row = (str(c) for c in compiled)
    for statement, sql in zip(compiled[:2], (calls, marked), strict=True):
        assert "run.graph = %(graph_1)s" in sql and "run.stats ->> %(stats_1)s" in sql
        params = statement.params
        assert (params["graph_1"], params["stats_1"], params["param_1"]) == (
            "assistant",
            "thread_id",
            "chat-x",
        )
    assert calls.startswith("UPDATE llm_call SET messages=%(messages)s::JSONB, response=%(response)s")
    assert compiled[0].params["messages"] == [] and compiled[0].params["response"] is None
    assert "input_tokens" not in calls and "seconds" not in calls
    assert "run SET stats=(run.stats || jsonb_build_object(" in marked
    assert row.startswith("DELETE FROM chat_thread WHERE chat_thread.id =")


# ── One person's conversations (LU.1, ADR-116) ─────────────────────────────────────────────────────────

CAMILLE = {"Remote-User": "camille"}


def test_each_person_lists_and_opens_only_their_own_conversations() -> None:
    chat = answered("Deux retours sur le Gantt.", "Trois comptes ETI.")
    threads = MemoryThreads(chat.runs.runs)
    for client in connect(chat, threads=threads):
        mine = thread_of(client)
        ask(client, mine, "Quels retours sur le Gantt ?")
        theirs = client.post("/assistant/threads", headers=CAMILLE).json()["thread_id"]
        sent = client.post(
            f"/assistant/threads/{theirs}/messages", json={"text": "Et les ETI ?"}, headers=CAMILLE
        )
        assert sent.status_code == 202
        with client.stream("GET", f"/assistant/threads/{theirs}/events", headers=CAMILLE) as response:
            response.read()

        assert (threads.rows[mine].owner, threads.rows[theirs].owner) == (LOCAL, "camille")
        assert [r["id"] for r in client.get("/assistant/threads").json()] == [mine]
        assert [r["id"] for r in client.get("/assistant/threads", headers=CAMILLE).json()] == [theirs]

        foreign = [
            client.get(f"/assistant/threads/{theirs}"),
            client.get(f"/assistant/threads/{theirs}/events"),
            client.get(f"/assistant/threads/{theirs}/focus"),
            client.post(f"/assistant/threads/{theirs}/messages", json={"text": "Je lis ?"}),
            client.patch(f"/assistant/threads/{theirs}", json={"title": "Pris"}),
            client.delete(f"/assistant/threads/{theirs}/turn"),
            client.delete(f"/assistant/threads/{theirs}"),
            client.get(f"/assistant/threads/{mine}", headers=CAMILLE),
        ]
        assert [r.status_code for r in foreign] == [404] * len(foreign)  # never said to exist
        assert threads.rows[theirs].title == "Et les ETI ?"  # untouched
        assert client.get(f"/assistant/threads/{mine}").status_code == 200


def test_the_list_statement_reads_one_person_s_rows() -> None:
    sql = str(search_query("gantt", 20, "camille").compile(dialect=postgresql.dialect()))
    assert "chat_thread.username = %(username_1)s" in sql


# ── Backfill ──────────────────────────────────────────────────────────────────────────────────────────


def test_the_backfill_lists_older_conversations_once_and_never_overwrites() -> None:
    chat = answered("Deux retours.")
    chat.ask("Quels retours sur le Gantt ?")
    threads = MemoryThreads()

    first = asyncio.run(backfill(chat.saver, threads, [THREAD, "chat-unknown"], T0))
    row = threads.rows[THREAD]
    assert first == 1 and (row.title, row.turns, row.origin) == ("Quels retours sur le Gantt ?", 1, None)
    assert (row.created_at, row.updated_at) == (DEMO_NOW, DEMO_NOW)  # from the checkpoint's own times

    asyncio.run(threads.rename(THREAD, "Gantt"))
    again = asyncio.run(backfill(chat.saver, threads, [THREAD], T0))
    assert again == 0 and threads.rows[THREAD].title == "Gantt"
