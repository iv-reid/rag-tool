# RAG Tool - Agency OS

An event-driven digital agency operating system with RAG capabilities.

## Overview

A complete system for running digital agencies from pre-sales to post-project, built on event sourcing with real-time materialized views and privacy-first AI assistants.

## Features

- **Event-Driven Architecture** - CQRS pattern with Kafka/Redpanda
- **RAG Integration** - Local-first AI with Qdrant + Ollama
- **Materialized Views** - Real-time SQL with Materialize
- **Full Observability** - Prometheus, Grafana, Loki stack
- **Privacy-First** - Local LLM inference, no cloud dependencies

## Quick Start

```bash
# Install dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Start all services
make up

# Check health
make health
```

## Architecture

```
┌──────────────┐
│  Next.js App │  React UI
└──────┬───────┘
       │
┌──────┴──────────────────┐
│  API Layer (FastAPI)    │
│  Command │ Query        │
└──────┬───────┬──────────┘
       │       │
 ┌─────┴──┐ ┌──┴─────┐
 │Redpanda│ │Materialize│
 │(Events)│ │  (Views)  │
 └────┬───┘ └──────────┘
      │
      ├──→ Embedder ──→ Qdrant ──→ Ollama
      └──→ Workers (Sagas)
```

## Development

```bash
# Run tests
make test

# View logs
make logs

# Lint and format
make lint
make format

# Stop services
make down
```

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14.x |
| API | FastAPI |
| Events | Redpanda (Kafka-compatible) |
| CQRS | Materialize |
| Vector DB | Qdrant |
| LLM | Ollama + Llama 3.1 |
| Observability | Prometheus + Grafana + Loki |

## Documentation

- See `docs/` directory for detailed documentation
- Architecture decisions in `docs/adrs/`
- Execution plans in `docs/v2-ops-execution-plan.md`

## License

MIT License
