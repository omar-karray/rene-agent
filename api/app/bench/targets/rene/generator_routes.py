"""Developer console, René's generator form: `GET /console/question-sets/options`.

What the form offers, in René's words: the layers with their words and their « auto » mix, the golden areas
as categories with the layers they serve (TC.26), René's tools as his live sets bind them with their groups,
the skills, the limits, and the model that will write (`generator.writer_of`: Mistral when configured, like
the feedback generator, with the PII masker of the router's cloud client; else the active provider).

The core serves the rest under the same prefix (`app/bench/routes/sets.py`): the sets, an import, a thread
note, a title, and the generation itself (`POST /console/question-sets` with `SetSettings`, `GET /job`),
which reads René through his `subjects()` (`generator.ReneSubjects`).
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.bench.sets.job import SetJob, get_set_job
from app.bench.targets.rene.generator import ReneSubjects
from app.bench.targets.rene.subjects import (
    ANGLES,
    CATEGORIES,
    CATEGORY_INFO,
    LAYER_INFO,
    LAYER_MIX,
    LAYERS,
    MAX_FOLLOW_UPS,
    MAX_SIZE,
    MAX_SUBJECTS,
    MIN_SIZE,
    SKILL_LABEL,
    TOOL_GROUP,
    TOOL_GROUP_INFO,
    Category,
    Layer,
    SetSettings,
    Skill,
    ToolGroup,
    category_angles,
    dealable,
    layers_of,
    tool_names,
)
from app.bench.targets.rene.wiring import get_rene_subjects
from app.core.instruction import MAX_INSTRUCTION

router = APIRouter(prefix="/console/question-sets", tags=["console"])


class LayerOption(BaseModel):
    id: Layer
    label: str  # the eval's report names it so
    help: str  # what its questions test, for a PO
    auto: int  # its count in the eval's own mix


class ToolOption(BaseModel):
    name: str
    group: ToolGroup
    sets: list[str]  # the tool sets that bind it: v1 (classic), v2 (the six) or both
    opt_in: bool  # never asked unless ticked (draft_story starts a real draft)


class GroupOption(BaseModel):
    id: ToolGroup
    label: str
    help: str


def tool_options() -> list[ToolOption]:
    """René's tools as his live sets bind them, in his order, each with its group."""
    opt_in = {name for a in ANGLES if a.opt_in for name in a.tool_names}
    return [
        ToolOption(name=name, group=TOOL_GROUP[name], sets=list(sets), opt_in=name in opt_in)
        for name, sets in tool_names().items()
    ]


class CategoryOption(BaseModel):
    """A golden area (TC.26, ADR-085): what its questions ask, where they are dealt, what is left out."""

    id: Category
    label: str
    help: str  # one line: what its questions ask
    layers: list[Layer]  # the layers its own questions are dealt in, in the eval's order
    angles: list[str]  # its angles, as a question's `angle` names them
    follow_ups: bool  # its questions are follow-ups: picked, the set needs follow-ups above 0
    available: bool  # it holds a question code can deal (no tool needs ticking)
    why: str | None  # why not, when unavailable
    golden_only: str | None  # what its golden file asks that the generator does not write


def category_options() -> list[CategoryOption]:
    options = []
    for c in CATEGORIES:
        label, help_, golden_only = CATEGORY_INFO[c]
        angles = category_angles(c)
        served = layers_of([c])
        available = dealable(c)
        options.append(
            CategoryOption(
                id=c,
                label=label,
                help=help_,
                layers=[layer for layer in LAYERS if layer in served],
                angles=[a.key for a in angles],
                follow_ups=any(a.after is not None for a in angles),
                available=available,
                why=None if available else "no angle of the generator asks this yet",
                golden_only=golden_only,
            )
        )
    return options


class Options(BaseModel):
    layers: dict[Layer, int]  # the « auto » mix: the eval's own set
    layer_info: list[LayerOption]  # the same, in order, with their words
    categories: list[CategoryOption]  # the golden areas, as chips above the layers
    tools: list[ToolOption]
    groups: list[GroupOption]
    skills: dict[Skill, str]
    min_size: int
    max_size: int  # questions in all, follow-ups included
    max_follow_ups: int
    max_subjects: int
    max_instruction: int
    defaults: SetSettings
    provider: str
    model: str
    running: bool


@router.get("/options")
async def options(
    subjects: Annotated[ReneSubjects, Depends(get_rene_subjects)],
    job: Annotated[SetJob, Depends(get_set_job)],
) -> Options:
    writer = await subjects.writer()
    return Options(
        layers=dict(LAYER_MIX),
        layer_info=[
            LayerOption(id=layer, label=label, help=help_, auto=LAYER_MIX[layer])
            for layer, (label, help_) in LAYER_INFO.items()
        ],
        categories=category_options(),
        tools=tool_options(),
        groups=[GroupOption(id=g, label=label, help=help_) for g, (label, help_) in TOOL_GROUP_INFO.items()],
        skills=dict(SKILL_LABEL),
        min_size=MIN_SIZE,
        max_size=MAX_SIZE,
        max_follow_ups=MAX_FOLLOW_UPS,
        max_subjects=MAX_SUBJECTS,
        max_instruction=MAX_INSTRUCTION,
        defaults=SetSettings(),
        provider=writer.provider,
        model=writer.model,
        running=job.busy,
    )
