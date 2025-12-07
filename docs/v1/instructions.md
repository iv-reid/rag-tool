Here’s a single, copy-paste **master prompt** you can give to a codegen model (e.g., “Codex”) to build the entire repo from scratch.

---

## Prompt to generate the repo

**Goal:** Create a local-first, Dockerized “stream-lakehouse-rag” repository that ingests item events (Redpanda), builds live SQL views (Materialize), serves REST (FastAPI), and adds RAG (Qdrant vectors + Ollama LLM). Include clear docs (purpose, architecture, best practices with SOLID/CQRS/hexagonal, ops).

**Instructions to the model:**

1. Create the exact folder/file tree below.
2. Use the exact file contents as provided.
3. Do not invent extra files; do not omit any.
4. Ensure all code is syntactically valid and consistent.
5. Leave placeholders exactly as shown (e.g., MIT copyright).
6. Where a file references environment variables, match names from `.env.example`.

### Repository tree

```
stream-lakehouse-rag/
├─ README.md
├─ docker-compose.yml
├─ .env.example
├─ .gitignore
├─ LICENSE
├─ Makefile
├─ api/
│  ├─ Dockerfile
│  └─ app.py
├─ rag/
│  ├─ Dockerfile
│  └─ app.py
├─ embedder/
│  ├─ Dockerfile
│  └─ worker.py
├─ mz/
│  └─ bootstrap.sql
└─ docs/
   ├─ purpose.md
   ├─ architecture.md
   ├─ best-practices.md
   └─ operations.md
```

---

### File: `.gitignore`

```gitignore
# Python
__pycache__/
*.pyc
.venv/
.env

# VSCode/IDE
.vscode/
.idea/

# Mac/OS
.DS_Store

# Docker
*.log

# Ollama, Qdrant data (if mounted locally later)
ollama/
qdrant/
```

---

### File: `README.md`

````markdown
# Stream Lakehouse RAG (Local, Docker)

A stream-first, item-based data system that ingests events to Redpanda, projects live views with Materialize, serves REST via FastAPI, and adds native RAG using Qdrant (vectors) + Ollama (LLM). All components run locally in Docker for rapid iteration.

## Quick start

### 1) Prereqs
- Docker & Docker Compose
- ~6–8 GB RAM free (use a smaller LLM if needed)

### 2) Configure
```bash
cp .env.example .env
````

### 3) Launch

```bash
docker compose up -d
```

Then pull an LLM (once):

```bash
docker exec -it $(docker ps -qf name=ollama) ollama pull llama3.1
```

### 4) Bootstrap Materialize SQL

```bash
make mz-bootstrap
```

### 5) Seed sample events

```bash
make seed
```

### 6) Try APIs

* Serving API: `http://localhost:8000`

  * `GET /health`
  * `GET /items?kind=page&path_prefix=/content`
  * `GET /pages?path_prefix=/content&lang=en`
* RAG API: `http://localhost:9000`

  * `POST /ask` with JSON:

    ```json
    { "qtext": "What is on the Home page?", "kind": "page", "lang": "en" }
    ```

### Consoles

* Redpanda Console: `http://localhost:8080`

## Architecture (short)

* **Event log:** Redpanda (Kafka-compatible) topic `items` with JSON events.
* **Transforms:** Materialize SQL → `items_latest`, `pages`, etc.
* **Serve:** FastAPI -> Materialize (Postgres wire).
* **RAG:** Embedder chunks text to Qdrant; RAG API retrieves top-K + calls Ollama; returns answer + citations.

See `/docs` for details.

````

---

