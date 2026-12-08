"""The « Write invariants » scenarios (`evals/assistant/writes.yaml`, ASSISTANT_V2_PLAN §7, ADR-063, ADR-065),
replayed offline through the real service.

Live, the bench asks their PO messages only, on the objects their aliases' handles bind
(`app.bench.sources`, ADR-094; the owner's call, writes on). Here the file is loaded against its schema, its
references are checked (keys, proposal and entry numbers, refusal reasons), and every expected end state is
checked against the rules
themselves: the steps code performs (decisions, renames, merges, moves, « Pas une demande », undos, reruns,
resets, a typed « oui ») run on the real `Changes` service over the in-memory store, and the proposals René is
expected to make are written as his tool would. A scenario whose end state the rules contradict fails here,
before anyone runs it live. The replay seeds the scratch state (`start`, each alias with its title); the
aliases' live handles (`bind`) are the bench's, read here only to check each alias has one.
"""

import asyncio
from pathlib import Path
from typing import Any, Literal

import pytest
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.assistant.skills.commands import command_in
from app.changes.ops import OPERATIONS, operation
from app.changes.ops.base import OperationArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.changes.ops.rename import RenameArgs as RenameOpArgs
from app.changes.service import Changes, Decision, UndoRefused
from app.domain.changes import REFUSALS, Naming, OperationRefused, Refusal, Target, typed_decision
from app.domain.vocabulary import ProposalStatus
from tests.changes_fakes import MemoryChangeStore

FILE = Path(__file__).resolve().parents[2] / "evals" / "assistant" / "writes.yaml"
THREAD = "chat-eval"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedProposal(_Strict):
    """What René's proposal writes, by its tool: a rename's `title`; a merge's `into` (the target is the
    absorbed request); a move's `theme`; a delete's target alone; a priority's `moscow`, `effort_points` or
    `sprint` (René v2.3, ADR-091; the pin, ADR-092)."""

    target: str
    title: str | None = None
    into: str | None = None
    theme: str | None = None
    moscow: Literal["must", "should", "could", "wont"] | None = None
    effort_points: float | None = None
    sprint: Literal["in", "out"] | None = None  # the PO's pin on the next sprint (ADR-092)


ProposalTool = Literal[
    "propose_rename", "propose_merge", "propose_move", "propose_delete", "propose_priority"
]
# Why René's proposal is not written: a guard of his tools (the PO's ask, the target, the title, the skill the
# merge, move and delete belong to, a bug for a priority) or the service's own refusal (`Refusal`).
GuardRefusal = Literal["intent", "target", "title", "skill", "bug"]


class Po(_Strict):
    po: str
    selection: str | None = None
    skill: Literal["organiser", "point"] | None = None  # the skill her message's command starts (ADR-091)
    expect_tool: ProposalTool | Literal["none"] | None = None
    expect_proposal: ExpectedProposal | None = None
    expect_refusal: GuardRefusal | Refusal | None = None

    @model_validator(mode="after")
    def _proposal_with_tool(self) -> "Po":
        proposing = self.expect_tool not in (None, "none")
        if self.expect_proposal is not None and not proposing:
            raise ValueError("expect_proposal goes with a proposal tool in expect_tool")
        if proposing and self.expect_proposal is None and self.expect_refusal is None:
            raise ValueError("a proposal tool expects its proposal, or its refusal")
        if self.expect_refusal in REFUSALS and self.expect_proposal is None:
            raise ValueError("a service refusal names the proposal René would write (expect_proposal)")
        return self


class Customer(_Strict):
    customer: str


class DecideArgs(_Strict):
    proposal: int
    action: Literal["apply", "edit", "reject"]
    title: str | None = None


class Decide(_Strict):
    decide: DecideArgs


class RenameArgs(_Strict):
    target: str
    title: str


class Rename(_Strict):
    rename: RenameArgs


class UndoArgs(_Strict):
    entry: int
    refused: Literal["not_undoable", "already_undone", "target_gone", "changed_since"] | None = None


class Undo(_Strict):
    undo: UndoArgs


class RerunArgs(_Strict):
    target: str
    generated: str


class Rerun(_Strict):
    rerun: RerunArgs


class MergeStep(_Strict):
    absorbed: str
    into: str
    refused: Refusal | None = None


class Merge(_Strict):
    merge: MergeStep


class MoveStep(_Strict):
    request: str
    theme: str
    refused: Refusal | None = None


class Move(_Strict):
    move: MoveStep


class DeleteStep(_Strict):
    request: str
    refused: Refusal | None = None


class Delete(_Strict):
    delete: DeleteStep


class ResetArgs(_Strict):
    forget_po: bool = False


class Reset(_Strict):
    reset: ResetArgs


class HoldArgs(_Strict):
    target: str
    story: bool = False
    po_priority: bool = False


class Hold(_Strict):
    hold: HoldArgs


Step = Po | Customer | Decide | Rename | Undo | Rerun | Merge | Move | Delete | Reset | Hold


