"""Deterministic analyzer protocols and ordered dispatch."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from sentinel_web_models import Finding, ParseResult


@runtime_checkable
class Analyzer(Protocol):
    """Pure deterministic page analyzer contract."""

    @property
    def name(self) -> str:
        """Return the stable analyzer identifier."""
        ...

    def analyze(self, document: ParseResult) -> list[Finding]:
        """Return deterministic findings without external I/O."""
        ...


class AnalyzerDispatcher:
    """Run configured analyzers in stable order and deduplicate output."""

    def __init__(self, analyzers: list[Analyzer]) -> None:
        """Initialize with unique stable analyzer names."""
        names = [analyzer.name for analyzer in analyzers]
        if len(names) != len(set(names)):
            raise ValueError("Analyzer names must be unique")
        self.analyzers = tuple(sorted(analyzers, key=lambda analyzer: analyzer.name))

    def analyze(self, document: ParseResult) -> list[Finding]:
        """Run all analyzers and return a deterministic finding sequence."""
        findings: dict[tuple[str, str, str, str], Finding] = {}
        for analyzer in self.analyzers:
            for finding in analyzer.analyze(document):
                key = (
                    finding.analyzer,
                    finding.finding_type,
                    finding.title,
                    finding.evidence,
                )
                findings[key] = finding
        return [findings[key] for key in sorted(findings)]