### File: `docker-compose.yml`
```yaml
version: "3.9"

services:
  redpanda:
    image: redpandadata/redpanda:v24.1.7
    command:
      - redpanda start --overprovisioned --smp 1 --memory 1G --reserve-memory 0M --node-id 0 --check=false
    ports:
      - "9092:9092"
      - "9644:9644"
    healthcheck:
      test: ["CMD-SHELL", "rpk cluster info -X brokers=localhost:9092 || exit 1"]
      interval: 5s
      timeout: 5s
      retries: 20

  redpanda-console:
    image: redpandadata/console:latest
    environment:
      - KAFKA_BROKERS=redpanda:9092
    ports:
      - "8080:8080"
    depends_on: [redpanda]

  materialize:
    image: materialize/materialized:v0.90.0
    command: >
      -w1 --disable-telemetry
    ports:
      - "6875:6875"
    depends_on: [redpanda]

  mzcli:
    image: ghcr.io/materializeinc/mzcli:latest
    depends_on: [materialize]
    entrypoint: ["tail", "-f", "/dev/null"]

  api:
    build: ./api
    environment:
      - DATABASE_URL=${DATABASE_URL}
    ports:
      - "8000:8000"
    depends_on: [materialize]

  qdrant:
    image: qdrant/qdrant:v1.11.0
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage

  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:11434/api/tags"]
      interval: 10s
      timeout: 5s
      retries: 10

  embedder:
    build: ./embedder
    environment:
      - KAFKA_BROKERS=redpanda:9092
      - QDRANT_URL=http://qdrant:6333
      - TOPIC=items
      - CHUNK_SIZE=800
      - CHUNK_OVERLAP=100
      - EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2
    depends_on: [redpanda, qdrant]

  rag:
    build: ./rag
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - QDRANT_URL=http://qdrant:6333
      - OLLAMA_URL=http://ollama:11434
      - LLM=${LLM}
      - EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2
      - TOPK=8
      - USE_RERANK=true
    ports:
      - "9000:9000"
    depends_on: [materialize, qdrant, ollama]

volumes:
  qdrant_data:
  ollama_data:
````

---

### File: `.env.example`

```dotenv
# Materialize connection (Postgres wire)
DATABASE_URL=postgresql://materialize@materialize:6875/materialize

# RAG model pulled into Ollama (adjust to your choice)
LLM=llama3.1
```

---

### File: `LICENSE`

```text
MIT License

Copyright (c) 2025 Your Name

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction...

[keep standard MIT text unchanged]
```

---

### File: `Makefile`

```makefile
.PHONY: up down logs seed mz-shell mz-bootstrap

up:
	docker compose up -d

down:
	docker compose down -v

logs:
	docker compose logs -f --tail=200

mz-shell:
	docker compose exec mzcli mzcli -h materialize -p 6875 -U materialize -d materialize

mz-bootstrap:
	docker compose exec mzcli mzcli -h materialize -p 6875 -U materialize -d materialize -c "\i /mz/bootstrap.sql"

seed:
	# Create topic and send sample events
	docker compose exec redpanda rpk topic create items || true
	printf '{"event_type":"ItemCreated","id":"root","parent_id":null,"path":"/content","kind":"folder","metadata":{},"data":{},"version":1,"ts":"2025-10-20T12:00:00Z"}\n' | docker compose exec -T redpanda bash -lc "rpk topic produce items"
	printf '{"event_type":"ItemCreated","id":"home","parent_id":"root","path":"/content/home","kind":"page","metadata":{"title":"Home","lang":"en"},"data":{"body":"<h1>Welcome</h1>"},"version":1,"ts":"2025-10-20T12:05:00Z"}\n' | docker compose exec -T redpanda bash -lc "rpk topic produce items"
```

---

### File: `api/Dockerfile`

```dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN pip install fastapi uvicorn psycopg[binary]
COPY app.py .
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### File: `api/app.py`

```python
from fastapi import FastAPI
import psycopg, os

app = FastAPI()
dsn = os.getenv("DATABASE_URL", "postgresql://materialize@materialize:6875/materialize")

def q(sql, *params):
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/items")
def items(kind: str | None = None, path_prefix: str | None = None):
    base = "SELECT id, parent_id, path, kind, metadata::text AS metadata, payload::text AS payload, version, ts FROM items_latest"
    filters, params = [], []
    if kind:
        filters.append("kind = %s"); params.append(kind)
    if path_prefix:
        filters.append("path LIKE %s"); params.append(path_prefix + "%")
    sql = base + (" WHERE " + " AND ".join(filters) if filters else "") + " ORDER BY ts DESC LIMIT 200"
    return q(sql, *params)

@app.get("/pages")
def pages(path_prefix: str | None = None, lang: str | None = None):
    base = "SELECT id, path, title, lang, body_html, version, ts FROM pages"
    filters, params = [], []
    if path_prefix:
        filters.append("path LIKE %s"); params.append(path_prefix + "%")
    if lang:
        filters.append("lang = %s"); params.append(lang)
    sql = base + (" WHERE " + " AND ".join(filters) if filters else "") + " ORDER BY ts DESC LIMIT 200"
    return q(sql, *params)
```

