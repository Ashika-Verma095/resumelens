"""Unit tests for deterministic score components."""

from types import SimpleNamespace

import pytest

from app.services.scoring import (
    SIM_CEIL, SIM_FLOOR, calculate_overall_score, keyword_match_score,
    semantic_similarity_score, structure_quality_score,
)


class FixedEmbedder:
    """Return fixed vectors without loading a model."""

    def __init__(self, vectors: list[list[float]]) -> None:
        self.vectors = vectors

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.vectors


def test_keyword_match_and_empty_jd() -> None:
    assert keyword_match_score(["Python", "SQL", "SQL"], ["python"]) == 50
    assert keyword_match_score([], ["python"]) is None


def test_semantic_similarity_rescales_and_clamps() -> None:
    assert semantic_similarity_score("a", "b", FixedEmbedder([[1, 0], [1, 0]])) == 100
    assert semantic_similarity_score("a", "b", FixedEmbedder([[1, 0], [0, 1]])) == 0
    # A negative cosine remains clamped to zero.
    assert semantic_similarity_score("a", "b", FixedEmbedder([[1, 0], [-1, 0]])) == 0
    assert SIM_CEIL > SIM_FLOOR


def test_semantic_empty_and_zero_vectors_return_none() -> None:
    assert semantic_similarity_score("", "b", FixedEmbedder([[1], [1]])) is None
    assert semantic_similarity_score("a", "b", FixedEmbedder([[0], [0]])) is None


def test_structure_points_cover_each_rule() -> None:
    profile = SimpleNamespace(name="Synthetic Person", email="person@example.test", phone="+15555550100")
    dates = [SimpleNamespace(section="experience", invalid=False, start="2020", end="2022", is_present=False)]
    text = "- bullet\n" + "word " * 300
    score, breakdown = structure_quality_score(
        ["summary", "skills", "experience", "education", "projects"], profile, dates, text
    )
    assert score == 100
    assert set(breakdown) == {
        "summary", "skills", "experience", "education", "projects", "contact",
        "experience_dates", "bullets", "reasonable_length", "name", "word_count",
    }
    for key in breakdown:
        reduced_profile = SimpleNamespace(name=None, email=None, phone=None)
        reduced_score, reduced = structure_quality_score([], reduced_profile, [], "short text")
        assert reduced_score == 0
        if key == "word_count":
            assert reduced[key] == 2
        else:
            assert reduced[key] == 0
    assert breakdown["word_count"] == len(text.split())


def test_structure_rejects_invalid_experience_period() -> None:
    profile = SimpleNamespace(name=None, email=None, phone=None)
    invalid = SimpleNamespace(section="experience", invalid=True, start="2020", end="2021", is_present=False)
    _, breakdown = structure_quality_score([], profile, [invalid], "brief")
    assert breakdown["experience_dates"] == 0


@pytest.mark.parametrize(
    ("sections", "profile", "dates", "text", "component", "expected"),
    [
        (["summary"], SimpleNamespace(name=None, email=None, phone=None), [], "brief", "summary", 8),
        ([], SimpleNamespace(name=None, email=None, phone=None), [], "brief", "contact", 0),
        ([], SimpleNamespace(name=None, email="a@b.test", phone="1234567890"), [], "brief", "contact", 15),
        ([], SimpleNamespace(name=None, email=None, phone=None), [SimpleNamespace(section="experience", invalid=False, start="2020", end=None, is_present=True)], "brief", "experience_dates", 15),
        ([], SimpleNamespace(name=None, email=None, phone=None), [], "- item", "bullets", 10),
        ([], SimpleNamespace(name=None, email=None, phone=None), [], "word " * 250, "reasonable_length", 10),
        ([], SimpleNamespace(name="Synthetic Person", email=None, phone=None), [], "brief", "name", 10),
    ],
)
def test_structure_individual_point_rules(
    sections: list[str], profile: object, dates: list[object], text: str,
    component: str, expected: int,
) -> None:
    """Each transparent structure criterion awards only its documented points."""
    _score, breakdown = structure_quality_score(sections, profile, dates, text)
    assert breakdown[component] == expected


def test_overall_score_renormalizes_missing_components_and_rounds() -> None:
    score, components = calculate_overall_score(None, 80, 60)
    assert score == 73  # (80*.4 + 60*.2) / .6
    assert components == {"keyword_match": None, "semantic_similarity": 80, "structure_quality": 60}
    assert calculate_overall_score(75, 75, 75)[0] == 75


def test_overall_requires_a_component() -> None:
    with pytest.raises(ValueError):
        calculate_overall_score(None, None, None)  # type: ignore[arg-type]
