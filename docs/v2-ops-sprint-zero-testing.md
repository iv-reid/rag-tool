# Sprint Zero Testing Strategy — Ops Version Foundation

## 1. Sprint Zero Scope Recap
Sprint Zero focuses on the "Foundation & Tooling" milestone (Weeks 1–2) from `docs/v2-ops-project-plan.md`. Key deliverables:
- Repository scaffolding aligned with blueprint (`apps/`, `services/`, `infra/`, `libs/`).
- Updated developer toolchain: `pyproject.toml`, `.pre-commit-config.yaml`, Make targets, Docker images.
- Shared logging/exception modules hardened for multi-service context.
- Baseline CI pipeline green (lint, type-check, tests, compose health).

## 2. Testing Objectives
- Validate that code layout, tooling, and shared libraries meet v2 quality standards before feature development.
- Prevent regressions in packaging and automation while restructuring the repo.
- Provide fast feedback loops (≤5 min) for contributors setting up the new stack.

## 3. Quality Gates & Exit Criteria
A Sprint Zero increment is accepted only if all items below pass:
1. **Tooling automation** — `make lint`, `make test`, `make up`, and `make down` succeed on clean checkout.
2. **CI parity** — GitHub Actions workflow runs green using centralized `pyproject.toml` for installs.
3. **Pre-commit readiness** — `pre-commit run --all-files` passes for staged files.
4. **Logging/Exception smoke** — sample service boot emits structured JSON logs with tenant metadata and raises shared exceptions correctly.
5. **Documentation** — README or developer onboarding updated to reflect new layout and commands.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| SZ-T01 | Repo Layout | Verify new directory structure present (`apps/`, `services/`, `libs/`, `infra/`). | Manual checklist | Dev Lead | `tree -L 2` or equivalent |
| SZ-T02 | Make Targets | Run baseline automation commands (`make lint`, `make test`, `make up`, `make down`). | Automated (local + CI) | DevOps | Make, Docker Compose |
| SZ-T03 | Packaging | Install project using `pip install -e .[dev]` with Python 3.11; ensure dependencies resolve. | Automated | Platform Eng | `pip install -e .[dev]` |
| SZ-T04 | Pre-commit | Execute `pre-commit run --all-files` after staged change; confirm no failures. | Automated | All contributors | pre-commit |
| SZ-T05 | CI Workflow | Run GitHub Actions workflow locally (act) or via PR; ensure steps use `pyproject.toml`. | Automated | DevOps | `act pull_request` (optional) |
| SZ-T06 | Logging Smoke | Boot API service, confirm JSON log includes `tenant_id` and correlation ID fields. | Manual/Automated | Backend Eng | `make up api` + log inspection |
| SZ-T07 | Exception Wiring | Trigger controlled failure (e.g., missing config) to ensure shared exceptions bubble with error codes. | Manual test | Backend Eng | Integration test script |
| SZ-T08 | Documentation | Confirm onboarding doc reflects new commands; link to migration guide. | Manual review | Tech Writer | Markdown review |

## 5. Test Execution Plan
- Integrate SZ-T01–SZ-T04 into a `sprint-zero` Make target that orchestrates layout validation and tooling checks.
- Gate pull requests with CI job `foundation-checks` running SZ-T02–SZ-T05.
- Schedule pair-testing session to execute SZ-T06 and SZ-T07 using local Docker stack.
- Store evidence (logs, screenshots, CI URLs) in the sprint wiki for retrospective.

## 6. Defect Handling & Reporting
- Log Sprint Zero defects in the project backlog tagged `sprint-zero` and severity.
- Block exit if tooling-related defects (Critical/Major) remain open.
- Review defects in Sprint Zero retrospective to adjust guardrails before Sprint 1.

## 7. Next Steps After Sprint Zero
- Promote automated checks to mandatory PR gates.
- Expand integration test coverage for domain events prior to Sprint 1 kickoff.
- Finalize ADR documenting repository restructuring decisions.
