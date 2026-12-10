"""The feedback scenario expands deterministically into slots whose labels are true by construction.

docs/DATASET.md §6: counts per signal, spike inside the last 14 days, SSO only from enterprise accounts,
injection and pressure isolated, dates inside the window, referential integrity, assembly of texts.
"""

import json
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.seed.scenario import (
    CHANNELS,
    MAX_FACT_REPEATS_PER_AUTHOR,
    AssemblyError,
    Fact,
    Scenario,
    Slot,
    SlotsFile,
    Text,
    Theme,
    assemble,
    check_scenario,
    default_seed_dir,
    expand,
    fact_fits,
    is_spike,
    labels_from_slots,
    load_scenario,
    load_texts,
)
from app.seed.world import Account, World, load_world, segment_of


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


def test_ids_are_sequential_and_chronological_within_each_wave(scenario: Scenario, slots: list[Slot]) -> None:
    assert [s.id for s in slots] == [f"FB-{i:04d}" for i in range(1, len(slots) + 1)]
    wave = {t.id: t.wave for t in scenario.themes}
    keys = [(wave[s.theme], -s.days_ago, s.time) for s in slots]
    assert keys == sorted(keys)


# Items already written and read, per wave: FB-0001…FB-0273 (wave 1, read by the owner in T2.2), then
# FB-0274…FB-0316 (wave 2). A later wave must leave every one of them byte-identical.
FROZEN_UP_TO_WAVE = {1: 273, 2: 316}


@pytest.mark.parametrize(("wave", "count"), FROZEN_UP_TO_WAVE.items())
def test_a_later_wave_never_renumbers_or_changes_an_earlier_slot(
    world: World, scenario: Scenario, slots: list[Slot], wave: int, count: int
) -> None:
    earlier = scenario.model_copy(update={"themes": [t for t in scenario.themes if t.wave <= wave]})
    alone = expand(world, earlier)

    assert len(alone) == count
    assert slots[: len(alone)] == alone
    assert all(scenario.theme(s.theme).wave > wave for s in slots[len(alone) :])


def test_later_waves_leave_day_0_to_wave_1(scenario: Scenario, slots: list[Slot]) -> None:
    # `make seed` anchors dates on the last item of day 0 (app/seed/load.py): a later wave must not move it
    assert all(s.days_ago >= 1 for s in slots if scenario.theme(s.theme).wave > 1)


def test_counts_per_theme_and_channel_match_the_spec(scenario: Scenario, slots: list[Slot]) -> None:
    counts = Counter((s.theme, s.channel) for s in slots)
    for theme in scenario.themes:
        if theme.live_inject:
            continue
        for channel in CHANNELS:
            assert counts[(theme.id, channel)] == theme.channels.get(channel, 0), (theme.id, channel)


def test_volume_targets(slots: list[Slot]) -> None:
    per_channel = Counter(s.channel for s in slots)

    assert 470 <= len(slots) <= 500  # 273 in wave 1, 43 in wave 2, 170 in wave 3
    assert 150 <= per_channel["email"] <= 175
    assert 145 <= per_channel["intake"] <= 170
    assert 150 <= per_channel["comment"] + per_channel["inapp"] <= 180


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


# ── Facts fit the account, the author and the comment target (T2.2 prep) ───────────────


def _accounts(world: World) -> dict[str, Account]:
    return {a.id: a for a in world.accounts}


def _picked(slot: Slot, scenario: Scenario) -> list[str]:
    """The slot's own facts: everything but the theme's must_mention."""
    return [f for f in slot.facts if f not in scenario.theme(slot.theme).must_mention]


def test_every_fact_fits_the_account_plan_and_author(
    world: World, scenario: Scenario, slots: list[Slot]
) -> None:
    accounts = _accounts(world)
    misfits = [
        (s.id, text)
        for s in slots
        for text in _picked(s, scenario)
        if not fact_fits(scenario.theme(s.theme).fact(text), accounts[s.account_id], s.author.persona)
    ]

    assert misfits == []


def test_billing_facts_match_the_plan(slots: list[Slot]) -> None:
    paid_only = ("facture", "carte bancaire", "adresse de facturation", "ajouter des sièges")
    for s in _of(slots, "admin_billing"):
        if s.plan == "free":
            assert not any(word in f for f in s.facts for word in paid_only), s.id
        else:
            assert not any("offre Gratuit" in f for f in s.facts), s.id


def test_industry_specific_facts_come_from_the_right_accounts(world: World, slots: list[Slot]) -> None:
    hardware = {"ACC-32", "ACC-34", "ACC-39"}  # robots, synthesizers, drones
    health = {a.id for a in world.accounts if "santé" in a.industry.lower()}
    for s in slots:
        for f in s.facts:
            if "HDS" in f:
                assert s.account_id in health, s.id
            if any(w in f for w in ("composants", "jalons longs du matériel", "firmware")):
                assert s.account_id in hardware, s.id
            if "offre Enterprise" in f and s.theme != "sso_saml":
                assert s.plan == "enterprise", s.id


