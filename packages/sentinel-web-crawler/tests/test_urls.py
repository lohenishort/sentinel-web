import pytest
from sentinel_web_crawler import URLDeduplicator, normalize_url, same_domain
from sentinel_web_models import CrawlerError


def test_normalize_url_is_deterministic() -> None:
    assert normalize_url(" HTTPS://EXAMPLE.com:443/a/../page?b=2&a=1#section ") == (
        "https://example.com/page?a=1&b=2"
    )


def test_normalize_relative_url() -> None:
    assert normalize_url("../page", "https://example.com/dir/") == "https://example.com/page"


def test_rejects_non_http_schemes() -> None:
    with pytest.raises(CrawlerError, match="Unsupported URL scheme"):
        normalize_url("javascript:alert(1)")


def test_deduplicator_uses_normalized_url() -> None:
    deduplicator = URLDeduplicator()

    assert deduplicator.add("https://EXAMPLE.com/") is True
    assert deduplicator.add("https://example.com#fragment") is False
    assert len(deduplicator) == 1


def test_same_domain_uses_hostname() -> None:
    assert same_domain("https://www.example.com/a", "https://www.example.com/") is True
    assert same_domain("https://other.example.com/a", "https://www.example.com/") is False
