# Sprint Four Testing Strategy — Portals & UX

## 1. Sprint Scope Recap
Sprint 4 encompasses Phase 4 (Portals & UX) activities from `docs/v2-ops-execution-plan.md`:
- Next.js project setup with auth, Tailwind, SWR (Sprint 4.1 §6.1.1).
- Client portal pages for projects, deliverables, invoices (Sprint 4.1 §6.1.2–6.1.4).
- Client Ask-AI chat, admin pipeline view, project health dashboards, and portal testing (Sprint 4.2 §6.2.1–6.2.4).

## 2. Testing Objectives
- Validate frontend integrates with command/read/RAG APIs with authenticated requests.
- Ensure client-facing experiences enforce row-level security and present accurate data.
- Guarantee UX quality: responsiveness, accessibility (WCAG AA), streaming Ask-AI interactions.
- Automate E2E coverage for critical client and admin journeys using real backends.

## 3. Quality Gates & Exit Criteria
1. **Auth + Routing** — Next.js app authenticates users, injects JWT headers, and protects routes per role.
2. **Data fidelity** — Client pages render correct projects, deliverables, invoices with optimistic updates.
3. **Ask-AI UX** — Streaming responses render progressively with source references and persisted history.
4. **Admin tooling** — Pipeline and project health pages reflect live Materialize views with interactive controls.
5. **Quality checks** — Playwright suites pass in CI, accessibility scans clean, responsive layouts validated.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| S4-T01 | Auth & Routing | Cypress/Playwright tests covering login, protected routes, role-based redirects. | Automated | Frontend Eng | `pnpm playwright test auth.spec.ts` |
| S4-T02 | Projects Page | Validate `/clients/[id]/projects` data, filters, refresh cadence, mobile layout snapshot. | Automated | Frontend Eng | `pnpm playwright test client-projects.spec.ts` |
| S4-T03 | Deliverables Page | Test timeline ordering, approve/reject flows with optimistic UI, signed URL handling. | Automated | Frontend Eng | `pnpm playwright test client-deliverables.spec.ts` |
| S4-T04 | Invoices Page | Assert table sorting, filters, PDF download via signed URLs. | Automated | Frontend Eng | `pnpm playwright test client-invoices.spec.ts` |
| S4-T05 | Ask-AI Chat | Streaming SSE test verifying progressive rendering, reference links, local history persistence. | Automated | QA Eng | `pnpm playwright test client-ask-ai.spec.ts` |
| S4-T06 | Admin Pipeline | UI tests for `/sales/pipeline` stage advancement, filters, data accuracy. | Automated | QA Eng | `pnpm playwright test admin-pipeline.spec.ts` |
| S4-T07 | Admin Project Health | Chart assertions (burn-up), risk list interactions, quick actions calling API. | Automated | QA Eng | `pnpm playwright test admin-project-health.spec.ts` |
| S4-T08 | Accessibility & Responsiveness | Axe-core scans, viewport matrix (mobile/tablet/desktop), screenshot diffs. | Automated/Manual | QA Eng | `pnpm test:accessibility`, `pnpm test:responsive` |

## 5. Test Execution Plan
- Integrate Playwright suites (S4-T01–S4-T07) into CI job `portal-e2e`, running against docker-compose stack.
- Run accessibility/responsive checks nightly; store artifacts (screenshots, axe reports) in CI.
- Add automated smoke (`pnpm dev:test`) for developers pre-PR.

## 6. Defect Handling & Reporting
- Track issues with label `sprint-4`; prioritize blockers affecting client portal first.
- Capture UI regressions with screenshot diffs; attach to Jira tickets.
- Summarize UX findings and accessibility debt in sprint retro.

## 7. Next Steps After Sprint 4
- Enable offline caching for key client views (SWR cache hydration).
- Integrate feature flagging for incremental portal rollouts.
- Plan usability testing sessions with pilot clients.
