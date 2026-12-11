"""Create a request from needs (P7, ADR-065 amended; rev 2, L2.3, ADR-112): a new request René wrote, on the
PO's decision only, or one the PO makes on a page. Pure.

The guided analysis places one feedback's needs (`analysis/requests/place.py`); a group that joins no saved
request is written by the model as a new request, and that request is this operation's proposal. Since rev 2
a need may come from anywhere, as `place` takes it: open, set aside, or held by another request (« fais-en une
nouvelle demande »), and the request may go straight into a theme. Its id is reserved before it exists
(`reserves`: when it is proposed, or when a page applies it), so the proposal, the change log and « Annuler »
all name it `REQ-n` first; a proposal the PO ignores leaves a gap in the ids, nothing else.

- Checks: the id is free; a need taken from another request is not all that request holds (`last_need`: the
  PO merges or deletes it instead); the theme, when named, exists. A need placed or set aside since René
  proposed makes the proposal stale (its facts changed), never moved by surprise.
- Writes: the request (René's title and description; the PO's own title when she edited it, « Modifier »), in
  its theme if named, its needs, and the keep mark (and on the theme): she accepted it, so a reset keeps it.
  The keep mark goes on each request a need left too, as `release` does: a reset keeps it without that need.
  Its centroid and evidence follow its needs, and so do the requests they left. It is saved with no backlog
  check: the next automated run matches it to the backlog.
- Inverse: each need back where it was (its request, open, or set aside as it was) and the request deleted,
  while it holds exactly these needs, no story and no PO priority, and the requests they left still exist.
"""

from collections import defaultdict
from typing import Any, ClassVar, Literal

from pydantic import Field

from app.changes.ops.base import Defaults, OperationArgs, reserved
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
    NeedState,
    OperationRefused,
    RequestRow,
    Reserved,
    SetNeeds,
    SetOwn,
    Target,
    World,
    Write,
    need_ref,
    request_key,
    sorted_ids,
    theme_key,
)
from app.domain.vocabulary import ChangeOperation, NeedKind
from app.prioritization.overrides.model import Override

NEEDS = "needs"  # the key under which an entry keeps the need ids


class CreateArgs(OperationArgs):
    operation: Literal["create"] = "create"
    request: int | None = None  # the id reserved for it (when proposed, or by the service on a page)
    kind: NeedKind
    title: str = Field(min_length=1, max_length=300)  # René's (`request.title`)
    description: str
    needs: tuple[int, ...] = Field(min_length=1)
    own: str | None = None  # the PO's own title (« Modifier »): `request.po_title`
    run: int | None = None  # the run that read the needs: the request's provenance (`first_run_id`)
    theme: int | None = None  # the theme it goes into (rev 2, L2.3); None: the next run themes it


def row_of(args: CreateArgs) -> RequestRow:
    """The request as René wrote it: new, unchecked against the backlog, in its theme if named. The PO's own
    title is not part of it: `SetOwn` writes it, as for a rename."""
    return RequestRow(
        id=reserved(args.request, "create"),
        title=args.title,
        description=args.description,
        theme_id=args.theme,
        kind=args.kind,
        plane_issue_id=None,
        status="new",
        backlog_match=None,
        first_run_id=args.run,
    )


def taken_from(needs: list[NeedState], world: World) -> list[int]:
    """The requests the needs leave, each refused if they would leave it empty (`last_need`)."""
    by_request: dict[int, set[int]] = defaultdict(set)
    for need in needs:
        if need.request_id is not None:
            by_request[need.request_id].add(need.id)
    for request_id, moving in sorted(by_request.items()):
        left = world.request(request_id)
        if set(left.need_ids) <= moving:
            raise OperationRefused("last_need", f"{left.key} would be left with no need: merge it instead")
    return sorted(by_request)


def put_back(needs: list[NeedState]) -> tuple[Write, ...]:
    """Each need back where it was: its request, open, or set aside as it was."""
    groups: dict[tuple[int | None, bool, bool], list[int]] = defaultdict(list)
    for need in needs:
        groups[(need.request_id, need.excluded, need.later)].append(need.id)
    return tuple(
        SetNeeds(tuple(ids), request, excluded, later)
        for (request, excluded, later), ids in sorted(groups.items(), key=lambda g: g[1])
    )


class Create(Defaults):
    name: ClassVar[ChangeOperation] = "create"
    Args = CreateArgs
    reserves: ClassVar[dict[str, Reserved]] = {"request": "request"}

    def reads(self, args: CreateArgs) -> list[str]:
        theme = [theme_key(args.theme)] if args.theme is not None else []
        return [
            *(need_ref(n) for n in sorted_ids(args.needs)),
            request_key(reserved(args.request, "create")),
            *theme,
        ]

    def change(self, args: CreateArgs, world: World) -> ChangeDraft:
        target = Target("request", reserved(args.request, "create"))
        key, ids = target.key, sorted_ids(args.needs)
        if world.requests.get(target.id) is not None:  # applied already: `decide` answers before this
            raise OperationRefused("not_open", f"{key} exists already")
        needs = [world.need(n) for n in ids]
        sources = taken_from(needs, world)
        theme = world.theme(args.theme) if args.theme is not None else None
        title = Naming(args.title, args.own).shown
        inverse = Inverse(
            "create",
            (
                Expect(
                    key,
                    True,
                    {NEEDS: list(ids), "stories": 0, "priority": Override().model_dump(mode="json")},
                ),
                *(Expect(need_ref(n), True, {"request": target.id, "excluded": False}) for n in ids),
                *(Expect(request_key(r)) for r in sources),
            ),
            (*put_back(needs), DeleteRequest(target.id)),
            refresh=tuple(sources),
        )
        return ChangeDraft(
            targets=[key, *(request_key(r) for r in sources)],
            before={key: None, NEEDS: list(ids)}
            | {request_key(r): {"title": world.shown(request_key(r))} for r in sources},
            after={key: {"title": title, NEEDS: list(ids)}},
            inverse=inverse.as_json(),
            writes=(
                InsertRequest(row_of(args)),
                *((SetOwn(target, args.own),) if args.own is not None else ()),
                SetNeeds(ids, target.id),
                Keep(target),
                *((Keep(Target("theme", theme.id)),) if theme is not None else ()),
                *(Keep(Target("request", r)) for r in sources),
            ),
            refresh=(target.id, *sources),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(k for k, value in after.items() if k != NEEDS and value is not None)
        sources = [k for k, value in before.items() if k not in (key, NEEDS) and value is not None]
        return ChangeDetail(
            before="",
            after=key,
            subject=Named(key=key, title=str(after[key]["title"])),
            source=Named(key=sources[0], title=str(before[sources[0]]["title"]))
            if len(sources) == 1
            else None,
            needs=len(after[key][NEEDS]),
        )

    def edit_naming(self, args: CreateArgs, expected: dict[str, Any]) -> Naming:
        """« Modifier » replaces René's title, as shown on the card."""
        return Naming(args.title, args.own)

    def edited(self, args: CreateArgs, title: str) -> CreateArgs:
        return args.model_copy(update={"own": title})


OPERATION = Create()
