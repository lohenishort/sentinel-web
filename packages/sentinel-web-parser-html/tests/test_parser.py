from sentinel_web_models import CrawlResult
from sentinel_web_parser_html import HtmlParser


def test_parser_extracts_content_and_never_executes_script() -> None:
    html = b"""
    <html><head><title>Example</title>
    <meta name="description" content="Summary">
    <meta property="og:title" content="Share">
    </head><body><p>Hello World</p>
    <div style="display:none">hidden casino</div>
    <a href="/about" rel="nofollow">About</a>
    <script>alert('never executed')</script>
    <script type="application/ld+json">{"@type":"Article"}</script>
    <img src="/logo.png" alt="Logo">
    </body></html>
    """
    result = HtmlParser().parse(
        CrawlResult(
            url="https://example.com",
            normalized_url="https://example.com/",
            http_status=200,
            headers={"content-type": "text/html; charset=utf-8"},
            content=html,
        )
    )

    assert result.page.title == "Example"
    assert result.page.description == "Summary"
    assert "Hello World" in result.page.visible_text
    assert "never executed" not in result.page.visible_text
    assert result.links[0].target_url == "https://example.com/about"
    assert result.resources[0].resource_type == "script"
    assert result.hidden_text == ["hidden casino"]
    assert result.metadata["og:title"] == "Share"
    assert result.json_ld == ['{"@type":"Article"}']


def test_page_hash_ignores_markup_only_changes() -> None:
    parser = HtmlParser()

    def parse(html: bytes):
        return parser.parse(
            CrawlResult(
                url="https://example.com",
                normalized_url="https://example.com/",
                http_status=200,
                headers={},
                content=html,
            )
        )

    first = parse(b"<html><body><p class='one'>same text</p></body></html>")
    second = parse(b"<html><body><p class='two'>same text</p></body></html>")

    assert first.page.dom_hash != second.page.dom_hash
    assert first.page.page_hash == second.page.page_hash
