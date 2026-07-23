import json

from sentinel_web_analyzer_security import SecurityAnalyzer
from sentinel_web_models import Page, ParseResult, Resource


def test_security_analyzer_reports_missing_headers_and_mixed_content() -> None:
    document = ParseResult(
        page=Page(
            normalized_url="https://example.com/",
            headers=json.dumps({"server": "fixture"}),
        ),
        resources=[
            Resource(url="http://cdn.example/script.js", resource_type="script"),
        ],
    )

    findings = SecurityAnalyzer().analyze(document)
    finding_types = {finding.finding_type for finding in findings}

    assert "missing_content_security_policy" in finding_types
    assert "missing_strict_transport_security" in finding_types
    assert "mixed_content_script" in finding_types


def test_security_analyzer_is_deterministic() -> None:
    document = ParseResult(page=Page(normalized_url="https://example.com/", headers="{}"))
    analyzer = SecurityAnalyzer()

    assert analyzer.analyze(document) == analyzer.analyze(document)
