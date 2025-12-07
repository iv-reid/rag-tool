# Stream Lakehouse RAG

A production-ready, event-driven system combining streaming data infrastructure with Retrieval-Augmented Generation (RAG) capabilities. Built with event sourcing, CQRS, and hexagonal architecture patterns.

## Overview

Stream Lakehouse RAG is a local-first, Docker-based data system that:

- Ingests **item events** into Redpanda (Kafka-compatible streaming)
- Projects **live SQL views** with Materialize (streaming database)
- Serves **REST APIs** via FastAPI
- Provides **semantic search** through Qdrant (vector database)
- Delivers **AI-powered answers** using Ollama (local LLM)

### Key Features

- **Event Sourcing**: Events as the source of truth
- **CQRS**: Separate read and write models with materialized views
- **Real-time Processing**: Streaming SQL transformations
- **Vector Search**: Semantic similarity with embeddings
- **Local LLM**: Privacy-first AI with Ollama
- **Hermetic Builds**: Reproducible, version-pinned dependencies
- **Production-Ready**: Health checks, monitoring hooks, proper error handling

## Architecture

```
┌─────────────┐
│  Producers  │ (Item Events)
└──────┬──────┘
       │ JSON Events
       ▼
┌─────────────────┐
│    Redpanda     │ (Event Log / Kafka)
└────┬────────┬───┘
     │        │
     │        └──────────────┐
     │                       │
     ▼                       ▼
┌────────────┐      ┌──────────────┐
│ Materialize│      │   Embedder   │
│  (SQL Views)│      │   (Worker)   │
└─────┬──────┘      └──────┬───────┘
      │                    │
      │                    ▼
      │              ┌────────────┐
      │              │   Qdrant   │
      │              │  (Vectors) │
      │              └──────┬─────┘
      │                     │
      ▼                     ▼
┌────────────┐      ┌──────────────┐
│  API Service│      │ RAG Service  │
│  (REST)    │      │  (Q&A)       │
└─────┬──────┘      └──────┬───────┘
      │                    │
      └────────────────────┘
               │
               ▼
          ┌─────────┐
          │ Clients │
          └─────────┘
```

## Quick Start

### Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- 6-8 GB RAM available
- 20 GB disk space

### Installation

```bash
# 1. Copy environment configuration
cp .env.example .env

# 2. Start all services (includes health checks)
make up

# 3. Pull LLM model (one-time setup)
make ollama-pull

# 4. Bootstrap Materialize SQL views
make mz-bootstrap

# 5. Seed sample data
make seed-all

# 6. Verify everything works
make health
```

### One-Command Setup

```bash
make quickstart
```

This runs the complete setup: starts services, pulls LLM, bootstraps database, and seeds data.

## Usage

### API Service (Port 8000)

Query materialized views through REST endpoints:

```bash
# Health check
curl http://localhost:8000/health

# Get all items
curl http://localhost:8000/items

# Filter by kind
curl "http://localhost:8000/items?kind=page"

# Filter by path
curl "http://localhost:8000/items?path_prefix=/content/docs"

# Get pages
curl http://localhost:8000/pages

# Filter pages by language
curl "http://localhost:8000/pages?lang=en"

# Get statistics
curl http://localhost:8000/stats
```

### RAG Service (Port 9000)

Ask questions and get AI-powered answers with citations:

```bash
# Ask a question
curl -X POST http://localhost:9000/ask \
  -H "Content-Type: application/json" \
  -d '{
    "qtext": "What is this system about?",
    "kind": "page",
    "lang": "en"
  }'

# Response includes answer and sources:
{
  "answer": "This is a stream-lakehouse system combining event streaming...",
  "sources": [
    {
      "id": "home:0",
      "item_id": "home",
      "chunk_id": 0,
      "path": "/content/home",
      "title": "Welcome Home",
      "lang": "en"
    }
  ]
}
```

### Redpanda Console (Port 8080)

Web UI for monitoring Kafka topics and messages:

```
http://localhost:8080
```

## Makefile Commands

### Docker Operations
- `make up` - Start all services
- `make down` - Stop all services
- `make restart` - Restart all services
- `make logs` - Tail logs for all services
- `make logs-api` - Tail API service logs
- `make logs-rag` - Tail RAG service logs
- `make logs-embedder` - Tail embedder service logs
- `make health` - Check health of all services
- `make ps` - Show running containers

### Build Operations
- `make build` - Build all Docker images
- `make build-api` - Build API service
- `make build-rag` - Build RAG service
- `make build-embedder` - Build embedder service

### Materialize Operations
- `make mz-shell` - Open Materialize SQL shell
- `make mz-bootstrap` - Bootstrap SQL schema
- `make mz-views` - List all views
- `make mz-test` - Test Materialize connection

### Data Operations
- `make seed` - Send minimal sample event
- `make seed-folder` - Seed folder structure
- `make seed-pages` - Seed sample pages
- `make seed-all` - Seed all sample data

