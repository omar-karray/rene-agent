"""`GET /strategy` (TT.5, explain-only): the lenses as `strategy.yaml` defines them, from the real canon."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings, get_settings
from app.main import app
from app.prioritization.strategy import LENS_PAGE, get_world
from app.seed.scenario import default_seed_dir
from app.seed.world import load_world

WORLD = load_world(default_seed_dir() / "world")


@pytest.fixture
def strategy() -> Iterator[Any]:
    app.dependency_overrides[get_world] = lambda: WORLD
    app.dependency_overrides[get_settings] = lambda: Settings(cadenza_wiki_url="https://wiki.example.test/")
    response = TestClient(app).get("/strategy")
    assert response.status_code == 200, response.text
    yield response.json()
    for dependency in (get_world, get_settings):
        app.dependency_overrides.pop(dependency, None)


def test_every_lens_comes_with_its_weights_as_the_ranking_reads_them(strategy: Any) -> None:
    assert [lens["id"] for lens in strategy["lenses"]] == [lens.id for lens in WORLD.strategy.lenses]
    enterprise = next(lens for lens in strategy["lenses"] if lens["id"] == "croissance_enterprise")
    assert enterprise["name"] == "Croissance enterprise"
    assert enterprise["segment_weights"] == {"smb": 0.8, "mid": 1.0, "enterprise": 1.6}


def test_a_lens_carries_the_key_results_it_serves(strategy: Any) -> None:
    smb = next(lens for lens in strategy["lenses"] if lens["id"] == "retention_smb")

    assert [o["id"] for o in smb["okrs"]] == ["O2"]
    assert smb["okrs"][0]["key_results"][0] == {
        "id": "KR2.1",
        "text": "Ramener le churn mensuel des comptes TPE / PME de 2,1 % à 1,5 %",
    }
    assert [o["id"] for o in strategy["okrs"]] == ["O1", "O2", "O3"]  # O3 is served by no lens


def test_the_wiki_link_points_at_the_lens_page_that_exists(strategy: Any) -> None:
    assert strategy["wiki_url"] == f"https://wiki.example.test/{LENS_PAGE}"
    folder, slug = LENS_PAGE.strip("/").split("/")
    pages = list((default_seed_dir() / "docs").glob(f"*-{folder}/*.md"))
    assert any(f"slug: {slug}\n" in page.read_text(encoding="utf-8") for page in pages)
