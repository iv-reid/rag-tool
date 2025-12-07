# Operational Patterns for Reliability & Scale

This document collects practical patterns and concrete recommendations to improve reliability, scalability, and operability for the Stream-Lakehouse-RAG project. Use these alongside the existing architectural patterns (SOLID, CQRS, Event Sourcing, Hexagonal) to harden production behavior.

## Summary
Key additions covered here:
- Schema governance and validation
- Idempotency and exactly-once upserts
- Retries, backoff, and dead-letter queues (DLQ)
- Bulkhead / concurrency limits and backpressure
- Observability: tracing, metrics, structured logs
- Replayability and rebuildability of vector indexes
- Monitoring, SLOs and alerting

Apply these patterns incrementally. Start with schema validation, idempotency, and basic retries; then add tracing and DLQ handling.

---

## 1) Schema Registry & Event Contracts
Why: Event changes are the most common source of subtle breakages (Materialize view failures, embedding errors).

What to do:
- Define a JSON Schema (or Avro/Protobuf) for `ItemCreated/ItemUpdated` events and include a `schema_version` field.
- Validate events at producers and early at adapters (ingest) before they reach consumers.
- For incompatible updates, route events to a `items-dlq` topic for manual inspection.

Example JSON Schema (simplified):

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ItemEvent",
  "type": "object",
  "required": ["event_type", "id", "path", "kind", "version", "ts", "schema_version"],
  "properties": {
    "event_type": {"type": "string"},
    "id": {"type": "string"},
    "parent_id": {"type": ["string", "null"]},
    "path": {"type": "string"},
    "kind": {"type": "string"},
    "metadata": {"type": ["object", "null"]},
    "data": {"type": ["object", "null"]},
    "version": {"type": "integer"},
    "ts": {"type": "string", "format": "date-time"},
    "schema_version": {"type": "integer"}
  }
}
```

How to use:
- Add a small validation step at producers or in a sidecar lambda. If using Kafka/Redpanda in larger deployments, use a centralized schema registry.

---

## 2) Idempotency & Exactly-once Upserts
Why: Consumers can reprocess messages; embedding and vector upserts must be idempotent to avoid duplicates or inconsistent state.

Recommendations:
- Use deterministic point IDs for vector store upserts. (The current `embedder/worker.py` already uses `id=f"{item_id}:{idx}"`, which is good.)
- Include `version` in the payload and store it in Qdrant; if the stored version is >= incoming version, skip re-indexing that chunk.
- For Materialize/SQL, rely on event versioning to pick the latest record (the repo already uses `items_latest` materialized view). In non-Materialize consumers, apply version guards.

Small pseudocode example for an upsert guard:

```python
# pseudo-code inside embedder before upsert
existing = qdrant_client.retrieve(payload_ids)
for point in points:
    stored_version = existing.get(point.id, {}).get("version")
    if stored_version is not None and stored_version >= point.payload["version"]:
        continue
    # otherwise upsert this point
```

---

## 3) Retries, Backoff, and Dead-Letter Queue (DLQ)
Why: External services (Ollama, Qdrant, Materialize network) fail transiently. Retry with exponential backoff, then DLQ for permanent failures.

Recommendations:
- Implement configurable retry with exponential backoff for network/HTTP calls.
- Cap retries and escalate to a `items-dlq` (Kafka topic) including the error and retry metadata.
- Track attempts in message metadata (headers) so retries are idempotent.

Simple retry decorator (sync) example:

```python
import time
from functools import wraps

def retry(exceptions, tries=3, backoff=1.5):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            _tries = 0
            while True:
                try:
                    return f(*args, **kwargs)
                except exceptions as e:
                    _tries += 1
                    if _tries >= tries:
                        raise
                    sleep = backoff ** _tries
                    time.sleep(sleep)
        return wrapped
    return decorator

# Usage
@retry((requests.exceptions.RequestException,), tries=4, backoff=2)
def call_ollama(...):
    ...
```

For asynchronous code, use an async-aware backoff or library like `tenacity`.

DLQ handling:
- After N retries, publish the failed event to `items-dlq` with keys: `id`, `attempts`, `error`, `original_event`.
- Provide a small admin UI or CLI to inspect and reprocess DLQ entries.

---

## 4) Bulkhead & Concurrency Controls
Why: Heavy operations (embedding, LLM calls) can exhaust memory/CPU and impact other system parts.

Recommendations:
- Limit parallel LLM calls using concurrency primitives.
- Run embedding workers in separate pools and scale them independently.

Async semaphore example (limit concurrent LLM calls):

```python
import asyncio