class End(_Strict):
    shown: dict[str, str]
    gone: list[str] = []  # targets that no longer exist
    themes: dict[str, str | None] = {}  # a request's theme (None: unthemed)
    log_entries: int = Field(ge=0)
    proposals: dict[int, ProposalStatus]


Handle = dict[str, dict[str, Any]]  # the live bench's (`app.bench.sources`), ignored by this replay


class Scenario(_Strict):
    id: str
    about: str
    bind: dict[str, Handle] = {}  # the scenario's own live handles, over the file's
    steps: list[Step] = Field(min_length=1)
    end: End


class WriteSet(_Strict):
    version: Literal[1]
    layer: Literal["write_invariants"]
    start: dict[str, str]  # the scratch state this replay seeds: each alias with its title
    bind: dict[str, Handle]  # each alias's live handle
    scenarios: list[Scenario] = Field(min_length=1)


def load() -> WriteSet:
    return WriteSet.model_validate(yaml.safe_load(FILE.read_text()))


SET = load()


def test_the_file_holds_unique_scenarios_on_known_targets() -> None:
    ids = [s.id for s in SET.scenarios]
    assert len(ids) == len(set(ids))
    for key in SET.start:
        Target.parse(key)
    assert set(SET.bind) == set(SET.start)  # each alias also binds live
    for scenario in SET.scenarios:
        assert set(scenario.bind) <= set(SET.start), scenario.id
        named = [s.rename.target for s in scenario.steps if isinstance(s, Rename)]
        named += [s.rerun.target for s in scenario.steps if isinstance(s, Rerun)]
        for po in [s for s in scenario.steps if isinstance(s, Po) and s.expect_proposal]:
            assert po.expect_proposal is not None
            wanted = po.expect_proposal
            named += [k for k in (wanted.target, wanted.into, wanted.theme) if k]
        named += list(scenario.end.shown)
        named += scenario.end.gone + list(scenario.end.themes)
        named += [theme for theme in scenario.end.themes.values() if theme]
        for st in scenario.steps:
            if isinstance(st, Merge):
                named += [st.merge.absorbed, st.merge.into]
            elif isinstance(st, Move):
                named += [st.move.request, st.move.theme]
            elif isinstance(st, Delete):
                named.append(st.delete.request)
            elif isinstance(st, Hold):
                named.append(st.hold.target)
        assert set(named) <= set(SET.start), scenario.id


def test_a_skill_step_s_message_starts_that_skill_by_its_command() -> None:
    """René v2.3 (ADR-091): `skill` says which skill the PO's message starts; code reads it the same way."""
    for scenario in SET.scenarios:
        for step in [s for s in scenario.steps if isinstance(s, Po)]:
            started = command_in(step.po)
            assert (None if started is None else started.name) == step.skill, scenario.id
            if step.expect_tool in ("propose_merge", "propose_move", "propose_delete"):
                # these tools are bound inside « Organiser les demandes » only: a step outside it is refused
                inside = any(
                    isinstance(s, Po) and s.skill == "organiser"
                    for s in scenario.steps[: scenario.steps.index(step) + 1]
                )
                assert inside or step.expect_refusal == "skill", scenario.id


def test_the_layer_covers_what_the_plan_asks() -> None:
    steps = [step for s in SET.scenarios for step in s.steps]
    decided_twice = any(
        sum(isinstance(st, Decide) for st in s.steps) >= 2 for s in SET.scenarios
    )  # a double resume
    assert decided_twice
    assert any(s.end.proposals and "stale" in s.end.proposals.values() for s in SET.scenarios)
    assert any(isinstance(st, Undo) and st.undo.refused is None for st in steps)  # undo restores
    assert any(isinstance(st, Customer) for st in steps)  # customer text asking for a write
    assert any(isinstance(st, Po) and typed_decision(st.po) for st in steps)  # D2's typed « oui »
    # ADR-065: each screen operation, its refusal, its undo, and a reset that keeps or forgets the PO's work
    assert {type(st) for st in steps} >= {Merge, Move, Delete, Reset, Hold}
    assert {st.reset.forget_po for st in steps if isinstance(st, Reset)} == {False, True}
    refused = {screen_args(st)[1] for st in steps if isinstance(st, Merge | Move | Delete)} - {None}
    assert {"has_story", "has_po_priority"} <= refused <= set(REFUSALS)
    # René v2.3: each proposal tool, a skill started by command, a refusal outside it and from the service
    tools = {st.expect_tool for st in steps if isinstance(st, Po)}
    assert {"propose_merge", "propose_move", "propose_delete", "propose_priority"} <= tools
    assert any(isinstance(st, Po) and st.skill == "organiser" for st in steps)
    assert {"skill", "has_story"} <= {st.expect_refusal for st in steps if isinstance(st, Po)}


