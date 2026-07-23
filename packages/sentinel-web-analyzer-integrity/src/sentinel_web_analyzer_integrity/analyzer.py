"""Deterministic content-integrity and spam analysis rules."""

from __future__ import annotations

import re

from sentinel_web_models import Finding, ParseResult

_SUSPICIOUS_TERMS = {
    "casino",
    "viagra",
    "payday loan",
    "crypto giveaway",
    "online pharmacy",
    "betting",
}
_SUSPICIOUS_REDIRECTS = ("window.location", "location.href", "location.replace")


class IntegrityAnalyzer:
    """Detect common injected-content and unauthorized-change indicators."""

    @property
    def name(self) -> str:
        """Return the stable analyzer identifier."""
        return "integrity"

    def analyze(self, document: ParseResult) -> list[Finding]:
        """Analyze parsed content deterministically without external calls."""
        findings: list[Finding] = []
        visible = (document.page.visible_text or "").lower()
        hidden = " ".join(document.hidden_text).lower()
        visible_terms = _matching_terms(visible)
        hidden_terms = _matching_terms(hidden)
        if hidden_terms:
            findings.append(
                _finding(
                    "hidden_spam_terms",
                    "critical",
                    "Suspicious terms hidden from users",
                    ", ".join(hidden_terms),
                    "Review the page source and remove unauthorized hidden content.",
                )
            )
        elif visible_terms:
            findings.append(
                _finding(
                    "suspicious_content_terms",
                    "high",
                    "Suspicious content terms detected",
                    ", ".join(visible_terms),
                    "Validate that this content is authorized and investigate recent changes.",
                )
            )
        redirect_evidence = []
        for resource in document.resources:
            if resource.resource_type != "script" or not resource.content:
                continue
            lowered = resource.content.lower()
            if any(marker in lowered for marker in _SUSPICIOUS_REDIRECTS):
                redirect_evidence.append(resource.content[:500])
        if redirect_evidence:
            findings.append(
                _finding(
                    "script_redirect",
                    "high",
                    "Client-side redirect code detected",
                    " | ".join(redirect_evidence)[:2000],
                    "Verify redirect code ownership and remove unauthorized navigation logic.",
                )
            )
        return findings


def _matching_terms(text: str) -> list[str]:
    return sorted(
        term for term in _SUSPICIOUS_TERMS if re.search(rf"\b{re.escape(term)}\b", text)
    )


def _finding(
    finding_type: str,
    severity: str,
    title: str,
    evidence: str,
    recommendation: str,
) -> Finding:
    return Finding(
        analyzer="integrity",
        finding_type=finding_type,
        severity=severity,
        title=title,
        description=title,
        evidence=evidence,
        recommendation=recommendation,
    )
