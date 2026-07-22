import pytest
from sentinel_web_embeddings.similarity import (
    cosine_distance,
    cosine_similarity,
    l2_distance,
    magnitude,
)


def test_cosine_similarity_identical() -> None:
    a = (1.0, 2.0, 3.0)
    assert pytest.approx(cosine_similarity(a, a)) == 1.0


def test_cosine_similarity_orthogonal() -> None:
    a = (1.0, 0.0)
    b = (0.0, 1.0)
    assert pytest.approx(cosine_similarity(a, b)) == 0.0


def test_cosine_similarity_opposite() -> None:
    a = (1.0, 2.0)
    b = (-1.0, -2.0)
    assert pytest.approx(cosine_similarity(a, b)) == -1.0


def test_cosine_similarity_zero_vectors() -> None:
    assert cosine_similarity((0.0, 0.0), (1.0, 1.0)) == 0.0


def test_cosine_distance_interpretation() -> None:
    assert cosine_distance((1.0, 0.0), (1.0, 0.0)) == 0.0
    assert cosine_distance((1.0, 0.0), (-1.0, 0.0)) == 2.0


def test_magnitude() -> None:
    assert pytest.approx(magnitude((3.0, 4.0))) == 5.0


def test_l2_distance() -> None:
    assert pytest.approx(l2_distance((1.0, 2.0), (4.0, 6.0))) == 5.0


def test_similarity_rejects_dimension_mismatches() -> None:
    with pytest.raises(ValueError, match="Dimension mismatch"):
        cosine_similarity((1.0, 2.0), (1.0, 2.0, 3.0))

    with pytest.raises(ValueError, match="Dimension mismatch"):
        l2_distance((1.0, 2.0), (1.0, 2.0, 3.0))
