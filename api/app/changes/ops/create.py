"""Create a request René wrote in the guided analysis (P7, ADR-065 amended): open needs become a new request,
on the PO's decision only. Pure.

The guided analysis places one feedback's needs (`analysis/requests/place.py`); a group that joins no saved
request is written by the model as a new request, and that request is this operation's proposal. Its id is
reserved when it is proposed (`Changes.propose_new_request`), so the proposal, the change log and « Annuler »
all name it `REQ-n` before it exists; a proposal the PO ignores leaves a gap in the ids, nothing else.

- Checks: every need is open (in no request, not set aside); `not_open` otherwise.
- Writes: the request (René's title and description; the PO's own title when she edited it, « Modifier »), its
  needs, and the keep mark: the PO accepted it, so a reset keeps it. Its centroid and evidence follow its
  needs. It is saved with no backlog check: the next automated run matches it to the backlog.
- Inverse: the needs open again and the request deleted, while it holds exactly these needs, no story and
  no PO priority.
"""

from typing import Any, ClassVar, Literal

from pydantic import Field

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteRequest,
    Expect,
    InsertRequest,
    Inverse,
    Keep,
    Named,
    Naming,
    OperationRefused,
    RequestRow,
    SetNeeds,
    SetOwn,
    Target,
    World,
    need_ref,
    request_key,
    sorted_ids,
)
from app.domain.vocabulary import ChangeOperation, NeedKind
from app.prioritization.overrides.model import Override

NEEDS = "needs"  # the key under which an entry keeps the need ids


class CreateArgs(OperationArgs):
    operation: Literal["create"] = "create"
    request: int  # the id reserved for it when it was proposed
    kind: NeedKind
    title: str = Field(min_length=1, max_length=300)  # René's (`request.title`)
    description: str
    needs: tuple[int, ...] = Field(min_length=1)
    own: str | None = None  # the PO's own title (« Modifier »): `request.po_title`
    run: int | None = None  # the run that read the needs: the request's provenance (`first_run_id`)


def row_of(args: CreateArgs) -> RequestRow:
    """The request as René wrote it: new, unchecked against the backlog, in no theme yet. The PO's own title
    is not part of it: `SetOwn` writes it, as for a rename."""
    return RequestRow(
        id=args.request,
        title=args.title,
        description=args.description,
        theme_id=None,
        kind=args.kind,
        plane_issue_id=None,
        status="new",
        backlog_match=None,
        first_run_id=args.run,
    )


class Create(Defaults):
    name: ClassVar[ChangeOperation] = "create"
    Args = CreateArgs

    def reads(self, args: CreateArgs) -> list[str]:
        return [*(need_ref(n) for n in sorted_ids(args.needs)), request_key(args.request)]

    def change(self, args: CreateArgs, world: World) -> ChangeDraft:
        target, needs = Target("request", args.request), sorted_ids(args.needs)
        key = target.key
        for need_id in needs:
            need = world.need(need_id)
            if need.request_id is not None or need.excluded:
                raise OperationRefused("not_open", f"need {need_id} is no longer open")
        if world.requests.get(args.request) is not None:  # applied already: `decide` answers before this
            raise OperationRefused("not_open", f"{key} exists already")
        title = Naming(args.title, args.own).shown
        inverse = Inverse(
            "create",
            (
                Expect(
                    key,
                    True,
                    {NEEDS: list(needs), "stories": 0, "priority": Override().model_dump(mode="json")},
                ),
                *(Expect(need_ref(n), True, {"request": args.request, "excluded": False}) for n in needs),
            ),
            (SetNeeds(needs, None), DeleteRequest(args.request)),
        )
        return ChangeDraft(
            targets=[key],
            before={key: None, NEEDS: list(needs)},
            after={key: {"title": title, NEEDS: list(needs)}},
            inverse=inverse.as_json(),
            writes=(
                InsertRequest(row_of(args)),
                *((SetOwn(target, args.own),) if args.own is not None else ()),
                SetNeeds(needs, args.request),
                Keep(target),
            ),
            refresh=(args.request,),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(k for k, value in after.items() if k != NEEDS and value is not None)
        return ChangeDetail(
            before="",
            after=key,
            subject=Named(key=key, title=str(after[key]["title"])),
            needs=len(after[key][NEEDS]),
        )

    def edit_naming(self, args: CreateArgs, expected: dict[str, Any]) -> Naming:
        """« Modifier » replaces René's title, as shown on the card."""
        return Naming(args.title, args.own)

    def edited(self, args: CreateArgs, title: str) -> CreateArgs:
        return args.model_copy(update={"own": title})


OPERATION = Create()
