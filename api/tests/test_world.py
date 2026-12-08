"""The Cadenza canon is consistent (docs/DATASET.md §6) and its derived facts are computed by code."""

from pathlib import Path

import pytest

from app.seed.world import World, check_integrity, load_world, mrr_eur, segment_of


@pytest.fixture(scope="module")
def world() -> World:
    return load_world()


def test_canon_loads_and_has_no_integrity_violation(world: World) -> None:
    assert check_integrity(world) == []


@pytest.mark.parametrize(
    ("seats", "segment"), [(1, "smb"), (50, "smb"), (51, "mid"), (250, "mid"), (251, "enterprise")]
)
def test_segment_thresholds(world: World, seats: int, segment: str) -> None:
    assert segment_of(world, seats) == segment


def test_mrr_uses_contract_for_enterprise_and_seats_times_price_otherwise(world: World) -> None:
    accounts = {a.id: a for a in world.accounts}

    assert mrr_eur(world, accounts["ACC-01"]) == 21000  # Enterprise contract
    assert mrr_eur(world, accounts["ACC-07"]) == 140 * 19  # Business
    assert mrr_eur(world, accounts["ACC-11"]) == 12 * 9  # Team
    assert mrr_eur(world, accounts["ACC-20"]) == 0  # Gratuit


def test_integrity_check_reports_planted_signal_already_in_backlog(world: World) -> None:
    leaked = world.backlog[7].model_copy(update={"title": "SSO SAML pour les grands comptes"})
    broken = world.model_copy(update={"backlog": [*world.backlog[:7], leaked, *world.backlog[8:]]})

    assert any("SSO / SAML" in e for e in check_integrity(broken))


def test_integrity_check_reports_plan_segment_mismatch(world: World) -> None:
    small_enterprise = world.accounts[0].model_copy(update={"seats": 40})
    broken = world.model_copy(update={"accounts": [small_enterprise, *world.accounts[1:]]})

    errors = check_integrity(broken)
    assert any("inconsistent with segment" in e for e in errors)
    assert any("segment split" in e for e in errors)


def test_forty_three_accounts_split_6_14_23_and_six_personas(world: World) -> None:
    split = {"enterprise": 0, "mid": 0, "smb": 0}
    for a in world.accounts:
        split[segment_of(world, a.seats)] += 1

    assert len(world.accounts) == 43
    assert split == {"enterprise": 6, "mid": 14, "smb": 23}  # wave 2 adds no enterprise account (SSO pool)
    assert {p.id for p in world.personas} == {"sophie", "marc", "lea", "adrien", "noemie", "elise"}
    assert mrr_eur(world, next(a for a in world.accounts if a.id == "ACC-26")) == 7400  # Enterprise contract


def test_integrity_check_reports_missing_persona(world: World) -> None:
    broken = world.model_copy(update={"personas": world.personas[:-1]})

    assert any("personas" in e for e in check_integrity(broken))


def test_integrity_check_reports_scoring_rules_outside_d9_and_fibonacci(world: World) -> None:
    scoring = world.strategy.scoring
    loose = scoring.model_copy(
        update={
            "moscow": scoring.moscow.model_copy(update={"must": 0.7}),
            "effort_tshirt_points": {**scoring.effort_tshirt_points, "M": 4},
        }
    )
    broken = world.model_copy(update={"strategy": world.strategy.model_copy(update={"scoring": loose})})

    errors = check_integrity(broken)
    assert any("D9" in e for e in errors)
    assert any("T-shirt M" in e for e in errors)


def test_the_default_world_follows_the_repo_the_settings_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # TC.32: a runner the console starts in copilot-api calls `load_world()` bare; `/repo` there, not `/seed`
    from app.core.settings import get_settings
    from app.seed.world import default_world_dir

    monkeypatch.setenv("REPO_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        assert default_world_dir() == tmp_path / "seed" / "world"
    finally:
        get_settings.cache_clear()
