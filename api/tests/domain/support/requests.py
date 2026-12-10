"""Helpers other test files import, first written for `tests/domain/test_requests.py`."""

from collections.abc import Sequence

import numpy as np

from app.domain.clustering import unit
from app.domain.requests import (
    KnownRequest,
    RequestKind,
    Voice,
)
from app.domain.vocabulary import FeedbackKind

DIM = 8


def axis(*weights: float) -> tuple[float, ...]:
    """A unit vector from its first coordinates: directions the tests can reason about."""
    raw = np.zeros(DIM)
    raw[: len(weights)] = weights
    return tuple(unit(raw[np.newaxis, :])[0].tolist())


GANTT, ANDROID, TEAMS, DRIVE = axis(1), axis(0, 1), axis(0, 0, 1), axis(0, 0, 0, 1)


def voice(
    fid: str,
    vector: tuple[float, ...] = GANTT,
    kind: FeedbackKind = "feature_request",
    needs: Sequence[str] = ("Export PDF du Gantt",),
    suspicious: bool = False,
    account: str | None = "ACC-01",
) -> Voice:
    return Voice(
        feedback_id=fid,
        kind=kind,
        needs=tuple(needs),
        quote=f"citation {fid}",
        vector=vector,
        suspicious=suspicious,
        account_id=account,
    )


def known(
    request_id: int,
    theme_id: int | None,
    *evidence: Voice,
    plane: str | None = None,
    kind: RequestKind = "feature",
) -> KnownRequest:
    return KnownRequest(
        id=request_id,
        theme_id=theme_id,
        title=f"Demande {request_id}",
        description="Description.",
        evidence=evidence,
        plane_issue_id=plane,
        checked=plane is not None,
        kind=kind,
    )
