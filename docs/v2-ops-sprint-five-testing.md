# Sprint Five Testing Strategy — Hardening & Launch

## 1. Sprint Scope Recap
Sprint 5 executes Phase 5 (Hardening & Launch) initiatives from `docs/v2-ops-execution-plan.md`:
- Security hardening, JWT/RBAC enforcement, and rate limiting (Sprint 5.1 §7.1.1).
- Performance optimization with load testing and tuning (Sprint 5.1 §7.1.2).
- Operational runbooks, backups, and disaster recovery rehearsals (Sprint 5.1 §7.1.3).
- Launch checklist completion, production deployment, and handoff (Sprint 5.1 §7.1.4–7.1.5).

## 2. Testing Objectives
- Validate authentication, authorization, and security scanning meet enterprise standards.
- Ensure system meets performance SLAs under realistic load without errors.
- Confirm operational procedures (runbooks, backups, DR) are executable by the ops team.
- Provide final launch gating via comprehensive checklist and monitoring verification.

## 3. Quality Gates & Exit Criteria
1. **Security compliance** — JWT validation, RBAC policies, rate limiting tests pass; OWASP ZAP reports zero high/critical issues.
2. **Performance SLAs** — Load tests achieve API p95 <100ms, p99 <500ms, RAG queries <2s, with zero unhandled errors.
3. **Operational readiness** — Runbooks executed successfully in staging; backup and restore validated; DLQ process tested.
4. **Launch checklist** — All checklist items completed with documented evidence and stakeholder sign-off.
5. **Production verification** — Post-deployment monitoring shows healthy metrics; no P0/P1 incidents in first 24 hours.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| S5-T01 | Security Tests | Automated JWT/RBAC test suite + negative cases; verify rate limiting per endpoint. | Automated | Backend Eng | `pytest -m security tests/security/test_auth.py` |
| S5-T02 | OWASP Scan | Run OWASP ZAP baseline/proxy scan; ensure no high/critical findings. | Automated | DevOps Eng | `make security-scan` |
| S5-T03 | Load & Stress | k6/Locust scenarios (100 concurrent users) for command/read/RAG APIs; capture p95/p99 metrics. | Automated | QA Eng | `make load-test-full` |
| S5-T04 | Performance Profiling | Analyze slow traces/queries, document optimization, rerun load tests to confirm improvements. | Manual/Automated | Backend/Data Eng | Profilers + `make load-test-full` |
| S5-T05 | Runbook Drills | Execute restart, DLQ processing, Materialize rebuild, backup/restore; collect timestamps and outcomes. | Manual | DevOps Eng | `make runbook-drill` |
| S5-T06 | DR Simulation | Simulate failover (kill Redpanda broker, restart service) verifying recovery steps. | Manual/Automated | DevOps Eng | `make dr-simulate` |
| S5-T07 | Launch Checklist Audit | Traceability review ensuring evidence for every checklist item is stored (tests, scans, approvals). | Manual | Tech Lead | Launch tracker template |
| S5-T08 | Production Smoke | Post-deploy automation checking health endpoints, dashboards, alert channels. | Automated | DevOps Eng | `make prod-smoke` |

## 5. Test Execution Plan
- Integrate S5-T01, S5-T02, S5-T03 into CI gating for release branch merges.
- Schedule runbook drills (S5-T05, S5-T06) in staging with ops participation; document playbacks.
- Maintain launch tracker referencing evidence links; require sign-off before production push.

## 6. Defect Handling & Reporting
- Tag issues with `sprint-5` and severity; security/performance regressions block release until resolved.
- Log drill outcomes and remediation tasks; revisit in post-launch retrospective.
- Escalate production blockers immediately to incident response process.

## 7. Next Steps After Sprint 5
- Transition to steady-state operations with on-call rotations and SLO tracking.
- Plan post-launch feature backlog (auth enhancements, GraphQL, streaming API).
- Conduct post-mortem on launch to capture lessons learned.
