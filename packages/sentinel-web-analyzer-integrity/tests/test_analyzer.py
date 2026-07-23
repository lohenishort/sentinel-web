from sentinel_web_analyzer_integrity import IntegrityAnalyzer
from sentinel_web_models import Page, ParseResult, Resource


def test_integrity_analyzer_prioritizes_hidden_spam() -> None:
    document = ParseResult(
        page=Page(normalized_url="https://example.com/", visible_text="Normal content"),
        hidden_text=["online casino betting"],
    )

    findings = IntegrityAnalyzer().analyze(document)

    assert findings[0].finding_type == "hidden_spam_terms"
    assert findings[0].severity == "critical"


def test_integrity_analyzer_detects_redirect_script_as_data() -> None:
    document = ParseResult(
        page=Page(normalized_url="https://example.com/"),
        resources=[
            Resource(
                resource_type="script",
                content="window.location = 'https://attacker.invalid'",
            )
        ],
    )

    assert IntegrityAnalyzer().analyze(document)[0].finding_type == "script_redirect"
