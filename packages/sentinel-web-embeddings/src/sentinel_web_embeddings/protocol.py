"""Provider-neutral embedding interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence


@dataclass(frozen=True, slots=True)
class Embedding:
    """A vector returned for one input string."""

    values: tuple[float, ...]
    index: int

    @property
    def dimensions(self) -> int:
        """Return the vector dimensionality."""
        return len(self.values)


class EmbeddingProvider(Protocol):
    """Provider-neutral contract for semantic indexing consumers."""

    def embed_one(self, text: str) -> Embedding:
        """Generate an embedding for a single text input.

        Raises:
            EmbeddingError: if the provider cannot fulfill the request.
        """
        ...

    def embed_batch(self, inputs: Sequence[str]) -> list[Embedding]:
        """Generate embeddings for multiple text inputs.

        Preserves the input list size and index order.

        Raises:
            EmbeddingError: if the provider cannot fulfill the request.
        """
        ...
