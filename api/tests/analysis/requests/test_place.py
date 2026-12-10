"""`place` (P7, G8): the requests stage scoped to the needs named, computed and not saved, offline.

The property the guided analysis rests on: on the same open needs and the same saved requests, `place` gives
what the automated `plan_requests` saves (the same joins, the same new requests with the same needs and
texts), so the PO is shown what the run would have done. Checked over seeded random worlds: needs of both
kinds scattered on a circle, some already in saved requests, one flagged now and then."""

import copy
import math
import random
import re
from typing import Any

import pytest
from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.analysis.graphs import plan_requests
from app.analysis.graphs.runner import run_analysis
from app.analysis.requests.model import OpenNeed, RequestPlan
from app.analysis.requests.place import place
from app.core.embeddings import Vector
from app.domain.vocabulary import NeedKind
from tests.analysis.support.fakes import (
    FakeBacklog,
    MemoryReadingStore,
    MemoryRequestStore,
    SchemaModel,
    StoredRequest,
    analysis_context,
    router_of,
)

pytestmark = pytest.mark.anyio

_BUCKET = re.compile(r"^\[(B\d+)\][^\n]*\n- ([^\n]+)", re.MULTILINE)


def at(degrees: float) -> Vector:
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0]


def one_request_per_bucket(schema: type[BaseModel], messages: list[BaseMessage]) -> dict[str, Any]:
    """A deterministic writer: one request per bucket, titled by its first statement."""
    assert schema is RequestPlan
    return {
        "requests": [
            {"title": title, "description": f"Les clients demandent : {title.lower()}.", "buckets": [key]}
            for key, title in _BUCKET.findall(str(messages[1].content))
        ]
    }


def world(seed: int) -> MemoryRequestStore:
    """Up to 14 needs on a circle, the first few already in saved requests, one flagged now and then."""
    rng = random.Random(seed)
    store = MemoryRequestStore()
    saved = rng.randint(0, 3)
    for request_id in range(1, saved + 1):
        kind = rng.choice(["feature", "bug"])
        store.rows.append(
            StoredRequest(request_id, kind, f"Demande existante {request_id}", "Décrite.", at(0), None, 1)
        )
    for need_id in range(1, rng.randint(2, 14) + 1):
        kind: NeedKind = rng.choice(["feature", "feature", "bug"])
        owner = next((r for r in store.rows if r.kind == kind and need_id <= saved * 2), None)
        store.needs.append(
            OpenNeed(
                id=need_id,
                feedback_id=100 + need_id // 2,
                position=need_id % 2,
                kind=kind,
                statement=f"Besoin numéro {need_id} sur le sujet {rng.randint(1, 5)}",
                quotes=(f"citation {need_id}",),
                module=None,
                vector=at(rng.uniform(0, 360)),
                suspicious=rng.random() < 0.15,
                account_id=f"acct-{need_id}",
                request_id=owner.id if owner is not None and rng.random() < 0.6 else None,
            )
        )
    return store


def saved_by_plan_requests(store: MemoryRequestStore, before: MemoryRequestStore) -> dict[str, Any]:
    """What the run saved, in `Placement` terms: joins into the requests that existed, the new requests."""
    old = {r.id for r in before.rows}
    was_open = {n.id for n in before.needs if n.request_id is None}
    joins = {
        r: tuple(sorted(n.id for n in store.needs if n.request_id == r and n.id in was_open))
        for r in sorted(old)
    }
    new = [
        (r.kind, r.title, r.description, tuple(store.needs_of(r.id)))
        for r in sorted(store.rows, key=lambda r: r.id)
        if r.id not in old
    ]
    return {"joins": {r: ids for r, ids in joins.items() if ids}, "new": new}


@pytest.mark.parametrize("seed", range(20))
async def test_place_equals_plan_requests_on_the_same_needs(seed: int) -> None:
    store = world(seed)
    before = copy.deepcopy(store)
    open_ids = [n.id for n in await store.open_needs()]

    placement = await place(store, router_of(SchemaModel(one_request_per_bucket)), open_ids)
    assert store.rows == before.rows and store.needs == before.needs  # nothing saved

    ran = copy.deepcopy(before)
    ctx = analysis_context(
        MemoryReadingStore(),
        SchemaModel(one_request_per_bucket),
        requests=ran,
        backlog=FakeBacklog(down=True),
    )
    await run_analysis(ctx, plan_requests.GRAPH)

    expected = saved_by_plan_requests(ran, before)
    assert placement.joins == expected["joins"]
    assert [(r.kind, r.title, r.description, r.need_ids) for r in placement.writing.written] == expected[
        "new"
    ]


async def test_place_takes_only_the_open_needs_named_and_calls_no_model_for_none() -> None:
    model = SchemaModel(one_request_per_bucket)
    store = MemoryRequestStore(
        needs=[
            OpenNeed(
                1, 10, 0, "feature", "Exporter le Gantt en PDF", ("citation 1",), None, at(0), False, "a"
            ),
            OpenNeed(
                2, 11, 0, "feature", "Notifications par SMS", ("citation 2",), None, at(120), False, "b"
            ),
        ],
        excluded={2},
    )
    assert (await place(store, router_of(model), [])).needs == ()
    assert (await place(store, router_of(model), [2])).needs == ()  # set aside by the PO: not open
    assert model.calls == 0

    placement = await place(store, router_of(model), [1, 2, 99])
    assert [n.id for n in placement.needs] == [1]
    assert [r.need_ids for r in placement.writing.written] == [(1,)]
