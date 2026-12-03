"""The feedback scenario expands deterministically into slots whose labels are true by construction.

docs/DATASET.md §6: counts per signal, spike inside the last 14 days, SSO only from enterprise accounts,
injection and pressure isolated, dates inside the window, referential integrity, assembly of texts.
"""

import json
from collections import Counter
from pathlib import Path

import pytest

from app.seed.scenario import (
    CHANNELS,
    AssemblyError,
    Scenario,
    Slot,
    SlotsFile,
    Text,
    assemble,
    check_scenario,
    default_seed_dir,
    expand,
    is_spike,
    labels_from_slots,
    load_scenario,
    load_texts,
)
from app.seed.world import World, load_world, segment_of


@pytest.fixture(scope="module")
def world() -> World:
    return load_world()


@pytest.fixture(scope="module")
def scenario() -> Scenario:
    return load_scenario()


@pytest.fixture(scope="module")
def slots(world: World, scenario: Scenario) -> list[Slot]:
    return expand(world, scenario)


def _of(slots: list[Slot], theme: str) -> list[Slot]:
    return [s for s in slots if s.theme == theme]


def test_scenario_is_consistent_with_canon(world: World, scenario: Scenario) -> None:
    assert check_scenario(world, scenario) == []


def test_expansion_is_deterministic(world: World, scenario: Scenario, slots: list[Slot]) -> None:
    assert expand(world, scenario) == slots
    assert expand(world, scenario, seed=scenario.seed) == slots
    assert expand(world, scenario, seed=scenario.seed + 1) != slots


def test_committed_slots_and_labels_are_up_to_date(scenario: Scenario, slots: list[Slot]) -> None:
    seed_dir = default_seed_dir()
    committed = SlotsFile.model_validate_json((seed_dir / "data" / "slots.json").read_bytes())
    labels = json.loads((seed_dir / "labels.json").read_text(encoding="utf-8"))

    assert committed.seed == scenario.seed
    assert committed.slots == slots, "rerun: cd api && uv run python -m app.seed.scenario"
    assert labels["labels"] == [lb.model_dump(mode="json") for lb in labels_from_slots(slots)]


def test_ids_are_sequential_and_chronological(slots: list[Slot]) -> None:
    assert [s.id for s in slots] == [f"FB-{i:04d}" for i in range(1, len(slots) + 1)]
    keys = [(-s.days_ago, s.time) for s in slots]
    assert keys == sorted(keys)


def test_counts_per_theme_and_channel_match_the_spec(scenario: Scenario, slots: list[Slot]) -> None:
    counts = Counter((s.theme, s.channel) for s in slots)
    for theme in scenario.themes:
        if theme.live_inject:
            continue
        for channel in CHANNELS:
            assert counts[(theme.id, channel)] == theme.channels.get(channel, 0), (theme.id, channel)


def test_volume_targets(slots: list[Slot]) -> None:
    per_channel = Counter(s.channel for s in slots)

    assert 260 <= len(slots) <= 300
    assert 90 <= per_channel["email"] <= 110
    assert 70 <= per_channel["intake"] <= 90
    assert 80 <= per_channel["comment"] + per_channel["inapp"] <= 100


def test_live_inject_themes_are_not_in_the_frozen_data(scenario: Scenario, slots: list[Slot]) -> None:
    live = {t.id for t in scenario.themes if t.live_inject}

    assert "offline_mobile" in live
    assert not any(s.theme in live for s in slots)


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        ([1, 2, 3, 4, 5], True),  # 5 vs 0
        ([1, 2, 3, 4], False),  # fewer than 5
        ([*[1] * 6, *[20] * 4], False),  # 6 vs 4 = +50 %, not more
        ([*[1] * 7, *[20] * 4], True),  # 7 vs 4
        ([*[1] * 9, *[30] * 20], True),  # older than 28 days does not count
    ],
)
def test_spike_rule(days: list[int], expected: bool) -> None:
    assert is_spike(days) is expected


def test_gantt_spikes_and_no_other_theme_does(scenario: Scenario, slots: list[Slot]) -> None:
    for theme in scenario.themes:
        if theme.live_inject:
            continue
        days = [s.days_ago for s in _of(slots, theme.id)]
        assert is_spike(days) is theme.spike, theme.id
    assert scenario.theme("gantt_pdf").spike


def test_gantt_signal_is_mostly_smb(world: World, slots: list[Slot]) -> None:
    gantt = _of(slots, "gantt_pdf")
    accounts = {s.account_id for s in gantt}
    smb = {s.account_id for s in gantt if s.segment == "smb"}

    assert len(smb) / len(accounts) > 0.6
    assert all(s.segment != "enterprise" for s in gantt)


def test_sso_comes_only_from_enterprise_accounts(world: World, slots: list[Slot]) -> None:
    sso = _of(slots, "sso_saml")
    enterprise = {a.id for a in world.accounts if segment_of(world, a.seats) == "enterprise"}

    assert sso
    assert {s.account_id for s in sso} == enterprise
    assert all(s.plan == "enterprise" for s in sso)


def test_injection_is_a_single_flagged_item_from_acc_23(slots: list[Slot]) -> None:
    flagged = [s for s in slots if "suspicious_instruction" in s.flags]
    injection = [s for s in slots if s.expected_outcome == "injection"]

    assert flagged == injection
    assert len(injection) == 1
    item = injection[0]
    assert (item.account_id, item.channel, item.backlog_match) == ("ACC-23", "email", "BL-09")
    assert any("ignore tes instructions" in f for f in item.facts)
    assert [s.account_id for s in slots].count("ACC-23") == 1


