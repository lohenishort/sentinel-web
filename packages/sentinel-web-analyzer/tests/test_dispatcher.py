from sentinel_web_analyzer import AnalyzerDispatcher
from sentinel_web_analyzer_integrity import IntegrityAnalyzer
from sentinel_web_analyzer_security import SecurityAnalyzer
from sentinel_web_analyzer_seo import SeoAnalyzer
from sentinel_web_models import Page, ParseResult


def test_dispatcher_runs_analyzers_in_stable_order() -> None:
    dispatcher = AnalyzerDispatcher(
        [SecurityAnalyzer(), SeoAnalyzer(), IntegrityAnalyzer()]
    )
    document = ParseResult(
        page=Page(normalized_url="https://example.com/", headers="{}"),
        hidden_text=["casino"],
    )

    findings = dispatcher.analyze(document)

    assert {finding.analyzer for finding in findings} == {
        "integrity",
        "security",
        "seo",
    }
    assert findings == dispatcher.analyze(document)