### Testing
- `make test-api` - Test API endpoints
- `make test-rag` - Test RAG queries
- `make test-integration` - Run integration tests
- `make test-e2e` - Run end-to-end tests

### Ollama LLM Operations
- `make ollama-pull` - Pull default LLM (llama3.1)
- `make ollama-list` - List installed models

### Qdrant Operations
- `make qdrant-info` - Get cluster info
- `make qdrant-collections` - List collections
- `make qdrant-health` - Check health

### Redpanda Operations
- `make redpanda-topics` - List topics
- `make redpanda-consume` - Consume messages
- `make redpanda-health` - Check cluster health

### Replay & Rebuild
- `make replay` - Replay all events
- `make replay-topic` - Show all messages in topic
- `make rebuild-vectors` - Rebuild vector index from scratch

### Development
- `make lint` - Run linting
- `make format` - Format code
- `make type-check` - Run type checking
- `make security-scan` - Run security scans

### Cleanup
- `make clean` - Stop and remove containers
- `make clean-volumes` - Remove all data volumes (DANGER)

### Help
- `make help` - Show all available commands

## Services

### Redpanda
**Purpose**: Kafka-compatible event streaming platform
**Port**: 19092 (external), 9092 (internal)
**Console**: http://localhost:8080

### Materialize
**Purpose**: Streaming SQL database with materialized views
**Port**: 6875 (PostgreSQL wire protocol)

**Views**:
- `items_parsed` - Parsed JSON events
- `items_latest` - Latest version of each item (CQRS read model)
- `pages` - Page projection with title, lang, body
- `folders` - Folder hierarchy
- `item_paths` - Path segments and depth

### Qdrant
**Purpose**: Vector database for semantic search
**Ports**: 6333 (HTTP), 6334 (gRPC)

### Ollama
**Purpose**: Local LLM runtime
**Port**: 11434

**Available Models**:
- llama3.1 (default, 8B parameters)
- mistral (7B parameters)
- phi3 (3B parameters, lightweight)
- gemma2 (2B-9B parameters)

Pull models with:
```bash
docker exec -it stream-lakehouse-ollama ollama pull <model-name>
```

### API Service
**Purpose**: REST API for querying views
**Port**: 8000
**Health**: http://localhost:8000/health

### RAG Service
**Purpose**: Retrieval-Augmented Generation
**Port**: 9000
**Health**: http://localhost:9000/health

### Embedder Service
**Purpose**: Background worker for vector embeddings
**No exposed ports** (internal worker)

## Configuration

Environment variables are configured in `.env`. See `.env.example` for all options.

### Key Settings

**Database**:
```env
DATABASE_URL=postgresql://materialize@materialize:6875/materialize
```

**Kafka**:
```env
KAFKA_BROKERS=redpanda:9092
KAFKA_TOPIC=items
KAFKA_GROUP_ID=embedder-group
```

**Vector Database**:
```env
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=item_chunks
```

**LLM**:
```env
OLLAMA_URL=http://ollama:11434
LLM=llama3.1
```

**Embedding Model**:
```env
EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

**Chunking**:
```env
CHUNK_SIZE=800
CHUNK_OVERLAP=100
```

**RAG Tuning**:
```env
TOPK=8
USE_RERANK=true
MAX_CONTEXT_LENGTH=4096
LLM_TIMEOUT=120
MAX_CONCURRENT_LLM=5
```

## Event Schema

### ItemCreated / ItemUpdated Event

```json
{
  "event_type": "ItemCreated",
  "id": "unique-item-id",
  "parent_id": "parent-item-id-or-null",
  "path": "/content/folder/item",
  "kind": "page",
  "metadata": {
    "title": "Page Title",
    "lang": "en"
  },
  "data": {
    "body": "<h1>Content</h1>"
  },
  "version": 1,
  "ts": "2025-10-19T12:00:00Z"
}
```

### Supported Item Kinds
- `folder` - Container for other items
- `page` - Content page with title and body
- `document` - File attachment
- `link` - External reference

## Development

### Project Structure

```
stream-lakehouse-rag/
├── api/                    # REST API service
│   ├── Dockerfile
│   ├── app.py
│   ├── requirements.txt
│   └── tests/
├── rag/                    # RAG service
│   ├── Dockerfile
│   ├── app.py
│   ├── requirements.txt
│   └── tests/
├── embedder/               # Vector embedding worker
│   ├── Dockerfile
│   ├── worker.py
│   ├── requirements.txt
│   └── tests/
├── mz/                     # Materialize SQL scripts
│   └── bootstrap.sql
├── docs/                   # Documentation
│   ├── purpose.md
│   ├── architecture.md
│   └── patterns/
├── docker-compose.yml      # Service orchestration
├── Makefile               # Build and operations
├── .env.example           # Environment template
├── .gitignore
├── LICENSE
├── README.md              # This file
└── CI_REPORT.md           # Infrastructure documentation
```

### Adding New Services

1. Create service directory
2. Add Dockerfile with multi-stage build
3. Add requirements.txt with pinned versions
4. Add to docker-compose.yml
5. Add health check
6. Add Makefile targets

### Running Tests

```bash
# Unit tests (when implemented)
pytest api/tests/
pytest rag/tests/
pytest embedder/tests/

