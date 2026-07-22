"""Pure-function similarity helpers for comparing embedding vectors."""

from __future__ import annotations

import math
from typing import Sequence


def _require_matching_dimensions(a: Sequence[float], b: Sequence[float]) -> None:
    if len(a) != len(b):
        raise ValueError(f"Dimension mismatch: {len(a)} vs {len(b)}")


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Return the cosine similarity of two equal-length vectors."""
    _require_matching_dimensions(a, b)
    dot = math.fsum(av * bv for av, bv in zip(a, b, strict=True))
    denominator = magnitude(a) * magnitude(b)
    if denominator == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / denominator))


def cosine_distance(a: Sequence[float], b: Sequence[float]) -> float:
    """Return cosine distance (one minus similarity) in the range [0, 2]."""
    return 1.0 - cosine_similarity(a, b)


def magnitude(vector: Sequence[float]) -> float:
    """Return the Euclidean norm of a vector."""
    return math.hypot(*vector)


def l2_distance(a: Sequence[float], b: Sequence[float]) -> float:
    """Return the Euclidean distance between equal-length vectors."""
    _require_matching_dimensions(a, b)
    return math.dist(a, b)
