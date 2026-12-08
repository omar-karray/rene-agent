"""The PO's changes to the analysis (René v2 P3, ADR-063): the rules, pure (no I/O, no model).

What a change names is a **target**, written as its typed key (D1): `REQ-34` (a request), `TH-12` (a theme).
P3 knows one operation, `rename`; the others of `vocabulary.ChangeOperation` come with their phase.

A target's **naming** is two texts: the one a run generated (`request.title`, `theme.label`) and the PO's own
(`request.po_title`, `theme.po_label`, NULL until she sets one). What every screen, René and the story draft
show is `shown(own, generated)`: hers when set, else the generated one (its SQL twin: `app/changes/shown.py`).
No run ever writes the PO's text, so a rerun that regenerates the title keeps hers on top.

The rules, in the order a change lives them:
- `clean_title`: a new title is trimmed, its runs of blanks collapsed, non-empty, at most the column's length,
  and different from what is shown now (« unchanged » otherwise: there is nothing to do).
- `rename_proposal`: what René's proposal stores: the payload, the target's naming now (`expected`) and the
  diff the PO's card shows (before → after), all computed here.
- `is_current`: at apply time, the target must still be as `expected` says, both texts; a target that changed
  (a rerun, a rename on screen, another proposal applied) or is gone makes the proposal stale, never applied.
- `rename_change`: what the change log keeps: `before`, `after` and the `inverse` that undoes it. The inverse
  is self-contained: the fields to set back (`set`) and what they must still hold (`expect`).
- `undo_refusal`: an entry is undone by code, with no model call, once, and only while its targets are as it
  left them; else the reason (`UndoRefusal`). An undo is an entry of its own, which is not undone in turn
  (the PO renames again instead).
- `typed_decision`: a typed « oui » / « non » the chat may read as a decision (D2), from a short closed list.
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, get_args

from app.domain.keys import format_key, parse_key

TargetType = Literal["request", "theme"]
TARGET_TYPES: tuple[TargetType, ...] = get_args(TargetType)
# The columns' lengths (`request.po_title` 300, `theme.po_label` 200): `tests/test_changes_rules.py` checks
# them against `app/db/models.py`.
MAX_CHARS: dict[TargetType, int] = {"request": 300, "theme": 200}


class TargetKeyError(ValueError):
    """Not a target key (`REQ-34`, `TH-12`)."""


@dataclass(frozen=True, order=True)
class Target:
    type: TargetType
    id: int

    @property
    def key(self) -> str:
        return format_key(self.type, self.id)

    @classmethod
    def parse(cls, key: str) -> "Target":
        """`REQ-34` / `TH-12` in the key grammar of `domain/keys` (any case, « req34 »); no other type."""
        parsed = parse_key(key)
        if parsed is None or parsed.type not in TARGET_TYPES:
            raise TargetKeyError(f"not a target key: {key[:40]!r} (REQ-34 or TH-12)")
        return cls("request" if parsed.type == "request" else "theme", parsed.id)


def shown(own: str | None, generated: str) -> str:
    """The title or label every reader shows: the PO's own when she set one, else the generated one."""
    return generated if own is None else own


@dataclass(frozen=True)
class Naming:
    """A target's two texts: what a run generated, and the PO's own (None: not set)."""

    generated: str
    own: str | None = None

    @property
    def shown(self) -> str:
        return shown(self.own, self.generated)

    def as_json(self) -> dict[str, str | None]:
        return {"generated": self.generated, "own": self.own}

    @classmethod
    def of(cls, data: Mapping[str, Any]) -> "Naming":
        return cls(generated=str(data["generated"]), own=data.get("own"))


# ── Refusals ────────────────────────────────────────────────────────────────────────────────────────

TitleProblem = Literal["empty", "too_long", "unchanged"]
UndoRefusal = Literal["not_undoable", "already_undone", "target_gone", "changed_since"]


class TitleRefused(ValueError):
    def __init__(self, problem: TitleProblem, detail: str) -> None:
        super().__init__(detail)
        self.problem = problem


def clean_title(text: str, target: Target, now: Naming) -> str:
    """The new title as stored: trimmed, blanks collapsed. Refused when empty, longer than the column, or what
    is shown now."""
    title = " ".join(text.split())
    if not title:
        raise TitleRefused("empty", "the title is empty")
    limit = MAX_CHARS[target.type]
    if len(title) > limit:
        raise TitleRefused("too_long", f"the title has {len(title)} characters, {limit} at most")
    if title == now.shown:
        raise TitleRefused("unchanged", f"{target.key} is already titled {title!r}")
    return title


