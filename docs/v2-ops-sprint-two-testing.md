# Sprint Two Testing Strategy — CQRS & Read Models

## 1. Sprint Scope Recap
Sprint 2 spans Phase 2 (CQRS & Read Models) initiatives in `docs/v2-ops-execution-plan.md`:
- Materialize source setup and schema migrations (Sprint 2.1 §4.1.1).
- Pipeline view, indexes, and latency monitoring (Sprint 2.1 §4.1.2).
- Query API service bootstrapping with caching and pagination (Sprint 2.1 §4.1.3).
- Project health and AR aging views with read API expansion (Sprint 2.2 §4.2.1–4.2.3).
- Client portal views, APIs, and monitoring (Sprint 2.3 §4.3.1–4.3.3).

## 2. Testing Objectives
- Verify Materialize sources ingest canonical events with deterministic schemas.
- Ensure read models deliver accurate, performant views with tenant-aware filters.
- Validate Query API responses, caching, and pagination across large datasets.
- Confirm observability for view freshness and alerting on lag thresholds.

## 3. Quality Gates & Exit Criteria
1. **Source integrity** — Materialize sources and base tables sync from Redpanda without schema drift.
2. **View accuracy** — Pipeline, project health, AR aging, and client portal views meet business logic and performance targets.
3. **API correctness** — Query endpoints enforce row-level security and pagination, with caching verified.
4. **Monitoring readiness** — Grafana dashboards show view lag; alerts fire when latency >10s; runbook documented.
5. **Regression** — End-to-end tests prove client users only access scoped data and admins see full dataset.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| S2-T01 | Materialize Sources | Validate connectors ingest events, schema migrations apply cleanly. | Automated | Data Eng | `pytest -m integration tests/materialize/test_sources.py` |
| S2-T02 | Pipeline View | SQL-based assertions for mv_pipeline metrics, latency measurement <5s. | Automated | Data Eng | `pytest -m integration tests/materialize/test_pipeline_view.py` |
| S2-T03 | Query API Basics | Test `/pipeline` endpoints for filtering, pagination, caching TTL. | Automated | Backend Eng | `pytest -m integration tests/api/test_query_pipeline.py` |
| S2-T04 | Project Health View | Validate mv_project_health calculations (progress %, risk counts). | Automated | Data Eng | `pytest -m integration tests/materialize/test_project_health.py` |
| S2-T05 | AR Aging View | Verify aging bucket math and updates on invoice/payment events. | Automated | Data Eng | `pytest -m integration tests/materialize/test_ar_aging.py` |
| S2-T06 | Client Portal API Security | Role-based tests for client vs admin access across `/clients/*` endpoints. | Automated | QA Eng | `pytest -m integration tests/api/test_client_portal_security.py` |
| S2-T07 | Portal View Performance | Benchmark queries for 10+ projects; ensure <100ms query time. | Automated | Data Eng | `pytest -m performance tests/materialize/test_view_performance.py` |
| S2-T08 | Monitoring & Alerts | Synthetic lag injection verifying Grafana panels and Prometheus alerts. | Manual/Automated | DevOps Eng | `make test-view-monitoring` |

## 5. Test Execution Plan
- Integrate S2-T01–S2-T06 into CI job `cqrs-read-models` with Materialize container profile.
- Run performance suite (S2-T07) nightly with results pushed to Grafana.
- Execute monitoring drill (S2-T08) during sprint hardening; store evidence in ops wiki.

## 6. Defect Handling & Reporting
- Tag issues with `sprint-2` and affected view (`mv_pipeline`, `mv_project_health`, etc.).
- Block release on high severity data accuracy or security defects.
- Review Materialize error logs daily; feed insights into sprint retrospectives.

## 7. Next Steps After Sprint 2
- Expand query API to cover finance deep dives and delivery analytics.
- Automate schema drift detection between Materialize and downstream dashboards.
- Prep synthetic datasets for Phase 4 portal UI development.
