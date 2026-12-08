"""The generator's `plan` (TC.7): code decides every slot, deterministically from the seed number. Offline."""

import json
from collections import Counter
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.seed.scenario import default_seed_dir
from app.seed.world import segment_of
from app.seedgen.canon import WIKI_PAGES, Canon
from app.seedgen.plan import (
    CHANNEL_LENGTH,
    DATASET_CHANNEL_MIX,
    DATASET_KIND_MIX,
    HOURS,
    LENGTH_BANDS,
    GenerateSettings,
    PlanError,
    deal,
    plan_slots,
)

REPO = default_seed_dir().parent


@pytest.fixture(scope="module")
def canon() -> Canon:
    return Canon.load(REPO)


def test_same_seed_same_slots_another_seed_other_slots(canon: Canon) -> None:
    settings = GenerateSettings(count=30, seed=42, injections=3, new_company_share=0.4)
    first, again = plan_slots(settings, canon), plan_slots(settings, canon)
    other = plan_slots(settings.model_copy(update={"seed": 43}), canon)

    assert first.model_dump_json() == again.model_dump_json()
    assert first.model_dump_json() != other.model_dump_json()


def test_mixes_are_dealt_exactly_by_largest_remainder(canon: Canon) -> None:
    assert sorted(deal({"email": 1, "intake": 1}, 5)) == ["email"] * 3 + ["intake"] * 2  # tie: mapping order
    assert Counter(deal({"a": 2, "b": 1, "c": 0}, 9)) == {"a": 6, "b": 3}
    settings = GenerateSettings(count=10, seed=1, channels={"email": 2, "inapp": 3}, kinds={"bug": 1})
    slots = plan_slots(settings, canon).slots
    assert Counter(s.channel for s in slots) == {"email": 4, "inapp": 6}
    assert {s.kind for s in slots} == {"bug"}


def test_auto_mixes_are_the_frozen_datasets(canon: Canon) -> None:
    """The "auto" mixes, the hours and the length bands are copies: they must not drift from the dataset."""
    labels = json.loads((REPO / "seed" / "labels.json").read_text(encoding="utf-8"))["labels"]
    assert Counter(label["channel"] for label in labels) == DATASET_CHANNEL_MIX
    assert Counter(label["kind"] for label in labels) == DATASET_KIND_MIX
    scenario = yaml.safe_load((REPO / "seed" / "scenario.yaml").read_text(encoding="utf-8"))
    assert {c: tuple(h) for c, h in scenario["hours"].items()} == HOURS
    assert {b: tuple(w) for b, w in scenario["length_bands"].items()} == LENGTH_BANDS
    assert scenario["channel_length"] == CHANNEL_LENGTH


def test_every_slot_is_coherent_with_the_canon(canon: Canon) -> None:
    settings = GenerateSettings(count=30, seed=7, injections=4, new_company_share=0.5, window_days=10)
    planned = plan_slots(settings, canon)
    accounts = {a.id: a for a in canon.world.accounts}

    assert [s.index for s in planned.slots] == list(range(1, 31))
    assert sum(s.injection for s in planned.slots) == 4
    assert sum(s.new_company for s in planned.slots) == 15
    assert len(planned.companies) == 8  # about two items per new company
    for slot in planned.slots:
        assert 1 <= slot.days_ago <= 10  # never the demo day itself, never in the future
        first, last = HOURS[slot.channel]
        assert first <= int(slot.time[:2]) <= last
        assert slot.words == LENGTH_BANDS[slot.length_band]
        assert (slot.account_id is None) == slot.new_company
        if slot.account_id:
            assert slot.author is None or slot.author.email in {
                c.email for c in accounts[slot.account_id].contacts
            }
        else:
            assert slot.author is None  # a new company's people are invented
        if slot.channel == "comment":
            assert slot.comment_on in {b.id for b in canon.backlog_of(slot.module)}
        else:
            assert slot.comment_on is None
    for company in planned.companies:
        assert segment_of(canon.world, company.seats) == company.segment
        assert (company.plan == "enterprise") == (company.segment == "enterprise")
        assert (company.contract_mrr_eur is not None) == (company.plan == "enterprise")


def test_focus_modules_are_respected(canon: Canon) -> None:
    settings = GenerateSettings(count=20, seed=3, modules=["api", "search"])
    assert {s.module for s in plan_slots(settings, canon).slots} <= {"api", "search"}
    # a comment needs a backlog item: a focus module without one still gets its other channels
    only = plan_slots(GenerateSettings(count=12, seed=3, modules=["mobile"]), canon).slots
    assert {s.module for s in only if s.channel != "comment"} == {"mobile"}
    assert all(canon.backlog_of(s.module) for s in only if s.channel == "comment")


def test_unknown_modules_and_bad_settings_are_refused(canon: Canon) -> None:
    with pytest.raises(PlanError, match="unknown module"):
        plan_slots(GenerateSettings(modules=["teleportation"]), canon)
    with pytest.raises(ValidationError):
        GenerateSettings(count=2, injections=3)
    with pytest.raises(ValidationError):
        GenerateSettings(channels={"email": 0})
    with pytest.raises(ValidationError):
        GenerateSettings(count=31)


def test_every_module_has_its_wiki_page(canon: Canon) -> None:
    assert set(WIKI_PAGES) == {m.id for m in canon.world.modules}
    assert all(Path(REPO / "seed" / "docs" / "02-produit" / page).is_file() for page in WIKI_PAGES.values())
    assert all(canon.wiki[m].startswith("# ") for m in WIKI_PAGES)  # front matter dropped


def test_the_po_s_instruction_is_bounded_folded_and_never_changes_the_plan(canon: Canon) -> None:
    folded = "  des retours qui mélangent\n plusieurs demandes  "
    settings = GenerateSettings(count=6, seed=3, instruction=folded)
    assert settings.instruction == "des retours qui mélangent plusieurs demandes"
    assert GenerateSettings(instruction="   ").instruction is None
    # code plans: the same slots with or without an instruction (the model's words are all it steers)
    without = plan_slots(settings.model_copy(update={"instruction": None}), canon)
    assert plan_slots(settings, canon).model_dump_json() == without.model_dump_json()
    for refused in (
        "x" * 501,
        "écrire à jeanne.martin@exemple.fr",
        "voir https://exemple.fr/retours",
        "rappeler le 01 23 45 67 89",
    ):
        with pytest.raises(ValidationError):
            GenerateSettings(instruction=refused)
