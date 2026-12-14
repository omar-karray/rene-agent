"""The offline suite runs as the ungated stack (`AUTH_GATE=off`): every request is `local`, an admin, as
before the gate (ADR-122). The gate's own tests set it on explicitly (`tests/auth/support.py`)."""

import os

os.environ.setdefault("AUTH_GATE", "off")

import pytest

from app.analysis.guided import graph as guided_graph


def _one_proposal_path(state: guided_graph.GuidedState) -> str:
    return "pause_session" if state.get("pause") else "place_needs"


@pytest.fixture
def one_proposal_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """The guided analysis's one-proposal-at-a-time path (before ADR-127): a new session reaches it no more,
    a session parked on one of its cards still runs it to the end. Its tests take this path from the start:
    grounding goes on to `place_needs`, as it did (the graph is built anew for each step, so it reads the
    edge then)."""
    monkeypatch.setattr(guided_graph, "after_ground_needs", _one_proposal_path)
