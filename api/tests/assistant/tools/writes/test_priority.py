"""`propose_priority` (ADR-091): a proposal of a priority change waits for the PO; it needs her ask, a
named feature in the plan and one change at a time; a pin is proposed like any change."""

from typing import Any

import pytest

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.writes.priority import asks_to_reprioritize
from app.changes.service import ProposalView, TargetRef
from app.domain.changes import ChangeDetail, Target
from app.prioritization.overrides.model import Override
from tests.assistant.support.chat import DEMO_NOW
from tests.assistant.support.plans import PLAN
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts


# ── propose_priority: the PO's ask, a named request, a feature, one change at a time ─────────────────
class PriorityPort:
    """The proposals port, recording the priority proposals it writes (V3 registers the operation)."""

    def __init__(self) -> None:
        self.written: list[tuple[int, Override]] = []

    async def propose_priority(
        self, request_id: int, override: Override, thread_id: str | None
    ) -> ProposalView:
        self.written.append((request_id, override))
        return ProposalView(
            id=41,
            status="waiting",
            operation="reprioritize",
            target=TargetRef.of(Target("request", request_id)),
            before="Should",
            after=override.moscow or "Should",
            generated="",
            detail=ChangeDetail(before="Should · effort 3,3", after="Should · effort 1"),
            created_at=DEMO_NOW,
        )


def priority_env(port: PriorityPort, **turn: Any) -> ToolEnv:
    base: dict[str, Any] = {"priority_intent": True, "writable": {"request": frozenset({11, 12, 14, 15})}}
    return ToolEnv(data=FakeData(), drafts=FakeDrafts(), changes=port, **{**base, **turn})  # type: ignore[arg-type]


class PinnedData(FakeData):
    """The fixture's plan with REQ-12 pinned out of the next sprint by the PO (ADR-092)."""

    async def plan(self, lens: str | None) -> Any:
        pinned = PLAN.features[1].model_copy(update={"override": Override(sprint="out")})
        return PLAN.model_copy(update={"lens": lens, "features": [PLAN.features[0], pinned]})


def test_a_priority_proposal_carries_its_moves_and_waits_for_the_po() -> None:
    port = PriorityPort()
    args = {"request": "REQ-12", "effort_points": 1, "note": "Un premier lot plus petit"}
    result = run("propose_priority", args, priority_env(port))
    assert result.proposal_id == 41 and result.data["operation"] == "reprioriser"
    assert result.data["avant"]["position"] == 2 and result.data["propose"] == {"effort_points": 1.0}
    assert result.preview is not None and result.preview["cut_line_after"] == 2
    ((request, override),) = port.written
    assert request == 12 and override.effort_points == 1 and override.note == "Un premier lot plus petit"


def test_a_pin_is_proposed_like_any_priority_change() -> None:
    port = PriorityPort()
    args = {"request": "REQ-12", "sprint": "in", "note": "Promise au client pour la fin du mois"}
    result = run("propose_priority", args, priority_env(port))
    assert result.data["propose"] == {"sprint": "in"}
    ((request, override),) = port.written
    assert request == 12 and override == Override(sprint="in", note="Promise au client pour la fin du mois")


def test_a_pin_the_request_already_holds_is_refused_before_anything_is_written() -> None:
    port = PriorityPort()
    tool_env = ToolEnv(
        data=PinnedData(),
        drafts=FakeDrafts(),
        changes=port,  # type: ignore[arg-type]
        priority_intent=True,
        writable={"request": frozenset({12})},
    )
    said = refusal("propose_priority", {"request": "REQ-12", "sprint": "out", "note": "Une raison"}, tool_env)
    assert "rien ne change" in said and port.written == []
    run("propose_priority", {"request": "REQ-12", "sprint": "in", "note": "Une raison"}, tool_env)
    assert port.written[0][1].sprint == "in"  # out → in is a change


@pytest.mark.parametrize(
    ("turn", "args", "said"),
    [
        ({"priority_intent": False}, {"request": "REQ-12", "moscow": "must"}, "n'a pas demandé"),
        ({"writable": {"request": frozenset()}}, {"request": "REQ-12", "moscow": "must"}, "ni nommé"),
        ({}, {"request": "REQ-14", "moscow": "must"}, "bug"),
        ({}, {"request": "REQ-15", "moscow": "must"}, "pas dans le plan"),
        ({}, {"request": "REQ-12"}, "dis ce qui change"),
        ({"proposed": True}, {"request": "REQ-12", "moscow": "must"}, "une proposition par message"),
    ],
)
def test_a_priority_proposal_is_refused_in_french(
    turn: dict[str, Any], args: dict[str, Any], said: str
) -> None:
    port = PriorityPort()
    assert said in refusal("propose_priority", {"note": "Une raison", **args}, priority_env(port, **turn))
    assert port.written == []


@pytest.mark.parametrize(
    ("message", "asks"),
    [
        ("Passe REQ-12 en Must", True),
        ("remonte cette demande", True),
        ("mets l'effort de REQ-12 à 2 points", True),
        ("repriorise la demande 12", True),
        ("Mets REQ-12 dans le prochain sprint", True),
        ("sors REQ-12 du sprint, l'équipe mobile n'est pas prête", True),
        ("REQ-12 : pas ce sprint", True),
        ("épingle REQ-12", True),
        ("Pourquoi REQ-12 est en Should ?", False),
        ("Qu'est-ce qui entre dans le prochain sprint ?", False),
        ("Quelle est la priorité de REQ-12 ?", False),
    ],
)
def test_the_po_asks_to_change_a_priority_in_her_own_words(message: str, asks: bool) -> None:
    assert asks_to_reprioritize(message) is asks
