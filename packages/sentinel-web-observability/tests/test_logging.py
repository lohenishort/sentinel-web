import logging

from sentinel_web_observability import RedactingFormatter, TraceContextFilter


def test_redacting_formatter_redacts_raw_api_keys() -> None:
    formatter = RedactingFormatter(fmt="%(message)s")
    record = logging.LogRecord(
        "test",
        logging.INFO,
        "path",
        1,
        "Auth failed key=swk_12345678901234567890123456789012 or password=secret",
        None,
        None,
    )

    formatted = formatter.format(record)
    assert "[REDACTED]" in formatted
    assert "swk_" not in formatted
    assert "secret" not in formatted


def test_trace_context_filter_injects_routing_attributes() -> None:
    filter_inst = TraceContextFilter(tenant_id="t1", job_id="j1")
    record = logging.LogRecord("test", logging.INFO, "path", 1, "msg", None, None)

    assert not hasattr(record, "tenant_id")
    assert filter_inst.filter(record) is True
    assert record.tenant_id == "t1"
    assert record.job_id == "j1"
