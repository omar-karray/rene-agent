"""`make embeddings-parity` (evals/embeddings/parity.py, ADR-055): its fixed sample and its scoring, offline.

The script itself runs live, on both runtimes; here the hashing embedder stands in for both, so identical
runtimes must read as full agreement and a perturbed one as less.
"""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from app.core.embeddings import FakeEmbedder

REPO = Path(__file__).resolve().parents[2]
PARITY_PY = REPO / "evals" / "embeddings" / "parity.py"


@pytest.fixture(scope="module")
def parity() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_parity", PARITY_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_parity"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def test_the_sample_is_fixed_and_covers_every_theme(parity: ModuleType) -> None:
    feedback = REPO / "seed" / "data" / "feedback.json"
    sample = parity.load_sample(feedback, 3)
    assert sample == parity.load_sample(feedback, 3)  # the same every run
    assert len(sample.queries) == len(set(sample.queries)) > 10  # one label per theme
    assert len(sample.documents) <= 3 * len(sample.queries)
    assert "Tâches récurrentes" in sample.queries


def test_identical_runtimes_agree_fully_and_a_perturbed_one_less(parity: ModuleType) -> None:
    fake = FakeEmbedder(dimension=64)
    docs = [
        "export du Gantt en PDF",
        "le Gantt en PDF",
        "notifications Android",
        "SSO SAML",
        "SSO Okta",
        "API",
    ]
    sample = parity.Sample(documents=docs, queries=["Gantt PDF", "SSO"])
    d, q = np.array(fake.embed(docs)), np.array(fake.embed(sample.queries))

    same = parity.report(sample, (d, q), (d, q), "fake vs fake")
    assert "documents cosine(server, in process): mean 1.0000, min 1.0000" in same
    assert "same first 6/6, same order 6/6, shared 5.00/5" in same

    noise = np.random.default_rng(7).normal(scale=0.5, size=d.shape)
    shaken = (d + noise) / np.linalg.norm(d + noise, axis=1, keepdims=True)
    differ = parity.report(sample, (d, q), (shaken, q), "fake vs shaken")
    assert "documents cosine(server, in process): mean 1.0000" not in differ


def test_agreement_counts_first_order_and_overlap(parity: ModuleType) -> None:
    a = parity.agreement([[1, 2, 3], [4, 5, 6]], [[1, 3, 2], [5, 4, 6]])
    assert (a.same_first, a.same_order, a.shared, a.rows) == (1, 0, 3.0, 2)
