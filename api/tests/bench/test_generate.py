"""The generator's frame and the import, on a target that is not René (ADR-120): the core writes a set about
whatever a `SubjectSource` offers, and refuses a file with the target's own words. Offline: a scripted source,
a scripted model, a temp folder."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import BaseMessage, HumanMessage
from pydantic import BaseModel, Field

from app.bench.sets import SetImportError, SetQuestion, Shortfall, dump, import_set, read_set
from app.bench.sets.generate import (
    Call,
    GenContext,
    GenSettings,
    Picked,
    Subject,
    Writer,
    generate_set,
)
from app.core.llm import Check, LLMOutputError, Structured
from tests.bench.support.sets import SET_ID, T0, question, question_set
from tests.bench.support.target import FakeTarget

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class Settings(GenSettings):
    size: int = Field(default=3, ge=1)


class Fruit(Subject):
    word: str


class Draft(BaseModel):
    question: str


class Name(BaseModel):
    title: str


def _check(word: str) -> Check[Draft]:
    def check(draft: Draft) -> Draft:
        if word not in draft.question:
            raise ValueError(f"name {word}")
        return draft

    return check


@dataclass
class Fruits:
    """A target's subjects: a basket of fruit; a question per fruit, a follow-up after the first."""

    basket: list[str]
    prompts: Mapping[str, str] = field(default_factory=lambda: {"fruit": "1"})

    def settings(self, data: Mapping[str, Any]) -> Settings:
        return Settings.model_validate(data)

    async def writer(self) -> Writer:
        raise AssertionError("the route's, not the frame's")

    async def busy(self) -> str | None:
        return None

    async def read_state(self) -> list[str]:
        return self.basket

    def pick(self, settings: Settings, state: list[str]) -> Picked[Fruit]:
        chosen = state[: settings.size]
        subjects = [Fruit(index=i, angle="count", layer="fruit", word=w) for i, w in enumerate(chosen, 1)]
        subjects.append(Fruit(index=len(chosen) + 1, angle="again", layer="fruit", word=chosen[0], follows=1))
        short = (
            [Shortfall(layer="fruit", asked=settings.size, got=len(chosen))]
            if len(chosen) < settings.size
            else []
        )
        return Picked(subjects=subjects, shortfall=short)

    def draft(self, subject: Fruit, settings: Settings) -> Call[Draft]:
        return Call(Draft, [HumanMessage(subject.word)], _check(subject.word), lambda d: d.question)

    def title(self, written: Sequence[tuple[Fruit, str]], settings: Settings) -> Call[Name]:
        return Call(Name, [HumanMessage("title")], None, lambda n: n.title)

    def question(
        self, subject: Fruit, text: str, state: list[str], number: int, follows: str | None
    ) -> SetQuestion:
        return question(f"q{number:02d}", text, layer=subject.layer, angle=subject.angle, follows=follows)

    def state_read(self, state: list[str]) -> dict[str, Any]:
        return {"fruits": len(state)}


class Model:
    """Words each question with its fruit, but « pear »; names the set; reports its tokens."""

    async def structured[T: BaseModel](
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> Structured[T]:
        word = str(messages[0].content)
        raw = (
            {"title": "Fruit"}
            if schema is Name
            else {"question": "How many?" if word == "pear" else f"{word}?"}
        )
        value = schema.model_validate(raw)
        if check is not None:
            try:
                value = check(value)
            except ValueError as e:  # the client's retry, spent: the question is dropped
                raise LLMOutputError(str(e)) from e
        return Structured(value, "fake", "fake-model", 1, 0.0, input_tokens=10, output_tokens=2)


async def test_the_frame_writes_a_set_about_any_target_s_subjects(tmp_path: Path) -> None:
    source = Fruits(["apple", "pear", "plum"])
    ctx = GenContext(source, Model(), tmp_path, SET_ID, T0, "fake", "fake-model")
    path = await generate_set(Settings(size=4, seed=2), ctx)

    qs = read_set(tmp_path, SET_ID)
    assert path == tmp_path / f"{SET_ID}.yaml"
    assert [(q.id, q.text, q.follows) for q in qs.questions] == [
        ("q01", "apple?", None),
        ("q02", "plum?", None),
        ("q03", "apple?", "q01"),
    ]
    assert [(d.index, d.reason) for d in qs.dropped] == [(2, "name pear")]  # the check's words, kept
    assert qs.shortfall == [Shortfall(layer="fruit", asked=4, got=3)]
    assert (qs.title, qs.settings, qs.state, qs.prompts) == (
        "Fruit",
        {"seed": 2, "size": 4},
        {"fruits": 3},
        {"fruit": "1"},
    )
    assert (qs.usage.calls, qs.usage.input_tokens, qs.usage.output_tokens) == (4, 40, 8)


def test_an_import_names_the_target_s_words_beside_the_format_s() -> None:
    target = FakeTarget(words=["objects"])
    good = dump(question_set(question("q01", "Combien ?")))
    qs, _ = import_set(good, "qs-20261210-090000-0001", T0, check=target.check_set)
    assert qs.questions[0].layer == "objects" and qs.questions[0].expected == question("q01", "x").expected

    odd = dump(question_set(question("q01", "Combien ?", layer="weather")))
    with pytest.raises(SetImportError, match=r"questions\.0\.layer: not a layer of the fake target"):
        import_set(odd, "qs-20261210-090000-0002", T0, check=target.check_set)
    assert import_set(odd, "qs-20261210-090000-0003", T0)[0].questions[0].layer == "weather"  # no target: any
    both = odd.replace("refs:", "ghost: 1\n  refs:", 1)
    with pytest.raises(SetImportError, match=r"(?s)questions\.0\.ghost.*questions\.0\.layer"):
        import_set(both, "qs-20261210-090000-0004", T0, check=target.check_set)