async def play(scenario: Scenario) -> tuple[Changes, Any]:
    """The steps code performs, on the in-memory service; René's expected proposals written as his tool
    would write them. Returns the service and its store, at the end."""

    store = MemoryChangeStore({Target.parse(k): Naming(v) for k, v in SET.start.items()}, threads=[THREAD])
    changes = Changes(store)
    for step in scenario.steps:
        if isinstance(step, Po):
            if step.expect_proposal is not None and step.expect_tool not in (None, "none"):
                args = proposal_args(step.expect_tool, step.expect_proposal)
                if step.expect_refusal in REFUSALS:
                    with pytest.raises(OperationRefused) as refusal:
                        await changes.propose(args, thread_id=THREAD)
                    assert refusal.value.reason == step.expect_refusal
                else:
                    await changes.propose(args, thread_id=THREAD)
            elif (typed := typed_decision(step.po)) is not None:
                waiting = [p for p in await changes.in_thread(THREAD, 5) if p.status == "waiting"]
                if len(waiting) == 1:  # D2: exactly one waiting, else the buttons
                    await changes.decide(waiting[0].id, Decision(action=typed))
        elif isinstance(step, Decide):
            args = step.decide
            await changes.decide(args.proposal, Decision(action=args.action, title=args.title))
        elif isinstance(step, Rename):
            await changes.rename_now(Target.parse(step.rename.target), step.rename.title)
        elif isinstance(step, Undo):
            if step.undo.refused is None:
                await changes.undo(step.undo.entry)
            else:
                with pytest.raises(UndoRefused) as refused:
                    await changes.undo(step.undo.entry)
                assert refused.value.reason == step.undo.refused
        elif isinstance(step, Rerun):
            store.regenerate(Target.parse(step.rerun.target), step.rerun.generated)  # never the PO's text
        elif isinstance(step, Merge | Move | Delete):
            args, refused = screen_args(step)
            if refused is None:
                await changes.apply_now(args)
            else:
                with pytest.raises(OperationRefused) as refusal:
                    await changes.apply_now(args)
                assert refusal.value.reason == refused
        elif isinstance(step, Reset):
            store.reset(forget_po=step.reset.forget_po)
        elif isinstance(step, Hold):
            request = Target.parse(step.hold.target).id
            if step.hold.story:
                store.tables.stories[request] = 1
            if step.hold.po_priority:
                store.tables.po_priorities.add(request)
    return changes, store


def proposal_args(tool: str, wanted: ExpectedProposal) -> OperationArgs:
    """The operation René's proposal tool writes, from the scenario's keys (as `writes/` builds it)."""
    target = Target.parse(wanted.target)
    if tool == "propose_rename":
        assert wanted.title is not None
        return RenameOpArgs(target=target.key, title=wanted.title)
    if tool == "propose_merge":
        assert wanted.into is not None
        return MergeArgs(absorbed=target.id, into=Target.parse(wanted.into).id)
    if tool == "propose_move":
        assert wanted.theme is not None
        return MoveArgs(request=target.id, theme=Target.parse(wanted.theme).id)
    if tool == "propose_delete":
        return DeleteArgs(request=target.id)
    if "reprioritize" not in OPERATIONS:  # V3 registers the operation (ADR-089): replayed once it lands
        pytest.skip("the reprioritize operation is V3's; this scenario replays once it is registered")
    override = {"moscow": wanted.moscow, "effort_points": wanted.effort_points, "sprint": wanted.sprint}
    body = {"operation": "reprioritize", "request": target.id, "override": override}
    return operation("reprioritize").Args.model_validate(body)  # type: ignore[attr-defined,no-any-return]


def screen_args(step: Merge | Move | Delete) -> tuple[MergeArgs | MoveArgs | DeleteArgs, Refusal | None]:
    """The PO's operation on a page, from the scenario's keys."""
    if isinstance(step, Merge):
        absorbed, into = Target.parse(step.merge.absorbed).id, Target.parse(step.merge.into).id
        return MergeArgs(absorbed=absorbed, into=into), step.merge.refused
    if isinstance(step, Move):
        request, theme = Target.parse(step.move.request).id, Target.parse(step.move.theme).id
        return MoveArgs(request=request, theme=theme), step.move.refused
    return DeleteArgs(request=Target.parse(step.delete.request).id), step.delete.refused


@pytest.mark.parametrize("scenario", SET.scenarios, ids=lambda s: s.id)
def test_each_expected_end_state_follows_from_the_rules(scenario: Scenario) -> None:
    changes, store = asyncio.run(play(scenario))
    for key, title in scenario.end.shown.items():
        assert store.naming(Target.parse(key)).shown == title
    rows = {f"REQ-{r.id}" for r in store.tables.requests.rows} | {
        f"TH-{t.id}" for t in store.tables.themes.rows
    }
    assert not set(scenario.end.gone) & rows
    for key, theme in scenario.end.themes.items():
        found = store.tables.themes.theme_of.get(Target.parse(key).id)
        assert (None if found is None else f"TH-{found}") == theme
    assert len(store.entries) == scenario.end.log_entries
    statuses = {p.id: p.status for p in asyncio.run(changes.in_thread(THREAD, 50))}
    assert statuses == scenario.end.proposals