def test_security_personas_do_not_ask_end_user_how_tos(slots: list[Slot]) -> None:
    end_user = ("zoom", "limites WIP", "vélocité", "vue calendrier")
    for s in _of(slots, "howto"):
        if s.author.persona in {"marc", "noemie"}:
            assert not any(w in f for f in s.facts for w in end_user), s.id


def test_comments_sit_under_an_item_their_facts_are_about(scenario: Scenario, slots: list[Slot]) -> None:
    for s in slots:
        if s.channel != "comment":
            continue
        theme = scenario.theme(s.theme)
        if not theme.fact_scoped_targets:
            assert s.comment_on in theme.comment_targets, s.id
            continue
        targets = {t for text in _picked(s, scenario) for t in theme.fact(text).targets}
        assert s.comment_on in targets, (s.id, s.comment_on, s.facts)


def test_sso_comments_on_two_factor_item_say_it_does_not_replace_sso(slots: list[Slot]) -> None:
    on_2fa = [s for s in _of(slots, "sso_saml") if s.comment_on == "BL-20"]

    assert on_2fa
    assert all(any("double authentification" in f for f in s.facts) for s in on_2fa)


def test_no_author_repeats_the_same_fact_more_than_twice(scenario: Scenario, slots: list[Slot]) -> None:
    uses = Counter((s.theme, s.author.email, f) for s in slots for f in _picked(s, scenario))

    assert {k: n for k, n in uses.items() if n > MAX_FACT_REPEATS_PER_AUTHOR} == {}


def test_urgent_slots_carry_a_stake(scenario: Scenario, slots: list[Slot]) -> None:
    for s in slots:
        theme = scenario.theme(s.theme)
        if s.urgency == 3 and not theme.stake_in_subject:
            assert any(theme.fact(f).stake for f in _picked(s, scenario)), (s.id, s.facts)


def test_every_fact_of_a_theme_is_used(scenario: Scenario, slots: list[Slot]) -> None:
    for theme in scenario.themes:
        if theme.live_inject:
            continue
        used = {f for s in _of(slots, theme.id) for f in s.facts}
        assert {f.text for f in theme.facts} <= used, theme.id


def test_slack_duplicate_facts_describe_the_annoyance_not_a_wish(slots: list[Slot]) -> None:
    for s in _of(slots, "slack_duplicates"):
        assert not any("il faudrait" in f for f in s.facts), s.id


def _theme_spec(**overrides: object) -> dict[str, object]:
    spec: dict[str, object] = {
        "id": "t",
        "label": "Thème",
        "kind": "feature_request",
        "expected_outcome": "new_feature",
        "brief": "…",
        "accounts": ["ACC-11"],
        "channels": {"email": 1},
        "dates": [{"days": [0, 0], "n": 1}],
        "sentiment": [0.0, 0.0],
        "urgency": {2: 1},
        "facts": ["un fait"],
    }
    return {**spec, **overrides}


def test_a_fact_is_a_string_or_a_mapping_with_conditions() -> None:
    theme = Theme.model_validate(_theme_spec(facts=["simple", {"text": "payant", "plans": ["team"]}]))

    assert theme.fact("simple") == Fact(text="simple")
    assert theme.fact("payant").plans == ["team"]
    with pytest.raises(ValidationError):
        Theme.model_validate(_theme_spec(facts=[{"text": "x", "typo": True}]))


def test_urgency_3_needs_a_stake_fact_or_a_stake_in_the_subject() -> None:
    with pytest.raises(ValidationError, match="urgency 3"):
        Theme.model_validate(_theme_spec(urgency={3: 1}))
    Theme.model_validate(_theme_spec(urgency={3: 1}, stake_in_subject=True))
    Theme.model_validate(_theme_spec(urgency={3: 1}, facts=[{"text": "audit", "stake": True}]))


def test_check_scenario_reports_bad_fact_conditions(world: World, scenario: Scenario) -> None:
    bad = Theme.model_validate(
        _theme_spec(
            channels={"comment": 1},
            comment_targets=["BL-02"],
            facts=[
                {"text": "a", "plans": ["platinum"]},
                {"text": "b", "accounts": ["ACC-01"]},
                {"text": "c", "targets": ["BL-99"]},
                {"text": "d", "plans": ["free"]},  # ACC-11 is on Team: fits nobody
            ],
        )
    )
    broken = scenario.model_copy(update={"themes": [*scenario.themes, bad]})

    errors = "\n".join(check_scenario(world, broken))
    assert "unknown plans ['platinum']" in errors
    assert "accounts ['ACC-01'] are not in the theme's accounts" in errors
    assert "unknown backlog items ['BL-99']" in errors
    assert "'d': fits no author" in errors
    assert "comment targets ['BL-02'] are the target of no fact" in errors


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
