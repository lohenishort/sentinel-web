"""Deterministic passive web security analysis rules."""

from __future__ import annotations

from urllib.parse import urlsplit

from sentinel_web_models import Finding, ParseResult

_SECURITY_HEADERS = {
    "content-security-policy": ("high", "Content Security Policy"),
    "strict-transport-security": ("medium", "HTTP Strict Transport Security"),
    "x-content-type-options": ("low", "MIME-sniffing protection"),
    "referrer-policy": ("low", "Referrer Policy"),
}


class SecurityAnalyzer:
    """Identify passive, evidence-backed browser security weaknesses."""

    @property
    def name(self) -> str:
        """Return the stable analyzer identifier."""
        return "security"

    def analyze(self, document: ParseResult) -> list[Finding]:
        """Analyze response metadata and extracted resources without execution."""
        page = document.page
        headers = _headers(document)
        findings: list[Finding] = []
        if urlsplit(page.normalized_url).scheme == "https":
            for header, (severity, label) in _SECURITY_HEADERS.items():
                if header not in headers:
                    findings.append(
                        _finding(
                            f"missing_{header.replace('-', '_')}",
                            severity,
                            f"Missing {label}",
                            f"Response did not include {header}",
                            f"Configure an appropriate {header} response header.",
                        )
                    )
        for resource in document.resources:
            if resource.resource_type != "script" or not resource.url:
                continue
            script = urlsplit(resource.url)
            page_url = urlsplit(page.normalized_url)
            if page_url.scheme == "https" and script.scheme == "http":
                findings.append(
                    _finding(
                        "mixed_content_script",
                        "high",
                        "Insecure script on HTTPS page",
                        resource.url,
                        "Load active resources over HTTPS or remove them.",
                    )
                )
            if script.hostname and script.hostname != page_url.hostname:
                findings.append(
                    _finding(
                        "third_party_script",
                        "info",
                        "Third-party script dependency",
                        resource.url,
                        "Inventory and integrity-pin trusted third-party scripts.",
                    )
                )
        return findings


def _headers(document: ParseResult) -> dict[str, str]:
    import json

    raw = document.page.headers
    if not raw:
        return {}
    parsed = json.loads(raw)
    return {str(key).lower(): str(value) for key, value in parsed.items()}


def _finding(
    finding_type: str,
    severity: str,
    title: str,
    evidence: str,
    recommendation: str,
) -> Finding:
    return Finding(
        analyzer="security",
        finding_type=finding_type,
        severity=severity,
        title=title,
        description=title,
        evidence=evidence,
        recommendation=recommendation,
    )
