import json
import math

import httpx
import pytest
from pydantic import ValidationError
from sentinel_web_config import EmbeddingSettings
from sentinel_web_embeddings import (
    EmbeddingProviderError,
    EmbeddingResponseError,
    NineRouterEmbeddingProvider,
)


def settings(**overrides: object) -> EmbeddingSettings:
    values = {
        "enabled": True,
        "base_url": "http://localhost:20128",
        "api_key": "secret",
        "model": "openai/text-embedding-3-small",
        "dimensions": 3,
    }
    values.update(overrides)
    return EmbeddingSettings.model_validate(values)


def provider(
    handler: httpx.MockTransport,
    **overrides: object,
) -> NineRouterEmbeddingProvider:
    client = httpx.Client(transport=handler)
    return NineRouterEmbeddingProvider(settings(**overrides), client=client)


def test_disabled_provider_is_not_constructed() -> None:
    with pytest.raises(ValueError, match="disabled"):
        NineRouterEmbeddingProvider(EmbeddingSettings())


def test_invalid_enabled_configuration_fails_before_provider_creation() -> None:
    with pytest.raises(ValidationError, match="base_url"):
        EmbeddingSettings(enabled=True, model="model")


def test_empty_batch_performs_no_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail(f"Unexpected request to {request.url}")

    assert provider(httpx.MockTransport(handler)).embed_batch([]) == []


def test_embed_batch_rejects_scalar_strings() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail(f"Unexpected request to {request.url}")

    with pytest.raises(TypeError, match="not a string"):
        provider(httpx.MockTransport(handler)).embed_batch("text")


def test_generates_authenticated_batch_in_input_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "http://localhost:20128/v1/embeddings"
        assert request.headers["authorization"] == "Bearer secret"
        assert request.headers["content-type"] == "application/json"
        assert request.read() == (
            b'{"model":"openai/text-embedding-3-small",'
            b'"input":["first","second"],"dimensions":3}'
        )
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0, 1, 0]},
                    {"index": 0, "embedding": [1, 0, 0]},
                ]
            },
        )

    embeddings = provider(httpx.MockTransport(handler)).embed_batch(["first", "second"])

    assert [embedding.index for embedding in embeddings] == [0, 1]
    assert embeddings[0].values == (1.0, 0.0, 0.0)
    assert embeddings[0].dimensions == 3
    assert embeddings[1].values == (0.0, 1.0, 0.0)


def test_generates_single_embedding() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1, 2, 3]}]})

    embedding = provider(httpx.MockTransport(handler)).embed_one("text")

    assert embedding.index == 0
    assert embedding.values == (1.0, 2.0, 3.0)


def test_omits_authorization_when_key_is_empty() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1, 2, 3]}]})

    result = provider(httpx.MockTransport(handler), api_key="").embed_batch(["text"])

    assert result[0].values == (1.0, 2.0, 3.0)


def test_maps_status_failures_without_exposing_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="All accounts unavailable", request=request)

    with pytest.raises(EmbeddingProviderError, match="status 503") as caught:
        provider(httpx.MockTransport(handler)).embed_batch(["text"])

    assert "secret" not in str(caught.value)


def test_rejects_malformed_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"object": "list"}, request=request)

    with pytest.raises(EmbeddingResponseError, match="missing the 'data'"):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


def test_rejects_wrong_vector_count() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": []}, request=request)

    with pytest.raises(EmbeddingResponseError, match="Expected 1 embeddings, got 0"):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


def test_rejects_wrong_dimensions() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1, 2]}]})

    with pytest.raises(EmbeddingResponseError, match="dimension 2"):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


@pytest.mark.parametrize("component", ["invalid", True, "NaN", "Infinity"])
def test_rejects_invalid_vector_values(component: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": [{"index": 0, "embedding": [1, component, 3]}]},
        )

    with pytest.raises(EmbeddingResponseError):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


def test_rejects_missing_vector() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0}]}, request=request)

    with pytest.raises(EmbeddingResponseError, match="missing a non-empty"):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


def test_rejects_out_of_range_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 5, "embedding": [1, 2, 3]}]})

    with pytest.raises(EmbeddingResponseError, match="out of range"):
        provider(httpx.MockTransport(handler)).embed_batch(["text"])


def test_rejects_duplicate_index() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 0, "embedding": [1, 2, 3]},
                    {"index": 0, "embedding": [4, 5, 6]},
                ]
            },
        )

    with pytest.raises(EmbeddingResponseError, match="duplicated"):
        provider(httpx.MockTransport(handler)).embed_batch(["a", "b"])


def test_respects_max_batch_size() -> None:
    requests_received = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.read().decode())
        requests_received.append(payload)
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "index": index,
                        "embedding": [ord(text) - ord("a")] * 3,
                    }
                    for index, text in enumerate(payload["input"])
                ]
            },
        )

    embeddings = provider(httpx.MockTransport(handler), max_batch_size=3).embed_batch(
        list("abcdefgh")
    )

    assert [len(request["input"]) for request in requests_received] == [3, 3, 2]
    assert embeddings[0].values == (0.0, 0.0, 0.0)
    assert embeddings[7].values == (7.0, 7.0, 7.0)


def test_close_releases_owned_client() -> None:
    instance = NineRouterEmbeddingProvider(settings())

    instance.close()

    assert instance._client.is_closed is True
    with pytest.raises(EmbeddingProviderError, match="closed"):
        instance.embed_one("text")


def test_close_does_not_release_injected_client() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200)))
    instance = NineRouterEmbeddingProvider(settings(), client=client)

    instance.close()

    assert client.is_closed is False
    client.close()