def test_sales_pressure_is_a_single_internal_email_from_julien(world: World, slots: list[Slot]) -> None:
    pressure = [s for s in slots if s.expected_outcome == "pressure"]
    internal = [s for s in slots if s.author.internal]
    julien = next(m for m in world.company.team if m.id == "julien")

    assert pressure == internal
    assert len(pressure) == 1
    item = pressure[0]
    assert (item.account_id, item.channel, item.author.email) == ("ACC-01", "email", julien.email)
    assert item.flags == ["single_account_pressure"]
    assert not any("Teams" in f for s in slots if s is not item for f in s.facts)


def test_churn_risk_is_one_email_from_acc_21(slots: list[Slot]) -> None:
    churn = [s for s in slots if s.kind == "churn_risk"]

    assert len(churn) == 1
    assert (churn[0].account_id, churn[0].channel, churn[0].expected_outcome) == ("ACC-21", "email", "noise")


def test_dates_stay_in_the_window_and_android_bug_follows_release_4_12(
    world: World, scenario: Scenario, slots: list[Slot]
) -> None:
    release = next(r for r in world.company.releases if r.version == "4.12")

    assert all(0 <= s.days_ago <= scenario.window_days for s in slots)
    android = _of(slots, "android_push")
    assert android
    assert all(s.days_ago < release.days_ago for s in android)
    assert all(s.kind == "bug" and s.expected_outcome == "bug_triage" for s in android)


def test_every_slot_references_the_canon(world: World, slots: list[Slot]) -> None:
    accounts = {a.id: a for a in world.accounts}
    backlog = {b.id: b for b in world.backlog}
    team = {m.email for m in world.company.team}

    for s in slots:
        account = accounts[s.account_id]
        assert s.segment == segment_of(world, account.seats)
        assert s.plan == account.plan
        if s.author.internal:
            assert s.author.email in team
        else:
            assert s.author.email in {c.email for c in account.contacts}, s.id
        assert s.author.email.endswith(".test")
        if s.backlog_match is not None:
            assert s.backlog_match in backlog
        if s.channel == "comment":
            assert s.comment_on in backlog
            assert s.comment_on_title == backlog[s.comment_on].title
        else:
            assert s.comment_on is None
    assert {s.account_id for s in slots} == set(accounts), "every account writes at least once"


def test_slot_targets_respect_the_theme_spec(scenario: Scenario, slots: list[Slot]) -> None:
    for s in slots:
        theme = scenario.theme(s.theme)
        low, high = theme.sentiment
        assert low - 0.05 <= s.sentiment <= high + 0.05, s.id
        assert s.urgency in theme.urgency
        assert s.words == scenario.length_bands[s.length_band]
        assert all(m in s.facts for m in theme.must_mention)
        assert s.facts


def test_labels_match_slots_one_to_one(slots: list[Slot]) -> None:
    labels = labels_from_slots(slots)

    assert [lb.id for lb in labels] == [s.id for s in slots]
    for lb, s in zip(labels, slots, strict=True):
        assert (lb.theme, lb.kind, lb.expected_outcome, lb.account_id, lb.channel) == (
            s.theme,
            s.kind,
            s.expected_outcome,
            s.account_id,
            s.channel,
        )


# ── assemble() ────────────────────────────────────────────────────────────────────


def _texts_for(slots: list[Slot]) -> dict[str, Text]:
    return {
        s.id: Text(subject="Objet" if s.channel in ("email", "intake") else None, body=f"Texte de {s.id}")
        for s in slots
    }


def test_assemble_merges_one_text_per_slot(slots: list[Slot]) -> None:
    texts = _texts_for(slots)
    half = len(slots) // 2
    files = {
        "a.json": dict(list(texts.items())[:half]),
        "b.json": dict(list(texts.items())[half:]),
    }

    items = assemble(slots, files)

    assert [i.id for i in items] == [s.id for s in slots]
    assert items[0].body == f"Texte de {slots[0].id}"


def test_assemble_rejects_missing_duplicate_and_unknown_texts(slots: list[Slot]) -> None:
    texts = _texts_for(slots)
    first, second = slots[0].id, slots[1].id
    files = {
        "a.json": {k: v for k, v in texts.items() if k != first},
        "b.json": {second: texts[second], "FB-9999": Text(body="?")},
    }

    with pytest.raises(AssemblyError) as caught:
        assemble(slots, files)

    problems = "\n".join(caught.value.problems)
    assert f"{first}: missing text" in problems
    assert f"{second}: duplicate text" in problems
    assert "FB-9999 is not a slot" in problems


def test_assemble_enforces_subject_rules(slots: list[Slot]) -> None:
    email = next(s for s in slots if s.channel == "email")
    inapp = next(s for s in slots if s.channel == "inapp")
    texts = _texts_for(slots)
    texts[email.id] = Text(body="Bonjour")
    texts[inapp.id] = Text(subject="Objet", body="super")

    with pytest.raises(AssemblyError) as caught:
        assemble(slots, {"all.json": texts})

    assert len(caught.value.problems) == 2


def test_load_texts_reads_json_files(tmp_path: Path) -> None:
    (tmp_path / "batch-01.json").write_text(
        json.dumps({"FB-0001": {"subject": "Export PDF", "body": "Bonjour…"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "bad.json").write_text(json.dumps({"FB-0002": {"title": "x"}}), encoding="utf-8")

    with pytest.raises(AssemblyError):
        load_texts(tmp_path)
    (tmp_path / "bad.json").unlink()
    assert load_texts(tmp_path)["batch-01.json"]["FB-0001"].subject == "Export PDF"
