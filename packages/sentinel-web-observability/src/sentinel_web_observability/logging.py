"""Structured logging, trace propagation, and sensitive data redaction."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable


class RedactingFormatter(logging.Formatter):
    """Filters API keys, passwords, and secrets from formatted log records."""

    def __init__(
        self,
        fmt: str | None = None,
        datefmt: str | None = None,
        style: logging._FormatStyle = "%",
        validate: bool = True,
        patterns: Iterable[str] = (),
    ) -> None:
        """Initialize the formatter with patterns targeting sensitive secrets."""
        super().__init__(fmt, datefmt, style, validate)
        self.regex = re.compile(
            "|".join(patterns)
            or r"swk_[a-zA-Z0-9_\-]{32,}|password=[^\s&]+|client_secret=[^\s&]+"
        )

    def format(self, record: logging.LogRecord) -> str:
        """Format the record and redact matching secrets in the final string."""
        raw = super().format(record)
        return self.regex.sub("[REDACTED]", raw)


class TraceContextFilter(logging.Filter):
    """Injects W3C traceparent, tenant, and job identifiers into log records."""

    def __init__(
        self,
        tenant_id: str | None = None,
        job_id: str | None = None,
        trace_id: str | None = None,
    ) -> None:
        """Initialize context filter with routing identifiers."""
        super().__init__()
        self.tenant_id = tenant_id
        self.job_id = job_id
        self.trace_id = trace_id

    def filter(self, record: logging.LogRecord) -> bool:
        """Add contextual attributes to the record for structured formatters."""
        record.tenant_id = self.tenant_id or "system"
        record.job_id = self.job_id or "system"
        record.trace_id = self.trace_id or "system"
        return True


def setup_structured_logging(level: int = logging.INFO) -> logging.Handler:
    """Configure structured redacting logs to standard error."""
    handler = logging.StreamHandler()
    fmt = (
        "%(asctime)s [%(levelname)s] "
        "[tenant=%(tenant_id)s job=%(job_id)s trace=%(trace_id)s] "
        "%(name)s: %(message)s"
    )
    handler.setFormatter(RedactingFormatter(fmt=fmt))
    handler.addFilter(TraceContextFilter())
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)
    return handler
