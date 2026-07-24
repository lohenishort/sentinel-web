"""XSS-safe HTML, JSON, and Markdown report rendering."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from html import escape

from sentinel_web_models import SEVERITY_WEIGHTS, Finding


class ReportRenderer:
    """Render deterministic, machine- and human-readable reports."""

    def render(self, findings: list[Finding], total_pages: int) -> dict[str, bytes]:
        """Render all v1 report formats as UTF-8 bytes."""
        ordered = sorted(
            findings,
            key=lambda finding: (
                -SEVERITY_WEIGHTS.get(finding.severity, 0),
                finding.analyzer,
                finding.title,
            ),
        )
        counts = Counter(finding.severity for finding in ordered)
        raw_score = sum(SEVERITY_WEIGHTS.get(finding.severity, 0) for finding in ordered)
        risk_score = min(raw_score / max(total_pages * 10, 1) * 100, 100.0)
        payload = {
            "total_pages": total_pages,
            "total_findings": len(ordered),
            "findings_by_severity": dict(sorted(counts.items())),
            "risk_score": round(risk_score, 2),
            "findings": [asdict(finding) for finding in ordered],
        }
        return {
            "json": json.dumps(payload, indent=2, sort_keys=True).encode(),
            "html": self._html(payload).encode(),
            "markdown": self._markdown(payload).encode(),
        }

    def _html(self, payload: dict) -> str:
        findings = "".join(
            "<article>"
            f"<h3>{escape(str(finding['title']))}</h3>"
            f"<p><strong>{escape(str(finding['severity']))}</strong></p>"
            f"<p>{escape(str(finding['description']))}</p>"
            f"<pre>{escape(str(finding['evidence']))}</pre>"
            f"<p>{escape(str(finding['recommendation']))}</p>"
            "</article>"
            for finding in payload["findings"]
        )
        return (
            '<!doctype html><html lang="en"><head><meta charset="utf-8">'
            "<title>Sentinel Web Report</title></head><body>"
            "<main><h1>Sentinel Web Report</h1>"
            f"<p>Risk score: {payload['risk_score']}</p>"
            f"<p>Pages: {payload['total_pages']}; Findings: {payload['total_findings']}</p>"
            f"{findings}</main></body></html>"
        )

    def _markdown(self, payload: dict) -> str:
        lines = [
            "# Sentinel Web Report",
            "",
            f"- Risk score: {payload['risk_score']}",
            f"- Pages: {payload['total_pages']}",
            f"- Findings: {payload['total_findings']}",
        ]
        for finding in payload["findings"]:
            lines.extend(
                [
                    "",
                    f"## {finding['title']}",
                    f"**Severity:** {finding['severity']}",
                    "",
                    str(finding["description"]),
                    "",
                    f"Evidence: `{finding['evidence']}`",
                    "",
                    str(finding["recommendation"]),
                ]
            )
        return "\n".join(lines) + "\n"