---

### File: `rag/Dockerfile`

```dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN pip install fastapi uvicorn qdrant-client psycopg[binary] sentence-transformers orjson httpx
COPY app.py .
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "9000"]
```

### File: `rag/app.py`

```python
import os, orjson, httpx
from fastapi import FastAPI, Body
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
import psycopg

DB = os.getenv("DATABASE_URL")
QURL = os.getenv("QDRANT_URL","http://qdrant:6333")
OLLAMA = os.getenv("OLLAMA_URL","http://ollama:11434")
LLM = os.getenv("LLM","llama3.1")
EMB_MODEL = os.getenv("EMB_MODEL","sentence-transformers/all-MiniLM-L6-v2")
TOPK = int(os.getenv("TOPK","8"))
USE_RERANK = os.getenv("USE_RERANK","true").lower() == "true"

app = FastAPI()
embedder = SentenceTransformer(EMB_MODEL)
q = QdrantClient(url=QURL)
COLL = "item_chunks"

def pg(sql, *params):
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

def build_filter(kind=None, lang=None):
    must = []
    if kind: must.append(qm.FieldCondition(key="kind", match=qm.MatchValue(value=kind)))
    if lang: must.append(qm.FieldCondition(key="lang", match=qm.MatchValue(value=lang)))
    return qm.Filter(must=must) if must else None

async def ollama_chat(prompt, system=None):
    payload = {"model": LLM, "prompt": prompt, "stream": False}
    if system: payload["system"] = system
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(f"{OLLAMA}/api/generate", json=payload)
        r.raise_for_status()
        return r.json().get("response","\n").strip()

SYSTEM = """You are a helpful assistant. Answer strictly from the provided CONTEXT.
If the answer is not in context, say you don't know. Cite sources with [id:chunk].
Be concise and accurate."""

def compose_prompt(qtext, contexts):
    ctx = "\n\n".join([f"[{c['item_id']}:{c['chunk_id']}] {c['text']}" for c in contexts])
    return f"CONTEXT:\n{ctx}\n\nQUESTION:\n{qtext}\n\nAnswer with sources like [item:chunk]."

@app.get("/health")
def health(): return {"ok": True}

@app.post("/ask")
async def ask(
    qtext: str = Body(..., embed=True),
    kind: str | None = Body(None),
    lang: str | None = Body(None),
    k: int = Body(TOPK),
):
    items = pg("""
        SELECT id FROM items_latest
        WHERE ($1::text IS NULL OR kind = $1)
        ORDER BY ts DESC LIMIT 1000
    """, kind)
    id_allow = set(i["id"] for i in items) if items else None

    vec = embedder.encode([qtext])[0].tolist()
    qfilter = build_filter(kind=kind, lang=lang)
    hits = q.search(collection_name=COLL, query_vector=vec, limit=k*2, query_filter=qfilter)

    results = []
    for h in hits:
        p = h.payload
        if id_allow and p.get("item_id") not in id_allow: 
            continue
        p["_score"] = h.score
        results.append(p)

    if USE_RERANK and len(results) > k:
        results.sort(key=lambda x: x["_score"], reverse=True)
    contexts = results[:k]

    prompt = compose_prompt(qtext, contexts)
    answer = await ollama_chat(prompt, SYSTEM)

    return {
        "answer": answer,
        "sources": [
            {
                "id": f"{c['item_id']}:{c['chunk_id']}",
                "item_id": c["item_id"],
                "chunk_id": c["chunk_id"],
                "path": c.get("path"),
                "title": c.get("title"),
                "lang": c.get("lang")
            } for c in contexts
        ]
    }
```

---

### File: `embedder/Dockerfile`

```dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN pip install qdrant-client sentence-transformers kafka-python orjson
COPY worker.py .
CMD ["python", "worker.py"]
```

### File: `embedder/worker.py`

```python
import os, orjson, re
from kafka import KafkaConsumer
from qdrant_client import QdrantClient
from qdrant_client.http import models as qm
from sentence_transformers import SentenceTransformer

brokers = os.getenv("KAFKA_BROKERS","redpanda:9092")
topic = os.getenv("TOPIC","items")
q = QdrantClient(url=os.getenv("QDRANT_URL","http://qdrant:6333"))
model_name = os.getenv("EMB_MODEL","sentence-transformers/all-MiniLM-L6-v2")
model = SentenceTransformer(model_name)
COLL = "item_chunks"

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE","800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP","100"))

def textify(e):
    md = e.get("metadata",{}) or {}
    data = e.get("data",{}) or {}
    parts = [
        f'kind: {e.get("kind","")}',
        f'path: {e.get("path","")}',
        md.get("title",""), md.get("lang",""),
        data.get("body","") or data.get("text","")
    ]
    return "\n".join([p for p in parts if p])

def chunk(s, size=800, overlap=100):
    s = re.sub(r"\s+", " ", s).strip()
    if not s: return []
    chunks, i = [], 0
    while i < len(s):
        j = min(len(s), i + size)
        if j < len(s):
            k = s.rfind(" ", i+int(size*0.8), j)
            if k != -1: j = k
        chunks.append(s[i:j])
        i = max(j - overlap, j)
    return chunks

q.recreate_collection(
  collection_name=COLL,
  vectors_config=qm.VectorParams(size=model.get_sentence_embedding_dimension(), distance=qm.Distance.COSINE)
)

consumer = KafkaConsumer(topic, bootstrap_servers=brokers,
                         value_deserializer=lambda v: orjson.loads(v))

for m in consumer:
    e = m.value
    if e.get("event_type") not in {"ItemCreated","ItemUpdated"}:
        continue
    item_id = str(e["id"])
    fulltext = textify(e)
    ch = chunk(fulltext, CHUNK_SIZE, CHUNK_OVERLAP)
    if not ch: 
        continue
    vecs = model.encode(ch).tolist()
    points = []
    for idx, (txt, v) in enumerate(zip(ch, vecs)):
        points.append(qm.PointStruct(
            id=f"{item_id}:{idx}",
            vector=v,
            payload={
                "item_id": item_id,
                "chunk_id": idx,
                "kind": e.get("kind"),
                "path": e.get("path"),
                "version": e.get("version"),
                "ts": e.get("ts"),
                "title": (e.get("metadata") or {}).get("title"),
                "lang": (e.get("metadata") or {}).get("lang"),
                "text": txt
            }
        ))
    q.upsert(collection_name=COLL, points=points)
```

---

### File: `mz/bootstrap.sql`

```sql
-- Kafka connection to Redpanda
CREATE CONNECTION IF NOT EXISTS kafka_conn
  TO KAFKA (BROKER 'redpanda:9092');

-- Raw source
CREATE SOURCE IF NOT EXISTS items_raw
  FROM KAFKA CONNECTION kafka_conn (TOPIC 'items')
  FORMAT BYTES
  ENVELOPE NONE;

-- Parse JSON
CREATE OR REPLACE VIEW items_parsed AS
SELECT
  (j->>'event_type')      AS event_type,
  (j->>'id')              AS id,
  (j->>'parent_id')       AS parent_id,
  (j->>'path')            AS path,
  (j->>'kind')            AS kind,
  (j->'metadata')         AS metadata,
  (j->'data')             AS payload,
  COALESCE((j->>'version')::int, 1) AS version,
  (j->>'ts')::timestamp   AS ts
FROM (
  SELECT (convert_from(items_raw.data, 'utf8')::jsonb) AS j
  FROM items_raw
) s;

-- Latest by version
CREATE OR REPLACE MATERIALIZED VIEW items_latest AS
WITH ranked AS (
  SELECT id, max(version) AS max_version
  FROM items_parsed
  GROUP BY id
)
SELECT p.*
FROM items_parsed p
JOIN ranked r ON p.id = r.id AND p.version = r.max_version;

-- Pages projection
CREATE OR REPLACE MATERIALIZED VIEW pages AS
SELECT
  id,
  parent_id,
  path,
  kind,
  metadata->>'title' AS title,
  metadata->>'lang'  AS lang,
  payload->>'body'   AS body_html,
  version,
  ts
FROM items_latest
WHERE kind = 'page';

-- Optional paths utility
CREATE OR REPLACE MATERIALIZED VIEW item_paths AS
SELECT
  id,
  path,
  regexp_split_to_array(path, '/') AS segments
FROM items_latest;
```

