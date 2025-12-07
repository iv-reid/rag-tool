# Sprint Three Testing Strategy — RAG & Knowledge

## 1. Sprint Scope Recap
Sprint 3 addresses Phase 3 (RAG & Knowledge) items in `docs/v2-ops-execution-plan.md`:
- Embedder service ingestion and chunking for proposals, contracts, deliverables (Sprint 3.1 §5.1.1).
- Qdrant collection schema, metadata, and backup routines (Sprint 3.1 §5.1.2).
- RAG query service pipeline with scoped metadata filters (Sprint 3.1 §5.1.3).
- Prompt templates, evaluation datasets, and RAG endpoints with streaming (Sprint 3.2 §5.2.1–5.2.3).

## 2. Testing Objectives
- Ensure embeddings capture required documents with correct metadata and error handling.
- Validate Qdrant collections, payload schemas, and backup/restore flow.
- Confirm RAG pipeline enforces client/project scoping, returns grounded responses, and traces all steps.
- Establish automated evaluation harnesses to track accuracy, relevance, and hallucination rates.

## 3. Quality Gates & Exit Criteria
1. **Embedding coverage** — All targeted document types are ingested, chunked (<600 tokens), and stored with metadata.
2. **Vector store integrity** — Collections use correct dimensionality, metadata filters, and backup procedures validated.
3. **Scoped RAG responses** — RAG queries respect tenant scoping, emit references, and integrate with Ollama via OTEL traces.
4. **Evaluation gating** — Automated eval suite achieves >90% accuracy, <5% hallucinations, and blocks regressions in CI.
5. **API readiness** — RAG endpoints support SSE streaming, rate limits, and standardized error responses.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| S3-T01 | Embedder Pipeline | Validate event consumption, chunk sizes, metadata fields, and error handling for corrupt files. | Automated | Backend Eng | `pytest -m integration tests/embedder/test_pipeline.py` |
| S3-T02 | Qdrant Schema | Ensure collections exist with dimension 384, metadata schema enforced, backup/restore works. | Automated | Data Eng | `pytest -m integration tests/qdrant/test_schema.py` |
| S3-T03 | RAG Pipeline | Integration test covering query → vector search → rerank → LLM call with metadata filters. | Automated | Backend Eng | `pytest -m integration tests/rag/test_pipeline.py` |
| S3-T04 | Scope Enforcement | Security tests ensuring cross-client/project access blocked; verify 403 responses. | Automated | QA Eng | `pytest -m integration tests/rag/test_scope.py` |
| S3-T05 | Prompt Templates | Unit/eval tests for prompt templates across use cases (proposal, status, FAQ) with golden outputs. | Automated | Backend + QA Eng | `pytest -m unit tests/rag/test_prompts.py` |
| S3-T06 | RAG API Endpoints | Validate `/rag/ask`, `/rag/draft/proposal`, `/rag/draft/status` responses, SSE streaming, rate limits. | Automated | Backend Eng | `pytest -m integration tests/rag/test_endpoints.py` |
| S3-T07 | Evaluation Harness | Run eval dataset, compute metrics, fail build if accuracy <90% or hallucination >5%. | Automated | QA Eng | `make rag-eval` |
| S3-T08 | Observability | Assert OTEL spans emitted for embeddings and RAG calls; logs include trace + client metadata. | Automated | Platform Eng | `pytest -m integration tests/observability/test_rag_tracing.py` |

## 5. Test Execution Plan
- Integrate S3-T01–S3-T06 into CI profile `rag-suite` with Qdrant + Ollama containers.
- Hook S3-T07 into main pipeline to block merges on eval regressions; results published to Grafana panel.
- Schedule weekly red-team review of evaluation samples for drift or leakage.

## 6. Defect Handling & Reporting
- Label issues `sprint-3` plus `rag` or `embedder`; escalate security/PII leaks immediately.
- Track evaluation metric trends; open defects when accuracy drops >2 points or hallucinations rise.
- Include embedder/RAG incidents in incident review doc.

## 7. Next Steps After Sprint 3
- Expand embeddings to project retros and case studies; update evaluation dataset accordingly.
- Integrate feedback loop for human-in-the-loop corrections.
- Prepare instrumentation for cost tracking and latency budgets in production.
