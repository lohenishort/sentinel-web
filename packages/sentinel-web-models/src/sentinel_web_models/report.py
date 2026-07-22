"""Report data contract for pipeline output generation.

Defines :class:`Report` which is produced by the reporter pipeline stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Report:
    """Represents a generated analysis report for a crawl session.

    Attributes:
        id: Database primary key, or None if not yet persisted.
        website_id: Foreign key to the website the report is for.
        session_id: Foreign key to the crawl session this report summarises.
        generated_at: ISO-8601 timestamp of report generation.
        executive_summary: High-level plain-text summary of findings.
        risk_score: Numerical risk score (0.0 - 10.0) for the website.
        total_pages: Number of pages covered in the report.
        total_findings: Total number of findings discovered.
        total_errors: Total number of crawl/parse errors encountered.
        findings_by_severity: Mapping of severity level to count.
        statistics: JSON or text blob of crawl statistics.
        timeline: JSON or text description of crawl timeline.
        configuration: JSON-serialised configuration snapshot.
        recommendations: Consolidated text of actionable recommendations.
        html_output: Full HTML report content.
        json_output: Full JSON report content.
        markdown_output: Full Markdown report content.
    """

    id: int | None = None
    website_id: int = 0
    session_id: int = 0
    generated_at: str = ""
    executive_summary: str = ""
    risk_score: float = 0.0
    total_pages: int = 0
    total_findings: int = 0
    total_errors: int = 0
    findings_by_severity: dict[str, int] = field(default_factory=dict)
    statistics: str = ""
    timeline: str = ""
    configuration: str = ""
    recommendations: str = ""
    html_output: str = ""
    json_output: str = ""
    markdown_output: str = ""

    def __repr__(self) -> str:
        return (
            f"Report(id={self.id!r}, website_id={self.website_id!r}, "
            f"session_id={self.session_id!r}, generated_at={self.generated_at!r}, "
            f"risk_score={self.risk_score}, total_pages={self.total_pages}, "
            f"total_findings={self.total_findings}, total_errors={self.total_errors})"
        )