---

### File: `docs/purpose.md`

```markdown
# Purpose

This repo is a local-first reference for a stream-oriented data system where everything is an **Item** (metadata + payload), with:

- Durable **event log** (Redpanda) as the source of truth
- **Incremental, SQL-native views** (Materialize) for fast queries
- **Serving API** (FastAPI) exposing denormalized resources
- **RAG** (Qdrant + Ollama) for semantic answers with sources

Use cases: content systems, product catalogs, documentation stores, knowledge bases.
```

### File: `docs/architecture.md`

````markdown
# Architecture

```mermaid
graph TD
  A[Producers / Item events] -->|JSON events| B[Redpanda]
  B --> C[Materialize SQL Views]
  C --> D[FastAPI /items /pages]
  B --> E[Embedder]
  E --> F[Qdrant (Vectors)]
  F --> G[RAG API]
  C --> G
  G --> H[Client Answer + Citations]
````

## Item events

* `ItemCreated`, `ItemUpdated`, `ItemDeleted`
* Fields: `id`, `parent_id`, `path`, `kind`, `metadata`, `data`, `version`, `ts`

## Transforms

* `items_parsed` → `items_latest` (latest by version)
* Domain views: `pages`, `item_paths`

## Serving & RAG

* API queries Materialize for filters/IDs
* RAG: vector top-K in Qdrant + LLM completion (Ollama), answers grounded in context with `[item:chunk]` citations

## Cloud swaps

* Kafka (MSK/Confluent), Materialize Cloud/Flink, Qdrant Cloud/pgvector, hosted LLMs.

````

### File: `docs/best-practices.md`
```markdown
# Best Practices

## SOLID (applied)
- **S**ingle Responsibility: services do one job (ingest, transform, serve, embed, answer).
- **O**pen/Closed: add views/transforms without breaking event contracts.
- **L**iskov: swap infra (Qdrant→pgvector) behind the same interface.
- **I**nterface Segregation: focused endpoints (`/items`, `/pages`, `/ask`).
- **D**ependency Inversion: depend on abstractions (topic schema, SQL views, vector API).

## Patterns
- **Event Sourcing**: append-only item events = system of record.
- **CQRS**: writes (events) separated from reads (views, vector index).
- **Streaming SQL**: let Materialize maintain read models incrementally.
- **Sidecar Indexing**: vectors are a projection; rebuildable.
- **Hexagonal**: core Item schema; adapters for Kafka, SQL, vectors, LLM.
- **12-factor**: env-driven config; stateless services.

## RAG tips
- Chunk with overlap; include title/headings/body/tags.
- Apply hard filters (kind/path/lang/ACL) **before** ANN search.
- Force context-grounded answers; include citations.
- Track embedding model/version; rebuild if changed.

## Data & schema
- Version event schema (`schema_version`) if needed.
- Use Kafka key=`id`; enable compaction in real deployments.
- Keep timestamps UTC ISO-8601.
````

### File: `docs/operations.md`

```markdown
# Operations

## Local Dev
- `docker compose up -d`
- `docker exec -it <ollama> ollama pull llama3.1`
- `make mz-bootstrap`
- `make seed`

## Health
- API: `GET /health` on ports `8000` and `9000`
- Redpanda Console: `:8080`

## Tweaks
- Use smaller LLM variants to reduce RAM.
- Tune Qdrant (HNSW/IVF params) for larger corpora.
- Add domain-specific views (e.g., `products`, `docs`, `faqs`).

## Cloud
- Replace services with managed equivalents; preserve contracts/interfaces.
```

---

**End of prompt.**
