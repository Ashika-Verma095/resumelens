"""Explicit integration test for the real model; excluded from normal test runs."""

import pytest

from app.services.embeddings import SentenceTransformerEmbedder


@pytest.mark.slow
def test_real_model_returns_vectors() -> None:
    vectors = SentenceTransformerEmbedder().embed(["A synthetic engineering resume.", "An engineering role."])
    assert len(vectors) == 2
    assert len(vectors[0]) > 0
