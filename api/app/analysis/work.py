"""What the analysis stages tell the run's work log (ADR-126, `runtime/work.py`): one object at a time, as
each step begins on it and finishes it, so a screen shows René at work on that feedback, need, request or
theme. Shared by the automated run (`graphs/`) and the guided session (`guided/`), which run the same steps.

Each outcome is code's: counts, codes, ids, and René's own words only (a request's title, a theme's label he
wrote). Requests and themes are told under their run-local key (`draft`) until their save maps it to an id.
"""

from collections.abc import Collection, Mapping, Sequence

from app.analysis.grounding.model import Grounding
from app.analysis.reading.schema import FeedbackReading
from app.analysis.requests.match import BacklogMatch
from app.analysis.requests.model import NeedGroup, WrittenRequest
from app.analysis.requests.place import Placement
from app.analysis.themes.model import ThemeGroup, ThemeName
from app.core.model_io import Watch
from app.runtime.work import Target, WorkLog, watching


def read_outcome(answer: FeedbackReading) -> dict[str, object]:
    """A reading: its needs and bugs counted, or what a feedback with no need is; `flagged` when the text
    holds instructions aimed at an AI."""
    told: dict[str, object] = (
        {"needs": len(answer.needs), "bugs": sum(1 for n in answer.needs if n.kind == "bug")}
        if answer.needs
        else {"nature": answer.nature or "other"}
    )
    return told | ({"flagged": True} if answer.suspicious_instruction else {})


def queued_feedback(work: WorkLog, ids: Sequence[int]) -> None:
    """`load_unread_feedback`: each feedback the run will read, with its place in the run's order (1-based)
    and the queue's length: « en file, 3e sur 12 ». One `start` per feedback, ended as its reading begins
    (`reading_watch`), so a screen opened mid-run reads each one's place from the snapshot's `now`."""
    for position, feedback_id in enumerate(ids, start=1):
        work.start("load_unread_feedback", "feedback", feedback_id, {"position": position, "of": len(ids)})


def reading_watch(work: WorkLog) -> Watch[int, FeedbackReading]:
    """`read_feedback`: each feedback by its id, out of the queue (`queued_feedback`) as its reading
    begins."""
    read: Watch[int, FeedbackReading] = watching(work, "read_feedback", "feedback", read_outcome)

    def began(feedback_id: int) -> None:
        work.end("load_unread_feedback", "feedback", feedback_id)
        read.began(feedback_id)

    return Watch(began=began, ended=read.ended)


def saved_readings(work: WorkLog, needs: Mapping[int, int]) -> None:
    """`save_readings` (code): each feedback whose reading the chunk saved, with its needs counted (`needs`:
    feedback id → needs). The screens read the feed again on it: the reading is in the database from here."""
    for feedback_id, count in needs.items():
        work.start("save_readings", "feedback", feedback_id)
        work.end("save_readings", "feedback", feedback_id, {"needs": count})


def judged_outcome(grounding: Grounding) -> dict[str, object]:
    """A need judged: its resolution, the sections cited, whether code decided it (below the floor: `skipped`;
    after an answer invalid twice: `fallback`), and its feedback."""
    told: dict[str, object] = {
        "resolution": grounding.resolution,
        "cited": len(grounding.cited),
        "fallback": grounding.fallback,
        "feedback_id": grounding.feedback_id,
    }
    return told | ({"skipped": True} if grounding.skipped else {})


def group_outcome(group: NeedGroup) -> dict[str, object]:
    """A group about to be written: its needs and their feedback, by id, and how many feedback and accounts
    they come from (« à partir de 3 besoins, de 2 comptes »: code counts, the card shows them before the save;
    an author of no account counts for none)."""
    feedback_ids = sorted({n.feedback_id for n in group.needs})
    return {
        "needs": [n.id for n in group.needs],
        "feedback_ids": feedback_ids,
        "feedback": len(feedback_ids),
        "accounts": len({n.account_id for n in group.needs if n.account_id is not None}),
    }


def written_outcome(request: WrittenRequest) -> dict[str, object]:
    """A request written: René's title, its kind; `recovered` when code completed or wrote it."""
    told: dict[str, object] = {"title": request.title, "kind": request.kind}
    return told | ({"recovered": True} if request.recovered else {})


def writing_watch(work: WorkLog) -> Watch[NeedGroup, tuple[WrittenRequest, ...]]:
    """`write_requests`: each group under its key as a draft, then the requests written from it. One request:
    the group's draft ends with its title. Several (the model partitioned the group): the group's draft ends
    `split` into their keys, and each request's own draft ends with its title."""

    def began(group: NeedGroup) -> None:
        work.start("write_requests", "request", group.key, group_outcome(group))

    def ended(group: NeedGroup, written: tuple[WrittenRequest, ...] | None) -> None:
        requests = written or ()
        if [r.key for r in requests] != [group.key]:
            work.end("write_requests", "request", group.key, {"split": [r.key for r in requests]})
        for request in requests:
            work.end("write_requests", "request", request.key, written_outcome(request))

    return Watch(began=began, ended=ended)