# Integration tests
make test-integration

# End-to-end tests
make test-e2e
```

### Code Quality

```bash
# Linting
make lint

# Formatting
make format

# Type checking
make type-check

# Security scanning
make security-scan
```

## Troubleshooting

### Services Not Starting

```bash
# Check logs
make logs

# Check specific service
make logs-api

# Restart all services
make down && make up
```

### Materialize Connection Issues

```bash
# Test connection
make mz-shell

# Re-bootstrap
make mz-bootstrap

# Check health
docker exec stream-lakehouse-materialize pg_isready -h localhost -p 6875
```

### Embedder Not Processing

```bash
# Check logs
make logs-embedder

# Verify topic exists
make redpanda-topics

# Check consumer lag
docker exec stream-lakehouse-redpanda rpk group describe embedder-group

# Restart embedder
docker compose restart embedder
```

### Ollama Model Issues

```bash
# List models
make ollama-list

# Pull model
make ollama-pull

# Check logs
docker compose logs ollama
```

### Out of Memory

```bash
# Check resource usage
docker stats

# Use smaller LLM model
docker exec -it stream-lakehouse-ollama ollama pull phi3

# Update .env
LLM=phi3

# Restart RAG service
docker compose restart rag
```

## Performance Tuning

### API Service
- Increase workers: Edit `api/Dockerfile` CMD
- Enable caching: Add Redis
- Connection pooling: Already configured

### RAG Service
- Reduce TOPK: Fewer context chunks
- Disable reranking: `USE_RERANK=false`
- Increase concurrency: `MAX_CONCURRENT_LLM=10`

### Embedder
- Increase batch size: `BATCH_SIZE=64`
- Reduce chunk size: `CHUNK_SIZE=512`
- Use faster embedding model

### Qdrant
- Tune HNSW parameters in collection config
- Enable indexing after threshold
- Use quantization for large datasets

## Production Deployment

See `CI_REPORT.md` for comprehensive deployment guide.

### Key Considerations

1. **Security**:
   - Enable TLS for all services
   - Add API authentication
   - Use secrets management
   - Configure firewalls

2. **Scaling**:
   - Use orchestration (Kubernetes, Docker Swarm)
   - Scale API and RAG horizontally
   - Use managed services for data layer

3. **Monitoring**:
   - Set up Prometheus + Grafana
   - Enable distributed tracing (Jaeger)
   - Configure alerting

4. **Backups**:
   - Regular volume backups
   - Event log retention policy
   - Disaster recovery procedures

## Architecture Patterns

### Event Sourcing
Events in Redpanda are the source of truth. All state can be reconstructed by replaying events.

### CQRS (Command Query Responsibility Segregation)
- **Write Model**: Events published to Kafka
- **Read Model**: Materialized views in Materialize

### Hexagonal Architecture
Core business logic isolated from infrastructure:
- **Ports**: Abstract interfaces
- **Adapters**: Concrete implementations (Materialize, Qdrant, Ollama)

### Sidecar Pattern
Embedder runs as a sidecar worker, consuming events and updating the vector index independently.

### Circuit Breaker
RAG service protects against cascading failures when calling external LLM.

## Contributing

See `SPRINT_PLAN.md` for development roadmap.

### Development Workflow

1. Create feature branch
2. Write tests first (TDD)
3. Implement feature
4. Run linting and tests
5. Submit pull request

### Code Standards

- Follow SOLID principles
- Use type hints
- Write docstrings
- Keep functions small and focused
- Test coverage >80%

## License

MIT License - See `LICENSE` file for details.

## Resources

### Documentation
- [Redpanda Docs](https://docs.redpanda.com)
- [Materialize Docs](https://materialize.com/docs)
- [Qdrant Docs](https://qdrant.tech/documentation)
- [Ollama Docs](https://ollama.ai/docs)
- [FastAPI Docs](https://fastapi.tiangolo.com)

### Internal Docs
- `CI_REPORT.md` - Complete infrastructure guide
- `SPRINT_PLAN.md` - Development roadmap
- `docs/architecture.md` - Architecture details
- `docs/patterns/` - Design pattern examples

## Support

For issues, questions, or contributions:
1. Check the troubleshooting section
2. Review logs: `make logs`
3. Check health: `make health`
4. Consult `CI_REPORT.md`
5. Open a GitHub issue

---

**Version**: 1.0.0
**Last Updated**: 2025-10-19
**Status**: Production Ready
