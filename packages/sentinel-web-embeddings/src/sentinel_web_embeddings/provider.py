"""OpenAI-compatible 9Router embedding provider implementation."""

from __future__ import annotations

import logging
import math
from collections.abc import Sequence
from types import TracebackType
from typing import Any, Self

import httpx
from sentinel_web_config import EmbeddingSettings

from .errors import EmbeddingProviderError, EmbeddingResponseError
from .protocol import Embedding, EmbeddingProvider

logger = logging.getLogger(__name__)


class NineRouterEmbeddingProvider(EmbeddingProvider):
    """Generate vector embeddings using 9Router's OpenAI-compatible API."""

    def __init__(
        self,
        settings: EmbeddingSettings,
        client: httpx.Client | None = None,
    ) -> None:
        """Initialize a provider from enabled, validated settings."""
        if not settings.enabled:
            raise ValueError("Cannot construct a 9Router provider when embeddings are disabled")
        self.settings = settings
        self._client = client or httpx.Client(timeout=settings.timeout)
        self._owns_client = client is None

    def __enter__(self) -> Self:
        """Return this provider for context-managed use."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release an internally managed HTTP client."""
        self.close()

    def close(self) -> None:
        """Release provider-owned network resources."""
        if self._owns_client and not self._client.is_closed:
            self._client.close()

    def embed_one(self, text: str) -> Embedding:
        """Generate an embedding for a single text input."""
        return self.embed_batch([text])[0]

    def embed_batch(self, inputs: Sequence[str]) -> list[Embedding]:
        """Generate embeddings in provider-sized batches, preserving order."""
        if isinstance(inputs, str):
            raise TypeError("embed_batch expects a sequence of strings, not a string")
        if not inputs:
            return []

        embeddings: list[Embedding] = []
        inferred_dimensions: int | None = self.settings.dimensions
        for start in range(0, len(inputs), self.settings.max_batch_size):
            batch = inputs[start : start + self.settings.max_batch_size]
            batch_embeddings = self._embed_batch(batch, start)
            batch_dimensions = batch_embeddings[0].dimensions
            if inferred_dimensions is None:
                inferred_dimensions = batch_dimensions
            elif batch_dimensions != inferred_dimensions:
                raise EmbeddingResponseError(
                    f"Batch has dimension {batch_dimensions} (expected {inferred_dimensions})"
                )
            embeddings.extend(batch_embeddings)
        return embeddings

    def _embed_batch(self, inputs: Sequence[str], offset: int) -> list[Embedding]:
        """Request and validate one provider-sized batch."""
        if self._client.is_closed:
            raise EmbeddingProviderError("The embedding provider is closed")

        base_url = str(self.settings.base_url).rstrip("/")
        headers = {"Content-Type": "application/json"}
        api_key = self.settings.api_key.get_secret_value()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload: dict[str, Any] = {
            "model": self.settings.model,
            "input": list(inputs),
        }
        if self.settings.dimensions is not None:
            payload["dimensions"] = self.settings.dimensions

        logger.debug(
            "Requesting embeddings from 9Router: model=%s, count=%d",
            self.settings.model,
            len(inputs),
        )

        try:
            response = self._client.post(
                f"{base_url}/v1/embeddings",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise EmbeddingProviderError(
                f"9Router returned status {exc.response.status_code}"
            ) from exc
        except httpx.RequestError as exc:
            raise EmbeddingProviderError(f"HTTP request to 9Router failed: {exc}") from exc

        try:
            document = response.json()
        except ValueError as exc:
            raise EmbeddingResponseError("9Router returned invalid JSON") from exc
        return self._parse_response(document, len(inputs), offset)

    def _parse_response(
        self,
        document: Any,
        expected_count: int,
        offset: int,
    ) -> list[Embedding]:
        """Validate an OpenAI-compatible embedding response."""
        if not isinstance(document, dict) or "data" not in document:
            raise EmbeddingResponseError("9Router response is missing the 'data' array")

        results = document["data"]
        if not isinstance(results, list):
            raise EmbeddingResponseError("9Router 'data' field is not a list")
        if len(results) != expected_count:
            raise EmbeddingResponseError(
                f"Expected {expected_count} embeddings, got {len(results)}"
            )

        by_index: dict[int, Embedding] = {}
        expected_dimensions: int | None = self.settings.dimensions
        for position, item in enumerate(results):
            if not isinstance(item, dict):
                raise EmbeddingResponseError(
                    f"Embedding item at index {position} is not a dictionary"
                )
            values = self._parse_vector(item.get("embedding"), position)

            index = item.get("index", position)
            if not isinstance(index, int) or isinstance(index, bool):
                raise EmbeddingResponseError(f"Embedding index {index!r} is not an integer")
            if not 0 <= index < expected_count:
                raise EmbeddingResponseError(f"Embedding index {index} is out of range")
            if index in by_index:
                raise EmbeddingResponseError(f"Embedding index {index} is duplicated")

            if expected_dimensions is None:
                expected_dimensions = len(values)
            if len(values) != expected_dimensions:
                raise EmbeddingResponseError(
                    f"Vector at index {index} has dimension {len(values)} "
                    f"(expected {expected_dimensions})"
                )
            by_index[index] = Embedding(values=values, index=offset + index)

        return [by_index[index] for index in range(expected_count)]

    @staticmethod
    def _parse_vector(value: Any, position: int) -> tuple[float, ...]:
        """Validate and convert a provider vector in one pass."""
        if not isinstance(value, list) or not value:
            raise EmbeddingResponseError(
                f"Embedding item at index {position} is missing a non-empty vector"
            )

        converted: list[float] = []
        for component in value:
            if not isinstance(component, (int, float)) or isinstance(component, bool):
                raise EmbeddingResponseError(
                    f"Vector at index {position} contains non-numeric values"
                )
            numeric = float(component)
            if not math.isfinite(numeric):
                raise EmbeddingResponseError(
                    f"Vector at index {position} contains non-finite values"
                )
            converted.append(numeric)
        return tuple(converted)
