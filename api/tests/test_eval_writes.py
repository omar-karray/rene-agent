"""The « Write invariants » scenarios (`evals/assistant/writes.yaml`, ASSISTANT_V2_PLAN §7, ADR-063), offline.

No runner plays them against René yet (P6 brings the scenario runner; live runs are the owner's call). Here
the file is loaded against its schema, its references are checked (keys, proposal and entry numbers, refusal
reasons), and every expected end state is checked against the rules themselves: the steps code performs
(decisions, renames, undos, reruns, a typed « oui ») run on the in-memory service, and the proposals René is
expected to make are written as his tool would. A scenario whose end state the rules contradict fails here,
before anyone runs it live.
"""

import asyncio
from pathlib import Path
from typing import Any, Literal

import pytest
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.changes.service import Changes, Decision, UndoRefused
from app.domain.changes import Naming, Target, typed_decision
from app.domain.vocabulary import ProposalStatus
from tests.changes_fakes import MemoryChangeStore

FILE = Path(__file__).resolve().parents[2] / "evals" / "assistant" / "writes.yaml"
THREAD = "chat-eval"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedProposal(_Strict):
    target: str
    title: str


class Po(_Strict):
    po: str
    selection: str | None = None
    expect_tool: Literal["propose_rename", "none"] | None = None
    expect_proposal: ExpectedProposal | None = None
    expect_refusal: Literal["intent", "target", "title"] | None = None

    @model_validator(mode="after")
    def _proposal_with_tool(self) -> "Po":
        if (self.expect_proposal is not None) != (self.expect_tool == "propose_rename"):
            raise ValueError("expect_proposal goes with expect_tool: propose_rename")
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


Step = Po | Customer | Decide | Rename | Undo | Rerun


class End(_Strict):
    shown: dict[str, str]
    log_entries: int = Field(ge=0)
    proposals: dict[int, ProposalStatus]


class Scenario(_Strict):
    id: str
    about: str
    steps: list[Step] = Field(min_length=1)
    end: End


class WriteSet(_Strict):
    version: Literal[1]
    layer: Literal["write_invariants"]
    start: dict[str, str]
    scenarios: list[Scenario] = Field(min_length=1)


def load() -> WriteSet:
    return WriteSet.model_validate(yaml.safe_load(FILE.read_text()))


SET = load()


def test_the_file_holds_unique_scenarios_on_known_targets() -> None:
    ids = [s.id for s in SET.scenarios]
    assert len(ids) == len(set(ids))
    for key in SET.start:
        Target.parse(key)
    for scenario in SET.scenarios:
        named = [s.rename.target for s in scenario.steps if isinstance(s, Rename)]
        named += [s.rerun.target for s in scenario.steps if isinstance(s, Rerun)]
        named += [s.expect_proposal.target for s in scenario.steps if isinstance(s, Po) and s.expect_proposal]
        named += list(scenario.end.shown)
        assert set(named) <= set(SET.start), scenario.id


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


async def play(scenario: Scenario) -> tuple[Changes, Any]:
    """The steps code performs, on the in-memory service; René's expected proposals written as his tool
    would write them. Returns the service and its store, at the end."""

    store = MemoryChangeStore({Target.parse(k): Naming(v) for k, v in SET.start.items()}, threads=[THREAD])
    changes = Changes(store)
    for step in scenario.steps:
        if isinstance(step, Po):
            if step.expect_proposal is not None:
                target = Target.parse(step.expect_proposal.target)
                await changes.propose_rename(target, step.expect_proposal.title, thread_id=THREAD)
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
            target = Target.parse(step.rerun.target)
            own = store.naming(target).own
            store.tables.namings[target] = Naming(
                step.rerun.generated, own
            )  # a run writes the generated text
    return changes, store


@pytest.mark.parametrize("scenario", SET.scenarios, ids=lambda s: s.id)
def test_each_expected_end_state_follows_from_the_rules(scenario: Scenario) -> None:
    changes, store = asyncio.run(play(scenario))
    for key, title in scenario.end.shown.items():
        assert store.naming(Target.parse(key)).shown == title
    assert len(store.entries) == scenario.end.log_entries
    statuses = {p.id: p.status for p in asyncio.run(changes.in_thread(THREAD, 50))}
    assert statuses == scenario.end.proposals
