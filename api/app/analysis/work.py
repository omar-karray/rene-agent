"""What the analysis stages tell the run's work log (ADR-126, `runtime/work.py`): one object at a time, as
each step begins on it and finishes it, so a screen shows René at work on that feedback, need, request or
theme. Shared by the automated run (`graphs/`) and the guided session (`guided/`), which run the same steps.

Each outcome is code's: counts, codes, ids, and René's own words only (a request's title, a theme's label he
wrote). Requests and themes are told under their run-local key (`draft`) until their save maps it to an id.
"""

from collections.abc import Mapping, Sequence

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


def reading_watch(work: WorkLog) -> Watch[int, FeedbackReading]:
    """`read_feedback`: each feedback by its id."""
    return watching(work, "read_feedback", "feedback", read_outcome)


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
    """A group about to be written: its needs and their feedback, by id."""
    return {
        "needs": [n.id for n in group.needs],
        "feedback_ids": sorted({n.feedback_id for n in group.needs}),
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
    ended with the work item it matched (`refs`: Plane id → « CAD-20 ») or nothing."""

    def matched(match: BacklogMatch) -> dict[str, object]:
        item = match.work_item_id
        return {} if item is None else {"matched": refs.get(item, item)}

    return watching(work, "match_to_backlog", "request", matched, target=lambda key: targets[key])


def saved_requests(
    work: WorkLog,
    written: Sequence[WrittenRequest],
    ids: Sequence[int | None],
    joins: Mapping[int, Sequence[int]],
) -> None:
    """`save_requests`: each draft mapped to the id it was saved under (one not written because the PO
    decided its needs meanwhile: `fail` `decided`), each saved request that grew with the needs it took."""
    for request, request_id in zip(written, ids, strict=True):
        if request_id is None:
            work.fail("save_requests", "request", request.key, {"reason": "decided"})
        else:
            work.map_draft("save_requests", "request", request.key, request_id)
    for request_id, need_ids in joins.items():
        work.end("save_requests", "request", request_id, {"attached": len(need_ids)})


def naming_watch(work: WorkLog) -> Watch[ThemeGroup, ThemeName]:
    """`name_themes`: each new group under its key, ended with the label René wrote."""
    return watching(
        work, "name_themes", "theme", lambda name: {"title": name.label}, target=lambda group: group.key
    )


def grouped_themes(work: WorkLog, groups: Sequence[ThemeGroup]) -> None:
    """`group_new_themes` (code): each new group, under its key, with its requests."""
    for group in groups:
        work.start("group_new_themes", "theme", group.key)
        work.end("group_new_themes", "theme", group.key, {"requests": len(group.requests)})


def assigned_themes(work: WorkLog, joins: Mapping[int, Sequence[int]]) -> None:
    """`assign_to_themes` (code): each saved theme that requests joined, with how many."""
    for theme_id, request_ids in joins.items():
        work.start("assign_to_themes", "theme", theme_id)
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
