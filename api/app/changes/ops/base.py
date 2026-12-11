"""What every operation module provides (ADR-065), and the defaults most of them keep. Pure: no I/O.

An operation is one module of `app/changes/ops/` holding one `Operation` object:
- `Args`: its arguments, a Pydantic model whose `operation` literal names it (the API's body is the union of
  every operation's `Args`);
- `reads(args)`: the rows it reads, by the name an entry gives them (`REQ-34`, `TH-12`, `need:5`); the service
  loads them under a row lock, with each need's request and each request's theme;
- `change(args, world)`: the checks, the writes, what the log keeps and the inverse (`domain.changes.
  ChangeDraft`); raises `TargetNotFound`, `OperationRefused` or `TitleRefused`;
- `detail(before, after, undo)`: what a history line or a card shows of an entry;
- `reserves`: the fields of `Args` that name a row the operation creates (`create`'s request, `add_need`'s
  need…), each with its table: a body that leaves one out (None) gets an id reserved by the service before the
  operation runs, so a page, René's card and the log name the row before it exists;
- `args_of`, `proposal`, `is_current`, `edited`, `edit_naming`, `chosen`, `undo_log`: a stored proposal's
  arguments, René's proposal and its staleness, the PO's « Modifier » and the texts it replaces, the PO's
  « Plus tard » / « Sans suite » at the click (rev 2, the owner's decision 4: `release` only), and what an
  undo logs; the defaults below fit every operation but rename, which keeps P3's shapes, create (P7), whose
  title the PO may edit too, and release, whose choice is the PO's.

Adding an operation is one module and one line in `ops/__init__.py`.
"""

from collections.abc import Mapping
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel, ConfigDict

from app.domain.changes import ChangeDetail, ChangeDraft, Naming, ProposalDraft, Reserved, World
from app.domain.vocabulary import ChangeOperation, NeedAside


class OperationArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    operation: ChangeOperation  # each operation's `Args` narrows it to its own name


class EditRefused(ValueError):
    """« Modifier » applies to a rename only: the other operations have no text of the PO's."""


class ChoiceRefused(ValueError):
    """« Plus tard » / « Sans suite » at the click: given to an operation that has no such choice, or missing
    from one that needs it (a need taken out of its request, `release`)."""


class Operation(Protocol):
    @property
    def name(self) -> ChangeOperation: ...

    @property
    def Args(self) -> type[OperationArgs]: ...  # a class, named as one

    @property
    def reserves(self) -> Mapping[str, Reserved]: ...

    def args_of(self, payload: dict[str, Any], targets: list[str]) -> Any:
        """A stored proposal's arguments."""
        ...

    def reads(self, args: Any) -> list[str]: ...

    def change(self, args: Any, world: World) -> ChangeDraft: ...

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail: ...

    def proposal(self, args: Any, world: World) -> ProposalDraft: ...

    def is_current(self, expected: dict[str, Any], world: World) -> bool: ...

    def edited(self, args: Any, title: str) -> Any: ...

    def edit_naming(self, args: Any, expected: dict[str, Any]) -> Naming:
        """The texts « Modifier » replaces, as the card showed them: the PO's title is checked against
        them (`domain.changes.clean_title`)."""
        ...

    def chosen(self, args: Any, choice: NeedAside | None) -> Any:
        """The arguments with the PO's choice at the click; `ChoiceRefused` when the operation takes none
        and one is given, or needs one and none is (given now or proposed)."""
        ...

    def undo_log(
        self, before: dict[str, Any], after: dict[str, Any], world: World
    ) -> tuple[dict[str, Any], dict[str, Any]]: ...


class Unreserved(ValueError):
    """A row's id left to reserve reached the operation: the service reserves it first (`reserves`)."""


def reserved(ident: int | None, what: str) -> int:
    """The id the service reserved for the row the operation creates."""
    if ident is None:
        raise Unreserved(f"{what}: no id reserved")
    return ident


def facts_of(world: World) -> dict[str, Any]:
    """Every row a change read, by name, as its facts: what a proposal saw."""
    seen: dict[str, Any] = {}
    for request in world.requests.values():
        seen[request.key] = request.facts()
    for theme in world.themes.values():
        seen[theme.key] = theme.facts()
    for need in world.needs.values():
        seen[f"need:{need.id}"] = need.facts()
    return seen


class Defaults:
    """The defaults: a proposal is the change's detail and the facts it read; it is current while those facts
    hold; « Modifier » is refused; an undo logs the entry's `after` → `before`."""

    name: ClassVar[ChangeOperation]
    Args: ClassVar[type[OperationArgs]]
    reserves: ClassVar[Mapping[str, Reserved]] = {}  # an operation that creates no row reserves nothing

    def args_of(self, payload: dict[str, Any], targets: list[str]) -> Any:
        return self.Args.model_validate(payload)

    def change(self, args: Any, world: World) -> ChangeDraft:
        raise NotImplementedError

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        raise NotImplementedError

    def proposal(self, args: Any, world: World) -> ProposalDraft:
        change = self.change(args, world)
        return ProposalDraft(
            targets=change.targets,
            payload=args.model_dump(mode="json"),
            expected=facts_of(world),
            diff={"detail": self.detail(change.before, change.after, undo=False).model_dump(mode="json")},
        )

    def is_current(self, expected: dict[str, Any], world: World) -> bool:
        return facts_of(world) == expected

    def edited(self, args: Any, title: str) -> Any:
        raise EditRefused(f"{self.name} has no title to edit")

    def edit_naming(self, args: Any, expected: dict[str, Any]) -> Naming:
        raise EditRefused(f"{self.name} has no title to edit")

    def chosen(self, args: Any, choice: NeedAside | None) -> Any:
        if choice is not None:
            raise ChoiceRefused(f"{self.name} takes no « plus tard » / « sans suite » choice")
        return args

    def undo_log(
        self, before: dict[str, Any], after: dict[str, Any], world: World
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        return after, before
