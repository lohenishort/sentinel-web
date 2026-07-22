from sentinel_web_storage_postgres.tables import artifacts, audit_events, crawl_jobs, sites


def test_all_business_tables_are_tenant_scoped() -> None:
    for table in (sites, crawl_jobs, artifacts, audit_events):
        assert "tenant_id" in table.c


def test_tenant_unique_constraints_are_composite() -> None:
    site_constraints = {constraint.name for constraint in sites.constraints}
    job_constraints = {constraint.name for constraint in crawl_jobs.constraints}
    artifact_constraints = {constraint.name for constraint in artifacts.constraints}

    assert "uq_sites_tenant_url" in site_constraints
    assert "uq_jobs_tenant_idempotency" in job_constraints
    assert "uq_artifacts_tenant_key" in artifact_constraints


def test_job_table_supports_durable_state_and_optimistic_concurrency() -> None:
    expected = {
        "status",
        "version",
        "idempotency_key",
        "started_at",
        "finished_at",
        "error_summary",
    }

    assert expected <= set(crawl_jobs.c.keys())
