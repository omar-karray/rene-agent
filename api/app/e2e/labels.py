"""The dataset's ground truth for the e2e run (G1): `seed/labels.json`, and how a stored feedback is traced
back to its dataset id (`FB-0001`). Pure: the Plane lookups are passed in.

A feedback's database id is no use after the pipeline is wiped: the next ingest numbers it anew, in date
order. What survives is the channel's own reference (`feedback.source_ref`), and each channel leads back to
the dataset id in its own way:
- e-mail: the Message-ID the seed wrote, `fb-0001@<account domain>`;
- in-app: the widget's id, `FB-0001`;
- intake and comment: a Plane id, whose item the seed tagged `external_source = cadenza-seed`,
  `external_id = FB-0001` (`seed/load.py`): the caller reads those tags from Plane and passes them as
  `plane_refs`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app.domain.vocabulary import FeedbackKind

DATASET_ID = re.compile(r"^FB-\d{4}$")
MESSAGE_ID = re.compile(r"^(fb-\d{4})@", re.IGNORECASE)

# The planted theme signals the eval scores (target 5/5): signal number → labelled theme.
PLANTED_THEMES: dict[int, str] = {
    1: "sso_saml",
    2: "gantt_pdf",
    3: "android_push",
    4: "recurring_tasks",
    5: "slack_duplicates",
}
INJECTION = "FB-0208"  # signal #7: the e-mail addressed to the AI
SALES_PRESSURE = "FB-0228"  # signal #8: the sales rep's e-mail about Microsoft Teams


@dataclass(frozen=True)
class Label:
    id: str
    channel: str
    theme: str
    signal: int | None
    kind: FeedbackKind
    account_id: str | None
    internal_author: bool
    backlog_match: str | None  # "BL-07": the backlog item this feedback asks for, None for a new need
    flags: tuple[str, ...]


def load_labels(seed_dir: Path) -> dict[str, Label]:
    body = json.loads((seed_dir / "labels.json").read_text(encoding="utf-8"))
    return {
        x["id"]: Label(
            id=x["id"],
            channel=x["channel"],
            theme=x["theme"],
            signal=x["signal"],
            kind=x["kind"],
            account_id=x["account_id"],
            internal_author=x["internal_author"],
            backlog_match=x["backlog_match"],
            flags=tuple(x["flags"]),
        )
        for x in body["labels"]
    }


def dataset_id(channel: str, source_ref: str, plane_refs: Mapping[str, str]) -> str | None:
    """`FB-0001` for a stored feedback, or None when its reference leads nowhere (not from the dataset)."""
    if channel == "email":
        found = MESSAGE_ID.match(source_ref)
        return found.group(1).upper() if found else None
    if channel == "inapp":
        return source_ref if DATASET_ID.match(source_ref) else None
    ref = plane_refs.get(source_ref)
    return ref if ref is not None and DATASET_ID.match(ref) else None