def matching_watch(
    work: WorkLog, targets: Mapping[str, Target], refs: Mapping[str, str]
) -> Watch[str, BacklogMatch]:
    """`match_to_backlog`: each request by its matching key (`targets`: a draft key, or a saved request's id),
    ended with the key of the work item it matched (`refs`: Plane id → « CAD-20 »), or `None`: nothing near
    (« rien de proche »)."""

    def matched(match: BacklogMatch) -> dict[str, object]:
        item = match.work_item_id
        return {"backlog_key": None if item is None else refs.get(item, item)}

    return watching(work, "match_to_backlog", "request", matched, target=lambda key: targets[key])


def attaching_requests(work: WorkLog, joins: Mapping[int, Sequence[int]]) -> None:
    """`attach_to_requests` (code): each saved request open needs join, with how many, begun as code finds
    them and ended at the save (`saved_requests`), when they are its own: « rattache 2 besoins » the while."""
    for request_id, need_ids in joins.items():
        work.start("attach_to_requests", "request", request_id, {"attached": len(need_ids)})


def saved_requests(
    work: WorkLog,
    written: Sequence[WrittenRequest],
    ids: Sequence[int | None],
    joins: Mapping[int, Sequence[int]],
) -> None:
    """`save_requests`: each draft mapped to the id it was saved under (one not written because the PO
    decided its needs meanwhile: `fail` `decided`); each saved request that grew ends its attaching, then is
    told with the needs it took."""
    for request, request_id in zip(written, ids, strict=True):
        if request_id is None:
            work.fail("save_requests", "request", request.key, {"reason": "decided"})
        else:
            work.map_draft("save_requests", "request", request.key, request_id)
    for request_id, need_ids in joins.items():
        work.end("attach_to_requests", "request", request_id, {"attached": len(need_ids)})
        work.end("save_requests", "request", request_id, {"attached": len(need_ids)})


def gathered(group: ThemeGroup) -> dict[str, object]:
    """The requests a new theme gathers, by id: a draft theme's card shows them as chips before its save."""
    return {"request_ids": [r.id for r in group.requests]}


def naming_watch(work: WorkLog) -> Watch[ThemeGroup, ThemeName]:
    """`name_themes`: each new group under its key, begun with its requests (a screen opened while it is named
    reads them from this row), ended with the label René wrote."""
    named: Watch[ThemeGroup, ThemeName] = watching(
        work, "name_themes", "theme", lambda name: {"title": name.label}, target=lambda group: group.key
    )
    return Watch(
        began=lambda group: work.start("name_themes", "theme", group.key, gathered(group)), ended=named.ended
    )


def grouped_themes(work: WorkLog, groups: Sequence[ThemeGroup]) -> None:
    """`group_new_themes` (code): each new group, under its key, begun with the requests it gathers."""
    for group in groups:
        work.start("group_new_themes", "theme", group.key, gathered(group))
        work.end("group_new_themes", "theme", group.key, {"requests": len(group.requests)})


def assigned_themes(work: WorkLog, joins: Mapping[int, Sequence[int]]) -> None:
    """`assign_to_themes` (code): each saved theme that requests joined, with how many
    (« range 2 demandes ici »)."""
    for theme_id, request_ids in joins.items():
        work.start("assign_to_themes", "theme", theme_id, {"requests": len(request_ids)})
        work.end("assign_to_themes", "theme", theme_id, {"requests": len(request_ids)})


def saved_themes(
    work: WorkLog, named: Sequence[ThemeGroup], ids: Sequence[int], joins: Mapping[int, Sequence[int]]
) -> None:
    """`save_themes`: each new theme's draft mapped to its id, each saved theme that grew with the requests it
    took."""
    for group, theme_id in zip(named, ids, strict=True):
        work.map_draft("save_themes", "theme", group.key, theme_id, {"requests": len(group.requests)})
    for theme_id, request_ids in joins.items():
        work.end("save_themes", "theme", theme_id, {"attached": len(request_ids)})


def placed_needs(work: WorkLog, placement: Placement, feedback_id: int) -> None:
    """`place_needs` (the guided session): each need placed, into a saved request (`request_id`) or a request
    written for the PO to decide (`draft`, its key); one the model stopped on stays open (`unfinished`)."""
    if placement.stopped:
        return
    into: dict[int, dict[str, object]] = {}
    for request_id, need_ids in placement.joins.items():
        into |= {n: {"request_id": request_id} for n in need_ids}
    for request in placement.writing.written:
        into |= {n: {"draft": request.key} for n in request.need_ids}
    for need in placement.needs:
        work.end("place_needs", "need", need.id, {"feedback_id": feedback_id, **into.get(need.id, {})})


def explaining_needs(work: WorkLog, needs: Sequence[int], feedback_id: int) -> None:
    """`explain_routes` (the guided session's step 2): each need whose route René explains, as the call
    begins (one call for the card)."""
    for need_id in needs:
        work.start("explain_routes", "need", need_id, {"feedback_id": feedback_id})


def explained_needs(
    work: WorkLog, needs: Sequence[int], feedback_id: int, written: Collection[int], *, unavailable: bool
) -> None:
    """Each need ended with its sentence written (`written`: the ids that got one; the sentence itself stays
    in the session, never here: a model's free words), or failed: the answer invalid twice, or the provider
    out of reach (`step_failed`). Code's reasons stand on the card either way."""
    for need_id in needs:
        if need_id in written:
            work.end("explain_routes", "need", need_id, {"feedback_id": feedback_id})
        else:
            reason = "step_failed" if unavailable else "invalid_twice"
            work.fail("explain_routes", "need", need_id, {"feedback_id": feedback_id, "reason": reason})