LLM_SEMAPHORE = asyncio.Semaphore(4)

async def call_llm(payload):
    async with LLM_SEMAPHORE:
        return await ollama_client.generate(payload)
```

---

## 5) Backpressure & Batching
Why: High event rates can overwhelm the embedding pipeline or Qdrant.

Recommendations:
- Batch upserts to Qdrant instead of single-point upserts.
- Use consumer pause/resume (kafka client) on backpressure signals (e.g., Qdrant queue length or high latency).

Kafka python consumer pause/resume (concept):

```python
# consumer loop pseudo-code
for msgs in consumer:
    if qdrant_is_slow():
        consumer.pause()
        await sleep(1)
        consumer.resume()
    process_batch(msgs)
```

Batching example (upsert N points at once already used in worker should be preserved; ensure batch size tuning):
- CHUNK batch size and Qdrant upsert batch size should be configurable.

---

## 6) Circuit Breaker
Why: Repeated failures to a dependency should be tripped to protect the rest of the system.

Recommendations:
- Apply circuit breakers to LLM calls and Qdrant writes.
- Return graceful fallback responses when circuit is open (e.g., "temporarily unavailable, try later").

Libraries: `pybreaker`, `resilient`, or implement a lightweight counter-based breaker.

---

## 7) Observability: Tracing, Metrics & Logs
Why: You need distributed traces, metrics, and structured logs to debug and maintain SLOs.

Recommendations:
- Use OpenTelemetry for tracing. Instrument API, embedder, and RAG services.
- Export traces to Jaeger and metrics to Prometheus.
- Include correlation IDs: accept `X-Request-ID` in API calls and propagate it through embedder/RAG requests and traces.
- Add key metrics: embedding throughput, Qdrant ingestion latency, LLM latency/error rate, Materialize view errors, consumer lag.

Minimal OpenTelemetry snippet for FastAPI (illustrative):

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.jaeger.thrift import JaegerExporter

tracer_provider = TracerProvider()
jaeger_exporter = JaegerExporter(agent_host_name="jaeger", agent_port=6831)
tracer_provider.add_span_processor(BatchSpanProcessor(jaeger_exporter))
trace.set_tracer_provider(tracer_provider)

# Then instrument FastAPI with appropriate instrumentation package
```

---

## 8) Replayability & Rebuildability
Why: Embedding model changes or index corruption require re-indexing from the event log.

Recommendations:
- Ensure the `items` topic is retained long enough for replays, or export snapshots for reprocessing.
- Provide a replay job that reads `items` and feeds the embedder worker (or a one-off script to re-chunk and upsert).
- Ensure deterministic chunking so replays produce the same chunk IDs.

Example replay pattern (high level):
- Use `rpk topic consume -o beginning` or `kafka-console-consumer --from-beginning` to stream events to a replay tool.
- The replay tool re-emits or directly calls the same embedder logic.

---

## 9) Monitoring, SLOs & Alerting
What to monitor:
- API: 95th/99th latency, error rate
- RAG: LLM error rate, avg generation latency
- Embedder: lag (unprocessed offsets), batch sizes, Qdrant upsert success rate
- Materialize: view error logs and restart counts

Suggested alerts:
- High consumer lag (> threshold)
- LLM error rate spike
- Qdrant ingestion failures
- Materialize view compile errors

---

## 10) Quick checklist for immediate wins
- [ ] Add JSON Schema + producer validation
- [ ] Add simple retry wrapper + DLQ routing for embedder and rag
- [ ] Make LLM calls concurrency-limited via semaphore
- [ ] Batch Qdrant upserts and make batch size configurable
- [ ] Add basic OpenTelemetry tracing and a correlation ID header
- [ ] Add a replay script and document the replay process

---

## Next steps and where to put code
- Add small helper utilities in `utils/` or `shared/` for retry, circuit breaker, and tracing initialization.
- Add `docs/patterns/ops-and-reliability.md` (this file) and reference it from `docs/best-practices.md`.
- Optionally add CI checks that run JSON Schema validation against test events.

If you want, I can add small example helper modules (retry wrapper, trace init) and wire tracing into `api/app.py`, `embedder/worker.py`, and `rag/app.py`.
