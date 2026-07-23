"""Deterministic baseline SEO analysis rules."""

from __future__ import annotations

import re
from collections import Counter

from sentinel_web_models import Finding, ParseResult

_STOPWORDS = frozenset({"the", "and", "that", "have", "for", "not", "with", "you", "this"})


class SeoAnalyzer:
    """Produce evidence-backed SEO findings without external I/O."""

    @property
    def name(self) -> str:
        """Return the stable analyzer identifier."""
        return "seo"

    def analyze(self, document: ParseResult) -> list[Finding]:
        """Analyze a parsed page deterministically."""
        page = document.page
        if page.http_status is not None and page.http_status >= 400:
            return []
        findings: list[Finding] = []
        if not page.title:
            findings.append(
                _finding(
                    "missing_title",
                    "high",
                    "Missing page title",
                    f"No title was extracted from {page.normalized_url}",
                    "Add a unique, descriptive title element.",
                )
            )
        if not page.description:
            findings.append(
                _finding(
                    "missing_description",
                    "medium",
                    "Missing meta description",
                    f"No meta description was extracted from {page.normalized_url}",
                    "Add a concise, page-specific meta description.",
                )
            )
        words = re.findall(r"[a-z0-9]+", (page.visible_text or "").lower())
        counts = Counter(word for word in words if len(word) >= 4 and word not in _STOPWORDS)
        stuffed = [(word, count) for word, count in counts.most_common(5) if count > 15]
        if stuffed:
            evidence = ", ".join(f"{word}={count}" for word, count in stuffed)
            findings.append(
                _finding(
                    "keyword_stuffing",
                    "medium",
                    "Possible keyword stuffing",
                    evidence,
                    "Rewrite repeated text for readers and remove artificial repetition.",
                )
            )
        if document.hidden_text:
            evidence = " | ".join(document.hidden_text[:5])[:5000]
            findings.append(
                _finding(
                    "hidden_content",
                    "high",
                    "Hidden content detected",
                    evidence,
                    "Review hidden content and remove unauthorized or deceptive text.",
                )
            )
        return findings


def _finding(
    finding_type: str,
    severity: str,
    title: str,
    evidence: str,
    recommendation: str,
) -> Finding:
    return Finding(
        analyzer="seo",
        finding_type=finding_type,
        severity=severity,
        title=title,
        description=title,
        evidence=evidence,
        recommendation=recommendation,
    )