# ── A proposal, a change, its undo ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ProposalDraft:
    """A `change_proposal` row's content, computed by code."""

    targets: list[str]
    payload: dict[str, Any]
    expected: dict[str, Any]
    diff: dict[str, Any]


def rename_proposal(target: Target, now: Naming, title: str) -> ProposalDraft:
    """René's proposal to rename `target` to `title` (already cleaned)."""
    return ProposalDraft(
        targets=[target.key],
        payload={"title": title},
        expected={target.key: now.as_json()},
        diff={target.key: {"before": now.shown, "after": title, "generated": now.generated}},
    )


def is_current(expected: Mapping[str, Any], target: Target, now: Naming | None) -> bool:
    """The target is still as the proposal saw it (both texts); False when it is gone."""
    seen = expected.get(target.key)
    return now is not None and seen is not None and Naming.of(seen) == now


@dataclass(frozen=True)
class ChangeDraft:
    """A `change_log` entry's content, computed by code: what was there, what is now, how to go back."""

    targets: list[str]
    before: dict[str, Any]
    after: dict[str, Any]
    inverse: dict[str, Any] | None
    writes: dict[Target, str | None]  # what the store sets: each target's PO text


def rename_change(target: Target, before: Naming, title: str) -> ChangeDraft:
    after = Naming(generated=before.generated, own=title)
    return ChangeDraft(
        targets=[target.key],
        before={target.key: before.as_json()},
        after={target.key: after.as_json()},
        inverse={
            "operation": "rename",
            "set": {target.key: {"own": before.own}},
            "expect": {target.key: {"own": title}},
        },
        writes={target: title},
    )


def inverse_targets(inverse: Mapping[str, Any]) -> list[Target]:
    return [Target.parse(key) for key in inverse["set"]]


def undo_refusal(
    inverse: Mapping[str, Any] | None, undone: bool, now: Mapping[Target, Naming | None]
) -> UndoRefusal | None:
    """Why an entry cannot be undone now, or None when it can. `now`: each target's naming (None: gone)."""
    if inverse is None:
        return "not_undoable"
    if undone:
        return "already_undone"
    for target in inverse_targets(inverse):
        current = now.get(target)
        if current is None:
            return "target_gone"
        if current.own != inverse["expect"][target.key]["own"]:
            return "changed_since"
    return None


def undo_change(inverse: Mapping[str, Any], now: Mapping[Target, Naming]) -> ChangeDraft:
    """The entry that applies `inverse` (checked by `undo_refusal` first). It is not undone in turn."""
    targets = inverse_targets(inverse)
    restored = {t: Naming(generated=now[t].generated, own=inverse["set"][t.key]["own"]) for t in targets}
    return ChangeDraft(
        targets=[t.key for t in targets],
        before={t.key: now[t].as_json() for t in targets},
        after={t.key: restored[t].as_json() for t in targets},
        inverse=None,
        writes={t: restored[t].own for t in targets},
    )


# ── A typed answer to a proposal (D2) ───────────────────────────────────────────────────────────────

TypedDecision = Literal["apply", "reject"]
# The whole message, folded (lower case, no accents, punctuation and blanks collapsed), must be one of these:
# « Oui ! », « ok », « vas-y » apply; « non », « ignore » reject. Anything longer is a question for René.
_TYPED: dict[str, TypedDecision] = {
    **dict.fromkeys(
        (
            "oui",
            "ok",
            "okay",
            "d accord",
            "vas y",
            "go",
            "yes",
            "applique",
            "appliquer",
            "oui applique",
            "oui vas y",
            "oui ok",
            "c est bon",
            "valide",
        ),
        "apply",
    ),
    **dict.fromkeys(("non", "no", "ignore", "ignorer", "non merci", "laisse tomber"), "reject"),
}


def typed_decision(message: str) -> TypedDecision | None:
    """« oui » → apply, « non » → reject, when the whole message is one of a few phrasings; else None."""
    folded = "".join(
        c for c in unicodedata.normalize("NFKD", message) if not unicodedata.combining(c)
    ).lower()
    return _TYPED.get(" ".join(re.findall(r"[a-z]+", folded)))
